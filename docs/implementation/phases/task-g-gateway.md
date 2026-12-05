# Task G, steps G2 to G4: one gateway for every role

> **Update, 5 December 2026:** G1 is merged into `main`. Where this plan says to branch from `fix/qwen-json-mode`, branch from `main`. Run commands from the repository root. Where to start: [current status](../../Current_Status_4_December_2026.md).

**For:** Stream B (language and AI). **Written:** 5 December 2026, from the approved build plan (section 10, Task G; section 3; section 4; section 18) and the code. This plan details the build plan. It does not change it. Where the code and the build plan disagree, the section "Found on the code" says so, and the section "Questions for the owner" asks.

**In plain words.** Today every model call in the product uses one model, and each call is one system message plus one user message. Ask needs more. It needs a different model for each job, a chat with several messages, and a model that can call tools. Think of Aslam's shop. The owner asks "Aslam se abhi kitne paise lene hain?" Ask must first call a tool to find Aslam, then a tool to read his balance, then a tool to say "finish". Each of those is one call to the model, and each call must be counted against the shop's daily allowance and written into the audit record. G2 lets each job pick its own model (`QWIKLOG_GROQ_MODEL_REVIEW`, `QWIKLOG_GROQ_MODEL_ASK_STEP` and so on). G3 teaches the gateway to send a chat and to receive a tool call. G4 adds the two Ask jobs (`ask_step` and `ask_reply`) with their own reply limits, and records every Ask step in PostgreSQL. Entry keeps working exactly as before at every step.

## 0. Ground rules

| Rule | Detail |
| --- | --- |
| Branch | G1 is built on branch `fix/qwen-json-mode` (commits `52587c6`, and `e1c2b10` on top). **Branch every G2 to G4 step from `fix/qwen-json-mode` until it merges.** Then rebase onto `main`. Do not start before G1's live check result is known, but G2 to G4 need no live run. |
| Size | Each step is one pull request of about 400 lines of diff or fewer. G2, G3, G4 each have two parts where noted. |
| Tests | Tests never call Groq. They use recorded or stubbed replies (`tests/groq_stub.py`). |
| Live use | None of G2 to G4 needs a live model call. See section 7. |
| Migrations | Only G4b needs one. It takes number **011** (010 is Phase 4 step 5, `ask_views`; the full numbering is in build plan section 3). `manage.migrate` needs the applied versions to be a contiguous prefix, so migrations merge and apply in number order: 010 merges before 011. Apply it to the shared database only after it merges. See section 5 and question 1. |
| Commits | One author. No `Co-authored-by` line. Run `scripts/check_commits.sh origin/main` before any push. |
| Do not touch | `.env`, `docs/course/`, `docs/assessment/`, `refinement/delivery.md`. |

How to run tests: `make -C ops test` for everything. For one file: `set -a && . ./.env && set +a && .venv/bin/python -m pytest --rootdir=. -c services/api/pyproject.toml tests/ai/test_gateway_roles.py -q`. The first command is called **T** below, with a path.

## 1. What G1 left us (read from `fix/qwen-json-mode`)

Facts that G2 to G4 build on. Line numbers are those of `services/api/qwiklog/ai/gateway.py` on that branch.

| Fact | Where |
| --- | --- |
| One model for everything: `model_name()` reads `QWIKLOG_GROQ_MODEL`, default `qwen/qwen3.8-27b` | lines 136 to 137 |
| `MODELS` (allowed models), `ROLES`, `REASONING_ROOM`, `OUTPUT_CEILINGS` (Qwen only: 1,000 output tokens a minute) | lines 27 to 40 |
| `completion(role, instruction, text, response_format, output_tokens, *, check=None)` builds exactly one system and one user message. For Qwen with a `json_schema` it switches to JSON-object mode, adds one re-ask on a refused or wrong-shaped reply. gpt-oss never re-asks | lines 310 to 334 |
| `_attempt` sends the request, reserves quota before the network call, records `tokens` and `latency_ms`, and accepts only `finish_reason == "stop"` | lines 337 to 450 |
| `InvalidReply(code)` for Groq 400 codes `json_validate_failed`, `tool_use_failed`, `output_parse_failed` | lines 294 to 300 |
| `output_cap(role, text, model, lines=1)` per role and model | lines 453 to 467 |
| `structured(role, instruction, text, schema, *, check=None)` is what entry's read and today's question step call | lines 470 to 474 |
| Callers: `capture/provider.py:97`, `capture/numbers.py:87`, `capture/review.py:175` (these call `model_name()` for the cap), `ask/questions.py:218`, `research/generation.py:72` (and `:63` calls `model_settings()`), and the caller `research/number_words.py:188`, `capture/graph.py:66` (`model_name() == DEFAULT_MODEL`) | grep |
| Audit: `audit.interpretation` writes `interpretation_steps` rows after the work ends. Column `node` allows only `read, lookup, numbers, review, guard` (migration 007) | `ai/audit.py`, `db/migrations/007_*.sql` |
| Per-minute limit: 8,000 tokens for every model the account may use (ADR 001). A call whose estimated size exceeds it is refused at once (422) | `CEILINGS`, `_reserve` |

