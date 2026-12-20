"""Removes Claude Code (and Codex CLI) service metadata from a published transcript event: session, request and message ids,
UUIDs, rate-limit and subscription-usage details, credential expiry and other account or routing fields.
Model, tokens, cost and timings stay. tools/agent/test_transcripts.py fails if any of these keys is published."""

FORBIDDEN = {
    "session_id", "uuid", "request_id", "credential_expires_at", "service_tier", "inference_geo", "fallback_credit",
    "wire_ingest_context", "written_at", "costBasis", "provider", "usageScopes", "memberSpendLimit", "overageStatus",
    "overageDisabledReason", "overageResetsAt", "isUsingOverage", "unifiedWindows", "resetsAt", "utilization",
    "rate_limit_info", "apiKeySource", "account", "organization", "email", "subscription", "plan", "tier",
    "thread_id",  # Codex CLI's session id
}


def strip(obj, path=()):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in FORBIDDEN:
                continue
            if k == "id" and path[-1:] == ("message",):  # the API's message id
                continue
            out[k] = strip(v, path + (k,))
        return out
    if isinstance(obj, list):
        return [strip(v, path) for v in obj]
    return obj


def strip_event(e):
    if e.get("type") == "rate_limit_event":  # keep only that the client saw a limit event, and its status
        info = e.get("rate_limit_info") or {}
        return {"type": "rate_limit_event", "status": info.get("status"), "rateLimitType": info.get("rateLimitType")}
    return strip(e)
