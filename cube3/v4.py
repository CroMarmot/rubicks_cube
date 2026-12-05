# v4: 顶面全黄 — 直接查预计算表 (无 DFS)
#
# 目标:
#   U 面 9 格全部变黄 (progress=36). 顶层一圈 / 顶层置换不要求正确.
#
# 原理:
#   v4_pre.py 自动搜索「F2L 逐格不动」的操作序列, 在顶层状态图上
#   做 Dijkstra, 并把「顶层 21 格 0/1 mask -> 解法」写入 v4.pre.json.
#   本文件只做三件事:
#     1. 计算顶层 21 格 mask (与顶面中心颜色一致=1, 其它=0)
#     2. 查表拿到操作串并应用
#     3. 检查顶面是否全黄
#
# 运行:
#   uv run v4.py               # 解到顶面全黄
#   uv run v4.py --stop 32     # 表路径上凡 progress >= 32 即停止
import argparse
import json
import time
from pathlib import Path

import matplotlib

from config import (
    CUBE,
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from utils import OPS, apply_perm, arr_to_3d, precompute_ops, show_3ds, show_arr, valid

# ---------- 常量 ----------
DEFAULT_INPUT = str(Path(__file__).resolve().parent / "cube_v3.json")
TABLE_FILE = str(Path(__file__).resolve().parent / "v4.pre.json")
OUT_FILE = str(Path(__file__).resolve().parent / "cube_v4.webp")
OUT_JSON = str(Path(__file__).resolve().parent / "cube_v4.json")

SIDE_FACES = (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)

_PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    4: "底面十字",
    8: "底层完成",
    28: "底层+第二层",
    32: "顶十字 (EOLL)",
    36: "顶面全黄 (OCLL)",
    40: "4棱归位 (EPLL)",
    44: "完成",
}


def _pd(p: int) -> str:
    return _PROGRESS_NAME.get(p, f"progress={p}")


# ---------- progress ----------


def progress(cube: CUBE) -> int:
    """0-44, 顶层: EOLL→OCLL→EPLL→CPLL"""
    p = 0

    def c(f: int, i: int, j: int) -> int:
        return cube[f][i][j]

    # ========== 底面十字 0-4 ==========
    if c(FACE_LEFT, 2, 1) == c(FACE_LEFT, 1, 1) and c(FACE_DOWN, 1, 0) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_FRONT, 2, 1) == c(FACE_FRONT, 1, 1) and c(FACE_DOWN, 0, 1) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_RIGHT, 2, 1) == c(FACE_RIGHT, 1, 1) and c(FACE_DOWN, 1, 2) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_BACK, 2, 1) == c(FACE_BACK, 1, 1) and c(FACE_DOWN, 2, 1) == c(FACE_DOWN, 1, 1):
        p += 1
    if p != 4:
        return p

    # ========== 底面四角 5-8 ==========
    if (
        c(FACE_LEFT, 2, 2) == c(FACE_LEFT, 1, 1)
        and c(FACE_FRONT, 2, 0) == c(FACE_FRONT, 1, 1)
        and c(FACE_DOWN, 0, 0) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_FRONT, 2, 2) == c(FACE_FRONT, 1, 1)
        and c(FACE_RIGHT, 2, 0) == c(FACE_RIGHT, 1, 1)
        and c(FACE_DOWN, 0, 2) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_RIGHT, 2, 2) == c(FACE_RIGHT, 1, 1)
        and c(FACE_BACK, 2, 0) == c(FACE_BACK, 1, 1)
        and c(FACE_DOWN, 2, 2) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_BACK, 2, 2) == c(FACE_BACK, 1, 1)
        and c(FACE_LEFT, 2, 0) == c(FACE_LEFT, 1, 1)
        and c(FACE_DOWN, 2, 0) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if p != 8:
        return p

    # ========== 第二层 9-28 ==========
    if c(FACE_LEFT, 1, 2) == c(FACE_LEFT, 1, 1) and c(FACE_FRONT, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 5
    if c(FACE_FRONT, 1, 2) == c(FACE_FRONT, 1, 1) and c(FACE_RIGHT, 1, 0) == c(FACE_RIGHT, 1, 1):
        p += 5
    if c(FACE_RIGHT, 1, 2) == c(FACE_RIGHT, 1, 1) and c(FACE_BACK, 1, 0) == c(FACE_BACK, 1, 1):
        p += 5
    if c(FACE_BACK, 1, 2) == c(FACE_BACK, 1, 1) and c(FACE_LEFT, 1, 0) == c(FACE_LEFT, 1, 1):
        p += 5
    if c(FACE_LEFT, 0, 1) == c(FACE_LEFT, 1, 1) and c(FACE_UP, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 1) == c(FACE_FRONT, 1, 1) and c(FACE_UP, 2, 1) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 1) == c(FACE_RIGHT, 1, 1) and c(FACE_UP, 1, 2) == c(FACE_BACK, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 1) == c(FACE_BACK, 1, 1) and c(FACE_UP, 0, 1) == c(FACE_LEFT, 1, 1):
        p += 1
    if p != 28:
        return p

    # ========== EOLL 29-32: 顶十字 (4 棱 U 面朝上) ==========
    up_center = c(FACE_UP, 1, 1)
    if c(FACE_UP, 0, 1) == up_center:
        p += 1
    if c(FACE_UP, 1, 0) == up_center:
        p += 1
    if c(FACE_UP, 1, 2) == up_center:
        p += 1
    if c(FACE_UP, 2, 1) == up_center:
        p += 1
    if p != 32:
        return p

    # ========== OCLL 33-36: 顶面全黄 (4 角 U 面朝上) ==========
    if c(FACE_UP, 0, 0) == up_center:
        p += 1
    if c(FACE_UP, 0, 2) == up_center:
        p += 1
    if c(FACE_UP, 2, 0) == up_center:
        p += 1
    if c(FACE_UP, 2, 2) == up_center:
        p += 1
    if p != 36:
        return p

    # ========== EPLL 37-40: 4 棱归位 (侧面顶棱 = 面中心色) ==========
    if c(FACE_LEFT, 0, 1) == c(FACE_LEFT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 1) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 1) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 1) == c(FACE_BACK, 1, 1):
        p += 1
    if p != 40:
        return p

    # ========== CPLL 41-44: 4 角归位 (侧面顶角 = 面中心色) ==========
    # UFR 角: F[0][2] 和 R[0][0]
    if c(FACE_FRONT, 0, 2) == c(FACE_FRONT, 1, 1) and c(FACE_RIGHT, 0, 0) == c(FACE_RIGHT, 1, 1):
        p += 1
    # URB 角: R[0][2] 和 B[0][0]
    if c(FACE_RIGHT, 0, 2) == c(FACE_RIGHT, 1, 1) and c(FACE_BACK, 0, 0) == c(FACE_BACK, 1, 1):
        p += 1
    # UBL 角: B[0][2] 和 L[0][0]
    if c(FACE_BACK, 0, 2) == c(FACE_BACK, 1, 1) and c(FACE_LEFT, 0, 0) == c(FACE_LEFT, 1, 1):
        p += 1
    # ULF 角: L[0][2] 和 F[0][0]
    if c(FACE_LEFT, 0, 2) == c(FACE_LEFT, 1, 1) and c(FACE_FRONT, 0, 0) == c(FACE_FRONT, 1, 1):
        p += 1

    return p  # 44 = 完成


