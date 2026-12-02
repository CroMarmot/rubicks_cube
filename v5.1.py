# v5.1: 顶层完整求解 (progress 0-44), 基于 CUBE + 置换表 + meet-in-the-middle
#
# 相对 v4.py: 增加 顶十字棱 / 顶角位置 / 终止状态 (32→44),
# 用 MITM 解 32→44 阶段 (单次迭代加深太深, 双向 BFS 在深度 4 相遇)
#
# 运行:
#   uv run v5.1.py --stop 32
#   uv run v5.1.py --stop 44              # 完整 (需要 cube_v4.json 或手动 MITM)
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

# 颜色常量
BLACK = 6  # MITM 状态压缩时用, 表示"忽略"的 sticker

# 默认输入文件 (v3 底层+第二层完成, progress=28)
DEFAULT_INPUT = "cube_v3.json"

# 里程碑描述 (只列关键点)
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
    36: "顶棱对齐",
    40: "顶角归位",
    44: "完成",
}


def _progress_desc(p: int) -> str:
    return _PROGRESS_NAME.get(p, f"progress={p}")


# 写死的输出文件
OUT_FILE = "cube_v5.webp"
OUT_JSON = "cube_v5.json"


# ---------- progress (完整 0-44, CUBE 版) ----------
def progress(cube: CUBE) -> int:
    """只针对 3 阶魔方; 返回已完成的里程碑计数, 范围 0-44"""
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
    # 4 棱归位 (+5)
    if c(FACE_LEFT, 1, 2) == c(FACE_LEFT, 1, 1) and c(FACE_FRONT, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 5
    if c(FACE_FRONT, 1, 2) == c(FACE_FRONT, 1, 1) and c(FACE_RIGHT, 1, 0) == c(FACE_RIGHT, 1, 1):
        p += 5
    if c(FACE_RIGHT, 1, 2) == c(FACE_RIGHT, 1, 1) and c(FACE_BACK, 1, 0) == c(FACE_BACK, 1, 1):
        p += 5
    if c(FACE_BACK, 1, 2) == c(FACE_BACK, 1, 1) and c(FACE_LEFT, 1, 0) == c(FACE_LEFT, 1, 1):
        p += 5
    # 4 半步 (+1)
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

    # ========== 顶十字的棱 (33-36) ==========
    if c(FACE_LEFT, 0, 1) == c(FACE_LEFT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 1) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 1) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 1) == c(FACE_BACK, 1, 1):
        p += 1
    if p != 36:
        return p

    # ========== 顶四角在对应位置 (37-40) ==========
    if sorted([c(FACE_UP, 2, 0), c(FACE_LEFT, 0, 2), c(FACE_FRONT, 0, 0)]) == sorted(
        [c(FACE_UP, 1, 1), c(FACE_LEFT, 1, 1), c(FACE_FRONT, 1, 1)]
    ):
        p += 1
    if sorted([c(FACE_UP, 2, 2), c(FACE_FRONT, 0, 2), c(FACE_RIGHT, 0, 0)]) == sorted(
        [c(FACE_UP, 1, 1), c(FACE_FRONT, 1, 1), c(FACE_RIGHT, 1, 1)]
    ):
        p += 1
    if sorted([c(FACE_UP, 0, 2), c(FACE_RIGHT, 0, 2), c(FACE_BACK, 0, 0)]) == sorted(
        [c(FACE_UP, 1, 1), c(FACE_RIGHT, 1, 1), c(FACE_BACK, 1, 1)]
    ):
        p += 1
    if sorted([c(FACE_UP, 0, 0), c(FACE_BACK, 0, 2), c(FACE_LEFT, 0, 0)]) == sorted(
        [c(FACE_UP, 1, 1), c(FACE_BACK, 1, 1), c(FACE_LEFT, 1, 1)]
    ):
        p += 1
    if p != 40:
        return p

    # ========== 终止状态 (41-44) ==========
    if c(FACE_LEFT, 0, 0) == c(FACE_LEFT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 0) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 0) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 0) == c(FACE_BACK, 1, 1):
        p += 1

    return p  # 44 = 完成


# ---------- DFS (同 v3/v4 剪枝) ----------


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
        # 剪枝 2: 同轴连续时, 操作序号必须递减
        if cur_axis == last_axis and idx > last_idx:
            continue

        _, perm = op_perms[idx]
        state_path.append(apply_perm(state_path[-1], perm))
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
    opidxs: list[int] = [-1]
    dep = 1
    while not dfs(states, opidxs, dep, stop, op_perms):
        dep += 1
        print(f"  dep = {dep}")
    ops = [OPS[i][0] for i in opidxs[1:]]
    states = states[:1] + states[1:]
    return states, ops


# ---------- Meet-in-the-Middle (解 32→44) ----------


