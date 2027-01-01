
# import hmac
# import streamlit as st
# from supabase import create_client


# # ==================================================
# # PAGE CONFIGURATION
# # ==================================================

# st.set_page_config(
#     page_title="EAGE Dashboard",
#     page_icon="📡",
#     layout="wide"
# )


# # ==================================================
# # LOGIN SESSION
# # ==================================================

# if "authenticated" not in st.session_state:
#     st.session_state.authenticated = False


# # ==================================================
# # LOGIN SCREEN
# # ==================================================

# if not st.session_state.authenticated:

#     st.title("EAGE Login")

#     with st.form("login_form"):

#         username = st.text_input("Username")

#         password = st.text_input(
#             "Password",
#             type="password"
#         )

#         login = st.form_submit_button(
#             "Login",
#             use_container_width=True
#         )

#         if login:

#             valid_username = hmac.compare_digest(
#                 username.encode(),
#                 st.secrets["auth"]["username"].encode()
#             )

#             valid_password = hmac.compare_digest(
#                 password.encode(),
#                 st.secrets["auth"]["password"].encode()
#             )

#             if valid_username and valid_password:

#                 st.session_state.authenticated = True
#                 st.rerun()

#             else:

#                 st.error("Invalid username or password")

#     st.stop()


# # ==================================================
# # SIDEBAR
# # ==================================================

# st.sidebar.title("EAGE Dashboard")

# st.sidebar.success("Logged in successfully")

# if st.sidebar.button(
#     "Logout",
#     use_container_width=True
# ):

#     st.session_state.authenticated = False

#     st.rerun()


# # ==================================================
# # MAIN DASHBOARD
# # ==================================================

# st.title("EAGE Remote Monitoring Dashboard")

# st.success("Login successful!")


# # ==================================================
# # STEP 1: LOAD SUPABASE CONFIGURATION
# # ==================================================

# try:

#     config = st.secrets["supabase"]

#     supabase_url = config["url"]
#     supabase_key = config["key"]
#     supabase_email = config["email"]
#     supabase_password = config["password"]

#     st.success("Step 1: Configuration loaded")

# except Exception as e:

#     st.error("Step 1 Failed: Check Streamlit Secrets")

#     st.write("Error Type:", type(e).__name__)

#     st.stop()


# # ==================================================
# # STEP 2: CREATE SUPABASE CLIENT
# # ==================================================

# try:

#     supabase = create_client(
#         supabase_url,
#         supabase_key
#     )

#     st.success("Step 2: Supabase client initialized")

# except Exception as e:

#     st.error("Step 2 Failed: Client initialization")

#     st.write("Error Type:", type(e).__name__)

#     st.write(
#         "Error Code:",
#         getattr(e, "code", "Not available")
#     )

#     st.stop()


# # ==================================================
# # STEP 3: AUTHENTICATE SUPABASE USER
# # ==================================================

# try:

#     auth_response = supabase.auth.sign_in_with_password({

#         "email": supabase_email,
#         "password": supabase_password

#     })

#     if auth_response.session is None:

#         st.error("Supabase authentication failed")

#         st.stop()

#     st.success("Step 3: Supabase authentication successful")

# except Exception as e:

#     st.error("Step 3 Failed: Supabase authentication")

#     st.write("Error Type:", type(e).__name__)

#     st.write(
#         "Error Code:",
#         getattr(e, "code", "Not available")
#     )

#     st.stop()


# # ==================================================
# # STEP 4: FETCH DATABASE RECORDS
# # ==================================================

# try:

#     response = (

#         supabase.table("demo_images")
#         .select("*")
#         .order("id", desc=True)
#         .limit(100)
#         .execute()

#     )

#     records = response.data

#     st.success("Step 4: Database connected successfully")

# except Exception as e:

#     st.error("Step 4 Failed: Database query")

#     st.write("Error Type:", type(e).__name__)

#     st.write(
#         "Error Code:",
#         getattr(e, "code", "Not available")
#     )

#     st.stop()


# # ==================================================
# # DASHBOARD METRICS
# # ==================================================

# st.divider()

# col1, col2, col3 = st.columns(3)

# with col1:

#     st.metric(
#         "Records Retrieved",
#         len(records)
#     )

# with col2:

#     st.metric(
#         "Database Status",
#         "Connected"
#     )

# with col3:

#     st.metric(
#         "MQTT Receiver",
#         "Not Connected"
#     )


# # ==================================================
# # DISPLAY DATABASE RECORDS
# # ==================================================

# st.subheader("Received Image Records")

# if records:

#     st.dataframe(
#         records,
#         use_container_width=True,
#         hide_index=True
#     )

#     latest = records[0]

#     st.divider()

#     st.subheader("Latest Image Information")


#     # ==============================================
#     # IMAGE PREVIEW
#     # ==============================================

#     image_path = latest.get("storage_path")

#     image_data = None

#     if image_path:

#         try:

#             image_data = (

