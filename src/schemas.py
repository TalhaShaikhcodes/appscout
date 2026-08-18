from typing import List, Optional, Literal

from pydantic import BaseModel, Field


AuthMethod = Literal[
    "oauth2",
    "api_key",
    "basic",
    "jwt",
    "token",
    "other",
    "none",
    "unknown",
]

CredentialAccessType = Literal[
    "self_serve_free",
    "self_serve_trial",
    "paid_required",
    "admin_approval",
    "partner_gated",
    "contact_sales",
    "unknown",
]

APIType = Literal[
    "REST",
    "GraphQL",
    "REST+GraphQL",
    "SDK",
    "Other",
    "None",
    "Unknown",
]

APIBreadth = Literal[
    "narrow",
    "medium",
    "broad",
    "unknown",
]

MCPStatus = Literal[
    "official",
    "community",
    "none_found",
    "unknown",
]

BuildabilityVerdict = Literal[
    "ready",
    "ready_with_friction",
    "blocked",
    "unknown",
]

Confidence = Literal[
    "high",
    "medium",
    "low",
]


SourceType = Literal[
    "official_docs",
    "official_github",
    "official_support",
    "official_blog",
    "community_github",
    "third_party",
]


class Evidence(BaseModel):
    claim: str
    url: str
    source_type: SourceType
    excerpt: Optional[str] = None


class CredentialAccess(BaseModel):
    classification: CredentialAccessType
    details: str


class APIInfo(BaseModel):
    types: List[APIType] = Field(default_factory=list)
    breadth: APIBreadth
    documentation_url: Optional[str] = None


class MCPInfo(BaseModel):
    status: MCPStatus
    official: bool
    url: Optional[str] = None


class Buildability(BaseModel):
    verdict: BuildabilityVerdict
    blocker: Optional[str] = None
    reason: str


class ResearchRecord(BaseModel):
    app: str
    category: str
    description: str

    auth_methods: List[AuthMethod] = Field(
        default_factory=list
    )

    credential_access: CredentialAccess

    api: APIInfo

    mcp: MCPInfo

    buildability: Buildability

    evidence: List[Evidence] = Field(
        default_factory=list
    )

    confidence: Confidence

    research_notes: Optional[str] = None