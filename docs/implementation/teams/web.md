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
