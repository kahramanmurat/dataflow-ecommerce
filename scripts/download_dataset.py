"""Download the Brazilian E-Commerce (Olist) dataset from Kaggle."""

import os
import sys
import zipfile
from pathlib import Path

try:
    from kaggle.api.kaggle_api_extended import KaggleApi
except ImportError:
    print("kaggle package not installed. Run: pip install kaggle")
    sys.exit(1)


DATASET = "olistbr/brazilian-ecommerce"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

EXPECTED_FILES = [
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]


def download_dataset():
    """Download and extract the Olist dataset."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    existing = [f.name for f in DATA_DIR.glob("*.csv")]
    if all(f in existing for f in EXPECTED_FILES):
        print(f"Dataset already exists in {DATA_DIR}. Skipping download.")
        return

    print(f"Downloading {DATASET} from Kaggle...")
    api = KaggleApi()
    api.authenticate()

    api.dataset_download_files(DATASET, path=str(DATA_DIR), unzip=True)

    # Verify all expected files exist
    missing = [f for f in EXPECTED_FILES if not (DATA_DIR / f).exists()]
    if missing:
        print(f"WARNING: Missing files after download: {missing}")
        sys.exit(1)

    print(f"Dataset downloaded successfully to {DATA_DIR}")
    print(f"Files: {len(list(DATA_DIR.glob('*.csv')))} CSV files")

    # Print file sizes
    for f in sorted(DATA_DIR.glob("*.csv")):
        size_mb = f.stat().st_size / (1024 * 1024)
        print(f"  {f.name}: {size_mb:.2f} MB")


if __name__ == "__main__":
    download_dataset()
