"""Uygulama ikonunu üretir: assets/icons/filescope.ico (+ .png). Gerekli: Pillow.

Kullanım:  python tools/make_icon.py
Amblem: koyu yuvarlatılmış kare üzerinde eşmerkezli 'scope' halkaları ve mavi tarama yayı.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets" / "icons"
S = 1024          # çizim boyutu (sonra küçültülür -> pürüzsüz kenarlar)
BG_TOP, BG_BOT = (28, 32, 40), (10, 11, 14)
BLUE, BLUE_LIGHT = (59, 130, 246), (110, 168, 255)
GRAY1, GRAY2 = (88, 96, 112), (138, 146, 160)


def make() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # degrade zemin
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.225), fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    c = S / 2
    # ince iç çerçeve
    d.rounded_rectangle([6, 6, S - 7, S - 7], radius=int(S * 0.22), outline=(255, 255, 255, 22), width=4)
    # kılavuz halkalar
    for r, col, w in ((0.36, GRAY1, 14), (0.225, GRAY2, 14)):
        R = S * r
        d.ellipse([c - R, c - R, c + R, c + R], outline=col + (255,), width=w)
    # mavi tarama yayı (saat 12'den sağa ~100 derece)
    R = S * 0.36
    def brush_arc(layer: Image.Image, radius_px: float, fill) -> None:
        dr = ImageDraw.Draw(layer)
        for i in range(0, 1051):               # -90° ... 15°, 0.1° adım: yuvarlak uçlu fırça
            ang = math.radians(-90 + i / 10)
            x, y = c + R * math.cos(ang), c + R * math.sin(ang)
            dr.ellipse([x - radius_px, y - radius_px, x + radius_px, y + radius_px], fill=fill)

    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    brush_arc(glow, 26, BLUE + (255,))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(22)))
    top = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    brush_arc(top, 20, BLUE + (255,))
    img = Image.alpha_composite(img, top)
    d = ImageDraw.Draw(img)
    # merkez nokta
    r0 = S * 0.07
    d.ellipse([c - r0, c - r0, c + r0, c + r0], fill=BLUE_LIGHT + (255,))
    # tarama çizgisi
    x2, y2 = c + R * math.cos(math.radians(15)), c + R * math.sin(math.radians(15))
    d.line([(c, c), (x2, y2)], fill=BLUE_LIGHT + (200,), width=10)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    img = make()
    img.resize((512, 512), Image.LANCZOS).save(OUT / "filescope.png")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    img.save(OUT / "filescope.ico", format="ICO", sizes=[(s, s) for s in sizes])
    print("Üretildi:", OUT / "filescope.ico", OUT / "filescope.png")


if __name__ == "__main__":
    main()
