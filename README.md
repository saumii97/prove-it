# Prove It: an experiment autopilot for Flagsmith

A small app with a real Flagsmith A/B test, plus an **Agent Skill** that takes a coding
agent through the whole experiment job with the Flagsmith CLI. The skill refuses to
recommend a rollout when the result is not statistically clear, and it always waits for a
human to approve.

**Tracks entered:** 1 (Test Something Real), 2 (AI Agents and Feature Flags), 4 (Flagsmith Agent Skills).

## The experiment (Track 1)
- **Hypothesis:** a benefit-focused headline gets more signup clicks than a generic one.
- **Flag:** `hero_headline`, multivariate. Control: "Feature flags for every release".
  Variant `variant_b`: "Ship faster. Test everything. Know what wins."
- **Metric:** `signup_clicked`, occurrence (visitors who clicked at least once).
- **Split:** 100% of visitors, 50/50. Bucketing is by a persistent visitor id (cookie).
- **Result (SIMULATED traffic, see below):** control 68/235 (28.9%), variant_b 98/266
  (36.8%). Flagsmith's win probability for variant_b was 95%, but the 95% interval on the
  lift was -5.2% to +59.8%. The direction looked good and the size was uncertain, so the
  honest verdict was **not conclusive**.

## How Flagsmith is used
- **Python SDK** (`app.py`): `get_experiment_flag("hero_headline", identifier=visitor_id)`
  resolves the variation and records the exposure; `track_event("signup_clicked", ...)`
  records the conversion. A default flag handler keeps the page working if Flagsmith is
  unreachable.
- **Flagsmith CLI v2.0.0**: flag and variant creation use native commands
  (`flagsmith feature create`, `flagsmith feature variant add`). The CLI has no experiment
  subcommands, so experiment work (create, start, refresh and read results, complete) uses
  `flagsmith api <path>`, which applies the CLI's credentials. Every verified command is
  in `skills/flagsmith-prove-it/references/cli-notes.md`.
- **Experimentation**: Flagsmith's Bayesian engine computes `chance_to_win`, lift and the
  credible interval; we read them with `--json --jq` to keep output small.

## The Agent Skill (Tracks 4 and 2)
`skills/flagsmith-prove-it/SKILL.md` follows the Agent Skills format. The workflow:
check environment, create flag, create metric and experiment, read results, apply the
honesty rule, **stop for human approval**, roll out the winner on the same flag, write a
rollback note.

- **Honesty rule:** if the 95% interval includes zero, the verdict is "not conclusive"
  and no rollout is recommended, however high the win probability looks.
- **Human gate:** nothing is rolled out without an explicit yes. Overriding a
  "not conclusive" verdict needs a deliberate extra confirmation and is recorded.
- **Safety:** Development environment by default, secrets never printed, compact output.

## Mission Control (GUI)
`/mission-control` shows per-version rates, win probability, the interval and the verdict,
with buttons to run the simulator, refresh results, **Approve rollout** (confirmation, plus
a typed override if the result is not conclusive) and **Reject**. It calls the same
`flagsmith api` commands as the skill.

## Honest notes
- **The traffic is simulated.** `simulate/traffic.py` sends fake visitors, with a built-in
  higher click rate for the variant. Read the numbers as a demonstration of the pipeline,
  not a finding about headline copy.
- During testing I overrode the "not conclusive" verdict on purpose through Mission
  Control to test the approval path. The experiment is completed, with `variant_b` rolled
  out in the Development environment. The override is recorded in `recommendation.json`.
- Not done: self-hosted Flagsmith (Track 3).
- No agent run was possible: my agent quota ran out during the hackathon, so I ran the skill commands by hand and verified them. The compact results read (`--jq`) returns 224 characters against 764 for the full response, about 71% smaller. That is output size, not a measured agent token count.

## Run it
```bash
git clone https://github.com/saumii97/prove-it.git && cd prove-it
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
curl -fsSL https://get.flagsmith.com | sh        # installs the CLI to ~/.local/bin
export PATH="$HOME/.local/bin:$PATH"
cp .env.example .env                             # then fill in your own keys
set -a; source .env; set +a
python app.py                                    # http://127.0.0.1:5000
python simulate/traffic.py 500                   # SIMULATED visitors
```
Then open `/mission-control`. The experiment, project and environment ids in `mission.py`
are mine; create your own flag, metric and experiment (see `references/cli-notes.md`)
and update them.

## Layout


    app.py                       landing page, flag + events
    mission.py                   Mission Control + honesty rule + approval gate
    simulate/traffic.py          SIMULATED traffic
    skills/flagsmith-prove-it/   the Agent Skill (+ verified CLI notes)
    docs/cli-notes.md            every CLI command I ran, with output

## Screenshots
