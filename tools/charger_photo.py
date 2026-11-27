"""Prepare one of SM's own charger photos for chargers.html.

  python3 tools/charger_photo.py <source.jpg> <card-id>-smN [x0,y0,x1,y1]

Writes img/chargers/<name>.jpg (max 1600 px, "© 2026 SM · laptop-specs" burned in, ALL metadata
stripped — iPhone photos can carry GPS) and img/chargers/<name>_t.jpg (480 × 360 thumbnail, "© SM").
The optional box (source pixels, ideally 4:3) picks the thumbnail area — aim it at the plug.
Then add "img/chargers/<name>.jpg | | SM | caption" to the card's `photos` column (max 2 per card,
own photos first).  Needs Pillow and DejaVu Sans Bold.
"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
TEXT, TEXT_T = '© 2026 SM · laptop-specs', '© SM'


def mark(im, text, frac):
    d = ImageDraw.Draw(im, 'RGBA'); W, H = im.size
    fs = max(14, int(min(W, H) * frac)); f = ImageFont.truetype(FONT, fs)
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f); tw, th = x1 - x0, y1 - y0
    pad, m = int(fs * 0.35), int(fs * 0.6)
    bx, by = W - tw - 2 * pad - m, H - th - 2 * pad - m
    d.rounded_rectangle((bx, by, bx + tw + 2 * pad, by + th + 2 * pad), radius=pad, fill=(0, 0, 0, 150))
    d.text((bx + pad - x0, by + pad - y0), text, font=f, fill=(255, 255, 255, 235))
    return im


def main(src, name, box=None):
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    W, H = im.size
    if box:
        box = tuple(int(v) for v in box.split(','))
    else:  # centred 4:3 crop
        w = min(W, H * 4 // 3); h = w * 3 // 4
        box = ((W - w) // 2, (H - h) // 2, (W + w) // 2, (H + h) // 2)
    th = im.crop(box).resize((480, 360), Image.LANCZOS)
    big = im.copy(); big.thumbnail((1600, 1600), Image.LANCZOS)
    out = 'img/chargers/' + name
    mark(big, TEXT, 0.036).save(out + '.jpg', 'JPEG', quality=82, optimize=True, progressive=True)  # no exif= → metadata dropped
    mark(th, TEXT_T, 0.075).save(out + '_t.jpg', 'JPEG', quality=80, optimize=True, progressive=True)
    print(out + '.jpg', big.size, '+ thumbnail')


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
