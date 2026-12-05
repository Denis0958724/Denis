"""Generate Svitlo-Planer app icon SVGs, PNG assets, and preview HTML.

УСТАРЕЛО (2026-12-05): этот генератор рисует прежнюю полосу дня. Актуальная иконка
v3 (лампа и карточка-закладка) лежит в design/app-icon/v3/ и уже в app/assets и
app/public/icons. Не запускайте с --apply: он скопирует старые PNG поверх v3.
Оставлен для истории; обновлять под v3 не нужно, пока не решено иначе.

Reads design palette from design/tokens.json so no hex colors are duplicated.
Outputs go to design/app-icon/ by default. --apply is disabled (see the
stale note above): this generator must not overwrite the v3 icons.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[2]
TOKENS_PATH = ROOT / "design" / "tokens.json"
APP_ICON_DIR = ROOT / "design" / "app-icon"
OUT_DIR = APP_ICON_DIR / "out"
PWA_OUT_DIR = OUT_DIR / "pwa"


def hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Convert #RRGGBB hex string to an RGBA tuple."""
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def load_palette() -> dict[str, str]:
    """Load required colors from design/tokens.json."""
    tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    light = tokens["color"]["light"]
    dark = tokens["color"]["dark"]
    return {
        "primary": light["primary"],
        "bg": light["bg"],
        "dark_bg": dark["bg"],
        "amber": dark["powerOn"],
        "on_primary": light["onPrimary"],
        "text": light["text"],
        "dark_text": dark["text"],
        "border": light["border"],
        "dark_border": dark["border"],
    }


def draw_daybar_mark(
    draw: ImageDraw.ImageDraw,
    size: int,
    *,
    frame_color: tuple[int, int, int, int],
    slot_color: tuple[int, int, int, int],
    marker_color: tuple[int, int, int, int],
    scale: float = 1.0,
    stroke_scale: float = 1.0,
) -> None:
    """Draw the stylized 24h day-bar emblem centered on a square canvas."""
    cx = size / 2.0
    cy = size / 2.0
    k = (size / 1024.0) * scale

    def sx(x: float) -> float:
        return cx + (x - 512.0) * k

    def sy(y: float) -> float:
        return cy + (y - 512.0) * k

    # Outer rounded frame of the day-bar (248..776, 384..640 on 1024 grid)
    stroke_w = max(1, round(36 * k * stroke_scale))
    draw.rounded_rectangle(
        [sx(248), sy(384), sx(776), sy(640)],
        radius=max(1, round(56 * k)),
        outline=frame_color,
        width=stroke_w,
    )

    # Two "power-on" amber blocks separated by an unlit "power-off" window
    slot_r = max(1, round(24 * k))
    draw.rounded_rectangle(
        [sx(296), sy(432), sx(480), sy(592)],
        radius=slot_r,
        fill=slot_color,
    )
    draw.rounded_rectangle(
        [sx(612), sy(432), sx(728), sy(592)],
        radius=slot_r,
        fill=slot_color,
    )

    # Vertical "now" line crossing the outage window
    marker_w = 28.0 * stroke_scale
    mx0 = 546.0 - marker_w / 2.0
    mx1 = 546.0 + marker_w / 2.0
    draw.rounded_rectangle(
        [sx(mx0), sy(328), sx(mx1), sy(696)],
        radius=max(1, round((marker_w / 2.0) * k)),
        fill=marker_color,
    )


