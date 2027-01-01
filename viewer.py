# """Authenticated, scrollable EAGE cloud viewer; no OpenCV or AI imports."""
# import hmac
# from collections import OrderedDict
# from datetime import datetime, timezone
# from zoneinfo import ZoneInfo

# import streamlit as st
# from supabase import create_client
# from live_mqtt import start_receiver, stop_receiver

# st.set_page_config(page_title="EAGE Dashboard", page_icon="📡", layout="wide")

# SECTIONS = {
#     "Face Recognition": "face",
#     "Pose & Distance": "pose",
#     "Object Detection": "object",
#     "Infrared Detection": "infrared",
#     "Scene Change Detection": "scene_change",
# }
# IST = ZoneInfo("Asia/Kolkata")


# def format_time(value):
#     if not value:
#         return "Unavailable"
#     try:
#         dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
#         if dt.tzinfo is None:
#             dt = dt.replace(tzinfo=timezone.utc)
#         return dt.astimezone(IST).strftime("%d-%m-%Y %I:%M:%S %p") + " IST"
#     except (TypeError, ValueError):
#         return str(value)


# # Existing login; fail closed if configuration is missing.
# if not st.session_state.get("authenticated", False):
#     st.title("EAGE Login")
#     with st.form("login_form"):
#         username = st.text_input("Username")
#         password = st.text_input("Password", type="password")
#         login = st.form_submit_button("Login", use_container_width=True)
#         if login:
#             try:
#                 auth = st.secrets["auth"]
#                 valid = (
#                     hmac.compare_digest(username.encode(), str(auth["username"]).encode())
#                     & hmac.compare_digest(password.encode(), str(auth["password"]).encode())
#                 )
#                 if valid:
#                     st.session_state["authenticated"] = True
#                     st.rerun()
#                 else:
#                     st.error("Invalid username or password")
#             except (KeyError, FileNotFoundError):
#                 st.error("Configure the [auth] section in this app's Secrets.")
#     st.stop()


# st.sidebar.title("EAGE Dashboard")
# section = st.sidebar.radio(
#     "Image sections",
#     ["All Images", "Live Camera", "Original Images", *SECTIONS, "Image History"],
# )
# page_size = st.sidebar.selectbox("Captures per page", [1, 3, 5, 10], index=1)

# if st.sidebar.button("Logout", use_container_width=True):
#     stop_receiver()
#     for key in ("authenticated", "live_receiver", "reader_client", "image_cache"):
#         st.session_state.pop(key, None)
#     st.rerun()


# def get_reader():
#     if "reader_client" not in st.session_state:
#         config = st.secrets["supabase"]
#         client = create_client(config["url"], config["key"])
#         auth = client.auth.sign_in_with_password({
#             "email": config["email"], "password": config["password"]
#         })
#         if auth.session is None:
#             raise RuntimeError("Reader authentication failed")
#         st.session_state["reader_client"] = client
#     return st.session_state["reader_client"]


# def image_bytes(client, path):
#     cache = st.session_state.setdefault("image_cache", OrderedDict())
#     if path in cache:
#         cache.move_to_end(path)
#         return cache[path]
#     data = client.storage.from_("demo-images").download(path)
#     cache[path] = data
#     # Session-only bounded cache, never shared across viewers.
#     while len(cache) > 12 or sum(map(len, cache.values())) > 20 * 1024 * 1024:
#         cache.popitem(last=False)
#     return data


# def render_picture(client, row, label, key):
#     path = row.get("storage_path")
#     if not path:
#         st.info("Image file not available.")
#         return
#     try:
#         data = image_bytes(client, path)
#         filename = row.get("filename") or path.rsplit("/", 1)[-1]
#         st.image(data, caption=label, use_container_width=True)
#         st.download_button(
#             "Download Image", data=data, file_name=filename,
#             mime="image/png" if filename.lower().endswith(".png") else "image/jpeg",
#             key=f"download_{key}",
#         )
#     except Exception as exc:
#         st.warning(f"Unable to retrieve image ({type(exc).__name__}).")


# def render_capture(client, capture, related, current_section):
#     capture_id = capture["id"]
#     st.subheader(capture.get("filename") or f"Capture {capture_id}")
#     st.caption(f"Received: {format_time(capture.get('received_at'))} | Source: {capture.get('source', 'N/A')}")

#     if current_section in ("All Images", "Original Images", "Image History"):
#         st.markdown("**Original Image**")
#         render_picture(client, capture, "Original Image", f"{capture_id}_original")

#     wanted = SECTIONS if current_section in ("All Images", "Image History") else {
#         current_section: SECTIONS[current_section]
#     } if current_section in SECTIONS else {}

