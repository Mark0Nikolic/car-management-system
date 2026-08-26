import enum
from datetime import datetime

from sqlalchemy import CheckConstraint

from extensions import db


def _enum_values(enum_cls):
    """Store an enum's human-readable .value strings in the DB column
    (e.g. "Super Admin") instead of the Python member name."""
    return [member.value for member in enum_cls]


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class RoleEnum(str, enum.Enum):
    SUPER_ADMIN = "Super Admin"
    ADMIN = "Admin"
    CUSTOMER = "Customer"
    MECHANIC = "Mechanic"
    DETAILER = "Detailer"


class VehicleStatusEnum(str, enum.Enum):
    IDLE = "Idle"
    IN_SERVICE = "In Service"


class OverallStatusEnum(str, enum.Enum):
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    READY_FOR_PICKUP = "Ready For Pickup"
    ARCHIVED = "Archived"


class MechanicalStatusEnum(str, enum.Enum):
    AWAITING_ASSIGNMENT = "Awaiting Assignment"
    ASSIGNED = "Assigned"
    DIAGNOSTICS = "Diagnostics"
    REPAIR_IN_PROGRESS = "Repair In Progress"
    WAITING_FOR_PARTS = "Waiting For Parts"
    COMPLETED = "Completed"


class CleaningStatusEnum(str, enum.Enum):
    AWAITING_ASSIGNMENT = "Awaiting Assignment"
    ASSIGNED = "Assigned"
    CLEANING_IN_PROGRESS = "Cleaning In Progress"
    DRYING = "Drying"
    COMPLETED = "Completed"


class LogTypeEnum(str, enum.Enum):
    MECHANICAL = "Mechanical"
    CLEANING = "Cleaning"


# ---------------------------------------------------------------------------
# Lookup tables (Super Admin / Admin-managed global configuration)
# ---------------------------------------------------------------------------

class Manufacturer(db.Model):
    __tablename__ = "manufacturers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    def __repr__(self):
        return f"<Manufacturer id={self.id} name={self.name!r}>"


