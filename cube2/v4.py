# v4 - 2×2×2 顶角归位 / 全解: 直接查预计算表 (无 DFS)
#
# 前提:
#   v3 已把底面 + 顶面同色解完, 只剩 4 个顶角的排列.
#
# 目标:
#   4 个顶角回到正确位置 -> 2 阶完成.
#
# 原理:
#   v4.pre.py 搜索保持 fixed 12 格不动、且 U 集合 (顶面 4 格) 不动的生成元,
#   在 4! = 24 个顶角置换态上做 Dijkstra, 把「12 格归一化 key -> 下一步操作」
#   写入 v4.pre.json. 本文件只查表、应用、检查是否全解.
#
# 运行:
#   uv run cube2/v4.py
#   uv run cube2/v4.py --show
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    CUBE,
    FACE_BACK,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from common.cube import Perm, flatten, precompute_ops, unflatten
from common.render import arr_to_3d, show_3ds, show_arr, valid
from cube2.colors import face_colors
from cube2.config import N_FLAT, N, _idx
from cube2.moves import OPS
from cube2.v3 import progress as top_progress

# 顶层几何 (v4 自带)
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)

DEFAULT_INPUT = Path(__file__).with_name("cube_v3.json")
TABLE_FILE = Path(__file__).with_name("v4.pre.json")
OUT_JSON = Path(__file__).with_name("cube_v4.json")
OUT_WEBP = Path(__file__).with_name("cube_v4.webp")

PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面-单邻角",
    2: "底面-双邻角",
    3: "底层完成",
    4: "顶面同色",
    5: "完成",
}


def _pd(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


def apply_flat(flat: bytes, perm: Perm) -> bytes:
    return bytes(flat[i] for i in perm)


def corner_key(flat: bytes) -> str:
    """12 位 key: 先用定色结果把实际颜色归一化成面序, 再按 CORNER_POS 取 12 格."""
    colors = face_colors(flat)
    if any(c is None for c in colors):
        raise ValueError("底层未完成, 无法确定全部颜色")
    color_to_face = {c: f for f, c in enumerate(colors) if c is not None}
    return "".join(str(color_to_face[flat[pos]]) for pos in CORNER_POS)


def is_solved(flat: bytes) -> bool:
    colors = face_colors(flat)
    return all(c is not None for c in colors) and all(
        flat[pos] == colors[pos // (N * N)] for pos in range(N_FLAT)
    )


def progress(flat: bytes) -> int:
    """4 以内复用 v3 的进度; 5 = 全解."""
    return 5 if is_solved(flat) else top_progress(flat)


def load_table(path: Path) -> dict[str, str]:
    if not path.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 cube2/v4.pre.py")
    return json.loads(path.read_text(encoding="utf-8"))


def load_cube(path: Path) -> CUBE:
    if not path.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在")
    with open(path, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def solve(cube: CUBE, table: dict[str, str], *, do_show: bool = False) -> None:
    valid(cube)
    if not do_show:
        import matplotlib

        matplotlib.use("Agg")

    flat = bytes(flatten(cube))
    if top_progress(flat) < 4:
        raise ValueError("v4 需要顶面同色 (v3 完成), 请先运行 v3")

    op_perms = precompute_ops(N, OPS)
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}

    states: list[bytes] = [flat]
    titles: list[str] = ["init"]
    all_names: list[str] = []
    macros = 0

    print("[v4] 查表求解顶角 (最后一步)")
    t_start = time.perf_counter()
    while not is_solved(flat):
        key = corner_key(flat)
        ops = table.get(key)
        if ops is None:
            raise RuntimeError(f"当前顶角状态不在预计算表中: {key}")
        names = ops.split()
        if not names:
            raise RuntimeError(f"未完成但表中 ops 为空: {key}")
        for name in names:
            flat = apply_flat(flat, op_perms[name_to_idx[name]][1])
            all_names.append(name)
            states.append(flat)
            titles.append(f"#{len(all_names)}  {name}")
        macros += 1
        if macros > 100:
            raise RuntimeError("查表循环异常")

    t_total = time.perf_counter() - t_start
    cur_progress = progress(flat)
    print(
        f"\n[v4] 完成! {macros} 段 / {len(all_names)} 步, "
        f"progress={cur_progress} {_pd(cur_progress)}"
    )
    if all_names:
        print(f"  解法: {' '.join(all_names)}")
    print(f"  耗时 {t_total:.4f}s")

    final_cube = unflatten(list(flat), N)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            f.write("  " + json.dumps(face, separators=(",", ":")))
            f.write(",\n" if i < len(final_cube) - 1 else "\n")
        f.write("]\n")
    print(f"[v4] JSON 已保存到 {OUT_JSON}")

    for snap, title in zip(states, titles):
        p = progress(snap)
        print(f"\n=== {title}  (progress={p} {_pd(p)}) ===")
        show_arr(unflatten(list(snap), N))

    cube3d_snaps = [arr_to_3d(unflatten(list(s), N)) for s in states]
    show_3ds(cube3d_snaps, titles=titles, save_path=str(OUT_WEBP), do_show=do_show)
    print(f"[v4] 3D 图已保存到 {OUT_WEBP}")


def main() -> None:
    parser = argparse.ArgumentParser(description="2×2×2 顶角归位 / 全解 (查表求解, 无 DFS)")
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument(
        "--table", type=Path, default=TABLE_FILE, help=f"预计算表 (默认 {TABLE_FILE})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()

    cube = load_cube(args.input)
    start_flat = bytes(flatten(cube))
    start_progress = progress(start_flat)
    print(f"[v4] 输入 {args.input} (当前 progress={start_progress} {_pd(start_progress)})")

    table = load_table(args.table)
    solve(cube, table, do_show=args.show)


if __name__ == "__main__":
    main()
