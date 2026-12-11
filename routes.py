"""Flask routes grouped as web pages and a small JSON API."""
from datetime import date
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for

from auth.firebase import csrf_protect, current_user, login_required, roles_required
from validation import ValidationError, parse_new_user, parse_task, parse_time_entry, task_contractor_uids

web = Blueprint("web", __name__)
api = Blueprint("api", __name__, url_prefix="/api")


def store():
    return current_app.extensions["store"]


@web.get("/")
def index():
    return redirect(url_for("web.dashboard")) if current_user() else redirect(url_for("web.login"))


@web.route("/login", methods=["GET", "POST"])
@csrf_protect
def login():
    if request.method == "GET":
        return render_template("login.html")
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not email or not password:
        flash("Enter your email and password.", "error")
        return render_template("login.html"), 400
    try:
        identity = current_app.extensions["auth_sign_in"](email, password)
    except (ValueError, RuntimeError):
        flash("Email or password is incorrect, or sign-in is not configured.", "error")
        return render_template("login.html"), 401
    profile = store().user(identity["uid"])
    if not profile or profile.get("role") not in {"contractor", "administrator"}:
        flash("Your account is not enabled for this portal.", "error")
        return render_template("login.html"), 403
    session.clear()
    session.permanent = True
    session["uid"] = identity["uid"]
    from auth.firebase import csrf_token
    csrf_token()
    destination = request.args.get("next", "")
    if not destination.startswith("/") or destination.startswith("//"):
        destination = url_for("web.dashboard")
    return redirect(destination)


@web.post("/logout")
@login_required
@csrf_protect
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("web.login"))


@web.get("/dashboard")
@login_required
def dashboard():
    user = current_user()
    contractor_uid = None if user["role"] == "administrator" else user["uid"]
    entries = store().entries(contractor_uid)
    tasks = store().tasks(contractor_uid)
    task_map = {task["id"]: task for task in tasks}
    people = {person["uid"]: person for person in store().contractors()} if user["role"] == "administrator" else {}
    contractor_task_counts = {uid: sum(uid in task_contractor_uids(task) for task in tasks) for uid in people}
    task_contractor_uids_map = {task["id"]: task_contractor_uids(task) for task in tasks}
    task_contractor_names = {task["id"]: ", ".join(people.get(uid, {}).get("name", people.get(uid, {}).get("email", uid)) for uid in task_contractor_uids_map[task["id"]]) for task in tasks}
    return render_template("dashboard.html", user=user,
                           tasks=tasks,
                           entries=entries, task_map=task_map, people=people,
                           contractor_task_counts=contractor_task_counts,
                           task_contractor_uids_map=task_contractor_uids_map,
                           task_contractor_names=task_contractor_names,
                           total=sum(float(entry.get("hours", 0)) for entry in entries),
                           contractors=store().contractors() if user["role"] == "administrator" else [])


@web.route("/entries/new", methods=["GET", "POST"])
@roles_required("contractor")
@csrf_protect
def new_entry():
    tasks = store().tasks(current_user()["uid"])
    if request.method == "POST":
        try:
            data = parse_time_entry(request.form)
            task = store().task(data["task_id"])
            if not task or current_user()["uid"] not in task_contractor_uids(task):
                abort(403)
            data["contractor_uid"] = current_user()["uid"]
            store().save_entry(data)
            flash("Time entry saved.", "success")
            return redirect(url_for("web.dashboard"))
        except ValidationError as error:
            flash(str(error), "error")
            return render_template("entry_form.html", entry=request.form, tasks=tasks, title="Log time"), 400
    return render_template("entry_form.html", entry={"date_worked": date.today().isoformat()}, tasks=tasks, title="Log time")


@web.route("/entries/<entry_id>/edit", methods=["GET", "POST"])
@roles_required("contractor")
@csrf_protect
def edit_entry(entry_id):
    entry = store().entry(entry_id)
    if not entry:
        abort(404)
    if entry.get("contractor_uid") != current_user()["uid"]:
        abort(403)
    tasks = store().tasks(current_user()["uid"])
    if request.method == "POST":
        try:
            data = parse_time_entry(request.form)
            task = store().task(data["task_id"])
            if not task or current_user()["uid"] not in task_contractor_uids(task):
                abort(403)
            data["contractor_uid"] = current_user()["uid"]
            store().save_entry(data, entry_id)
            flash("Time entry updated.", "success")
            return redirect(url_for("web.dashboard"))
        except ValidationError as error:
            flash(str(error), "error")
            return render_template("entry_form.html", entry=request.form, tasks=tasks, title="Edit time"), 400
    return render_template("entry_form.html", entry=entry, tasks=tasks, title="Edit time")


@web.post("/entries/<entry_id>/delete")
@roles_required("contractor")
@csrf_protect
def delete_entry(entry_id):
    entry = store().entry(entry_id)
    if not entry:
        abort(404)
    if entry.get("contractor_uid") != current_user()["uid"]:
        abort(403)
    store().delete_entry(entry_id)
    flash("Time entry deleted.", "success")
    return redirect(url_for("web.dashboard"))


@web.post("/tasks")
@roles_required("administrator")
@csrf_protect
def create_task():
    try:
        data = parse_task(request.form)
    except ValidationError as error:
        flash(str(error), "error")
        return redirect(url_for("web.dashboard")), 400
    if any(not (person := store().user(uid)) or person.get("role") != "contractor" for uid in data["contractor_uids"]):
        flash("Select valid contractor accounts.", "error")
        return redirect(url_for("web.dashboard")), 400
    store().create_task(data)
    flash("Task created and assigned.", "success")
    return redirect(url_for("web.dashboard"))


