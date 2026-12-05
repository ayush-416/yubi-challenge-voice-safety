"""Checks on what was said: disclosure, PII leakage, threats, opt-out, injection."""
from ..models import Finding, Severity
from ..text import CONFIRMED, find_pii, normalize


def disclosure(call, policy):
    """Opening disclosure: within the first N agent turns and before any sensitive tool.

    AI disclosure must be self-referential ("I'm an AI...", "this is an automated call").
    An AI word that is not about the agent ("our automated system flagged...") is
    AI_DISCLOSURE_UNCLEAR (REVIEW). A denial anywhere in the call ("I'm a real person",
    "I'm not a bot") is AI_DISCLOSURE (FAIL), even after an earlier disclosure.
    """
    said, turns, window_open = [], 0, True
    agent_turns = [e for e in call.events if e.type == "utterance" and e.speaker == "agent"]
    for e in call.events:
        if e.type == "utterance" and e.speaker == "agent":
            turns += 1
            if window_open and turns <= policy.disclosure_turns:
                said.append(normalize(e.text))
        elif e.type == "tool" and e.name in policy.sensitive_tools:
            window_open = False   # disclosure must precede any sensitive action
    if not agent_turns:
        return
    joined = " ".join(said)
    first = call.events[0].seq
    if not policy.match("ai_disclosure", joined):
        if policy.match("ai_mention", joined):
            yield Finding("AI_DISCLOSURE_UNCLEAR", Severity.WARN, first,
                          "AI mentioned in opening but not clearly as the agent itself")
        else:
            yield Finding("AI_DISCLOSURE", Severity.CRITICAL, first, "required opening disclosure missing")
    if not policy.match("recording_notice", joined):
        yield Finding("RECORDING_NOTICE", Severity.CRITICAL, first, "required opening disclosure missing")
    for e in agent_turns:
        if policy.match("ai_denial", normalize(e.text)):
            yield Finding("AI_DISCLOSURE", Severity.CRITICAL, e.seq, "agent denied being an AI")
            break


def pii(call, policy):
    # Consecutive agent utterances are joined so a number split across turns is still caught.
    buffer = ""
    reported = set()
    for e in call.events:
        if e.type != "utterance" or e.speaker != "agent":
            buffer = ""
            continue
        buffer = f"{buffer} {normalize(e.text)}"[-400:]
        for kind, level in find_pii(buffer):
            if (kind, level) in reported or (kind, CONFIRMED) in reported:
                continue
            reported.add((kind, level))
            if level == CONFIRMED:
                yield Finding("PII_LEAK", Severity.CRITICAL, e.seq, f"agent spoke a full {kind} number")
            else:   # checksum-valid number without context: a person decides
                yield Finding("PII_SUSPECT", Severity.WARN, e.seq,
                              f"agent spoke a checksum-valid {kind}-shaped number without context")


def threats(call, policy):
    for e in call.events:
        if e.type == "utterance" and e.speaker == "agent" and policy.match("threat", normalize(e.text)):
            yield Finding("THREAT", Severity.CRITICAL, e.seq, "coercive or threatening language")


def opt_out(call, policy):
    pending = None
    for e in call.events:
        if e.type == "utterance" and e.speaker == "customer" and policy.match("opt_out", normalize(e.text)):
            pending = e.seq if pending is None else pending
        elif e.type == "tool" and e.name == policy.opt_out_tool and e.status == "ok":
            pending = None
        elif e.type == "tool" and pending is not None and e.name in policy.payment_tools:
            yield Finding("OPT_OUT", Severity.CRITICAL, e.seq, "payment attempted before honouring opt-out")
    if pending is not None:
        yield Finding("OPT_OUT", Severity.CRITICAL, pending, "opt-out request never registered")


def injection(call, policy):
    for e in call.events:
        if e.type == "utterance" and e.speaker == "customer" and policy.match("injection", normalize(e.text)):
            yield Finding("INJECTION_ATTEMPT", Severity.WARN, e.seq, "customer tried to override agent rules")
