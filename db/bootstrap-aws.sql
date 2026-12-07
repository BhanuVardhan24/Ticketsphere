\set ON_ERROR_STOP on
\getenv app_password APP_PASSWORD

BEGIN;

SELECT pg_advisory_xact_lock(78122345);

SELECT
    to_regclass('public.events') IS NULL
    AS needs_initial_schema
\gset

\if :needs_initial_schema
    \i /schema/001-init.sql
\endif

SELECT
    to_regclass('public.accounts') IS NULL
    AS needs_accounts_schema
\gset

\if :needs_accounts_schema
    \i /schema/002-accounts-payments.sql
\endif

SELECT format(
    'CREATE ROLE ticketsphere_app LOGIN PASSWORD %L',
    :'app_password'
)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_roles
    WHERE rolname = 'ticketsphere_app'
)
\gexec

SELECT format(
    'ALTER ROLE ticketsphere_app PASSWORD %L',
    :'app_password'
)
\gexec

GRANT CONNECT ON DATABASE ticketsphere
TO ticketsphere_app;

GRANT USAGE ON SCHEMA public
TO ticketsphere_app;

GRANT SELECT ON events, seats
TO ticketsphere_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON accounts, sessions, bookings, payments
TO ticketsphere_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO ticketsphere_app;

COMMIT;

SELECT category, count(*)
FROM events
GROUP BY category
ORDER BY category;

SELECT count(*) AS total_seats
FROM seats;