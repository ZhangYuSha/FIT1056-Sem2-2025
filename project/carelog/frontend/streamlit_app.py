"""
CareLog MVP Streamlit Frontend
==============================

This Streamlit application provides a graphical interface for interacting with
the CareLog backend API. It supports authentication, patient and user management,
and clinical observation logging.

Main Features:
---------------
1. **Authentication:** Login/logout for admin, doctor, and nurse roles.
2. **Admin Dashboard:** Create/update users and patients, toggle patient status.
3. **Clinical Observations:** Log daily patient observations with structured data.
4. **Human-Centred Insights:** Add qualitative insights with tagging.
5. **Role-based Access:** Different views and permissions for admin, doctor, and nurse.

Backend Requirements:
---------------------
The backend API must be running at `http://localhost:8000` and implement the following endpoints:
- `/auth/login`
- `/admin/users`, `/admin/patients`
- `/me/assignments`
- `/observation/options`
- `/observations`
- `/insights`
- `/tags`

Author: Tharani Prathaban
Date: October 2025
"""

import streamlit as st
import httpx
from typing import Any, Dict, List, Optional
import time
import pandas as pd


# Base URL for backend API
API = "http://localhost:8000"

# Streamlit page setup
st.set_page_config(page_title="CareLog MVP", layout="centered")
st.title("CareLog MVP — Authentication + Patient + Logs")

# -------------------------------
# Session State Initialization
# -------------------------------

DEFAULT_STATE = {
    "token": None,
    "role": None,
    "user_id": None,
    "assigned_patients": [],
    "observation_options": None,
}

for key, default in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default


# -------------------------------
# Utility Functions
# -------------------------------

def _auth_headers() -> Dict[str, str]:
    """
    Build authorization headers for API requests.

    Returns:
        dict: Headers containing the Bearer token if the user is logged in.
    """
    headers: Dict[str, str] = {}
    if st.session_state.token:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    return headers