#                 supabase.storage
#                 .from_("demo-images")
#                 .download(image_path)

#             )

#         except Exception as e:

#             st.error("Unable to retrieve image.")

#             st.write(
#                 "Error Type:",
#                 type(e).__name__
#             )

#             st.write(
#                 "Error Code:",
#                 getattr(e, "code", "Not available")
#             )


#         if image_data:

#             st.image(
#                 image_data,
#                 caption=latest.get(
#                     "filename",
#                     "Received Image"
#                 ),
#                 use_container_width=True
#             )


#             # ======================================
#             # DOWNLOAD IMAGE
#             # ======================================

#             filename = latest.get(
#                 "filename",
#                 "image.jpg"
#             )

#             mime_type = (
#                 "image/png"
#                 if filename.lower().endswith(".png")
#                 else "image/jpeg"
#             )

#             st.download_button(

#                 label="Download Image",

#                 data=image_data,

#                 file_name=filename,

#                 mime=mime_type,

#                 use_container_width=True

#             )

#     else:

#         st.warning("Image has not been uploaded to cloud storage.")


#     # ==============================================
#     # IMAGE INFORMATION
#     # ==============================================

#     st.subheader("Image Metadata")

#     st.write(
#         "Filename:",
#         latest.get("filename", "N/A")
#     )

#     st.write(
#         "Source:",
#         latest.get("source", "N/A")
#     )

#     st.write(
#         "Received Time:",
#         latest.get("received_at", "N/A")
#     )

#     st.write(
#         "Image Size:",
#         latest.get("image_size", 0),
#         "bytes"
#     )

#     st.write(
#         "Status:",
#         latest.get("status", "N/A")
#     )

# else:

#     st.info("No image records available.")


# # ==================================================
# # REFRESH DASHBOARD
# # ==================================================

# st.divider()

# if st.button(
#     "Refresh Dashboard",
#     use_container_width=True
# ):

#     st.rerun()



















# import hmac
# import streamlit as st

# from supabase import create_client
# from live_mqtt import show_live_images, stop_receiver


# # ==================================================
# # PAGE CONFIGURATION
# # ==================================================

# st.set_page_config(
#     page_title="EAGE Dashboard",
#     page_icon="📡",
#     layout="wide"
# )


# # ==================================================
# # LOGIN SESSION
# # ==================================================

# if "authenticated" not in st.session_state:

#     st.session_state.authenticated = False


# # ==================================================
# # LOGIN SCREEN
# # ==================================================

# if not st.session_state.authenticated:

#     st.title("EAGE Login")

#     with st.form("login_form"):

#         username = st.text_input("Username")

#         password = st.text_input(
#             "Password",
#             type="password"
#         )

#         login = st.form_submit_button(
#             "Login",
#             use_container_width=True
#         )

#         if login:

#             valid_username = hmac.compare_digest(
#                 username.encode(),
#                 st.secrets["auth"]["username"].encode()
#             )

#             valid_password = hmac.compare_digest(
#                 password.encode(),
#                 st.secrets["auth"]["password"].encode()
#             )

#             if valid_username and valid_password:

#                 st.session_state.authenticated = True

#                 st.rerun()

#             else:

#                 st.error("Invalid username or password")

#     st.stop()


# # ==================================================
# # SIDEBAR
# # ==================================================

# st.sidebar.title("EAGE Dashboard")

# st.sidebar.success("Logged in successfully")


# # ==================================================
# # VIEWING MODE
# # ==================================================

# view_mode = st.sidebar.radio(

#     "Select Viewing Mode",

#     [
#         "Live MQTT Images",
#         "Cloud Stored Images"
#     ]

# )


# # ==================================================
# # LOGOUT
# # ==================================================

# if st.sidebar.button(

#     "Logout",

#     use_container_width=True

# ):

#     stop_receiver()

#     st.session_state.authenticated = False

#     st.rerun()


# # ==================================================
# # MAIN DASHBOARD
# # ==================================================

# st.title("EAGE Remote Monitoring Dashboard")


# # ==================================================
# # LIVE MQTT IMAGE VIEWER
# # ==================================================

# if view_mode == "Live MQTT Images":

#     show_live_images()

#     st.stop()


# # ==================================================
# # STOP MQTT WHEN VIEWING STORED IMAGES
# # ==================================================

# stop_receiver()


# # ==================================================
# # SUPABASE CONFIGURATION
# # ==================================================

# try:

#     config = st.secrets["supabase"]

#     supabase_url = config["url"]

#     supabase_key = config["key"]

#     supabase_email = config["email"]

#     supabase_password = config["password"]

# except Exception as e:

#     st.error("Check Streamlit Secrets")

#     st.write("Error Type:", type(e).__name__)

#     st.stop()


# # ==================================================
# # CONNECT SUPABASE
# # ==================================================

# try:

#     supabase = create_client(

#         supabase_url,

#         supabase_key

#     )

#     auth_response = supabase.auth.sign_in_with_password({