def render_icon(
    target_size: int,
    *,
    mode: str,
    bg_color: tuple[int, int, int, int] | None,
    tile_color: tuple[int, int, int, int] | None = None,
    tile_margin: float = 0.0,
    tile_radius: float = 0.0,
    frame_color: tuple[int, int, int, int] | None = None,
    slot_color: tuple[int, int, int, int] | None = None,
    marker_color: tuple[int, int, int, int] | None = None,
    mark_scale: float = 1.0,
    stroke_scale: float = 1.0,
) -> Image.Image:
    """Render an icon at 4x supersampling and downsample with LANCZOS."""
    ss = 4
    hi = target_size * ss
    base = bg_color if bg_color is not None else (0, 0, 0, 0)
    img = Image.new("RGBA", (hi, hi), base)
    draw = ImageDraw.Draw(img)

    if tile_color is not None:
        m = tile_margin * hi
        r = round(tile_radius * hi)
        draw.rounded_rectangle([m, m, hi - m, hi - m], radius=r, fill=tile_color)

    if frame_color is not None and slot_color is not None and marker_color is not None:
        draw_daybar_mark(
            draw,
            hi,
            frame_color=frame_color,
            slot_color=slot_color,
            marker_color=marker_color,
            scale=mark_scale,
            stroke_scale=stroke_scale,
        )

    out = img.resize((target_size, target_size), Image.Resampling.LANCZOS)
    if mode == "RGB":
        rgb = Image.new("RGB", (target_size, target_size), base[:3])
        rgb.paste(out, (0, 0), out)
        return rgb
    return out


def build_svg_mark(frame_hex: str, slot_hex: str, marker_hex: str) -> str:
    """Return SVG elements for the 1024x1024 day-bar emblem."""
    return (
        f'  <rect x="248" y="384" width="528" height="256" rx="56" fill="none" stroke="{frame_hex}" stroke-width="36"/>\n'
        f'  <rect x="296" y="432" width="184" height="160" rx="24" fill="{slot_hex}"/>\n'
        f'  <rect x="612" y="432" width="116" height="160" rx="24" fill="{slot_hex}"/>\n'
        f'  <rect x="532" y="328" width="28" height="368" rx="14" fill="{marker_hex}"/>'
    )


def write_svgs(palette: dict[str, str]) -> None:
    """Write source SVG files for the app icon variants."""
    APP_ICON_DIR.mkdir(parents=True, exist_ok=True)
    primary = palette["primary"]
    bg = palette["bg"]
    amber = palette["amber"]
    white = palette["on_primary"]

    mark_color = build_svg_mark(bg, amber, bg)
    mark_mono = build_svg_mark(white, white, white)

    (APP_ICON_DIR / "app-icon.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">\n'
        f'  <rect width="1024" height="1024" fill="{primary}"/>\n'
        f"{mark_color}\n"
        f"</svg>\n",
        encoding="utf-8",
    )

    (APP_ICON_DIR / "android-background.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">\n'
        f'  <rect width="1024" height="1024" fill="{primary}"/>\n'
        f"</svg>\n",
        encoding="utf-8",
    )

    (APP_ICON_DIR / "android-foreground.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">\n'
        f"{mark_color}\n"
        f"</svg>\n",
        encoding="utf-8",
    )

    (APP_ICON_DIR / "android-monochrome.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="432" height="432" viewBox="0 0 1024 1024">\n'
        f"{mark_mono}\n"
        f"</svg>\n",
        encoding="utf-8",
    )

    (APP_ICON_DIR / "splash-icon.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">\n'
        f'  <rect x="112" y="112" width="800" height="800" rx="180" fill="{primary}"/>\n'
        f"{mark_color}\n"
        f"</svg>\n",
        encoding="utf-8",
    )


