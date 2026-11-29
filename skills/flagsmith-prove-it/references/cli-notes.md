# Flagsmith CLI Notes — Prove It

> Recorded with **Flagsmith CLI v2.0.0** against Flagsmith Cloud.
> Project: "prove it" (57060) · Environment: Development (`NAardbwAQPqxirfosDA9Rr`)

## Setup

### Install CLI (Linux)
```bash
curl -fsSL https://get.flagsmith.com | sh
# → installs to $HOME/.local/bin/flagsmith
flagsmith --version
# → flagsmith version v2.0.0
```

### Authenticate
Set `FLAGSMITH_API_KEY` (Organisation API Token from Dashboard → Organisation Settings → API Access) in `.env`.
The CLI reads it automatically. Never commit `.env`.

### Init a repo
```bash
flagsmith init --project 57060 --environment NAardbwAQPqxirfosDA9Rr --no-input
# → ✓ Verified access to project 57060
# → ✓ Wrote flagsmith.json
```
Creates `flagsmith.json` (safe to commit — no secrets).

---

## 1. Create the multivariate flag

### 1a. Create the feature with the control value
```bash
flagsmith feature create hero_headline \
  --value "Feature flags for every release" \
  --enabled --no-input --json
```
**Output:**
```json
{
  "id": 309701,
  "name": "hero_headline",
  "type": "standard",
  "default_value": "Feature flags for every release",
  "enabled": true
}
```
**Useful `--jq` fields:** `.id`, `.name`, `.default_value`, `.enabled`

### 1b. Add the variant (must set `--key` for experiment exposures)
```bash
flagsmith feature variant add hero_headline \
  --value "Ship faster. Test everything. Know what wins." \
  --key variant_b --weight 0 --no-input --json
```
**Output:**
```
✓ Added variant Ship faster. Test everything. Know what wins. (40071) to hero_headline
```
> `--weight 0` means the experiment rollout controls allocation, not the
> feature's default weights.
> `--key variant_b` is **required** — without a key, no exposure events are
> recorded.

### 1c. Verify the flag
```bash
flagsmith feature get hero_headline --json --no-input
```
**Output:**
```json
{
  "id": 309701,
  "name": "hero_headline",
  "type": "multivariate",
  "default_value": "Feature flags for every release",
  "enabled": true,
  "variants": [
    {
      "id": 40071,
      "value": "Ship faster. Test everything. Know what wins.",
      "weight": 0,
      "key": "variant_b"
    }
  ]
}
```
**Useful `--jq` fields:** `.variants[].id`, `.variants[].key`

---

## 2. Create the metric

> **No dedicated CLI command.** There is no `flagsmith metric create`. Use
> `flagsmith api` to call the REST endpoint directly.

```bash
echo '{
  "name": "signup_clicked",
  "aggregation": "occurrence",
  "direction": "up",
  "definition": {"version": 1, "event": "signup_clicked"}
}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiment-metrics/ \
  --input - --json --no-input
```
**Output:**
```json
{
  "id": 2507,
  "name": "signup_clicked",
  "aggregation": "occurrence",
  "direction": "up",
  "definition": {"version": 1, "event": "signup_clicked"},
  "experiments": [],
  "created_at": "2026-11-29T09:36:30.498973Z",
  "updated_at": "2026-11-29T09:36:30.498981Z"
}
```
**Useful `--jq` fields:** `.id`, `.name`, `.aggregation`

**Aggregation options:** `occurrence` (did it happen?), `count`, `sum`, `mean`
**Direction options:** `up` (higher is better), `down` (lower is better)

---

## 3. Create the experiment

> **No dedicated CLI command.** Use `flagsmith api` for the REST endpoint.

```bash
echo '{
  "feature": 309701,
  "name": "hero_headline_test",
  "hypothesis": "A benefit-focused headline gets more signup clicks than a generic one",
  "metrics": [{"metric": 2507, "expected_direction": "increase"}],
  "experiment_rollout": {
    "enabled": true,
    "rollout_percentage": 100,
    "feature_state_value": {"type": "string", "value": "Feature flags for every release"},
    "multivariate_feature_state_values": [
      {"multivariate_feature_option": 40071, "percentage_allocation": 50}
    ]
  }
}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/ \
  --input - --json --no-input
```
**Output:**
```json
{
  "id": 2704,
  "feature": 309701,
  "name": "hero_headline_test",
  "hypothesis": "A benefit-focused headline gets more signup clicks than a generic one",
  "status": "created",
  "started_at": null,
  "ended_at": null,
  "rollout_decision": null,
  "rollout_variant": null
}
```
**Useful `--jq` fields:** `.id`, `.status`, `.started_at`

