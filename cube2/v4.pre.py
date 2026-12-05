# v4.pre.py
#
# 预计算「顶角归位」查表 (无任何硬编码公式).
#
# 前提: v3 已把底面 + 顶面同色解完, 只剩 4 个顶角的排列.
# 目标: 4 个顶角回到正确位置 -> 2 阶全解.
#
# 节点: 4! = 24 个顶角置换态 (顶面 U 色 sticker 都在 U 面).
#       每个顶角知道一侧颜色即可由块确定另一侧, 所以没有额外朝向态.
# 终端: G0 (已完成).
#
# 生成元: 搜索结果必须同时满足
#   - fixed 12 格逐格不动
#   - U 集合 (顶面 4 格) 映射到自身, 保证顶面仍同色
#
# 与 cube3/v5.pre.py 同一形式:
#   MITM 两段半边按 (fixed 签名, U 像集) 拼接;
#   并查集逐级加深, 24 个节点都连到 G0 才停止;
#   Dijkstra 从 G0 生成「下一步一段操作」查表.
#
# 全程只在长度 24 的一维数组 / sticker 置换上运算.
#
# 运行:
#   uv run cube2/v4.pre.py --verify
import argparse
import heapq
import itertools
import json
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    FACE_BACK,
    FACE_COORDS,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from common.cube import precompute_ops
from cube2.colors import face_colors
from cube2.config import N_FLAT, N, _idx
from cube2.moves import OPS

type Perm = tuple[int, ...]
type State = tuple[int, ...]

# ---------- 顶层几何 (v4 自带) ----------
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)
TOP_UP = tuple(tri[0] for tri in TOP_CORNERS)
FIXED_FLAT = tuple(
    i for i in range(N_FLAT) if i not in frozenset(p for tri in TOP_CORNERS for p in tri)
)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)

# 阶段视图: 不变的 / 要变的 / 忽略的
LOCKED = FIXED_FLAT
KEY_ORDER = CORNER_POS
IGNORE: tuple[int, ...] = ()

