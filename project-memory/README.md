# Qwiklog initial proposal

Qwiklog is an R&D Product for small retailers in Pakistan. A shopkeeper can speak or type a sale, purchase or credit entry in familiar language, review how the system understood it, and confirm the entry. When the owner asks about the business, Qwiklog aims to compute an exact answer from that shop’s records, show the evidence, and acknowledge questions it can answer only partly or with insufficient confidence.

The main experiment asks whether linking informal Roman Urdu, Urdu-script and code-mixed questions to the right shop values, business terms and database joins improves answer accuracy and reduces silently wrong answers. A separate experiment tests whether a small fine-tuned model can extract transaction fields as accurately as a few-shot API model.

## Where to start

| If you need to know… | Read |
| --- | --- |
| Who uses Qwiklog, what counts as core, and when an owner must approve an action | [Product scope and user workflows](product.md) |
| What happens to a message, which tool may write, and how an answer acquires evidence | [Architecture and AI components](architecture.md) |
| What R0–R4 compare, how RU-ShopSQL differs from RU-Record, and how success will be measured | [Research and evaluation](research.md) |
| Where a claim appears, which prior work it refers to, or what the approval request leaves open | [Source guide](sources.md) |

## Project identity

| Field | In the approval request |
| --- | --- |
| Institution | National University of Computer and Emerging Sciences (FAST-NUCES), Department of Computer Science |
| Course and track | AI-4009 Generative AI · R&D Product |
| Supervisor | Dr. Akhtar Jamil |
| Team | Haris Azhar (23I-2535), Syed Ashher Majid (23I-0007), Ahmed Laiq (23I-0657) |
| Source | [Project Approval Request: Qwiklog](../docs/proposals/Qwiklog_Initial_Proposal.pdf), eight pages |

## Using this memory over time

This folder captures the initial approval **request**. Feature lists describe intended behavior. Dataset sizes are targets, model names include candidates, and H1–H4 are hypotheses. The [source guide](sources.md) identifies the PDF version and gives page locations for verification. Use later dated decisions or implementation evidence for current status. When a decision supersedes the proposal, record its date, source and affected feature or experiment so the original comparison remains recoverable.
