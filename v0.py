# 支持初始状态 和 命令行展示当前状态
# uv init
# uv add colorama
# uv run v0.py
from typing import List
from colorama import Fore, Style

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


def valid(cube) -> None:
  assert len(cube) == 6
  n = len(cube[0])
  for face in cube:
    assert len(face) == n
    for row in face:
      assert len(row) == n
      for v in row:
        assert 0 <= v and v < 6


def color_print(v: int) -> None:
  v2c = {
      YELLOW: Fore.YELLOW,
      BLUE: Fore.BLUE,
      RED: Fore.RED,
      GREEN: Fore.GREEN,
      ORANGE: Fore.MAGENTA,  # 紫色, 品红
      WHITE: Fore.WHITE,
  }
  v2l = {
      YELLOW: 'Y',
      BLUE: 'B',
      RED: 'R',
      GREEN: 'G',
      ORANGE: 'O',
      WHITE: 'W',
  }
  print(f'{v2c[v]}{v2l[v]}{Style.RESET_ALL}', end='')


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


def solve(cube: CUBE) -> None:
  valid(cube)
  show_arr(cube)

# 按照 以下展开的 顺序
#  U
# LFRB
#  D
solve([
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
])