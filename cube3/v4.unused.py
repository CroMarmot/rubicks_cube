# v4: 顶层求解 (顶十字 + 顶面), 基于 CUBE + 置换表
# progress 0-36 (底层 + 第二层 + 顶层), 同 v3 剪枝优化 (同面跳过 + 同轴乱序跳过)
#
# 运行:
#   uv run v4.py --stop 32              # 顶十字
#   uv run v4.py --input cube_v3.json   # 读 v3 完整解继续推进
#   uv run v4.py --stop 28              # 只到底层 + 第二层 (cube_v3.json 已是 0 步)
#   uv run v4.py --stop 36              # 顶面 (可能很慢)
import argparse
import json
import time
from pathlib import Path

import matplotlib

from config import (
    CUBE,
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from utils import (
    OPS,
    OPS_FACE,
    apply_perm,
    arr_to_3d,
    ops_axis,
    precompute_ops,
    show_3ds,
    show_arr,
    valid,
)

# 默认输入文件 (v3 完整解, progress=28, 底层 + 第二层已完成)
DEFAULT_INPUT = str(Path(__file__).resolve().parent / "cube_v3.json")

# 里程碑描述 (只列关键点, 中间态不用名字)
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
    28: "底层 + 第二层全完成",
    32: "顶十字",
    36: "顶面",
}


def _progress_desc(p: int) -> str:
    return _PROGRESS_NAME.get(p, f"progress={p}")


# 写死的输出文件
OUT_FILE = str(Path(__file__).resolve().parent / "cube_v4.webp")
OUT_JSON = str(Path(__file__).resolve().parent / "cube_v4.json")


# ---------- progress (完整 0-36, CUBE 版) ----------
def progress(cube: CUBE) -> int:
    """只针对 3 阶魔方; 返回已完成的里程碑计数, 范围 0-36"""
    p = 0

    def c(face: int, i: int, j: int) -> int:
        return cube[face][i][j]

    # ========== 底面十字 (0-4) ==========
    if c(FACE_LEFT, 2, 1) == c(FACE_LEFT, 1, 1) and c(FACE_DOWN, 1, 0) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_FRONT, 2, 1) == c(FACE_FRONT, 1, 1) and c(FACE_DOWN, 0, 1) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_RIGHT, 2, 1) == c(FACE_RIGHT, 1, 1) and c(FACE_DOWN, 1, 2) == c(FACE_DOWN, 1, 1):
        p += 1
    if c(FACE_BACK, 2, 1) == c(FACE_BACK, 1, 1) and c(FACE_DOWN, 2, 1) == c(FACE_DOWN, 1, 1):
        p += 1
    if p != 4:
        return p

    # ========== 底面四角 (5-8) ==========
    if (
        c(FACE_LEFT, 2, 2) == c(FACE_LEFT, 1, 1)
        and c(FACE_FRONT, 2, 0) == c(FACE_FRONT, 1, 1)
        and c(FACE_DOWN, 0, 0) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_FRONT, 2, 2) == c(FACE_FRONT, 1, 1)
        and c(FACE_RIGHT, 2, 0) == c(FACE_RIGHT, 1, 1)
        and c(FACE_DOWN, 0, 2) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_RIGHT, 2, 2) == c(FACE_RIGHT, 1, 1)
        and c(FACE_BACK, 2, 0) == c(FACE_BACK, 1, 1)
        and c(FACE_DOWN, 2, 2) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if (
        c(FACE_BACK, 2, 2) == c(FACE_BACK, 1, 1)
        and c(FACE_LEFT, 2, 0) == c(FACE_LEFT, 1, 1)
        and c(FACE_DOWN, 2, 0) == c(FACE_DOWN, 1, 1)
    ):
        p += 1
    if p != 8:
        return p

    # ========== 第二层 (9-28) ==========
    # 第二层 4 个棱 (每个归位 +5 分, 5 > 4 保证"归位棱数 > 半步状态数")
    if c(FACE_LEFT, 1, 2) == c(FACE_LEFT, 1, 1) and c(FACE_FRONT, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 5
    if c(FACE_FRONT, 1, 2) == c(FACE_FRONT, 1, 1) and c(FACE_RIGHT, 1, 0) == c(FACE_RIGHT, 1, 1):
        p += 5
    if c(FACE_RIGHT, 1, 2) == c(FACE_RIGHT, 1, 1) and c(FACE_BACK, 1, 0) == c(FACE_BACK, 1, 1):
        p += 5
    if c(FACE_BACK, 1, 2) == c(FACE_BACK, 1, 1) and c(FACE_LEFT, 1, 0) == c(FACE_LEFT, 1, 1):
        p += 5

    # 第二层中间半步状态 (每个 +1 分)
    if c(FACE_LEFT, 0, 1) == c(FACE_LEFT, 1, 1) and c(FACE_UP, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 1) == c(FACE_FRONT, 1, 1) and c(FACE_UP, 2, 1) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 1) == c(FACE_RIGHT, 1, 1) and c(FACE_UP, 1, 2) == c(FACE_BACK, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 1) == c(FACE_BACK, 1, 1) and c(FACE_UP, 0, 1) == c(FACE_LEFT, 1, 1):
        p += 1
    if p != 28:
        return p

    # ========== 顶十字 (29-32) ==========
    if c(FACE_UP, 0, 1) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 1, 0) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 1, 2) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 2, 1) == c(FACE_UP, 1, 1):
        p += 1
    if p != 32:
        return p

    # ========== 顶面 (33-36) ==========
    if c(FACE_UP, 0, 0) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 0, 2) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 2, 0) == c(FACE_UP, 1, 1):
        p += 1
    if c(FACE_UP, 2, 2) == c(FACE_UP, 1, 1):
        p += 1

    return p  # 36 = 顶面


