"""Lists rebuilt files with their sizes, then deletes them if you say yes."""

import shutil

from app.config import ROOT

REBUILT = ["data", "web/dist", "web/test-results", "web/playwright-report"]

found = [ROOT / name for name in REBUILT if (ROOT / name).is_dir()]
for folder in found:
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    print(f"{size / 1e6:8.1f} MB  {folder.relative_to(ROOT)}")
if not found:
    print("Nothing to delete.")
elif input("Delete these? Results and fixtures stay. [y/N] ").strip().lower() == "y":
    for folder in found:
        shutil.rmtree(folder)
    print("Deleted.")
