from typing import Dict, List, Tuple
import numpy as np
import matplotlib.pyplot as plt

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


def show_3ds(cube_3ds: List[CUBE3D]) -> None:
  cnt = len(cube_3ds)
  row = max(int(cnt**0.5), 1)
  col = cnt//row + int((cnt % row) != 0)
  fig = plt.figure()
  colors = ['#FFFF00', '#0000FF', '#FF0000', '#00FF00', '#FF681F', '#FFFFFF']

  for i in range(cnt):
    cube_3d = cube_3ds[i]
    ax = fig.add_subplot(row, col, i+1, projection='3d')

    for x, yzv in cube_3d.items():
      for y, zv in yzv.items():
        for z, v in zv.items():
          c, dxyz = v
          dx, dy, dz = dxyz
          if dx == 0:
            X = np.array([[x, x], [x, x]])
            Y = np.array([[y-1, y+1], [y-1, y+1]])
            Z = np.array([[z-1, z-1], [z+1, z+1]])
          elif dy == 0:
            X = np.array([[x-1, x+1], [x-1, x+1]])
            Y = np.array([[y, y], [y, y]])
            Z = np.array([[z-1, z-1], [z+1, z+1]])
          elif dz == 0:
            X = np.array([[x-1, x+1], [x-1, x+1]])
            Y = np.array([[y-1, y-1], [y+1, y+1]])
            Z = np.array([[z, z], [z, z]])
          ax.plot_surface(
              X, Y, Z, color=colors[c])

  plt.show()


def set_cube(res: CUBE3D, xyz: List[int], v: Tuple[int, List[int]]) -> None:
  x, y, z = xyz
  if x not in res:
    res[x] = {}
  if y not in res[x]:
    res[x][y] = {}

  res[x][y][z] = v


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
  return [(n - 1) - 2 * i, 2 * j - (n - 1), - n]


def arr_to_3d(cube: CUBE) -> CUBE3D:
  res: CUBE3D = {}

  n = len(cube[0])
  for i in range(n):
    for j in range(n):
      set_cube(res, _up(i, j, n), [cube[0][i][j], [1, 1, 0]])  # UP
      set_cube(res, _left(i, j, n), [cube[1][i][j], [1, 0, 1]])  # LEFT
      set_cube(res, _front(i, j, n), [cube[2][i][j], [0, 1, 1]])  # FRONT
      set_cube(res, _right(i, j, n), [cube[3][i][j], [1, 0, 1]])  # RIGHT
      set_cube(res, _back(i, j, n), [cube[4][i][j], [0, 1, 1]])  # BACK
      set_cube(res, _down(i, j, n), [cube[5][i][j], [1, 1, 0]])  # DOWN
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


def progress(cube3d: CUBE3D) -> int:  # 只针对3阶魔方
  p = 0

  def c(xyz: List[int]) -> int:
    x, y, z = xyz
    return cube3d[x][y][z][0]
  # 底面 十字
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

  # 底面4角
  if c(_left(2, 2)) == c(_left(1, 1)) and c(_front(2, 0)) == c(_front(1, 1)) and c(_down(0, 0)) == c(_down(1, 1)):
    p += 1

  if c(_front(2, 2)) == c(_front(1, 1)) and c(_right(2, 0)) == c(_right(1, 1)) and c(_down(0, 2)) == c(_down(1, 1)):
    p += 1

  if c(_right(2, 2)) == c(_right(1, 1)) and c(_back(2, 0)) == c(_back(1, 1)) and c(_down(2, 2)) == c(_down(1, 1)):
    p += 1

  if c(_back(2, 2)) == c(_back(1, 1)) and c(_left(2, 0)) == c(_left(1, 1)) and c(_down(2, 0)) == c(_down(1, 1)):
    p += 1

  if p != 4*2:
    return p

  return p


def dfs(res: List[CUBE3D], remain: int, stop: int) -> bool:
  if progress(res[-1]) >= stop:
    return True
  if remain <= 0:  # 迭代加深
    return False

  ops = [
      rotateUp, lambda x:rotateUp(
          rotateUp(x)), lambda x:rotateUp(rotateUp(rotateUp(x))),
      rotateLeft, lambda x:rotateLeft(rotateLeft(
          x)), lambda x:rotateLeft(rotateLeft(rotateLeft(x))),
      rotateFront, lambda x:rotateFront(rotateFront(
          x)), lambda x:rotateFront(rotateFront(rotateFront(x))),
      rotateRight, lambda x:rotateRight(rotateRight(
          x)), lambda x:rotateRight(rotateRight(rotateRight(x))),
      rotateBack, lambda x:rotateBack(rotateBack(
          x)), lambda x:rotateBack(rotateBack(rotateBack(x))),
      rotateDown, lambda x:rotateDown(rotateDown(
          x)), lambda x:rotateDown(rotateDown(rotateDown(x))),
  ]
  for op in ops:
    res.append(op(res[-1]))
    if dfs(res, remain-1, stop):
      return True
    res.pop()

  return False


def steps(cube3d: CUBE3D, stop: int) -> List[CUBE3D]:
  res = [cube3d]
  dep = 1
  while not dfs(res, dep, stop):
    dep += 1
  return res


def dump3d(cube3d: CUBE3D, n=3) -> None:
  res = []

  def dump_face(fn) -> None:
    face = []
    for i in range(n):
      row = []
      for j in range(n):
        x, y, z = fn(i, j)
        row.append(cube3d[x][y][z][0])
      face.append(row)
    res.append(face)

  dump_face(_up)
  dump_face(_left)
  dump_face(_front)
  dump_face(_right)
  dump_face(_back)
  dump_face(_down)
  print(res)


def solve(cube: CUBE) -> None:
  valid(cube)
  cube3d = arr_to_3d(cube)

  steplist = [1, 2, 3, 4, 5, 6, 7, 8]
  ans = [cube3d]
  for dst_step in steplist:
    moves = steps(ans[-1], dst_step)
    print(f'step {dst_step} solved with ops = {len(moves)-1}')
    ans = ans + moves[1:]

  show_3ds(ans)
  dump3d(ans[-1])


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
