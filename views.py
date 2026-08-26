from flask import Blueprint, render_template, request

views_bp = Blueprint("views", __name__)


@views_bp.route("/")
def login_page():
    registered = request.args.get("registered") == "1"
    return render_template("login.html", registered=registered)


@views_bp.route("/register")
def register_page():
    return render_template("register.html")


@views_bp.route("/dashboard")
def dashboard_page():
    return render_template("dashboard.html")


@views_bp.route("/vehicles")
def vehicles_page():
    return render_template("vehicles.html")


@views_bp.route("/tickets/new")
def ticket_new_page():
    return render_template("ticket_new.html")


@views_bp.route("/tickets")
def tickets_page():
    return render_template("tickets.html")


@views_bp.route("/tickets/<int:ticket_id>")
def ticket_detail_page(ticket_id):
    return render_template("ticket_detail.html", ticket_id=ticket_id)


@views_bp.route("/profile")
def profile_page():
    return render_template("profile.html")


@views_bp.route("/staff")
def staff_page():
    return render_template("staff.html")


@views_bp.route("/manage")
def manage_page():
    return render_template("manage.html")
