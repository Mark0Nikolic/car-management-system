from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request, session
from sqlalchemy import func

from auth import login_required, roles_required
from extensions import db
from models import (
    CleaningStatusEnum,
    LogTypeEnum,
    MechanicalStatusEnum,
    Notification,
    OverallStatusEnum,
    RoleEnum,
    ServiceTicket,
    TimeEntry,
    User,
    Vehicle,
    VehicleStatusEnum,
    WorkLog,
)
from notifications import create_notification

tickets_bp = Blueprint("tickets", __name__, url_prefix="/api/tickets")

WASH_BAY_LOCATION = "Wash Bay"


def serialize_ticket(ticket, include_logs=True):
    data = {
        "id": ticket.id,
        "vehicle": {
            "id": ticket.vehicle.id,
            "plate": ticket.vehicle.plate,
            "manufacturer": ticket.vehicle.make,
            "model": ticket.vehicle.model,
        },
        "customer": {"id": ticket.customer.id, "email": ticket.customer.email},
        "mechanic": (
            {"id": ticket.mechanic.id, "email": ticket.mechanic.email}
            if ticket.mechanic
            else None
        ),
        "detailer": (
            {"id": ticket.detailer.id, "email": ticket.detailer.email}
            if ticket.detailer
            else None
        ),
        "needs_mechanical": ticket.needs_mechanical,
        "needs_cleaning": ticket.needs_cleaning,
        "overall_status": ticket.overall_status.value,
        "mechanical_status": ticket.mechanical_status.value if ticket.mechanical_status else None,
        "cleaning_status": ticket.cleaning_status.value if ticket.cleaning_status else None,
        "original_location": ticket.original_location,
        "current_location": ticket.current_location,
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
    }
    if include_logs:
        data["work_logs"] = [
            {
                "id": log.id,
                "author_email": log.author.email,
                "log_type": log.log_type.value,
                "text": log.text,
                "created_at": log.created_at.isoformat(),
            }
            for log in sorted(ticket.work_logs, key=lambda log: log.created_at)
        ]
        data["time_entries"] = [
            {
                "id": te.id,
                "user_email": te.user.email,
                "started_at": te.started_at.isoformat(),
                "ended_at": te.ended_at.isoformat() if te.ended_at else None,
                "duration_seconds": te.duration_seconds,
            }
            for te in sorted(ticket.time_entries, key=lambda te: te.started_at)
        ]
    return data


def _can_view_ticket(ticket, user_id, role):
    if role in (RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value):
        return True
    if role == RoleEnum.CUSTOMER.value:
        return ticket.customer_id == user_id
    if role == RoleEnum.MECHANIC.value:
        return ticket.mechanic_id == user_id
    if role == RoleEnum.DETAILER.value:
        return ticket.detailer_id == user_id
    return False


def _log_work(ticket, author_id, log_type, text):
    if text:
        db.session.add(
            WorkLog(ticket_id=ticket.id, author_id=author_id, log_type=log_type, text=text)
        )


@tickets_bp.route("", methods=["GET"])
@login_required
def list_tickets():
    role = session.get("role")
    user_id = session["user_id"]
    query = ServiceTicket.query

    if role == RoleEnum.CUSTOMER.value:
        query = query.filter_by(customer_id=user_id)
    elif role == RoleEnum.MECHANIC.value:
        query = query.filter_by(mechanic_id=user_id)
    elif role == RoleEnum.DETAILER.value:
        query = query.filter_by(detailer_id=user_id)
    elif role not in (RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value):
        return jsonify({"error": "You do not have permission to view tickets."}), 403

    if request.args.get("include_archived") != "1":
        query = query.filter(ServiceTicket.overall_status != OverallStatusEnum.ARCHIVED)

    tickets = query.order_by(ServiceTicket.created_at.desc()).all()
    return jsonify([serialize_ticket(t, include_logs=False) for t in tickets]), 200


