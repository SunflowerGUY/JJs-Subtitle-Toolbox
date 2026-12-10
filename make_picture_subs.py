r"""Draws picture_subs.png, the picture in "This film already has subtitles" when they're DVD or
Blu-ray pictures (28 Nov 2026): the disc and the text file from ARTWORK\ASS-not-supported.jpg,
with an OCR arrow between them. Run: python make_picture_subs.py"""
from PIL import Image, ImageDraw, ImageFont

art = Image.open(r"ARTWORK\ASS-not-supported.jpg").convert("RGB")
k = art.width / 1316   # the boxes below were measured on a picture 1316 wide
disc, text = (art.crop(tuple(round(v * k) for v in box))
              for box in ((52, 220, 350, 482), (990, 230, 1245, 442)))
S = 2                  # drawn at twice the size it's shown (640 x 290), for scaled screens
im = Image.new("RGB", (640 * S, 290 * S), art.getpixel((20, 20)))
d = ImageDraw.Draw(im)
font = lambda size: ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", size * S)


def mid(x, y, words, size, colour):
    d.text((x * S, y * S), words, font=font(size), fill=colour, anchor="mm")


def put(piece, x, y, width):
    piece = piece.resize((width * S, round(piece.height * width * S / piece.width)), Image.LANCZOS)
    im.paste(piece, (x * S - piece.width // 2, y * S - piece.height // 2))


put(disc, 135, 127, 220)
put(text, 505, 127, 215)
d.polygon([(x * S, y * S) for x, y in ((262, 114), (342, 114), (342, 96), (382, 127), (342, 158),
                                       (342, 140), (262, 140))], fill="#ffffff")
mid(320, 187, "OCR", 24, "#ffffff")
mid(135, 260, "Can't be previewed", 18, "#f87171")
mid(505, 260, "SRT you can use", 18, "#4ade80")
im.save("picture_subs.png")