class FuelType(db.Model):
    __tablename__ = "fuel_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    def __repr__(self):
        return f"<FuelType id={self.id} name={self.name!r}>"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    role = db.Column(
        db.Enum(RoleEnum, values_callable=_enum_values, name="role_enum"),
        nullable=False,
        default=RoleEnum.CUSTOMER,
    )
    avatar_filename = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    vehicles = db.relationship("Vehicle", back_populates="owner", lazy=True)

    tickets_as_customer = db.relationship(
        "ServiceTicket",
        foreign_keys="ServiceTicket.customer_id",
        back_populates="customer",
        lazy=True,
    )
    tickets_as_mechanic = db.relationship(
        "ServiceTicket",
        foreign_keys="ServiceTicket.mechanic_id",
        back_populates="mechanic",
        lazy=True,
    )
    tickets_as_detailer = db.relationship(
        "ServiceTicket",
        foreign_keys="ServiceTicket.detailer_id",
        back_populates="detailer",
        lazy=True,
    )

    work_logs = db.relationship("WorkLog", back_populates="author", lazy=True)

    def __repr__(self):
        return f"<User id={self.id} email={self.email!r} role={self.role}>"


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    plate = db.Column(db.String(20), unique=True, nullable=False, index=True)
    plate_country = db.Column(db.String(5), nullable=False, default="EU")
    make = db.Column(db.String(100), nullable=False)
    image_filename = db.Column(db.String(255), nullable=True)
    model = db.Column(db.String(100), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    fuel_type = db.Column(db.String(50), nullable=False)
    color = db.Column(db.String(50), nullable=False)

    status = db.Column(
        db.Enum(VehicleStatusEnum, values_callable=_enum_values, name="vehicle_status_enum"),
        nullable=False,
        default=VehicleStatusEnum.IDLE,
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    owner = db.relationship("User", back_populates="vehicles")
    tickets = db.relationship("ServiceTicket", back_populates="vehicle", lazy=True)

    def __repr__(self):
        return f"<Vehicle id={self.id} plate={self.plate!r} status={self.status}>"


class ServiceTicket(db.Model):
    __tablename__ = "service_tickets"
    __table_args__ = (
        CheckConstraint(
            "needs_mechanical = 1 OR needs_cleaning = 1",
            name="ck_ticket_requires_at_least_one_service",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False)
    mechanic_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    detailer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    needs_mechanical = db.Column(db.Boolean, nullable=False, default=False)
    needs_cleaning = db.Column(db.Boolean, nullable=False, default=False)

    overall_status = db.Column(
        db.Enum(OverallStatusEnum, values_callable=_enum_values, name="overall_status_enum"),
        nullable=False,
        default=OverallStatusEnum.PENDING,
    )
    # Null when the corresponding service was not requested for this ticket.
    mechanical_status = db.Column(
        db.Enum(MechanicalStatusEnum, values_callable=_enum_values, name="mechanical_status_enum"),
        nullable=True,
    )
    cleaning_status = db.Column(
        db.Enum(CleaningStatusEnum, values_callable=_enum_values, name="cleaning_status_enum"),
        nullable=True,
    )

    original_location = db.Column(db.String(255), nullable=False)
    current_location = db.Column(db.String(255), nullable=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    customer = db.relationship(
        "User", foreign_keys=[customer_id], back_populates="tickets_as_customer"
    )
    mechanic = db.relationship(
        "User", foreign_keys=[mechanic_id], back_populates="tickets_as_mechanic"
    )
    detailer = db.relationship(
        "User", foreign_keys=[detailer_id], back_populates="tickets_as_detailer"
    )
    vehicle = db.relationship("Vehicle", back_populates="tickets")

    work_logs = db.relationship(
        "WorkLog",
        back_populates="ticket",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True,
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.current_location is None:
            self.current_location = self.original_location
        if self.needs_mechanical and self.mechanical_status is None:
            self.mechanical_status = MechanicalStatusEnum.AWAITING_ASSIGNMENT
        if self.needs_cleaning and self.cleaning_status is None:
            self.cleaning_status = CleaningStatusEnum.AWAITING_ASSIGNMENT

    def refresh_overall_status(self):
        """Section 3, Step 5: once every requested service is Completed, the
        ticket becomes Ready For Pickup. Call after any status update.

        Symmetric on purpose: reverting a Completed sub-status must send the
        ticket back to In Progress, since close_ticket() checks only
        overall_status."""
        if self.overall_status == OverallStatusEnum.ARCHIVED:
            return

        mechanical_done = (
            not self.needs_mechanical
            or self.mechanical_status == MechanicalStatusEnum.COMPLETED
        )
        cleaning_done = (
            not self.needs_cleaning
            or self.cleaning_status == CleaningStatusEnum.COMPLETED
        )
        self.overall_status = (
            OverallStatusEnum.READY_FOR_PICKUP
            if mechanical_done and cleaning_done
            else OverallStatusEnum.IN_PROGRESS
        )

    def __repr__(self):
        return f"<ServiceTicket id={self.id} overall_status={self.overall_status}>"


class WorkLog(db.Model):
    __tablename__ = "work_logs"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(
        db.Integer, db.ForeignKey("service_tickets.id", ondelete="CASCADE"), nullable=False
    )
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    log_type = db.Column(
        db.Enum(LogTypeEnum, values_callable=_enum_values, name="log_type_enum"),
        nullable=False,
    )
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    ticket = db.relationship("ServiceTicket", back_populates="work_logs")
    author = db.relationship("User", back_populates="work_logs")

    def __repr__(self):
        return f"<WorkLog id={self.id} ticket_id={self.ticket_id} type={self.log_type}>"


class TimeEntry(db.Model):
    __tablename__ = "time_entries"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(
        db.Integer, db.ForeignKey("service_tickets.id", ondelete="CASCADE"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)

    ticket = db.relationship("ServiceTicket", backref=db.backref("time_entries", lazy=True))
    user = db.relationship("User", backref=db.backref("time_entries", lazy=True))

    @property
    def duration_seconds(self):
        if self.ended_at is None:
            return int((datetime.utcnow() - self.started_at).total_seconds())
        return int((self.ended_at - self.started_at).total_seconds())

    def __repr__(self):
        return f"<TimeEntry id={self.id} ticket_id={self.ticket_id}>"


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("notifications", lazy=True))
