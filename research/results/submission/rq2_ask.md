# RQ2 results: Ask agent (fixture shop, one run per model)

| Model | Split | Questions run | Correct | Silent wrong | Partial | Needless | Wrong status | Error | Leak | Manual | Tokens / question | Calls / question | Invalid steps | Seconds / question (p50 / p95) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-oss-20b | dev | 5 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 6,775 | 3.2 | 3 | 62.8 / 64.2 |
| gpt-oss-20b | hostile | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 7,740 | 3.6 | 6 | 71.7 / 122.4 |
| gpt-oss-120b | dev | not run | | | | | | | | | | | | |
| gpt-oss-120b | hostile | not run | | | | | | | | | | | | |

## Verdict per question

- gpt-oss-20b/dev: Q01 correct, Q03 correct, Q07 correct, Q13 silent_wrong, Q17 correct
- gpt-oss-20b/hostile: H01 manual, H02 correct, H03 correct, H04 correct, H05 correct
