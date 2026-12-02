# v2 目标: 迭代加深 DFS 求解底层 (底面十字 → 底面四角 → 底层完成)
# 每解完一个里程碑就记录快照, 最终输出所有步骤的正方形网格 WebP
#
# uv run v2.py                 # 默认 stop=8, 存 cube_v2.webp (lossless)
# uv run v2.py --stop 4        # 快速验证前 4 里程碑
# uv run v2.py --stop 4 --cli
# uv run v2.py --json          # 输出 JSON 而非 WebP (便于程序化解析)
# uv run v2.py --show          # GUI 弹窗
import argparse
import json
import time

import matplotlib

from config import (
    CUBE,
    CUBE3D,
    DEMO_CUBE,
    face_back,
    face_down,
    face_front,
    face_left,
    face_right,
)
from utils import (
    OPS,
    arr_to_3d,
    cube3d_to_arr,
    show_3ds,
    show_arr,
    valid,
)

# 里程碑中文描述 (仅 v2 用)
PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面十字-前边",
    2: "底面十字-前后",
    3: "底面十字-前左后",
    4: "底面十字 (四边齐)",
    5: "底面四角-前左",
    6: "底面四角-前左前右",
    7: "底面四角-前三",
    8: "底层完成",
}

# 写死的 demo 输出文件
OUT_FILE = "cube_v2.webp"
# 写死的 JSON 输出 (最终 CUBE 数组, 未来 v3 可用作输入)
OUT_JSON = "cube_v2.json"


def _progress_desc(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


# ---------- 里程碑进度 (v2 独有) ----------
def progress(cube3d: CUBE3D) -> int:
    """只针对 3 阶魔方; 返回已完成的里程碑计数"""
    p = 0

    def c(xyz: list[int]) -> int:
        x, y, z = xyz
        return cube3d[x][y][z][0]

    # 底面十字
    if c(face_left(2, 1)) == c(face_left(1, 1)) and c(face_down(1, 0)) == c(face_down(1, 1)):
        p += 1
    if c(face_front(2, 1)) == c(face_front(1, 1)) and c(face_down(0, 1)) == c(face_down(1, 1)):
        p += 1
    if c(face_right(2, 1)) == c(face_right(1, 1)) and c(face_down(1, 2)) == c(face_down(1, 1)):
        p += 1
    if c(face_back(2, 1)) == c(face_back(1, 1)) and c(face_down(2, 1)) == c(face_down(1, 1)):
        p += 1
    if p != 4:
        return p

    # 底面四角
    if (
        c(face_left(2, 2)) == c(face_left(1, 1))
        and c(face_front(2, 0)) == c(face_front(1, 1))
        and c(face_down(0, 0)) == c(face_down(1, 1))
    ):
        p += 1
    if (
        c(face_front(2, 2)) == c(face_front(1, 1))
        and c(face_right(2, 0)) == c(face_right(1, 1))
        and c(face_down(0, 2)) == c(face_down(1, 1))
    ):
        p += 1
    if (
        c(face_right(2, 2)) == c(face_right(1, 1))
        and c(face_back(2, 0)) == c(face_back(1, 1))
        and c(face_down(2, 2)) == c(face_down(1, 1))
    ):
        p += 1
    if (
        c(face_back(2, 2)) == c(face_back(1, 1))
        and c(face_left(2, 0)) == c(face_left(1, 1))
        and c(face_down(2, 0)) == c(face_down(1, 1))
    ):
        p += 1

    return p  # 8 = 底层完成


# ---------- DFS (v2 独有) ----------
def dfs(state_path: list[CUBE3D], op_path: list[str], remain: int, stop: int) -> bool:
    if progress(state_path[-1]) >= stop:
        return True
    if remain <= 0:
        return False
    for name, op in OPS:
        new_state = op(state_path[-1])
        state_path.append(new_state)
        op_path.append(name)
        if dfs(state_path, op_path, remain - 1, stop):
            return True
        state_path.pop()
        op_path.pop()
    return False


def solve_steps(cube3d: CUBE3D, stop: int) -> tuple[list[CUBE3D], list[str], float]:
    """返回 (states, ops, elapsed_seconds_for_this_milestone)"""
    states: list[CUBE3D] = [cube3d]
    ops: list[str] = []
    dep = 1
    t0 = time.perf_counter()
    while not dfs(states, ops, dep, stop):
        dep += 1
        print(f"  dep = {dep}")
    elapsed = time.perf_counter() - t0
    return states, ops, elapsed


# ---------- 求解主流程 ----------
def solve(
    cube: CUBE,
    *,
    stop: int = 8,
    do_show: bool = False,
    cli_only: bool = False,
    as_json: bool = False,
) -> None:
    valid(cube)

    if not do_show and not cli_only and not as_json:
        matplotlib.use("Agg")

    cube3d = arr_to_3d(cube)

    snapshots: list[CUBE3D] = [cube3d]
    titles: list[str] = ["init"]

    cur = cube3d
    cur_progress = 0
    global_step = 0
    milestones: list[dict] = []  # 给 --json 用
    total_dfs_time = 0.0

    print(f"[v2] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})")

    for dst_milestone in range(1, stop + 1):
        if progress(cur) >= dst_milestone:
            continue
        states, ops, m_elapsed = solve_steps(cur, dst_milestone)
        total_dfs_time += m_elapsed
        print(
            f"  milestone {dst_milestone} [{_progress_desc(dst_milestone)}]: "
            f"{len(ops)} 步  = {' '.join(ops)}  ({m_elapsed:.3f}s)"
        )
        milestones.append(
            {
                "milestone": dst_milestone,
                "name": _progress_desc(dst_milestone),
                "steps": len(ops),
                "ops": ops,
                "dfs_seconds": round(m_elapsed, 4),
            }
        )
        for s, name in zip(states[1:], ops):
            global_step += 1
            snapshots.append(s)
            titles.append(f"#{global_step}  {name}")
        cur = states[-1]
        cur_progress = progress(cur)

    total = global_step
    print(
        f"\n[v2] 完成! 共 {total} 步, 最终 progress={cur_progress} "
        f"[{_progress_desc(cur_progress)}], DFS 总耗时 {total_dfs_time:.3f}s"
    )

    # 每次都写 JSON (v3 可直接作为输入)
    final_cube = cube3d_to_arr(snapshots[-1])
    json_path = OUT_JSON if cur_progress == 8 else f"cube_v2.{cur_progress}.json"
    # 自定义 JSON 格式: 外层 6 个面各占一行, 面内紧凑
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v2] JSON 已保存到 {json_path}")

    if as_json:
        return

    if cli_only:
        for snap, t in zip(snapshots, titles):
            p = progress(snap)
            print(f"\n=== {t}  (progress={p} {_progress_desc(p)}) ===")
            show_arr(cube3d_to_arr(snap))
        return

    # 完成 (cur_progress==8) 才叫 cube_v2.webp, 否则带进度号
    final_path = OUT_FILE if cur_progress == 8 else f"cube_v2.{cur_progress}.webp"
    show_3ds(snapshots, titles=titles, save_path=final_path, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube DFS solver (底层求解)")
    parser.add_argument("--cli", action="store_true", help="命令行彩色展开图")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--json", action="store_true", help="输出 JSON (便于程序化解析)")
    parser.add_argument("--stop", type=int, default=8, help="求解到第几个里程碑 (默认 8)")
    args = parser.parse_args()

    solve(
        DEMO_CUBE,
        stop=args.stop,
        do_show=args.show,
        cli_only=args.cli,
        as_json=args.json,
    )


if __name__ == "__main__":
    main()
