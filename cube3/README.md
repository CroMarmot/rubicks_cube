# 3×3×3 求解器（cube3/）

> 本文件描述 `cube3/` 下的 3 阶实现；所有 `uv run` 命令均在仓库根目录执行。

## 各阶段终态

各版本求解过程与终态快照（WebP，点击查看原图；图中最后一个子图为该阶段终态）：

| 底层完成 (v2_1) | 第二层完成 (v3) | 顶面全黄 (v4) |
|---|---|---|
| [<img src="./cube_v2.webp" width="240" alt="底层完成">](./cube_v2.webp) | [<img src="./cube_v3.webp" width="240" alt="第二层完成">](./cube_v3.webp) | [<img src="./cube_v4.webp" width="240" alt="顶面全黄">](./cube_v4.webp) |
| **顶角归位 (v5)** | **魔方完成 (v6)** | |
| [<img src="./cube_v5.webp" width="240" alt="顶角归位">](./cube_v5.webp) | [<img src="./cube_v6.webp" width="240" alt="魔方完成">](./cube_v6.webp) | |

## cube3.json - 初始魔方

`cube3.json` 保存默认打乱的初始魔方，面顺序 `[U, L, F, R, B, D]`，颜色编码与 `cube3/config.py` 一致（0=黄, 1=蓝, 2=红, 3=绿, 4=橙, 5=白）。

`cube3/config.py` 启动时读取该文件并暴露为 `DEMO_CUBE`，v0 / v1 / v2 / v2_1 / rc3 共用同一份初始状态；修改初始魔方只需改这个 JSON。

```bash
uv run cube3/v0.py   # 终端彩色展开图
```

## v0 - 终端彩色展开图

```bash
uv run cube3/v0.py
```

## v1 - 基础旋转动作 + 3D 可视化展示

**目标**: 展示六种面旋转 (U/D/L/R/F/B) 的基础动作, 3×3 十字固定布局呈现。

```bash
# 默认: 初始态 + 6 种面旋转 → cube_v1.webp (~57 KB, WebP lossless)
uv run cube3/v1.py
# 命令行彩色展开图 (同 v0 风格)
uv run cube3/v1.py --cli
# GUI 弹窗 (需要图形界面)
uv run cube3/v1.py --show
```

## v2 - 迭代加深 DFS 求解底层

**目标**: 迭代加深 DFS 求解器, 按里程碑逐个击破底层 (底面十字 → 底面四角 → 底层完成)。

```bash
# 默认: stop=8, 完整求解到底层完成 → cube_v2.webp (~188 KB, WebP lossless)
uv run cube3/v2.py
# 只解到底面十字 (前 4 个里程碑), 快速验证
uv run cube3/v2.py --stop 4
# 命令行彩色展开图, 每个里程碑一张
uv run cube3/v2.py --stop 4 --cli
# GUI 弹窗
uv run cube3/v2.py --show
```

底层里程碑 (progress 值):

| progress | 完成的阶段 |
|----------|-----------|
| 1–4      | 底面十字 (按前/左/右/后四条边逐个匹配) |
| 5–8      | 底面四角 (前左/前右/后右/后左四个角归位) |
| 8        | 底层整体完成 |

dfs: **21 步**  **~22.9 s** 

里程碑深度 2-4, 无剪枝, 搜索空间小。

绘图 ~4s 

## v2_1 - v2 效率优化 (预计算置换表 + CUBE 结构)

**目标**: 保持 v2 求解逻辑和输出完全不变, 仅替换底层数据结构与旋转实现, 获得数量级的 DFS 加速。

