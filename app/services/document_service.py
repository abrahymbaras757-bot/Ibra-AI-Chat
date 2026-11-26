from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 60000
MAX_PDF_PAGES = 120
ALLOWED_EXTENSIONS = {".pdf", ".docx"}

class DocumentError(ValueError):
    pass

def extract_document(file_storage):
    """Validate and extract a PDF/DOCX uploaded file without saving it to disk."""
    if file_storage is None or not file_storage.filename:
        raise DocumentError("اختر ملفاً أولاً.")

    filename = Path(file_storage.filename.replace("\\", "/")).name
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("الصيغ المدعومة حالياً هي PDF وWord بصيغة DOCX فقط.")

    raw = file_storage.stream.read(MAX_FILE_BYTES + 1)
    if not raw:
        raise DocumentError("الملف فارغ.")
    if len(raw) > MAX_FILE_BYTES:
        raise DocumentError("حجم الملف يتجاوز الحد المسموح (10 ميجابايت).")

    try:
        if extension == ".pdf":
            text = _extract_pdf(raw)
        else:
            text = _extract_docx(raw)
    except DocumentError:
        raise
    except Exception:
        raise DocumentError("تعذر قراءة الملف. تأكد أنه ملف سليم وغير تالف أو محمي بكلمة مرور.")

    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not text:
        if extension == ".pdf":
            raise DocumentError("لم أجد نصاً قابلاً للاستخراج في PDF. قد يكون الملف صوراً ممسوحة ضوئياً؛ OCR غير مدعوم في هذه المرحلة.")
        raise DocumentError("لم أجد نصاً قابلاً للاستخراج داخل ملف Word.")

    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        text += "\n\n[تم اختصار النص المستخرج بسبب حد المعالجة المسموح.]"

    return filename, text

def _extract_pdf(raw):
    reader = PdfReader(BytesIO(raw), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                raise DocumentError("ملفات PDF المحمية بكلمة مرور غير مدعومة حالياً.")
        except DocumentError:
            raise
        except Exception:
            raise DocumentError("ملفات PDF المحمية بكلمة مرور غير مدعومة حالياً.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise DocumentError(f"الحد الأقصى لملف PDF هو {MAX_PDF_PAGES} صفحة.")
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def _extract_docx(raw):
    document = Document(BytesIO(raw))
    chunks = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                chunks.append(" | ".join(cells))
    return "\n".join(chunks)
