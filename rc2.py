# rc2.py — 2×2×2 完整求解流水线
#
# 把 v2 ~ v4 的求解逻辑串起来, 直接从初始打乱态一次性解到完成:
#   v2 (IDDFS)  -> 底层 (progress 3)
#   v3 (查表)   -> 顶面同色 (progress 4)
#   v4 (查表)   -> 顶角归位 / 全解 (progress 5)
#
# v1 只是固定角与 U/R/B 基础旋转的展示, 不改变状态, 因此不进入求解流水线.
#
# 约束:
#   - 不引用任何 cube2 下 v 开头的运行时模块 (v1.py ~ v4.py),
#     只依赖 config / colors / moves / progress / common 以及 v?_pre 的导出.
#   - 不提供 --stop 参数, 一次解到完成.
#
# 不含任何 pre 预计算逻辑, 但运行前会检查:
#   v3.pre.json / v4.pre.json
# 缺失时会自动运行对应的 v*_pre.py 生成; 生成失败才报错.
#
# 输出:
#   cube2/cube_rc.webp  从初始态到完成态的全部过程快照
#
# 运行:
#   uv run rc2.py
#   uv run rc2.py --show   # GUI 弹窗
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT / "cube2"
sys.path.insert(0, str(ROOT))

from common.cli import CUBE_HELP_EPILOG
from common.cube import OpPerms, Perm, flatten, precompute_ops, unflatten
from common.render import arr_to_3d, show_3ds, show_arr, valid
from common.search import Move, Problem, State, run
from cube2.config import DEMO_CUBE, N
from cube2.moves import OPS
from cube2.progress import (
    PROGRESS_NAME,
    bottom_progress,
    full_progress,
    top_progress,
)
from cube2.v3_pre import GOAL_KEY as V3_GOAL_KEY
from cube2.v3_pre import OUT_PATH as V3_TABLE
from cube2.v3_pre import top_mask
from cube2.v4_pre import GOAL_KEY as V4_GOAL_KEY
from cube2.v4_pre import OUT_PATH as V4_TABLE
from cube2.v4_pre import corner_key

# ---------- 常量 ----------
PRE_TABLES = (V3_TABLE, V4_TABLE)
OUT_FILE = str(PROJECT / "cube_rc.webp")

type Flat = bytes


# ---------- 加载 ----------
def check_pre_tables() -> None:
    """检查预计算表; 缺失时先尝试运行对应的 v*_pre.py."""
    for path in PRE_TABLES:
        if path.exists():
            continue
        script = path.with_name(path.name.replace(".pre.json", "_pre.py"))
        if not script.exists():
            raise FileNotFoundError(f"缺少 {path.name}, 且找不到生成脚本 {script.name}")
        print(f"[rc] 缺少 {path.name}, 自动运行 {script.name} ...")
        try:
            subprocess.run([sys.executable, str(script)], cwd=PROJECT, check=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                f"生成 {path.name} 失败: {script.name} 退出码 {exc.returncode}"
            ) from exc
        if not path.exists():
            raise RuntimeError(f"{script.name} 已运行, 但没有生成 {path.name}")
    print(f"[rc] 预计算表检查通过: {', '.join(p.name for p in PRE_TABLES)}")


def load_table(path: Path) -> dict[str, str]:
    """读取预计算表."""
    return json.loads(path.read_text(encoding="utf-8"))


# ---------- v2: 底层 IDDFS ----------
def _apply(state: Flat, perm: Perm) -> Flat:
    return bytes(state[i] for i in perm)


def _dfs(
    state: Flat,
    depth: int,
    limit: int,
    stop: int,
    op_perms: OpPerms,
    last_face: int,
    path: list[str],
    best: dict[Flat, int],
) -> bool:
    if bottom_progress(state) >= stop:
        return True
    if depth >= limit:
        return False
    for idx, (name, perm) in enumerate(op_perms):
        face = idx // 3
        if face == last_face:
            continue
        nxt = _apply(state, perm)
        nd = depth + 1
        if best.get(nxt, 1 << 30) <= nd:
            continue
        best[nxt] = nd
        path.append(name)
        if _dfs(nxt, nd, limit, stop, op_perms, face, path, best):
            return True
        path.pop()
    return False


def solve_bottom_steps(
    start: Flat,
    stop: int,
    op_perms: OpPerms,
    max_depth: int = 40,
) -> list[str]:
    """迭代加深, 返回到达 bottom_progress >= stop 的最短操作序列."""
    for limit in range(1, max_depth + 1):
        print(f"  [v2] 深度上限 {limit}", flush=True)
        best: dict[Flat, int] = {start: 0}
        path: list[str] = []
        if _dfs(start, 0, limit, stop, op_perms, -1, path, best):
            return path
    raise RuntimeError(f"超过最大深度 {max_depth}")


