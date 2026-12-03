# 魔方通用工具 (v0/v1/v2 共享)
import math

import matplotlib.pyplot as plt
import numpy as np

from config import (
    BLUE,
    COLOR_LETTER,
    CUBE,
    CUBE3D,
    FACE_BACK,
    FACE_COORDS,
    FACE_DIR,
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
)

# ---- colorama 容错 ----
try:
    from colorama import Fore, Style

    _HAS_COLORAMA = True
except ImportError:
    _HAS_COLORAMA = False


# ---------- 顶层位置 (v4/v5/v6 共用) ----------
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


# ---------- 基础校验 ----------
def valid(cube) -> None:
    assert len(cube) == 6
    n = len(cube[0])
    for face in cube:
        assert len(face) == n
        for row in face:
            assert len(row) == n
            for v in row:
                assert 0 <= v < 6


# ---------- 命令行输出 (v0 风格, 颜色字母 R/G/Y/B/O/W) ----------
def color_print(v: int) -> None:
    if not _HAS_COLORAMA:
        print(v, end="")
        return
    v2c = {
        YELLOW: Fore.YELLOW,
        BLUE: Fore.BLUE,
        RED: Fore.RED,
        GREEN: Fore.GREEN,
        ORANGE: Fore.MAGENTA,
        WHITE: Fore.WHITE,
    }
    print(f"{v2c[v]}{COLOR_LETTER[v]}{Style.RESET_ALL}", end="")


def show_arr(cube: CUBE) -> None:
    """展开图 CLI 输出"""
    valid(cube)
    n = len(cube[0])
    # UP
    for i in range(n):
        for _ in range(n):
            print(" ", end="")
        for j in range(n):
            color_print(cube[0][i][j])
        print()
    # L F R B
    for i in range(n):
        for k in (1, 2, 3, 4):
            for j in range(n):
                color_print(cube[k][i][j])
        print()
    # DOWN
    for i in range(n):
        for _ in range(n):
            print(" ", end="")
        for j in range(n):
            color_print(cube[5][i][j])
        print()


# ---------- 3D 数据结构 ----------
def set_cube(res: CUBE3D, xyz: list[int], v: tuple[int, list[int]]) -> None:
    """把一个色块 [color, 方向向量] 放到 xyz 位置上"""
    x, y, z = xyz
    if x not in res:
        res[x] = {}
    if y not in res[x]:
        res[x][y] = {}
    res[x][y][z] = v


def arr_to_3d(cube: CUBE) -> CUBE3D:
    """把 CUBE (6 面展开图) 转成 CUBE3D (3D 字典)"""
    res: CUBE3D = {}
    n = len(cube[0])
    for face_idx in range(6):
        face_coord = FACE_COORDS[face_idx]
        face_dir = FACE_DIR[face_idx]
        for i in range(n):
            for j in range(n):
                xyz = face_coord(i, j, n)
                set_cube(res, xyz, [cube[face_idx][i][j], face_dir])
    return res


def cube3d_to_arr(cube3d: CUBE3D, n=3) -> CUBE:
    """把 CUBE3D 转回 CUBE (v2 里程碑 --cli 展示用)"""
    result: CUBE = []
    for face_coord in FACE_COORDS:
        face: list[list[int]] = []
        for i in range(n):
            row: list[int] = []
            for j in range(n):
                x, y, z = face_coord(i, j, n)
                row.append(cube3d[x][y][z][0])
            face.append(row)
        result.append(face)
    return result


# ---------- 旋转 ----------
def rotateX(xyz: list[int]) -> list[int]:
    """绕 X 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))[0]


def rotateY(xyz: list[int]) -> list[int]:
    """绕 Y 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))[0]


def rotateZ(xyz: list[int]) -> list[int]:
    """绕 Z 轴顺时针 90°"""
    return np.matmul(np.array([xyz]), np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))[0]


def rotateFilter(cube3d: CUBE3D, filt, rotate_fn) -> CUBE3D:
    """对满足 filt(x,y,z) 的格子应用 rotate_fn"""
    res: CUBE3D = {}
    for x, yzv in cube3d.items():
        for y, zv in yzv.items():
            for z, v in zv.items():
                if filt(x, y, z):
                    set_cube(res, rotate_fn([x, y, z]), [v[0], rotate_fn(v[1])])
                else:
                    set_cube(res, [x, y, z], v)
    return res


# 6 个面的旋转函数
def rotate_up(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: z > 0, rotateZ)


def rotate_down(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: z < 0, rotateZ)


def rotate_left(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: y < 0, rotateY)


def rotate_right(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: y > 0, rotateY)


def rotate_front(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: x > 0, rotateX)


def rotate_back(cube3d: CUBE3D) -> CUBE3D:
    return rotateFilter(cube3d, lambda x, y, z: x < 0, rotateX)


