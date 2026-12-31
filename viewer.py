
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



















import hmac
import streamlit as st

from supabase import create_client
from live_mqtt import show_live_images, stop_receiver


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="EAGE Dashboard",
    page_icon="📡",
    layout="wide"
)


# ==================================================
# LOGIN SESSION
# ==================================================

if "authenticated" not in st.session_state:

    st.session_state.authenticated = False


# ==================================================
# LOGIN SCREEN
# ==================================================

if not st.session_state.authenticated:

    st.title("EAGE Login")

    with st.form("login_form"):

        username = st.text_input("Username")

        password = st.text_input(
            "Password",
            type="password"
        )

        login = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if login:

            valid_username = hmac.compare_digest(
                username.encode(),
                st.secrets["auth"]["username"].encode()
            )

            valid_password = hmac.compare_digest(
                password.encode(),
                st.secrets["auth"]["password"].encode()
            )

            if valid_username and valid_password:

                st.session_state.authenticated = True

                st.rerun()

            else:

                st.error("Invalid username or password")

    st.stop()


# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("EAGE Dashboard")

st.sidebar.success("Logged in successfully")


# ==================================================
# VIEWING MODE
# ==================================================

view_mode = st.sidebar.radio(

    "Select Viewing Mode",

    [
        "Live MQTT Images",
        "Cloud Stored Images"
    ]

)


# ==================================================
# LOGOUT
# ==================================================

if st.sidebar.button(

    "Logout",

    use_container_width=True

):

    stop_receiver()

    st.session_state.authenticated = False

    st.rerun()


# ==================================================
# MAIN DASHBOARD
# ==================================================

st.title("EAGE Remote Monitoring Dashboard")


# ==================================================
# LIVE MQTT IMAGE VIEWER
# ==================================================

if view_mode == "Live MQTT Images":

    show_live_images()

    st.stop()


# ==================================================
# STOP MQTT WHEN VIEWING STORED IMAGES
# ==================================================

stop_receiver()


# ==================================================
# SUPABASE CONFIGURATION
# ==================================================

try:

    config = st.secrets["supabase"]

    supabase_url = config["url"]

    supabase_key = config["key"]

    supabase_email = config["email"]

    supabase_password = config["password"]

except Exception as e:

    st.error("Check Streamlit Secrets")

    st.write("Error Type:", type(e).__name__)

    st.stop()


# ==================================================
# CONNECT SUPABASE
# ==================================================

try:

    supabase = create_client(

        supabase_url,

        supabase_key

    )

    auth_response = supabase.auth.sign_in_with_password({

        "email": supabase_email,

        "password": supabase_password

    })

    if auth_response.session is None:

        st.error("Database authentication failed")

        st.stop()

    st.success("Cloud database connected successfully")

except Exception as e:

    st.error("Supabase connection failed")

    st.write("Error Type:", type(e).__name__)

    st.write(
        "Error Code:",
        getattr(e, "code", "Not available")
    )

    st.stop()


# ==================================================
# FETCH CLOUD DATABASE RECORDS
# ==================================================

try:

    response = (

        supabase.table("demo_images")

        .select("*")

        .order("id", desc=True)

        .limit(100)

        .execute()

    )

    records = response.data

except Exception as e:

    st.error("Failed to retrieve database records")

    st.write("Error Type:", type(e).__name__)

    st.write(
        "Error Code:",
        getattr(e, "code", "Not available")
    )

    st.stop()


# ==================================================
# DASHBOARD STATISTICS
# ==================================================

col1, col2 = st.columns(2)

with col1:

    st.metric(

        "Records Retrieved",

        len(records)

    )

with col2:

    st.metric(

        "Database Status",

        "Connected"

    )


# ==================================================
# DISPLAY DATABASE RECORDS
# ==================================================

st.subheader("Received Image Records")

if not records:

    st.info("No images available")

    st.stop()


st.dataframe(

    records,

    use_container_width=True,

    hide_index=True

)


# ==================================================
# SELECT IMAGE
# ==================================================

image_ids = [

    record["id"]

    for record in records

]

selected_id = st.selectbox(

    "Select Image",

    image_ids,

    format_func=lambda image_id: next(

        f'{record["filename"]} (ID: {image_id})'

        for record in records

        if record["id"] == image_id

    )

)

latest = next(

    record

    for record in records

    if record["id"] == selected_id

)


# ==================================================
# DISPLAY IMAGE
# ==================================================

st.divider()

st.subheader("Image Preview")

image_path = latest.get("storage_path")

if image_path:

    try:

        image_data = (

            supabase.storage

            .from_("demo-images")

            .download(image_path)

        )

        st.image(

            image_data,

            caption=latest.get("filename", "Image"),

            use_container_width=True

        )


        # ==========================================
        # DOWNLOAD
        # ==========================================

        filename = latest.get(

            "filename",
            "image.jpg"

        )

        mime_type = (

            "image/png"

            if filename.lower().endswith(".png")

            else "image/jpeg"

        )

        st.download_button(

            label="Download Image",

            data=image_data,

            file_name=filename,

            mime=mime_type,

            use_container_width=True

        )

    except Exception as e:

        st.error("Unable to retrieve image")

        st.write("Error Type:", type(e).__name__)

        st.write(
            "Error Code:",
            getattr(e, "code", "Not available")
        )

else:

    st.warning("Image storage path is not available")


# ==================================================
# IMAGE INFORMATION
# ==================================================

st.subheader("Image Metadata")

st.write(

    "Filename:",

    latest.get("filename", "N/A")

)

st.write(

    "Source:",

    latest.get("source", "N/A")

)

st.write(

    "Received Time:",

    latest.get("received_at", "N/A")

)

st.write(

    "Image Size:",

    latest.get("image_size", 0),

    "bytes"

)

st.write(

    "Status:",

    latest.get("status", "N/A")

)


# ==================================================
# REFRESH DASHBOARD
# ==================================================

st.divider()

if st.button(

    "Refresh Dashboard",

    use_container_width=True

):

    st.rerun()
