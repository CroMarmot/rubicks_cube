# rubicks_cube

魔方分阶段求解器。当前归档的是 3×3×3 实现，目录已按阶数拆分，为后续 2 阶 / 4 阶预留。

## 一键求解

```bash
uv run rc3.py
uv run rc3.py --show   # GUI 弹窗
```

- 输入：`cube3.json`
- 输出：`cube3/cube_rc.webp`（初始态到完成态的全过程）

## 目录

| 路径 | 说明 |
|---|---|
| `rc3.py` | 3 阶一键入口 |
| `cube3/` | 3 阶实现、预计算表与快照资源 |
| `README.d/3x3.md` | 3 阶各版本细节（v0 ~ v6） |

后续按 `cube2/`、`cube4/` 扩展。