@tickets_bp.route("/staff", methods=["GET"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def list_staff():
    """Mechanic/Detailer roster for populating dispatch-board assignment dropdowns."""
    role_filter = request.args.get("role")
    if role_filter not in (RoleEnum.MECHANIC.value, RoleEnum.DETAILER.value):
        return jsonify({"error": "role must be Mechanic or Detailer."}), 400

    staff = (
        User.query.filter_by(role=RoleEnum(role_filter), is_active=True)
        .order_by(User.email)
        .all()
    )
    return jsonify([{"id": u.id, "email": u.email} for u in staff]), 200


@tickets_bp.route("/<int:ticket_id>", methods=["GET"])
@login_required
def get_ticket(ticket_id):
    ticket = ServiceTicket.query.get_or_404(ticket_id)
    if not _can_view_ticket(ticket, session["user_id"], session.get("role")):
        return jsonify({"error": "You do not have permission to view this ticket."}), 403
    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("", methods=["POST"])
@roles_required(RoleEnum.CUSTOMER.value)
def create_ticket():
    """Section 3, Step 1 (Intake)."""
    data = request.get_json(silent=True) or {}

    vehicle_id = data.get("vehicle_id")
    needs_mechanical = bool(data.get("needs_mechanical"))
    needs_cleaning = bool(data.get("needs_cleaning"))
    original_location = (data.get("original_location") or "").strip()

    if not vehicle_id or not original_location:
        return jsonify({"error": "vehicle_id and original_location are required."}), 400

    if not needs_mechanical and not needs_cleaning:
        return jsonify({"error": "Select at least one service: mechanical, cleaning, or both."}), 400

    vehicle = Vehicle.query.get(vehicle_id)
    if vehicle is None or vehicle.owner_id != session["user_id"]:
        return jsonify({"error": "Vehicle not found."}), 404

    if vehicle.status != VehicleStatusEnum.IDLE:
        return jsonify({"error": "This vehicle already has an active service ticket."}), 409

    ticket = ServiceTicket(
        customer_id=session["user_id"],
        vehicle_id=vehicle.id,
        needs_mechanical=needs_mechanical,
        needs_cleaning=needs_cleaning,
        original_location=original_location,
        overall_status=OverallStatusEnum.PENDING,
    )
    vehicle.status = VehicleStatusEnum.IN_SERVICE

    db.session.add(ticket)
    db.session.flush()

    admins = User.query.filter(
        User.role.in_([RoleEnum.ADMIN, RoleEnum.SUPER_ADMIN]), User.is_active == True
    ).all()
    for admin in admins:
        create_notification(
            admin.id,
            f"New ticket #{ticket.id} for {vehicle.plate} needs dispatch.",
            f"/tickets/{ticket.id}",
        )

    db.session.commit()
    return jsonify(serialize_ticket(ticket)), 201


@tickets_bp.route("/<int:ticket_id>/assign", methods=["PATCH"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def assign_ticket(ticket_id):
    """Section 3, Step 2 (Dispatch). Accepts mechanic_id and/or detailer_id."""
    ticket = ServiceTicket.query.get_or_404(ticket_id)

    if ticket.overall_status == OverallStatusEnum.ARCHIVED:
        return jsonify({"error": "This ticket has been closed."}), 409

    data = request.get_json(silent=True) or {}
    mechanic_id = data.get("mechanic_id")
    detailer_id = data.get("detailer_id")

    if mechanic_id is None and detailer_id is None:
        return jsonify({"error": "Provide mechanic_id and/or detailer_id."}), 400

    if mechanic_id is not None:
        if not ticket.needs_mechanical:
            return jsonify({"error": "This ticket did not request mechanical service."}), 400
        mechanic = User.query.get(mechanic_id)
        if mechanic is None or mechanic.role != RoleEnum.MECHANIC:
            return jsonify({"error": "mechanic_id must reference a Mechanic."}), 400
        ticket.mechanic_id = mechanic.id
        ticket.mechanical_status = MechanicalStatusEnum.ASSIGNED
        create_notification(
            mechanic.id,
            f"You've been assigned to ticket #{ticket.id} ({ticket.vehicle.plate}).",
            f"/tickets/{ticket.id}",
        )

    if detailer_id is not None:
        if not ticket.needs_cleaning:
            return jsonify({"error": "This ticket did not request cleaning service."}), 400
        detailer = User.query.get(detailer_id)
        if detailer is None or detailer.role != RoleEnum.DETAILER:
            return jsonify({"error": "detailer_id must reference a Detailer."}), 400
        ticket.detailer_id = detailer.id
        ticket.cleaning_status = CleaningStatusEnum.ASSIGNED
        create_notification(
            detailer.id,
            f"You've been assigned to ticket #{ticket.id} ({ticket.vehicle.plate}).",
            f"/tickets/{ticket.id}",
        )

    if ticket.overall_status == OverallStatusEnum.PENDING:
        ticket.overall_status = OverallStatusEnum.IN_PROGRESS

    create_notification(
        ticket.customer_id,
        f"Ticket #{ticket.id} has been updated — staff assigned.",
        f"/tickets/{ticket.id}",
    )

    db.session.commit()
    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("/<int:ticket_id>/mechanical", methods=["PATCH"])
@roles_required(RoleEnum.MECHANIC.value, RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def update_mechanical(ticket_id):
    """Section 3, Step 3. Mechanic updates status/location and optionally logs work.
    Admin/Super Admin may call this too, to override erroneous entries."""
    ticket = ServiceTicket.query.get_or_404(ticket_id)
    role = session.get("role")
    user_id = session["user_id"]

    if role == RoleEnum.MECHANIC.value and ticket.mechanic_id != user_id:
        return jsonify({"error": "This ticket is not assigned to you."}), 403

    if ticket.overall_status == OverallStatusEnum.ARCHIVED:
        return jsonify({"error": "This ticket has been closed."}), 409

    if not ticket.needs_mechanical:
        return jsonify({"error": "This ticket did not request mechanical service."}), 400

    data = request.get_json(silent=True) or {}
    status_value = data.get("status")
    location = (data.get("location") or "").strip()
    note = (data.get("note") or "").strip()

    if not status_value and not location and not note:
        return jsonify({"error": "Provide a status update, a location update, or a work log note."}), 400

    new_status = None
    if status_value:
        try:
            new_status = MechanicalStatusEnum(status_value)
        except ValueError:
            return jsonify({"error": "Invalid mechanical status."}), 400

    if location:
        ticket.current_location = location

    if new_status == MechanicalStatusEnum.COMPLETED:
        ticket.current_location = (
            WASH_BAY_LOCATION if ticket.needs_cleaning else ticket.original_location
        )

    if new_status is not None:
        ticket.mechanical_status = new_status

    _log_work(ticket, user_id, LogTypeEnum.MECHANICAL, note)

    ticket.refresh_overall_status()
    db.session.commit()

    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("/<int:ticket_id>/cleaning", methods=["PATCH"])
@roles_required(RoleEnum.DETAILER.value, RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def update_cleaning(ticket_id):
    """Section 3, Step 4. Detailer updates status/location and optionally logs work."""
    ticket = ServiceTicket.query.get_or_404(ticket_id)
    role = session.get("role")
    user_id = session["user_id"]

    if role == RoleEnum.DETAILER.value and ticket.detailer_id != user_id:
        return jsonify({"error": "This ticket is not assigned to you."}), 403

    if ticket.overall_status == OverallStatusEnum.ARCHIVED:
        return jsonify({"error": "This ticket has been closed."}), 409

    if not ticket.needs_cleaning:
        return jsonify({"error": "This ticket did not request cleaning service."}), 400

    data = request.get_json(silent=True) or {}
    status_value = data.get("status")
    location = (data.get("location") or "").strip()
    note = (data.get("note") or "").strip()

    if not status_value and not location and not note:
        return jsonify({"error": "Provide a status update, a location update, or a work log note."}), 400

    new_status = None
    if status_value:
        try:
            new_status = CleaningStatusEnum(status_value)
        except ValueError:
            return jsonify({"error": "Invalid cleaning status."}), 400

    if location:
        ticket.current_location = location

    if new_status == CleaningStatusEnum.COMPLETED:
        ticket.current_location = ticket.original_location

    if new_status is not None:
        ticket.cleaning_status = new_status

    _log_work(ticket, user_id, LogTypeEnum.CLEANING, note)

    ticket.refresh_overall_status()
    db.session.commit()

    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("/<int:ticket_id>/close", methods=["POST"])
@roles_required(RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)
def close_ticket(ticket_id):
    """Section 3, Step 5 (Resolution)."""
    ticket = ServiceTicket.query.get_or_404(ticket_id)

    if ticket.overall_status != OverallStatusEnum.READY_FOR_PICKUP:
        return jsonify({"error": "Only tickets that are Ready For Pickup can be closed."}), 409

    ticket.overall_status = OverallStatusEnum.ARCHIVED
    ticket.vehicle.status = VehicleStatusEnum.IDLE

    create_notification(
        ticket.customer_id,
        f"Ticket #{ticket.id} is closed — your vehicle is ready for pickup.",
        f"/tickets/{ticket.id}",
    )

    db.session.commit()
    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("/<int:ticket_id>/clock-in", methods=["POST"])
@roles_required(RoleEnum.MECHANIC.value, RoleEnum.DETAILER.value)
def clock_in(ticket_id):
    ticket = ServiceTicket.query.get_or_404(ticket_id)
    user_id = session["user_id"]
    role = session.get("role")

    if role == RoleEnum.MECHANIC.value and ticket.mechanic_id != user_id:
        return jsonify({"error": "This ticket is not assigned to you."}), 403
    if role == RoleEnum.DETAILER.value and ticket.detailer_id != user_id:
        return jsonify({"error": "This ticket is not assigned to you."}), 403

    active = TimeEntry.query.filter_by(
        ticket_id=ticket_id, user_id=user_id, ended_at=None
    ).first()
    if active:
        return jsonify({"error": "You already have an active clock-in for this ticket."}), 409

    entry = TimeEntry(ticket_id=ticket_id, user_id=user_id)
    db.session.add(entry)
    db.session.commit()

    return jsonify(serialize_ticket(ticket)), 200


@tickets_bp.route("/my-stats", methods=["GET"])
@login_required
def my_stats():
    user_id = session["user_id"]
    role = session.get("role")

    if role == RoleEnum.MECHANIC.value:
        base = ServiceTicket.query.filter_by(mechanic_id=user_id)
    elif role == RoleEnum.DETAILER.value:
        base = ServiceTicket.query.filter_by(detailer_id=user_id)
    elif role == RoleEnum.CUSTOMER.value:
        base = ServiceTicket.query.filter_by(customer_id=user_id)
    else:
        base = ServiceTicket.query

    total_assigned = base.count()
    completed = base.filter_by(overall_status=OverallStatusEnum.ARCHIVED).count()
    in_progress = base.filter_by(overall_status=OverallStatusEnum.IN_PROGRESS).count()
    pending = base.filter_by(overall_status=OverallStatusEnum.PENDING).count()
    ready = base.filter_by(overall_status=OverallStatusEnum.READY_FOR_PICKUP).count()

    now = datetime.utcnow()
    week_start = now - timedelta(days=now.weekday())
    week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    completed_this_week = base.filter(
        ServiceTicket.overall_status == OverallStatusEnum.ARCHIVED,
        ServiceTicket.updated_at >= week_start,
    ).count()
    completed_this_month = base.filter(
        ServiceTicket.overall_status == OverallStatusEnum.ARCHIVED,
        ServiceTicket.updated_at >= month_start,
    ).count()

    total_seconds = 0
    today_seconds = 0
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    per_ticket = {}
    entries = TimeEntry.query.filter_by(user_id=user_id).all()
    for te in entries:
        dur = te.duration_seconds
        total_seconds += dur
        if te.started_at >= today_start:
            today_seconds += dur
        per_ticket[te.ticket_id] = per_ticket.get(te.ticket_id, 0) + dur

    avg_seconds = 0
    if per_ticket:
        avg_seconds = sum(per_ticket.values()) / len(per_ticket)

    return jsonify({
        "total_assigned": total_assigned,
        "completed": completed,
        "in_progress": in_progress,
        "pending": pending,
        "ready": ready,
        "completed_this_week": completed_this_week,
        "completed_this_month": completed_this_month,
        "total_hours_logged": round(total_seconds / 3600, 1),
        "hours_today": round(today_seconds / 3600, 1),
        "avg_time_per_job": round(avg_seconds / 60, 1),
    }), 200


@tickets_bp.route("/recent-activity", methods=["GET"])
@login_required
def recent_activity():
    user_id = session["user_id"]
    role = session.get("role")

    if role == RoleEnum.MECHANIC.value:
        ticket_ids = [t.id for t in ServiceTicket.query.filter_by(mechanic_id=user_id).all()]
    elif role == RoleEnum.DETAILER.value:
        ticket_ids = [t.id for t in ServiceTicket.query.filter_by(detailer_id=user_id).all()]
    elif role == RoleEnum.CUSTOMER.value:
        ticket_ids = [t.id for t in ServiceTicket.query.filter_by(customer_id=user_id).all()]
    else:
        ticket_ids = [t.id for t in ServiceTicket.query.all()]

    if not ticket_ids:
        return jsonify([]), 200

    logs = (
        WorkLog.query
        .filter(WorkLog.ticket_id.in_(ticket_ids))
        .order_by(WorkLog.created_at.desc())
        .limit(20)
        .all()
    )

    items = []
    for log in logs:
        items.append({
            "type": "work_log",
            "ticket_id": log.ticket_id,
            "vehicle_plate": log.ticket.vehicle.plate,
            "author": log.author.email,
            "log_type": log.log_type.value,
            "text": log.text,
            "created_at": log.created_at.isoformat(),
        })

    notifs = (
        Notification.query
        .filter_by(user_id=user_id)
        .order_by(Notification.created_at.desc())
        .limit(15)
        .all()
    )
    for n in notifs:
        items.append({
            "type": "notification",
            "message": n.message,
            "link": n.link,
            "created_at": n.created_at.isoformat(),
        })

    items.sort(key=lambda x: x["created_at"], reverse=True)

    return jsonify(items[:20]), 200


@tickets_bp.route("/<int:ticket_id>/clock-out", methods=["POST"])
@roles_required(RoleEnum.MECHANIC.value, RoleEnum.DETAILER.value)
def clock_out(ticket_id):
    ticket = ServiceTicket.query.get_or_404(ticket_id)
    user_id = session["user_id"]

    active = TimeEntry.query.filter_by(
        ticket_id=ticket_id, user_id=user_id, ended_at=None
    ).first()
    if not active:
        return jsonify({"error": "No active clock-in found."}), 404

    active.ended_at = datetime.utcnow()
    db.session.commit()

    return jsonify(serialize_ticket(ticket)), 200
