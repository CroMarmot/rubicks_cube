# v3 - 2×2×2 顶面同色: 直接查预计算表 (无 DFS)
#
# 目标:
#   U 面 4 格全部为推导出的 U 色. 顶层侧面 / 顶层置换不要求正确.
#
# 原理:
#   v3_pre.py 自动搜索「fixed 12 格逐格不动」的操作序列, 在 81 个顶层
#   朝向态上做 Dijkstra, 并把 mask -> 解法写入 v3.pre.json.
#   本文件只做三件事:
#     1. 计算顶层 12 格 mask (与推导出的 U 色一致=1, 其它=0)
#     2. 构造轻量 Problem, 调用 common.search.run 应用查表
#     3. 检查顶面是否同色并输出快照
#
# 全程只在长度 24 的一维数组上运算, 展示时再还原成 [6][2][2].
#
# 运行:
#   uv run cube2/v3.py
#   uv run cube2/v3.py --show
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
from cube2.progress import PROGRESS_NAME, bottom_progress
from cube2.progress import top_progress as progress
from cube2.v3_pre import GOAL_KEY, top_mask
from cube2.v3_pre import OUT_PATH as TABLE_FILE

DEFAULT_INPUT = Path(__file__).with_name("cube_v2.json")
OUT_JSON = Path(__file__).with_name("cube_v3.json")
OUT_WEBP = Path(__file__).with_name("cube_v3.webp")


def _pd(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


def load_table(path: Path) -> dict[str, str]:
    if not path.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 cube2/v3_pre.py")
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
    if bottom_progress(flat) < 3:
        raise ValueError("v3 需要底层已完成, 请先用 v2 求解")

    print("[v3] 查表求解")
    t_start = time.perf_counter()

    op_perms = precompute_ops(N, OPS)
    moves = tuple(Move(name=name, perm=tuple(perm)) for name, perm in op_perms)
    table_ops = {key: tuple(ops.split()) for key, ops in table.items()}
    # 顶面同色: U 面 4 格为 1, 侧面 row0 为 0
    table_ops.setdefault(GOAL_KEY, ())
    states_by_key = {
        key: State(sample=flat, goal=(key == GOAL_KEY), accept=True) for key in table_ops
    }
    problem = Problem(
        n=N,
        locked=(),
        states=states_by_key,
        moves=moves,
        key_of=top_mask,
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
    args = parser.parse_args()

    cube = load_cube(args.input)
    start_flat = bytes(flatten(cube))
    start_progress = progress(start_flat)
    print(f"[v3] 输入 {args.input} (当前 progress={start_progress} {_pd(start_progress)})")

    table = load_table(args.table)
    solve(cube, table, do_show=args.show)


if __name__ == "__main__":
    main()
