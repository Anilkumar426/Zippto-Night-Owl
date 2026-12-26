-- Zippto Night Owl SQLite Analytics Schema
-- Database: data/processed/zippto_analytics.db
-- Strictly built from verified cleaned datasets in data/processed/

PRAGMA foreign_keys = ON;

-- Drop dependent tables first for clean, reproducible rebuilds
DROP TABLE IF EXISTS refunds;
DROP TABLE IF EXISTS orders_cancelled;
DROP TABLE IF EXISTS orders_delivered;
DROP TABLE IF EXISTS store_night_calendar;
DROP TABLE IF EXISTS experiment_assignment;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS riders;
DROP TABLE IF EXISTS stores;
DROP TABLE IF EXISTS cost_rider_by_hour;
DROP TABLE IF EXISTS cost_parameters;
DROP TABLE IF EXISTS cleaning_audit_summary;
DROP TABLE IF EXISTS duplicate_audit_matrix;

CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    signup_date TEXT NOT NULL
);

CREATE TABLE experiment_assignment (
    customer_id TEXT PRIMARY KEY,
    experiment_group TEXT NOT NULL CHECK (experiment_group IN ('control', 'free_delivery')),
    assigned_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE riders (
    rider_id TEXT PRIMARY KEY,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'))
);

CREATE TABLE stores (
    store_id TEXT PRIMARY KEY,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    night_enabled INTEGER NOT NULL CHECK (night_enabled IN (0, 1))
);

CREATE TABLE cost_rider_by_hour (
    hour INTEGER PRIMARY KEY CHECK (hour BETWEEN 0 AND 23),
    rider_cost_per_order REAL NOT NULL CHECK (rider_cost_per_order >= 0)
);

CREATE TABLE cost_parameters (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    gross_margin_on_goods REAL NOT NULL,
    packaging_cost_per_order REAL NOT NULL,
    night_store_cost_per_store_per_night_inr REAL NOT NULL,
    notes TEXT
);

CREATE TABLE orders_delivered (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    rider_id TEXT NOT NULL,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    created_at_ist TEXT NOT NULL,
    order_date_ist TEXT NOT NULL,
    order_hour_ist INTEGER NOT NULL CHECK (order_hour_ist BETWEEN 0 AND 23),
    source_system TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status = 'DELIVERED'),
    gmv REAL NOT NULL CHECK (gmv > 0),
    discount REAL NOT NULL CHECK (discount >= 0),
    delivery_fee REAL NOT NULL CHECK (delivery_fee >= 0),
    promo_code TEXT,
    promised_minutes INTEGER NOT NULL,
    delivered_minutes REAL NOT NULL,
    is_test INTEGER NOT NULL CHECK (is_test = 0),
    is_raw_utc INTEGER NOT NULL CHECK (is_raw_utc IN (0, 1)),
    is_night INTEGER NOT NULL CHECK (is_night IN (0, 1)),
    day_part TEXT NOT NULL CHECK (day_part IN ('night', 'day')),
    is_since_launch INTEGER NOT NULL CHECK (is_since_launch IN (0, 1)),
    is_on_time INTEGER NOT NULL CHECK (is_on_time IN (0, 1)),
    rider_cost_per_order REAL NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    FOREIGN KEY (store_id) REFERENCES stores (store_id),
    FOREIGN KEY (rider_id) REFERENCES riders (rider_id),
    FOREIGN KEY (order_hour_ist) REFERENCES cost_rider_by_hour (hour)
);

CREATE TABLE orders_cancelled (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    rider_id TEXT NOT NULL,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    created_at_ist TEXT NOT NULL,
    order_date_ist TEXT NOT NULL,
    order_hour_ist INTEGER NOT NULL CHECK (order_hour_ist BETWEEN 0 AND 23),
    source_system TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status = 'CANCELLED'),
    gmv REAL NOT NULL,
    discount REAL NOT NULL,
    delivery_fee REAL NOT NULL,
    promo_code TEXT,
    promised_minutes INTEGER NOT NULL,
    is_test INTEGER NOT NULL CHECK (is_test = 0),
    is_raw_utc INTEGER NOT NULL CHECK (is_raw_utc IN (0, 1)),
    is_night INTEGER NOT NULL CHECK (is_night IN (0, 1)),
    is_since_launch INTEGER NOT NULL CHECK (is_since_launch IN (0, 1)),
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    FOREIGN KEY (store_id) REFERENCES stores (store_id),
    FOREIGN KEY (rider_id) REFERENCES riders (rider_id)
);

CREATE TABLE refunds (
    order_id TEXT PRIMARY KEY,
    parent_order_id TEXT NOT NULL UNIQUE,
    customer_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    rider_id TEXT NOT NULL,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    status TEXT NOT NULL CHECK (status = 'REFUNDED'),
    gmv REAL NOT NULL CHECK (gmv < 0),
    refund_created_at_ist TEXT NOT NULL,
    refund_date_ist TEXT NOT NULL,
    parent_created_at_ist TEXT NOT NULL,
    parent_order_date_ist TEXT NOT NULL,
    parent_order_hour_ist INTEGER NOT NULL CHECK (parent_order_hour_ist BETWEEN 0 AND 23),
    parent_is_night INTEGER NOT NULL CHECK (parent_is_night IN (0, 1)),
    parent_day_part TEXT NOT NULL CHECK (parent_day_part IN ('night', 'day')),
    parent_is_since_launch INTEGER NOT NULL CHECK (parent_is_since_launch IN (0, 1)),
    parent_gmv REAL NOT NULL CHECK (parent_gmv > 0),
    refund_lag_hours REAL NOT NULL,
    is_raw_utc INTEGER NOT NULL CHECK (is_raw_utc IN (0, 1)),
    FOREIGN KEY (parent_order_id) REFERENCES orders_delivered (order_id),
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    FOREIGN KEY (store_id) REFERENCES stores (store_id),
    FOREIGN KEY (rider_id) REFERENCES riders (rider_id)
);

CREATE TABLE store_night_calendar (
    store_id TEXT NOT NULL,
    city TEXT NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    night_date_ist TEXT NOT NULL,
    night_order_count INTEGER NOT NULL CHECK (night_order_count >= 0),
    night_store_cost_inr REAL NOT NULL CHECK (night_store_cost_inr >= 0),
    PRIMARY KEY (store_id, night_date_ist),
    FOREIGN KEY (store_id) REFERENCES stores (store_id)
);

-- Audit metadata loaded dynamically from data/processed/cleaning_audit.json (zero hardcoding)
CREATE TABLE cleaning_audit_summary (
    metric_name TEXT PRIMARY KEY,
    metric_value INTEGER NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE duplicate_audit_matrix (
    bucket TEXT PRIMARY KEY,
    exact_duplicates INTEGER NOT NULL,
    non_exact_duplicates INTEGER NOT NULL,
    total_duplicates INTEGER NOT NULL
);

-- Indexes for analytical query performance
CREATE INDEX idx_orders_launch_daypart ON orders_delivered (is_since_launch, day_part);
CREATE INDEX idx_orders_city_launch ON orders_delivered (city, is_since_launch, day_part);
CREATE INDEX idx_orders_customer ON orders_delivered (customer_id);
CREATE INDEX idx_orders_store_date ON orders_delivered (store_id, order_date_ist);
CREATE INDEX idx_refunds_parent ON refunds (parent_order_id);
CREATE INDEX idx_refunds_parent_flags ON refunds (parent_is_since_launch, parent_day_part);
