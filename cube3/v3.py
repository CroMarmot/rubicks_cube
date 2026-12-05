# v3.py — 用 v3.pre.json 求解第二层
#
# 流程:
#   1. 统计当前第二层已正确的棱数 (0/1/2邻/2对/3)
#   2. 选对应的预计算表
#   3. 通过 y 轴旋转 (0/90/180/270) 把当前布局映射到该表的钦定布局
#   4. 构造 16 位 key, 查表得到下一段 ops, 逐跳查询直到目标棱正确,
#      再把 ops 的转法反向旋转回当前朝向后应用
#   5. 重复直到 4 条第二层棱全部正确
#
# 旋转映射全部在运行时临时计算, v3.pre.json 里没有存储任何旋转结果.
#
# 运行:
#   uv run v3.py
#   uv run v3.py --input cube_v2.json --show
import argparse
import importlib.util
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
from utils import OPS, apply_perm, arr_to_3d, flatten, precompute_ops, show_3ds, show_arr, valid

# ---------- 常量 ----------
DEFAULT_INPUT = str(Path(__file__).resolve().parent / "cube_v2.json")
TABLE_FILE = str(Path(__file__).resolve().parent / "v3.pre.json")
OUT_FILE = str(Path(__file__).resolve().parent / "cube_v3.webp")
OUT_JSON = str(Path(__file__).resolve().parent / "cube_v3.json")

MIDDLE_GROUPS = (4, 5, 6, 7)  # FL, FR, RB, BL


