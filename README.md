# AdAudit

**Audits ad copy against stated advertising rules and reaches a compliant/violation verdict by validator consensus.**

[![GenLayer](https://img.shields.io/badge/GenLayer-Bradbury-ff4d6d)](https://genlayer.com) [![chainId](https://img.shields.io/badge/chainId-4221-4dd0e1)](https://docs.genlayer.com) [![contract](https://img.shields.io/badge/contract-Python%20GenVM-8a63d2)](https://docs.genlayer.com) [![tests](https://img.shields.io/badge/tests-4%2F4%20passing-3fb950)](tests) [![License](https://img.shields.io/badge/license-MIT-2dd4bf)](LICENSE)

A submitter posts a piece of ad **copy** together with the advertising **rules** it must obey. `audit`
has every validator independently read the copy against those rules and reach a verdict — accepted only
when validators agree on the **verdict** enum (`compliant` / `violation`), not on the wording of the cited
rule or the reasoning. The broken rule and reasoning are advisory; the **verdict is the consensus output**.

The unclear case defaults to **`violation`** — a conservative, fail-closed stance for advertising compliance.

- **Contract (Bradbury, chain 4221):** `0x72E1Eb96bFe1f78711b52980cbe09176aA66aC90`
- **Explorer:** https://explorer-bradbury.genlayer.com/contract/0x72E1Eb96bFe1f78711b52980cbe09176aA66aC90

---

## Why GenLayer is essential

Deciding whether ad copy breaks a set of natural-language advertising rules is qualitative judgment over
free text — unsubstantiated claims, missing disclaimers, misleading superlatives. A deterministic EVM
cannot read a sentence and decide if it "makes an unsubstantiated health claim." GenLayer has every
validator run the same LLM audit against the same rules and accept the result **only when they agree on
the verdict**, turning subjective compliance review into a reproducible on-chain outcome.

## Workflow

| Step | Method | What happens |
| --- | --- | --- |
| Submit | `submit_ad(copy, rules)` | Submitter stores the ad copy + the rules it must obey (state `open`). |
| Audit | `audit(ad_id)` | Consensus reads copy against rules → `verdict` (compliant / violation) + broken `rule` + reasoning; state becomes `audited`. |
| Read | `get_ad(ad_id)` | Full record: submitter, copy, rules, state, verdict, rule, reasoning. |
| Stats | `stats()` | `total_ads`, `audited`, `violations`. |

### Correctness check

`_audit` wraps the local `do_audit` in **`gl.eq_principle.prompt_comparative`** with the principle:
*"the verdict enum (compliant / violation) must be identical across validators; the cited rule and
reasoning wording may differ."* Validators therefore catch a **wrong decision** (a violating ad ruled
compliant, or vice-versa) by disagreeing on the decisive enum — not merely on JSON shape. The
deterministic helpers make that safe: `normalize_audit` clamps `verdict` to the enum and **defaults the
unclear case to `violation`** (fail closed), and fills `rule`/`reasoning` defaults so it never raises;
`validate_audit` enforces the verdict enum plus non-empty `rule` and `reasoning`. On-chain guards prevent
auditing an unknown ad and re-auditing a finalized one.

## Architecture

```
AdAudit/
├── contracts/ad_audit.py   ← GenLayer Intelligent Contract (copy + rules → consensus verdict)
└── tests/                  ← pytest: normalize/validate guards + full submit → audit flow
```

This project is **contract-only — no frontend, no `app/` directory.**

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install pytest -q
.venv/bin/python -m pytest tests -q
```

Covers `normalize_audit` / `validate_audit` on good and adversarial inputs (bad verdict → `violation`,
non-dict, empty reasoning) plus a full **submit → audit** integration run asserting the state transition
to `audited` and that the finalized `verdict` is within the valid enum (the shim's consensus returns the
normalized default).

## Deploy

```bash
genlayer deploy --contract contracts/ad_audit.py
```

After deployment, replace the `0x72E1Eb96bFe1f78711b52980cbe09176aA66aC90` placeholders (here and in `.env.example`) with the deployed
contract address.
