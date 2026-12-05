# v5.pre.py
#
# 预计算「顶角归位」查表 (无任何硬编码公式).
#
# 前提: v4 已把顶面解成全黄, F2L 完整.
# 目标: 4 个顶角转到与侧面中心一致; 顶棱完全忽略.
#
# key:
#   顶层 21 格的实际颜色 (按面索引 0..5);
#   其中 4 个顶棱的侧面 sticker 涂黑 -> 6.
#   顶面 9 格此时全是顶面颜色 (G0 中为 0).
#
# 算法 (24 个顶角置换态 + MITM + 并查集 + Dijkstra):
#   节点: 24 个顶角置换态 (黄色朝上), 由 4! 个「块 -> 位置」分配构造.
#   生成元: 搜索结果必须同时满足
#     - F2L 33 格逐格不动
#     - 顶面 U 集合映射到自身 (保持顶面全黄)
#     - 顶棱侧面集合映射到自身 (保证 key 的转移良定义)
#   MITM: 两段半边按 (F2L 签名, U 像集, 顶棱侧面像集) 拼接,
#         不穷举长度 10 的全部序列.
#   并查集: 只在合并两个集合时更新「已连到终端的节点数」,
#           24 个节点都连到终端才停止; 半边深度从 1 逐级增加, 无固定上限.
#   Dijkstra: 从 G0 沿反向边求每个顶角态的最短下一步操作.
#
# 说明: 顶棱侧面被涂黑, 所以同一顶角态对应任意顶棱排列,
#       G0 这个终端实际上代表了所有顶棱排列下的目标态.
#
# 运行:
#   uv run v5.pre.py --verify
import argparse
import itertools
import json
import time
from collections import defaultdict
from pathlib import Path

from config import FACE_COORDS
from pre_common import (
    F2L_FLAT,
    IDENTITY,
    OP_NAMES,
    SEARCH_MOVES,
    TerminalUnionFind,
    build_solved_cube,
    compose_perm,
    connect_with_union_find,
    dijkstra_to_goal,
    enumerate_halves,
    f2l_signature,
    fixes_f2l,
    inverse_perm,
)
from utils import OPS, flatten, precompute_ops, top_corners, top_edges, top_positions

# ---------- 常量 ----------
OUT_PATH = str(Path(__file__).resolve().parent / "v5.pre.json")
BLACK = 6
N_NODES = 24  # 4! 个顶角置换

# 顶层 21 格 / 4 棱 / 4 角: 由 utils 的几何函数推导
TOP_POS = top_positions()
TOP_INDEX = {pos: i for i, pos in enumerate(TOP_POS)}
TOP_EDGES = top_edges()
TOP_CORNERS = top_corners()

U_SET = frozenset(range(9))
EDGE_SIDE_SET = frozenset(side for _, side in TOP_EDGES)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)
CORNER_INDEX = {pos: i for i, pos in enumerate(CORNER_POS)}

# 整条魔方的 24 个角 sticker 位置 (6 面 × 4 个角)
ALL_CORNER_POS = tuple(f * 9 + i * 3 + j for f in range(6) for i in (0, 2) for j in (0, 2))
FULL_CORNER_INDEX = {pos: i for i, pos in enumerate(ALL_CORNER_POS)}


# ===========================================================================
# 1. 基础工具
# ===========================================================================


