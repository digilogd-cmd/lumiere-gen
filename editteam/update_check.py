# -*- coding: utf-8 -*-
"""새 버전 알림(공개판 0.3.2~).
깃허브 공개 저장소의 '최신 릴리스' 정보를 한 번 읽어, 지금 쓰는 판보다 새 판이 있으면 대시보드 위에 띠를 띄운다.
- 읽기만 한다(이름·이메일·작업 내용은 보내지 않음). 인터넷이 안 되거나 형식이 이상하면 조용히 '알림 없음'.
- 실제로 읽는 건 6시간에 한 번(work/.update_check.json 에 기억). 설정 '업데이트.확인' 을 false 로 두면 아예 안 읽는다.
- 지금 판은 폴더의 버전.txt(출고 때 build_release.py 가 넣음). 없으면 개발판으로 보고 띠를 띄우지 않는다."""
import json, os, re, time, urllib.request
from .core import ROOT

DEFAULT_URL = "https://api.github.com/repos/digilogd-cmd/lumiere-gen/releases/latest"
PAGE = "https://artgourmet.cloud/products/lumiere-gen"
CACHE = os.path.join(ROOT, "work", ".update_check.json")
VERFILE = os.path.join(ROOT, "버전.txt")
TTL = 6 * 3600
MAX_BYTES = 256 * 1024


def current_version():
    try:
        return open(VERFILE, encoding="utf-8-sig").read().strip()[:40]
    except OSError:
        return ""


def vkey(v):
    """버전 비교용 열쇠. 0.3-public < 0.3.1-public < 0.3.2-public, beta < 정식."""
    s = re.sub(r"^[^\d]*", "", str(v or "").lower())
    m = re.match(r"(\d+(?:\.\d+)*)(.*)", s)
    if not m:
        return None
    nums = [int(x) for x in m.group(1).split(".")][:4]
    nums += [0] * (4 - len(nums))
    pre = re.search(r"(alpha|beta|rc)[\s_.\-]*(\d*)", m.group(2))
    if pre:
        return tuple(nums) + (0, {"alpha": 0, "beta": 1, "rc": 2}[pre.group(1)], int(pre.group(2) or 1))
    return tuple(nums) + (1, 0, 0)


def is_newer(latest, cur):
    a, b = vkey(latest), vkey(cur)
    return bool(a and b and a > b)


def _cfg():
    try:
        from .core import load_config
        c = dict(load_config().get("업데이트") or {})
    except Exception:
        c = {}
    if os.environ.get("LUMIERE_UPDATE_URL"):          # 시험용: 가짜 릴리스 정보 주소
        c["주소"] = os.environ["LUMIERE_UPDATE_URL"]
    return c


def _load_cache():
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_cache(c):
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".tmp"
        json.dump(c, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, CACHE)
    except OSError:
        pass


def _fetch(url, ver):
    req = urllib.request.Request(url, headers={"User-Agent": f"LUMIERE-GEN/{ver or '?'}",
                                               "Accept": "application/vnd.github+json", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=4) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("정보가 너무 커요")
    return json.loads(data.decode("utf-8-sig"))


def _parse(rel):
    """깃허브 릴리스 → {version, title, notes, url, date}. 받는 곳은 https 만."""
    if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
        return None
    ver = re.sub(r"^v", "", str(rel.get("tag_name") or ""))[:40]
    if not ver:
        return None
    url = ""
    for a in rel.get("assets") or []:
        u = str((a or {}).get("browser_download_url") or "")
        if u.startswith("https://") and u.lower().endswith(".zip"):
            url = u
            break
    if not url:
        u = str(rel.get("html_url") or "")
        url = u if u.startswith("https://") else PAGE
    notes = []
    for ln in str(rel.get("body") or "").splitlines():
        ln = ln.strip()
        if ln[:2] in ("- ", "* "):
            notes.append(re.sub(r"[*`]", "", ln[2:]).strip()[:160])
        if len(notes) >= 6:
            break
    title = str(rel.get("name") or "").strip()
    return {"version": ver, "title": title[:120] if title and title.lstrip("v") != ver else "",
            "notes": notes, "url": url[:400], "date": str(rel.get("published_at") or "")[:10]}


def check(force=False):
    """{show, newer, current, latest, title, notes, url, date, dev, off, error, checked}. 예외를 내지 않는다."""
    cfg = _cfg()
    cur = current_version()
    dev = not cur
    out = {"show": False, "newer": False, "current": cur, "dev": dev, "off": False, "error": "", "checked": "", "page": PAGE}
    if cfg.get("확인") is False and not force:
        out["off"] = True
        return out
    if dev and not force:
        return out
    cache = _load_cache()
    now = time.time()
    data = cache.get("data")
    if force or not data or now - float(cache.get("t") or 0) > TTL:
        try:
            data = _fetch(str(cfg.get("주소") or DEFAULT_URL), cur)
            cache.update(t=now, data=data, error="")
        except Exception as e:                 # 인터넷 없음·요청 한도·형식 오류 — 조용히
            cache.update(t=now, error=f"{type(e).__name__}: {e}"[:200])
            data = cache.get("data")
        _save_cache(cache)
    out["error"] = cache.get("error", "")
    out["checked"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(cache.get("t") or now)))
    e = _parse(data)
    if not e:
        return out
    out.update(latest=e["version"], title=e["title"], notes=e["notes"], url=e["url"], date=e["date"])
    out["newer"] = is_newer(e["version"], cur)
    out["show"] = out["newer"] and (not dev or force) and cache.get("dismissed") != e["version"]
    return out


def dismiss(version):
    """'나중에' — 이 판 알림만 숨긴다(더 새 판이 나오면 다시 뜸)."""
    c = _load_cache()
    c["dismissed"] = str(version or "")[:40]
    _save_cache(c)
    return True


def os_label():
    """오류 메일에 적을 운영체제(예: 'Windows 11 (10.0.26100)', 'macOS 14.5 arm64')."""
    import platform, sys
    try:
        if sys.platform == "darwin":
            return f"macOS {platform.mac_ver()[0] or '?'} {platform.machine()}"
        if sys.platform.startswith("win"):
            ver = platform.version()
            try:
                build = int(ver.split(".")[-1])
            except ValueError:
                build = 0
            return f"Windows {'11' if build >= 22000 else platform.release()} ({ver})"
        return platform.platform()[:60]
    except Exception:
        return "?"
