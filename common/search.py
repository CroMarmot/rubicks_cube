# common/search.py
"""通用 MITM 搜索工具.

只处理内存对象, 不做文件读写 / JSON / 渲染.

输入约定:
    - locked: 生成元必须逐格不动的位置.
    - states: key -> State(sample, goal, accept). sample 是某个真实 flat
      代表态, 必须满足 key_of(sample) == key; 所有 sample 在 locked 上的
      取值必须相同.
    - moves: name + perm, perm 是完整 flat 的 sticker 置换.
    - key_of: flat -> key, 搜索侧和运行侧共用.
    - can_follow: 可选, 控制连续操作; 默认同一面不连续.

输出:
    - SearchResult.table: key -> 下一段操作名.
    - SearchResult.report: 覆盖 / 生成元 / 深度 / 表项等摘要.
    - SearchResult.generator_perms: 发现的生成元置换, 供调用者额外校验.
"""

from __future__ import annotations

import heapq
import time
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable

from pydantic import BaseModel, ConfigDict

type Perm = tuple[int, ...]
type Seq = tuple[int, ...]

INF = 10**9


class Move(BaseModel):
    """一次可执行操作: 名称 + 完整 flat 的 sticker 置换."""

    model_config = ConfigDict(frozen=True)

    name: str
    perm: Perm


class State(BaseModel):
    """搜索节点.

    sample: 满足 key_of(sample) == key 的真实 flat 代表态.
    goal: 是否为最终目标态.
    accept: 是否作为并查集覆盖的终端 (goal 必须同时为 accept).
    """

    model_config = ConfigDict(frozen=True)

    sample: bytes
    goal: bool = False
    accept: bool = False


