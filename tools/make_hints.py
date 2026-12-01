# tools/make_hints.py [hints folder]: the main menu's "B Quit" hint in each of the game's languages (our own art).
#
# assets/hints/b_quit.png and b_quit_ps.png (19 Nov, 122x44) are the originals: the Xbox B disc / PlayStation circle
# and "Quit" in white. This keeps their discs (the left 48 px) and draws the label in each language beside it, in
# DejaVu Sans Condensed with a thin dark outline and a soft shadow (matched to the original "Quit" side by side,
# 1 Dec). Every image, the English ones too, is padded on the left to the same width with its content against the
# right edge, so one --menu_hint_pos (fixed at start) keeps the hint's right edge where it was for every language.
# Writes b_quit[_ps][_fr|_de|_it|_es].png; menu_quit.cpp lists them in --menu_hint_images in that order.
import os
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf"
S = 8                 # drawn at 8x, scaled down
H = 44
DISC_W = 48           # the originals' disc part
TEXT_X = 53.0         # label's left edge (the original "Quit" starts at 53)
CAP_TOP, BASE = 8.3, 33.0
STROKE, SHADOW = 0.4, (0.5, 0.7)
WIDTH = 200           # every image this wide (the longest label, "Beenden", is 191 px; 200 x 44 < 13,600)

LABELS = {"": "Quit", "_fr": "Quitter", "_de": "Beenden", "_it": "Esci", "_es": "Salir"}


def label(word):
    probe = ImageFont.truetype(FONT, 100 * S)
    d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    hb = d0.textbbox((0, 0), "H", font=probe)
    cap = (hb[3] - hb[1]) / 100 / S
    f = ImageFont.truetype(FONT, int(round((BASE - CAP_TOP) * S / cap)))
    hb = d0.textbbox((0, 0), "H", font=f)
    w = int(TEXT_X + d0.textlength(word, font=f) / S + STROKE + 3)
    img = Image.new("RGBA", (w * S, H * S), (0, 0, 0, 0))
    y = CAP_TOP * S - hb[1]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((TEXT_X * S + SHADOW[0] * S, y + SHADOW[1] * S), word, font=f, fill=(0, 0, 0, 150),
                            stroke_width=int(STROKE * S), stroke_fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(S * 0.8)))
    ImageDraw.Draw(img).text((TEXT_X * S, y), word, font=f, fill=(255, 255, 255, 255), stroke_width=int(STROKE * S),
                             stroke_fill=(40, 40, 40, 255))
    return img.resize((w, H), Image.LANCZOS)


def right_aligned(img):
    out = Image.new("RGBA", (WIDTH, H), (0, 0, 0, 0))
    out.alpha_composite(img, (WIDTH - img.width, 0))
    return out


def main(folder):
    for pad in ("", "_ps"):
        original = Image.open(os.path.join(folder, f"b_quit{pad}.png")).convert("RGBA")
        if original.width == WIDTH:  # already padded by an earlier run: take the 122 px original back out
            original = original.crop((WIDTH - 122, 0, WIDTH, H))
        disc = original.crop((0, 0, DISC_W, H))
        for lang, word in LABELS.items():
            if lang == "":
                img = original  # English: the original pixels, only padded
            else:
                img = label(word)
                img.alpha_composite(disc, (0, 0))
            assert img.width <= WIDTH, (word, img.width)
            out = os.path.join(folder, f"b_quit{pad}{lang}.png")
            right_aligned(img).save(out)
            print(out, word)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "assets/hints")
