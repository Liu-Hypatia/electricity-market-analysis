"""One-command project builder."""
from __future__ import annotations

from .config import DB_PATH
from .data_pipeline import clean_all
from .database import build_database, query_df
from .generate_demo_data import generate


def main() -> None:
    counts = generate()
    cleaned = clean_all()
    build_database(cleaned)
    table_counts = query_df(
        """
        SELECT 'day_ahead_price' table_name, COUNT(*) row_count FROM day_ahead_price
        UNION ALL SELECT 'load_actual', COUNT(*) FROM load_actual
        UNION ALL SELECT 'load_forecast', COUNT(*) FROM load_forecast
        UNION ALL SELECT 'generation', COUNT(*) FROM generation
        """
    )
    print("Raw demo data generated and cleaned.")
    print(f"Database: {DB_PATH}")
    print(table_counts.to_string(index=False))
    print(f"Total cleaned fact rows: {int(table_counts.row_count.sum()):,}")
    print(f"Injected quality issue events: {counts['quality_issues']:,}")


if __name__ == "__main__":
    main()
