"""Shared AWS helpers. Credentials always come from the standard provider chain (env vars, shared
config/credentials files, SSO, instance role) optionally narrowed by ``AWS_PROFILE``. Access keys are
never accepted from the frontend and never hardcoded."""
from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.core.errors import ProviderNotConfiguredError


@lru_cache
def session(region: str | None = None):
    import boto3
    s = get_settings()
    return boto3.Session(profile_name=s.aws_profile or None, region_name=region or s.aws_region)


def credentials_status(region: str | None = None) -> tuple[bool, str]:
    try:
        import boto3  # noqa: F401
    except ImportError:
        return False, "boto3 not installed"
    try:
        creds = session(region).get_credentials()
    except Exception as e:  # profile not found etc.
        return False, f"AWS credentials error: {e}"
    if creds is None:
        return False, "No AWS credentials found in provider chain (env / ~/.aws / SSO / role)"
    return True, f"credentials found via '{getattr(creds, 'method', 'unknown')}'"


def client(service: str, region: str | None = None):
    ok, reason = credentials_status(region)
    if not ok:
        raise ProviderNotConfiguredError(reason)
    from botocore.config import Config
    return session(region).client(service, config=Config(retries={"max_attempts": 3, "mode": "standard"},
                                                         connect_timeout=10, read_timeout=120))


def caller_identity() -> dict:
    ident = client("sts").get_caller_identity()
    return {"account": ident.get("Account"), "arn": ident.get("Arn")}
