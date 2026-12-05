# v3.pre.py
#
# 预计算「顶面同色」查表 (无任何硬编码公式).
#
# 目标:
#   U 面 4 格全部为同一色 (由底层推导出的 U 色). 顶层侧面 / 顶层置换不要求正确.
#
# 与 cube3/v4.pre.py 同一形式 (只是 2 阶、只有角、操作只有 U/R/B 共 9 个):
#   节点: 3^4 = 81 个顶层朝向态 (每个顶角 3 个 sticker 中 U 色 sticker 的位置).
#   终端: G0 + 2 个拧角错误态 (角 twist 的 3 个不变量类各一个).
#   1. 半边: 枚举长度 <= d 的 U/R/B 操作序列 (相邻不同面).
#   2. MITM: 两段半边 s、t 拼接后若 12 个 fixed sticker 逐格不动, 则 s+t
#      就是一条合法顶层生成元.
#   3. 每条生成元在 81 个节点上诱导 mask 转移, 作为有向边.
#   4. 并查集维护连通性; 每个集合记录「包含的终端数」, 只在合并时更新
#      「已连到终端的节点数」并检查终止条件.
#   5. 终止条件: 81 个节点都至少与一个终端连通. 半边深度从 1 逐级增加,
#      直到连通性满足才停止搜索.
#   6. 从 G0 做 Dijkstra, 生成 mask -> ops 表 (仅 G0 所在类 27 个).
#
# 全程只在长度 24 的一维数组 / sticker 置换上运算.
#
# 运行:
#   uv run cube2/v3.pre.py --verify
import argparse
import heapq
import json
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    FACE_BACK,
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
type Seq = tuple[int, ...]

# ---------- 顶层几何 (v3 自带) ----------
TOP_UP = tuple(_idx(FACE_UP, row, col) for row in range(N) for col in range(N))
TOP_POS = TOP_UP + tuple(
    _idx(face, 0, col)
    for face in (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
    for col in range(N)
)
FIXED_FLAT = tuple(i for i in range(N_FLAT) if i not in frozenset(TOP_POS))
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)

# 阶段视图: 不变的 / 要变的 / 忽略的
LOCKED = FIXED_FLAT
KEY_ORDER = TOP_POS
IGNORE: tuple[int, ...] = ()

