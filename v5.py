from typing import Any, Dict, List, Tuple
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
BLACK = 6  # 用于简化状态

CUBE = List[List[List[int]]]  # ULFRBD
# [x][y][z] => (color,xyz扩展方向)
CUBE3DCOLOR = Dict[int, Dict[int, Dict[int, int]]]
CUBE3DSURFACE = Dict[int, Dict[int, Dict[int, List[int]]]]
cube3dsurface = {}


def valid(cube) -> None:
  assert len(cube) == 6
  n = len(cube[0])
  for face in cube:
    assert len(face) == n
    for row in face:
      assert len(row) == n
      for v in row:
        assert 0 <= v and v < 6


def show_3ds(cube_3ds: List[CUBE3DCOLOR], cube_3d_surface: CUBE3DSURFACE) -> None:
  cnt = len(cube_3ds)
  row = max(int(cnt**0.5), 1)
  col = cnt//row + int((cnt % row) != 0)
  fig = plt.figure()
  colors = ['#FFFF00', '#0000FF', '#FF0000',
            '#00FF00', '#FF681F', '#FFFFFF', '#000000']

  for i in range(cnt):
    cube_3d = cube_3ds[i]
    ax = fig.add_subplot(row, col, i+1, projection='3d')

    for x, yzv in cube_3d.items():
      for y, zv in yzv.items():
        for z, c in zv.items():
          dx, dy, dz = cube_3d_surface[x][y][z]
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


def set_cube(res: CUBE3DSURFACE | CUBE3DCOLOR, xyz: List[int], v: Any) -> None:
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


transfroms = [_up, _left, _front, _right, _back, _down]


def arr_to_3d(cube: CUBE) -> CUBE3DCOLOR:
  res: CUBE3DCOLOR = {}

  n = len(cube[0])
  for i in range(n):
    for j in range(n):
      set_cube(res, _up(i, j, n), cube[0][i][j])  # UP
      set_cube(res, _left(i, j, n), cube[1][i][j])  # LEFT
      set_cube(res, _front(i, j, n), cube[2][i][j])  # FRONT
      set_cube(res, _right(i, j, n), cube[3][i][j])  # RIGHT
      set_cube(res, _back(i, j, n), cube[4][i][j])  # BACK
      set_cube(res, _down(i, j, n), cube[5][i][j])  # DOWN
  return res


def rotateX(xyz: List[int]) -> List[int]:  # 绕着X轴转
  return np.matmul(np.array([xyz]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))[0]


def rotateY(xyz: List[int]) -> List[int]:  # 绕着Y轴转
  return np.matmul(np.array([xyz]), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))[0]


def rotateZ(xyz: List[int]) -> List[int]:  # 绕着Z轴转
  return np.matmul(np.array([xyz]), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))[0]


def rotateFilter(cube3d: CUBE3DCOLOR, filter, rotateFn) -> CUBE3DCOLOR:
  res = {}
  for x, yzv in cube3d.items():
    for y, zv in yzv.items():
      for z, v in zv.items():
        # filter() return 'need rotate'
        set_cube(res, rotateFn([x, y, z]) if filter(x, y, z) else [x, y, z], v)
  return res


def copy(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: False, lambda o: o)


def rotateFront(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: x > 0, rotateX)


def rotateBack(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: x < 0, rotateX)


def rotateLeft(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: y < 0, rotateY)


def rotateRight(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: y > 0, rotateY)


def rotateUp(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: z > 0, rotateZ)


def rotateDown(cube: CUBE3DCOLOR): return rotateFilter(
    cube, lambda x, y, z: z < 0, rotateZ)


