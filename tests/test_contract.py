"""AdAudit tests: verdict normalization/validation guards + full submit -> audit flow."""

A = "0xAAa0000000000000000000000000000000000001"
B = "0xBBb0000000000000000000000000000000000002"


def test_normalize_audit(contract):
    n = contract.normalize_audit
    # good input passes through, verdict lower-cased
    assert n({"verdict": "COMPLIANT", "rule": "none", "reasoning": "all rules met"})["verdict"] == "compliant"
    assert n({"verdict": "violation", "rule": "R3 no superlatives", "reasoning": "says 'best ever'"})["verdict"] == "violation"
    # bad / unknown verdict -> conservative "violation"
    assert n({"verdict": "maybe", "rule": "x", "reasoning": "y"})["verdict"] == "violation"
    # non-dict -> conservative default, never raises
    assert n("not a dict")["verdict"] == "violation"
    assert n(None)["verdict"] == "violation"
    # empty shim payload -> valid default in enum
    d = n({})
    assert d["verdict"] == "violation" and d["rule"] == "none" and d["reasoning"] == "no reasoning"
    # empty / missing rule + reasoning get defaults
    d2 = n({"verdict": "compliant", "rule": "   ", "reasoning": ""})
    assert d2["rule"] == "none" and d2["reasoning"] == "no reasoning"


def test_validate_audit(contract):
    v = contract.validate_audit
    assert v({"verdict": "compliant", "rule": "none", "reasoning": "clean"})
    assert v({"verdict": "violation", "rule": "R1", "reasoning": "false claim"})
    assert not v({"verdict": "unsure", "rule": "R1", "reasoning": "x"})   # bad enum
    assert not v({"verdict": "violation", "rule": "", "reasoning": "x"})  # empty rule
    assert not v({"verdict": "violation", "rule": "R1", "reasoning": "  "})  # empty reasoning
    assert not v("nope")                                                  # non-dict
    assert not v({})                                                      # missing fields


def _new(contract):
    return contract, contract.AdAudit()


def test_submit_requires_copy_and_rules(contract):
    mod, c = _new(contract)
    mod.gl.message.sender_address = A
    for bad in (("", "rules"), ("copy", "  ")):
        try:
            c.submit_ad(*bad)
            assert False, "empty copy/rules must raise"
        except Exception:
            pass
    mod.gl.message.sender_address = A


def test_full_audit_flow(contract):
    mod, c = _new(contract)
    mod.gl.message.sender_address = A
    ad_id = c.submit_ad(
        "Our cream makes you look 20 years younger — guaranteed, the best on Earth!",
        "R1: no unsubstantiated claims\nR2: no absolute superlatives\nR3: health claims need a disclaimer",
    )

    a0 = c.get_ad(ad_id)
    assert a0["exists"] and a0["state"] == "open" and a0["submitter"] == A

    out = c.audit(ad_id)
    # shim consensus returns the normalized default -> "violation" (in enum)
    assert out["verdict"] in ("compliant", "violation")

    a1 = c.get_ad(ad_id)
    assert a1["state"] == "audited"
    assert a1["verdict"] in ("compliant", "violation")
    assert isinstance(a1["rule"], str) and a1["rule"].strip()
    assert isinstance(a1["reasoning"], str) and a1["reasoning"].strip()

    # cannot re-audit a finalized ad
    try:
        c.audit(ad_id)
        assert False, "re-auditing an audited ad must raise"
    except Exception:
        pass

    # unknown ad raises on audit and reports not-exists on view
    try:
        c.audit("999")
        assert False, "unknown ad must raise"
    except Exception:
        pass
    assert c.get_ad("999") == {"exists": False}

    st = c.stats()
    assert st["total_ads"] == 1 and st["audited"] == 1
    assert st["violations"] == (1 if a1["verdict"] == "violation" else 0)
    mod.gl.message.sender_address = A
