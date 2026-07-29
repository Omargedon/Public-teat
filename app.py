import streamlit as st
from datetime import date

import db

st.set_page_config(page_title="Member Register", page_icon="📇", layout="centered")

# ---------------------------------------------------------------- startup --
try:
    db.init_schema()
except Exception as e:
    st.error(f"Could not connect to the database: {e}")
    st.stop()

if "selected_ref" not in st.session_state:
    st.session_state.selected_ref = None
if "selected_minutes_id" not in st.session_state:
    st.session_state.selected_minutes_id = None

st.title("📇 Member Register")
st.caption("Members, notes, family links, and meeting minutes — backed by Postgres.")

page = st.sidebar.radio("Go to", ["Members", "Meeting minutes"])
if page == "Members":
    st.session_state.selected_minutes_id = None
else:
    st.session_state.selected_ref = None


# =============================================================== MEMBERS ==

def render_member_list():
    col1, col2 = st.columns([4, 1])
    with col1:
        search = st.text_input("Search", placeholder="Search by name, ref, phone, email…", label_visibility="collapsed")
    with col2:
        if st.button("＋ New member", use_container_width=True):
            st.session_state.show_new_member = True

    if st.session_state.get("show_new_member"):
        render_new_member_form()

    members = db.list_members(search)
    if not members:
        st.info("No members found." if search else "No members yet — add the first one above.")
        return

    for m in members:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 4, 1])
            c1.markdown(f"`{m['ref_number']}`")
            age_txt = f"Age {int(m['age'])} · " if m["age"] is not None else ""
            c2.markdown(f"**{m['name']}**  \n<span style='color:gray;font-size:0.85em'>{age_txt}{m['phone'] or m['email'] or ''}</span>", unsafe_allow_html=True)
            flags = []
            if m["has_family"]:
                flags.append("👪")
            if m["note_count"]:
                flags.append(f"📝{m['note_count']}")
            c3.markdown(" ".join(flags))
            if st.button("Open", key=f"open_{m['ref_number']}", use_container_width=True):
                st.session_state.selected_ref = m["ref_number"]
                st.session_state.show_new_member = False
                st.rerun()


def render_new_member_form():
    with st.form("new_member_form", border=True):
        st.subheader("New member")
        suggested = db.suggest_next_ref()
        ref = st.text_input("Reference number", value=suggested)
        name = st.text_input("Full name")
        col1, col2 = st.columns(2)
        dob = col1.date_input("Date of birth", value=None, min_value=date(1900, 1, 1), max_value=date.today())
        phone = col2.text_input("Phone")
        email = st.text_input("Email")
        address = st.text_area("Address", height=70)
        submitted = st.form_submit_button("Create member")
        if submitted:
            if not ref.strip() or not name.strip():
                st.warning("Reference number and name are required.")
            elif db.ref_exists(ref.strip()):
                st.warning(f"Ref number {ref.strip()} is already in use.")
            else:
                db.create_member(ref.strip(), name.strip(), address, dob, phone, email)
                st.session_state.selected_ref = ref.strip()
                st.session_state.show_new_member = False
                st.rerun()


def render_member_detail(ref_number: str):
    m = db.get_member(ref_number)
    if not m:
        st.session_state.selected_ref = None
        st.rerun()
        return

    if st.button("← All members"):
        st.session_state.selected_ref = None
        st.rerun()

    with st.container(border=True):
        top1, top2 = st.columns([4, 1])
        top1.markdown(f"`{m['ref_number']}`  \n### {m['name']}")
        edit_mode = top2.toggle("Edit")

        if edit_mode:
            with st.form("edit_member_form"):
                name = st.text_input("Name", value=m["name"])
                col1, col2 = st.columns(2)
                dob = col1.date_input("Date of birth", value=m["dob"], min_value=date(1900, 1, 1), max_value=date.today())
                phone = col2.text_input("Phone", value=m["phone"] or "")
                email = st.text_input("Email", value=m["email"] or "")
                address = st.text_area("Address", value=m["address"] or "", height=70)
                if st.form_submit_button("Save changes"):
                    db.update_member(ref_number, name, address, dob, phone, email)
                    st.rerun()
            with st.popover("Delete member"):
                st.write(f"Delete **{m['name']}** ({ref_number}) permanently? Notes and family links go with it.")
                if st.button("Confirm delete", type="primary"):
                    db.delete_member(ref_number)
                    st.session_state.selected_ref = None
                    st.rerun()
        else:
            age_txt = f"{int(m['age'])} years old" if m["age"] is not None else "DOB not on file"
            dob_txt = m["dob"].strftime("%d %b %Y") if m["dob"] else "—"
            st.markdown(
                f"🎂 {dob_txt} ({age_txt})  \n"
                f"📞 {m['phone'] or '—'}  \n"
                f"✉️ {m['email'] or '—'}  \n"
                f"📍 {m['address'] or '—'}"
            )

    render_family_section(ref_number, m["name"])
    render_notes_section(ref_number)


