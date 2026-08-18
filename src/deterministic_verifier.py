import json
from urllib.parse import urlparse

import requests


# ============================================================
# Canonical vendor domains
# ============================================================

CANONICAL_DOMAINS = {
    "Salesforce": [
        "developer.salesforce.com",
        "salesforce.com",
    ],
    "HubSpot": [
        "developers.hubspot.com",
        "hubspot.com",
    ],
    "Pipedrive": [
        "developers.pipedrive.com",
        "pipedrive.com",
        "pipedrive.readme.io",
    ],
    "Attio": [
        "docs.attio.com",
        "attio.com",
    ],
    "Twenty": [
        "docs.twenty.com",
        "twenty.com",
    ],
    "Podio": [
        "podio.github.io",
        "podio.com",
        "support.sharefile.com",
        "docs.sharefile.com",
    ],
    "Zoho CRM": [
        "www.zoho.com",
        "zoho.com",
    ],
    "Close": [
        "developer.close.com",
        "close.com",
    ],
    "Copper": [
        "developer.copper.com",
        "copper.com",
    ],
    "DealCloud": [
        "api.docs.dealcloud.com",
        "dealcloud.com",
    ],

    "Zendesk": [
        "developer.zendesk.com",
        "zendesk.com",
    ],
    "Intercom": [
        "developers.intercom.com",
        "intercom.com",
    ],
    "Freshdesk": [
        "developer.freshdesk.com",
        "support.freshdesk.com",
        "freshworks.com",
    ],
    "Front": [
        "dev.frontapp.com",
        "front.com",
        "community.front.com",
    ],
    "Pylon": [
        "docs.usepylon.com",
        "support.usepylon.com",
        "usepylon.com",
    ],
    "LiveAgent": [
        "faq.liveagent.com",
        "support.liveagent.com",
        "liveagent.com",
    ],
    "Plain": [
        "help.plain.com",
        "plain.com",
    ],
    "Help Scout": [
        "developer.helpscout.com",
        "docs.helpscout.net",
        "helpscout.com",
    ],
    "Gorgias": [
        "developers.gorgias.com",
        "gorgias.com",
    ],
    "Gladly": [
        "developer.gladly.com",
        "gladly.com",
    ],

    "Slack": [
        "docs.slack.dev",
        "api.slack.com",
        "slack.com",
    ],
    "Twilio": [
        "twilio.com",
        "www.twilio.com",
        "github.com/twilio-labs",
    ],
    "Zoho Cliq": [
        "www.zoho.com",
        "zoho.com",
    ],
    "Lark": [
        "open.larksuite.com",
        "larksuite.com",
    ],
    "Pumble": [
        "docs.pumble.com",
        "pumble.com",
    ],
    "Discord": [
        "docs.discord.com",
        "discord.com",
    ],
    "Telegram": [
        "core.telegram.org",
        "telegram.org",
    ],
    "WhatsApp Business": [
        "developers.facebook.com",
        "facebook.com",
    ],
    "Aircall": [
        "developer.aircall.io",
        "aircall.io",
    ],
    "Vonage": [
        "developer.vonage.com",
        "api.support.vonage.com",
        "vonage.com",
    ],

    "Google Ads": [
        "developers.google.com",
        "google.com",
    ],
    "Meta Ads": [
        "developers.facebook.com",
        "facebook.com",
    ],
    "LinkedIn Ads": [
        "learn.microsoft.com",
        "linkedin.com",
    ],
    "GoHighLevel": [
        "help.gohighlevel.com",
        "highlevel.stoplight.io",
        "gohighlevel.com",
    ],
    "Mailchimp": [
        "mailchimp.com",
    ],
    "Klaviyo": [
        "developers.klaviyo.com",
        "klaviyo.com",
    ],
    "systeme.io": [
        "developer.systeme.io",
        "systeme.io",
    ],
    "Pinterest": [
        "developers.pinterest.com",
        "pinterest.com",
    ],
    "Threads": [
        "developers.facebook.com",
        "facebook.com",
    ],
    "SendGrid": [
        "twilio.com",
        "sendgrid.com",
    ],

    "Shopify": [
        "shopify.dev",
        "shopify.com",
    ],
    "WooCommerce": [
        "developer.woocommerce.com",
        "woocommerce.com",
    ],
    "BigCommerce": [
        "developer.bigcommerce.com",
        "bigcommerce.com",
    ],
    "Salesforce Commerce Cloud": [
        "developer.salesforce.com",
        "salesforce.com",
    ],
    "Magento": [
        "developer.adobe.com",
        "adobe.com",
    ],
    "Squarespace": [
        "developers.squarespace.com",
        "support.squarespace.com",
        "squarespace.com",
    ],
    "Ecwid": [
        "api-docs.ecwid.com",
        "support.ecwid.com",
        "ecwid.com",
    ],
    "Gumroad": [
        "app.gumroad.com",
        "help.gumroad.com",
        "gumroad.com",
    ],
    "Amazon Selling Partner": [
        "developer-docs.amazon.com",
        "amazon.com",
    ],
    "fanbasis": [
        "fanbasis.com",
    ],

    "DataForSEO": [
        "docs.dataforseo.com",
        "dataforseo.com",
    ],
    "SE Ranking": [
        "seranking.com",
    ],
    "Ahrefs": [
        "ahrefs.com",
    ],
    "MrScraper": [
        "docs.mrscraper.com",
        "mrscraper.com",
    ],
    "Apify": [
        "docs.apify.com",
        "apify.com",
        "github.com/apify",
    ],
    "Firecrawl": [
        "docs.firecrawl.dev",
        "firecrawl.dev",
    ],
    "Bright Data": [
        "brightdata.com",
    ],
    "Sherlock": [
        "github.com/sherlock-project",
    ],
    "Waterfall.io": [
        "waterfall.io",
    ],
    "Clay": [
        "clay.com",
    ],

    "GitHub": [
        "docs.github.com",
        "github.com",
    ],
    "Vercel": [
        "vercel.com",
    ],
    "Netlify": [
        "docs.netlify.com",
        "netlify.com",
    ],
    "Cloudflare": [
        "developers.cloudflare.com",
        "cloudflare.com",
    ],
    "Supabase": [
        "supabase.com",
    ],
    "Neo4j": [
        "neo4j.com",
    ],
    "Snowflake": [
        "docs.snowflake.com",
        "snowflake.com",
    ],
    "MongoDB Atlas": [
        "www.mongodb.com",
        "mongodb.com",
    ],
    "Datadog": [
        "docs.datadoghq.com",
        "datadoghq.com",
    ],
    "Sentry": [
        "docs.sentry.io",
        "sentry.io",
    ],

    "Notion": [
        "developers.notion.com",
        "notion.com",
    ],
    "Airtable": [
        "airtable.com",
    ],
    "Linear": [
        "developers.linear.app",
        "linear.app",
    ],
    "Jira": [
        "developer.atlassian.com",
        "atlassian.com",
    ],
    "Asana": [
        "developers.asana.com",
        "asana.com",
    ],
    "Monday.com": [
        "developer.monday.com",
        "monday.com",
    ],
    "ClickUp": [
        "clickup.com",
    ],
    "Coda": [
        "coda.io",
    ],
    "Smartsheet": [
        "smartsheet.com",
    ],
    "Harvest": [
        "help.getharvest.com",
        "harvestapp.com",
    ],

    "Stripe": [
        "docs.stripe.com",
        "stripe.com",
    ],
    "Plaid": [
        "plaid.com",
    ],
    "Binance": [
        "binance-docs.github.io",
        "binance.com",
    ],
    "Paygent Connect": [
        "paygent.com",
    ],
    "iPayX": [
        "ipayx.ai",
    ],
    "QuickBooks": [
        "developer.intuit.com",
        "intuit.com",
    ],
    "Xero": [
        "developer.xero.com",
        "xero.com",
    ],
    "Brex": [
        "developer.brex.com",
        "brex.com",
    ],
    "Ramp": [
        "docs.ramp.com",
        "ramp.com",
    ],
    "PitchBook": [
        "pitchbook.com",
    ],

    "NotebookLM": [
        "notebooklm.google",
        "google.com",
    ],
    "Otter AI": [
        "help.otter.ai",
        "otter.ai",
    ],
    "Fathom": [
        "developers.fathom.ai",
        "fathom.video",
    ],
    "Consensus": [
        "consensus.app",
    ],
    "Reducto": [
        "reducto.ai",
    ],
    "Devin": [
        "docs.devin.ai",
        "devin.ai",
    ],
    "higgsfield": [
        "higgsfield.ai",
    ],
    "Mermaid CLI": [
        "github.com/mermaid-js",
    ],
    "YouTube Transcript": [
        "transcriptapi.com",
    ],
    "Grain": [
        "grain.com",
    ],
}

