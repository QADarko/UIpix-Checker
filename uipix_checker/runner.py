import os, json, yaml, asyncio, shutil
from typing import Dict, Any, List, Tuple
from PIL import Image, ImageChops, ImageDraw
import numpy as np

# Lazy import Playwright (sync API via asyncio runner)
from playwright.sync_api import sync_playwright

BASELINE_DIR = "screenshots/baseline"
CURRENT_DIR = "screenshots/current"
DIFF_DIR = "screenshots/diff"
REPORTS_DIR = "reports"

def ensure_dirs():
    for d in [BASELINE_DIR, CURRENT_DIR, DIFF_DIR, REPORTS_DIR]:
        os.makedirs(d, exist_ok=True)

def read_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def safe_name(id_: str) -> str:
    return "".join(c if c.isalnum() or c in "-._" else "_" for c in id_)

def snap_for_test(pw, test: Dict[str, Any], dest_dir: str, default_viewport: Dict[str, int]) -> str:
    id_ = test["id"]
    url = test["url"]
    selector = test.get("selector")
    full_page = test.get("full_page", False)
    path = os.path.join(dest_dir, f"{safe_name(id_)}.png")

    browser = pw.chromium.launch()
    # Per-test device emulation or DPR/viewport override
    device_name = test.get("device")
    dpr = test.get("deviceScaleFactor")
    viewport = test.get("viewport", default_viewport)
    if device_name:
        if device_name not in pw.devices:
            raise ValueError(f"Unknown device preset: {device_name}")
        dev = pw.devices[device_name]
        # If user overrides viewport, respect it; else use device viewport
        ctx_args = {**dev}
        if viewport:
            ctx_args["viewport"] = {"width": viewport["width"], "height": viewport["height"]}
        context = browser.new_context(**ctx_args)
    else:
        context = browser.new_context(
            viewport={"width": viewport["width"], "height": viewport["height"]},
            device_scale_factor=dpr if dpr is not None else 1,
        )
    page = context.new_page()
    page.goto(url, wait_until="networkidle", timeout=60000)

    if selector:
        el = page.wait_for_selector(selector, timeout=15000)
        el.screenshot(path=path)
    else:
        page.screenshot(path=path, full_page=full_page)

    context.close()
    browser.close()
    return path

def apply_masks(image: Image.Image, ignores: List[List[int]] | None):
    if not ignores:
        return image
    draw = ImageDraw.Draw(image)
    for rect in ignores:
        x, y, w, h = rect
        draw.rectangle([x, y, x + w, y + h], fill=(0,0,0))
    return image

def compare_images(baseline_path: str, current_path: str, diff_path: str) -> Tuple[float, int]:
    a = Image.open(baseline_path).convert("RGBA")
    b = Image.open(current_path).convert("RGBA")

    # Resize to common canvas if needed
    if a.size != b.size:
        max_w = max(a.width, b.width)
        max_h = max(a.height, b.height)
        a = a.crop((0,0,max_w,max_h)).resize((max_w,max_h))
        b = b.crop((0,0,max_w,max_h)).resize((max_w,max_h))

    a_arr = np.array(a)
    b_arr = np.array(b)

    diff_arr = np.any(a_arr != b_arr, axis=2)
    diff_count = int(np.sum(diff_arr))
    total = a.width * a.height
    ratio = diff_count / total if total else 1.0

    # Visual diff: highlight differences
    highlight = Image.new("RGBA", a.size, (255, 0, 0, 0))
    highlight_pixels = np.zeros((a.height, a.width, 4), dtype=np.uint8)
    # alpha 160 where different
    highlight_pixels[diff_arr] = [255, 0, 0, 160]
    highlight = Image.fromarray(highlight_pixels, mode="RGBA")
    blended = Image.alpha_composite(b, highlight)
    blended.save(diff_path)

    return ratio, diff_count

def init_project():
    ensure_dirs()
    cfg = "visreg.config.yaml"
    if not os.path.exists(cfg):
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("""threshold: 0.01
viewport:
  width: 1366
  height: 768
tests:
  - id: example_home
    url: https://example.com
    full_page: true
  - id: example_header
    url: https://example.com
    selector: "h1"
    ignore:
      - [0, 0, 500, 50]
""")
    # sample test readme
    with open(os.path.join("tests", "README.md"), "w", encoding="utf-8") as f:
        f.write("# Put any test-specific notes here.\n")
    print("Initialized visreg project. Edit visreg.config.yaml to add your tests.")
    return True

def snap_baseline(config_path: str) -> bool:
    ensure_dirs()
    cfg = read_config(config_path)
    viewport = cfg.get("viewport", {"width": 1366, "height": 768})
    with sync_playwright() as pw:
        for t in cfg["tests"]:
            # capture to CURRENT first, then copy to BASELINE if not present
            current_path = snap_for_test(pw, t, CURRENT_DIR, viewport)
            baseline_path = os.path.join(BASELINE_DIR, os.path.basename(current_path))
            if not os.path.exists(baseline_path):
                shutil.copyfile(current_path, baseline_path)
                print(f"[BASELINE] {t['id']} -> {baseline_path}")
            else:
                print(f"[SKIP] baseline exists for {t['id']}")
    return True