def render_family_section(ref_number, member_name):
    st.markdown("#### 👪 Family connections")
    parents = db.get_parents(ref_number)
    children = db.get_children(ref_number)

    if parents:
        st.caption("Parent / guardian of this member")
        for p in parents:
            c1, c2 = st.columns([5, 1])
            c1.write(f"`{p['ref_number']}` {p['name']}")
            if c2.button("Remove", key=f"unlink_parent_{p['ref_number']}"):
                db.remove_family_link(p["ref_number"], ref_number)
                st.rerun()

    if children:
        st.caption("Children of this member")
        for c in children:
            c1, c2 = st.columns([5, 1])
            c1.write(f"`{c['ref_number']}` {c['name']}")
            if c2.button("Remove", key=f"unlink_child_{c['ref_number']}"):
                db.remove_family_link(ref_number, c["ref_number"])
                st.rerun()

    if not parents and not children:
        st.caption("No family links yet.")

    with st.form("link_family_form", border=False):
        col1, col2 = st.columns([2, 3])
        relation = col1.selectbox(
            "Relation",
            ["is a parent/guardian of this member", "is a child of this member"],
            label_visibility="collapsed",
        )
        query = col2.text_input("Search member", label_visibility="collapsed", placeholder="Search by name or ref…")
        submitted = st.form_submit_button("Search & show matches")

    if submitted and query:
        st.session_state["_family_query"] = query
        st.session_state["_family_relation"] = relation

    q = st.session_state.get("_family_query", "")
    rel = st.session_state.get("_family_relation", "")
    if q:
        exclude = {ref_number} | {p["ref_number"] for p in parents} | {c["ref_number"] for c in children}
        matches = db.search_members_excluding(q, exclude)
        for match in matches:
            c1, c2 = st.columns([5, 1])
            c1.write(f"`{match['ref_number']}` {match['name']}")
            if c2.button("Link", key=f"link_{match['ref_number']}"):
                if rel.startswith("is a parent"):
                    db.add_family_link(match["ref_number"], ref_number)
                else:
                    db.add_family_link(ref_number, match["ref_number"])
                st.session_state["_family_query"] = ""
                st.rerun()


def render_notes_section(ref_number):
    st.markdown("#### 📝 Notes")
    with st.form("add_note_form", clear_on_submit=True, border=False):
        note_text = st.text_area("Add a note", placeholder="Log a note about this member…", label_visibility="collapsed")
        if st.form_submit_button("Add note") and note_text.strip():
            db.add_note(ref_number, note_text.strip())
            st.rerun()

    notes = db.list_notes(ref_number)
    if not notes:
        st.caption("No notes yet.")
    for n in notes:
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            c1.caption(n["created_at"].strftime("%d %b %Y, %H:%M"))
            if c2.button("🗑️", key=f"del_note_{n['id']}"):
                db.delete_note(n["id"])
                st.rerun()
            st.write(n["note_text"])


# ============================================================== MINUTES ===

def render_minutes_list():
    if st.button("＋ New minutes"):
        new_id = db.create_minutes(date.today())
        st.session_state.selected_minutes_id = new_id
        st.rerun()

    items = db.list_minutes()
    if not items:
        st.info("No meeting minutes logged yet.")
        return

    for mm in items:
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            title = mm["title"] or "Untitled meeting"
            c1.markdown(f"**{title}**  \n<span style='color:gray;font-size:0.85em'>{mm['meeting_date'].strftime('%d %b %Y')} · {mm['attendee_count']} attendee(s)</span>", unsafe_allow_html=True)
            if c2.button("Open", key=f"open_min_{mm['id']}"):
                st.session_state.selected_minutes_id = mm["id"]
                st.rerun()


def render_minutes_detail(minutes_id: int):
    mm = db.get_minutes(minutes_id)
    if not mm:
        st.session_state.selected_minutes_id = None
        st.rerun()
        return

    if st.button("← All minutes"):
        st.session_state.selected_minutes_id = None
        st.rerun()

    with st.container(border=True):
        with st.form("edit_minutes_form"):
            title = st.text_input("Title", value=mm["title"])
            meeting_date = st.date_input("Date", value=mm["meeting_date"])
            content = st.text_area("Minutes", value=mm["content"], height=220,
                                    placeholder="Discussion points, decisions, action items…")
            if st.form_submit_button("Save"):
                db.update_minutes(minutes_id, meeting_date, title, content)
                st.rerun()

        with st.popover("Delete these minutes"):
            st.write("This can't be undone.")
            if st.button("Confirm delete", type="primary", key="del_minutes_confirm"):
                db.delete_minutes(minutes_id)
                st.session_state.selected_minutes_id = None
                st.rerun()

    st.markdown("#### 👪 Attendees")
    attendees = db.get_attendees(minutes_id)
    for a in attendees:
        c1, c2 = st.columns([5, 1])
        c1.write(f"`{a['ref_number']}` {a['name']}")
        if c2.button("Remove", key=f"rm_att_{a['ref_number']}"):
            db.remove_attendee(minutes_id, a["ref_number"])
            st.rerun()

    query = st.text_input("Add attendee", placeholder="Search member by name or ref…")
    if query:
        exclude = {a["ref_number"] for a in attendees}
        matches = db.search_members_excluding(query, exclude)
        for match in matches:
            c1, c2 = st.columns([5, 1])
            c1.write(f"`{match['ref_number']}` {match['name']}")
            if c2.button("Add", key=f"add_att_{match['ref_number']}"):
                db.add_attendee(minutes_id, match["ref_number"])
                st.rerun()


# ==================================================================== main =

if page == "Members":
    if st.session_state.selected_ref:
        render_member_detail(st.session_state.selected_ref)
    else:
        render_member_list()
else:
    if st.session_state.selected_minutes_id:
        render_minutes_detail(st.session_state.selected_minutes_id)
    else:
        render_minutes_list()
