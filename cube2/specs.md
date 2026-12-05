# 2 阶求解规格

## 状态表示

- 展示 / 输入输出：`[6][n][n]`（或 `cube3d`），当前 `n = 2`。
- 实际运算：`1 × (6·n·n)` 一维扁平数组（`bytes`，长度 24）。
- 只在输出 / 绘制前用 `unflatten` 还原成 `[6][2][2]`。

## 固定角与操作

- 固定角：`LFD`（左-前-底），它的 3 个 sticker 不参与转动。
- 因此每阶只保留 3 个面：`U / R / B`。
- 每个面都包含 1 倍、2 倍、3 倍操作，共 9 个：
  `U, U2, U', R, R2, R', B, B2, B'`。
- 所有操作在求解前一次性预计算 sticker 置换表
  （`common.cube.precompute_ops(2, OPS)`），DFS 与查表运行时都直接套用置换。

## 定色（`cube2/colors.py`）

不依赖 `opposite`，返回 **ULFRBD 面序数组** `colors[face]`：

- `L / F / D` 取固定角 `LFD` 的 3 个 sticker 颜色；
- 与固定角相邻的 `DFR` 只比较共享的 `D / F`，通过后其 R sticker 即 `colors[R]`；
- `DBL` 只比较共享的 `D / L`，通过后其 B sticker 即 `colors[B]`；
- `colors[U] = 0+1+2+3+4+5 - L-F-D-B-R`。

尚未推出的面为 `None`；每新确定一面只做一次「与已知颜色不重复」校验。
v2 / v3 共用该函数，因此异色配置同样适用。

## 底面阶段（v2）

与 3 阶不同，不走「底面十字」流程，而是按与固定块的关联计分。

以固定角 `LFD` 为基准：

- 相邻角先按与固定角共享的两个面判定：`DFR` 比 `D/F`，`DBL` 比 `D/L`；
- 两个相邻角都成立后，块已确定，用 `D / B / R` 三色拼对角角块 `DBR`；
- `DBR` 单独正确不计分。

`progress` 取值：

| progress | 含义 |
|---|---|
| 0 | 初始状态（仅对角正确也算 0） |
| 1 | 一个相邻角正确 |
| 2 | 两个相邻角都正确，对角未正确 |
| 3 | 底层完成（固定角 + 3 个底角） |

## 顶面阶段（v3.pre → v3）

目标：`U` 面 4 格全部为推导出的 `U` 色；顶层侧面 / 顶层置换不要求正确。

与 3 阶 `v4.pre.py → v4.py` 同一形式，只是规模更小：

- **顶点**：`3^4 = 81` 个顶层朝向态（每个顶角 3 个 sticker 中 `U` 色 sticker 的位置）。
- **终端**：`G0` + 2 个拧角错误态（角 twist 的 3 个不变量类各一个）。
- **生成元发现**：MITM + 半边逐级加深，保留「fixed 12 格逐格不动」的序列。
- **连通性**：并查集；81 个节点都连到至少一个终端时停止加深。
- **查表**：从 `G0` 做 Dijkstra，只导出 `G0` 连通类的 27 项；
  运行时按 mask 逐跳查表，每段操作结束底层仍完整。
- **key**：顶层 12 格（`U` 面 4 格 + 侧面 row0 8 格），与 `U` 色一致 = `1`，其它 = `0`。
- **实测**：半边深度 3 连通，15 个生成元，表 27 项 / 849 B；`--verify` 通过。
- 完成后 `progress = 4`（顶面同色）。

## 顶角阶段（v4.pre → v4）

前提：v3 完成后，只剩 4 个顶角的排列。

- **节点**：`4! = 24` 个顶角置换态（顶面 U 色 sticker 都在 U 面）。
  每个顶角知道一侧颜色即可由块确定另一侧，所以没有额外朝向态。
- **终端**：`G0`（已完成）。
- **生成元**：fixed 12 格逐格不动，且 U 集合（顶面 4 格）映射到自身。
- **预处理**：MITM + 并查集 + Dijkstra；24 个节点全部连通。
- **key**：12 格归一化面序（每个顶角 U 位置固定为 `0`，两侧为面序）。
- **实测**：半边深度 5 连通，19 个生成元，表 24 项 / 918 B；`--verify` 通过。
- 2 阶到这里就全解完成，`progress = 5`。

## 搜索（v2）

- 迭代加深 DFS（IDDFS）：深度上限从 1 开始逐层增加。
- 逐 milestone 求解：`stop = 1, 2, 3`；已满足则跳过。
- 剪枝：
  - 同一面连续操作无意义，直接跳过；
  - 同一深度层内记录 `state -> 最浅深度`，更深的重访直接跳过。

## 输出

- `cube2/cube_v2.json` / `cube_v2.webp`：v2 最终状态与全过程快照。
- `cube2/v3.pre.json`：v3 预计算查表。
- `cube2/cube_v3.json` / `cube_v3.webp`：v3 最终状态与全过程快照。
- `cube2/v4.pre.json`：v4 预计算查表。
- `cube2/cube_v4.json` / `cube_v4.webp`：v4 最终状态与全过程快照。
- 终端打印每个快照的展开图与 `progress`。

## 运行

```bash
# v2: 底层
uv run cube2/v2.py
uv run cube2/v2.py --stop 1      # 只到「一个相邻角正确」
uv run cube2/v2.py --show

# v3: 顶面同色 (默认读取 cube_v2.json)
uv run cube2/v3.pre.py --verify  # 生成 v3.pre.json 并校验
uv run cube2/v3.py
uv run cube2/v3.py --stop 3      # 只要求底层完成
uv run cube2/v3.py --show

# v4: 顶角归位 / 全解 (默认读取 cube_v3.json)
uv run cube2/v4.pre.py --verify  # 生成 v4.pre.json 并校验
uv run cube2/v4.py
uv run cube2/v4.py --show
```
