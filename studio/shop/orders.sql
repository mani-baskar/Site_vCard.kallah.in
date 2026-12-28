CREATE TABLE IF NOT EXISTS vc_shop_orders (
    receipt CHAR(32) PRIMARY KEY,
    owner_id CHAR(32) NOT NULL,
    code CHAR(6),
    quote_json TEXT,
    delivery_box TEXT NOT NULL,
    approved BIGINT NOT NULL,
    FOREIGN KEY (owner_id) REFERENCES vc_accounts(owner_id),
    FOREIGN KEY (code) REFERENCES vc_cards(code),
    INDEX vc_shop_owner (owner_id, approved)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