def run_tests(config_path: str, report_path: str) -> Tuple[bool, List[Dict[str, Any]]]:
    ensure_dirs()
    cfg = read_config(config_path)
    viewport = cfg.get("viewport", {"width": 1366, "height": 768})
    threshold = float(cfg.get("threshold", 0.0))

    results: List[Dict[str, Any]] = []

    with sync_playwright() as pw:
        for t in cfg["tests"]:
            id_ = t["id"]
            # current
            current_path = snap_for_test(pw, t, CURRENT_DIR, viewport)
            # apply masks if configured (mask applied to *both* baseline and current for fairness)
            baseline_path = os.path.join(BASELINE_DIR, f"{safe_name(id_)}.png")
            if not os.path.exists(baseline_path):
                print(f"[WARN] Missing baseline for {id_}. Consider running 'visreg snap' first.")
                # copy current to baseline for first run to avoid hard failure
                shutil.copyfile(current_path, baseline_path)

            # If ignores are defined, create masked copies for diffing
            ignores = t.get("ignore", [])
            masked_baseline = baseline_path
            masked_current = current_path
            if ignores:
                mb = os.path.join("screenshots", "baseline", f"{safe_name(id_)}__masked.png")
                mc = os.path.join("screenshots", "current", f"{safe_name(id_)}__masked.png")
                apply_masks(Image.open(baseline_path).convert("RGBA"), ignores).save(mb)
                apply_masks(Image.open(current_path).convert("RGBA"), ignores).save(mc)
                masked_baseline = mb
                masked_current = mc

            diff_path = os.path.join(DIFF_DIR, f"{safe_name(id_)}__diff.png")
            ratio, diff_count = compare_images(masked_baseline, masked_current, diff_path)
            passed = ratio <= threshold

            results.append({
                "id": id_,
                "url": t["url"],
                "baseline": os.path.relpath(baseline_path),
                "current": os.path.relpath(current_path),
                "diff": os.path.relpath(diff_path),
                "ratio": ratio,
                "diff_pixels": diff_count,
                "threshold": threshold,
                "passed": passed
            })

            status = "PASS" if passed else "FAIL"
            print(f"[{status}] {id_}: {ratio:.4%} (threshold {threshold:.2%})")

    # Write report
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    report_json = os.path.join(REPORTS_DIR, "results.json")
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(generate_html_report(results))

    ok = all(r["passed"] for r in results)
    return ok, [r for r in results if not r["passed"]]

def generate_html_report(results: List[Dict[str, Any]]) -> str:
    rows = []
    for r in results:
        rows.append(f"""
<tr class='{ 'pass' if r['passed'] else 'fail' }'>
  <td>{r['id']}</td>
  <td><a href="{r['url']}" target="_blank">open</a></td>
  <td>{r['ratio']:.2%}</td>
  <td>{r['threshold']:.2%}</td>
  <td>{'PASS' if r['passed'] else 'FAIL'}</td>
  <td><img src="../{r['baseline']}" alt="baseline" /></td>
  <td><img src="../{r['current']}" alt="current" /></td>
  <td><img src="../{r['diff']}" alt="diff" /></td>
</tr>
""")
    table = "\n".join(rows)
    html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<title>visreg-qa Report</title>
<style>
body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial; margin: 20px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 8px; vertical-align: top; }}
tr.pass {{ background: #f6ffed; }}
tr.fail {{ background: #fff1f0; }}
img {{ max-width: 300px; height: auto; border: 1px solid #ccc; }}
thead th {{ position: sticky; top: 0; background: #fafafa; }}
</style>
</head>
<body>
<h1>visreg-qa Report</h1>
<p>Total: {len(results)} | Passed: {sum(1 for r in results if r['passed'])} | Failed: {sum(1 for r in results if not r['passed'])}</p>
<table>
  <thead>
    <tr>
      <th>ID</th>
      <th>URL</th>
      <th>Diff %</th>
      <th>Threshold</th>
      <th>Status</th>
      <th>Baseline</th>
      <th>Current</th>
      <th>Diff</th>
    </tr>
  </thead>
  <tbody>
    {table}
  </tbody>
</table>
</body>
</html>
"""
    return html

def approve_current(config_path: str, approve_all: bool) -> bool:
    cfg = read_config(config_path)
    ids_to_approve = set(t["id"] for t in cfg["tests"])
    # If not approve_all, only approve those with passing result in last run
    results_path = os.path.join("reports", "results.json")
    if not approve_all and os.path.exists(results_path):
        with open(results_path, "r", encoding="utf-8") as f:
            results = json.load(f)
        ids_to_approve = {r["id"] for r in results if r.get("passed")}

    changed = 0
    for id_ in ids_to_approve:
        cur = os.path.join("screenshots", "current", f"{safe_name(id_)}.png")
        base = os.path.join("screenshots", "baseline", f"{safe_name(id_)}.png")
        if os.path.exists(cur):
            shutil.copyfile(cur, base)
            changed += 1

    print(f"Approved {changed} baselines.")
    return True
