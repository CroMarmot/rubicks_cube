"""2 阶各阶段共用的 progress 判定."""

from common.colors import FACE_BACK, FACE_DOWN, FACE_RIGHT, FACE_UP
from cube2.colors import face_colors
from cube2.config import N_FLAT, N, _idx

TOP_UP = tuple(_idx(FACE_UP, row, col) for row in range(N) for col in range(N))

PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面-单邻角",
    2: "底面-双邻角",
    3: "底层完成",
    4: "顶面同色",
    5: "完成",
}


def _bottom_progress(colors: list[int | None], flat: bytes) -> int:
    right, back = colors[FACE_RIGHT], colors[FACE_BACK]
    if right is None or back is None:
        return (right is not None) + (back is not None)

    # 两个相邻角成立 -> 块已确定; 用 D / B / R 三色拼最后一个角
    dbr_ok = (
        flat[_idx(FACE_DOWN, 1, 1)] == colors[FACE_DOWN]
        and flat[_idx(FACE_BACK, 1, 0)] == back
        and flat[_idx(FACE_RIGHT, 1, 1)] == right
    )
    return 3 if dbr_ok else 2


def _is_top_done(colors: list[int | None], flat: bytes) -> bool:
    up = colors[FACE_UP]
    return up is not None and all(flat[pos] == up for pos in TOP_UP)


def _is_solved(colors: list[int | None], flat: bytes) -> bool:
    return all(c is not None for c in colors) and all(
        flat[pos] == colors[pos // (N * N)] for pos in range(N_FLAT)
    )


def bottom_progress(flat: bytes) -> int:
    """底面阶段进度: 0..3 (相邻角先按共享的两个面判定)."""
    return _bottom_progress(face_colors(flat), flat)


def is_top_done(flat: bytes) -> bool:
    """顶面 4 格是否全部为 U 色."""
    return _is_top_done(face_colors(flat), flat)


def top_progress(flat: bytes) -> int:
    """0..4; 顺序: 先确认底层完成, 再看顶面同色."""
    colors = face_colors(flat)
    bottom = _bottom_progress(colors, flat)
    if bottom < 3:
        return bottom
    return 4 if _is_top_done(colors, flat) else 3


def is_solved(flat: bytes) -> bool:
    """6 个面是否全部同色."""
    return _is_solved(face_colors(flat), flat)


def full_progress(flat: bytes) -> int:
    """0..5; 顺序: 全解 -> 底层 -> 顶面, 只计算一次 face_colors."""
    colors = face_colors(flat)
    if _is_solved(colors, flat):
        return 5
    bottom = _bottom_progress(colors, flat)
    if bottom < 3:
        return bottom
    return 4 if _is_top_done(colors, flat) else 3
