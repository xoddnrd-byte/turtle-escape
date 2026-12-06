"""
거북이 탈출 (Turtle Escape) - TurtleGraphics 퍼즐 게임

해변에서 엉켜 있는 거북이 가족을 바다로 내보내 배에 태우는 게임.
- 거북이를 클릭하면 엄마 거북이가 바라보는 방향으로 가족 전체가 걸어 나간다.
- 앞이 막혀 있으면 나갈 수 없다.
- 나간 거북이는 같은 색 배에 타고, 색이 다르면 해변 대기 칸(5칸)에서 기다린다.
- 대기 칸이 꽉 차면 실패!
- 1단계는 튜토리얼(대기 칸 5칸), 2·3단계는 본게임(대기 칸 4칸)

조작: 마우스 클릭(거북이 내보내기) / H(힌트) / R(다시 하기) / 스페이스(다음)
실행: python main.py
"""
import os
import sys
import time
import turtle

from game_logic import Board, make_dock, HEADING, BOAT_CAP, solve
from levels import LEVELS

# ─────────────────────────────── 설정 ───────────────────────────────
WIDTH, HEIGHT = 620, 820
CELL = 52                       # 격자 한 칸 크기(px)
BOARD_TOP = 150                 # 판 윗변 y좌표
FRAMES = 3                      # 한 칸 이동에 쓰는 프레임 수
FRAME_MS = 20                   # 프레임 간격(ms)
HINTS_PER_STAGE = 3

FONT = "Malgun Gothic" if sys.platform.startswith("win") else "Noto Sans CJK KR"

COLORS = ["#e74c3c", "#3b82f6", "#22c55e", "#facc15"]   # 빨강 파랑 초록 노랑
COLOR_NAMES = ["빨강", "파랑", "초록", "노랑"]
SAND = "#f6e7c1"
TILE = "#f1d59b"
TILE_LINE = "#e0bf7c"
SEA = "#4fa3d9"
SEA_DARK = "#3a86bd"
NAVY = "#12324a"                # 바다 위 글씨용 진한 남색

HIGHSCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

# ─────────────────────────────── 화면 ───────────────────────────────
screen = turtle.Screen()
screen.setup(WIDTH, HEIGHT)
screen.title("거북이 탈출 - Turtle Escape")
screen.bgcolor(SAND)
screen.tracer(0)                # 자동 그리기 끄기 → update()로 한 번에 그림


def make_pen():
    """그리기 전용 거북이 (모양은 숨김)"""
    p = turtle.Turtle()
    p.hideturtle()
    p.penup()
    p.speed(0)
    return p


bg_pen = make_pen()      # 배경, 판, 대기 칸 (스테이지마다 한 번)
dock_pen = make_pen()    # 배, 대기 칸 손님 (상태가 바뀔 때마다)
hud_pen = make_pen()     # 상단 정보 (1초마다)
msg_pen = make_pen()     # 안내 문구, 팝업
link_pen = make_pen()    # 가족을 잇는 끈
dock_pen.shape("turtle")

# 거북이 객체 재사용 풀 (터틀 객체는 지울 수 없으므로 숨겨 두고 다시 씀)
turtle_pool = []


def get_turtle():
    for t in turtle_pool:
        if not t.isvisible():
            return t
    t = turtle.Turtle()
    t.shape("turtle")
    t.penup()
    t.speed(0)
    turtle_pool.append(t)
    return t


