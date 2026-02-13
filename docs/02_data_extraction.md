# Data Extraction

## Overview

The extraction layer downloads the Brazilian E-Commerce (Olist) public dataset from Kaggle. This is the first step in the pipeline and produces the raw CSV files that feed into PySpark ingestion.

**Source file:** `scripts/download_dataset.py`

## How It Works

The `download_dataset()` function performs the following steps:

1. **Directory creation** -- Creates the `data/` directory if it does not exist.
2. **Idempotency check** -- Checks if all expected files already exist. If so, skips the download entirely.
3. **Kaggle authentication** -- Uses the Kaggle API client, which expects credentials at `~/.kaggle/kaggle.json`.
4. **Dataset download** -- Downloads and unzips the full Olist dataset into `data/raw/`.
5. **Verification** -- Confirms all 9 expected CSV files are present and prints their sizes.

## Expected Files

The script expects these 9 CSV files after download:

| File | Description | Approximate Rows |
|------|-------------|-----------------|
| `olist_orders_dataset.csv` | Order header records | ~100K |
| `olist_order_items_dataset.csv` | Line items per order | ~113K |
| `olist_order_payments_dataset.csv` | Payment records per order | ~104K |
| `olist_order_reviews_dataset.csv` | Customer reviews | ~100K |
| `olist_customers_dataset.csv` | Customer demographics | ~99K |
| `olist_products_dataset.csv` | Product catalog | ~33K |
| `olist_sellers_dataset.csv` | Seller information | ~3K |
| `olist_geolocation_dataset.csv` | Brazilian zip code coordinates | ~1M |
| `product_category_name_translation.csv` | Portuguese-to-English category names | ~71 |

## Prerequisites

- Python `kaggle` package installed (`pip install kaggle`)
- Kaggle API credentials configured at `~/.kaggle/kaggle.json`
  - Download from [kaggle.com/settings](https://www.kaggle.com/settings)

## Usage

```bash
# Via Makefile
make download

# Direct execution
python scripts/download_dataset.py
```

## Configuration

| Constant | Value | Description |
|----------|-------|-------------|
| `DATASET` | `olistbr/brazilian-ecommerce` | Kaggle dataset identifier |
| `DATA_DIR` | `data/` | Local download directory |
| `EXPECTED_FILES` | 9 CSV filenames | Completeness verification list |