OFFICIAL_GITHUB_ORGS = {
    "QuickBooks": [
        "intuit",
    ],
    "Xero": [
        "XeroAPI",
    ],
    "Twilio": [
        # twilio-labs is the official Twilio developer/labs org.
        # github.com/twilio-labs/mcp is a first-party MCP repo.
        "twilio-labs",
        "twilio",
    ],
    "Apify": [
        "apify",
    ],
    "Neo4j": [
        "neo4j",
    ],
    "Jira": [
        "atlassian",
    ],
    "Sentry": [
        "getsentry",
    ],
    "GitHub": [
        "github",
    ],
    "Sherlock": [
        "sherlock-project",
    ],
    "Shopify": [
        "shopify",
        "Shopify",
    ],
    "Meta Ads": [
        # Community repos should NOT be treated as official.
        # Meta's official MCP is at mcp.facebook.com, not GitHub.
    ],
    "Google Ads": [
        "googleads",
        "googleapis",
    ],
    "Salesforce": [
        "salesforce",
        "forcedotcom",
    ],
    "Slack": [
        "slackapi",
    ],
    "Stripe": [
        "stripe",
    ],
    "Notion": [
        "makenotion",
    ],
    "Linear": [
        "linear",
    ],
    "MongoDB Atlas": [
        "mongodb",
    ],
    "Cloudflare": [
        "cloudflare",
    ],
    "Supabase": [
        "supabase",
    ],
    "Vercel": [
        "vercel",
    ],
    "Netlify": [
        "netlify",
    ],
    "Datadog": [
        "datadog",
        "DataDog",
    ],
    "Asana": [
        "asana",
    ],
    "GitHub": [
        "github",
    ],
    "Mermaid CLI": [
        "mermaid-js",
    ],
    "Binance": [
        "binance-exchange",
    ],
    "iPayX": [
        "ipayx-technologies",
    ],
}


