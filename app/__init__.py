import os
from flask import Flask
from dotenv import load_dotenv
from app.config import Config
from app.database import init_db, close_db
from app.auth import load_current_user, csrf_token, validate_csrf, current_user
from app.routes.pages import pages_bp
from app.routes.chat import chat_bp
from app.routes.auth import auth_bp

def create_app():
    load_dotenv()
    app = Flask(__name__, template_folder="../frontend/templates", static_folder="../frontend/static")
    app.config.from_object(Config)
    secret = os.getenv("SECRET_KEY")
    if not secret or secret in {"development-only-change-me", "replace-this-with-a-long-random-secret", "replace-with-a-long-random-secret", "replace-with-a-unique-random-secret"}:
        raise RuntimeError("يجب تعيين SECRET_KEY عشوائي وقوي داخل ملف .env قبل تشغيل المرحلة السابعة.")
    app.config["SECRET_KEY"] = secret
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 24 * 7
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024 + 256 * 1024
    os.makedirs(app.instance_path, exist_ok=True)
    init_db(app)
    app.before_request(load_current_user)
    app.before_request(validate_csrf)
    app.context_processor(lambda: {"csrf_token": csrf_token, "current_user": current_user})
    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(chat_bp, url_prefix="/api")
    app.teardown_appcontext(close_db)
    return app
