"""Prepare GitHub Pages with content-specific URLs for dashboard assets."""
import hashlib
import shutil
from pathlib import Path


def stage(source, target):
    shutil.copytree(source, target, dirs_exist_ok=True)
    index = target / "index.html"
    html = index.read_text()
    for name in ("app.js", "style.css", "night.js", "night.css", "midnight.css"):
        original = target / name
        version = hashlib.sha256(original.read_bytes()).hexdigest()[:16]
        asset = original.with_stem(f"{original.stem}-{version}")
        shutil.copyfile(original, asset)
        html = html.replace(f'"{name}"', f'"{asset.name}"')
    index.write_text(html)


if __name__ == "__main__":
    stage(Path("docs"), Path("_site"))