# ============================================================
# Allowed taxonomy
# ============================================================

VALID_AUTH_METHODS = {
    "oauth2",
    "api_key",
    "basic",
    "jwt",
    "token",
    "other",
    "none",
    "unknown",
}

VALID_API_TYPES = {
    "REST",
    "GraphQL",
    "REST+GraphQL",
    "SDK",
    "Other",
    "None",
    "Unknown",
}

VALID_API_BREADTH = {
    "narrow",
    "medium",
    "broad",
    "unknown",
}

VALID_MCP_STATUS = {
    "official",
    "community",
    "none_found",
    "unknown",
}

VALID_BUILDABILITY = {
    "ready",
    "ready_with_friction",
    "blocked",
    "unknown",
}


# ============================================================
# URL checking
# ============================================================

def check_url(url: str) -> dict:
    result = {
        "url": url,
        "status": "unknown",
        "status_code": None,
        "error": None,
    }

    try:
        response = requests.head(
            url,
            timeout=10,
            allow_redirects=True,
        )

        # Some sites don't support HEAD.
        if response.status_code >= 400:
            response = requests.get(
                url,
                timeout=10,
                allow_redirects=True,
            )

        code = response.status_code
        result["status_code"] = code

        # Definitely dead.
        if code in {404, 410}:
            result["status"] = "dead"

        # Authentication/bot/access restriction.
        elif code in {401, 403}:
            result["status"] = "access_denied"

        # Other server/client errors.
        elif code >= 400:
            result["status"] = "error"

        else:
            result["status"] = "reachable"

    except requests.RequestException as exc:
        result["status"] = "unknown"
        result["error"] = str(exc)

    return result


