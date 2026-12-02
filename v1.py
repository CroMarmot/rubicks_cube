# 初始化 到3维坐标的映射,旋转矩阵,3d展示 原始，前，后，左，右，上，下 的旋转
# uv init
# uv add numpy matplotlib colorama
# uv run v1.py              # 无 GUI 环境下会自动输出一张图片 cube_v1.png
# uv run v1.py --save xxx.png
# uv run v1.py --cli        # 命令行彩色展开图 (同 v0.py 风格)
# uv run v1.py --show       # 弹窗显示 (需要有 GUI)
from typing import Dict, List, Tuple
import argparse
import numpy as np
import matplotlib
import matplotlib.pyplot as plt

# ---- 可选的命令行彩色输出 (复用 v0 风格) ----
try:
  from colorama import Fore, Style
  _HAS_COLORAMA = True
except ImportError:
  _HAS_COLORAMA = False

#  U
# LFRB
#  D

#  0
# 1234
#  5

#   黄
# 蓝红绿橙
#   白
YELLOW = 0
BLUE = 1
RED = 2
GREEN = 3
ORANGE = 4
WHITE = 5

CUBE = List[List[List[int]]]  # ULFRBD
# [x][y][z] => (color,xyz扩展方向)
CUBE3D = Dict[int, Dict[int, Dict[int, Tuple[int, List[int]]]]]


def valid(cube) -> None:
  assert len(cube) == 6
  n = len(cube[0])
  for face in cube:
    assert len(face) == n
    for row in face:
      assert len(row) == n
      for v in row:
        assert 0 <= v and v < 6


# ---------- 命令行彩色输出 ----------
def color_print(v: int) -> None:
  if not _HAS_COLORAMA:
    print(v, end='')
    return
  v2c = {
      YELLOW: Fore.YELLOW,
      BLUE: Fore.BLUE,
      RED: Fore.RED,
      GREEN: Fore.GREEN,
      ORANGE: Fore.MAGENTA,  # 紫色, 品红
      WHITE: Fore.WHITE,
  }
  print(f'{v2c[v]}o{Style.RESET_ALL}', end='')


def show_arr(cube: CUBE) -> None:
  valid(cube)
  n = len(cube[0])
  # UP
  for i in range(n):
    for j in range(n):
      print(' ', end='')
    for j in range(n):
      color_print(cube[0][i][j])
    print()
  # LFRB
  for i in range(n):
    for k in range(1, 5):
      for j in range(n):
        color_print(cube[k][i][j])
    print()

  # DOWN
  for i in range(n):
    for j in range(n):
      print(' ', end='')
    for j in range(n):
      color_print(cube[5][i][j])
    print()


# ---------- 3D matplotlib 输出 ----------
#  3x3 布局 (魔方十字展开的位置):
#   空  U   R
#   B  orig F
#   L   D   空
def _draw_cube_3d(ax, cube_3d: CUBE3D, title: str, colors: List[str]) -> None:
  for x, yzv in cube_3d.items():
    for y, zv in yzv.items():
      for z, v in zv.items():
        c, dxyz = v
        dx, dy, dz = dxyz
        if dx == 0:
          X = np.array([[x, x], [x, x]])
          Y = np.array([[y - 1, y + 1], [y - 1, y + 1]])
          Z = np.array([[z - 1, z - 1], [z + 1, z + 1]])
        elif dy == 0:
          X = np.array([[x - 1, x + 1], [x - 1, x + 1]])
          Y = np.array([[y, y], [y, y]])
          Z = np.array([[z - 1, z - 1], [z + 1, z + 1]])
        elif dz == 0:
          X = np.array([[x - 1, x + 1], [x - 1, x + 1]])
          Y = np.array([[y - 1, y - 1], [y + 1, y + 1]])
          Z = np.array([[z, z], [z, z]])
        ax.plot_surface(X, Y, Z, color=colors[c])
  ax.set_title(title)
  ax.set_box_aspect((1, 1, 1))
  ax.axis('off')


def show_3ds(cube_3ds: List[CUBE3D], save_path: str | None = None, do_show: bool = False) -> None:
  colors = ['#FFFF00', '#0000FF', '#FF0000', '#00FF00', '#FF681F', '#FFFFFF']

  # 约定顺序: [orig, F, B, L, R, U, D]
  orig, F, B, L, R, U, D = cube_3ds[:7]

  fig = plt.figure(figsize=(12, 12))

  # 3x3: 空  U  R  /  B  orig  F  /  L  D  空
  positions: List[Tuple[int, int, str, CUBE3D]] = [
      (0, 1, 'U', U),
      (0, 2, 'R', R),
      (1, 0, 'B', B),
      (1, 1, 'orig', orig),
      (1, 2, 'F', F),
      (2, 0, 'L', L),
      (2, 1, 'D', D),
  ]

  for row, col, title, cube_3d in positions:
    ax = fig.add_subplot(3, 3, row * 3 + col + 1, projection='3d')
    _draw_cube_3d(ax, cube_3d, title, colors)

  fig.tight_layout()
  if save_path:
    fig.savefig(save_path, dpi=120, bbox_inches='tight')
    print(f'[v1] 图片已保存到 {save_path}')
  if do_show:
    plt.show()
  plt.close(fig)


