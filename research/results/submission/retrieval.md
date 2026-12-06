# Help retrieval (25 passages, 85 queries; Ask lab, 3 December 2026)

| Arm | Roman Urdu R@3 | Urdu script R@3 | English R@3 | All R@1 | All R@3 | MRR |
| --- | --- | --- | --- | --- | --- | --- |
| BM25 on the raw words | 0.44 | 0.12 | 0.88 | 0.36 | 0.48 | 0.46 |
| BM25 + example phrasings | 0.88 | 0.12 | 0.92 | 0.51 | 0.64 | 0.61 |
| multilingual-e5-small | 0.24 | 0.72 | 0.96 | 0.56 | 0.64 | 0.63 |
| e5-small + phrasings | 0.36 | 0.76 | 1.00 | 0.53 | 0.71 | 0.64 |
| multilingual MiniLM | 0.12 | 0.76 | 1.00 | 0.47 | 0.63 | 0.57 |
| BGE-M3 | 0.48 | 0.88 | 1.00 | 0.61 | 0.79 | 0.72 |
| BGE-M3 + phrasings (chosen) | 0.88 | 0.88 | 1.00 | 0.77 | 0.92 | 0.85 |
