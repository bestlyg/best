"""Build a runnable ZIP from the VitePress output and link it from the site."""

import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/.vitepress/dist"
VERSION = json.loads((ROOT / "typescript/package.json").read_text())["version"]
ARCHIVE = ROOT / "dist" / f"best-sandbox-docs-{VERSION}.zip"
DOWNLOAD = SITE / "best-sandbox-docs.zip"


def main():
    docs = ROOT / "docs"
    for source in docs.rglob("*.md"):
        page = source.relative_to(docs).with_suffix(".html")
        if (
            not any(part.startswith(".") for part in page.parts)
            and not (SITE / page).is_file()
        ):
            raise FileNotFoundError(f"Build VitePress before packing {page}")
    ARCHIVE.parent.mkdir(exist_ok=True)
    with ZipFile(ARCHIVE, "w", ZIP_DEFLATED) as archive:
        archive.write(Path(__file__).with_name("preview_docs.py"), "__main__.py")
        for file in sorted(SITE.rglob("*")):
            # Keep repeated builds from embedding a copy of the previous ZIP.
            if file.is_file() and file != DOWNLOAD:
                archive.write(file, "best-sandbox/" + file.relative_to(SITE).as_posix())
    shutil.copyfile(ARCHIVE, DOWNLOAD)
    print(f"Preview with python3 {ARCHIVE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
