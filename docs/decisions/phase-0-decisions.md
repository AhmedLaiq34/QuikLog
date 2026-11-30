# Phase 0 decisions taken without the owner

Choices made while building Phase 0 unattended (from 1 December 2026). Each can be reversed: read the
reason, then say what to change. Decisions the owner made are in the build plan, section 17.

| # | Task | Decision | Why | To change it |
| --- | --- | --- | --- | --- |
| 1 | All | One pull request per step, merged by fast-forwarding `main` after CI is green, with no human review | The agreed task list says each step is one pull request merged only with CI green. A fast-forward keeps every commit with the single author set locally. GitHub's merge button could record a different email | Revert a merged step, or ask for pull requests to be left open |
| 2 | 0.1 | CI uses only free features: one `ubuntu-24.04` standard runner, official actions, no secrets. No branch protection or required checks, which need a paid plan on a private repository | The owner's rule | |
| 3 | 0.1 | A failed run keeps the browser report for 3 days | Free storage is limited | Delete the upload step in `.github/workflows/ci.yml` |
| 4 | 0.5 | The experiment has no HTTP route at all, not even an owner-only one. It runs from `python -m research.pilot` | The plan allowed either. No route means nothing for a viewer or a leaked token to spend quota through | Add a configuration-gated owner route |
| 5 | 0.5 | The product and the experiment now hold two copies of the registry, SQL grammar, date parsing and answer renderer | The plan asks for a frozen copy, so a product fix cannot change research results | |
| 6 | 0.8 | `create-shop` generates a random owner token, prints it once and stores only its digest. There is no way to show or reissue it yet | A chosen or default token is guessable. Accounts and sign-in arrive in Phase 2 | Add a `new-token` command |
| 7 | 0.8 | The command `seed` is renamed `seed-demo`. Running `create-shop` twice makes two shops | The name now says the records are fictional. "Twice adds nothing" applies to the demo seed | |
| 8 | 0.2 | If the model names a unit that is not in the words, the unit is dropped but the quantity and price are kept, read in the product's base unit, with a warning that must be ticked | The plan says a failed phrase blanks only its field. Blanking the figures too would lose correct data. Risk: the owner ticks without reading | Blank quantity and price when the unit fails its check |
| 9 | 0.2 | A stated discount that fails its check is left blank, which blocks approval, instead of becoming zero | Zero would silently change the bill | |
| 10 | 0.4 | The 180-day retention clears only the model's raw reply. The shopkeeper's words, the parsed result and warnings are kept for good | They are the shop's own record of what was asked. Customer names are in them | Have `purge-audit` delete whole rows, or set a period for words |
| 11 | 0.4 | `purge-audit` is run by hand. Nothing schedules it yet | There is no scheduler until packaging (Phase 6) | |
| 12 | 0.4 | If the audit record cannot be written, the model is not called and the request fails | An untraceable posting is worse than a retry. This is not a fallback | |
| 13 | 0.4 | Voice transcription calls are not in the new tables, only in the gateway's metadata log | The plan's task names entry, question and reply. Voice is Phase 5 | Add a `transcription` workflow in Phase 5 |
| 14 | 0.4 | "Code version" is a hash of the running package's source files | It works without Git at run time, and it changes whenever the code does | |
| 15 | 0.4 | Moved `gateway.py` and `audio_gateway.py` into `qwiklog/ai/` in their own commit | The plan's layout puts them there, "in 0.4 or 0.6" | |
| 16 | 0.7 | The gateway now enforces 1,000 output tokens a minute on Qwen, found during measurement. Before this fix every live call was refused | Groq's own refusal message states the limit | Set `QWIKLOG_GROQ_OTPM` if the account's limit changes |
| 17 | 0.7 | A call Groq rejects holds no tokens. A call with no answer still holds its reservation | A rejected call wrote nothing, and holding 5,800 tokens made the retry fail | |
| 18 | 0.7 | Each entry's output cap is sized from its words instead of a fixed 1,024. A long many-item entry can be cut off and refused with "split it" | The cap counts against the output limit. A fixed large cap would allow only one entry at a time | Tune `output_cap` in `qwiklog/ai/gateway.py` |
| 19 | 0.7 | Live measurement calls were made without asking again: about 60 calls and 40,000 tokens (20% of a day) in task 0.7 | The plan you ordered includes this run, and you were asleep | |
| 20 | 0.7 | Added a small evaluation runner (`evals/run.py`) with 30 entry and 22 question cases I wrote, and saved their replies | The measurement, the 0.9 regression tests and Track E all need them. The cases are unreviewed development data | Have a second person review `evals/*/dev.jsonl` |
| 21 | 0.7 | ADR 001 is marked final although two console checks are open (input limit breakdown, Data Controls) | Only you can see the console | Reopen the ADR after checking |
| 22 | 0.9 | Cash from the model is kept only if the words state the amount, or it is zero with credit or no-cash words. A total the model worked out is dropped, and Python fills it only for cash words | The plan says the model never calculates. Applied to purchases too, not only cash sales | Limit the fill to sales in `capture/__init__.py` |
| 23 | 0.9 | The catalogue price is not used when the words contain a figure the draft does not account for, such as "160 mein" | Silently showing PKR 150 when 160 was said would be the worst kind of error. Spelled-out figures ("ek sau sath") are not caught | |
| 24 | 0.9 | When the quantity is exactly 1, a stated amount is accepted as the unit price without "each" or "fi" | For one unit the total and the unit price are the same | |
| 25 | 0.9 | Fixed more than the plan listed, all found by the live run: "150 rupay kilo" as a per-unit price, quotes shortened with "...", a discount silently read as zero, "3 jam" as a unit, case and script differences refusing questions, "rupees" treated as a product unit, "kab" (when) answered with a balance, and a supplier's name in a balance question | Each lost data or gave a wrong answer | |
| 26 | 0.9 | The longer prompts raise an entry from 680 to 832 tokens (about 240 entries a day instead of 290) | They fixed the point-of-view and cash errors | Trim the prompt in Phase 3 against a validation set |
| 27 | 0.9 | A second full live run (52 calls) and 8 back-to-back entries, about 40,000 tokens. About 80,000 tokens (40% of one day's allowance) were used in total on 1 December | A prompt change must be re-evaluated, and two exit checks are live | |
| 28 | 0.6 | Default allowances: 100,000 tokens a day per shop (about 120 entries), 10 model requests a minute per person, 50,000 tokens a day for research and evaluation | Room for a busy shop, eight entries a minute, and one full evaluation run a day. Not measured against real shop use | Settings in the README |
| 29 | 0.6 | Evaluation runs are charged to the research allowance with `QWIKLOG_BUDGET=research`, and share the product's quota store | Groq's limits are for the whole account, so they must be counted in one place | |
| 30 | 0.6 | The viewer role can read the books but no longer ask questions | Your decision that only the owner uses the model | |
| 31 | 0.6 | Speech has no per-shop token allowance. It is held only to the account's audio limits | Speech is measured in audio seconds and is Phase 5's work | Add a per-shop audio allowance in Phase 5 |
| 32 | 0.6 | `/api/ready` needs no sign-in and does not check the model key | It names only which part is broken. A shop can read its books without a key | |
