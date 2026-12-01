> **Stale, marked 2 December 2026.** Written 27 November 2026; newer changes have since made it out of date. It is a stream report from the first increment, before Phase 0, the Groq gateway, the removal of offline mode and the entry graph. For the current state, see [the build plan](../../../QWIKLOG_BUILD_PLAN.md).

# Web implementation log · 27 November 2026

The initial browser workflow connects a shop owner to the catalog, records a reviewed purchase and credit sale, then shows the resulting stock, balance and dated evidence. The [implementation contract](../PLAN.md) defines the API. The [delivery plan](../../../refinement/delivery.md) defines the demo.

## Assignments

| Owner | Planned work |
| --- | --- |
| Web lead | Build the Next.js shell, shop session, same-origin API client and shared styling in `apps/web`. Manage dependencies and verify the production build and browser workflow. |
| Web capture worker | Implement typed and voice entry, editable transcripts, line and payment corrections, unresolved issues and retrying confirmation of the same draft revision. |
| Web reports worker | Implement catalog setup, stock and credit views, and questions with supporting evidence. |
| Web logger | Maintain this file and report verified outcomes to the web lead and master logger. |

## Implementation

- The web lead added the same-origin rewrite in `apps/web/next.config.mjs` and the client contract in `apps/web/lib/api.ts`. Requests send the shop bearer token. PKR entry preserves up to two decimal places and distinguishes an unspecified payment from zero cash paid.
- The web lead connected the five workspace views in `apps/web/app/page.tsx` and styled them in `apps/web/app/styles.css`. Switching views preserves in-progress edits. The shop token survives refresh in tab session storage and disconnect clears it. The app layout loads packaged fonts from the dependencies pinned in the web lockfile. The lead generated the shop illustration with OpenAI ImageGen and converted it to `apps/web/public/shopfront.webp`.
- The capture worker added `apps/web/components/AudioCapture.tsx`. A user can record or upload a clip, choose when to send it for transcription and retry with the same file after a provider error. The client checks the API's 10 MiB upload limit and derives a supported media type from the extension when the browser supplies a generic one.
- In `apps/web/components/Capture.tsx`, the same worker added line and payment review, explicit issue acknowledgement and revision approval. A retry uses the original draft ID and revision as its key. A voice draft request carries both the original transcript and the reviewed wording.
- The reports worker added `apps/web/components/ShopTools.tsx`. The catalog accepts names, aliases, units, prices and party roles. The balances view displays six accounting totals, quantities and ledger event IDs. The questions view displays the submitted question alongside its returned status, mode, dates and evidence.
- The reports worker added the dashboard in `apps/web/components/Overview.tsx` and a receipt dialog to `ShopTools.tsx`. A posted event in balances or question evidence opens its dated receipt with the party, transcript, reviewed wording, lines, discount, cash and amount due.

## Checks and remaining evidence

The web lead ran `NEXT_TELEMETRY_DISABLED=1 npm run build && npm test` in `apps/web` with Next.js 16.4.6 and Node 22.23.5. The production build generated the homepage, TypeScript passed and both client tests passed.

The lead started that build with `npm run start -- --hostname 127.0.0.1 --port 3100`. A Playwright check in Chromium opened the seeded shop through the real API, saw PKR 1,000.00 opening cash, exercised all five views at widths of 1,220, 390 and 320 pixels, and disconnected and reloaded. Both illustration placements decoded. The checks found no page overflow or uncaught errors. This read-only run created no entries.

The lead ran axe-core against the desktop sign-in screen and all five connected production views. Its WCAG 2.0/2.1 A and AA rules reported zero violations on those screens. Chromium with a simulated microphone also verified that leaving New entry stops every active audio track and preserves the clip for later transcription. The final `npm run build && npm test` passed after this change.

The web logger ran `npm test` in `apps/web` on Node 22.23.5. Both tests in `tests/api.test.mjs` passed. They cover PKR conversion, missing and zero values, invalid prices, the bearer header and surfaced API validation errors. The request test used a mock fetch.

The capture worker ran `./node_modules/.bin/tsc --noEmit --incremental false --pretty false` from `apps/web` after adding the capture components. The check exited successfully.

