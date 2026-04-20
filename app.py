import io
import os
import base64
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import HTMLResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw, ImageFont
import numpy as np

app = FastAPI()

# ── Favicon: '@' on black, generated once at startup ─────────────────────────
_favicon_bytes: bytes | None = None


def _generate_favicon() -> bytes:
    size = 64
    img = Image.new("RGB", (size, size), (10, 10, 10))
    draw = ImageDraw.Draw(img)
    font = load_font(50)
    # Center the '@' using its bounding box
    bbox = draw.textbbox((0, 0), "@", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1]
    draw.text((x, y), "@", fill=(180, 140, 255), font=font)
    img = img.resize((32, 32), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="ICO", sizes=[(32, 32)])
    return buf.getvalue()

# Default character density set — ordered dense→light (bright→dim pixels)
DEFAULT_CHARS = "@80GCLft1i."

FONT_PATHS = [
    # Linux (server)
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
    # macOS (local dev)
    os.path.expanduser("~/Library/Fonts/JetBrainsMonoNerdFontMono-Regular.ttf"),
    "/System/Library/Fonts/SFNSMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/System/Library/Fonts/Supplemental/Courier New.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Last resort: PIL default bitmap (tiny, but won't crash)
    return ImageFont.load_default()


def measure_font(font: ImageFont.FreeTypeFont):
    """Return (char_w, char_h) for a monospace font."""
    try:
        bbox = font.getbbox("M")
        char_w = int(font.getlength("M"))
        char_h = bbox[3] - bbox[1]
        top_offset = bbox[1]
    except AttributeError:
        char_w, char_h = font.getsize("M")
        top_offset = 0
    return max(char_w, 1), max(char_h, 1), top_offset


def luminance(r: float, g: float, b: float) -> float:
    return 0.299 * r + 0.587 * g + 0.114 * b


def process_image(
    image_bytes: bytes,
    cell_size: int,
    threshold: int,
    chars: str,
    invert_map: bool,
) -> io.BytesIO:
    chars = chars.strip() or DEFAULT_CHARS
    char_list = list(chars)  # index 0 = densest/brightest

    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    font = load_font(cell_size)
    char_w, char_h, top_offset = measure_font(font)

    # Grid dimensions
    cols = max(img.width // char_w, 1)
    rows = max(img.height // char_h, 1)

    # Resize source to fit grid exactly
    img = img.resize((cols * char_w, rows * char_h), Image.LANCZOS)
    arr = np.array(img, dtype=np.float32)

    canvas = Image.new("RGB", (cols * char_w, rows * char_h), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    n_chars = len(char_list)

    for row in range(rows):
        y0 = row * char_h
        for col in range(cols):
            x0 = col * char_w
            cell = arr[y0 : y0 + char_h, x0 : x0 + char_w]
            avg = cell.mean(axis=(0, 1))
            r, g, b = float(avg[0]), float(avg[1]), float(avg[2])
            lum = luminance(r, g, b)

            if lum < threshold:
                continue  # black background — no character

            # Map luminance → char index
            # bright pixel → dense char (index 0); dim pixel → light char (last index)
            norm = lum / 255.0  # 0.0 = dark, 1.0 = bright
            if invert_map:
                norm = 1.0 - norm
            idx = min(int(norm * n_chars), n_chars - 1)
            char = char_list[idx]

            # Draw with the cell's average color
            draw.text(
                (x0, y0 - top_offset),
                char,
                fill=(int(r), int(g), int(b)),
                font=font,
            )

    out = io.BytesIO()
    canvas.save(out, format="PNG", optimize=False)
    out.seek(0)
    return out


# ── Serve the frontend ──────────────────────────────────────────────────────

@app.get("/favicon.ico")
async def favicon():
    global _favicon_bytes
    if _favicon_bytes is None:
        _favicon_bytes = _generate_favicon()
    return Response(content=_favicon_bytes, media_type="image/x-icon")


@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    with open(html_path, "r") as f:
        return f.read()


@app.post("/generate")
async def generate(
    file: UploadFile = File(...),
    cell_size: int = Form(12),
    threshold: int = Form(20),
    chars: str = Form(DEFAULT_CHARS),
    invert_map: bool = Form(False),
):
    image_bytes = await file.read()
    result = process_image(image_bytes, cell_size, threshold, chars, invert_map)
    return StreamingResponse(result, media_type="image/png")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
