from flask import Blueprint, render_template, abort

from app.auth import login_required, current_user
from app.database import get_db

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
@login_required
def home():
    return render_template("index.html", initial_conversation_id=None)


@pages_bp.get("/chat/<int:conversation_id>")
@login_required
def open_chat_link(conversation_id):
    # Verify ownership on the server before rendering a conversation URL.
    owned = get_db().execute(
        "SELECT id FROM conversations WHERE id=? AND user_id=?",
        (conversation_id, int(current_user.id)),
    ).fetchone()
    if owned is None:
        abort(404, description="المحادثة غير موجودة أو لا تملك صلاحية الوصول إليها.")
    return render_template("index.html", initial_conversation_id=conversation_id)
