> **Stale, marked 2 December 2026.** Written 27 November 2026; newer changes have since made it out of date. It is a stream report from the first increment, before Phase 0, the Groq gateway, the removal of offline mode and the entry graph. For the current state, see [the build plan](../../../QWIKLOG_BUILD_PLAN.md).

# Capture implementation log · 27 November 2026

Capture turns typed or transcribed shopkeeper input into an editable sale or purchase draft. The first increment covers catalogue base units, invoice discounts, one cash payment and any remaining credit. Ledger owns revision checks and posting on explicit confirmation. [Implementation contract](../PLAN.md) · [Language design and acceptance fixtures](../../../refinement/language.md)

## Team assignments

| Owner | Responsibility |
| --- | --- |
| Capture lead | Export the package interface, select the configured mode, resolve model-proposed mentions against the shop catalogue, and test those decisions. |
| Offline worker | Implement a bounded decoder and test supported language and ambiguous inputs. |
| Transport worker | Implement OpenAI structured extraction and speech transcription through HTTPX. Test requests, responses and provider failures using a mock transport. |
| Capture logger | Maintain this evidence and report results to the capture lead and master logger. |

## Contract for API and review

- `extract(text, catalog)` accepts the authenticated shop's product and party records. It returns `kind`, ordered `lines`, `party_id`, `paid_paisa`, `discount_paisa` and `issues`. Each line contains `product_id`, a decimal-string `quantity` and integer `unit_price_paisa`. Missing evidence may produce null fields. Missing payment stays null.
- Match names and aliases within a shop and use the expected party role. A collision, uncertain unit, unclear payment or unrecognized qualifier must hold review until corrected.
- `transcribe(audio_bytes, content_type)` returns the transcript. The API passes original input separately to ledger so the reviewer can compare the draft with the shopkeeper's words. Provider keys belong on the server.

## Review examples

| Input or condition | Expected review |
| --- | --- |
| Buy ten milk bottles at PKR 100 each, with payment omitted | Purchase quantity `"10"`, price `10000` paisa and null payment. The reviewer can enter PKR 1,000 cash. |
| Sell two milk bottles to Aslam at PKR 150 each, entirely on credit | Sale quantity `"2"`, price `15000` paisa and cash paid `0`. Ledger computes PKR 300 due. |
| Two tea products share “laal patti” | Ask the reviewer to choose a product. |
| “Chai ke do packet 200 each, bees kam, cash.” | Clarify whether the PKR 20 discount applies once or per packet. |

## Verification and open work

The capture lead ran `.venv/bin/python -m pytest -q tests/capture` from the repository root. All 84 cases passed in 0.52 seconds, including 42 offline decoder, 32 mocked provider and 10 package tests. The logger independently repeated the same command and saw 84 pass in 0.49 seconds.

The suite includes the browser entry field's example, “Bought 10 milk bottles at 100 rupees per bottle.” It produces a ten-bottle purchase at 10,000 paisa each with payment left open. [Browser entry](../../../apps/web/components/Capture.tsx) · [Regression case](../../../tests/capture/test_offline.py)

- The offline decoder recognizes one item in a bounded English, Roman Urdu or Urdu-script pattern. Tests verify the ten-bottle purchase, the two-bottle credit sale, and a half-kilogram sugar sale quoted at PKR 150/kg with PKR 75 cash. They also verify that mixed payments, multi-item wording, unknown qualifiers, wrong-role parties and unrecognized prices or units prompt review. [Offline decoder](../../../services/api/qwiklog/capture/offline.py) · [Offline tests](../../../tests/capture/test_offline.py)
- The entry point defaults to offline extraction and disabled transcription. Setting a provider key alone does not enable a network call. Every model draft requires the reviewer to compare it with the original words, even if the provider returns no issues. [Package interface](../../../services/api/qwiklog/capture/__init__.py) · [Interface tests](../../../tests/capture/test_capture.py)
- The provider requests strict structured output, validates facts and checks that cited phrases occur in the input. HTTPX posts each audio clip using a container-specific file suffix. The mock tests cover authentication, quota, network and malformed-response failures. [Transport](../../../services/api/qwiklog/capture/provider.py) · [Transport tests](../../../tests/capture/test_provider.py)
- Shop matching normalizes case, digits and spacing and compares names and aliases inside the supplied catalogue and party role. A mismatched base unit clears model-proposed quantity and price for review. [Vocabulary](../../../services/api/qwiklog/capture/vocab.py)

The module checks used fictional catalogue records and made zero live provider calls. The language pilot requires consented recordings, live credentials and independent bilingual review before it can report transcription or model accuracy. The orchestrator owns the separate end-to-end check from HTTP input through ledger confirmation.