The capture worker exercised the components in headless Chromium with fixture HTTP responses. A multi-line edit rounded 0.125 units at PKR 0.04 to PKR 0.01. Outstanding issues prevented posting until acknowledged and saved. A double click, a failed confirmation (HTTP 503), its retry and receipt replay used the same revision key and produced a single posted notification. Transcription accepted a multipart WAV and a simulated microphone recording. A failed transcription could be retried, and the draft request included the original and edited words. The run recorded zero uncaught browser errors and used no live speech provider.

From the same directory the reports worker ran `./node_modules/.bin/tsc --noEmit --skipLibCheck --jsx react-jsx --esModuleInterop --target ES2022 --module ESNext --moduleResolution bundler --strict components/ShopTools.tsx`. It passed. An isolated Playwright run in headless Chrome used the real client with mocked HTTP responses. It verified that a failed product submission kept the form, retry sent PKR 123.45 as 12,345 paisa with aliases, and a supplier could be added. It also verified tab draft preservation, six balances, decimal stock, dated event IDs, all four question statuses, both generation-mode labels and evidence display. Chrome recorded no page errors.

The reports worker then verified both dashboard states and type-checked both components. The expanded browser check opened receipts from balances and questions, retried a failed receipt request, verified displayed amounts and wording, and checked keyboard focus after Escape. A delayed response from a closed dialog left the active dialog intact.

The orchestrator exercised Chromium through Next.js and FastAPI against PostgreSQL. The reviewer filled in missing cash for a ten-bottle purchase, posted it, then posted and replayed a Roman Urdu credit sale for two bottles. Replay returned the same event. The browser showed eight bottles and PKR 300 due.

At 390 pixels wide, Chrome returned PKR 300 for “aaj Aslam ka kitna udhaar baqi hai?” The linked receipt showed two bottles at PKR 150 each with zero cash paid. Escape dismissed the receipt. The item-sales question returned two bottles sold today. The live speech assessment still needs a configured transcription provider and consented recordings. [Integration evidence](../LOG.md)

The web lead added the typed `evidence_truncated` flag to the questions client. When the API sets it, the evidence list explains that the total includes all matching receipts and shows links to the eight most recent. Chromium verified the notice appeared and disappeared with mocked true and false responses containing the same eight IDs. The production build and both client tests passed after the change.

## Customer receipts and supplier payments · 27 November 2026

