import json, os, pathlib, shutil, subprocess, sys, datetime
from flask import Blueprint, jsonify, request

bp = Blueprint("mission", __name__)
ENV = "NAardbwAQPqxirfosDA9Rr"
EXP = 2704
VARIANT_OPTION_ID = 40071
BASE = f"api/v1/environments/{ENV}/experiments/{EXP}/"
REC = pathlib.Path("recommendation.json")
CLI = shutil.which("flagsmith") or os.path.expanduser("~/.local/bin/flagsmith")


def cli(path, method="GET", body=None):
    cmd = [CLI, "api", path, "--json", "--no-input"]
    if method != "GET":
        cmd += ["-X", method]
    if body is not None:
        cmd += ["--input", "-"]
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError((p.stdout + p.stderr)[:300])
    return json.loads(p.stdout) if p.stdout.strip() else {}


def write_rec(**kw):
    cur = json.loads(REC.read_text()) if REC.exists() else {}
    cur.update(kw, updated=datetime.datetime.now().isoformat(timespec="seconds"))
    REC.write_text(json.dumps(cur, indent=2))


def verdict(lo, hi, p):
    # THE HONESTY RULE: an interval that includes zero is never a green light.
    if lo <= 0 <= hi:
        return "not_conclusive", (f"NOT CONCLUSIVE. Win probability is {p:.0%}, but the 95% interval "
                                  f"({lo:+.1%} to {hi:+.1%}) includes zero. Do not roll out yet. Collect more data.")
    if lo > 0 and p >= 0.95:
        return "recommend", f"RECOMMEND ROLLOUT of variant_b. Win probability {p:.0%}, interval {lo:+.1%} to {hi:+.1%}."
    if hi < 0:
        return "keep_control", f"KEEP CONTROL. variant_b looks worse (interval {lo:+.1%} to {hi:+.1%})."
    return "not_conclusive", "NOT CONCLUSIVE. Collect more data."


def summary():
    r = cli(BASE + "results/").get("results")
    if not r:
        return {"ok": False, "message": "No results yet. Click 'Refresh results', wait a minute, then reload."}
    m = r["payload"]["metrics"][0]
    v = m["variants"]
    inf = (m.get("inference") or {}).get("variant_b")
    c, b = v["control"], v["variant_b"]
    out = {"ok": True, "as_of": r["as_of"],
           "control": {"n": c["n"], "conv": c["sum"], "rate": c["sum"] / c["n"]},
           "variant": {"n": b["n"], "conv": b["sum"], "rate": b["sum"] / b["n"]}}
    if not inf:
        out.update(state="not_conclusive", message="Not enough data to compare yet.")
        return out
    state, msg = verdict(inf["ci_low"], inf["ci_high"], inf["chance_to_win"])
    out.update(lift=inf["lift"], ci_low=inf["ci_low"], ci_high=inf["ci_high"],
               p=inf["chance_to_win"], state=state, message=msg)
    write_rec(state=state, message=msg)
    return out


@bp.get("/api/summary")
def api_summary():
    try:
        return jsonify(summary())
    except Exception as e:
        return jsonify(ok=False, message=f"Error: {e}")


@bp.post("/api/refresh")
def api_refresh():
    try:
        cli(BASE + "results/refresh/", method="POST")
        return jsonify(message="Refresh requested. Wait a minute, then reload.")
    except Exception as e:
        return jsonify(message=f"Error: {e}"), 500


@bp.post("/api/simulate")
def api_simulate():
    subprocess.Popen([sys.executable, "simulate/traffic.py", "200"])
    return jsonify(message="SIMULATED traffic started (200 fake visitors). Refresh results in a minute.")


@bp.post("/api/reject")
def api_reject():
    write_rec(decision="rejected")
    return jsonify(message="Rejected. Nothing was changed in Flagsmith.")


