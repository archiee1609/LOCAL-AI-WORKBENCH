from pathlib import Path
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
LOGO_SOURCE = ROOT_DIR / "Logo.png"

OUT_DIRS = [
    ROOT_DIR / "frontend" / "public" / "icons",
    ROOT_DIR / "static" / "icons",
]

# Crisp vector representation of the LenAI black & red 3D sphere + white "L"
SVG_CONTENT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <radialGradient id="sphereBg" cx="38%" cy="30%" r="70%">
      <stop offset="0%" stop-color="#2a2d34" />
      <stop offset="55%" stop-color="#0b0c10" />
      <stop offset="100%" stop-color="#040406" />
    </radialGradient>
    <linearGradient id="redRibbon" x1="15%" y1="15%" x2="90%" y2="85%">
      <stop offset="0%" stop-color="#ff2e2e" />
      <stop offset="60%" stop-color="#e50914" />
      <stop offset="100%" stop-color="#990008" />
    </linearGradient>
    <linearGradient id="lGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" />
      <stop offset="100%" stop-color="#d8dee9" />
    </linearGradient>
  </defs>
  <rect width="512" height="512" rx="112" fill="#050507" />
  <circle cx="256" cy="256" r="208" fill="url(#sphereBg)" stroke="#ef4444" stroke-opacity="0.45" stroke-width="6" />
  <path d="M292 52 C412 84, 464 218, 412 332 C372 418, 250 456, 152 420 C248 426, 344 374, 370 288 C392 214, 356 122, 292 52 Z" fill="url(#redRibbon)" opacity="0.92" />
  <path d="M192 288 C268 272, 348 250, 418 220 C404 270, 358 308, 266 312 Z" fill="#ef4444" opacity="0.88" />
  <path d="M210 140 L264 140 L236 286 L342 286 L316 346 L160 346 Z" fill="url(#lGrad)" />
</svg>
"""


def _build_orb_avatar(logo: Image.Image, size: int = 256) -> Image.Image:
    """Crop tightly around the glossy 3D orb in Logo.png with an antialiased transparent circular mask."""
    # Measured sphere center & radius inside 1254x1254 Logo.png: cx=642, cy=592, r≈476
    scale = logo.width / 1254.0
    cx = 642.0 * scale
    cy = 592.0 * scale
    half = 486.0 * scale
    crop_box = (
        max(0, int(round(cx - half))),
        max(0, int(round(cy - half))),
        min(logo.width, int(round(cx + half))),
        min(logo.height, int(round(cy + half))),
    )
    cropped = logo.crop(crop_box).convert("RGBA")

    # Supersample mask at 4x for smooth antialiased circular edge
    ss = size * 4
    resized = cropped.resize((ss, ss), Image.Resampling.LANCZOS)
    mask = Image.new("L", (ss, ss), 0)
    ImageDraw.Draw(mask).ellipse([2, 2, ss - 3, ss - 3], fill=255)
    resized.putalpha(mask)
    return resized.resize((size, size), Image.Resampling.LANCZOS)


def _build_tile_icon(logo: Image.Image, size: int, *, maskable: bool = False) -> Image.Image:
    """Build supersampled rounded-square or full-bleed maskable app icon from Logo.png."""
    ss = size if maskable else size * 4
    canvas = Image.new("RGBA", (ss, ss), (5, 5, 8, 255))
    inner_ratio = 0.80 if maskable else 0.94
    inner_px = max(1, int(round(ss * inner_ratio)))
    offset = (ss - inner_px) // 2
    thumb = logo.convert("RGBA").resize((inner_px, inner_px), Image.Resampling.LANCZOS)
    canvas.paste(thumb, (offset, offset), thumb)

    if not maskable:
        radius = int(round(ss * 0.22))
        mask = Image.new("L", (ss, ss), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, ss - 1, ss - 1], radius=radius, fill=255)
        canvas.putalpha(mask)
        return canvas.resize((size, size), Image.Resampling.LANCZOS)
    return canvas


def generate_assets() -> None:
    if not LOGO_SOURCE.exists():
        raise FileNotFoundError(f"Expected logo source at {LOGO_SOURCE}")

    logo = Image.open(LOGO_SOURCE).convert("RGBA")
    orb_256 = _build_orb_avatar(logo, size=256)
    orb_256.save(ROOT_DIR / "static" / "lenai_logo_sm.png", "PNG", optimize=True)
    _build_orb_avatar(logo, size=512).save(ROOT_DIR / "static" / "lenai_logo.png", "PNG", optimize=True)

    icon_192 = _build_tile_icon(logo, 192, maskable=False)
    icon_512 = _build_tile_icon(logo, 512, maskable=False)
    icon_maskable = _build_tile_icon(logo, 512, maskable=True)

    assets_dir = ROOT_DIR / "assets"
    if assets_dir.exists():
        (assets_dir / "icon.svg").write_text(SVG_CONTENT, encoding="utf-8")

    for out_dir in OUT_DIRS:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "icon.svg").write_text(SVG_CONTENT, encoding="utf-8")
        orb_256.save(out_dir / "logo-sm.png", "PNG", optimize=True)
        icon_192.save(out_dir / "icon-192.png", "PNG", optimize=True)
        icon_512.save(out_dir / "icon-512.png", "PNG", optimize=True)
        icon_maskable.save(out_dir / "icon-maskable-512.png", "PNG", optimize=True)

    print("LenAI logo and PWA icons generated cleanly from Logo.png!")


if __name__ == "__main__":
    generate_assets()
