# import streamlit as st

# st.set_page_config(
#     page_title="EAGE Dashboard",
#     layout="wide"
# )

# st.title("EAGE Remote Monitoring Dashboard")

# st.success("Cloud deployment is working!")

# st.info("Waiting for image data from the receiver.")




import hmac
import streamlit as st

st.set_page_config(
    page_title="EAGE Dashboard",
    layout="wide"
)


# Initialize login session
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False


# Login screen
if not st.session_state.authenticated:

    st.title("EAGE Login")

    with st.form("login_form"):

        username = st.text_input("Username")
        password = st.text_input("Password", type="password")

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


# Dashboard after successful login
st.title("EAGE Remote Monitoring Dashboard")

if st.sidebar.button("Logout"):

    st.session_state.authenticated = False
    st.rerun()

st.success("Login successful!")

st.info("Waiting for image data from the receiver.")