@bp.post("/api/approve")
def api_approve():
    override = bool((request.get_json(silent=True) or {}).get("override"))
    s = summary()
    if not s.get("ok"):
        return jsonify(message="No results to act on."), 409
    if s["state"] != "recommend" and not override:
        return jsonify(message="Blocked: " + s["message"]), 409
    try:
        cli(BASE + "complete/", method="POST",
            body={"rollout_decision": "variant", "rollout_variant": VARIANT_OPTION_ID})
        write_rec(decision="approved_rollout_variant_b", override=override)
        return jsonify(message="Done. variant_b is rolled out on the same flag. Rollback: complete with control.")
    except Exception as e:
        return jsonify(message=f"Error: {e}"), 500


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Mission Control</title>
<style>
:root{--bg:#0f1115;--card:#171a21;--fg:#eee;--mut:#8a90a0;--acc:#7c5cff;--ok:#3ddc97;--warn:#ffb020;--bad:#ff5c6c}
body{background:var(--bg);color:var(--fg);font-family:system-ui;margin:0;padding:32px;max-width:960px}
h1{margin:0 0 4px}.sub{color:var(--mut);margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}
.card{background:var(--card);border-radius:14px;padding:20px}
.big{font-size:2.4rem;font-weight:700}.lbl{color:var(--mut);font-size:.85rem}
.verdict{margin:24px 0;padding:20px;border-radius:14px;font-size:1.15rem;background:var(--card);border:2px solid var(--warn)}
.verdict.recommend{border-color:var(--ok)}.verdict.keep_control{border-color:var(--bad)}
button{background:var(--acc);color:#fff;border:0;padding:12px 20px;border-radius:10px;font-size:1rem;cursor:pointer;margin:0 8px 8px 0}
button.sec{background:#2a2f3a}
.tag{background:#2a2f3a;color:var(--warn);padding:2px 8px;border-radius:6px;font-size:.8rem}
</style></head><body>
<h1>Mission Control</h1>
<div class="sub">Experiment hero_headline_test &middot; <span class="tag">SIMULATED TRAFFIC</span></div>
<div id="out">Loading...</div>
<div style="margin-top:8px">
<button class="sec" onclick="act('/api/simulate')">Run simulator (200 fake visitors)</button>
<button class="sec" onclick="act('/api/refresh')">Refresh results</button>
<button onclick="approve()">Approve rollout</button>
<button class="sec" onclick="act('/api/reject')">Reject</button>
</div>
<script>
const pct = x => (x*100).toFixed(1) + '%';
async function load(){
  const d = await (await fetch('/api/summary')).json();
  const el = document.getElementById('out');
  window.__state = d.state;
  if(!d.ok){ el.innerHTML = '<div class="card">'+d.message+'</div>'; return; }
  let h = '<div class="grid">'
   +'<div class="card"><div class="lbl">Control</div><div class="big">'+pct(d.control.rate)+'</div><div class="lbl">'+d.control.conv+' / '+d.control.n+' visitors</div></div>'
   +'<div class="card"><div class="lbl">variant_b</div><div class="big">'+pct(d.variant.rate)+'</div><div class="lbl">'+d.variant.conv+' / '+d.variant.n+' visitors</div></div>';
  if(d.p !== undefined){
    h += '<div class="card"><div class="lbl">Chance variant_b wins</div><div class="big">'+pct(d.p)+'</div></div>'
      +'<div class="card"><div class="lbl">Lift (95% interval)</div><div class="big">'+(d.lift*100).toFixed(1)+'%</div><div class="lbl">'+(d.ci_low*100).toFixed(1)+'% to '+(d.ci_high*100).toFixed(1)+'%</div></div>';
  }
  h += '</div><div class="verdict '+d.state+'">'+d.message+'</div><div class="lbl">Results as of '+d.as_of+'</div>';
  el.innerHTML = h;
}
async function act(url){ const r = await fetch(url,{method:'POST'}); alert((await r.json()).message); load(); }
async function approve(){
  if(!confirm('Roll out variant_b to 100% of users in Development? This ends the experiment.')) return;
  let override = false;
  if(window.__state !== 'recommend'){
    const t = prompt('The result is NOT a clear win. Type ROLLOUT to override and roll out anyway:');
    if(t !== 'ROLLOUT') return;
    override = true;
  }
  const r = await fetch('/api/approve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({override})});
  alert((await r.json()).message); load();
}
load();
</script></body></html>"""


@bp.get("/mission-control")
def mission_control():
    return PAGE
