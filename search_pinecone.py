#!/usr/bin/env python3
"""Search uploaded Jira records in Pinecone by text or by Jira key."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search Pinecone for similar Jira issues."
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("PINECONE_API_KEY", ""),
        help="Pinecone API key. Defaults to PINECONE_API_KEY.",
    )
    parser.add_argument(
        "--index-host",
        default=os.getenv("PINECONE_INDEX_HOST", ""),
        help="Pinecone index host. Defaults to PINECONE_INDEX_HOST.",
    )
    parser.add_argument(
        "--namespace",
        default="__default__",
        help="Pinecone namespace to search.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of matches to return.",
    )
    parser.add_argument(
        "--query-text",
        help="Free-text Jira issue description to search with.",
    )
    parser.add_argument(
        "--query-id",
        help="Existing Jira key already stored in Pinecone, for example PRDF-1931.",
    )
    parser.add_argument(
        "--fields",
        nargs="*",
        default=["summary", "status", "priority", "project", "assignee", "text"],
        help="Record fields to return with each hit.",
    )
    parser.add_argument(
        "--filter-json",
        help='Optional Pinecone metadata filter as JSON, for example \'{"status":"Done"}\'.',
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the raw response as JSON.",
    )
    return parser.parse_args()


def get_index(api_key: str, index_host: str):
    if not api_key or not index_host:
        raise SystemExit(
            "PINECONE_API_KEY and PINECONE_INDEX_HOST are required for search."
        )

    try:
        from pinecone import Pinecone
    except ImportError as exc:
        raise SystemExit(
            "Pinecone is not available in this Python environment. "
            "Activate the virtual environment and install requirements."
        ) from exc

    client = Pinecone(api_key=api_key)
    return client.Index(host=index_host)


def parse_filter(filter_json: str | None) -> dict[str, Any] | None:
    if not filter_json:
        return None
    try:
        parsed = json.loads(filter_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid --filter-json: {exc}") from exc
    if not isinstance(parsed, dict):
        raise SystemExit("--filter-json must decode to a JSON object.")
    return parsed


def search(index, namespace: str, top_k: int, query_text: str | None, query_id: str | None, fields: list[str], filter_json: dict[str, Any] | None):
    if bool(query_text) == bool(query_id):
        raise SystemExit("Pass exactly one of --query-text or --query-id.")

    kwargs: dict[str, Any] = {
        "namespace": namespace,
        "top_k": top_k,
        "fields": fields,
    }
    if filter_json:
        kwargs["filter"] = filter_json
    if query_text:
        kwargs["inputs"] = {"text": query_text}
    else:
        kwargs["id"] = query_id
    return index.search(**kwargs)


def print_hits(response) -> None:
    hits = response.result.hits
    if not hits:
        print("No matches found.")
        return

    print(f"Found {len(hits)} match(es):")
    for idx, hit in enumerate(hits, start=1):
        print("-" * 60)
        print(f"{idx}. {hit.id}  score={hit.score:.4f}")
        fields = hit.fields or {}
        summary = fields.get("summary")
        if summary:
            print(f"Summary: {summary}")
        status = fields.get("status")
        priority = fields.get("priority")
        project = fields.get("project")
        assignee = fields.get("assignee")
        if status:
            print(f"Status: {status}")
        if priority:
            print(f"Priority: {priority}")
        if project:
            print(f"Project: {project}")
        if assignee:
            print(f"Assignee: {assignee}")
        text = fields.get("text")
        if text:
            preview = str(text)
            if len(preview) > 280:
                preview = preview[:277] + "..."
            print(f"Text: {preview}")


def main() -> int:
    args = parse_args()
    index = get_index(api_key=args.api_key, index_host=args.index_host)
    response = search(
        index=index,
        namespace=args.namespace,
        top_k=args.top_k,
        query_text=args.query_text,
        query_id=args.query_id,
        fields=args.fields,
        filter_json=parse_filter(args.filter_json),
    )

    if args.json:
        print(json.dumps(response.to_dict(), indent=2))
    else:
        print_hits(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
