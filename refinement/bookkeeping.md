# Enterlogue kiryana bookkeeping design

Proposed implementation, 25 November 2026. A confirmed entry should explain three things to the owner independently. What changed hands? What remains on the shelf? Who still owes whom? One posting service records the answers together. The web form, voice confirmation card and messaging integration call the same service. The dashboard and question-answering system read its posted records. These are product design assumptions for a single-location, PKR kiryana prototype. [Supervisor feedback](../docs/proposals/Dr.Akhtar_Analysis.md) · [Initial product scope](../docs/proposals/Qwiklog_Refined_Proposal.md)

## Records and ownership

| Record | Minimum fields and relationships |
| --- | --- |
| Product and unit | Shop, product ID, display name, base unit, allowed quantity increment and approved pack conversions. A carton conversion belongs to one product. Store the selected conversion on each posted line so later pack changes preserve history. |
| Party | Shop, party ID, display name and role. A person who buys and supplies has distinct customer and supplier accounts. Require a selected party whenever any amount remains due. |
| Confirmation draft | Shop, draft ID, version, source message ID, actor, extracted values, resolved IDs, quoted totals, warnings and status. Require confirmation of the latest version. Persist the link to the source and actor for audit. |
| Event | Shop, event ID, posting sequence, business date, recorded timestamp, type, actor, channel, immutable payload hash, idempotency key, optional original event and reason. A return references the original line. A correction links the reversed event and its replacement. |
| Document line | Event, line ID, product, entered quantity/unit, base quantity, price per entered unit, allocated discount, net amount and original line reference where applicable. For expenses store a category and amount. |
| Stock movement | Event and line, product, signed base quantity, signed carrying value in paisa and reason. Sale lines retain issued cost. Each movement traces to its source. |
| Journal line | Event, account, debit or credit amount in paisa, optional party and original document. Accounts include stock, cash, bank/wallet, customer receivables, supplier payables, opening equity, sales, sales returns, cost of goods sold, operating expenses and count differences. |
| Settlement allocation | Event, party role, target invoice or bill and amount applied. Distinguish tender paid, tender received and credit applied by a return. Capture payment date and method. A reversing allocation references the original. |
| Projections | Stock quantity/value by product, unpaid amounts by document and account totals by tender. Rebuild from immutable records in posting order. Store opening entries so a rebuild has a starting point. |

Use shop-qualified foreign keys throughout. An event must balance in paisa, and stock value changes must equal its stock-account journal change. Derive party control totals from journal lines and reconcile them to open documents. Preserve the party's dated statement, including settled invoices. Reports can link a figure to events, lines and allocations. Present typed or spoken amounts as proposals until the owner confirms.

## Posting contracts

| Owner action | Effect at confirmation |
| --- | --- |
| Bring opening balances into the app | Record counted stock at confirmed total cost, each tender balance and separately identified opening customer/supplier documents. Offset the net against opening equity. Missing opening stock cost requires review before posting that product. |
| Buy goods | Debit stock at net acquisition cost and credit supplier payable for the invoice. Record any immediate payment as a debit to payable and credit to the selected tender, with allocation to that bill. A fully paid anonymous purchase can post directly against tender. |
| Sell goods | Debit receivable and credit sales for the discounted total. Immediate tenders debit cash/bank and credit receivable, allocated to the invoice. A fully paid anonymous sale can debit tender directly. Debit cost of goods sold and credit stock for the items issued. |
| Receive or pay an instalment | A customer receipt debits tender and credits receivable. A supplier payment debits payable and credits tender. Allocate to identified open documents of the same shop, party and role. Preview oldest outstanding first when the owner gives no invoice and confirm that allocation. |
| Accept a sales return | Credit the unpaid portion of the original invoice first, then refund the excess against an explicitly confirmed tender. Debit sales returns for both portions. For resalable items, restore stock and credit cost of goods sold at the original issued cost. For damaged items, record the returned quantity and condition on the return line, restore at original cost and immediately write off that amount to damage expense in the same event. |
| Return goods to a supplier | Remove confirmed on-hand units at current moving-average carrying cost. Apply the supplier's confirmed credit first against the original open bill and receive any remainder by confirmed tender. Debit payable/tender for the supplier credit, credit stock for its carrying value and post the difference to a purchase-return variance account. Require original received quantity, remaining return entitlement and supplier credit amount. |
| Pay an operating expense | Debit the named expense and credit the selected tender on the business date. This first release handles paid expenses. An unpaid non-stock expense needs a separate payable workflow before it can be recorded. |
| Record a count difference | Capture counted quantity, expected quantity, reason and owner approval. A shortage credits stock at moving-average cost and debits shrinkage. A surplus debits stock at the confirmed valuation and credits count gain. Require a cost source if the product has no current value. |
| Correct an entry | Append a linked inverse with exact original amounts, allocations and movements, followed by the corrected entry if required. The original, reversal and replacement remain visible. Treat real returns as dated commercial events with their own tender and condition. |

A shopkeeper can split a sale across cash, wallet and udhaar. Immediate tender legs must sum to the stated amount paid, and the residual becomes due. Reject negative balances on individual documents, payments exceeding the selected debts, or refunds exceeding the source entitlement. Advances, open-ended store credit, taxes, expiry lots and multi-currency require later workflows. A cash refund or purchase payment needs sufficient recorded funds in the selected tender.

