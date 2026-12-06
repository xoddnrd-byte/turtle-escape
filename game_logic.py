"""
게임 규칙 로직 (화면과 분리된 순수 파이썬 코드)

- 거북이 가족이 판 밖으로 나갈 수 있는지 판정
- 나간 거북이를 배에 태우거나 해변 대기 칸에 앉히기
- 판이 풀리는지 탐색(DFS) + 힌트 계산
"""

# 방향: (행 변화, 열 변화) / 터틀 heading 각도
DIRS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
HEADING = {"U": 90, "D": 270, "L": 180, "R": 0}

SLOT_COUNT = 5   # 해변 대기 칸 수 (기본값, 스테이지마다 "slots"로 바꿀 수 있음)
BOAT_CAP = 3     # 배 한 척 정원


# ─────────────────────────────── 판 ───────────────────────────────
class Board:
    """판 위의 거북이 가족들과 칸 점유 상태를 관리한다."""

    def __init__(self, level):
        self.rows = level["rows"]
        self.cols = level["cols"]
        # 가족: {id, color, dir, cells(머리 → 꼬리)}
        self.families = {}
        for i, f in enumerate(level["families"]):
            self.families[i] = {
                "id": i,
                "color": f["color"],
                "dir": f["dir"],
                "cells": [tuple(c) for c in f["cells"]],
            }
        self.occ = {}  # (행, 열) → 가족 id
        for fam in self.families.values():
            for cell in fam["cells"]:
                self.occ[cell] = fam["id"]

    def inside(self, r, c):
        return 0 <= r < self.rows and 0 <= c < self.cols

    def family_at(self, r, c):
        return self.occ.get((r, c))

    def blocker(self, fid):
        """나가는 길을 막는 첫 번째 가족 id. 길이 뚫려 있으면 None."""
        fam = self.families[fid]
        dr, dc = DIRS[fam["dir"]]
        r, c = fam["cells"][0]
        r, c = r + dr, c + dc
        while self.inside(r, c):
            other = self.occ.get((r, c))
            if other is not None and other != fid:
                return other
            r, c = r + dr, c + dc
        return None

    def free_families(self):
        return [fid for fid in self.families if self.blocker(fid) is None]

    def remove(self, fid):
        fam = self.families.pop(fid)
        for cell in fam["cells"]:
            if self.occ.get(cell) == fid:
                del self.occ[cell]
        return fam

    def exit_steps(self, fid):
        """가족이 판 밖으로 완전히 나갈 때까지의 위치 변화(한 칸씩)를 계산한다.
        뒤 거북이는 앞 거북이가 있던 자리로 이동한다 (스네이크 방식)."""
        fam = self.families[fid]
        dr, dc = DIRS[fam["dir"]]
        pos = list(fam["cells"])
        steps = [list(pos)]
        while any(self.inside(r, c) for r, c in pos):
            hr, hc = pos[0]
            pos = [(hr + dr, hc + dc)] + pos[:-1]
            steps.append(list(pos))
        return steps


# ─────────────────────────── 배와 대기 칸 ───────────────────────────
class Dock:
    """배 순서(큐)와 해변 대기 칸(리스트)을 관리한다."""

    def __init__(self, boats, slot_count=SLOT_COUNT):
        self.boats = list(boats)  # 배 색깔 순서 (큐)
        self.slot_count = slot_count  # 이 스테이지의 대기 칸 수
        self.idx = 0              # 지금 정박 중인 배 번호
        self.seats = 0            # 지금 배에 탄 거북이 수
        self.slots = []           # 대기 칸에 앉은 거북이 색깔들
        self.failed = False

    def current(self):
        return self.boats[self.idx] if self.idx < len(self.boats) else None

    def copy(self):
        d = Dock(self.boats, self.slot_count)
        d.idx, d.seats, d.slots, d.failed = self.idx, self.seats, list(self.slots), self.failed
        return d

    def key(self):
        return (self.idx, self.seats, tuple(sorted(self.slots)))

    def _depart_if_full(self, events):
        while self.seats == BOAT_CAP:
            events.append(("depart", self.boats[self.idx]))
            self.idx += 1
            self.seats = 0
            color = self.current()
            if color is None:
                return
            events.append(("arrive", color))
            # 대기 칸에서 같은 색 거북이가 새 배로 옮겨 탄다
            i = 0
            while i < len(self.slots) and self.seats < BOAT_CAP:
                if self.slots[i] == color:
                    self.slots.pop(i)
                    self.seats += 1
                    events.append(("from_slot", color, i))
                else:
                    i += 1

    def add(self, color):
        """거북이 한 마리를 받는다. 발생한 이벤트 목록을 돌려준다."""
        events = []
        if color == self.current() and self.seats < BOAT_CAP:
            self.seats += 1
            events.append(("board", color))
            self._depart_if_full(events)
        elif len(self.slots) < self.slot_count:
            self.slots.append(color)
            events.append(("slot", color))
        else:
            self.failed = True
            events.append(("fail", color))
        return events

    def add_family(self, fam):
        """가족 전체(머리부터 꼬리 순서)를 받는다."""
        events = []
        for _ in fam["cells"]:
            events += self.add(fam["color"])
            if self.failed:
                break
        return events

    def done(self):
        return self.idx >= len(self.boats)


def make_dock(level):
    """스테이지 데이터로 Dock을 만든다 (대기 칸 수는 스테이지마다 다를 수 있음)."""
    return Dock(level["boats"], level.get("slots", SLOT_COUNT))


# ─────────────────────────── 풀이 탐색 ───────────────────────────
def _board_from(level, removed):
    b = Board(level)
    for fid in removed:
        b.remove(fid)
    return b


def solve(level, removed=(), dock=None, limit=200000):
    """깊이 우선 탐색으로 클리어 가능한 순서를 찾는다.
    찾으면 가족 id 순서 리스트, 못 찾으면 None."""
    n = len(level["families"])
    sizes = [len(f["cells"]) for f in level["families"]]
    colors = [f["color"] for f in level["families"]]
    full = (1 << n) - 1
    start_mask = 0
    for fid in removed:
        start_mask |= 1 << fid
    if dock is None:
        dock = make_dock(level)

    # 막힘 관계 미리 계산: blocks[j] = j가 나가려면 먼저 빠져야 하는 가족들(비트마스크)
    base = Board(level)
    need = [0] * n
    for j in range(n):
        fam = base.families[j]
        dr, dc = DIRS[fam["dir"]]
        r, c = fam["cells"][0]
        r, c = r + dr, c + dc
        while base.inside(r, c):
            o = base.occ.get((r, c))
            if o is not None and o != j:
                need[j] |= 1 << o
            r, c = r + dr, c + dc

    dead = set()
    count = [0]

    def dfs(mask, d):
        if mask == full:
            return []
        key = (mask, d.key())
        if key in dead:
            return None
        count[0] += 1
        if count[0] > limit:
            return None
        for j in range(n):
            if mask >> j & 1:
                continue
            if need[j] & ~mask:
                continue  # 아직 막혀 있음
            nd = d.copy()
            for _ in range(sizes[j]):
                nd.add(colors[j])
                if nd.failed:
                    break
            if nd.failed:
                continue
            rest = dfs(mask | (1 << j), nd)
            if rest is not None:
                return [j] + rest
        dead.add(key)
        return None

    return dfs(start_mask, dock.copy())