def progress(cube3d: CUBE3DCOLOR) -> int:  # 只针对3阶魔方
  p = 0

  def c(xyz: List[int]) -> int:
    x, y, z = xyz
    return cube3d[x][y][z]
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

  if p != 8:
    return p

  # 第二层4个棱, 这里通过5 > 1+1+1+1 保证了 完成的棱 大于 所有的半步状态
  if c(_left(1, 2)) == c(_left(1, 1)) and c(_front(1, 0)) == c(_front(1, 1)):
    p += 5

  if c(_front(1, 2)) == c(_front(1, 1)) and c(_right(1, 0)) == c(_right(1, 1)):
    p += 5

  if c(_right(1, 2)) == c(_right(1, 1)) and c(_back(1, 0)) == c(_back(1, 1)):
    p += 5

  if c(_back(1, 2)) == c(_back(1, 1)) and c(_left(1, 0)) == c(_left(1, 1)):
    p += 5

  # 第二层 中间半步状态
  if c(_left(0, 1)) == c(_left(1, 1)) and c(_up(1, 0)) == c(_front(1, 1)):
    p += 1

  if c(_front(0, 1)) == c(_front(1, 1)) and c(_up(2, 1)) == c(_right(1, 1)):
    p += 1

  if c(_right(0, 1)) == c(_right(1, 1)) and c(_up(1, 2)) == c(_back(1, 1)):
    p += 1

  if c(_back(0, 1)) == c(_back(1, 1)) and c(_up(0, 1)) == c(_left(1, 1)):
    p += 1

  if p != 28:
    return p

  # 顶十字
  if c(_up(0, 1)) == c(_up(1, 1)):
    p += 1

  if c(_up(1, 0)) == c(_up(1, 1)):
    p += 1

  if c(_up(1, 2)) == c(_up(1, 1)):
    p += 1

  if c(_up(2, 1)) == c(_up(1, 1)):
    p += 1

  if p != 32:
    return p

  # 顶十字的棱
  if c(_left(0, 1)) == c(_left(1, 1)):
    p += 1

  if c(_front(0, 1)) == c(_front(1, 1)):
    p += 1

  if c(_right(0, 1)) == c(_right(1, 1)):
    p += 1

  if c(_back(0, 1)) == c(_back(1, 1)):
    p += 1

  if p != 36:
    return p

  # 顶四角 在对应的位置
  if sorted([c(_up(2, 0)), c(_left(0, 2)), c(_front(0, 0))]) == sorted([c(_up(1, 1)), c(_left(1, 1)), c(_front(1, 1))]):
    p += 1

  if sorted([c(_up(2, 2)), c(_front(0, 2)), c(_right(0, 0))]) == sorted([c(_up(1, 1)), c(_front(1, 1)), c(_right(1, 1))]):
    p += 1

  if sorted([c(_up(0, 2)), c(_right(0, 2)), c(_back(0, 0))]) == sorted([c(_up(1, 1)), c(_right(1, 1)), c(_back(1, 1))]):
    p += 1

  if sorted([c(_up(0, 0)), c(_back(0, 2)), c(_left(0, 0))]) == sorted([c(_up(1, 1)), c(_back(1, 1)), c(_left(1, 1))]):
    p += 1

  if p != 40:
    return p

  # 终止状态
  if c(_left(0, 0)) == c(_left(1, 1)):
    p += 1

  if c(_front(0, 0)) == c(_front(1, 1)):
    p += 1

  if c(_right(0, 0)) == c(_right(1, 1)):
    p += 1

  if c(_back(0, 0)) == c(_back(1, 1)):
    p += 1

  if p != 44:
    return p

  return p


def rotateMidX(cube): return rotateFilter(
    cube, lambda x, y, z: x == 0, rotateX)


def rotateMidY(cube): return rotateFilter(
    cube, lambda x, y, z: y == 0, rotateY)


def rotateMidZ(cube): return rotateFilter(
    cube, lambda x, y, z: z == 0, rotateZ)


def two(fn):
  return lambda x: fn(fn(x))


def three(fn):
  return lambda x: fn(fn(fn(x)))


ops = [
    rotateUp, two(rotateUp), three(rotateUp),
    rotateDown, two(rotateDown), three(rotateDown),
    # rotateMidZ, two(rotateMidZ), three(rotateMidZ),

    rotateLeft, two(rotateLeft), three(rotateLeft),
    rotateRight, two(rotateRight), three(rotateRight),
    # rotateMidY, two(rotateMidY), three(rotateMidY),

    rotateFront, two(rotateFront), three(rotateFront),
    rotateBack, two(rotateBack), three(rotateBack),
    # rotateMidX, two(rotateMidX), three(rotateMidX),
]


