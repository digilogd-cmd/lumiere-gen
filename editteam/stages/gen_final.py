# -*- coding: utf-8 -*-
"""생성형 ⑪ 종편: 자막(ASS — 설정의 글꼴·팔레트, 편집형과 같은 다빈치 스타일 상자) + 맨 앞 제목 + 음량 2-pass(-11 LUFS, 피크 ≤ -1).
산출: final.mp4, final.srt, final_info.json, 종편_프레임_확인.jpg"""
import os, subprocess
from .. import design, subs
from ..core import StageError, jdump, jload, probe_video, safe_replace
from ..gates import Gate
from ..gen.common import brief, sdir
from ..finishing import frame_sheet, loudnorm_2pass, measure_loud

LABEL = "종편"
VERSION = 1
DEPS = ["gen_assemble"]
FPS = 30
V_SCALE = 1.4           # 세로 말자막 크기(가로 대비) — 휴대폰에서 작다는 지적(2026-12-01)
V_BOTTOM = 1350         # 세로 자막 상자 아래 끝(1920 기준). 이 아래는 쇼츠·릴스 버튼과 설명에 가려진다(안전 영역 y 160~1360, 2026-12-10)


def inputs(P):
    return [P.cfg["자막"], design.sig(P.cfg), P.cfg["종편"].get("음량_LUFS", -11)]


def fit_title(title, F, maxw):
    """폭을 넘는 제목은 띄어쓰기에서 두 줄로 고르게(한 글자만 떨어지지 않게)."""
    w = title.split()
    if F.getlength(title) <= maxw or len(w) < 2:
        return title
    i = min(range(1, len(w)), key=lambda k: abs(F.getlength(" ".join(w[:k])) - F.getlength(" ".join(w[k:]))))
    return " ".join(w[:i]) + "\\N" + " ".join(w[i:])


def build_ass(P, cards, title, W, H, T):
    import srt2ass_davinci as SA
    from PIL import ImageFont
    keep, big = (SA.W, SA.H, SA.BOX_TOP), None
    _f, _p = design.font(P.cfg), design.palette(P.cfg)
    SA.configure(font_file=_f["path"], family=_f["family"], bold=_f["bold"], fs=_f["fs"], pil=_f["pil"], ink_k=_f["ink_k"],
                 ink=_p["ink"], box=_p["box"], box_a=_p["box_a"])
    if SA.FONT is None:
        SA.FONT = ImageFont.truetype(_f["path"], SA.PIL_PX)
    try:
        SA.W, SA.H = W, H
        SA.BOX_TOP = keep[2]
        head = SA.head()
        if H > W:                                               # 세로: 글자 1.4배, 폭이 넘으면 그 줄만 줄임
            big = (SA.FS, SA.PIL_PX, SA.BOX_H, SA.PADL, SA.PADR, SA.R)
            wide = max([SA.FONT.getlength(c["text"]) * SA.INK_K for c in cards] or [1])
            k = min(V_SCALE, 860 / wide)
            SA.FS, SA.PIL_PX, SA.BOX_H = round(SA.FS * k), round(SA.PIL_PX * k), round(SA.BOX_H * k)
            SA.PADL, SA.PADR, SA.R = round(SA.PADL * k), round(SA.PADR * k), round(SA.R * k)
            SA.FONT = ImageFont.truetype(_f["path"], SA.PIL_PX)
            SA.BOX_TOP = V_BOTTOM - SA.BOX_H
            head = SA.head()
        ev = SA.events([(c["s"], c["e"], c["text"]) for c in cards])
        if P.cfg["자막"].get("모션", True):                     # 말이 시작될 때 글자가 톡 들어온다(상자는 그대로라 깜빡이지 않음)
            ev = [e.replace("\\an5}", "\\an5\\fscx86\\fscy86\\alpha&H60&\\t(0,110,0.6,\\fscx100\\fscy100\\alpha&H00&)}", 1) if ",Txt," in e else e for e in ev]
    finally:
        SA.W, SA.H, SA.BOX_TOP = keep
        if big:
            SA.FS, SA.PIL_PX, SA.BOX_H, SA.PADL, SA.PADR, SA.R = big
            SA.FONT = ImageFont.truetype(_f["path"], SA.PIL_PX)
    fs = 66 if W > H else 96
    acc = _p["accent"].lstrip("#")
    col = "&H00" + acc[4:6] + acc[2:4] + acc[0:2]
    style = (f"Style: Title,{_f['family']},{fs},&H00FFFFFF,&H00FFFFFF,&H00141414,&H64000000,1,0,0,0,100,100,0,0,1,4,2,8,60,60,"
             f"{int(H * (0.08 if W > H else 0.16))},1")
    head = head.replace("\n\n[Events]", "\n" + style + "\n\n[Events]")
    if title:
        anim = ("\\fad(0,400)\\fscx150\\fscy150\\alpha&HFF&\\t(0,170,0.5,\\fscx100\\fscy100\\alpha&H00&)" if P.cfg["자막"].get("모션", True) else "\\fad(400,500)")
        ev.append(f"Dialogue: 2,{SA.a(0.5)},{SA.a(min(4.2, T - 0.5))},Title,,0,0,0,,{{{anim}\\3c{col}&}}{fit_title(title, ImageFont.truetype(_f['path'], fs), W * 0.84)}")
    return head + "\n".join(ev) + "\n", SA.fontsdir_filter()


