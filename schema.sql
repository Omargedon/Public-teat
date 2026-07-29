-- Mini CRM schema (PostgreSQL)
-- Run once against your database, e.g.:
--   psql "$DATABASE_URL" -f schema.sql
-- (the app also runs this automatically on startup, so this file is optional)

CREATE TABLE IF NOT EXISTS members (
    ref_number   TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    address      TEXT,
    dob          DATE,
    phone        TEXT,
    email        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS notes (
    id           SERIAL PRIMARY KEY,
    member_ref   TEXT NOT NULL REFERENCES members(ref_number) ON DELETE CASCADE,
    note_text    TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Directed parent -> child relationship. A member can have multiple parents
-- (e.g. mother + father) and multiple children.
CREATE TABLE IF NOT EXISTS family_links (
    parent_ref   TEXT NOT NULL REFERENCES members(ref_number) ON DELETE CASCADE,
    child_ref    TEXT NOT NULL REFERENCES members(ref_number) ON DELETE CASCADE,
    PRIMARY KEY (parent_ref, child_ref),
    CHECK (parent_ref <> child_ref)
);

CREATE TABLE IF NOT EXISTS minutes (
    id             SERIAL PRIMARY KEY,
    meeting_date   DATE NOT NULL DEFAULT CURRENT_DATE,
    title          TEXT NOT NULL DEFAULT '',
    content        TEXT NOT NULL DEFAULT '',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS minutes_attendees (
    minutes_id   INTEGER NOT NULL REFERENCES minutes(id) ON DELETE CASCADE,
    member_ref   TEXT NOT NULL REFERENCES members(ref_number) ON DELETE CASCADE,
    PRIMARY KEY (minutes_id, member_ref)
);

CREATE INDEX IF NOT EXISTS idx_notes_member_ref ON notes(member_ref);
CREATE INDEX IF NOT EXISTS idx_family_parent ON family_links(parent_ref);
CREATE INDEX IF NOT EXISTS idx_family_child ON family_links(child_ref);
CREATE INDEX IF NOT EXISTS idx_minutes_attendees_minutes ON minutes_attendees(minutes_id);
