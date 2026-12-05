# 通用前的置换工具 (n 阶通用)

from collections.abc import Sequence

from common.colors import CUBE
from common.moves import Op
from common.render import arr_to_3d, cube3d_to_arr

# sticker 置换表: perm[new_pos] = old_pos
type Perm = tuple[int, ...]
type OpPerm = tuple[str, Perm]
type OpPerms = list[OpPerm]


def build_id_cube(n: int) -> CUBE:
    """构造每个位置存 sticker id (0..6*n*n-1) 的 cube"""
    cube = []
    sid = 0
    for _ in range(6):
        face = []
        for _ in range(n):
            row = []
            for _ in range(n):
                row.append(sid)
                sid += 1
            face.append(row)
        cube.append(face)
    return cube


def flatten(cube: CUBE) -> list[int]:
    """把 6×n×n cube 拉平成长度 6*n*n 的 list"""
    return [v for face in cube for row in face for v in row]


def unflatten(flat: list[int], n: int) -> CUBE:
    """flatten 的逆"""
    cube = []
    idx = 0
    for _ in range(6):
        face = []
        for _ in range(n):
            row = flat[idx : idx + n]
            face.append(row)
            idx += n
        cube.append(face)
    return cube


def precompute_ops(n: int, ops: Sequence[Op]) -> OpPerms:
    """
    对传入的 ops 中每个操作, 预计算 sticker 置换表.
    返回 list[tuple[str, tuple[int, ...]]] —— 和 ops 顺序、长度完全对齐,
    每个元素是 (op_name, perm_tuple), perm[new_sid] = old_sid
    (flat_new[i] = flat_old[perm[i]])
    调用方可以直接按 idx: op_perms[i][1] 拿置换表.
    """
    id_cube3d = arr_to_3d(build_id_cube(n))
    perms: OpPerms = []
    for name, op in ops:
        new_cube = cube3d_to_arr(op(id_cube3d), n=n)
        perms.append((name, tuple(flatten(new_cube))))
    return perms


def apply_perm(cube: CUBE, perm: Perm, n: int) -> CUBE:
    """把置换表应用到 cube 上, 返回新 cube"""
    flat_old = flatten(cube)
    flat_new = [flat_old[perm[i]] for i in range(6 * n * n)]
    return unflatten(flat_new, n)
