-- Additive only. Select the isolated VCard DEV database explicitly before applying.
CREATE TABLE IF NOT EXISTS vc_print_pending (
    ticket CHAR(32) PRIMARY KEY, deadline BIGINT NOT NULL, request_box MEDIUMTEXT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_print_templates (
    template_id CHAR(32) PRIMARY KEY, category VARCHAR(12) NOT NULL, name VARCHAR(90) NOT NULL,
    design_id VARCHAR(3) NOT NULL, base_path VARCHAR(220) NOT NULL, config_path VARCHAR(220) NOT NULL,
    preview_path VARCHAR(220) NOT NULL, revision INT NOT NULL, archived INT NOT NULL,
    updated BIGINT NOT NULL, change_id CHAR(36) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_print_batches (
    batch_id CHAR(32) PRIMARY KEY, template_id CHAR(32) NOT NULL, revision INT NOT NULL,
    config_path VARCHAR(220) NOT NULL, name VARCHAR(90) NOT NULL, category VARCHAR(12) NOT NULL,
    design_id VARCHAR(3) NOT NULL, mode VARCHAR(12) NOT NULL, quantity INT NOT NULL,
    receipt VARCHAR(32) NOT NULL, line_no INT NOT NULL, created BIGINT NOT NULL,
    print_cost BIGINT NOT NULL, print_paid BIGINT NOT NULL, job_mac CHAR(64) NOT NULL, job_box TEXT NOT NULL,
    change_id CHAR(36) NOT NULL UNIQUE, FOREIGN KEY (template_id) REFERENCES vc_print_templates(template_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_print_sales (
    sale_id CHAR(32) PRIMARY KEY, batch_id CHAR(32) NOT NULL, channel VARCHAR(16) NOT NULL,
    order_ref VARCHAR(90) NOT NULL, line_ref VARCHAR(120) NOT NULL UNIQUE, quantity INT NOT NULL,
    gross BIGINT NOT NULL, received BIGINT NOT NULL, fees BIGINT NOT NULL, delivery BIGINT NOT NULL,
    sale_box TEXT NOT NULL, created BIGINT NOT NULL, change_id CHAR(36) NOT NULL UNIQUE,
    FOREIGN KEY (batch_id) REFERENCES vc_print_batches(batch_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_print_items (
    batch_id CHAR(32) NOT NULL, seq INT NOT NULL, link_id VARCHAR(64) NOT NULL,
    code CHAR(6), was_stock INT NOT NULL, url_box TEXT NOT NULL, output_path VARCHAR(220) NOT NULL,
    state VARCHAR(16) NOT NULL, issue VARCHAR(50) NOT NULL, sale_id CHAR(32),
    PRIMARY KEY(batch_id, seq), UNIQUE (batch_id, link_id),
    FOREIGN KEY (batch_id) REFERENCES vc_print_batches(batch_id),
    FOREIGN KEY (sale_id) REFERENCES vc_print_sales(sale_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE IF NOT EXISTS vc_print_payments (
    payment_id CHAR(32) PRIMARY KEY, batch_id CHAR(32) NOT NULL, sale_id CHAR(32),
    amount BIGINT NOT NULL, created BIGINT NOT NULL, note_box TEXT NOT NULL,
    change_id CHAR(36) NOT NULL UNIQUE,
    FOREIGN KEY (batch_id) REFERENCES vc_print_batches(batch_id),
    FOREIGN KEY (sale_id) REFERENCES vc_print_sales(sale_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
