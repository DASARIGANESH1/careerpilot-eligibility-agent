"""Application configuration.

All values are deterministic constants — no environment secrets, no cloud
credentials, no external endpoints. The service is designed to run fully
offline on a developer laptop.
"""
from __future__ import annotations

from pydantic import BaseModel


class Settings(BaseModel):
    """Immutable application settings."""

    # Application metadata
    app_name: str = "CareerPilot Eligibility Agent"
    version: str = "1.0.0"
    description: str = (
        "Deterministic, explainable, security-first eligibility evaluation "
        "for synthetic candidate profiles and job descriptions."
    )

    # Server
    host: str = "127.0.0.1"
    port: int = 8000

    # Request-size enforcement (bytes). Enforced independently of the
    # Content-Length header by reading the raw body first.
    max_request_body_bytes: int = 256 * 1024  # 256 KiB

    # Defensive input limits used by Pydantic validators
    max_string_length: int = 2_000
    max_collection_items: int = 200

    # Workflow tuning — single-threaded, request-scoped, no concurrency needed
    enable_workflow_trace: bool = True


settings = Settings()
