-- Money is stored in integer minor units (paise / cents). Never floats.
DROP TABLE IF EXISTS purchase_lines, purchases, subscriptions, items, accounts, storefronts CASCADE;

CREATE TABLE storefronts (
  code      TEXT PRIMARY KEY,          -- 'IN', 'US'
  name      TEXT NOT NULL,
  currency  TEXT NOT NULL              -- 'INR', 'USD'
);

CREATE TABLE accounts (
  id            TEXT PRIMARY KEY,
  display_name  TEXT NOT NULL,
  storefront    TEXT NOT NULL REFERENCES storefronts(code),
  destination   TEXT NOT NULL REFERENCES storefronts(code),
  currency      TEXT NOT NULL,
  balance_minor BIGINT NOT NULL CHECK (balance_minor >= 0)
);

CREATE TABLE items (
  id          TEXT PRIMARY KEY,
  storefront  TEXT NOT NULL REFERENCES storefronts(code),
  currency    TEXT NOT NULL,
  price_minor BIGINT NOT NULL CHECK (price_minor > 0),
  name        TEXT NOT NULL,
  category    TEXT NOT NULL,
  description TEXT NOT NULL,
  available   BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE subscriptions (
  id          TEXT PRIMARY KEY,
  account_id  TEXT NOT NULL REFERENCES accounts(id),
  name        TEXT NOT NULL,
  auto_renew  BOOLEAN NOT NULL,
  period_end  TIMESTAMPTZ NOT NULL
);

CREATE TABLE purchases (
  id                  BIGSERIAL PRIMARY KEY,
  account_id          TEXT NOT NULL REFERENCES accounts(id),
  idempotency_key     TEXT NOT NULL UNIQUE,   -- backstop; the row lock does the real work
  request_hash        TEXT NOT NULL,
  currency            TEXT NOT NULL,
  total_minor         BIGINT NOT NULL,
  balance_after_minor BIGINT NOT NULL,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE purchase_lines (
  purchase_id BIGINT NOT NULL REFERENCES purchases(id),
  item_id     TEXT NOT NULL REFERENCES items(id),
  price_minor BIGINT NOT NULL,
  PRIMARY KEY (purchase_id, item_id)
);
