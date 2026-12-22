-- migrate:up
-- Ids are UUIDv7, which hold their creation time: uuid_extract_timestamp(id).

-- Ordered, so cabins can be compared: 'business' <= max_cabin.
CREATE TYPE cabin AS ENUM ('economy', 'premium_economy', 'business', 'first');

CREATE TABLE airports (
    code      text PRIMARY KEY, -- 'SFO'
    city      text NOT NULL,
    time_zone text NOT NULL
);

CREATE TABLE companies (
    id           text PRIMARY KEY, -- 'acme'
    name         text NOT NULL,
    email_domain text NOT NULL UNIQUE
);

CREATE TABLE locations (
    id         text PRIMARY KEY, -- 'sfo'
    company_id text NOT NULL REFERENCES companies,
    name       text NOT NULL,
    airport    text NOT NULL REFERENCES airports
);

CREATE TABLE seniority_levels (
    company_id   text NOT NULL REFERENCES companies,
    level        integer NOT NULL,
    title        text NOT NULL,
    max_cabin    cabin NOT NULL,
    budget_cents integer NOT NULL,
    PRIMARY KEY (company_id, level)
);

CREATE TABLE users (
    id            uuid PRIMARY KEY DEFAULT uuidv7(),
    company_id    text NOT NULL REFERENCES companies,
    email         text NOT NULL UNIQUE CHECK (email = lower(email)),
    name          text NOT NULL,
    location_id   text NOT NULL REFERENCES locations,
    level         integer, -- confirmed by the manager; until then the lowest level applies
    level_claimed integer,
    manager_id    uuid REFERENCES users,
    roles         text[] NOT NULL DEFAULT '{}',
    FOREIGN KEY (company_id, level) REFERENCES seniority_levels,
    FOREIGN KEY (company_id, level_claimed) REFERENCES seniority_levels
);

-- Who a chat channel says someone is.
CREATE TABLE identities (
    channel text NOT NULL,
    issuer  text NOT NULL,
    subject text NOT NULL,
    user_id uuid NOT NULL REFERENCES users,
    PRIMARY KEY (channel, issuer, subject)
);

CREATE TABLE threads (
    id      text PRIMARY KEY, -- chosen by the chat client
    channel text NOT NULL,
    user_id uuid REFERENCES users -- null until verified
);

CREATE TABLE email_codes (
    id        uuid PRIMARY KEY DEFAULT uuidv7(),
    thread_id text NOT NULL REFERENCES threads,
    email     text NOT NULL,
    code_hash text NOT NULL,
    attempts  integer NOT NULL DEFAULT 0,
    used      boolean NOT NULL DEFAULT false
);
CREATE INDEX ON email_codes (thread_id);

-- The traveller's own words, for the judge. The agent can neither write nor read them.
CREATE TABLE utterances (
    id        uuid PRIMARY KEY DEFAULT uuidv7(),
    thread_id text NOT NULL REFERENCES threads,
    text      text NOT NULL
);
CREATE INDEX ON utterances (thread_id);

-- migrate:down
DROP TABLE utterances, email_codes, threads, identities, users, seniority_levels, locations,
    companies, airports;
DROP TYPE cabin;
