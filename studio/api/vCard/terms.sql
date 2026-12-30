-- Add only in the dedicated VCard DEV database. No phone, payment or IP.
CREATE TABLE IF NOT EXISTS vc_terms_acceptance (
    receipt CHAR(64) PRIMARY KEY,
    scope VARCHAR(12) NOT NULL,
    revision CHAR(16) NOT NULL,
    lang CHAR(2) NOT NULL,
    accepted_at BIGINT NOT NULL,
    session_ref CHAR(64) NOT NULL,
    INDEX vc_terms_visit (session_ref,scope,revision),
    INDEX vc_terms_expiry (accepted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
