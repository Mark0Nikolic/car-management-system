import os
import uuid
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.utils import secure_filename

from auth import login_required, roles_required
from extensions import db
from models import FuelType, Manufacturer, RoleEnum, ServiceTicket, Vehicle, VehicleStatusEnum

vehicles_bp = Blueprint("vehicles", __name__, url_prefix="/api/vehicles")

MAX_COUNTRY_CODE_LEN = 5
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
UPLOAD_SUBDIR = os.path.join("uploads", "vehicles")

MIN_VEHICLE_YEAR = 1900


def _max_vehicle_year():
    # Next year, since model years go on sale ahead of the calendar year.
    return datetime.utcnow().year + 1


def _parse_year(raw):
    """Return (year, error). Every form sets `novalidate`, so the input's own
    min/max never fire -- this is the only range check that runs."""
    try:
        year = int(raw)
    except (TypeError, ValueError):
        return None, "Year must be a number."
    if year < MIN_VEHICLE_YEAR or year > _max_vehicle_year():
        return None, f"Year must be between {MIN_VEHICLE_YEAR} and {_max_vehicle_year()}."
    return year, None


def _allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def serialize_vehicle(vehicle):
    image_url = None
    if vehicle.image_filename:
        image_url = f"/static/{UPLOAD_SUBDIR}/{vehicle.image_filename}"
    return {
        "id": vehicle.id,
        "plate": vehicle.plate,
        "plate_country": vehicle.plate_country,
        "manufacturer": vehicle.make,
        "model": vehicle.model,
        "year": vehicle.year,
        "fuel_type": vehicle.fuel_type,
        "color": vehicle.color,
        "status": vehicle.status.value,
        "image_url": image_url,
        "created_at": vehicle.created_at.isoformat(),
    }


@vehicles_bp.route("", methods=["GET"])
@login_required
def list_vehicles():
    role = session.get("role")
    query = Vehicle.query

    if role == RoleEnum.CUSTOMER.value:
        query = query.filter_by(owner_id=session["user_id"])
    elif role not in (RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value):
        return jsonify({"error": "You do not have permission to view vehicles."}), 403

    vehicles = query.order_by(Vehicle.created_at.desc()).all()
    return jsonify([serialize_vehicle(v) for v in vehicles]), 200


@vehicles_bp.route("", methods=["POST"])
@roles_required(RoleEnum.CUSTOMER.value)
def create_vehicle():
    data = request.get_json(silent=True) or {}

    plate = (data.get("plate") or "").strip().upper()
    plate_country = (data.get("plate_country") or "").strip().upper()
    manufacturer = (data.get("manufacturer") or "").strip()
    model = (data.get("model") or "").strip()
    year = data.get("year")
    fuel_type = (data.get("fuel_type") or "").strip()
    color = (data.get("color") or "").strip()

    if not plate:
        return jsonify({"error": "Please enter the license plate number."}), 400
    if not manufacturer:
        return jsonify({"error": "Please select a manufacturer."}), 400
    if not model:
        return jsonify({"error": "Please enter the vehicle model."}), 400
    if not year:
        return jsonify({"error": "Please enter the year of manufacture."}), 400
    if not fuel_type:
        return jsonify({"error": "Please select a fuel type."}), 400
    if not color:
        return jsonify({"error": "Please enter the vehicle color."}), 400
    if not plate_country:
        return jsonify({"error": "Please select a country."}), 400

    if len(plate_country) > MAX_COUNTRY_CODE_LEN:
        return jsonify({"error": "Invalid country code."}), 400

    year, year_error = _parse_year(year)
    if year_error:
        return jsonify({"error": year_error}), 400

    if Manufacturer.query.filter(db.func.lower(Manufacturer.name) == manufacturer.lower()).first() is None:
        return jsonify({"error": f"Unknown manufacturer '{manufacturer}'."}), 400
    if FuelType.query.filter(db.func.lower(FuelType.name) == fuel_type.lower()).first() is None:
        return jsonify({"error": f"Unknown fuel type '{fuel_type}'."}), 400

    if Vehicle.query.filter_by(plate=plate).first() is not None:
        return jsonify({"error": "A vehicle with this plate is already registered."}), 409

    vehicle = Vehicle(
        owner_id=session["user_id"],
        plate=plate,
        plate_country=plate_country,
        make=manufacturer,
        model=model,
        year=year,
        fuel_type=fuel_type,
        color=color,
        status=VehicleStatusEnum.IDLE,
    )
    db.session.add(vehicle)
    db.session.commit()

    return jsonify(serialize_vehicle(vehicle)), 201


