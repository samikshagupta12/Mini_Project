"""
question_sources/base_source.py
--------------------------------
Base connector interface, HTTP/robots.txt compliance helpers, TLS-safe
connectivity probing, and shared source metadata contracts for all external
question discovery targets in the AI INTERVIEW PREPARATION SYSTEM.
"""

from __future__ import annotations

import logging
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "AI-Interview-Preparation-System/1.0 (Educational Question Research)"
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class SourceMetadata:
    """Structured descriptor persisted in MongoDB `question_sources`."""

    source_id: str
    source_name: str
    base_url: str
    discovery_urls: List[str]
    access_method: str  # "API" | "PDF" | "HTML" | "manual_review_required"
    domain_module: str
    field_categories: List[str] = field(default_factory=list)
    specific_fields: List[str] = field(default_factory=list)
    subjects: List[str] = field(default_factory=list)
    pyq_capable: bool = False
    license_note: str = ""
    requires_api_key: bool = False
    env_key: str = ""
    enabled: bool = True

    def to_mongo_doc(self) -> Dict[str, Any]:
        return {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "base_url": self.base_url,
            "discovery_urls": list(self.discovery_urls),
            "access_method": self.access_method,
            "domain_module": self.domain_module,
            "field_categories": list(self.field_categories),
            "specific_fields": list(self.specific_fields),
            "subjects": list(self.subjects),
            "pyq_capable": bool(self.pyq_capable),
            "license_note": self.license_note,
            "requires_api_key": bool(self.requires_api_key),
            "env_key": self.env_key,
            "enabled": bool(self.enabled),
        }


