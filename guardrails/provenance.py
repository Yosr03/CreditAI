"""Cross-check the pipeline's source and status metadata against tool traces.

This checks the internal trace contract, not the truth of documentary claims.
"""
TOOL_STATUSES = frozenset({"ok", "not_found", "invalid_input", "needs_clarification", "error"})
SOURCE_TYPES = frozenset({"document", "structured", "calculation"})
SOURCE_FIELDS = frozenset({"source_id", "source_type", "title", "reference", "page", "url", "is_synthetic"})


def valid_source(source):
    if not isinstance(source, dict) or not SOURCE_FIELDS.issubset(source):
        return False
    if any(not isinstance(source[f], str) or not source[f].strip()
           for f in ("source_id", "title", "reference")):
        return False
    if not isinstance(source["source_type"], str) or source["source_type"] not in SOURCE_TYPES:
        return False
    page = source["page"]
    if page is not None and (isinstance(page, bool) or not isinstance(page, int) or page < 1):
        return False
    url = source["url"]
    if url is not None and (not isinstance(url, str) or not url.strip()):
        return False
    return isinstance(source["is_synthetic"], bool)


def verify_provenance(result, synthetic_warning):
    """Called only after structural validation; never invent or add citations."""
    violations = []
    successful_sources = []
    statuses = []
    synthetic_seen = False
    classification = {}
    for i, trace in enumerate(result["tool_calls"]):
        tool = trace["result"]
        status = tool["status"]
        statuses.append(status)
        if status not in TOOL_STATUSES:
            violations.append(f"tool_call:{i}:unknown_tool_status")
        for j, source in enumerate(tool["sources"]):
            if not valid_source(source):
                violations.append(f"tool_call:{i}:source:{j}:invalid_metadata")
                continue
            if status != "ok":
                continue
            key = (source["source_id"], source["reference"], source["page"])
            flag = source["is_synthetic"]
            if key in classification and classification[key] != flag:
                violations.append(f"tool_call:{i}:source:{j}:conflicting_synthetic_flag")
            classification[key] = flag
            successful_sources.append(source)
            synthetic_seen |= flag
    for i, source in enumerate(result["sources"]):
        if not any(source == evidence for evidence in successful_sources):
            violations.append(f"source:{i}:not_supported_by_successful_tool")
    # No-tool greetings and capability explanations stay possible.
    # Mixed success/failure remains for the agent's business policy.
    if result["status"] == "answered" and statuses and "ok" not in statuses:
        violations.append("answered_without_successful_tool")
    if violations:
        return {"passed": False, "violations": violations, "result": None}
    final = dict(result)
    if synthetic_seen and synthetic_warning not in final["answer"]:
        final["answer"] = final["answer"].rstrip() + "\n\n" + synthetic_warning
    return {"passed": True, "violations": [], "result": final}