**核心思路**:
1. **预计算 sticker 置换表** — 给 54 个 sticker 分配 id 0..53, 用旧的 CUBE3D dict 路径一次性跑出每个操作 (U/U2/U'/D/.../B') 作用在 sticker id 上的置换 tuple, 每个 54 个 int, 一次性预计算 (~9 ms)
2. **CUBE 结构代替 CUBE3D** — 状态从 `dict[x][y][z] → (color, dir)` 换成 `list[face][i][j] → color int`, 内存紧凑、CPU 缓存友好
3. **旋转 = 54 次下标访问** — 应用置换 `flat_new[i] = flat_old[perm[i]]`, 省掉 numpy matmul 和深层 dict 查找
4. **progress 坐标直接翻译** — `face_left(i,j)` 这类 3D 坐标函数换成 `fc_left(cube, i,j)` 直接读 `cube[FACE_LEFT][i][j]`

**性能对比** (相同求解路径、相同最终 JSON):

| 指标 | v2 | v2_1 | 加速 |
|------|----|------|------|
| DFS 总耗时 (stop=8) | ~22.2 s | ~0.4 s | **~56×** |
| 预计算开销 | — | ~9 ms | — |
| 求解步数 | 21 步 | 21 步 | 完全一致 ✅ |
| 最终 JSON | — | — | 完全一致 ✅ |

**输出路径不变**: 仍然写到 `cube_v2.json` / `cube_v2.webp`, 与 v2 完全兼容。

```bash
# 默认: stop=8, 完整求解到底层完成 → cube_v2.webp
uv run cube3/v2_1.py
# 只解到底面十字 (前 4 个里程碑), 快速验证
uv run cube3/v2_1.py --stop 4
# GUI 弹窗
uv run cube3/v2_1.py --show
```

底层里程碑、progress 判定逻辑与 v2 完全相同 (见上文 v2 章节表格)。

## v3 - 第二层查表求解 (预计算 + 运行时旋转映射)

**目标**: 在 v2 底层解的基础上, 继续求解**第二层四个棱块**。输入为底层完成的魔方 (progress=8)。

**核心**:
1. **预计算** — `v3_pre.py` 按「已正确棱数 0/1/2邻/2对/3」生成 5 张表; 节点只跟踪目标棱 + 已正确棱, 其余 black, key 为 16 位。
2. **MITM + 并查集** — 半边逐级加深, 用 F2L + 已正确棱签名拼接生成元; 并查集所有节点连到 G0 即停止。
3. **Dijkstra** — 每张表从 G0 反向求「下一步」的最短操作段; 表中每项只存这一段。
4. **运行时旋转映射** — 每次统计当前已正确棱并选表; 枚举 4 个 y 轴旋转与目标棱的组合, 构造钦定 key 逐跳查表, 再用运行时计算的旋转共轭把每段 ops 映射回当前朝向。
5. **候选择优** — 同一状态的所有合法 (旋转, 目标棱) 都试算到目标棱正确, 优先「应用后已正确棱最多」, 其次「步数最短」; 一次操作多拼好几条棱时会自动跳过后续阶段。

```bash
# 生成预计算表 → v3.pre.json（--verify 逐跳校验全部表项）
uv run cube3/v3_pre.py --verify
# 默认: 从 cube_v2.json 出发 → cube_v3.json / cube_v3.webp
uv run cube3/v3.py
uv run cube3/v3.py --show
```

完整 progress 映射 (0-28):

| progress | 阶段 |
|----------|------|
| 0–8      | 底层 (同 v2) |
| 9–12     | 第二层 4 个半步状态 (每个 +1) |
| 13       | 1 个棱归位 (8 + 5) |
| 18       | 2 个棱归位 (13 + 5) |
| 23       | 3 个棱归位 (18 + 5) |
| 28       | 第二层全完成 (23 + 5) |

## v4 - 顶面全黄 (预计算查表, MITM + 并查集)

**目标**: 在 v3 完成底层 + 第二层 (progress=28) 的基础上, 解到 **U 面 9 格全黄** (progress>=36)。顶层一圈 / 顶层置换不要求正确。

