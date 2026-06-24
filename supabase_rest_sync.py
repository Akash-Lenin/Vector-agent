#!/usr/bin/env python3
"""Sync VOC rows to Supabase over the REST API."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_SCHEMA = "voc_dashboard"
DEFAULT_TABLE = "voc_tb_1"

TARGET_COLUMN_ALIASES = {
    "account_name": ["account name", "account_name"],
    "csm": ["csm"],
    "pm": ["pm"],
    "health": ["health"],
    "issue_feature_request": ["issue / feature request", "issue feature request", "issue_feature_request"],
    "acv": ["acv"],
    "renewal_date": ["renewal date", "renewal_date"],
    "type_bug_enhancement": ["type (bug/enhancement)", "type bug enhancement", "type_bug_enhancement"],
    "priority": ["priority"],
    "business_impact": ["business impact", "business_impact"],
    "support_ticket_number": ["support ticket #", "support ticket number", "support_ticket_number"],
    "jira_ticket_number": ["jira ticket #", "jira ticket number", "jira_ticket_number"],
    "status": ["status"],
    "next_steps": ["next steps", "next_steps"],
    "resolution_eta": ["resolution eta", "resolution_eta"],
    "customers_affected": ["customers affected", "customers_affected"],
    "notes_from_the_meeting": ["notes from the meeting", "notes_from_the_meeting"],
    "product_teams_feedback": ["product team's feedback", "product team feedback", "product_teams_feedback"],
    "product_discovery_needed": ["product discovery needed?", "product discovery needed", "product_discovery_needed"],
    "not_considering_this_for_the_next_6_months_reason": [
        "not considering this for the next 6 months [reason]",
        "not considering this for the next 6 months reason",
        "not_considering_this_for_the_next_6_months_reason",
    ],
    "current_status": ["current status", "current_status"],
}


def normalize_label(value: str) -> str:
    value = value.strip().lower()
    value = "".join(ch if ch.isalnum() else " " for ch in value)
    return " ".join(value.split())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync rows to Supabase over the REST API.")
    parser.add_argument("--supabase-url", default=os.getenv("SUPABASE_URL", ""), help="Supabase project URL.")
    parser.add_argument(
        "--supabase-key",
        default=os.getenv("SUPABASE_SERVICE_ROLE_KEY", os.getenv("SUPABASE_ANON_KEY", "")),
        help="Supabase API key. Prefer SUPABASE_SERVICE_ROLE_KEY for writes.",
    )
    parser.add_argument("--schema", default=DEFAULT_SCHEMA, help="Target schema.")
    parser.add_argument("--table", default=DEFAULT_TABLE, help="Target table.")
    parser.add_argument("--csv", help="Read rows from a CSV file.")
    parser.add_argument("--jsonl", help="Read rows from a JSONL file.")
    parser.add_argument(
        "--mode",
        choices=["insert", "upsert", "fetch"],
        default="insert",
        help="REST operation to run.",
    )
    parser.add_argument(
        "--on-conflict",
        default="jira_ticket_number",
        help="Unique column for upsert mode.",
    )
    parser.add_argument("--limit", type=int, default=20, help="Maximum rows to fetch or upload.")
    parser.add_argument(
        "--map",
        action="append",
        default=[],
        help="Map a source column to a Supabase column, for example --map 'JIRA Ticket #=jira_ticket_number'.",
    )
    parser.add_argument("--select", default="*", help="Select columns for fetch mode.")
    parser.add_argument(
        "--filter-json",
        help='Optional JSON object filter for fetch mode, for example \'{"status":"Open"}\'.',
    )
    return parser.parse_args()


def read_csv_rows(csv_path: Path) -> list[dict[str, Any]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise SystemExit("CSV file is missing a header row.")
        return [dict(row) for row in reader]


def read_jsonl_rows(jsonl_path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            raw = line.strip()
            if not raw:
                continue
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"Invalid JSON on line {line_number} of {jsonl_path}: {exc}") from exc
            if not isinstance(parsed, dict):
                raise SystemExit(f"JSONL line {line_number} must decode to an object.")
            rows.append(parsed)
    return rows


def load_rows(csv_path: str | None, jsonl_path: str | None) -> list[dict[str, Any]]:
    if bool(csv_path) == bool(jsonl_path):
        raise SystemExit("Pass exactly one of --csv or --jsonl.")
    if csv_path:
        return read_csv_rows(Path(csv_path).expanduser().resolve())
    return read_jsonl_rows(Path(jsonl_path).expanduser().resolve())


def parse_mapping(pairs: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"Invalid --map value '{pair}'. Use source=target.")
        source, target = pair.split("=", 1)
        source = normalize_label(source)
        target = target.strip()
        if not source or not target:
            raise SystemExit(f"Invalid --map value '{pair}'. Use source=target.")
        mapping[source] = target
    return mapping


def auto_target_column(source_header: str) -> str | None:
    normalized = normalize_label(source_header)
    for target, aliases in TARGET_COLUMN_ALIASES.items():
        if normalized == target:
            return target
        if normalized in {normalize_label(alias) for alias in aliases}:
            return target
    return None


def coerce_value(target_column: str, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        value = text
    if target_column == "acv":
        if isinstance(value, int):
            return value
        try:
            return int(str(value))
        except ValueError:
            return None
    return value


def map_rows(rows: list[dict[str, Any]], explicit_mapping: dict[str, str]) -> list[dict[str, Any]]:
    if not rows:
        return rows

    source_headers = list(rows[0].keys())
    resolved_columns: dict[str, str] = {}
    for header in source_headers:
        normalized = normalize_label(header)
        if normalized in explicit_mapping:
            resolved_columns[header] = explicit_mapping[normalized]
            continue
        auto = auto_target_column(header)
        if auto:
            resolved_columns[header] = auto

    mapped_rows: list[dict[str, Any]] = []
    for row in rows:
        mapped: dict[str, Any] = {}
        for source_key, target_key in resolved_columns.items():
            mapped[target_key] = coerce_value(target_key, row.get(source_key))
        for key, value in row.items():
            normalized = normalize_label(key)
            if normalized in explicit_mapping:
                mapped[explicit_mapping[normalized]] = coerce_value(
                    explicit_mapping[normalized], value
                )
        mapped_rows.append({k: v for k, v in mapped.items() if v is not None})
    return mapped_rows


def supabase_request(
    method: str,
    supabase_url: str,
    supabase_key: str,
    schema: str,
    table: str,
    *,
    params: dict[str, str] | None = None,
    body: Any = None,
    prefer: str | None = None,
) -> Any:
    base = supabase_url.rstrip("/") + f"/rest/v1/{table}"
    url = base
    if params:
        url += "?" + urllib.parse.urlencode(params)

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Accept": "application/json",
        "Accept-Profile": schema,
        "Content-Profile": schema,
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    if prefer:
        headers["Prefer"] = prefer

    request = urllib.request.Request(
        url=url,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request) as response:
            payload = response.read().decode("utf-8")
            return json.loads(payload) if payload else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(
            f"Supabase request failed with HTTP {exc.code} {exc.reason}:\n{detail}"
        ) from exc


def fetch_rows(
    supabase_url: str,
    supabase_key: str,
    schema: str,
    table: str,
    select: str,
    limit: int,
    filter_json: str | None,
) -> Any:
    params = {"select": select, "limit": str(limit)}
    if filter_json:
        try:
            filters = json.loads(filter_json)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid --filter-json: {exc}") from exc
        if not isinstance(filters, dict):
            raise SystemExit("--filter-json must decode to a JSON object.")
        for key, value in filters.items():
            params[key] = f"eq.{value}"
    return supabase_request(
        "GET",
        supabase_url,
        supabase_key,
        schema,
        table,
        params=params,
    )


def upload_rows(
    rows: list[dict[str, Any]],
    supabase_url: str,
    supabase_key: str,
    schema: str,
    table: str,
    mode: str,
    on_conflict: str,
    limit: int,
) -> Any:
    payload = rows[:limit] if limit > 0 else rows
    if not payload:
        print("No rows to upload.")
        return None

    prefer = "return=minimal"
    params: dict[str, str] | None = None
    if mode == "upsert":
        prefer = "resolution=merge-duplicates,return=minimal"
        params = {"on_conflict": on_conflict}

    return supabase_request(
        "POST",
        supabase_url,
        supabase_key,
        schema,
        table,
        params=params,
        body=payload,
        prefer=prefer,
    )


def main() -> int:
    args = parse_args()
    if not args.supabase_url or not args.supabase_key:
        print(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) are required.",
            file=sys.stderr,
        )
        return 1

    if args.mode == "fetch":
        result = fetch_rows(
            supabase_url=args.supabase_url,
            supabase_key=args.supabase_key,
            schema=args.schema,
            table=args.table,
            select=args.select,
            limit=args.limit,
            filter_json=args.filter_json,
        )
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0

    rows = load_rows(args.csv, args.jsonl)
    mapped_rows = map_rows(rows, parse_mapping(args.map))
    result = upload_rows(
        rows=mapped_rows,
        supabase_url=args.supabase_url,
        supabase_key=args.supabase_key,
        schema=args.schema,
        table=args.table,
        mode=args.mode,
        on_conflict=args.on_conflict,
        limit=args.limit,
    )
    if result is not None:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    print(f"Processed {min(len(mapped_rows), args.limit if args.limit > 0 else len(mapped_rows))} row(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
