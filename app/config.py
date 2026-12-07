"""All tunables in one place so an interviewer can see every knob."""
import os
from datetime import datetime, timezone

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://postgres@127.0.0.1:5433/storefront_switch"
)

# Fixed demo clock: the walkthrough gives the same answer next month.
DEMO_NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)

ACCOUNT_ID = "acct-priya"

# Cosine similarity below this never enters a basket, however well the price fits.
RELEVANCE_THRESHOLD = 0.30
MAX_BUNDLE_ITEMS = 3

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SUPPORT_URL = "https://support.apple.com/en-us/118283"
