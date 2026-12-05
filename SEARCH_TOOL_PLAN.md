# 搜索工具抽离规格

## 1. 边界

工具只做两件事：

- `search`：搜索问题 → 内存表。
- `run`：内存表 + flat 状态 → 过程状态。

不负责文件读写、JSON、CLI、渲染、阶段编排。现有 `v*_pre.py` / `v*.py` 保留自己的 I/O，只把核心计算委托给工具。

工具没有「多表」参数。一个阶段有几个状态，就构造几个 `StageSpec`，调用几次 `search` / `run`。

工具只接收 / 返回 `Flat`；`[6][n][n]` 与 flat 的互转由调用者完成。

---

## 2. 入口

```python
def search(req: SearchRequest, hooks: StageHooks) -> TableSpec: ...
def run(req: RunRequest, hooks: StageHooks) -> RunResult: ...
def verify(req: VerifyRequest, hooks: StageHooks) -> VerifyReport: ...
```

数据用 Pydantic；行为用 `StageHooks`（不可序列化，单独传入）。

下面只列入口 / 出口可达的结构。生成元、转移表、并查集、统计等搜索内部对象不进入本文档。

---

## 3. Pydantic 结构

```python
from typing import Literal, Protocol
from pydantic import BaseModel

Flat = list[int]                    # 长度 6*n*n
Key = str                           # 表 key


class MoveSpec(BaseModel):
    name: str                       # "U" / "R2" / "B'"
    perm: list[int]                 # new[i] = old[perm[i]]


class PuzzleSpec(BaseModel):
    n: int                          # 2 或 3
    solved: Flat                    # 已完成态
    moves: list[MoveSpec]           # name 唯一; 同面分组属于搜索内部


class GuardSpec(BaseModel):
    kind: Literal["pointwise", "set_image"]
    positions: list[int]            # pointwise: 逐格不动; set_image: 集合映射到自身


class StageSpec(BaseModel):
    stage_id: str                   # 仅标识, 工具不分支
    nodes: set[Key]                 # 节点 key
    terminals: list[Key]            # 并查集覆盖用的终端, 可含错误态
    goal: Key                       # Dijkstra 起点, 通常 G0
    guards: list[GuardSpec]         # 生成元约束
    search_moves: list[str]         # 参与搜索的操作名


class SearchBudget(BaseModel):
    strategy: Literal["mitm", "multi_source_bfs"] = "mitm"
    half_depth_start: int = 1
    half_depth_max: int | None = None
    max_halves: int | None = None
    max_generators: int | None = None
    timeout_s: float | None = None


class TableSpec(BaseModel):
    stage_id: str
    goal: Key
    map: dict[Key, list[str]]       # key -> 下一段操作名


class RunPolicy(BaseModel):
    max_segments: int = 1000
    collect_states: bool = True


class RunResult(BaseModel):
    states: list[Flat]              # 每个快照
    ops: list[str]                  # 完整操作序列
    segments: int
    start_key: Key
    end_key: Key
    progress_before: int
    progress_after: int


class VerifyReport(BaseModel):
    entries: int
    passed: int
    failed: list[Key]
    max_hops: int


class SearchRequest(BaseModel):
    puzzle: PuzzleSpec
    stage: StageSpec
    budget: SearchBudget


class VerifyRequest(BaseModel):
    puzzle: PuzzleSpec
    stage: StageSpec
    table: TableSpec


class RunRequest(BaseModel):
    puzzle: PuzzleSpec
    stage: StageSpec
    table: TableSpec
    flat: Flat
    policy: RunPolicy
```

---

## 4. StageHooks

这些是现有代码里无法放进 Pydantic 的函数，按 Stage 传入：

```python
class StageHooks(Protocol):
    def colors(self, flat: bytes) -> list[int | None]: ...
        # ULFRBD 面色; 3 阶读中心, 2 阶由固定角推导

    def key_from_flat(self, flat: bytes) -> Key: ...
        # 搜索侧和运行侧必须共用这一份

    def transition(self, perm: tuple[int, ...]) -> dict[Key, Key] | None: ...
        # 返回 None 表示该生成元不适用于本 Stage

    def goal_check(self, flat: bytes) -> bool: ...
        # 运行时的目标判断

    def representative(self, key: Key) -> bytes: ...
        # 校验时把 key 还原成真实 flat

    def progress(self, flat: bytes) -> int: ...
        # 仅供调用者展示
```

---

## 5. 抽离映射

| 现有代码 | 抽离后 |
|---|---|
| `config` 的 `n` / `solved` / `OPS` + `precompute_ops` | `PuzzleSpec` |
| 各 `v*_pre.py` 的节点、终端、目标、约束、搜索操作 | `StageSpec` |
| 各 `v*_pre.py` 的 key / transition / representative；各 `v*.py` 的 goal / progress | `StageHooks` |
| 现有 `v*.pre.json` 的 `map` | `TableSpec.map` |
| 现有 app 的快照、操作序列、进度 | `RunResult` |

现有 pre 脚本保留「构造 Stage + 写 JSON」；现有 app 保留「读 JSON + 渲染」，中间调用工具。

---

## 6. 调用形态

```python
# pre 脚本
table = search(SearchRequest(puzzle=p, stage=s, budget=b), hooks)
write_json(table.map)                   # 调用者负责, 可保持旧格式

# app 脚本
table = TableSpec.model_validate(read_json())
result = run(RunRequest(puzzle=p, stage=s, table=table, flat=flat), hooks)
render(result.states)                   # 调用者负责
```

---

## 7. 验收

- 工具内不出现 `json` / `pathlib` / `argparse` / `matplotlib`。
- 工具内不出现 `cube2` / `cube3` / `v3` / `v4` / `v5` / `v6` 的阶段名分支。
- 每个现有 pre 都能只靠 `PuzzleSpec + StageSpec + StageHooks` 表达。
- `TableSpec` 能承接现有 `v*.pre.json` 的 `map`；`RunResult` 能承接现有 app 的快照与操作序列。
- 旧 pre / app 可以逐个替换，替换期间新旧实现并存。
