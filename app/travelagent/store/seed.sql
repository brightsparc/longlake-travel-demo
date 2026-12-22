-- Demo data (spec §4.1). Loaded at every start, so it never changes a row that exists.
INSERT INTO airports (code, city, time_zone) VALUES
    ('SFO', 'San Francisco', 'America/Los_Angeles'),
    ('JFK', 'New York', 'America/New_York'),
    ('LHR', 'London', 'Europe/London')
ON CONFLICT DO NOTHING;

INSERT INTO companies (id, name, email_domain) VALUES ('acme', 'Acme', 'acme.example')
ON CONFLICT DO NOTHING;

INSERT INTO locations (id, company_id, name, airport) VALUES
    ('sfo', 'acme', 'San Francisco', 'SFO'),
    ('nyc', 'acme', 'New York', 'JFK'),
    ('lon', 'acme', 'London', 'LHR')
ON CONFLICT DO NOTHING;

INSERT INTO seniority_levels (company_id, level, title, max_cabin, budget_cents) VALUES
    ('acme', 3, 'Associate', 'economy', 0), -- every booking needs approval
    ('acme', 5, 'Engineer', 'premium_economy', 150000),
    ('acme', 7, 'Director', 'business', 600000),
    ('acme', 9, 'VP', 'business', 900000)
ON CONFLICT DO NOTHING;

-- Managers who approve travel, one per office.
INSERT INTO users (company_id, email, name, location_id, level, roles) VALUES
    ('acme', 'dana@acme.example', 'Dana Lee', 'sfo', 7, '{approver}'),
    ('acme', 'elena@acme.example', 'Elena Park', 'nyc', 7, '{approver}'),
    ('acme', 'marcus@acme.example', 'Marcus Reid', 'lon', 9, '{approver}')
ON CONFLICT DO NOTHING;

INSERT INTO users (company_id, email, name, location_id, level, manager_id)
SELECT 'acme', new.email, new.name, 'sfo', new.level, dana.id
FROM users AS dana, (VALUES
    ('sam@acme.example', 'Sam Example', 5),
    ('priya@acme.example', 'Priya Example', 7),
    ('alex@acme.example', 'Alex Example', 3)
) AS new (email, name, level)
WHERE dana.email = 'dana@acme.example'
ON CONFLICT DO NOTHING;
