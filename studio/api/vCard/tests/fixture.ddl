-- Empty SQLite tables for local service tests only. Use temporary databases.
CREATE TABLE vc_accounts (
    owner_id TEXT PRIMARY KEY, phone_lookup TEXT UNIQUE NOT NULL, created INTEGER NOT NULL
);
CREATE TABLE vc_cards (
    code TEXT PRIMARY KEY, channel TEXT NOT NULL, plan TEXT NOT NULL, years INTEGER NOT NULL,
    batch TEXT, key_mac TEXT UNIQUE, sale_ref TEXT UNIQUE, state TEXT NOT NULL,
    owner_id TEXT REFERENCES vc_accounts(owner_id), slug TEXT UNIQUE,
    draft TEXT, revision INTEGER NOT NULL DEFAULT 0, snapshot TEXT, published_revision INTEGER,
    first_publish INTEGER, expires INTEGER, created INTEGER NOT NULL,
    CHECK (channel IN ('web', 'stand') AND ((plan IN ('business', 'individual') AND years IN (1, 3)) OR (plan='connect' AND years=2) OR (plan='showcase' AND years=1))),
    CHECK ((channel = 'stand' AND state IN ('stock', 'sold', 'void') AND key_mac IS NOT NULL AND owner_id IS NULL)
           OR (state = 'claimed' AND key_mac IS NULL AND owner_id IS NOT NULL)),
    CHECK ((first_publish IS NULL AND snapshot IS NULL AND expires IS NULL)
           OR (state = 'claimed' AND first_publish IS NOT NULL AND expires > first_publish AND snapshot IS NOT NULL))
);
CREATE TABLE vc_sessions (
    sid TEXT PRIMARY KEY, owner_id TEXT REFERENCES vc_accounts(owner_id), expires INTEGER NOT NULL,
    claim_code TEXT, claim_mac TEXT, operation TEXT
);
CREATE TABLE vc_orders (
    receipt TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES vc_accounts(owner_id),
    code TEXT NOT NULL REFERENCES vc_cards(code), purpose TEXT NOT NULL, quote_json TEXT NOT NULL,
    approved INTEGER NOT NULL, CHECK (purpose IN ('alias', 'purchase'))
);
CREATE TABLE vc_limits (
    bucket TEXT PRIMARY KEY, ends INTEGER NOT NULL, hits INTEGER NOT NULL
);
CREATE TABLE vc_releases (
    code TEXT REFERENCES vc_cards(code) NOT NULL, revision INTEGER NOT NULL,
    snapshot TEXT NOT NULL, released INTEGER NOT NULL, PRIMARY KEY (code, revision)
);
CREATE TABLE vc_activity (
    code VARCHAR(6) PRIMARY KEY, opens BIGINT NOT NULL DEFAULT 0, calls BIGINT NOT NULL DEFAULT 0,
    saves BIGINT NOT NULL DEFAULT 0, composers BIGINT NOT NULL DEFAULT 0
);
CREATE TABLE vc_callbacks (
    ref VARCHAR(16) PRIMARY KEY, code VARCHAR(6) NOT NULL, created BIGINT NOT NULL, details TEXT NOT NULL
);
CREATE INDEX vc_callback_card ON vc_callbacks(code,created);
CREATE INDEX vc_callback_expiry ON vc_callbacks(created);
CREATE TABLE vc_terms_acceptance (
    receipt CHAR(64) PRIMARY KEY, scope VARCHAR(12) NOT NULL, revision CHAR(16) NOT NULL,
    lang CHAR(2) NOT NULL, accepted_at BIGINT NOT NULL, session_ref CHAR(64) NOT NULL
);
CREATE INDEX vc_terms_visit ON vc_terms_acceptance(session_ref,scope,revision);
CREATE INDEX vc_terms_expiry ON vc_terms_acceptance(accepted_at);