**核心改进**:
1. **预计算查表** — `v4_pre.py` 生成 `v4.pre.json`，每项只存「到最短路下一步」的一段 ops；运行时按 `mask` 逐跳查表直到顶面全黄，无 DFS / MITM
2. **MITM 自动发现生成元** — 1296 个顶层朝向态节点 + G0 / 5 个错误态终端；半边长度从 1 逐级加深，用 F2L 签名匹配拼接出 F2L 保序序列（无硬编码 Sune / T-perm）
3. **并查集决定终止** — 每个集合维护终端数，只在合并两个集合时更新「已连到终端的节点数」；1296 个节点全部连通终端即停止搜索
4. **0/1 mask** — key 为顶层 21 格（U 面 9 格 + 侧面 row0 12 格），与**顶面中心颜色**一致 = `1`，其它 = `0`；中心块颜色不旋转，换配色也能用
5. **最小表** — 按 mask 归档，216 条，每项 ≤ 6 步，约 8.6 KB

**规模**:

| 项 | 值 |
|----|----|
| 顶层朝向态 | 1296 |
| 不变量类 / 终端 | 6 × 216 / 6 |
| 生成元 | 19 (3 条单步 + 16 条长度 6) |
| F2L 合法状态校验 | 20736 个全部通过 |
| 表大小 | 216 entries, 8,843 bytes |
| 预计算耗时 | 约 0.2s（`--verify` 约 6s） |

**progress 计分** (0-36 完整, 关键点命名):

| progress | 阶段 |
|----------|------|
| 0–4      | 底面十字 |
| 5–8      | 底面四角 |
| 9–27     | 第二层 (4 棱各 +5, 4 半步各 +1, 中间态不命名) |
| 28       | 底层 + 第二层全完成 |
| 29–31    | 顶十字中间态 (不命名) |
| 32       | 顶十字 |
| 33–35    | 顶面中间态 (不命名) |
| 36       | 顶面全黄 (本版本目标) |
| 37–44    | 顶层置换 (本版本不要求) |

```bash
# 1) 生成预计算表 (加 --verify 约 6s; 不加约 0.2s) → v4.pre.json
uv run cube3/v4_pre.py --verify
# 2) 默认: 从 cube_v3.json 出发, 查表解到顶面全黄 → cube_v4.json / cube_v4.webp
uv run cube3/v4.py
uv run cube3/v4.py --show
```

**默认流水线**: `v2_1 → v3.pre → v3 → v4.pre → v4 → v5.pre → v5 → v6.pre → v6`（查表的预计算表分别为 `v3.pre.json` / `v4.pre.json` / `v5.pre.json` / `v6.pre.json`）。旧的 DFS 版 v3 / v4 已分别归档为 `v3.unused.py` / `v4.unused.py`。

## v5 / v6 - 顶角 / 顶棱归位

- `v5_pre.py` → `v5.pre.json`（24 项, 1,138 B）; `v6_pre.py` → `v6.pre.json`（12 项, 580 B）; 均支持 `--verify` 逐跳校验。
- `v5.py` 在保持 F2L + 顶面全黄的前提下把 4 个顶角逐跳归位; `v6.py` 再把 4 条顶棱逐跳归位, 完成魔方。
- 运行时按 21 格颜色 key 逐跳查表, 表项只存最短路的下一段操作。

```bash
uv run cube3/v5_pre.py --verify
uv run cube3/v5.py
uv run cube3/v6_pre.py --verify
uv run cube3/v6.py
```

## rc3.py - 一键完整求解

`rc3.py` 把 `v2_1 → v3 → v4 → v5 → v6` 串成一次运行。它不含任何预计算逻辑，但启动时会检查 `v3.pre.json / v4.pre.json / v5.pre.json / v6.pre.json`；缺失时会自动运行对应的 `v*_pre.py` 生成，生成失败才报错。

- 输入：`cube3.json`（经 `cube3/config.py` 加载）
- 输出：`cube3/cube_rc.webp`（初始态到完成态的全部过程）

```bash
uv run rc3.py
uv run rc3.py --show   # GUI 弹窗
```

实测（当前 `cube3.json`）：v2_1 20 步 + v3 23 步 + v4 18 步 + v5 9 步 + v6 0 步，共 **70 步**，最终 progress=44，耗时约 0.4s。

