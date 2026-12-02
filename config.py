# 魔方颜色常量、类型定义、默认测试数据
# 所有版本 (v0/v1/v2) 共享

# ---- 面颜色编码 ----
#   黄
# 蓝红绿橙
#   白
YELLOW = 0
BLUE = 1
RED = 2
GREEN = 3
ORANGE = 4
WHITE = 5

# matplotlib 对应颜色 (索引 = 上面编码值)
MATPLOTLIB_COLORS = ["#FFFF00", "#0000FF", "#FF0000", "#00FF00", "#FF681F", "#FFFFFF"]

# 颜色编码 → 终端显示字母
COLOR_LETTER: dict[int, str] = {
    YELLOW: "Y",
    BLUE: "B",
    RED: "R",
    GREEN: "G",
    ORANGE: "O",
    WHITE: "W",
}

# 面顺序: [U, L, F, R, B, D]
FACE_UP = 0
FACE_LEFT = 1
FACE_FRONT = 2
FACE_RIGHT = 3
FACE_BACK = 4
FACE_DOWN = 5

# ---- 类型别名 (Python 3.12+ `type` 关键字) ----
# 6 面展开图: [U, L, F, R, B, D], 每个面 n×n
type CUBE = list[list[list[int]]]
# [x][y][z] => (color, xyz 扩展方向向量)
type CUBE3D = dict[int, dict[int, dict[int, tuple[int, list[int]]]]]


# ---- 面 → 3D 坐标 helper ----
# 返回该面 (i,j) 位置在 3D 空间的 [x,y,z]
def face_up(i, j, n=3) -> list[int]:
    return [2 * i - (n - 1), 2 * j - (n - 1), +n]


def face_left(i, j, n=3) -> list[int]:
    return [2 * j - (n - 1), -n, (n - 1) - 2 * i]


def face_front(i, j, n=3) -> list[int]:
    return [+n, 2 * j - (n - 1), (n - 1) - 2 * i]


def face_right(i, j, n=3) -> list[int]:
    return [(n - 1) - 2 * j, +n, (n - 1) - 2 * i]


def face_back(i, j, n=3) -> list[int]:
    return [-n, (n - 1) - 2 * j, (n - 1) - 2 * i]


def face_down(i, j, n=3) -> list[int]:
    return [(n - 1) - 2 * i, 2 * j - (n - 1), -n]


FACE_COORDS = [face_up, face_left, face_front, face_right, face_back, face_down]
# 每个面的颜色方向向量 (决定 surface 在 x/y/z 哪个方向)
FACE_DIR = [[1, 1, 0], [1, 0, 1], [0, 1, 1], [1, 0, 1], [0, 1, 1], [1, 1, 0]]

# ---- 默认测试魔方 (随机打乱) ----
DEMO_CUBE: CUBE = [
    [  # UP
        [RED, ORANGE, GREEN],
        [YELLOW, YELLOW, ORANGE],
        [BLUE, WHITE, ORANGE],
    ],
    [  # 左
        [BLUE, GREEN, YELLOW],
        [RED, BLUE, YELLOW],
        [WHITE, ORANGE, RED],
    ],
    [  # 前
        [ORANGE, RED, WHITE],
        [RED, RED, YELLOW],
        [YELLOW, WHITE, RED],
    ],
    [  # 右
        [BLUE, GREEN, WHITE],
        [BLUE, GREEN, BLUE],
        [WHITE, BLUE, YELLOW],
    ],
    [  # 后
        [ORANGE, YELLOW, YELLOW],
        [RED, ORANGE, GREEN],
        [ORANGE, BLUE, GREEN],
    ],
    [  # 下
        [GREEN, GREEN, BLUE],
        [WHITE, WHITE, ORANGE],
        [RED, WHITE, GREEN],
    ],
]
