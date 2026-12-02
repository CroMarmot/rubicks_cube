# rubicks_cube

## v0 - 终端彩色展开图

```bash
uv run v0.py
```

## v1 - 基础旋转动作 + 3D 可视化展示

**目标**: 展示六种面旋转 (U/D/L/R/F/B) 的基础动作, 3×3 十字固定布局呈现。

```bash
# 默认: 初始态 + 6 种面旋转 → cube_v1.webp (~57 KB, WebP lossless)
uv run v1.py
# 命令行彩色展开图 (同 v0 风格)
uv run v1.py --cli
# GUI 弹窗 (需要图形界面)
uv run v1.py --show
```

## v2 - 迭代加深 DFS 求解底层

**目标**: 迭代加深 DFS 求解器, 按里程碑逐个击破底层 (底面十字 → 底面四角 → 底层完成)。每解完一次旋转就拍一张快照, 最终以 N×N 正方形网格输出。

```bash
# 默认: 完整求解到底层完成 (stop=8), → cube_v2.webp (~188 KB, WebP lossless)
uv run v2.py
# 只解到底面十字 (前 4 个里程碑), 快速验证
uv run v2.py --stop 4
# 命令行彩色展开图, 每个里程碑一张
uv run v2.py --stop 4 --cli
# GUI 弹窗
uv run v2.py --show
```

里程碑进度 (progress 值):

| progress | 完成的阶段 |
|----------|-----------|
| 1–4      | 底面十字 (按前/左/右/后四条边逐个匹配) |
| 5–8      | 底面四角 (前左/前右/后右/后左四个角归位) |
| 8        | 底层整体完成 |