# ---------- 常量 ----------
OUT_PATH = Path(__file__).with_name("v4.pre.json")
N_NODES = 4 * 3 * 2 * 1  # 4! 个顶角置换
OP_NAMES = tuple(name for name, _ in OPS)
OPS_FACE = tuple(i // 3 for i in range(len(OPS)))
IDENTITY = tuple(range(N_FLAT))
U_SET = frozenset(TOP_UP)
CORNER_INDEX = {pos: i for i, pos in enumerate(KEY_ORDER)}


# ===========================================================================
# 1. 基础工具
# ===========================================================================


def build_solved_flat() -> bytes:
    """已完成态: 每个面一个颜色, 颜色值 = 面序 0..5 (ULFRBD)."""
    return bytes(color for color in range(6) for _ in range(N * N))


def apply_flat(flat: bytes, perm: Perm) -> bytes:
    return bytes(flat[i] for i in perm)


def compose_perm(p: Perm, q: Perm) -> Perm:
    """先应用 p 再应用 q: new[i] = old[p[q[i]]]"""
    return tuple(p[q[i]] for i in range(N_FLAT))


def inverse_perm(p: Perm) -> Perm:
    q = [0] * N_FLAT
    for i, v in enumerate(p):
        q[v] = i
    return tuple(q)


def fixes_fixed(perm: Perm) -> bool:
    return all(perm[i] == i for i in LOCKED)


def fixed_signature(perm: Perm) -> tuple[int, ...]:
    return tuple(perm[i] for i in LOCKED)


def enumerate_halves(op_perms, depth: int) -> list[tuple[tuple[int, ...], Perm]]:
    """枚举长度 1..depth 的半边序列 (相邻不同面)."""
    halves: list[tuple[tuple[int, ...], Perm]] = []

    def dfs(seq: tuple[int, ...], perm: Perm, remaining: int) -> None:
        halves.append((seq, perm))
        if remaining == 0:
            return
        last_face = OPS_FACE[seq[-1]]
        for m in range(len(OPS)):
            if OPS_FACE[m] == last_face:
                continue
            dfs(seq + (m,), compose_perm(perm, op_perms[m][1]), remaining - 1)

    for m in range(len(OPS)):
        dfs((m,), op_perms[m][1], depth - 1)
    return halves


# ===========================================================================
# 2. 24 个顶角置换态
# ===========================================================================


def _normal(face: int) -> tuple[int, int, int]:
    """面的外法线方向 (从几何坐标推出, 不硬编码)."""
    coords = FACE_COORDS[face](0, 0, N)
    normal = [0, 0, 0]
    for i, v in enumerate(coords):
        if abs(v) == N:
            normal[i] = 1 if v > 0 else -1
    return tuple(normal)


def _det3(a, b, c) -> int:
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


def build_corner_states() -> dict[State, tuple[int, ...]]:
    """
    构造 24 个顶角置换态 (U 色 sticker 都在 U 面).

    状态 = 12 个顶层 sticker 的颜色, 顺序与 KEY_ORDER 一致.
    对每个「块 -> 位置」分配, 根据两边角框的手性决定两个侧面颜色是否交换.
    """
    signs = []
    home_colors = []
    for tri in TOP_CORNERS:
        faces = [p // (N * N) for p in tri]
        signs.append(
            1 if _det3(_normal(faces[0]), _normal(faces[1]), _normal(faces[2])) > 0 else -1
        )
        home_colors.append((faces[1], faces[2]))

    states: dict[State, tuple[int, ...]] = {}
    for pieces in itertools.permutations(range(4)):
        vals = []
        for slot, piece in enumerate(pieces):
            a, b = home_colors[piece]
            if signs[piece] != signs[slot]:
                a, b = b, a
            vals.extend((0, a, b))
        states[tuple(vals)] = pieces
    return states


def state_key(state: State) -> str:
    """12 位 key: 每个顶角 U sticker 固定为 0, 两侧为归一化面序."""
    return "".join(str(v) for v in state)


def corner_key(flat: bytes) -> str:
    """运行时 key: 先用定色结果把实际颜色归一化成面序, 再按 KEY_ORDER 取 12 格."""
    colors = face_colors(flat)
    if any(c is None for c in colors):
        raise ValueError("底层未完成, 无法确定全部颜色")
    color_to_face = {c: f for f, c in enumerate(colors) if c is not None}
    return "".join(str(color_to_face[flat[pos]]) for pos in KEY_ORDER)


def is_solved(flat: bytes) -> bool:
    colors = face_colors(flat)
    return all(c is not None for c in colors) and all(
        flat[pos] == colors[pos // (N * N)] for pos in range(N_FLAT)
    )


# ===========================================================================
# 3. MITM: 保持 fixed + 顶面 U 集合的生成元
# ===========================================================================


def _keeps_top_face(perm: Perm) -> bool:
    return fixes_fixed(perm) and {perm[i] for i in U_SET} == U_SET


def discover_fresh_generators(
    op_perms, depth: int, processed: set[Perm]
) -> dict[Perm, tuple[int, ...]]:
    """
    找出所有「拼接后 fixed 不动 + U 集合不动」的新生成元.
    返回 perm -> 操作序列 (每个 perm 取最短序列).
    """
    halves = enumerate_halves(op_perms, depth)
    buckets: dict[tuple, list[tuple[tuple[int, ...], Perm]]] = defaultdict(list)
    for seq, perm in halves:
        key = (fixed_signature(perm), frozenset(perm[i] for i in U_SET))
        buckets[key].append((seq, perm))

    fresh: dict[Perm, tuple[int, ...]] = {}
    # 单步生成元 (U / U2 / U' 只转顶层, 天然固定底层)
    for m in range(len(OPS)):
        perm = op_perms[m][1]
        if perm in processed or not _keeps_top_face(perm):
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t: fixed 与 U 像集都要匹配
    for seq_s, perm_s in halves:
        inv_s = inverse_perm(perm_s)
        requirement = (
            tuple(inv_s[i] for i in LOCKED),
            frozenset(inv_s[u] for u in U_SET),
        )
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = compose_perm(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
                continue
            if not _keeps_top_face(perm):
                continue
            seq = seq_s + seq_t
            old = fresh.get(perm)
            if old is None or (len(seq), seq) < (len(old), old):
                fresh[perm] = seq
    return fresh


# ===========================================================================
# 4. 并查集 + 逐级加深连接
# ===========================================================================


class TerminalUnionFind[T: Hashable]:
    """每个集合记录包含的终端数, 只在合并时更新终止进度."""

    def __init__(self, nodes: Iterable[T], terminals: Iterable[T]) -> None:
        self.parent: dict[T, T] = {n: n for n in nodes}
        self.size: dict[T, int] = {n: 1 for n in self.parent}
        self.term: dict[T, int] = {n: 0 for n in self.parent}
        terminal_set = set(terminals)
        for t in terminal_set:
            if t in self.term:
                self.term[t] = 1
        self.total = len(self.parent)
        self.covered = sum(1 for t in terminal_set if t in self.term)
        self.terminated = self.covered >= self.total
        self.merges = 0

    def find(self, x: T) -> T:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: T, b: T) -> bool:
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


def connect_with_union_find[T: Hashable, P](
    nodes: Iterable[T],
    terminals: Iterable[T],
    discover: Callable[[int, set[Perm]], dict[Perm, tuple[int, ...]]],
    make_transition: Callable[[Perm], tuple[P, dict[T, T]] | None],
    log: Callable[[int, int, int, int, TerminalUnionFind[T]], None],
) -> tuple[list[tuple[tuple[int, ...], P]], list[dict[T, T]], int, TerminalUnionFind[T]]:
    node_list = list(nodes)
    uf = TerminalUnionFind(node_list, terminals)
    gens: list[tuple[tuple[int, ...], P]] = []
    trans: list[dict[T, T]] = []
    processed: set[Perm] = set()
    depth = 0

    while not uf.terminated:
        depth += 1
        fresh = discover(depth, processed)
        ordered = sorted(fresh.items(), key=lambda kv: (len(kv[1]), kv[1]))
        added = 0
        for perm, seq in ordered:
            result = make_transition(perm)
            if result is None:
                continue
            projection, mp = result
            gens.append((seq, projection))
            trans.append(mp)
            processed.add(perm)
            added += 1
            for a, b in mp.items():
                uf.union(a, b)
        log(depth, added, len(fresh), len(gens), uf)

    return gens, trans, depth, uf


# ===========================================================================
# 5. Dijkstra + 查表生成
# ===========================================================================


def dijkstra_to_goal[T: Hashable, P](
    nodes: Iterable[T],
    goal: T,
    gens: list[tuple[tuple[int, ...], P]],
    trans: list[dict[T, T]],
) -> tuple[dict[T, int], dict[T, tuple[T, int]]]:
    inv_trans = [{b: a for a, b in mp.items()} for mp in trans]
    inf = 10**9
    dist: dict[T, int] = {n: inf for n in nodes}
    nxt: dict[T, tuple[T, int]] = {}
    dist[goal] = 0
    heap = [(0, goal)]
    while heap:
        d, cur = heapq.heappop(heap)
        if d != dist[cur]:
            continue
        for g, (seq, _) in enumerate(gens):
            prev = inv_trans[g][cur]
            nd = d + len(seq)
            if nd < dist[prev]:
                dist[prev] = nd
                nxt[prev] = (cur, g)
                heapq.heappush(heap, (nd, prev))
    return dist, nxt


def build_table(states, g0: State, gens, dist, nxt) -> dict[str, str]:
    table: dict[str, str] = {}
    for st in states:
        if dist[st] == 10**9:
            continue
        if st == g0:
            table[state_key(st)] = ""
            continue
        _, g = nxt[st]
        table[state_key(st)] = " ".join(OP_NAMES[i] for i in gens[g][0])
    return table


# ===========================================================================
# 6. 建图 + 校验 + 导出
# ===========================================================================


def build_corner_graph(states, op_perms, terminals):
    def discover(depth: int, processed: set[Perm]):
        return discover_fresh_generators(op_perms, depth, processed)

    def make_transition(perm: Perm):
        if any(perm[pos] not in CORNER_INDEX for pos in KEY_ORDER):
            raise RuntimeError("生成元把角 sticker 映射到了非角位置")
        t = tuple(CORNER_INDEX[perm[pos]] for pos in KEY_ORDER)
        mp = {st: tuple(st[t[i]] for i in range(len(KEY_ORDER))) for st in states}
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
    if uf.covered != uf.total:
        raise RuntimeError(f"仍有节点未连到终端: {uf.covered}/{uf.total}")
    return gens, trans, uf


def verify_table(table: dict[str, str], states, g0: State, op_perms) -> None:
    """用真实 24 格状态逐跳查表, 校验每个顶角置换都能回到完成态."""
    name_to_idx = {name: i for i, name in enumerate(OP_NAMES)}
    solved = build_solved_flat()
    g0_key = state_key(g0)
    for st in states:
        flat = bytearray(solved)
        for i, pos in enumerate(KEY_ORDER):
            flat[pos] = st[i]
        cur = bytes(flat)
        guard = 0
        while not is_solved(cur):
            key = corner_key(cur)
            seg = table.get(key)
            if seg is None:
                raise RuntimeError(f"逐跳缺少 key: {key}")
            if not seg:
                raise RuntimeError(f"key {key} 的逐跳 ops 为空但未完成")
            for name in seg.split():
                cur = apply_flat(cur, op_perms[name_to_idx[name]][1])
            guard += 1
            if guard > 1000:
                raise RuntimeError("逐跳查表次数异常")
        if corner_key(cur) != g0_key:
            raise RuntimeError("解完后 key 不是 G0")
    if len(table) != len(states):
        raise RuntimeError(f"表条目 {len(table)} != 顶角态 {len(states)}")
    print(f"[verify] {len(table)} 个顶角置换态逐跳查表全部回到 G0")


def export(table: dict[str, str], out_path: Path) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    out_path.write_text(data, encoding="utf-8")
    print(f"[export] {out_path}: {len(table)} entries, {out_path.stat().st_size:,} bytes")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="预计算 v4 顶角归位查表")
    parser.add_argument("--verify", action="store_true", help="逐跳校验全部顶角态 (默认关闭)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    t0 = time.perf_counter()
    last = t0

    def lap(label: str) -> None:
        nonlocal last
        now = time.perf_counter()
        print(f"[timing] {label} = {now - last:.2f}s")
        last = now

    op_perms = precompute_ops(N, OPS)

    states = build_corner_states()
    if len(states) != N_NODES:
        raise RuntimeError(f"顶角态数量 {len(states)} != {N_NODES}")

    g0 = tuple(v for tri in TOP_CORNERS for v in (0, tri[1] // (N * N), tri[2] // (N * N)))
    if g0 not in states:
        raise RuntimeError("G0 不在 24 个顶角态中")
    print(f"[states] 顶角置换态 = {len(states)}")
    lap("setup")

    gens, trans, _uf = build_corner_graph(states, op_perms, [g0])
    lap("search+graph")

    dist, nxt = dijkstra_to_goal(states, g0, gens, trans)
    reachable = sum(1 for st in states if dist[st] < 10**9)
    print(f"[dijkstra] 可解顶角态 = {reachable}, 最远步数 = {max(dist.values())}")
    lap("dijkstra")

    table = build_table(states, g0, gens, dist, nxt)
    lap("table")

    if args.verify:
        verify_table(table, states, g0, op_perms)
        lap("verify")

    export(table, OUT_PATH)
    lap("export")
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
