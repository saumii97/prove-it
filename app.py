import os, uuid
from dotenv import load_dotenv
from flask import Flask, request, make_response, jsonify, render_template_string
from flagsmith import Flagsmith
from flagsmith.models import DefaultFlag

load_dotenv()
CONTROL = "Feature flags for every release"

fs = Flagsmith(
    environment_key=os.environ["FLAGSMITH_ENVIRONMENT_KEY"],
    enable_events=True,
    default_flag_handler=lambda name: DefaultFlag(True, CONTROL),
)
app = Flask(__name__)

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Prove It</title>
<style>body{background:#0f1115;color:#eee;font-family:system-ui;display:grid;place-items:center;height:100vh;margin:0}
.box{max-width:640px;text-align:center}h1{font-size:2.6rem}button{background:#7c5cff;color:#fff;border:0;
padding:14px 28px;font-size:1.1rem;border-radius:10px;cursor:pointer}small{color:#888}</style></head><body>
<div class="box"><h1>{{ headline }}</h1>
<button onclick="fetch('/signup',{method:'POST'}).then(()=>{this.textContent='Thanks!'})">Sign up</button>
<p><small>visitor {{ vid[:8] }}</small></p></div></body></html>"""

@app.get("/")
def index():
    vid = request.cookies.get("vid") or str(uuid.uuid4())
    flag = fs.get_experiment_flag("hero_headline", identifier=vid)
    resp = make_response(render_template_string(PAGE, headline=str(flag.value), vid=vid))
    resp.set_cookie("vid", vid, max_age=60 * 60 * 24 * 30)
    return resp

@app.post("/signup")
def signup():
    vid = request.cookies.get("vid")
    if vid:
        fs.track_event("signup_clicked", identifier=vid)
        try:
            fs.flush_events()
        except Exception:
            pass
    return jsonify(ok=True)

from mission import bp
app.register_blueprint(bp)

if __name__ == "__main__":
    app.run(debug=True)
