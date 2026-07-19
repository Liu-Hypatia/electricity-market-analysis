from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
DB_PATH = PROCESSED_DIR / "energy_market.db"
QUALITY_REPORT_PATH = PROCESSED_DIR / "data_quality_report.csv"

REGIONS = {
    "DE_LU": {"name": "Germany-Luxembourg", "timezone": "Europe/Berlin"},
    "FR": {"name": "France", "timezone": "Europe/Paris"},
}

GENERATION_TYPES = [
    "Solar",
    "Wind Onshore",
    "Wind Offshore",
    "Nuclear",
    "Natural Gas",
    "Coal",
    "Hydro",
    "Biomass",
]
