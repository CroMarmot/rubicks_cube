# 分阶段 DFS 求解魔方，分 8 个里程碑 (底面十字 → 底面四角 → ...)
# 输出：CLI 彩色展开图 / 3D 可视化 PNG / GUI 弹窗
#
# uv run v2.py                 # 默认: 存 3x3 PNG (初态 + step1..8 里程碑)
# uv run v2.py --save out.png
# uv run v2.py --cli           # 终端彩色展开图 (初态 + 每个里程碑后的展开)
# uv run v2.py --show          # GUI 弹窗 (需要图形界面)
# uv run v2.py --stop N        # 只求解到第 N 个里程碑 (默认 8)
from typing import Dict, List, Tuple
import argparse
import numpy as np
import matplotlib
import matplotlib.pyplot as plt

# ---- 可选的命令行彩色输出 ----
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

# progress 值 → 中文描述
_PROGRESS_NAME = {
    0: '初始状态',
    1: '底面十字-前边',
    2: '底面十字-前后',
    3: '底面十字-前左后',
    4: '底面十字 (四边齐)',
    5: '底面四角-前左',
    6: '底面四角-前左前右',
    7: '底面四角-前三',
    8: '底层完成',
}


def _progress_desc(p: int) -> str:
  return _PROGRESS_NAME.get(p, f'progress={p}')


# ---------- 基础校验 ----------
def valid(cube) -> None:
  assert len(cube) == 6
  n = len(cube[0])
  for face in cube:
    assert len(face) == n
    for row in face:
      assert len(row) == n
      for v in row:
        assert 0 <= v and v < 6


# ---------- 命令行彩色展开图 ----------
def color_print(v: int) -> None:
  if not _HAS_COLORAMA:
    print(v, end='')
    return
  v2c = {
      YELLOW: Fore.YELLOW,
      BLUE: Fore.BLUE,
      RED: Fore.RED,
      GREEN: Fore.GREEN,
      ORANGE: Fore.MAGENTA,
      WHITE: Fore.WHITE,
  }
  v2l = {
      YELLOW: 'Y', BLUE: 'B', RED: 'R',
      GREEN: 'G', ORANGE: 'O', WHITE: 'W',
  }
  print(f'{v2c[v]}{v2l[v]}{Style.RESET_ALL}', end='')


def show_arr(cube: CUBE) -> None:
  valid(cube)
  n = len(cube[0])
  for i in range(n):
    for _ in range(n):
      print(' ', end='')
    for j in range(n):
      color_print(cube[0][i][j])
    print()
  for i in range(n):
    for k in range(1, 5):
      for j in range(n):
        color_print(cube[k][i][j])
    print()
  for i in range(n):
    for _ in range(n):
      print(' ', end='')
    for j in range(n):
      color_print(cube[5][i][j])
    print()


def _cube3d_to_arr(cube3d: CUBE3D, n=3) -> CUBE:
  """把 CUBE3D 转回 CUBE (用于 --cli 展示里程碑)"""
  def dump_face(fn):
    face = []
    for i in range(n):
      row = []
      for j in range(n):
        x, y, z = fn(i, j, n)
        row.append(cube3d[x][y][z][0])
      face.append(row)
    return face
  return [
      dump_face(_up), dump_face(_left), dump_face(_front),
      dump_face(_right), dump_face(_back), dump_face(_down),
  ]


# ---------- 坐标辅助 ----------
def _up(i, j, n=3) -> List[int]:
  return [2 * i - (n - 1), 2 * j - (n - 1), + n]


def _left(i, j, n=3) -> List[int]:
  return [2 * j - (n - 1), -n, (n - 1) - 2 * i]


def _front(i, j, n=3) -> List[int]:
  return [+n, 2 * j - (n - 1), (n - 1) - 2 * i]


def _right(i, j, n=3) -> List[int]:
  return [(n - 1) - 2 * j, +n, (n - 1) - 2 * i]


def _back(i, j, n=3) -> List[int]:
  return [-n, (n - 1) - 2 * j, (n - 1) - 2 * i]


def _down(i, j, n=3) -> List[int]:
  return [(n - 1) - 2 * i, 2 * j - (n - 1), -n]


def set_cube(res: CUBE3D, xyz: List[int], v: Tuple[int, List[int]]) -> None:
  x, y, z = xyz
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
      set_cube(res, _up(i, j, n), [cube[0][i][j], [1, 1, 0]])
      set_cube(res, _left(i, j, n), [cube[1][i][j], [1, 0, 1]])
      set_cube(res, _front(i, j, n), [cube[2][i][j], [0, 1, 1]])
      set_cube(res, _right(i, j, n), [cube[3][i][j], [1, 0, 1]])
      set_cube(res, _back(i, j, n), [cube[4][i][j], [0, 1, 1]])
      set_cube(res, _down(i, j, n), [cube[5][i][j], [1, 1, 0]])
  return res