def api_request(
    method: str,
    path: str,
    *,
    json: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None
) -> Optional[httpx.Response]:
    """
    General-purpose function to send API requests.

    Args:
        method (str): HTTP method ("GET", "POST", etc.)
        path (str): API endpoint path (e.g., "/admin/users")
        json (dict, optional): JSON payload for POST/PUT requests
        params (dict, optional): Query parameters for GET requests

    Returns:
        Optional[httpx.Response]: Response object or None if request fails
    """
    try:
        response = httpx.request(
            method,
            f"{API}{path}",
            json=json,
            params=params,
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.RequestError as exc:
        st.error(f"❌ API request failed: {exc}")
        return None

    if response.status_code == 401:
        st.warning("⚠️ Session expired. Please log in again.")
        logout()
        return None

    return response


def api_get(path: str, params: Optional[Dict[str, Any]] = None):
    """Shortcut for GET requests."""
    return api_request("GET", path, params=params)


def api_post(path: str, payload: Dict[str, Any]):
    """Shortcut for POST requests."""
    return api_request("POST", path, json=payload)


def api_put(path: str, payload: Dict[str, Any]):
    """Shortcut for PUT requests."""
    return api_request("PUT", path, json=payload)


def api_patch(path: str, payload: Dict[str, Any]):
    """Shortcut for PATCH requests."""
    return api_request("PATCH", path, json=payload)


def logout():
    """
    Clear session and logout the current user.
    """
    st.session_state.token = None
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.assigned_patients = []


def parse_json(response: Optional[httpx.Response]) -> Optional[Any]:
    """
    Safely parse JSON from an API response.

    Args:
        response (httpx.Response): API response

    Returns:
        dict | list | None: Parsed JSON or None if invalid
    """
    if response is None:
        return None
    try:
        return response.json()
    except ValueError:
        return None


def get_error_message(response: Optional[httpx.Response], fallback: str = "Request failed") -> str:
    """
    Extracts a user-friendly error message from an API response.

    Args:
        response (httpx.Response): The API response.
        fallback (str): Fallback message if no detail found.

    Returns:
        str: Human-readable error message.
    """
    if response is None:
        return fallback

    payload = parse_json(response)
    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("message")
        if isinstance(detail, list):
            detail = "; ".join(str(item) for item in detail)
        if detail:
            return str(detail)

    text = (response.text or "").strip()
    if text:
        return text
    return fallback


def refresh_assignments():
    """
    Refresh the list of patients assigned to the logged-in nurse/doctor.
    """
    if not st.session_state.token:
        st.session_state.assigned_patients = []
        return

    resp = api_get("/me/assignments")
    if resp and resp.status_code == 200:
        data = parse_json(resp) or {}
        st.session_state.assigned_patients = data.get("assigned_patient_ids", [])


def ensure_observation_options(force: bool = False):
    """
    Retrieve observation options (mood, eating habits, pain scale) from the API
    and store them in session state.

    Args:
        force (bool): If True, forces a reload even if already cached.
    """
    if st.session_state.observation_options and not force:
        return
    resp = api_get("/observation/options")
    if resp and resp.status_code == 200:
        st.session_state.observation_options = parse_json(resp)


# -------------------------------
# Admin Dashboard
# -------------------------------

def admin_dashboard():
    """
    Display the Admin Dashboard for managing users and patients.

    Features:
        - Add new users (admin, doctor, nurse)
        - Add new patients
        - Update patient details
        - Toggle patient active/inactive status
        - View all users and patients
    """
    st.header("Admin Dashboard")

    # Fetch all patients
    patients: List[Dict[str, Any]] = []
    patient_lookup: Dict[str, Dict[str, Any]] = {}
    patients_resp = api_get("/admin/patients")

    if patients_resp and patients_resp.status_code == 200:
        data = parse_json(patients_resp) or []
        if isinstance(data, list):
            patients = data
            patient_lookup = {p["patient_id"]: p for p in patients}
    else:
        st.error(get_error_message(patients_resp, "❌ Unable to load patients."))

    patient_choices = list(patient_lookup.keys())

    # ---------- User Management ----------
    st.subheader("👤 Add New User")
    with st.form("create_user_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        role_choice = st.selectbox("Role", ["admin", "doctor", "nurse"], format_func=str.capitalize)
        assigned = st.multiselect(
            "Assign patients (optional)",
            options=patient_choices,
            format_func=lambda pid: f"{pid} – {patient_lookup.get(pid, {}).get('name', '')}",
        )
        submitted = st.form_submit_button("Create User")

        if submitted:
            if not username or not password:
                st.error("Username and password are required.")
            else:
                payload = {
                    "username": username,
                    "password": password,
                    "role": role_choice,
                    "assigned_patient_ids": assigned,
                }
                resp = api_post("/admin/users", payload)
                if resp and resp.status_code == 201:
                    data = parse_json(resp) or {}
                    st.success(data.get("message", "User created"))
                    st.rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

    # ---------- Patient Management ----------
    st.subheader("🏥 Add New Patient")
    with st.form("create_patient_form"):
        pid = st.text_input("Patient ID")
        pname = st.text_input("Patient Name")
        dob = st.date_input("Date of Birth")
        submitted = st.form_submit_button("Create Patient")

        if submitted:
            if not pid or not pname:
                st.error("Patient ID and name are required.")
            else:
                payload = {"patient_id": pid, "name": pname, "date_of_birth": str(dob)}
                resp = api_post("/admin/patients", payload)
                if resp and resp.status_code == 201:
                    data = parse_json(resp) or {}
                    st.success(data.get("message", "Patient created"))
                    st.rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

    # ---------- Update Patient ----------
    if patients:
        st.subheader("✏️ Update Patient Details")
        with st.form("update_patient_details"):
            selected_pid = st.selectbox("Select patient", patient_choices, format_func=lambda pid: f"{pid} – {patient_lookup[pid]['name']}")
            new_name = st.text_input("New name (optional)")
            new_dob = st.text_input("New date of birth (YYYY-MM-DD)")
            submitted = st.form_submit_button("Save Changes")

            if submitted:
                payload = {}
                if new_name.strip():
                    payload["name"] = new_name.strip()
                if new_dob.strip():
                    payload["date_of_birth"] = new_dob.strip()

                if not payload:
                    st.info("No changes to apply.")
                else:
                    resp = api_put(f"/admin/patients/{selected_pid}", payload)
                    if resp and resp.status_code == 200:
                        data = parse_json(resp) or {}
                        st.success(data.get("message", "Patient updated"))
                        time.sleep(1.5)
                        st.rerun()
                    elif resp is not None:
                        st.error(get_error_message(resp))

        # ---------- Toggle Patient Status ----------
        st.subheader("🔁 Toggle Patient Status")
        with st.form("toggle_patient_status"):
            status_pid = st.selectbox("Patient", patient_choices, format_func=lambda pid: f"{pid} – {patient_lookup[pid]['name']}")
            current_active = patient_lookup[status_pid].get("active", True)
            desired_status_label = st.radio("Status", ["Active", "Inactive"], index=0 if current_active else 1, horizontal=True)
            submitted = st.form_submit_button("Update Status")

            if submitted:
                desired_active = desired_status_label == "Active"
                resp = api_patch(f"/admin/patients/{status_pid}/status", {"active": desired_active})
                if resp and resp.status_code == 200:
                    data = parse_json(resp) or {}
                    st.success(data.get("message", "Status updated"))
                    st.rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

    # ---------- Display Tables ----------
    st.markdown("---")
    st.subheader("📋 Users")
    users_resp = api_get("/admin/users")
    if users_resp and users_resp.status_code == 200:
        users = parse_json(users_resp) or []
        for user in users:
            assignments = user.get("assigned_patient_ids", [])
            user["assigned_patient_ids"] = ", ".join(assignments) if assignments else "—"
        st.dataframe(users)
    elif users_resp is not None:
        st.error(get_error_message(users_resp))

    st.subheader("👥 Patients Information")
    if patients:
        
        active_patients = [p for p in patients if p.get("active", True)]
        inactive_patients = [p for p in patients if not p.get("active", True)]

        st.markdown(f"**Total Patients ({len(patients)}):**")
        total_display = []
        for p in patients:
            total_display.append({
                "Patient ID": p["patient_id"],
                "Name": p["name"],
                "DOB": p["date_of_birth"] or "N/A",
                "Status": "Active" if p["active"] else "Inactive",
                "Observations": len(p.get("all_observations", [])) if p.get("all_observations") != ["None"] else 0
            })
        st.dataframe(total_display)

        st.markdown(f"**Active Patients ({len(active_patients)}):**")
        if active_patients:
            for patient in active_patients:
                with st.expander(f"{patient['patient_id']} -{patient['name']}"):
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.write(f"**DOB:** {patient['date_of_birth'] or 'N/A'}")
                    with col2:
                        st.write(f"**Status:** {'Active' if patient['active'] else 'Inactive'}")
                    with col3:
                        st.write(f"**Observations:**")
                        observations = patient.get('all_observations', ['None'])
                        if observations and observations != ["None"]:
                            for i, obs in enumerate(observations, 1):
                                obs_number = len(observations) - i + 1
                                obs_lines = obs.split('\n')
                                formatted_obs = '<br>'.join(obs_lines)
                                st.markdown(
                                    f'<div style="background-color: #e6f3ff; border-left: 5px solid #2196F3; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Observation {obs_number}<br>{formatted_obs}</div>',
                                    unsafe_allow_html=True
                                )
                        else:
                            st.info("No observations yet.")
                    with col4:
                        st.write("**Insights:**")
                        insights = patient.get("insights", [])
                        insights = patient.get("insights", [])
                        TAG_COLOURS = {
                            "dietary restriction": "#FFC107",
                            "religious preference": "#DA52F1",
                            "cultural need": "#4CAF50",
                            "emotional support": "#03A9F4",
                            "family-related": "#FF5722",
                            "NA": "#BDBDBD"
                            }
                        if insights:
                            for i, insight in enumerate(insights, 1):
                                insight_number = len(insights) - i + 1
                                insight_lines = insight.get("note", "").split('\n')
                                formatted_insight = '<br>'.join(insight_lines)
                                tags = insight.get("tags", [])
                                if tags:
                                    tag_html = " ".join(
                                        f'<span style="background:{TAG_COLOURS.get(t.lower(), "#eee")}; padding:4px 8px; border-radius:12px; margin-right:6px; font-size:12px;">{t}</span>'
                                        for t in tags
                                    )
                                else:
                                    tag_html = "<em>No tags</em>"
                                st.markdown(
                                    f'<div style="background-color: #fff3e6; border-left: 5px solid #ff9800; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Insight {insight_number}<br>{formatted_insight}<br>{tag_html}</div>',
                                    unsafe_allow_html=True
                                )
                            
                        else:
                            st.info("No insights yet.")
        else:
            st.info("No active patients.")

        st.markdown(f"**Inactive Patients ({len(inactive_patients)}):**")
        if inactive_patients:
            for patient in inactive_patients:
                with st.expander(f"{patient['patient_id']} - {patient['name']}"):
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.write(f"**DOB:** {patient['date_of_birth'] or 'N/A'}")
                    with col2:
                        st.write(f"**Status:** {'Active' if patient['active'] else 'Inactive'}")
                    with col3:
                        st.write(f"**Observations:**")
                        observations = patient.get('all_observations', ['None'])
                        if observations and observations != ["None"]:
                            for i, obs in enumerate(observations, 1):
                                # Number observations with newest as Observation 1
                                obs_number = len(observations) - i + 1
                                # Split by newline and join with <br> for HTML line breaks
                                obs_lines = obs.split('\n')
                                formatted_obs = '<br>'.join(obs_lines)
                                # Use st.markdown with info box styling
                                st.markdown(
                                    f'<div style="background-color: #e6f3ff; border-left: 5px solid #2196F3; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Observation {obs_number}<br>{formatted_obs}</div>',
                                    unsafe_allow_html=True
                                )
                        else:
                            st.info("No observations yet.")
                    with col4:
                        st.write("**Insights:**")
                        insights = patient.get("insights", [])
                        TAG_COLOURS = {
                            "dietary restriction": "#FFC107",
                            "religious preference": "#DA52F1",
                            "cultural need": "#4CAF50",
                            "emotional support": "#03A9F4",
                            "family-related": "#FF5722",
                            "NA": "#BDBDBD"
                            }
                        if insights:
                            for i, insight in enumerate(insights, 1):
                                insight_number = len(insights) - i + 1
                                insight_lines = insight.get("note", "").split('\n')
                                formatted_insight = '<br>'.join(insight_lines)
                                tags = insight.get("tags", [])
                                if tags:
                                    tag_html = " ".join(
                                        f'<span style="background:{TAG_COLOURS.get(t.lower(), "#eee")}; padding:4px 8px; border-radius:12px; margin-right:6px; font-size:12px;">{t}</span>'
                                        for t in tags
                                    )
                                else:
                                    tag_html = "<em>No tags</em>"
                                st.markdown(
                                    f'<div style="background-color: #fff3e6; border-left: 5px solid #ff9800; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Insight {insight_number}<br>{formatted_insight}<br>{tag_html}</div>',
                                    unsafe_allow_html=True
                                )
                            
                        else:
                            st.info("No insights yet.")
        else:
            st.info("No inactive patients.")
    else:
        st.info("No patients in the system yet.")
    
    st.markdown("---")
    st.subheader("Audit Log Viewer")

    resp = api_get("/admin/audit-logs")
    if resp and resp.status_code == 200:
        data = parse_json(resp) or []
        if not data:
           st.info("No audit logs found.")
        else:
            df = pd.DataFrame([
               {
                   "Record ID": item.get("id", ""),
                   "Timestamp": item.get("timestamp", "")[:19],
                    "User ID": item.get("user_id", ""),
                    "Action": item.get("action", ""),
                    "Target": f"{item.get('target_type') or ''} {item.get('target_id') or ''}".strip(),
                    "Details": item.get("details", ""),
                }
                for item in data
            ])
            st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.error("Failed to load audit logs.")

def update_patient():
    """
    Form for doctors and nurses to update patient details.

    Includes:
        - Name, Date of Birth
    """
    # Fetch all patients
    patients: List[Dict[str, Any]] = []
    patient_lookup: Dict[str, Dict[str, Any]] = {}
    patients_resp = api_get("/admin/patients")

    if patients_resp and patients_resp.status_code == 200:
        data = parse_json(patients_resp) or []
        if isinstance(data, list):
            patients = data
            patient_lookup = {p["patient_id"]: p for p in patients}
    else:
        st.error(get_error_message(patients_resp, "Unable to load patients."))

    patient_choices = list(patient_lookup.keys())
    # ---------- Update Patient ----------
    if patients:
        st.subheader("✏️ Update Patient Details")
        with st.form("update_patient_details"):
            selected_pid = st.selectbox("Select patient", patient_choices, format_func=lambda pid: f"{pid} – {patient_lookup[pid]['name']}")
            new_name = st.text_input("New name (optional)")
            new_dob = st.text_input("New date of birth (YYYY-MM-DD)")
            submitted = st.form_submit_button("Save Changes")

            if submitted:
                payload = {}
                if new_name.strip():
                    payload["name"] = new_name.strip()
                if new_dob.strip():
                    payload["date_of_birth"] = new_dob.strip()

                if not payload:
                    st.info("No changes to apply.")
                else:
                    resp = api_put(f"/admin/patients/{selected_pid}", payload)
                    if resp and resp.status_code == 200:
                        data = parse_json(resp) or {}
                        st.success(data.get("message", "Patient updated"))
                        time.sleep(1.5)
                        st.rerun()
                    elif resp is not None:
                        st.error(get_error_message(resp))

# -------------------------------
# Observation Form (Doctor/Nurse)
# -------------------------------

def observation_form():
    """
    Form for doctors and nurses to record patient clinical observations.

    Includes:
        - Mood, eating habits, pain level
        - Diagnosis and vitals
    """
    ensure_observation_options()
    options = st.session_state.observation_options or {}
    mood_options = options.get("mood", [])
    eating_options = options.get("eating_habits", [])
    pain_range = options.get("pain_scale", list(range(1, 11)))

    st.header("🌡️ Log Clinical Observation")

    role = (st.session_state.role or "").lower()
    patient_id: Optional[str] = None

    # Auto-populate for nurses with assignments
    if role == "nurse" and st.session_state.assigned_patients:
        patient_id = st.selectbox("Patient", st.session_state.assigned_patients)
    else:
        patient_id = st.text_input("Patient ID")

    mood_display = ["Select mood..."] + mood_options
    eating_display = ["Select eating habit..."] + eating_options

    mood_choice = st.selectbox("Mood", mood_display)
    eating_choice = st.selectbox("Eating habits", eating_display)

    mood = None if mood_choice == "Select mood..." else mood_choice
    eating = None if eating_choice == "Select eating habit..." else eating_choice

    skip_pain = st.checkbox("No pain rating")
    pain_level = None
    if not skip_pain and pain_range:
        pain_level = st.slider("Pain level", min_value=min(pain_range), max_value=max(pain_range), value=pain_range[-1])

    diagnosis = st.text_input("Diagnosis / brief note")
    vitals = st.text_area("Vitals (required)")

    if st.button("Save Observation"):
        if not patient_id:
            st.error("Patient ID is required.")
            return
        # <-- ADDED: check patient active status before submitting
        patient_resp = api_get(f"/patients/{patient_id}")
        if patient_resp and patient_resp.status_code == 200:
            pdata = parse_json(patient_resp) or {}
            if not pdata.get("active", True):
                st.error("Cannot add observation for inactive patient.")
                return
        elif patient_resp is not None and patient_resp.status_code == 404:
            st.error("Patient not found.")
            return
        if not mood or not eating:
            st.error("Mood and eating habits must be selected.")
            return
        if not vitals.strip():
            st.error("Vitals cannot be empty.")
            return
        
        # --- ✅ Duplicate check before POST ---
        existing_resp = api_get(f"/admin/patients/{patient_id}/records")
        if existing_resp and existing_resp.status_code == 200:
            existing_data = parse_json(existing_resp) or {}
            observations = existing_data.get("observations", [])
            for obs in observations:
                if (
                    obs.get("mood") == mood and
                    obs.get("eating_habits") == eating and
                    obs.get("diagnosis", "").strip().lower() == diagnosis.strip().lower() and
                    obs.get("vitals", "").strip().lower() == vitals.strip().lower()
                ):
                    st.warning("⚠️ Duplicate observation detected. Entry not saved.")
                    return
        # ------------------------------------
        
        payload = {
            "patient_id": patient_id,
            "mood": mood,
            "eating_habits": eating,
            "pain_level": pain_level,
            "diagnosis": diagnosis,
            "vitals": vitals,
        }
        resp = api_post("/observations", payload)
        if resp and resp.status_code == 200:
            st.success("✅ Observation saved successfully")
        elif resp is not None:
            st.error(get_error_message(resp))


# -------------------------------
# Human-Centred Insight Form
# -------------------------------

def insight_form():
    """
    Form for nurses and doctors to record qualitative insights about patients.

    Features:
        - Add free-text notes
        - Tag with predefined categories from API
    """
    st.header("❤️‍🩹 Add Human-Centred Insight")

    role = (st.session_state.role or "").lower()
    if role == "nurse" and st.session_state.assigned_patients:
        # Use a unique key for the selectbox as well
        patient_id = st.selectbox("Patient", st.session_state.assigned_patients, key="insight_patient_select")
    else:
        # ✅ Unique key prevents duplicate ID conflict
        patient_id = st.text_input("Patient ID", key="insight_patient_id")

    note = st.text_area("Note", key="insight_note")

    # Fetch tags from API
    tags_resp = api_get("/tags")
    tags = []
    if tags_resp and tags_resp.status_code == 200:
        data = parse_json(tags_resp) or {}
        tags = data.get("tags", [])
    elif tags_resp is not None:
        st.error(get_error_message(tags_resp))

    # Add key to multiselect too
    chosen_tags = st.multiselect("Tags", tags, key="insight_tags")

    # ✅ Add key to the button
    if st.button("Save Insight", key="save_insight_btn"):
        if not patient_id:
            st.error("Patient ID is required.")
            return
        if not note.strip():
            st.error("Note cannot be empty.")
            return
        
        # <-- ADDED: check patient active status before submitting
        patient_resp = api_get(f"/patients/{patient_id}")
        if patient_resp and patient_resp.status_code == 200:
            pdata = parse_json(patient_resp) or {}
            if not pdata.get("active", True):
                st.error("Cannot add insight for inactive patient.")
                return
        elif patient_resp is not None and patient_resp.status_code == 404:
            st.error("Patient not found.")
            return
        
        # --- Duplicate check before POST (note + tags) ---
        def _normalize_tags_list(raw):
            if not raw:
                return set()
            if isinstance(raw, (list, tuple)):
                items = [str(t).strip().lower() for t in raw if str(t).strip()]
            else:
                items = [t.strip().lower() for t in str(raw).split(",") if t.strip()]
            return set(items)

        chosen_set = _normalize_tags_list(chosen_tags)

        existing_resp = api_get(f"/admin/patients/{patient_id}/records")
        if existing_resp and existing_resp.status_code == 200:
            existing_data = parse_json(existing_resp) or {}
            insights = existing_data.get("insights", [])
            for entry in insights:
                if entry.get("note", "").strip().lower() == note.strip().lower():
                    entry_set = _normalize_tags_list(entry.get("tags"))
                    # Only treat as duplicate when both note AND normalized tag-sets match
                    if entry_set == chosen_set:
                        st.warning("⚠️ Duplicate insight detected. Entry not saved.")
                        return
        # ------------------------------------
             
        payload = {"patient_id": patient_id, "note": note, "tags": chosen_tags}
        resp = api_post("/insights", payload)
        if resp and resp.status_code == 200:
            st.success("✅ Insight saved successfully.")
        elif resp is not None:
            st.error(get_error_message(resp))

def view_patient_records():
    """
    Display patient records for doctors and nurses.

    Features:
        - Doctors: Shows all patients with their details (ID, name, DOB, status, observations).
        - Nurses: Shows only assigned patients based on st.session_state.assigned_patients.
        - Observations and insights are displayed in styled bubbles, with newest being shown first.
    """
    st.header("🗂️ View Patient Records")

    # Global sort control for record listing
    sort_choice = st.radio("Sort records by", ["Newest first", "Oldest first"], horizontal=True, key="record_sort_order")
    newest_first = sort_choice == "Newest first"

    def _sort_list(items, newest_first=True):
        """Sort items by timestamp (if dicts with 'timestamp'), otherwise reverse when needed."""
        if not items or items == ["None"]:
            return items
        # dict-like entries with timestamp
        if all(isinstance(i, dict) for i in items):
            return sorted(items, key=lambda e: e.get("timestamp") or "", reverse=newest_first)
        # plain strings: assume incoming order is newest-first; reverse only when oldest requested
        return list(reversed(items)) if not newest_first else list(items)

    def _format_observation(obs):
        """Return HTML formatted observation from dict or string."""
        if isinstance(obs, dict):
            parts = []
            if obs.get("diagnosis"):
                parts.append(f"Diagnosis: {obs['diagnosis']}")
            if obs.get("vitals"):
                parts.append(f"Vitals: {obs['vitals']}")
            if obs.get("mood"):
                parts.append(f"Mood: {obs['mood']}")
            if obs.get("pain_level") is not None:
                parts.append(f"Pain: {obs['pain_level']}")
            return '<br>'.join(parts) if parts else str(obs)
        return '<br>'.join(str(obs).split('\n'))

    # Fetch all patients from the backend
    patients: List[Dict[str, Any]] = []
    patients_resp = api_get("/admin/patients")

    if patients_resp and patients_resp.status_code == 200:
        data = parse_json(patients_resp) or []
        if isinstance(data, list):
            patients = data
    else:
        st.error(get_error_message(patients_resp, "❌ Unable to load patients."))
        return

    # Filter patients for nurses
    role = (st.session_state.role or "").lower()
    if role == "nurse":
        patients = [
            p for p in patients if p["patient_id"] in st.session_state.assigned_patients
        ]

    if patients:
        active_patients = [p for p in patients if p.get("active", True)]
        for patient in active_patients:
            with st.expander(f"{patient['patient_id']} - {patient['name']}"):
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.write(f"**ID:** {patient['patient_id']}")
                    st.write(f"**DOB:** {patient['date_of_birth'] or 'N/A'}")
                with col2:
                    st.write(f"**Name:** {patient['name']}")
                    st.write(f"**Status:** {'Active' if patient['active'] else 'Inactive'}")
                with col3:
                    st.write(f"**Observations:**")
                    # -------------------------------
                    # OBSERVATIONS
                    # -------------------------------
                    observations = patient.get('all_observations', ['None'])
                    observations = _sort_list(observations, newest_first=newest_first)
                    if observations and observations != ["None"]:
                        for i, obs in enumerate(observations, 1):
                            obs_number = len(observations) - i + 1 if newest_first else i
                            formatted_obs = _format_observation(obs)
                            st.markdown(
                                f'<div style="background-color: #e6f3ff; border-left: 5px solid #2196F3; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Observation {obs_number}<br>{formatted_obs}</div>',
                                unsafe_allow_html=True
                            )
                    else:
                        st.info("No observations yet.")
                    # -------------------------------
                    # INSIGHTS
                    # -------------------------------
                with col4:
                    st.write("**Insights:**")
                    insights = patient.get("insights", [])
                    insights = _sort_list(insights, newest_first=newest_first)
                    TAG_COLOURS = {
                        "dietary restriction": "#FFC107",
                        "religious preference": "#DA52F1",
                        "cultural need": "#4CAF50",
                        "emotional support": "#03A9F4",
                        "family-related": "#FF5722",
                        "NA": "#BDBDBD"
                        }
                    if insights:
                        for i, insight in enumerate(insights, 1):
                            insight_number = len(insights) - i + 1
                            insight_lines = insight.get("note", "").split('\n')
                            formatted_insight = '<br>'.join(insight_lines)
                        for i, insight in enumerate(insights, 1):
                            insight_number = len(insights) - i + 1 if newest_first else i
                            insight_lines = insight.get("note", "").split('\n')
                            formatted_insight = '<br>'.join(insight_lines)
                            tags = insight.get("tags", [])
                            if tags:
                                tag_html = " ".join(
                                    f'<span style="background:{TAG_COLOURS.get(t.lower(), "#eee")}; padding:4px 8px; border-radius:12px; margin-right:6px; font-size:12px;">{t}</span>'
                                    for t in tags
                                )
                            else:
                                tag_html = "<em>No tags</em>"
                            st.markdown(
                                f'<div style="background-color: #fff3e6; border-left: 5px solid #ff9800; padding: 10px; border-radius: 5px; margin-bottom: 10px;">Insight {insight_number}<br>{formatted_insight}<br>{tag_html}</div>',
                                unsafe_allow_html=True
                            )
                    else:
                        st.info("No insights yet.")
    else:
        st.info("No patients to display.")

# -------------------------------
# Authentication Sidebar
# -------------------------------

st.sidebar.header("Login")
username = st.sidebar.text_input("Username")
password = st.sidebar.text_input("Password", type="password")
role_selection = st.sidebar.selectbox("Role (optional for verification)", ["", "admin", "doctor", "nurse"])

# Login Action
if st.sidebar.button("Login"):
    if not username or not password:
        st.sidebar.error("Enter a username and password.")
    else:
        payload = {"username": username, "password": password, "role": role_selection or None}
        resp = api_post("/auth/login", payload)
        if resp and resp.status_code == 200:
            data = parse_json(resp) or {}
            st.session_state.token = data.get("access_token")
            st.session_state.role = data.get("role")
            st.session_state.user_id = data.get("user_id")
            refresh_assignments()
            ensure_observation_options(force=True)
            st.sidebar.success(f"Logged in as {username} ({st.session_state.role}).")
        elif resp is not None:
            st.sidebar.error(get_error_message(resp, "❌ Login failed."))

# Logout Action
if st.session_state.token:
    if st.sidebar.button("Logout"):
        logout()
        st.sidebar.success("Logged out.")

    st.write(f"Logged in role: {st.session_state.role}")

    # Role-based Dashboard Display
    if st.session_state.role and st.session_state.role.lower() == "admin":
        admin_dashboard()

    if st.session_state.role and st.session_state.role.lower() in ("doctor", "nurse"):
        if st.session_state.assigned_patients:
            st.info(f"Assigned patients: {', '.join(st.session_state.assigned_patients)}")
        elif st.session_state.role.lower() == "nurse":
            st.warning("⚠️ No patients assigned yet. Contact an administrator.")

        update_patient()
        st.markdown("---")
        observation_form()
        st.markdown("---")
        insight_form()
        st.markdown("---")
        view_patient_records()
else:
    st.info("Login from the sidebar to use the app. Default seeded admin: username=admin password=Admin123")