def _normal(face: int) -> tuple[int, int, int]:
    """面的外法线方向 (从 config 的几何坐标推出, 不硬编码)."""
    x, y, z = FACE_COORDS[face](1, 1, 3)
    n = max(abs(x), abs(y), abs(z))
    return (x // n, y // n, z // n)


def _det3(a, b, c) -> int:
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


# ===========================================================================
# 2. 24 个顶角置换态
# ===========================================================================


def build_corner_states() -> dict[tuple[int, ...], tuple[int, ...]]:
    """
    构造 24 个顶角置换态 (黄色朝上).

    状态 = 12 个角 sticker 的颜色, 顺序与 CORNER_POS 一致.
    对每个「块 -> 位置」分配, 根据两边角框的手性决定两个侧面颜色是否交换.
    """
    signs = []
    home_colors = []
    for tri in TOP_CORNERS:
        faces = [p // 9 for p in tri]
        signs.append(
            1 if _det3(_normal(faces[0]), _normal(faces[1]), _normal(faces[2])) > 0 else -1
        )
        home_colors.append((faces[1], faces[2]))

    states: dict[tuple[int, ...], tuple[int, ...]] = {}
    for pieces in itertools.permutations(range(4)):
        vals = []
        for slot, piece in enumerate(pieces):
            a, b = home_colors[piece]
            if signs[piece] != signs[slot]:
                a, b = b, a
            vals.extend((0, a, b))
        states[tuple(vals)] = pieces
    return states


def state_key(state: tuple[int, ...]) -> str:
    """21 位 key: 顶面颜色 0..5; 顶棱侧面 -> 6 (black)."""
    vals = []
    for pos in TOP_POS:
        if pos in EDGE_SIDE_SET:
            vals.append(str(BLACK))
        elif pos in CORNER_INDEX:
            vals.append(str(state[CORNER_INDEX[pos]]))
        else:
            vals.append("0")  # U 面中心 + 顶棱的 U 面 sticker
    return "".join(vals)


# ===========================================================================
# 3. MITM: 保持 F2L + 顶面全黄 + 顶棱侧面集合的生成元
# ===========================================================================


def _keeps_top_layer(perm: tuple[int, ...]) -> bool:
    """F2L 不动 + U 集合不动 + 顶棱侧面集合不动."""
    return (
        fixes_f2l(perm)
        and {perm[i] for i in U_SET} == U_SET
        and {perm[i] for i in EDGE_SIDE_SET} == EDGE_SIDE_SET
    )


def discover_fresh_generators(op_perms, depth: int, processed: set) -> dict:
    """
    在给定半边深度下, 找出所有新的合法生成元.
    返回 perm -> 操作序列 (每个 perm 取最短序列).
    """
    halves = enumerate_halves(op_perms, depth)
    buckets: dict[tuple, list] = defaultdict(list)
    for seq, perm in halves:
        key = (
            f2l_signature(perm),
            frozenset(perm[i] for i in U_SET),
            frozenset(perm[i] for i in EDGE_SIDE_SET),
        )
        buckets[key].append((seq, perm))

    fresh: dict[tuple[int, ...], tuple[int, ...]] = {}
    # 单步生成元 (U / U2 / U')
    for m in SEARCH_MOVES:
        perm = op_perms[m][1]
        if perm in processed or not _keeps_top_layer(perm):
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t: 需要 P_t 在 F2L / U 像集 / 顶棱侧面像集上都匹配
    for seq_s, perm_s in halves:
        inv_s = inverse_perm(perm_s)
        requirement = (
            tuple(inv_s[i] for i in F2L_FLAT),
            frozenset(i for i in range(54) if perm_s[i] in U_SET),
            frozenset(i for i in range(54) if perm_s[i] in EDGE_SIDE_SET),
        )
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = compose_perm(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
                continue
            if not _keeps_top_layer(perm):
                continue
            seq = seq_s + seq_t
            old = fresh.get(perm)
            if old is None or (len(seq), seq) < (len(old), old):
                fresh[perm] = seq
    return fresh


# ===========================================================================
# 5. 建图 + 逐级加深 + 终止
# ===========================================================================


def build_corner_graph(states, op_perms, terminals) -> tuple[list, list, TerminalUnionFind]:
    def discover(depth: int, processed: set):
        return discover_fresh_generators(op_perms, depth, processed)

    def make_transition(perm: tuple[int, ...]):
        if any(perm[pos] not in CORNER_INDEX for pos in CORNER_POS):
            raise RuntimeError("生成元把角 sticker 映射到了非角位置")
        t = tuple(CORNER_INDEX[perm[pos]] for pos in CORNER_POS)
        mp = {st: tuple(st[t[i]] for i in range(len(CORNER_POS))) for st in states}
        if len(set(mp.values())) != len(states):
            raise RuntimeError("生成元在顶角态上不是双射")
        return t, mp

    def log(depth: int, added: int, _fresh_count: int, total_gens: int, uf) -> None:
        print(
            f"[mitm] 半边深度 {depth}: 新增生成元 {added}, 累计 {total_gens}, "
            f"终端连通 {uf.covered}/{uf.total}, 并查集 {uf.merges} 次合并"
        )

    gens, trans, depth, uf = connect_with_union_find(
        states.keys(), terminals, discover, make_transition, log
    )
    print(f"[connect] 连通性达成于半边深度 {depth} (最大操作跨度 {2 * depth})")
    return gens, trans, uf


# ===========================================================================
# 6. Dijkstra + 查表生成
# ===========================================================================


def build_table(g0, gens, dist, nxt) -> dict[str, str]:
    """每个状态只记录最短路上下一步那一段操作; 运行时逐跳查表."""
    table: dict[str, str] = {}
    inf = 10**9
    for st in dist:
        if dist[st] == inf:
            continue
        if st == g0:
            table[state_key(st)] = ""
            continue
        _, g = nxt[st]
        table[state_key(st)] = " ".join(OP_NAMES[i] for i in gens[g][0])
    return table


def build_full_corner_state(state: tuple[int, ...]) -> tuple[int, ...]:
    """把 12 个顶层角 sticker 扩展成整条魔方的 24 个角 sticker (底层已解)."""
    full = [pos // 9 for pos in ALL_CORNER_POS]
    for pos, idx in CORNER_INDEX.items():
        full[FULL_CORNER_INDEX[pos]] = state[idx]
    return tuple(full)


def verify_table(table: dict[str, str], states, g0, op_perms) -> None:
    """逐跳查表, 校验每个顶角态都能解回 G0."""
    move_trans = []
    for perm in (p for _, p in op_perms):
        if any(perm[pos] not in FULL_CORNER_INDEX for pos in ALL_CORNER_POS):
            raise RuntimeError("单步转把角 sticker 映射到了非角位置")
        move_trans.append(tuple(FULL_CORNER_INDEX[perm[pos]] for pos in ALL_CORNER_POS))

    solved_full = tuple(pos // 9 for pos in ALL_CORNER_POS)
    name_to_idx = {name: i for i, name in enumerate(OP_NAMES)}
    for st in states:
        key = state_key(st)
        if key not in table:
            raise RuntimeError(f"缺少 key: {key}")
        cur = build_full_corner_state(st)
        guard = 0
        while cur != solved_full:
            cur_key = state_key(tuple(cur[FULL_CORNER_INDEX[pos]] for pos in CORNER_POS))
            seg = table.get(cur_key)
            if seg is None:
                raise RuntimeError(f"逐跳缺少 key: {cur_key}")
            if not seg:
                raise RuntimeError(f"key {cur_key} 的逐跳 ops 为空但顶角未解")
            for name in seg.split():
                t = move_trans[name_to_idx[name]]
                cur = tuple(cur[t[i]] for i in range(len(ALL_CORNER_POS)))
            guard += 1
            if guard > 1000:
                raise RuntimeError("逐跳查表次数异常")
    if len(table) != len(states):
        raise RuntimeError(f"表条目 {len(table)} != 顶角态 {len(states)}")
    print(f"[verify] {len(table)} 个顶角态逐跳查表全部回到 G0")


def export(table: dict[str, str], out_path: str) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    Path(out_path).write_text(data, encoding="utf-8")
    size = Path(out_path).stat().st_size
    print(f"[export] {out_path}: {len(table)} entries, {size:,} bytes")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="预计算 v5 顶角归位查表")
    parser.add_argument(
        "--verify", action="store_true", help="逐跳校验全部顶角态 (默认关闭)"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    t0 = time.perf_counter()
    op_perms = precompute_ops(3, OPS)

    states = build_corner_states()
    if len(states) != N_NODES:
        raise RuntimeError(f"顶角态数量 {len(states)} != {N_NODES}")
    g0 = tuple(flatten(build_solved_cube())[pos] for pos in CORNER_POS)
    if g0 not in states:
        raise RuntimeError("G0 不在 24 个顶角态中")
    print(f"[states] 顶角置换态 = {len(states)}")

    gens, trans, _uf = build_corner_graph(states, op_perms, [g0])

    dist, nxt = dijkstra_to_goal(states, g0, gens, trans)
    reachable = sum(1 for st in states if dist[st] < 10**9)
    print(f"[dijkstra] 可解顶角态 = {reachable}, 最远步数 = {max(dist.values())}")

    table = build_table(g0, gens, dist, nxt)
    if args.verify:
        verify_table(table, states, g0, op_perms)

    export(table, OUT_PATH)
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