# ---------- 常量 ----------
OUT_PATH = Path(__file__).with_name("v3.pre.json")
N_NODES = 3**4  # 3^4 个顶角朝向态
OP_NAMES = tuple(name for name, _ in OPS)
OPS_FACE = tuple(i // 3 for i in range(len(OPS)))
IDENTITY = tuple(range(N_FLAT))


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
    """perm 在 fixed 12 格上的取值, 用于 MITM 拼接匹配."""
    return tuple(perm[i] for i in LOCKED)


def _fixed_requirement(perm: Perm) -> tuple[int, ...]:
    """前置半边 perm 需要的后半边逆签名."""
    inv = inverse_perm(perm)
    return tuple(inv[i] for i in LOCKED)


def _apply_indicator(ind: tuple[int, ...], perm: Perm) -> tuple[int, ...]:
    return tuple(ind[perm[i]] for i in range(N_FLAT))


def enumerate_halves(op_perms, depth: int) -> list[tuple[Seq, Perm]]:
    """枚举长度 1..depth 的半边序列 (相邻不同面)."""
    halves: list[tuple[Seq, Perm]] = []

    def dfs(seq: Seq, perm: Perm, remaining: int) -> None:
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
# 2. 81 个顶层朝向态 + 3 个终端
# ===========================================================================


def _indicator_to_mask(ind: tuple[int, ...]) -> int:
    """把 24 格 U 色指示压成 12 位 mask (bit i 对应 KEY_ORDER[i])."""
    mask = 0
    for i, pos in enumerate(KEY_ORDER):
        if ind[pos]:
            mask |= 1 << i
    return mask


def mask_to_key(mask: int) -> str:
    return "".join("1" if (mask >> i) & 1 else "0" for i in range(len(KEY_ORDER)))


def build_masks() -> dict[int, tuple[int, ...]]:
    """枚举 3^4 个顶角朝向态: 每个顶角 3 种 U 色 sticker 位置."""
    masks: dict[int, tuple[int, ...]] = {}
    for cbits in range(N_NODES):
        ind = [0] * N_FLAT
        twists = cbits
        for tri in TOP_CORNERS:
            v = twists % 3
            twists //= 3
            ind[tri[0] if v == 0 else tri[v]] = 1
        masks[_indicator_to_mask(tuple(ind))] = tuple(ind)
    return masks


def _g0_indicator() -> tuple[int, ...]:
    """G0: 4 个顶角的 U 色 sticker 都在 U 面."""
    ind = [0] * N_FLAT
    for pos in TOP_UP:
        ind[pos] = 1
    return tuple(ind)


def build_terminals() -> list[int]:
    """G0 + 2 个拧角错误态 (角 twist 的 3 个不变量类各一个)."""
    base = list(_g0_indicator())
    terms = [_indicator_to_mask(tuple(base))]

    ubl = TOP_CORNERS[0]
    for v in (1, 2):
        twist = base[:]
        twist[ubl[0]] = 0
        twist[ubl[v]] = 1
        terms.append(_indicator_to_mask(tuple(twist)))
    return terms


def top_mask(flat: bytes) -> str:
    up = face_colors(flat)[FACE_UP]
    if up is None:
        raise ValueError("底层未完成, 无法确定 U 色")
    return "".join("1" if flat[pos] == up else "0" for pos in KEY_ORDER)


def is_top_done(flat: bytes) -> bool:
    up = face_colors(flat)[FACE_UP]
    return up is not None and all(flat[pos] == up for pos in TOP_UP)


# ===========================================================================
# 3. MITM: 长度 <= 2d 的 fixed 保序生成元
# ===========================================================================


def discover_fresh_generators(op_perms, depth: int, processed: set[Perm]) -> dict[Perm, Seq]:
    """
    在给定半边深度下, 找出所有「拼接后 fixed 12 格不动」的新生成元.
    返回 perm -> 操作序列 (每个 perm 取最短序列).
    """
    halves = enumerate_halves(op_perms, depth)
    buckets: dict[tuple[int, ...], list[tuple[Seq, Perm]]] = defaultdict(list)
    for seq, perm in halves:
        buckets[fixed_signature(perm)].append((seq, perm))

    fresh: dict[Perm, Seq] = {}
    # 单步生成元 (U / U2 / U' 只转顶层, 天然固定底层)
    for m in range(len(OPS)):
        perm = op_perms[m][1]
        if perm in processed or not fixes_fixed(perm):
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t: 需要 P_t 在 fixed 上等于 P_s^-1
    for seq_s, perm_s in halves:
        requirement = _fixed_requirement(perm_s)
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = compose_perm(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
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
    discover: Callable[[int, set[Perm]], dict[Perm, Seq]],
    make_transition: Callable[[Perm], tuple[P, dict[T, T]] | None],
    log: Callable[[int, int, int, int, TerminalUnionFind[T]], None],
) -> tuple[list[tuple[Seq, P]], list[dict[T, T]], int, TerminalUnionFind[T]]:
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


# ===========================================================================
# 5. Dijkstra + 查表生成
# ===========================================================================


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


def build_table(masks, g0_mask: int, gens, dist, nxt) -> dict[str, str]:
    """每个 mask 只记录最短路上下一步那一段操作; 运行时逐跳查表."""
    table: dict[str, str] = {}
    for mask in sorted(masks):
        if dist[mask] == 10**9:
            continue
        if mask == g0_mask:
            table[mask_to_key(mask)] = ""
            continue
        _, g = nxt[mask]
        table[mask_to_key(mask)] = " ".join(OP_NAMES[i] for i in gens[g][0])
    return table


# ===========================================================================
# 6. 建图 + 校验 + 导出
# ===========================================================================


def build_mask_graph(masks, op_perms, terminals):
    def discover(depth: int, processed: set[Perm]):
        return discover_fresh_generators(op_perms, depth, processed)

    def make_transition(perm: Perm):
        mp = {m: _indicator_to_mask(_apply_indicator(ind, perm)) for m, ind in masks.items()}
        if len(set(mp.values())) != len(masks):
            raise RuntimeError("生成元在 mask 上不是双射")
        return perm, mp

    def log(depth: int, added: int, fresh_count: int, total_gens: int, uf) -> None:
        print(
            f"[mitm] 半边深度 {depth}: 新增生成元 {added}, 累计 {total_gens}, "
            f"终端连通 {uf.covered}/{uf.total}, 并查集 {uf.merges} 次合并"
        )

    gens, trans, depth, uf = connect_with_union_find(
        masks.keys(), terminals, discover, make_transition, log
    )
    print(f"[connect] 连通性达成于半边深度 {depth} (最大操作跨度 {2 * depth})")
    if uf.covered != uf.total:
        raise RuntimeError(f"仍有节点未连到终端: {uf.covered}/{uf.total}")
    return gens, trans, uf


def build_state_graph(gen_perms: list[Perm]) -> set[bytes]:
    """从完成态出发, 用生成元做 BFS, 得到全部 fixed 合法状态."""
    start = build_solved_flat()
    seen = {start}
    queue = [start]
    head = 0
    while head < len(queue):
        flat = queue[head]
        head += 1
        for perm in gen_perms:
            nxt = apply_flat(flat, perm)
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def verify_table(table: dict[str, str], states: set[bytes], op_perms) -> None:
    """逐跳查表, 同一 mask 的所有 fixed 合法状态都能走到顶面同色."""
    groups: dict[str, list[bytes]] = defaultdict(list)
    for flat in states:
        groups[top_mask(flat)].append(flat)
    missing = set(groups) - set(table)
    if missing:
        raise RuntimeError(f"有 {len(missing)} 个 mask 不在表中")
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}
    for key, flats in groups.items():
        for flat in flats:
            cur = flat
            cur_key = key
            guard = 0
            while table[cur_key]:
                for name in table[cur_key].split():
                    cur = apply_flat(cur, op_perms[name_to_idx[name]][1])
                cur_key = top_mask(cur)
                guard += 1
                if guard > 1000:
                    raise RuntimeError("逐跳查表次数异常")
            if not is_top_done(cur):
                raise RuntimeError(f"mask {key} 的逐跳 ops 无法解出组内全部状态")
    print(f"[verify] {len(groups)} 个 mask, {len(states)} 个状态全部通过")


