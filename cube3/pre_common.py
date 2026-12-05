# pre_common.py
#
# v3.pre.py / v4.pre.py / v5.pre.py / v6.pre.py 中函数体完全一致的部分.
# 有差异的 UnionFind / Dijkstra / 表生成 / 生成元发现仍保留在各脚本中.

import heapq
from collections.abc import Callable, Hashable, Iterable

from config import CUBE, FACE_BACK, FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_UP
from utils import OPS, OPS_FACE

type Perm = tuple[int, ...]
type Seq = tuple[int, ...]

# ---------- 常量 ----------
SIDE_FACES = (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
OP_NAMES = tuple(name for name, _ in OPS)
IDENTITY = tuple(range(54))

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


# ---------- 基础工具 ----------
def build_solved_cube() -> CUBE:
    return [[[f for _ in range(3)] for _ in range(3)] for f in range(6)]


def compose_perm(p: tuple[int, ...], q: tuple[int, ...]) -> tuple[int, ...]:
    """先应用 p 再应用 q: new[i] = old[p[q[i]]]"""
    return tuple(p[q[i]] for i in range(54))


def inverse_perm(p: tuple[int, ...]) -> tuple[int, ...]:
    q = [0] * 54
    for i, v in enumerate(p):
        q[v] = i
    return tuple(q)


def fixes_f2l(perm: tuple[int, ...]) -> bool:
    return all(perm[i] == i for i in F2L_FLAT)


def f2l_signature(perm: tuple[int, ...]) -> tuple[int, ...]:
    """perm 在 F2L 33 格上的取值, 用于 MITM 拼接匹配."""
    return tuple(perm[i] for i in F2L_FLAT)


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
            dfs(seq + (m,), compose_perm(perm, op_perms[m][1]), remaining - 1)

    for m in SEARCH_MOVES:
        dfs((m,), op_perms[m][1], depth - 1)
    return halves


# ---------- 并查集: 合并时维护「终端连通节点数」 ----------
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
        # 只有一侧含终端时, 另一侧整块新获得终端连通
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


# ---------- Dijkstra: 从 goal 沿反向边求最短操作串 ----------
def dijkstra_to_goal[T: Hashable, P](
    nodes: Iterable[T],
    goal: T,
    gens: list[tuple[Seq, P]],
    trans: list[dict[T, T]],
) -> tuple[dict[T, int], dict[T, tuple[T, int]]]:
    """dist[node] = 走到 goal 的最少步数; nxt[node] = (下一步, 生成元下标)."""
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


# ---------- 建图 + 逐级加深 + 并查集连通 ----------
def connect_with_union_find[T: Hashable, P](
    nodes: Iterable[T],
    terminals: Iterable[T],
    discover: Callable[[int, set[Perm]], dict[Perm, Seq]],
    make_transition: Callable[[Perm], tuple[P, dict[T, T]] | None],
    log: Callable[[int, int, int, int, TerminalUnionFind[T]], None],
) -> tuple[list[tuple[Seq, P]], list[dict[T, T]], int, TerminalUnionFind[T]]:
    """
    通用连接循环:
      - discover(depth, processed) 返回 perm -> seq
      - make_transition(perm) 返回 (projection, 节点转移) 或 None (跳过)
      - log(depth, added, fresh_count, total_gens, uf) 打印进度
    """
    node_list = list(nodes)
    uf = TerminalUnionFind(node_list, terminals)
    gens: list[tuple[Seq, P]] = []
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
