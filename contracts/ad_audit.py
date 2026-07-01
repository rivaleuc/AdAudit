# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""
AdAudit — ad copy compliance, ruled by GenLayer validator consensus.

A submitter posts a piece of ad `copy` together with the advertising `rules`
it must obey. `audit` has every validator independently read the copy against
those rules and reach a verdict — the result is accepted only when validators
agree on the VERDICT enum (`compliant` / `violation`), not on the wording of the
cited rule or the reasoning. The broken rule and reasoning are advisory; the
verdict is the consensus output.

The decisive field is the **verdict enum**. The unclear case defaults to
`violation` — a conservative stance for advertising compliance (fail closed).
"""
import json
from genlayer import *

VERDICTS = ("compliant", "violation")


def normalize_audit(raw) -> dict:
    if not isinstance(raw, dict):
        raw = {}
    verdict = str(raw.get("verdict", "")).strip().lower()
    if verdict not in VERDICTS:
        verdict = "violation"            # conservative default when unclear (fail closed)
    rule = raw.get("rule")
    if not isinstance(rule, str) or not rule.strip():
        rule = "none"
    reasoning = raw.get("reasoning")
    if not isinstance(reasoning, str) or not reasoning.strip():
        reasoning = "no reasoning"
    return {"verdict": verdict, "rule": rule.strip()[:200], "reasoning": reasoning.strip()[:600]}


def validate_audit(data) -> bool:
    if not isinstance(data, dict):
        return False
    if data.get("verdict") not in VERDICTS:
        return False
    rule = data.get("rule")
    if not isinstance(rule, str) or not rule.strip():
        return False
    r = data.get("reasoning")
    return isinstance(r, str) and bool(r.strip())


class AdAudit(gl.Contract):
    ads: TreeMap[str, str]
    ad_count: u256
    audited_count: u256
    violation_count: u256

    def __init__(self):
        self.ad_count = u256(0)
        self.audited_count = u256(0)
        self.violation_count = u256(0)

    # -------------------------------------------------------------- submit
    @gl.public.write
    def submit_ad(self, copy: str, rules: str) -> str:
        copy = str(copy).strip()
        rules = str(rules).strip()
        if not copy or not rules:
            raise Exception("ad copy and rules required")
        key = str(int(self.ad_count))
        rec = {
            "submitter": str(gl.message.sender_address),
            "copy": copy[:2000],
            "rules": rules[:2000],
            "state": "open",            # open -> audited
            "verdict": "",
            "rule": "",
            "reasoning": "",
        }
        self.ads[key] = json.dumps(rec)
        self.ad_count += u256(1)
        return key

    # -------------------------------------------------------------- audit
    @gl.public.write
    def audit(self, ad_id: str) -> dict:
        """Consensus reads the copy against the rules and reaches a verdict."""
        ad_id = str(ad_id)
        if ad_id not in self.ads:
            raise Exception("unknown ad")
        a = json.loads(self.ads[ad_id])
        if a["state"] != "open":
            raise Exception("ad already audited")

        result = self._audit(a["copy"], a["rules"])
        a["verdict"] = result["verdict"]
        a["rule"] = result["rule"]
        a["reasoning"] = result["reasoning"]
        a["state"] = "audited"
        self.ads[ad_id] = json.dumps(a)
        self.audited_count += u256(1)
        if result["verdict"] == "violation":
            self.violation_count += u256(1)
        return {"ad": ad_id, "verdict": result["verdict"], "rule": result["rule"]}

    def _audit(self, copy: str, rules: str) -> dict:
        def do_audit() -> str:
            prompt = f"""You are an advertising compliance auditor. Check the AD COPY against the RULES and decide whether it complies.

RULES (each line is a rule the copy must obey):
{rules}

AD COPY:
{copy}

Flag a violation if the copy breaks ANY rule — e.g. unsubstantiated claims, missing
required disclaimers, prohibited or misleading wording, or banned superlatives.
If every rule is satisfied, the verdict is "compliant" and the rule is "none".
Reply ONLY JSON: {{"verdict":"compliant|violation","rule":"<the single broken rule, or none>","reasoning":"<short>"}}"""
            raw = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(raw, dict):
                try:
                    raw = json.loads(str(raw))
                except Exception:
                    raw = {}
            return json.dumps(normalize_audit(raw))

        result = gl.eq_principle.prompt_comparative(
            do_audit,
            principle="The 'verdict' enum (compliant / violation) must be identical across validators. The cited rule and reasoning wording may differ.",
        )
        data = json.loads(result) if isinstance(result, str) else result
        if not validate_audit(data):
            data = normalize_audit(data if isinstance(data, dict) else {})
        return data

    # -------------------------------------------------------------- views
    @gl.public.view
    def get_ad(self, ad_id: str) -> dict:
        ad_id = str(ad_id)
        if ad_id not in self.ads:
            return {"exists": False}
        a = json.loads(self.ads[ad_id])
        a["exists"] = True
        return a

    @gl.public.view
    def stats(self) -> dict:
        return {
            "total_ads": int(self.ad_count),
            "audited": int(self.audited_count),
            "violations": int(self.violation_count),
        }
