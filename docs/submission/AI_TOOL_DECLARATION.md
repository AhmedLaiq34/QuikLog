# AI tool declaration

FAST-NUCES AI-4009 Generative AI, Assignment 4 (R&D Product track). Project: Qwiklog (QuikLog).

## 1. AI tools used to build the project

| Tool | Provider and model | Used for |
| --- | --- | --- |
| Claude Code | Anthropic (Claude models), as a coding assistant and agent | Implementation, tests, refactoring, database migrations, evaluation scripts, documentation drafting (including these submission documents) and paper drafting |

Evidence in the repository: `CLAUDE.md` holds the standing instructions given to the coding agent; [the status page](../Current_Status_4_December_2026.md) has a section for "people and their AI agents"; the design documents and research reports in `docs/` were drafted in agent sessions and are marked with their dates.

No other AI coding or writing tool is named in the commit history or the documents. Team members add any other tool they used here:

| Member | Other AI tool | Used for |
| --- | --- | --- |
| | | |

## 2. AI used by the product at run time

These are part of the product, not tools used to write it. Details: [AI card](AI_CARD.md).

| Model | Host | Role in the product |
| --- | --- | --- |
| `qwen/qwen3.8-27b` (Qwen) | Groq, Free plan | Entry read, number reader, review, legacy Ask question and clarify |
| `openai/gpt-oss-20b` (gpt-oss) | Groq, Free plan | Ask agent step and reply |
| `openai/gpt-oss-120b` (gpt-oss) | Groq, Free plan | The research study's text-to-SQL arms ([submission plan](../../NEW_PROPOSED_CUT_DOWN_PLAN.md), section 3); not used by a product role |
| `whisper-large-v3-turbo` (Whisper) | Groq, Free plan | Speech transcription, when enabled |
| `BAAI/bge-m3` | Local (sentence-transformers) | Help-passage retrieval for Ask, when an index is configured |

## 3. Review

All AI-generated code, text and documentation was reviewed by the team before it was merged. Code merged through pull requests with CI (`.github/workflows/ci.yml`: lint, dependency scans, database roles and schema, backend tests, research pilot check, web tests and build, browser tests). Every figure in the paper and these documents is taken from a file in the repository or a saved run; citations are opened and read by a person before use.
