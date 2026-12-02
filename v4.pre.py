# v4.pre.py
#
# 预计算「顶面全黄」查表 (无任何硬编码公式).
#
# 目标:
#   U 面 9 格全部为黄色. 顶层一圈 / 顶层置换不要求正确.
#
# 算法 (1296 个顶层朝向态 + 6 个终端 + MITM + 并查集):
#   节点: 1296 个顶层朝向态 = 2^4 棱翻转 × 3^4 角 twist 的黄色位置模式.
#   终端: G0 以及由 G0 翻转/扭转得到的 5 个错误态 (6 个不变量类各一个).
#   1. 半边: 枚举长度 <= 3 的操作序列 (排除 D, 且相邻不同面).
#   2. MITM: 两段半边 s、t 拼接后若 33 个 F2L sticker 逐格不动, 则 s+t
#      就是一条合法顶层生成元 (跨度 <= 6). 只需匹配 F2L 签名, 不必穷举
#      5.4M 条长度 6 序列.
#   3. 每条生成元在 1296 个节点上诱导 mask 转移, 作为有向边.
#   4. 并查集维护连通性; 每个集合记录「包含的终端数」, 只在合并两个
#      集合时更新「已连到终端的节点数」并检查终止条件.
#   5. 终止条件: 1296 个节点都至少与一个终端连通. 半边深度从 1 开始逐级
#      增加, 直到连通性满足才停止搜索 (不设固定的最大深度).
#   6. 从 G0 做 Dijkstra, 生成 mask -> ops 表 (仅 G0 所在类 216 个).
#
# 运行:
#   uv run v4.pre.py
import heapq
import json
import time
from collections import defaultdict
from pathlib import Path

from config import CUBE, FACE_BACK, FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_UP, YELLOW
from utils import OPS, OPS_FACE, apply_perm, flatten, precompute_ops, unflatten

