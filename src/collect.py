import time
from pathlib import Path
import pandas as pd
from google_play_scraper import Sort, reviews

# Get project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Create data/raw directory
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Output file
OUTPUT_FILE = RAW_DIR / "raw_reviews.csv"
# App name -> Play Store package id (the part after "id=" in the app URL).
# Verify each id by opening the app's Play Store page. Edit freely.
APPS = {
    "Swiggy": "in.swiggy.android",
    "Zomato": "com.application.zomato",
    "Paytm": "net.one97.paytm",
    "PhonePe": "com.phonepe.app",
    "Flipkart": "com.flipkart.android",
    "Blinkit": "com.grofers.customerapp",
}

REVIEWS_PER_APP = 10000 #target per app
BATCH_SIZE = 500           # reviews fetched per request
LANG = "en"
COUNTRY = "in"
SORT = Sort.NEWEST
SLEEP_SECONDS = 1.5        # pause between requests, be polite to the server
KEEP_COLUMNS = ["reviewId", "content", "score", "thumbsUpCount", "at", "appVersion"]
# ----------------------------------------------------------------------


def fetch_app_reviews(app_name: str, package_id: str, target: int) -> pd.DataFrame:
    """Fetch up to `target` reviews for one app, in batches."""
    collected = []
    token = None

    while len(collected) < target:
        n = min(BATCH_SIZE, target - len(collected))
        try:
            batch, token = reviews(
                package_id,
                lang=LANG,
                country=COUNTRY,
                sort=SORT,
                count=n,
                continuation_token=token,
            )
        except Exception as exc:  # network error, wrong package id, etc.
            print(f"  [!] {app_name}: stopped early ({exc})")
            break

        if not batch:
            break

        collected.extend(batch)
        print(f"  {app_name}: {len(collected)} reviews")

        if token is None:      # no more pages
            break
        time.sleep(SLEEP_SECONDS)

    if not collected:
        return pd.DataFrame(columns=KEEP_COLUMNS + ["app_name", "package_id"])

    df = pd.DataFrame(collected)
    df = df.reindex(columns=KEEP_COLUMNS)   # note: reviewer names are not kept
    df["app_name"] = app_name
    df["package_id"] = package_id
    return df


def collect_all() -> pd.DataFrame:
    """Scrape every app in APPS and combine the results."""
    frames = []
    for app_name, package_id in APPS.items():
        print(f"Scraping {app_name} ({package_id})")
        frames.append(fetch_app_reviews(app_name, package_id, REVIEWS_PER_APP))
    return pd.concat(frames, ignore_index=True)


def save(df: pd.DataFrame, path: Path) -> None:
    """Drop duplicates and write to CSV."""
    before = len(df)
    df = df.drop_duplicates(subset="reviewId").reset_index(drop=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"\nSaved {len(df)} reviews ({before - len(df)} duplicates removed)")
    print(f"File: {path}")


def main() -> None:
    df = collect_all()
    if df.empty:
        print("No reviews collected. Check your internet connection and package ids.")
        return
    save(df, OUTPUT_FILE)


if __name__ == "__main__":
    main()