-- ============================================
-- Sample Data Setup for Travel Recommendation System
-- Run this in Snowflake to create users and sample trips
-- ============================================

-- Note: This script uses your current database and schema
-- Make sure you're connected to the correct database before running

-- ============================================
-- PART 1: Create Sample Users
-- ============================================
-- Password hashes generated with bcrypt for testing
-- All passwords match the username (e.g., hotragn/hotragn)

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_hotragn', 'hotragn@example.com', '$2b$12$bjpBx12JGaFsbfydE0VSYuZ8uajUb5QQnR9OJkl8cdOg9xVYfD7ca', 'Hotragn User', 'USA', TRUE;

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_tirdesh', 'tirdesh@example.com', '$2b$12$G6CVfgh4pm87aK/Pdr1ZhezFLuEMCWGHQCDZX/OXsu4etn45qs2qW', 'Tirdesh User', 'USA', TRUE;

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_amantha', 'amantha@example.com', '$2b$12$jqanY8maRq7TUytaFCzBrOs0iJov4.E0nrCi./MEjS2SbLIaRI81m', 'Amantha User', 'USA', TRUE;

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_nidhi', 'nidhi@example.com', '$2b$12$w7ZqLk.CD4MOpPHSQAMEbuF2VatAqHu1ihPb4aqEcWF9lD97M6BBu', 'Nidhi User', 'USA', TRUE;

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_alice', 'alice@example.com', '$2b$12$r5.AAHFmJN/HJ44S45AckeMqLIlSMVxfCQH7tIUNVBiUeEF0ZogLi', 'Alice Smith', 'USA', TRUE;

INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
SELECT 'user_bob', 'bob@example.com', '$2b$12$xgxZOWTSjN.OR/Luz1ieOOqIQ0qc3EY2QqXv7oL4BdnBoAe6l06ke', 'Bob Johnson', 'USA', TRUE;

-- Verify users created
SELECT email, full_name, is_active FROM USERS WHERE user_id LIKE 'user_%' ORDER BY email;

-- ============================================
-- PART 2: Create Sample Trips
-- ============================================

-- Hotragn's trips (likes museums in Boston)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-hotragn-001', 
    'user_hotragn', 
    'Boston', 
    CURRENT_DATE() - 10,
    PARSE_JSON('[
        {"name": "Museum of Fine Arts", "type": "Museum"},
        {"name": "Isabella Stewart Gardner Museum", "type": "Museum"},
        {"name": "Boston Common", "type": "Park"}
    ]');

INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-hotragn-002', 
    'user_hotragn', 
    'Cambridge', 
    CURRENT_DATE() - 5,
    PARSE_JSON('[
        {"name": "Harvard Art Museums", "type": "Museum"},
        {"name": "MIT Museum", "type": "Museum"}
    ]');

-- Tirdesh's trips (likes restaurants and food)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-tirdesh-001', 
    'user_tirdesh', 
    'Boston', 
    CURRENT_DATE() - 8,
    PARSE_JSON('[
        {"name": "Union Oyster House", "type": "Restaurant"},
        {"name": "Neptune Oyster", "type": "Restaurant"},
        {"name": "Faneuil Hall Marketplace", "type": "Attraction"}
    ]');

INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-tirdesh-002', 
    'user_tirdesh', 
    'Boston', 
    CURRENT_DATE() - 3,
    PARSE_JSON('[
        {"name": "Museum of Fine Arts", "type": "Museum"},
        {"name": "Public Garden", "type": "Park"}
    ]');

-- Amantha's trips (likes parks and outdoor activities)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-amantha-001', 
    'user_amantha', 
    'Boston', 
    CURRENT_DATE() - 7,
    PARSE_JSON('[
        {"name": "Boston Common", "type": "Park"},
        {"name": "Public Garden", "type": "Park"},
        {"name": "Charles River Esplanade", "type": "Park"}
    ]');

INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-amantha-002', 
    'user_amantha', 
    'Cambridge', 
    CURRENT_DATE() - 4,
    PARSE_JSON('[
        {"name": "Cambridge Common", "type": "Park"},
        {"name": "Fresh Pond Reservation", "type": "Park"}
    ]');

-- Nidhi's trips (diverse interests - museums and restaurants)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-nidhi-001', 
    'user_nidhi', 
    'Boston', 
    CURRENT_DATE() - 6,
    PARSE_JSON('[
        {"name": "Museum of Fine Arts", "type": "Museum"},
        {"name": "Isabella Stewart Gardner Museum", "type": "Museum"},
        {"name": "Union Oyster House", "type": "Restaurant"}
    ]');

INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-nidhi-002', 
    'user_nidhi', 
    'Worcester', 
    CURRENT_DATE() - 2,
    PARSE_JSON('[
        {"name": "Worcester Art Museum", "type": "Museum"},
        {"name": "EcoTarium", "type": "Museum"}
    ]');

-- Alice's trips (museums enthusiast)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-alice-001', 
    'user_alice', 
    'Boston', 
    CURRENT_DATE() - 9,
    PARSE_JSON('[
        {"name": "Museum of Fine Arts", "type": "Museum"},
        {"name": "Boston Tea Party Ships & Museum", "type": "Museum"}
    ]');

-- Bob's trips (family activities)
INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary)
SELECT 
    'trip-bob-001', 
    'user_bob', 
    'Boston', 
    CURRENT_DATE() - 5,
    PARSE_JSON('[
        {"name": "New England Aquarium", "type": "Attraction"},
        {"name": "Boston Common", "type": "Park"},
        {"name": "Faneuil Hall Marketplace", "type": "Attraction"}
    ]');

-- ============================================
-- PART 3: Verify Data
-- ============================================

-- Check users
SELECT 'Users Created:' as info, COUNT(*) as count FROM USERS WHERE user_id LIKE 'user_%';

-- Check trips
SELECT 'Trips Created:' as info, COUNT(*) as count FROM USER_TRIPS WHERE trip_id LIKE 'trip-%';

-- Summary by user
SELECT 
    user_id, 
    COUNT(*) as trip_count, 
    COUNT(DISTINCT city) as cities_visited
FROM USER_TRIPS
WHERE trip_id LIKE 'trip-%'
GROUP BY user_id
ORDER BY user_id;

-- Most popular cities
SELECT 
    city, 
    COUNT(*) as visit_count,
    COUNT(DISTINCT user_id) as unique_users
FROM USER_TRIPS
WHERE trip_id LIKE 'trip-%'
GROUP BY city
ORDER BY visit_count DESC;

-- ============================================
-- DONE!
-- ============================================
-- You can now log in with any of these users:
-- Email: hotragn@example.com | Password: hotragn
-- Email: tirdesh@example.com | Password: tirdesh
-- Email: amantha@example.com | Password: amantha
-- Email: nidhi@example.com | Password: nidhi
-- Email: alice@example.com | Password: alice
-- Email: bob@example.com | Password: bob
-- ============================================
