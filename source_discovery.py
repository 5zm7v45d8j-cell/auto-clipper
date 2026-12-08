#!/usr/bin/env python3
"""Discover potentially reusable video sources without assuming that public means licensed.

YouTube search is metadata-only. Creative Commons metadata is a useful lead, not
proof that every element in a video is cleared for reuse or monetization.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("SourceDiscovery")

DEFAULT_QUERIES = [
    "GTA 6 gameplay",
    "GTA VI funny moments",
    "GTA 6 streamer highlights",
    "GTA 6 live gameplay",
]


def search_youtube_creative_commons(
    query: str,
    api_key: str,
    max_results: int = 10,
    opener=urllib.request.urlopen,
) -> list[dict[str, Any]]:
    """Return YouTube videos marked Creative Commons, without downloading them."""
    params = urllib.parse.urlencode({
        "part": "snippet",
        "q": query,
        "type": "video",
        "videoLicense": "creativeCommon",
        "order": "viewCount",
        "maxResults": max(1, min(50, max_results)),
        "key": api_key,
    })
    request = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/search?" + params,
        headers={"Accept": "application/json", "User-Agent": "AutoClipper-SourceDiscovery/1.0"},
    )
    with opener(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    results: list[dict[str, Any]] = []
    for item in payload.get("items", []):
        video_id = (item.get("id") or {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet") or {}
        results.append({
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "title": snippet.get("title", ""),
            "channel_title": snippet.get("channelTitle", ""),
            "channel_id": snippet.get("channelId", ""),
            "published_at": snippet.get("publishedAt", ""),
            "discovery_query": query,
            "platform_license_label": "creativeCommon",
            "rights_status": "review_required",
            "download_allowed": False,
            "reason": (
                "YouTube marks this video as Creative Commons. Verify the uploader's "
                "authority, all third-party elements, attribution requirements and "
                "commercial-use compatibility before processing or publishing."
            ),
        })
    return results


def discover(
    queries: list[str],
    api_key: str,
    max_results: int = 10,
    search_fn=search_youtube_creative_commons,
) -> list[dict[str, Any]]:
    """Search configured queries and deduplicate by YouTube video ID."""
    unique: dict[str, dict[str, Any]] = {}
    for query in queries:
        try:
            for candidate in search_fn(query, api_key, max_results):
                unique.setdefault(candidate["video_id"], candidate)
        except Exception as exc:
            logger.warning("Suche für %r fehlgeschlagen: %s", query, exc)
    return list(unique.values())


def write_candidates(candidates: list[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy": "Candidates are not authorized sources; manual rights verification is required.",
        "candidates": candidates,
    }
    temporary = output.with_suffix(output.suffix + ".tmp")
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(output)
    finally:
        if temporary.exists():
            temporary.unlink()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Findet YouTube-Videos mit Creative-Commons-Kennzeichnung (nur Metadaten, keine Downloads)."
    )
    parser.add_argument("--query", action="append", dest="queries", help="Suchbegriff; mehrfach verwendbar")
    parser.add_argument("--max-results", type=int, default=10, help="Treffer pro Suchbegriff (1-50)")
    parser.add_argument("--output", type=Path, default=Path("source_candidates.json"))
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()
    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        logger.error("YOUTUBE_API_KEY fehlt. Lege ihn lokal in .env oder als Umgebungsvariable ab.")
        return 2
    queries = args.queries or DEFAULT_QUERIES
    candidates = discover(queries, api_key, args.max_results)
    write_candidates(candidates, args.output)
    logger.info("%d Kandidaten gespeichert: %s", len(candidates), args.output)
    logger.info("Alle Kandidaten bleiben review_required; es wurden keine Videos heruntergeladen.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
