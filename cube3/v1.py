# v1 目标: 基础旋转动作 + 3D 可视化展示
# 展示内容: 初始态 + 六种面旋转 (U/D/L/R/F/B), 3x3 十字固定布局
# 输出: 终端 color_print 展开 + cube_v1.webp
#
# uv run v1.py              # 默认存 cube_v1.webp (lossless, ~105 KB vs PNG 187 KB)
# uv run v1.py --show       # GUI 弹窗 (需要图形界面)
import argparse
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from config import CUBE, DEMO_CUBE
from utils import (
    arr_to_3d,
    cube3d_to_arr,
    draw_cube_3d,
    rotate_back,
    rotate_down,
    rotate_front,
    rotate_left,
    rotate_right,
    rotate_up,
    show_arr,
    valid,
)

# 写死的 demo 输出文件 (WebP lossless, 比 PNG 小 45%)
OUT_FILE = str(Path(__file__).resolve().parent / "cube_v1.webp")

# 十字布局对应顺序 [orig, F, B, L, R, U, D] + 标题
_CROSS_ITEMS = [
    ("orig", None),
    ("F", rotate_front),
    ("B", rotate_back),
    ("L", rotate_left),
    ("R", rotate_right),
    ("U", rotate_up),
    ("D", rotate_down),
]


def show_3d_cross(cube_3ds: list, save_path: str | None = None, do_show: bool = False) -> None:
    """v1 专属: 3x3 固定十字布局. 约定顺序 [orig, F, B, L, R, U, D]"""
    orig, F, B, L, R, U, D = cube_3ds[:7]

    fig = plt.figure(figsize=(12, 12))
    positions = [
        (0, 1, "U", U),
        (0, 2, "R", R),
        (1, 0, "B", B),
        (1, 1, "orig", orig),
        (1, 2, "F", F),
        (2, 0, "L", L),
        (2, 1, "D", D),
    ]
    for row, col, title, cube_3d in positions:
        ax = fig.add_subplot(3, 3, row * 3 + col + 1, projection="3d")
        draw_cube_3d(ax, cube_3d, title)

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=120, bbox_inches="tight", format="webp")
        print(f"[v1] WebP 已保存到 {save_path}")
    if do_show:
        plt.show()
    plt.close(fig)


def solve(cube: CUBE, *, do_show: bool = False) -> None:
    valid(cube)

    if not do_show:
        matplotlib.use("Agg")

    cube3d = arr_to_3d(cube)

    # 生成 7 个姿态 + 标题
    snapshots: list = []
    titles: list[str] = []
    for title, rot in _CROSS_ITEMS:
        snapshots.append(cube3d if rot is None else rot(cube3d))
        titles.append(title)

    # 终端 color_print 展开
    for snap, t in zip(snapshots, titles):
        print(f"\n=== {t} ===")
        show_arr(cube3d_to_arr(snap, 3))

    # WebP
    show_3d_cross(snapshots, save_path=OUT_FILE, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube 3D visualizer (cross layout)")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()

    solve(DEMO_CUBE, do_show=args.show)


if __name__ == "__main__":
    main()