def dfs(res: List[CUBE3DCOLOR], opidxs: List[int], remain: int, stop: int) -> bool:
  if progress(res[-1]) >= stop:
    return True
  if remain <= 0:  # 迭代加深
    return False

  for idx in range(len(ops)):
    # 剪枝
    if idx // 3 == opidxs[-1] // 3:  # 不要连续旋转同一个面
      continue
    if idx // 6 == opidxs[-1] // 6:  # 如果 连续 沿着同轴旋转 两个面
      if idx > opidxs[-1]:  # 保证 序号小的先旋转
        continue

    op = ops[idx]
    res.append(op(res[-1]))
    opidxs.append(idx)
    if dfs(res, opidxs, remain-1, stop):
      return True
    res.pop()
    opidxs.pop()

  return False


def steps(cube3d: CUBE3DCOLOR, stop: int) -> List[CUBE3DCOLOR]:
  res = [cube3d]
  opsidxs = [-1]
  dep = 1
  while not dfs(res, opsidxs, dep, stop):
    dep += 1
    print('dep = ', dep)
  return res


def black_up_十棱(cube3d: CUBE3DCOLOR) -> List[int]:  # return opidxs
  # meet in middle
  assert progress(cube3d) >= 32
  S = {}
  STATE_TYPE = List[int]

  def c(xyz: List[int]) -> int:
    x, y, z = xyz
    return cube3d[x][y][z]

  #  [state] => STATE_TYPE {正向/逆向,操作idxs arr}
  def get_state(state: List[int]) -> Tuple[bool, STATE_TYPE]:
    ref = S
    for v in state:
      if v not in ref:
        return False, None
      ref = ref[v]
    return True, ref

  def set_state(state: List[int], val: STATE_TYPE) -> None:
    ref = S
    for i in range(len(state)-1):
      if state[i] not in ref:
        ref[state[i]] = {}
      ref = ref[state[i]]
    ref[state[-1]] = val

  def flat_cube(cur: CUBE3DCOLOR, n=3) -> List[int]:
    res = [0 for i in range(6*n*n)]
    for _ in range(6):
      for i in range(n):
        for j in range(n):
          x, y, z = transfroms[_](i, j)
          res[j+n*(i+n*_)] = cur[x][y][z]
    return res

  def rev(opidxs: List[int]) -> List[int]:
    ret = []
    for v in opidxs[::-1]:
      if v == -1:
        continue
      ret.append((v//3)*3 + (2-v % 3))
    return ret

  # 正向 build
  def build(cur: CUBE3DCOLOR, opidxs: List[int], remain: int) -> None:
    flat_state = flat_cube(cur)
    exist, state = get_state(flat_state)
    if exist and len(state) <= len(opidxs):  # 更快的步骤, 由状态剪枝
      return

    set_state(flat_state, opidxs)
    if remain == 0:
      return

    for idx in range(len(ops)):
      build(ops[idx](cur), opidxs+[idx], remain-1)

  # 逆向 query
  def query(cur: CUBE3DCOLOR, opidxs: List[int], remain: int) -> Tuple[bool, List[int]]:
    flat_state = flat_cube(cur)
    exist, value = get_state(flat_state)
    if exist:
      return True, value + rev(opidxs)

    if remain == 0:
      return False, []

    for idx in range(len(ops)):
      # 剪枝
      # if idx // 3 == opidxs[-1] // 3:  # 不要连续旋转同一个面
      #   continue
      # if idx // 6 == opidxs[-1] // 6:  # 如果 连续 沿着同轴旋转 两个面
      #   if idx > opidxs[-1]:  # 保证 序号小的先旋转
      #     continue
      ok, ret = query(ops[idx](cur), opidxs+[idx], remain-1)
      if ok:
        return ok, ret

    return False, []

  def black_start() -> CUBE3DCOLOR:
    res = copy(cube3d)
    set_cube(res, _up(0, 0), BLACK)
    set_cube(res, _up(0, 2), BLACK)
    set_cube(res, _up(2, 0), BLACK)
    set_cube(res, _up(2, 2), BLACK)

    set_cube(res, _left(0, 0), BLACK)
    set_cube(res, _left(0, 2), BLACK)

    set_cube(res, _front(0, 0), BLACK)
    set_cube(res, _front(0, 2), BLACK)

    set_cube(res, _right(0, 0), BLACK)
    set_cube(res, _right(0, 2), BLACK)

    set_cube(res, _back(0, 0), BLACK)
    set_cube(res, _back(0, 2), BLACK)
    return res

  def black_dst() -> CUBE3DCOLOR:
    res = black_start()
    set_cube(res, _up(0, 1), c(_up(1, 1)))
    set_cube(res, _up(1, 0), c(_up(1, 1)))
    set_cube(res, _up(1, 2), c(_up(1, 1)))
    set_cube(res, _up(2, 1), c(_up(1, 1)))

    set_cube(res, _left(0, 1), c(_left(1, 1)))
    set_cube(res, _front(0, 1), c(_front(1, 1)))
    set_cube(res, _right(0, 1), c(_right(1, 1)))
    set_cube(res, _back(0, 1), c(_back(1, 1)))
    return res

  st = black_start()
  build(st, [-1], 4)
  st = rotateUp(st)
  build(st, [-1, 0], 4)
  st = rotateUp(st)
  build(st, [-1, 1], 4)
  st = rotateUp(st)
  build(st, [-1, 2], 4)

  print('build finish')

  dst = black_dst()
  for op in range(-1, 3):  # -1,0,1,2
    ok, idxs = query(dst, [op], 4)  # 注意过滤
    if ok:
      return list(filter(lambda o: o != -1, idxs))
    dst = rotateUp(dst)

  assert False
  return []


def dump3d(cube3d: CUBE3DCOLOR, n=3) -> None:
  res = []

  def dump_face(fn) -> None:
    face = []
    for i in range(n):
      row = []
      for j in range(n):
        x, y, z = fn(i, j)
        row.append(cube3d[x][y][z])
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
  n = len(cube[0])
  cube3d = arr_to_3d(cube)

  for i in range(n):
    for j in range(n):
      set_cube(cube3dsurface, _up(i, j, n),  [1, 1, 0])  # UP
      set_cube(cube3dsurface, _left(i, j, n),  [1, 0, 1])  # LEFT
      set_cube(cube3dsurface, _front(i, j, n),  [0, 1, 1])  # FRONT
      set_cube(cube3dsurface, _right(i, j, n),  [1, 0, 1])  # RIGHT
      set_cube(cube3dsurface, _back(i, j, n),  [0, 1, 1])  # BACK
      set_cube(cube3dsurface, _down(i, j, n),  [1, 1, 0])  # DOWN

  steplist = range(1, 32+1)

  def cube3dsolver():
    ans = [cube3d]
    for dst_step in steplist:
      moves = steps(ans[-1], dst_step)
      print(f'step {dst_step} solved with ops = {len(moves)-1}')
      ans = ans + moves[1:]

    opidxs = black_up_十棱(ans[-1])
    for idx in opidxs:
      ans.append(ops[idx](ans[-1]))
    return ans

  ans = cube3dsolver()
  show_3ds(ans, cube3dsurface)
  dump3d(ans[-1])


solve([[[0, 0, 0], [0, 0, 0], [0, 0, 0]], [[4, 1, 2], [1, 1, 1], [1, 1, 1]], [[3, 4, 1], [2, 2, 2], [2, 2, 2]], [
      [2, 2, 4], [3, 3, 3], [3, 3, 3]], [[1, 3, 3], [4, 4, 4], [4, 4, 4]], [[5, 5, 5], [5, 5, 5], [5, 5, 5]]])