-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: 01_databases.sql
-- Purpose: Create the ECOMMERCE database for the analytics pipeline
-- Run as: SYSADMIN (or ACCOUNTADMIN for ownership grants)
-- =============================================================================

-- --------------------------------------------------------
-- Use the SYSADMIN role for database creation
-- --------------------------------------------------------
USE ROLE SYSADMIN;

-- --------------------------------------------------------
-- ECOMMERCE database
-- Main database for the Brazilian E-Commerce (Olist) project.
-- Contains schemas: RAW, STAGING, INTERMEDIATE, MARTS
-- --------------------------------------------------------
CREATE DATABASE IF NOT EXISTS ECOMMERCE
    COMMENT = 'Brazilian E-Commerce (Olist) analytics pipeline – raw ingestion through consumption-layer marts';

-- Transfer ownership to SYSADMIN so all downstream schema/table
-- creation can proceed under the same role.
GRANT OWNERSHIP ON DATABASE ECOMMERCE TO ROLE SYSADMIN
    COPY CURRENT GRANTS;

-- Quick verification
SHOW DATABASES LIKE 'ECOMMERCE';
