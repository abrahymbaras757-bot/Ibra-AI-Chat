from functools import wraps
from secrets import token_urlsafe
from flask import g, session, redirect, url_for, request, abort
from werkzeug.local import LocalProxy
from app.database import get_db

class User:
    def __init__(self, row):
        self.id = int(row["id"])
        self.username = row["username"]
        self.email = row["email"]
        self.role = row["role"]
        self.is_active = bool(row["is_active"])
        self.is_authenticated = True

    @property
    def is_admin(self):
        return self.role == "admin"

    def get_id(self):
        return str(self.id)

class AnonymousUser:
    id = None
    username = ""
    email = None
    role = None
    is_active = False
    is_authenticated = False
    is_admin = False

current_user = LocalProxy(lambda: getattr(g, "current_user", AnonymousUser()))

def load_current_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.current_user = AnonymousUser()
        return
    row = get_db().execute(
        "SELECT id,username,email,role,is_active FROM users WHERE id=?", (user_id,)
    ).fetchone()
    if row is None or not row["is_active"]:
        session.clear()
        g.current_user = AnonymousUser()
        return
    g.current_user = User(row)

def login_user(user):
    session.clear()
    session["user_id"] = user.id

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            if request.path.startswith("/api/"):
                return {"error": "يجب تسجيل الدخول أولاً."}, 401
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped

def csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = token_urlsafe(32)
        session["csrf_token"] = token
    return token

def validate_csrf():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("csrf_token")
        supplied = request.headers.get("X-CSRFToken") or request.form.get("csrf_token")
        if not expected or not supplied or not __import__("hmac").compare_digest(expected, supplied):
            abort(400, description="رمز حماية الطلب غير صالح أو منتهي. حدّث الصفحة وحاول مجدداً.")
