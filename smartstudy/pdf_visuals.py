"""Render pages with substantial PDF artwork as browser-safe images."""

from contextlib import closing
from io import BytesIO
from threading import Lock

from pypdfium2 import PdfDocument, PdfiumError, raw


_PDFIUM_LOCK = Lock()
MAX_VISUAL_BYTES = 32 * 1024 * 1024
MAX_IMAGE_EDGE = 1700


def _has_artwork(page):
    left, bottom, right, top = page.get_bbox()
    width, height = right - left, top - bottom
    if width <= 0 or height <= 0:
        return False
    image_types = {raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_SHADING}
    drawing_types = [*image_types, raw.FPDF_PAGEOBJ_PATH]
    lines = []
    for item in page.get_objects(filter=drawing_types):
        x0, y0, x1, y1 = item.get_bounds()
        span_x, span_y = min(x1, right) - max(x0, left), min(y1, top) - max(y0, bottom)
        if span_x < 0 or span_y < 0:
            continue
        if item.type in image_types:
            if span_x >= width * .15 and span_y >= height * .07:
                return True
        elif span_x >= width * .85 and span_y >= height * .85:
            continue  # A page-sized background alone is not a figure.
        elif span_x >= width * .15 and span_y >= height * .07:
            return True
        elif span_x >= width * .10 or span_y >= height * .04:
            lines.append((x0, y0, x1, y1))
    if len(lines) < 2:
        return False
    x0, y0, x1, y1 = zip(*lines)
    return max(x1) - min(x0) >= width * .15 and max(y1) - min(y0) >= height * .07


def _render_page(page):
    scale = MAX_IMAGE_EDGE / max(page.get_size())
    bitmap = page.render(scale=scale, may_draw_forms=False)
    try:
        with bitmap.to_pil() as image, BytesIO() as buffer:
            with image.convert("RGB") as rgb:
                rgb.save(buffer, format="JPEG", quality=93, subsampling=0)
            return buffer.getvalue()
    finally:
        bitmap.close()


def render_pdf_visuals(data: bytes, page_numbers: list[int]) -> tuple[dict[int, bytes], list[str]]:
    """Preserve axis labels and layout by rendering the complete source page."""
    visuals = {}
    warnings = []
    total_bytes = 0
    try:
        with _PDFIUM_LOCK, PdfDocument(data) as pdf:
            for number in page_numbers:
                try:
                    with closing(pdf[number - 1]) as page:
                        artwork = _render_page(page) if _has_artwork(page) else None
                except (PdfiumError, ValueError, OSError, IndexError):
                    warnings.append(f"The visual preview for PDF page {number} could not be prepared.")
                    continue
                if artwork is None:
                    continue
                total_bytes += len(artwork)
                if total_bytes > MAX_VISUAL_BYTES:
                    warnings.append("The visual preview limit was reached. Some later graphs and diagrams may only appear in the original file.")
                    break
                visuals[number] = artwork
    except PdfiumError:
        warnings.append("Visual previews could not be prepared for this PDF.")
    return visuals, warnings
