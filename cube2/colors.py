# 2×2×2 定色: 由固定角 LFD 与相邻底角逐步推导, 保持 ULFRBD 面序数组.
#
# 不用 opposite:
#   L/F/D 取固定角 sticker;
#   DFR 只比 D/F, 通过后其 R sticker 即 R 色;
#   DBL 只比 D/L, 通过后其 B sticker 即 B 色;
#   U = 0+1+2+3+4+5 - L-F-D-B-R.
# 尚未推出的面为 None; 每新确定一面只做一次不重复校验.

from common.colors import (
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from cube2.config import LFD_FLAT, N

type Colors = list[int | None]

COLOR_SUM = sum(range(6))


def _idx(face: int, row: int, col: int) -> int:
    return face * N * N + row * N + col


def _learn(colors: Colors, face: int, color: int) -> None:
    """新确定一面颜色时, 与已知颜色做一次不重复校验."""
    if color in colors:
        raise ValueError(f"颜色配置非法: 面 {face} 的颜色 {color} 与已知颜色重复")
    colors[face] = color


def face_colors(flat: bytes) -> Colors:
    """按 ULFRBD 返回各面颜色; 底层未完成时相关面为 None."""
    colors: Colors = [None] * 6
    colors[FACE_LEFT] = flat[LFD_FLAT[0]]
    colors[FACE_FRONT] = flat[LFD_FLAT[1]]
    colors[FACE_DOWN] = flat[LFD_FLAT[2]]

    if (
        flat[_idx(FACE_DOWN, 0, 1)] == colors[FACE_DOWN]
        and flat[_idx(FACE_FRONT, 1, 1)] == colors[FACE_FRONT]
    ):
        _learn(colors, FACE_RIGHT, flat[_idx(FACE_RIGHT, 1, 0)])
    if (
        flat[_idx(FACE_DOWN, 1, 0)] == colors[FACE_DOWN]
        and flat[_idx(FACE_LEFT, 1, 0)] == colors[FACE_LEFT]
    ):
        _learn(colors, FACE_BACK, flat[_idx(FACE_BACK, 1, 1)])
    if colors[FACE_RIGHT] is not None and colors[FACE_BACK] is not None:
        _learn(colors, FACE_UP, COLOR_SUM - sum(c for c in colors if c is not None))
    return colors
