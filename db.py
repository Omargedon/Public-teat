"""
Database access layer: connection handling + all SQL for the mini CRM.
Keeping every query in one place makes the Streamlit UI code (app.py) much
easier to read and lets you swap the storage layer later without touching
the UI.
"""
import os
from contextlib import contextmanager
from datetime import date

import psycopg2
import psycopg2.extras
import streamlit as st


def _connection_string() -> str:
    """
    Resolve the Postgres connection string.
    Priority: st.secrets["DATABASE_URL"] -> env var DATABASE_URL.
    """
    if "DATABASE_URL" in st.secrets:
        return st.secrets["DATABASE_URL"]
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "No database connection configured. Set DATABASE_URL as an "
            "environment variable, or add it to .streamlit/secrets.toml, e.g.\n\n"
            'DATABASE_URL = "postgresql://user:password@host:5432/dbname"'
        )
    return url


@st.cache_resource(show_spinner=False)
def get_connection():
    conn = psycopg2.connect(_connection_string())
    conn.autocommit = True
    return conn


@contextmanager
def get_cursor():
    conn = get_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        yield cur
    finally:
        cur.close()


def init_schema():
    """Create tables if they don't already exist. Safe to call every startup."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r") as f:
        ddl = f.read()
    with get_cursor() as cur:
        cur.execute(ddl)


# ---------------------------------------------------------------- members --

def list_members(search: str = ""):
    query = """
        SELECT ref_number, name, address, dob, phone, email, created_at,
               DATE_PART('year', AGE(dob)) AS age,
               (SELECT COUNT(*) FROM notes n WHERE n.member_ref = m.ref_number) AS note_count,
               EXISTS (
                   SELECT 1 FROM family_links fl
                   WHERE fl.parent_ref = m.ref_number OR fl.child_ref = m.ref_number
               ) AS has_family
        FROM members m
    """
    params = ()
    if search:
        query += """
            WHERE name ILIKE %s OR ref_number ILIKE %s
               OR phone ILIKE %s OR email ILIKE %s OR address ILIKE %s
        """
        like = f"%{search}%"
        params = (like, like, like, like, like)
    query += " ORDER BY name ASC"
    with get_cursor() as cur:
        cur.execute(query, params)
        return cur.fetchall()


def get_member(ref_number: str):
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT ref_number, name, address, dob, phone, email, created_at,
                   DATE_PART('year', AGE(dob)) AS age
            FROM members WHERE ref_number = %s
            """,
            (ref_number,),
        )
        return cur.fetchone()


def suggest_next_ref() -> str:
    with get_cursor() as cur:
        cur.execute(
            r"""
            SELECT COALESCE(MAX((regexp_match(ref_number, '^M(\d+)$'))[1]::int), 0) AS max_n
            FROM members
            """
        )
        max_n = cur.fetchone()["max_n"] or 0
        return f"M{max_n + 1:04d}"


def create_member(ref_number, name, address, dob, phone, email):
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO members (ref_number, name, address, dob, phone, email)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (ref_number, name, address or None, dob, phone or None, email or None),
        )


def update_member(ref_number, name, address, dob, phone, email):
    with get_cursor() as cur:
        cur.execute(
            """
            UPDATE members
            SET name = %s, address = %s, dob = %s, phone = %s, email = %s
            WHERE ref_number = %s
            """,
            (name, address or None, dob, phone or None, email or None, ref_number),
        )


def delete_member(ref_number):
    # notes, family_links, and minutes_attendees rows cascade-delete via FK.
    with get_cursor() as cur:
        cur.execute("DELETE FROM members WHERE ref_number = %s", (ref_number,))


def ref_exists(ref_number: str) -> bool:
    with get_cursor() as cur:
        cur.execute("SELECT 1 FROM members WHERE ref_number = %s", (ref_number,))
        return cur.fetchone() is not None


# ------------------------------------------------------------------ notes --

