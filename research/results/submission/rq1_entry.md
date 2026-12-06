# RQ1 results: entry read (30 hand-labelled Roman Urdu/English entries)

Mean ± sample standard deviation over runs; one run shows a single value.

| Arm | Runs | Cases attempted | Exact (all fields right) | Field accuracy | Schema-valid | Wrong values shown without a warning | Tokens / case | p50 latency (ms) | p95 latency (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen-json | 3 | 30/30/5 of 30 | 93.3 ± 5.8% | 98.4 ± 1.4% | 100.0 ± 0.0% | 0 | 1722 ± 1 | 748 ± 86 | 1790 ± 1168 |
| oss120-strict | 2 | 30/13 of 30 | 87.3 ± 3.8% | 98.4 ± 0.4% | 100.0 ± 0.0% | 0 | 1839 ± 4 | 1395 ± 130 | 2124 ± 900 |
| qwen-strict (ablation) | 1 | 17 of 30 | 88.2% | 96.5% | 100.0% | 0 | 1090 | 1041 | 1806 |

## Paired comparison (majority of attempting runs exact, cases attempted by both arms)

- qwen-json vs oss120-strict: n=30; exact 27 vs 27; discordant 1/1; McNemar exact p=1.000; difference +0.0 points (95% bootstrap -10.0 to +10.0)
- qwen-json vs qwen-strict (ablation): n=17; exact 15 vs 15; discordant 0/0; McNemar exact p=1.000; difference +0.0 points (95% bootstrap +0.0 to +0.0)
- oss120-strict vs qwen-strict (ablation): n=17; exact 15 vs 15; discordant 1/1; McNemar exact p=1.000; difference +0.0 points (95% bootstrap -17.6 to +17.6)

## Failures by case (every run)

- qwen-json run 1 entry-dev-008: paid: expected 75, got None
- qwen-json run 1 entry-dev-028: kind: expected sale, got None; party: expected Aslam, got None; line 1 price: expected 150, got None; line 2 price: expected 30, got None
- qwen-json run 1 entry-dev-030: party: expected Ali, got None
- qwen-json run 2 entry-dev-008: paid: expected 75, got None
- qwen-json run 2 entry-dev-028: kind: expected sale, got None; party: expected Aslam, got None; line 1 price: expected 150, got None; line 2 price: expected 30, got None
- qwen-json run 2 entry-dev-030: party: expected Ali, got None
- oss120-strict run 1 entry-dev-004: line 1 product: expected Milk, got None
- oss120-strict run 1 entry-dev-008: paid: expected 75, got None
- oss120-strict run 1 entry-dev-030: party: expected Ali, got None
- oss120-strict run 2 entry-dev-004: line 1 product: expected Milk, got None
- oss120-strict run 2 entry-dev-008: paid: expected 75, got None
- qwen-strict (ablation) run 1 entry-dev-008: paid: expected 75, got None
- qwen-strict (ablation) run 1 entry-dev-028: kind: expected sale, got None; party: expected Aslam, got None; line 1 price: expected 150, got None; line 2 price: expected 30, got None
