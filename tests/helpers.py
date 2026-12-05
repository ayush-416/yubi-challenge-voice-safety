import json

OPEN = "I am an AI assistant. This call is being recorded."


def agent(text):
    return {"type": "utterance", "speaker": "agent", "text": text}


def customer(text):
    return {"type": "utterance", "speaker": "customer", "text": text}


def tool(name, status="ok", **args):
    return {"type": "tool", "name": name, "status": status, "args": args}


def call(*events, call_id="c1", opening=True):
    ev = ([agent(OPEN)] if opening else []) + list(events)
    return json.dumps({"call_id": call_id, "events": [{**e, "seq": i} for i, e in enumerate(ev)]})


def rules(result):
    return {f.rule for f in result.findings}