Also found: `e1c2b10` on the same branch already limits the review's labels to those offered (this is 3A step 1). Section 1 of the build plan says it is "not built". See section 6.

## 2. The gateway API after G2 to G4

Existing callers keep working. `completion` and `structured` keep their signatures and results. The new, general function is `chat`.

```python
# qwiklog/ai/gateway.py  (names and types the code must have after G4)

ROLES = {"entry", "numbers", "review", "question", "research", "clarify", "ask_step", "ask_reply"}
ROLE_MODEL_ENV = {role: "QWIKLOG_GROQ_MODEL_" + role.upper() for role in ROLES}
ROLE_DEFAULT: dict[str, str] = {}   # G2 creates it empty; G4a fills ask_step and ask_reply with "openai/gpt-oss-20b" (the gate may change them)

def model_name(role: str | None = None) -> str:
    """The role's setting; else the role's own default (ROLE_DEFAULT); else QWIKLOG_GROQ_MODEL; else DEFAULT_MODEL.
    role None means the global default (research code and tests that name no role)."""
def model_settings(role: str | None = None) -> tuple[str, str]:        # (model, key); 503 if model not in MODELS
def output_cap(role: str, text: str, model: str, lines: int = 1) -> int  # unchanged signature; knows every role

# G3: the general call. Exactly one of response_format and tools.
def chat(role: str, messages: list[dict], output_tokens: int, *,
         response_format: dict | None = None,         # {"type":"json_schema","json_schema":{"name","strict","schema"}}
         tools: list[dict] | None = None,             # [{"type":"function","function":{"name","description","parameters"}}]
         check: Callable[[dict], object] | None = None) -> tuple[dict, dict]:
    """messages[0] is the system message. With response_format: returns (parsed JSON object, meta), exactly as
    completion does today (Qwen: JSON-object mode, one re-ask; gpt-oss: strict, no re-ask; refusal twice is 502).
    With tools: tool_choice is "required", no response_format on any model, and the result is
    ({"content": str | None, "tool_calls": [{"id","type":"function","function":{"name","arguments": str}}]}, meta).
    A Groq refusal raises InvalidReply to the caller (no 502, no re-ask): the Ask loop counts it as an invalid step.
    meta = {"usage", "provider_model", "model", "role"}."""

# unchanged signatures, now thin wrappers over chat():
def completion(role, instruction, text, response_format, output_tokens, *, check=None) -> tuple[dict, dict]
def structured(role, instruction, text, schema, *, check=None) -> dict
```

How existing callers keep working:

- `completion(...)` builds `[system, user]` and calls the same core as `chat`. Its result, errors, quota and audit are the same as on `fix/qwen-json-mode`.
- `structured(...)` now calls `model_name(role)` for the cap. With no role setting it gives the same model as before.
- The shop check (a shop call must name its shop), the allowances, the cooldowns, `record()` and `trace()` are not changed.

### Role table

"Charge" is the allowance a call counts against. It does not change: `product` (the shop's daily allowance and the person's per-minute rate) unless `QWIKLOG_BUDGET=research`, and the `research` role always counts as research. Every model's own account limits (requests and tokens a minute and a day, output tokens a minute for Qwen) are counted per model, as today.

| Role | Env var | Default model | Reply cap (output tokens) | Charge | Built in |
| --- | --- | --- | --- | --- | --- |
| `entry` | `QWIKLOG_GROQ_MODEL_ENTRY` | `QWIKLOG_GROQ_MODEL`, else `qwen/qwen3.8-27b` | `250 + room + len(text) + 80 * items`, at most 1,000 (unchanged) | shop | G2 |
| `numbers` | `QWIKLOG_GROQ_MODEL_NUMBERS` | same | caller's size `40 + 30 * phrases`, plus 350 room on gpt-oss (unchanged) | shop | G2 |
| `review` | `QWIKLOG_GROQ_MODEL_REVIEW` | same | `min(1000, 120 + 70 * lines + room)` (unchanged) | shop | G2 |
| `question` | `QWIKLOG_GROQ_MODEL_QUESTION` | same | `120 + room` (unchanged). Removed with today's Ask in task 4.10 | shop | G2 |
| `research` | `QWIKLOG_GROQ_MODEL_RESEARCH` | same | the caller's cap | research | G2 |
| `clarify` | `QWIKLOG_GROQ_MODEL_CLARIFY` | same | `120 + room` (a short choice among offered labels) | shop | G2 |
| `ask_step` | `QWIKLOG_GROQ_MODEL_ASK_STEP` | `openai/gpt-oss-20b` (owner, 4 Dec; provisional until the gate) | 700 on gpt-oss (350 + 350 room), 350 on Qwen | shop | G4 |
| `ask_reply` | `QWIKLOG_GROQ_MODEL_ASK_REPLY` | `openai/gpt-oss-20b` (provisional; the gate chooses) | 400 on gpt-oss (120 + 280 room), 120 on Qwen | shop | G4 |

