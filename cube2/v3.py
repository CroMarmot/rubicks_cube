# v3 - 2×2×2 顶面同色: 直接查预计算表 (无 DFS)
#
# 目标:
#   U 面 4 格全部为推导出的 U 色. 顶层侧面 / 顶层置换不要求正确.
#
# 原理:
#   v3.pre.py 自动搜索「fixed 12 格逐格不动」的操作序列, 在 81 个顶层
#   朝向态上做 Dijkstra, 并把 mask -> 解法写入 v3.pre.json.
#   本文件只做三件事:
#     1. 计算顶层 12 格 mask (与推导出的 U 色一致=1, 其它=0)
#     2. 查表拿到操作串并应用
#     3. 检查顶面是否同色
#
# 全程只在长度 24 的一维数组上运算, 展示时再还原成 [6][2][2].
#
# 运行:
#   uv run cube2/v3.py
#   uv run cube2/v3.py --stop 3
#   uv run cube2/v3.py --show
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
from cube2.config import N, _idx
from cube2.moves import OPS
from cube2.v2 import progress as bottom_progress

# 顶层几何 (v3 自带)
TOP_UP = tuple(_idx(FACE_UP, row, col) for row in range(N) for col in range(N))
TOP_POS = TOP_UP + tuple(
    _idx(face, 0, col)
    for face in (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
    for col in range(N)
)

DEFAULT_INPUT = Path(__file__).with_name("cube_v2.json")
TABLE_FILE = Path(__file__).with_name("v3.pre.json")
OUT_JSON = Path(__file__).with_name("cube_v3.json")
OUT_WEBP = Path(__file__).with_name("cube_v3.webp")

PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面-单邻角",
    2: "底面-双邻角",
    3: "底层完成",
    4: "顶面同色",
}


def _pd(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


def apply_flat(flat: bytes, perm: Perm) -> bytes:
    return bytes(flat[i] for i in perm)


def top_mask(flat: bytes) -> str:
    """顶层 12 格: 与推导出的 U 色一致=1, 其它=0 (与 v3.pre.py 完全一致)."""
    up = face_colors(flat)[FACE_UP]
    if up is None:
        raise ValueError("底层未完成, 无法确定 U 色")
    return "".join("1" if flat[pos] == up else "0" for pos in TOP_POS)


def is_top_done(flat: bytes) -> bool:
    up = face_colors(flat)[FACE_UP]
    return up is not None and all(flat[pos] == up for pos in TOP_UP)


def progress(flat: bytes) -> int:
    """0..3 复用 v2 的底层进度; 4 = 顶面同色 (v3 目标)."""
    return 4 if is_top_done(flat) else bottom_progress(flat)


def load_table(path: Path) -> dict[str, str]:
    if not path.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 cube2/v3.pre.py")
    return json.loads(path.read_text(encoding="utf-8"))


def load_cube(path: Path) -> CUBE:
    if not path.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在")
    with open(path, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def solve(cube: CUBE, table: dict[str, str], *, stop: int = 4, do_show: bool = False) -> None:
    valid(cube)
    if not do_show:
        import matplotlib

        matplotlib.use("Agg")

    flat = bytes(flatten(cube))
    if bottom_progress(flat) < 3:
        raise ValueError("v3 需要底层已完成, 请先用 v2 求解")

    op_perms = precompute_ops(N, OPS)
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}

    states: list[bytes] = [flat]
    titles: list[str] = ["init"]
    all_names: list[str] = []
    macros = 0

    print(f"[v3] 查表求解, 目标 stop={stop} ({_pd(stop)})")
    t_start = time.perf_counter()
    while progress(flat) < stop:
        key = top_mask(flat)
        ops = table.get(key)
        if ops is None:
            raise RuntimeError(f"当前状态不在预计算表中: {key}")
        names = ops.split()
        if not names:
            break
        for name in names:
            flat = apply_flat(flat, op_perms[name_to_idx[name]][1])
            all_names.append(name)
            states.append(flat)
            titles.append(f"#{len(all_names)}  {name}")
        macros += 1

    t_total = time.perf_counter() - t_start
    cur_progress = progress(flat)
    print(
        f"\n[v3] 查表完成! {macros} 段 / {len(all_names)} 步, "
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
    print(f"[v3] JSON 已保存到 {OUT_JSON}")

    for snap, title in zip(states, titles):
        p = progress(snap)
        print(f"\n=== {title}  (progress={p} {_pd(p)}) ===")
        show_arr(unflatten(list(snap), N))

    cube3d_snaps = [arr_to_3d(unflatten(list(s), N)) for s in states]
    show_3ds(cube3d_snaps, titles=titles, save_path=str(OUT_WEBP), do_show=do_show)
    print(f"[v3] 3D 图已保存到 {OUT_WEBP}")


def main() -> None:
    parser = argparse.ArgumentParser(description="2×2×2 顶面同色 (查表求解, 无 DFS)")
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument(
        "--table", type=Path, default=TABLE_FILE, help=f"预计算表 (默认 {TABLE_FILE})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument(
        "--stop", type=int, default=4, choices=(3, 4), help="目标 progress (默认 4)"
    )
    args = parser.parse_args()

    cube = load_cube(args.input)
    start_flat = bytes(flatten(cube))
    start_progress = progress(start_flat)
    print(f"[v3] 输入 {args.input} (当前 progress={start_progress} {_pd(start_progress)})")

    table = load_table(args.table)
    solve(cube, table, stop=args.stop, do_show=args.show)


if __name__ == "__main__":
    main()
