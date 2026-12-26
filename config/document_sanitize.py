"""Bounded document normalization worker. No Django settings or credentials needed."""
import io
import math
import resource
import sys
import warnings

MAX_INPUT = 8 * 1024 * 1024
MAX_OUTPUT = 12 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_PDF_PIXELS = 40_000_000
MAX_PAGES = 12


def normalize_image(raw, expected):
    from PIL import Image, ImageOps
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    with Image.open(io.BytesIO(raw)) as image:
        if image.format != expected or image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Unsupported image")
        image.load()
        image = ImageOps.exif_transpose(image)
        image.thumbnail((3000, 3000))
        # Composite transparency on white and explicitly remove source metadata.
        rgba = image.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        result = io.BytesIO()
        rgb.save(result, format="JPEG", quality=90)
        return result.getvalue()


def normalize_pdf(raw):
    import pypdfium2 as pdfium
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Not PDF")
    pages = []
    pixels = 0
    document = pdfium.PdfDocument(raw)
    try:
        if not 1 <= len(document) <= MAX_PAGES:
            raise ValueError("Unsupported page count")
        for page in document:
            try:
                width, height = page.get_size()
                if not all(math.isfinite(x) and 0 < x <= 14400 for x in (width, height)):
                    raise ValueError("Unsupported page dimensions")
                scale = min(2, 2400 / max(width, height))
                pixels += math.ceil(width * scale) * math.ceil(height * scale)
                if pixels > MAX_PDF_PIXELS:
                    raise ValueError("PDF exceeds pixel budget")
                bitmap = page.render(scale=scale)
                try:
                    pages.append(bitmap.to_pil().convert("RGB"))
                finally:
                    bitmap.close()
            finally:
                page.close()
        output = io.BytesIO()
        # New raster-only PDF: no original attachments, actions, links, signatures or text layer.
        pages[0].save(output, format="PDF", save_all=True, append_images=pages[1:], resolution=144, quality=85)
        return output.getvalue()
    finally:
        document.close()
        for page in pages:
            page.close()


def main():
    # Linux deployment: bound native parser resource use and output. Not a security sandbox.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT, MAX_OUTPUT))
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    if not 0 < len(raw) <= MAX_INPUT:
        raise ValueError("Unsupported input size")
    kind = sys.argv[1]
    output = normalize_pdf(raw) if kind == "PDF" else normalize_image(raw, kind)
    if not 0 < len(output) <= MAX_OUTPUT:
        raise ValueError("Unsupported output size")
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never echo filenames, document data or parser exception text.
        sys.exit(1)
