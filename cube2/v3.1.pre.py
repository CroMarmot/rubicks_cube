# v3.1.pre.py
#
# 基于 common/search.py 的 v3 顶面预计算.
# 输入 / 输出文件仍是 cube2/v3.pre.json (不加 .1).
#
# 与 v3.pre.py 的语义一致:
#   81 个顶层朝向态, G0 + 2 个拧角错误态, fixed 底层 12 格.
# 区别只是搜索、建表、校验委托给通用工具.
#
# 运行:
#   uv run cube2/v3.1.pre.py --verify
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.colors import (
    FACE_BACK,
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

# ---------- 顶层几何 (v3 自带) ----------
# 顶面 + LFRB 的顶层一圈
TOP_UP = tuple(_idx(FACE_UP, row, col) for row in range(N) for col in range(N))
TOP_POS = TOP_UP + tuple(
    _idx(face, 0, col)
    for face in (FACE_LEFT, FACE_FRONT, FACE_RIGHT, FACE_BACK)
    for col in range(N)
)
FIXED_FLAT = tuple(i for i in range(N_FLAT) if i not in frozenset(TOP_POS))
TOP_CORNERS = (
    (_idx(FACE_UP, 0, 0), _idx(FACE_BACK, 0, 1), _idx(FACE_LEFT, 0, 0)),
    (_idx(FACE_UP, 0, 1), _idx(FACE_BACK, 0, 0), _idx(FACE_RIGHT, 0, 1)),
    (_idx(FACE_UP, 1, 1), _idx(FACE_FRONT, 0, 1), _idx(FACE_RIGHT, 0, 0)),
    (_idx(FACE_UP, 1, 0), _idx(FACE_FRONT, 0, 0), _idx(FACE_LEFT, 0, 1)),
)

# 阶段视图: 不变的 / 要变的 / 忽略的
LOCKED = FIXED_FLAT
KEY_ORDER = TOP_POS

OUT_PATH = Path(__file__).with_name("v3.pre.json")
N_NODES = 3**4


def build_solved_flat() -> bytes:
    """构造已完成态的一维表示。

    每个面使用一个颜色值，颜色值等于面序：0=U、1=L、2=F、3=R、4=B、5=D。

    Returns:
        长度为 24 的 flat 字节串。
    """
    return bytes(color for color in range(6) for _ in range(N * N))


def build_sample(cbits: int) -> bytes:
    """按 4 个顶角的 twist 组合构造一个真实 flat 代表态。

    Args:
        cbits: 0..80 的 twist 编码，每个顶角占一位三进制，取值 0..2。

    Returns:
        底层已还原、顶层按 cbits 拧角的 flat 字节串。
    """
    flat = bytearray(build_solved_flat())
    twists = cbits
    for tri in TOP_CORNERS:
        v = twists % 3
        twists //= 3
        home = (0, tri[1] // (N * N), tri[2] // (N * N))
        if v == 0:
            flat[tri[0]], flat[tri[1]], flat[tri[2]] = home
        elif v == 1:
            flat[tri[1]] = home[0]
            flat[tri[2]] = home[1]
            flat[tri[0]] = home[2]
        else:
            flat[tri[2]] = home[0]
            flat[tri[0]] = home[1]
            flat[tri[1]] = home[2]
    return bytes(flat)


def top_mask(flat: bytes) -> str:
    """把 flat 的顶层 12 格压缩成 U 色指示字符串。

    Args:
        flat: 已完成底层的 24 格 flat。

    Returns:
        长度 12 的 "0"/"1" 字符串，顺序与 KEY_ORDER 一致；1 表示该格是 U 色。
    """
    up = face_colors(flat)[FACE_UP]
    return "".join("1" if flat[pos] == up else "0" for pos in KEY_ORDER)


def build_states() -> dict[str, State]:
    """构造 v3 的 81 个顶层朝向态。

    Returns:
        key 为 12 位 U 色指示、value 为 State 的字典；
        G0 标记 goal，G0 和两个拧角错误态标记 accept。

    Raises:
        RuntimeError: 81 个 twist 组合生成的 key 不唯一。
    """
    samples = {cbits: build_sample(cbits) for cbits in range(N_NODES)}
    keys = {cbits: top_mask(sample) for cbits, sample in samples.items()}
    if len(set(keys.values())) != N_NODES:
        raise RuntimeError("81 个顶层朝向态的 key 不唯一")

    return {
        keys[cbits]: State(
            sample=samples[cbits],
            goal=(cbits == 0),
            accept=(cbits in (0, 1, 2)),
        )
        for cbits in range(N_NODES)
    }


def parse_args() -> argparse.Namespace:
    """解析命令行参数。

    Returns:
        包含 verify 和 max_depth 的 argparse 命名空间。
    """
    parser = argparse.ArgumentParser(description="基于通用搜索工具预计算 v3 顶面查表")
    parser.add_argument("--verify", action="store_true", help="逐跳校验全部 fixed 状态")
    parser.add_argument("--max-depth", type=int, default=6, help="半边深度安全上限")
    return parser.parse_args()


def main() -> None:
    """执行 v3 顶面预计算、校验并导出 v3.pre.json。

    Returns:
        无。

    Raises:
        RuntimeError: 搜索、表项校验或穷举校验失败时抛出。
    """
    args = parse_args()
    t0 = time.perf_counter()

    op_perms = precompute_ops(N, OPS)
    moves = tuple(Move(name=name, perm=tuple(perm)) for name, perm in op_perms)

    states = build_states()
    print(
        f"[states] {len(states)} 个, "
        f"goals {sum(1 for s in states.values() if s.goal)}, "
        f"accept {sum(1 for s in states.values() if s.accept)}"
    )

    problem = Problem(
        n=N,
        locked=tuple(LOCKED),
        states=states,
        moves=moves,
        key_of=top_mask,
        max_half_depth=args.max_depth,
    )
    result = search(problem)
    report = result.report

    for step in report.trace:
        print(
            f"[mitm] 深度 {step.depth}: 新增 {step.added}, "
            f"候选 {step.fresh}, 拒绝 {step.rejected}, "
            f"覆盖 {step.covered}/{step.total}"
        )
    print(
        f"[connect] 半边深度 {report.half_depth}, "
        f"生成元 {report.generators}, 拒绝生成元 {report.rejected_generators}"
    )
    print(f"[dijkstra] 表 {report.entries} 项, 最远 {report.max_cost} 步")
    if report.unreachable:
        print(f"[warn] 不是 goal 可达: {len(report.unreachable)} 个")
    print(f"[timing] search = {report.elapsed_s:.2f}s")

    if args.verify:
        state_report = verify(problem, result)
        print(
            f"[verify] {state_report.passed}/{state_report.entries} "
            f"个状态通过, 最多 {state_report.max_hops} 跳"
        )
        if state_report.failed:
            raise RuntimeError(f"状态校验失败: {state_report.failed}")

    table_json = {key: " ".join(ops) for key, ops in result.table.items()}

    if OUT_PATH.exists():
        old = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        if old == table_json:
            print("[compare] 与现有 v3.pre.json 一致")
        else:
            only_old = set(old) - set(table_json)
            only_new = set(table_json) - set(old)
            changed = sum(1 for key in set(old) & set(table_json) if old[key] != table_json[key])
            print(
                f"[compare] 与现有表不同: 仅旧 {len(only_old)}, "
                f"仅新 {len(only_new)}, ops 不同 {changed}"
            )

    data = json.dumps(table_json, separators=(",", ":"), ensure_ascii=False)
    OUT_PATH.write_text(data, encoding="utf-8")
    print(f"[export] {OUT_PATH}: {len(table_json)} entries, {OUT_PATH.stat().st_size:,} bytes")
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
