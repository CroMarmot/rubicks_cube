# v3.pre.py
#
# 预计算第二层 (F2L 中层 4 棱) 的查表数据.
#
# 起点: v2 结果 (底层 + 底面完成, progress=8).
# 状态: 第二层已正确棱数 0 / 1 / 2(邻) / 2(对) / 3, 共 5 张表.
# 每张表只做最小目标: 保持底层 + 已正确的棱, 再多对 1 个.
#
# 跟踪:
#   只保留「已正确的第二层棱」和「当前目标棱」的颜色, 其余 sticker 涂黑.
#   目标棱可能在 4 个顶层棱位或 4 个中层棱位, 共 8 位 x 2 翻转.
#
# 生成元:
#   - 底层 21 格逐格不动
#   - 已正确的第二层棱逐格不动 (表 1/2/3)
#
# 框架: MITM 发现生成元 -> 并查集连通性 (所有状态连到 G0 即停止加深)
#       -> 从 G0 反向 Dijkstra -> 输出每个状态的 ops.
#
# 5 张表的钦定布局 (运行时可整体旋转映射到其它目标):
#   state0     : target=FL, correct=[]
#   state1     : target=FL, correct=[FR]
#   state2_adj : target=BL, correct=[FR, RB]
#   state2_opp : target=RB, correct=[FR, BL]
#   state3     : target=FL, correct=[FR, RB, BL]
#
# key: 16 位, 顺序 UB(U,side), UL, UF, UR, FL, FR, RB, BL;
#      颜色 0..5, 未跟踪的位置为 6.
#
# 运行:
#   uv run v3.pre.py
import heapq
import json
import time
from collections import defaultdict
from pathlib import Path