# ---------- 查表 ----------


def top_mask(cube: CUBE) -> str:
    """
    与 v4_pre.py 完全一致的查表 key: 顶层 21 格, 与顶面中心颜色一致=1, black=0.

    注意: 这里不硬编码 YELLOW, 而是以「顶面中心颜色」为准,
    和其它版本一样, 中心块颜色不参与旋转.
    """
    center = cube[FACE_UP][1][1]
    vals = ["1" if cube[FACE_UP][r][c] == center else "0" for r in range(3) for c in range(3)]
    for f in SIDE_FACES:
        vals.extend("1" if cube[f][0][c] == center else "0" for c in range(3))
    return "".join(vals)


def load_table(path: str) -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 v4_pre.py")
    return json.loads(p.read_text(encoding="utf-8"))


# ---------- 求解主流程 ----------


def solve(
    cube: CUBE,
    table: dict[str, str],
    *,
    stop: int = 36,
    do_show: bool = False,
) -> None:
    valid(cube)

    if not do_show:
        matplotlib.use("Agg")

    n = len(cube[0])
    op_perms = precompute_ops(n, OPS)
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}

    snapshots: list[CUBE] = [cube]
    titles: list[str] = ["init"]
    all_names: list[str] = []
    macros = 0

    cur = cube
    print(f"[v4] 查表求解, 目标 stop={stop} ({_pd(stop)})")

    t_start = time.perf_counter()
    while progress(cur) < stop:
        ops = table.get(top_mask(cur))
        if ops is None:
            raise RuntimeError(f"当前状态不在预计算表中: {top_mask(cur)}")
        names = ops.split()
        if not names:
            break
        for name in names:
            cur = apply_perm(cur, op_perms[name_to_idx[name]][1], n)
            all_names.append(name)
            snapshots.append(cur)
            titles.append(f"#{len(all_names)}  {name}")
        macros += 1

    t_total = time.perf_counter() - t_start
    cur_progress = progress(cur)
    print(
        f"\n[v4] 查表完成! {macros} 段 / {len(all_names)} 步, progress={cur_progress} {_pd(cur_progress)}"
    )
    if all_names:
        print(f"  解法: {' '.join(all_names)}")
    print(f"  耗时 {t_total:.4f}s")

    # 写 JSON (v4 的完成目标是顶面全黄 progress=36)
    final_cube = snapshots[-1]
    done = cur_progress >= 36
    json_path = OUT_JSON if done else f"cube_v4.{cur_progress}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v4] JSON 已保存到 {json_path}")

    # 终端展开
    for snap, t in zip(snapshots, titles):
        p = progress(snap)
        print(f"\n=== {t}  (progress={p} {_pd(p)}) ===")
        show_arr(snap)

    # 绘图
    final_path = OUT_FILE if done else f"cube_v4.{cur_progress}.webp"
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=final_path, do_show=do_show)


def load_cube(path: str) -> CUBE:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube solver v4 (查表求解, 无 DFS)")
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument(
        "--table", type=str, default=TABLE_FILE, help=f"预计算表 (默认 {TABLE_FILE})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--stop", type=int, default=36, help="求解到第几个 progress 节点 (max 36)")
    args = parser.parse_args()

    cube = load_cube(args.input)
    print(f"[v4] 输入 {args.input} (当前 progress={progress(cube)} {_pd(progress(cube))})")

    table = load_table(args.table)
    solve(cube, table, stop=args.stop, do_show=args.show)


if __name__ == "__main__":
    main()
