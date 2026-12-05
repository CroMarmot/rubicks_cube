# v4_pre.py
#
# 基于 common/search.py 的 v4 顶角归位预计算.
# 输出文件为 cube2/v4.pre.json.
#
# 语义:
#   4! = 24 个顶角置换态, 只有 G0 一个终端.
#   locked = 底层 12 格; 生成元必须逐格不动.
#   顶角拧转会得到不在 states 内的 key, 由工具自动拒绝.
#
# 运行:
#   uv run cube2/v4_pre.py --verify
import argparse
import itertools
import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    FACE_BACK,
    FACE_COORDS,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
)
from common.cube import precompute_ops
from common.search import Move, Problem, State, search, verify
from cube2.colors import face_colors
from cube2.config import N_FLAT, N, _idx
from cube2.moves import OPS

logger = logging.getLogger(__name__)

type StateKey = tuple[int, ...]

# ---------- 顶层几何 (v4 自带) ----------
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)
CORNER_POS = tuple(p for tri in TOP_CORNERS for p in tri)
FIXED_FLAT = tuple(i for i in range(N_FLAT) if i not in frozenset(CORNER_POS))

# 阶段视图: 不变的 / 要变的
LOCKED = FIXED_FLAT
KEY_ORDER = CORNER_POS

OUT_PATH = Path(__file__).with_name("v4.pre.json")
N_NODES = 24


def build_solved_flat() -> bytes:
    """构造已完成态的一维表示, 颜色值等于面序 ULFRBD."""
    return bytes(color for color in range(6) for _ in range(N * N))


def _normal(face: int) -> tuple[int, int, int]:
    """由几何坐标推出面的外法线方向."""
    coords = FACE_COORDS[face](0, 0, N)
    normal = [0, 0, 0]
    for i, v in enumerate(coords):
        if abs(v) == N:
            normal[i] = 1 if v > 0 else -1
    return tuple(normal)


def _det3(a, b, c) -> int:
    """计算三个向量的行列式, 用来判断顶角手性."""
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


def build_corner_states() -> dict[StateKey, tuple[int, ...]]:
    """构造 24 个顶角置换态.

    Returns:
        12 个顶层 sticker 的颜色元组 -> 该状态对应的 4 个块分配.
    """
    signs = []
    home_colors = []
    for tri in TOP_CORNERS:
        faces = [p // (N * N) for p in tri]
        signs.append(
            1 if _det3(_normal(faces[0]), _normal(faces[1]), _normal(faces[2])) > 0 else -1
        )
        home_colors.append((faces[1], faces[2]))

    states: dict[StateKey, tuple[int, ...]] = {}
    for pieces in itertools.permutations(range(4)):
        vals = []
        for slot, piece in enumerate(pieces):
            a, b = home_colors[piece]
            if signs[piece] != signs[slot]:
                a, b = b, a
            vals.extend((0, a, b))
        states[tuple(vals)] = pieces
    return states


def state_key(state: StateKey) -> str:
    """12 位 key: 每个顶角 U sticker 固定为 0, 两侧为归一化面序."""
    return "".join(str(v) for v in state)


GOAL_STATE = tuple(v for tri in TOP_CORNERS for v in (0, tri[1] // (N * N), tri[2] // (N * N)))
GOAL_KEY = state_key(GOAL_STATE)


def build_sample(state: StateKey) -> bytes:
    """把 12 位顶角状态填回已完成态, 得到一个真实 flat 代表态."""
    flat = bytearray(build_solved_flat())
    for i, pos in enumerate(KEY_ORDER):
        flat[pos] = state[i]
    return bytes(flat)


def corner_key(flat: bytes) -> str:
    """运行时 key: 先用定色结果把实际颜色归一化成面序, 再按 KEY_ORDER 取 12 格."""
    colors = face_colors(flat)
    if any(c is None for c in colors):
        raise ValueError("底层未完成, 无法确定全部颜色")
    color_to_face = {c: f for f, c in enumerate(colors) if c is not None}
    return "".join(str(color_to_face[flat[pos]]) for pos in KEY_ORDER)


def build_problem(max_depth: int) -> Problem:
    """构造 v4 的搜索输入."""
    corner_states = build_corner_states()
    if len(corner_states) != N_NODES:
        raise RuntimeError(f"顶角态数量 {len(corner_states)} != {N_NODES}")
    if GOAL_STATE not in corner_states:
        raise RuntimeError("G0 不在 24 个顶角态中")

    samples = {state: build_sample(state) for state in corner_states}
    states = {
        state_key(state): State(
            sample=samples[state],
            goal=(state_key(state) == GOAL_KEY),
            accept=(state_key(state) == GOAL_KEY),
        )
        for state in corner_states
    }
    for key, state in states.items():
        if corner_key(state.sample) != key:
            raise RuntimeError(f"代表态 {key} 的 key_of 结果不一致")

    op_perms = precompute_ops(N, OPS)
    moves = tuple(Move(name=name, perm=tuple(perm)) for name, perm in op_perms)
    problem = Problem(
        n=N,
        locked=LOCKED,
        states=states,
        moves=moves,
        key_of=corner_key,
        max_half_depth=max_depth,
    )
    return problem


def parse_args() -> argparse.Namespace:
    """解析命令行参数."""
    parser = argparse.ArgumentParser(description="基于通用搜索工具预计算 v4 顶角归位")
    parser.add_argument("--verify", action="store_true", help="逐跳校验全部顶角态")
    parser.add_argument("--max-depth", type=int, default=6, help="半边深度安全上限")
    return parser.parse_args()


def main() -> None:
    """执行 v4 预计算、校验并导出 v4.pre.json."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    args = parse_args()
    t0 = time.perf_counter()

    problem = build_problem(args.max_depth)
    logger.info(
        "[states] %d 个, goals %d, accept %d",
        len(problem.states),
        sum(1 for s in problem.states.values() if s.goal),
        sum(1 for s in problem.states.values() if s.accept),
    )

    result = search(problem)
    report = result.report
    for step in report.trace:
        logger.info(
            "[mitm] 深度 %d: 新增 %d, 候选 %d, 拒绝 %d, 覆盖 %d/%d",
            step.depth,
            step.added,
            step.fresh,
            step.rejected,
            step.covered,
            step.total,
        )
    logger.info(
        "[connect] 半边深度 %d, 生成元 %d, 拒绝生成元 %d",
        report.half_depth,
        report.generators,
        report.rejected_generators,
    )
    logger.info("[dijkstra] 表 %d 项, 最远 %d 步", report.entries, report.max_cost)

    if report.unreachable:
        raise RuntimeError(f"仍有状态未到达 goal: {report.unreachable}")

    if args.verify:
        state_report = verify(problem, result)
        logger.info(
            "[verify] %d/%d 个状态通过, 最多 %d 跳",
            state_report.passed,
            state_report.entries,
            state_report.max_hops,
        )
        if state_report.failed:
            raise RuntimeError(f"状态校验失败: {state_report.failed}")

    table_json = {key: " ".join(ops) for key, ops in result.table.items()}
    data = json.dumps(table_json, separators=(",", ":"), ensure_ascii=False)
    OUT_PATH.write_text(data, encoding="utf-8")
    logger.info(
        "[export] %s: %d entries, %s bytes",
        OUT_PATH,
        len(table_json),
        f"{OUT_PATH.stat().st_size:,}",
    )
    logger.info("[timing] total = %.2fs", time.perf_counter() - t0)


if __name__ == "__main__":
    main()
