"""Draws the disk image background (1x and 2x): a calm dark gradient, an arrow from the app to Applications,
and the install instruction. Run by build.command; the output goes to build/."""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

def draw(scale, version, out):
    W, H = 660 * scale, 420 * scale
    img = Image.new('RGB', (W, H))
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = (x / W) * 0.35 + (y / H) * 0.65
            px[x, y] = (int(18 + 16 * t), int(26 + 22 * t), int(48 + 40 * t))
    glow = Image.new('L', (W, H), 0); ImageDraw.Draw(glow).ellipse((W * .18, -H * .35, W * .82, H * .55), fill=70)
    img = Image.composite(Image.new('RGB', (W, H), (70, 110, 200)), img, glow.filter(ImageFilter.GaussianBlur(90 * scale)))
    d = ImageDraw.Draw(img)
    def font(size, bold=False):
        for name in ('/System/Library/Fonts/SFNS.ttf', '/System/Library/Fonts/Helvetica.ttc'):
            try: return ImageFont.truetype(name, size * scale, index=1 if bold and name.endswith('ttc') else 0)
            except OSError: pass
        return ImageFont.load_default()
    d.text((W / 2, 52 * scale), 'DENBOX AI', fill=(236, 241, 255), font=font(30, True), anchor='mm')
    d.text((W / 2, 86 * scale), 'Drag DENBOX AI into Applications to install', fill=(183, 196, 226), font=font(15), anchor='mm')
    y = 215 * scale  # arrow between the two icons (icons sit at x 170 and 490, y 215)
    d.line((262 * scale, y, 392 * scale, y), fill=(140, 170, 235), width=4 * scale)
    d.polygon([(400 * scale, y), (384 * scale, y - 11 * scale), (384 * scale, y + 11 * scale)], fill=(140, 170, 235))
    d.text((W / 2, 372 * scale), 'Version %s · Apple silicon · macOS 14 or later' % version, fill=(130, 145, 180), font=font(12), anchor='mm')
    d.text((W / 2, 392 * scale), 'Your chats stay on your Mac. Open “READ ME FIRST” for details.', fill=(130, 145, 180), font=font(12), anchor='mm')
    img.save(out, dpi=(72 * scale, 72 * scale))

if __name__ == '__main__':
    draw(1, sys.argv[1], sys.argv[2] + '/background.png'); draw(2, sys.argv[1], sys.argv[2] + '/background@2x.png')