#         "email": supabase_email,

#         "password": supabase_password

#     })

#     if auth_response.session is None:

#         st.error("Database authentication failed")

#         st.stop()

#     st.success("Cloud database connected successfully")

# except Exception as e:

#     st.error("Supabase connection failed")

#     st.write("Error Type:", type(e).__name__)

#     st.write(
#         "Error Code:",
#         getattr(e, "code", "Not available")
#     )

#     st.stop()


# # ==================================================
# # FETCH CLOUD DATABASE RECORDS
# # ==================================================

# try:

#     response = (

#         supabase.table("demo_images")

#         .select("*")

#         .order("id", desc=True)

#         .limit(100)

#         .execute()

#     )

#     records = response.data

# except Exception as e:

#     st.error("Failed to retrieve database records")

#     st.write("Error Type:", type(e).__name__)

#     st.write(
#         "Error Code:",
#         getattr(e, "code", "Not available")
#     )

#     st.stop()


# # ==================================================
# # DASHBOARD STATISTICS
# # ==================================================

# col1, col2 = st.columns(2)

# with col1:

#     st.metric(

#         "Records Retrieved",

#         len(records)

#     )

# with col2:

#     st.metric(

#         "Database Status",

#         "Connected"

#     )


# # ==================================================
# # DISPLAY DATABASE RECORDS
# # ==================================================

# st.subheader("Received Image Records")

# if not records:

#     st.info("No images available")

#     st.stop()


# st.dataframe(

#     records,

#     use_container_width=True,

#     hide_index=True

# )


# # ==================================================
# # SELECT IMAGE
# # ==================================================

# image_ids = [

#     record["id"]

#     for record in records

# ]

# selected_id = st.selectbox(

#     "Select Image",

#     image_ids,

#     format_func=lambda image_id: next(

#         f'{record["filename"]} (ID: {image_id})'

#         for record in records

#         if record["id"] == image_id

#     )

# )

# latest = next(

#     record

#     for record in records

#     if record["id"] == selected_id

# )


# # ==================================================
# # DISPLAY IMAGE
# # ==================================================

# st.divider()

# st.subheader("Image Preview")

# image_path = latest.get("storage_path")

# if image_path:

#     try:

#         image_data = (

#             supabase.storage

#             .from_("demo-images")

#             .download(image_path)

#         )

#         st.image(

#             image_data,

#             caption=latest.get("filename", "Image"),

#             use_container_width=True

#         )


#         # ==========================================
#         # DOWNLOAD
#         # ==========================================

#         filename = latest.get(

#             "filename",
#             "image.jpg"

#         )

#         mime_type = (

#             "image/png"

#             if filename.lower().endswith(".png")

#             else "image/jpeg"

#         )

#         st.download_button(

#             label="Download Image",

#             data=image_data,

#             file_name=filename,

#             mime=mime_type,

#             use_container_width=True

#         )

#     except Exception as e:

#         st.error("Unable to retrieve image")

#         st.write("Error Type:", type(e).__name__)

#         st.write(
#             "Error Code:",
#             getattr(e, "code", "Not available")
#         )

# else:

#     st.warning("Image storage path is not available")


# # ==================================================
# # IMAGE INFORMATION
# # ==================================================

# st.subheader("Image Metadata")

# st.write(

#     "Filename:",

#     latest.get("filename", "N/A")

# )

# st.write(

#     "Source:",

#     latest.get("source", "N/A")

# )

# st.write(

#     "Received Time:",

#     latest.get("received_at", "N/A")

# )

# st.write(

#     "Image Size:",

#     latest.get("image_size", 0),

#     "bytes"

# )

# st.write(

#     "Status:",

#     latest.get("status", "N/A")

# )


# # ==================================================
# # REFRESH DASHBOARD
# # ==================================================

# st.divider()

# if st.button(

#     "Refresh Dashboard",

#     use_container_width=True





"""Authenticated, scrollable EAGE cloud viewer; no OpenCV or AI imports."""
import hmac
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
page_size = st.sidebar.selectbox("Captures per page", [1, 3, 5, 10], index=1)

if st.sidebar.button("Logout", use_container_width=True):
    stop_receiver()
    for key in ("authenticated", "live_receiver", "reader_client", "image_cache"):
        st.session_state.pop(key, None)
    st.rerun()


def get_reader():
    if "reader_client" not in st.session_state:
        config = st.secrets["supabase"]
        client = create_client(config["url"], config["key"])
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
        if section == "Image History":
            page = int(st.number_input("Page", min_value=1, value=1, step=1))
        else:
            page = 1
        first = (page - 1) * page_size
        response = (
            client.table("demo_images").select("*").order("received_at", desc=True)
            .order("id", desc=True).range(first, first + page_size - 1).execute()
        )
        captures = response.data or []
    except Exception as exc:
        st.warning(f"Cloud records unavailable ({type(exc).__name__}).")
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


):

    st.rerun()
