# -*- coding: utf-8 -*-
"""생성형 ⑥ 영상 클립 [브라우저]: 콘티에서 고른 핵심 샷만 Flow 영상(Veo, 그림 -> 영상). 크레딧 한도(생성.영상_클립_한도) 안에서.
받은 클립은 워터마크를 지워(delogo) video/S번호.mp4. 못 만든(포기) 샷은 조립 때 그림 + 켄 번즈로."""
import os
from ..core import ROOT, jdump, probe_duration, probe_video
from ..gates import Gate
from ..gen import jobs as J, plan
from ..gen.common import brief, gcfg

LABEL = "영상 클립(브라우저)"
VERSION = 1
DEPS = ["gen_storyboard"]


def inputs(P):
    try:
        return [[s["id"], s["프롬프트"], s["레퍼런스_작업"]] for s in plan.video_specs(P)] + [plan.received(P, "video")] + [bool(brief(P).get("fixtures")), gcfg(P.cfg)["영상_클립_한도"]]
    except Exception:
        return None


def clip_sheet(clips, out, n=10, h=200):
    """클립마다 한 줄, 고르게 뽑은 프레임(사람·Claude 가 눈으로 볼 것)."""
    import cv2
    import numpy as np
    from ..media import imwrite
    rows = []
    for _, f in clips:
        cap = cv2.VideoCapture(f)
        N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        want = set(np.linspace(0, max(0, N - 1), n).astype(int).tolist())
        ims, i = [], 0
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            if i in want:
                ims.append(cv2.resize(fr, (int(fr.shape[1] * h / fr.shape[0]), h), interpolation=cv2.INTER_AREA))
            i += 1
        cap.release()
        if ims:
            rows.append(np.hstack(ims))
    if not rows:
        return None
    w = max(r.shape[1] for r in rows)
    imwrite(out, np.vstack([cv2.copyMakeBorder(r, 0, 4, 0, w - r.shape[1], cv2.BORDER_CONSTANT) for r in rows]), [cv2.IMWRITE_JPEG_QUALITY, 84])
    return out


def run(P, d):
    J.ensure(P, "video", plan.video_specs(P))
    plan.fill_or_wait(P, "video", "영상")
    js = J.of_kind(P, "video")
    info = []
    for j in js:
        f = j["받을위치"]
        if j["상태"] == "완료" and os.path.exists(f):
            w, h, fps = probe_video(f)
            info.append({"shot": j["샷"], "file": P.rel(f), "dur": round(probe_duration(f), 2), "size": [w, h], "fps": round(fps, 2), "wm": j.get("워터마크")})
        else:
            info.append({"shot": j["샷"], "file": None, "fallback": "그림 + 켄 번즈", "why": j.get("메모", "")})
            P.ev.log(f"샷 {j['샷']} 영상 클립 없음 -> 그림 + 켄 번즈로", "warn")
    sheet = clip_sheet([(x["shot"], os.path.join(ROOT, x["file"])) for x in info if x.get("file")], os.path.join(d, "클립_확인.jpg"))
    if sheet:
        P.ev.preview("gen_clips", P.rel(sheet), "영상 클립 넘겨 보기(0.5초마다) — 얼굴·물건 개수·겹쳐 녹는 화면 확인")
    jdump({"clips": info}, os.path.join(d, "video.json"))
    lim = int(gcfg(P.cfg)["영상_클립_한도"])
    got = [x for x in info if x.get("file")]
    G = Gate(P, "gen_video", d)
    G.check("영상 크레딧 한도", len(js) <= lim, f"{len(js)}클립", f"≤ {lim}")
    G.check("받은 클립 길이 1초 이상", all(x["dur"] >= 1.0 for x in got), ", ".join(f"{x['dur']}초" for x in got) or "없음", "≥ 1초")
    G.check("받은 클립 해상도(짧은 쪽 ≥ 480px)", all(min(x["size"]) >= 480 for x in got),
            ", ".join(f"{x['size'][0]}x{x['size'][1]}" for x in got) or "없음", "≥ 480px")
    G.check("워터마크 처리 표시", all(x.get("wm") for x in got), f"표시 없음 {sum(1 for x in got if not x.get('wm'))}개", "0개")
    G.check("못 만든 클립 없음", len(got) == len(info), f"{len(info) - len(got)}개 켄 번즈로 대체", "0개", hard=False)
    G.finish()
    return {"clips": len(got), "fallback": len(info) - len(got)}