# ============================================================
# Domain checking
# ============================================================

def domain_matches(
    app: str,
    url: str,
) -> bool:

    try:
        parsed = urlparse(url)

        domain = (
            parsed.netloc
            .lower()
            .split(":")[0]
            .strip()
        )

    except Exception:
        return False

    allowed = CANONICAL_DOMAINS.get(
        app,
        [],
    )

    for item in allowed:
        item = item.lower().strip()

        if domain == item:
            return True

        if domain.endswith("." + item):
            return True

    return False

def official_github_matches(
    app: str,
    url: str,
) -> bool:
    try:
        parsed = urlparse(url)

        domain = (
            parsed.netloc
            .lower()
            .split(":")[0]
            .strip()
        )

        path_parts = [
            part
            for part in parsed.path.strip(
                "/"
            ).split("/")
            if part
        ]

    except Exception:
        return False

    if domain != "github.com":
        return False

    if not path_parts:
        return False

    organization = (
        path_parts[0]
        .lower()
    )

    allowed_orgs = {
        org.lower()
        for org in OFFICIAL_GITHUB_ORGS.get(
            app,
            [],
        )
    }

    return organization in allowed_orgs


# ============================================================
# Authentication
# ============================================================

def check_auth(
    record: dict,
) -> tuple[list[str], list[str]]:

    errors = []
    warnings = []

    auth_methods = record.get(
        "auth_methods",
        [],
    )

    for method in auth_methods:

        if method not in VALID_AUTH_METHODS:

            # Historical records generated before the taxonomy
            # update may contain bearer_token.
            if method == "bearer_token":
                warnings.append(
                    "Historical taxonomy mismatch: "
                    "bearer_token should not be treated as a "
                    "standalone auth method."
                )
            else:
                errors.append(
                    f"Invalid auth method: {method}"
                )

    return errors, warnings


# ============================================================
# API
# ============================================================

