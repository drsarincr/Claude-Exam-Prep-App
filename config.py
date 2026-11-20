"""API key management - prompts user via Streamlit UI, validates with Haiku model."""

import streamlit as st
from constants import API_BASE_URL, API_MODEL, DEFAULT_PORTKEY_API_KEY, get_logger

logger = get_logger("config")

SESSION_KEY_API_KEY = "portkey_api_key"
SESSION_KEY_MODEL = "portkey_model"
SESSION_KEY_VALIDATED = "api_key_validated"


def get_api_key() -> str:
    """Return the stored API key from session state, or empty string."""
    return st.session_state.get(SESSION_KEY_API_KEY, "")


def get_model() -> str:
    """Return the configured model."""
    return st.session_state.get(SESSION_KEY_MODEL, API_MODEL)


def is_api_configured() -> bool:
    """Check if a valid API key has been validated."""
    return st.session_state.get(SESSION_KEY_VALIDATED, False)


def validate_api_key(api_key: str, model: str) -> tuple[bool, str]:
    """Validate an API key + model combo by making a minimal call via Portkey.

    Accepts any format of API key (prefixed, unprefixed, various lengths).
    Returns (success: bool, message: str).
    """
    if not api_key or not api_key.strip():
        return False, "API key cannot be empty."

    if not model or not model.strip():
        return False, "Model cannot be empty."

    api_key = api_key.strip()
    model = model.strip()

    try:
        from anthropic import Anthropic

        client = Anthropic(
            api_key="dummy",
            base_url=API_BASE_URL,
            default_headers={"x-portkey-api-key": api_key},
        )

        response = client.messages.create(
            model=model,
            max_tokens=10,
            messages=[{"role": "user", "content": "Reply with only: OK"}],
        )

        result = response.content[0].text.strip()
        if result:
            logger.info("API key + model validated successfully: %s", model)
            return True, f"Connected! Model: {model} | Response: {result}"
        else:
            return False, "API returned empty response. Please check your key and model."

    except Exception as e:
        error_msg = str(e)
        logger.warning("Validation failed: %s", error_msg)

        if "401" in error_msg or "unauthorized" in error_msg.lower():
            return False, "Invalid API key (401 Unauthorized). Please check your key."
        elif "403" in error_msg or "forbidden" in error_msg.lower():
            return False, "API key forbidden (403). Your key may lack required permissions."
        elif "429" in error_msg or "rate" in error_msg.lower():
            return False, "Rate limited. Please wait a moment and try again."
        elif "timeout" in error_msg.lower() or "connect" in error_msg.lower():
            return False, "Connection timed out. Please check your network and the API endpoint."
        elif "model" in error_msg.lower():
            return False, f"Model error: {error_msg}. Check your MY_MODEL value."
        else:
            return False, f"Validation failed: {error_msg}"


def show_api_key_setup():
    """Render the API key + model setup UI. Blocks the app until both are validated."""
    st.markdown("---")
    st.markdown("## API Configuration")
    st.info("Enter your Portkey API key and model name to start using the quiz.")

    api_key = st.text_input(
        "PORTKEY_API_KEY",
        value=DEFAULT_PORTKEY_API_KEY,
        type="password",
        placeholder="Enter your Portkey API key",
        help="Default key is prefilled and masked as a password for security.",
    )

    model = st.text_input(
        "MY_MODEL",
        value=API_MODEL,
        placeholder="e.g. @dsvertex/anthropic.claude-haiku-4-5@20251001",
        help="The full model identifier routed through the Portkey gateway.",
    )

    col1, col2 = st.columns([1, 3])
    with col1:
        validate_btn = st.button("Validate & Connect", type="primary", use_container_width=True)

    if validate_btn:
        if not api_key:
            st.error("Please enter your PORTKEY_API_KEY.")
            return False
        if not model:
            st.error("Please enter your MY_MODEL.")
            return False

        with st.spinner(f"Validating with {model.strip()}..."):
            success, message = validate_api_key(api_key.strip(), model.strip())

        if success:
            st.session_state[SESSION_KEY_API_KEY] = api_key.strip()
            st.session_state[SESSION_KEY_MODEL] = model.strip()
            st.session_state[SESSION_KEY_VALIDATED] = True
            st.success(message)
            st.rerun()
            return True
        else:
            st.error(message)
            return False

    return False


def render_api_status():
    """Show current API status in the sidebar."""
    if is_api_configured():
        model = get_model()
        st.success("API connected")
        st.caption(f"Model: {model}")
        with st.expander("Change Credentials"):
            if st.button("Disconnect", use_container_width=True):
                st.session_state[SESSION_KEY_VALIDATED] = False
                st.session_state[SESSION_KEY_API_KEY] = ""
                st.session_state[SESSION_KEY_MODEL] = ""
                st.rerun()
    else:
        st.error("API not configured")
