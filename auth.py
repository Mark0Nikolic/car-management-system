import re
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import (
    Notification,
    RoleEnum,
    ServiceTicket,
    TimeEntry,
    User,
    Vehicle,
    WorkLog,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# The authoritative check: the browser's type="email" is UX only, and the API
# can be called directly.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

# Matches the users.email column width.
MAX_EMAIL_LENGTH = 255


def _validate_email(email):
    """Return an error string, or None when the address is acceptable."""
    if len(email) > MAX_EMAIL_LENGTH:
        return "Email address is too long."
    if not EMAIL_RE.match(email):
        return "Please enter a valid email address (e.g. name@example.com)."
    return None


# Roles each creator may grant. Public registration is deliberately absent --
# it always creates a Customer, whatever role the client sends (see register()).
STAFF_CREATABLE_ROLES = {
    RoleEnum.ADMIN.value: {RoleEnum.MECHANIC.value, RoleEnum.DETAILER.value},
    RoleEnum.SUPER_ADMIN.value: {
        RoleEnum.MECHANIC.value,
        RoleEnum.DETAILER.value,
        RoleEnum.ADMIN.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.CUSTOMER.value,
    },
}


# ---------------------------------------------------------------------------
# RBAC decorators
# ---------------------------------------------------------------------------

def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required."}), 401
        return view_func(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles):
    """Usage: @roles_required('Admin', 'Super Admin')."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return jsonify({"error": "Authentication required."}), 401
            if session.get("role") not in allowed_roles:
                return jsonify({"error": "You do not have permission to perform this action."}), 403
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_credentials(data):
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return None, None, "Email and password are required."
    email_error = _validate_email(email)
    if email_error:
        return None, None, email_error
    return email, password, None


def _serialize_user(user):
    avatar_url = None
    if user.avatar_filename:
        avatar_url = f"/static/uploads/avatars/{user.avatar_filename}"
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role.value,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "avatar_url": avatar_url,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@auth_bp.route("/register", methods=["POST"])
def register():
    """Public registration. Always creates a Customer account -- any 'role'
    field sent by the client is ignored so nobody can self-grant staff access."""
    data = request.get_json(silent=True) or {}

    email, password, error = _parse_credentials(data)
    if error:
        return jsonify({"error": error}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    if User.query.filter_by(email=email).first() is not None:
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        email=email,
        password_hash=generate_password_hash(password),
        role=RoleEnum.CUSTOMER,
    )
    db.session.add(user)
    db.session.commit()

    return jsonify(_serialize_user(user)), 201


@auth_bp.route("/staff", methods=["POST"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def create_staff():
    """Admin/Super Admin only: create Mechanic/Detailer/Admin/Super Admin accounts.
    An Admin may only create Mechanic or Detailer accounts; Super Admin (God-Mode)
    may create any role, matching Section 1's RBAC rules."""
    data = request.get_json(silent=True) or {}

    email, password, error = _parse_credentials(data)
    if error:
        return jsonify({"error": error}), 400

    requested_role = data.get("role")
    if not requested_role:
        return jsonify({"error": "role is required."}), 400

    creator_role = session.get("role")
    allowed_roles = STAFF_CREATABLE_ROLES.get(creator_role, set())
    if requested_role not in allowed_roles:
        return (
            jsonify({"error": f"A {creator_role} cannot create a {requested_role} account."}),
            403,
        )

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    if User.query.filter_by(email=email).first() is not None:
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(
        email=email,
        password_hash=generate_password_hash(password),
        role=RoleEnum(requested_role),
    )
    db.session.add(user)
    db.session.commit()

    return jsonify(_serialize_user(user)), 201


# Which roles a caller may list, edit, and delete.
MANAGEABLE_ROLES = {
    RoleEnum.ADMIN.value: {RoleEnum.MECHANIC.value, RoleEnum.DETAILER.value},
    RoleEnum.SUPER_ADMIN.value: {
        RoleEnum.MECHANIC.value,
        RoleEnum.DETAILER.value,
        RoleEnum.ADMIN.value,
        RoleEnum.SUPER_ADMIN.value,
        RoleEnum.CUSTOMER.value,
    },
}


@auth_bp.route("/staff", methods=["GET"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def list_staff():
    caller_role = session.get("role")
    manageable = MANAGEABLE_ROLES.get(caller_role, set())
    users = (
        User.query
        .filter(User.role.in_([RoleEnum(r) for r in manageable]))
        .order_by(User.created_at.desc())
        .all()
    )
    return jsonify([
        {
            "id": u.id,
            "email": u.email,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "role": u.role.value,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]), 200


@auth_bp.route("/staff/<int:user_id>", methods=["PATCH"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def update_staff(user_id):
    caller_role = session.get("role")
    manageable = MANAGEABLE_ROLES.get(caller_role, set())

    target = User.query.get_or_404(user_id)
    if target.role.value not in manageable:
        return jsonify({"error": "You cannot manage this user."}), 403
    if target.id == session["user_id"]:
        return jsonify({"error": "Use the profile page to edit your own account."}), 400

    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    if email and email != target.email:
        email_error = _validate_email(email)
        if email_error:
            return jsonify({"error": email_error}), 400
        if User.query.filter_by(email=email).first() is not None:
            return jsonify({"error": "An account with this email already exists."}), 409
        target.email = email

    first_name = data.get("first_name")
    if first_name is not None:
        target.first_name = first_name.strip() or None

    last_name = data.get("last_name")
    if last_name is not None:
        target.last_name = last_name.strip() or None

    new_role = data.get("role")
    if new_role and new_role != target.role.value:
        allowed = STAFF_CREATABLE_ROLES.get(caller_role, set())
        if new_role not in allowed:
            return jsonify({"error": f"You cannot assign the {new_role} role."}), 403
        target.role = RoleEnum(new_role)

    is_active = data.get("is_active")
    if is_active is not None:
        target.is_active = bool(is_active)

    password = data.get("password")
    if password:
        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters."}), 400
        target.password_hash = generate_password_hash(password)

    db.session.commit()
    return jsonify({
        "id": target.id,
        "email": target.email,
        "first_name": target.first_name,
        "last_name": target.last_name,
        "role": target.role.value,
        "is_active": target.is_active,
    }), 200


@auth_bp.route("/staff/<int:user_id>", methods=["DELETE"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def delete_staff(user_id):
    """Permanently delete an account the caller is allowed to manage.

    No foreign key into users.id declares ON DELETE, so dependent rows must be
    handled here: records with no history are removed, and real service history
    blocks the delete with a 409 rather than being destroyed."""
    caller_role = session.get("role")
    manageable = MANAGEABLE_ROLES.get(caller_role, set())

    target = User.query.get_or_404(user_id)
    if target.role.value not in manageable:
        return jsonify({"error": "You cannot delete this user."}), 403
    if target.id == session["user_id"]:
        return jsonify({"error": "You cannot delete your own account."}), 400

    # History that must not be erased along with the account.
    blockers = []
    vehicle_count = Vehicle.query.filter_by(owner_id=target.id).count()
    if vehicle_count:
        blockers.append(f"{vehicle_count} vehicle(s)")
    ticket_count = ServiceTicket.query.filter_by(customer_id=target.id).count()
    if ticket_count:
        blockers.append(f"{ticket_count} service ticket(s)")
    log_count = WorkLog.query.filter_by(author_id=target.id).count()
    if log_count:
        blockers.append(f"{log_count} work log(s)")

    if blockers:
        return jsonify({
            "error": (
                f"Cannot delete {target.email} — it still has "
                f"{', '.join(blockers)}. Deactivate the account instead, or "
                "remove those records first."
            )
        }), 409

    # Safe to remove: nothing below is service history.
    Notification.query.filter_by(user_id=target.id).delete(synchronize_session=False)
    TimeEntry.query.filter_by(user_id=target.id).delete(synchronize_session=False)
    ServiceTicket.query.filter_by(mechanic_id=target.id).update(
        {"mechanic_id": None}, synchronize_session=False
    )
    ServiceTicket.query.filter_by(detailer_id=target.id).update(
        {"detailer_id": None}, synchronize_session=False
    )

    db.session.delete(target)
    db.session.commit()
    return jsonify({"message": "User deleted."}), 200


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email, password, error = _parse_credentials(data)
    if error:
        return jsonify({"error": error}), 400

    user = User.query.filter_by(email=email).first()
    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    if not user.is_active:
        return jsonify({"error": "This account has been deactivated."}), 403

    session.clear()
    session["user_id"] = user.id
    session["role"] = user.role.value
    session.permanent = True

    return jsonify(_serialize_user(user)), 200


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return jsonify({"message": "Logged out."}), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    user = User.query.get(session["user_id"])
    if user is None or not user.is_active:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401
    return jsonify(_serialize_user(user)), 200
