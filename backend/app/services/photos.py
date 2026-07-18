"""Photo upload pipeline: size-guarded read, validation, re-encode, save.

Never trust client-provided filename or content-type. Every accepted photo is
re-decoded with Pillow and re-encoded to JPEG, which strips EXIF and any
embedded payload, and guards against decompression-bomb attacks.
"""

from __future__ import annotations

import io
import os
import uuid

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DIMENSION = 1280
JPEG_QUALITY = 80
CHUNK_SIZE = 1024 * 1024

# Guard against decompression bombs (default PIL limit is ~89M pixels warning only).
Image.MAX_IMAGE_PIXELS = 64_000_000  # ~64 megapixels


async def _read_with_limit(upload_file: UploadFile) -> bytes:
    total = 0
    chunks: list[bytes] = []
    while True:
        chunk = await upload_file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_PHOTO_BYTES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La foto supera el tamaño máximo permitido (5 MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def save_photo(upload_file: UploadFile, uploads_dir: str) -> str:
    """Validates, re-encodes, and saves the uploaded photo.

    Returns the public URL path (e.g. "/api/uploads/abcdef.jpg").
    Raises HTTPException(422) on invalid/oversized/corrupt images.
    """
    raw_bytes = await _read_with_limit(upload_file)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo de la foto está vacío.",
        )

    try:
        image = Image.open(io.BytesIO(raw_bytes))
        image.verify()
        # verify() invalidates the image object for further use; reopen to process.
        image = Image.open(io.BytesIO(raw_bytes))
        image.load()
    except Exception as exc:  # noqa: BLE001 - Pillow raises many different exceptions
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo no es una imagen válida.",
        ) from exc

    # Apply EXIF orientation before stripping EXIF, so phone photos aren't
    # saved sideways once the orientation tag is gone.
    image = ImageOps.exif_transpose(image)

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif image.mode == "L":
        image = image.convert("RGB")

    image.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

    os.makedirs(uploads_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.jpg"
    file_path = os.path.join(uploads_dir, filename)

    # Saving as JPEG without passing exif= strips all metadata (EXIF, GPS, etc).
    image.save(file_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)

    return f"/api/uploads/{filename}"
