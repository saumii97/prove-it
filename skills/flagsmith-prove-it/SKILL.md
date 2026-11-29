---
name: flagsmith-prove-it
description: Run a complete Flagsmith A/B experiment with the Flagsmith CLI. Creates the multivariate flag, metric and experiment, reads the results compactly, applies an honesty rule (never recommend a rollout when the 95% interval includes zero), waits for explicit human approval, rolls out the winner on the same flag and leaves a rollback note. Use when asked to "prove" a change works, set up or finish an experiment, or decide whether to ship a variant.
---

# Flagsmith: prove it works

Needs the Flagsmith CLI (`flagsmith --version`) and `FLAGSMITH_API_KEY` in the
environment (load `.env` without printing it). Native CLI commands exist for features;
experiments go through `flagsmith api <path>`, which applies the CLI credentials.
Exact payloads and IDs from a verified run are in `references/cli-notes.md`. Copy
those; never invent commands, fields or endpoints.

Set `ENV=<environment client key>` and use `BASE=api/v1/environments/$ENV/experiments`.

## Safety rules
1. Work in the Development environment unless a human names another one. Confirm the
   environment before any write.
2. Never print, echo or commit secrets (`.env`, tokens).
3. Rolling out, completing or disabling is irreversible-ish. Only do it after the human
   explicitly approves in this conversation (step 6).
4. Keep output small: always use `--json --jq`.

## Steps
1. **Check context.** `flagsmith config` and `flagsmith project list --json` to confirm
   project and environment. Report them in one line.
2. **Create the flag.** `flagsmith feature create <name> --value "<control>" --enabled --no-input --json`,
   then `flagsmith feature variant add <name> --value "<variant>" --key variant_b --weight 0 --no-input --json`.
   The `--key` is required or no exposures are recorded.
3. **Create the metric and experiment.** Use the exact `flagsmith api` calls in
   `references/cli-notes.md` (occurrence metric, then experiment at 100% / 50-50),
   then start it: `flagsmith api $BASE/<id>/start/ -X POST --no-input --json`.
   A 400 on start usually means it is already running; check `status`.
4. **Read results (compact).**
   `flagsmith api $BASE/<id>/results/refresh/ -X POST --no-input --json` (rate limited; once),
   wait, then
   `flagsmith api $BASE/<id>/results/ --json --jq '.results.payload.metrics[0] | {variants: (.variants | map_values({n, sum})), inference}'`
   `results` is `null` until computed; wait and re-read, do not re-refresh.
5. **Apply the honesty rule** using `inference.variant_b` (`ci_low`, `ci_high`, `chance_to_win`, `lift`):
   - `ci_low <= 0 <= ci_high` -> **NOT CONCLUSIVE.** Say so even if `chance_to_win` is high.
     Do not recommend a rollout. Suggest collecting more data.
   - `ci_low > 0` and `chance_to_win >= 0.95` -> recommend rolling out the variant.
   - `ci_high < 0` -> recommend keeping control.
   State the numbers: rates per arm, win probability, interval.
6. **STOP and ask the human.** Present the verdict and ask for an explicit yes. If the
   verdict was NOT CONCLUSIVE and the human wants to proceed anyway, require them to say
   so explicitly and record it as an override.
7. **Roll out (only after approval).** Variant:
   `echo '{"rollout_decision":"variant","rollout_variant":<option id>}' | flagsmith api $BASE/<id>/complete/ --input - --json --no-input`
   Or keep control with `{"rollout_decision":"control"}`.
8. **Leave a rollback note** (`rollback-note.md`): flag name, control value, variant
   key and option id, the experiment id, the results used, who approved and whether it
   was an override. To undo, restore the control value with the `flagsmith feature`
   commands (check `flagsmith feature --help`) or in the dashboard.

## Output
Reply in at most 8 lines: environment, experiment status, per-arm rates, interval,
verdict, what is waiting on the human.
