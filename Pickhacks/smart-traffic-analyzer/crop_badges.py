"""
One-time utility: crops the 7-badge composite image into individual files.

Usage:
    python crop_badges.py

Expects:  assets/badges_composite.png   (the image with all 7 badges)
Outputs:  assets/badge_cars.png
          assets/badge_buses.png
          assets/badge_trucks.png
          assets/badge_pedestrians.png
          assets/badge_police.png
          assets/badge_ambulances.png
          assets/badge_announce.png
"""
from PIL import Image
import os

SRC = os.path.join(os.path.dirname(__file__), "assets", "Everything else.jpg")
OUT = os.path.join(os.path.dirname(__file__), "assets")

img = Image.open(SRC).convert("RGBA")
W, H = img.size
print(f"Composite image size: {W} x {H}")

# The composite has 2 rows:
#   Row 1 (top):    Cars | Buses | Trucks | Pedestrians   (4 badges)
#   Row 2 (bottom): Police | Ambulances | Announce        (3 badges, centered)
# We'll auto-detect badge bounding boxes via transparency/whitespace trimming.

# Strategy: divide into a grid, then trim each cell to content.
row1_top    = 0
row1_bottom = int(H * 0.52)
row2_top    = int(H * 0.48)
row2_bottom = H

# Row 1: 4 equal columns
col_w1 = W // 4
row1_badges = [
    ("badge_cars.png",        (0,           row1_top, col_w1,     row1_bottom)),
    ("badge_buses.png",       (col_w1,      row1_top, col_w1 * 2, row1_bottom)),
    ("badge_trucks.png",      (col_w1 * 2,  row1_top, col_w1 * 3, row1_bottom)),
    ("badge_pedestrians.png", (col_w1 * 3,  row1_top, W,          row1_bottom)),
]

# Row 2: 3 badges centered — estimate columns
margin2 = int(W * 0.04)
usable2 = W - 2 * margin2
col_w2  = usable2 // 3
row2_badges = [
    ("badge_police.png",     (margin2,              row2_top, margin2 + col_w2,     row2_bottom)),
    ("badge_ambulances.png", (margin2 + col_w2,     row2_top, margin2 + col_w2 * 2, row2_bottom)),
    ("badge_announce.png",   (margin2 + col_w2 * 2, row2_top, W - margin2,          row2_bottom)),
]

def trim_whitespace(im, threshold=240):
    """Trim near-white borders from an image."""
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    # Use alpha if present, otherwise luminance
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    diff = Image.new("L", im.size)
    for x in range(im.size[0]):
        for y in range(im.size[1]):
            r, g, b, a = im.getpixel((x, y))
            if a < 20 or (r > threshold and g > threshold and b > threshold):
                diff.putpixel((x, y), 0)
            else:
                diff.putpixel((x, y), 255)
    bbox = diff.getbbox()
    if bbox:
        return im.crop(bbox)
    return im

for name, box in row1_badges + row2_badges:
    crop = img.crop(box)
    crop = trim_whitespace(crop)
    # Make square by padding shorter side
    w, h = crop.size
    size = max(w, h)
    square = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    square.paste(crop, ((size - w) // 2, (size - h) // 2))
    # Resize to standard 200x200
    square = square.resize((200, 200), Image.LANCZOS)
    out_path = os.path.join(OUT, name)
    square.save(out_path, "PNG")
    print(f"  Saved {out_path}")

print("Done! All badges cropped.")