#     for title, pipeline in wanted.items():
#         st.markdown(f"**{title}**")
#         result = next((r for r in related if r.get("pipeline") == pipeline), None)
#         if result is None:
#             st.caption("No processed result has been uploaded for this capture.")
#             continue
#         render_picture(client, result, title, f"{capture_id}_{pipeline}")
#         if result.get("result_json") is not None:
#             with st.expander("Detection results"):
#                 st.json(result["result_json"])

#     with st.expander("Image metadata"):
#         st.write("Image size:", capture.get("image_size", 0), "bytes")
#         st.write("Status:", capture.get("status", "N/A"))
#         st.write("Received time:", format_time(capture.get("received_at")))
#     st.divider()


# st.title("EAGE Remote Monitoring Dashboard")
# st.caption("Live captures and timestamp-wise stored image results")


# @st.fragment(run_every=2)
# def dashboard():
#     # The fragment is called for every sidebar section, not only live camera.
#     receiver = st.session_state.get("live_receiver")
#     current = receiver.snapshot() if receiver else None
#     left, right = st.columns(2)

#     with left:
#         if st.button(
#             "Start MQTT Receiver",
#             disabled=bool(current and (current["running"] or current["draining"])),
#             use_container_width=True,
#         ):
#             try:
#                 receiver = start_receiver()
#                 st.rerun()
#             except ValueError as exc:
#                 st.warning(str(exc))
#             except Exception as exc:
#                 st.error(f"MQTT setup failed ({type(exc).__name__}). Check Secrets.")

#     with right:
#         if st.button(
#             "Stop MQTT Receiver",
#             disabled=not bool(current and current["running"]),
#             use_container_width=True,
#         ):
#             stop_receiver()
#             st.rerun()

#     if receiver:
#         receiver.touch()
#         current = receiver.snapshot()
#         st.write("MQTT status:", current["status"])
#         cols = st.columns(4)
#         cols[0].metric("Received", current["received"])
#         cols[1].metric("Saved", current["saved"])
#         cols[2].metric("Pending", current["pending"])
#         cols[3].metric("Failed / dropped", current["failed"] + current["dropped"])
#         if not current["auto_save"]:
#             st.caption("Live preview only — automatic cloud saving is disabled.")
#         elif current["draining"]:
#             st.info("Reception stopped; finishing queued uploads.")
#         if current["last_error"]:
#             st.warning(current["last_error"])
#     else:
#         st.info("MQTT receiver not started.")

#     if section in ("All Images", "Live Camera"):
#         st.subheader("Latest Live Camera Image")
#         frame = current["latest"] if current else None
#         if frame:
#             st.image(frame["data"], caption=format_time(frame["received_at"]), use_container_width=True)
#             st.download_button(
#                 "Download live image", frame["data"], file_name=frame["filename"],
#                 mime="image/jpeg", key="download_live",
#             )
#         else:
#             st.info("Waiting for a complete JPEG from MQTT.")

#     if section == "Live Camera":
#         return

#     st.divider()
#     st.subheader("Stored Image Results")
#     try:
#         client = get_reader()
#         if section == "Image History":
#             page = int(st.number_input("Page", min_value=1, value=1, step=1))
#         else:
#             page = 1
#         first = (page - 1) * page_size
#         response = (
#             client.table("demo_images").select("*").order("received_at", desc=True)
#             .order("id", desc=True).range(first, first + page_size - 1).execute()
#         )
#         captures = response.data or []
#     except Exception as exc:
#         st.warning(f"Cloud records unavailable ({type(exc).__name__}).")
#         st.session_state.pop("reader_client", None)
#         return

#     st.success("Cloud database connected")
#     if not captures:
#         st.info("No stored images on this page.")
#         return

#     if section == "Image History":
#         st.dataframe(
#             [{"id": c["id"], "filename": c.get("filename"),
#               "received_at": format_time(c.get("received_at")),
#               "status": c.get("status")} for c in captures],
#             hide_index=True, use_container_width=True,
#         )

#     results = []
#     if section not in ("Original Images",):
#         try:
#             results = (
#                 client.table("demo_results").select("*")
#                 .in_("input_image_id", [c["id"] for c in captures])
#                 .execute().data or []
#             )
#         except Exception:
#             st.caption("Processed result records are unavailable.")

#     for capture in captures:
#         related = [r for r in results if r["input_image_id"] == capture["id"]]
#         render_capture(client, capture, related, section)


# dashboard()












"""Authenticated, scrollable EAGE cloud viewer; no OpenCV or AI imports."""
import hmac
import traceback
from collections import OrderedDict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import streamlit as st
from supabase import create_client
from live_mqtt import start_receiver, stop_receiver

