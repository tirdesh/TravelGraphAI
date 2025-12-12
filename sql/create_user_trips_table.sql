-- Create USER_TRIPS table for Day Trip Planner
-- Run this in Snowflake to enable trip persistence

CREATE TABLE IF NOT EXISTS USER_TRIPS (
    trip_id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    city VARCHAR(100),
    trip_date DATE,
    itinerary VARIANT,  -- JSON array of attractions
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Create index for faster user queries
CREATE INDEX IF NOT EXISTS idx_user_trips_user_id ON USER_TRIPS(user_id);

-- Sample query to view trips
-- SELECT * FROM USER_TRIPS WHERE user_id = 'your_user_id' ORDER BY created_at DESC;
