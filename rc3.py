# rc3.py — 3×3×3 完整求解流水线
#
# 把 v2_1 ~ v6 的求解逻辑串起来, 直接从初始打乱态一次性解到完成:
#   v2_1  DFS  -> 底层 (progress 8)
#   v3    查表 -> 第二层 (progress 28)
#   v4    查表 -> 顶面全黄 (progress >= 36)
#   v5    查表 -> 顶角归位
#   v6    查表 -> 顶棱归位, 完成
#
# 不含任何 pre 预计算逻辑, 但运行前会检查:
#   v3.pre.json / v4.pre.json / v5.pre.json / v6.pre.json
# 缺失时会自动运行对应的 v*_pre.py 生成; 生成失败才报错.
#
# 输出:
#   cube_rc.webp  从初始态到完成态的全部过程快照
#
# 运行:
#   uv run rc3.py
#   uv run rc3.py --show   # GUI 弹窗
import argparse
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT / "cube3"
sys.path.insert(0, str(PROJECT))

from common.cli import CUBE_HELP_EPILOG
from config import CUBE, DEMO_CUBE
from utils import OPS, apply_perm, arr_to_3d, precompute_ops, show_3ds, show_arr, valid

# ---------- 常量 ----------
PRE_TABLES = ("v3.pre.json", "v4.pre.json", "v5.pre.json", "v6.pre.json")
OUT_FILE = str(PROJECT / "cube_rc.webp")


# ---------- 加载 ----------
def _load_module(filename: str, name: str):
    """按文件路径加载带点号的模块名 (如 v2_1.py)."""
    path = PROJECT / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 {filename}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_pre_tables() -> None:
    """检查预计算表; 缺失时先尝试运行对应的 v*_pre.py."""
    for name in PRE_TABLES:
        if (PROJECT / name).exists():
            continue
        script = name.replace(".pre.json", "_pre.py")
        if not (PROJECT / script).exists():
            raise FileNotFoundError(f"缺少 {name}, 且找不到生成脚本 {script}")
        print(f"[rc] 缺少 {name}, 自动运行 {script} ...")
        try:
            subprocess.run([sys.executable, script], cwd=PROJECT, check=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"生成 {name} 失败: {script} 退出码 {exc.returncode}") from exc
        if not (PROJECT / name).exists():
            raise RuntimeError(f"{script} 已运行, 但没有生成 {name}")
    print(f"[rc] 预计算表检查通过: {', '.join(PRE_TABLES)}")


def load_table(name: str) -> dict[str, str]:
    return json.loads((PROJECT / name).read_text(encoding="utf-8"))


# ---------- 主流程 ----------
def solve(do_show: bool = False) -> None:
    if not do_show:
        matplotlib.use("Agg")

    sys.path.insert(0, str(PROJECT))
    m21 = _load_module("v2_1.py", "rc_v21")
    m3 = _load_module("v3.py", "rc_v3")
    import v4 as m4
    import v5 as m5
    import v6 as m6

    check_pre_tables()
    table3 = load_table("v3.pre.json")
    table4 = load_table("v4.pre.json")
    table5 = load_table("v5.pre.json")
    table6 = load_table("v6.pre.json")

    op_perms = precompute_ops(3, OPS)
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}

    cur = DEMO_CUBE
    valid(cur)

    snapshots: list[CUBE] = [cur]
    titles: list[str] = ["init"]
    all_ops: list[str] = []
    stage_steps: list[tuple[str, int]] = []

    def apply_names(names: list[str], stage: str) -> None:
        nonlocal cur
        for name in names:
            cur = apply_perm(cur, op_perms[name_to_idx[name]][1], 3)
            all_ops.append(name)
            snapshots.append(cur)
            titles.append(f"#{len(all_ops)}  {name}  [{stage}]")

    t0 = time.perf_counter()
    print(f"[rc] 初始态 progress={m4.progress(cur)}")

    # ---- v2_1: 底层 ----
    n0 = len(all_ops)
    for dst in range(1, 9):
        if m21.progress(cur) >= dst:
            continue
        _states, ops = m21.solve_steps(cur, dst, op_perms)
        apply_names(ops, "v2_1")
        print(f"  [v2_1] progress → {dst}: {len(ops)} 步")
    stage_steps.append(("v2_1 底层", len(all_ops) - n0))
    print(f"[v2_1] 底层完成, {len(all_ops) - n0} 步, progress={m21.progress(cur)}")

    # ---- v3: 第二层 (查表) ----
    n0 = len(all_ops)
    _states, ops, _logs = m3.solve_steps(cur, table3, op_perms, name_to_idx)
    apply_names(ops, "v3")
    stage_steps.append(("v3 第二层", len(all_ops) - n0))
    print(f"[v3] 第二层完成, {len(all_ops) - n0} 步, progress={m3.progress(cur)}")

    # ---- v4: 顶面全黄 ----
    n0 = len(all_ops)
    while m4.progress(cur) < 36:
        key = m4.top_mask(cur)
        ops = table4.get(key)
        if ops is None:
            raise RuntimeError(f"v4 查表失败: {key}")
        if not ops.split():
            raise RuntimeError(f"v4 表项为空但顶面未全黄: {key}")
        apply_names(ops.split(), "v4")
    stage_steps.append(("v4 顶面全黄", len(all_ops) - n0))
    print(f"[v4] 顶面全黄, {len(all_ops) - n0} 步, progress={m4.progress(cur)}")

    # ---- v5: 顶角归位 ----
    n0 = len(all_ops)
    while not m5.corners_solved(cur):
        key = m5.corner_key(cur)
        ops = table5.get(key)
        if ops is None:
            raise RuntimeError(f"v5 查表失败: {key}")
        if not ops.split():
            raise RuntimeError(f"v5 表项为空但顶角未归位: {key}")
        apply_names(ops.split(), "v5")
    stage_steps.append(("v5 顶角归位", len(all_ops) - n0))
    print(f"[v5] 顶角归位, {len(all_ops) - n0} 步")

    # ---- v6: 顶棱归位 / 完成 ----
    n0 = len(all_ops)
    while not m6.is_solved(cur):
        key = m6.top_key(cur)
        ops = table6.get(key)
        if ops is None:
            raise RuntimeError(f"v6 查表失败: {key}")
        if not ops.split():
            raise RuntimeError(f"v6 表项为空但魔方未完成: {key}")
        apply_names(ops.split(), "v6")
    stage_steps.append(("v6 完成", len(all_ops) - n0))
    print(f"[v6] 完成! {len(all_ops) - n0} 步, progress={m4.progress(cur)}")

    elapsed = time.perf_counter() - t0
    print(f"\n[rc] 全部完成! 共 {len(all_ops)} 步, 耗时 {elapsed:.2f}s")
    for stage, steps in stage_steps:
        print(f"  {stage}: {steps} 步")
    if all_ops:
        print(f"  完整解法: {' '.join(all_ops)}")

    # 终端展开: 每个快照
    for snap, title in zip(snapshots, titles):
        print(f"\n=== {title}  (progress={m4.progress(snap)}) ===")
        show_arr(snap)

    # 一张总图展示完整过程
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=OUT_FILE, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="3×3×3 完整求解流水线 (v2_1 → v6)",
        epilog=CUBE_HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()
    solve(do_show=args.show)


if __name__ == "__main__":
    main()