def list_notes(member_ref: str):
    with get_cursor() as cur:
        cur.execute(
            "SELECT id, note_text, created_at FROM notes WHERE member_ref = %s ORDER BY created_at DESC",
            (member_ref,),
        )
        return cur.fetchall()


def add_note(member_ref: str, note_text: str):
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO notes (member_ref, note_text) VALUES (%s, %s)",
            (member_ref, note_text),
        )


def delete_note(note_id: int):
    with get_cursor() as cur:
        cur.execute("DELETE FROM notes WHERE id = %s", (note_id,))


# ------------------------------------------------------------- family_links -

def get_parents(member_ref: str):
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT m.ref_number, m.name FROM family_links fl
            JOIN members m ON m.ref_number = fl.parent_ref
            WHERE fl.child_ref = %s ORDER BY m.name
            """,
            (member_ref,),
        )
        return cur.fetchall()


def get_children(member_ref: str):
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT m.ref_number, m.name FROM family_links fl
            JOIN members m ON m.ref_number = fl.child_ref
            WHERE fl.parent_ref = %s ORDER BY m.name
            """,
            (member_ref,),
        )
        return cur.fetchall()


def add_family_link(parent_ref: str, child_ref: str):
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO family_links (parent_ref, child_ref)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """,
            (parent_ref, child_ref),
        )


def remove_family_link(parent_ref: str, child_ref: str):
    with get_cursor() as cur:
        cur.execute(
            "DELETE FROM family_links WHERE parent_ref = %s AND child_ref = %s",
            (parent_ref, child_ref),
        )


def search_members_excluding(query: str, exclude_refs):
    if not query:
        return []
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT ref_number, name FROM members
            WHERE (name ILIKE %s OR ref_number ILIKE %s)
              AND ref_number <> ALL(%s)
            ORDER BY name LIMIT 8
            """,
            (f"%{query}%", f"%{query}%", list(exclude_refs)),
        )
        return cur.fetchall()


# --------------------------------------------------------------- minutes ---

def list_minutes():
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT mi.id, mi.meeting_date, mi.title, mi.content,
                   (SELECT COUNT(*) FROM minutes_attendees ma WHERE ma.minutes_id = mi.id) AS attendee_count
            FROM minutes mi
            ORDER BY mi.meeting_date DESC, mi.id DESC
            """
        )
        return cur.fetchall()


def get_minutes(minutes_id: int):
    with get_cursor() as cur:
        cur.execute("SELECT id, meeting_date, title, content FROM minutes WHERE id = %s", (minutes_id,))
        return cur.fetchone()


def create_minutes(meeting_date: date, title: str = "", content: str = ""):
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO minutes (meeting_date, title, content) VALUES (%s, %s, %s) RETURNING id",
            (meeting_date, title, content),
        )
        return cur.fetchone()["id"]


def update_minutes(minutes_id: int, meeting_date, title, content):
    with get_cursor() as cur:
        cur.execute(
            "UPDATE minutes SET meeting_date = %s, title = %s, content = %s WHERE id = %s",
            (meeting_date, title, content, minutes_id),
        )


def delete_minutes(minutes_id: int):
    with get_cursor() as cur:
        cur.execute("DELETE FROM minutes WHERE id = %s", (minutes_id,))


def get_attendees(minutes_id: int):
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT m.ref_number, m.name FROM minutes_attendees ma
            JOIN members m ON m.ref_number = ma.member_ref
            WHERE ma.minutes_id = %s ORDER BY m.name
            """,
            (minutes_id,),
        )
        return cur.fetchall()


def add_attendee(minutes_id: int, member_ref: str):
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO minutes_attendees (minutes_id, member_ref) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (minutes_id, member_ref),
        )


def remove_attendee(minutes_id: int, member_ref: str):
    with get_cursor() as cur:
        cur.execute(
            "DELETE FROM minutes_attendees WHERE minutes_id = %s AND member_ref = %s",
            (minutes_id, member_ref),
        )
