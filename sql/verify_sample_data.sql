-- ============================================
-- Verification Script for Sample Data
-- Run this in Snowflake to check if data was inserted
-- ============================================

-- 1. Check all users
SELECT '=== ALL USERS ===' as section;
SELECT user_id, email, full_name, country, is_active, created_at
FROM USERS
ORDER BY created_at DESC;

-- 2. Count users
SELECT '=== USER COUNT ===' as section;
SELECT COUNT(*) as total_users FROM USERS;

-- 3. Check sample users specifically
SELECT '=== SAMPLE USERS ===' as section;
SELECT user_id, email, full_name
FROM USERS
WHERE user_id IN ('user_hotragn', 'user_tirdesh', 'user_amantha', 'user_nidhi', 'user_alice', 'user_bob')
ORDER BY user_id;

-- 4. Check all trips
SELECT '=== ALL TRIPS ===' as section;
SELECT trip_id, user_id, city, trip_date, created_at
FROM USER_TRIPS
ORDER BY created_at DESC;

-- 5. Count trips
SELECT '=== TRIP COUNT ===' as section;
SELECT COUNT(*) as total_trips FROM USER_TRIPS;

-- 6. Trips by user
SELECT '=== TRIPS BY USER ===' as section;
SELECT 
    user_id,
    COUNT(*) as trip_count,
    COUNT(DISTINCT city) as cities_visited,
    MIN(trip_date) as first_trip,
    MAX(trip_date) as last_trip
FROM USER_TRIPS
GROUP BY user_id
ORDER BY trip_count DESC;

-- 7. Trips by city
SELECT '=== TRIPS BY CITY ===' as section;
SELECT 
    city,
    COUNT(*) as trip_count,
    COUNT(DISTINCT user_id) as unique_users
FROM USER_TRIPS
GROUP BY city
ORDER BY trip_count DESC;

-- 8. Sample trip details (with itinerary)
SELECT '=== SAMPLE TRIP DETAILS ===' as section;
SELECT 
    trip_id,
    user_id,
    city,
    trip_date,
    itinerary
FROM USER_TRIPS
ORDER BY trip_date DESC
LIMIT 5;

-- 9. Check for collaborative filtering data
SELECT '=== COLLABORATIVE FILTERING TEST ===' as section;
SELECT 
    city,
    COUNT(DISTINCT user_id) as users_visited,
    COUNT(*) as total_trips
FROM USER_TRIPS
WHERE city = 'Boston'
GROUP BY city;

-- 10. User preferences
SELECT '=== USER PREFERENCES ===' as section;
SELECT 
    user_id,
    preference_key,
    preference_value
FROM USER_PREFERENCES
ORDER BY user_id
LIMIT 10;

-- ============================================
-- Summary
-- ============================================
SELECT '=== SUMMARY ===' as section;
SELECT 
    'Users' as table_name,
    COUNT(*) as row_count
FROM USERS
UNION ALL
SELECT 
    'User Trips' as table_name,
    COUNT(*) as row_count
FROM USER_TRIPS
UNION ALL
SELECT 
    'User Preferences' as table_name,
    COUNT(*) as row_count
FROM USER_PREFERENCES;
