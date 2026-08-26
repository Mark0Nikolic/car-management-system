from flask import Blueprint, jsonify, session

from auth import login_required
from extensions import db
from models import Notification

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


def create_notification(user_id, message, link=None):
    n = Notification(user_id=user_id, message=message, link=link)
    db.session.add(n)
    return n


@notifications_bp.route("", methods=["GET"])
@login_required
def list_notifications():
    notifs = (
        Notification.query
        .filter_by(user_id=session["user_id"])
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )
    return jsonify([
        {
            "id": n.id,
            "message": n.message,
            "link": n.link,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in notifs
    ]), 200


@notifications_bp.route("/read", methods=["POST"])
@login_required
def mark_all_read():
    Notification.query.filter_by(
        user_id=session["user_id"], is_read=False
    ).update({"is_read": True})
    db.session.commit()
    return jsonify({"message": "All notifications marked as read."}), 200


@notifications_bp.route("/unread-count", methods=["GET"])
@login_required
def unread_count():
    count = Notification.query.filter_by(
        user_id=session["user_id"], is_read=False
    ).count()
    return jsonify({"count": count}), 200