# ---------- 3D 数据结构 ----------
def set_res(res: CUBE3D, x: int, y: int, z: int, v: Tuple[int, List[int]]) -> None:
  if x not in res:
    res[x] = {}
  if y not in res[x]:
    res[x][y] = {}
  res[x][y][z] = v


def arr_to_3d(cube: CUBE) -> CUBE3D:
  res: CUBE3D = {}

  n = len(cube[0])
  for i in range(n):
    for j in range(n):
      set_res(res, 2 * i - (n - 1), 2 * j - (n - 1), +
              n, (cube[0][i][j], [1, 1, 0]))  # UP
      set_res(res, 2 * j - (n - 1), -n, (n - 1) - 2 * i,
              (cube[1][i][j], [1, 0, 1]))  # LEFT
      set_res(res, +n, 2 * j - (n - 1), (n - 1) - 2 * i,
              (cube[2][i][j], [0, 1, 1]))  # FRONT
      set_res(res, (n - 1) - 2 * j, +n, (n - 1) - 2 * i,
              (cube[3][i][j], [1, 0, 1]))  # RIGHT
      set_res(res, -n, (n - 1) - 2 * j, (n - 1) - 2 * i,
              (cube[4][i][j], [0, 1, 1]))  # BACK
      set_res(res, (n - 1) - 2 * i, 2 * j - (n - 1), -
              n, (cube[5][i][j], [1, 1, 0]))  # DOWN
  return res


def rotateX(xyz: List[int]) -> List[int]:  # 绕着X轴转
  return np.matmul(np.array([xyz]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))[0]


def rotateY(xyz: List[int]) -> List[int]:  # 绕着Y轴转
  return np.matmul(np.array([xyz]), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))[0]


def rotateZ(xyz: List[int]) -> List[int]:  # 绕着Z轴转
  return np.matmul(np.array([xyz]), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))[0]


def rotateFilter(cube3d: CUBE3D, filter, rotateFn) -> CUBE3D:
  res = {}
  for x, yzv in cube3d.items():
    for y, zv in yzv.items():
      for z, v in zv.items():
        if filter(x, y, z):  # need rotate
          nx, ny, nz = rotateFn([x, y, z])
          set_res(res, nx, ny, nz, [v[0], rotateFn(v[1])])
        else:
          set_res(res, x, y, z, v)
  return res


def rotateFront(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: x > 0, rotateX)


def rotateBack(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: x < 0, rotateX)


def rotateLeft(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: y < 0, rotateY)


def rotateRight(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: y > 0, rotateY)


def rotateUp(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: z > 0, rotateZ)


def rotateDown(cube3d: CUBE3D) -> CUBE3D:
  return rotateFilter(cube3d, lambda x, y, z: z < 0, rotateZ)


def solve(cube: CUBE, *, save_path: str | None = None, do_show: bool = False, cli_only: bool = False) -> None:
  valid(cube)

  if cli_only:
    show_arr(cube)
    return

  # 无 GUI 环境自动切 Agg backend，避免 warning
  if not do_show:
    matplotlib.use('Agg')

  cube3d = arr_to_3d(cube)
  show_3ds([cube3d,
            rotateFront(cube3d),
            rotateBack(cube3d),
            rotateLeft(cube3d),
            rotateRight(cube3d),
            rotateUp(cube3d),
            rotateDown(cube3d)],
           save_path=save_path, do_show=do_show)


# ---------- 默认测试数据 ----------
DEMO_CUBE: CUBE = [
    [  # UP
        [RED, ORANGE, GREEN], [YELLOW, YELLOW, ORANGE], [BLUE, WHITE, ORANGE]
    ],
    [  # 左
        [BLUE, GREEN, YELLOW], [RED, BLUE, YELLOW], [WHITE, ORANGE, RED]
    ],
    [  # 前
        [ORANGE, RED, WHITE], [RED, RED, YELLOW], [YELLOW, WHITE, RED]
    ],
    [  # 右
        [BLUE, GREEN, WHITE], [BLUE, GREEN, BLUE], [WHITE, BLUE, YELLOW]
    ],
    [  # 后
        [ORANGE, YELLOW, YELLOW], [RED, ORANGE, GREEN], [ORANGE, BLUE, GREEN]
    ],
    [  # 下
        [GREEN, GREEN, BLUE], [WHITE, WHITE, ORANGE], [RED, WHITE, GREEN]
    ],
]


def main() -> None:
  parser = argparse.ArgumentParser(description='Rubik cube 3D visualizer')
  parser.add_argument('--cli', action='store_true', help='命令行彩色展开图输出')
  parser.add_argument('--show', action='store_true', help='弹窗显示 3D 图 (需要 GUI)')
  parser.add_argument('--save', type=str, default=None,
                      help='保存 3D 图到指定文件 (默认 cube_v1.png)')
  args = parser.parse_args()

  # 默认行为: 既不 --cli 也不 --show 也不 --save 时 → 保存到 cube_v1.png
  save_path = args.save
  do_show = args.show
  cli_only = args.cli
  if not cli_only and not do_show and save_path is None:
    save_path = 'cube_v1.png'

  solve(DEMO_CUBE, save_path=save_path, do_show=do_show, cli_only=cli_only)


if __name__ == '__main__':
  main()
