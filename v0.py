# v0 - 最简版本: 初始化 + 命令行彩色展开图
from config import CUBE, DEMO_CUBE
from utils import show_arr, valid


def solve(cube: CUBE) -> None:
    valid(cube)
    show_arr(cube)


solve(DEMO_CUBE)
