# v4_1_pre.py
#
# 实验版：用「完整 black 魔方 + 多起点 BFS」代替 v4_pre.py 的
# 「F2L 签名 MITM + 逐级加深」。
#
# 目标与 v4 相同：
#   U 面 9 格全部为黄色; 输出 mask -> ops 表.
#
# 算法:
#   1. 初始节点: v4 的 1296 个顶层朝向态, 转成完整 54 格 flat
#      (F2L 为已还原颜色, 顶层 21 格为 yellow / black=6).
#   2. 终端: v4 的 6 个终端 (G0 + 5 个错误态).
#   3. 多起点 BFS:
#      - 所有 1296 个初始 flat 同时作为 BFS 起点;
#      - 每层扩展一步, 保留 seen[state] = (source, path, depth);
#      - 同一个 state 被不同 source 到达时, 两段路径拼成一条连接词;
#      - 连接词属于 F2L 稳定子群, 作为生成元加入并查集.
#   4. 终止: 1296 个节点都连到某个终端.
#   5. Dijkstra: 从 G0 求最短路, 生成 v4_1.pre.json.
#
# 注意:
#   - 这是实验脚本, 输出到 v4_1.pre.json, 不覆盖 v4.pre.json;
#   - BFS 是完整 54 格匹配, 不做 F2L 签名匹配;
#   - 资源保护: MAX_LEVEL / MAX_SEEN, 避免 level 4 爆内存.
#
# 运行:
#   uv run v4_1_pre.py --verify
import argparse
import importlib.util
import json
import operator
import time
from pathlib import Path

from config import (
    FACE_BACK,
    FACE_DOWN,
    FACE_FRONT,
    FACE_LEFT,
    FACE_RIGHT,
    FACE_UP,
    YELLOW,
)
from utils import OPS_FACE


