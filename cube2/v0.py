# v0 - 2×2×2 最简版本: 初始化 + 命令行彩色展开图
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.render import show_arr, valid
from cube2.config import DEMO_CUBE


def solve(cube) -> None:
    valid(cube)
    show_arr(cube)


solve(DEMO_CUBE)
