"""
판 생성기 + 검사기

1) '거꾸로 쌓기'로 거북이 가족을 배치한다.
   새로 놓는 가족의 나가는 길에 기존 가족이 없도록 놓으면,
   '나중에 놓은 가족부터 꺼내는 순서'가 항상 존재한다 → 이동만으로는 반드시 풀린다.
2) 색깔과 배 순서를 정한다. (색깔별 거북이 수는 배 정원 3의 배수)
3) solve()로 실제로 클리어 가능한지 확인하고,
   simulate.py의 가상 플레이어(무작위/초보/보통)의 클리어율로 난이도를 맞춘다.

실행: python level_maker.py  →  levels.py 생성
"""
import random
import pprint

from game_logic import DIRS, BOAT_CAP, Board, solve
from simulate import clear_rate, p_random, p_color, p_careful, p_thinker

# 스테이지 설정: 판 크기, 색 수, 가족 크기 범위, 채우는 비율, 대기 칸 수,
# 그리고 가상 플레이어별 목표 클리어율 범위 (simulate.py 참고)
#   rand = 무작위 클릭, color = 배 색만 보는 초보, careful = 다음 배까지 보는 보통
#   thinker = 세 수 앞을 보는 고수의 최소 클리어율 (어렵지만 억지스럽지 않게)
STAGES = [
    # 1단계 = 튜토리얼: 규칙만 알면 깨지는 판
    dict(rows=6, cols=6, colors=3, size=(1, 3), fill=0.55, slots=5, thinker=0.99,
         goal=dict(rand=(0.35, 0.60), color=(0.95, 1.0), careful=(0.99, 1.0))),
    # 2단계: 대기 칸 4칸, '다음 배'를 봐도 가끔 막히는 판
    dict(rows=7, cols=7, colors=4, size=(1, 4), fill=0.75, slots=4, thinker=0.95,
         goal=dict(rand=(0.0, 0.08), color=(0.15, 0.40), careful=(0.60, 0.85))),
    # 3단계: 대기 칸 4칸, 몇 수 앞을 생각해야 하는 판
    dict(rows=8, cols=8, colors=4, size=(2, 4), fill=0.80, slots=4, thinker=0.70,
         goal=dict(rand=(0.0, 0.02), color=(0.02, 0.15), careful=(0.20, 0.40))),
]


def path_clear(occ, rows, cols, head, d, body):
    dr, dc = DIRS[d]
    r, c = head[0] + dr, head[1] + dc
    while 0 <= r < rows and 0 <= c < cols:
        if (r, c) in occ or (r, c) in body:
            return False
        r, c = r + dr, c + dc
    return True


def make_shape(rnd, occ, rows, cols, size_rng):
    """가족 하나의 모양(머리 위치, 방향, 몸통)을 무작위로 만든다."""
    for _ in range(60):
        head = (rnd.randrange(rows), rnd.randrange(cols))
        if head in occ:
            continue
        d = rnd.choice("UDLR")
        dr, dc = DIRS[d]
        size = rnd.randint(*size_rng)
        body = [head]
        # 첫 몸통은 머리 바로 뒤 (화살표처럼 보이게)
        prev_dir = (-dr, -dc)
        ok = True
        while len(body) < size:
            r, c = body[-1]
            options = []
            # 직진을 조금 더 선호, 가끔 꺾기
            for mv in [prev_dir, prev_dir, (prev_dir[1], prev_dir[0]), (-prev_dir[1], -prev_dir[0])]:
                nr, nc = r + mv[0], c + mv[1]
                if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in occ and (nr, nc) not in body:
                    options.append(mv)
            if len(body) == 1:
                options = [mv for mv in options if mv == prev_dir]
            if not options:
                ok = False
                break
            mv = rnd.choice(options)
            prev_dir = mv
            body.append((r + mv[0], c + mv[1]))
        if not ok:
            continue
        if path_clear(occ, rows, cols, head, d, set(body)):
            return d, body
    return None


def make_board(rnd, cfg):
    rows, cols = cfg["rows"], cfg["cols"]
    occ = set()
    fams = []
    target = int(rows * cols * cfg["fill"])
    misses = 0
    while len(occ) < target and misses < 300:
        shape = make_shape(rnd, occ, rows, cols, cfg["size"])
        if shape is None:
            misses += 1
            continue
        d, body = shape
        fams.append({"dir": d, "cells": [list(c) for c in body]})
        occ.update(body)
    return fams


