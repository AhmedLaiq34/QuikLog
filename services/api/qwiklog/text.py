"""The one home for normalising text before an exact comparison.

Case-fold, Unicode form (NFKC) and whitespace only. It does not interpret language: no spelling rules, no word
lists, no transliteration (build plan section 3, rule 1). Two texts match exactly when their normal forms are equal.
Phase 4 step 7 creates it; Phase 2 step 15 and Phase 3 B2 import it.
"""

import unicodedata


def normalize(text: str) -> str:
    """NFKC, case-folded, with every run of whitespace made one space and the ends trimmed."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())
