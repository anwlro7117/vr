"""야구장 평면 모양 (그라운드·관중석이 함께 쓴다). 블렌더 좌표: X = 1루 쪽, Y = 외야 쪽.

게임(baseball-vr.html) 값: 마운드 14, 베이스 간격 18.3, 펜스 60 (게임용으로 실제보다 작은 구장).
"""
import math
from mathutils import Vector

SQ = math.sqrt(0.5)
MOUND = 14.0
BASE = 18.3
FENCE = 60.0
BEHIND = 9.5       # 홈 뒤 백스톱 벽까지
OFF = 12.0         # 파울 라인에서 관중석 앞 벽까지
FILLET = 8.0
B1 = (BASE * SQ, BASE * SQ)
B2 = (0.0, BASE * 2 * SQ)
B3 = (-BASE * SQ, BASE * SQ)


def line_pt(side, t, off):
    """side=+1 1루 라인, -1 3루 라인. t = 홈에서 라인 따라 거리, off = 바깥쪽(파울 지역) 거리."""
    return (side * SQ * t + side * SQ * off, SQ * t - SQ * off)


def corner(side):
    # 바깥쪽 평행선이 y = -BEHIND 와 만나는 점
    t = (-BEHIND / SQ) + OFF
    return line_pt(side, t, OFF)


def front_raw():
    """관중석 앞 벽 꺾은선 (3루 끝 → 홈 뒤 → 1루 끝)."""
    return [line_pt(-1, FENCE, OFF), corner(-1), corner(1), line_pt(1, FENCE, OFF)]


def pole(side):
    return (side * FENCE * SQ, FENCE * SQ)


def fence_arc(n=90):
    """1루 폴 → 중견수 → 3루 폴."""
    pts = []
    for i in range(n + 1):
        a = math.radians(45 - 90 * i / n)
        pts.append((FENCE * math.sin(a), FENCE * math.cos(a)))
    return pts


def field_poly(front_pts):
    """경기장 안쪽(그라운드) 다각형."""
    pts = [(p.x, p.y) if isinstance(p, Vector) else p for p in front_pts]
    pts += fence_arc()[0:]
    return pts
