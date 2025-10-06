# streamlit_app.py
import streamlit as st
import httpx
from typing import Any, Dict, List, Optional

API = "http://localhost:8000"

st.set_page_config(page_title="CareLog MVP", layout="centered")
st.title("CareLog MVP — Authentication + Patient + Logs")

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


def _auth_headers() -> Dict[str, str]:
    headers: Dict[str, str] = {}
    if st.session_state.token:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    return headers


def api_request(method: str, path: str, *, json: Optional[Dict[str, Any]] = None, params: Optional[Dict[str, Any]] = None):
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
        st.error(f"API request failed: {exc}")
        return None

    if response.status_code == 401:
        st.warning("Session expired. Please log in again.")
        logout()
        return None
    return response


def api_get(path: str, params: Optional[Dict[str, Any]] = None):
    return api_request("GET", path, params=params)


def api_post(path: str, payload: Dict[str, Any]):
    return api_request("POST", path, json=payload)


def api_put(path: str, payload: Dict[str, Any]):
    return api_request("PUT", path, json=payload)


def api_patch(path: str, payload: Dict[str, Any]):
    return api_request("PATCH", path, json=payload)


def logout():
    st.session_state.token = None
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.assigned_patients = []


def parse_json(response: Optional[httpx.Response]) -> Optional[Any]:
    if response is None:
        return None
    try:
        return response.json()
    except ValueError:
        return None


def get_error_message(response: Optional[httpx.Response], fallback: str = "Request failed") -> str:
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
    if not st.session_state.token:
        st.session_state.assigned_patients = []
        return
    resp = api_get("/me/assignments")
    if resp and resp.status_code == 200:
        data = parse_json(resp) or {}
        st.session_state.assigned_patients = data.get("assigned_patient_ids", [])


def ensure_observation_options(force: bool = False):
    if st.session_state.observation_options and not force:
        return
    resp = api_get("/observation/options")
    if resp and resp.status_code == 200:
        st.session_state.observation_options = parse_json(resp)


def admin_dashboard():
    st.header("Admin Dashboard")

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

    st.subheader("👤 Add New User")
    with st.form("create_user_form"):
        username = st.text_input("Username", key="new_user_username")
        password = st.text_input("Password", type="password", key="new_user_password")
        role_choice = st.selectbox("Role", ["admin", "doctor", "nurse"], format_func=lambda r: r.capitalize(), key="new_user_role")
        assigned = st.multiselect(
            "Assign patients (optional)",
            options=patient_choices,
            format_func=lambda pid: f"{pid} – {patient_lookup.get(pid, {}).get('name', '')}",
            key="new_user_patients",
        )
        submitted = st.form_submit_button("Create User")
        if submitted:
            if not username or not password:
                st.error("Username and password are required")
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
                    st.experimental_rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

    st.subheader("🏥 Add New Patient")
    with st.form("create_patient_form"):
        pid = st.text_input("Patient ID", key="new_patient_id")
        pname = st.text_input("Patient Name", key="new_patient_name")
        dob = st.date_input("Date of Birth", key="new_patient_dob")
        submitted = st.form_submit_button("Create Patient")
        if submitted:
            if not pid or not pname:
                st.error("Patient ID and name are required")
            else:
                payload = {"patient_id": pid, "name": pname, "date_of_birth": str(dob)}
                resp = api_post("/admin/patients", payload)
                if resp and resp.status_code == 201:
                    data = parse_json(resp) or {}
                    st.success(data.get("message", "Patient created"))
                    st.experimental_rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

    if patients:
        st.subheader("✏️ Update Patient Details")
        with st.form("update_patient_details"):
            selected_pid = st.selectbox("Select patient", patient_choices, format_func=lambda pid: f"{pid} – {patient_lookup[pid]['name']}")
            new_name = st.text_input("New name (optional)", key="update_name")
            new_dob = st.text_input("New date of birth (YYYY-MM-DD)", key="update_dob")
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
                        st.experimental_rerun()
                    elif resp is not None:
                        st.error(get_error_message(resp))

        st.subheader("🔁 Toggle Patient Status")
        with st.form("toggle_patient_status"):
            status_pid = st.selectbox("Patient", patient_choices, format_func=lambda pid: f"{pid} – {patient_lookup[pid]['name']}", key="status_pid")
            current_active = patient_lookup[status_pid].get("active", True)
            desired_status_label = st.radio(
                "Status",
                options=["Active", "Inactive"],
                index=0 if current_active else 1,
                key="status_radio",
                horizontal=True,
            )
            submitted = st.form_submit_button("Update Status")
            if submitted:
                desired_active = desired_status_label == "Active"
                resp = api_patch(f"/admin/patients/{status_pid}/status", {"active": desired_active})
                if resp and resp.status_code == 200:
                    data = parse_json(resp) or {}
                    st.success(data.get("message", "Status updated"))
                    st.experimental_rerun()
                elif resp is not None:
                    st.error(get_error_message(resp))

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

    st.subheader("👩‍⚕️ Patients")
    if patients:
        st.dataframe(patients)