from config import (
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from utils import OPS, OPS_FACE, flatten, precompute_ops

# ---------- 常量 ----------
OP_NAMES = tuple(name for name, _ in OPS)
OUT_PATH = "v3.pre.json"
IDENTITY = tuple(range(54))
BLANK = 6

SIDE_FACES = (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)


def _sticker(face: int, row: int, col: int) -> int:
    return face * 9 + row * 3 + col


# 8 条棱: (名字, 位置 1, 位置 2)
# 顶层棱: U sticker + 侧面 row0 sticker
# 中层棱: 两个侧面 row1 sticker
EDGE_GROUPS = (
    ("UB", _sticker(FACE_UP, 0, 1), _sticker(FACE_BACK, 0, 1)),
    ("UL", _sticker(FACE_UP, 1, 0), _sticker(FACE_LEFT, 0, 1)),
    ("UF", _sticker(FACE_UP, 2, 1), _sticker(FACE_FRONT, 0, 1)),
    ("UR", _sticker(FACE_UP, 1, 2), _sticker(FACE_RIGHT, 0, 1)),
    ("FL", _sticker(FACE_LEFT, 1, 2), _sticker(FACE_FRONT, 1, 0)),
    ("FR", _sticker(FACE_FRONT, 1, 2), _sticker(FACE_RIGHT, 1, 0)),
    ("RB", _sticker(FACE_RIGHT, 1, 2), _sticker(FACE_BACK, 1, 0)),
    ("BL", _sticker(FACE_BACK, 1, 2), _sticker(FACE_LEFT, 1, 0)),
)
NAME_TO_GROUP = {name: i for i, (name, _, _) in enumerate(EDGE_GROUPS)}
KEY_POS = tuple(p for _, a, b in EDGE_GROUPS for p in (a, b))
KEY_INDEX = {pos: i for i, pos in enumerate(KEY_POS)}

# 底层 21 格: D 面 9 格 + 侧面 row2 12 格
BOTTOM_FLAT = tuple(_sticker(FACE_DOWN, i, j) for i in range(3) for j in range(3)) + tuple(
    _sticker(f, 2, j) for f in SIDE_FACES for j in range(3)
)

# 搜索使用的单步转: 排除 D (D 会直接破坏底层)
SEARCH_MOVES = tuple(i for i in range(len(OPS)) if OPS_FACE[i] != 1)

# 5 张表: (名字, 目标棱, 已正确棱)
TABLES = (
    ("state0", "FL", ()),
    ("state1", "FL", ("FR",)),
    ("state2_adj", "BL", ("FR", "RB")),
    ("state2_opp", "RB", ("FR", "BL")),
    ("state3", "FL", ("FR", "RB", "BL")),
)


# ---------- 基础工具 ----------
def build_solved_cube():
    return [[[f for _ in range(3)] for _ in range(3)] for f in range(6)]


def _compose(p: tuple[int, ...], q: tuple[int, ...]) -> tuple[int, ...]:
    """先应用 p 再应用 q: new[i] = old[p[q[i]]]"""
    return tuple(p[q[i]] for i in range(54))


def _inverse(p: tuple[int, ...]) -> tuple[int, ...]:
    q = [0] * 54
    for i, v in enumerate(p):
        q[v] = i
    return tuple(q)


def _fixed_signature(perm: tuple[int, ...], fixed: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(perm[i] for i in fixed)


def home_colors(flat: list[int]) -> tuple[tuple[int, int], ...]:
    return tuple((flat[a], flat[b]) for _, a, b in EDGE_GROUPS)


# ---------- MITM: 底层 + 已正确棱不动 ----------
def enumerate_halves(op_perms, depth: int) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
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


def discover_generators(op_perms, depth: int, processed: set, fixed: tuple[int, ...]) -> dict:
    """发现固定 fixed 位置逐格不动的新生成元."""
    halves = enumerate_halves(op_perms, depth)
    buckets: dict[tuple, list] = defaultdict(list)
    for seq, perm in halves:
        buckets[_fixed_signature(perm, fixed)].append((seq, perm))

    fresh: dict[tuple[int, ...], tuple[int, ...]] = {}
    for m in SEARCH_MOVES:
        perm = op_perms[m][1]
        if perm in processed or _fixed_signature(perm, fixed) != tuple(fixed):
            continue
        fresh[perm] = (m,)

    for seq_s, perm_s in halves:
        inv_s = _inverse(perm_s)
        requirement = tuple(inv_s[i] for i in fixed)
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = _compose(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
                continue
            if _fixed_signature(perm, fixed) != tuple(fixed):
                continue
            seq = seq_s + seq_t
            old = fresh.get(perm)
            if old is None or (len(seq), seq) < (len(old), old):
                fresh[perm] = seq
    return fresh


# ---------- 节点: 目标棱的 8 个棱位 x 2 翻转 ----------
def build_nodes(
    target: int, correct: tuple[int, ...], home: tuple[tuple[int, int], ...]
) -> dict[str, tuple[int, int]]:
    nodes: dict[str, tuple[int, int]] = {}
    for slot in range(8):
        if slot in correct:
            continue
        for flipped in (0, 1):
            vals = [str(BLANK)] * 16
            for cg in correct:
                a, b = EDGE_GROUPS[cg][1], EDGE_GROUPS[cg][2]
                ca, cb = home[cg]
                vals[KEY_INDEX[a]] = str(ca)
                vals[KEY_INDEX[b]] = str(cb)
            a, b = EDGE_GROUPS[slot][1], EDGE_GROUPS[slot][2]
            ca, cb = home[target]
            if flipped:
                ca, cb = cb, ca
            vals[KEY_INDEX[a]] = str(ca)
            vals[KEY_INDEX[b]] = str(cb)
            nodes["".join(vals)] = (slot, flipped)
    return nodes


def g0_key(target: int, correct: tuple[int, ...], home: tuple[tuple[int, int], ...]) -> str:
    vals = [str(BLANK)] * 16
    for cg in correct:
        a, b = EDGE_GROUPS[cg][1], EDGE_GROUPS[cg][2]
        ca, cb = home[cg]
        vals[KEY_INDEX[a]] = str(ca)
        vals[KEY_INDEX[b]] = str(cb)
    a, b = EDGE_GROUPS[target][1], EDGE_GROUPS[target][2]
    ca, cb = home[target]
    vals[KEY_INDEX[a]] = str(ca)
    vals[KEY_INDEX[b]] = str(cb)
    return "".join(vals)


def key_perm(perm: tuple[int, ...]) -> tuple[int, ...] | None:
    """生成元在 16 个被跟踪 sticker 上的位置置换."""
    try:
        return tuple(KEY_INDEX[perm[p]] for p in KEY_POS)
    except KeyError:
        return None


def move_key(key: str, t: tuple[int, ...]) -> str:
    """按生成元的位置置换 t 移动 key: new[i] = old[t[i]]."""
    return "".join(key[t[i]] for i in range(16))


# ---------- 并查集 ----------
class UnionFind:
    def __init__(self, nodes, terminals) -> None:
        self.parent = {m: m for m in nodes}
        self.size = {m: 1 for m in nodes}
        self.term = {m: 0 for m in nodes}
        for t in terminals:
            if t in self.term:
                self.term[t] = 1
        self.covered = sum(1 for t in terminals if t in self.term)
        self.total = len(self.parent)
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


# ---------- 建图 + 连通性 ----------
def build_graph(nodes: dict, g0: str, op_perms, fixed: tuple[int, ...]):
    node_set = frozenset(nodes)
    uf = UnionFind(nodes.keys(), [g0])
    gens: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    trans: list[dict[str, str]] = []
    processed: set[tuple[int, ...]] = set()
    depth = 0

    # 不设固定最大深度: 由并查集连通性决定何时停止加深
    while not uf.terminated:
        depth += 1
        fresh = discover_generators(op_perms, depth, processed, fixed)
        ordered = sorted(fresh.items(), key=lambda kv: (len(kv[1]), kv[1]))
        used = 0
        for perm, seq in ordered:
            t = key_perm(perm)
            if t is None:
                continue
            mp = {k: move_key(k, t) for k in nodes}
            if not set(mp.values()) <= node_set:
                continue
            gens.append((seq, t))
            trans.append(mp)
            processed.add(perm)
            used += 1
            for a, b in mp.items():
                uf.union(a, b)
        print(f"  [mitm] 深度 {depth}: 新生成元 {used}/{len(fresh)}, 连通 {uf.covered}/{uf.total}")

    return gens, trans, depth


# ---------- Dijkstra + 表 ----------
def dijkstra(nodes, g0: str, gens, trans):
    inv = [{b: a for a, b in mp.items()} for mp in trans]
    inf = 10**9
    dist = {k: inf for k in nodes}
    nxt: dict[str, tuple[str, int]] = {}
    dist[g0] = 0
    heap = [(0, g0)]
    while heap:
        d, k = heapq.heappop(heap)
        if d != dist[k]:
            continue
        for gi, (seq, _t) in enumerate(gens):
            prev = inv[gi][k]
            nd = d + len(seq)
            if nd < dist[prev]:
                dist[prev] = nd
                nxt[prev] = (k, gi)
                heapq.heappush(heap, (nd, prev))
    return dist, nxt


def build_table(nodes, g0: str, gens, trans, dist, nxt) -> dict[str, str]:
    table: dict[str, str] = {}
    inf = 10**9
    for k in nodes:
        if dist[k] == inf:
            continue
        path: list[int] = []
        cur = k
        while cur != g0:
            nk, gi = nxt[cur]
            path.append(gi)
            cur = nk
        # 用生成元转移校验: 从 key 出发应正好到达 G0
        cur = k
        for gi in path:
            cur = trans[gi][cur]
        if cur != g0:
            raise RuntimeError(f"{k} 的 ops 未能到达 G0")
        ops: list[int] = []
        for gi in path:
            ops.extend(gens[gi][0])
        table[k] = " ".join(OP_NAMES[i] for i in ops)
    return table


# ---------- 导出 ----------
def export(result: dict, out_path: str) -> None:
    data = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    Path(out_path).write_text(data, encoding="utf-8")
    print(
        f"\n[export] {out_path}: {sum(len(v['map']) for v in result.values())} entries, "
        f"{Path(out_path).stat().st_size:,} bytes"
    )


def main() -> None:
    t0 = time.perf_counter()
    op_perms = precompute_ops(3)
    home = home_colors(flatten(build_solved_cube()))
    result: dict[str, dict] = {}

    for name, target_name, correct_names in TABLES:
        target = NAME_TO_GROUP[target_name]
        correct = tuple(NAME_TO_GROUP[c] for c in correct_names)
        fixed = BOTTOM_FLAT + tuple(p for cg in correct for p in EDGE_GROUPS[cg][1:])
        nodes = build_nodes(target, correct, home)
        g0 = g0_key(target, correct, home)
        if g0 not in nodes:
            raise RuntimeError(f"{name}: G0 不在状态集合中")

        print(f"\n[{name}] target={target_name}, correct={correct_names}, 状态={len(nodes)}")
        gens, trans, depth = build_graph(nodes, g0, op_perms, fixed)
        dist, nxt = dijkstra(nodes, g0, gens, trans)
        table = build_table(nodes, g0, gens, trans, dist, nxt)
        far = max(d for d in dist.values() if d < 10**9)
        print(
            f"[{name}] 深度 {depth}, 生成元 {len(gens)}, 表项 {len(table)}/{len(nodes)}, "
            f"最远 {far} 步"
        )
        result[name] = {
            "target": target_name,
            "correct": list(correct_names),
            "map": table,
        }

    export(result, OUT_PATH)
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