def write_pngs(palette: dict[str, str]) -> None:
    """Render all required PNG sizes into design/app-icon/out/."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PWA_OUT_DIR.mkdir(parents=True, exist_ok=True)

    c_primary = hex_to_rgba(palette["primary"])
    c_bg = hex_to_rgba(palette["bg"])
    c_amber = hex_to_rgba(palette["amber"])
    c_white = hex_to_rgba(palette["on_primary"])

    # iOS / universal 1024x1024 (no alpha channel, ~62% width for home screen legibility)
    render_icon(
        1024,
        mode="RGB",
        bg_color=c_primary,
        frame_color=c_bg,
        slot_color=c_amber,
        marker_color=c_bg,
        mark_scale=1.18,
    ).save(OUT_DIR / "icon.png", format="PNG", optimize=True)

    # Android adaptive icon layers
    render_icon(
        1024,
        mode="RGBA",
        bg_color=c_primary,
    ).save(OUT_DIR / "android-icon-background.png", format="PNG", optimize=True)

    render_icon(
        1024,
        mode="RGBA",
        bg_color=None,
        frame_color=c_bg,
        slot_color=c_amber,
        marker_color=c_bg,
    ).save(OUT_DIR / "android-icon-foreground.png", format="PNG", optimize=True)

    render_icon(
        432,
        mode="RGBA",
        bg_color=None,
        frame_color=c_white,
        slot_color=c_white,
        marker_color=c_white,
    ).save(OUT_DIR / "android-icon-monochrome.png", format="PNG", optimize=True)

    # Splash icon (works on both light and dark splash backgrounds)
    render_icon(
        1024,
        mode="RGBA",
        bg_color=None,
        tile_color=c_primary,
        tile_margin=112.0 / 1024.0,
        tile_radius=180.0 / 1024.0,
        frame_color=c_bg,
        slot_color=c_amber,
        marker_color=c_bg,
        mark_scale=0.92,
    ).save(OUT_DIR / "splash-icon.png", format="PNG", optimize=True)

    # Favicon 48x48 (slightly bolder and larger mark for small browser tabs)
    render_icon(
        48,
        mode="RGBA",
        bg_color=None,
        tile_color=c_primary,
        tile_margin=2.0 / 48.0,
        tile_radius=10.0 / 48.0,
        frame_color=c_bg,
        slot_color=c_amber,
        marker_color=c_bg,
        mark_scale=1.28,
        stroke_scale=1.25,
    ).save(OUT_DIR / "favicon.png", format="PNG", optimize=True)

    # PWA icons (RGB, solid primary background)
    for filename, sz, scale in [
        ("icon-192.png", 192, 1.08),
        ("icon-512.png", 512, 1.08),
        ("icon-512-maskable.png", 512, 0.94),
        ("apple-touch-icon.png", 180, 1.08),
    ]:
        render_icon(
            sz,
            mode="RGB",
            bg_color=c_primary,
            frame_color=c_bg,
            slot_color=c_amber,
            marker_color=c_bg,
            mark_scale=scale,
        ).save(PWA_OUT_DIR / filename, format="PNG", optimize=True)


def write_preview_html(palette: dict[str, str]) -> None:
    """Write preview HTML comparing all app icon sizes and Android adaptive masks."""
    html = f"""<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<title>App Icon Preview: Svitlo-Planer</title>
