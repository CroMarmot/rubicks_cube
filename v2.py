# v2 - 迭代加深 DFS 求解, 里程碑链式推进
# 用 utils 里的通用工具; DFS / progress / PROGRESS_NAME 独有
#
# uv run v2.py --stop 8     # 默认, 存 3x3 PNG
# uv run v2.py --stop 4     # 快速验证前 4 里程碑
# uv run v2.py --stop 4 --cli
# uv run v2.py --save out.png
import argparse

import matplotlib

from config import (
  CUBE,
  CUBE3D,
  DEMO_CUBE,
  face_back,
  face_down,
  face_front,
  face_left,
  face_right,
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

# 里程碑中文描述 (仅 v2 用, 从 config 移回)
PROGRESS_NAME: dict[int, str] = {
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
  return PROGRESS_NAME.get(p, f'progress={p}')


# ---------- 里程碑进度 (v2 独有) ----------
def progress(cube3d: CUBE3D) -> int:
  """只针对 3 阶魔方; 返回已完成的里程碑计数"""
  p = 0

  def c(xyz: list[int]) -> int:
    """获取颜色"""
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

  return p  # 8 = 底层完成


# ---------- DFS (v2 独有) ----------
# 标准魔方 notation: U/D/L/R/F/B (顺时针), 2=180, '=逆时针
# 顺序刻意与原版一致: U L F R B D
_OPS: list[tuple[str, callable]] = [
    ('U', rotate_up),       ("U2", lambda c: rotate_up(rotate_up(c))),       ("U'", lambda c: rotate_up(rotate_up(rotate_up(c)))),
    ('L', rotate_left),     ("L2", lambda c: rotate_left(rotate_left(c))),   ("L'", lambda c: rotate_left(rotate_left(rotate_left(c)))),
    ('F', rotate_front),    ("F2", lambda c: rotate_front(rotate_front(c))), ("F'", lambda c: rotate_front(rotate_front(rotate_front(c)))),
    ('R', rotate_right),    ("R2", lambda c: rotate_right(rotate_right(c))), ("R'", lambda c: rotate_right(rotate_right(rotate_right(c)))),
    ('B', rotate_back),     ("B2", lambda c: rotate_back(rotate_back(c))),   ("B'", lambda c: rotate_back(rotate_back(rotate_back(c)))),
    ('D', rotate_down),     ("D2", lambda c: rotate_down(rotate_down(c))),   ("D'", lambda c: rotate_down(rotate_down(rotate_down(c)))),
]


def dfs(state_path: list[CUBE3D], op_path: list[str], remain: int, stop: int) -> bool:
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


def solve_steps(cube3d: CUBE3D, stop: int) -> tuple[list[CUBE3D], list[str]]:
  states: list[CUBE3D] = [cube3d]
  ops: list[str] = []
  dep = 1
  while not dfs(states, ops, dep, stop):
    dep += 1
  return states, ops


# ---------- 求解主流程 ----------
def solve(cube: CUBE, *, stop: int = 8,
          save_path: str | None = None, do_show: bool = False,
          cli_only: bool = False) -> None:
  valid(cube)

  if not do_show and not cli_only:
    matplotlib.use('Agg')

  cube3d = arr_to_3d(cube)

  snapshots: list[CUBE3D] = [cube3d]
  titles: list[str] = ['init']

  cur = cube3d
  cur_progress = 0
  global_step = 0
  print(f'[v2] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})')

  for dst_milestone in range(1, stop + 1):
    if progress(cur) >= dst_milestone:
      continue
    states, ops = solve_steps(cur, dst_milestone)
    print(f'  milestone {dst_milestone} [{_progress_desc(dst_milestone)}]: '
          f'{len(ops)} 步  = {" ".join(ops)}')
    for s, name in zip(states[1:], ops):
      global_step += 1
      snapshots.append(s)
      titles.append(f'#{global_step}  {name}')
    cur = states[-1]
    cur_progress = progress(cur)

  print(f'\n[v2] 完成! 共 {global_step} 步, 最终 progress={cur_progress} '
        f'[{_progress_desc(cur_progress)}]')

  if cli_only:
    for i, (snap, t) in enumerate(zip(snapshots, titles)):
      p = progress(snap)
      print(f'\n=== {t}  (progress={p} {_progress_desc(p)}) ===')
      show_arr(cube3d_to_arr(snap))
    return

  show_3ds(snapshots, titles=titles, save_path=save_path, do_show=do_show)


def main() -> None:
  parser = argparse.ArgumentParser(description='Rubik cube DFS solver (milestone-wise)')
  parser.add_argument('--cli', action='store_true', help='命令行彩色展开图')
  parser.add_argument('--show', action='store_true', help='GUI 弹窗')
  parser.add_argument('--save', type=str, default=None, help='保存路径 (默认 cube_v2.png)')
  parser.add_argument('--stop', type=int, default=8, help='求解到第几个里程碑 (默认 8)')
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
