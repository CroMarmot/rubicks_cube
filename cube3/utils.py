# 3×3×3 特有: 顶层位置定义; 通用能力统一从 common 重新导出

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    CUBE,
    CUBE3D,
    FACE_BACK,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from common.cube import apply_perm, build_id_cube, flatten, precompute_ops, unflatten
from common.render import (
    arr_to_3d,
    color_print,
    cube3d_to_arr,
    draw_cube_3d,
    set_cube,
    show_3ds,
    show_arr,
    valid,
)
from cube3.moves import (
    OPS,
    OPS_FACE,
    ops_axis,
    rotate_back,
    rotate_down,
    rotate_front,
    rotate_left,
    rotate_right,
    rotate_up,
)

__all__ = [
    "CUBE",
    "CUBE3D",
    "OPS",
    "OPS_FACE",
    "apply_perm",
    "arr_to_3d",
    "build_id_cube",
    "color_print",
    "cube3d_to_arr",
    "draw_cube_3d",
    "flatten",
    "ops_axis",
    "precompute_ops",
    "rotate_back",
    "rotate_down",
    "rotate_front",
    "rotate_left",
    "rotate_right",
    "rotate_up",
    "set_cube",
    "show_3ds",
    "show_arr",
    "top_corners",
    "top_edges",
    "top_positions",
    "unflatten",
    "valid",
]


# ---------- 3×3 顶层位置 (v4/v5/v6 共用) ----------
def _up_sticker(row: int, col: int) -> int:
    """U 面第 row 行第 col 列 sticker 的扁平下标."""
    return FACE_UP * 9 + row * 3 + col


def _side_sticker(face: int, col: int) -> int:
    """侧面 row0 第 col 列 sticker 的扁平下标."""
    return face * 9 + col


def top_positions() -> tuple[int, ...]:
    """顶层 21 格: U 面 9 格 + 侧面 row0 的 L/F/R/B 各 3 格."""
    return tuple(range(FACE_UP * 9, FACE_UP * 9 + 9)) + tuple(
        _side_sticker(face, col)
        for face in (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
        for col in range(3)
    )


def top_edges() -> tuple[tuple[int, int], ...]:
    """4 条顶层棱 (U sticker, 侧面 sticker), 顺序 UB/UL/UF/UR."""
    return (
        (_up_sticker(0, 1), _side_sticker(FACE_BACK, 1)),  # UB
        (_up_sticker(1, 0), _side_sticker(FACE_LEFT, 1)),  # UL
        (_up_sticker(2, 1), _side_sticker(FACE_FRONT, 1)),  # UF
        (_up_sticker(1, 2), _side_sticker(FACE_RIGHT, 1)),  # UR
    )


def top_corners() -> tuple[tuple[int, int, int], ...]:
    """4 个顶层角 (U sticker, 侧面 sticker 1, 侧面 sticker 2), 顺序 UBL/UBR/UFR/ULF."""
    return (
        (_up_sticker(0, 0), _side_sticker(FACE_BACK, 2), _side_sticker(FACE_LEFT, 0)),  # UBL
        (_up_sticker(0, 2), _side_sticker(FACE_BACK, 0), _side_sticker(FACE_RIGHT, 2)),  # UBR
        (_up_sticker(2, 2), _side_sticker(FACE_FRONT, 2), _side_sticker(FACE_RIGHT, 0)),  # UFR
        (_up_sticker(2, 0), _side_sticker(FACE_FRONT, 0), _side_sticker(FACE_LEFT, 2)),  # ULF
    )
