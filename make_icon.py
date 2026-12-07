# Рисует значок программы icon.ico (для EXE и установщика)
from PIL import Image, ImageDraw, ImageFont

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
grad = Image.new("RGBA", (S, S))
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S)
        r = int(0x7c + (0x00 - 0x7c) * t)
        g = int(0x4d + (0xbc - 0x4d) * t)
        b = int(0xff + (0xd4 - 0xff) * t)
        grad.putpixel((x, y), (r, g, b, 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((8, 8, 248, 248), radius=56, fill=255)
img.paste(grad, (0, 0), mask)
d = ImageDraw.Draw(img)
font = None
for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
    try:
        font = ImageFont.truetype(name, 150)
        break
    except OSError:
        pass
if font is None:
    font = ImageFont.load_default()
box = d.textbbox((0, 0), "D", font=font)
w, h = box[2] - box[0], box[3] - box[1]
d.text(((S - w) / 2 - box[0], (S - h) / 2 - box[1]), "D", font=font, fill="white")
img.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon.ico готов")