@vehicles_bp.route("/<int:vehicle_id>", methods=["PATCH"])
@login_required
def update_vehicle(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if vehicle is None:
        return jsonify({"error": "Vehicle not found."}), 404
    if vehicle.owner_id != session["user_id"]:
        return jsonify({"error": "You can only edit your own vehicles."}), 403
    if vehicle.status == VehicleStatusEnum.IN_SERVICE:
        return jsonify({"error": "Cannot edit a vehicle that is currently in service."}), 409

    data = request.get_json(silent=True) or {}

    plate = (data.get("plate") or "").strip().upper()
    plate_country = (data.get("plate_country") or "").strip().upper()
    manufacturer = (data.get("manufacturer") or "").strip()
    model = (data.get("model") or "").strip()
    year = data.get("year")
    fuel_type = (data.get("fuel_type") or "").strip()
    color = (data.get("color") or "").strip()

    if not plate:
        return jsonify({"error": "Please enter the license plate number."}), 400
    if not manufacturer:
        return jsonify({"error": "Please select a manufacturer."}), 400
    if not model:
        return jsonify({"error": "Please enter the vehicle model."}), 400
    if not year:
        return jsonify({"error": "Please enter the year of manufacture."}), 400
    if not fuel_type:
        return jsonify({"error": "Please select a fuel type."}), 400
    if not color:
        return jsonify({"error": "Please enter the vehicle color."}), 400

    year, year_error = _parse_year(year)
    if year_error:
        return jsonify({"error": year_error}), 400

    if Manufacturer.query.filter(db.func.lower(Manufacturer.name) == manufacturer.lower()).first() is None:
        return jsonify({"error": f"Unknown manufacturer '{manufacturer}'."}), 400
    if FuelType.query.filter(db.func.lower(FuelType.name) == fuel_type.lower()).first() is None:
        return jsonify({"error": f"Unknown fuel type '{fuel_type}'."}), 400

    if plate != vehicle.plate and Vehicle.query.filter_by(plate=plate).first() is not None:
        return jsonify({"error": "A vehicle with this plate is already registered."}), 409

    vehicle.plate = plate
    vehicle.plate_country = plate_country or vehicle.plate_country
    vehicle.make = manufacturer
    vehicle.model = model
    vehicle.year = year
    vehicle.fuel_type = fuel_type
    vehicle.color = color
    db.session.commit()

    return jsonify(serialize_vehicle(vehicle)), 200


@vehicles_bp.route("/<int:vehicle_id>", methods=["DELETE"])
@login_required
def delete_vehicle(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if vehicle is None:
        return jsonify({"error": "Vehicle not found."}), 404
    if vehicle.owner_id != session["user_id"]:
        return jsonify({"error": "You can only delete your own vehicles."}), 403
    if vehicle.status == VehicleStatusEnum.IN_SERVICE:
        return jsonify({"error": "Cannot delete a vehicle that is currently in service."}), 409

    db.session.delete(vehicle)
    db.session.commit()
    return jsonify({"message": "Vehicle deleted."}), 200


@vehicles_bp.route("/<int:vehicle_id>/image", methods=["POST"])
@login_required
def upload_vehicle_image(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if vehicle is None:
        return jsonify({"error": "Vehicle not found."}), 404
    if vehicle.owner_id != session["user_id"]:
        return jsonify({"error": "You can only upload images for your own vehicles."}), 403

    if "image" not in request.files:
        return jsonify({"error": "No image file provided."}), 400

    file = request.files["image"]
    if file.filename == "" or not _allowed_image(file.filename):
        return jsonify({"error": "Please upload a PNG, JPG, or WebP image."}), 400

    ext = file.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_dir = os.path.join(current_app.static_folder, UPLOAD_SUBDIR)
    os.makedirs(upload_dir, exist_ok=True)

    if vehicle.image_filename:
        old_path = os.path.join(upload_dir, vehicle.image_filename)
        if os.path.exists(old_path):
            os.remove(old_path)

    file.save(os.path.join(upload_dir, filename))
    vehicle.image_filename = filename
    db.session.commit()

    return jsonify(serialize_vehicle(vehicle)), 200


@vehicles_bp.route("/<int:vehicle_id>/history", methods=["GET"])
@login_required
def vehicle_history(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if vehicle is None:
        return jsonify({"error": "Vehicle not found."}), 404

    role = session.get("role")
    if role == RoleEnum.CUSTOMER.value and vehicle.owner_id != session["user_id"]:
        return jsonify({"error": "You can only view history of your own vehicles."}), 403

    tickets = (
        ServiceTicket.query
        .filter_by(vehicle_id=vehicle_id)
        .order_by(ServiceTicket.created_at.desc())
        .all()
    )
    history = []
    for t in tickets:
        history.append({
            "id": t.id,
            "services": [
                s for s in [
                    t.needs_mechanical and "Mechanical",
                    t.needs_cleaning and "Cleaning",
                ] if s
            ],
            "status": t.overall_status.value,
            "mechanical_status": t.mechanical_status.value if t.mechanical_status else None,
            "cleaning_status": t.cleaning_status.value if t.cleaning_status else None,
            "created_at": t.created_at.isoformat(),
            "updated_at": t.updated_at.isoformat(),
        })
    return jsonify(history), 200
