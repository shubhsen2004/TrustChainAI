from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from threading import Lock

from docx import Document
from PIL import Image, ImageOps
import pypdfium2 as pdfium
import pytesseract

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 12_000_000
PDF_LOCK = Lock()


def ocr(image: Image.Image) -> str:
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image is too large. Use an image under 12 megapixels.")
    windows_path = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if windows_path.exists():
        pytesseract.pytesseract.tesseract_cmd = str(windows_path)
    try:
        return pytesseract.image_to_string(ImageOps.exif_transpose(image).convert("RGB"), lang="eng", timeout=20)
    except (pytesseract.TesseractNotFoundError, RuntimeError) as exc:
        raise ValueError("OCR unavailable or timed out. Install Tesseract or use a clearer, smaller image.") from exc


def extract_upload(filename: str, content: bytes) -> dict:
    if not content or len(content) > MAX_BYTES:
        raise ValueError("Upload a non-empty file up to 10 MB.")
    suffix = Path(filename).suffix.lower()
    method = "text"
    try:
        if suffix == ".pdf":
            with PDF_LOCK, pdfium.PdfDocument(content) as pdf:
                if len(pdf) > 10:
                    raise ValueError("PDFs must contain at most 10 pages.")
                pages = []
                for page in pdf:
                    try:
                        textpage = page.get_textpage()
                        try:
                            text = textpage.get_text_range()
                        finally:
                            textpage.close()
                        if not text.strip():
                            scale = min(2.0, (MAX_PIXELS / (page.get_width() * page.get_height())) ** 0.5)
                            bitmap = page.render(scale=scale)
                            try:
                                text = ocr(bitmap.to_pil())
                            finally:
                                bitmap.close()
                            method = "ocr"
                        pages.append(text)
                    finally:
                        page.close()
                text = "\n".join(pages)
        elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
            with Image.open(BytesIO(content)) as image:
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Use single-page images or upload a multipage PDF.")
                text = ocr(image)
            method = "ocr"
        elif suffix == ".docx":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 20 * 1024 * 1024:
                    raise ValueError("Expanded Word document exceeds 20 MB.")
            document = Document(BytesIO(content))
            lines = [p.text for p in document.paragraphs]
            lines.extend(" | ".join(c.text for c in row.cells) for table in document.tables for row in table.rows)
            text = "\n".join(lines)
        elif suffix == ".doc":
            binary = shutil.which("antiword")
            if not binary:
                raise ValueError("Legacy DOC reader unavailable. Install antiword or save as DOCX.")
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "document.doc"
                path.write_bytes(content)
                result = subprocess.run([binary, str(path)], capture_output=True, timeout=20)
                if result.returncode:
                    raise ValueError("Cannot read this DOC file. Save it as DOCX and retry.")
                text = result.stdout.decode("utf-8", errors="replace")
        else:
            raise ValueError("Use PDF, DOC, DOCX, PNG, JPG, WEBP, BMP or TIFF.")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Cannot read this file. It may be damaged, encrypted or unsupported.") from exc
    if not text.strip():
        raise ValueError("No readable text found. Use a clear English document or photo.")
    if len(text) > 100_000:
        raise ValueError("Document text exceeds 100,000 characters. Split the document.")
    return {"text": text.strip(), "read_method": method}