# ---------- DFS (同 v3 剪枝: 同面跳过 + 同轴乱序跳过, 逻辑不变, CUBE 版) ----------


def dfs(
    state_path: list[CUBE],
    op_path: list[int],
    remain: int,
    stop: int,
    op_perms: list[tuple[str, tuple[int, ...]]],
) -> bool:
    if progress(state_path[-1]) >= stop:
        return True
    if remain <= 0:
        return False

    last_idx = op_path[-1]
    last_face = OPS_FACE[last_idx]
    last_axis = ops_axis(last_idx)

    for idx in range(len(OPS)):
        cur_face = OPS_FACE[idx]
        # 剪枝 1: 不要连续旋转同一个面
        if cur_face == last_face:
            continue
        cur_axis = ops_axis(idx)
        # 剪枝 2: 同轴连续时, 操作序号必须递减, 避免对称路径重复搜索
        if cur_axis == last_axis and idx > last_idx:
            continue

        _, perm = op_perms[idx]
        state_path.append(apply_perm(state_path[-1], perm, 3))
        op_path.append(idx)
        if dfs(state_path, op_path, remain - 1, stop, op_perms):
            return True
        state_path.pop()
        op_path.pop()
    return False


def solve_steps(
    cube: CUBE,
    stop: int,
    op_perms: list[tuple[str, tuple[int, ...]]],
) -> tuple[list[CUBE], list[str]]:
    """返回 (states, ops)"""
    states: list[CUBE] = [cube]
    opidxs: list[int] = [-1]  # 哨兵, 让剪枝在 depth=0 不触发
    dep = 1
    while not dfs(states, opidxs, dep, stop, op_perms):
        dep += 1
        print(f"  dep = {dep}")
    ops = [OPS[i][0] for i in opidxs[1:]]
    states = states[:1] + states[1:]  # 保持 states[0] = 输入
    return states, ops


# ---------- 求解主流程 ----------
def solve(
    cube: CUBE,
    *,
    stop: int = 36,
    do_show: bool = False,
) -> None:
    valid(cube)

    if not do_show:
        matplotlib.use("Agg")

    n = len(cube[0])
    print(f"[v4] 预计算 sticker 置换表 (n={n}) ...", flush=True)
    t_pre0 = time.perf_counter()
    op_perms = precompute_ops(n, OPS)
    t_pre = time.perf_counter() - t_pre0
    print(f"[v4] 预计算完成, 耗时 {t_pre * 1000:.1f} ms, 共 {len(op_perms)} 个操作", flush=True)

    snapshots: list[CUBE] = [cube]
    titles: list[str] = ["init"]

    cur = cube
    cur_progress = progress(cur)
    global_step = 0
    milestones: list[dict] = []

    print(f"[v4] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})")

    t_dfs_start = time.perf_counter()
    for dst_step in range(1, stop + 1):
        if progress(cur) >= dst_step:
            continue
        states, ops = solve_steps(cur, dst_step, op_perms)
        print(
            f"  progress → {dst_step} [{_progress_desc(dst_step)}]: "
            f"{len(ops)} 步  = {' '.join(ops)}"
        )
        milestones.append(
            {
                "progress": dst_step,
                "name": _progress_desc(dst_step),
                "steps": len(ops),
                "ops": ops,
            }
        )
        for s, name in zip(states[1:], ops):
            global_step += 1
            snapshots.append(s)
            titles.append(f"#{global_step}  {name}")
        cur = states[-1]
        cur_progress = progress(cur)

    total_dfs_time = time.perf_counter() - t_dfs_start
    print(
        f"\n[v4] 完成! 共 {global_step} 步, 最终 progress={cur_progress} "
        f"[{_progress_desc(cur_progress)}], DFS 总耗时 {total_dfs_time:.3f}s"
    )

    # 每次都写 JSON (供下游继续使用)
    final_cube = snapshots[-1]
    json_path = OUT_JSON if cur_progress == 36 else f"cube_v4.{cur_progress}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v4] JSON 已保存到 {json_path}")

    # 终端展开输出 (color_print 彩色)
    for snap, t in zip(snapshots, titles):
        p = progress(snap)
        print(f"\n=== {t}  (progress={p} {_progress_desc(p)}) ===")
        show_arr(snap)

    # 完成 (cur_progress==36) 才叫 cube_v4.webp, 否则带进度号
    final_path = OUT_FILE if cur_progress == 36 else f"cube_v4.{cur_progress}.webp"
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=final_path, do_show=do_show)


def load_cube(path: str) -> CUBE:
    """从 JSON 文件加载魔方; 不存在则报错"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在. 先跑 v3.py 生成 cube_v3.json")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rubik cube DFS solver v4 (CUBE 优化 + 完整求解 0-36)"
    )
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--stop", type=int, default=36, help="求解到第几个 progress 节点 (max 36)")
    args = parser.parse_args()

    cube = load_cube(args.input)
    print(f"[v4] 输入 {args.input} (当前 progress={progress(cube)})")

    solve(
        cube,
        stop=args.stop,
        do_show=args.show,
    )


if __name__ == "__main__":
    main()
