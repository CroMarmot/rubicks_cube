# v6: 顶棱归位 / 完成魔方 — 直接查预计算表 (无 DFS)
#
# 目标:
#   在 v5 顶角归位的基础上, 把 4 条顶棱归位, 完成整条魔方.
#
# 原理:
#   v6_pre.py 搜索「保持 F2L + 顶角已解 + 顶面全黄」的生成元,
#   在 24 个顶棱置换态上做 Dijkstra, 把「顶层 21 格颜色 -> 下一步操作」
#   写入 v6.pre.json. 本文件只做三件事:
#     1. 计算 21 格 key (颜色按 6 个中心块归一化, 不再有 black)
#     2. 逐跳查表拿到下一段操作并应用
#     3. 检查整条魔方是否完成
#
# 运行:
#   uv run v6.py               # 从 cube_v5.json 解到完成
#   uv run v6.py --show        # GUI 弹窗
import argparse
import json
import time
from pathlib import Path

import matplotlib

from config import CUBE
from utils import (
    OPS,
    apply_perm,
    arr_to_3d,
    precompute_ops,
    show_3ds,
    show_arr,
    top_positions,
    valid,
)
from v4 import progress

# ---------- 常量 ----------
DEFAULT_INPUT = str(Path(__file__).resolve().parent / "cube_v5.json")
TABLE_FILE = str(Path(__file__).resolve().parent / "v6.pre.json")
OUT_FILE = str(Path(__file__).resolve().parent / "cube_v6.webp")
OUT_JSON = str(Path(__file__).resolve().parent / "cube_v6.json")

# 顶层 21 格: 由 utils 的几何函数推导
TOP_POS = top_positions()


# ---------- key / 目标判断 ----------


def top_key(cube: CUBE) -> str:
    """
    与 v6_pre.py 一致的 21 位 key.

    颜色不硬编码, 先按 6 个中心块建立「颜色 -> 面索引」映射;
    不再涂黑任何位置.
    """
    color_to_face = {cube[f][1][1]: f for f in range(6)}
    vals: list[str] = []
    for pos in TOP_POS:
        f, rem = divmod(pos, 9)
        i, j = divmod(rem, 3)
        vals.append(str(color_to_face[cube[f][i][j]]))
    return "".join(vals)


def is_solved(cube: CUBE) -> bool:
    """整条魔方是否完成: 54 个 sticker 都与所在面的中心颜色一致."""
    return all(cube[f][i][j] == cube[f][1][1] for f in range(6) for i in range(3) for j in range(3))


def load_table(path: str) -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"预计算表 {path} 不存在, 请先运行 v6_pre.py")
    return json.loads(p.read_text(encoding="utf-8"))


# ---------- 求解主流程 ----------


def solve(
    cube: CUBE,
    table: dict[str, str],
    *,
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

    cur = cube
    print("[v6] 查表求解顶棱 (完成魔方)")

    t_start = time.perf_counter()
    macros = 0
    while not is_solved(cur):
        key = top_key(cur)
        ops = table.get(key)
        if ops is None:
            raise RuntimeError(f"当前状态不在预计算表中: {key}")
        names = ops.split()
        if not names:
            raise RuntimeError(f"魔方未完成但表中 ops 为空: {key}")
        for name in names:
            cur = apply_perm(cur, op_perms[name_to_idx[name]][1], n)
            all_names.append(name)
            snapshots.append(cur)
            titles.append(f"#{len(all_names)}  {name}")
        macros += 1
        if macros > 10:
            raise RuntimeError("查表循环异常")

    t_total = time.perf_counter() - t_start
    cur_progress = progress(cur)
    print(f"\n[v6] 完成! {macros} 段 / {len(all_names)} 步, progress={cur_progress}")
    if all_names:
        print(f"  解法: {' '.join(all_names)}")
    print(f"  耗时 {t_total:.4f}s")

    if not is_solved(cur):
        raise RuntimeError("查表后魔方仍未完成")

    # 写 JSON
    final_cube = snapshots[-1]
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v6] JSON 已保存到 {OUT_JSON}")

    # 终端展开
    for snap, t in zip(snapshots, titles):
        print(f"\n=== {t}  (progress={progress(snap)}) ===")
        show_arr(snap)

    # 绘图
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=OUT_FILE, do_show=do_show)


def load_cube(path: str) -> CUBE:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube solver v6 (顶棱归位, 查表)")
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument(
        "--table", type=str, default=TABLE_FILE, help=f"预计算表 (默认 {TABLE_FILE})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()

    cube = load_cube(args.input)
    print(f"[v6] 输入 {args.input} (当前 progress={progress(cube)})")

    table = load_table(args.table)
    solve(cube, table, do_show=args.show)


if __name__ == "__main__":
    main()
