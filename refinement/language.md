# Qwiklog voice entry and shop vocabulary

Proposed product design for the kiryana pilot, 25 November 2026. A shopkeeper can speak or type a transaction in Urdu, Roman Urdu or mixed Urdu and English, correct what Qwiklog understood, and approve the financial effect. Use one speech recognizer and one few-shot structured extractor. The primary research comparison remains database question answering. [Original research plan](../project-memory/research.md) · [Faculty feedback](../docs/proposals/Dr.Akhtar_Analysis.md)

## From an utterance to a posted receipt

1. Show the original transcript alongside an editable field. Typed input enters at the same step. Preserve original script and numerals for review. Use normalized digits, spelling variants and transliteration as lookup aids. When speech recognition loses a quantity or name, offer re-recording, typing or a catalog picker.
2. Extract a draft with transaction type, date, counterparty mention and role, and an ordered list of item mentions, quantities, units, quoted amounts and price basis (each, per weight or line total). Represent discounts with scope, fixed amount or percentage. Capture each payment method and amount separately from the credit balance. Keep the source phrase for each field and use an empty value when evidence is missing.
3. Resolve mentions within the authenticated shop and expected role. Show catalog-derived prices and the proposed shop-local date on the card. Use exact decimal arithmetic, SKU-specific pack sizes and owner-configured units. For this fixture the owner defines one pao as 250 g. Ask about ambiguous packs, prices, payment direction or discount scope. A stated total that differs from the recomputed total blocks approval.
4. Show each item, quantity, unit price, discount, net amount, cash/digital payments, named credit account, date and expected stock movement. A short prompt such as “Rs 20 poore bill par ya har packet par?” preserves the rest of the draft. Changing a field invalidates the earlier approval card. Cancel discards the draft. Silence, readback and ordinary chat replies leave it pending.
5. On explicit approval, revalidate the exact draft revision, current catalog mapping, available stock and settlement arithmetic. Send a shop-scoped idempotency key to the posting service. A repeat tap returns the original receipt. If the preview has changed, request fresh approval. A correction after posting opens a linked reversal or adjustment with its own preview, actor, reason and timestamp.

## Shop vocabulary and correction

Store a stable entity ID and type, shop ID, original phrase, normalized lookup key, source, revision, state, confirmer and timestamps. Keep product, customer and supplier candidates distinct. A fuzzy or generated spelling proposes a candidate. Selecting it for one receipt resolves that draft. A separate “Remember this name in my shop” action activates the mapping for future use and records its provenance.

If “Malik” names both a supplier and a product, use the requested field to narrow candidates. If two tea SKUs share “laal patti,” show both with pack sizes and require selection. An ambiguous question with no role clue prompts for the entity type. Store competing candidates explicitly and disable automatic selection while a same-role collision is unresolved. Never promote a choice by frequency alone.

Owner correction retires the mistaken version and records a replacement or leaves the alias unresolved. Check the expected revision on save so concurrent edits trigger a fresh choice. Recheck open drafts that used the old revision. Receipts retain the original entity and alias revision. List affected receipts for review and use the financial correction flow if needed. Apply the same active alias snapshot to the entry and question-answering paths and freeze it during benchmark comparisons.

## Acceptance fixtures

Run each case independently with sufficient opening stock, PKR prices as stated and no prior party balance. Amounts and stock deltas below are expected outcomes. All postings require confirmation.