def check_credential_access(
    record: dict,
) -> tuple[list[str], list[str]]:
    """
    Returns (errors, warnings).

    Philosophy:
    - Explicit contradiction between classification and evidence → ERROR.
    - Missing/insufficient supporting evidence → WARNING, not error.
    The verifier is a structural checker, not a semantic truth engine.
    """
    errors = []
    warnings = []

    credential = record.get(
        "credential_access",
        {},
    )

    classification = credential.get(
        "classification"
    )

    details = (
        credential.get("details", "") or ""
    ).lower()

    evidence_text = " ".join(
        (
            item.get("claim", "")
            + " "
            + (item.get("excerpt") or "")
        ).lower()
        for item in record.get("evidence", [])
    )

    all_text = details + " " + evidence_text

    # Phrases that explicitly indicate plan-gated or paid API access.
    # These are concrete contradictions, not merely the absence of proof.
    PAID_API_PHRASES = [
        "paid plan required",
        "paid subscription required",
        "requires a paid plan",
        "requires payment",
        "available on paid plans",
        "available on trial, professional, and business plans",
        "api access is available on",
        "api platform is available on",
        "venture, business, and unlimited",
        "professional and business plans",
        "paid subscription is required for ongoing",
        "paid subscription required for ongoing",
        "api access requires a paid",
    ]

    # Phrases that indicate explicit plan-gating beyond a simple trial.
    # Used to catch contradictions in self_serve_trial records.
    TRIAL_PLAN_GATE_PHRASES = [
        "paid subscription is required for ongoing",
        "paid subscription required for ongoing",
        "available on trial, professional, and business plans",
        "api platform is available on venture",
        "venture, business, and unlimited",
        "professional and business plans",
        "api access requires a paid",
        "admin-controlled",
        "admin controlled",
        "api keys are generated by admin",
    ]

    # ----------------------------------------------------------------
    # self_serve_free
    # ERROR only if evidence explicitly contradicts it (paid phrases).
    # WARNING if evidence is simply thin (no explicit free-API proof).
    # ----------------------------------------------------------------

    if classification == "self_serve_free":

        paid_contradiction = any(
            phrase in all_text
            for phrase in PAID_API_PHRASES
        )

        if paid_contradiction:
            errors.append(
                "Credential access is marked self_serve_free "
                "but evidence indicates paid or plan-gated API access."
            )

        else:
            # Soft check: is there at least some indication that the
            # API is usable without payment?  If the details or evidence
            # describe a free account/sandbox/developer access, that
            # is sufficient.  Missing explicit proof → warning only.
            free_signal = any(
                phrase in all_text
                for phrase in [
                    "free",
                    "without payment",
                    "no payment",
                    "no credit card",
                    "developer account",
                    "sandbox",
                    "test account",
                    "test mode",
                    "open source",
                    "open-source",
                    "self-host",
                ]
            )

            if not free_signal:
                warnings.append(
                    "Credential access is self_serve_free "
                    "but evidence lacks an explicit free-access signal."
                )

    # ----------------------------------------------------------------
    # self_serve_trial
    # ERROR only if there is an explicit contradiction (plan-gate phrase
    # that goes beyond the trial itself, or no trial language at all).
    # WARNING if trial is mentioned but completeness is thin.
    # ----------------------------------------------------------------

    elif classification == "self_serve_trial":

        trial_language = any(
            phrase in all_text
            for phrase in [
                "trial",
                "free trial",
                "14-day",
                "7-day",
                "developer trial",
                "sandbox",
                "test account",
                "test credits",
                "test mode",
                "demo mode",
                "developer token",
                "developer account",
                "test limits",
                "test environment",
            ]
        )

        if not trial_language:
            # No trial mention at all — likely a misclassification.
            errors.append(
                "Credential access is marked self_serve_trial "
                "but evidence contains no trial or sandbox language."
            )

        else:
            # Trial is present.  Check for explicit plan-gate
            # contradictions that go beyond the trial.
            explicit_plan_gate = any(
                phrase in all_text
                for phrase in TRIAL_PLAN_GATE_PHRASES
            )

            if explicit_plan_gate:
                errors.append(
                    "Credential access is marked self_serve_trial "
                    "but evidence indicates API access is plan-gated "
                    "or admin-controlled beyond the trial period."
                )

    # ----------------------------------------------------------------
    # paid_required
    # ERROR only if there is no paid language at all (likely wrong class).
    # ----------------------------------------------------------------

    elif classification == "paid_required":

        paid_language = any(
            phrase in all_text
            for phrase in [
                "paid",
                "subscription",
                "plan required",
                "requires a paid",
                "requires payment",
                "purchase",
                "pricing",
            ]
        )

        if not paid_language:
            warnings.append(
                "Credential access is marked paid_required "
                "but evidence lacks explicit payment/subscription language."
            )

    # ----------------------------------------------------------------
    # admin_approval
    # WARNING if no approval language; it may simply be thin evidence.
    # ----------------------------------------------------------------

    elif classification == "admin_approval":

        approval_language = any(
            phrase in all_text
            for phrase in [
                "approval",
                "review",
                "application",
                "admin",
                "submit an application",
                "request access",
            ]
        )

        if not approval_language:
            warnings.append(
                "Credential access is marked admin_approval "
                "but evidence lacks explicit approval/review language."
            )

    return errors, warnings

