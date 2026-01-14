-- DDL for the Payments History
CREATE OR REPLACE TABLE `debtist_gold.payments` (
    payment_id STRING,
    case_id STRING NOT NULL,
    event_timestamp TIMESTAMP NOT NULL, -- When the payment actually happened
    
    -- Dynamic Features
    amount_paid FLOAT64,
    payment_method STRING,
    status STRING
);