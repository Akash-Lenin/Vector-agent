#!/usr/bin/env python3
"""Create a Pinecone index configured for integrated embedding."""

from __future__ import annotations

import argparse
import json
import os
import sys


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a Pinecone index for Jira semantic search."
    )
    parser.add_argument("--name", required=True, help="Index name.")
    parser.add_argument(
        "--api-key",
        default=os.getenv("PINECONE_API_KEY", ""),
        help="Pinecone API key. Defaults to PINECONE_API_KEY.",
    )
    parser.add_argument("--cloud", default="aws", help="Cloud provider, for example aws.")
    parser.add_argument(
        "--region",
        default="us-east-1",
        help="Region for the index, for example us-east-1.",
    )
    parser.add_argument(
        "--model",
        default="llama-text-embed-v2",
        help="Hosted embedding model to attach to the index.",
    )
    parser.add_argument(
        "--text-field",
        default="text",
        help="Field name that Pinecone should embed from each record.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.api_key:
        print(
            "A Pinecone API key is required. Set PINECONE_API_KEY or pass --api-key.",
            file=sys.stderr,
        )
        return 1

    try:
        from pinecone import Pinecone
    except ImportError as exc:
        raise SystemExit(
            "The 'pinecone' package is not installed. Run 'pip install pinecone'."
        ) from exc

    client = Pinecone(api_key=args.api_key)

    if client.has_index(args.name):
        description = client.describe_index(args.name)
        print("Index already exists:")
        print(json.dumps(description.to_dict(), indent=2))
        return 0

    client.create_index_for_model(
        name=args.name,
        cloud=args.cloud,
        region=args.region,
        embed={
            "model": args.model,
            "field_map": {
                "text": args.text_field,
            },
        },
    )

    description = client.describe_index(args.name)
    print("Created index:")
    print(json.dumps(description.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