def check_api(
    record: dict,
) -> tuple[list[str], list[str]]:

    errors = []
    warnings = []

    api = record.get(
        "api",
        {},
    )

    for api_type in api.get(
        "types",
        [],
    ):
        if api_type not in VALID_API_TYPES:
            errors.append(
                f"Invalid API type: {api_type}"
            )

    breadth = api.get(
        "breadth"
    )

    if breadth not in VALID_API_BREADTH:
        errors.append(
            f"Invalid API breadth: {breadth}"
        )

    return errors, warnings


# ============================================================
# MCP
# ============================================================

def check_mcp(
    record: dict,
) -> list[str]:
    errors = []

    app = record.get(
        "app",
        "Unknown",
    )

    mcp = record.get(
        "mcp",
        {},
    )

    status = mcp.get(
        "status"
    )

    official = mcp.get(
        "official"
    )

    mcp_url = mcp.get(
        "url"
    )

    evidence = record.get(
        "evidence",
        [],
    )

    # --------------------------------------------
    # Basic taxonomy validation
    # --------------------------------------------

    if status not in VALID_MCP_STATUS:
        errors.append(
            f"Invalid MCP status: {status}"
        )

    if status == "official" and official is not True:
        errors.append(
            "MCP status is official but official=true is missing."
        )

    if status != "official" and official is True:
        errors.append(
            "MCP is marked official=true despite non-official status."
        )

    # --------------------------------------------
    # Official MCP requires official evidence
    # --------------------------------------------

    if status == "official":

        if not mcp_url:
            errors.append(
                "MCP is marked official but no MCP URL is provided."
            )

        official_evidence = False

        for item in evidence:

            source_type = item.get(
                "source_type",
                ""
            )

            url = item.get(
                "url",
                ""
            )

            if domain_matches(
                app,
                url,
            ):
                official_evidence = True
                break

            if official_github_matches(
                app,
                url,
            ):
                official_evidence = True
                break

        if not official_evidence:
            errors.append(
                "Official MCP status lacks evidence from "
                "a recognized first-party domain or official GitHub organization."
            )

    # --------------------------------------------
    # Community MCP should not claim official
    # --------------------------------------------

    if status == "community":

        if official is True:
            errors.append(
                "Community MCP cannot have official=true."
            )

    # --------------------------------------------
    # none_found should have no URL
    # --------------------------------------------

    if status == "none_found":

        if mcp_url:
            errors.append(
                "MCP status is none_found but a URL is provided."
            )

    return errors

# ============================================================
# Buildability
# ============================================================

