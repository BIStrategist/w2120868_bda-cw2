-- Stream Analytics job asa-w2120868-cw2 (1 SU): 10-second tumbling windows per warehouse
SELECT
    category,
    System.Timestamp()  AS window_end,
    COUNT(*)            AS EventVolume,
    AVG(metric_value)   AS AvgMetricValue,
    MAX(latency_ms)     AS MaxLatencyMs
INTO [sink]
FROM [warehouse-eventsh-input] TIMESTAMP BY event_timestamp
GROUP BY category, TumblingWindow(second, 10)
