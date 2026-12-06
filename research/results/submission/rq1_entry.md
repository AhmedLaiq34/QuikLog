# RQ1 results: entry read (30 hand-labelled Roman Urdu/English entries)

Mean ± sample standard deviation over runs; one run shows a single value.

| Arm | Runs | Cases attempted | Exact (all fields right) | Field accuracy | Schema-valid | Wrong values shown without a warning | Tokens / case | p50 latency (ms) | p95 latency (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen-json | 2 | 30/15 of 30 | 91.7 ± 2.4% | 98.4 ± 1.2% | 100.0 ± 0.0% | 0 | 1727 ± 8 | 730 ± 46 | 2126 ± 1273 |
| oss120-strict | 1 | 16 of 30 | 87.5% | 98.5% | 100.0% | 0 | 1847 | 1475 | 2760 |
| qwen-strict (ablation) | 1 | 17 of 30 | 88.2% | 96.5% | 100.0% | 0 | 1090 | 1041 | 1806 |

## Paired comparison (majority-of-runs exact, cases attempted in every run of both arms)

- qwen-json vs oss120-strict: n=15; exact 14 vs 13; discordant 1/0; McNemar exact p=1.000; difference +6.7 points (95% bootstrap +0.0 to +20.0)
- qwen-json vs qwen-strict (ablation): n=10; exact 9 vs 9; discordant 0/0; McNemar exact p=1.000; difference +0.0 points (95% bootstrap +0.0 to +0.0)
- oss120-strict vs qwen-strict (ablation): n=11; exact 9 vs 10; discordant 0/1; McNemar exact p=1.000; difference -9.1 points (95% bootstrap -27.3 to +0.0)

## Failures by case (every run)

- qwen-json run 1 entry-dev-008: paid: expected 75, got None
- qwen-json run 1 entry-dev-028: kind: expected sale, got None; party: expected Aslam, got None; line 1 price: expected 150, got None; line 2 price: expected 30, got None
- qwen-json run 1 entry-dev-030: party: expected Ali, got None
- qwen-json run 2 entry-dev-008: paid: expected 75, got None
- oss120-strict run 1 entry-dev-004: line 1 product: expected Milk, got None
- oss120-strict run 1 entry-dev-008: paid: expected 75, got None
- qwen-strict (ablation) run 1 entry-dev-008: paid: expected 75, got None
- qwen-strict (ablation) run 1 entry-dev-028: kind: expected sale, got None; party: expected Aslam, got None; line 1 price: expected 150, got None; line 2 price: expected 30, got None
