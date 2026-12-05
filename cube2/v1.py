# v1 - 2×2×2 基础旋转 + 3D 可视化
# 固定角: 左-前-底 (LFB = Left-Front-Bottom), 只允许 U / R / B 三种转动
# 输出: 终端彩色展开图 或 cube_v1.webp
#
# uv run cube2/v1.py              # 默认存 cube2/cube_v1.webp
# uv run cube2/v1.py --cli        # 终端彩色展开图
# uv run cube2/v1.py --show       # GUI 弹窗 (需要图形界面)
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.render import arr_to_3d, cube3d_to_arr, show_3ds, show_arr
from cube2.config import DEMO_CUBE, LFD_COLORS, LFD_STICKERS, N
from cube2.moves import ROTATIONS

OUT_FILE = str(Path(__file__).resolve().parent / "cube_v1.webp")


def solve(cli: bool, do_show: bool) -> None:
    base = arr_to_3d(DEMO_CUBE)
    snaps = [base]
    titles = ["orig"]

    for name, fn in ROTATIONS.items():
        snap = fn(base)
        arr = cube3d_to_arr(snap, n=N)
        for (f, i, j), color in zip(LFD_STICKERS, LFD_COLORS):
            assert arr[f][i][j] == color, f"固定角被 {name} 破坏"
        snaps.append(snap)
        titles.append(name)

    if cli:
        for snap, title in zip(snaps, titles):
            print(f"\n=== {title} ===")
            show_arr(cube3d_to_arr(snap, n=N))
        return

    show_3ds(snaps, titles=titles, save_path=OUT_FILE, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(description="2×2×2 基础旋转 + 3D 展示")
    parser.add_argument("--cli", action="store_true", help="终端彩色展开图")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()
    solve(args.cli, args.show)


if __name__ == "__main__":
    main()
