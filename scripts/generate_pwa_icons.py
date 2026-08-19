"""
Generate high-quality luxury PWA icons for AQAR CRM in multiple standard resolutions.
"""
import os
from PIL import Image, ImageDraw, ImageFont

ICONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'icons')
os.makedirs(ICONS_DIR, exist_ok=True)

def render_master_icon(is_maskable=False):
    size = 512
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    
    corner_radius = 0 if is_maskable else int(size * 0.22)
    
    bg = Image.new('RGB', (size, size), '#0f172a')
    bg_draw = ImageDraw.Draw(bg)
    
    for y in range(size):
        ratio = y / float(size)
        # Interpolate between deep royal navy (11, 19, 41) and luxury indigo (30, 58, 138)
        r = int(11 + (30 - 11) * ratio)
        g = int(19 + (58 - 19) * ratio)
        b = int(41 + (138 - 41) * ratio)
        bg_draw.line([(0, y), (size, y)], fill=(r, g, b))
    
    mask = Image.new('L', (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([(0, 0), (size, size)], radius=corner_radius, fill=255)
    
    img.paste(bg, (0, 0), mask)
    draw = ImageDraw.Draw(img)

    if not is_maskable:
        draw.rounded_rectangle([(2, 2), (size - 2, size - 2)], 
                               radius=corner_radius, 
                               outline=(59, 130, 246, 120), 
                               width=3)

    # Ambient glow
    center_x, center_y = size // 2, int(size * 0.44)
    glow_radius = 150
    draw.ellipse([center_x - glow_radius, center_y - glow_radius, 
                  center_x + glow_radius, center_y + glow_radius], 
                 fill=(37, 99, 235, 45))

    # Left Tower
    l_left, l_right, l_top, l_bottom = 125, 200, 185, 380
    draw.rectangle([l_left, l_top, l_right, l_bottom], fill=(30, 64, 175, 230), outline=(96, 165, 250, 220), width=3)
    for wy in range(l_top + 20, l_bottom - 20, 28):
        for wx in range(l_left + 14, l_right - 14, 22):
            draw.rectangle([wx, wy, wx + 10, wy + 14], fill=(147, 197, 253, 200))

    # Right Tower
    r_left, r_right, r_top, r_bottom = 312, 387, 155, 380
    draw.rectangle([r_left, r_top, r_right, r_bottom], fill=(29, 78, 216, 230), outline=(96, 165, 250, 220), width=3)
    for wy in range(r_top + 20, r_bottom - 20, 28):
        for wx in range(r_left + 14, r_right - 14, 22):
            draw.rectangle([wx, wy, wx + 10, wy + 14], fill=(147, 197, 253, 200))

    # Center Main Skyscraper Tower (Tallest, with angled gold roof)
    c_left, c_right, c_top, c_bottom = 205, 307, 115, 380
    spire_top = 75
    draw.polygon([(c_left + (c_right - c_left)//2, spire_top), (c_left, c_top), (c_right, c_top)], fill=(234, 179, 8, 255)) # Gold top
    draw.rectangle([c_left, c_top, c_right, c_bottom], fill=(37, 99, 235, 255), outline=(191, 219, 254, 255), width=4)
    
    # Glowing Windows
    for wy in range(c_top + 20, c_bottom - 20, 26):
        for wx in range(c_left + 16, c_right - 16, 24):
            draw.rectangle([wx, wy, wx + 12, wy + 14], fill=(254, 240, 138, 240))

    # Gold Base Line
    draw.line([(100, 382), (412, 382)], fill=(234, 179, 8, 240), width=4)

    # Gold Badge at bottom
    badge_y = 405
    badge_w = 230
    badge_h = 52
    bx1 = (size - badge_w) // 2
    bx2 = bx1 + badge_w
    by1 = badge_y
    by2 = by1 + badge_h
    
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=14, fill=(234, 179, 8, 255))
    
    try:
        font_path = "C:/Windows/Fonts/segoeuib.ttf"
        font = ImageFont.truetype(font_path, 28)
        draw.text((size // 2, by1 + badge_h // 2), "AQAR CRM", fill=(15, 23, 42, 255), anchor="mm", font=font)
    except Exception:
        draw.text((size // 2, by1 + badge_h // 2), "AQAR CRM", fill=(15, 23, 42, 255), anchor="mm")

    return img

def main():
    standard_master = render_master_icon(is_maskable=False)
    maskable_master = render_master_icon(is_maskable=True)

    sizes = [
        ('icon-72x72.png', 72, False),
        ('icon-96x96.png', 96, False),
        ('icon-128x128.png', 128, False),
        ('icon-144x144.png', 144, False),
        ('icon-152x152.png', 152, False),
        ('icon-192x192.png', 192, False),
        ('icon-384x384.png', 384, False),
        ('icon-512x512.png', 512, False),
        ('icon-maskable-192x192.png', 192, True),
        ('icon-maskable-512x512.png', 512, True),
        ('apple-touch-icon.png', 180, False),
        ('favicon-32x32.png', 32, False),
        ('favicon-16x16.png', 16, False),
        ('badge-72x72.png', 72, True),
    ]

    for filename, size, maskable in sizes:
        dest = os.path.join(ICONS_DIR, filename)
        source = maskable_master if maskable else standard_master
        if size == 512:
            resized = source
        else:
            resized = source.resize((size, size), Image.Resampling.LANCZOS)
        resized.save(dest, 'PNG', optimize=True)
        print(f"Generated: {dest} ({size}x{size})")

if __name__ == '__main__':
    main()
