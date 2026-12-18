def result(status, score=None, errors=None, details=None):
    return {
        "status": status,
        "score": score,
        "errors": errors or [],
        "details": details or {},
    }


def get_answer(response):
    if isinstance(response, str):
        return response

    if isinstance(response, dict):
        return str(response.get("answer", ""))

    return str(getattr(response, "answer", ""))


def get_agent(response):
    if isinstance(response, dict):
        return response.get("agent")

    return getattr(response, "agent", None)


def get_trace(response):
    if isinstance(response, dict):
        return response.get("trace")

    return getattr(response, "trace", None)


def normalize_tool_calls(trace):
    if not trace:
        return []

    return [
        call for call in trace.get("tool_calls", [])
        if isinstance(call, dict)
    ]


def normalize_steps(trace):
    if not trace:
        return []

    steps = trace.get("steps", [])

    return [
        step if isinstance(step, str) else step.get("name", "")
        for step in steps
    ]