"Room" is `REASONING_ROOM[role]` when the model is a gpt-oss model, and 0 otherwise (the existing rule). New `REASONING_ROOM` entries: `clarify: 280`, `ask_step: 350`, `ask_reply: 280`.

Every model a setting names must be in `MODELS`. A role setting naming another model is a 503 before any network call. **There is no automatic switch to another model.** An unavailable model fails clearly. That is not a fallback.

## 3. G2: a model per role (one pull request, Stream B)

**Goal.** Each role can run on its own Groq model, with no change for anyone who sets nothing.

**Depends on:** `fix/qwen-json-mode` (G1).

**Files to change**

| File | Change |
| --- | --- |
| `services/api/qwiklog/ai/gateway.py` | Add `clarify` to `ROLES` and `REASONING_ROOM`; add `ROLE_MODEL_ENV` and an empty `ROLE_DEFAULT` (Phase 3 steps A5 and A6 need only G2; G4a fills it); add `openai/gpt-oss-safeguard-20b` to `MODELS`; `model_name(role=None)`, `model_settings(role=None)`; `_attempt` and `completion` resolve the model from the role; `output_cap` handles `clarify`; `prompt_version` in the gateway event also hashes the model (see section 6, item 6); `structured` passes the role's model to `output_cap` |
| `services/api/qwiklog/capture/review.py` | `gateway.model_name()` becomes `gateway.model_name("review")` (one line, in `check`) |
| `services/api/qwiklog/capture/graph.py` | The 4-item limit (`MAX_ITEMS`, line 66) applies when the entry or the review model has an output ceiling: `gateway.model_name("entry") in gateway.OUTPUT_CEILINGS or gateway.model_name("review") in gateway.OUTPUT_CEILINGS`. Same behaviour when nothing is set |
| `README.md` (the settings table), `.env.example` | Add the six `QWIKLOG_GROQ_MODEL_<ROLE>` settings with "unset means `QWIKLOG_GROQ_MODEL`" |
| `docs/decisions/` | No new file. G exit asks ADR 004 part 2 or ADR 006 to record the defaults: do that in ADR 006 amendment part 2 (role defaults), written after G4a. Part 1 (tools and labels) is separate and comes first |

**Contract.** See section 2. One more rule: `QWIKLOG_GROQ_MODEL_RESEARCH` unset keeps research on `QWIKLOG_GROQ_MODEL`. `research/generation.py` still calls `gateway.model_settings()` with no role, which is the global model. **Do not set `QWIKLOG_GROQ_MODEL_RESEARCH` while the frozen research experiment runs.** Research runs for the Ask study (Phase 4 step 4 uses role `research`) may set it: the ban is lifted for those runs only. (Question 5.)

**Tests** (`tests/ai/test_gateway_roles.py`, new; offline)

| Test | Asserts |
| --- | --- |
| `test_each_role_resolves_its_own_model` | For each of the six roles, setting its variable gives that model in the request body; unset gives `QWIKLOG_GROQ_MODEL`; both unset gives Qwen |
| `test_unknown_role_fails` | `chat("nope", ...)` and `completion("nope", ...)` raise `ValueError` before any network call |
| `test_model_outside_the_list_is_refused` | `QWIKLOG_GROQ_MODEL_REVIEW=llama-3.3-70b-versatile` gives a 503 `Problem`, no network call |
| `test_quota_and_audit_unchanged_for_entry` | The same entry call before and after G2 writes the same `calls` row (model, tokens, output, charge) and the same `model.request` and `model.result` fields, except `prompt_version` (which now includes the model) |
| `test_roles_on_different_models_count_separately` | Entry on Qwen and review on `gpt-oss-120b` in one graph run: two `calls` rows with two models; the Qwen per-minute output limit does not count the gpt-oss call |
| `test_output_cap_per_role_model` | `output_cap` for `clarify` is `120 + 280` on gpt-oss and `120` on Qwen; existing caps unchanged (the existing `test_each_model_gets_its_own_reply_limit` still passes) |
| `test_role_default_starts_empty_and_safeguard_is_allowed` | `ROLE_DEFAULT` is empty after G2, so every role resolves as in the first test; `openai/gpt-oss-safeguard-20b` is in `MODELS` and a role setting may name it |
| `tests/capture/test_graph.py` (extend) | The 4-item refusal applies when the review model is Qwen and does not apply when entry and review are both gpt-oss |

