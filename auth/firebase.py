"""Firebase email/password sign-in and verified identity loading."""
from functools import wraps

import requests
from flask import current_app, flash, g, redirect, request, session, url_for


def sign_in(email: str, password: str) -> dict:
    api_key = current_app.config["FIREBASE_API_KEY"]
    if not api_key:
        raise ValueError("Firebase sign-in is not configured yet.")
    response = requests.post(
        f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}",
        json={"email": email, "password": password, "returnSecureToken": True}, timeout=10,
    )
    if response.status_code != 200:
        raise ValueError("Email or password is incorrect.")
    payload = response.json()
    from firebase_admin import auth
    claims = auth.verify_id_token(payload["idToken"])
    return {"uid": claims["uid"], "email": claims.get("email", email)}


def current_user():
    uid = session.get("uid")
    if getattr(g, "current_user_uid", object()) == uid:
        return g.current_user
    if not uid:
        g.current_user = None
        g.current_user_uid = None
        return None
    store = current_app.extensions.get("store")
    if store is None:
        g.current_user = None
        g.current_user_uid = uid
        return None
    profile = store.user(uid)
    if not profile:
        session.clear()
        g.current_user = None
        g.current_user_uid = None
        return None
    g.current_user = dict(profile, uid=uid)
    g.current_user_uid = uid
    return g.current_user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return {"error": "Authentication required"}, 401
            return redirect(url_for("web.login", next=request.full_path if request.query_string else request.path))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user().get("role") not in roles:
                if request.path.startswith("/api/") or request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                    from flask import jsonify
                    return jsonify(error="Forbidden"), 403
                flash("You do not have permission to view that page.", "error")
                return redirect(url_for("web.dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        import secrets
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def csrf_protect(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            import hmac
            if not submitted or not hmac.compare_digest(submitted, session.get("csrf_token", "")):
                if request.path.startswith("/api/"):
                    return {"error": "Invalid CSRF token"}, 400
                flash("Your form expired. Please try again.", "error")
                return redirect(request.referrer or url_for("web.dashboard"))
        return view(*args, **kwargs)
    return wrapped
