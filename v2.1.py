# v2.1: 基于预计算 sticker 置换 + CUBE 结构的高效 DFS 求解器
# 思路:
#   1. 给 54 个 sticker 分配 id 0..53, 用旧的 3D dict 路径一次性预计算
#      每个操作 (U/U2/U'/D/.../B') 作用在 sticker id 上的置换表 (tuple)
#   2. progress 里程碑判定用 fc_up/fc_left/.../fc_down 直接读 cube 面
#      没有 dict+str, 读起来和 v2 的 face_left(i,j) 完全一致
#   3. DFS 全程用 CUBE (list[list[list[int]]]) 而不是 CUBE3D dict,
#      旋转变成 54 次 list 下标访问, 省掉了 numpy matmul 和深层 dict 查找
#   4. 输出路径保持 cube_v2.json / cube_v2.webp 不变, 与 v2 兼容
#
# 运行:
#   uv run v2.1.py                 # 默认 stop=8
#   uv run v2.1.py --stop 4        # 快速验证
#   uv run v2.1.py --show          # GUI 弹窗
import argparse
import json
import time

import matplotlib

from config import (
    CUBE,
    DEMO_CUBE,
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from utils import (
    OPS,
    arr_to_3d,
    cube3d_to_arr,
    show_3ds,
    show_arr,
    valid,
)

# 里程碑中文描述 (与 v2 完全一致)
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

OUT_FILE = "cube_v2.webp"
OUT_JSON = "cube_v2.json"


def _progress_desc(p: int) -> str:
    return PROGRESS_NAME.get(p, f"progress={p}")


# ===========================================================================
# CUBE 面访问函数 (替代 v2 里的 face_up/face_left 等 3D 坐标函数)
# 签名: f(cube, i, j) -> 该面 (i,j) 位置的颜色 int
# 面顺序 [U, L, F, R, B, D] 与 config.py 中一致
# ===========================================================================

def fc_up(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_UP][i][j]

def fc_left(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_LEFT][i][j]

def fc_front(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_FRONT][i][j]

def fc_right(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_RIGHT][i][j]

def fc_back(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_BACK][i][j]

def fc_down(cube: CUBE, i: int, j: int) -> int:
    return cube[FACE_DOWN][i][j]


# ===========================================================================
# 预处理: 旧 3D dict → sticker 置换表
# ===========================================================================

def _build_id_cube(n: int = 3) -> CUBE:
    """构造每个位置存 sticker id (0..6*n*n-1) 的 cube"""
    cube = []
    sid = 0
    for _ in range(6):
        face = []
        for _ in range(n):
            row = []
            for _ in range(n):
                row.append(sid)
                sid += 1
            face.append(row)
        cube.append(face)
    return cube


def _flatten(cube: CUBE) -> list[int]:
    return [v for face in cube for row in face for v in row]


def _unflatten(flat: list[int], n: int = 3) -> CUBE:
    cube = []
    idx = 0
    for _ in range(6):
        face = []
        for _ in range(n):
            row = flat[idx : idx + n]
            face.append(row)
            idx += n
        cube.append(face)
    return cube


def precompute_ops(n: int = 3) -> dict[str, tuple[int, ...]]:
    """
    对 OPS 中每个操作, 预计算 sticker 置换表.
    返回 dict: op_name -> perm_tuple, 其中 perm[new_sid] = old_sid
    (新位置放旧位置的值, 即 flat_new[i] = flat_old[perm[i]])
    """
    id_cube3d = arr_to_3d(_build_id_cube(n))
    perms: dict[str, tuple[int, ...]] = {}
    for name, op in OPS:
        new_cube = cube3d_to_arr(op(id_cube3d), n=n)
        perms[name] = tuple(_flatten(new_cube))
    return perms


# ===========================================================================
# CUBE 级旋转 (用预计算置换)
# ===========================================================================

def apply_perm(cube: CUBE, perm: tuple[int, ...], n: int = 3) -> CUBE:
    """
    把一个置换表应用到 cube 上, 返回新的 cube.
    perm[new_sid] = old_sid → flat_new[i] = flat_old[perm[i]]
    """
    flat_old = _flatten(cube)
    flat_new = [flat_old[perm[i]] for i in range(6 * n * n)]
    return _unflatten(flat_new, n)


# ===========================================================================
# 里程碑进度 (CUBE 版本)
# 与 v2 的 progress() 结构完全对应, 只是 c(xyz)->int 换成
# c(face_fn, i, j)->int, 由 fc_up/fc_left 等函数直接读 cube
# ===========================================================================

def progress(cube: CUBE) -> int:
    """只针对 3 阶魔方; 返回已完成的里程碑计数"""
    p = 0

    def c(face_fn, i: int, j: int) -> int:
        return face_fn(cube, i, j)

    # 底面十字
    if c(fc_left, 2, 1) == c(fc_left, 1, 1) and c(fc_down, 1, 0) == c(fc_down, 1, 1):
        p += 1
    if c(fc_front, 2, 1) == c(fc_front, 1, 1) and c(fc_down, 0, 1) == c(fc_down, 1, 1):
        p += 1
    if c(fc_right, 2, 1) == c(fc_right, 1, 1) and c(fc_down, 1, 2) == c(fc_down, 1, 1):
        p += 1
    if c(fc_back, 2, 1) == c(fc_back, 1, 1) and c(fc_down, 2, 1) == c(fc_down, 1, 1):
        p += 1
    if p != 4:
        return p

    # 底面四角
    if (
        c(fc_left, 2, 2) == c(fc_left, 1, 1)
        and c(fc_front, 2, 0) == c(fc_front, 1, 1)
        and c(fc_down, 0, 0) == c(fc_down, 1, 1)
    ):
        p += 1
    if (
        c(fc_front, 2, 2) == c(fc_front, 1, 1)
        and c(fc_right, 2, 0) == c(fc_right, 1, 1)
        and c(fc_down, 0, 2) == c(fc_down, 1, 1)
    ):
        p += 1
    if (
        c(fc_right, 2, 2) == c(fc_right, 1, 1)
        and c(fc_back, 2, 0) == c(fc_back, 1, 1)
        and c(fc_down, 2, 2) == c(fc_down, 1, 1)
    ):
        p += 1
    if (
        c(fc_back, 2, 2) == c(fc_back, 1, 1)
        and c(fc_left, 2, 0) == c(fc_left, 1, 1)
        and c(fc_down, 2, 0) == c(fc_down, 1, 1)
    ):
        p += 1

    return p  # 8 = 底层完成


# ===========================================================================
# DFS (CUBE 版本)
# ===========================================================================

def dfs(
    state_path: list[CUBE],
    op_path: list[str],
    remain: int,
    stop: int,
    op_perms: dict[str, tuple[int, ...]],
) -> bool:
    if progress(state_path[-1]) >= stop:
        return True
    if remain <= 0:
        return False
    for name, _ in OPS:
        new_state = apply_perm(state_path[-1], op_perms[name])
        state_path.append(new_state)
        op_path.append(name)
        if dfs(state_path, op_path, remain - 1, stop, op_perms):
            return True
        state_path.pop()
        op_path.pop()
    return False


def solve_steps(
    cube: CUBE,
    stop: int,
    op_perms: dict[str, tuple[int, ...]],
) -> tuple[list[CUBE], list[str]]:
    """返回 (states, ops)"""
    states: list[CUBE] = [cube]
    ops: list[str] = []
    dep = 1
    while not dfs(states, ops, dep, stop, op_perms):
        dep += 1
        print(f"  dep = {dep}")
    return states, ops


# ===========================================================================
# 求解主流程
# ===========================================================================

def solve(
    cube: CUBE,
    *,
    stop: int = 8,
    do_show: bool = False,
) -> None:
    valid(cube)

    if not do_show:
        matplotlib.use("Agg")

    n = len(cube[0])
    print(f"[v2.1] 预计算 sticker 置换表 (n={n}) ...", flush=True)
    t_pre0 = time.perf_counter()
    op_perms = precompute_ops(n)
    t_pre = time.perf_counter() - t_pre0
    print(f"[v2.1] 预计算完成, 耗时 {t_pre*1000:.1f} ms, 共 {len(op_perms)} 个操作", flush=True)

    snapshots: list[CUBE] = [cube]
    titles: list[str] = ["init"]

    cur = cube
    cur_progress = 0
    global_step = 0
    milestones: list[dict] = []

    print(f"[v2.1] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})")

    t_dfs_start = time.perf_counter()
    for dst_milestone in range(1, stop + 1):
        if progress(cur) >= dst_milestone:
            continue
        states, ops = solve_steps(cur, dst_milestone, op_perms)
        print(
            f"  milestone {dst_milestone} [{_progress_desc(dst_milestone)}]: "
            f"{len(ops)} 步  = {' '.join(ops)}"
        )
        milestones.append(
            {
                "milestone": dst_milestone,
                "name": _progress_desc(dst_milestone),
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

    total = global_step
    print(
        f"\n[v2.1] 完成! 共 {total} 步, 最终 progress={cur_progress} "
        f"[{_progress_desc(cur_progress)}], DFS 总耗时 {total_dfs_time:.3f}s"
    )

    # JSON 输出 (格式与 v2 完全一致)
    final_cube = snapshots[-1]
    json_path = OUT_JSON if cur_progress == 8 else f"cube_v2.{cur_progress}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v2.1] JSON 已保存到 {json_path}")

    # 终端展开
    for snap, t in zip(snapshots, titles):
        p = progress(snap)
        print(f"\n=== {t}  (progress={p} {_progress_desc(p)}) ===")
        show_arr(snap)

    # 3D 展示 (需要临时转回 cube3d)
    final_path = OUT_FILE if cur_progress == 8 else f"cube_v2.{cur_progress}.webp"
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=final_path, do_show=do_show)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube DFS solver v2.1 (CUBE 优化)")
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--stop", type=int, default=8, help="求解到第几个里程碑 (默认 8)")
    args = parser.parse_args()

    solve(
        DEMO_CUBE,
        stop=args.stop,
        do_show=args.show,
    )


if __name__ == "__main__":
    main()
