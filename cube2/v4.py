# v4 - 2×2×2 顶角归位 / 全解: 直接查预计算表 (无 DFS)
#
# 前提:
#   v3 已把底面 + 顶面同色解完, 只剩 4 个顶角的排列.
#
# 目标:
#   4 个顶角回到正确位置 -> 2 阶完成.
#
# 原理:
#   v4_pre.py 用 common.search 搜索 fixed 底层 12 格不动的生成元,
#   顶角拧转会得到不在 24 个 states 内的 key, 由工具自动拒绝.
#   本文件只构造轻量 Problem, 调用 common.search.run 应用查表.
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

from common.colors import CUBE
from common.cube import flatten, precompute_ops, unflatten
from common.render import arr_to_3d, show_3ds, show_arr, valid
from common.search import Move, Problem, State, run
from cube2.config import N
from cube2.moves import OPS
from cube2.progress import PROGRESS_NAME, top_progress
from cube2.progress import full_progress as progress
from cube2.v4_pre import GOAL_KEY, corner_key
from cube2.v4_pre import OUT_PATH as TABLE_FILE

DEFAULT_INPUT = Path(__file__).with_name("cube_v3.json")
OUT_JSON = Path(__file__).with_name("cube_v4.json")
OUT_WEBP = Path(__file__).with_name("cube_v4.webp")


def _pd(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


def load_table(path: Path) -> dict[str, str]:
    if not path.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 cube2/v4_pre.py")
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

    print("[v4] 查表求解顶角 (最后一步)")
    t_start = time.perf_counter()

    op_perms = precompute_ops(N, OPS)
    moves = tuple(Move(name=name, perm=tuple(perm)) for name, perm in op_perms)
    table_ops = {key: tuple(ops.split()) for key, ops in table.items()}
    table_ops.setdefault(GOAL_KEY, ())
    states_by_key = {
        key: State(sample=flat, goal=(key == GOAL_KEY), accept=True) for key in table_ops
    }
    problem = Problem(
        n=N,
        locked=(),
        states=states_by_key,
        moves=moves,
        key_of=corner_key,
    )
    result = run(problem, table_ops, flat)
    flat = result.states[-1]
    states = list(result.states)
    all_names = list(result.ops)
    titles = ["init"] + [f"#{i}  {name}" for i, name in enumerate(all_names, 1)]
    macros = result.segments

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
