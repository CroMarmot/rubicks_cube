# v3 目标: 完整 DFS 求解 (底层 + 第二层), 带剪枝优化
# 底层同 v2, 扩展到第二层四个棱 (progress 8→28)
# dfs 里有两层剪枝: 同面跳过 + 同轴乱序跳过 (原版 v3 独有)
# 输入默认读 cube_v2.json (v2 的底层解), 也可 --input 指定
#
# uv run v3.py --stop 13              # 默认读 cube_v2.json, 解第一个第二层棱
# uv run v3.py --input cube_v2.4.json # 读 v2 中间态, 继续推进
# uv run v3.py --stop 8               # 只到底层完成 (cube_v2.json 已是 0 步)
# uv run v3.py --stop 28              # 完整到底层 + 第二层 (很久)
# uv run v3.py --cli --stop 13        # 命令行展开图
import argparse
import json
import time
from pathlib import Path

import matplotlib

from config import (
    CUBE,
    CUBE3D,
    face_back,
    face_down,
    face_front,
    face_left,
    face_right,
    face_up,
)
from utils import (
    OPS,
    arr_to_3d,
    cube3d_to_arr,
    ops_axis,
    show_3ds,
    show_arr,
    valid,
)

# 默认输入文件 (v2 底层解, progress=8)
DEFAULT_INPUT = "cube_v2.json"

# 里程碑描述 (v3 独有, 第二层 9-28 数字过密, 只列关键节点)
_PROGRESS_NAME: dict[int, str] = {
    0: "初始状态",
    1: "底面十字-前边",
    2: "底面十字-前后",
    3: "底面十字-前左后",
    4: "底面十字 (四边齐)",
    5: "底面四角-前左",
    6: "底面四角-前左前右",
    7: "底面四角-前三",
    8: "底层完成",
    13: "第二层 1/4",
    18: "第二层 2/4",
    23: "第二层 3/4",
    28: "底层 + 第二层全完成",
}


def _progress_desc(p: int) -> str:
    return _PROGRESS_NAME.get(p, f"progress={p}")


# 写死的输出文件
OUT_FILE = "cube_v3.webp"
OUT_JSON = "cube_v3.json"


# ---------- progress (扩展到底层 + 第二层, 0-28) ----------
def progress(cube3d: CUBE3D) -> int:
    """只针对 3 阶魔方"""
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
    if p != 8:
        return p

    # 第二层 4 个棱 (每个归位 +5 分, 5 > 4 保证"归位棱数 > 半步状态数")
    if c(face_left(1, 2)) == c(face_left(1, 1)) and c(face_front(1, 0)) == c(face_front(1, 1)):
        p += 5
    if c(face_front(1, 2)) == c(face_front(1, 1)) and c(face_right(1, 0)) == c(face_right(1, 1)):
        p += 5
    if c(face_right(1, 2)) == c(face_right(1, 1)) and c(face_back(1, 0)) == c(face_back(1, 1)):
        p += 5
    if c(face_back(1, 2)) == c(face_back(1, 1)) and c(face_left(1, 0)) == c(face_left(1, 1)):
        p += 5

    # 第二层中间半步状态 (每个 +1 分)
    if c(face_left(0, 1)) == c(face_left(1, 1)) and c(face_up(1, 0)) == c(face_front(1, 1)):
        p += 1
    if c(face_front(0, 1)) == c(face_front(1, 1)) and c(face_up(2, 1)) == c(face_right(1, 1)):
        p += 1
    if c(face_right(0, 1)) == c(face_right(1, 1)) and c(face_up(1, 2)) == c(face_back(1, 1)):
        p += 1
    if c(face_back(0, 1)) == c(face_back(1, 1)) and c(face_up(0, 1)) == c(face_left(1, 1)):
        p += 1

    return p  # 28 = 底层 + 第二层全完成


# ---------- DFS (v3 独有剪枝) ----------
# utils.OPS 共用; ops_axis 从 utils 来, 不需要本地 _axis 函数


