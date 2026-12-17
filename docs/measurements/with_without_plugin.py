"""with/without plugin comparison: same request, same main model; record the main conversation's context and cost."""
import json, os, subprocess, sys, tempfile, shutil, time
from pathlib import Path
OUT = Path(sys.argv[1]); PLUGIN = sys.argv[2]
Q = ("AWS の構成図を draw.io で開ける形式で作ってください。コンテナで動く Web アプリの本番環境です。東京リージョンで、AZ 障害でも"
     "止まらないこと。データベースは PostgreSQL 互換のマネージドサービス、画像などの静的ファイルは S3 に置きます。独自ドメインで公開します。")
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_SUBAGENT_MODEL")}
for name, extra in (("with-plugin", ["--plugin-dir", PLUGIN]), ("without-plugin", ["--disable-slash-commands"])):
    work = Path(tempfile.mkdtemp(prefix="cmp-%s-" % name))
    t = time.time()
    r = subprocess.run(["claude", "-p", "--model", "claude-sonnet-5-5", *extra, "--permission-mode", "acceptEdits",
                        "--allowedTools", "Bash", "Read", "Write", "Edit", "Glob", "Grep", "Skill",
                        "--output-format", "stream-json", "--verbose", "--", Q],
                       cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=1500, shell=(os.name == "nt"))
    dest = OUT / name; dest.mkdir(parents=True, exist_ok=True)
    (dest / "stream.jsonl").write_text(r.stdout, encoding="utf-8")
    for f in work.rglob("*"):
        if f.is_file() and f.stat().st_size < 20_000_000:
            shutil.copy2(f, dest / f.name)
    peak = turns = 0; res = {}
    for ln in r.stdout.splitlines():
        try: d = json.loads(ln)
        except ValueError: continue
        if d.get("type") == "assistant" and d.get("parent_tool_use_id") is None:
            u = d["message"].get("usage", {})
            ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            peak = max(peak, ctx); turns += 1
        elif d.get("type") == "result":
            res = d
    summary = {"name": name, "seconds": round(time.time() - t), "main_context_peak_tokens": peak, "main_messages": turns,
               "cost_usd": res.get("total_cost_usd"),
               "model_usage": {m: {k: u.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens", "costUSD")}
                               for m, u in (res.get("modelUsage") or {}).items()},
               "files": sorted(p.name for p in dest.iterdir() if p.name != "stream.jsonl")}
    (dest / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)
