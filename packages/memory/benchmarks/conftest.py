"""让评估协议测试从任意工作目录解析宿主工厂、同目录模块和共享源码。"""

import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]

for path in (PACKAGE / "benchmarks", PACKAGE, PACKAGE / "python" / "src", PACKAGE.parent / "vfs" / "python" / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