def check_buildability(
    record: dict,
) -> tuple[list[str], list[str]]:
    """
    Returns (errors, warnings).

    Philosophy — ERROR only for objective contradictions:
      - Invalid enum value
      - ready + no usable API
      - ready + api_breadth unknown  (can't be ready if we don't know the API)
      - ready + paid_required/admin_approval/partner_gated/contact_sales
        AND the reason doesn't acknowledge the friction
      - blocked + usable API + no blocker explanation at all

    Everything else (thin reason, trial, unknown credential) → WARNING.
    """
    errors = []
    warnings = []

    buildability = record.get("buildability", {})

    credential_access = (
        record.get("credential_access", {}).get("classification")
    )

    api = record.get("api", {})
    api_types = api.get("types", [])
    api_breadth = api.get("breadth")

    mcp_status = record.get("mcp", {}).get("status")

    verdict = buildability.get("verdict")

    reason = (buildability.get("reason", "") or "").lower()
    blocker = (buildability.get("blocker", "") or "").lower()
    blocker_text = blocker + " " + reason

    # ----------------------------------------------------------------
    # Basic enum validation — always an error
    # ----------------------------------------------------------------

    if verdict not in VALID_BUILDABILITY:
        errors.append(
            f"Invalid buildability verdict: {verdict}"
        )
        return errors, warnings

    # ----------------------------------------------------------------
    # no_api helper
    # ----------------------------------------------------------------

    no_api = (
        not api_types
        or all(
            t in {"None", "Unknown"}
            for t in api_types
        )
    )

    # ----------------------------------------------------------------
    # ready + no usable API — hard contradiction
    # ----------------------------------------------------------------

    if verdict == "ready" and no_api:
        errors.append(
            "Buildability is ready but no usable API type is declared."
        )

    # ----------------------------------------------------------------
    # ready + unknown API breadth — hard contradiction
    # Can't claim ready if we don't know API breadth.
    # ----------------------------------------------------------------

    if verdict == "ready" and api_breadth == "unknown":
        errors.append(
            "Buildability is ready while API breadth is unknown."
        )

    # ----------------------------------------------------------------
    # ready + hard-gated credential access — error only if the reason
    # doesn't acknowledge the friction at all
    # ----------------------------------------------------------------

    hard_gated = {
        "partner_gated",
        "contact_sales",
        "admin_approval",
        "paid_required",
    }

    if verdict == "ready" and credential_access in hard_gated:

        friction_phrase = any(
            phrase in reason
            for phrase in [
                "friction",
                "approval",
                "paid",
                "subscription",
                "partner",
                "gated",
                "restricted",
                "sales",
            ]
        )

        if not friction_phrase:
            errors.append(
                "Ready verdict conflicts with gated credential access "
                "and the reason does not acknowledge the access barrier."
            )

    # ----------------------------------------------------------------
    # ready + self_serve_trial — warning only
    # Trial implies friction; ready_with_friction is more appropriate,
    # but this is a quality note, not a hard structural contradiction.
    # ----------------------------------------------------------------

    if verdict == "ready" and credential_access == "self_serve_trial":
        warnings.append(
            "Ready verdict used with self_serve_trial credential access; "
            "consider ready_with_friction."
        )

    # ----------------------------------------------------------------
    # ready + credential_access unknown — warning only
    # ----------------------------------------------------------------

    if verdict == "ready" and credential_access == "unknown":
        warnings.append(
            "Buildability is ready while credential_access is unknown."
        )

    # ----------------------------------------------------------------
    # blocked + usable API — error only if there is no blocker
    # explanation at all in either blocker or reason fields
    # ----------------------------------------------------------------

    if verdict == "blocked" and not no_api:

        legitimate_blocker = any(
            phrase in blocker_text
            for phrase in [
                "approval",
                "paid",
                "subscription",
                "no public",
                "blocked",
                "credential",
                "access",
                "vendor approval",
                "not available",
                "gated",
                "partner",
                "contact sales",
                "waitlist",
                "invite",
                "closed beta",
                "requires approval",
                "no api",
                "no developer",
                "no official",
            ]
        )

        if not legitimate_blocker:
            errors.append(
                "Buildability is blocked despite a usable API "
                "without a clear blocker explanation."
            )

    return errors, warnings

# ============================================================
# Evidence
# ============================================================