**Rollout fields explained:**
- `rollout_percentage: 100` → 100% of visitors enter the experiment
- `percentage_allocation: 50` → variant_b gets 50%, control gets the remaining 50%
- `feature_state_value` → the control value (must match the flag's default)

---

## 4. Start the experiment

> **No dedicated CLI command.** Use `flagsmith api`.

```bash
echo '{}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/start/ \
  --input - --json --no-input
```
**Output:**
```json
{
  "id": 2704,
  "status": "running",
  "started_at": "2026-11-29T09:37:16.405724Z",
  "feature": {
    "id": 309701,
    "name": "hero_headline",
    "type": "MULTIVARIATE",
    "multivariate_options": [
      {"id": 40071, "key": "variant_b", "string_value": "Ship faster. Test everything. Know what wins."}
    ]
  },
  "metrics": [
    {"id": 3485, "metric": 2507, "metric_name": "signup_clicked", "aggregation": "occurrence", "expected_direction": "increase"}
  ]
}
```
**Useful `--jq` fields:** `.status`, `.started_at`, `.metrics[].metric_name`

---

## 5. Read results (after traffic)

```bash
# Trigger a refresh (rate-limited: once per 5 min)
echo '{}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/results/refresh/ \
  --input - --no-input
# → HTTP 202 Accepted

# Read results
flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/results/ \
  --json --no-input
```
**Expected `results.payload` structure** (from OpenAPI + source):
```
results.payload.srm_p_value         → sample ratio mismatch check
results.payload.metrics[].variants.<key>.n    → exposures count
results.payload.metrics[].variants.<key>.sum  → conversions (for occurrence)
results.payload.metrics[].inference.<key>:
    .lift            → relative change vs control (e.g. 0.12 = +12%)
    .ci_low          → credible interval lower bound
    .ci_high         → credible interval upper bound
    .chance_to_win   → probability 0–1 that variant beats control
```
Returns `{"results": null}` until first refresh completes.

---

## 6. Complete / roll out the winner

```bash
# Roll out variant_b as the winner
echo '{"rollout_decision": "variant", "rollout_variant": 40071}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/complete/ \
  --input - --json --no-input

# Or keep control
echo '{"rollout_decision": "control"}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/complete/ \
  --input - --json --no-input

# Or disable the flag
echo '{"rollout_decision": "disable"}' | flagsmith api \
  api/v1/environments/NAardbwAQPqxirfosDA9Rr/experiments/2704/complete/ \
  --input - --json --no-input
```
**rollout_decision enum:** `control`, `variant`, `disable`

---

## CLI vs API summary

| Step | CLI command? | Fallback |
|---|---|---|
| List projects | `flagsmith project list` | — |
| List environments | `flagsmith environment list --project <id>` | — |
| Init repo | `flagsmith init` | — |
| Create feature | `flagsmith feature create` | — |
| Add variant | `flagsmith feature variant add` | — |
| Get feature | `flagsmith feature get` | — |
| Create metric | ❌ none | `flagsmith api .../experiment-metrics/` |
| Check warehouse | ❌ none | `flagsmith api .../warehouse-connections/` |
| Create experiment | ❌ none | `flagsmith api .../experiments/` |
| Start experiment | ❌ none | `flagsmith api .../experiments/<id>/start/` |
| Refresh results | ❌ none | `flagsmith api .../experiments/<id>/results/refresh/` |
| Read results | ❌ none | `flagsmith api .../experiments/<id>/results/` |
| Complete/rollout | ❌ none | `flagsmith api .../experiments/<id>/complete/` |

---

## Common flags

| Flag | Purpose |
|---|---|
| `--json` | Machine-readable JSON output |
| `--jq <expr>` | Filter JSON (implies `--json`) |
| `--no-input` | Never prompt; fail if input missing |
| `--input -` | Read JSON body from stdin (for `flagsmith api`) |
| `-X METHOD` | Set HTTP method for `flagsmith api` |
| `--project <id>` | Override project |
| `--environment <key>` | Override environment |

## IDs for this experiment

| Entity | ID |
|---|---|
| Project "prove it" | 57060 |
| Environment "Development" | NAardbwAQPqxirfosDA9Rr |
| Feature hero_headline | 309701 |
| Variant variant_b | 40071 |
| Metric signup_clicked | 2507 |
| Experiment hero_headline_test | 2704 |