The team chose the party statement as the starting point for a cash settlement. The server derives the payment direction from the party's role. The operator reviews the server's proposed allocations, either oldest first or against a selected invoice or bill, before explicitly confirming a draft revision. The existing confirmation and posted-receipt endpoints serve both kinds of payment. [Payment contracts and acceptance fixture](../PLAN.md#payment-contracts)

| Owner | Assignment |
| --- | --- |
| Web lead | Implement the payment editor, integrate the statement into the authenticated workspace, maintain the API types and styles, and run the production build and accessibility checks. |
| Payment review worker | Help design the editor interface and recovery of confirmations with a missing response. |
| Statement worker | Display the selected party's role, running balance, open and settled documents and linked receipts. |
| Event display worker | Label all four event kinds and show payment direction and linked allocations in posted receipts. |
| Browser check worker | Exercise the payment workflow in Chromium and identify which checks use HTTP fixtures. |
| Web logger | Record verified changes and their evidence here and relay results to the web lead and master logger. |

The lead added Statements to the workspace navigation in `apps/web/app/page.tsx`. In `apps/web/lib/api.ts`, settlement previews carry typed invoice allocations and balances, while merchandise drafts retain their product lines. The API client now preserves the HTTP status on errors so the reviewer can distinguish a stale allocation from a service failure.

The statement lists each dated event's signed change and running balance alongside the original document's current unpaid amount. Fully paid documents display “Settled.” Each row opens its source receipt. After posting, the statement and workspace totals both refresh. [Statements component](../../../apps/web/components/Statements.tsx)

The web lead's payment editor sends the cash amount in integer paisa and shows the server's dated invoice allocations and balances before and after payment. Edits and allocation conflicts require another preview. Before posting, the editor saves the reviewed revision and confirmation key in tab storage so the same request can recover a receipt after an interrupted response or reload. If storage is unavailable, the reviewer can still retry while the tab stays open. [Payment review component](../../../apps/web/components/PaymentReview.tsx)

The dashboard and balances view label customer receipts as cash received and supplier payments as cash paid. The payment receipt shows the counterparty, date, cash amount and amount applied to each original invoice. The operator can inspect a linked sale or purchase and return to the payment in the same dialog. [Overview](../../../apps/web/components/Overview.tsx) · [Balances and receipts](../../../apps/web/components/ShopTools.tsx)

The web logger ran `npm test` in `apps/web` on Node 22.23.5. Three tests passed, covering PKR input, authenticated requests, validation errors and preservation of a gateway timeout's HTTP 504 status when its body is plain text. The HTTP tests used mocked responses. [Client tests](../../../apps/web/tests/api.test.mjs)

The statement worker used Chromium with controlled API responses and a stub payment editor. Switching from Aslam to Noor before Aslam's response arrived showed only Noor's bill and payment. The check covered signed changes, settled documents, receipt links, the party selector lock, pending editor state across refresh and navigation, refresh after posting and restoring the selected party on reload.

The event display worker's strict TypeScript check passed for Overview and ShopTools. In a 390 × 844 Chromium viewport with controlled HTTP responses, both recent-event lists showed PKR 100 received from Aslam and PKR 400 paid to Noor. The worker verified the dated allocations, source invoice and transcript, receipt links from questions, retry after an HTTP 503, returning to the payment and restoring focus on close. Chromium recorded zero uncaught page errors.

The browser check worker ran the [payment retry smoke test](../../../apps/web/tests/payment-retry.smoke.mjs) against an isolated Next.js development server, using Chrome 156.0.8078.79 and Playwright Core 1.65.1 with intercepted HTTP. The fixture recorded Aslam's PKR 50.30 before dropping the response. After a hard reload, retry sent the original draft, revision and key. The fixture recorded one cash entry.

In the same environment, an additional browser workflow rejected zero, negative, sub-paisa, exponential and unsafe integer amounts. With PKR 150 and PKR 200 outstanding on two invoices, a competing PKR 75 receipt made the original preview stale. After HTTP 409, the operator refreshed the same draft, reviewed revision 2 applying PKR 75 and PKR 105.50, and confirmed. Replay preserved the PKR 94.50 balance. A supplier preview for PKR 101 exceeded the available PKR 100 cash. Editing it to PKR 50.25 against a selected PKR 400 bill left PKR 349.75 due. The worker observed zero uncaught JavaScript errors or horizontal page overflow at 320 pixels for the customer and 390 pixels for the supplier.

The worker also checked a one-paisa overpayment against a selected PKR 150 sale while the customer owed PKR 350 across two sales. The selected sale blocked confirmation. Switching to oldest first and refreshing produced a new preview applying PKR 150 and PKR 0.01 to the two sales. The browser sent no confirmation while the operator reviewed the change.

The web lead forced tab storage writes and removals to fail during a browser check. When the approval response was lost, the open tab retained the key in memory and recovered the receipt with one posting. At 390 pixels wide, axe-core's WCAG 2.0 and 2.1 A and AA checks reported zero violations on the statement, payment preview and original invoice receipt. The lead also verified that Escape restored focus.

After the storage recovery change, the lead ran `NEXT_TELEMETRY_DISABLED=1 npm run build && npm test` in `apps/web`. The production build and all three tests passed. The committed-response-loss and reload smoke test also passed against the final code served on port 3000. [Browser regression](../../../apps/web/tests/payment-retry.smoke.mjs)

The orchestrator also drove Chromium against the API and an upgraded PostgreSQL fixture. After the customer receipt committed, the browser lost the approval response. Retrying after reload used the identical key and revision, and the balance question returned PKR 200 with links to the sale and the receipt. The supplier payment posted at a viewport width of 390 pixels with zero horizontal page overflow. [Integration evidence](../LOG.md#second-increment--party-statements-and-payments)
