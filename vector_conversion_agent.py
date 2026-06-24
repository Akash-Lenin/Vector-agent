#!/usr/bin/env python3
"""Convert Jira CSV rows into Pinecone-ready text records."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


FIELD_ALIASES = {
    "id": [
        "issue key",
        "issue id",
        "key",
        "id",
    ],
    "summary": [
        "summary",
        "title",
    ],
    "description": [
        "description",
        "issue description",
        "details",
    ],
    "resolution": [
        "resolution",
        "resolution description",
        "root cause",
        "fix summary",
    ],
    "status": [
        "status",
        "issue status",
    ],
    "priority": [
        "priority",
    ],
    "labels": [
        "labels",
        "tags",
    ],
    "project": [
        "project",
        "project key",
        "project name",
    ],
    "assignee": [
        "assignee",
        "assigned to",
    ],
    "created": [
        "created",
        "created at",
        "created date",
    ],
    "updated": [
        "updated",
        "updated at",
        "updated date",
        "last updated",
    ],
    "url": [
        "issue url",
        "url",
        "link",
        "browse url",
    ],
}

SUPPORTED_FIELDS = tuple(FIELD_ALIASES.keys())


def normalize_header(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def clean_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


@dataclass
class ColumnMapping:
    id: str | None
    summary: str | None
    description: str | None
    resolution: str | None
    status: str | None
    priority: str | None
    labels: str | None
    project: str | None
    assignee: str | None
    created: str | None
    updated: str | None
    url: str | None


def detect_columns(headers: Iterable[str]) -> ColumnMapping:
    normalized_to_original = {normalize_header(h): h for h in headers}
    resolved = {}
    for field_name, aliases in FIELD_ALIASES.items():
        resolved[field_name] = None
        for alias in aliases:
            if alias in normalized_to_original:
                resolved[field_name] = normalized_to_original[alias]
                break
    return ColumnMapping(**resolved)


def read_headers(csv_path: Path) -> list[str]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        try:
            return next(reader)
        except StopIteration as exc:
            raise ValueError("CSV file is empty.") from exc


def load_column_overrides(
    headers: Iterable[str],
    mapping_json_path: str | None,
    mapping_pairs: list[str] | None,
) -> dict[str, str]:
    header_lookup = {normalize_header(header): header for header in headers}
    overrides: dict[str, str] = {}

    def resolve_column_name(raw_name: str) -> str:
        normalized = normalize_header(raw_name)
        if normalized in header_lookup:
            return header_lookup[normalized]
        raise ValueError(
            f"Column '{raw_name}' was not found in the CSV headers. "
            "Run with --show-columns to inspect the available headers."
        )

    if mapping_json_path:
        mapping_data = json.loads(Path(mapping_json_path).expanduser().read_text())
        if not isinstance(mapping_data, dict):
            raise ValueError("Column mapping JSON must be an object.")
        for field_name, raw_column in mapping_data.items():
            if field_name not in SUPPORTED_FIELDS:
                raise ValueError(
                    f"Unsupported mapping field '{field_name}'. "
                    f"Supported fields: {', '.join(SUPPORTED_FIELDS)}"
                )
            overrides[field_name] = resolve_column_name(str(raw_column))

    for pair in mapping_pairs or []:
        if "=" not in pair:
            raise ValueError(
                f"Invalid --map value '{pair}'. Use the form field_name=CSV Header."
            )
        field_name, raw_column = pair.split("=", 1)
        field_name = field_name.strip()
        raw_column = raw_column.strip()
        if field_name not in SUPPORTED_FIELDS:
            raise ValueError(
                f"Unsupported mapping field '{field_name}'. "
                f"Supported fields: {', '.join(SUPPORTED_FIELDS)}"
            )
        overrides[field_name] = resolve_column_name(raw_column)

    return overrides


def merge_mapping(base: ColumnMapping, overrides: dict[str, str]) -> ColumnMapping:
    merged = base.__dict__.copy()
    merged.update(overrides)
    return ColumnMapping(**merged)


def first_value(row: dict[str, str], column_name: str | None) -> str:
    if not column_name:
        return ""
    return clean_text(row.get(column_name, ""))


def build_chunk_text(row: dict[str, str], mapping: ColumnMapping) -> str:
    sections = [
        ("Issue", first_value(row, mapping.id)),
        ("Summary", first_value(row, mapping.summary)),
        ("Description", first_value(row, mapping.description)),
        ("Resolution", first_value(row, mapping.resolution)),
        ("Status", first_value(row, mapping.status)),
        ("Priority", first_value(row, mapping.priority)),
        ("Labels", first_value(row, mapping.labels)),
        ("Project", first_value(row, mapping.project)),
        ("Assignee", first_value(row, mapping.assignee)),
    ]
    return "\n".join(f"{label}: {value}" for label, value in sections if value)


def build_record(
    row: dict[str, str],
    mapping: ColumnMapping,
    text_field: str,
    fallback_prefix: str,
    row_number: int,
) -> dict[str, object]:
    record_id = first_value(row, mapping.id) or f"{fallback_prefix}-{row_number}"
    record = {
        "_id": record_id,
        text_field: build_chunk_text(row, mapping),
    }

    metadata_fields = {
        "status": first_value(row, mapping.status),
        "priority": first_value(row, mapping.priority),
        "labels": first_value(row, mapping.labels),
        "project": first_value(row, mapping.project),
        "assignee": first_value(row, mapping.assignee),
        "created": first_value(row, mapping.created),
        "updated": first_value(row, mapping.updated),
        "url": first_value(row, mapping.url),
        "summary": first_value(row, mapping.summary),
    }
    for key, value in metadata_fields.items():
        if value:
            record[key] = value
    return record


def iter_records(
    csv_path: Path,
    text_field: str,
    fallback_prefix: str,
    limit: int | None,
    column_overrides: dict[str, str] | None = None,
) -> tuple[ColumnMapping, list[dict[str, object]]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV file is missing a header row.")
        mapping = detect_columns(reader.fieldnames)
        if column_overrides:
            mapping = merge_mapping(mapping, column_overrides)
        if not mapping.summary and not mapping.description:
            raise ValueError(
                "Could not detect Summary or Description columns. "
                "Please export a Jira CSV with those fields included."
            )

        records: list[dict[str, object]] = []
        for row_number, row in enumerate(reader, start=1):
            record = build_record(row, mapping, text_field, fallback_prefix, row_number)
            if not record[text_field]:
                continue
            records.append(record)
            if limit is not None and len(records) >= limit:
                break
    return mapping, records


def preview_records(records: list[dict[str, object]], text_field: str, count: int) -> None:
    if not records:
        print("No usable records found.")
        return
    print(f"Previewing {min(count, len(records))} record(s):")
    for record in records[:count]:
        print("-" * 60)
        print(f"ID: {record['_id']}")
        print(record[text_field])


def export_jsonl(records: list[dict[str, object]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=True) + "\n")


def upsert_to_pinecone(
    records: list[dict[str, object]],
    namespace: str,
    batch_size: int,
    api_key: str,
    index_host: str,
) -> None:
    index = get_pinecone_index(api_key=api_key, index_host=index_host)

    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        index.upsert_records(records=batch, namespace=namespace)
        print(f"Upserted {start + len(batch)} / {len(records)} records")


def get_pinecone_index(api_key: str, index_host: str):
    try:
        from pinecone import Pinecone
    except ImportError as exc:
        raise SystemExit(
            "Pinecone or one of its dependencies is not available in this Python "
            "environment. Install requirements in the active virtual environment."
        ) from exc

    client = Pinecone(api_key=api_key)
    return client.Index(host=index_host)


def extract_matches(query_result: Any) -> list[Any]:
    if isinstance(query_result, dict):
        return query_result.get("matches", [])
    matches = getattr(query_result, "matches", None)
    if matches is not None:
        return matches
    return []


def value_from_match(match: Any, key: str, default: Any = None) -> Any:
    if isinstance(match, dict):
        return match.get(key, default)
    return getattr(match, key, default)


def label_from_score(
    score: float,
    duplicate_threshold: float,
    related_threshold: float,
) -> str | None:
    if score >= duplicate_threshold:
        return "possible_duplicate"
    if score >= related_threshold:
        return "related_issue"
    return None


def find_duplicate_labels(
    records: list[dict[str, object]],
    namespace: str,
    api_key: str,
    index_host: str,
    top_k: int,
    duplicate_threshold: float,
    related_threshold: float,
) -> list[dict[str, object]]:
    index = get_pinecone_index(api_key=api_key, index_host=index_host)
    summaries = {str(record["_id"]): str(record.get("summary", "")) for record in records}
    seen_pairs: set[tuple[str, str]] = set()
    results: list[dict[str, object]] = []

    for record in records:
        record_id = str(record["_id"])
        query_result = index.query(
            namespace=namespace,
            id=record_id,
            top_k=top_k + 1,
            include_metadata=True,
            include_values=False,
        )
        for match in extract_matches(query_result):
            matched_id = str(value_from_match(match, "id", ""))
            if not matched_id or matched_id == record_id:
                continue
            pair_key = tuple(sorted((record_id, matched_id)))
            if pair_key in seen_pairs:
                continue

            score = float(value_from_match(match, "score", 0.0))
            label = label_from_score(
                score=score,
                duplicate_threshold=duplicate_threshold,
                related_threshold=related_threshold,
            )
            if not label:
                continue

            metadata = value_from_match(match, "metadata", {}) or {}
            matched_summary = ""
            if isinstance(metadata, dict):
                matched_summary = str(metadata.get("summary", ""))
            results.append(
                {
                    "source_id": record_id,
                    "target_id": matched_id,
                    "score": round(score, 6),
                    "label": label,
                    "source_summary": summaries.get(record_id, ""),
                    "target_summary": matched_summary,
                }
            )
            seen_pairs.add(pair_key)
    return results


def export_duplicate_labels(labels: list[dict[str, object]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "source_id",
        "target_id",
        "score",
        "label",
        "source_summary",
        "target_summary",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(labels)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert Jira CSV rows into Pinecone-ready records."
    )
    parser.add_argument("--csv", required=True, help="Path to the Jira CSV export.")
    parser.add_argument(
        "--show-columns",
        action="store_true",
        help="Print the CSV headers and exit.",
    )
    parser.add_argument(
        "--text-field",
        default="text",
        help="Field name used for Pinecone integrated embedding.",
    )
    parser.add_argument(
        "--fallback-prefix",
        default="jira-row",
        help="Prefix for generated IDs when a Jira key column is missing.",
    )
    parser.add_argument(
        "--namespace",
        default="__default__",
        help="Pinecone namespace for upsert operations.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=90,
        help="Number of records per Pinecone upsert batch. Keep this at 96 or lower for Pinecone integrated embedding.",
    )
    parser.add_argument(
        "--preview",
        type=int,
        default=3,
        help="How many converted records to print as a preview.",
    )
    parser.add_argument(
        "--column-map-json",
        help="Optional JSON file mapping agent field names to CSV headers.",
    )
    parser.add_argument(
        "--map",
        action="append",
        help="Override one field mapping, for example --map summary=Ticket Summary.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on the number of rows to process.",
    )
    parser.add_argument(
        "--export-jsonl",
        help="Optional path to save converted records as JSONL.",
    )
    parser.add_argument(
        "--upsert-pinecone",
        action="store_true",
        help="Send converted records directly to Pinecone.",
    )
    parser.add_argument(
        "--pinecone-api-key",
        default=os.getenv("PINECONE_API_KEY", ""),
        help="Pinecone API key. Defaults to PINECONE_API_KEY.",
    )
    parser.add_argument(
        "--pinecone-index-host",
        default=os.getenv("PINECONE_INDEX_HOST", ""),
        help="Pinecone index host. Defaults to PINECONE_INDEX_HOST.",
    )
    parser.add_argument(
        "--label-duplicates",
        action="store_true",
        help="Query Pinecone for similar records and export duplicate labels.",
    )
    parser.add_argument(
        "--duplicates-out",
        help="Optional CSV path for duplicate-label output.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="How many nearest neighbors to inspect per Jira issue.",
    )
    parser.add_argument(
        "--duplicate-threshold",
        type=float,
        default=0.92,
        help="Similarity score at or above this becomes possible_duplicate.",
    )
    parser.add_argument(
        "--related-threshold",
        type=float,
        default=0.82,
        help="Similarity score at or above this becomes related_issue.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    csv_path = Path(args.csv).expanduser().resolve()
    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}", file=sys.stderr)
        return 1

    headers = read_headers(csv_path)
    if args.show_columns:
        print("CSV headers:")
        for header in headers:
            print(f"- {header}")
        return 0

    try:
        column_overrides = load_column_overrides(
            headers=headers,
            mapping_json_path=args.column_map_json,
            mapping_pairs=args.map,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    mapping, records = iter_records(
        csv_path=csv_path,
        text_field=args.text_field,
        fallback_prefix=args.fallback_prefix,
        limit=args.limit,
        column_overrides=column_overrides,
    )

    print("Detected column mapping:")
    print(json.dumps(mapping.__dict__, indent=2))
    print(f"Prepared {len(records)} record(s) from {csv_path.name}")
    preview_records(records, args.text_field, args.preview)

    if args.export_jsonl:
        export_path = Path(args.export_jsonl).expanduser().resolve()
        export_jsonl(records, export_path)
        print(f"Wrote JSONL export to {export_path}")

    if args.upsert_pinecone:
        if not args.pinecone_api_key or not args.pinecone_index_host:
            print(
                "Pinecone credentials are required for --upsert-pinecone. "
                "Set PINECONE_API_KEY and PINECONE_INDEX_HOST or pass them directly.",
                file=sys.stderr,
            )
            return 1
        upsert_to_pinecone(
            records=records,
            namespace=args.namespace,
            batch_size=args.batch_size,
            api_key=args.pinecone_api_key,
            index_host=args.pinecone_index_host,
        )

    if args.label_duplicates:
        if not args.pinecone_api_key or not args.pinecone_index_host:
            print(
                "Pinecone credentials are required for --label-duplicates. "
                "Set PINECONE_API_KEY and PINECONE_INDEX_HOST or pass them directly.",
                file=sys.stderr,
            )
            return 1
        labels = find_duplicate_labels(
            records=records,
            namespace=args.namespace,
            api_key=args.pinecone_api_key,
            index_host=args.pinecone_index_host,
            top_k=args.top_k,
            duplicate_threshold=args.duplicate_threshold,
            related_threshold=args.related_threshold,
        )
        print(f"Found {len(labels)} labeled similarity pair(s)")
        if labels:
            print(json.dumps(labels[: min(5, len(labels))], indent=2))
        if args.duplicates_out:
            duplicates_path = Path(args.duplicates_out).expanduser().resolve()
            export_duplicate_labels(labels, duplicates_path)
            print(f"Wrote duplicate labels to {duplicates_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