st.set_page_config(page_title="EAGE Dashboard", page_icon="📡", layout="wide")

SECTIONS = {
    "Face Recognition": "face",
    "Pose & Distance": "pose",
    "Object Detection": "object",
    "Infrared Detection": "infrared",
    "Scene Change Detection": "scene_change",
}
IST = ZoneInfo("Asia/Kolkata")


def format_time(value):
    if not value:
        return "Unavailable"
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).strftime("%d-%m-%Y %I:%M:%S %p") + " IST"
    except (TypeError, ValueError):
        return str(value)


# Existing login; fail closed if configuration is missing.
if not st.session_state.get("authenticated", False):
    st.title("EAGE Login")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        login = st.form_submit_button("Login", use_container_width=True)
        if login:
            try:
                auth = st.secrets["auth"]
                valid = (
                    hmac.compare_digest(username.encode(), str(auth["username"]).encode())
                    & hmac.compare_digest(password.encode(), str(auth["password"]).encode())
                )
                if valid:
                    st.session_state["authenticated"] = True
                    st.rerun()
                else:
                    st.error("Invalid username or password")
            except (KeyError, FileNotFoundError):
                st.error("Configure the [auth] section in this app's Secrets.")
    st.stop()


st.sidebar.title("EAGE Dashboard")
section = st.sidebar.radio(
    "Image sections",
    ["All Images", "Live Camera", "Original Images", *SECTIONS, "Image History"],
)
page_size = int(st.sidebar.selectbox("Captures per page", [1, 3, 5, 10], index=1))

if st.sidebar.button("Logout", use_container_width=True):
    stop_receiver()
    for key in ("authenticated", "live_receiver", "reader_client", "image_cache"):
        st.session_state.pop(key, None)
    st.rerun()


def get_reader():
    if "reader_client" not in st.session_state:
        st.session_state["reader_stage"] = "Read Supabase Secrets"
        config = st.secrets["supabase"]
        required = ("url", "key", "email", "password")
        for name in required:
            if name not in config:
                raise KeyError(name)
            if not isinstance(config[name], str) or not config[name].strip():
                st.session_state["reader_stage"] = f"Check quoted Supabase field: {name}"
                raise TypeError("Supabase Secret must be a non-empty quoted string")

        st.session_state["reader_stage"] = "Initialize Supabase client"
        client = create_client(config["url"], config["key"])

        st.session_state["reader_stage"] = "Authenticate read-only Supabase user"
        auth = client.auth.sign_in_with_password({
            "email": config["email"], "password": config["password"]
        })
        if auth.session is None:
            raise RuntimeError("Reader authentication failed")
        st.session_state["reader_client"] = client
    return st.session_state["reader_client"]


def image_bytes(client, path):
    cache = st.session_state.setdefault("image_cache", OrderedDict())
    if path in cache:
        cache.move_to_end(path)
        return cache[path]
    data = client.storage.from_("demo-images").download(path)
    cache[path] = data
    # Session-only bounded cache, never shared across viewers.
    while len(cache) > 12 or sum(map(len, cache.values())) > 20 * 1024 * 1024:
        cache.popitem(last=False)
    return data


def render_picture(client, row, label, key):
    path = row.get("storage_path")
    if not path:
        st.info("Image file not available.")
        return
    try:
        data = image_bytes(client, path)
        filename = row.get("filename") or path.rsplit("/", 1)[-1]
        st.image(data, caption=label, use_container_width=True)
        st.download_button(
            "Download Image", data=data, file_name=filename,
            mime="image/png" if filename.lower().endswith(".png") else "image/jpeg",
            key=f"download_{key}",
        )
    except Exception as exc:
        st.warning(f"Unable to retrieve image ({type(exc).__name__}).")


def render_capture(client, capture, related, current_section):
    capture_id = capture["id"]
    st.subheader(capture.get("filename") or f"Capture {capture_id}")
    st.caption(f"Received: {format_time(capture.get('received_at'))} | Source: {capture.get('source', 'N/A')}")

    if current_section in ("All Images", "Original Images", "Image History"):
        st.markdown("**Original Image**")
        render_picture(client, capture, "Original Image", f"{capture_id}_original")

    wanted = SECTIONS if current_section in ("All Images", "Image History") else {
        current_section: SECTIONS[current_section]
    } if current_section in SECTIONS else {}

    for title, pipeline in wanted.items():
        st.markdown(f"**{title}**")
        result = next((r for r in related if r.get("pipeline") == pipeline), None)
        if result is None:
            st.caption("No processed result has been uploaded for this capture.")
            continue
        render_picture(client, result, title, f"{capture_id}_{pipeline}")
        if result.get("result_json") is not None:
            with st.expander("Detection results"):
                st.json(result["result_json"])

    with st.expander("Image metadata"):
        st.write("Image size:", capture.get("image_size", 0), "bytes")
        st.write("Status:", capture.get("status", "N/A"))
        st.write("Received time:", format_time(capture.get("received_at")))
    st.divider()


