"""Run the standalone programs copied from the checked-in AI and API guides."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "product,section,language,filename,expected",
    [
        ("store", "Python", "python", "hello.py", "['report.md']\nv2"),
        ("store", "TypeScript", "ts", "hello.mts", "[ 'report.md' ]\nv2"),
        ("memory", "Python", "python", "hello.py", "Project aurora"),
        ("memory", "TypeScript", "ts", "hello.mts", "Project aurora"),
        ("vfs", "Python 最小程序", "python", "hello.py", "ready"),
        ("vfs", "TypeScript 最小程序", "ts", "hello.mts", "ready"),
        ("sandbox", "Python 最小程序", "python", "hello.py", "42"),
        ("sandbox", "TypeScript 最小程序", "ts", "hello.mts", "42"),
        ("sandbox", "接入 Agent 和宿主命令", "python", "quote.py", '{"total":42}'),
        ("sandbox", "接入 Agent 和宿主命令", "ts", "quote.mts", '{"total":42}'),
    ],
)
def test_ai_guide(product, section, language, filename, expected):
    guide = (ROOT / "docs/public" / product / "llms.txt").read_text(
        encoding="utf-8-sig"
    )
    _, heading, body = guide.partition(f"## {section}\n")
    assert heading, f"Missing section: {section}"
    run_example(body.split("\n## ")[0], section, language, filename, expected)


@pytest.mark.parametrize(
    "page,language,filename",
    [("python", "python", "notes.py"), ("typescript", "ts", "notes.mts")],
)
def test_api_guide(page, language, filename):
    guide = (ROOT / f"docs/api/{page}.mdx").read_text(encoding="utf-8")
    _, heading, body = guide.partition("## 安装与用法\n")
    assert heading
    run_example(body, page, language, filename, "hello")


@pytest.mark.parametrize(
    "page,expected",
    [
        ("vfs/permissions", "ready"),
        ("vfs/sandbox", "HELLO"),
        ("memory/sandbox", "Project aurora\nread-only\nindex.md"),
        ("memory/sdk", "财务月\n已撤回"),
        ("memory/extensions", "approved: ledger\ndraft: ledger"),
        ("memory/views", "alice personal,team\nbob team\n团队周五提交报表。\nguest —"),
    ],
)
@pytest.mark.parametrize(
    "language,filename", [("python", "usage.py"), ("ts", "usage.mts")]
)
def test_file_guide(page, expected, language, filename):
    guide = (ROOT / f"docs/{page}.mdx").read_text(encoding="utf-8")
    run_example(guide, page, language, filename, expected)


@pytest.mark.parametrize(
    "page,expected",
    [
        ("plugin-system.mdx", "review.processor\nprofile.review\nprofile"),
        ("presets/qwen38-27b.mdx", "39 budget.rank profile\n39 host.ranker profile"),
    ],
)
def test_memory_concepts(page, expected):
    guide = (ROOT / "docs/memory" / page).read_text(encoding="utf-8")
    run_example(guide, page, "python", "usage.py", expected)


def run_example(body, section, language, filename, expected):
    blocks = re.findall(rf"^```{language}\n(.*?)^```$", body, re.MULTILINE | re.DOTALL)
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
