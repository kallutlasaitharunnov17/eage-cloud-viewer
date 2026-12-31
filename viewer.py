# # import streamlit as st

# # st.set_page_config(
# #     page_title="EAGE Dashboard",
# #     layout="wide"
# # )

# # st.title("EAGE Remote Monitoring Dashboard")

# # st.success("Cloud deployment is working!")

# # st.info("Waiting for image data from the receiver.")




# import hmac
# import streamlit as st
# from supabase import create_client

# st.set_page_config(
#     page_title="EAGE Dashboard",
#     layout="wide"
# )


# # Initialize login session
# if "authenticated" not in st.session_state:
#     st.session_state.authenticated = False


# # Login screen
# if not st.session_state.authenticated:

#     st.title("EAGE Login")

#     with st.form("login_form"):

#         username = st.text_input("Username")
#         password = st.text_input("Password", type="password")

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


# # Dashboard after successful login
# st.title("EAGE Remote Monitoring Dashboard")

# if st.sidebar.button("Logout"):

#     st.session_state.authenticated = False
#     st.rerun()

# st.success("Login successful!")

# st.info("Waiting for image data from the receiver.")














import hmac
import streamlit as st
from supabase import create_client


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

                 st.error("Database connection failed.")

    st.write("Error Type:", type(e).__name__)

    st.write(
        "Error Code:",
        getattr(e, "code", "Not available")
    )

    st.stop()


# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("EAGE Dashboard")

st.sidebar.success("Logged in successfully")

if st.sidebar.button(
    "Logout",
    use_container_width=True
):

    st.session_state.authenticated = False

    st.rerun()


# ==================================================
# MAIN DASHBOARD
# ==================================================

st.title("EAGE Remote Monitoring Dashboard")

st.success("Login successful!")

st.subheader("Cloud Database Records")


# ==================================================
# SUPABASE DATABASE CONNECTION
# ==================================================

try:

    # Initialize Supabase client
    supabase = create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["key"]
    )

    # Authenticate database user
    supabase.auth.sign_in_with_password({

        "email": st.secrets["supabase"]["email"],

        "password": st.secrets["supabase"]["password"]

    })

    # Database connection status
    st.success("Cloud database connected successfully!")


    # ==============================================
    # FETCH IMAGE RECORDS
    # ==============================================

    response = (

        supabase.table("demo_images")

        .select("*")

        .order("id", desc=True)

        .limit(100)

        .execute()

    )

    records = response.data


    # ==============================================
    # DASHBOARD METRICS
    # ==============================================

    col1, col2, col3 = st.columns(3)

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

    with col3:

        st.metric(
            "Receiver Status",
            "Not Connected"
        )


    # ==============================================
    # DISPLAY DATABASE RECORDS
    # ==============================================

    st.divider()

    st.subheader("Received Image Records")

    if records:

        st.dataframe(
            records,
            use_container_width=True,
            hide_index=True
        )

        # Display latest database record
        latest = records[0]

        st.subheader("Latest Image Information")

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

    else:

        st.info("No image records available.")


    # ==============================================
    # MANUAL REFRESH
    # ==============================================

    if st.button("Refresh Dashboard"):

        st.rerun()


# ==================================================
# ERROR HANDLING
# ==================================================

except Exception:

    st.error(
        "Database connection failed. "
        "Check credentials and access permissions."
    )
