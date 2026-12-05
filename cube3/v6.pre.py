# v6.pre.py
#
# 预计算「顶棱归位 / 完成魔方」查表 (无任何硬编码公式).
#
# 前提: v5 已把顶角归位, 顶面全黄, F2L 完整.
# 目标: 把 4 条顶棱归位, 完成整条魔方.
#
# 与 v5 的区别:
#   v5 把顶棱侧面涂黑, 只看 24 个顶角态;
#   v6 不再 black, key 就是顶层 21 格的全部颜色.
#
# 节点:
#   24 个顶棱置换态 (顶角已解 / 顶面全黄).
#   其中 12 个偶置换是合法态 (角已解时, 总置换奇偶性要求棱置换为偶);
#   另 12 个奇置换是非法态, 永远到不了 G0, 因此用 G0 + 一个交换两棱的错误态
#   作为两个终端, 让 24 个节点都能连到终端.
#
# 生成元 (搜索结果必须同时满足):
#   - F2L 33 格逐格不动
#   - 12 个顶角 sticker 逐格不动 (保持顶角已解)
#   - 顶面 U 集合映射到自身 (保持顶面全黄)
#   - 顶棱侧面集合映射到自身 (保证 key 转移良定义)
#
# MITM: 两段半边按 (F2L 签名, 顶角签名, U 像集, 顶棱侧面像集) 拼接.
# 并查集: 只在合并时更新「已连到终端的节点数」, 24 个节点全部连通即停止;
#         半边深度从 1 逐级增加, 不设固定上限.
# Dijkstra: 从 G0 沿反向边求每个合法顶棱态的最短下一步操作.
#
# 运行:
#   uv run v6.pre.py --verify
import argparse
import itertools
import json
import time
from collections import defaultdict
from pathlib import Path

from config import CUBE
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
from utils import (
    OPS,
    apply_perm,
    flatten,
    precompute_ops,
    top_corners,
    top_edges,
    top_positions,
)

# ---------- 常量 ----------
OUT_PATH = str(Path(__file__).resolve().parent / "v6.pre.json")
N_NODES = 24  # 4! 个顶棱置换

# 顶层 21 格 / 4 棱 / 4 角: 由 utils 的几何函数推导
TOP_POS = top_positions()
TOP_INDEX = {pos: i for i, pos in enumerate(TOP_POS)}
TOP_EDGES = top_edges()
TOP_CORNERS = top_corners()

U_SET = frozenset(range(9))
EDGE_SIDE_SET = frozenset(side for _, side in TOP_EDGES)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)


# ===========================================================================
# 1. 基础工具
# ===========================================================================


