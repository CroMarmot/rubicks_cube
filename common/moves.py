# 通用几何旋转原语: 只负责坐标旋转与按层筛选 (各阶共用)

from collections.abc import Callable

import numpy as np

from common.colors import CUBE3D

# 坐标旋转函数 / 层筛选函数 / 单个魔方操作
type RotateFn = Callable[[list[int]], list[int]]
type FilterFn = Callable[[int, int, int], bool]
type Op = tuple[str, Callable[[CUBE3D], CUBE3D]]


def rotate_x(xyz: list[int]) -> list[int]:
    """绕 X 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))[0]


def rotate_y(xyz: list[int]) -> list[int]:
    """绕 Y 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))[0]


def rotate_z(xyz: list[int]) -> list[int]:
    """绕 Z 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))[0]


def rotate_filter(cube3d: CUBE3D, filt: FilterFn, rotate_fn: RotateFn) -> CUBE3D:
    """对满足 filt(x,y,z) 的格子应用 rotate_fn"""
    res: CUBE3D = {}
    for x, yzv in cube3d.items():
        for y, zv in yzv.items():
            for z, v in zv.items():
                if filt(x, y, z):
                    nx, ny, nz = rotate_fn([x, y, z])
                    res.setdefault(nx, {}).setdefault(ny, {})[nz] = [v[0], rotate_fn(v[1])]
                else:
                    res.setdefault(x, {}).setdefault(y, {})[z] = v
    return res
