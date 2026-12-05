# 3×3×3 的面旋转与操作定义

from common.colors import CUBE3D
from common.moves import Op, rotate_filter, rotate_x, rotate_y, rotate_z


def rotate_up(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: z > 0, rotate_z)


def rotate_down(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: z < 0, rotate_z)


def rotate_left(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: y < 0, rotate_y)


def rotate_right(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: y > 0, rotate_y)


def rotate_front(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: x > 0, rotate_x)


def rotate_back(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: x < 0, rotate_x)


ROTATIONS = {
    "U": rotate_up,
    "D": rotate_down,
    "L": rotate_left,
    "R": rotate_right,
    "F": rotate_front,
    "B": rotate_back,
}

# ---------- 魔方操作定义 ----------
# 标准 notation: 面名 U/D/L/R/F/B 顺时针; 2 = 180°; ' = 逆时针
# 顺序: U D L R F B (同轴的面连续 → ops_axis = (idx//3)//2 直接得到轴)
OPS: list[Op] = [
    ("U", rotate_up),
    ("U2", lambda c: rotate_up(rotate_up(c))),
    ("U'", lambda c: rotate_up(rotate_up(rotate_up(c)))),
    ("D", rotate_down),
    ("D2", lambda c: rotate_down(rotate_down(c))),
    ("D'", lambda c: rotate_down(rotate_down(rotate_down(c)))),
    ("L", rotate_left),
    ("L2", lambda c: rotate_left(rotate_left(c))),
    ("L'", lambda c: rotate_left(rotate_left(rotate_left(c)))),
    ("R", rotate_right),
    ("R2", lambda c: rotate_right(rotate_right(c))),
    ("R'", lambda c: rotate_right(rotate_right(rotate_right(c)))),
    ("F", rotate_front),
    ("F2", lambda c: rotate_front(rotate_front(c))),
    ("F'", lambda c: rotate_front(rotate_front(rotate_front(c)))),
    ("B", rotate_back),
    ("B2", lambda c: rotate_back(rotate_back(c))),
    ("B'", lambda c: rotate_back(rotate_back(rotate_back(c)))),
]

# 每个操作属于哪个面 idx (0=U, 1=D, 2=L, 3=R, 4=F, 5=B)
OPS_FACE = [i // 3 for i in range(len(OPS))]


def ops_axis(op_idx: int) -> int:
    """返回操作 idx 所属的同轴组 (0=UD, 1=LR, 2=FB); -1 哨兵返回 -1"""
    if op_idx < 0:
        return -1
    return (op_idx // 3) // 2
