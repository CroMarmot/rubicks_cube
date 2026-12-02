# v3 目标: 完整 DFS 求解 (底层 + 第二层), 带剪枝优化
# 底层同 v2, 扩展到第二层四个棱 (progress 8→28)
# dfs 里有两层剪枝: 同面跳过 + 同轴乱序跳过 (原版 v3 独有)
#
# uv run v3.py --stop 8      # 先解到底层完成 (和 v2 等价, 验证剪枝无误)
# uv run v3.py --stop 4 --cli
# uv run v3.py --stop 28     # 完整解到底层 + 第二层 (可能很久)
# uv run v3.py --show        # GUI 弹窗
import argparse

import matplotlib

from config import (
  CUBE,
  CUBE3D,
  face_back,
  face_down,
  face_front,
  face_left,
  face_right,
  face_up,
)
from utils import (
  arr_to_3d,
  cube3d_to_arr,
  rotate_back,
  rotate_down,
  rotate_front,
  rotate_left,
  rotate_right,
  rotate_up,
  show_3ds,
  show_arr,
  valid,
)

# v3 专用更打乱的初始魔方 (比 DEMO_CUBE 深, 需要解到底层再进第二层)
DEMO_CUBE_V3: CUBE = [
    [[0, 0, 1], [4, 0, 0], [0, 0, 4]],
    [[1, 0, 2], [4, 1, 3], [1, 1, 1]],
    [[3, 3, 0], [2, 2, 1], [2, 2, 2]],
    [[3, 1, 2], [2, 3, 4], [3, 3, 3]],
    [[0, 2, 4], [3, 4, 1], [4, 4, 4]],
    [[5, 5, 5], [5, 5, 5], [5, 5, 5]],
]

# 里程碑描述 (v3 独有, 只写到 8 就好, 第二层 9-28 数字过密)
_PROGRESS_NAME: dict[int, str] = {
    0: '初始状态',
    1: '底面十字-前边', 2: '底面十字-前后', 3: '底面十字-前左后',
    4: '底面十字 (四边齐)',
    5: '底面四角-前左', 6: '底面四角-前左前右', 7: '底面四角-前三',
    8: '底层完成',
    13: '第二层 1/4', 18: '第二层 2/4', 23: '第二层 3/4',
    28: '底层 + 第二层全完成',
}


def _progress_desc(p: int) -> str:
  return _PROGRESS_NAME.get(p, f'progress={p}')


# 写死的 demo 输出文件
OUT_FILE = 'cube_v3.webp'


# ---------- progress (扩展到底层 + 第二层, 0-28) ----------
def progress(cube3d: CUBE3D) -> int:
  """只针对 3 阶魔方"""
  p = 0

  def c(xyz: list[int]) -> int:
    x, y, z = xyz
    return cube3d[x][y][z][0]

  # 底面十字
  if c(face_left(2, 1)) == c(face_left(1, 1)) and c(face_down(1, 0)) == c(face_down(1, 1)):
    p += 1
  if c(face_front(2, 1)) == c(face_front(1, 1)) and c(face_down(0, 1)) == c(face_down(1, 1)):
    p += 1
  if c(face_right(2, 1)) == c(face_right(1, 1)) and c(face_down(1, 2)) == c(face_down(1, 1)):
    p += 1
  if c(face_back(2, 1)) == c(face_back(1, 1)) and c(face_down(2, 1)) == c(face_down(1, 1)):
    p += 1
  if p != 4:
    return p

  # 底面四角
  if c(face_left(2, 2)) == c(face_left(1, 1)) and c(face_front(2, 0)) == c(face_front(1, 1)) and c(face_down(0, 0)) == c(face_down(1, 1)):
    p += 1
  if c(face_front(2, 2)) == c(face_front(1, 1)) and c(face_right(2, 0)) == c(face_right(1, 1)) and c(face_down(0, 2)) == c(face_down(1, 1)):
    p += 1
  if c(face_right(2, 2)) == c(face_right(1, 1)) and c(face_back(2, 0)) == c(face_back(1, 1)) and c(face_down(2, 2)) == c(face_down(1, 1)):
    p += 1
  if c(face_back(2, 2)) == c(face_back(1, 1)) and c(face_left(2, 0)) == c(face_left(1, 1)) and c(face_down(2, 0)) == c(face_down(1, 1)):
    p += 1
  if p != 8:
    return p

  # 第二层 4 个棱 (每个归位 +5 分, 5 > 4 保证"归位棱数 > 半步状态数")
  if c(face_left(1, 2)) == c(face_left(1, 1)) and c(face_front(1, 0)) == c(face_front(1, 1)):
    p += 5
  if c(face_front(1, 2)) == c(face_front(1, 1)) and c(face_right(1, 0)) == c(face_right(1, 1)):
    p += 5
  if c(face_right(1, 2)) == c(face_right(1, 1)) and c(face_back(1, 0)) == c(face_back(1, 1)):
    p += 5
  if c(face_back(1, 2)) == c(face_back(1, 1)) and c(face_left(1, 0)) == c(face_left(1, 1)):
    p += 5

  # 第二层中间半步状态 (每个 +1 分)
  if c(face_left(0, 1)) == c(face_left(1, 1)) and c(face_up(1, 0)) == c(face_front(1, 1)):
    p += 1
  if c(face_front(0, 1)) == c(face_front(1, 1)) and c(face_up(2, 1)) == c(face_right(1, 1)):
    p += 1
  if c(face_right(0, 1)) == c(face_right(1, 1)) and c(face_up(1, 2)) == c(face_back(1, 1)):
    p += 1
  if c(face_back(0, 1)) == c(face_back(1, 1)) and c(face_up(0, 1)) == c(face_left(1, 1)):
    p += 1

  return p  # 28 = 底层 + 第二层全完成