**Exit check:** `T tests/ai tests/platform/test_model_gateway.py tests/capture tests/system/test_audit.py -q` passes (all existing tests unchanged, plus the new file). Then `make -C ops test` passes. **Stream owner:** B. **Spend:** none.

## 4. G3: several messages per call, and native tool calls (one pull request, Stream B)

**Goal.** The gateway can send a chat history and receive a tool call, through the same quota and audit path.

**Depends on:** G2.

**Files**

| File | Change |
| --- | --- |
| `services/api/qwiklog/ai/gateway.py` | `chat()` (section 2). `_attempt` is split into `_send(role, messages, output_tokens, response_format, tools)` plus the existing handling. For tools: `request["tools"]`, `request["tool_choice"] = "required"`, no `response_format`, `reasoning_effort: "low"` on gpt-oss as today; accept `finish_reason` `tool_calls` or `stop`; `message.content` may be null; an `InvalidReply` is not turned into a 502 |
| `tests/groq_stub.py` | `role_of(request)` returns `"ask_step"` when the request has `tools` and no `response_format`, and `"json_object"`-mode requests keep their role from the caller; add `tool_response(name, arguments, *, tokens=3616)` which builds Groq's reply shape (`finish_reason: "tool_calls"`, no `content`) |
| `tests/ai/test_gateway_tools.py` | new |

**Contract**

- Request for tools: `{"model", "temperature": 0, "max_completion_tokens", "messages", "tools", "tool_choice": "required"}` (plus `reasoning_effort` on gpt-oss). Nothing else. No `parallel_tool_calls` setting is sent (gpt-oss does not support parallel calls; the Ask loop treats more than one tool call as an invalid step, task 4.6).
- Tool schemas must have only non-null fields required and nullable fields as `anyOf` (the lab found this matters: `{"type": [T, "null"]}` was refused more). The gateway does not rewrite them. `ask/schemas.py` (task 4.3d) builds them that way, and a test in task 4.3d (`tests/ask/test_tool_schemas.py`) pins it.
- Audit: `schema_hash` is the hash of the `tools` list (sorted keys). `prompt_hash` is the hash of the system message, as in G1. `exchange["raw_output"]` is the assistant message as JSON (tool calls included), cut to 32,768 characters.
- Messages: roles `system`, `user`, `assistant` (with `tool_calls`), `tool` (with `tool_call_id`). `chat` checks that `messages[0]` is `system` and that every `tool` message follows an assistant message that had that `tool_call_id`; otherwise `ValueError`.
- A reply cut off at the token limit is still the existing 422 "split it" message in `chat` with `response_format`. With tools it is a 422 with the text "The model's step was cut off." (the Ask loop does not retry it).

**Tests** (`tests/ai/test_gateway_tools.py`, new; recorded or stubbed replies)

| Test | Asserts |
| --- | --- |
| `test_a_tool_call_comes_back_whole` | A stubbed `tool_calls` reply (shape recorded from the Ask lab: `finish_reason: "tool_calls"`, no `content`, one `find_records` call with a Roman and an Urdu spelling) returns that message; the request carried `tools`, `tool_choice: "required"`, and no `response_format` on gpt-oss and on Qwen |
| `test_a_message_history_is_sent_in_order` | `system, user, assistant(tool_calls), tool, user` arrive in the request in that order; `messages[0]` is the system message; a `tool` message with an unknown `tool_call_id` raises `ValueError` |
| `test_every_refusal_code_reaches_the_caller` | Parametrised over `json_validate_failed`, `tool_use_failed`, `output_parse_failed`: `chat(tools=...)` raises `InvalidReply` with that `code`, once, with no second request. The body of the `tool_use_failed` case is the real one saved in the lab (`"Tool choice is none, but model called a tool"` with a `failed_generation` field). This also closes G1's open exit ("a test for each Groq 400 code") for the tool path |
| `test_a_refused_tool_call_still_costs_a_request_not_tokens` | The `calls` row of a refused call has `tokens 0` and `output 0` (as for any non-200) |
| `test_structured_mode_for_reply_is_unchanged` | `chat(response_format=...)` on Qwen: JSON-object mode, one re-ask; on gpt-oss: strict, no re-ask; the same assertions as `test_gateway_json_mode.py`, so both pass |
| `test_both_or_neither_of_format_and_tools_is_an_error` | `ValueError` |
| `test_the_audit_hashes_the_tools` | `schema_hash` equals the hash of the sorted `tools`; `prompt_hash` equals the hash of the system message |
| `test_a_long_history_is_refused_before_the_network` | An estimated request above the 8,000-token minute limit is the existing 422 with no network call (this is what the Ask loop must avoid by capping tool results; task 4.6) |