# ---------- v3 / v4: 查表 ----------
def _run_table(
    flat: Flat,
    table: dict[str, str],
    key_of,
    goal_key: str,
    op_perms: OpPerms,
):
    """构造轻量 Problem 并调用 common.search.run 逐段查表."""
    moves = tuple(Move(name=name, perm=tuple(perm)) for name, perm in op_perms)
    table_ops = {key: tuple(ops.split()) for key, ops in table.items()}
    table_ops.setdefault(goal_key, ())
    states_by_key = {
        key: State(sample=flat, goal=(key == goal_key), accept=True) for key in table_ops
    }
    problem = Problem(
        n=N,
        locked=(),
        states=states_by_key,
        moves=moves,
        key_of=key_of,
    )
    return run(problem, table_ops, flat)


# ---------- 主流程 ----------
def _pd(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


def solve(do_show: bool = False) -> None:
    if not do_show:
        matplotlib.use("Agg")

    check_pre_tables()
    table3 = load_table(V3_TABLE)
    table4 = load_table(V4_TABLE)

    op_perms = precompute_ops(N, OPS)
    perm_by_name = dict(op_perms)

    valid(DEMO_CUBE)
    flat = bytes(flatten(DEMO_CUBE))

    snapshots: list[Flat] = [flat]
    titles: list[str] = ["init"]
    all_ops: list[str] = []
    stage_steps: list[tuple[str, int]] = []

    def apply_names(names: list[str], stage: str) -> None:
        nonlocal flat
        for name in names:
            flat = _apply(flat, perm_by_name[name])
            all_ops.append(name)
            snapshots.append(flat)
            titles.append(f"#{len(all_ops)}  {name}  [{stage}]")

    def apply_result(result, stage: str) -> None:
        nonlocal flat
        for name, state in zip(result.ops, result.states[1:]):
            all_ops.append(name)
            snapshots.append(state)
            titles.append(f"#{len(all_ops)}  {name}  [{stage}]")
        flat = result.states[-1]

    t0 = time.perf_counter()
    print(f"[rc] 初始态 progress={full_progress(flat)}")

    # ---- v2: 底层 ----
    n0 = len(all_ops)
    for milestone in range(1, 4):
        if bottom_progress(flat) >= milestone:
            continue
        ops = solve_bottom_steps(flat, milestone, op_perms)
        apply_names(ops, "v2")
        print(f"  [v2] progress → {milestone}: {len(ops)} 步")
    stage_steps.append(("v2 底层", len(all_ops) - n0))
    print(f"[v2] 底层完成, {len(all_ops) - n0} 步, progress={bottom_progress(flat)}")

    # ---- v3: 顶面同色 (查表) ----
    n0 = len(all_ops)
    result3 = _run_table(flat, table3, top_mask, V3_GOAL_KEY, op_perms)
    apply_result(result3, "v3")
    stage_steps.append(("v3 顶面同色", len(all_ops) - n0))
    print(f"[v3] 顶面同色, {len(all_ops) - n0} 步, progress={top_progress(flat)}")

    # ---- v4: 顶角归位 / 全解 (查表) ----
    n0 = len(all_ops)
    result4 = _run_table(flat, table4, corner_key, V4_GOAL_KEY, op_perms)
    apply_result(result4, "v4")
    stage_steps.append(("v4 顶角归位", len(all_ops) - n0))
    print(f"[v4] 完成! {len(all_ops) - n0} 步, progress={full_progress(flat)}")

    elapsed = time.perf_counter() - t0
    print(f"\n[rc] 全部完成! 共 {len(all_ops)} 步, 耗时 {elapsed:.2f}s")
    for stage, steps in stage_steps:
        print(f"  {stage}: {steps} 步")
    if all_ops:
        print(f"  完整解法: {' '.join(all_ops)}")

    # 终端展开: 每个快照
    for snap, title in zip(snapshots, titles):
        p = full_progress(snap)
        print(f"\n=== {title}  (progress={p} {_pd(p)}) ===")
        show_arr(unflatten(list(snap), N))

    # 一张总图展示完整过程
    cube3d_snaps = [arr_to_3d(unflatten(list(s), N)) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=OUT_FILE, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="2×2×2 完整求解流水线 (v2 → v4)",
        epilog=CUBE_HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()
    solve(do_show=args.show)


if __name__ == "__main__":
    main()
