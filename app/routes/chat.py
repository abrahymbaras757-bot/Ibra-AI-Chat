import asyncio
from io import BytesIO

from flask import Blueprint, jsonify, request, send_file
from app.auth import login_required, current_user
from werkzeug.exceptions import RequestEntityTooLarge

from app.database import get_db
from app.services.ai_service import generate_answer
from app.services.document_service import DocumentError, extract_document
from app.services.image_service import ImageError, process_image
from app.services.memory_service import update_summary

chat_bp = Blueprint("chat", __name__)



async def _generate_speech_audio(text, language):
    import edge_tts

    # Voice IDs are allowlisted server-side; clients cannot select arbitrary voices.
    voices = {
        "ar": "ar-SA-HamedNeural",
        "en": "en-GB-RyanNeural",
    }
    communicate = edge_tts.Communicate(text, voices[language])
    audio = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            audio.extend(chunk.get("data", b""))
    if not audio:
        raise RuntimeError("لم يتم إنشاء بيانات صوتية.")
    return bytes(audio)


@chat_bp.post("/speech")
@login_required
def speech():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    language = str(data.get("language", "")).lower()

    if language not in {"ar", "en"}:
        return jsonify({"error": "لغة النطق غير مدعومة."}), 400
    if not text:
        return jsonify({"error": "لا يوجد نص لتحويله إلى صوت."}), 400
    if len(text) > 2500:
        return jsonify({"error": "مقطع النطق طويل جداً. قسّم النص إلى مقاطع أقصر."}), 413

    try:
        audio_data = asyncio.run(_generate_speech_audio(text, language))
    except Exception:
        return jsonify({"error": "تعذر إنشاء الصوت. تحقق من اتصال الإنترنت ثم حاول مجدداً."}), 502

    return send_file(
        BytesIO(audio_data),
        mimetype="audio/mpeg",
        download_name="ibra-speech.mp3",
        max_age=0,
    )


@chat_bp.get("/health")
def health():
    return jsonify({"success": True, "application": "Ibra AI Chat"})

@chat_bp.get("/conversations")
@login_required
def conversations():
    rows = get_db().execute(
        "SELECT id,title,updated_at FROM conversations WHERE user_id=? ORDER BY updated_at DESC", (int(current_user.id),)
    ).fetchall()
    return jsonify([dict(row) for row in rows])

