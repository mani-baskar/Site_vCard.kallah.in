-- Additive. Select the same VCard DEV database as orders.sql.
CREATE TABLE IF NOT EXISTS vc_shop_products (
    sku VARCHAR(40) PRIMARY KEY,
    record_json TEXT NOT NULL,
    revision INTEGER NOT NULL,
    change_id CHAR(36) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_shop_dispatch (
    receipt CHAR(32) PRIMARY KEY,
    state VARCHAR(12) NOT NULL,
    courier VARCHAR(64) NOT NULL,
    tracking VARCHAR(64) NOT NULL,
    shipped BIGINT,
    updated BIGINT NOT NULL,
    revision INTEGER NOT NULL,
    change_id CHAR(36) NOT NULL,
    FOREIGN KEY (receipt) REFERENCES vc_shop_orders(receipt)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_order_contacts (
    owner_id CHAR(32) PRIMARY KEY,
    mobile_box TEXT NOT NULL,
    FOREIGN KEY (owner_id) REFERENCES vc_accounts(owner_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
