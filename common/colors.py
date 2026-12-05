# 魔方颜色、面序、类型与面坐标 (cube2 / cube3 共享)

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

# 对面颜色
OPPOSITE: dict[int, int] = {
    YELLOW: WHITE,
    WHITE: YELLOW,
    BLUE: GREEN,
    GREEN: BLUE,
    RED: ORANGE,
    ORANGE: RED,
}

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

# ---- 类型别名 ----
# 6 面展开图: [U, L, F, R, B, D], 每个面 n×n
type CUBE = list[list[list[int]]]
# [x][y][z] => (color, xyz 扩展方向向量)
type CUBE3D = dict[int, dict[int, dict[int, tuple[int, list[int]]]]]


# ---- 面 → 3D 坐标 helper (n 阶通用) ----
def face_up(i, j, n) -> list[int]:
    return [2 * i - (n - 1), 2 * j - (n - 1), +n]


def face_left(i, j, n) -> list[int]:
    return [2 * j - (n - 1), -n, (n - 1) - 2 * i]


def face_front(i, j, n) -> list[int]:
    return [+n, 2 * j - (n - 1), (n - 1) - 2 * i]


def face_right(i, j, n) -> list[int]:
    return [(n - 1) - 2 * j, +n, (n - 1) - 2 * i]


def face_back(i, j, n) -> list[int]:
    return [-n, (n - 1) - 2 * j, (n - 1) - 2 * i]


def face_down(i, j, n) -> list[int]:
    return [(n - 1) - 2 * i, 2 * j - (n - 1), -n]


FACE_COORDS = [face_up, face_left, face_front, face_right, face_back, face_down]
# 每个面在 3D 空间中可变的方向 (0 表示该轴固定)
FACE_DIR = [[1, 1, 0], [1, 0, 1], [0, 1, 1], [1, 0, 1], [0, 1, 1], [1, 1, 0]]


def solved_cube(n: int) -> CUBE:
    """构造 n 阶已完成魔方: 第 i 面全部为颜色 i."""
    return [[[color] * n for _ in range(n)] for color in range(6)]
