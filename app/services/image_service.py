from pathlib import Path

import cv2
import numpy as np

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 30_000_000
MAX_IMAGE_SIDE = 1600
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class ImageError(ValueError):
    pass


def process_image(file_storage):
    """Validate and normalize an uploaded image using OpenCV, in memory only."""
    if file_storage is None or not file_storage.filename:
        raise ImageError("اختر صورة أولاً.")

    filename = Path(file_storage.filename.replace("\\", "/")).name
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ImageError("الصيغ المدعومة للصور هي JPG وJPEG وPNG وWEBP فقط.")

    raw = file_storage.stream.read(MAX_IMAGE_BYTES + 1)
    if not raw:
        raise ImageError("ملف الصورة فارغ.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise ImageError("حجم الصورة يجب ألا يتجاوز 8 ميجابايت.")

    encoded = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ImageError("تعذر قراءة الصورة. تأكد أن الملف صورة سليمة.")

    height, width = image.shape[:2]
    if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
        raise ImageError("أبعاد الصورة كبيرة جداً. اختر صورة أصغر.")

    # Convert grayscale/BGRA to BGR. Transparent pixels are placed on white.
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.shape[2] == 4:
        bgr = image[:, :, :3].astype(np.float32)
        alpha = (image[:, :, 3:4].astype(np.float32) / 255.0)
        image = (bgr * alpha + 255.0 * (1.0 - alpha)).clip(0, 255).astype(np.uint8)
    elif image.shape[2] != 3:
        raise ImageError("تركيبة الصورة غير مدعومة.")

    # Downscale large images to reduce upload size while retaining useful detail.
    height, width = image.shape[:2]
    longest = max(width, height)
    if longest > MAX_IMAGE_SIDE:
        scale = MAX_IMAGE_SIDE / float(longest)
        new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
        image = cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)

    ok, output = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise ImageError("تعذر تجهيز الصورة للتحليل.")

    return filename, output.tobytes(), "image/jpeg"
