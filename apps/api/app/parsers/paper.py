"""Paper forms: OCR a photo/PDF in memory and keep only the printed question labels.

``ocr_upload`` sniffs the upload, strips EXIF, renders PDFs (first 3 pages, ~200 dpi) and runs OCR
(PaddleOCR if installed, else Tesseract ``eng+hin``). Filled-in answers are discarded line by line
(see ``_paper_lines``); they are never returned or logged. ``lines_to_form`` turns the lines into a
NormalisedForm (deterministic, optionally helped by an LLM whose labels must appear in the OCR text).
Nothing is written to disk.
"""

from __future__ import annotations

import importlib.util
import logging
import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from PIL import Image, ImageOps

from app.core.config import get_settings
from app.parsers._paper_group import lines_to_form
from app.parsers._paper_lines import CleanLine, Word, clean_line
from app.parsers.errors import UnreadableUpload
from app.security.uploads import UploadRejected, open_image, sniff_upload, strip_exif

__all__ = ["OCRLine", "PaperOCRResult", "lines_to_form", "ocr_upload"]

log = logging.getLogger(__name__)

MAX_PDF_PAGES = 3
PDF_DPI = 200
MAX_SIDE = 4000
HANDWRITING_WARNING = ("This photo seems to contain filled-in answers. We kept only the question labels and "
                       "discarded the answers. Please upload blank forms.")
UNREADABLE = "We couldn't read this photo. Try a sharper, flatter picture."
OCR_UNAVAILABLE = ("OCR is not available on this server, so we can't read photos or PDFs right now. "
                   "Please paste a link to the form instead.")


@dataclass
class OCRLine:
    text: str
    confidence: float  # 0-1
    bbox: tuple[float, float, float, float]  # x0, y0, x1, y1 normalised to the page; y includes the page index
    handwritten: bool  # a filled-in value (probably handwriting) was removed from this line


@dataclass
class PaperOCRResult:
    lines: list[OCRLine]
    engine: str
    warnings: list[str] = field(default_factory=list)
    had_handwriting: bool = False


# --------------------------------------------------------------------------- rendering
def _pages(data: bytes, kind: str, warnings: list[str]) -> list[Image.Image]:
    if kind == "pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(data)
        try:
            if len(pdf) > MAX_PDF_PAGES:
                warnings.append(f"Only the first {MAX_PDF_PAGES} pages of this PDF were read.")
            images = []
            for i in range(min(MAX_PDF_PAGES, len(pdf))):
                page = pdf[i]
                w, h = page.get_size()
                scale = min(PDF_DPI / 72, MAX_SIDE / max(w, h, 1))
                images.append(page.render(scale=scale).to_pil())
                page.close()
            return images
        finally:
            pdf.close()
    img = open_image(strip_exif(data))
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return [img]


def _prepare(img: Image.Image) -> Image.Image:
    gray = ImageOps.autocontrast(img.convert("L"))
    if gray.width < 1000:  # small phone crops: upscale so text is ~30px high for the OCR engine
        gray = gray.resize((gray.width * 2, gray.height * 2), Image.Resampling.LANCZOS)
    return gray


# --------------------------------------------------------------------------- engines
def _paddle_available() -> bool:
    return importlib.util.find_spec("paddleocr") is not None


@lru_cache(maxsize=1)
def _tesseract_langs() -> str | None:
    try:
        import pytesseract

        langs = set(pytesseract.get_languages(config=""))
    except Exception:  # noqa: BLE001 - binary missing or broken: treat as unavailable
        return None
    if "eng" not in langs:
        return None
    return "eng+hin" if "hin" in langs else "eng"


def _ocr_tesseract(img: Image.Image, lang: str) -> list[list[Word]]:
    import pytesseract
    from pytesseract import Output

    # Tesseract's OpenMP threads make it 20-30x slower when the CPU is busy (the API and the
    # worker run several jobs at once); one thread per call keeps it around a second.
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    d = pytesseract.image_to_data(img, lang=lang, output_type=Output.DICT, timeout=90)
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for i, text in enumerate(d["text"]):
        conf = float(d["conf"][i])
        if not str(text).strip() or conf < 0:
            continue
        x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
        key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        lines.setdefault(key, []).append(Word(str(text), conf, (x, y, x + w, y + h)))
    return [sorted(ws, key=lambda w: w.box[0]) for ws in lines.values()]


@lru_cache(maxsize=1)
def _paddle_model() -> Any:
    from paddleocr import PaddleOCR  # lazy: heavy, only in the worker image

    try:  # Devanagari model reads Hindi and Latin; fall back to English if it isn't available
        return PaddleOCR(use_angle_cls=True, lang="hi")
    except Exception:  # noqa: BLE001
        return PaddleOCR(use_angle_cls=True, lang="en")


