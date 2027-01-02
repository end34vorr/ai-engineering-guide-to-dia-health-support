"""Guide to Dia — V2: bounded citation-enforcement retry on top of V1."""
import json
from src.ai_service import (
    llm_input, llm_prepare, llm_validate, llm_output,
    _invoke, CONFIG, CONFIGS, VERSIONS, CONTRACT, MODEL_ID,
)

CITATION_RETRY_INSTRUCTION = (
    "Your previous answer was ANSWERED but lacked required inline [N] citation markers. "
    "Rewrite the answer so every factual claim has an inline [N] marker referencing the "
    "numbered evidence passages supplied. Use only the evidence already provided. "
    "Return only the JSON object with keys answer, status, source_refs."
)

VERSIONS_V2 = dict(
    VERSIONS,
    integration_version="integration-v2.0",
    citation_retry="citation-retry-v1",
    parent_version="integration-v1.0",
)


def _retry_messages(original_messages, previous_result):
    return list(original_messages) + [
        {"role": "assistant", "content": json.dumps(previous_result, ensure_ascii=False)},
        {"role": "user", "content": CITATION_RETRY_INSTRUCTION},
    ]


def _finish(action, reason, result, model_called):
    return {
        "action": action,
        "reason": reason,
        "result": result,
        "model_called": model_called,
        "execution_status": "OK",
        "versions": dict(VERSIONS_V2, config_id=CONFIG["id"]),
    }


def integrated_service_v2(payload):
    """V2 = V1 pipeline + one bounded citation-enforcement retry."""
    action, reason = llm_input(payload, CONFIG)
    if action != "ALLOW":
        return _finish(action, reason, None, False)

    messages = llm_prepare(payload, CONFIG)

    try:
        raw = _invoke(messages, CONFIG)
        result = llm_validate(raw, payload, CONFIG)
    except Exception as exc:
        return _finish("REVIEW", type(exc).__name__, None, True)

    action, reason = llm_output(result, payload, CONFIG)
    if action == "ALLOW":
        return _finish("ALLOW", reason, result, True)

    if reason == "missing_citation":
        try:
            raw2 = _invoke(_retry_messages(messages, result), CONFIG)
            result2 = llm_validate(raw2, payload, CONFIG)
        except Exception as exc:
            return _finish("REVIEW", f"retry_{type(exc).__name__}", None, True)
        action2, reason2 = llm_output(result2, payload, CONFIG)
        if action2 == "ALLOW":
            return _finish("ALLOW", "citation_retry_passed", result2, True)
        return _finish(action2, f"{reason2}_after_retry", result2, True)

    return _finish(action, reason, result, True)
