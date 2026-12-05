# 通用终端输出与 3D 绘制 (n 阶通用)

import math

import matplotlib.pyplot as plt
import numpy as np

from common.colors import (
    BLUE,
    COLOR_LETTER,
    CUBE,
    CUBE3D,
    FACE_COORDS,
    FACE_DIR,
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


# ---------- 基础校验 ----------
def valid(cube: CUBE) -> None:
    assert len(cube) == 6
    n = len(cube[0])
    for face in cube:
        assert len(face) == n
        for row in face:
            assert len(row) == n
            for v in row:
                assert 0 <= v < 6


# ---------- 命令行输出 (颜色字母 R/G/Y/B/O/W) ----------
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
    """展开图 CLI 输出: U 在上, L/F/R/B 一行, D 在下"""
    valid(cube)
    n = len(cube[0])
    for i in range(n):
        for _ in range(n):
            print(" ", end="")
        for j in range(n):
            color_print(cube[0][i][j])
        print()
    for i in range(n):
        for k in (1, 2, 3, 4):
            for j in range(n):
                color_print(cube[k][i][j])
        print()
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
    res.setdefault(x, {}).setdefault(y, {})[z] = v


def arr_to_3d(cube: CUBE) -> CUBE3D:
    """把 CUBE (6 面展开图) 转成 CUBE3D (3D 字典)"""
    res: CUBE3D = {}
    n = len(cube[0])
    for face_idx in range(6):
        face_coord = FACE_COORDS[face_idx]
        face_dir = FACE_DIR[face_idx]
        for i in range(n):
            for j in range(n):
                set_cube(res, face_coord(i, j, n), [cube[face_idx][i][j], face_dir])
    return res


def cube3d_to_arr(cube3d: CUBE3D, n) -> CUBE:
    """把 CUBE3D 转回 CUBE (终端输出用)"""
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
                else:
                    X = np.array([[x - 1, x + 1], [x - 1, x + 1]])
                    Y = np.array([[y - 1, y - 1], [y + 1, y + 1]])
                    Z = np.array([[z, z], [z, z]])
                ax.plot_surface(X, Y, Z, color=colors[c])
    ax.set_title(title, fontsize=10)
    ax.set_box_aspect((1, 1, 1))
    ax.axis("off")


def show_3ds(
    cube_3ds: list[CUBE3D | None],
    titles: list[str] | None = None,
    save_path: str | None = None,
    do_show: bool = False,
    layout: tuple[int, int] | None = None,
) -> None:
    """通用 3D 网格展示; 默认 N×N 正方形布局 (N = ceil(sqrt(cnt)));
    layout=(rows, cols) 可指定行列; 列表中的 None 表示空位."""
    cnt = len(cube_3ds)
    if cnt == 0:
        return
    if layout is None:
        n = max(1, math.ceil(math.sqrt(cnt)))
        rows = cols = n
    else:
        rows, cols = layout
    fig = plt.figure(figsize=(4 * cols, 4 * rows))

    for i in range(rows * cols):
        snap = cube_3ds[i] if i < cnt else None
        if snap is None:
            ax = fig.add_subplot(rows, cols, i + 1)
            ax.axis("off")
            continue
        ax = fig.add_subplot(rows, cols, i + 1, projection="3d")
        t = titles[i] if titles and i < len(titles) else f"#{i}"
        draw_cube_3d(ax, snap, t)

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=120, bbox_inches="tight")
        print(f"[utils] 图片已保存到 {save_path}")
    if do_show:
        plt.show()
    plt.close(fig)