# ─────────────────────────────── 게임 상태 ───────────────────────────────
class Game:
    def __init__(self):
        self.state = "title"     # title / play / anim / clear / fail / end
        self.stage = 0
        self.score = 0
        self.stage_start_score = 0
        self.total_time = 0
        self.best = load_best()

    # 스테이지 시작
    def start_stage(self, idx):
        self.stage = idx
        self.level = LEVELS[idx]
        self.board = Board(self.level)
        self.dock = make_dock(self.level)
        # 화면 표시용 배/대기 칸 상태 (이벤트를 하나씩 재생하며 갱신)
        self.view = {"idx": 0, "seats": 0, "slots": [], "boat_x": 0}
        self.removed = []
        self.hints = HINTS_PER_STAGE
        self.stage_time = 0
        self.stage_start_score = self.score
        self.left = -self.board.cols * CELL / 2
        self.top = BOARD_TOP

        for t in turtle_pool:
            t.hideturtle()
        self.fam_turtles = {}
        for fid, fam in self.board.families.items():
            self.fam_turtles[fid] = self.place_family(fam)

        msg_pen.clear()
        draw_background(self)
        draw_links(self)
        draw_dock(self)
        draw_hud(self)
        self.state = "play"
        screen.update()
        self.flash_message(stage_name(idx), 900)

    def place_family(self, fam):
        ts = []
        cells = fam["cells"]
        for i, (r, c) in enumerate(cells):
            t = get_turtle()
            color = COLORS[fam["color"]]
            if i == 0:                       # 엄마 거북이: 크고 테두리 진하게
                t.shapesize(1.9, 1.9, 3)
                t.color("#3b2a1a", color)
                t.setheading(HEADING[fam["dir"]])
            else:                            # 새끼 거북이: 작고 앞 거북이를 바라봄
                t.shapesize(1.35, 1.35, 2)
                t.color("#6b5132", color)
                pr, pc = cells[i - 1]
                t.goto(*self.cell_xy(r, c))
                t.setheading(t.towards(*self.cell_xy(pr, pc)))
            t.goto(*self.cell_xy(r, c))
            t.showturtle()
            ts.append(t)
        return ts

    # 좌표 변환
    def cell_xy(self, r, c):
        return (self.left + c * CELL + CELL / 2, self.top - r * CELL - CELL / 2)

    def xy_cell(self, x, y):
        c = int((x - self.left) // CELL)
        r = int((self.top - y) // CELL)
        return r, c

    # ─────────── 클릭 처리 ───────────
    def click(self, x, y):
        if self.state == "title":
            self.score = 0
            self.total_time = 0
            self.start_stage(0)
        elif self.state == "play":
            r, c = self.xy_cell(x, y)
            if not self.board.inside(r, c):
                return
            fid = self.board.family_at(r, c)
            if fid is None:
                return
            blocker = self.board.blocker(fid)
            if blocker is None:
                self.release(fid)
            else:
                self.bump(fid, blocker)
        elif self.state in ("clear", "end"):
            self.next()
        elif self.state == "fail":
            self.retry()

    def next(self):
        if self.state == "clear":
            if self.stage + 1 < len(LEVELS):
                self.start_stage(self.stage + 1)
            else:
                self.finish_game()
        elif self.state == "end":
            self.state = "title"
            draw_title(self)

    def retry(self):
        if self.state in ("play", "fail"):
            self.score = self.stage_start_score
            self.start_stage(self.stage)

    # ─────────── 막혔을 때: 움찔 + 막은 가족 빨간 테두리 ───────────
    def bump(self, fid, blocker):
        head = self.fam_turtles[fid][0]
        hx, hy = head.position()
        self.state = "anim"
        moves = [4, 8, 4, 0]

        for t in self.fam_turtles[blocker]:
            t.pencolor("red")
        screen.update()

        def step(i):
            if i < len(moves):
                head.goto(hx, hy)
                head.forward(moves[i])
                screen.update()
                screen.ontimer(lambda: step(i + 1), 40)
            else:
                head.goto(hx, hy)
                screen.ontimer(restore, 250)

        def restore():
            for t in self.fam_turtles.get(blocker, []):
                t.pencolor("#3b2a1a" if t is self.fam_turtles[blocker][0] else "#6b5132")
            self.state = "play"
            screen.update()

        step(0)

    # ─────────── 뚫렸을 때: 가족이 한 칸씩 걸어 나감 ───────────
    def release(self, fid):
        self.state = "anim"
        steps = self.board.exit_steps(fid)
        fam = self.board.remove(fid)
        self.removed.append(fid)
        ts = self.fam_turtles.pop(fid)
        draw_links(self)

        def run(k, f):
            if k >= len(steps) - 1:
                for t in ts:
                    t.hideturtle()
                screen.update()
                self.after_exit(fam)
                return
            a, b = steps[k], steps[k + 1]
            ratio = (f + 1) / FRAMES
            for i, t in enumerate(ts):
                if not t.isvisible():
                    continue
                x0, y0 = self.cell_xy(*a[i])
                x1, y1 = self.cell_xy(*b[i])
                if f == 0 and a[i] != b[i]:
                    t.goto(x0, y0)
                    t.setheading(t.towards(x1, y1))
                t.goto(x0 + (x1 - x0) * ratio, y0 + (y1 - y0) * ratio)
                # 판 밖(바다)으로 완전히 나가면 사라짐
                if f == FRAMES - 1 and not self.board.inside(*b[i]):
                    t.hideturtle()
            screen.update()
            if f + 1 < FRAMES:
                screen.ontimer(lambda: run(k, f + 1), FRAME_MS)
            else:
                screen.ontimer(lambda: run(k + 1, 0), FRAME_MS)

        run(0, 0)

    def after_exit(self, fam):
        self.score += 10 * len(fam["cells"])
        events = self.dock.add_family(fam)
        self.play_events(events)

    # ─────────── 배/대기 칸 이벤트를 하나씩 화면에 재생 ───────────
    def play_events(self, events):
        v = self.view
        if not events:
            self.check_end()
            return
        ev, rest = events[0], events[1:]
        kind = ev[0]
        cont = lambda: self.play_events(rest)

        if kind == "board":
            v["seats"] += 1
            draw_dock(self)
            screen.ontimer(cont, 90)
        elif kind == "slot":
            v["slots"].append(ev[1])
            draw_dock(self)
            screen.ontimer(cont, 90)
        elif kind == "from_slot":
            v["slots"].pop(ev[2])
            v["seats"] += 1
            draw_dock(self)
            screen.ontimer(cont, 120)
        elif kind == "depart":
            self.score += 30
            self.slide_boat(0, WIDTH, lambda: self._next_boat(cont))
        elif kind == "arrive":
            v["boat_x"] = -WIDTH
            self.slide_boat(-WIDTH, 0, cont)
        elif kind == "fail":
            v["slots"].append(ev[1])
            draw_dock(self, overflow=True)
            self.state = "fail"
            # 팝업이 가려지지 않도록 판 위 거북이와 끈을 숨김
            for ts in self.fam_turtles.values():
                for t in ts:
                    t.hideturtle()
            link_pen.clear()
            draw_popup("대기 칸이 꽉 찼어요!", "클릭하거나 R 키를 눌러 다시 도전", "#c0392b")
            screen.update()

    def _next_boat(self, cont):
        self.view["idx"] += 1
        self.view["seats"] = 0
        cont()

    def slide_boat(self, x0, x1, done, n=12):
        def step(i):
            self.view["boat_x"] = x0 + (x1 - x0) * i / n
            draw_dock(self)
            if i < n:
                screen.ontimer(lambda: step(i + 1), 18)
            else:
                done()
        step(1)

    def check_end(self):
        if not self.board.families:
            self.stage_clear()
        else:
            self.state = "play"
            draw_hud(self)
            screen.update()

    # ─────────── 스테이지 클리어 / 게임 종료 ───────────
    def stage_clear(self):
        time_bonus = max(0, 300 - self.stage_time * 2)
        self.score += 200 + time_bonus
        self.total_time += self.stage_time
        self.state = "clear"
        draw_hud(self)
        last = self.stage + 1 >= len(LEVELS)
        if self.stage == 0:
            # 튜토리얼만 하고 끝내지 않도록 본게임이 남았다는 걸 알려 줌
            next_slots = LEVELS[1]["slots"]
            draw_popup("튜토리얼 완료!",
                       f"본게임은 대기 칸이 {next_slots}칸!   |   클릭해서 STAGE 2",
                       "#d35400")
        else:
            draw_popup(f"STAGE {self.stage + 1} CLEAR!",
                       f"시간 보너스 +{time_bonus}   |   클릭해서 {'결과 보기' if last else '다음 스테이지'}",
                       "#1e8449")
        screen.update()

    def finish_game(self):
        new_best = self.score > self.best
        if new_best:
            self.best = self.score
            save_best(self.score)
        self.state = "end"
        for t in turtle_pool:
            t.hideturtle()
        bg_pen.clear()
        dock_pen.clear()
        hud_pen.clear()
        msg_pen.clear()
        link_pen.clear()
        msg_pen.goto(0, 120)
        msg_pen.color("#3b2a1a")
        msg_pen.write("모든 거북이가 바다로 떠났어요!", align="center", font=(FONT, 24, "bold"))
        msg_pen.goto(0, 40)
        msg_pen.write(f"최종 점수  {self.score}", align="center", font=(FONT, 30, "bold"))
        msg_pen.goto(0, -10)
        m, s = divmod(self.total_time, 60)
        msg_pen.write(f"총 시간 {m:02d}:{s:02d}", align="center", font=(FONT, 16, "normal"))
        msg_pen.goto(0, -60)
        msg_pen.color("#c0392b" if new_best else "#3b2a1a")
        msg_pen.write("★ 최고 기록 갱신! ★" if new_best else f"최고 기록  {self.best}",
                      align="center", font=(FONT, 18, "bold"))
        msg_pen.goto(0, -140)
        msg_pen.color("#7a6040")
        msg_pen.write("클릭하면 처음 화면으로", align="center", font=(FONT, 14, "normal"))
        screen.update()

    # ─────────── 힌트: 풀이 탐색으로 지금 내보내면 좋은 가족을 반짝임 ───────────
    def hint(self):
        if self.state != "play" or self.hints <= 0:
            return
        order = solve(self.level, self.removed, self.dock)
        if not order:
            self.flash_message("이 상태에서는 깰 수 없어요 (R: 다시 하기)", 1500)
            return
        self.hints -= 1
        self.score = max(0, self.score - 30)
        draw_hud(self)
        ts = self.fam_turtles[order[0]]

        def blink(i):
            for t in ts:
                t.pencolor("white" if i % 2 == 0 else "#3b2a1a")
                t.shapesize(outline=4 if i % 2 == 0 else 2)
            screen.update()
            if i < 5:
                screen.ontimer(lambda: blink(i + 1), 180)
            else:
                for j, t in enumerate(ts):
                    t.pencolor("#3b2a1a" if j == 0 else "#6b5132")
                    t.shapesize(outline=3 if j == 0 else 2)
                screen.update()

        blink(0)

    # ─────────── 타이머 ───────────
    def tick(self):
        if self.state in ("play", "anim"):
            self.stage_time += 1
            draw_hud(self)
            screen.update()
        screen.ontimer(self.tick, 1000)

    def flash_message(self, text, ms):
        msg_pen.clear()
        msg_pen.goto(0, self.top - self.board.rows * CELL / 2 - 20)
        msg_pen.color("#3b2a1a")
        msg_pen.write(text, align="center", font=(FONT, 30, "bold"))
        screen.update()

        def hide():
            if self.state in ("play", "anim"):
                msg_pen.clear()
                screen.update()
        screen.ontimer(hide, ms)


# ─────────────────────────────── 그리기 함수 ───────────────────────────────
def rect(pen, x, y, w, h, fill, outline=None, width=1):
    """(x, y)를 왼쪽 위 꼭짓점으로 하는 사각형"""
    pen.goto(x, y)
    pen.setheading(0)
    pen.color(outline or fill, fill)
    pen.pensize(width)
    pen.pendown()
    pen.begin_fill()
    for side in (w, h, w, h):
        pen.forward(side)
        pen.right(90)
    pen.end_fill()
    pen.penup()


def draw_background(g):
    bg_pen.clear()
    # 상단 정보 막대
    rect(bg_pen, -WIDTH / 2, HEIGHT / 2, WIDTH, HEIGHT / 2 - 335, "#24506f")
    # 상단 바다 (배가 다니는 곳)
    rect(bg_pen, -WIDTH / 2, 335, WIDTH, 95, SEA)
    rect(bg_pen, -WIDTH / 2, 252, WIDTH, 8, SEA_DARK)
    # 대기 칸
    n_slots = g.dock.slot_count
    bg_pen.goto(slot_x(0, n_slots) - 40, 190)
    bg_pen.color("#7a6040")
    bg_pen.write("대기 칸", align="right", font=(FONT, 12, "bold"))
    for i in range(n_slots):
        x = slot_x(i, n_slots)
        rect(bg_pen, x - 27, 227, 54, 54, "#fff6e0", "#c9a66b", 2)
    # 판 둘레 바다 + 모래 판
    rows, cols = g.board.rows, g.board.cols
    pad = 16
    rect(bg_pen, g.left - pad, g.top + pad, cols * CELL + pad * 2, rows * CELL + pad * 2, SEA)
    for r in range(rows):
        for c in range(cols):
            fill = TILE if (r + c) % 2 == 0 else "#efcf8f"
            rect(bg_pen, g.left + c * CELL, g.top - r * CELL, CELL, CELL, fill, TILE_LINE)
    # 튜토리얼 도움말
    if g.stage == 0:
        tips = ["TIP  지금 와 있는 배와 같은 색 거북이부터 내보내 보세요",
                "색이 다른 거북이는 대기 칸에 쌓여요. 오른쪽 위 '다음 배' 순서도 확인!"]
        bg_pen.color("#8a5a1c")
        for i, tip in enumerate(tips):
            bg_pen.goto(0, g.top - rows * CELL - 62 - i * 28)
            bg_pen.write(tip, align="center", font=(FONT, 12, "bold" if i == 0 else "normal"))
    # 조작 안내
    bg_pen.goto(0, -385)
    bg_pen.color("#7a6040")
    bg_pen.write("클릭: 거북이 내보내기    H: 힌트    R: 다시 하기",
                 align="center", font=(FONT, 11, "normal"))


def draw_links(g):
    """같은 가족끼리 끈으로 이어서 어느 새끼가 어느 엄마 가족인지 보이게 한다."""
    link_pen.clear()
    for fam in g.board.families.values():
        if len(fam["cells"]) < 2:
            continue
        link_pen.color(COLORS[fam["color"]])
        link_pen.pensize(7)
        link_pen.goto(*g.cell_xy(*fam["cells"][0]))
        link_pen.pendown()
        for cell in fam["cells"][1:]:
            link_pen.goto(*g.cell_xy(*cell))
        link_pen.penup()


def slot_x(i, n):
    """대기 칸 n개 중 i번째 칸의 x좌표 (가운데 정렬)"""
    return (i - (n - 1) / 2) * 66


def stage_name(idx):
    return "TUTORIAL" if idx == 0 else f"STAGE {idx + 1}"


def draw_dock(g, overflow=False):
    """배와 대기 칸 손님, 다음 배 순서를 다시 그린다."""
    v = g.view
    dock_pen.clear()
    boats = g.level["boats"]
    bx = v["boat_x"]
    by = 292
    if v["idx"] < len(boats):
        color = COLORS[boats[v["idx"]]]
        # 배 몸체 (사다리꼴)
        dock_pen.goto(bx - 110, by + 8)
        dock_pen.setheading(0)
        dock_pen.color("#5b3a1e", color)
        dock_pen.pensize(3)
        dock_pen.pendown()
        dock_pen.begin_fill()
        dock_pen.goto(bx + 110, by + 8)
        dock_pen.goto(bx + 85, by - 28)
        dock_pen.goto(bx - 85, by - 28)
        dock_pen.goto(bx - 110, by + 8)
        dock_pen.end_fill()
        dock_pen.penup()
        # 좌석 3개 + 탄 거북이
        for s in range(BOAT_CAP):
            sx = bx + (s - 1) * 58
            dock_pen.goto(sx, by + 12)
            dock_pen.dot(40, "#fdf2dc")
            if s < v["seats"]:
                dock_pen.goto(sx, by + 14)
                dock_pen.setheading(90)
                dock_pen.shapesize(1.3, 1.3, 2)
                dock_pen.color("#3b2a1a", color)
                dock_pen.stamp()
        dock_pen.goto(bx, by - 26)
        dock_pen.color("#3b2a1a")
        dock_pen.write(f"{COLOR_NAMES[boats[v['idx']]]} 배", align="center", font=(FONT, 10, "bold"))

    # 다음 배 미리보기 (왼쪽부터 차례로 옴)
    dock_pen.goto(WIDTH / 2 - 122, 308)
    dock_pen.color(NAVY)
    dock_pen.write("다음 배", font=(FONT, 13, "bold"))
    for k in range(1, 4):
        j = v["idx"] + k
        if j < len(boats):
            x = WIDTH / 2 - 106 + (k - 1) * 38
            dock_pen.goto(x, 286)
            dock_pen.dot(30, "#3b2a1a")          # 진한 갈색 테두리
            dock_pen.dot(23, COLORS[boats[j]])
            if k > 1:                            # 순서를 알려 주는 작은 화살표
                ax = x - 19
                dock_pen.goto(ax - 3, 291)
                dock_pen.color(NAVY)
                dock_pen.begin_fill()
                dock_pen.goto(ax - 3, 281)
                dock_pen.goto(ax + 4, 286)
                dock_pen.goto(ax - 3, 291)
                dock_pen.end_fill()
    dock_pen.goto(-WIDTH / 2 + 16, 308)
    dock_pen.color(NAVY)
    remain = len(boats) - v["idx"]
    dock_pen.write(f"남은 배 {remain}척", font=(FONT, 13, "bold"))

    # 대기 칸 손님
    n_slots = g.dock.slot_count
    for i, col in enumerate(v["slots"]):
        if i >= n_slots:
            break
        dock_pen.goto(slot_x(i, n_slots), 200)
        dock_pen.setheading(90)
        dock_pen.shapesize(1.3, 1.3, 2)
        dock_pen.color("#3b2a1a", COLORS[col])
        dock_pen.stamp()
    if overflow:
        dock_pen.goto(slot_x(n_slots - 1, n_slots) + 60, 190)
        dock_pen.color("#c0392b")
        dock_pen.write("✖", align="center", font=(FONT, 22, "bold"))
    screen.update()


def draw_hud(g):
    hud_pen.clear()
    hud_pen.color("white")
    hud_pen.goto(-WIDTH / 2 + 16, 365)
    hud_pen.write(f"{stage_name(g.stage)} ({g.stage + 1}/{len(LEVELS)})", font=(FONT, 14, "bold"))
    m, s = divmod(g.stage_time, 60)
    hud_pen.goto(-60, 365)
    hud_pen.write(f"⏱ {m:02d}:{s:02d}", font=(FONT, 14, "bold"))
    hud_pen.goto(50, 365)
    hud_pen.write(f"점수 {g.score}", font=(FONT, 14, "bold"))
    hud_pen.goto(WIDTH / 2 - 100, 365)
    hud_pen.write(f"힌트 {g.hints}", font=(FONT, 14, "bold"))


def draw_popup(title, sub, color):
    msg_pen.clear()
    rect(msg_pen, -230, 60, 460, 130, "#fffaf0", color, 4)
    msg_pen.goto(0, 10)
    msg_pen.color(color)
    msg_pen.write(title, align="center", font=(FONT, 24, "bold"))
    msg_pen.goto(0, -35)
    msg_pen.color("#5b4630")
    msg_pen.write(sub, align="center", font=(FONT, 12, "normal"))


def draw_title(g):
    for t in turtle_pool:
        t.hideturtle()
    bg_pen.clear()
    dock_pen.clear()
    hud_pen.clear()
    msg_pen.clear()
    link_pen.clear()
    rect(bg_pen, -WIDTH / 2, -170, WIDTH, 250, SEA)
    # 장식용 거북이 행렬
    demo = [("#e74c3c", -150), ("#3b82f6", -40), ("#22c55e", 70), ("#facc15", 180)]
    for col, x in demo:
        for k in range(3):
            t = get_turtle()
            t.shapesize(*((2.2, 2.2, 3) if k == 0 else (1.5, 1.5, 2)))
            t.color("#3b2a1a", col)
            t.setheading(0)
            t.goto(x - k * 30, 160)
            t.showturtle()
    msg_pen.color("#3b2a1a")
    msg_pen.goto(0, 250)
    msg_pen.write("거북이 탈출", align="center", font=(FONT, 44, "bold"))
    msg_pen.goto(0, 215)
    msg_pen.write("TURTLE ESCAPE", align="center", font=(FONT, 14, "bold"))
    lines = [
        "엉켜 있는 거북이 가족을 바다로 내보내 배에 태워 주세요!",
        "",
        "• 거북이를 클릭하면 엄마가 바라보는 방향으로 가족이 걸어 나가요",
        "• 앞이 막혀 있으면 나갈 수 없어요",
        "• 같은 색 배가 있으면 바로 타고, 없으면 대기 칸에서 기다려요",
        "• 대기 칸이 꽉 차면 실패!",
        "",
        "튜토리얼 1판 + 본게임 2판 (본게임은 대기 칸이 줄어요)",
    ]
    msg_pen.color("#3b2a1a")   # 밝은 모래색 배경에서 잘 보이도록 제목과 같은 진한 갈색
    for i, line in enumerate(lines):
        msg_pen.goto(-250, 45 - i * 28)
        msg_pen.write(line, font=(FONT, 13, "bold" if i in (0, 7) else "normal"))
    msg_pen.color("#3b2a1a")
    msg_pen.goto(0, -240)
    msg_pen.write("클릭하거나 스페이스를 눌러 시작", align="center", font=(FONT, 18, "bold"))
    msg_pen.goto(0, -280)
    msg_pen.write(f"최고 기록  {g.best}", align="center", font=(FONT, 13, "normal"))
    screen.update()


# ─────────────────────────────── 최고 기록 ───────────────────────────────
def load_best():
    try:
        with open(HIGHSCORE_FILE, encoding="utf-8") as fp:
            return int(fp.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_best(score):
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as fp:
            fp.write(str(score))
    except OSError:
        pass


# ─────────────────────────────── 실행 ───────────────────────────────
game = Game()


def on_space():
    if game.state == "title":
        game.click(0, 0)
    else:
        game.next()


screen.onscreenclick(game.click)
screen.onkey(game.hint, "h")
screen.onkey(game.hint, "H")
screen.onkey(game.retry, "r")
screen.onkey(game.retry, "R")
screen.onkey(on_space, "space")
screen.listen()

draw_title(game)
game.tick()

if __name__ == "__main__":
    turtle.mainloop()
