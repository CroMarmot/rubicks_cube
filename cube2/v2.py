# v2 - 2×2×2 底面阶段: progress + 迭代加深 DFS
#
# 固定角 LFD: 只允许 U / R / B, 每个面含 1/2/3 倍操作 (共 9 个).
# 运算使用 1×(6nn) 扁平 bytes; 只做展示时还原成 [6][2][2].
#
# 定色 (不用 opposite): 见 cube2/colors.py, 返回 ULFRBD 面序数组.
#
# 底面 progress (按与固定块的关联计分):
#   0 初始状态 (仅对角正确也得 0)
#   1 相邻角 DFR 或 DBL 正确
#   2 两个相邻角都正确
#   3 对角 DBR 也正确 -> 底层完成
#
# 运行:
#   uv run cube2/v2.py
#   uv run cube2/v2.py --stop 1
#   uv run cube2/v2.py --show

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import CUBE, FACE_BACK, FACE_DOWN, FACE_RIGHT
from common.cube import OpPerms, Perm, flatten, precompute_ops, unflatten
from common.render import arr_to_3d, show_3ds, show_arr, valid
from cube2.colors import face_colors
from cube2.config import DEMO_CUBE, N
from cube2.moves import OPS

# 1×(6nn) 扁平状态
type Flat = bytes

PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面-单邻角",
    2: "底面-双邻角",
    3: "底层完成",
}

OUT_JSON = Path(__file__).with_name("cube_v2.json")
OUT_WEBP = Path(__file__).with_name("cube_v2.webp")


def _idx(face: int, row: int, col: int) -> int:
    return face * N * N + row * N + col


def progress(flat: Flat) -> int:
    """底面阶段进度: 0..3 (相邻角先按共享的两个面判定)."""
    colors = face_colors(flat)
    right, back = colors[FACE_RIGHT], colors[FACE_BACK]
    if right is None or back is None:
        return (right is not None) + (back is not None)

    # 两个相邻角成立 -> 块已确定; 用 D / B / R 三色拼最后一个角
    dbr_ok = (
        flat[_idx(FACE_DOWN, 1, 1)] == colors[FACE_DOWN]
        and flat[_idx(FACE_BACK, 1, 0)] == back
        and flat[_idx(FACE_RIGHT, 1, 1)] == right
    )
    return 3 if dbr_ok else 2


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
    if progress(state) >= stop:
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


def solve_steps(
    start: Flat,
    stop: int,
    op_perms: OpPerms,
    max_depth: int = 40,
) -> list[str]:
    """迭代加深, 返回到达 stop 的最短操作序列."""
    for limit in range(1, max_depth + 1):
        print(f"  [v2] 深度上限 {limit}", flush=True)
        best: dict[Flat, int] = {start: 0}
        path: list[str] = []
        if _dfs(start, 0, limit, stop, op_perms, -1, path, best):
            return path
    raise RuntimeError(f"超过最大深度 {max_depth}")


def solve(cube: CUBE, *, stop: int = 3, do_show: bool = False) -> None:
    valid(cube)
    if not do_show:
        import matplotlib

        matplotlib.use("Agg")

    flat = bytes(flatten(cube))
    t0 = time.perf_counter()
    op_perms = precompute_ops(N, OPS)
    print(f"[v2] 预计算 {len(op_perms)} 个操作, {time.perf_counter() - t0:.3f}s")
    print(f"[v2] 初始 progress={progress(flat)} [{PROGRESS_NAME[progress(flat)]}]")

    states: list[Flat] = [flat]
    titles: list[str] = ["init"]
    step = 0
    perm_by_name: dict[str, Perm] = dict(op_perms)

    t_dfs = time.perf_counter()
    for milestone in range(1, stop + 1):
        if progress(flat) >= milestone:
            continue
        ops = solve_steps(flat, milestone, op_perms)
        print(
            f"  milestone {milestone} [{PROGRESS_NAME[milestone]}]: {len(ops)} 步 = {' '.join(ops)}"
        )
        for name in ops:
            flat = _apply(flat, perm_by_name[name])
            step += 1
            states.append(flat)
            titles.append(f"#{step} {name}")
    print(
        f"[v2] 完成: {step} 步, progress={progress(flat)} "
        f"[{PROGRESS_NAME[progress(flat)]}], DFS 耗时 {time.perf_counter() - t_dfs:.3f}s"
    )

    final_cube = unflatten(list(flat), N)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            f.write("  " + json.dumps(face, separators=(",", ":")))
            f.write(",\n" if i < len(final_cube) - 1 else "\n")
        f.write("]\n")
    print(f"[v2] JSON 已保存到 {OUT_JSON}")

    for snap, title in zip(states, titles):
        p = progress(snap)
        print(f"\n=== {title}  (progress={p} {PROGRESS_NAME[p]}) ===")
        show_arr(unflatten(list(snap), N))

    cube3d_snaps = [arr_to_3d(unflatten(list(s), N)) for s in states]
    show_3ds(cube3d_snaps, titles=titles, save_path=str(OUT_WEBP), do_show=do_show)
    print(f"[v2] 3D 图已保存到 {OUT_WEBP}")


def main() -> None:
    parser = argparse.ArgumentParser(description="2×2×2 底面阶段求解 (progress + IDDFS)")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument(
        "--stop", type=int, default=3, choices=(1, 2, 3), help="目标 progress (默认 3)"
    )
    args = parser.parse_args()
    solve(DEMO_CUBE, stop=args.stop, do_show=args.show)


if __name__ == "__main__":
    main()
