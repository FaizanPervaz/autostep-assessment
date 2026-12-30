"""Frames of a video, taken by a headless Edge of its own. Optional: needs playwright and Microsoft Edge.

    python fixtures/t2/video/take_frames.py VIDEO.mp4 OUTFOLDER 16
"""
import json, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

def frames(video: Path, out: Path, count: int) -> list:
    out.mkdir(parents=True, exist_ok=True)
    page_file = out / "player.html"
    page_file.write_text(f'<body style="margin:0"><video muted preload="auto" src="{video.resolve().as_uri()}"></video>', encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.goto(page_file.as_uri())
        page.wait_for_function("document.querySelector('video').readyState >= 2", timeout=60000)
        length, width, height = page.evaluate("(()=>{const v=document.querySelector('video');return [v.duration,v.videoWidth,v.videoHeight]})()")
        scale = min(1.0, 1280 / width)
        size = {"width": int(width * scale), "height": int(height * scale)}
        page.set_viewport_size(size)
        page.evaluate(f"(()=>{{const v=document.querySelector('video');v.style.width='{size['width']}px';v.style.height='{size['height']}px'}})()")
        taken = []
        for n in range(count):
            at = 0.2 + (length - 0.5) * n / (count - 1)
            page.evaluate("t => new Promise(done => {const v=document.querySelector('video'); v.onseeked=()=>requestAnimationFrame(()=>requestAnimationFrame(done)); v.currentTime=t})", at)
            name = out / f"{n + 1:02d}.png"
            page.locator("video").screenshot(path=str(name))
            taken.append({"file": name.name, "second": round(at, 1)})
        browser.close()
    (out / "frames.json").write_text(json.dumps({"seconds": length, "size": [width, height], "frames": taken}), encoding="utf-8")
    return taken

if __name__ == "__main__":
    taken = frames(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
    meta = json.loads((Path(sys.argv[2]) / "frames.json").read_text())
    print(len(taken), meta["seconds"], meta["size"])
