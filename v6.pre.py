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
# Dijkstra: 从 G0 沿反向边求每个合法顶棱态的最短操作串.
#
# 运行:
#   uv run v6.pre.py
import heapq
import itertools
import json
import time
from collections import defaultdict
from pathlib import Path

from config import (
    CUBE,
    FACE_BACK,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from utils import OPS, OPS_FACE, apply_perm, flatten, precompute_ops

# ---------- 常量 ----------
OP_NAMES = tuple(name for name, _ in OPS)
OUT_PATH = "v6.pre.json"
IDENTITY = tuple(range(54))
N_NODES = 24  # 4! 个顶棱置换

# 顶层 21 格: U 面 9 格 + 侧面 row0 的 L/F/R/B 各 3 格
TOP_POS = tuple(range(9)) + (9, 10, 11, 18, 19, 20, 27, 28, 29, 36, 37, 38)
TOP_INDEX = {pos: i for i, pos in enumerate(TOP_POS)}

# 4 条顶层棱: (U 面 sticker, 侧面 sticker)
TOP_EDGES = (
    (1, 37),  # UB
    (3, 10),  # UL
    (7, 19),  # UF
    (5, 28),  # UR
)
# 4 个顶层角: (U 面 sticker, 侧面 sticker 1, 侧面 sticker 2)
TOP_CORNERS = (
    (0, 38, 9),  # UBL
    (2, 36, 29),  # UBR
    (8, 20, 27),  # UFR
    (6, 18, 11),  # ULF
)

U_SET = frozenset(range(9))
SIDE_FACES = (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
EDGE_SIDE_SET = frozenset(side for _, side in TOP_EDGES)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)

# F2L 的 33 个 sticker 位置 (U 面 + 侧面 row0 之外的其余位置)
F2L_FLAT = tuple(
    f * 9 + i * 3 + j
    for f in range(6)
    for i in range(3)
    for j in range(3)
    if not (f == FACE_UP or (f in SIDE_FACES and i == 0))
)

# 搜索使用的单步转: 排除 D (D 会直接破坏底层, 不属于顶层操作)
SEARCH_MOVES = tuple(i for i in range(len(OPS)) if OPS_FACE[i] != 1)


# ===========================================================================
# 1. 基础工具
# ===========================================================================


def build_solved_cube() -> CUBE:
    return [[[f for _ in range(3)] for _ in range(3)] for f in range(6)]


def _compose(p: tuple[int, ...], q: tuple[int, ...]) -> tuple[int, ...]:
    """先应用 p 再应用 q: new[i] = old[p[q[i]]]"""
    return tuple(p[q[i]] for i in range(54))


def _inverse(p: tuple[int, ...]) -> tuple[int, ...]:
    q = [0] * 54
    for i, v in enumerate(p):
        q[v] = i
    return tuple(q)


def _fixes_f2l(perm: tuple[int, ...]) -> bool:
    return all(perm[i] == i for i in F2L_FLAT)


def _f2l_signature(perm: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(perm[i] for i in F2L_FLAT)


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


def enumerate_halves(op_perms, depth: int) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """枚举长度 1..depth 的半边序列 (排除 D, 相邻不同面)."""
    halves: list[tuple[tuple[int, ...], tuple[int, ...]]] = []

    def dfs(seq: tuple[int, ...], perm: tuple[int, ...], remaining: int) -> None:
        halves.append((seq, perm))
        if remaining == 0:
            return
        last_face = OPS_FACE[seq[-1]]
        for m in SEARCH_MOVES:
            if OPS_FACE[m] == last_face:
                continue
            dfs(seq + (m,), _compose(perm, op_perms[m][1]), remaining - 1)

    for m in SEARCH_MOVES:
        dfs((m,), op_perms[m][1], depth - 1)
    return halves


def _keeps_solved_top(perm: tuple[int, ...]) -> bool:
    """F2L + 顶角逐格不动 + U 集合不动 + 顶棱侧面集合不动."""
    return (
        _fixes_f2l(perm)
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
            _f2l_signature(perm),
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
        inv_s = _inverse(perm_s)
        requirement = (
            tuple(inv_s[i] for i in F2L_FLAT),
            tuple(inv_s[pos] for pos in CORNER_POS),
            frozenset(i for i in range(54) if perm_s[i] in U_SET),
            frozenset(i for i in range(54) if perm_s[i] in EDGE_SIDE_SET),
        )
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = _compose(perm_s, perm_t)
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


class UnionFind:
    """每个集合记录包含的终端数, 只在合并时更新终止进度."""

    def __init__(self, nodes, terminals) -> None:
        self.parent = {m: m for m in nodes}
        self.size = {m: 1 for m in nodes}
        self.term = {m: 0 for m in nodes}
        for t in terminals:
            self.term[t] = 1
        self.total = len(self.parent)
        self.covered = len(set(terminals))
        self.terminated = self.covered >= self.total
        self.merges = 0

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        if self.term[ra] == 0 and self.term[rb] > 0:
            self.covered += self.size[ra]
        elif self.term[rb] == 0 and self.term[ra] > 0:
            self.covered += self.size[rb]
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.term[ra] += self.term[rb]
        self.merges += 1
        if not self.terminated and self.covered >= self.total:
            self.terminated = True
        return True


# ===========================================================================
# 5. 建图 + 逐级加深 + 终止
# ===========================================================================


def build_edge_graph(states, op_perms, terminals) -> tuple[list, list, UnionFind]:
    uf = UnionFind(states.keys(), terminals)
    gens: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    trans: list[dict] = []
    processed: set[tuple[int, ...]] = set()
    depth = 0

    # 不设固定最大深度: 由并查集的连通性 (24 个节点都连到终端) 决定何时停止
    while not uf.terminated:
        depth += 1
        fresh = discover_fresh_generators(op_perms, depth, processed)
        ordered = sorted(fresh.items(), key=lambda kv: (len(kv[1]), kv[1]))
        for perm, seq in ordered:
            if any(perm[pos] not in TOP_INDEX for pos in TOP_POS):
                raise RuntimeError("生成元把顶层 sticker 映射到了非顶层位置")
            t = tuple(TOP_INDEX[perm[pos]] for pos in TOP_POS)
            mp = {st: tuple(st[t[i]] for i in range(len(TOP_POS))) for st in states}
            if len(set(mp.values())) != len(states):
                raise RuntimeError("生成元在顶棱态上不是双射")
            gens.append((seq, t))
            trans.append(mp)
            processed.add(perm)
            for a, b in mp.items():
                uf.union(a, b)
        print(
            f"[mitm] 半边深度 {depth}: 新增生成元 {len(ordered)}, 累计 {len(gens)}, "
            f"终端连通 {uf.covered}/{uf.total}, 并查集 {uf.merges} 次合并"
        )

    print(f"[connect] 连通性达成于半边深度 {depth} (最大操作跨度 {2 * depth})")
    return gens, trans, uf


# ===========================================================================
# 6. Dijkstra + 查表生成
# ===========================================================================


def dijkstra_from_g0(states, g0, gens, trans) -> tuple[dict, dict]:
    """从 G0 出发在反向边上做 Dijkstra: dist[state] = 走到 G0 的最少步数."""
    inv_trans = [{b: a for a, b in mp.items()} for mp in trans]
    inf = 10**9
    dist = {st: inf for st in states}
    nxt: dict[tuple[int, ...], tuple[tuple[int, ...], int]] = {}
    dist[g0] = 0
    heap = [(0, g0)]
    while heap:
        d, st = heapq.heappop(heap)
        if d != dist[st]:
            continue
        for g, (seq, _) in enumerate(gens):
            prev = inv_trans[g][st]
            nd = d + len(seq)
            if nd < dist[prev]:
                dist[prev] = nd
                nxt[prev] = (st, g)
                heapq.heappush(heap, (nd, prev))
    return dist, nxt


def build_table(g0, gens, dist, nxt) -> dict[str, str]:
    table: dict[str, str] = {}
    inf = 10**9
    for st in dist:
        if dist[st] == inf:
            continue
        ops: list[int] = []
        cur = st
        guard = 0
        while cur != g0:
            nxt_st, g = nxt[cur]
            ops.extend(gens[g][0])
            cur = nxt_st
            guard += 1
            if guard > 1000:
                raise RuntimeError("回溯步数异常")
        table[state_key(st)] = " ".join(OP_NAMES[i] for i in ops)
    return table


def verify_table(table: dict[str, str], states, g0, op_perms) -> None:
    """把每个合法顶棱态还原成整条魔方, 用表中的 ops 解到完成."""
    name_to_idx = {name: i for i, name in enumerate(OP_NAMES)}
    reachable = 0
    for st in states:
        key = state_key(st)
        if key not in table:
            continue
        reachable += 1
        cube = build_cube_from_state(st)
        for name in table[key].split():
            cube = apply_perm(cube, op_perms[name_to_idx[name]][1])
        if not all(
            cube[f][i][j] == cube[f][1][1] for f in range(6) for i in range(3) for j in range(3)
        ):
            raise RuntimeError(f"key {key} 的 ops 未能完成魔方")
    if reachable != len(table):
        raise RuntimeError(f"表条目 {len(table)} 与可解状态 {reachable} 不一致")
    print(f"[verify] {len(table)} 个合法顶棱态全部完成魔方")


def export(table: dict[str, str], out_path: str) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    Path(out_path).write_text(data, encoding="utf-8")
    size = Path(out_path).stat().st_size
    print(f"[export] {out_path}: {len(table)} entries, {size:,} bytes")


def main() -> None:
    t0 = time.perf_counter()
    op_perms = precompute_ops(3)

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

    dist, nxt = dijkstra_from_g0(states, g0, gens, trans)
    reachable = sum(1 for st in states if dist[st] < 10**9)
    print(
        f"[dijkstra] 合法顶棱态 = {reachable}, 最远步数 = {max(d for d in dist.values() if d < 10**9)}"
    )

    table = build_table(g0, gens, dist, nxt)
    verify_table(table, states, g0, op_perms)

    export(table, OUT_PATH)
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