def check_evidence(
    app: str,
    record: dict,
    check_urls: bool = True,
) -> tuple[list[str], list[str], list[str], list[dict]]:

    evidence = record.get(
        "evidence",
        [],
    )

    errors = []
    warnings = []
    missing_topics = []
    url_checks = []

    if not evidence:
        errors.append(
            "No evidence items."
        )

    for item in evidence:

        url = item.get(
            "url"
        )

        if not url:
            errors.append(
                "Evidence item has no URL."
            )
            continue

        # --------------------------------------------
        # URL health  (skipped when check_urls=False)
        # --------------------------------------------

        if check_urls:
            url_result = check_url(url)
            url_checks.append(url_result)

            if url_result["status"] == "dead":
                errors.append(
                    f"Evidence URL appears dead: {url}"
                )

            elif url_result["status"] == "access_denied":
                warnings.append(
                    f"Evidence URL returned access-denied "
                    f"({url_result['status_code']}): {url}"
                )

            elif url_result["status"] in {"error", "unknown"}:
                warnings.append(
                    f"Evidence URL could not be fully verified: {url}"
                )

        # --------------------------------------------
        # Source provenance
        # --------------------------------------------

        source_type = item.get(
            "source_type",
            "",
        )

        is_canonical = domain_matches(
            app,
            url,
        )

        is_official_github = official_github_matches(
            app,
            url,
        )

        is_community_source = (
            source_type == "community_github"
        )

        is_third_party = (
            source_type == "third_party"
        )

        if is_canonical or is_official_github:
            pass

        elif is_community_source:
    # Valid when explicitly used as community evidence.
            pass

        elif is_third_party:
            warnings.append(
                f"Third-party evidence source: {url}"
            )

        else:
            warnings.append(
                f"Non-canonical source used for an official claim: {url}"
        )

    # --------------------------------------------
    # Topic coverage
    # --------------------------------------------

    searchable_text = " ".join(
        (
            item.get(
                "claim",
                "",
            )
            + " "
            + (
                item.get(
                    "excerpt"
                )
                or ""
            )
        ).lower()
        for item in evidence
    )

    topic_keywords = {
        "authentication": [
            "oauth",
            "api key",
            "authentication",
            "token",
        ],
        "credential_access": [
            "developer account",
            "credential",
            "api key",
            "access token",
            "free",
            "trial",
        ],
        "api": [
            "rest",
            "graphql",
            "api",
        ],
        "mcp": [
            "mcp",
            "model context protocol",
        ],
    }

    for topic, keywords in topic_keywords.items():

        if not any(
            keyword in searchable_text
            for keyword in keywords
        ):
            missing_topics.append(
                topic
            )

    return (
        errors,
        warnings,
        missing_topics,
        url_checks,
    )


# ============================================================
# Main deterministic verification
# ============================================================

def run_deterministic_checks(
    record: dict,
    check_urls: bool = True,
) -> dict:
    """
    Run all deterministic checks on a research record.

    Args:
        record:      The parsed first-pass JSON dict.
        check_urls:  If True (default), live HTTP checks are performed
                     on every evidence URL.  Set to False for fast
                     structural-only runs that skip network calls.
    """

    app = record.get(
        "app",
        "Unknown",
    )

    errors = []
    warnings = []

    auth_errors, auth_warnings = check_auth(
        record
    )
    errors.extend(auth_errors)
    warnings.extend(auth_warnings)

    credential_errors, credential_warnings = check_credential_access(
        record
    )
    errors.extend(credential_errors)
    warnings.extend(credential_warnings)

    api_errors, api_warnings = check_api(
        record
    )
    errors.extend(api_errors)
    warnings.extend(api_warnings)

    mcp_errors = check_mcp(
        record
    )
    errors.extend(mcp_errors)

    build_errors, build_warnings = check_buildability(
        record
    )
    errors.extend(build_errors)
    warnings.extend(build_warnings)

    (
        evidence_errors,
        evidence_warnings,
        missing_topics,
        url_checks,
    ) = check_evidence(
        app,
        record,
        check_urls=check_urls,
    )

    errors.extend(evidence_errors)
    warnings.extend(evidence_warnings)

    passes = len(errors) == 0

    return {
        "app": app,
        "passes": passes,
        "errors": errors,
        "warnings": warnings,
        "missing_evidence_topics": missing_topics,
        "url_checks": url_checks,
    }


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":

    import sys

    if len(sys.argv) != 2:
        print(
            "Usage: python src/deterministic_verifier.py <json_file>"
        )
        raise SystemExit(1)

    path = sys.argv[1]

    try:
        with open(
            path,
            "r",
            encoding="utf-8",
        ) as file:
            record = json.load(file)

    except FileNotFoundError:
        print(
            f"File not found: {path}"
        )
        raise SystemExit(1)

    except json.JSONDecodeError as exc:
        print(
            f"Invalid JSON in {path}: {exc}"
        )
        raise SystemExit(1)

    result = run_deterministic_checks(
        record
    )

    print(
        json.dumps(
            result,
            indent=2,
        )
    )