| Input | Expected review or posting |
| --- | --- |
| “Ali ko do kilo cheeni 150 rupay kilo aur chai ka aik packet 200 mein diya. Poore bill pe 50 kam. 200 cash, 100 Easypaisa, baqi udhaar.” | Sugar 300 + tea 200 − invoice discount 50 = 450. Cash 200, digital 100, Ali owes 150. Stock decreases by 2 kg and one packet. |
| “آدھا کلو چینی، ڈیڑھ سو روپے فی کلو، نقد بیچی۔” | Sell 0.5 kg sugar at 150/kg. Show 75 cash, zero credit and stock −0.5 kg before approval. |
| “Chai ke do packet 200 each, bees kam, cash.” | Ask whether 20 applies once or per packet. Bill-level gives 380 cash. Per-packet gives 360. No posting while unresolved. |
| “Malik se tel ki do petiyan 1200 rupay peti lein, 1000 cash diye, baqi udhaar.” | Ask which oil SKU and pack size if ambiguous. With 12 bottles per case, receive 24 bottles, purchase 2,400, pay 1,000 and owe supplier Malik 1,400. |
| “Ali ko laal patti do pao di, chhe sau kilo, cash.” | Two matching loose teas require selection. With the confirmed 250 g pao, 0.5 kg × 600 = 300 cash. Only the selected SKU decreases. |
| “Ali ke khate mein paanch sau.” | Ask whether Ali paid an existing debt or bought on credit. A receipt requires an eligible balance and payment method. A credit sale requires item and pricing details. |
| “Bill 450 hai, cash 300 aur card 200.” | Payments exceed the stated bill by 50. Request corrected amounts or explicit clarification. Never infer a discount or a negative debt. |
| “Ek packet 200 cash” followed by an edit to two packets at 200 each | Old card fails revision check. Approving the new card twice yields one sale for 400 and two packets issued. |

## Verification and deferred training

Use three consenting team members and fictional shop details. In Assignment 3, two speakers each record six development clips from six shared scenarios (12 clips). Treat all published examples, prior recordings and rehearsal material as development data. Reserve the third voice before tuning. If all three voices already informed development, disclose that the final speaker is familiar.

For Assignment 4, reserve 12 fresh scenario families before tuning. A family groups paraphrases of the same transaction structure and ambiguity. Changing a price, name or script keeps the case in its original family. Check families against the development inventory and replace overlaps before freezing the test. Select eight families with complete facts and four requiring clarification. Cover purchases, sales, collections, supplier payments, multiple lines, local units, split settlements and discounts across them. For each family the reserved speaker records two naturally phrased clips, one quiet and one with mild background noise (24 final clips). A bilingual reviewer writes two typed variants per family (24 typed inputs), balancing Roman Urdu, Urdu script and code-mixing at eight inputs each. Report 12 independent scenario families and one evaluation speaker. Repetitions share underlying tasks and the team sample gives limited evidence about other accents or shops.

Keep the consented audio, recognizer output, independently transcribed human reference and expected draft or clarification linked by scenario ID. Freeze prompts, recognizer, alias snapshot and catalog before final testing. Run each clip from both the recognized and reference transcripts to locate transcription errors. Report intent accuracy, schema validity, exact full-receipt match after deterministic normalization, errors in entities, units, amounts and payment direction, clarification decisions and latency. Break out counts by input mode before and after correction.

Proposed demonstration thresholds are at least 14 of 16 complete inputs producing the exact draft before editing in each mode (voice and typed), and all eight ambiguous inputs in each mode held for clarification. Require zero unconfirmed or duplicate postings during approval, cancellation, stale-card and retry checks. If a threshold is missed, publish the original scores, correct the issue on development cases and label any rerun. These are design targets.

Defer QLoRA. If training is reopened, generate phrases from balanced, human-authored transaction structures with code-computed labels. Validate every row against the schema, catalog, unit, discount and settlement rules. Blind-annotate every retained utterance for intended meaning with a bilingual reviewer, double-label ambiguous and disputed cases, and adjudicate or exclude disagreements. Record distributions for script, speaker register, regional expressions, spellings, quantities and transaction type. Deduplicate near-paraphrases, split by scenario family before generation and keep independently human-authored RU-Record examples out of prompts and training. Publish rejection counts, coverage gaps and reviewed sample counts before comparing a tuned extractor with the frozen few-shot baseline. The proposal's 1,000–2,000 synthetic examples and 10% spot check are historical estimates. Training volume depends on review capacity.
