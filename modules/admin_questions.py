"""
Multi-Domain Question Bank Admin Dashboard Module for Real MongoDB.
Provides comprehensive administrator operations:
- Full authentication gate
- Real-time question repository analytics (total, category-wise, field-wise, subject-wise, difficulty-wise)
- Add new question with dynamic multi-domain category/field/subject/topic selectors
- Edit existing questions and manage multi-domain fields
- Soft deletion and deactivation (toggle is_active)
- Bulk import questions (JSON / CSV)
- Duplicate question identification
- Advanced multi-filter search and pagination
"""
import json
import math
import streamlit as st
import pandas as pd

from database.taxonomy import (
    SUBJECTS,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    MULTI_DOMAIN_QUESTION_TYPES,
    get_category_names,
    get_fields_for_category,
    get_subjects_for_field,
    get_topics_for_field_subject,
    get_subtopics_for_topic,
    get_question_types_for_category,
    upsert_dynamic_category_entry,
)
from database.connection import (
    get_connection_details,
    test_and_set_mongo_uri,
    reset_connection,
)
from config.settings import MONGODB_URI
from database.collections import get_pyq_questions_collection, get_questions_collection, get_sources_collection
from question_sources.registry import probe_all_sources, sync_registry_to_mongodb
from services.pyq_service import (
    PYQ_PAPER_CATALOG,
    get_pyq_admin_stats,
    import_pyq_from_catalog,
    save_verified_pyq_manual,
)
from services.question_collector import run_comprehensive_online_expansion
from services.sync_scheduler import run_incremental_sync
from database.question_service import (
    add_new_question,
    update_existing_question,
    toggle_question_active_status,
    find_duplicate_questions,
    get_question_bank_statistics,
    bulk_import_questions,
    retrieve_questions,
    count_matching_questions,
)
from database.question_repository import (
    get_extended_question_stats,
    get_pending_verification_questions,
    approve_question,
    reject_question,
    export_question_bank,
)
from services.ingestion_pipeline import (
    run_ingestion_job,
    resume_ingestion_job,
    get_recent_ingestion_jobs,
    get_registered_sources,
)
from database.seed_questions import seed_database
from utils.session_manager import (
    is_admin_logged_in,
    get_current_admin,
    clear_admin_session,
    get_current_student,
    set_current_admin,
)
from utils.auth import authenticate_admin


