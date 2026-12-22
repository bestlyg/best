"""Run the standalone programs copied from the checked-in AI and API guides."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "section,language,filename,expected",
    [
        ("Python 最小程序", "python", "hello.py", "42"),
        ("TypeScript 最小程序", "ts", "hello.mts", "42"),
        ("接入 Agent 和宿主命令", "python", "quote.py", '{"total":42}'),
        ("接入 Agent 和宿主命令", "ts", "quote.mts", '{"total":42}'),
    ],
)
def test_ai_guide(section, language, filename, expected):
    guide = (ROOT / "../../docs/public/llms.txt").read_text(encoding="utf-8-sig")
    _, heading, body = guide.partition(f"## {section}\n")
    assert heading, f"Missing section: {section}"
    run_example(body, section, language, filename, expected)


@pytest.mark.parametrize(
    "page,language,filename",
    [("python", "python", "notes.py"), ("typescript", "ts", "notes.mts")],
)
def test_api_guide(page, language, filename):
    guide = (ROOT / f"../../docs/api/{page}.mdx").read_text(encoding="utf-8")
    _, heading, body = guide.partition("## 安装与用法\n")
    assert heading
    run_example(body, page, language, filename, "hello")


def run_example(body, section, language, filename, expected):
    blocks = re.findall(
        rf"^```{language}\n(.*?)^```$", body.split("\n## ")[0], re.MULTILINE | re.DOTALL
    )
    assert len(blocks) == 1, f"Expected one {language} program in {section}"
    # Node resolves the local ESM package relative to the copied .mts file.
    with TemporaryDirectory(dir=ROOT) as directory:
        Path(directory, filename).write_text(blocks[0], encoding="utf-8")
        result = subprocess.run(
            [sys.executable if language == "python" else "node", filename],
            cwd=directory,
            check=False,
            text=True,
            capture_output=True,
            timeout=60,
        )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected
