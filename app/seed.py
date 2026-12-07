"""Fictional seed data. Every account, item, price and subscription here is invented."""
from datetime import datetime, timezone

STOREFRONTS = [
    {"code": "IN", "name": "India", "currency": "INR"},
    {"code": "US", "name": "United States", "currency": "USD"},
]

ACCOUNT = {
    "id": "acct-priya",
    "display_name": "Priya (fictional student)",
    "storefront": "IN",
    "destination": "US",
    "currency": "INR",
    "balance_minor": 50000,  # ₹500.00 of redeemed store credit, in paise
}

# Cancelled (auto-renew off) but still inside its paid period on the demo clock.
SUBSCRIPTION = {
    "id": "sub-cloudbox",
    "account_id": "acct-priya",
    "name": "CloudBox 200 GB (fictional)",
    "auto_renew": False,
    "period_end": datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc),
}


def _item(id, storefront, price_minor, name, category, description, available=True):
    currency = "INR" if storefront == "IN" else "USD"
    return dict(id=id, storefront=storefront, currency=currency, price_minor=price_minor,
                name=name, category=category, description=description, available=available)


CATALOG = [
    # --- India storefront, prices in paise (₹299 = 29900) ---
    _item("in-photo-lumen", "IN", 29900, "Lumen Photo Editor", "Photography",
          "Retouch, crop and colour-grade photos with layers, curves and RAW support."),
    _item("in-maps-atlas", "IN", 20100, "Atlas Offline Maps", "Navigation",
          "Download city and trail maps and navigate turn-by-turn with no data connection."),
    _item("in-photo-filters", "IN", 9900, "Grain Film Filters", "Photography",
          "One-tap vintage film looks and light leaks for your camera roll."),
    _item("in-translate", "IN", 24900, "Lingo Offline Translator", "Travel",
          "Translate menus and signs with the camera; works without a network."),
    _item("in-guitar", "IN", 34900, "Fretboard Guitar Lessons", "Music",
          "Learn guitar chords and songs with a built-in tuner and slow-down practice mode."),
    _item("in-fishing", "IN", 14900, "Pocket Fishing Simulator", "Games",
          "Relaxing arcade fishing game with 40 lakes and legendary catches."),
    _item("in-budget", "IN", 19900, "Ledger Budget Planner", "Finance",
          "Track spending, split expenses with roommates and plan monthly budgets."),
    _item("in-focus", "IN", 12900, "Deep Focus Timer", "Productivity",
          "Pomodoro timer with website blocking and daily focus stats."),
    _item("in-sleep", "IN", 8900, "Drift Sleep Sounds", "Health",
          "Rain, fan and white-noise mixes to fall asleep faster."),
    _item("in-recipes", "IN", 17900, "Tadka Recipe Book", "Food",
          "Step-by-step Indian home cooking recipes with pantry-based search."),
    _item("in-workout", "IN", 25900, "Rep Count Workouts", "Fitness",
          "Bodyweight workouts with rep counting and progress charts; no gym needed."),
    _item("in-pdf", "IN", 39900, "Marginalia PDF Annotator", "Productivity",
          "Mark up PDFs and lecture slides with handwriting, highlights and text search."),
    _item("in-chess", "IN", 15900, "Gambit Chess Puzzles", "Games",
          "Daily tactics puzzles and endgame drills rated by difficulty."),
    _item("in-weather", "IN", 9900, "Nimbus Weather Radar", "Weather",
          "Hourly forecasts and live rain radar for your saved locations."),
    _item("in-stars", "IN", 21900, "Orbit Star Chart", "Education",
          "Point your phone at the sky to identify stars, planets and satellites."),
    _item("in-metro", "IN", 11900, "Metro Transit Planner", "Navigation",
          "Subway and bus route planning with downloadable timetables for offline use."),
    _item("in-video", "IN", 44900, "Cutline Video Editor", "Video",
          "Trim, caption and colour-correct short videos for social posts."),
    _item("in-flashcards", "IN", 14900, "Recall Flashcards", "Education",
          "Spaced-repetition flashcards for exams, with image and audio cards."),
    _item("in-journal", "IN", 16900, "Inkwell Journal", "Lifestyle",
          "Private daily journal with mood tracking and photo entries."),
    _item("in-film", "IN", 12000, "Film: Monsoon Express", "Movies",
          "Feature-length comedy film; buy once and watch any time."),
    _item("in-album", "IN", 14000, "Album: Late Night Raga", "Music",
          "Full studio album, twelve tracks of contemporary raga fusion."),
    _item("in-cycling", "IN", 18900, "Cadence Cycling Tracker", "Fitness",
          "GPS ride logging with elevation profiles and segment comparison."),
    _item("in-noise", "IN", 7900, "Decibel Sound Meter", "Utilities",
          "Measure ambient noise levels with calibration presets."),
    _item("in-daw", "IN", 89900, "Studio Pro Audio Workstation", "Music",
          "Multitrack recording and mixing with virtual instruments."),
    _item("in-scanner", "IN", 9900, "Legacy Scanner", "Utilities",
          "Document scanner. No longer sold.", available=False),
    # --- US storefront, prices in cents. Same titles, different storefront: not purchasable with INR credit ---
    _item("us-photo-lumen", "US", 399, "Lumen Photo Editor", "Photography",
          "Retouch, crop and colour-grade photos with layers, curves and RAW support."),
    _item("us-maps-atlas", "US", 249, "Atlas Offline Maps", "Navigation",
          "Download city and trail maps and navigate turn-by-turn with no data connection."),
    _item("us-hiking", "US", 499, "Trailmark Hiking Guides", "Travel",
          "Offline trail maps and guides for US national parks."),
]


def load(conn):
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO storefronts (code, name, currency) VALUES (%(code)s, %(name)s, %(currency)s)", STOREFRONTS)
        cur.execute("INSERT INTO accounts (id, display_name, storefront, destination, currency, balance_minor) "
                    "VALUES (%(id)s, %(display_name)s, %(storefront)s, %(destination)s, %(currency)s, %(balance_minor)s)", ACCOUNT)
        cur.execute("INSERT INTO subscriptions (id, account_id, name, auto_renew, period_end) "
                    "VALUES (%(id)s, %(account_id)s, %(name)s, %(auto_renew)s, %(period_end)s)", SUBSCRIPTION)
        cur.executemany("INSERT INTO items (id, storefront, currency, price_minor, name, category, description, available) "
                        "VALUES (%(id)s, %(storefront)s, %(currency)s, %(price_minor)s, %(name)s, %(category)s, %(description)s, %(available)s)", CATALOG)
