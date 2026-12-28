"""Makes docs/demo.gif from a scripted walk through the app."""

import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from app.config import ROOT
from scripts.server import running_api

with running_api("recording", 22124) as (base, _), tempfile.TemporaryDirectory() as folder:
    subprocess.run(
        ["node", "--experimental-strip-types", "e2e/record.ts", base, folder],
        cwd=ROOT / "web",
        check=True,
    )
    shots = [
        Image.open(p).convert("RGB").resize((960, 600), Image.Resampling.LANCZOS)
        for p in sorted(Path(folder).glob("*.png"))
    ]
frames = [s.quantize(128, dither=Image.Dither.NONE) for s in shots]
out = ROOT / "docs" / "demo.gif"
frames[0].save(out, save_all=True, append_images=frames[1:], duration=2600, loop=0)
print(f"Saved {out.relative_to(ROOT)}, {len(frames)} steps, {out.stat().st_size // 1024} KB")