def export(table: dict[str, str], out_path: Path) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    out_path.write_text(data, encoding="utf-8")
    print(f"[export] {out_path}: {len(table)} entries, {out_path.stat().st_size:,} bytes")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="预计算 v3 顶面同色查表")
    parser.add_argument("--verify", action="store_true", help="校验 fixed 合法状态 (默认关闭)")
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

    masks = build_masks()
    if len(masks) != N_NODES:
        raise RuntimeError(f"顶层朝向态数量 {len(masks)} != {N_NODES}")
    print(f"[masks] 顶层朝向态 = {len(masks)}")

    terminals = build_terminals()
    if len(set(terminals)) != 3 or not all(t in masks for t in terminals):
        raise RuntimeError("终端构造失败")
    print("[terminals] G0 + 2 个拧角错误态已生成")
    lap("setup")

    gens, trans, _uf = build_mask_graph(masks, op_perms, terminals)
    lap("search+graph")

    g0_mask = terminals[0]
    dist, nxt = dijkstra_to_goal(masks, g0_mask, gens, trans)
    reachable = sum(1 for m in masks if dist[m] < 10**9)
    print(f"[dijkstra] G0 连通类节点 = {reachable}")
    lap("dijkstra")

    table = build_table(masks, g0_mask, gens, dist, nxt)
    lap("table")

    if args.verify:
        gen_perms = [perm for _, perm in gens]
        states = build_state_graph(gen_perms)
        print(f"[graph] fixed 合法状态 = {len(states)}")
        lap("state_graph")
        verify_table(table, states, op_perms)
        lap("verify")

    export(table, OUT_PATH)
    lap("export")
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