st.title("EAGE Remote Monitoring Dashboard")
st.caption("Live captures and timestamp-wise stored image results")


@st.fragment(run_every=2)
def dashboard():
    # The fragment is called for every sidebar section, not only live camera.
    receiver = st.session_state.get("live_receiver")
    current = receiver.snapshot() if receiver else None
    left, right = st.columns(2)

    with left:
        if st.button(
            "Start MQTT Receiver",
            disabled=bool(current and (current["running"] or current["draining"])),
            use_container_width=True,
        ):
            try:
                receiver = start_receiver()
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
            except Exception as exc:
                st.error(f"MQTT setup failed ({type(exc).__name__}). Check Secrets.")

    with right:
        if st.button(
            "Stop MQTT Receiver",
            disabled=not bool(current and current["running"]),
            use_container_width=True,
        ):
            stop_receiver()
            st.rerun()

    if receiver:
        receiver.touch()
        current = receiver.snapshot()
        st.write("MQTT status:", current["status"])
        cols = st.columns(4)
        cols[0].metric("Received", current["received"])
        cols[1].metric("Saved", current["saved"])
        cols[2].metric("Pending", current["pending"])
        cols[3].metric("Failed / dropped", current["failed"] + current["dropped"])
        if not current["auto_save"]:
            st.caption("Live preview only — automatic cloud saving is disabled.")
        elif current["draining"]:
            st.info("Reception stopped; finishing queued uploads.")
        if current["last_error"]:
            st.warning(current["last_error"])
    else:
        st.info("MQTT receiver not started.")

    if section in ("All Images", "Live Camera"):
        st.subheader("Latest Live Camera Image")
        frame = current["latest"] if current else None
        if frame:
            st.image(frame["data"], caption=format_time(frame["received_at"]), use_container_width=True)
            st.download_button(
                "Download live image", frame["data"], file_name=frame["filename"],
                mime="image/jpeg", key="download_live",
            )
        else:
            st.info("Waiting for a complete JPEG from MQTT.")

    if section == "Live Camera":
        return

    st.divider()
    st.subheader("Stored Image Results")
    try:
        client = get_reader()
        st.session_state["reader_stage"] = "Calculate image page"
        if section == "Image History":
            page = int(st.number_input("Page", min_value=1, value=1, step=1))
        else:
            page = 1
        first = (page - 1) * int(page_size)

        st.session_state["reader_stage"] = "Query demo_images"
        # Use a simple ordered limit for the first page; range only for pagination.
        query = client.table("demo_images").select("*").order("received_at", desc=True)
        if first == 0:
            response = query.limit(int(page_size)).execute()
        else:
            response = query.range(first, first + int(page_size) - 1).execute()

        st.session_state["reader_stage"] = "Read returned database rows"
        captures = response.data or []
    except Exception as exc:
        st.error("Cloud records unavailable")
        st.write("Stage:", st.session_state.get("reader_stage", "Unknown"))
        st.write("Error Type:", type(exc).__name__)
        code = getattr(exc, "code", None)
        if isinstance(code, (str, int)) and len(str(code)) <= 64:
            # Show short known error-code format only, not exception text.
            if all(ch.isalnum() or ch in "_-" for ch in str(code)):
                st.write("Error Code:", code)
        for frame in traceback.extract_tb(exc.__traceback__)[-3:]:
            st.write(f"Function: {frame.name}, Line: {frame.lineno}")
        st.session_state.pop("reader_client", None)
        return

    st.success("Cloud database connected")
    if not captures:
        st.info("No stored images on this page.")
        return

    if section == "Image History":
        st.dataframe(
            [{"id": c["id"], "filename": c.get("filename"),
              "received_at": format_time(c.get("received_at")),
              "status": c.get("status")} for c in captures],
            hide_index=True, use_container_width=True,
        )

    results = []
    if section not in ("Original Images",):
        try:
            results = (
                client.table("demo_results").select("*")
                .in_("input_image_id", [c["id"] for c in captures])
                .execute().data or []
            )
        except Exception:
            st.caption("Processed result records are unavailable.")

    for capture in captures:
        related = [r for r in results if r["input_image_id"] == capture["id"]]
        render_capture(client, capture, related, section)


dashboard()
