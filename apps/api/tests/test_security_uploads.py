"""Upload sniffing (magic bytes, not names), size limit, decompression bombs, EXIF/GPS stripping."""

from __future__ import annotations

import io
import struct
import zlib

import pytest
from PIL import Image, PngImagePlugin

from app.security.uploads import UploadRejected, sniff_upload, strip_exif


def _jpeg(size: tuple[int, int] = (64, 32), exif: bytes | None = None) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, (200, 30, 30))
    img.paste((20, 20, 220), (0, 0, size[0] // 2, size[1]))
    img.save(buf, format="JPEG", **({"exif": exif} if exif else {}))
    return buf.getvalue()


def _png(meta: dict[str, str] | None = None) -> bytes:
    buf = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    for k, v in (meta or {}).items():
        info.add_text(k, v)
    Image.new("RGBA", (20, 10), (0, 128, 0, 255)).save(buf, format="PNG", pnginfo=info)
    return buf.getvalue()


def _pdf() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(buf, format="PDF")
    return buf.getvalue()


def _exif_with_gps() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "SampleCam"  # Make
    exif[0x0112] = 6  # Orientation: rotate 90 CW
    exif[0x8825] = {1: "N", 2: (28.0, 36.0, 0.0), 3: "E", 4: (77.0, 12.0, 0.0)}  # GPS IFD
    return exif.tobytes()


def test_accepts_by_magic_bytes_not_extension() -> None:
    assert sniff_upload(_jpeg(), "form.jpg").mime == "image/jpeg"
    png = sniff_upload(_png(), "scan.pdf")  # misleading name: content wins
    assert (png.mime, png.kind) == ("image/png", "image")
    pdf = sniff_upload(_pdf(), "photo.jpg")
    assert (pdf.mime, pdf.kind, pdf.size) == ("application/pdf", "pdf", len(_pdf()))


def test_webp_supported() -> None:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buf, format="WEBP")
    assert sniff_upload(buf.getvalue(), "x.webp").mime == "image/webp"


@pytest.mark.parametrize(("data", "name"), [
    (b"<html><script>alert(1)</script></html>", "form.png"),
    (b"MZ\x90\x00" + b"\x00" * 100, "form.jpg"),  # Windows executable renamed
    (b"GIF89a" + b"\x00" * 50, "form.gif"),
    (b"PK\x03\x04" + b"\x00" * 50, "form.pdf"),
    (b"\x89PNG\r\n\x1a\n" + b"not really a png", "form.png"),  # magic only, broken body
    (b"\xff\xd8\xff\xe0" + b"<?php system($_GET['c']); ?>", "form.jpg"),
    (b"%PDF-1.7\n<script>not a pdf</script>", "form.pdf"),
])
def test_rejects_disguised_or_broken_files(data: bytes, name: str) -> None:
    with pytest.raises(UploadRejected) as err:
        sniff_upload(data, name)
    msg = err.value.user_message
    assert msg and "Traceback" not in msg and ("JPG" in msg or "PDF" in msg)


def test_rejects_empty_and_oversized() -> None:
    with pytest.raises(UploadRejected, match="empty"):
        sniff_upload(b"", "a.jpg")
    with pytest.raises(UploadRejected, match="larger than 1 MB"):
        sniff_upload(_jpeg() + b"\x00" * (1024 * 1024), "a.jpg", max_bytes=1024 * 1024)


def test_default_limit_is_10_mb() -> None:
    with pytest.raises(UploadRejected, match="10 MB"):
        sniff_upload(b"\xff\xd8\xff" + b"\x00" * (10 * 1024 * 1024), "big.jpg")


def test_decompression_bomb_rejected() -> None:
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    ihdr = struct.pack(">IIBBBBB", 100_000, 100_000, 1, 0, 0, 0, 0)  # 10 gigapixels claimed
    bomb = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\x00" * 64)) + chunk(
        b"IEND", b"")
    with pytest.raises(UploadRejected, match="too large"):
        sniff_upload(bomb, "bomb.png")


def test_polyglot_jpeg_payload_is_dropped_by_reencode() -> None:
    payload = b"<script>alert('x')</script>PK\x03\x04zipdata"
    data = _jpeg() + payload
    assert sniff_upload(data, "photo.jpg").kind == "image"  # decodes as an image...
    cleaned = strip_exif(data)
    assert payload not in cleaned and b"<script>" not in cleaned  # ...but only the pixels survive


def test_strip_exif_removes_gps_and_applies_orientation() -> None:
    original = _jpeg(size=(64, 32), exif=_exif_with_gps())
    before = Image.open(io.BytesIO(original)).getexif()
    assert before.get(0x010F) == "SampleCam" and before.get_ifd(0x8825)  # GPS present before
    cleaned = strip_exif(original)
    img = Image.open(io.BytesIO(cleaned))
    assert img.format == "JPEG"
    assert img.size == (32, 64)  # orientation 6 applied, then the tag dropped
    exif = img.getexif()
    assert len(exif) == 0 and not exif.get_ifd(0x8825)
    assert b"Exif" not in cleaned and b"SampleCam" not in cleaned
    assert "exif" not in img.info and "icc_profile" not in img.info


def test_strip_png_text_metadata() -> None:
    original = _png({"Author": "Sample Person", "Comment": "gps 28.6,77.2"})
    assert Image.open(io.BytesIO(original)).info.get("Author") == "Sample Person"
    cleaned = strip_exif(original)
    img = Image.open(io.BytesIO(cleaned))
    assert img.format == "PNG" and "Author" not in img.info and b"Sample Person" not in cleaned
    assert img.size == (20, 10)


def test_strip_exif_rejects_non_images() -> None:
    with pytest.raises(UploadRejected):
        strip_exif(b"%PDF-1.4 not an image")
