from schemas import ResearchRecord


REQUIRED_EVIDENCE_TOPICS = {
    "credential_access": [
        "credential",
        "access",
        "developer account",
        "api key",
        "authentication",
    ],
    "authentication": [
        "authentication",
        "oauth",
        "token",
        "api key",
    ],
    "api": [
        "api",
        "rest",
        "graphql",
    ],
    "mcp": [
        "mcp",
        "model context protocol",
    ],
}


def check_evidence_coverage(record: ResearchRecord) -> dict:
    evidence = record.evidence

    checks = {}

    # We need at least one evidence item.
    checks["has_evidence"] = len(evidence) > 0

    # Every evidence item needs a URL.
    checks["all_evidence_has_url"] = all(
        bool(item.url.strip())
        for item in evidence
    )

    # Every evidence item should contain a claim.
    checks["all_evidence_has_claim"] = all(
        bool(item.claim.strip())
        for item in evidence
    )

    # Every evidence item should identify the source type.
    checks["all_evidence_has_source_type"] = all(
        bool(item.source_type.strip())
        for item in evidence
    )

    # Look at combined evidence text.
    searchable_text = " ".join(
        (
            item.claim
            + " "
            + (item.excerpt or "")
        ).lower()
        for item in evidence
    )

    topic_coverage = {}

    for topic, keywords in REQUIRED_EVIDENCE_TOPICS.items():
        topic_coverage[topic] = any(
            keyword.lower() in searchable_text
            for keyword in keywords
        )

    checks["topic_coverage"] = topic_coverage

    # Basic logical consistency checks.
    consistency_errors = []

    if (
        record.mcp.status == "official"
        and not record.mcp.official
    ):
        consistency_errors.append(
            "MCP status is official but official=false."
        )

    if (
        record.mcp.status != "official"
        and record.mcp.official
    ):
        consistency_errors.append(
            "MCP official=true but status is not official."
        )

    if (
        record.buildability.verdict == "ready"
        and record.credential_access.classification
        in {
            "partner_gated",
            "contact_sales",
        }
        and not record.buildability.blocker
    ):
        consistency_errors.append(
            "Buildability is ready despite gated credential access "
            "without an explicit blocker explanation."
        )

    checks["consistency_errors"] = consistency_errors

    checks["passes"] = (
        checks["has_evidence"]
        and checks["all_evidence_has_url"]
        and checks["all_evidence_has_claim"]
        and checks["all_evidence_has_source_type"]
        and all(topic_coverage.values())
        and len(consistency_errors) == 0
    )

    return checks