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



def is_product_candidate_url(href: str, anchor_text: str = "", expected_host: str | None = None) -> bool:
    """Accept public same-host product-like links; exclude checkout/account routes."""
    try:
        parsed = urlparse(href)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if expected_host and parsed.hostname.lower() != expected_host.lower():
            return False
        if not public_http_url(href):
            return False
        path = parsed.path.lower()
        if re.search(r"/(cart|checkout|account|login|register|orders?)(/|$)", path):
            return False
        path_match = re.search(r"/(products?|product|p|item|dp)(/|$)", path)
        text_match = re.search(r"\b(product|buy|view product|buy now|add to cart|product details|quick view)\b", (anchor_text or "").lower())
        return bool(path_match or text_match)
    except (TypeError, ValueError):
        return False


def _category_queries(title: str) -> list[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9 ]", " ", title).strip()
    words = [w for w in cleaned.split() if len(w) > 2]
    core = " ".join(words[-6:]) or cleaned
    # Keep title-specific searches, but do not let a creative title such as
    # "One Dollar Battles ... Checkout Experience" become the only category signal.
    return list(dict.fromkeys([
        f"{core} online store product",
        f"{core} ecommerce brand shop",
        f"popular ecommerce stores product pages online shopping brands",
        f"fashion brands online store shop products",
        f"retail brands official online store",
    ]))


def discover_candidate_stores(title: str, limit: int = 12) -> dict[str, Any]:
    """Discover stores through several DDGS backends; isolate transient query failures."""
    if not title.strip():
        raise ValueError("A recreated title is required for store discovery.")
    limit = max(3, min(int(limit), 20))
    try:
        from ddgs import DDGS
    except ImportError:
        return {
            "status": "dependency_missing", "provider": "ddgs",
            "candidates": [],
            "message": "Install requirements-research.txt to enable public store discovery.",
        }

    queries = _category_queries(title)
    found: dict[str, dict[str, Any]] = {}
    provider_errors: list[str] = []
    successful_searches = 0
    # DDGS's auto backend may be temporarily rate-limited. Try independent
    # search backends, and continue after a single backend/query failure.
    for backend in ("auto", "bing", "brave", "google"):
        try:
            with DDGS(timeout=15) as search:
                for query in queries:
                    try:
                        rows = search.text(
                            query, region="wt-wt", safesearch="moderate",
                            max_results=max(limit, 12), backend=backend,
                        )
                        batch = list(rows or [])
                        successful_searches += 1
                    except Exception as exc:
                        provider_errors.append(
                            f"{backend}/{query[:45]}: {type(exc).__name__}: {str(exc)[:160]}"
                        )
                        continue
                    for item in batch:
                        href = str(item.get("href") or item.get("url") or "")
                        if not public_http_url(href):
                            continue
                        parsed = urlparse(href)
                        domain = (parsed.hostname or "").lower().removeprefix("www.")
                        if not domain or domain in {
                            "youtube.com", "facebook.com", "instagram.com",
                            "tiktok.com", "pinterest.com", "wikipedia.org",
                            "reddit.com", "x.com", "twitter.com",
                        }:
                            continue
                        row = found.setdefault(domain, {
                            "domain": domain, "url": f"{parsed.scheme}://{parsed.netloc}/",
                            "title": "", "search_evidence": [],
                            "evidence_level": "search_snippet_only",
                            "checkout_verified": False, "rank_score": 0,
                        })
                        row["search_evidence"].append({
                            "query": query,
                            "result_title": str(item.get("title") or "")[:300],
                            "snippet": str(item.get("body") or "")[:700],
                            "url": href,
                            "backend": backend,
                        })
                        row["title"] = row["title"] or str(item.get("title") or "")[:300]
            if len(found) >= limit:
                break
        except Exception as exc:
            provider_errors.append(f"{backend}: {type(exc).__name__}: {str(exc)[:200]}")
            continue

    candidates = list(found.values())
    for candidate in candidates:
        text = " ".join(
            [candidate["domain"], candidate["title"]]
            + [e["snippet"] for e in candidate["search_evidence"]]
        ).lower()
        candidate["rank_score"] = (
            3 * ("shop" in text or "store" in text)
            + 2 * ("product" in text or "buy" in text or "cart" in text)
            + min(4, len(candidate["search_evidence"]))
        )
        candidate["rank_reason"] = (
            "Heuristic relevance from public search result titles/snippets; "
            "not a quality, price or checkout score."
        )
    candidates.sort(key=lambda x: (-x["rank_score"], x["domain"]))
    return {
        "status": "completed" if candidates else (
            "provider_unavailable" if successful_searches == 0 else "no_candidates"
        ),
        "provider": "ddgs_multi_backend",
        "query_basis": title,
        "successful_searches": successful_searches,
        "provider_errors": provider_errors[:20],
        "candidate_count": min(len(candidates), limit),
        "candidates": candidates[:limit],
        "limitations": [
            "Search snippets are discovery leads, not verified store facts.",
            "Checkout usability, payment availability, prices, shipping and conversion performance have not been tested.",
            "No checkout forms are submitted and no purchases are made.",
            "A human must review store relevance and evidence before filming or publication.",
        ],
    }
