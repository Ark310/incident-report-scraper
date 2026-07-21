"""One-off: draw a Contoso-branded INCIDENT app mark (brand tile + white alert
triangle with exclamation) and save a multi-size .ico — visually distinct from
the KB scraper's ice-scraper icon.
Run: venv\\Scripts\\python.exe _make_incident_icon.py"""
from pathlib import Path
from PIL import Image, ImageDraw

BRAND = (81, 99, 158, 255)     # #51639e
WARM = (222, 155, 111, 255)    # #de9b6f accent
WHITE = (255, 255, 255, 255)
S = 1024

def draw() -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = S // 10
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=S // 7, fill=BRAND)
    # warm alert triangle
    cx = S // 2
    top, bot = int(S * 0.26), int(S * 0.74)
    d.polygon([(cx, top), (int(S * 0.76), bot), (int(S * 0.24), bot)], fill=WARM)
    # white exclamation
    bar_w = S // 22
    d.rounded_rectangle([cx - bar_w, int(S * 0.40), cx + bar_w, int(S * 0.60)],
                        radius=bar_w, fill=WHITE)
    d.ellipse([cx - bar_w, int(S * 0.63), cx + bar_w, int(S * 0.63) + 2 * bar_w], fill=WHITE)
    return im

def main() -> None:
    out = Path(__file__).parent / "incident_scraper" / "assets" / "incident_icon.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    icon = draw().resize((256, 256), Image.LANCZOS)
    icon.save(out, format="ICO",
              sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"wrote {out}")

if __name__ == "__main__":
    main()
