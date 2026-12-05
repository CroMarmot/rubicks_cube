# 2×2×2 求解器（cube2/）

> 本文件描述 `cube2/` 下的 2 阶实现；所有 `uv run` 命令均在仓库根目录执行。
> 状态表示、定色和算法细节见 [specs.md](./specs.md)。

## 各阶段终态

| 底层完成 (v2) | 顶面同色 (v3) | 全解 (v4) |
|---|---|---|
| [<img src="./cube_v2.webp" width="240" alt="底层完成">](./cube_v2.webp) | [<img src="./cube_v3.webp" width="240" alt="顶面同色">](./cube_v3.webp) | [<img src="./cube_v4.webp" width="240" alt="全解">](./cube_v4.webp) |

## 固定角与操作

- 固定角为 `LFD`（左-前-底），它的 3 个 sticker 不参与转动。
- 每阶只需要 `U / R / B` 三个面，共 9 个操作：
  `U, U2, U', R, R2, R', B, B2, B'`。
- 所有操作在求解前一次性预计算 sticker 置换，运行时直接套用。

## 阶段与 progress

| progress | 含义 | 完成阶段 |
|---|---|---|
| 0 | 初始状态 | — |
| 1 | 一个相邻角正确 | v2 |
| 2 | 两个相邻角正确 | v2 |
| 3 | 底层完成 | v2 |
| 4 | 顶面同色 | v3 |
| 5 | 全解 | v4 |

2 阶没有棱块；v3 解顶角朝向，v4 解顶角排列，v4 完成即全解。

## 运行

```bash
# v0: 终端彩色展开图
uv run cube2/v0.py

# v1: 基础旋转展示 → cube_v1.webp
uv run cube2/v1.py

# v2: 底层 → cube_v2.json / cube_v2.webp
uv run cube2/v2.py
uv run cube2/v2.py --show

# v3: 顶面同色（默认读取 cube_v2.json）
uv run cube2/v3_pre.py --verify   # 生成 v3.pre.json
uv run cube2/v3.py
uv run cube2/v3.py --show

# v4: 顶角归位 / 全解（默认读取 cube_v3.json）
uv run cube2/v4_pre.py --verify   # 生成 v4.pre.json
uv run cube2/v4.py
uv run cube2/v4.py --show
```

## 预计算表

| 文件 | 阶段 | 规模 | 搜索 |
|---|---|---|---|
| `v3.pre.json` | 顶面同色 | 81 状态 / 27 表项 / 849 B | 半边深度 3，15 个生成元 |
| `v4.pre.json` | 顶角归位 | 24 状态 / 24 表项 / 918 B | 半边深度 5，19 个生成元 |

- 两张表都由 `common.search` 的 MITM + 并查集 + Dijkstra 生成。
- `v3.py` / `v4.py` 只构造轻量 `Problem`，调用 `common.search.run` 逐跳查表。
- `v4_pre.py` 只锁定底层 12 格；顶角拧转会得到不在 24 个状态内的 key，由工具自动拒绝。

## 输入输出

- v2 从 `cube2/config.py` 的 `DEMO_CUBE` 出发，输出 `cube_v2.json`。
- v3 默认读取 `cube_v2.json`，输出 `cube_v3.json`。
- v4 默认读取 `cube_v3.json`，输出 `cube_v4.json`。
- 每个阶段同时输出对应的 WebP 过程快照。
