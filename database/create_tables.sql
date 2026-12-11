-- ============================================================================
-- Module 3: Data Warehousing - Star Schema DDL
-- Database: ecommerce_dw
-- Keeps raw staging tables, dimension tables, fact tables, and mined rules
-- ============================================================================

USE ecommerce_dw;

-- ----------------------------------------------------------------------------
-- 1. Staging / Raw Tables
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS raw_clicks (
    raw_click_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id   BIGINT NOT NULL,
    event_ts     DATETIME NOT NULL,
    item_id      BIGINT NOT NULL,
    category     VARCHAR(64) DEFAULT '0',
    INDEX idx_raw_clicks_session (session_id),
    INDEX idx_raw_clicks_item (item_id)
);

CREATE TABLE IF NOT EXISTS raw_buys (
    raw_buy_id   BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id   BIGINT NOT NULL,
    event_ts     DATETIME NOT NULL,
    item_id      BIGINT NOT NULL,
    price        DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    quantity     INT NOT NULL DEFAULT 1,
    INDEX idx_raw_buys_session (session_id),
    INDEX idx_raw_buys_item (item_id)
);

-- ----------------------------------------------------------------------------
-- 2. Dimension Tables
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_session (
    session_key      INT AUTO_INCREMENT PRIMARY KEY,
    session_id       BIGINT NOT NULL UNIQUE,
    first_seen       DATETIME NOT NULL,
    last_seen        DATETIME NOT NULL,
    duration_seconds INT NOT NULL DEFAULT 0,
    total_clicks     INT NOT NULL DEFAULT 0,
    total_buys       INT NOT NULL DEFAULT 0,
    has_purchase     TINYINT(1) NOT NULL DEFAULT 0,
    engagement_tier  VARCHAR(32) NOT NULL DEFAULT 'Not Engaged',
    INDEX idx_dim_session_id (session_id)
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key      INT AUTO_INCREMENT PRIMARY KEY,
    item_id          BIGINT NOT NULL UNIQUE,
    product_name     VARCHAR(160) NOT NULL DEFAULT 'Catalog Item',
    category         VARCHAR(64) NOT NULL DEFAULT '0',
    category_label   VARCHAR(100) NOT NULL DEFAULT 'General',
    avg_price        DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    total_views      INT NOT NULL DEFAULT 0,
    total_purchases  INT NOT NULL DEFAULT 0,
    INDEX idx_dim_product_item (item_id),
    INDEX idx_dim_product_cat (category)
);

CREATE TABLE IF NOT EXISTS dim_time (
    time_key     INT AUTO_INCREMENT PRIMARY KEY,
    full_date    DATE NOT NULL UNIQUE,
    year         INT NOT NULL,
    quarter      INT NOT NULL,
    month        INT NOT NULL,
    month_name   VARCHAR(16) NOT NULL,
    day          INT NOT NULL,
    day_of_week  VARCHAR(16) NOT NULL,
    is_weekend   TINYINT(1) NOT NULL DEFAULT 0,
    INDEX idx_dim_time_ym (year, month)
);

CREATE TABLE IF NOT EXISTS dim_event (
    event_key         INT AUTO_INCREMENT PRIMARY KEY,
    event_type        VARCHAR(32) NOT NULL UNIQUE,
    event_description VARCHAR(128) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 3. Fact Tables
--    FACT_CLICKSTREAM: one row per recorded click/purchase interaction
--    FACT_TRANSACTION: one row per purchased item within a session
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_clickstream (
    click_id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_key    INT NOT NULL,
    product_key    INT NOT NULL,
    time_key       INT NOT NULL,
    event_key      INT NOT NULL,
    session_id     BIGINT NOT NULL,
    transaction_id VARCHAR(64) NULL,
    event_ts       DATETIME NOT NULL,
    event_hour     TINYINT NOT NULL,
    event_count    INT NOT NULL DEFAULT 1,
    CONSTRAINT fk_fc_session FOREIGN KEY (session_key) REFERENCES dim_session(session_key),
    CONSTRAINT fk_fc_product FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
    CONSTRAINT fk_fc_time    FOREIGN KEY (time_key)    REFERENCES dim_time(time_key),
    CONSTRAINT fk_fc_event   FOREIGN KEY (event_key)   REFERENCES dim_event(event_key),
    INDEX idx_fc_time (time_key),
    INDEX idx_fc_product (product_key),
    INDEX idx_fc_session (session_key)
);

CREATE TABLE IF NOT EXISTS fact_transaction (
    transaction_line_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_key         INT NOT NULL,
    product_key         INT NOT NULL,
    time_key            INT NOT NULL,
    session_id          BIGINT NOT NULL,
    event_ts            DATETIME NOT NULL,
    price               DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    quantity            INT NOT NULL DEFAULT 1,
    total_amount        DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_ft_session FOREIGN KEY (session_key) REFERENCES dim_session(session_key),
    CONSTRAINT fk_ft_product FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
    CONSTRAINT fk_ft_time    FOREIGN KEY (time_key)    REFERENCES dim_time(time_key),
    INDEX idx_ft_time (time_key),
    INDEX idx_ft_product (product_key),
    INDEX idx_ft_session (session_key)
);

-- ----------------------------------------------------------------------------
-- 4. Data Mining Output Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS association_rules (
    rule_id             INT AUTO_INCREMENT PRIMARY KEY,
    antecedents         VARCHAR(255) NOT NULL,
    consequents         VARCHAR(255) NOT NULL,
    antecedent_support  DECIMAL(10, 6) NOT NULL,
    consequent_support  DECIMAL(10, 6) NOT NULL,
    support             DECIMAL(10, 6) NOT NULL,
    confidence          DECIMAL(10, 6) NOT NULL,
    lift                DECIMAL(10, 6) NOT NULL,
    leverage            DECIMAL(10, 6) NOT NULL,
    conviction          DECIMAL(10, 6) NULL,
    INDEX idx_rules_ant (antecedents),
    INDEX idx_rules_conf (confidence)
);
