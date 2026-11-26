import re
from urllib.parse import urlsplit
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from app.auth import login_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import get_db
from app.auth import User

auth_bp = Blueprint("auth", __name__)

def _safe_next(value):
    # Only allow same-origin absolute paths; reject scheme-relative and backslash URLs.
    if not value or "\\" in value:
        return url_for("pages.home")
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith("/") or parsed.path.startswith("//"):
        return url_for("pages.home")
    return value

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("pages.home"))
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        row = get_db().execute(
            "SELECT * FROM users WHERE username=? COLLATE NOCASE OR email=? COLLATE NOCASE",
            (identity, identity)
        ).fetchone()
        if row and row["is_active"] and check_password_hash(row["password_hash"], password):
            login_user(User(row))
            session.permanent = True
            get_db().execute("UPDATE users SET last_login_at=CURRENT_TIMESTAMP WHERE id=?", (row["id"],))
            get_db().commit()
            return redirect(_safe_next(request.args.get("next")))
        flash("بيانات الدخول غير صحيحة أو الحساب غير مفعل.", "error")
    return render_template("login.html")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("pages.home"))
    db = get_db()
    has_users = db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower() or None
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        errors = []
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username):
            errors.append("اسم المستخدم يجب أن يكون 3-30 حرفاً إنجليزياً أو رقماً أو (._-).")
        if email and (len(email) > 160 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)):
            errors.append("البريد الإلكتروني غير صالح.")
        if len(password) < 10 or len(password) > 128:
            errors.append("كلمة المرور يجب أن تكون من 10 إلى 128 حرفاً.")
        if password != confirm:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        if db.execute("SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone():
            errors.append("اسم المستخدم مستخدم بالفعل.")
        if email and db.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE", (email,)).fetchone():
            errors.append("البريد الإلكتروني مستخدم بالفعل.")
        if errors:
            for error in errors: flash(error, "error")
        else:
            role = "admin" if not has_users else "user"
            cur = db.execute(
                "INSERT INTO users(username,email,password_hash,role) VALUES(?,?,?,?)",
                (username, email, generate_password_hash(password), role)
            )
            user_id = cur.lastrowid
            # Attach legacy Phase 1-6 data to the first administrator only.
            if role == "admin":
                db.execute("UPDATE conversations SET user_id=? WHERE user_id IS NULL", (user_id,))
            db.commit()
            row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            login_user(User(row))
            session.permanent = True
            return redirect(url_for("pages.home"))
    return render_template("register.html", first_account=not has_users)

@auth_bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        row = get_db().execute("SELECT password_hash FROM users WHERE id=?", (current_user.id,)).fetchone()
        errors = []
        if not row or not check_password_hash(row["password_hash"], current_password):
            errors.append("كلمة المرور الحالية غير صحيحة.")
        if len(new_password) < 10 or len(new_password) > 128:
            errors.append("كلمة المرور الجديدة يجب أن تكون من 10 إلى 128 حرفاً.")
        if new_password != confirm:
            errors.append("تأكيد كلمة المرور غير مطابق.")
        if errors:
            for error in errors: flash(error, "error")
        else:
            db = get_db()
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new_password), current_user.id))
            db.commit()
            # Rotate the signed session after changing credentials.
            user_id = current_user.id
            session.clear()
            session["user_id"] = user_id
            session.permanent = True
            flash("تم تغيير كلمة المرور بنجاح.", "success")
            return redirect(url_for("auth.change_password"))
    return render_template("change_password.html")

@auth_bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))

@auth_bp.get("/admin")
@login_required
def admin_page():
    if not current_user.is_admin:
        return "غير مصرح", 403
    return render_template("admin.html")

@auth_bp.get("/api/admin/users")
@login_required
def list_users():
    if not current_user.is_admin:
        return jsonify({"error": "غير مصرح."}), 403

    db = get_db()
    search = request.args.get("q", "").strip()[:80]
    role = request.args.get("role", "all")
    status = request.args.get("status", "all")
    clauses = []
    params = []
    if search:
        clauses.append("(u.username LIKE ? ESCAPE '\\' OR COALESCE(u.email,'') LIKE ? ESCAPE '\\')")
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params.extend([f"%{escaped}%", f"%{escaped}%"])
    if role in {"admin", "user"}:
        clauses.append("u.role=?")
        params.append(role)
    if status == "active":
        clauses.append("u.is_active=1")
    elif status == "inactive":
        clauses.append("u.is_active=0")

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = db.execute(
        "SELECT u.id,u.username,u.email,u.role,u.is_active,u.created_at,u.last_login_at, "
        "(SELECT COUNT(*) FROM conversations c WHERE c.user_id=u.id) AS conversation_count "
        "FROM users u" + where + " ORDER BY u.created_at DESC,u.id DESC LIMIT 500",
        params,
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@auth_bp.get("/api/admin/stats")
@login_required
def admin_stats():
    if not current_user.is_admin:
        return jsonify({"error": "غير مصرح."}), 403
    db = get_db()
    stats = db.execute(
        "SELECT "
        "(SELECT COUNT(*) FROM users) AS total_users, "
        "(SELECT COUNT(*) FROM users WHERE is_active=1) AS active_users, "
        "(SELECT COUNT(*) FROM users WHERE is_active=0) AS inactive_users, "
        "(SELECT COUNT(*) FROM users WHERE role='admin') AS admins, "
        "(SELECT COUNT(*) FROM conversations) AS total_conversations, "
        "(SELECT COUNT(*) FROM messages) AS total_messages"
    ).fetchone()
    return jsonify(dict(stats))


@auth_bp.patch("/api/admin/users/<int:user_id>")
@login_required
def update_user(user_id):
    if not current_user.is_admin:
        return jsonify({"error": "غير مصرح."}), 403
    data = request.get_json(silent=True) or {}
    active = data.get("is_active")
    if not isinstance(active, bool):
        return jsonify({"error": "قيمة حالة الحساب غير صالحة."}), 400
    if user_id == int(current_user.id) and not active:
        return jsonify({"error": "لا يمكنك تعطيل حسابك الحالي."}), 400
    db = get_db()
    row = db.execute("SELECT id,role,is_active FROM users WHERE id=?", (user_id,)).fetchone()
    if row is None:
        return jsonify({"error": "الحساب غير موجود."}), 404
    if row["role"] == "admin" and row["is_active"] and not active:
        admins = db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1").fetchone()[0]
        if admins <= 1:
            return jsonify({"error": "يجب إبقاء حساب مسؤول نشط واحد على الأقل."}), 400
    db.execute("UPDATE users SET is_active=? WHERE id=?", (int(active), user_id))
    db.commit()
    return jsonify({"success": True})


@auth_bp.delete("/api/admin/users/<int:user_id>")
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        return jsonify({"error": "غير مصرح."}), 403
    if user_id == int(current_user.id):
        return jsonify({"error": "لا يمكنك حذف حسابك الحالي من لوحة الإدارة."}), 400

    db = get_db()
    target = db.execute("SELECT id,username,role,is_active FROM users WHERE id=?", (user_id,)).fetchone()
    if target is None:
        return jsonify({"error": "الحساب غير موجود."}), 404

    if target["role"] == "admin" and target["is_active"]:
        active_admins = db.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1"
        ).fetchone()[0]
        if active_admins <= 1:
            return jsonify({"error": "لا يمكن حذف آخر مسؤول نشط."}), 400

    # Foreign-key cascades remove the target user's conversations, messages and memory.
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    db.commit()
    return jsonify({"success": True, "deleted_user_id": user_id})