# ---------- 常量 ----------
SIDE_FACES = (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
OP_NAMES = tuple(name for name, _ in OPS)
OUT_PATH = "v4.pre.json"
IDENTITY = tuple(range(54))
N_NODES = 1296  # 2^4 棱翻转 × 3^4 角 twist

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


def top_mask(cube: CUBE) -> str:
    """顶层 21 格: 与顶面中心颜色一致 -> 1, 其它 (black) -> 0 (与 v4.py 完全一致)"""
    center = cube[FACE_UP][1][1]
    vals = ["1" if cube[FACE_UP][r][c] == center else "0" for r in range(3) for c in range(3)]
    for f in SIDE_FACES:
        vals.extend("1" if cube[f][0][c] == center else "0" for c in range(3))
    return "".join(vals)


def is_top_yellow(cube: CUBE) -> bool:
    return all(cube[FACE_UP][r][c] == YELLOW for r in range(3) for c in range(3))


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
    """perm 在 F2L 33 格上的取值, 用于 MITM 拼接匹配."""
    return tuple(perm[i] for i in F2L_FLAT)


def _f2l_requirement(perm: tuple[int, ...]) -> tuple[int, ...]:
    """前置半边 perm 需要的后半边逆签名."""
    inv = _inverse(perm)
    return tuple(inv[i] for i in F2L_FLAT)


def _apply_indicator(ind: tuple[int, ...], perm: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(ind[perm[i]] for i in range(54))


# ===========================================================================
# 2. 1296 个顶层朝向态 + 6 个终端
# ===========================================================================


def _indicator_to_mask(ind: tuple[int, ...]) -> int:
    """把 54 格黄色指示压成 21 位 mask (bit i 对应 TOP_POS[i])"""
    mask = 0
    for pos in TOP_POS:
        if ind[pos]:
            mask |= 1 << TOP_INDEX[pos]
    return mask


def mask_to_key(mask: int) -> str:
    """21 位 mask -> 0/1 字符串 (与顶面中心一致=1, black=0)"""
    return "".join("1" if (mask >> i) & 1 else "0" for i in range(len(TOP_POS)))


def build_masks() -> dict[int, tuple[int, ...]]:
    """枚举 1296 个顶层朝向态: 4 棱各 2 种 + 4 角各 3 种黄色位置."""
    masks: dict[int, tuple[int, ...]] = {}
    for ebits in range(1 << 4):
        for cbits in range(3**4):
            ind = [0] * 54
            ind[4] = 1  # U 面中心恒为黄色
            for k, (up_pos, side_pos) in enumerate(TOP_EDGES):
                ind[up_pos if (ebits >> k) & 1 else side_pos] = 1
            twists = cbits
            for tri in TOP_CORNERS:
                v = twists % 3
                twists //= 3
                ind[tri[0] if v == 0 else tri[v]] = 1
            masks[_indicator_to_mask(tuple(ind))] = tuple(ind)
    return masks


def _g0_indicator() -> tuple[int, ...]:
    """G0 的黄色指示: U 面 9 格黄, 其余非黄."""
    ind = [0] * 54
    for pos in range(9):
        ind[pos] = 1
    return tuple(ind)


def build_terminals() -> list[int]:
    """
    G0 + 5 个由 G0 翻转/扭转得到的错误态.
    它们分别落在 6 个不变量类 (棱翻转奇偶, 角 twist 和) 中.
    """
    base = list(_g0_indicator())
    terms = [_indicator_to_mask(tuple(base))]

    # 翻转 UB 棱: 黄色从 U 面移到 B 面
    flip = base[:]
    ub_up, ub_side = TOP_EDGES[0]
    flip[ub_up] = 0
    flip[ub_side] = 1
    terms.append(_indicator_to_mask(tuple(flip)))

    # 扭转 UBL 角 (+1 / +2); 以及同时翻转 UB 棱
    ubl = TOP_CORNERS[0]
    for v in (1, 2):
        twist = base[:]
        twist[ubl[0]] = 0
        twist[ubl[v]] = 1
        terms.append(_indicator_to_mask(tuple(twist)))

        both = flip[:]
        both[ubl[0]] = 0
        both[ubl[v]] = 1
        terms.append(_indicator_to_mask(tuple(both)))

    return terms


# ===========================================================================
# 3. MITM: 长度 <= 6 的 F2L 保序生成元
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


def discover_fresh_generators(op_perms, depth: int, processed: set) -> dict:
    """
    在给定半边深度下, 找出所有「拼接后 F2L 33 格不动」的新生成元.
    返回 perm -> 操作序列 (每个 perm 取最短序列).
    """
    halves = enumerate_halves(op_perms, depth)
    buckets: dict[tuple[int, ...], list] = defaultdict(list)
    for seq, perm in halves:
        buckets[_f2l_signature(perm)].append((seq, perm))

    fresh: dict[tuple[int, ...], tuple[int, ...]] = {}
    # 单步生成元 (U / U2 / U')
    for m in SEARCH_MOVES:
        perm = op_perms[m][1]
        if perm in processed or not _fixes_f2l(perm):
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t: 需要 P_t 在 F2L 上等于 P_s^-1
    for seq_s, perm_s in halves:
        requirement = _f2l_requirement(perm_s)
        for seq_t, perm_t in buckets.get(requirement, ()):
            perm = _compose(perm_s, perm_t)
            if perm == IDENTITY or perm in processed:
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

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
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
        # 终止条件只在合并两个集合时检查
        if not self.terminated and self.covered >= self.total:
            self.terminated = True
        return True


# ===========================================================================
# 5. 建图 + 逐级加深 + 终止
# ===========================================================================


def build_mask_graph(masks, op_perms, terminals) -> tuple[list, list, UnionFind]:
    uf = UnionFind(masks.keys(), terminals)
    gens: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    trans: list[dict[int, int]] = []
    processed: set[tuple[int, ...]] = set()
    depth = 0

    # 不设固定最大深度: 由并查集的连通性 (1296 个节点都连到终端) 决定何时停止
    while not uf.terminated:
        depth += 1
        fresh = discover_fresh_generators(op_perms, depth, processed)
        ordered = sorted(fresh.items(), key=lambda kv: (len(kv[1]), kv[1]))
        for perm, seq in ordered:
            mp = {m: _indicator_to_mask(_apply_indicator(ind, perm)) for m, ind in masks.items()}
            if len(set(mp.values())) != len(masks):
                raise RuntimeError("生成元在 mask 上不是双射")
            gens.append((seq, perm))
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


def dijkstra_from_g0(masks, g0_mask: int, gens, trans) -> tuple[dict, dict]:
    """从 G0 出发在反向边上做 Dijkstra: dist[mask] = 走到 G0 的最少步数."""
    inv_trans = [{b: a for a, b in mp.items()} for mp in trans]
    inf = 10**9
    dist = {m: inf for m in masks}
    nxt: dict[int, tuple[int, int]] = {}
    dist[g0_mask] = 0
    heap = [(0, g0_mask)]
    while heap:
        d, mask = heapq.heappop(heap)
        if d != dist[mask]:
            continue
        for g, (seq, _) in enumerate(gens):
            prev = inv_trans[g][mask]
            nd = d + len(seq)
            if nd < dist[prev]:
                dist[prev] = nd
                nxt[prev] = (mask, g)
                heapq.heappush(heap, (nd, prev))
    return dist, nxt


def build_table(masks, g0_mask: int, gens, dist, nxt) -> dict[str, str]:
    table: dict[str, str] = {}
    for mask in sorted(masks):
        if dist[mask] == 10**9:
            continue
        ops: list[int] = []
        cur = mask
        guard = 0
        while cur != g0_mask:
            nxt_mask, g = nxt[cur]
            ops.extend(gens[g][0])
            cur = nxt_mask
            guard += 1
            if guard > 1000:
                raise RuntimeError("回溯步数异常")
        table[mask_to_key(mask)] = " ".join(OP_NAMES[i] for i in ops)
    return table


def build_state_graph(g0k: tuple[int, ...], gen_perms) -> set[tuple[int, ...]]:
    """从 G0 出发, 用生成元做 BFS, 得到全部 F2L 合法状态 (20736)."""
    seen = {g0k}
    queue = [g0k]
    head = 0
    while head < len(queue):
        fk = queue[head]
        head += 1
        state = unflatten(list(fk))
        for perm in gen_perms:
            nk = tuple(flatten(apply_perm(state, perm)))
            if nk not in seen:
                seen.add(nk)
                queue.append(nk)
    return seen


def verify_table(table: dict[str, str], states: set, op_perms) -> None:
    """校验: 同一 mask 的所有状态都能被同一段 ops 解到顶面全黄."""
    groups: dict[str, list] = defaultdict(list)
    for fk in states:
        groups[top_mask(unflatten(list(fk)))].append(fk)
    missing = set(groups) - set(table)
    if missing:
        raise RuntimeError(f"有 {len(missing)} 个 mask 不在表中")
    name_to_idx = {name: i for i, (name, _) in enumerate(OPS)}
    for key, fks in groups.items():
        op_idxs = [name_to_idx[name] for name in table[key].split()]
        for fk in fks:
            cube = unflatten(list(fk))
            for op_idx in op_idxs:
                cube = apply_perm(cube, op_perms[op_idx][1])
            if not is_top_yellow(cube):
                raise RuntimeError(f"mask {key} 的 ops 无法解出组内全部状态")
    print(f"[verify] {len(groups)} 个 mask, {len(states)} 个状态全部通过")


def export(table: dict[str, str], out_path: str) -> None:
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    Path(out_path).write_text(data, encoding="utf-8")
    size = Path(out_path).stat().st_size
    print(f"[export] {out_path}: {len(table)} entries, {size:,} bytes")


def main() -> None:
    t0 = time.perf_counter()
    op_perms = precompute_ops(3)

    masks = build_masks()
    if len(masks) != N_NODES:
        raise RuntimeError(f"顶层朝向态数量 {len(masks)} != {N_NODES}")
    print(f"[masks] 顶层朝向态 = {len(masks)}")

    terminals = build_terminals()
    if len(set(terminals)) != 6 or not all(t in masks for t in terminals):
        raise RuntimeError("终端构造失败")
    print("[terminals] G0 + 5 个错误态已生成")

    gens, trans, _uf = build_mask_graph(masks, op_perms, terminals)

    g0_mask = terminals[0]
    dist, nxt = dijkstra_from_g0(masks, g0_mask, gens, trans)
    reachable = sum(1 for m in masks if dist[m] < 10**9)
    print(f"[dijkstra] G0 连通类节点 = {reachable}")

    table = build_table(masks, g0_mask, gens, dist, nxt)

    gen_perms = [perm for _, perm in gens]
    states = build_state_graph(tuple(flatten(build_solved_cube())), gen_perms)
    print(f"[graph] F2L 合法状态 = {len(states)}")
    verify_table(table, states, op_perms)

    export(table, OUT_PATH)
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