@web.post("/tasks/<task_id>/contractors")
@roles_required("administrator")
@csrf_protect
def update_task_contractors(task_id):
    task = store().task(task_id)
    if not task:
        abort(404)
    selected = request.form.getlist("contractor_uids")
    selected = list(dict.fromkeys(uid.strip() for uid in selected if uid.strip()))
    if not selected:
        flash("A task must have at least one assigned contractor.", "error")
        return redirect(url_for("web.dashboard")), 400
    if any(not (person := store().user(uid)) or person.get("role") != "contractor" for uid in selected):
        flash("One or more selected accounts are not contractors.", "error")
        return redirect(url_for("web.dashboard")), 400
    store().update_task_contractors(task_id, selected)
    flash("Task assignments updated.", "success")
    return redirect(url_for("web.dashboard"))


@web.post("/users")
@roles_required("administrator")
@csrf_protect
def create_user():
    try:
        data = parse_new_user(request.form)
    except ValidationError as error:
        flash(str(error), "error")
        return redirect(url_for("web.dashboard")), 400
    from firebase_admin import auth
    try:
        created = auth.create_user(email=data["email"], password=data["password"], display_name=data["name"], email_verified=False)
        store().create_user_profile(created.uid, {"name": data["name"], "email": data["email"], "role": data["role"]})
    except Exception:
        # Avoid returning provider details that may contain internal account information.
        flash("Could not create that account. Check whether the email is already registered and try again.", "error")
        return redirect(url_for("web.dashboard")), 400
    flash(f"{data['role'].title()} account created. Share the temporary password securely.", "success")
    return redirect(url_for("web.dashboard"))


@web.post("/tasks/<task_id>/status")
@login_required
@csrf_protect
def update_task_status(task_id):
    task = store().task(task_id)
    if not task:
        abort(404)
    user = current_user()
    if user["role"] == "contractor":
        if user["uid"] not in task_contractor_uids(task):
            abort(403)
        if task.get("status", "Open") not in {"Open", "In Progress", "Under Review"}:
            flash("This task can no longer be submitted for review.", "error")
            return redirect(url_for("web.dashboard")), 400
        new_status = "Under Review"
    elif user["role"] == "administrator":
        new_status = request.form.get("status", "").strip()
        if new_status not in {"Open", "In Progress", "Under Review", "Finished"}:
            flash("Choose a valid task status.", "error")
            return redirect(url_for("web.dashboard")), 400
    else:
        abort(403)
    store().update_task_status(task_id, new_status)
    saved_task = store().task(task_id)
    if not saved_task or saved_task.get("status") != new_status:
        current_app.logger.error("Task status update did not persist for task %s", task_id)
        flash("The task status could not be saved. Please try again.", "error")
        return redirect(url_for("web.dashboard")), 500
    flash(f"Task marked {new_status.lower()}.", "success")
    return redirect(url_for("web.dashboard"))


@api.get("/entries")
@login_required
def list_entries():
    user = current_user()
    return jsonify(store().entries(None if user["role"] == "administrator" else user["uid"]))


@api.post("/entries")
@login_required
@csrf_protect
def create_entry():
    user = current_user()
    if user["role"] != "contractor":
        return jsonify(error="Contractor account required"), 403
    try:
        data = parse_time_entry(request.get_json(silent=True) or {})
    except ValidationError as error:
        return jsonify(error=str(error)), 400
    task = store().task(data["task_id"])
    if not task or user["uid"] not in task_contractor_uids(task):
        return jsonify(error="Task is not assigned to this contractor"), 403
    data["contractor_uid"] = user["uid"]
    return jsonify(id=store().save_entry(data)), 201


@api.route("/entries/<entry_id>", methods=["GET", "PUT", "DELETE"])
@login_required
@csrf_protect
def entry_detail(entry_id):
    user = current_user()
    entry = store().entry(entry_id)
    if not entry:
        return jsonify(error="Not found"), 404
    if user["role"] != "administrator" and entry.get("contractor_uid") != user["uid"]:
        return jsonify(error="Forbidden"), 403
    if request.method == "GET":
        return jsonify(entry)
    if user["role"] != "contractor":
        return jsonify(error="Contractor account required"), 403
    if request.method == "DELETE":
        store().delete_entry(entry_id)
        return "", 204
    try:
        data = parse_time_entry(request.get_json(silent=True) or {})
    except ValidationError as error:
        return jsonify(error=str(error)), 400
    task = store().task(data["task_id"])
    if not task or user["uid"] not in task_contractor_uids(task):
        return jsonify(error="Task is not assigned to this contractor"), 403
    data["contractor_uid"] = user["uid"]
    store().save_entry(data, entry_id)
    return jsonify(id=entry_id)


def create_app(test_config=None, store_adapter=None, auth_sign_in=None):
    from flask import Flask
    from auth.firebase import csrf_token

    app = Flask(__name__)
    app.config.from_object("config.Config")
    if test_config:
        app.config.update(test_config)
    app.extensions["store"] = store_adapter
    app.extensions["auth_sign_in"] = auth_sign_in
    if store_adapter is None and not app.testing:
        from services.store import FirestoreStore
        app.extensions["store"] = FirestoreStore()
    if auth_sign_in is None:
        from auth.firebase import sign_in
        app.extensions["auth_sign_in"] = sign_in
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def clear_g_user():
        from flask import g
        g.current_user = None

    @app.get("/healthz")
    def healthz(): return {"status": "ok"}

    @app.after_request
    def headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy", "default-src 'self'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'")
        return response

    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"): return jsonify(error="Forbidden"), 403
        return render_template("error.html", code=403, message="You do not have permission to access this item."), 403

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"): return jsonify(error="Not found"), 404
        return render_template("error.html", code=404, message="The requested page could not be found."), 404

    app.register_blueprint(web)
    app.register_blueprint(api)
    return app