def _load_pre_defs():
    """从 v3_pre.py 读取 key 的位置定义, 保证与预计算完全一致."""
    path = Path(__file__).with_name("v3_pre.py")
    spec = importlib.util.spec_from_file_location("v3_pre_defs", path)
    if spec is None or spec.loader is None:
        raise ImportError("无法加载 v3_pre.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRE = _load_pre_defs()
EDGE_GROUPS = PRE.EDGE_GROUPS
KEY_INDEX = PRE.KEY_INDEX
NAME_TO_GROUP = PRE.NAME_TO_GROUP


def _home() -> dict[int, tuple[int, int]]:
    solved = [[[f for _ in range(3)] for _ in range(3)] for f in range(6)]
    flat = flatten(solved)
    return {i: (flat[a], flat[b]) for i, (_, a, b) in enumerate(EDGE_GROUPS)}


HOME = _home()


# ---------- 旋转映射 ----------
def rot_group(g: int, k: int) -> int:
    """y 轴旋转 k 次后, 棱位 g 的新下标 (顶层 0..3, 中层 4..7)."""
    for _ in range(k % 4):
        g = (g + 1) % 4 if g < 4 else 4 + (g - 4 + 1) % 4
    return g


# 颜色 (面) 的同向映射: L->F->R->B->L, U/D 不变
COLOR_FWD = {0: 0, 1: 2, 2: 3, 3: 4, 4: 1, 5: 5}


def map_color(color: int, k: int) -> int:
    for _ in range(k % 4):
        color = COLOR_FWD[color]
    return color


def _sticker_point(f: int, i: int, j: int):
    """sticker 的 (位置, 法向), 坐标系与 config 的面编号一致."""
    if f == 0:  # U
        return (j - 1, 1, i - 1), (0, 1, 0)
    if f == 5:  # D
        return (j - 1, -1, 1 - i), (0, -1, 0)
    if f == 2:  # F
        return (j - 1, 1 - i, 1), (0, 0, 1)
    if f == 4:  # B
        return (1 - j, 1 - i, -1), (0, 0, -1)
    if f == 3:  # R
        return (1, 1 - i, 1 - j), (1, 0, 0)
    return (-1, 1 - i, j - 1), (-1, 0, 0)  # L


def _rot_y(p):
    x, y, z = p
    return (z, y, -x)


def _build_y_perm() -> list[int]:
    lookup = {}
    for f in range(6):
        for i in range(3):
            for j in range(3):
                p, n = _sticker_point(f, i, j)
                lookup[(p, n)] = f * 9 + i * 3 + j
    perm = [0] * 54
    for f in range(6):
        for i in range(3):
            for j in range(3):
                p, n = _sticker_point(f, i, j)
                perm[f * 9 + i * 3 + j] = lookup[(_rot_y(p), _rot_y(n))]
    return perm


Y_PERM = _build_y_perm()


def _build_move_maps() -> list[dict[str, str]]:
    """y 轴旋转 k 次后, 每个转法对应的实际转法 (含 ' 方向变化)."""
    op_perms = precompute_ops(3, OPS)
    by_perm = {tuple(perm): name for name, perm in op_perms}
    maps = []
    for k in range(4):
        rk = list(range(54))
        for _ in range(k):
            rk = [Y_PERM[rk[i]] for i in range(54)]
        inv = [0] * 54
        for a, b in enumerate(rk):
            inv[b] = a
        table = {}
        for name, p in op_perms:
            conj = tuple(inv[p[rk[i]]] for i in range(54))
            table[name] = by_perm[conj]
        maps.append(table)
    return maps


MOVE_MAPS = _build_move_maps()


def map_op(name: str, k: int) -> str:
    """把钦定朝向下的转法映射回当前朝向."""
    return MOVE_MAPS[k % 4][name]


# ---------- 状态判断 ----------
def middle_correct(f: list[int]) -> set[int]:
    return {
        g
        for g in MIDDLE_GROUPS
        if f[EDGE_GROUPS[g][1]] == HOME[g][0] and f[EDGE_GROUPS[g][2]] == HOME[g][1]
    }


def find_target(f: list[int], target: int) -> tuple[int, tuple[int, int]] | None:
    """找到目标棱当前所在的棱位和实际颜色顺序."""
    want = set(HOME[target])
    for slot, (_, a, b) in enumerate(EDGE_GROUPS):
        if f[a] != f[b] and {f[a], f[b]} == want:
            return slot, (f[a], f[b])
    return None


def table_name(correct: set[int]) -> str:
    n = len(correct)
    if n == 0:
        return "state0"
    if n == 1:
        return "state1"
    if n == 2:
        a, b = sorted(correct)
        return "state2_adj" if (b - a) in (1, 3) else "state2_opp"
    return "state3"


def valid_pairs(
    correct: set[int], incorrect: list[int], canon_correct: set[int], canon_target: int
) -> list[tuple[int, int]]:
    """所有能把当前布局映射到钦定布局的 (旋转, 目标棱)."""
    pairs = []
    for k in range(4):
        if {rot_group(c, k) for c in correct} != canon_correct:
            continue
        for target in incorrect:
            if rot_group(target, k) == canon_target:
                pairs.append((k, target))
    return pairs


def build_key(k: int, target: int, canon_correct: set[int], f: list[int]) -> str:
    hit = find_target(f, target)
    if hit is None:
        raise RuntimeError(f"找不到目标棱 {target}")
    slot, (ca, cb) = hit
    canon_slot = rot_group(slot, k)
    a, b = EDGE_GROUPS[canon_slot][1], EDGE_GROUPS[canon_slot][2]

    vals = ["6"] * 16
    for cg in canon_correct:
        ga, gb = EDGE_GROUPS[cg][1], EDGE_GROUPS[cg][2]
        vals[KEY_INDEX[ga]] = str(HOME[cg][0])
        vals[KEY_INDEX[gb]] = str(HOME[cg][1])
    vals[KEY_INDEX[a]] = str(map_color(ca, k))
    vals[KEY_INDEX[b]] = str(map_color(cb, k))
    return "".join(vals)


# ---------- progress (底层 + 第二层, 0-28) ----------
def progress(cube: CUBE) -> int:
    """只针对 3 阶魔方: 底面十字 / 底层四角 / 第二层四棱."""
    p = 0

    def c(face: int, i: int, j: int) -> int:
        return cube[face][i][j]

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

    if c(FACE_LEFT, 1, 2) == c(FACE_LEFT, 1, 1) and c(FACE_FRONT, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 5
    if c(FACE_FRONT, 1, 2) == c(FACE_FRONT, 1, 1) and c(FACE_RIGHT, 1, 0) == c(FACE_RIGHT, 1, 1):
        p += 5
    if c(FACE_RIGHT, 1, 2) == c(FACE_RIGHT, 1, 1) and c(FACE_BACK, 1, 0) == c(FACE_BACK, 1, 1):
        p += 5
    if c(FACE_BACK, 1, 2) == c(FACE_BACK, 1, 1) and c(FACE_LEFT, 1, 0) == c(FACE_LEFT, 1, 1):
        p += 5

    if c(FACE_LEFT, 0, 1) == c(FACE_LEFT, 1, 1) and c(FACE_UP, 1, 0) == c(FACE_FRONT, 1, 1):
        p += 1
    if c(FACE_FRONT, 0, 1) == c(FACE_FRONT, 1, 1) and c(FACE_UP, 2, 1) == c(FACE_RIGHT, 1, 1):
        p += 1
    if c(FACE_RIGHT, 0, 1) == c(FACE_RIGHT, 1, 1) and c(FACE_UP, 1, 2) == c(FACE_BACK, 1, 1):
        p += 1
    if c(FACE_BACK, 0, 1) == c(FACE_BACK, 1, 1) and c(FACE_UP, 0, 1) == c(FACE_LEFT, 1, 1):
        p += 1

    return p  # 28 = 底层 + 第二层全完成


# ---------- 求解 ----------
def solve_steps(
    cube: CUBE,
    tables: dict,
    op_perms,
    name_to_idx: dict[str, int],
) -> tuple[list[CUBE], list[str], list[dict]]:
    """纯求解: 返回 (所有状态的快照, 完整操作序列, 每阶段日志)."""
    states: list[CUBE] = [cube]
    names_all: list[str] = []
    logs: list[dict] = []

    while len(middle_correct(flatten(cube))) < 4:
        f = flatten(cube)
        correct = middle_correct(f)
        name = table_name(correct)
        table = tables[name]
        canon_correct = {NAME_TO_GROUP[c] for c in table["correct"]}
        canon_target = NAME_TO_GROUP[table["target"]]
        incorrect = [g for g in MIDDLE_GROUPS if g not in correct]

        # 同一状态可能有多个合法的 (旋转, 目标棱). 全部试算后选:
        #   1. 应用后已正确棱最多 (可能一次多对几个)
        #   2. 步数最短
        # 表里每项只给「下一步」, 所以这里在表内逐跳走, 直到目标棱正确.
        choices = []
        for k, target in valid_pairs(correct, incorrect, canon_correct, canon_target):
            key = build_key(k, target, canon_correct, f)
            sim = cube
            names: list[str] = []
            usable = True
            while target not in middle_correct(flatten(sim)):
                ops = table["map"].get(build_key(k, target, canon_correct, flatten(sim)))
                if ops is None:
                    usable = False
                    break
                seg = [map_op(op, k) for op in ops.split()]
                if not seg:
                    usable = False
                    break
                for op in seg:
                    sim = apply_perm(sim, op_perms[name_to_idx[op]][1], 3)
                    names.append(op)
                if len(names) > 100:
                    raise RuntimeError(f"{name} 逐跳查表次数异常")
            if not usable:
                continue
            after_set = middle_correct(flatten(sim))
            # 必须保持已正确的棱, 且目标棱变正确
            if not correct <= after_set or target not in after_set:
                continue
            choices.append((len(after_set), -len(names), k, target, key, names))
        if not choices:
            raise RuntimeError(f"{name} 没有可用候选")

        after_n, _, k, target, key, names = max(choices, key=lambda c: (c[0], c[1]))
        target_name = next(g_name for g_name, g_idx in NAME_TO_GROUP.items() if g_idx == target)
        logs.append(
            {
                "table": name,
                "rotate": k * 90,
                "target": target_name,
                "key": key,
                "steps": len(names),
                "after": after_n,
            }
        )

        for op in names:
            cube = apply_perm(cube, op_perms[name_to_idx[op]][1], 3)
            names_all.append(op)
            states.append(cube)

        now = middle_correct(flatten(cube))
        if target not in now or not correct <= now:
            raise RuntimeError(f"{name} 应用后目标/已正确棱被破坏")
        if len(logs) > 10:
            raise RuntimeError("查表次数异常")

    return states, names_all, logs


def solve(cube, tables: dict, do_show: bool = False) -> None:
    valid(cube)
    if not do_show:
        matplotlib.use("Agg")

    op_perms = precompute_ops(3, OPS)
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}
    t0 = time.perf_counter()
    print(f"[v3] 输入 progress={progress(cube)}")

    states, names, logs = solve_steps(cube, tables, op_perms, name_to_idx)
    for log in logs:
        print(
            f"[v3] {log['table']}: 旋转 {log['rotate']}°, 目标 {log['target']}, "
            f"key={log['key']}, {log['steps']} 步, 预计已正确 {log['after']}/4"
        )

    final = states[-1]
    elapsed = time.perf_counter() - t0
    print(
        f"\n[v3] 第二层完成! {len(logs)} 次查表 / {len(names)} 步, "
        f"progress={progress(final)}, 耗时 {elapsed:.4f}s"
    )
    if names:
        print(f"  解法: {' '.join(names)}")

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        fh.write("[\n")
        for i, face in enumerate(final):
            fh.write(f"  {json.dumps(face, separators=(',', ':'))}")
            fh.write(",\n" if i < len(final) - 1 else "\n")
        fh.write("]\n")
    print(f"[v3] JSON 已保存到 {OUT_JSON}")

    titles = ["init"] + [f"#{i}  {name}" for i, name in enumerate(names, 1)]
    for snap, title in zip(states, titles):
        print(f"\n=== {title}  (progress={progress(snap)}) ===")
        show_arr(snap)

    show_3ds(
        [arr_to_3d(s) for s in states],
        titles=titles,
        save_path=OUT_FILE,
        do_show=do_show,
    )


def load_cube(path: str):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"输入文件 {path} 不存在")
    with open(p, encoding="utf-8") as f:
        cube = json.load(f)
    valid(cube)
    return cube


def main() -> None:
    parser = argparse.ArgumentParser(description="Rubik cube v3 (查表求解第二层)")
    parser.add_argument(
        "--input", type=str, default=DEFAULT_INPUT, help=f"输入 JSON (默认 {DEFAULT_INPUT})"
    )
    parser.add_argument(
        "--table", type=str, default=TABLE_FILE, help=f"预计算表 (默认 {TABLE_FILE})"
    )
    parser.add_argument("--show", action="store_true", help="GUI 弹窗")
    args = parser.parse_args()

    table_path = Path(args.table)
    if not table_path.exists():
        raise FileNotFoundError(f"预计算表 {args.table} 不存在, 请先运行 uv run v3_pre.py")
    tables = json.loads(table_path.read_text(encoding="utf-8"))

    cube = load_cube(args.input)
    solve(cube, tables, do_show=args.show)


if __name__ == "__main__":
    main()
