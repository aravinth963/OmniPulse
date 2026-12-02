"""Application constants, schema definitions, and configuration values."""

from pathlib import Path

APP_TITLE = "OmniPulse"
APP_SUBTITLE = "Intelligent Enterprise Data Integration & Optimization Platform"
APP_VERSION = "1.0.0"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOCAL_BASELINE_PATH = DATA_DIR / "Online_Retail.xlsx"

UCI_DATASET_PAGE = "https://archive.ics.uci.edu/dataset/352/online+retail"
UCI_DIRECT_XLSX_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx"
)
UCI_DOI = "https://doi.org/10.24432/C5BW33"
UCI_LICENSE = "CC BY 4.0"
UCI_CITATION = "Daqing Chen (2015), Online Retail Dataset, UCI Machine Learning Repository."

REQUIRED_COLUMNS: list[str] = [
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
]

DEDUP_COMPOSITE_KEY: list[str] = [
    "InvoiceNo",
    "StockCode",
    "InvoiceDate",
    "Quantity",
    "UnitPrice",
]

CURRENCY_SYMBOL = "£"
CURRENCY_CODE = "GBP"

MAX_UPLOAD_MB = 50
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
PREVIEW_ROW_LIMIT = 200
TABLE_ROW_LIMIT = 500

ANOMALY_MIN_DAYS = 14
ANOMALY_WINDOW_DAYS = 14
ANOMALY_Z_THRESHOLD = 3.0

# Rule-based recommendation thresholds
RETURN_RATIO_HIGH_THRESHOLD = 0.08  # 8% of positive sales
MISSING_CUSTOMER_HIGH_THRESHOLD = 0.15  # 15% of transaction lines
TOP_PRODUCT_CONCENTRATION_THRESHOLD = 0.25  # 25% of positive sales in top 5 products
TOP_COUNTRY_CONCENTRATION_THRESHOLD = 0.80  # 80% of net sales in top country
MOM_DECLINE_THRESHOLD = -0.10  # -10% month-over-month net sales drop

# Session state keys
SS_UPLOADED_VALID_DF = "uploaded_valid_df"
SS_UPLOADED_REJECTED_DF = "uploaded_rejected_df"
SS_UPLOADED_FINGERPRINT = "uploaded_fingerprint"
SS_UPLOAD_NAME = "upload_name"
SS_UPLOAD_SUMMARY = "upload_validation_summary"
SS_UPLOAD_ADDED_AT = "upload_added_at"
SS_DATE_RANGE = "filter_date_range"
SS_COUNTRIES = "filter_countries"
SS_INCLUDE_HISTORICAL = "data_mode_label"