def observation_form():
    ensure_observation_options()
    options = st.session_state.observation_options or {}
    mood_options = options.get("mood", [])
    eating_options = options.get("eating_habits", [])
    pain_range = options.get("pain_scale", list(range(1, 11)))

    st.header("Log Clinical Observation")

    role = (st.session_state.role or "").lower()
    patient_id: Optional[str] = None
    if role == "nurse" and st.session_state.assigned_patients:
        patient_id = st.selectbox(
            "Patient",
            st.session_state.assigned_patients,
            key="obs_patient_select",
        )
    else:
        patient_id = st.text_input("Patient ID", key="obs_patient_input")

    mood_display = ["Select mood..."] + mood_options
    mood_choice = st.selectbox("Mood", mood_display, key="obs_mood")
    mood = None if mood_choice == "Select mood..." else mood_choice

    eating_display = ["Select eating habit..."] + eating_options
    eating_choice = st.selectbox("Eating habits", eating_display, key="obs_eating")
    eating = None if eating_choice == "Select eating habit..." else eating_choice

    skip_pain = st.checkbox("No pain rating", key="obs_skip_pain")
    pain_level = None
    if not skip_pain and pain_range:
        pain_level = st.slider("Pain level", min_value=min(pain_range), max_value=max(pain_range), value=pain_range[-1])

    diagnosis = st.text_input("Diagnosis / brief note", key="obs_diagnosis")
    vitals = st.text_area("Vitals (required)", key="obs_vitals")

    if st.button("Save Observation", key="obs_submit"):
        if not patient_id:
            st.error("Patient ID is required")
            return
        if not mood or not eating:
            st.error("Mood and eating habits must be selected")
            return
        if not vitals.strip():
            st.error("Vitals cannot be empty")
            return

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
            st.success("Observation saved")
        elif resp is not None:
            st.error(get_error_message(resp))


def insight_form():
    st.header("Add Human-Centred Insight")

    role = (st.session_state.role or "").lower()
    if role == "nurse" and st.session_state.assigned_patients:
        patient_id = st.selectbox(
            "Patient",
            st.session_state.assigned_patients,
            key="ins_patient_select",
        )
    else:
        patient_id = st.text_input("Patient ID", key="ins_patient_input")

    note = st.text_area("Note", key="ins_note")
    tags_resp = api_get("/tags")
    tags = []
    if tags_resp and tags_resp.status_code == 200:
        data = parse_json(tags_resp) or {}
        tags = data.get("tags", [])
    elif tags_resp is not None:
        st.error(get_error_message(tags_resp))

    chosen_tags = st.multiselect("Tags", tags, key="ins_tags")

    if st.button("Save Insight", key="ins_submit"):
        if not patient_id:
            st.error("Patient ID is required")
            return
        if not note.strip():
            st.error("Note cannot be empty")
            return
        payload = {"patient_id": patient_id, "note": note, "tags": chosen_tags}
        resp = api_post("/insights", payload)
        if resp and resp.status_code == 200:
            st.success("Insight saved")
        elif resp is not None:
            st.error(get_error_message(resp))


st.sidebar.header("Login")
username = st.sidebar.text_input("Username", key="login_username")
password = st.sidebar.text_input("Password", type="password", key="login_password")
role_selection = st.sidebar.selectbox("Role (optional for verification)", ["", "admin", "doctor", "nurse"], key="login_role")

if st.sidebar.button("Login", key="login_button"):
    if not username or not password:
        st.sidebar.error("Enter username and password")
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
            st.sidebar.success(f"Logged in as {username} ({st.session_state.role})")
        elif resp is not None:
            st.sidebar.error(get_error_message(resp, "Login failed"))

if st.session_state.token:
    if st.sidebar.button("Logout", key="logout_button"):
        logout()
        st.sidebar.success("Logged out")

    st.write(f"Logged in role: {st.session_state.role}")

    if st.session_state.role and st.session_state.role.lower() == "admin":
        admin_dashboard()

    if st.session_state.role and st.session_state.role.lower() in ("doctor", "nurse"):
        if st.session_state.assigned_patients:
            st.info(f"Assigned patients: {', '.join(st.session_state.assigned_patients)}")
        elif st.session_state.role.lower() == "nurse":
            st.warning("No patients assigned yet. Contact an administrator.")

        observation_form()
        st.markdown("---")
        insight_form()
else:
    st.info("Login from the sidebar to use the app. Default seeded admin: username=admin password=Admin123")