class Problem(BaseModel):
    """一次搜索 / 运行所需的输入.

    n: 阶数, flat 长度为 6*n*n.
    locked: 生成元必须逐格不动的位置.
    states: key -> State.
    moves: 可用操作.
    key_of: flat -> key 的投影函数.
    can_follow: 可选, 自定义连续操作约束; 默认同一面不连续.
    max_half_depth: MITM 半边深度上限.
    timeout_s: 搜索超时秒数.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    n: int
    locked: tuple[int, ...]
    states: dict[str, State]
    moves: tuple[Move, ...]
    key_of: Callable[[bytes], str]
    can_follow: Callable[[str, str], bool] | None = None
    max_half_depth: int | None = None
    timeout_s: float | None = None


class DepthReport(BaseModel):
    """MITM 单个半边深度的覆盖摘要."""

    model_config = ConfigDict(frozen=True)

    depth: int
    added: int
    fresh: int
    rejected: int
    covered: int
    total: int


class SearchReport(BaseModel):
    """搜索摘要: 状态 / 生成元 / 深度 / 表项 / 不可达 key."""

    model_config = ConfigDict(frozen=True)

    state_count: int
    goal_count: int
    accept_count: int
    generators: int
    rejected_generators: int
    half_depth: int
    entries: int
    max_cost: int
    unreachable: tuple[str, ...]
    elapsed_s: float
    trace: tuple[DepthReport, ...]


class SearchResult(BaseModel):
    """搜索结果: 查表、生成元置换与摘要."""

    model_config = ConfigDict(frozen=True)

    table: dict[str, tuple[str, ...]]
    generator_perms: tuple[Perm, ...]
    report: SearchReport


class VerifyReport(BaseModel):
    """查表校验结果: 表项数、通过数、失败 key、最大跳数."""

    model_config = ConfigDict(frozen=True)

    entries: int
    passed: int
    failed: tuple[str, ...]
    max_hops: int


class RunResult(BaseModel):
    """运行时应用结果: 状态轨迹、操作名、段数、起止 key."""

    model_config = ConfigDict(frozen=True)

    states: tuple[bytes, ...]
    ops: tuple[str, ...]
    segments: int
    start_key: str
    end_key: str


# ===========================================================================
# 基础工具
# ===========================================================================


def apply_flat(flat: bytes, perm: Perm) -> bytes:
    """按 sticker 置换重排 flat.

    Args:
        flat: 原始状态.
        perm: 完整 flat 置换, 满足 new[i] = old[perm[i]].

    Returns:
        重排后的状态.
    """
    return bytes(flat[i] for i in perm)


def compose_perm(p: Perm, q: Perm) -> Perm:
    """先应用 p 再应用 q: new[i] = old[p[q[i]]]"""
    return tuple(p[q[i]] for i in range(len(p)))


def inverse_perm(p: Perm) -> Perm:
    """求置换的逆.

    Args:
        p: 完整 flat 置换.

    Returns:
        满足 inverse_perm(p)[p[i]] == i 的逆置换.
    """
    q = [0] * len(p)
    for i, v in enumerate(p):
        q[v] = i
    return tuple(q)


def _can_follow(problem: Problem, prev_name: str | None, next_name: str) -> bool:
    """判断两个连续操作是否允许; 默认禁止同一面连续."""
    if prev_name is None:
        return True
    if problem.can_follow is not None:
        return problem.can_follow(prev_name, next_name)
    return prev_name[0] != next_name[0]


def _signature(problem: Problem, perm: Perm) -> tuple[int, ...]:
    """生成元在 locked 位置上的像, 用于 MITM 半边拼接."""
    return tuple(perm[i] for i in problem.locked)


def _requirement(problem: Problem, perm: Perm) -> tuple[int, ...]:
    """与当前半边拼接后 locked 不动的逆像签名."""
    inv = inverse_perm(perm)
    return tuple(inv[i] for i in problem.locked)


def _identity_signature(problem: Problem) -> tuple[int, ...]:
    """locked 位置逐格不动的目标签名."""
    return tuple(problem.locked)


def _enumerate_halves(problem: Problem, depth: int) -> list[tuple[Seq, Perm]]:
    """枚举长度 1..depth 的半边序列."""
    halves: list[tuple[Seq, Perm]] = []

    def dfs(seq: Seq, perm: Perm, remaining: int) -> None:
        halves.append((seq, perm))
        if remaining == 0:
            return
        prev_name = problem.moves[seq[-1]].name
        for m, move in enumerate(problem.moves):
            if not _can_follow(problem, prev_name, move.name):
                continue
            dfs(seq + (m,), compose_perm(perm, move.perm), remaining - 1)

    for m, move in enumerate(problem.moves):
        dfs((m,), move.perm, depth - 1)
    return halves


def _discover(
    problem: Problem,
    depth: int,
    processed: set[Perm],
    rejected: set[Perm],
) -> dict[Perm, Seq]:
    """找出长度 <= 2*depth、locked 逐格不动的新生成元."""
    halves = _enumerate_halves(problem, depth)
    buckets: dict[tuple[int, ...], list[tuple[Seq, Perm]]] = defaultdict(list)
    for seq, perm in halves:
        buckets[_signature(problem, perm)].append((seq, perm))

    fresh: dict[Perm, Seq] = {}
    target = _identity_signature(problem)

    # 单步生成元
    for m, move in enumerate(problem.moves):
        perm = move.perm
        if perm in processed or perm in rejected:
            continue
        if _signature(problem, perm) != target:
            continue
        fresh[perm] = (m,)

    # 半边 s + 半边 t
    for seq_s, perm_s in halves:
        need = _requirement(problem, perm_s)
        for seq_t, perm_t in buckets.get(need, ()):
            perm = compose_perm(perm_s, perm_t)
            if perm == tuple(range(len(perm))):
                continue
            if perm in processed or perm in rejected:
                continue
            seq = seq_s + seq_t
            old = fresh.get(perm)
            if old is None or (len(seq), seq) < (len(old), old):
                fresh[perm] = seq
    return fresh


def _make_transition(problem: Problem, perm: Perm) -> dict[str, str] | None:
    """生成元在 states 上的转移; 不在 states 内或非双射则返回 None."""
    mp: dict[str, str] = {}
    for key, state in problem.states.items():
        new_key = problem.key_of(apply_flat(state.sample, perm))
        if new_key not in problem.states:
            return None
        mp[key] = new_key
    if len(set(mp.values())) != len(problem.states):
        return None
    return mp


# ===========================================================================
# 并查集
# ===========================================================================


class _UnionFind[T: Hashable]:
    """每个集合记录包含的终端数, 只在合并时更新覆盖进度."""

    def __init__(self, nodes: Iterable[T], terminals: Iterable[T]) -> None:
        """初始化并查集, 记录每个集合的终端数和总覆盖进度."""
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
        """查找根节点, 并做路径压缩."""
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: T, b: T) -> bool:
        """按大小合并两个集合, 返回是否真的发生合并."""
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
# 校验 + 搜索
# ===========================================================================


def _validate(problem: Problem) -> None:
    """检查 Problem 的置换、状态投影、goal/accept 与深度约束.

    Raises:
        ValueError: 输入不合法.
    """
    flat_len = 6 * problem.n * problem.n
    if not problem.states:
        raise ValueError("states 不能为空")
    if not problem.moves:
        raise ValueError("moves 不能为空")

    names = [m.name for m in problem.moves]
    if len(set(names)) != len(names):
        raise ValueError("move name 必须唯一")

    for move in problem.moves:
        if len(move.perm) != flat_len or sorted(move.perm) != list(range(flat_len)):
            raise ValueError(f"move {move.name} 的 perm 不是完整 flat 置换")

    for i in problem.locked:
        if not (0 <= i < flat_len):
            raise ValueError(f"locked 下标越界: {i}")

    base = next(iter(problem.states.values())).sample
    if len(base) != flat_len:
        raise ValueError("state.sample 长度与 n 不匹配")

    for key, state in problem.states.items():
        if len(state.sample) != flat_len:
            raise ValueError(f"state {key} 的 sample 长度与 n 不匹配")
        if problem.key_of(state.sample) != key:
            raise ValueError(f"state {key} 的 sample 投影结果不是自身")
        if any(state.sample[i] != base[i] for i in problem.locked):
            raise ValueError(f"state {key} 与其它状态的 locked 取值不一致")

    goals = [k for k, s in problem.states.items() if s.goal]
    if not goals:
        raise ValueError("至少需要一个 goal 状态")
    if not any(s.accept for s in problem.states.values()):
        raise ValueError("至少需要一个 accept 状态")
    for key in goals:
        if not problem.states[key].accept:
            raise ValueError(f"goal 状态 {key} 必须同时是 accept")

    if problem.max_half_depth is not None and problem.max_half_depth < 1:
        raise ValueError("max_half_depth 必须 >= 1")


def _dijkstra(
    problem: Problem,
    goals: list[str],
    accepted: list[tuple[Perm, Seq, dict[str, str]]],
) -> tuple[dict[str, int], dict[str, tuple[str, int]]]:
    """从多个 goal 反向 Dijkstra.

    Returns:
        (每个 key 到最近 goal 的步数, key -> (下一跳 key, 生成元下标)).
    """
    invs = [{b: a for a, b in mp.items()} for _, _, mp in accepted]
    dist: dict[str, int] = {k: INF for k in problem.states}
    nxt: dict[str, tuple[str, int]] = {}
    heap: list[tuple[int, str]] = []
    for goal in goals:
        dist[goal] = 0
        heapq.heappush(heap, (0, goal))

    while heap:
        d, cur = heapq.heappop(heap)
        if d != dist[cur]:
            continue
        for g, (_, seq, _) in enumerate(accepted):
            prev = invs[g].get(cur)
            if prev is None:
                continue
            nd = d + len(seq)
            if nd < dist[prev]:
                dist[prev] = nd
                nxt[prev] = (cur, g)
                heapq.heappush(heap, (nd, prev))
    return dist, nxt


def search(problem: Problem) -> SearchResult:
    """执行 MITM 生成元搜索并生成最短查表.

    Args:
        problem: 阶段搜索输入.

    Returns:
        查表、生成元置换和搜索摘要.

    Raises:
        RuntimeError: 达到半边深度上限仍未覆盖全部 accept 状态.
        TimeoutError: 超过 timeout_s.
    """
    _validate(problem)
    start_time = time.monotonic()

    states = problem.states
    goals = sorted(k for k, s in states.items() if s.goal)
    terminals = sorted(k for k, s in states.items() if s.accept)
    uf = _UnionFind(states.keys(), terminals)

    accepted: list[tuple[Perm, Seq, dict[str, str]]] = []
    processed: set[Perm] = set()
    rejected: set[Perm] = set()
    trace: list[DepthReport] = []
    depth = 0

    while not uf.terminated:
        depth += 1
        if problem.max_half_depth is not None and depth > problem.max_half_depth:
            raise RuntimeError(
                f"达到最大半边深度 {problem.max_half_depth}, "
                f"仍有 {uf.total - uf.covered}/{uf.total} 个状态未连到 accept"
            )
        if problem.timeout_s is not None and time.monotonic() - start_time > problem.timeout_s:
            raise TimeoutError(f"搜索超时 ({problem.timeout_s}s)")

        fresh = _discover(problem, depth, processed, rejected)
        ordered = sorted(fresh.items(), key=lambda kv: (len(kv[1]), kv[1]))
        added = 0
        rejected_now = 0
        for perm, seq in ordered:
            mp = _make_transition(problem, perm)
            if mp is None:
                rejected.add(perm)
                rejected_now += 1
                continue
            accepted.append((perm, seq, mp))
            processed.add(perm)
            added += 1
            for a, b in mp.items():
                uf.union(a, b)

        trace.append(
            DepthReport(
                depth=depth,
                added=added,
                fresh=len(fresh),
                rejected=rejected_now,
                covered=uf.covered,
                total=uf.total,
            )
        )

    elapsed = time.monotonic() - start_time
    dist, nxt = _dijkstra(problem, goals, accepted)

    table: dict[str, tuple[str, ...]] = {}
    for key in sorted(dist):
        d = dist[key]
        if d == INF:
            continue
        if states[key].goal:
            table[key] = ()
            continue
        _, g = nxt[key]
        seq = accepted[g][1]
        table[key] = tuple(problem.moves[i].name for i in seq)

    max_cost = max((d for d in dist.values() if d < INF), default=0)
    report = SearchReport(
        state_count=len(states),
        goal_count=len(goals),
        accept_count=len(terminals),
        generators=len(accepted),
        rejected_generators=len(rejected),
        half_depth=depth,
        entries=len(table),
        max_cost=max_cost,
        # 仅表示不在 goal 的连通类内；例如 cube2 v3 的另外两个 twist 类。
        unreachable=tuple(sorted(k for k, d in dist.items() if d == INF)),
        elapsed_s=elapsed,
        trace=tuple(trace),
    )
    return SearchResult(
        table=table,
        generator_perms=tuple(perm for perm, _, _ in accepted),
        report=report,
    )


# ===========================================================================
# 查表校验 + 运行时应用
# ===========================================================================


def verify(
    problem: Problem,
    table: dict[str, tuple[str, ...]] | SearchResult,
    generator_perms: Iterable[tuple[int, ...]] | None = None,
) -> VerifyReport:
    """校验查表。

    传 ``SearchResult`` 时, 自动使用它的 table 和 generator_perms,
    从 goal 态出发枚举整个可达类, 逐状态校验。
    传普通 table 时, 可选传 ``generator_perms``; 不传则每个表项只校验一个代表态。
    """
    if isinstance(table, SearchResult):
        if generator_perms is not None:
            raise ValueError("传入 SearchResult 时不再单独传 generator_perms")
        generator_perms = table.generator_perms
        table = table.table

    if generator_perms is not None:
        starts = [state.sample for state in problem.states.values() if state.goal]
        if not starts:
            raise ValueError("problem 中没有 goal 状态")
        return _verify_states(
            problem,
            table,
            _reachable_states(starts, generator_perms),
        )

    perm_by_name = {m.name: m.perm for m in problem.moves}
    max_hops = 0
    passed = 0
    failed: list[str] = []

    for key in table:
        state = problem.states.get(key)
        if state is None:
            failed.append(key)
            continue

        cur = state.sample
        cur_key = key
        hops = 0
        ok = True
        while not problem.states[cur_key].goal:
            seg = table.get(cur_key)
            if not seg:
                ok = False
                failed.append(cur_key)
                break
            for name in seg:
                cur = apply_flat(cur, perm_by_name[name])
            cur_key = problem.key_of(cur)
            if cur_key not in problem.states:
                ok = False
                failed.append(cur_key)
                break
            hops += 1
            if hops > 1000:
                ok = False
                failed.append(key)
                break
        if ok:
            passed += 1
            max_hops = max(max_hops, hops)

    return VerifyReport(
        entries=len(table),
        passed=passed,
        failed=tuple(sorted(set(failed))),
        max_hops=max_hops,
    )


def _reachable_states(
    starts: Iterable[bytes],
    generator_perms: Iterable[tuple[int, ...]],
) -> set[bytes]:
    """从起点出发, 用生成元枚举可达的真实 flat 集合."""
    perms = tuple(generator_perms)
    seen = set(starts)
    stack = list(seen)
    while stack:
        flat = stack.pop()
        for perm in perms:
            nxt = apply_flat(flat, perm)
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _verify_states(
    problem: Problem,
    table: dict[str, tuple[str, ...]],
    states: Iterable[bytes],
) -> VerifyReport:
    """对一批真实 flat 逐跳查表, 验证都能到达 goal 状态."""
    perm_by_name = {m.name: m.perm for m in problem.moves}
    max_hops = 0
    passed = 0
    total = 0
    failed: list[str] = []

    for flat in states:
        total += 1
        cur = flat
        cur_key = problem.key_of(cur)
        if cur_key not in problem.states:
            failed.append(f"{cur_key}:{flat.hex()}")
            continue

        hops = 0
        ok = True
        while not problem.states[cur_key].goal:
            seg = table.get(cur_key)
            if not seg:
                ok = False
                failed.append(f"{cur_key}:{flat.hex()}")
                break
            for name in seg:
                cur = apply_flat(cur, perm_by_name[name])
            cur_key = problem.key_of(cur)
            if cur_key not in problem.states:
                ok = False
                failed.append(f"{cur_key}:{flat.hex()}")
                break
            hops += 1
            if hops > 1000:
                ok = False
                failed.append(f"{cur_key}:{flat.hex()}")
                break
        if ok:
            passed += 1
            max_hops = max(max_hops, hops)

    return VerifyReport(
        entries=total,
        passed=passed,
        failed=tuple(sorted(set(failed))),
        max_hops=max_hops,
    )


def run(
    problem: Problem,
    table: dict[str, tuple[str, ...]],
    flat: bytes,
) -> RunResult:
    """按查表从 flat 起点逐段应用, 直到 goal.

    Args:
        problem: 提供 moves, states 和 key_of.
        table: key -> 下一段操作名.
        flat: 初始状态.

    Returns:
        状态轨迹、操作名、段数与起止 key.

    Raises:
        ValueError: 起点 key 不在 states 或查表中.
        RuntimeError: 查表过程中出现未知 key 或循环异常.
    """
    perm_by_name = {m.name: m.perm for m in problem.moves}
    start_key = problem.key_of(flat)
    if start_key not in problem.states:
        raise ValueError(f"起点 key 不在 states 中: {start_key}")
    if start_key not in table:
        raise ValueError(f"起点 key 不在查表中: {start_key}")

    states = [flat]
    ops: list[str] = []
    cur = flat
    cur_key = start_key
    segments = 0

    while not problem.states[cur_key].goal:
        seg = table.get(cur_key)
        if not seg:
            raise RuntimeError(f"key {cur_key} 没有可用的下一步操作")
        for name in seg:
            cur = apply_flat(cur, perm_by_name[name])
            ops.append(name)
            states.append(cur)
        cur_key = problem.key_of(cur)
        if cur_key not in problem.states:
            raise RuntimeError(f"查表过程中得到未知 key: {cur_key}")
        segments += 1
        if segments > 1000:
            raise RuntimeError("查表循环异常")

    return RunResult(
        states=tuple(states),
        ops=tuple(ops),
        segments=segments,
        start_key=start_key,
        end_key=cur_key,
    )
