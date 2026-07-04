"""File upload and field validators for accounts."""

from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, UnidentifiedImageError

MAX_AVATAR_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def validate_avatar_file(value: UploadedFile) -> None:
    """Ensure uploaded avatar is a valid image within size and format limits."""
    if not value:
        return

    if value.size > MAX_AVATAR_BYTES:
        raise ValidationError("Avatar image must be 2 MB or smaller.")

    ext = Path(value.name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Allowed image formats: JPG, JPEG, PNG, or WEBP.")

    try:
        position = value.tell()
        value.seek(0)
        with Image.open(value) as img:
            img.verify()
        value.seek(position)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError("Upload a valid, non-corrupted image file.") from exc