@chat_bp.post("/chat")
@login_required
def chat():
    if request.content_type and request.content_type.startswith("multipart/form-data"):
        question = request.form.get("message", "").strip()
        conversation_id = request.form.get("conversation_id") or None
        uploaded = request.files.get("file")
        provider = request.form.get("provider", "auto")
    else:
        data = request.get_json(silent=True) or {}
        question = str(data.get("message", "")).strip()
        conversation_id = data.get("conversation_id")
        provider = str(data.get("provider", "auto"))
        uploaded = None

    attachment_name = None
    attachment_text = None
    attachment_data = None
    attachment_mime_type = None
    question_was_empty = not question
    if uploaded and uploaded.filename:
        extension = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
        try:
            if extension in {"jpg", "jpeg", "png", "webp"}:
                attachment_name, attachment_data, attachment_mime_type = process_image(uploaded)
            else:
                attachment_name, attachment_text = extract_document(uploaded)
        except (DocumentError, ImageError) as exc:
            return jsonify({"error": str(exc)}), 400

    if not question and not attachment_text and not attachment_data:
        return jsonify({"error": "اكتب رسالتك أو أرفق ملفاً أولاً."}), 400
    if not question:
        question = "حلّل المرفق وقدّم وصفاً أو ملخصاً لأهم محتوياته."
    if len(question) > 12000:
        return jsonify({"error": "الرسالة طويلة جداً."}), 413

    db = get_db()
    if conversation_id:
        try:
            conversation_id = int(conversation_id)
        except (TypeError, ValueError):
            return jsonify({"error": "رقم المحادثة غير صالح."}), 400
        found = db.execute("SELECT id FROM conversations WHERE id=? AND user_id=?", (conversation_id, int(current_user.id))).fetchone()
        if found is None:
            return jsonify({"error": "المحادثة غير موجودة."}), 404
    else:
        title = attachment_name[:45] if attachment_name and question_was_empty else (
            question[:45] + ("..." if len(question) > 45 else "")
        )
        conversation_id = db.execute(
            "INSERT INTO conversations(title,user_id) VALUES(?,?)", (title, int(current_user.id))
        ).lastrowid

    db.execute(
        "INSERT INTO messages(conversation_id,role,content,attachment_name,attachment_text,attachment_data,attachment_mime_type) "
        "VALUES(?,'user',?,?,?,?,?)",
        (conversation_id, question, attachment_name, attachment_text, attachment_data, attachment_mime_type),
    )
    # Commit the new message before any network call; never hold a SQLite write lock
    # while Gemini/Ollama is generating a rolling summary.
    db.commit()

    # Fetch this conversation only. The summary cursor makes summarization incremental.
    all_rows = db.execute(
        "SELECT id,role,content,attachment_name,attachment_text,attachment_data,attachment_mime_type "
        "FROM messages WHERE conversation_id=? AND EXISTS (SELECT 1 FROM conversations c WHERE c.id=messages.conversation_id AND c.user_id=?) ORDER BY id",
        (conversation_id, int(current_user.id)),
    ).fetchall()
    memory_row = db.execute(
        "SELECT summary,summarized_through_id FROM conversation_memory WHERE conversation_id=?",
        (conversation_id,),
    ).fetchone()
    summary = memory_row["summary"] if memory_row else ""
    summarized_through = memory_row["summarized_through_id"] if memory_row else 0

    pending_rows = [dict(row) for row in all_rows if row["id"] > summarized_through]
    # Keep the newest 10 messages verbatim; summarize older unsummarized messages.
    if len(pending_rows) > 18:
        chunk = pending_rows[:-10]
        updated_summary = update_summary(summary, chunk)
        if updated_summary:
            summary = updated_summary
            summarized_through = chunk[-1]["id"]
            db.execute(
                "INSERT INTO conversation_memory(conversation_id,summary,summarized_through_id) "
                "VALUES(?,?,?) ON CONFLICT(conversation_id) DO UPDATE SET "
                "summary=excluded.summary,summarized_through_id=excluded.summarized_through_id, "
                "updated_at=CURRENT_TIMESTAMP",
                (conversation_id, summary, summarized_through),
            )
            pending_rows = [dict(row) for row in all_rows if row["id"] > summarized_through]

    # If summarization is temporarily unavailable, retain the full pending context.
    history = [item for item in pending_rows if item["id"] != all_rows[-1]["id"]]
    db.commit()  # Never hold a SQLite write lock while waiting for Gemini/Ollama.

    try:
        answer, model = generate_answer(
            question, history, attachment_text, attachment_data, attachment_mime_type,
            conversation_summary=summary,
            provider=provider
        )
    except RuntimeError as exc:
        return jsonify({"error": str(exc), "conversation_id": conversation_id}), 503
    except Exception:
        return jsonify({"error": "حدث خطأ أثناء الاتصال بخدمة الذكاء الاصطناعي.", "conversation_id": conversation_id}), 502

    db.execute(
        "INSERT INTO messages(conversation_id,role,content,model) VALUES(?,'assistant',?,?)",
        (conversation_id, answer, model),
    )
    db.execute("UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (conversation_id,))
    db.commit()
    return jsonify({
        "answer": answer,
        "model": model,
        "conversation_id": conversation_id,
        "attachment_name": attachment_name,
        "attachment_type": attachment_mime_type or ("document" if attachment_text else None),
    })

@chat_bp.errorhandler(RequestEntityTooLarge)
def handle_large_upload(_error):
    return jsonify({"error": "حجم الملف يتجاوز الحد المسموح (10 ميجابايت)."}), 413

@chat_bp.get("/conversations/<int:conversation_id>/messages")
@login_required
def conversation_messages(conversation_id):
    rows = get_db().execute(
        "SELECT id,role,content,model,attachment_name,attachment_mime_type, "
        "(attachment_data IS NOT NULL) AS has_image,created_at "
        "FROM messages WHERE conversation_id=? AND EXISTS (SELECT 1 FROM conversations c WHERE c.id=messages.conversation_id AND c.user_id=?) ORDER BY id",
        (conversation_id, int(current_user.id)),
    ).fetchall()
    return jsonify([dict(row) for row in rows])

@chat_bp.get("/messages/<int:message_id>/image")
@login_required
def message_image(message_id):
    row = get_db().execute(
        "SELECT m.attachment_data,m.attachment_mime_type FROM messages m "
        "JOIN conversations c ON c.id=m.conversation_id "
        "WHERE m.id=? AND c.user_id=? AND m.attachment_data IS NOT NULL",
        (message_id, int(current_user.id)),
    ).fetchone()
    if row is None:
        return jsonify({"error": "الصورة غير موجودة."}), 404
    return send_file(
        BytesIO(row["attachment_data"]),
        mimetype=row["attachment_mime_type"] or "image/jpeg",
        download_name="attachment.jpg",
        max_age=0,
    )


@chat_bp.patch("/conversations/<int:conversation_id>")
@login_required
def rename_conversation(conversation_id):
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify({"error": "اسم المحادثة لا يمكن أن يكون فارغاً."}), 400
    if len(title) > 80:
        return jsonify({"error": "اسم المحادثة يجب ألا يتجاوز 80 حرفاً."}), 400
    db = get_db()
    result = db.execute(
        "UPDATE conversations SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?",
        (title, conversation_id, int(current_user.id)),
    )
    if result.rowcount == 0:
        return jsonify({"error": "المحادثة غير موجودة."}), 404
    db.commit()
    return jsonify({"success": True, "id": conversation_id, "title": title})

@chat_bp.delete("/conversations/<int:conversation_id>")
@login_required
def delete_conversation(conversation_id):
    db = get_db()
    result = db.execute("DELETE FROM conversations WHERE id=? AND user_id=?", (conversation_id, int(current_user.id)))
    if result.rowcount == 0:
        return jsonify({"error": "المحادثة غير موجودة."}), 404
    db.commit()
    return jsonify({"success": True, "deleted_id": conversation_id})
