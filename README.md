# rubicks_cube

## v0 - 终端彩色展开图

```
uv run v0.py
```

## v1 - 3D 可视化（支持保存图片 / 命令行输出 / GUI）

3d 可视化，初始状态，前，后，左，右，上，下 的旋转

```bash
# 默认：保存 3D 图到 cube_v1.png（7 个子图：原始 + 6 种旋转）
uv run v1.py

# 保存到指定路径
uv run v1.py --save cube_v1.png

# 命令行彩色展开图（同 v0 风格）
uv run v1.py --cli

# GUI 弹窗展示（需要有图形界面）
uv run v1.py --show
```