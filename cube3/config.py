# 3×3×3 配置: 通用定义来自 common, 这里只保留尺寸与默认初始态

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    BLUE,
    COLOR_LETTER,
    CUBE,
    CUBE3D,
    FACE_BACK,
    FACE_COORDS,
    FACE_DIR,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
    GREEN,
    MATPLOTLIB_COLORS,
    ORANGE,
    RED,
    WHITE,
    YELLOW,
    face_back,
    face_down,
    face_front,
    face_left,
    face_right,
    face_up,
)

SZ = 3

# ---- 默认测试魔方 (随机打乱), 数据见仓库根目录 cube3.json ----
# 面顺序: [U, L, F, R, B, D]
DEMO_CUBE_PATH = Path(__file__).resolve().parent.parent / "cube3.json"
DEMO_CUBE: CUBE = json.loads(DEMO_CUBE_PATH.read_text(encoding="utf-8"))

__all__ = [
    "SZ",
    "DEMO_CUBE",
    "BLUE",
    "COLOR_LETTER",
    "CUBE",
    "CUBE3D",
    "FACE_BACK",
    "FACE_COORDS",
    "FACE_DIR",
    "FACE_DOWN",
    "FACE_FRONT",
    "FACE_LEFT",
    "FACE_RIGHT",
    "FACE_UP",
    "GREEN",
    "MATPLOTLIB_COLORS",
    "ORANGE",
    "RED",
    "WHITE",
    "YELLOW",
    "face_back",
    "face_down",
    "face_front",
    "face_left",
    "face_right",
    "face_up",
]
