# Qwiklog · Revised R&D product proposal

**Team review draft · 25 November 2026 · FAST-NUCES, AI-4009 Generative AI**  
Haris Azhar, Syed Ashher Majid and Ahmed Laiq · Supervisor: Dr. Akhtar Jamil

A kiryana owner should be able to record a purchase, sell part of it on udhaar, receive a partial payment, and ask how much the customer still owes. Qwiklog will support that workflow through voice and text in Roman Urdu, Urdu script and mixed language. The owner confirms what goes into the books. Each reported figure comes from identifiable posted records. The first release serves general retail shops where packaged goods and goods sold by weight can be represented in a product catalogue.

**The primary research question is whether giving a text-to-SQL model explicit paths connecting shop vocabulary, business measures and ledger records improves its answers over retrieving matching values alone.** The primary test uses answerable Roman Urdu questions. English, Urdu-script and code-mixed versions provide paired secondary comparisons. Voice entry supplies a usable product and a separately tested capture workflow. The project can succeed as an investigation even if the graph adds no measurable benefit.

## The product the team will demonstrate

1. The owner opens a shop, adds products with base units and prices, and records goods received from a supplier. The purchase increases stock and establishes its cost. Any amount still due appears in the supplier ledger.
2. The owner dictates a sale with more than one line. The web interface shows the transcript, resolved products, units, prices, discount, money received and credit due. If two rice products fit the spoken name, Qwiklog asks which one. The owner can edit and confirm the resolved draft.
3. Posting the sale updates stock, cost of goods sold and the customer ledger together. A later payment reduces the amount due. The customer statement shows the sale, payment date and remaining balance. A correction creates a linked, dated entry that the owner can inspect.
4. The owner asks “pichlay hafte kitni cheeni biki?” Qwiklog identifies the product, resolves last week in the shop’s calendar, retrieves the recorded quantities and presents units, dates and supporting records. If a question could mean either quantity or rupee sales and the wording leaves the measure open, it asks for clarification.
5. The owner opens a report showing net sales, cost of goods sold, recorded operating expenses, operating profit, inventory and outstanding balances. The web dashboard and linked Telegram account use the same shop identity, rules and confirmation service.

The initial proposal covered several sectors and channels. This revision puts pharmacies, electronics-specific workflows, WhatsApp, spoken replies, bill photography, reminders and nightly briefs on the future-work list. The dashboard starts with the statements and reports needed to reconcile the demonstration. [Initial scope](../../project-memory/product.md) · [Supervisor feedback](Dr.Akhtar_Analysis.md)

## Architecture and trust in the books

A Next.js interface and one Telegram adapter send typed or transcribed messages to a FastAPI service. The service associates each request with an authenticated shop and actor. A language model interprets the utterance and proposes typed arguments. The application resolves product units, prices, parties and dates. Missing conversion factors, ambiguous parties or unexplained amounts keep the draft open. The owner sees the revised card before a confirmed posting reaches PostgreSQL. A duplicate delivery or a second click on the same confirmation must produce a single financial event.

Confirmed business events form the shared source for stock movements, customer receivables, supplier payables and operating reports. The ledger records amounts received or paid separately from net sales and expenses. A credit sale can affect profit on the sale date while its cash arrives later. Profit figures depend on recorded costs and expenses. The demonstration must account for opening stock, returns and corrections and disclose periods with incomplete inputs. The bookkeeping specification defines the posting rules, valuation policy and a numerical reconciliation. [Bookkeeping design](../../refinement/bookkeeping.md)

For example, the proposed sugar fixture ends with PKR 1,010 cash, PKR 1,650 in stock and PKR 50 owed by the customer. After deducting PKR 700 owed to the supplier, closing net assets are PKR 2,010. Against PKR 2,000 at opening, that agrees with PKR 10 operating profit after shrinkage and cleaning. This is a hand-calculated acceptance case for the implementation.

The language workflow retains the original utterance alongside the editable interpretation. Product and party aliases belong to a single shop and carry their entity type and confirmation history. A mistaken alias can be retired. Past records retain their original resolved IDs. A repaired alias and a corrected financial document are independently auditable. End-to-end voice tests check whether a critical quantity, party or payment error reaches the books after review. [Language workflow and test cases](../../refinement/language.md)

The query service reads a documented set of shop-scoped relations. A read-only role, PostgreSQL row-level security, a restricted SQL parser and execution limits govern database access. Numeric outputs include the measure, unit, period and evidence needed to reproduce them. Traces record the question, interpretation, selected evidence, validation decision, elapsed time and model version. Use synthetic ledgers for experiments and obtain consent for team-recorded audio. Limit voice and trace access to the project team and redact identifiers before sharing examples.

## The research contribution and its limits

For a question about udhaar, the same person’s ID might occur on an invoice, a payment or a balance statement. Finding the spelling of their name solves only part of the question. The proposed method gives the generator a path that identifies the person’s role, the required measure and the level at which rows can safely be aggregated. A join that repeats invoice lines for each partial payment can produce a plausible but inflated total. The study tests whether making these relationships explicit reduces such mistakes.

| Comparison | Information supplied to one SQL generation attempt |
| --- | --- |
| Plain text-to-SQL | The question and common reporting schema, with shared business definitions and generation rules. |
| Value-aware retrieval | Plain inputs plus a flat list of retrieved candidates from the shop’s vocabulary and values. |
| Graph-guided retrieval | The same value evidence and available schema metadata, organized into compatible relationships between entities, measures and join paths. |

