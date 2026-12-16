-- Example analytics queries on the loaded data (PostgreSQL).

-- 1. Daily summary per city
SELECT
    city,
    observed_at::date              AS day,
    ROUND(MIN(temperature_c)::numeric, 1) AS min_temp_c,
    ROUND(MAX(temperature_c)::numeric, 1) AS max_temp_c,
    ROUND(AVG(humidity_pct)::numeric, 0)  AS avg_humidity_pct,
    ROUND(SUM(precipitation_mm)::numeric, 1) AS total_rain_mm
FROM weather_hourly
GROUP BY city, observed_at::date
ORDER BY day DESC, city;

-- 2. Hottest hour of each day per city (window function)
SELECT city, day, observed_at, temperature_c
FROM (
    SELECT
        city,
        observed_at::date AS day,
        observed_at,
        temperature_c,
        ROW_NUMBER() OVER (
            PARTITION BY city, observed_at::date
            ORDER BY temperature_c DESC
        ) AS rn
    FROM weather_hourly
) ranked
WHERE rn = 1
ORDER BY day DESC, temperature_c DESC;

-- 3. Hour-over-hour temperature change (LAG)
SELECT
    city,
    observed_at,
    temperature_c,
    ROUND(
        (temperature_c - LAG(temperature_c) OVER (PARTITION BY city ORDER BY observed_at))::numeric,
        1
    ) AS change_c
FROM weather_hourly
ORDER BY city, observed_at DESC
LIMIT 50;

-- 4. Pipeline health: last 10 runs
SELECT run_id, started_at, finished_at, status, rows_loaded, error
FROM pipeline_runs
ORDER BY run_id DESC
LIMIT 10;
