# -*- coding: utf-8 -*-
"""두뇌: 사용자 PC의 Claude Code(본인 로그인·구독)를 headless로 부른다.  claude -p --json-schema ...
도구는 전부 끈다(--tools ""): 판단만 하고 파일·명령은 못 건드린다.
작업 폴더는 임시 폴더로 둔다 — 상위 폴더의 CLAUDE.md(다른 자동화 지시)를 읽지 않게."""
import json, os, shutil, subprocess, tempfile


def login_cmd():
    """이 PC 에서 그대로 붙여 넣으면 되는 로그인 명령. 윈도우 PowerShell 은 npm 의 claude.ps1 을 막는 일이 많아 .cmd 로 적는다."""
    from editteam.plat import claude_exe, IS_WIN
    exe = claude_exe() or "claude"
    on_path = shutil.which("claude")
    if on_path:
        return "claude.cmd auth login" if IS_WIN and shutil.which("claude.cmd") else "claude auth login"
    return f'& "{exe}" auth login' if IS_WIN else f'"{exe}" auth login'


LOGIN_MSG = ("Claude 로그인이 끝났어요(프로그램이 뒤에서 Claude 를 부르는 로그인은 앱 창 로그인과 따로예요). "
             "터미널(윈도우는 PowerShell)에  {cmd}  를 붙여 넣어 로그인한 뒤 이어 가기를 눌러 주세요. 만들던 것은 그대로 있어요.")


class LoginExpired(RuntimeError):
    pass


def _login_check(msg):
    """로그인 만료를 알아보기 쉬운 한국어로(2026-12-25: 영어 원문만 떠서 엔진 고장처럼 보였다)."""
    m = (msg or "").lower()
    if any(w in m for w in ("failed to authenticate", "claude auth login", "not logged in", "please run /login", "oauth token", "invalid api key")):
        raise LoginExpired(LOGIN_MSG.format(cmd=login_cmd()))


def call(cfg, prompt, schema, system=None, read_dirs=None):
    from editteam.plat import claude_exe, CLAUDE_MISSING
    exe = claude_exe()
    if not exe:
        raise RuntimeError(CLAUDE_MISSING)
    cmd = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
           "--no-session-persistence", "--model", cfg["두뇌"].get("claude_모델", "sonnet")]
    if read_dirs:   # 그림을 봐야 하는 Task(크롭 검수 등): 그 폴더만 읽기 허용
        cmd += ["--tools", "Read", "--allowedTools", "Read", "--add-dir", *read_dirs]
    else:
        cmd += ["--tools", ""]
    if system:
        cmd += ["--append-system-prompt", system]
    r = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, timeout=1800, cwd=tempfile.gettempdir())
    txt = r.stdout.decode("utf-8", "replace")
    try:
        d = json.loads(txt)
    except ValueError:
        _login_check(txt + r.stderr.decode("utf-8", "replace"))
        raise RuntimeError(f"Claude 응답을 읽을 수 없습니다: {(txt or r.stderr.decode('utf-8', 'replace'))[-300:]}")
    if d.get("is_error"):
        _login_check(str(d.get("result")))
        raise RuntimeError(f"Claude 오류: {str(d.get('result'))[:300]}")
    out = d.get("structured_output")
    if out is None:
        out = json.loads(d.get("result") or "null")
    model = ",".join((d.get("modelUsage") or {}).keys())
    return out, {"cost_usd": d.get("total_cost_usd"), "model": model}