The experiment retains the intent of the original R0/R2/R3 comparison and tightens the control over its inputs. Freeze shop aliases during the comparison. Apply the same generator, access policy and shared semantic checks to each arm. The method builds on established retrieval, schema linking and graph search. Its proposed contribution is the shop-specific representation and a controlled test of its incremental value for this language and bookkeeping setting. Novelty and gains remain claims to assess. [Method, literature comparison and controls](../../refinement/retrieval.md)

A successful query execution establishes that the database accepted the query. Before presenting its result, check the intended business entity, table roles, time interval, measure, aggregation and grouping. Include cases in which an incorrect query would coincidentally give the expected number. Present clarification or abstention when meaning is unresolved. Record coverage alongside error rates so a method cannot appear reliable simply by answering fewer questions.

## Evidence and delivery

The revised RU-ShopSQL plan starts with 12 development question families and adds 48 fresh held-out families. Each has four language forms. Running three systems once per form gives 144 pilot and 576 held-out invocations. Of the 48 final families, 32 are fully answerable and form the primary Roman Urdu comparison. Eight require clarification, four support partial answers and four ask for unavailable information. Families are the unit of comparison. A bilingual reviewer checks equivalent meaning, and gold intent, SQL and expected evidence are validated against synthetic ledgers. Report primary paired results, silently wrong answers, coverage and business consequences such as misreported debt, quantity or period totals. Independent review of the 576 final predictions alone is initially budgeted at 29–58 person-hours before disputes. If pilot timings exceed the team’s available review time, freeze the documented 24-family alternative before opening the test set and report its smaller denominators. The sample supports a course-scale study. Small subgroup differences will need further data. [Benchmark protocol and scoring](../../refinement/evaluation.md)

Assignment 3 targets 42 of 100 proposed acceptance points. It delivers one working web path from catalogue and voice/text purchase or sale through confirmation, posting, a database question and an evidence-backed answer, plus the initial quantitative comparison. Assignment 4 completes the ledger lifecycle, reporting, integration and held-out study. The weights describe planned scope. Completion is earned through demonstrations, reconciliations and reproducible evaluation artifacts. [Milestones and acceptance evidence](../../refinement/delivery.md)

The first release uses prompted structured extraction. The team will consider QLoRA only if measured extraction failures justify another model and reviewed labels and compute are available. Row-chunk RAG, execution voting, a model sweep, Spider-RU and a longitudinal alias-learning experiment are deferred. Each would answer a different question or expand the evaluation burden. One optional diagnostic, declared before the held-out run, replaces role- and grain-aware traversal with ordinary shortest foreign-key paths. All systems retain access to the same role and key metadata.

Before committing to the revised scope, the students should check the current assignment brief for any mandatory technique, confirm that they can access one transcription service and one structured-output model, and use pilot measurements to set a review-hour and API spending budget. A minimal deployment uses one web client, one application service and one PostgreSQL instance. A release decision should draw on reconcilable books, usable voice entry and reproducible research results.

The decision to submit rests with the three students after each can explain and reproduce the workflow, one financial calculation, one query failure and the basis of the primary comparison. The supervisor’s twenty recommendations have individual evidence criteria. [Feedback crosswalk](../../refinement/feedback.md) · [Refinement decisions and review history](../../refinement/REFINEMENT_LOG.md)

## Why the research plan changed

Dr. Akhtar considered Qwiklog suitable for the course and the R&D track. He asked the team to identify one primary research contribution and explain how the experiment would show whether it works.

**One paper, two possible subjects.** The original plan asked whether a small model trained on examples could match a model given instructions and examples when reading transaction details from shop messages. It also asked whether an AI could answer questions about the resulting books. To test entry, the team needs messages with known products, quantities and payments. To test answers, it needs questions with known balances and supporting records. The paper now asks whether explicit links between shop records help the system answer a shopkeeper’s Roman Urdu questions more accurately. Voice entry stays in the product, with its own quality checks. Extra training for the entry model is deferred unless testing shows a need.

**One change the experiment can measure.** The initial plan proposed five methods, from a model writing a database query on its own to a system that matched shop terms, followed links between records, voted across answers and learned from owner corrections. Dr. Akhtar asked what was new and which part would explain any gain. He recommended comparing three approaches. The revised study first gives the model a question, table descriptions and shared business definitions. It then gives the model matching shop terms. Finally, it supplies the same terms with explicit links to the relevant records. The last two runs use the same model, rules and shop vocabulary. Comparing their answers tests whether the links help.

**A correct answer for the shopkeeper.** Aslam buys goods worth PKR 300 on credit and later pays PKR 100. If several queries all read the sale and miss the payment, every one can return PKR 300. They agree, yet Aslam owes PKR 200. Dr. Akhtar raised this objection to majority voting. The revised study checks whose account the query used, which entries it counted and whether those entries support the answer. It records the financial effect of a mistake. Here the error would overstate Aslam’s debt by PKR 100.

**A study the team can review.** The initial target was about 300 underlying questions, each in four language forms. Dr. Akhtar asked how the team would check that each version meant the same thing and that each expected answer was correct. The team chose 12 development families and 48 fresh test families, with bilingual review and independent checks against the ledger. These are study targets. Whether the graph improves answers remains open.

[Initial proposal, §§7.2–7.5](Qwiklog_Initial_Proposal.pdf#page=6) · [Dr. Akhtar’s feedback](Dr.Akhtar_Analysis.md) · [Team revision decisions](../../refinement/REFINEMENT_LOG.md)
