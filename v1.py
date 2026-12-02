# v1 - 3D 可视化: 初始态 + 六种旋转, 3x3 十字固定布局
# 注意: show_3d_cross 是 v1 专属, 区别于 utils.show_3ds 的自适应网格
#
# uv run v1.py              # 默认存 cube_v1.png
# uv run v1.py --save xxx.png
# uv run v1.py --cli        # 命令行彩色展开图
# uv run v1.py --show       # GUI 弹窗
import argparse

import matplotlib
import matplotlib.pyplot as plt

from config import CUBE, DEMO_CUBE
from utils import (
  arr_to_3d,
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


def show_3d_cross(cube_3ds: list, save_path: str | None = None,
                  do_show: bool = False) -> None:
  """v1 专属: 3x3 固定十字布局. 约定顺序 [orig, F, B, L, R, U, D]"""
  orig, F, B, L, R, U, D = cube_3ds[:7]

  fig = plt.figure(figsize=(12, 12))
  positions = [
      (0, 1, 'U',    U),
      (0, 2, 'R',    R),
      (1, 0, 'B',    B),
      (1, 1, 'orig', orig),
      (1, 2, 'F',    F),
      (2, 0, 'L',    L),
      (2, 1, 'D',    D),
  ]
  for row, col, title, cube_3d in positions:
    ax = fig.add_subplot(3, 3, row * 3 + col + 1, projection='3d')
    draw_cube_3d(ax, cube_3d, title)

  fig.tight_layout()
  if save_path:
    fig.savefig(save_path, dpi=120, bbox_inches='tight')
    print(f'[v1] 图片已保存到 {save_path}')
  if do_show:
    plt.show()
  plt.close(fig)


def solve(cube: CUBE, *, save_path: str | None = None, do_show: bool = False, cli_only: bool = False) -> None:
  valid(cube)

  if cli_only:
    show_arr(cube)
    return

  if not do_show:
    matplotlib.use('Agg')

  cube3d = arr_to_3d(cube)
  show_3d_cross([cube3d,
                 rotate_front(cube3d), rotate_back(cube3d),
                 rotate_left(cube3d),  rotate_right(cube3d),
                 rotate_up(cube3d),    rotate_down(cube3d)],
                save_path=save_path, do_show=do_show)


def main() -> None:
  parser = argparse.ArgumentParser(description='Rubik cube 3D visualizer (cross layout)')
  parser.add_argument('--cli', action='store_true', help='命令行彩色展开图')
  parser.add_argument('--show', action='store_true', help='GUI 弹窗')
  parser.add_argument('--save', type=str, default=None, help='保存路径 (默认 cube_v1.png)')
  args = parser.parse_args()

  save_path = args.save
  do_show = args.show
  cli_only = args.cli
  if not cli_only and not do_show and save_path is None:
    save_path = 'cube_v1.png'

  solve(DEMO_CUBE, save_path=save_path, do_show=do_show, cli_only=cli_only)


if __name__ == '__main__':
  main()
