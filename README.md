# Member Register — Streamlit + PostgreSQL

A small CRM for tracking members, notes, family relationships, and meeting
minutes, running locally on your own machine.

## What's included

- `app.py` — the Streamlit UI
- `db.py` — all database access (connection + queries)
- `schema.sql` — table definitions (also run automatically on first launch)
- `requirements.txt` — Python dependencies
- `.streamlit/secrets.toml.example` — template for your DB connection string

## 1. Set up PostgreSQL

If you don't already have a database, create one (adjust names/password as you like):

```bash
createdb mini_crm
psql mini_crm -c "CREATE USER crm_user WITH PASSWORD 'your_password';"
psql mini_crm -c "GRANT ALL PRIVILEGES ON DATABASE mini_crm TO crm_user;"
```

The app will create its own tables on first run (from `schema.sql`), so you
don't need to run that file by hand — but you can if you'd like to inspect it
first:

```bash
psql mini_crm -f schema.sql
```

## 2. Configure the connection

Copy the example secrets file and fill in your real connection string:

```bash
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml`:

```toml
DATABASE_URL = "postgresql://crm_user:your_password@localhost:5432/mini_crm"
```

Alternatively, you can skip secrets.toml and just set an environment
variable before running:

```bash
export DATABASE_URL="postgresql://crm_user:your_password@localhost:5432/mini_crm"
```

## 3. Install dependencies and run

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Streamlit will open the app in your browser, typically at
`http://localhost:8501`.

## Data model

- **members** — ref_number (e.g. `M0001`), name, address, dob, phone, email
- **notes** — free-text notes tied to a member, timestamped
- **family_links** — directed parent → child relationships between members
  (a member can have multiple parents and multiple children)
- **minutes** — meeting date, title, free-text content
- **minutes_attendees** — join table linking members to meetings they attended

## Notes on extending it

- Ref numbers auto-suggest as `M0001`, `M0002`, … based on the highest
  existing number, but you can type your own format if you prefer.
- Deleting a member cascades: their notes, family links, and meeting
  attendance records are removed automatically via foreign keys.
- To deploy this beyond your own machine (e.g. Streamlit Community Cloud,
  a VM, or Docker), just point `DATABASE_URL` at a hosted Postgres instance
  (e.g. Supabase, Neon, RDS) — no code changes needed.
