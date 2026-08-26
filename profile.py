import os
import uuid

from flask import Blueprint, jsonify, request, session, current_app
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from auth import login_required
from extensions import db
from models import User

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")

ALLOWED_IMAGE = {"png", "jpg", "jpeg", "webp"}


def _serialize(user):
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


def _current_user():
    return User.query.get(session["user_id"])


@profile_bp.route("", methods=["GET"])
@login_required
def get_profile():
    user = _current_user()
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401
    return jsonify(_serialize(user)), 200


@profile_bp.route("", methods=["PATCH"])
@login_required
def update_profile():
    """Edit first/last name. Email and role are intentionally not editable here."""
    user = _current_user()
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    data = request.get_json(silent=True) or {}

    if "first_name" in data:
        first_name = (data.get("first_name") or "").strip()
        user.first_name = first_name or None
    if "last_name" in data:
        last_name = (data.get("last_name") or "").strip()
        user.last_name = last_name or None

    db.session.commit()
    return jsonify(_serialize(user)), 200


@profile_bp.route("/password", methods=["POST"])
@login_required
def change_password():
    """Reset password. Requires the current password to prevent hijacking an
    unattended session."""
    user = _current_user()
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not current_password or not new_password:
        return jsonify({"error": "Current and new password are required."}), 400

    if not check_password_hash(user.password_hash, current_password):
        return jsonify({"error": "Current password is incorrect."}), 403

    if len(new_password) < 8:
        return jsonify({"error": "New password must be at least 8 characters."}), 400

    if check_password_hash(user.password_hash, new_password):
        return jsonify({"error": "New password must be different from the current one."}), 400

    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return jsonify({"message": "Password updated."}), 200


@profile_bp.route("/avatar", methods=["POST"])
@login_required
def upload_avatar():
    user = _current_user()
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    if "avatar" not in request.files:
        return jsonify({"error": "No file provided."}), 400

    file = request.files["avatar"]
    if not file.filename:
        return jsonify({"error": "No file selected."}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_IMAGE:
        return jsonify({"error": "Only PNG, JPG, and WebP images are allowed."}), 400

    upload_dir = os.path.join(current_app.static_folder, "uploads", "avatars")
    os.makedirs(upload_dir, exist_ok=True)

    filename = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(upload_dir, filename))

    if user.avatar_filename:
        old_path = os.path.join(upload_dir, user.avatar_filename)
        if os.path.exists(old_path):
            os.remove(old_path)

    user.avatar_filename = filename
    db.session.commit()
    return jsonify(_serialize(user)), 200
