"""Capture responsive checks outside the repository. Visual review is still required."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from playwright.sync_api import sync_playwright
from vcard import ROOT, TEMPLATES, CATALOG, load, check_html, require

WIDTHS = {320: 740, 390: 844, 599: 900, 600: 900, 768: 1024, 1023: 900,
          1024: 768, 1366: 768, 1920: 1080}
LIMITS = {
    "name": (68, 80), "role": (30, 36), "heading": (28, 32), "body": (18, 18),
    "action": (17, 18), "caption": (14, 14), "footer": (15, 15),
    "feature": (25, 28), "nav": (16, 16), "row": (17, 18), "quote": (24, 28)
}
MEASURE = """() => {
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'
  const sizes = {}
  for (const e of document.querySelectorAll('[data-vc]')) {
    if (!visible(e)) continue
    const k = e.dataset.vc
    sizes[k] = Math.max(sizes[k] || 0, parseFloat(getComputedStyle(e).fontSize))
  }
  return {
    sizes, overflow: document.documentElement.scrollWidth - innerWidth,
    broken: [...document.images].filter(i => !i.complete || !i.naturalWidth)
                               .map(i => i.getAttribute('src') || '(empty)'),
    clipped: [...document.querySelectorAll('h1,h2,h3,p,button,[data-vc]')]
       .filter(e => visible(e) && e.clientWidth && e.scrollWidth > e.clientWidth + 2
                && ['hidden','clip'].includes(getComputedStyle(e).overflowX))
       .map(e => e.textContent.trim().slice(0,60))
  }
}"""


def layout_issues(width, result):
    issues = []
    for key in ("broken", "clipped"):
        if result[key]:
            issues.append([width, key, result[key]])
    if result["overflow"] > 1:
        issues.append([width, "overflow", result["overflow"]])
    if not result["sizes"].get("name"):
        issues.append([width, 'Missing visible data-vc="name"'])
    for key, px in result["sizes"].items():
        if width >= 600 and key in LIMITS and px > LIMITS[key][int(width >= 1024)] + 0.1:
            issues.append([width, key, px])
    return issues


def audit(tid, output, browser_path):
    entry = next((e for e in load(CATALOG)["entries"] if e["id"] == tid), None)
    require(entry is not None, "Unknown design")
    output = output.resolve()
    require(not output.is_relative_to(ROOT), "Keep test output outside the repository")
    folder = TEMPLATES / tid
    check_html(folder, load(folder / "A.json"))
    output.mkdir(parents=True, exist_ok=True)
    issues, results = [], {}
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        # Test only the runnable files, detached from A.json and the reference.
        site = Path(temp) / "index.html"
        shutil.copyfile(folder / "index.html", site)
        if (folder / "src").is_dir():
            shutil.copytree(folder / "src", site.parent / "src")
        browser = pw.chromium.launch(executable_path=browser_path, headless=True)
        for w, h in WIDTHS.items():
            page = browser.new_page(viewport={"width": w, "height": h}, offline=True,
                                    reduced_motion="reduce", device_scale_factor=1)
            page.on("pageerror", lambda e: issues.append([w, "JS error", str(e)]))
            page.on("request", lambda req: issues.append([w, "remote", req.url])
                    if req.url.startswith(("http://", "https://")) else None)
            page.goto(site.as_uri())
            page.evaluate("""async () => {
                await document.fonts.ready
                await Promise.all([...document.images].map(i => {
                  i.loading = 'eager'
                  return i.decode().catch(() => {})
                }))
            }""")
            page.screenshot(path=str(output / f"{w}.png"), full_page=True, animations="disabled")
            result = page.evaluate(MEASURE)
            results[w] = result
            issues.extend(layout_issues(w, result))
            page.close()
        browser.close()
    (output / "measurements.json").write_text(json.dumps({"checks": results, "issues": issues},
                                                        indent=2), encoding="utf-8")
    print(output)
    if issues:
        raise SystemExit(json.dumps(issues, indent=2))
    print(f"Static layout checks passed at {len(WIDTHS)} widths. Inspect screenshots and test controls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id")
    parser.add_argument("output", type=Path)
    parser.add_argument("--browser", help="Optional system Chromium or Chrome executable path")
    args = parser.parse_args()
    audit(args.id, args.output, args.browser)