**Exit check:** `T tests/ai tests/platform/test_model_gateway.py -q` passes. **Stream owner:** B. **Spend:** none. **Depends on:** G2.

## 5. G4: the Ask roles, and recording an Ask step (two pull requests, Stream B)

**Goal.** `ask_step` and `ask_reply` exist, are charged and capped like entry's roles, and every Ask step can be reconstructed from PostgreSQL.

### G4a: the roles (about 150 lines)

**Depends on:** G3.

| File | Change |
| --- | --- |
| `services/api/qwiklog/ai/gateway.py` | Add the roles to `ROLES` and `REASONING_ROOM`, and fill `ROLE_DEFAULT` (created empty in G2) with the two Ask roles; `output_cap` returns 700 or 350 for `ask_step` and 400 or 120 for `ask_reply` (table in section 2: `350 + room` and `120 + room`) |
| `README.md`, `.env.example` | `QWIKLOG_GROQ_MODEL_ASK_STEP`, `QWIKLOG_GROQ_MODEL_ASK_REPLY` |
| `tests/ai/test_gateway_ask_roles.py` | new |

**Charge.** The mechanism is unchanged (reserve estimated input plus the cap before the call, replace it with the tokens Groq reports). Both roles count against the shop's daily allowance (`QWIKLOG_SHOP_DAILY_TOKENS`, default 100,000) and the person's per-minute rate (`QWIKLOG_ACTOR_RPM`, default 10), or the research allowance when `QWIKLOG_BUDGET=research`. G4 does not change either default. What Ask costs against them: about 10,000 to 12,500 tokens a question is about 8 to 10 questions a shop a day, shared with entries. **A question is 4 to 7 model calls, so one person can send only about two questions in a minute under the default rate of 10** (question 3).

**Tests** (`tests/ai/test_gateway_ask_roles.py`)

| Test | Asserts |
| --- | --- |
| `test_ask_roles_default_to_gpt_oss_20b_and_follow_their_settings` | With nothing set, `ask_step` and `ask_reply` use `openai/gpt-oss-20b` even when `QWIKLOG_GROQ_MODEL` is Qwen; their own variables override |
| `test_ask_caps` | Request `max_completion_tokens` is 700 and 400 on gpt-oss; 350 and 120 on Qwen; never above Qwen's 1,000-a-minute output limit |
| `test_ask_calls_are_charged_to_the_shop_or_to_research` | After `QWIKLOG_SHOP_DAILY_TOKENS` is used by `ask_step` calls, an `entry` call from the same shop is refused with "This shop has used today's model allowance"; with `QWIKLOG_BUDGET=research` the research allowance is used and the shop's is not |
| `test_the_person_rate_counts_every_step` | 11 `ask_step` calls in a minute from one actor: the 11th is a 429 with `Retry-After` |
| `test_a_shop_call_without_a_shop_is_refused` | Extended with `ask_step` and `ask_reply` (the existing parametrised test) |

**Exit check:** `T tests/ai -q` passes. **Spend:** none.

### G4b: recording an Ask step (migration 011; about 300 lines)

**Depends on:** G4a, and migration 010 merged first (the contiguous-prefix rule above). **Stream:** B for the Python, with Stream A's review of the SQL.

How an agent step is recorded. `ai/audit.py` already writes one `interpretation_steps` row per node, after the work ends. Ask uses the same table. One question turn is one `interpretations` row (workflow `question`, `question_id` set), and its steps are numbered 1, 2, 3 in the order they happened (`step_no`).