# ---------- 旋转 ----------
def rotateX(xyz: List[int]) -> List[int]:
  return np.matmul(np.array([xyz]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))[0]


def rotateY(xyz: List[int]) -> List[int]:
  return np.matmul(np.array([xyz]), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))[0]


def rotateZ(xyz: List[int]) -> List[int]:
  return np.matmul(np.array([xyz]), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))[0]


def rotateFilter(cube3d: CUBE3D, filter, rotateFn) -> CUBE3D:
  res = {}
  for x, yzv in cube3d.items():
    for y, zv in yzv.items():
      for z, v in zv.items():
        if filter(x, y, z):
          set_cube(res, rotateFn([x, y, z]), [v[0], rotateFn(v[1])])
        else:
          set_cube(res, [x, y, z], v)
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


# ---------- 里程碑进度 ----------
def progress(cube3d: CUBE3D) -> int:
  """只针对 3 阶魔方; 返回已完成的里程碑计数"""
  p = 0

  def c(xyz: List[int]) -> int:
    x, y, z = xyz
    return cube3d[x][y][z][0]

  # 底面十字
  if c(_left(2, 1)) == c(_left(1, 1)) and c(_down(1, 0)) == c(_down(1, 1)):
    p += 1
  if c(_front(2, 1)) == c(_front(1, 1)) and c(_down(0, 1)) == c(_down(1, 1)):
    p += 1
  if c(_right(2, 1)) == c(_right(1, 1)) and c(_down(1, 2)) == c(_down(1, 1)):
    p += 1
  if c(_back(2, 1)) == c(_back(1, 1)) and c(_down(2, 1)) == c(_down(1, 1)):
    p += 1
  if p != 4:
    return p

  # 底面四角
  if c(_left(2, 2)) == c(_left(1, 1)) and c(_front(2, 0)) == c(_front(1, 1)) and c(_down(0, 0)) == c(_down(1, 1)):
    p += 1
  if c(_front(2, 2)) == c(_front(1, 1)) and c(_right(2, 0)) == c(_right(1, 1)) and c(_down(0, 2)) == c(_down(1, 1)):
    p += 1
  if c(_right(2, 2)) == c(_right(1, 1)) and c(_back(2, 0)) == c(_back(1, 1)) and c(_down(2, 2)) == c(_down(1, 1)):
    p += 1
  if c(_back(2, 2)) == c(_back(1, 1)) and c(_left(2, 0)) == c(_left(1, 1)) and c(_down(2, 0)) == c(_down(1, 1)):
    p += 1

  return p  # 8 = 底层完成


# ---------- DFS 求解 ----------
# 标准魔方 notation: U/D/L/R/F/B (面顺时针), 数字2=180, '=逆时针
# 搜索顺序刻意与原版保持一致: U L F R B D
_OPS: List[Tuple[str, callable]] = [
    ('U', rotateUp),  ("U2", lambda x: rotateUp(rotateUp(x))),  ("U'", lambda x: rotateUp(rotateUp(rotateUp(x)))),
    ('L', rotateLeft), ("L2", lambda x: rotateLeft(rotateLeft(x))), ("L'", lambda x: rotateLeft(rotateLeft(rotateLeft(x)))),
    ('F', rotateFront),("F2", lambda x: rotateFront(rotateFront(x))),("F'", lambda x: rotateFront(rotateFront(rotateFront(x)))),
    ('R', rotateRight),("R2", lambda x: rotateRight(rotateRight(x))),("R'", lambda x: rotateRight(rotateRight(rotateRight(x)))),
    ('B', rotateBack), ("B2", lambda x: rotateBack(rotateBack(x))), ("B'", lambda x: rotateBack(rotateBack(rotateBack(x)))),
    ('D', rotateDown), ("D2", lambda x: rotateDown(rotateDown(x))), ("D'", lambda x: rotateDown(rotateDown(rotateDown(x)))),
]


def dfs(state_path: List[CUBE3D], op_path: List[str], remain: int, stop: int) -> bool:
  """dfs 同时维护 状态路径 和 操作路径"""
  if progress(state_path[-1]) >= stop:
    return True
  if remain <= 0:
    return False

  for name, op in _OPS:
    new_state = op(state_path[-1])
    state_path.append(new_state)
    op_path.append(name)
    if dfs(state_path, op_path, remain - 1, stop):
      return True
    state_path.pop()
    op_path.pop()
  return False


