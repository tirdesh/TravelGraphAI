-- Verify saved trips from recommendations
-- Run this in Snowflake to check if trips are being saved

-- Check all trips for current user
SELECT 
    trip_id,
    user_id,
    city,
    trip_date,
    itinerary,
    created_at
FROM USER_TRIPS
WHERE user_id LIKE '%prashanth%'  -- Replace with your user_id
ORDER BY created_at DESC;

-- Check specifically for trips saved from recommendations (they have 'trip-rec-' prefix)
SELECT 
    trip_id,
    user_id,
    city,
    trip_date,
    itinerary,
    created_at
FROM USER_TRIPS
WHERE trip_id LIKE 'trip-rec-%'
ORDER BY created_at DESC;

-- Count trips by user
SELECT 
    user_id,
    COUNT(*) as trip_count
FROM USER_TRIPS
GROUP BY user_id
ORDER BY trip_count DESC;