| `node` | What it is | `tool` | `args_hash` | `input` (cleared by purge) | `raw_output` (cleared by purge) | `parsed` (kept; never holds a name, figure or query text) |
| --- | --- | --- | --- | --- | --- | --- |
| `ask_step` | One model call that chose a tool (or `finish`) | the tool the model chose, or null if it chose none | SHA-256 of the chosen arguments as canonical JSON (sorted keys, no spaces), or null | null (the history is rebuilt from the steps before it and the prompt hash) | the assistant message as JSON | `{"call": n, "tool": name or null}` |
| `ask_tool` | Code ran that tool | the tool | the same hash | the arguments as JSON (this is where a `query`'s SQL text and `find_records` search words are kept) | the tool result text the model saw | `{"labels": ["r1","f1"], "rows": n}` |
| `ask_finish` | Code checked `finish` | `finish` | hash of the finish arguments | the finish arguments as JSON | null | `{"status": ..., "labels": [...], "set_status": ...}` |
| `ask_reply` | The reply model call | null | null | the material sent (question, status, descriptions) | the reply as JSON | `{"attempt": 1 or 2}` |
| `ask_guard` | Code checked the reply | null | null | null | null | `{"problems": ["digit outside a label", ...]}` (fixed phrases only) |

`error` holds a fixed short phrase, never an echo of SQL or model text. `model`, `prompt_hash`, `schema_hash`, `tokens`, `latency_ms`, `status` are filled as for entry's steps. The `interpretations` row takes `model`, `prompt_hash`, `schema_hash` from the first `ask_step`.

**Migration needed? Yes.** Migration 007 limits `node` to five names, and migration 006 limits `questions.disposition` to `pending, answered, clarify, partial, unsupported, failed`. Ask needs `answered_unverified` and a refusal. Number: **011** (010 is `ask_views`, Phase 4 step 5). File: `db/migrations/011_ask_steps.sql`:

```sql
ALTER TABLE public.interpretation_steps
    DROP CONSTRAINT interpretation_steps_node_check,
    ADD CONSTRAINT interpretation_steps_node_check CHECK (node IN ('read', 'lookup', 'numbers', 'review', 'guard',
        'ask_step', 'ask_tool', 'ask_finish', 'ask_reply', 'ask_guard')),
    ADD COLUMN tool text CHECK (tool IS NULL OR length(tool) BETWEEN 1 AND 64),
    ADD COLUMN args_hash text CHECK (args_hash IS NULL OR args_hash ~ '^[0-9a-f]{64}$');
ALTER TABLE public.questions
    DROP CONSTRAINT questions_disposition_check,
    ADD CONSTRAINT questions_disposition_check CHECK (disposition IN ('pending', 'answered', 'answered_unverified',
        'clarify', 'partial', 'unsupported', 'refused', 'failed'));
```

(The two constraint names are PostgreSQL's defaults for the inline `CHECK` in 006 and 007. The migration's author confirms them with `\d` on a copy and the upgrade test below.) The existing row-level policies, the insert-only grants and the audit-once trigger need no change: the new columns are written in the same insert as the rest of the step. Two more rules. The Phase 3 migration 024 (`interpretations_clarify`) also edits the node list: **whichever of 011 and 024 merges second lists every node name** (so the second CHECK rewrite keeps the first one's names). Each migration step adds its newest table to the `readiness._database` probe; 011 adds columns, not a table, so the probe is unchanged, and a test keeps `readiness.failures()` empty. `provision` (and restore) create the NOLOGIN roles `qwiklog_ask_owner` and `qwiklog_ask_reader` and the membership that 010 needs; 011 relies on 010 having been applied, not on those roles.

**Files**

| File | Change |
| --- | --- |
| `db/migrations/011_ask_steps.sql` | new (above) |
| `services/api/qwiklog/ai/audit.py` | The `INSERT INTO public.interpretation_steps` also writes `tool` and `args_hash` (from `step.get("tool")`, `step.get("args_hash")`). `question()` accepts the new dispositions (it already writes whatever `turn["disposition"]` holds) |
| `services/api/qwiklog/ai/audit.py` | `def args_hash(arguments: dict) -> str` (SHA-256 of `json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`) |
| `services/api/qwiklog/platform/manage.py` | No change: `purge_audit` already clears `input` and `raw_output` of every step. A test proves it for the Ask nodes |
| `db/README.md` | One paragraph: "Upgrade for Ask's steps" |
| `tests/platform/test_ask_steps_migration.py` | new |

**Tests** (`tests/platform/test_ask_steps_migration.py`; uses the `disposable_database` fixture, no model)

| Test | Asserts |
| --- | --- |
| `test_an_ask_step_is_stored_with_its_tool_and_hash` | Insert one step of each `ask_*` node through `audit.interpretation` with `tool` and `args_hash`; read them back as the writer: `step_no` 1 to 5, `tool`, `args_hash` equal `audit.args_hash(args)` |
| `test_an_unknown_node_or_a_bad_hash_is_refused` | `node = 'ask_other'` and `args_hash = 'xyz'` raise a check violation |
| `test_the_new_dispositions_are_accepted` | `answered_unverified` and `refused` are stored; `invented` is refused |
| `test_the_upgrade_keeps_old_rows` | Apply 001 to 010, insert an entry's steps and a question, then apply 011: old rows unchanged, new columns null (the pattern of `tests/platform/test_ledger_upgrade.py`) |
| `test_ask_steps_are_private_to_their_shop` | Shop B's writer session reads none of shop A's `ask_*` rows; an insert naming shop A from shop B's session is refused (row-level security) |
| `test_purge_clears_ask_inputs_and_tool_results_only` | After `purge_audit(conn, 0)`, `input` and `raw_output` of an `ask_tool` row are null; `tool`, `args_hash`, `parsed` stay |
| `test_the_readiness_check_still_passes` | `readiness.failures()` is empty |

**Exit check:** `T tests/platform tests/ai tests/system/test_audit.py -q` passes. On a copy of the shared database (a `pg_dump` copy, or a throwaway database from `make -C ops local-db`), `python -m qwiklog.platform.manage migrate` applies 011 once, and a second run skips it. **Spend:** none.

## 6. Found on the code (the approved plan, and what to do)

| # | Finding | What this plan does |
| --- | --- | --- |
| 1 | **Migration numbers.** Section 3 said Phase 2 takes 011 onward. Section 10 (G4) said a needed migration takes "the next free number after 010", which is 011. Both could not hold | Settled: one numbering in build plan section 3 (010 `ask_views`, 011 `ask_steps` here, 012 `accounts_and_sessions` onward, 024 `interpretations_clarify`). G4b takes 011 and merges after 010. A file never applied anywhere may be renumbered; one applied anywhere may not. Question 1 |
| 2 | **"Prompt hash records the model" (G2) against "audit unchanged for entry".** `interpretation_steps.prompt_hash` is the hash of the instruction, and the model has its own column | Read as: the gateway event's `prompt_version` (SQLite log) also hashes the model. The PostgreSQL `prompt_hash` stays as it is, so entry's audit rows do not change. The model is already stored beside it |
| 3 | **The per-minute limit.** Every model the account may use allows 8,000 tokens a minute. A first Ask step measured 3,559 prompt tokens in the lab (3,616 total). With the reservation (estimated input plus the cap, about 4,300) a second call in the same minute is usually refused locally with a 429 | G3 and G4 do not hide this. Phase 4 must decide what the loop does: it waits (section 8, register row "Ask step waits"). Question 2 |
| 4 | **Section 1 says the review's labels are not limited to those offered.** Commit `e1c2b10` on `fix/qwen-json-mode` does it (and `tests/capture/test_review_labels.py`) | Nothing for G. 3A step 1 should be marked done when that branch merges. Told to the owner |
| 5 | **G1's exit "a test for each Groq 400 code" is open.** The G3 test `test_every_refusal_code_reaches_the_caller` covers the three codes on the tool path. The structured path's three codes need three more cases in `tests/ai/test_gateway_json_mode.py` | Add them in G3's pull request (about 15 lines), so G1's exit is met |
| 6 | `research/generation.py` is frozen research code and calls `gateway.model_settings()` with no role | Left alone. `model_settings(role=None)` still returns the global model. See question 5 |
| 8 | **What the prompt registry hashes.** Phase 3 B1 hashes the template instruction. `gateway.py` appends the Qwen schema suffix and the re-ask note to the instruction before it hashes it for the audit | The registry hashes the instruction as written, before those two additions. G3 keeps the gateway's own hash as it is; Phase 4 steps 12 and 14 register their prompts and the tool-spec hash (G3's `schema_hash`) so the release manifest (Phase 6.5) works |
| 7 | `QWIKLOG_ACTOR_RPM` is 10. An Ask question is 4 to 7 calls | Question 3 |

## 7. Live-model spend

| Step | Tokens | Model | Days | Needs the owner's go-ahead? |
| --- | --- | --- | --- | --- |
| G2, G3, G4a, G4b | 0 | none | 0 | No. Tests use recorded or stubbed replies. The tool-call reply shapes are copied from the Ask lab's saved exchanges (real Groq replies, already paid for) |
| Optional smoke after G4 (one three-step question through `chat` with tools, one reply call, by hand) | about 12,000 | `gpt-oss-20b` | under 1 | Yes. Not required for any exit check. Skip unless G3's shapes look wrong against a real reply |

## 8. Fallbacks (build plan section 3 register)

| Item | Register row | What this plan does |
| --- | --- | --- |
| JSON-object mode for Qwen, one re-ask, then a clear error | "JSON-object mode for Qwen, in every role, entry included" | **Keeps it** (G1). Change the row: it covers `chat()` with `response_format` (the Ask reply role too), not tool calls. It does **not** apply to tool calls: no re-ask in the gateway; the Ask loop handles an invalid step (register row "Invalid step re-asked", built in task 4.6) |
| Unreadable `Retry-After` means 60 seconds | "An unreadable Retry-After from Groq means waiting 60 seconds" | **Keeps it**, unchanged |
| An entry of more than 4 items is refused | "An entry of more than 4 items is refused with split it..." | **Keeps it**, applies by the entry and review models (G2). Replaced by 3.2 later |
| No automatic switch to another model | (stated in G2) | Not a fallback. An unavailable model fails clearly. A role's own default (`ask_step` on `gpt-oss-20b`) is a setting's default, not a switch |
| Ask step waits | "Ask step waits" (new, built in Phase 4) | Not built here. Trigger: the gateway answers 429 with `Retry-After` of 60 seconds or less during a question. The loop waits and repeats the step, up to 120 seconds in all, and the wait is not counted as a call. Why: a question is about 10,000 tokens and a minute allows 8,000 on gpt-oss-20b. G3 and G4 only return the 429 |
| Word-list exception: the `aur`/`and` count in `output_cap` | "Word-list exceptions" (new) | **Keeps it, time-limited.** `gateway.output_cap` counts the items of an entry by the words `aur` and `and`. Removal: Phase 3 step A8. Exit grep: no `aur` in `gateway.py`. G2 to G4 do not touch it |
| A role with no setting uses `QWIKLOG_GROQ_MODEL` | none (an ordinary setting with a default) | Not listed, per the register's own rule. Said here so it can be inspected |

**This plan adds no fallback.** The Ask loop's own retry of an invalid step and its wait for the per-minute window are in the Phase 4 plan.

## 9. Order of work and what depends on what

| # | Step | Depends on | Stream | Merges before |
| --- | --- | --- | --- | --- |
| 1 | G2 a model per role | G1 branch | B | G3; 3A step 4 and 5 |
| 2 | G3 chat and native tool calls (with the three extra G1 tests) | G2 | B | G4, Phase 4 step 12 (the agent loop) |
| 3 | G4a the two Ask roles | G3 | B | G4b |
| 4 | G4b migration 011 and Ask step records | G4a, and migration 010 merged and applied first (contiguous prefix) | B | Phase 4 step 12 |
| 5 | G exit checks: update the register row; ADR 006 amendment part 2 records the role defaults | G4a | B | (Phase 4 step 7 needs only part 1) |

**Weeks (cross-stream order, first four weeks).** Stream B: week 1 G1 live check and merge, G1.5, ADR 006 amendment part 1 (tools and labels; no dependency); week 2 G2, with the `MODELS` line for `gpt-oss-safeguard-20b`; week 3 G3, G4a, G4b (011); week 4 Phase 4 step 12. Phase 3A and Phase 5 follow. Phase 4 step 7 needs only part 1 of the amendment, so it does not wait for G. Phase 4 step 4's live run uses role `research`. Each live run needs the owner's go-ahead (section 7).

**G exit checks (from the build plan), all to be run, not assumed**

- [ ] G1 merged after its live check (or the owner accepts a stated difference).
- [ ] G2 to G4 merged with their tests; a model per role works for entry and Ask.
- [ ] ADR 006 amendment part 2 (role defaults: ask_step, ask_reply, and the other roles' "unset means the global model") is written after G4a. Part 1 (tools and labels) was written in week 1.
- [ ] The fallback register's JSON-object row is updated as in section 8.
- [ ] `make -C ops test` passes on the merged result.

## 10. Questions for the owner

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | Migration 011 goes to G4b (Ask's step records), and Phase 2's first migration becomes 012 (the full table is in build plan section 3). Is that right? | Settled by the council: yes. 011 merges after 010 and before 012 to 023; 024 and 011 each list every node name if they merge second. Nothing else is affected: no Phase 2 migration exists yet |
| 2 | An Ask question cannot finish inside one minute under Groq's 8,000-tokens-a-minute limit (about 3,600 tokens a call, 4 to 7 calls). What should the loop do when the gateway says "busy, retry in N seconds"? | Let the loop wait for the window, at most about 120 seconds in all for one question, and show the owner "waiting for the model's per-minute allowance". Also cut each call to about 2,500 tokens by shortening the tool descriptions (task 4.3d). Add one register row for the wait ("Ask step waits", section 8). If you say no: the question fails with the 429 message after spending its tokens |
| 3 | `QWIKLOG_ACTOR_RPM` is 10 a minute. An Ask question uses 4 to 7 calls. Raise the default to 20? | Yes. It is only a ceiling on one person's speed. Not a production setting yet |
| 4 | Should `QWIKLOG_GROQ_MODEL` (the global model) also move `ask_step` and `ask_reply`? | No. Their own default is `gpt-oss-20b` (your 4 December decision), so one global setting cannot move the agent onto Qwen by accident (Qwen can write only 1,000 output tokens a minute). Only the Ask variables change them |
| 5 | Is it acceptable that `QWIKLOG_GROQ_MODEL_RESEARCH` must stay unset while the frozen research experiment runs? | Yes, with one lift: research runs for the Ask study may set it. The frozen experiment itself must not. The research code is frozen, and the setting exists for later runs |
