"""Capture screenshots of every page of the running application with headless
Microsoft Edge (or Chrome). Used to illustrate the deliverables.

Usage (application running on http://127.0.0.1:8000):
    python scripts/capture_screenshots.py [--base http://127.0.0.1:8000] [--out docs/screenshots]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

PAGES = {
    "01_overview": "/",
    "02_analytics": "/analytics?customer=C002",
    "03_segmentation": "/segmentation",
    "04_recommendations": "/recommendations?customer=C002",
    "05_campaigns": "/campaigns",
    "06_tariffs": "/tariffs",
    "07_portal_display": "/portal?customer=C002&tab=display",
    "08_portal_web": "/portal?customer=C002&tab=portal",
    "09_portal_chat": "/portal?customer=C002&tab=chat&ask=How%20can%20I%20reduce%20my%20peak%20consumption%3F",
    "10_impact": "/impact",
    "11_technical": "/technical",
}

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "msedge", "google-chrome", "chromium", "chromium-browser",
]


def find_browser() -> str:
    for c in CANDIDATES:
        if Path(c).is_file() or shutil.which(c):
            return c
    raise SystemExit("No Edge/Chrome browser found")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default="docs/screenshots")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=1800)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    for name, path in PAGES.items():
        target = (out / f"{name}.png").resolve()
        subprocess.run([
            browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            f"--window-size={args.width},{args.height}", "--virtual-time-budget=20000",
            f"--screenshot={target}", args.base + path,
        ], check=False, capture_output=True, timeout=120)
        print(("ok   " if target.is_file() else "FAIL ") + str(target))


if __name__ == "__main__":
    main()
