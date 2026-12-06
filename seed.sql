-- Fictional demo flight. Run once after importing schema.sql into an empty database.
START TRANSACTION;

INSERT INTO flight
    (flight_number, source, destination, date, departure_time, arrival_time, price)
VALUES
    ('DEMO101', 'Delhi', 'Mumbai', CURRENT_DATE + INTERVAL 7 DAY, '09:00:00', '11:10:00', 4500.00);

SET @demo_flight_id = LAST_INSERT_ID();

INSERT INTO seat (flight_id, seat_number, seat_type, status)
SELECT @demo_flight_id, CONCAT(seat_row.row_label, seat_column.column_number),
       'Economy', 'Available'
FROM (
    SELECT 'A' AS row_label UNION ALL SELECT 'B' UNION ALL SELECT 'C' UNION ALL SELECT 'D'
) AS seat_row
CROSS JOIN (
    SELECT 1 AS column_number UNION ALL SELECT 2 UNION ALL SELECT 3
    UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6
) AS seat_column;

COMMIT;
