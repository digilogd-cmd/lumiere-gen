# -*- coding: utf-8 -*-
"""효과음(2026-12-25): 외부 소리 파일 없이 수식으로 만들어 샷 동작에 맞춰 깐다(시드 고정 — 다시 만들어도 같은 소리).
- 종류는 콘티의 장면 묘사(scene_desc·motion, 영어)에 나오는 '소리 나는 낱말'로 고른다. 낱말이 없으면 안 넣는다.
- 한 샷에 하나, 서로 2.2초 이상 띄움. 장면이 바뀌는 자리에는 아주 작은 '쓱'. 제목이 뜰 때 낮은 '퉁'.
- 크기는 목소리 평균(LUFS)에 맞춰 그보다 작게. 섞을 때 목소리는 누르지 않고 음악만 살짝 비켜 준다(render.mix_voice_music).
- 바꾸기: gen-revise --sfx "S03a_문=bell" / "S03a_문=none" (종류 이름은 KINDS), 끄기: 설정 생성.효과음: false"""
import re
import numpy as np

SR = 48000
GAP = 2.2


def _t(sec):
    return np.arange(int(SR * sec)) / SR


def _env(n, a=0.002, d=0.1):
    x = np.arange(n) / SR
    return np.minimum(1.0, x / max(a, 1e-4)) * np.exp(-np.maximum(0, x - a) / d)