def render_admin_questions_page():
    st.title("🛡️ Multi-Domain Question Bank Administration")
    st.markdown("Manage questions across all 8 career categories & 51 fields in **Real MongoDB**.")

    # ----------------- 1. ADMINISTRATOR AUTHENTICATION GATE -----------------
    if not is_admin_logged_in():
        st.divider()
        st.error("🛡️ **Administrator Privileges Required**")
        st.write(
            "Access to the Question Bank Administration console requires authorized administrator credentials. "
            "Students and unauthenticated users cannot edit repository content or run bulk operations."
        )

        current_student = get_current_student()
        if current_student:
            st.warning(
                f"⚠️ Signed in as student: **{current_student.get('name')}** (`{current_student.get('email')}`). "
                "Student accounts do not hold administrative privileges."
            )

        with st.container():
            st.markdown("#### 🔐 Administrator Sign In")
            with st.form("admin_login_auth_form"):
                admin_email = st.text_input("Administrator Email", placeholder="admin@yourdomain.com")
                admin_password = st.text_input("Administrator Password", type="password")
                submit_btn = st.form_submit_button("🛡️ Authenticate Administrator", use_container_width=True)

                if submit_btn:
                    with st.spinner("Verifying credentials..."):
                        ok, admin_doc, msg = authenticate_admin(admin_email, admin_password)
                    if ok and admin_doc:
                        set_current_admin(admin_doc)
                        st.success(f"🎉 {msg}")
                        st.rerun()
                    else:
                        st.error(f"Authentication failed: {msg}")

        st.info("💡 Sign in using the administrator credentials configured via environment variables (`ADMIN_EMAIL` / `ADMIN_PASSWORD`).")
        return

    # ----------------- 2. AUTHENTICATED ADMINISTRATOR WORKSPACE -----------------
    current_admin = get_current_admin()
    c_top1, c_top2 = st.columns([4, 1])
    with c_top1:
        st.success(f"🛡️ Logged in: **{current_admin.get('name', 'Admin')}** (`{current_admin.get('email')}`) | System Admin")
    with c_top2:
        if st.button("🚪 Sign Out (Admin)", use_container_width=True):
            clear_admin_session()
            st.rerun()

    # Admin-only Database Connection Status & Switching Panel
    db_details = get_connection_details()
    with st.expander("🗄️ Database Connection & Storage Management (Admin Only)", expanded=not db_details["is_connected"]):
        dc1, dc2, dc3 = st.columns(3)
        dc1.metric("Connection Status", "Connected" if db_details["is_connected"] else "Offline")
        dc2.metric("Host", db_details.get("host", "Unknown"))
        dc3.metric("Database", db_details.get("database", "Unknown"))
        if db_details["is_connected"]:
            st.caption(f"💾 **{db_details['badge_text']}** — Permanent MongoDB Storage Active")
        else:
            st.error(db_details.get("message", "Real MongoDB connection is offline."))

        admin_uri_input = st.text_input(
            "MongoDB Connection URI (Local or Cloud Atlas)",
            value=st.session_state.get("custom_mongo_uri", db_details.get("uri", MONGODB_URI)),
            key="admin_panel_uri_input",
            help="e.g. mongodb://localhost:27017 or mongodb+srv://user:pass@cluster0.mongodb.net/?retryWrites=true&w=majority",
        )
        ab1, ab2 = st.columns(2)
        with ab1:
            if st.button("🔄 Apply New URI / Switch Database", key="admin_btn_apply_uri", use_container_width=True):
                with st.spinner("Testing Real MongoDB connection..."):
                    ok_conn, msg_conn = test_and_set_mongo_uri(admin_uri_input)
                if ok_conn:
                    st.success(msg_conn)
                    st.rerun()
                else:
                    st.error(msg_conn)
        with ab2:
            if st.button("🔌 Retry Local MongoDB", key="admin_btn_retry_local", use_container_width=True):
                reset_connection()
                st.rerun()

    questions_col = get_questions_collection()
    if questions_col is None:
        st.error("Real MongoDB connection is offline. Please start MongoDB service or provide a valid Atlas URI.")
        return

    # ----------------- 3. REPOSITORY ANALYTICS & METRICS -----------------
    st.subheader("📊 Multi-Domain Question Bank Monitoring (Real MongoDB)")
    stats = get_extended_question_stats()
    pyq_stats_top = get_pyq_admin_stats()
    combined_total_db = stats["total_questions"] + pyq_stats_top.get("total", 0)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Questions in MongoDB", combined_total_db, help=f"Practice Bank: {stats['total_questions']} + Original PYQs: {pyq_stats_top.get('total', 0)}")
    m2.metric("Total MCQs (4-Opt)", stats.get("total_mcqs", 0))
    m3.metric("Total Subjective", stats.get("total_subjective", 0))
    m4.metric("Verified Original PYQs", pyq_stats_top.get("verified", 0))
    m5.metric("AI-Generated Practice Qs", stats.get("ai_generated_count", 0))

    last_coll = stats.get("last_seeding_date") or stats.get("last_collection_date")
    last_coll_str = last_coll.strftime("%Y-%m-%d %H:%M UTC") if hasattr(last_coll, "strftime") else (str(last_coll)[:16] if last_coll else "None yet")
    failed_pyq_cnt = sum(1 for j in (pyq_stats_top.get("recent_jobs") or []) if j.get("status") in ("failed", "manual_review_required"))

    m6, m7, m8, m9, m10 = st.columns(5)
    m6.metric("Pending Review", stats.get("pending_verification_count", 0))
    m7.metric("Duplicates Skipped", stats.get("total_duplicates_skipped", 0))
    m8.metric("Failed Sync / PYQ Jobs", stats.get("failed_jobs_count", 0) + failed_pyq_cnt)
    m9.metric("Fields Covered", len(stats.get("field_breakdown", {})))
    m10.metric("Last Successful Sync", last_coll_str)

    with st.expander("📈 Category, Field, Subject, Topic, Difficulty, Format & Source Distributions", expanded=False):
        c_cat, c_fld = st.columns(2)
        with c_cat:
            st.markdown("##### Category-wise Question Counts")
            if stats.get("category_breakdown"):
                st.dataframe(pd.DataFrame([
                    {"Category": k, "Count": v} for k, v in stats["category_breakdown"].items()
                ]), use_container_width=True, hide_index=True)
            else:
                st.info("No questions in database yet.")

        with c_fld:
            st.markdown("##### Career Field-wise Question Counts")
            if stats.get("field_breakdown"):
                st.dataframe(pd.DataFrame([
                    {"Career Field": k, "Count": v} for k, v in stats["field_breakdown"].items()
                ]), use_container_width=True, hide_index=True)
            else:
                st.info("No questions in database yet.")

        c_sub, c_diff, c_src = st.columns(3)
        with c_sub:
            st.markdown("##### Subject-wise Question Counts")
            if stats["subject_breakdown"]:
                st.dataframe(pd.DataFrame([
                    {"Subject / Area": k, "Question Count": v} for k, v in stats["subject_breakdown"].items()
                ]), use_container_width=True, hide_index=True)

        with c_diff:
            st.markdown("##### Difficulty-wise Question Counts")
            if stats["difficulty_breakdown"]:
                st.dataframe(pd.DataFrame([
                    {"Difficulty Level": k, "Count": v} for k, v in stats["difficulty_breakdown"].items()
                ]), use_container_width=True, hide_index=True)

        with c_src:
            st.markdown("##### Source-wise Question Counts")
            if stats.get("source_breakdown"):
                st.dataframe(pd.DataFrame([
                    {"Source": k, "Count": v} for k, v in stats["source_breakdown"].items()
                ]), use_container_width=True, hide_index=True)

        c_top, c_fmt = st.columns(2)
        with c_top:
            st.markdown("##### Top Topics Covered")
            if stats.get("topic_breakdown"):
                st.dataframe(pd.DataFrame([
                    {"Topic": k, "Count": v} for k, v in stats["topic_breakdown"].items()
                ]), use_container_width=True, hide_index=True)
        with c_fmt:
            st.markdown("##### Format-wise Question Counts")
            if stats.get("format_breakdown"):
                st.dataframe(pd.DataFrame([
                    {"Format / Type": k, "Count": v} for k, v in stats["format_breakdown"].items()
                ]), use_container_width=True, hide_index=True)

    st.divider()

    # ----------------- 4. ADMIN TABS -----------------
    tab_browse, tab_collect, tab_pyq, tab_verify, tab_add, tab_edit, tab_import, tab_dups, tab_seed = st.tabs([
        "📚 Browse & Filter",
        "🤖 Bulk Collection & Sources",
        "📜 PYQ Papers & Imports",
        "⚖️ Verify Online Questions",
        "➕ Add Question",
        "✏️ Edit & Deactivate",
        "📥 Bulk Import",
        "🔍 Duplicate Detection",
        "🌱 Database Seeding",
    ])

    category_names = get_category_names()

    # ----------------- TAB 1: BROWSE & FILTER WITH PAGINATION -----------------
    with tab_browse:
        st.subheader("🔍 Search & Filter Multi-Domain Repository")
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            br_cat = st.selectbox("Category Filter", ["All Categories"] + category_names, key="br_cat")
        with fc2:
            fields_for_cat = get_fields_for_category(br_cat) if br_cat != "All Categories" else []
            br_field = st.selectbox("Career Field Filter", ["All Fields"] + fields_for_cat, key="br_field")
        with fc3:
            if br_field != "All Fields":
                subjs_for_br = get_subjects_for_field(br_cat, br_field)
            else:
                subjs_for_br = SUBJECTS
            br_sub = st.selectbox("Subject / Area Filter", ["All Subjects"] + subjs_for_br, key="br_subj")

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            br_diff = st.selectbox("Difficulty Filter", ["All Difficulties"] + DIFFICULTY_LEVELS, key="br_diff")
        with f2:
            qtypes_br = get_question_types_for_category(br_cat) if br_cat != "All Categories" else MULTI_DOMAIN_QUESTION_TYPES
            br_type = st.selectbox("Question Type Filter", ["All Types"] + qtypes_br, key="br_type")
        with f3:
            br_status = st.selectbox("Status", ["Active Only", "All (Including Deactivated)", "Deactivated Only"], key="br_status")
        with f4:
            br_search = st.text_input("Keyword Search", "", placeholder="text, tag, or ID", key="br_search")

        is_act_val = True
        if br_status == "All (Including Deactivated)":
            is_act_val = None
        elif br_status == "Deactivated Only":
            is_act_val = False

        total_matching = count_matching_questions(
            field_category=br_cat,
            specific_field=br_field,
            subjects=br_sub,
            difficulties=br_diff,
            question_types=br_type,
            is_active=is_act_val,
            search_query=br_search,
        )

        page_size = 20
        total_pages = max(1, math.ceil(total_matching / page_size))
        p_c1, p_c2 = st.columns([3, 1])
        with p_c1:
            st.caption(f"Found **{total_matching}** matching questions in Real MongoDB (Showing max {page_size} per page).")
        with p_c2:
            page_num = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1, key="br_page")

        questions_list = retrieve_questions(
            field_category=br_cat,
            specific_field=br_field,
            subjects=br_sub,
            difficulties=br_diff,
            question_types=br_type,
            is_active=is_act_val,
            search_query=br_search,
            shuffle=False,
            skip=(int(page_num) - 1) * page_size,
            limit=page_size,
        )

        if questions_list:
            table_rows = []
            for q in questions_list:
                table_rows.append({
                    "ID": q.get("question_id", "N/A"),
                    "Category": q.get("field_category") or "Technical and IT",
                    "Field": q.get("specific_field") or "General",
                    "Subject": q.get("subject", "N/A"),
                    "Topic": q.get("topic", "N/A"),
                    "Difficulty": q.get("difficulty", "N/A"),
                    "Type": q.get("question_type", "N/A"),
                    "Question": q.get("question", "")[:70] + ("..." if len(q.get("question", "")) > 70 else ""),
                    "Status": "🟢 Active" if q.get("is_active", True) else "🔴 Inactive",
                })
            st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No questions matching the selected filter criteria.")

    # ----------------- TAB 1B: LARGE-SCALE ONLINE COLLECTION, JOBS, SOURCES, TAXONOMY & EXPORT -----------------
    with tab_collect:
        st.subheader("🤖 Large-Scale Multi-Domain Question Collection & Automation")
        st.caption(
            "Continuously expand the centralized Real MongoDB question bank across all 8 career domains, "
            "retry interrupted jobs from their checkpoint, manage custom categories, or export the repository."
        )

        sources_list = get_registered_sources()
        source_names = [s.get("name") for s in sources_list if s.get("name")]

        col_mode, col_cat, col_fld = st.columns(3)
        with col_mode:
            coll_mode = st.selectbox(
                "Collection Scope *",
                ["Bulk (All Categories)", "By Category", "By Field", "By Subject", "By Difficulty"],
                key="coll_mode_sel",
            )
        with col_cat:
            coll_cat = st.selectbox(
                "Target Category",
                category_names,
                key="coll_cat_sel",
                disabled=(coll_mode == "Bulk (All Categories)"),
            )
        with col_fld:
            coll_fields_avail = get_fields_for_category(coll_cat)
            coll_field = st.selectbox(
                "Target Career Field",
                coll_fields_avail,
                key="coll_fld_sel",
                disabled=(coll_mode in ("Bulk (All Categories)", "By Category", "By Difficulty")),
            )

        col_s1, col_s2, col_s3, col_s4 = st.columns(4)
        with col_s1:
            coll_subjs = get_subjects_for_field(coll_cat, coll_field)
            coll_subj = st.selectbox(
                "Target Subject",
                ["All Subjects"] + coll_subjs,
                key="coll_subj_sel",
                disabled=(coll_mode not in ("By Field", "By Subject")),
            )
        with col_s2:
            coll_diff = st.selectbox(
                "Target Difficulty",
                ["All Difficulties"] + DIFFICULTY_LEVELS,
                key="coll_diff_sel",
            )
        with col_s3:
            coll_batch = st.number_input("Batch Size / Target", min_value=2, max_value=15, value=5, key="coll_batch_n")
        with col_s4:
            coll_targets_cap = st.number_input("Max Target Checkpoints", min_value=1, max_value=30, value=6, key="coll_cap_n")

        sel_sources = st.multiselect(
            "Online Sources to Query",
            source_names,
            default=source_names[:4] if len(source_names) >= 4 else source_names,
            key="coll_sources_sel",
        )

        b_c1, b_c2 = st.columns(2)
        with b_c1:
            start_bulk_btn = st.button("🚀 Start Online Collection Job", use_container_width=True, type="primary")
        with b_c2:
            fetch_new_btn = st.button("🌐 Fetch New Batch (All Difficulties)", use_container_width=True)

        if start_bulk_btn or fetch_new_btn:
            chosen_subj = None if coll_subj == "All Subjects" else coll_subj
            chosen_diff = None if (coll_diff == "All Difficulties" or fetch_new_btn) else coll_diff
            with st.spinner("Running checkpointed multi-domain ingestion into Real MongoDB..."):
                job_res = run_ingestion_job(
                    mode=coll_mode,
                    field_category=coll_cat if coll_mode != "Bulk (All Categories)" else None,
                    specific_field=coll_field if coll_mode in ("By Field", "By Subject") else None,
                    subject=chosen_subj,
                    difficulty=chosen_diff,
                    selected_sources=sel_sources or None,
                    batch_size=int(coll_batch),
                    max_targets=int(coll_targets_cap),
                    triggered_by=current_admin.get("email", "admin"),
                )
            if job_res.get("success"):
                st.success(
                    f"✅ Job `{job_res['job_id']}` ({job_res['status']}): Processed {job_res['processed_targets']}/{job_res['total_targets']} targets | "
                    f"Collected `{job_res['collected_count']}` | Saved New `{job_res['saved_count']}` | "
                    f"Duplicates Skipped `{job_res['duplicates_skipped']}` | Rejected `{job_res['rejected_count']}`."
                )
            else:
                st.warning(f"⚠️ Job finished with status `{job_res.get('status', 'partial')}`: {job_res.get('error', '')}")

        st.divider()
        st.markdown("##### 📋 Ingestion Jobs History & Failed-Job Recovery")
        jobs_hist = get_recent_ingestion_jobs(limit=10)
        if jobs_hist:
            st.dataframe(pd.DataFrame([
                {
                    "Job ID": j.get("job_id"),
                    "Mode": j.get("mode"),
                    "Scope": j.get("target_field") or j.get("target_category") or "All Categories",
                    "Status": j.get("status"),
                    "Progress": f"{j.get('processed_targets', 0)}/{j.get('total_targets', 0)}",
                    "Collected": j.get("collected_count", 0),
                    "Saved New": j.get("saved_count", 0),
                    "Duplicates": j.get("duplicates_skipped", 0),
                    "Last Checkpoint": j.get("last_checkpoint_field") or "-",
                }
                for j in jobs_hist
            ]), use_container_width=True, hide_index=True)

            resumable_jobs = [j["job_id"] for j in jobs_hist if j.get("status") in ("failed", "partial", "running")]
            if resumable_jobs:
                rj1, rj2 = st.columns([3, 1])
                with rj1:
                    retry_jid = st.selectbox("Select Partial/Failed Job to Resume from Checkpoint", resumable_jobs, key="retry_jid_sel")
                with rj2:
                    if st.button("🔄 Retry / Resume Job", use_container_width=True):
                        with st.spinner(f"Resuming {retry_jid} from saved checkpoint..."):
                            r_res = resume_ingestion_job(retry_jid)
                        st.success(f"Resumed `{retry_jid}`: Saved `{r_res.get('saved_count', 0)}` total new questions.")
                        st.rerun()
        else:
            st.info("No collection jobs recorded yet. Launch a job above to populate MongoDB.")

        st.divider()
        c_src_tbl, c_tax_mgr = st.columns(2)
        with c_src_tbl:
            st.markdown("##### 🌐 Registered Permitted Online Sources")
            if sources_list:
                st.dataframe(pd.DataFrame([
                    {
                        "Provider": s.get("name"),
                        "Type": s.get("source_type"),
                        "Key Needed": "Yes (.env)" if s.get("requires_key") else "No (Open API)",
                        "Enabled": "🟢 Yes" if s.get("enabled", True) else "🟡 Unconfigured",
                        "Batches Saved": s.get("total_collected", 0),
                    }
                    for s in sources_list
                ]), use_container_width=True, hide_index=True)

        with c_tax_mgr:
            st.markdown("##### 🗂️ Add Custom Field / Subject / Topics (No Code Change)")
            with st.form("form_dynamic_taxonomy", clear_on_submit=True):
                tx_cat = st.selectbox("Career Category *", category_names, key="tx_cat")
                tx_fld = st.text_input("Career Field Name *", placeholder="e.g. Robotics Engineering")
                tx_sub = st.text_input("Subject / Interview Area *", placeholder="e.g. Kinematics & Control")
                tx_tops = st.text_input("Topics (comma-separated)", placeholder="e.g. PID Control, Inverse Kinematics")
                if st.form_submit_button("➕ Save Custom Taxonomy to MongoDB", use_container_width=True):
                    if not tx_fld.strip() or not tx_sub.strip():
                        st.error("Please provide both Field Name and Subject.")
                    else:
                        t_list = [x.strip() for x in tx_tops.split(",") if x.strip()] or ["Core Concepts", "Practical Applications"]
                        if upsert_dynamic_category_entry(tx_cat, tx_fld.strip(), tx_sub.strip(), t_list):
                            st.success(f"✅ Added `{tx_fld}` → `{tx_sub}` to MongoDB `question_categories`!")
                            st.rerun()

        st.divider()
        st.markdown("##### 🔗 Online Discovery Source Registry & Synchronization")
        sy1, sy2, sy3, sy4 = st.columns(4)
        with sy1:
            if st.button("🔄 Sync Sources Now", use_container_width=True, key="adm_sync_now"):
                with st.spinner("Running incremental sync across all registered online sources..."):
                    s_res = run_incremental_sync(per_source_limit=15, triggered_by=current_admin.get("email", "admin"))
                if s_res.get("success"):
                    st.success(f"✅ Synced! Inserted `{s_res.get('inserted', 0)}` new questions (Duplicates skipped: `{s_res.get('duplicates_skipped', 0)}`).")
                    st.rerun()
                else:
                    st.warning(s_res.get("error", "Sync did not complete."))
        with sy2:
            if st.button("🚀 Full Multi-Source Expansion", use_container_width=True, type="primary", key="adm_full_expand"):
                with st.spinner("Collecting from StackExchange, BharatBoard, SBI PDF, OpenTDB & IIT GATE PYQs..."):
                    ex_res = run_comprehensive_online_expansion()
                st.success(
                    f"✅ Expansion done! Practice Inserted `{ex_res.get('total_inserted', 0)}`, "
                    f"Original PYQs Inserted `{ex_res.get('pyq_inserted', 0)}`, "
                    f"Duplicates Skipped `{ex_res.get('total_duplicates', 0) + ex_res.get('pyq_duplicates', 0)}`."
                )
                st.rerun()
        with sy3:
            if st.button("🔍 Probe All Connections", use_container_width=True, key="adm_probe_now"):
                with st.spinner("Checking HTTP/robots/TLS status of all 19 registered portals..."):
                    probe_all_sources()
                st.success("✅ Source telemetry refreshed in MongoDB `question_sources`.")
                st.rerun()
        with sy4:
            if st.button("🔁 Retry Failed Connections", use_container_width=True, key="adm_retry_failed"):
                with st.spinner("Retrying failed/untested source connections..."):
                    r_res = run_incremental_sync(retry_failed=True, per_source_limit=15, triggered_by=current_admin.get("email", "admin"))
                if r_res.get("success"):
                    st.success(f"✅ Retry finished. Inserted: `{r_res.get('inserted', 0)}`.")
                    st.rerun()
                else:
                    st.warning(r_res.get("error", "Retry failed."))

        sync_registry_to_mongodb(probe=False)
        src_col = get_sources_collection()
        reg_sources = list(src_col.find({}, {"_id": 0}).sort("source_id", 1)) if src_col is not None else []
        if reg_sources:
            st.dataframe(pd.DataFrame([
                {
                    "Source ID": str(s.get("source_id") or "-"),
                    "Source Name": str(s.get("source_name") or s.get("name") or "-"),
                    "Method": str(s.get("access_method") or s.get("source_type") or "-"),
                    "Connection": str(s.get("connection_status") or "not_checked"),
                    "HTTP": str(s.get("http_status") if s.get("http_status") is not None else "-"),
                    "Imported": int(s.get("imported_count") or 0),
                    "Last Sync": str(s.get("last_sync_at") or s.get("last_checked_at") or "-")[:19],
                    "Notes": str(s.get("error_message") or "")[:90],
                }
                for s in reg_sources
            ]), use_container_width=True, hide_index=True)

        st.divider()
        st.markdown("##### 📤 Export Centralized Question Bank (Live MongoDB Query)")
        ex1, ex2, ex3 = st.columns([2, 1, 1])
        with ex1:
            exp_cat = st.selectbox("Filter Export by Category", ["All Categories"] + category_names, key="exp_cat_sel")
        with ex2:
            exp_status = st.selectbox("Verification Filter", ["All", "Approved", "Pending"], key="exp_ver_sel")
        with ex3:
            exp_docs = export_question_bank(
                field_category=None if exp_cat == "All Categories" else exp_cat,
                verification_status=None if exp_status == "All" else exp_status,
                limit=1000,
            )
            st.download_button(
                "⬇️ Download JSON Export",
                data=json.dumps(exp_docs, indent=2, default=str),
                file_name="ai_interview_question_bank.json",
                mime="application/json",
                use_container_width=True,
                disabled=(len(exp_docs) == 0),
            )

    # ----------------- TAB 2: VERIFY ONLINE-FETCHED QUESTIONS -----------------
    with tab_verify:
        st.subheader("⚖️ Online Question Review & Verification Queue")
        st.caption(
            "Review newly fetched online questions, verify or author expected interview answers, "
            "correct classification metadata, and approve or reject candidates."
        )

        vq1, vq2, vq3 = st.columns(3)
        with vq1:
            ver_status_opt = st.selectbox(
                "Queue Filter",
                ["Pending", "Approved", "Rejected", "All"],
                key="ver_status_filter",
            )
        with vq2:
            ver_cat_opt = st.selectbox("Category", ["All Categories"] + category_names, key="ver_cat_filter")
        with vq3:
            ver_fields = get_fields_for_category(ver_cat_opt) if ver_cat_opt != "All Categories" else []
            ver_field_opt = st.selectbox("Career Field", ["All Fields"] + ver_fields, key="ver_field_filter")

        queue_items = get_pending_verification_questions(
            field_category=ver_cat_opt,
            specific_field=ver_field_opt,
            verification_status=ver_status_opt,
            limit=20,
        )

        if not queue_items:
            st.success("🎉 No questions in this verification queue right now.")
        else:
            st.caption(f"Showing **{len(queue_items)}** question(s) in `{ver_status_opt}` queue:")
            for q_item in queue_items:
                qid_v = q_item.get("question_id", "N/A")
                src_n = q_item.get("source_name") or "Unknown Source"
                src_u = q_item.get("source_url") or ""
                v_state = q_item.get("verification_status", "Pending")
                badge_v = "✅ Approved" if (q_item.get("verified") or v_state in ("Approved", "approved")) else ("🚫 Rejected" if v_state in ("Rejected", "rejected") else "⏳ Pending")

                with st.expander(f"{badge_v} | [{qid_v}] {q_item.get('specific_field', 'General')} — {q_item.get('question', '')[:85]}..."):
                    st.markdown(f"**Question:** {q_item.get('question', '')}")
                    st.caption(
                        f"Source: **{src_n}** | URL: {src_u or 'N/A'} | "
                        f"Type: `{q_item.get('question_type')}` | Difficulty: `{q_item.get('difficulty')}`"
                    )

                    with st.form(f"verify_form_{qid_v}"):
                        vc0, vc1, vc2, vc3 = st.columns(4)
                        with vc0:
                            curr_cat_v = q_item.get("field_category") or "Technical and IT"
                            cat_idx_v = category_names.index(curr_cat_v) if curr_cat_v in category_names else 0
                            v_cat = st.selectbox("Category", category_names, index=cat_idx_v, key=f"vcat_{qid_v}")
                        with vc1:
                            v_fld = st.text_input("Specific Field", value=q_item.get("specific_field") or "", key=f"vf_{qid_v}")
                        with vc2:
                            v_sub = st.text_input("Subject / Area", value=q_item.get("subject", ""), key=f"vs_{qid_v}")
                        with vc3:
                            v_top = st.text_input("Topic", value=q_item.get("topic", ""), key=f"vt_{qid_v}")

                        vd1, vd2 = st.columns(2)
                        with vd1:
                            curr_d = q_item.get("difficulty", "Intermediate")
                            d_idx = DIFFICULTY_LEVELS.index(curr_d) if curr_d in DIFFICULTY_LEVELS else 1
                            v_diff = st.selectbox("Difficulty", DIFFICULTY_LEVELS, index=d_idx, key=f"vd_{qid_v}")
                        with vd2:
                            curr_qt = q_item.get("question_type", "Conceptual Questions")
                            qt_idx = MULTI_DOMAIN_QUESTION_TYPES.index(curr_qt) if curr_qt in MULTI_DOMAIN_QUESTION_TYPES else 0
                            v_qtype = st.selectbox("Question Type", MULTI_DOMAIN_QUESTION_TYPES, index=qt_idx, key=f"vqt_{qid_v}")

                        v_ans = st.text_area(
                            "Expected / Verified Answer",
                            value=q_item.get("expected_answer") or q_item.get("correct_answer") or "",
                            key=f"va_{qid_v}",
                            height=80,
                        )
                        v_exp = st.text_area(
                            "Explanation / Rubric Guidance",
                            value=q_item.get("explanation") or "",
                            key=f"ve_{qid_v}",
                            height=70,
                        )

                        vb1, vb2 = st.columns(2)
                        with vb1:
                            btn_app = st.form_submit_button("✅ Save & Approve Question", use_container_width=True, type="primary")
                        with vb2:
                            btn_rej = st.form_submit_button("🚫 Reject & Deactivate", use_container_width=True)

                        if btn_app:
                            if not v_ans.strip():
                                st.error("Please provide a verified Expected Answer before approving.")
                            else:
                                ok_a, msg_a = approve_question(
                                    qid_v,
                                    updates={
                                        "field_category": v_cat,
                                        "specific_field": v_fld.strip() or None,
                                        "subject": v_sub.strip(),
                                        "topic": v_top.strip(),
                                        "difficulty": v_diff,
                                        "question_type": v_qtype,
                                        "expected_answer": v_ans.strip(),
                                        "correct_answer": v_ans.strip(),
                                        "explanation": v_exp.strip(),
                                    },
                                    reviewer_email=current_admin.get("email", "admin"),
                                )
                                st.success(msg_a) if ok_a else st.error(msg_a)
                                if ok_a:
                                    st.rerun()
                        elif btn_rej:
                            ok_r, msg_r = reject_question(
                                qid_v,
                                reason="Rejected during administrator review.",
                                reviewer_email=current_admin.get("email", "admin"),
                            )
                            st.warning(msg_r) if ok_r else st.error(msg_r)
                            if ok_r:
                                st.rerun()

    # ----------------- TAB 3: ADD NEW QUESTION -----------------
    with tab_add:
        st.subheader("➕ Author New Multi-Domain Interview Question")

        # Dynamic cascade outside form so dropdowns update immediately on selection
        ac1, ac2, ac3 = st.columns(3)
        with ac1:
            new_category = st.selectbox("1. Interview Category *", category_names, key="add_cat")
        with ac2:
            cat_fields = get_fields_for_category(new_category)
            new_field = st.selectbox("2. Specific Career Field *", cat_fields, key="add_field")
        with ac3:
            field_subjs = get_subjects_for_field(new_category, new_field)
            new_subject_sel = st.selectbox("3. Subject / Area *", field_subjs + ["Custom Subject..."], key="add_subj_sel")

        if new_subject_sel == "Custom Subject...":
            new_subject = st.text_input("Enter Custom Subject Name *", key="add_subj_custom").strip()
            topics_avail = ["Core Concepts", "Practical Scenarios", "Fundamentals"]
        else:
            new_subject = new_subject_sel
            topics_avail = get_topics_for_field_subject(new_field, new_subject)

        with st.form("form_add_new_question", clear_on_submit=True):
            a_col1, a_col2 = st.columns(2)
            with a_col1:
                new_topic = st.selectbox("4. Topic *", topics_avail + ["Custom Topic..."], key="add_top")
                custom_topic = st.text_input("If Custom Topic, specify here:", key="add_top_custom")
                new_diff = st.selectbox("5. Difficulty Level *", DIFFICULTY_LEVELS, key="add_diff")

            with a_col2:
                rel_qtypes = get_question_types_for_category(new_category)
                new_qtype = st.selectbox("6. Question Type *", rel_qtypes, key="add_type")
                new_qid = st.text_input("Custom Question ID (Leave empty to auto-generate)", placeholder="e.g. UPSC-POL-001")
                c_t1, c_t2 = st.columns(2)
                with c_t1:
                    new_marks = st.number_input("Marks", min_value=1, max_value=20, value=5)
                with c_t2:
                    new_time = st.number_input("Est. Time (Min)", min_value=1, max_value=60, value=5)

            new_tags_str = st.text_input("Tags (comma separated)", placeholder="e.g. upsc, governance, ethics")
            new_qtext = st.text_area("Question Prompt *", placeholder="Type the complete interview question...", height=90)

            st.markdown("##### Multiple Choice Options (Only if Question Type is MCQ):")
            opt_c1, opt_c2 = st.columns(2)
            with opt_c1:
                opt_a = st.text_input("Option A", placeholder="A) First option")
                opt_b = st.text_input("Option B", placeholder="B) Second option")
            with opt_c2:
                opt_c = st.text_input("Option C", placeholder="C) Third option")
                opt_d = st.text_input("Option D", placeholder="D) Fourth option")

            new_expected = st.text_area("Expected Answer / Correct Answer *", placeholder="Canonical answer or key evaluation points...", height=80)
            new_sample = st.text_area("Sample Answer (Optional Ideal Spoken Response)", placeholder="Model response demonstrating strong delivery...", height=70)
            new_explanation = st.text_area("Explanation / Evaluation Guidance *", placeholder="Explain why this answer is strong and what panels look for...", height=80)

            with st.expander("💻 Optional Coding / Formula Details"):
                new_code = st.text_area("Sample Code / Formula")
                new_output = st.text_input("Expected Output")
                time_comp = st.text_input("Time Complexity")
                space_comp = st.text_input("Space Complexity")

            submit_new_q = st.form_submit_button("💾 Save Question to Real MongoDB", use_container_width=True)

            if submit_new_q:
                final_topic = custom_topic.strip() if new_topic == "Custom Topic..." else new_topic
                options_list = [o.strip() for o in [opt_a, opt_b, opt_c, opt_d] if o.strip()] if "MCQ" in new_qtype else []
                tags_list = [t.strip().lower() for t in new_tags_str.split(",") if t.strip()]

                doc_to_save = {
                    "question_id": new_qid.strip(),
                    "field_category": new_category,
                    "specific_field": new_field,
                    "subject": new_subject,
                    "topic": final_topic,
                    "subtopic": final_topic,
                    "difficulty": new_diff,
                    "question_type": new_qtype,
                    "target_role": new_field,
                    "question": new_qtext.strip(),
                    "options": options_list if options_list else None,
                    "correct_answer": new_expected.strip(),
                    "expected_answer": new_expected.strip(),
                    "sample_answer": new_sample.strip() or new_expected.strip(),
                    "answer": new_expected.strip(),
                    "explanation": new_explanation.strip(),
                    "sample_code": new_code.strip() if new_code.strip() else None,
                    "expected_output": new_output.strip() if new_output.strip() else None,
                    "time_complexity": time_comp.strip() if time_comp.strip() else None,
                    "space_complexity": space_comp.strip() if space_comp.strip() else None,
                    "tags": tags_list,
                    "marks": int(new_marks),
                    "estimated_time": int(new_time),
                    "is_active": True,
                }

                if not new_subject or not final_topic or not new_qtext.strip() or not new_expected.strip():
                    st.error("Please fill in Subject, Topic, Question Prompt, and Expected/Correct Answer.")
                else:
                    success, save_msg, _ = add_new_question(doc_to_save)
                    if success:
                        st.success(save_msg)
                        st.rerun()
                    else:
                        st.error(save_msg)

    # ----------------- TAB 3: EDIT & DEACTIVATE -----------------
    with tab_edit:
        st.subheader("✏️ Edit Existing Question or Soft-Delete")
        target_qid = st.text_input("Enter Question ID to Edit or Manage", placeholder="e.g. UPSC-BEG-001 or PY-BEG-001")

        if target_qid.strip():
            found_q = questions_col.find_one({"question_id": target_qid.strip()})
            if not found_q:
                st.warning(f"No question found with ID '{target_qid.strip()}'.")
            else:
                curr_active = found_q.get("is_active", True)
                status_badge = "🟢 ACTIVE" if curr_active else "🔴 DEACTIVATED"
                st.info(
                    f"Editing: **{found_q.get('question_id')}** | Field: **{found_q.get('specific_field', 'N/A')}** | "
                    f"Subject: **{found_q.get('subject')}** | Status: **{status_badge}**"
                )

                with st.form("form_edit_question"):
                    curr_cat = found_q.get("field_category") or "Technical and IT"
                    cat_idx = category_names.index(curr_cat) if curr_cat in category_names else 0
                    e_cat = st.selectbox("Interview Category", category_names, index=cat_idx)
                    e_field = st.text_input("Specific Career Field", value=found_q.get("specific_field") or "")
                    e_sub = st.text_input("Subject / Area", value=found_q.get("subject", ""))
                    e_top = st.text_input("Topic", value=found_q.get("topic", ""))
                    e_diff = st.selectbox("Difficulty", DIFFICULTY_LEVELS, index=DIFFICULTY_LEVELS.index(found_q.get("difficulty")) if found_q.get("difficulty") in DIFFICULTY_LEVELS else 0)
                    qtypes_all = MULTI_DOMAIN_QUESTION_TYPES
                    e_qtype = st.selectbox("Question Type", qtypes_all, index=qtypes_all.index(found_q.get("question_type")) if found_q.get("question_type") in qtypes_all else 0)

                    e_question = st.text_area("Question Text", value=found_q.get("question", ""), height=90)
                    e_ans = st.text_area("Expected / Correct Answer", value=found_q.get("expected_answer") or found_q.get("correct_answer") or found_q.get("answer", ""), height=80)
                    e_sample = st.text_area("Sample Answer", value=found_q.get("sample_answer") or "", height=70)
                    e_exp = st.text_area("Explanation", value=found_q.get("explanation", ""), height=80)

                    save_edit_btn = st.form_submit_button("💾 Update Question in Real MongoDB", use_container_width=True)

                    if save_edit_btn:
                        update_payload = {
                            "field_category": e_cat,
                            "specific_field": e_field.strip() or None,
                            "subject": e_sub.strip(),
                            "topic": e_top.strip(),
                            "difficulty": e_diff,
                            "question_type": e_qtype,
                            "question": e_question.strip(),
                            "correct_answer": e_ans.strip(),
                            "expected_answer": e_ans.strip(),
                            "sample_answer": e_sample.strip(),
                            "answer": e_ans.strip(),
                            "explanation": e_exp.strip(),
                        }
                        ok, u_msg = update_existing_question(target_qid.strip(), update_payload)
                        if ok:
                            st.success(u_msg)
                            st.rerun()
                        else:
                            st.error(u_msg)

                st.divider()
                st.markdown("##### 🗑️ Soft-Deletion & Deactivation Control")
                if curr_active:
                    if st.button("🚫 Deactivate (Soft-Delete) Question", use_container_width=True):
                        ok, d_msg = toggle_question_active_status(target_qid.strip(), False)
                        st.success(d_msg) if ok else st.error(d_msg)
                        if ok:
                            st.rerun()
                else:
                    if st.button("✅ Reactivate Question", use_container_width=True):
                        ok, r_msg = toggle_question_active_status(target_qid.strip(), True)
                        st.success(r_msg) if ok else st.error(r_msg)
                        if ok:
                            st.rerun()

    # ----------------- TAB 4: BULK IMPORT -----------------
    with tab_import:
        st.subheader("📥 Bulk Import Multi-Domain Questions into Real MongoDB")
        st.markdown(
            "Upload a JSON or CSV file containing interview questions (`question_id`, `field_category`, "
            "`specific_field`, `subject`, `topic`, `difficulty`, `question_type`, `question`, `expected_answer`, `explanation`)."
        )

        uploaded_file = st.file_uploader("Upload Question Bank File", type=["json", "csv"])
        skip_dups = st.checkbox("Skip existing questions (Prevent overwrites)", value=True)

        if uploaded_file is not None:
            if st.button("🚀 Process and Ingest into MongoDB", use_container_width=True):
                parsed_questions = []
                try:
                    if uploaded_file.name.endswith(".json"):
                        content = uploaded_file.read().decode("utf-8")
                        parsed_questions = json.loads(content)
                        if not isinstance(parsed_questions, list):
                            st.error("JSON file must contain an array of question objects.")
                            parsed_questions = []
                    elif uploaded_file.name.endswith(".csv"):
                        df_upload = pd.read_csv(uploaded_file)
                        parsed_questions = df_upload.to_dict(orient="records")
                except Exception as ex:
                    st.error(f"Error parsing file: {ex}")
                    parsed_questions = []

                if parsed_questions:
                    with st.spinner(f"Ingesting {len(parsed_questions)} questions into Real MongoDB..."):
                        import_res = bulk_import_questions(parsed_questions, skip_existing=skip_dups)
                    if import_res["success"]:
                        st.success(f"🎉 Bulk Import Complete! Inserted: {import_res['inserted']}, Skipped: {import_res['skipped']}.")
                        st.rerun()
                    else:
                        st.warning(f"Imported: {import_res['inserted']}, Skipped: {import_res['skipped']}, Errors: {len(import_res['errors'])}")
                        for err in import_res["errors"][:5]:
                            st.error(err)

    # ----------------- TAB 5: DUPLICATE DETECTION -----------------
    with tab_dups:
        st.subheader("🔍 Detect Duplicate Questions in MongoDB")
        if st.button("🔎 Scan for Duplicates Now", use_container_width=True):
            with st.spinner("Scanning Real MongoDB for duplicate question text..."):
                dups = find_duplicate_questions()

            if not dups:
                st.success("✅ Clean Repository! No duplicate questions found in MongoDB.")
            else:
                st.warning(f"⚠️ Found {len(dups)} question group(s) with duplicate text:")
                for d in dups:
                    with st.expander(f"Duplicate Group ({d.get('count')} occurrences): {d.get('sample_question', '')[:70]}..."):
                        st.write(f"**Question IDs:** `{', '.join(d.get('question_ids', []))}`")
                        st.write(f"**Subjects:** `{', '.join(set(d.get('subjects', [])))}`")
                        st.write(f"**Text:** {d.get('sample_question')}")

    # ----------------- TAB 6: SEEDING -----------------
    with tab_seed:
        st.subheader("🌱 Idempotent Multi-Domain Database Seeding")
        st.markdown(
            "Populate Real MongoDB with curated questions across **all 8 career categories, 51 fields, and 18 core CS subjects**. "
            "Running seeding is completely idempotent: existing questions are safely preserved."
        )

        c_s1, c_s2 = st.columns(2)
        with c_s1:
            if st.button("🌱 Seed Multi-Domain Question Bank", use_container_width=True):
                with st.spinner("Seeding Real MongoDB..."):
                    _, s_msg = seed_database(force=False)
                st.success(s_msg)
                st.rerun()

        with c_s2:
            if st.button("🔄 Force Sync & Update All Seeded Questions", use_container_width=True):
                with st.spinner("Synchronizing seed records in Real MongoDB..."):
                    _, s_msg = seed_database(force=True)
                st.success(s_msg)
                st.rerun()

    # ----------------- TAB PYQ: ORIGINAL PYQ MANAGEMENT & IMPORT -----------------
    with tab_pyq:
        st.subheader("📜 Official Previous Year Question Papers (PYQs)")
        st.caption(
            "All Original PYQs are stored separately in Real MongoDB `pyq_questions` with strict preservation "
            "of MCQ, MSQ, NAT, Descriptive, Essay, and Case Study formats."
        )
        p_stats = get_pyq_admin_stats()
        pm1, pm2, pm3, pm4 = st.columns(4)
        pm1.metric("Total Original PYQs", p_stats.get("total", 0))
        pm2.metric("Verified Official Keys", p_stats.get("verified", 0))
        pm3.metric("Pending Review", p_stats.get("pending", 0))
        pm4.metric("Import Jobs Logged", len(p_stats.get("recent_jobs", [])))

        if p_stats.get("by_exam") or p_stats.get("by_format"):
            pe1, pe2 = st.columns(2)
            with pe1:
                if p_stats.get("by_exam"):
                    st.markdown("###### Papers Imported by Exam & Year")
                    st.dataframe(pd.DataFrame([
                        {"Examination": r["_id"]["exam"], "Year": r["_id"]["year"], "Questions": r["count"]}
                        for r in p_stats["by_exam"]
                    ]), use_container_width=True, hide_index=True)
            with pe2:
                if p_stats.get("by_format"):
                    st.markdown("###### Distribution by Question Format")
                    st.dataframe(pd.DataFrame([
                        {"Format": r["_id"], "Count": r["count"]}
                        for r in p_stats["by_format"]
                    ]), use_container_width=True, hide_index=True)

        st.divider()
        st.markdown("##### 📥 Import Official PYQ Papers from Verified Catalog")
        cat_labels = {
            c["catalog_id"]: f"{c['exam_name']} — {c['exam_year']} ({c['paper_name']})"
            for c in PYQ_PAPER_CATALOG
        }
        ic1, ic2, ic3 = st.columns([3, 1, 1])
        with ic1:
            sel_pyq_id = st.selectbox(
                "Select Exam Archive / Paper Pair",
                list(cat_labels.keys()),
                format_func=lambda k: cat_labels[k],
                key="adm_pyq_cat_sel",
            )
        with ic2:
            pyq_imp_limit = st.number_input("Max Extract", min_value=5, max_value=65, value=30, key="adm_pyq_lim")
        with ic3:
            st.write("")
            if st.button("🚀 Import Official PYQs", type="primary", use_container_width=True):
                with st.spinner("Downloading official PDFs & pairing answer keys..."):
                    imp_res = import_pyq_from_catalog(
                        sel_pyq_id,
                        max_questions=int(pyq_imp_limit),
                        triggered_by=current_admin.get("email", "admin"),
                    )
                if imp_res.get("success"):
                    st.success(
                        f"✅ Extracted `{imp_res['extracted']}` | Inserted New `{imp_res['inserted']}` | "
                        f"Duplicates Skipped `{imp_res['duplicates_skipped']}`."
                    )
                    st.rerun()
                else:
                    st.warning(f"⚠️ {imp_res.get('error', 'Import did not extract automated items.')}")

        # Manual Admin PYQ Verification & Insertion
        with st.expander("➕ Manually Add Verified Official PYQ (Preserves Descriptive / Mains / Case Study)"):
            with st.form("form_manual_pyq", clear_on_submit=True):
                mq1, mq2, mq3 = st.columns(3)
                m_exam = mq1.text_input("Examination Name *", placeholder="e.g. UPSC Civil Services Mains")
                m_year = mq2.number_input("Exam Year *", min_value=1990, max_value=2030, value=2024)
                m_fmt = mq3.selectbox("Question Format *", ["Descriptive", "Essay", "Case Study", "MCQ", "MSQ", "NAT"])

                mq4, mq5, mq6 = st.columns(3)
                m_cat = mq4.selectbox("Category", category_names, key="m_pyq_cat")
                m_paper = mq5.text_input("Paper Name", value="GS Paper I")
                m_qno = mq6.text_input("Question Number", value="Q.1")

                m_subj = st.text_input("Subject", value="General Studies")
                m_text = st.text_area("Exact Original Question Text *", height=120)
                m_key = st.text_input("Official Verified Answer / Evaluation Key (Optional for Descriptive)")
                m_url = st.text_input("Official Source URL / PDF Link")

                if st.form_submit_button("💾 Save Verified Original PYQ to MongoDB", use_container_width=True):
                    ok_p, msg_p = save_verified_pyq_manual({
                        "exam_name": m_exam,
                        "exam_year": int(m_year),
                        "question_format": m_fmt,
                        "field_category": m_cat,
                        "paper_name": m_paper,
                        "question_number": m_qno,
                        "subject": m_subj,
                        "question_text": m_text,
                        "official_answer": m_key,
                        "source_url": m_url,
                        "source_pdf_url": m_url,
                    })
                    if ok_p:
                        st.success(msg_p)
                        st.rerun()
                    else:
                        st.error(msg_p)

        st.divider()
        st.markdown("##### 📋 Official PYQ Import Jobs History & Retry Failed")
        recent_pyq_jobs = p_stats.get("recent_jobs") or []
        if recent_pyq_jobs:
            st.dataframe(pd.DataFrame([
                {
                    "Job ID": j.get("job_id"),
                    "Exam": j.get("exam_name"),
                    "Year": j.get("exam_year"),
                    "Status": j.get("status"),
                    "Extracted": j.get("extracted_count", 0),
                    "Inserted": j.get("inserted_count", 0),
                    "Duplicates": j.get("duplicates_skipped", 0),
                    "Source URL": j.get("qp_pdf_url") or j.get("source_url"),
                    "Notes": (j.get("error_message") or "")[:90],
                }
                for j in recent_pyq_jobs
            ]), use_container_width=True, hide_index=True)

            failed_cats = list(dict.fromkeys(
                j.get("catalog_id") for j in recent_pyq_jobs if j.get("status") in ("failed", "manual_review_required") and j.get("catalog_id")
            ))
            if failed_cats and st.button("🔁 Retry Failed / Unavailable PYQ Imports", use_container_width=True):
                with st.spinner("Retrying failed PYQ import sources..."):
                    for fc in failed_cats:
                        import_pyq_from_catalog(fc, max_questions=30, triggered_by=current_admin.get("email", "admin"))
                st.rerun()
        else:
            st.info("No PYQ import jobs recorded yet.")
