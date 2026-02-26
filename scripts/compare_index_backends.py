#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import Counter

from morb_fetch.config import Settings
from morb_fetch.examples.database import Database


def _norm(value: object) -> str:
    if value is None:
        return ""
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare CSV and SPARQL index backends for morb-fetch."
    )
    parser.add_argument(
        "--show-diffs",
        type=int,
        default=3,
        help="Show up to N example IDs with differing values (default: 3).",
    )
    args = parser.parse_args()

    csv_db = Database(Settings(index_source="csv"))
    sparql_db = Database(Settings(index_source="sparql"))

    csv_df = csv_db.data
    sparql_df = sparql_db.data

    print(f"csv_rows={csv_df.height}")
    print(f"sparql_rows={sparql_df.height}")
    print(f"csv_cols={csv_df.width}")
    print(f"sparql_cols={sparql_df.width}")

    csv_cols = csv_df.columns
    sparql_cols = sparql_df.columns
    print(f"columns_equal={csv_cols == sparql_cols}")
    if csv_cols != sparql_cols:
        print(f"csv_only_cols={sorted(set(csv_cols) - set(sparql_cols))}")
        print(f"sparql_only_cols={sorted(set(sparql_cols) - set(csv_cols))}")

    csv_ids = set(csv_df["id"].to_list())
    sparql_ids = set(sparql_df["id"].to_list())

    print(f"ids_csv={len(csv_ids)}")
    print(f"ids_sparql={len(sparql_ids)}")
    print(f"ids_common={len(csv_ids & sparql_ids)}")
    print(f"ids_only_csv={len(csv_ids - sparql_ids)}")
    print(f"ids_only_sparql={len(sparql_ids - csv_ids)}")

    if csv_ids - sparql_ids:
        print(f"sample_only_csv={sorted(csv_ids - sparql_ids)[:10]}")
    if sparql_ids - csv_ids:
        print(f"sample_only_sparql={sorted(sparql_ids - csv_ids)[:10]}")

    csv_map = {row["id"]: row for row in csv_df.to_dicts()}
    sparql_map = {row["id"]: row for row in sparql_df.to_dicts()}

    mismatch_counter: Counter[str] = Counter()
    rows_with_any_difference = 0
    detailed_diffs: list[tuple[str, list[tuple[str, str, str]]]] = []

    for benchmark_id in sorted(csv_ids):
        if benchmark_id not in sparql_map:
            rows_with_any_difference += 1
            mismatch_counter["<missing_row_in_sparql>"] += 1
            if len(detailed_diffs) < args.show_diffs:
                detailed_diffs.append((benchmark_id, [("<missing_row_in_sparql>", "", "")]))
            continue

        csv_row = csv_map[benchmark_id]
        sparql_row = sparql_map[benchmark_id]
        row_diffs: list[tuple[str, str, str]] = []

        for col in csv_cols:
            csv_value = _norm(csv_row.get(col))
            sparql_value = _norm(sparql_row.get(col))
            if csv_value != sparql_value:
                mismatch_counter[col] += 1
                row_diffs.append((col, csv_value, sparql_value))

        if row_diffs:
            rows_with_any_difference += 1
            if len(detailed_diffs) < args.show_diffs:
                detailed_diffs.append((benchmark_id, row_diffs))

    print(f"csv_rows_with_any_difference={rows_with_any_difference}")

    if mismatch_counter:
        print("top_mismatch_columns=")
        for col, count in mismatch_counter.most_common(15):
            print(f"  {col}: {count}")

    for benchmark_id, row_diffs in detailed_diffs:
        print(f"example_diff_id={benchmark_id}")
        for col, csv_value, sparql_value in row_diffs[:8]:
            print(f"  {col}: csv={csv_value!r} sparql={sparql_value!r}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