def trim_to_multiple(rnd, fams):
    """전체 거북이 수가 3의 배수가 되도록 몇몇 가족의 꼬리를 잘라낸다.
    (몸통을 줄이면 빈 칸만 늘어나므로 풀 수 있다는 성질은 그대로 유지된다)"""
    total = sum(len(f["cells"]) for f in fams)
    while total % BOAT_CAP:
        cands = [f for f in fams if len(f["cells"]) > 1]
        rnd.choice(cands)["cells"].pop()
        total -= 1


def color_families(rnd, fams, ncolors):
    """색깔별 거북이 수가 3의 배수가 되도록 색을 칠한다."""
    for _ in range(5000):
        totals = [0] * ncolors
        for f in fams:
            f["color"] = rnd.randrange(ncolors)
            totals[f["color"]] += len(f["cells"])
        if all(t % BOAT_CAP == 0 and t > 0 for t in totals):
            return totals
    return None


def boats_from_play(rnd, level):
    """무작위로 가능한 진행 순서를 하나 정하고, 그 순서에서 색깔별로
    거북이가 3마리씩 모이는 시점대로 배 순서를 만든다."""
    b = Board(level)
    count = {}
    boats = []
    while b.families:
        fam = b.remove(rnd.choice(b.free_families()))
        for _ in fam["cells"]:
            col = fam["color"]
            count[col] = count.get(col, 0) + 1
            if count[col] % BOAT_CAP == 0:
                boats.append(col)
    return boats


def make_level(seed, cfg, swaps):
    """swaps: 배 순서를 몇 번 뒤섞을지 (클수록 어려워짐)"""
    rnd = random.Random(seed)
    fams = make_board(rnd, cfg)
    trim_to_multiple(rnd, fams)
    if color_families(rnd, fams, cfg["colors"]) is None:
        return None
    level = {"rows": cfg["rows"], "cols": cfg["cols"], "slots": cfg["slots"],
             "families": fams, "boats": []}
    boats = boats_from_play(rnd, level)
    for _ in range(swaps):
        i, j = rnd.randrange(len(boats)), rnd.randrange(len(boats))
        boats[i], boats[j] = boats[j], boats[i]
    level["boats"] = boats
    if solve(level) is None:
        return None
    return level


def measure(level, trials, seed):
    return {
        "rand": clear_rate(level, p_random, trials, seed),
        "color": clear_rate(level, p_color, trials, seed),
        "careful": clear_rate(level, p_careful, trials, seed),
    }


def miss(rates, goal):
    """목표 범위에서 얼마나 벗어났는지 (0이면 모두 범위 안)"""
    total = 0
    for k, (lo, hi) in goal.items():
        total += max(0, lo - rates[k], rates[k] - hi)
    return total


def main():
    levels = []
    for si, cfg in enumerate(STAGES):
        best = None
        for seed in range(1000 * (si + 1), 1000 * (si + 1) + 600):
            for swaps in range(0, 13, 2):
                level = make_level(seed, cfg, swaps)
                if level is None:
                    continue
                m = miss(measure(level, 120, seed), cfg["goal"])
                if m == 0:   # 후보 → 더 많이 돌려서 다시 확인 + 고수는 깰 수 있는지 확인
                    m = miss(measure(level, 600, seed + 1), cfg["goal"])
                    if m == 0:
                        m = max(0, cfg["thinker"] - clear_rate(level, p_thinker, 60, seed))
                if best is None or m < best[0]:
                    best = (m, seed, level)
                if m == 0:
                    break
            if best and best[0] == 0:
                break
        if best is None:
            raise SystemExit(f"Stage {si+1} 판을 찾지 못했습니다")
        m, seed, level = best
        rates = measure(level, 2000, 7)
        rates["thinker"] = clear_rate(level, p_thinker, 200, 7)
        n_turtles = sum(len(f["cells"]) for f in level["families"])
        print(f"Stage {si+1}: seed={seed} 가족 {len(level['families'])} / 거북이 {n_turtles} / "
              f"배 {len(level['boats'])} / 클리어율 무작위 {rates['rand']:.0%}, "
              f"초보 {rates['color']:.0%}, 보통 {rates['careful']:.0%}, 고수 {rates['thinker']:.0%} "
              f"(목표 오차 {m:.2f})")
        level["seed"] = seed
        level["clear_rates"] = {k: round(v, 2) for k, v in rates.items()}
        levels.append(level)

    with open("levels.py", "w", encoding="utf-8") as fp:
        fp.write('"""level_maker.py로 생성한 스테이지 데이터 (직접 수정하지 마세요)"""\n\n')
        fp.write("LEVELS = " + pprint.pformat(levels, width=100, compact=True) + "\n")
    print("levels.py 저장 완료")


if __name__ == "__main__":
    main()
