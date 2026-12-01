> **Stale, marked 2 December 2026.** Written 27 November 2026, last updated 28 November 2026; newer changes have since made it out of date. It summarises the initial proposal. The design has since changed: the refined proposal, no offline mode, and a LangGraph entry pipeline with a review step. For the current state, see [the refined proposal](../docs/proposals/Qwiklog_Refined_Proposal.md) and [the build plan](../QWIKLOG_BUILD_PLAN.md).

# Product scope and user workflows

Small retailers often keep sales, stock and customer credit in a paper *khata* (ledger) or a form-based app. Slow entry leaves gaps in the books. A shopkeeper who asks how much sugar sold last week, who owes money, or whether the month was profitable needs a figure traceable to the shop’s own transactions. The proposal pairs easier capture with verifiable answers. [§§1–2, pp. 1–2](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=1)

## Users and alternatives

The primary users are owners and staff of general or kiryana stores, medical stores, and mobile or electronics shops. Small distributors are a later audience. Family members and accountants are secondary users who review the books. Recording supports Roman Urdu, Urdu and English. Research also covers questions that mix languages.

The proposal describes paper as familiar and free, with slow entry, errors and no backup or analysis. DigiKhata, Easy Khata and Udhaar Book offer digital entry, reports and reminders but still require forms. TalkToTask, AI Khata Book Pakistan, Accountio, Khata Bhai and Blipko illustrate demand for conversational entry. The proposal identifies a gap in published evaluation of their answers over a shop’s own data. General chat assistants lack that connection and an audit trail. Qwiklog’s proposed differentiators are SQL-backed evidence or abstention, published benchmark results, vocabulary learned from owner confirmations, and both dashboard and chat access. [Table 2 and §2, pp. 1–2](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=1)

## Feature scope

| ID | Scope | User-visible behavior |
| --- | --- | --- |
| F1 | Core | Sign up, choose a business type, and add products and prices individually or as a list. |
| F2 | Core | Speak or type sales, purchases, expenses, credit given and payments received. |
| F3 | Core | Review the confirmation card before saving. Clarify an ambiguous match (“Basmati ya Sela?”), review a proposed new product, edit or undo. |
| F4 | Core | Ask about the business in Roman Urdu or Urdu. Get an exact answer with an evidence table, or an explicit “not sure” when evidence is insufficient. |
| F5 | Core | See sales, profit, top and slow items, stock, outstanding credit and trends on a dashboard without filling in forms. |
| F6 | Core | Link Telegram or WhatsApp from settings and use the same features by text and voice note. |
| F7 | Core | Receive a short nightly summary of the day. |
| F8 | Extended | Hear answers spoken aloud in Urdu. |
| F9 | Extended | Photograph a supplier bill to prepare purchase entries. |
| F10 | Extended | Receive low-stock and overdue-credit alerts. Sending a credit reminder to a customer requires explicit owner approval. |

Voice **input** is core (F2, F6). Spoken replies are extended (F8). That distinction matters when defining a first demo. [Table 3, p. 2](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=2)

## Two messages that explain the product

- **“Aslam ko 2 packet doodh udhaar diye.”** The shopkeeper gave Aslam two packets of milk on credit. The system must identify the customer, product, quantity, unit and credit treatment. A voice entry shows its transcript on the confirmation card. An ambiguous product triggers a question, and a missing product triggers a proposal. After confirmation, the write tool saves the transaction and the system can retain a confirmed spelling for this shop.
- **“pichlay hafte kitni cheeni biki?”** The owner asks how much sugar sold last week. The ask path resolves the shop’s product and sales measure, computes the dates in code, and queries the shop’s records. The result determines the quantity and evidence shown. For a multi-part question the verifier checks coverage of every part. It can return a supported partial answer or abstain.

These examples share the shop’s vocabulary. Only the record workflow changes the business ledger. See the [pipeline step order](architecture.md). [Figure 2, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)
