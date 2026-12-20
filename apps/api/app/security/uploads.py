"""Upload checks for paper-form photos/PDFs: magic-byte sniffing, size limit, EXIF stripping.

We trust the file's bytes, never its name or the browser's Content-Type. Images must decode with
Pillow under a pixel limit (decompression-bomb guard); PDFs must open with pdfium. ``strip_exif``
re-encodes pixels only, so EXIF/GPS/XMP/ICC metadata and anything appended to the file is dropped.
"""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings

# ~50 megapixels is far more than any phone photo of a form needs.
MAX_IMAGE_PIXELS = 50_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_TYPES_MSG = "Please upload a photo (JPG or PNG) or a PDF of the form."


class UploadRejected(ValueError):
    """The upload is not acceptable. ``str(err)`` is a friendly message for the user."""

    @property
    def user_message(self) -> str:
        return str(self)


@dataclass
class UploadInfo:
    mime: str
    kind: Literal["image", "pdf"]
    size: int


def _magic(data: bytes) -> tuple[str, Literal["image", "pdf"]] | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "image"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "image"
    if data.startswith(b"%PDF-"):
        return "application/pdf", "pdf"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "image"
    return None


_PIL_FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


def open_image(data: bytes) -> Image.Image:
    """Open and fully decode an image with the decompression-bomb guard turned into an error."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))
            img.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise UploadRejected("This image is too large to process. Please upload a smaller photo.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise UploadRejected("We couldn't open this image. It may be damaged. " + _TYPES_MSG) from exc
    return img


def _check_pdf(data: bytes) -> None:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise UploadRejected(
            "We couldn't open this PDF. It may be damaged or password-protected. "
            "Please upload an unlocked PDF or a photo instead."
        ) from exc
    try:
        if len(pdf) < 1:
            raise UploadRejected("This PDF has no pages.")
    finally:
        pdf.close()


def sniff_upload(data: bytes, filename: str, max_bytes: int | None = None) -> UploadInfo:
    """Identify the upload by its magic bytes (not ``filename``) and check it really decodes."""
    del filename  # never trusted; kept for the interface and future logging of the extension only
    limit = get_settings().upload_max_bytes if max_bytes is None else max_bytes
    if not data:
        raise UploadRejected("The file is empty. " + _TYPES_MSG)
    if len(data) > limit:
        mb = max(1, limit // (1024 * 1024))
        raise UploadRejected(f"This file is larger than {mb} MB. Please upload a smaller photo or PDF.")
    found = _magic(data)
    if found is None:
        raise UploadRejected("This file type isn't supported. " + _TYPES_MSG)
    mime, kind = found
    if kind == "pdf":
        _check_pdf(data)
    else:
        img = open_image(data)
        if img.format != _PIL_FORMATS[mime]:
            raise UploadRejected("This file's contents don't match an image we support. " + _TYPES_MSG)
        img.close()
    return UploadInfo(mime=mime, kind=kind, size=len(data))


def strip_exif(image_bytes: bytes) -> bytes:
    """Apply the EXIF orientation, then re-encode the pixels with no metadata at all."""
    img = open_image(image_bytes)
    fmt = (img.format or "PNG").upper()
    img = ImageOps.exif_transpose(img) or img
    if img.mode == "P":  # keep palette transparency before we drop ``info``
        img = img.convert("RGBA")
    clean = img.copy()
    clean.info = {}
    out = io.BytesIO()
    if fmt == "JPEG":
        if clean.mode not in ("RGB", "L"):
            clean = clean.convert("RGB")
        clean.save(out, format="JPEG", quality=92, optimize=True)
    else:  # PNG, and WebP re-encoded losslessly as PNG
        if clean.mode not in ("RGB", "RGBA", "L", "LA", "P", "1", "I;16", "I"):
            clean = clean.convert("RGBA")
        clean.save(out, format="PNG", optimize=True)
    return out.getvalue()