def _ocr_paddle(img: Image.Image) -> list[list[Word]]:
    import numpy as np

    model = _paddle_model()
    arr = np.array(img.convert("RGB"))
    out: list[tuple[str, float, list[list[float]]]] = []
    if hasattr(model, "predict"):  # PaddleOCR 3.x
        for res in model.predict(arr) or []:
            r = res.json.get("res", res) if hasattr(res, "json") else res
            for text, score, poly in zip(r["rec_texts"], r["rec_scores"], r["rec_polys"], strict=False):
                out.append((str(text), float(score), [list(map(float, p)) for p in poly]))
    else:  # PaddleOCR 2.x: [[ [poly, (text, score)], ... ]]
        for page in model.ocr(arr, cls=True) or []:
            for poly, (text, score) in page or []:
                out.append((str(text), float(score), [list(map(float, p)) for p in poly]))
    lines = []
    for text, score, poly in out:  # paddle returns whole lines: split into words across the box
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        parts, total, cursor, words = text.split(), max(len(text), 1), 0, []
        for part in parts:
            start = text.find(part, cursor)
            cursor = start + len(part)
            words.append(Word(part, score * 100, (x0 + (x1 - x0) * start / total, y0,
                                                  x0 + (x1 - x0) * cursor / total, y1)))
        lines.append(words)
    return sorted(lines, key=lambda ws: (ws[0].box[1], ws[0].box[0]) if ws else (0, 0))


def _engine(setting: str, warnings: list[str]) -> str:
    if setting == "none":
        raise UnreadableUpload(OCR_UNAVAILABLE)
    if setting in ("auto", "paddle") and _paddle_available():
        return "paddle"
    if setting == "paddle":
        warnings.append("PaddleOCR is not installed here, so Tesseract was used instead.")
    if _tesseract_langs():
        return "tesseract"
    raise UnreadableUpload(OCR_UNAVAILABLE)


def _run(engine: str, page: Image.Image, warnings: list[str]) -> tuple[list[list[Word]], str]:
    if engine == "paddle":
        try:
            return _ocr_paddle(page), "paddleocr"
        except Exception:  # noqa: BLE001 - any paddle failure falls back to tesseract
            log.warning("paddleocr failed; falling back to tesseract")
            if not _tesseract_langs():
                raise UnreadableUpload(OCR_UNAVAILABLE) from None
            if "PaddleOCR failed on this file, so Tesseract was used instead." not in warnings:
                warnings.append("PaddleOCR failed on this file, so Tesseract was used instead.")
    lang = _tesseract_langs() or "eng"
    return _ocr_tesseract(page, lang), f"tesseract:{lang}"


# --------------------------------------------------------------------------- public API
def ocr_upload(data: bytes, filename: str) -> PaperOCRResult:
    """OCR a JPG/PNG/PDF upload in memory. Raises UnreadableUpload with a friendly message."""
    try:
        info = sniff_upload(data, filename)
        warnings: list[str] = []
        pages = _pages(data, info.kind, warnings)
    except UploadRejected as exc:
        raise UnreadableUpload(exc.user_message) from exc
    except Exception as exc:  # noqa: BLE001 - a damaged file must not surface a stack trace
        raise UnreadableUpload(UNREADABLE) from exc
    engine = _engine(get_settings().ocr_engine, warnings)
    lines: list[OCRLine] = []
    all_conf: list[float] = []
    n_chars = 0
    had_values = False
    used = engine
    for index, page in enumerate(pages):
        prepared = _prepare(page)
        raw, used = _run(engine, prepared, warnings)
        width, height = float(prepared.width), float(prepared.height)
        after_label = False
        for words in raw:
            all_conf += [w.conf for w in words]
            n_chars += sum(sum(ch.isalnum() for ch in w.text) for w in words)
            cl: CleanLine | None = clean_line(words, after_label=after_label)
            if cl is None:
                continue
            had_values = had_values or cl.value_seen
            after_label = cl.ends_with_label
            if cl.text:
                x0, y0, x1, y1 = cl.box
                bbox = (x0 / width, y0 / height + index, x1 / width, y1 / height + index)
                lines.append(OCRLine(cl.text, round(cl.conf / 100, 3), bbox, cl.value_seen))
    mean_conf = sum(all_conf) / len(all_conf) if all_conf else 0.0
    if n_chars < 12 or mean_conf < 40 or not lines:
        raise UnreadableUpload(UNREADABLE)
    if had_values:
        warnings.append(HANDWRITING_WARNING)
    log.info("paper OCR done: engine=%s pages=%d lines=%d values_discarded=%s", used, len(pages), len(lines),
             had_values)
    return PaperOCRResult(lines=lines, engine=used, warnings=warnings, had_handwriting=had_values)
