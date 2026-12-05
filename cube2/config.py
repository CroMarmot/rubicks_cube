# 2×2×2 配置: 固定角 + 初始态

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)

N = 2
# 固定角: 左-前-底 (LFB = Left-Front-Bottom, 代码面序中为 LFD)
# 固定它之后, 只允许转动不含该角的三个面: U / R / B
FIXED_CORNER = "LFD"

DEMO_CUBE_PATH = Path(__file__).resolve().parent.parent / "cube2.json"
DEMO_CUBE = json.loads(DEMO_CUBE_PATH.read_text(encoding="utf-8"))

# 固定角 LFD 的 3 个 sticker: L[1][1], F[1][0], D[0][0]
LFD_STICKERS = ((FACE_LEFT, 1, 1), (FACE_FRONT, 1, 0), (FACE_DOWN, 0, 0))
# 对应的一维扁平下标, 顺序与 LFD_STICKERS 一致
LFD_FLAT = tuple(f * N * N + i * N + j for f, i, j in LFD_STICKERS)
# 初始态下固定角的 3 个颜色 (求解全程不变)
LFD_COLORS = tuple(DEMO_CUBE[f][i][j] for f, i, j in LFD_STICKERS)

N_FLAT = 6 * N * N


def _idx(face: int, row: int, col: int) -> int:
    return face * N * N + row * N + col


# 顶层 12 格: U 面 4 格 + 侧面 row0 各 2 格 (位序固定, 作为 mask key)
TOP_POS = tuple(range(FACE_UP * N * N, FACE_UP * N * N + N * N)) + tuple(
    _idx(face, 0, col)
    for face in (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
    for col in range(N)
)
# 底层 12 格: 顶层之外的补集, 生成元必须逐格不动
FIXED_FLAT = tuple(i for i in range(N_FLAT) if i not in frozenset(TOP_POS))
# 顶层 4 角 (U sticker, 侧面 sticker 1, 侧面 sticker 2), 顺序 UBL/UBR/UFR/ULF
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)
TOP_UP = tuple(tri[0] for tri in TOP_CORNERS)  # U 面 4 格
# 顶层 12 格按 4 个顶角的 3 sticker 展开 (v4 的置换 key 顺序)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)
