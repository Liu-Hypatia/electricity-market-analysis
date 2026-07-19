from pathlib import Path

import pandas as pd

from src.config import DB_PATH, QUALITY_REPORT_PATH
from src.database import query_df


def test_database_exists():
    assert DB_PATH.exists()


def test_expected_row_counts():
    counts = query_df(
        """
        SELECT 'price' AS name, COUNT(*) AS n FROM day_ahead_price
        UNION ALL SELECT 'load', COUNT(*) FROM load_actual
        UNION ALL SELECT 'forecast', COUNT(*) FROM load_forecast
        UNION ALL SELECT 'generation', COUNT(*) FROM generation
        """
    )
    assert counts["n"].sum() == 95_568
    assert set(counts["n"]) == {8_688, 69_504}


def test_no_null_fact_values():
    result = query_df(
        """
        SELECT
          (SELECT COUNT(*) FROM day_ahead_price WHERE day_ahead_price_eur_mwh IS NULL) +
          (SELECT COUNT(*) FROM load_actual WHERE actual_load_mw IS NULL) +
          (SELECT COUNT(*) FROM load_forecast WHERE forecast_load_mw IS NULL) +
          (SELECT COUNT(*) FROM generation WHERE generation_mw IS NULL) AS null_count
        """
    )
    assert int(result.loc[0, "null_count"]) == 0


def test_quality_report_documents_issues():
    report = pd.read_csv(QUALITY_REPORT_PATH)
    assert report["count"].sum() >= 1_000
    assert {"missing", "duplicate", "outlier"}.issubset(set(report["issue_type"]))
