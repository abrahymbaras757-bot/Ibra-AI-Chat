from io import BytesIO
from docx import Document
from werkzeug.datastructures import FileStorage
import pytest
from app.services.document_service import extract_document, DocumentError
from app.services.image_service import process_image, ImageError


def test_docx_text_extraction():
    doc = Document()
    doc.add_paragraph("نص اختبار المستند")
    buffer = BytesIO()
    doc.save(buffer)
    upload = FileStorage(stream=BytesIO(buffer.getvalue()), filename="sample.docx")
    name, text = extract_document(upload)
    assert name == "sample.docx"
    assert "نص اختبار المستند" in text


def test_document_rejects_unsupported_extension():
    upload = FileStorage(stream=BytesIO(b"data"), filename="sample.exe")
    with pytest.raises(DocumentError):
        extract_document(upload)


def test_image_rejects_invalid_image_bytes():
    upload = FileStorage(stream=BytesIO(b"not-an-image"), filename="sample.png")
    with pytest.raises(ImageError):
        process_image(upload)


def test_image_rejects_unsupported_extension():
    upload = FileStorage(stream=BytesIO(b"data"), filename="sample.gif")
    with pytest.raises(ImageError):
        process_image(upload)