def _load_v4():
    path = Path(__file__).with_name("v4_pre.py")
    spec = importlib.util.spec_from_file_location("v4pre", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载 v4_pre.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v4 = _load_v4()

# ---------- 常量 ----------
BLACK = 6
OUT_PATH = str(Path(__file__).resolve().parent / "v4_1.pre.json")
MAX_LEVEL = 4  # 资源保护; 正常应在 level 3 连通
MAX_SEEN = 4_000_000  # 资源保护

# 路径编码: code = base32(depth 个 move), depth <= 4
SRC_SHIFT = 23
DEPTH_SHIFT = 20
CODE_MASK = (1 << 20) - 1
PATH_BITS = 5
PATH_MASK = 31

OPPOSITE_FACE = {
    FACE_UP: FACE_DOWN,
    FACE_DOWN: FACE_UP,
    FACE_LEFT: FACE_RIGHT,
    FACE_RIGHT: FACE_LEFT,
    FACE_FRONT: FACE_BACK,
    FACE_BACK: FACE_FRONT,
}
# 同轴相对面的规范顺序: L->R, F->B, U->D
FACE_ORDER = {
    FACE_LEFT: 0,
    FACE_RIGHT: 1,
    FACE_FRONT: 0,
    FACE_BACK: 1,
    FACE_UP: 0,
    FACE_DOWN: 1,
}


def full_cube_bytes(ind: tuple[int, ...]) -> bytes:
    """把 v4 的 54 格黄色指示转成完整 black flat."""
    flat = list(v4.flatten(v4.build_solved_cube()))
    for pos in v4.TOP_POS:
        flat[pos] = YELLOW if ind[pos] else BLACK
    return bytes(flat)


def _build_inverse_moves(op_perms) -> dict[int, int]:
    perm_to_idx = {perm: i for i, (_, perm) in enumerate(op_perms)}
    inv: dict[int, int] = {}
    for i, (_, perm) in enumerate(op_perms):
        inv[i] = perm_to_idx[v4.inverse_perm(perm)]
    return inv


def _perm_of_word(word: tuple[int, ...], op_perms) -> tuple[int, ...]:
    perm = v4.IDENTITY
    for m in word:
        perm = v4.compose_perm(perm, op_perms[m][1])
    return perm


def _decode_path(code: int, depth: int) -> tuple[int, ...]:
    path = [0] * depth
    for i in range(depth - 1, -1, -1):
        path[i] = code & PATH_MASK
        code >>= PATH_BITS
    return tuple(path)


def _inverse_path(path: tuple[int, ...], inverse_move: dict[int, int]) -> tuple[int, ...]:
    return tuple(inverse_move[m] for m in reversed(path))


def _allowed(prev_move: int, move: int) -> bool:
    """不允许连续同面; 同轴相对面只允许规范顺序."""
    if prev_move < 0:
        return True
    prev_face = OPS_FACE[prev_move]
    face = OPS_FACE[move]
    if face == prev_face:
        return False
    if face == OPPOSITE_FACE[prev_face]:
        return FACE_ORDER[face] > FACE_ORDER[prev_face]
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="v4_1 实验: 完整 black 匹配 + 多起点 BFS")
    parser.add_argument(
        "--verify", action="store_true", help="校验 20736 个 F2L 合法状态 (默认关闭)"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    t0 = time.perf_counter()
    last = t0

    def lap(label: str) -> None:
        nonlocal last
        now = time.perf_counter()
        print(f"[timing] {label} = {now - last:.2f}s")
        last = now

    op_perms = v4.precompute_ops(3, v4.OPS)
    getters = {m: operator.itemgetter(*op_perms[m][1]) for m in v4.SEARCH_MOVES}
    inverse_move = _build_inverse_moves(op_perms)

    masks = v4.build_masks()
    terminals = v4.build_terminals()
    if len(masks) != v4.N_NODES:
        raise RuntimeError(f"节点数 {len(masks)} != {v4.N_NODES}")
    if len(set(terminals)) != 6 or not all(t in masks for t in terminals):
        raise RuntimeError("终端构造失败")

    # 初始状态: 1296 个完整 black flat
    initial: list[tuple[bytes, int]] = []
    seen: dict[bytes, int] = {}
    for mask, ind in masks.items():
        state = full_cube_bytes(ind)
        packed = mask << SRC_SHIFT  # depth=0, code=0
        initial.append((state, packed))
        if state in seen:
            raise RuntimeError("初始完整 flat 出现重复")
        seen[state] = packed

    uf = v4.TerminalUnionFind(masks.keys(), terminals)
    gens: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    trans: list[dict[int, int]] = []
    perm_to_gen: dict[tuple[int, ...], int] = {}
    stats = {"collisions": 0, "new_gens": 0, "bad_words": 0}
    max_connect_len = 0

    def handle_collision(word: tuple[int, ...]) -> None:
        nonlocal max_connect_len
        stats["collisions"] += 1
        perm = _perm_of_word(word, op_perms)
        if perm == v4.IDENTITY:
            return
        if perm in perm_to_gen:
            idx = perm_to_gen[perm]
            if len(word) < len(gens[idx][0]):
                gens[idx] = (word, perm)
            return
        if not v4.fixes_f2l(perm):
            stats["bad_words"] += 1
            return

        mapping: dict[int, int] = {}
        for mask, ind in masks.items():
            new_mask = v4._indicator_to_mask(v4._apply_indicator(ind, perm))
            mapping[mask] = new_mask
        if len(set(mapping.values())) != len(masks):
            raise RuntimeError("生成元在 mask 上不是双射")

        perm_to_gen[perm] = len(gens)
        gens.append((word, perm))
        trans.append(mapping)
        stats["new_gens"] += 1
        for a, b in mapping.items():
            if uf.union(a, b):
                max_connect_len = max(max_connect_len, len(word))

    lap("setup")

    frontier = list(initial)
    stop = False
    for level in range(1, MAX_LEVEL + 1):
        t_level = time.perf_counter()
        next_frontier: list[tuple[bytes, int]] = []
        new_states = 0
        for state, packed in frontier:
            src = packed >> SRC_SHIFT
            depth = (packed >> DEPTH_SHIFT) & 7
            code = packed & CODE_MASK
            prev_move = (code & PATH_MASK) if depth else -1
            for move in v4.SEARCH_MOVES:
                if not _allowed(prev_move, move):
                    continue
                new_state = bytes(getters[move](state))
                new_code = (code << PATH_BITS) | move
                new_packed = (src << SRC_SHIFT) | ((depth + 1) << DEPTH_SHIFT) | new_code
                old = seen.get(new_state)
                if old is None:
                    seen[new_state] = new_packed
                    next_frontier.append((new_state, new_packed))
                    new_states += 1
                    if len(seen) > MAX_SEEN:
                        raise RuntimeError(f"seen 超过 {MAX_SEEN:,}, 停止")
                else:
                    old_src = old >> SRC_SHIFT
                    if old_src == src:
                        continue
                    old_depth = (old >> DEPTH_SHIFT) & 7
                    old_code = old & CODE_MASK
                    path_new = _decode_path(new_code, depth + 1)
                    path_old = _decode_path(old_code, old_depth)
                    word = path_new + _inverse_path(path_old, inverse_move)
                    handle_collision(word)
                    if uf.terminated:
                        stop = True
                        break
            if stop:
                break
        print(
            f"[bfs] level {level}: 新状态 {new_states:,}, seen {len(seen):,}, "
            f"碰撞 {stats['collisions']:,}, 生成元 {len(gens)}, "
            f"covered {uf.covered}/{uf.total}, 用时 {time.perf_counter() - t_level:.1f}s"
        )
        if stop or uf.terminated:
            break
        frontier = next_frontier
        if not frontier:
            raise RuntimeError("BFS frontier 为空但尚未连通")

    if not uf.terminated:
        raise RuntimeError(
            f"多起点 BFS 在 level {MAX_LEVEL} 未连通: covered {uf.covered}/{uf.total}"
        )

    max_gen_len = max(len(seq) for seq, _ in gens)
    print(
        f"[bfs] 连通完成: 生成元 {len(gens)}, "
        f"max_gen_len {max_gen_len}, max_connect_len {max_connect_len}, "
        f"seen {len(seen):,}, bad_words {stats['bad_words']}"
    )
    lap("bfs")

    g0_mask = terminals[0]
    dist, nxt = v4.dijkstra_to_goal(masks, g0_mask, gens, trans)
    reachable = sum(1 for m in masks if dist[m] < 10**9)
    print(f"[dijkstra] G0 连通类节点 = {reachable}")
    lap("dijkstra")

    table = v4.build_table(masks, g0_mask, gens, dist, nxt)
    lap("table")
    if args.verify:
        gen_perms = [perm for _, perm in gens]
        states = v4.build_state_graph(tuple(v4.flatten(v4.build_solved_cube())), gen_perms)
        print(f"[graph] F2L 合法状态 = {len(states):,}")
        lap("state_graph")
        v4.verify_table(table, states, op_perms)
        lap("verify")

    max_ops = max(len(v.split()) for v in table.values())
    data = json.dumps(table, separators=(",", ":"), ensure_ascii=False)
    Path(OUT_PATH).write_text(data, encoding="utf-8")
    print(
        f"[export] {OUT_PATH}: {len(table)} entries, {Path(OUT_PATH).stat().st_size:,} bytes, "
        f"max_ops {max_ops}"
    )
    lap("export")
    print(f"[timing] total = {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