# ---------- 魔方操作定义 (v2/v3 共用) ----------
# 标准魔方 notation: 面名 U/D/L/R/F/B 顺时针; 2 = 180°; ' = 逆时针
# 顺序: U D L R F B (同轴的面连续 → ops_axis = (idx//3)//2 直接得到轴)
OPS: list[tuple[str, callable]] = [
    # U D L R F B 顺序 (同轴的面连续: U+D 轴0, L+R 轴1, F+B 轴2)
    ("U", rotate_up),
    ("U2", lambda c: rotate_up(rotate_up(c))),
    ("U'", lambda c: rotate_up(rotate_up(rotate_up(c)))),
    ("D", rotate_down),
    ("D2", lambda c: rotate_down(rotate_down(c))),
    ("D'", lambda c: rotate_down(rotate_down(rotate_down(c)))),
    ("L", rotate_left),
    ("L2", lambda c: rotate_left(rotate_left(c))),
    ("L'", lambda c: rotate_left(rotate_left(rotate_left(c)))),
    ("R", rotate_right),
    ("R2", lambda c: rotate_right(rotate_right(c))),
    ("R'", lambda c: rotate_right(rotate_right(rotate_right(c)))),
    ("F", rotate_front),
    ("F2", lambda c: rotate_front(rotate_front(c))),
    ("F'", lambda c: rotate_front(rotate_front(rotate_front(c)))),
    ("B", rotate_back),
    ("B2", lambda c: rotate_back(rotate_back(c))),
    ("B'", lambda c: rotate_back(rotate_back(rotate_back(c)))),
]

# 每个操作属于哪个面 idx (0=U, 1=D, 2=L, 3=R, 4=F, 5=B)
OPS_FACE = [i // 3 for i in range(len(OPS))]


def ops_axis(op_idx: int) -> int:
    """返回操作 idx 所属的同轴组 (0=UD, 1=LR, 2=FB); -1 哨兵返回 -1"""
    if op_idx < 0:
        return -1
    return (op_idx // 3) // 2


# ===========================================================================
# 预计算: sticker 置换表 (v2.1 / v3.1 共用)
# ===========================================================================


def build_id_cube(n: int = 3) -> CUBE:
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


def unflatten(flat: list[int], n: int = 3) -> CUBE:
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


def precompute_ops(n: int = 3) -> list[tuple[str, tuple[int, ...]]]:
    """
    对 OPS 中每个操作, 预计算 sticker 置换表.
    返回 list[tuple[str, tuple[int, ...]]] —— 和 OPS 顺序、长度完全对齐,
    每个元素是 (op_name, perm_tuple), perm[new_sid] = old_sid
    (flat_new[i] = flat_old[perm[i]])
    调用方可以直接按 idx: op_perms[i][1] 拿置换表.
    """
    id_cube3d = arr_to_3d(build_id_cube(n))
    perms: list[tuple[str, tuple[int, ...]]] = []
    for name, op in OPS:
        new_cube = cube3d_to_arr(op(id_cube3d), n=n)
        perms.append((name, tuple(flatten(new_cube))))
    return perms


def apply_perm(cube: CUBE, perm: tuple[int, ...], n: int = 3) -> CUBE:
    """把置换表应用到 cube 上, 返回新 cube"""
    flat_old = flatten(cube)
    flat_new = [flat_old[perm[i]] for i in range(6 * n * n)]
    return unflatten(flat_new, n)


# ---------- matplotlib 绘制 ----------
def draw_cube_3d(ax, cube_3d: CUBE3D, title: str) -> None:
    """把一个 CUBE3D 画到给定 3d axes 上"""
    colors = MATPLOTLIB_COLORS
    for x, yzv in cube_3d.items():
        for y, zv in yzv.items():
            for z, v in zv.items():
                c, dxyz = v
                dx, dy, dz = dxyz
                if dx == 0:
                    X = np.array([[x, x], [x, x]])
                    Y = np.array([[y - 1, y + 1], [y - 1, y + 1]])
                    Z = np.array([[z - 1, z - 1], [z + 1, z + 1]])
                elif dy == 0:
                    X = np.array([[x - 1, x + 1], [x - 1, x + 1]])
                    Y = np.array([[y, y], [y, y]])
                    Z = np.array([[z - 1, z - 1], [z + 1, z + 1]])
                elif dz == 0:
                    X = np.array([[x - 1, x + 1], [x - 1, x + 1]])
                    Y = np.array([[y - 1, y - 1], [y + 1, y + 1]])
                    Z = np.array([[z, z], [z, z]])
                ax.plot_surface(X, Y, Z, color=colors[c])
    ax.set_title(title, fontsize=10)
    ax.set_box_aspect((1, 1, 1))
    ax.axis("off")


def show_3ds(
    cube_3ds: list[CUBE3D],
    titles: list[str] | None = None,
    save_path: str | None = None,
    do_show: bool = False,
) -> None:
    """通用 3D 网格展示; 始终 N×N 正方形布局 (N = ceil(sqrt(cnt)))"""
    cnt = len(cube_3ds)
    if cnt == 0:
        return
    # 整数平方根 → 保证 N×N 总格子数 ≥ cnt, 最终大图是正方形
    n = max(1, math.ceil(math.sqrt(cnt)))
    rows = cols = n
    fig = plt.figure(figsize=(4 * n, 4 * n))

    for i in range(cnt):
        ax = fig.add_subplot(rows, cols, i + 1, projection="3d")
        t = titles[i] if titles and i < len(titles) else f"#{i}"
        draw_cube_3d(ax, cube_3ds[i], t)

    # 空位隐藏
    for i in range(cnt, rows * cols):
        ax = fig.add_subplot(rows, cols, i + 1)
        ax.axis("off")

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=120, bbox_inches="tight")
        print(f"[utils] 图片已保存到 {save_path}")
    if do_show:
        plt.show()
    plt.close(fig)