def dfs(state_path: list[CUBE3D], op_path: list[int], remain: int, stop: int) -> bool:
    if progress(state_path[-1]) >= stop:
        return True
    if remain <= 0:
        return False

    last_idx = op_path[-1]
    last_face = last_idx // 3
    last_axis = ops_axis(last_idx)

    for idx in range(len(OPS)):
        cur_face = idx // 3
        # 剪枝 1: 不要连续旋转同一个面
        if cur_face == last_face:
            continue
        cur_axis = ops_axis(idx)
        # 剪枝 2: 同轴连续时, 操作序号必须递减, 避免对称路径重复搜索
        if cur_axis == last_axis and idx > last_idx:
            continue

        _, op = OPS[idx]
        state_path.append(op(state_path[-1]))
        op_path.append(idx)
        if dfs(state_path, op_path, remain - 1, stop):
            return True
        state_path.pop()
        op_path.pop()
    return False


def solve_steps(cube3d: CUBE3D, stop: int) -> tuple[list[CUBE3D], list[str], float]:
    """返回 (states, ops, elapsed_seconds_for_this_milestone)"""
    states: list[CUBE3D] = [cube3d]
    opidxs: list[int] = [-1]  # 哨兵, 让剪枝在 depth=0 不触发
    dep = 1
    t0 = time.perf_counter()
    while not dfs(states, opidxs, dep, stop):
        dep += 1
        print(f"  dep = {dep}")
    elapsed = time.perf_counter() - t0
    ops = [OPS[i][0] for i in opidxs[1:]]
    states = states[:1] + states[1:]  # 保持 states[0] = 输入
    return states, ops, elapsed


# ---------- 求解主流程 ----------
def solve(
    cube: CUBE,
    *,
    stop: int = 28,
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
    cur_progress = progress(cur)
    global_step = 0
    milestones: list[dict] = []
    total_dfs_time = 0.0

    print(f"[v3] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})")

    for dst_step in range(1, stop + 1):
        if progress(cur) >= dst_step:
            continue
        states, ops, m_elapsed = solve_steps(cur, dst_step)
        total_dfs_time += m_elapsed
        print(
            f"  progress → {dst_step} [{_progress_desc(dst_step)}]: "
            f"{len(ops)} 步  = {' '.join(ops)}  ({m_elapsed:.3f}s)"
        )
        milestones.append(
            {
                "progress": dst_step,
                "name": _progress_desc(dst_step),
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

    print(
        f"\n[v3] 完成! 共 {global_step} 步, 最终 progress={cur_progress} "
        f"[{_progress_desc(cur_progress)}], DFS 总耗时 {total_dfs_time:.3f}s"
    )

    # 每次都写 JSON (v3 下游也可接着用)
    final_cube = cube3d_to_arr(snapshots[-1])
    json_path = OUT_JSON if cur_progress == 28 else f"cube_v3.{cur_progress}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v3] JSON 已保存到 {json_path}")

    if as_json:
        return

    if cli_only:
        for snap, t in zip(snapshots, titles):
            p = progress(snap)
            print(f"\n=== {t}  (progress={p} {_progress_desc(p)}) ===")
            show_arr(cube3d_to_arr(snap))
        return

    # 完成 (cur_progress==28) 才叫 cube_v3.webp, 否则带进度号
    final_path = OUT_FILE if cur_progress == 28 else f"cube_v3.{cur_progress}.webp"
    show_3ds(snapshots, titles=titles, save_path=final_path, do_show=do_show)


def load_cube(path: str) -> CUBE:
    """从 JSON 文件加载魔方; 不存在则报错"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在. 先跑 v2.py 生成 cube_v2.json")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube DFS solver (底层 + 第二层, 带剪枝)")
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument("--cli", action="store_true", help="命令行彩色展开图")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--json", action="store_true", help="只输出 JSON 不存 WebP")
    parser.add_argument("--stop", type=int, default=28, help="求解到第几个 progress 节点 (max 28)")
    args = parser.parse_args()

    cube = load_cube(args.input)
    print(f"[v3] 输入 {args.input} (当前 progress={progress(arr_to_3d(cube))})")

    solve(
        cube,
        stop=args.stop,
        do_show=args.show,
        cli_only=args.cli,
        as_json=args.json,
    )


if __name__ == "__main__":
    main()