def _blacken(cube: CUBE) -> CUBE:
    """做状态压缩: 底层 + 第二层 + U 中心 保留原色, 其它全部涂黑"""
    import copy

    res = copy.deepcopy(cube)
    # 保留各面中心 (i=1,j=1) 和底层(2行)、第二层中间行(第0行除了U面)
    # 涂黑 U 面 4 角 (顶角)
    res[FACE_UP][0][0] = BLACK
    res[FACE_UP][0][2] = BLACK
    res[FACE_UP][2][0] = BLACK
    res[FACE_UP][2][2] = BLACK
    # 涂黑 4 个侧面的顶角 (左/前/右/背 面的 (0,0),(0,2))
    res[FACE_LEFT][0][0] = BLACK
    res[FACE_LEFT][0][2] = BLACK
    res[FACE_FRONT][0][0] = BLACK
    res[FACE_FRONT][0][2] = BLACK
    res[FACE_RIGHT][0][0] = BLACK
    res[FACE_RIGHT][0][2] = BLACK
    res[FACE_BACK][0][0] = BLACK
    res[FACE_BACK][0][2] = BLACK
    return res


def _make_black_dst(cube: CUBE) -> CUBE:
    """black 版本的目标态: blacken 后再把 顶十字 + 4 个顶棱侧面 涂上目标颜色"""
    res = _blacken(cube)
    # U 面 4 棱涂成 U 中心色 (顶十字)
    up_center = cube[FACE_UP][1][1]
    res[FACE_UP][0][1] = up_center
    res[FACE_UP][1][0] = up_center
    res[FACE_UP][1][2] = up_center
    res[FACE_UP][2][1] = up_center
    # 4 个侧面的顶棱 (i=0,j=1) 涂成各侧中心色 (顶棱对齐)
    res[FACE_LEFT][0][1] = cube[FACE_LEFT][1][1]
    res[FACE_FRONT][0][1] = cube[FACE_FRONT][1][1]
    res[FACE_RIGHT][0][1] = cube[FACE_RIGHT][1][1]
    res[FACE_BACK][0][1] = cube[FACE_BACK][1][1]
    return res


def _flat(cube: CUBE) -> tuple[int, ...]:
    """把 CUBE 展平成 tuple, 作为 MITM 状态 hash"""
    tup = []
    for face in cube:
        for row in face:
            tup.extend(row)
    return tuple(tup)


