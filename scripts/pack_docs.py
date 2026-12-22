"""Build a runnable ZIP from the Rspress output and link it from the site."""

import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "dist/site"
VERSION = json.loads((ROOT / "packages/sandbox/typescript/package.json").read_text())["version"]
ARCHIVE = ROOT / "dist" / f"best-sandbox-docs-{VERSION}.zip"
DOWNLOAD = SITE / "best-sandbox-docs.zip"


def main():
    docs = ROOT / "docs"
    for source in docs.rglob("*.md*"):
        if source.suffix not in (".md", ".mdx"):
            continue
        page = source.relative_to(docs)
        if any(part.startswith(".") for part in page.parts):
            continue
        for suffix in (".html", ".md"):
            target = SITE / page.with_suffix(suffix)
            if not target.is_file() or not target.stat().st_size:
                raise FileNotFoundError(f"Missing Rspress output for {target}")
    ARCHIVE.parent.mkdir(exist_ok=True)
    # A local preview can still be serving the previous ZIP by its open handle.
    # Replacing a finished archive keeps its central directory valid during rebuilds.
    with TemporaryDirectory(dir=ARCHIVE.parent) as staging:
        output = Path(staging) / ARCHIVE.name
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            archive.write(Path(__file__).with_name("preview_docs.py"), "__main__.py")
            for file in sorted(SITE.rglob("*")):
                if file.is_file() and file != DOWNLOAD:
                    archive.write(
                        file, "best/" + file.relative_to(SITE).as_posix()
                    )
        output.replace(ARCHIVE)
        shutil.copyfile(ARCHIVE, output)
        output.replace(DOWNLOAD)
    print(f"Preview with python3 {ARCHIVE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