def solve_steps(cube3d: CUBE3D, stop: int) -> Tuple[List[CUBE3D], List[str]]:
  """返回 (状态序列, 操作名序列); states[0] = 输入, ops[i] 把 states[i] → states[i+1]"""
  states = [cube3d]
  ops: List[str] = []
  dep = 1
  while not dfs(states, ops, dep, stop):
    dep += 1
  return states, ops


# ---------- 3D matplotlib 绘制 ----------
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
  ax.set_title(title, fontsize=10)
  ax.set_box_aspect((1, 1, 1))
  ax.axis('off')


def show_3ds(cube_3ds: List[CUBE3D], titles: List[str] | None = None,
             save_path: str | None = None, do_show: bool = False) -> None:
  colors = ['#FFFF00', '#0000FF', '#FF0000', '#00FF00', '#FF681F', '#FFFFFF']
  cnt = len(cube_3ds)

  # ≤9 用 3x3 网格
  if cnt <= 9:
    rows, cols = 3, 3
    figsize = (12, 12)
  else:
    rows = int(np.ceil(np.sqrt(cnt)))
    cols = int(np.ceil(cnt / rows))
    figsize = (4 * cols, 4 * rows)

  fig = plt.figure(figsize=figsize)

  for i in range(cnt):
    ax = fig.add_subplot(rows, cols, i + 1, projection='3d')
    t = titles[i] if titles and i < len(titles) else f'step{i}'
    _draw_cube_3d(ax, cube_3ds[i], t, colors)

  # 空位隐藏
  for i in range(cnt, rows * cols):
    ax = fig.add_subplot(rows, cols, i + 1)
    ax.axis('off')

  fig.tight_layout()
  if save_path:
    fig.savefig(save_path, dpi=120, bbox_inches='tight')
    print(f'[v2] 图片已保存到 {save_path}')
  if do_show:
    plt.show()
  plt.close(fig)


# ---------- 求解主流程 ----------
def solve(cube: CUBE, *, stop: int = 8,
          save_path: str | None = None, do_show: bool = False,
          cli_only: bool = False) -> None:
  valid(cube)

  if not do_show and not cli_only:
    matplotlib.use('Agg')

  cube3d = arr_to_3d(cube)

  # snapshots: 每一次旋转后都拍一张 (首帧=初始状态)
  snapshots: List[CUBE3D] = [cube3d]
  titles: List[str] = ['init']
  milestones_reached: List[int] = [0]   # 哪些 milestone 对应哪些 snapshot

  cur = cube3d
  cur_progress = 0
  global_step = 0
  print(f'[v2] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})')

  for dst_milestone in range(1, stop + 1):
    if progress(cur) >= dst_milestone:
      continue  # 已经过了
    states, ops = solve_steps(cur, dst_milestone)
    print(f'  milestone {dst_milestone} [{_progress_desc(dst_milestone)}]: {len(ops)} 步  '
          f'= {" ".join(ops)}')
    # states[0] 是当前 cur (已经加进 snapshots 了), 把 states[1:] 逐一加入
    for s, name in zip(states[1:], ops):
      global_step += 1
      snapshots.append(s)
      titles.append(f'#{global_step}  {name}')
    milestones_reached.extend([dst_milestone] * len(states[1:]))
    cur = states[-1]
    cur_progress = progress(cur)

  print(f'\n[v2] 完成! 共 {global_step} 步, 最终 progress={cur_progress} [{_progress_desc(cur_progress)}]')

  if cli_only:
    for i, (snap, t) in enumerate(zip(snapshots, titles)):
      p = progress(snap)
      print(f'\n=== {t}  (progress={p} {_progress_desc(p)}) ===')
      show_arr(_cube3d_to_arr(snap))
    return

  show_3ds(snapshots, titles=titles, save_path=save_path, do_show=do_show)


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
  parser = argparse.ArgumentParser(description='Rubik cube DFS solver (milestone-wise)')
  parser.add_argument('--cli', action='store_true', help='命令行彩色展开图输出')
  parser.add_argument('--show', action='store_true', help='弹窗显示 3D 图 (需要 GUI)')
  parser.add_argument('--save', type=str, default=None,
                      help='保存 3D 图到指定文件 (默认 cube_v2.png)')
  parser.add_argument('--stop', type=int, default=8,
                      help='求解到第几个里程碑 (默认 8)')
  args = parser.parse_args()

  save_path = args.save
  do_show = args.show
  cli_only = args.cli
  if not cli_only and not do_show and save_path is None:
    save_path = 'cube_v2.png'

  solve(DEMO_CUBE, stop=args.stop,
        save_path=save_path, do_show=do_show, cli_only=cli_only)


if __name__ == '__main__':
  main()