def _corner_signature(perm: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(perm[i] for i in CORNER_POS)


# ===========================================================================
# 2. 24 个顶棱置换态
# ===========================================================================


def build_edge_states() -> dict[tuple[int, ...], tuple[int, ...]]:
    """
    构造 24 个顶棱置换态 (顶角已解, 顶面全黄).

    状态 = 21 个顶层 sticker 的颜色, 顺序与 TOP_POS 一致.
    """
    solved = flatten(build_solved_cube())
    base = tuple(solved[pos] for pos in TOP_POS)
    home_side = [solved[side_pos] for _, side_pos in TOP_EDGES]

    states: dict[tuple[int, ...], tuple[int, ...]] = {}
    for pieces in itertools.permutations(range(4)):
        vals = list(base)
        for slot, piece in enumerate(pieces):
            side_pos = TOP_EDGES[slot][1]
            vals[TOP_INDEX[side_pos]] = home_side[piece]
        states[tuple(vals)] = pieces
    return states


def state_key(state: tuple[int, ...]) -> str:
    """21 位 key: 顶层全部颜色 (无 black)."""
    return "".join(str(v) for v in state)


def build_cube_from_state(state: tuple[int, ...]) -> CUBE:
    """用 21 个顶层 sticker 颜色补全一条已解好的 F2L 魔方."""
    cube = build_solved_cube()
    for idx, pos in enumerate(TOP_POS):
        f, rem = divmod(pos, 9)
        i, j = divmod(rem, 3)
        cube[f][i][j] = state[idx]
    return cube


# ===========================================================================
# 3. MITM: 保持 F2L + 顶角 + 顶面 + 顶棱侧面集合的生成元
# ===========================================================================


def _keeps_solved_top(perm: tuple[int, ...]) -> bool:
    """F2L + 顶角逐格不动 + U 集合不动 + 顶棱侧面集合不动."""
    return (
        fixes_f2l(perm)
        and all(perm[pos] == pos for pos in CORNER_POS)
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
            _corner_signature(perm),
            frozenset(perm[i] for i in U_SET),
            frozenset(perm[i] for i in EDGE_SIDE_SET),
        )
        buckets[key].append((seq, perm))

    fresh: dict[tuple[int, ...], tuple[int, ...]] = {}
    for m in SEARCH_MOVES:
        perm = op_perms[m][1]
        if perm in processed or not _keeps_solved_top(perm):
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t: 需要在 F2L / 顶角 / U 像集 / 顶棱侧面像集上匹配
    for seq_s, perm_s in halves:
        inv_s = inverse_perm(perm_s)
        requirement = (
            tuple(inv_s[i] for i in F2L_FLAT),
            tuple(inv_s[pos] for pos in CORNER_POS),
            frozenset(i for i in range(54) if perm_s[i] in U_SET),
            frozenset(i for i in range(54) if perm_s[i] in EDGE_SIDE_SET),
        )
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = compose_perm(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
                continue
            if not _keeps_solved_top(perm):
                continue
            seq = seq_s + seq_t
            old = fresh.get(perm)
            if old is None or (len(seq), seq) < (len(old), old):
                fresh[perm] = seq
    return fresh


# ===========================================================================
# 4. 并查集: 合并时维护「终端连通节点数」并检查终止条件
# ===========================================================================


# ===========================================================================
# 5. 建图 + 逐级加深 + 终止
# ===========================================================================


def build_edge_graph(states, op_perms, terminals) -> tuple[list, list, TerminalUnionFind]:
    def discover(depth: int, processed: set):
        return discover_fresh_generators(op_perms, depth, processed)

    def make_transition(perm: tuple[int, ...]):
        if any(perm[pos] not in TOP_INDEX for pos in TOP_POS):
            raise RuntimeError("生成元把顶层 sticker 映射到了非顶层位置")
        t = tuple(TOP_INDEX[perm[pos]] for pos in TOP_POS)
        mp = {st: tuple(st[t[i]] for i in range(len(TOP_POS))) for st in states}
        if len(set(mp.values())) != len(states):
            raise RuntimeError("生成元在顶棱态上不是双射")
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


def _cube_state_key(cube: CUBE) -> str:
    flat = flatten(cube)
    return "".join(str(flat[pos]) for pos in TOP_POS)


def verify_table(table: dict[str, str], states, g0, op_perms) -> None:
    """把每个合法顶棱态还原成整条魔方, 逐跳查表直到完成."""
    name_to_idx = {name: i for i, name in enumerate(OP_NAMES)}
    reachable = 0
    for st in states:
        key = state_key(st)
        if key not in table:
            continue
        reachable += 1
        cube = build_cube_from_state(st)
        guard = 0
        while not all(
            cube[f][i][j] == cube[f][1][1] for f in range(6) for i in range(3) for j in range(3)
        ):
            cur_key = _cube_state_key(cube)
            seg = table.get(cur_key)
            if seg is None:
                raise RuntimeError(f"逐跳缺少 key: {cur_key}")
            if not seg:
                raise RuntimeError(f"key {cur_key} 的逐跳 ops 为空但魔方未完成")
            for name in seg.split():
                cube = apply_perm(cube, op_perms[name_to_idx[name]][1], 3)
            guard += 1
            if guard > 1000:
                raise RuntimeError("逐跳查表次数异常")
    if reachable != len(table):
        raise RuntimeError(f"表条目 {len(table)} 与可解状态 {reachable} 不一致")
    print(f"[verify] {len(table)} 个合法顶棱态逐跳完成魔方")


def export(table: dict[str, str], out_path: str) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    Path(out_path).write_text(data, encoding="utf-8")
    size = Path(out_path).stat().st_size
    print(f"[export] {out_path}: {len(table)} entries, {size:,} bytes")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="预计算 v6 顶棱归位查表")
    parser.add_argument(
        "--verify", action="store_true", help="逐跳校验全部合法顶棱态 (默认关闭)"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    t0 = time.perf_counter()
    op_perms = precompute_ops(3, OPS)

    states = build_edge_states()
    if len(states) != N_NODES:
        raise RuntimeError(f"顶棱态数量 {len(states)} != {N_NODES}")
    g0 = tuple(flatten(build_solved_cube())[pos] for pos in TOP_POS)
    if g0 not in states:
        raise RuntimeError("G0 不在 24 个顶棱态中")
    # 交换两条顶棱: 顶角已解时这是非法态, 作为第二个终端
    error = next(st for st, pieces in states.items() if pieces == (1, 0, 2, 3))
    print(f"[states] 顶棱置换态 = {len(states)}, 终端 = G0 + 1 个错误态")

    gens, trans, _uf = build_edge_graph(states, op_perms, [g0, error])

    dist, nxt = dijkstra_to_goal(states, g0, gens, trans)
    reachable = sum(1 for st in states if dist[st] < 10**9)
    print(
        f"[dijkstra] 合法顶棱态 = {reachable}, 最远步数 = {max(d for d in dist.values() if d < 10**9)}"
    )

    table = build_table(g0, gens, dist, nxt)
    if args.verify:
        verify_table(table, states, g0, op_perms)

    export(table, OUT_PATH)
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
