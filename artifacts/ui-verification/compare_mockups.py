"""Side-by-side + structural diff of the 11 mockups vs live screenshots.

Usage: python compare_mockups.py   (run from this folder; reads ../../design)
Score = mean absolute grey-level difference after both images are scaled to 1672x941 and blurred
(blurring makes the score track layout/colour blocks rather than anti-aliasing or text glyphs).
It is a coarse layout signal, not a pixel-perfect certification: data values legitimately differ.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1] / "design"
PAIRS = [
    ("Bảng điều khiển nghiên cứu Speech AI Lab.png", "01_dashboard_overview"),
    ("Ảnh ChatGPT 22_58_15 9 thg 12, 2026.png", "02_dashboard_models"),
    ("Bảng điều khiển nghiên cứu nhận diện giọng nói.png", "03_dashboard_techniques"),
    ("Bảng điều khiển Speech AI Lab Việt Nam.png", "04_dashboard_combinations"),
    ("Bảng điều khiển nghiên cứu Speech AI Lab (1).png", "05_dashboard_optimizer"),
    ("a29f0e14-6aaf-4a2b-baa0-d2fc8f17ca31.png", "06_experiments_live"),
    ("158c048c-893a-4187-afd4-d68b4d69afa9.png", "07_datasets_list"),
    ("849fc69a-e9ef-41b9-b013-7dd474af5bab.png", "08_dataset_detail"),
    ("60689564-0634-4ba6-8311-a45e4fd4dd9b.png", "09_benchmark_step2"),
    ("0e6ff189-09b4-4fb2-8493-c926c253159e.png", "10_benchmark_step3"),
    ("59614514-2110-483d-ba0b-54783aad6dd9.png", "11_models_tech"),
]
W, H = 1672, 941
out = HERE / "compare"
out.mkdir(exist_ok=True)
results = []
for mock_name, shot in PAIRS:
    m = Image.open(DESIGN / mock_name).convert("RGB").resize((W, H))
    s = Image.open(HERE / f"{shot}.png").convert("RGB").resize((W, H))
    blur = ImageFilter.GaussianBlur(6)
    d = ImageChops.difference(m.convert("L").filter(blur), s.convert("L").filter(blur))
    score = round(ImageStat.Stat(d).mean[0] / 255 * 100, 2)
    side = Image.new("RGB", (W * 2 + 10, H + 30), "white")
    side.paste(m, (0, 30)); side.paste(s, (W + 10, 30))
    dr = ImageDraw.Draw(side)
    dr.text((8, 8), f"MOCKUP: {mock_name}", fill="black")
    dr.text((W + 18, 8), f"LIVE: {shot}.png   (layout diff {score}%)", fill="black")
    side.resize((W, (H + 30) // 2)).save(out / f"{shot}_side_by_side.png")
    results.append({"mockup": f"design/{mock_name}", "screenshot": f"{shot}.png", "layout_diff_pct": score})
(HERE / "compare" / "scores.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
for r in results:
    sys.stdout.buffer.write(f"{r['layout_diff_pct']:6.2f}%  {r['screenshot']}\n".encode())