<style>
  body {{ margin: 0; font-family: Onest, sans-serif; color: {palette['text']}; background: {palette['bg']}; }}
  section {{ padding: 24px 32px; border-bottom: 1px solid {palette['border']}; }}
  section.dark {{ background: {palette['dark_bg']}; color: {palette['dark_text']}; border-bottom-color: {palette['dark_border']}; }}
  h1, h2 {{ margin: 0 0 16px; font-weight: 600; }}
  .row {{ display: flex; flex-wrap: wrap; gap: 24px; align-items: flex-end; }}
  figure {{ margin: 0; display: flex; flex-direction: column; align-items: center; gap: 8px; }}
  figcaption {{ font-size: 13px; opacity: 0.8; }}
  .mask-circle {{ width: 120px; height: 120px; border-radius: 999px; overflow: hidden; border: 1px solid {palette['border']}; }}
  .mask-rounded {{ width: 120px; height: 120px; border-radius: 26px; overflow: hidden; border: 1px solid {palette['border']}; }}
  .adaptive {{ position: relative; width: 120px; height: 120px; }}
  .adaptive img {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
  .checker {{ background: repeating-conic-gradient(#d8d4ca 0% 25%, #edeae2 0% 50%) 50% / 16px 16px; border-radius: 14px; }}
</style>
</head>
<body>
<section>
  <h1>Svitlo-Planer: App Icon System</h1>
  <div class="row">
    <figure><img src="out/icon.png" width="128" height="128" alt="iOS 1024"><figcaption>iOS 1024</figcaption></figure>
    <figure><div class="mask-circle"><div class="adaptive"><img src="out/android-icon-background.png" alt=""><img src="out/android-icon-foreground.png" alt=""></div></div><figcaption>Android Circle</figcaption></figure>
    <figure><div class="mask-rounded"><div class="adaptive"><img src="out/android-icon-background.png" alt=""><img src="out/android-icon-foreground.png" alt=""></div></div><figcaption>Android Squircle</figcaption></figure>
    <figure><div class="checker" style="padding:8px"><img src="out/android-icon-monochrome.png" width="104" height="104" alt="Monochrome"></div><figcaption>Android Monochrome</figcaption></figure>
    <figure><img src="out/splash-icon.png" width="120" height="120" alt="Splash"><figcaption>Splash (Light)</figcaption></figure>
  </div>
</section>
<section>
  <h2>PWA and Favicon Sizes</h2>
  <div class="row">
    <figure><img src="out/pwa/icon-512.png" width="128" height="128" alt="512"><figcaption>PWA 512</figcaption></figure>
    <figure><div class="mask-circle"><img src="out/pwa/icon-512-maskable.png" width="120" height="120" alt="Maskable"></div><figcaption>PWA Maskable</figcaption></figure>
    <figure><img src="out/pwa/icon-192.png" width="96" height="96" alt="192"><figcaption>PWA 192</figcaption></figure>
    <figure><img src="out/pwa/apple-touch-icon.png" width="90" height="90" alt="180"><figcaption>Apple Touch 180</figcaption></figure>
    <figure><img src="out/favicon.png" width="48" height="48" alt="48"><figcaption>Favicon 48</figcaption></figure>
    <figure><img src="out/favicon.png" width="32" height="32" alt="32"><figcaption>Favicon 32</figcaption></figure>
    <figure><img src="out/favicon.png" width="16" height="16" alt="16"><figcaption>Favicon 16</figcaption></figure>
  </div>
</section>
<section class="dark">
  <h2>Dark Background Check</h2>
  <div class="row">
    <figure><img src="out/splash-icon.png" width="128" height="128" alt="Splash dark"><figcaption>Splash (Dark)</figcaption></figure>
    <figure><div class="mask-rounded"><img src="out/icon.png" width="120" height="120" alt="Icon dark"></div><figcaption>Launcher (Dark)</figcaption></figure>
    <figure><img src="out/favicon.png" width="32" height="32" alt="Favicon dark"><figcaption>Favicon 32 (Dark)</figcaption></figure>
  </div>
</section>
</body>
</html>
"""
    (APP_ICON_DIR / "preview.html").write_text(html, encoding="utf-8")


def apply_to_app() -> None:
    """Copy generated PNGs into app/assets/ and app/public/icons/."""
    assets_dir = ROOT / "app" / "assets"
    public_icons_dir = ROOT / "app" / "public" / "icons"
    assets_dir.mkdir(parents=True, exist_ok=True)
    public_icons_dir.mkdir(parents=True, exist_ok=True)

    for name in [
        "icon.png",
        "android-icon-foreground.png",
        "android-icon-background.png",
        "android-icon-monochrome.png",
        "splash-icon.png",
        "favicon.png",
    ]:
        shutil.copy2(OUT_DIR / name, assets_dir / name)

    for p in PWA_OUT_DIR.glob("*.png"):
        shutil.copy2(p, public_icons_dir / p.name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Svitlo-Planer app icons.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="DISABLED (stale generator): would copy old-design PNGs over the v3 icons.",
    )
    args = parser.parse_args()
    if args.apply:
        parser.error(
            "stale generator: --apply is disabled (see docstring); "
            "the current icon is v3 in design/app-icon/v3/"
        )

    palette = load_palette()
    write_svgs(palette)
    write_pngs(palette)
    write_preview_html(palette)

    if args.apply:
        apply_to_app()
        print("Applied app icons to app/assets/ and app/public/icons/.")
    else:
        print(f"Generated app icons in {OUT_DIR}")


if __name__ == "__main__":
    main()
