# delta_btc_dashboard.py
import os
import json
import requests
import streamlit as st
from delta_rest_client import DeltaRestClient
from tabs import options_chain_tab

# Load configuration from config.json
def load_config():
    """Load API keys from config.json file"""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    try:
        with open(config_path, "r") as f:
            config = json.load(f)
            return config.get("api_key", ""), config.get("api_secret", "")
    except FileNotFoundError:
        return "", ""
    except json.JSONDecodeError:
        st.sidebar.warning("Invalid JSON in config.json")
        return "", ""

# Save configuration to config.json
def save_config(api_key, api_secret):
    """Save API keys to config.json file"""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    config = {"api_key": api_key, "api_secret": api_secret}
    try:
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)
        return True, "Keys saved successfully to config.json"
    except Exception as e:
        return False, f"Failed to save config: {e}"

# Load default keys from config.json
default_api_key, default_api_secret = load_config()

# Config
BASE_URL = "https://api.india.delta.exchange"  # production India
st.set_page_config(page_title="BTC Dashboard - Delta Exchange", layout="wide")
st.title("📊 BTC Dashboard — Delta Exchange India")

# Sidebar: API credentials (do NOT paste secrets in public)
st.sidebar.header("Credentials / Config")

# Check if keys are loaded from config
if default_api_key and default_api_secret:
    st.sidebar.success("✅ Keys loaded from config.json")
else:
    st.sidebar.info("💡 Enter your API keys below and click 'Save Keys' to persist them")

api_key = st.sidebar.text_input("API Key", value=default_api_key or os.getenv("DELTA_API_KEY", ""), type="password")
api_secret = st.sidebar.text_input("API Secret", value=default_api_secret or os.getenv("DELTA_API_SECRET", ""), type="password")

# Save Keys button
if st.sidebar.button("💾 Save Keys to config.json"):
    if api_key and api_secret:
        success, message = save_config(api_key, api_secret)
        if success:
            st.sidebar.success(message)
            st.sidebar.info("🔄 Please refresh the page to reload saved keys")
        else:
            st.sidebar.error(message)
    else:
        st.sidebar.warning("⚠️ Please enter both API Key and Secret before saving")

use_client = st.sidebar.checkbox("Use delta-rest-client (if installed)", value=True)

# Initialise client safely (requires base_url)
delta = None
if use_client and DeltaRestClient is not None:
    if api_key and api_secret:
        try:
            delta = DeltaRestClient(base_url=BASE_URL, api_key=api_key, api_secret=api_secret)
            st.sidebar.success("✅ DeltaRestClient initialized successfully")
        except Exception as e:
            st.sidebar.error(f"❌ Failed to initialize DeltaRestClient: {e}")
            delta = None
    else:
        st.sidebar.warning("⚠️ Enter API key & secret above to initialize authenticated client")
else:
    if use_client:
        st.sidebar.warning("⚠️ delta-rest-client not installed; REST fallback will be used")
    else:
        st.sidebar.info("ℹ️ Using REST fallback only")

# Helper: REST fallback for endpoints
def rest_get(path, params=None, timeout=10):
    url = BASE_URL.rstrip("/") + path
    headers = {"Accept": "application/json"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"REST GET {url} failed: {e}")
        return None

# -------- Options Chain Tab --------
options_chain_tab.render(rest_get)

# Footer
st.sidebar.markdown("---")
st.sidebar.markdown("Docs: https://docs.delta.exchange/")
st.sidebar.markdown("delta-rest-client (PyPI): https://pypi.org/project/delta-rest-client/")
