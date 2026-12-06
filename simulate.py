"""
가상 플레이어로 스테이지 난이도를 재는 시뮬레이션

사람이 실제로 쓸 법한 전략 4가지를 코드로 만들어 각 판을 수천 번 플레이시키고,
전략별 클리어율을 구한다. (level_maker.py가 판을 고를 때도 이 수치를 쓴다)

실행: python simulate.py
"""
import random

from game_logic import Board, make_dock


def play(level, pick, rnd):
    """pick 전략으로 한 판을 끝까지 플레이한다. 클리어하면 True."""
    b, d = Board(level), make_dock(level)
    while b.families and not d.failed:
        d.add_family(b.remove(pick(b, d, rnd)))
    return not d.failed


def _size(b, fid):
    return len(b.families[fid]["cells"])


def p_random(b, d, rnd):
    """무작위: 나갈 수 있는 가족을 아무거나 누른다"""
    return rnd.choice(b.free_families())


def p_color(b, d, rnd):
    """초보: 지금 배와 같은 색이 있으면 그걸, 없으면 아무거나"""
    free = b.free_families()
    same = [f for f in free if b.families[f]["color"] == d.current()]
    return rnd.choice(same or free)


def p_careful(b, d, rnd):
    """보통: 같은 색 우선 → 없으면 '다음 배' 3척 색 중 작은 가족 → 그것도 없으면 가장 작은 가족"""
    free = b.free_families()
    same = [f for f in free if b.families[f]["color"] == d.current()]
    if same:
        return rnd.choice(same)
    for col in d.boats[d.idx + 1:d.idx + 4]:
        cand = [f for f in free if b.families[f]["color"] == col]
        if cand:
            m = min(_size(b, f) for f in cand)
            return rnd.choice([f for f in cand if _size(b, f) == m])
    m = min(_size(b, f) for f in free)
    return rnd.choice([f for f in free if _size(b, f) == m])


def _lookahead(b, d, depth):
    """앞으로 depth수를 실패 없이 둘 수 있으면 그때 대기 칸에 남는 최소 수, 없으면 None"""
    if depth == 0 or not b.families:
        return len(d.slots)
    best = None
    for f in b.free_families():
        d1 = d.copy()
        d1.add_family(b.families[f])
        if d1.failed:
            continue
        fam = b.remove(f)
        res = _lookahead(b, d1, depth - 1)
        b.families[f] = fam                 # 되돌리기
        for cell in fam["cells"]:
            b.occ[cell] = f
        if res is not None and (best is None or res < best):
            best = res
    return best


def p_thinker(b, d, rnd, depth=3):
    """고수: 세 수 앞까지 실제로 둬 보고, 막히지 않으면서 대기 칸이 가장 덜 차는 수를 고른다"""
    free = b.free_families()
    best, best_score = [], None
    for f in free:
        d1 = d.copy()
        d1.add_family(b.families[f])
        if d1.failed:
            continue
        fam = b.remove(f)
        res = _lookahead(b, d1, depth - 1)
        b.families[f] = fam
        for cell in fam["cells"]:
            b.occ[cell] = f
        if res is None:
            continue
        score = (res, len(d1.slots))
        if best_score is None or score < best_score:
            best, best_score = [f], score
        elif score == best_score:
            best.append(f)
    return rnd.choice(best or free)


PLAYERS = [
    ("무작위 클릭", p_random),
    ("배 색만 보는 초보", p_color),
    ("다음 배까지 보는 보통", p_careful),
    ("세 수 앞을 보는 고수", p_thinker),
]


def clear_rate(level, pick, trials=300, seed=0):
    rnd = random.Random(seed)
    return sum(play(level, pick, rnd) for _ in range(trials)) / trials


def main():
    from levels import LEVELS
    for i, lv in enumerate(LEVELS):
        turtles = sum(len(f["cells"]) for f in lv["families"])
        print(f"\nSTAGE {i + 1}  ({lv['rows']}x{lv['cols']}, 가족 {len(lv['families'])}, "
              f"거북이 {turtles}, 배 {len(lv['boats'])}, 대기 칸 {lv['slots']})")
        for name, pick in PLAYERS:
            trials = 200 if pick is p_thinker else 2000   # 고수는 계산이 오래 걸려서 적게
            print(f"  {name:<12} 클리어율 {clear_rate(lv, pick, trials, 7):6.1%}")


if __name__ == "__main__":
    main()
