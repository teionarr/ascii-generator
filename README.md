# ASCII Art Generator

Turn any image into colored ASCII art. Upload a picture, tweak a few knobs, download a PNG where every pixel is a character.

```
  @@@@     80GG     ....
 @@@@@@   8800GG    ....
 @@@@@@   8000CC    ....
```

## Features

- **Color-preserving** — each glyph is painted with the average color of the cell it replaces
- **Tunable density** — cell size, brightness threshold, custom character ramp, and inverted mapping
- **Monospace-aware** — measures your font to lay out a perfect grid
- **Self-contained** — one FastAPI server, one HTML page, no build step

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:8000.

## Stack

FastAPI · Pillow · NumPy · vanilla HTML/CSS/JS

## Knobs

| Param        | What it does                                     |
| ------------ | ------------------------------------------------ |
| `cell_size`  | Font size per cell — bigger = chunkier art        |
| `threshold`  | Luminance below this stays black (no character)   |
| `chars`      | Density ramp, ordered dense → light (`@80GCLft1i.`) |
| `invert_map` | Flip which end of the ramp maps to bright pixels  |
