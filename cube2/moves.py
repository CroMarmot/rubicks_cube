# 2×2×2 的面旋转: 固定左-前-底角后只保留 U / R / B

from common.colors import CUBE3D
from common.moves import Op, rotate_filter, rotate_x, rotate_y, rotate_z


def rotate_up(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: z > 0, rotate_z)


def rotate_right(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: y > 0, rotate_y)


def rotate_back(cube3d: CUBE3D) -> CUBE3D:
    return rotate_filter(cube3d, lambda x, y, z: x < 0, rotate_x)


ROTATIONS = {
    "U": rotate_up,
    "R": rotate_right,
    "B": rotate_back,
}

# 2 阶可用的全部操作: 每个面 1/2/3 倍
# 顺序按面分组 (U/R/B), 因此 op_idx // 3 即面编号
OPS: list[Op] = [
    ("U", rotate_up),
    ("U2", lambda c: rotate_up(rotate_up(c))),
    ("U'", lambda c: rotate_up(rotate_up(rotate_up(c)))),
    ("R", rotate_right),
    ("R2", lambda c: rotate_right(rotate_right(c))),
    ("R'", lambda c: rotate_right(rotate_right(rotate_right(c)))),
    ("B", rotate_back),
    ("B2", lambda c: rotate_back(rotate_back(c))),
    ("B'", lambda c: rotate_back(rotate_back(rotate_back(c)))),
]