# ---------- DFS (v3 独有剪枝) ----------
# 顺序同 v2: U L F R B D
_OPS: list[tuple[str, callable]] = [
    ('U', rotate_up),       ("U2", lambda c: rotate_up(rotate_up(c))),       ("U'", lambda c: rotate_up(rotate_up(rotate_up(c)))),
    ('L', rotate_left),     ("L2", lambda c: rotate_left(rotate_left(c))),   ("L'", lambda c: rotate_left(rotate_left(rotate_left(c)))),
    ('F', rotate_front),    ("F2", lambda c: rotate_front(rotate_front(c))), ("F'", lambda c: rotate_front(rotate_front(rotate_front(c)))),
    ('R', rotate_right),    ("R2", lambda c: rotate_right(rotate_right(c))), ("R'", lambda c: rotate_right(rotate_right(rotate_right(c)))),
    ('B', rotate_back),     ("B2", lambda c: rotate_back(rotate_back(c))),   ("B'", lambda c: rotate_back(rotate_back(rotate_back(c)))),
    ('D', rotate_down),     ("D2", lambda c: rotate_down(rotate_down(c))),   ("D'", lambda c: rotate_down(rotate_down(rotate_down(c)))),
]

# 剪枝含义:
# - idx // 3 == face: U=0, L=1, F=2, R=3, B=4, D=5 (6 面)
# - idx // 6 == axis: ULXY, FR mid, BD XY? — 原版 v3 剪枝逻辑是连续同轴不重复乱序
#   axis mapping: idx//6 得到 U+L(0), F+R(1), B+D(2) 三组同轴
_FACE_GROUP = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5}  # idx//3 → 面


def _axis(idx: int) -> int:
  """6 面分 3 组同轴: U+D, L+R, F+B → 返回 0,1,2; -1 哨兵返回 -1"""
  if idx < 0:
    return -1
  face = idx // 3  # 0..5
  return {0: 0, 5: 0, 1: 1, 3: 1, 2: 2, 4: 2}[face]


def dfs(state_path: list[CUBE3D], op_path: list[int], remain: int, stop: int) -> bool:
  if progress(state_path[-1]) >= stop:
    return True
  if remain <= 0:
    return False

  last_idx = op_path[-1]
  last_face = last_idx // 3 if last_idx >= 0 else -1
  last_axis = _axis(last_idx)

  for idx in range(len(_OPS)):
    cur_face = idx // 3
    # 剪枝 1: 不要连续旋转同一个面
    if cur_face == last_face:
      continue
    cur_axis = _axis(idx)
    # 剪枝 2: 同轴连续时, 操作序号必须递减, 避免对称路径重复搜索
    # 例: 允许 U→D (idx 3 > idx 0 → 跳过), 允许 D→U (idx 0 < idx 3 → 放行)
    if cur_axis == last_axis and idx > last_idx:
      continue

    _, op = _OPS[idx]
    state_path.append(op(state_path[-1]))
    op_path.append(idx)
    if dfs(state_path, op_path, remain - 1, stop):
      return True
    state_path.pop()
    op_path.pop()
  return False


def solve_steps(cube3d: CUBE3D, stop: int) -> tuple[list[CUBE3D], list[str]]:
  states: list[CUBE3D] = [cube3d]
  opidxs: list[int] = [-1]  # 哨兵, 让剪枝在 depth=0 不触发
  dep = 1
  while not dfs(states, opidxs, dep, stop):
    dep += 1
    print(f'  dep = {dep}')
  ops = [_OPS[i][0] for i in opidxs[1:]]  # 跳过哨兵
  states = states[:1] + states[1:]  # 保持 states[0] = 输入
  return states, ops


# ---------- 求解主流程 ----------
def solve(cube: CUBE, *, stop: int = 28,
          do_show: bool = False, cli_only: bool = False) -> None:
  valid(cube)

  if not do_show and not cli_only:
    matplotlib.use('Agg')

  cube3d = arr_to_3d(cube)

  snapshots: list[CUBE3D] = [cube3d]
  titles: list[str] = ['init']

  cur = cube3d
  cur_progress = 0
  global_step = 0
  print(f'[v3] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})')

  for dst_step in range(1, stop + 1):
    if progress(cur) >= dst_step:
      continue
    states, ops = solve_steps(cur, dst_step)
    print(f'  progress → {dst_step} [{_progress_desc(dst_step)}]: '
          f'{len(ops)} 步  = {" ".join(ops)}')
    for s, name in zip(states[1:], ops):
      global_step += 1
      snapshots.append(s)
      titles.append(f'#{global_step}  {name}')
    cur = states[-1]
    cur_progress = progress(cur)

  print(f'\n[v3] 完成! 共 {global_step} 步, 最终 progress={cur_progress} '
        f'[{_progress_desc(cur_progress)}]')

  if cli_only:
    for snap, t in zip(snapshots, titles):
      p = progress(snap)
      print(f'\n=== {t}  (progress={p} {_progress_desc(p)}) ===')
      show_arr(cube3d_to_arr(snap))
    return

  show_3ds(snapshots, titles=titles, save_path=OUT_FILE, do_show=do_show)


def main() -> None:
  parser = argparse.ArgumentParser(description='Rubik cube DFS solver (底层 + 第二层, 带剪枝)')
  parser.add_argument('--cli', action='store_true', help='命令行彩色展开图')
  parser.add_argument('--show', action='store_true', help='GUI 弹窗')
  parser.add_argument('--stop', type=int, default=28, help='求解到第几个 progress 节点 (max 28)')
  args = parser.parse_args()

  solve(DEMO_CUBE_V3, stop=args.stop,
        do_show=args.show, cli_only=args.cli)


if __name__ == '__main__':
  main()
