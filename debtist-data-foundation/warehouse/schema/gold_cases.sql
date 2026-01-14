-- DDL for the Cases Entity
CREATE OR REPLACE TABLE `debtist_gold.cases` (
    case_id STRING NOT NULL,
    created_timestamp TIMESTAMP NOT NULL, -- The "Birth" of the case
    event_timestamp TIMESTAMP NOT NULL,   -- Last updated time (Critical for Feast)
    
    -- Static/Slowly Changing Features
    country_code STRING,
    original_amount FLOAT64,
    debtor_segment STRING, -- B2B or B2C
    industry_code STRING,
    initial_dpd INT64,
    
    PRIMARY KEY (case_id) NOT ENFORCED
);