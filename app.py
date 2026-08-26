import getpass

from flask import Flask
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash
from flasgger import Swagger

from config import Config
from extensions import db

migrate = Migrate()
    

def _build_swagger_spec(app):
    paths = {}
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static" or rule.rule.startswith("/apidocs"):
            continue
        if not rule.rule.startswith("/api/"):
            continue
        path = rule.rule
        for arg in rule.arguments:
            path = path.replace(f"<int:{arg}>", f"{{{arg}}}")
            path = path.replace(f"<{arg}>", f"{{{arg}}}")
        view_func = app.view_functions.get(rule.endpoint)
        summary = rule.endpoint.replace("_", " ").replace(".", " — ").title()
        doc = (view_func.__doc__ or "").strip().split("\n")[0] if view_func else ""
        tag = rule.rule.split("/")[2] if len(rule.rule.split("/")) > 2 else "other"
        for method in sorted(rule.methods & {"GET", "POST", "PUT", "PATCH", "DELETE"}):
            entry = {"summary": summary, "tags": [tag]}
            if doc:
                entry["description"] = doc
            params = []
            for arg in rule.arguments:
                params.append({"name": arg, "in": "path", "type": "integer", "required": True})
            if params:
                entry["parameters"] = params
            entry["responses"] = {"200": {"description": "Success"}}
            paths.setdefault(path, {})[method.lower()] = entry
    return {
        "swagger": "2.0",
        "info": {"title": "AutoCare API", "version": "1.0"},
        "basePath": "/",
        "paths": paths,
    }


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)

    import models  # noqa: F401  registers models with SQLAlchemy's metadata

    from auth import auth_bp
    from lookups import lookups_bp
    from notifications import notifications_bp
    from profile import profile_bp
    from tickets import tickets_bp
    from vehicles import vehicles_bp
    from views import views_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(lookups_bp)
    app.register_blueprint(vehicles_bp)
    app.register_blueprint(tickets_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(views_bp)

    Swagger(app, template=_build_swagger_spec(app))

    register_cli(app)

    return app


def register_cli(app):
    @app.cli.command("create-super-admin")
    def create_super_admin():
        """Bootstrap the very first Super Admin account (staff accounts can
        only be created via /api/auth/staff by an existing Admin/Super
        Admin, so the first one has to be seeded from the CLI)."""
        from models import RoleEnum, User

        email = input("Email: ").strip().lower()
        password = getpass.getpass("Password: ")

        if not email or not password:
            print("Email and password are required.")
            return

        if User.query.filter_by(email=email).first() is not None:
            print(f"A user with email {email!r} already exists.")
            return

        user = User(
            email=email,
            password_hash=generate_password_hash(password),
            role=RoleEnum.SUPER_ADMIN,
        )
        db.session.add(user)
        db.session.commit()
        print(f"Super Admin {email!r} created.")

    @app.cli.command("seed-lookups")
    def seed_lookups():
        """Populate the initial manufacturer and fuel-type lists. Safe to
        re-run: existing entries are skipped."""
        from models import FuelType, Manufacturer

        manufacturers = [
            "Audi", "BMW", "Citroën", "Dacia", "Fiat", "Ford", "Honda",
            "Hyundai", "Kia", "Mazda", "Mercedes-Benz", "Nissan", "Opel",
            "Peugeot", "Renault", "Škoda", "Toyota", "Volkswagen", "Volvo",
        ]
        fuel_types = ["Petrol", "Diesel", "Electric", "Hybrid", "LPG", "CNG"]

        added = 0
        for name in manufacturers:
            if Manufacturer.query.filter_by(name=name).first() is None:
                db.session.add(Manufacturer(name=name))
                added += 1
        for name in fuel_types:
            if FuelType.query.filter_by(name=name).first() is None:
                db.session.add(FuelType(name=name))
                added += 1
        db.session.commit()
        print(f"Seed complete. Added {added} new lookup entries.")


    @app.cli.command("seed-demo")
    def seed_demo():
        """Populate demo users (one per role), vehicles, and service tickets
        in various lifecycle stages. Safe to re-run: existing rows are kept."""
        from models import (
            CleaningStatusEnum, FuelType, Manufacturer, MechanicalStatusEnum,
            Notification, OverallStatusEnum, RoleEnum, ServiceTicket, User,
            Vehicle, VehicleStatusEnum,
        )

        for name in ["Audi", "BMW", "Ford", "Toyota", "Volkswagen"]:
            if Manufacturer.query.filter_by(name=name).first() is None:
                db.session.add(Manufacturer(name=name))
        for name in ["Petrol", "Diesel", "Electric", "Hybrid"]:
            if FuelType.query.filter_by(name=name).first() is None:
                db.session.add(FuelType(name=name))
        db.session.flush()

        pw = generate_password_hash("password")
        accounts = [
            ("superadmin@autocare.local", RoleEnum.SUPER_ADMIN, "Marko", "Petrovic"),
            ("admin@autocare.local", RoleEnum.ADMIN, "Ana", "Jovanovic"),
            ("customer@autocare.local", RoleEnum.CUSTOMER, "Nikola", "Kovacevic"),
            ("customer2@autocare.local", RoleEnum.CUSTOMER, "Jelena", "Markovic"),
            ("mechanic@autocare.local", RoleEnum.MECHANIC, "Dragan", "Novakovic"),
            ("detailer@autocare.local", RoleEnum.DETAILER, "Stefan", "Miletic"),
        ]
        users = {}
        for email, role, first, last in accounts:
            u = User.query.filter_by(email=email).first()
            if u is None:
                u = User(email=email, password_hash=pw, role=role,
                         first_name=first, last_name=last)
                db.session.add(u)
                db.session.flush()
            users[email] = u

        customer = users["customer@autocare.local"]
        customer2 = users["customer2@autocare.local"]

        vehicles_data = [
            (customer, "PG-AB-123", "MNE", "BMW", "320d", 2019, "Diesel", "Black"),
            (customer, "PG-CD-456", "MNE", "Toyota", "Corolla", 2021, "Hybrid", "White"),
            (customer, "NK-EF-789", "MNE", "Volkswagen", "Golf", 2020, "Petrol", "Silver"),
            (customer2, "BD-GH-012", "MNE", "Audi", "A4", 2022, "Diesel", "Gray"),
            (customer, "PG-JK-321", "MNE", "Ford", "Focus", 2018, "Petrol", "Blue"),
            (customer2, "NK-LM-654", "MNE", "BMW", "X3", 2023, "Diesel", "White"),
            (customer, "PG-NP-987", "MNE", "Toyota", "Yaris", 2020, "Hybrid", "Red"),
            (customer2, "BD-QR-111", "MNE", "Volkswagen", "Polo", 2019, "Petrol", "Black"),
            (customer2, "NK-ST-222", "MNE", "Audi", "Q5", 2021, "Diesel", "Gray"),
        ]
        vehs = []
        for owner, plate, country, make, model, year, fuel, color in vehicles_data:
            v = Vehicle.query.filter_by(plate=plate).first()
            if v is None:
                v = Vehicle(owner_id=owner.id, plate=plate, plate_country=country,
                            make=make, model=model, year=year,
                            fuel_type=fuel, color=color)
                db.session.add(v)
                db.session.flush()
            vehs.append(v)

        if ServiceTicket.query.count() == 0:
            mechanic = users["mechanic@autocare.local"]
            detailer = users["detailer@autocare.local"]

            t1 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[0].id,
                               needs_mechanical=True, needs_cleaning=True,
                               original_location="Parking A3")
            vehs[0].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t1)

            t2 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[1].id,
                               needs_mechanical=True, needs_cleaning=False,
                               original_location="Parking B1")
            t2.mechanic_id = mechanic.id
            t2.overall_status = OverallStatusEnum.IN_PROGRESS
            t2.mechanical_status = MechanicalStatusEnum.REPAIR_IN_PROGRESS
            t2.current_location = "Bay 2"
            vehs[1].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t2)

            t3 = ServiceTicket(customer_id=customer2.id, vehicle_id=vehs[3].id,
                               needs_mechanical=False, needs_cleaning=True,
                               original_location="Parking C2")
            t3.detailer_id = detailer.id
            t3.overall_status = OverallStatusEnum.READY_FOR_PICKUP
            t3.cleaning_status = CleaningStatusEnum.COMPLETED
            t3.current_location = "Parking C2"
            db.session.add(t3)

            t4 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[2].id,
                               needs_mechanical=True, needs_cleaning=True,
                               original_location="Parking D5")
            t4.mechanic_id = mechanic.id
            t4.detailer_id = detailer.id
            t4.overall_status = OverallStatusEnum.IN_PROGRESS
            t4.mechanical_status = MechanicalStatusEnum.COMPLETED
            t4.cleaning_status = CleaningStatusEnum.CLEANING_IN_PROGRESS
            t4.current_location = "Wash Bay"
            vehs[2].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t4)

            t5 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[4].id,
                               needs_mechanical=True, needs_cleaning=False,
                               original_location="Parking E1")
            t5.mechanic_id = mechanic.id
            t5.overall_status = OverallStatusEnum.IN_PROGRESS
            t5.mechanical_status = MechanicalStatusEnum.DIAGNOSTICS
            t5.current_location = "Bay 5"
            vehs[4].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t5)

            t6 = ServiceTicket(customer_id=customer2.id, vehicle_id=vehs[5].id,
                               needs_mechanical=False, needs_cleaning=True,
                               original_location="Parking F3")
            t6.detailer_id = detailer.id
            t6.overall_status = OverallStatusEnum.IN_PROGRESS
            t6.cleaning_status = CleaningStatusEnum.DRYING
            t6.current_location = "Wash Bay"
            vehs[5].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t6)

            t7 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[6].id,
                               needs_mechanical=True, needs_cleaning=True,
                               original_location="Parking G2")
            t7.mechanic_id = mechanic.id
            t7.overall_status = OverallStatusEnum.IN_PROGRESS
            t7.mechanical_status = MechanicalStatusEnum.WAITING_FOR_PARTS
            t7.current_location = "Bay 3"
            vehs[6].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t7)

            t8 = ServiceTicket(customer_id=customer2.id, vehicle_id=vehs[7].id,
                               needs_mechanical=True, needs_cleaning=True,
                               original_location="Parking H1")
            vehs[7].status = VehicleStatusEnum.IN_SERVICE
            db.session.add(t8)

            t9 = ServiceTicket(customer_id=customer2.id, vehicle_id=vehs[8].id,
                               needs_mechanical=True, needs_cleaning=True,
                               original_location="Parking A1")
            t9.mechanic_id = mechanic.id
            t9.detailer_id = detailer.id
            t9.overall_status = OverallStatusEnum.ARCHIVED
            t9.mechanical_status = MechanicalStatusEnum.COMPLETED
            t9.cleaning_status = CleaningStatusEnum.COMPLETED
            t9.current_location = "Parking A1"
            db.session.add(t9)

            t10 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[0].id,
                                needs_mechanical=True, needs_cleaning=False,
                                original_location="Parking B2")
            t10.mechanic_id = mechanic.id
            t10.overall_status = OverallStatusEnum.ARCHIVED
            t10.mechanical_status = MechanicalStatusEnum.COMPLETED
            t10.current_location = "Parking B2"
            db.session.add(t10)

            t11 = ServiceTicket(customer_id=customer.id, vehicle_id=vehs[1].id,
                                needs_mechanical=False, needs_cleaning=True,
                                original_location="Parking C1")
            t11.detailer_id = detailer.id
            t11.overall_status = OverallStatusEnum.ARCHIVED
            t11.cleaning_status = CleaningStatusEnum.COMPLETED
            t11.current_location = "Parking C1"
            db.session.add(t11)

            db.session.flush()

        Notification.query.delete()

        admin = users["admin@autocare.local"]
        mechanic = users["mechanic@autocare.local"]
        detailer = users["detailer@autocare.local"]
        tickets = ServiceTicket.query.order_by(ServiceTicket.id).all()
        if len(tickets) >= 8:
            t1, t2, t3, t4, t5, t6, t7, t8 = tickets[:8]
            demo_notifs = [
                (admin.id, f"New ticket #{t1.id} for {t1.vehicle.plate} needs dispatch.", f"/tickets/{t1.id}"),
                (admin.id, f"New ticket #{t2.id} for {t2.vehicle.plate} needs dispatch.", f"/tickets/{t2.id}"),
                (admin.id, f"New ticket #{t8.id} for {t8.vehicle.plate} needs dispatch.", f"/tickets/{t8.id}"),
                (mechanic.id, f"You've been assigned to ticket #{t2.id} ({t2.vehicle.plate}).", f"/tickets/{t2.id}"),
                (mechanic.id, f"You've been assigned to ticket #{t4.id} ({t4.vehicle.plate}).", f"/tickets/{t4.id}"),
                (mechanic.id, f"You've been assigned to ticket #{t5.id} ({t5.vehicle.plate}).", f"/tickets/{t5.id}"),
                (mechanic.id, f"You've been assigned to ticket #{t7.id} ({t7.vehicle.plate}).", f"/tickets/{t7.id}"),
                (detailer.id, f"You've been assigned to ticket #{t3.id} ({t3.vehicle.plate}).", f"/tickets/{t3.id}"),
                (detailer.id, f"You've been assigned to ticket #{t4.id} ({t4.vehicle.plate}).", f"/tickets/{t4.id}"),
                (detailer.id, f"You've been assigned to ticket #{t6.id} ({t6.vehicle.plate}).", f"/tickets/{t6.id}"),
                (customer.id, f"Ticket #{t2.id} has been updated — staff assigned.", f"/tickets/{t2.id}"),
                (customer.id, f"Ticket #{t4.id} has been updated — staff assigned.", f"/tickets/{t4.id}"),
                (customer.id, f"Ticket #{t5.id} has been updated — staff assigned.", f"/tickets/{t5.id}"),
                (customer.id, f"Ticket #{t7.id} has been updated — staff assigned.", f"/tickets/{t7.id}"),
                (customer2.id, f"Ticket #{t3.id} has been updated — staff assigned.", f"/tickets/{t3.id}"),
                (customer2.id, f"Ticket #{t6.id} has been updated — staff assigned.", f"/tickets/{t6.id}"),
                (customer2.id, f"Ticket #{t3.id} is closed — your vehicle is ready for pickup.", f"/tickets/{t3.id}"),
            ]
            for uid, msg, link in demo_notifs:
                db.session.add(Notification(user_id=uid, message=msg, link=link))

        db.session.commit()
        print("Demo data seeded successfully!\n")
        print("Login credentials (all passwords: 'password'):")
        for email, role, first, last in accounts:
            print(f"  {role.value:15s}  {email}")


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
