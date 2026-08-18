from typing import List, Literal, Optional

from pydantic import BaseModel


VerificationStatus = Literal[
    "supported",
    "contradicted",
    "insufficient",
]


class ClaimCheck(BaseModel):
    field: str
    claim: str

    agent_value: Optional[str] = None

    status: VerificationStatus

    reason: str

    source_url: str

    corrected_value: Optional[str] = None


class VerificationResult(BaseModel):
    app: str
    overall_status: Literal[
        "verified",
        "needs_review",
        "failed",
    ]
    checks: List[ClaimCheck]
    issues: List[str]