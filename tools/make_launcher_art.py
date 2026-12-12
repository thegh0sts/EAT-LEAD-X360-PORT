"""Makes the launcher's and installer's pictures (installer/art/) from the user's artwork (tools/art/eatlead_recomp.jpg,
"EAT LEAD: The Return of Matt Hazard RECOMP", 12 Dec), laid out as the WWOF launcher's (its tools/make_launcher_art.py):

  header_L.png 980x170  the launcher's top: the logo on the left, Matt in the middle, room on the right for the
                        launcher language, the update notice, PLAY and the version (PosterHeader "L")
  header_S.png 980x150  the installer's top: the same, smaller, the slogan on the right (PosterHeader "S")
  ground.png   980x120  the bottom the buttons stand on: dark smoke with a few embers, GROUND_TOP to
                        GROUND_BOTTOM (eatlead_installer.py) from top to bottom (GroundBar)

Needs Pillow. Run from the repo: python tools/make_launcher_art.py
"""
from pathlib import Path

import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "tools" / "art" / "eatlead_recomp.jpg"  # the user's PNG as a JPEG: under the leak scan's 1 MB
OUT = ROOT / "installer" / "art"
W = 980
BG = (18, 10, 7)  # eatlead_installer.BG
GROUND_TOP, GROUND_BOTTOM = (58, 34, 22), (20, 11, 7)  # eatlead_installer.GROUND_TOP / GROUND_BOTTOM
EDGE = (110, 62, 36)  # eatlead_installer.EDGE

LOGO_BOX = (345, 420, 1330, 941)  # EAT LEAD, the subtitle and RECOMP, between the gatling guns


def soft_mask(size, radius, blur):
    """A rounded rectangle, blurred: the edges of a piece of the artwork fade out."""
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((blur, blur, size[0] - blur, size[1] - blur), radius, fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur / 2))


def shade(pic, box, amount, blur):
    """pic darkened towards BG inside box (soft edges): calm places for the logo and the buttons."""
    m = Image.new("L", pic.size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, 40, fill=amount)
    return Image.composite(Image.new("RGB", pic.size, BG), pic, m.filter(ImageFilter.GaussianBlur(blur)))


def calm(part):
    """The logo's surroundings (grey smoke, buildings, the crowd) darkened towards BG; the copper letters, their
    black outlines and the flames stay as they are."""
    px = part.load()
    for y in range(part.height):
        for x in range(part.width):
            r, g, b = px[x, y]
            sat = max(r, g, b) - min(r, g, b)
            if sat < 60:  # greys: smoke, metal, the crowd
                k = 0.35 + 0.65 * sat / 60
                px[x, y] = tuple(int(c * k + bc * (1 - k)) for c, bc in zip((r, g, b), BG))
    return part


def header(src, height, logo_height, scene_x):
    # The scene: Matt, the flames and the smoke, from the top of the artwork, scaled so his head and shoulders fill
    # the height; set so he stands in the middle.
    s = height / 330
    scene = src.resize((int(src.width * s), int(src.height * s)), Image.LANCZOS)
    top = int(22 * s)
    pic = Image.new("RGB", (W, height), BG)
    pic.paste(scene.crop((0, top, scene.width, top + height)), (scene_x, 0))
    pic = ImageEnhance.Brightness(pic).enhance(0.85)
    # Calm and dark behind the logo (left) and the buttons (right).
    pic = shade(pic, (-80, -40, 330, height + 40), 200, 30)
    pic = shade(pic, (W - 240, -40, W + 80, height + 40), 225, 40)
    # The logo, its edges faded into the dark.
    logo = calm(src.crop(LOGO_BOX))
    logo = logo.resize((int(logo.width * logo_height / logo.height), logo_height), Image.LANCZOS)
    x, y = 14, (height - logo_height) // 2 - 4
    pic.paste(logo, (x, y), soft_mask(logo.size, 24, 8))
    # The bottom fades into the window's background (BG), where the tabs start.
    fade = Image.new("L", (W, height), 0)
    d = ImageDraw.Draw(fade)
    for row in range(height - 36, height):
        d.line([(0, row), (W, row)], fill=int(255 * ((row - (height - 36)) / 35) ** 1.5))
    return Image.composite(Image.new("RGB", (W, height), BG), pic, fade)


def ground(height=120):
    """GROUND_TOP to GROUND_BOTTOM with soft smoke on it (blurred noise, made here: the artwork has no strip without
    a figure or the logo in it), a few faint embers, and a thin copper edge at the top. Seeded: the same every run."""
    rng = random.Random(445007)
    smoke = Image.new("L", (W // 20, height // 20 + 1))
    smoke.putdata([rng.randrange(256) for _ in range(smoke.width * smoke.height)])
    smoke = smoke.resize((W, height), Image.BICUBIC).filter(ImageFilter.GaussianBlur(10))
    fine = Image.new("L", (W // 4, height // 4))
    fine.putdata([rng.randrange(256) for _ in range(fine.width * fine.height)])
    fine = fine.resize((W, height), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    pic = Image.new("RGB", (W, height))
    px, a, b = pic.load(), smoke.load(), fine.load()
    for y in range(height):
        t = y / (height - 1)
        base = [top + (bottom - top) * t for top, bottom in zip(GROUND_TOP, GROUND_BOTTOM)]
        for x in range(W):
            k = 1 + (a[x, y] - 128) / 255 * 0.7 + (b[x, y] - 128) / 255 * 0.15
            px[x, y] = tuple(max(0, min(255, int(c * k))) for c in base)
    glow = Image.new("RGB", (W, height), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    for _ in range(26):
        x, y, r = rng.randrange(W), rng.randrange(height // 3, height), rng.choice((1, 1, 2))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(rng.randrange(120, 200), rng.randrange(40, 80), 10))
    pic = ImageChops.add(pic, glow.filter(ImageFilter.GaussianBlur(1.2)))
    ImageDraw.Draw(pic).line([(0, 0), (W, 0)], fill=EDGE)
    return pic


def main():
    src = Image.open(SOURCE).convert("RGB")
    OUT.mkdir(parents=True, exist_ok=True)
    header(src, 170, 160, 175).save(OUT / "header_L.png")
    header(src, 150, 142, 150).save(OUT / "header_S.png")
    ground().save(OUT / "ground.png")
    for name in ("header_L.png", "header_S.png", "ground.png"):
        print(name, (OUT / name).stat().st_size)


if __name__ == "__main__":
    main()
