# rubicks_cube

魔方分阶段求解器。当前包含 2×2×2 与 3×3×3 实现，目录已按阶数拆分，为后续 4 阶预留。

## 一键求解

```bash
uv run rc2.py            # 2 阶
uv run rc2.py --show     # 2 阶 GUI 弹窗
uv run rc3.py            # 3 阶
uv run rc3.py --show     # 3 阶 GUI 弹窗
```

- 2 阶：输入 `cube2.json`，输出 `cube2/cube_rc.webp`
- 3 阶：输入 `cube3.json`，输出 `cube3/cube_rc.webp`
- 输出均为初始态到完成态的全过程

## 目录

| 路径 | 说明 |
|---|---|
| `rc2.py` | 2 阶一键入口 |
| `rc3.py` | 3 阶一键入口 |
| `cube2/` | 2 阶实现（v0 终端打印、v1 基础旋转 / 3D、v2 底层、v3 顶面、v4 顶角 / 全解） |
| `cube3/` | 3 阶实现、预计算表与快照资源 |
| `common/` | 跨阶数共享代码（颜色、面序、旋转、渲染） |
| `cube2/README.md` | 2 阶使用说明（阶段、命令、快照） |
| `cube2/specs.md` | 2 阶技术规格（状态、定色、算法细节） |
| `cube3/README.md` | 3 阶各版本细节（v0 ~ v6） |

后续按 `cube4/` 扩展。
