from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any
from urllib.parse import urlparse

BLOCKED_HOSTS = {
    "localhost", "localhost.localdomain", "metadata.google.internal",
}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".test", ".invalid")


def public_http_url(value: str) -> bool:
    """Reject non-web URLs, local names, and literal non-public IP addresses."""
    try:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        host = parsed.hostname.lower().rstrip(".")
        if host in BLOCKED_HOSTS or host.endswith(BLOCKED_SUFFIXES):
            return False
        try:
            ip = ipaddress.ip_address(host)
            return ip.is_global
        except ValueError:
            answers = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
            return bool(answers) and all(ipaddress.ip_address(item[4][0]).is_global for item in answers)
    except (ValueError, OSError):
        return False


def _category_queries(title: str) -> list[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9 ]", " ", title).strip()
    words = [w for w in cleaned.split() if len(w) > 2]
    core = " ".join(words[-6:]) or cleaned
    return [
        f"{core} online store product",
        f"{core} ecommerce brand shop",
        f"best online stores for {core}",
    ]


def discover_candidate_stores(title: str, limit: int = 12) -> dict[str, Any]:
    """Discover candidate domains using public search snippets; never claims checkout testing."""
    if not title.strip():
        raise ValueError("A recreated title is required for store discovery.")
    limit = max(3, min(int(limit), 20))
    try:
        from ddgs import DDGS
    except ImportError:
        return {
            "status": "dependency_missing",
            "provider": "duckduckgo_search",
            "candidates": [],
            "message": "Install requirements-research.txt to enable public store discovery.",
        }

    found: dict[str, dict[str, Any]] = {}
    try:
        with DDGS() as search:
            for query in _category_queries(title):
                for item in search.text(query, max_results=limit):
                    href = str(item.get("href") or item.get("url") or "")
                    if not public_http_url(href):
                        continue
                    parsed = urlparse(href)
                    domain = (parsed.hostname or "").lower().removeprefix("www.")
                    if not domain or domain in {"youtube.com", "facebook.com", "instagram.com", "tiktok.com", "pinterest.com", "wikipedia.org"}:
                        continue
                    row = found.setdefault(domain, {
                        "domain": domain, "url": f"{parsed.scheme}://{parsed.netloc}/",
                        "title": "", "search_evidence": [], "evidence_level": "search_snippet_only",
                        "checkout_verified": False, "rank_score": 0,
                    })
                    row["search_evidence"].append({
                        "query": query, "result_title": str(item.get("title") or "")[:300],
                        "snippet": str(item.get("body") or "")[:700], "url": href,
                    })
                    row["title"] = row["title"] or str(item.get("title") or "")[:300]
        candidates = list(found.values())
        for candidate in candidates:
            text = " ".join([candidate["domain"], candidate["title"]] + [e["snippet"] for e in candidate["search_evidence"]]).lower()
            candidate["rank_score"] = (
                3 * ("shop" in text or "store" in text)
                + 2 * ("product" in text or "buy" in text)
                + min(4, len(candidate["search_evidence"]))
            )
            candidate["rank_reason"] = "Heuristic relevance from public search result titles/snippets; not a quality, price or checkout score."
        candidates.sort(key=lambda x: (-x["rank_score"], x["domain"]))
        return {
            "status": "completed" if candidates else "no_candidates",
            "provider": "duckduckgo_search",
            "query_basis": title,
            "candidate_count": min(len(candidates), limit),
            "candidates": candidates[:limit],
            "limitations": [
                "Search snippets are discovery leads, not verified store facts.",
                "Checkout usability, payment availability, prices, shipping and conversion performance have not been tested.",
                "No checkout forms are submitted and no purchases are made.",
                "A human must review store relevance and evidence before filming or publication.",
            ],
        }
    except Exception as exc:
        return {
            "status": "failed", "provider": "duckduckgo_search",
            "candidates": [], "message": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