class BaseQuestionSource:
    """Base class for all online question source connectors."""

    metadata: SourceMetadata

    def __init__(self, timeout: Optional[int] = None, max_retries: Optional[int] = None) -> None:
        self.timeout = int(timeout or os.getenv("ONLINE_FETCH_TIMEOUT_SECONDS", "15"))
        self.max_retries = int(max_retries or os.getenv("ONLINE_FETCH_MAX_RETRIES", "2"))
        self.headers = {"User-Agent": DEFAULT_USER_AGENT}

    # ------------------------------------------------------------------
    # HTTP & robots.txt helpers (strict TLS verification, zero bypass)
    # ------------------------------------------------------------------

    def check_robots_txt(self, url: str) -> Tuple[Optional[bool], str]:
        """Check robots.txt permission without disabling SSL verification."""
        parsed = urllib.parse.urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(robots_url, headers=self.headers)
            ctx = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=min(self.timeout, 10), context=ctx) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                rp.parse(raw.splitlines())
                allowed = rp.can_fetch(DEFAULT_USER_AGENT, url) and rp.can_fetch("*", url)
                return bool(allowed), f"robots.txt HTTP {resp.status}"
        except urllib.error.HTTPError as he:
            # 404 robots.txt means no robots exclusions; 403/429 treated conservatively
            if he.code == 404:
                return True, "robots.txt not present (HTTP 404)"
            return False, f"robots.txt HTTP {he.code}"
        except ssl.SSLCertVerificationError as exc:
            return None, f"TLS verification failed on robots.txt: {exc}"
        except urllib.error.URLError as exc:
            return None, f"robots.txt network/TLS error: {exc.reason}"
        except Exception as exc:
            return None, f"robots.txt check error: {exc}"

    def http_get_bytes(self, url: str) -> Tuple[Optional[bytes], Dict[str, Any]]:
        """Perform an HTTP GET returning raw bytes plus structured diagnostics."""
        last_err = ""
        ctx = ssl.create_default_context()
        for attempt in range(self.max_retries + 1):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=self.timeout, context=ctx) as resp:
                    data = resp.read()
                    return data, {
                        "http_status": getattr(resp, "status", 200),
                        "content_type": resp.headers.get("Content-Type", ""),
                        "final_url": resp.geturl(),
                        "connection_status": "connected",
                        "error_message": "",
                    }
            except urllib.error.HTTPError as he:
                return None, {
                    "http_status": he.code,
                    "content_type": "",
                    "final_url": url,
                    "connection_status": "http_error",
                    "error_message": f"HTTP {he.code}: {he.reason}",
                }
            except ssl.SSLCertVerificationError as exc:
                return None, {
                    "http_status": None,
                    "content_type": "",
                    "final_url": url,
                    "connection_status": "tls_verification_failed",
                    "error_message": f"SSL certificate verify failed: {exc}",
                }
            except urllib.error.URLError as exc:
                reason = exc.reason
                if isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
                    return None, {
                        "http_status": None,
                        "content_type": "",
                        "final_url": url,
                        "connection_status": "tls_verification_failed",
                        "error_message": f"SSL certificate verify failed: {reason}",
                    }
                last_err = f"URLError: {reason}"
            except TimeoutError as exc:
                last_err = f"Timeout after {self.timeout}s: {exc}"
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
            if attempt < self.max_retries:
                continue
        return None, {
            "http_status": None,
            "content_type": "",
            "final_url": url,
            "connection_status": "timeout" if "Timeout" in last_err else "connection_failed",
            "error_message": last_err,
        }

    # ------------------------------------------------------------------
    # Standard connector contract
    # ------------------------------------------------------------------

    def probe_connection(self) -> Dict[str, Any]:
        """Probe primary discovery URL honestly and return real status info."""
        checked_at = utc_now()
        if self.metadata.requires_api_key and self.metadata.env_key:
            if not os.getenv(self.metadata.env_key, "").strip():
                return {
                    "source_id": self.metadata.source_id,
                    "source_name": self.metadata.source_name,
                    "url": self.metadata.base_url,
                    "access_method": self.metadata.access_method,
                    "connection_status": "api_key_missing",
                    "http_status": None,
                    "robots_allowed": None,
                    "last_checked_at": checked_at,
                    "error_message": f"Environment variable {self.metadata.env_key} is not configured.",
                }

        if self.metadata.access_method == "API":
            robots_allowed, robots_note = True, "Official API endpoint (robots crawler rules n/a)"
        else:
            robots_allowed, robots_note = self.check_robots_txt(self.metadata.base_url)
            if robots_allowed is False:
                return {
                    "source_id": self.metadata.source_id,
                    "source_name": self.metadata.source_name,
                    "url": self.metadata.base_url,
                    "access_method": "manual_review_required",
                    "connection_status": "robots_blocked",
                    "http_status": None,
                    "robots_allowed": False,
                    "last_checked_at": checked_at,
                    "error_message": f"Blocked by robots policy ({robots_note}).",
                }

        data, diag = self.http_get_bytes(self.metadata.base_url)
        status = diag["connection_status"]
        access_method = self.metadata.access_method
        err = diag["error_message"]

        if status == "connected" and data is not None:
            text_body = data.decode("utf-8", errors="ignore").lower()
            if "loading page content..." in text_body or ("<div id=\"root\"></div>" in text_body and len(data) < 25000):
                status = "js_rendered_manual_review"
                access_method = "manual_review_required"
                err = "Page relies on client-side JavaScript rendering; no static question feed exposed."

        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "url": self.metadata.base_url,
            "access_method": access_method,
            "connection_status": status,
            "http_status": diag.get("http_status"),
            "robots_allowed": robots_allowed,
            "robots_note": robots_note,
            "last_checked_at": checked_at,
            "error_message": err,
        }

    def collect_questions(
        self,
        *,
        field_category: Optional[str] = None,
        specific_field: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """Collect validated/raw question candidates from this source.

        Subclasses override this when automated collection is legally & technically
        possible; default probes and reports manual review when restricted.
        """
        probe = self.probe_connection()
        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": probe["connection_status"],
            "access_method": probe["access_method"],
            "questions": [],
            "error_message": probe.get("error_message")
            or "This source requires manual review or does not expose machine-readable Q&A items.",
        }