def _band(x, lo, hi):
    """부드러운 대역 거르기(FFT) — 소리 라이브러리 없이."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


def _noise(r, sec, lo, hi):
    return _band(r.standard_normal(int(SR * sec)), lo, hi)


def _tone(f0, f1, sec, d):
    n = int(SR * sec)
    return np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / SR) * _env(n, 0.002, d)


def _hump(n, p=2):
    return np.sin(np.pi * np.arange(n) / n) ** p


def _norm(x):
    return x / (np.abs(x).max() or 1)


def _place(sec, items):
    out = np.zeros(int(SR * sec))
    for at, x in items:
        o = int(at * SR)
        x = x[:max(0, len(out) - o)]
        out[o:o + len(x)] += x
    return out


def tick(r):
    one = lambda hi: _noise(r, .06, 2500 if hi else 1700, 6000 if hi else 4200) * _env(int(.06 * SR), .0005, .008) \
        + .5 * _tone(1800 if hi else 1350, 1800 if hi else 1350, .06, .012)
    return _place(2.0, [(i * .5, _norm(one(i % 2 == 0))) for i in range(4)])


def sparkle(r):
    return _place(1.0, [(i * .06, _tone(f, f, .8, .18) + .3 * _tone(f * 2.76, f * 2.76, .8, .1)) for i, f in enumerate((2093, 2637, 3136))])


def bell(r):
    return sum(a * _tone(f, f, 1.8, d) for f, a, d in ((1180, 1, .55), (2360, .5, .3), (3540, .28, .18), (4980, .15, .1)))


def thud(r):
    n = int(.4 * SR)
    return _norm(_noise(r, .4, 30, 400) * _env(n, .003, .07)) * .6 + _tone(110, 55, .4, .09)


def impact(r):
    n = int(.9 * SR)
    return _tone(95, 42, .9, .22) + .35 * _norm(_noise(r, .9, 60, 1500)) * _env(n, .001, .05)


def swish(r):
    return _noise(r, .45, 900, 5200) * _hump(int(.45 * SR))


def whoosh(r):
    n = int(.6 * SR)
    return _noise(r, .6, 300, 2600) * _hump(n, 3)


def latch(r):
    n = int(.08 * SR)
    a = lambda: _norm(_noise(r, .08, 1700, 7000) * _env(n, .0005, .011))
    return _place(.35, [(0, a()), (.06, .8 * a()), (.09, .5 * _tone(150, 90, .2, .05))])


def knock(r):
    k = lambda: _tone(220, 150, .16, .03) + .4 * _norm(_noise(r, .16, 300, 2500) * _env(int(.16 * SR), .0005, .01))
    return _place(.8, [(0, k()), (.2, .9 * k()), (.4, k())])


def steps(r):
    k = lambda: _norm(_noise(r, .16, 80, 900) * _env(int(.16 * SR), .004, .03))
    return _place(2.0, [(i * .48, (1 if i % 2 else .85) * k()) for i in range(4)])


def paper(r):
    n = int(.4 * SR)
    g = np.interp(np.arange(n), np.linspace(0, n, 14), r.uniform(.2, 1, 14))
    return _noise(r, .4, 1800, 9000) * _hump(n, 1) * g


def shutter(r):
    n = int(.05 * SR)
    a = lambda: _norm(_noise(r, .05, 2200, 9000) * _env(n, .0004, .007))
    return _place(.2, [(0, a()), (.07, .8 * a())])


def projector(r):
    n = int(.03 * SR)
    a = lambda: _norm(_noise(r, .03, 1200, 6000) * _env(n, .0004, .005))
    x = _place(2.4, [(i / 16, a()) for i in range(36)])
    return x * np.minimum(1, np.minimum(np.arange(len(x)), len(x) - np.arange(len(x))) / (.4 * SR))


def machine(r):
    n = int(2.2 * SR)
    t = _t(2.2)
    x = _norm(_noise(r, 2.2, 80, 700)) * (.35 + .65 * np.maximum(0, np.sin(2 * np.pi * 3.2 * t)) ** 3) + .25 * np.sin(2 * np.pi * 62 * t)
    return x * np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (.45 * SR))


def water(r):
    n = int(2.4 * SR)
    g = np.interp(np.arange(n), np.linspace(0, n, 20), r.uniform(.55, 1, 20))
    return _noise(r, 2.4, 350, 4200) * _hump(n, 1) * g


def wind(r):
    n = int(2.6 * SR)
    return _noise(r, 2.6, 140, 900) * _hump(n, 1.3) * (.8 + .2 * np.sin(2 * np.pi * .9 * _t(2.6)))


def fire(r):
    n = int(2.4 * SR)
    x = .25 * _norm(_noise(r, 2.4, 90, 700))
    k = int(.02 * SR)
    for at in np.sort(r.uniform(0, 2.3, 26)):
        o = int(at * SR)
        x[o:o + k] += r.uniform(.2, 1) * _norm(_noise(r, .02, 1500, 8000) * _env(k, .0003, .004))
    return x * _hump(n, .5)


def keys(r):
    n = int(.04 * SR)
    a = lambda: _norm(_noise(r, .04, 1500, 6500) * _env(n, .0005, .007))
    return _place(1.4, [(at, r.uniform(.6, 1) * a()) for at in np.cumsum(r.uniform(.09, .19, 9))])


# 종류: (소리, 목소리 평균보다 몇 dB 작게[피크 기준 +는 큼], 한국어 이름, 고르는 낱말) — 위에서부터 먼저 맞는 것
KINDS = {
    "projector": (projector, -5, "영사기", r"projector|cinematograph|film reel|cranking"),
    "knock": (knock, 0, "문 두드림", r"knock(s|ing)?\b"),
    "latch": (latch, -1, "문고리 철컥", r"door (opens?|opening|swings?|closes?|closing)|(open|slid|clos)(e|es|s|ing|ed)? (open |shut )?(the|a|an|her|his|their) ([\w-]+ ){0,4}door|unlock\w*|gates? (opens?|opening|swing\w*)"),
    "bell": (bell, -4, "종소리", r"\bbells?\b (ring\w*|chim\w*|toll\w*)|ring(s|ing) (a|the) (\w+ )?bell|doorbell"),
    "tick": (tick, -6, "시계 똑딱", r"\bclocks?\b|pocket watch|stopwatch|metronome"),
    "shutter": (shutter, -2, "찰칵", r"takes? (a )?(photo|picture)\w*|taking (a )?(photo|picture)|camera shutter|snapshot"),
    "keys": (keys, -5, "자판", r"\btyp(es|ing)\b|typewriter|keyboard"),
    "paper": (paper, -4, "종이 스륵", r"(turns?|turning|flips?|flipping|unfolds?|unfolding|opens?|opening) (a |the |his |her |their )?(\w+ )?(page|letter|book|map|envelope|newspaper)"),
    "fire": (fire, -7, "불꽃 타닥", r"\bfireplace|campfire|bonfire|burning|flames?\b"),
    "water": (water, -8, "물소리", r"\b(rain|raining|waves?|waterfall|splash\w*|stream|pouring water|river)\b"),
    "wind": (wind, -8, "바람", r"\b(windy|storm|blizzard|gusts?|wind)\b"),
    "machine": (machine, -8, "기계", r"\b(machines?|machinery|engines?|gears?|steam|locomotive|train)\b"),
    "thud": (thud, -1, "툭", r"\b(falls?|falling|drops?|dropping|lands?|landing|crash\w*|slams?|slamming|stamps?|stamping)\b"),
    "steps": (steps, -5, "발소리", r"\b(walk(s|ing)?|footsteps?|strid(es|ing)|marching|climb(s|ing)? (the )?stairs)\b"),
    "sparkle": (sparkle, -6, "반짝", r"\b(sparkl\w*|magic\w*|glitter\w*|twinkl\w*|glow(s|ing) (softly )?to life)\b"),
    "swish": (swish, -6, "휙", r"\b(runs?|running|rush(es|ing)?|leaps?|leaping|jumps?|jumping|spins?|spinning|flies|flying|dash(es|ing)?)\b"),
    "whoosh": (whoosh, -13, "장면 넘김", None),
    "impact": (impact, -3, "제목 퉁", None),
}


def kind_of(text):
    t = (text or "").lower()
    return next((k for k, v in KINDS.items() if v[3] and re.search(v[3], t)), None)


def plan(cuts, shots, title_at=None, over=None, whoosh_on=True):
    """cuts: [{"s","e","shot"}], shots: {id: 콘티 샷} -> [{"t","kind","shot"}]. over: {샷: 종류|"none"}(사람이 고친 것이 먼저)."""
    over, ev, seen, prev_scene = over or {}, [], set(), None
    if title_at is not None:
        ev.append({"t": round(title_at, 2), "kind": "impact", "shot": "제목", "why": "제목이 뜨는 순간"})
    for c in cuts:
        x = shots.get(c["shot"]) or {}
        new_scene = prev_scene is not None and x.get("scene") != prev_scene
        prev_scene = x.get("scene")
        man = over.get(c["shot"])
        k = man if man in KINDS else (None if man else kind_of(f"{x.get('scene_desc', '')} {x.get('motion', '') if x.get('veo') else ''}"))
        if k and not man and sum(e["kind"] == k for e in ev) >= 2:      # 같은 소리는 한 편에 두 번까지(영사기 영상에 영사기 소리만 이어지면 지겹다)
            k = None
        at = c["s"] + (0.55 if new_scene else 0.35)
        if k and c["shot"] not in seen and (man or all(abs(at - e["t"]) >= GAP for e in ev)):
            ev.append({"t": round(at, 2), "kind": k, "shot": c["shot"], "why": "사람이 고름" if man else "장면 묘사 낱말"})
        elif new_scene and whoosh_on and man != "none" and all(abs(c["s"] - e["t"]) >= GAP for e in ev):
            ev.append({"t": round(max(0, c["s"] - 0.18), 2), "kind": "whoosh", "shot": c["shot"], "why": "장면이 바뀜"})
        seen.add(c["shot"])
    return sorted(ev, key=lambda e: e["t"])


def render(events, T, out, ref_lufs=-20.0, level=1.0):
    """-> out(48kHz 스테레오 wav, T초). 이벤트마다 peak_db 를 적어 돌려준다."""
    from ..media import write_wav
    n = int(round(T * SR))
    mix = np.zeros((n, 2), np.float32)
    for i, e in enumerate(events):
        f, rel, name, _ = KINDS[e["kind"]]
        x = _norm(f(np.random.default_rng(1225 + i)))
        db = ref_lufs + 6 + rel + 20 * np.log10(max(0.05, level))      # 말소리 피크는 보통 평균보다 12~18dB 크다 -> 그보다 확실히 작게
        e["peak_db"], e["name"] = round(float(db), 1), name
        x = x * 10 ** (db / 20)
        fade = min(len(x), int(.02 * SR))
        x[-fade:] *= np.linspace(1, 0, fade)
        o = int(e["t"] * SR)
        x = x[:max(0, n - o)]
        pan = 0 if e["kind"] in ("impact", "whoosh") else (-.2 if i % 2 else .2)
        mix[o:o + len(x), 0] += x * np.sqrt(1 - pan)
        mix[o:o + len(x), 1] += x * np.sqrt(1 + pan)
    write_wav(out, (np.clip(mix, -1, 1) * 32767).astype(np.int16), SR)
    return events