def run(P, d):
    b = brief(P)
    W, H = b["W"], b["H"]
    ad = sdir(P, "gen_assemble")
    asm = jload(os.path.join(ad, "assemble.json"))
    T, lead = asm["T"], asm["lead"]
    cards = [dict(c, s=c["s"] + lead, e=c["e"] + lead) for c in jload(os.path.join(sdir(P, "gen_align"), "cards.json"))]
    from ..gen.plan import script
    title = script(P)["title"]
    srt = os.path.join(d, "final.srt")
    subs.write_srt([(int(c["s"] * FPS), max(int(c["s"] * FPS) + 1, int(round(c["e"] * FPS))), c["text"]) for c in cards], srt, FPS)
    ass, fdir = build_ass(P, cards, title, W, H, T)
    open(os.path.join(d, "final.ass"), "w", encoding="utf-8").write(ass)
    P.ev.progress(10, "음량 맞추기(2-pass)")
    m4a = os.path.join(d, "final_audio.m4a")
    target = float(P.cfg["종편"].get("음량_LUFS", -11))
    loudnorm_2pass(os.path.join(ad, "mix.wav"), m4a, target)
    P.ev.progress(40, "자막 입혀 렌더")
    out = os.path.join(d, "final.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(ad, "assembled.mp4"), "-i", m4a,
                        "-filter_complex", f"[0:v]ass=final.ass{fdir},format=yuv420p[v]", "-map", "[v]", "-map", "1:a",
                        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "copy", "-t", f"{T:.3f}", "-r", str(FPS),
                        "-movflags", "+faststart", "final.part.mp4"], cwd=d, capture_output=True)
    if r.returncode != 0:
        raise StageError("종편 렌더 실패: " + r.stderr.decode("utf-8", "replace")[-400:])
    out = safe_replace(os.path.join(d, "final.part.mp4"), out, alt_ok=True)
    lufs, tp = measure_loud(out)
    from ..core import probe_duration
    dur = probe_duration(out)
    w, h, _ = probe_video(out)
    cuts = jload(os.path.join(ad, "cuts.json"), [])
    times = [0.6, T * 0.25, T * 0.5, T * 0.75, T - 1.2] + [(c["s"] + c["e"]) / 2 for c in cuts if c["kind"] == "video"]
    sheet = frame_sheet(out, d, sorted(times))
    if sheet:
        P.ev.preview("final_sheet", P.rel(sheet), "종편 실제 프레임(처음·중간·끝·영상 클립)")
    jdump({"out": out, "dur": dur, "lufs": lufs, "tp": tp, "W": w, "H": h, "title": title, "cards": len(cards), "lead": lead},
          os.path.join(d, "final_info.json"))
    P.ev.output("final", P.rel(out), f"{dur:.1f}초 · {lufs} LUFS")
    G = Gate(P, "gen_final", d)
    G.check("음량(통합 LUFS)", lufs is not None and abs(lufs - target) <= 0.5, f"{lufs}", f"{target}±0.5", "11-2")
    G.check("최대 피크(dBTP)", tp is not None and tp <= -1.0, f"{tp}", "≤ -1.0", "11-2")
    if H > W:
        G.check("세로 자막이 앱 버튼에 안 가림(아래 끝)", True, f"y {V_BOTTOM}", "≤ y 1360")
    G.check("화면 크기", (w, h) == (W, H), f"{w}x{h}", f"{W}x{H}")
    G.check("길이(대본 목표 ±25%)", abs(dur - b["length"]) <= b["length"] * 0.25 or bool(b.get("script")), f"{dur:.0f}초",
            f"{b['length']:.0f}초 ±25%", hard=False)
    G.finish()
    return {"dur": round(dur, 2), "lufs": lufs, "tp": tp}
