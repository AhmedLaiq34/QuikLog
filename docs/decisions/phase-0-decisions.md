# Phase 0 decisions taken without the owner

Choices made while building Phase 0 unattended (from 1 December 2026). Each can be reversed: read the
reason, then say what to change. Decisions the owner made are in the build plan, section 17.

| # | Task | Decision | Why | To change it |
| --- | --- | --- | --- | --- |
| 1 | All | One pull request per step, merged by fast-forwarding `main` after CI is green, with no human review | The agreed task list says each step is one pull request merged only with CI green. A fast-forward keeps every commit with the single author set locally. GitHub's merge button could record a different email | Revert a merged step, or ask for pull requests to be left open |
| 2 | 0.1 | CI uses only free features: one `ubuntu-24.04` standard runner, official actions, no secrets. No branch protection or required checks, which need a paid plan on a private repository | The owner's rule | |
| 3 | 0.1 | A failed run keeps the browser report for 3 days | Free storage is limited | Delete the upload step in `.github/workflows/ci.yml` |
| 4 | 0.5 | The experiment has no HTTP route at all, not even an owner-only one. It runs from `python -m research.pilot` | The plan allowed either. No route means nothing for a viewer or a leaked token to spend quota through | Add a configuration-gated owner route |
| 5 | 0.5 | The product and the experiment now hold two copies of the registry, SQL grammar, date parsing and answer renderer | The plan asks for a frozen copy, so a product fix cannot change research results | |
| 6 | 0.8 | `create-shop` generates a random owner token, prints it once and stores only its digest. There is no way to show or reissue it yet | A chosen or default token is guessable. Accounts and sign-in arrive in Phase 2 | Add a `new-token` command |
| 7 | 0.8 | The command `seed` is renamed `seed-demo`. Running `create-shop` twice makes two shops | The name now says the records are fictional. "Twice adds nothing" applies to the demo seed | |
| 8 | 0.2 | If the model names a unit that is not in the words, the unit is dropped but the quantity and price are kept, read in the product's base unit, with a warning that must be ticked | The plan says a failed phrase blanks only its field. Blanking the figures too would lose correct data. Risk: the owner ticks without reading | Blank quantity and price when the unit fails its check |
| 9 | 0.2 | A stated discount that fails its check is left blank, which blocks approval, instead of becoming zero | Zero would silently change the bill | |