def _rev(opidxs: list[int]) -> list[int]:
    """把操作序列反转成逆序列"""
    ret = []
    for v in opidxs[::-1]:
        if v == -1:
            continue
        ret.append((v // 3) * 3 + (2 - v % 3))
    return ret


def mitm_solve(
    cube: CUBE,
    op_perms: list[tuple[str, tuple[int, ...]]],
    depth: int = 4,
) -> list[int]:
    """Meet-in-the-Middle 解 32→44 阶段. 返回操作 idx 序列 (不带 -1 哨兵)"""
    assert progress(cube) >= 32

    state_map: dict[tuple[int, ...], list[int]] = {}

    def apply(state: CUBE, idx: int) -> CUBE:
        _, perm = op_perms[idx]
        return apply_perm(state, perm)

    # 正向 build: black_start + 旋转 U 4 次, 各 build depth 4
    up_op = 0  # U 顺时针 90°
    st = _blacken(cube)
    st = apply(st, up_op * 0)  # 不转
    # 其实 blacken 后的起始态就是: U 中心 + 底层 + 第二层, 其余涂黑
    # 旋转 U 4 次各做一次 build (因为顶层可以旋转对齐)

    import copy

    # 对 U 的 4 种方向分别 build
    for rot in range(4):
        cur = copy.deepcopy(cube)
        for _ in range(rot):
            cur = apply(cur, up_op)
        st = _blacken(cur)
        opidxs_start = [-1] + [up_op] * rot

        # 正向 DFS build
        def build(s: CUBE, ops: list[int], rem: int) -> None:
            key = _flat(s)
            if key in state_map and len(state_map[key]) <= len(ops):
                return
            state_map[key] = ops
            if rem == 0:
                return
            for idx in range(len(OPS)):
                build(apply(s, idx), ops + [idx], rem - 1)

        build(st, opidxs_start, depth)
    print(f"  [MITM] 正向 build 完成, 共 {len(state_map)} 个状态", flush=True)

    # 逆向 query: black_dst, 旋转 U 4 次各 query depth 4
    for rot in range(4):
        dst_cube = copy.deepcopy(cube)
        for _ in range(rot):
            dst_cube = apply(dst_cube, up_op)
        dst = _make_black_dst(dst_cube)

        def query(s: CUBE, ops: list[int], rem: int) -> list[int] | None:
            key = _flat(s)
            if key in state_map:
                return state_map[key] + _rev(ops)
            if rem == 0:
                return None
            for idx in range(len(OPS)):
                ret = query(apply(s, idx), ops + [idx], rem - 1)
                if ret is not None:
                    return ret
            return None

        result = query(dst, [up_op] * rot, depth)
        if result is not None:
            # 过滤掉 -1 哨兵
            return [o for o in result if o != -1]

    assert False, "MITM 找不到解"
    return []


# ---------- 求解主流程 ----------
def solve(
    cube: CUBE,
    *,
    stop: int = 44,
    do_show: bool = False,
    use_mitm: bool = True,
) -> None:
    valid(cube)

    if not do_show:
        matplotlib.use("Agg")

    n = len(cube[0])
    print(f"[v5.1] 预计算 sticker 置换表 (n={n}) ...", flush=True)
    t_pre0 = time.perf_counter()
    op_perms = precompute_ops(n)
    t_pre = time.perf_counter() - t_pre0
    print(f"[v5.1] 预计算完成, 耗时 {t_pre * 1000:.1f} ms, 共 {len(op_perms)} 个操作", flush=True)

    snapshots: list[CUBE] = [cube]
    titles: list[str] = ["init"]

    cur = cube
    cur_progress = progress(cur)
    global_step = 0
    milestones: list[dict] = []

    print(f"[v5.1] 开始求解, 目标 stop={stop} ({_progress_desc(stop)})")

    t_dfs_start = time.perf_counter()

    # 第一阶段: 常规 DFS, 从当前进度 → 32 (顶十字)
    mid_stop = min(32, stop)
    for dst_step in range(cur_progress + 1, mid_stop + 1):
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

    # 第二阶段: MITM 解 32→44
    if cur_progress >= 32 and use_mitm and stop >= 44 and cur_progress < 44:
        print("  [MITM] 开始 meet-in-the-middle 解 32→44 ...", flush=True)
        t_mitm0 = time.perf_counter()
        mitm_opidxs = mitm_solve(cur, op_perms, depth=4)
        t_mitm = time.perf_counter() - t_mitm0
        mitm_ops_names = [OPS[i][0] for i in mitm_opidxs]
        print(
            f"  [MITM] 完成, {len(mitm_opidxs)} 步 = {' '.join(mitm_ops_names)}, "
            f"耗时 {t_mitm:.3f}s",
            flush=True,
        )
        milestones.append(
            {
                "progress": 44,
                "name": _progress_desc(44),
                "steps": len(mitm_opidxs),
                "ops": mitm_ops_names,
            }
        )
        for idx, name in zip(mitm_opidxs, mitm_ops_names):
            global_step += 1
            _, perm = op_perms[idx]
            cur = apply_perm(cur, perm)
            snapshots.append(cur)
            titles.append(f"#{global_step}  {name}")
        cur_progress = progress(cur)

    total_dfs_time = time.perf_counter() - t_dfs_start
    print(
        f"\n[v5.1] 完成! 共 {global_step} 步, 最终 progress={cur_progress} "
        f"[{_progress_desc(cur_progress)}], 总耗时 {total_dfs_time:.3f}s"
    )

    # 写 JSON
    final_cube = snapshots[-1]
    json_path = OUT_JSON if cur_progress == 44 else f"cube_v5.{cur_progress}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, face in enumerate(final_cube):
            face_json = json.dumps(face, separators=(",", ":"))
            f.write(f"  {face_json}")
            if i < len(final_cube) - 1:
                f.write(",")
            f.write("\n")
        f.write("]\n")
    print(f"[v5.1] JSON 已保存到 {json_path}")

    # 终端展开
    for snap, t in zip(snapshots, titles):
        p = progress(snap)
        print(f"\n=== {t}  (progress={p} {_progress_desc(p)}) ===")
        show_arr(snap)

    # 绘图
    final_path = OUT_FILE if cur_progress == 44 else f"cube_v5.{cur_progress}.webp"
    cube3d_snaps = [arr_to_3d(s) for s in snapshots]
    show_3ds(cube3d_snaps, titles=titles, save_path=final_path, do_show=do_show)


def load_cube(path: str) -> CUBE:
    """从 JSON 文件加载魔方"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在. 先跑 v4.py 生成 cube_v4.json")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube solver v5.1 (CUBE + MITM)")
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    parser.add_argument("--stop", type=int, default=44, help="求解到第几个 progress 节点 (max 44)")
    parser.add_argument("--no-mitm", action="store_true", help="跳过 MITM, 只用常规 DFS")
    args = parser.parse_args()

    cube = load_cube(args.input)
    print(f"[v5.1] 输入 {args.input} (当前 progress={progress(cube)})")

    solve(
        cube,
        stop=args.stop,
        do_show=args.show,
        use_mitm=not args.no_mitm,
    )


if __name__ == "__main__":
    main()