## Inventory and period results

Use perpetual moving weighted average for each product. After a receipt, add its base quantity and net cost to the product's carrying totals. For an issue, charge the pre-issue value times the fraction of on-hand units issued, rounded half-up to one paisa. The final issue takes all remaining value. Use exact decimal quantities and integer paisa, allocate invoice discounts across eligible lines proportional to gross amount, and distribute leftover paisa by largest remainder with line ID as a stable tie-break. Snapshot each allocation before posting. Reject a discount above the eligible gross amount.

For a partial sales return, apportion the original discounted amount and original issued cost by returned base quantity. Compute the cumulative rounded entitlement and subtract prior returns, so several partial returns recover exactly the original totals. Limit all linked returns to the original quantity. Show the amount reducing debt and the amount refunded separately on the confirmation card. An exchange posts a linked return and a new sale atomically.

Gross profit for a period equals posted sales less sales returns and net cost of goods sold. Estimated operating profit then subtracts recorded expenses, shrinkage, damage and purchase-return losses, and adds count gains and purchase-return gains. Display each component and the business-date range. Purchases increase inventory until stock is issued. Debt collection and supplier settlement change balances and tender. Profit is conditional on entered costs and expenses. Outstanding balances use entries through the requested cutoff, including debts created before the period. Show sales quantities and returns separately when an owner asks for gross units sold, or subtract returned units when they ask for net units sold.

## Posting order, retries and manual review

Serialize posts per shop for the prototype. In one database transaction, lock the shop posting row, re-read the immutable draft version, validate all quantities, tender availability, entitlements and allocations, and append the event, its lines and projection updates. Commit before acknowledging. A unique shop/idempotency key returns the original receipt for identical retries, including duplicate chat callbacks. Reject a reused key with a different payload. Enforce one successful post per confirmed draft version and consume the draft once. A competing sale that makes stock insufficient returns a revised review card. A failed validation writes no financial or inventory effects.

Use the shop's local business date and preserve a separate server timestamp and increasing posting sequence. Allow current-day posting in the prototype. Late discoveries are current-day adjustments with the historical reference date and reason. For an exact reversal, check under the same lock for subsequent movements of any affected product or subsequent allocations/returns against the affected document. Require manual review if dependencies exist or an inverse would make stock, tender or open balance invalid. The owner can correct specifically identified dependent entries in reverse order where valid, or approve a current-day count, return or settlement adjustment that describes what actually happened. Reverse and replace in one commit. Prevent a second reversal of the same event.

Send unknown pack sizes, missing cost, negative stock, ambiguous party roles, unexplained payment residuals and unlinked returns to review. State which field needs input, for example “How many bottles were in this carton?” Product and alias edits never rewrite posted lines.

## Reconciliation fixture

All amounts are PKR. Start with PKR 2,000 opening cash, no debts and no stock. Each sugar packet is one base unit. A recorded purchase price change tests the valuation rule.

| Seq | Confirmed event | Stock units / value | Cash | Customer due | Supplier due |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Confirm opening cash | 0 / 0 | 2,000 | 0 | 0 |
| 1 | Buy 10 packets at 100, pay cash | 10 / 1,000 | 1,000 | 0 | 0 |
| 2 | Buy 10 at 120 from Noor on credit | 20 / 2,200 | 1,000 | 0 | 1,200 |
| 3 | Sell Aslam 6 at 160, give 60 total discount, take 300 cash | 14 / 1,540 | 1,300 | 600 | 1,200 |
| 4 | Aslam returns 2 resalable packets against the invoice | 16 / 1,760 | 1,300 | 300 | 1,200 |
| 5 | Receive 250 cash from Aslam against that invoice | 16 / 1,760 | 1,550 | 50 | 1,200 |
| 6 | Pay Noor 500 cash against the second purchase | 16 / 1,760 | 1,050 | 50 | 700 |
| 7 | Count 15 packets and approve one missing unit | 15 / 1,650 | 1,050 | 50 | 700 |
| 8 | Pay 40 cash for shop cleaning | 15 / 1,650 | 1,010 | 50 | 700 |

The return reduces Aslam's debt by 300 and restores 220 of stock cost. Net sales are 600, net cost of goods sold is 440 and gross profit is 160. Shrinkage of 110 and cleaning of 40 leave estimated operating profit of 10. Closing cash, stock and receivables sum to 2,710. Less the 700 payable, this equals opening equity of 2,000 plus the 10 profit.

For a separate refund test, branch after event 8 and return one more resalable packet from the same invoice. Its selling value is 150. Clear the remaining 50 receivable, refund 100 cash and restore 110 stock cost. Expected closing cash is 910, stock is 16 units worth 1,760, customer due is zero and supplier due is 700. A duplicate submission must yield the same receipt. A request to return four more packets exceeds the three remaining eligible units and must leave these totals unchanged.

For a correction test, start again at event 8. The owner finds that cleaning cost PKR 30 and originally entered 40. Preview a linked reversal returning 40 to cash and a replacement paying 30. Commit them together. Closing cash becomes 1,020 and operating profit becomes 20. Stock of 1,650 plus cash of 1,020 and receivables of 50 less payables of 700 equals 2,020. Both the original expense and its correction stay visible. Replaying the confirmation must preserve that closing balance.
