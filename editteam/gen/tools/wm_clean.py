# -*- coding: utf-8 -*-
"""Flow 그림 ✦ 워터마크 지우기(2026-10-08 첫판, 2026-12-25 1K·2K 자리 다시 잼).
투명도 지도(_wm_alpha_flow1k.npy, 64x64)는 Flow 1K 그림 107장을 겹쳐 뽑은 것. 그림 크기에 맞춰 키워 쓴다.
별 자리는 그림의 긴 변에 비례해 두 곳뿐이다(받은 원본 60여 장 실측 — 오른쪽·아래 가장자리에서 별 가운데까지):
  옛 자리 = 긴 변 x 0.0710 (1376 -> 98px, 1600 -> 113px) / 새 자리 = 긴 변 x 0.0943 (1376 -> 129px, 2720 -> 257px)
그 두 곳 근처만 찾고, 별 모양이 아니면 '못 찾음'(None)으로 원본을 그대로 둔다 —
예전엔 140px 구석 전체에서 가장 비슷한 곳을 골라 2K 그림의 멀쩡한 바닥에 자국을 만들었다(12월 실측)."""
import os
import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ANCHORS = (0.0710, 0.0943)
MIN_SCORE = 0.16


def _hp(x, s):
    return x - cv2.GaussianBlur(x, (0, 0), 6 * s)


def find(a):
    """a: RGB uint8. -> {"score","p","x","y"}(왼쪽 위) / None."""
    al0 = np.load(os.path.join(HERE, "_wm_alpha_flow1k.npy")).astype(np.float32)
    h, w = a.shape[:2]
    L = max(h, w)
    s = L / 1376
    g = _hp(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32), s)
    best = None
    for k in (0.9, 0.95, 1.0, 1.05, 1.1):
        p = int(round(64 * s * k))
        t = _hp(cv2.resize(al0, (p, p), interpolation=cv2.INTER_AREA if p < 64 else cv2.INTER_CUBIC), s)
        for an in ANCHORS:
            m = max(2, int(round(1.3 * s)))          # 실측 자리는 1~2px 안에서만 흔들린다(넓히면 별 없는 그림의 무늬를 잡는다)
            x, y = int(round(w - an * L - p / 2)), int(round(h - an * L - p / 2))
            x0, y0, x1, y1 = x - m, y - m, x + p + m, y + p + m
            if x0 < 0 or y0 < 0 or x1 > w or y1 > h:
                continue
            _, v, _, loc = cv2.minMaxLoc(cv2.matchTemplate(g[y0:y1, x0:x1], t, cv2.TM_CCOEFF_NORMED))
            if best is None or v > best["score"]:
                best = {"score": float(v), "p": p, "x": x0 + loc[0], "y": y0 + loc[1]}
    return best if best and best["score"] >= MIN_SCORE else None


def clean(src, dst):
    """-> {"x","y","gain","edge"} (찾은 자리, edge = 가장자리에서 별 가운데까지) / 못 찾거나 그림이 작으면 None(그대로 저장)."""
    im = np.asarray(Image.open(src).convert("RGB"))
    h, w = im.shape[:2]
    f = find(im) if min(w, h) >= 300 else None
    if not f:
        Image.fromarray(im).save(dst)
        return None
    p, x0, y0 = f["p"], f["x"], f["y"]
    al0 = np.load(os.path.join(HERE, "_wm_alpha_flow1k.npy")).astype(np.float32)
    al0 = np.clip(cv2.resize(al0, (p, p), interpolation=cv2.INTER_AREA if p < 64 else cv2.INTER_CUBIC), 0, 1)
    r = max(1, int(round(p / 64)))
    k = np.ones((3, 3), np.uint8)
    m = (al0 > 0.03).astype(np.uint8)
    edge = (cv2.dilate(m, k, iterations=2 * r) - cv2.erode(m, k, iterations=r)) * 255
    a = im.astype(np.float32)
    s, q = p / 64, 8 * r                               # 둘레 q 만큼 넓게 보고 잔상을 잰다
    ys, xs = slice(max(0, y0 - q), min(h, y0 + p + q)), slice(max(0, x0 - q), min(w, x0 + p + q))
    tpl = np.zeros((h, w), np.float32)[ys, xs]
    ty, tx = y0 - ys.start, x0 - xs.start
    tpl[ty:ty + p, tx:tx + p] = al0
    tpl = _hp(tpl, s)
    best = None
    for g in np.arange(0.6, 2.0, 0.05):               # 같은 자리라도 진하기는 그림마다 다르다 — 지운 자리에 별 무늬가 안 남는 세기를 고른다
        al = np.clip(al0 * g, 0, 0.95)[..., None]
        rr = np.clip((a[y0:y0 + p, x0:x0 + p] - 255 * al) / np.maximum(1 - al, 1e-3), 0, 255)
        around = a[ys, xs].mean(2)
        around[ty:ty + p, tx:tx + p] = rr.mean(2)
        d = abs(float((_hp(around, s) * tpl).sum()))
        if best is None or d < best[0]:
            best = (d, float(g), rr)
    # 별 모양 점수가 낮을 땐 한 번 더 따진다: 진하기가 말이 안 되거나 Flow 화면비가 아니면(이어 붙인 시트 등) 별이 아니다 -> 원본 그대로
    if f["score"] < 0.3 and (best[1] < 0.75 or max(h, w) / min(h, w) > 1.9):
        Image.fromarray(im).save(dst)
        return None
    a[y0:y0 + p, x0:x0 + p] = best[2]
    mask = np.zeros((h, w), np.uint8)
    mask[y0:y0 + p, x0:x0 + p] = edge
    out = cv2.inpaint(cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2BGR), mask, 2 * r, cv2.INPAINT_TELEA)
    Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)).save(dst)
    return {"x": int(x0), "y": int(y0), "gain": round(best[1], 2), "edge": [int(w - x0 - p / 2), int(h - y0 - p / 2)]}
