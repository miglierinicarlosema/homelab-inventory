# Resilience Test 001 - Database outage

Date: 2026-12-18
Environment: Development (Docker Compose)

## Objective

Validate API liveness and readiness during PostgreSQL
unavailability and subsequent recovery.

## Procedure

1. Verify /health and /ready return HTTP 200.
2. Stop PostgreSQL with docker compose stop db.
3. Verify /health returns 200 and /ready returns 503.
4. Start PostgreSQL with docker compose start db.
5. Verify /ready returns 200 without restarting the API.

## Results

| Scenario | Liveness | Readiness |
|----------|----------|-----------|
| Normal operation | 200 | 200 |
| Database stopped | 200 | 503 |
| Database recovered | 200 | 200 |

API restarts during test: 0.
Recovery time was not formally measured.

## Conclusion

PASS - The API detected database unavailability and
recovered its connection without an application restart.
