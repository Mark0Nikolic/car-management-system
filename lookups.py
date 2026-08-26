from flask import Blueprint, jsonify, request

from auth import login_required, roles_required
from extensions import db
from models import FuelType, Manufacturer, RoleEnum, Vehicle

lookups_bp = Blueprint("lookups", __name__, url_prefix="/api")

ADMIN_ROLES = (RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value)


def _serialize(item):
    return {"id": item.id, "name": item.name}


def _list(model):
    items = model.query.order_by(model.name).all()
    return jsonify([_serialize(i) for i in items]), 200


def _create(model, data, label):
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": f"{label} name is required."}), 400
    if model.query.filter(db.func.lower(model.name) == name.lower()).first() is not None:
        return jsonify({"error": f"{label} '{name}' already exists."}), 409
    item = model(name=name)
    db.session.add(item)
    db.session.commit()
    return jsonify(_serialize(item)), 201


def _delete(model, item_id, label, vehicle_column):
    item = model.query.get_or_404(item_id)
    # Guard against orphaning existing vehicles that reference this value.
    in_use = Vehicle.query.filter(vehicle_column == item.name).first() is not None
    if in_use:
        return jsonify({"error": f"Cannot delete '{item.name}' — it is used by existing vehicles."}), 409
    db.session.delete(item)
    db.session.commit()
    return jsonify({"message": f"{label} deleted."}), 200


# -- Manufacturers --

@lookups_bp.route("/manufacturers", methods=["GET"])
@login_required
def list_manufacturers():
    return _list(Manufacturer)


@lookups_bp.route("/manufacturers", methods=["POST"])
@roles_required(*ADMIN_ROLES)
def create_manufacturer():
    return _create(Manufacturer, request.get_json(silent=True) or {}, "Manufacturer")


@lookups_bp.route("/manufacturers/<int:item_id>", methods=["DELETE"])
@roles_required(*ADMIN_ROLES)
def delete_manufacturer(item_id):
    return _delete(Manufacturer, item_id, "Manufacturer", Vehicle.make)


# -- Fuel types --

@lookups_bp.route("/fuel-types", methods=["GET"])
@login_required
def list_fuel_types():
    return _list(FuelType)


@lookups_bp.route("/fuel-types", methods=["POST"])
@roles_required(*ADMIN_ROLES)
def create_fuel_type():
    return _create(FuelType, request.get_json(silent=True) or {}, "Fuel type")


@lookups_bp.route("/fuel-types/<int:item_id>", methods=["DELETE"])
@roles_required(*ADMIN_ROLES)
def delete_fuel_type(item_id):
    return _delete(FuelType, item_id, "Fuel type", Vehicle.fuel_type)
