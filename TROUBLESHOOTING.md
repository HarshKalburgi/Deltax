# WebSocket Connection Troubleshooting

## Issue: Stuck at "🟡 Connecting to WebSocket..."

### Step 1: Check Console Output

When you run `streamlit run app.py`, you should see console output like:

```
Attempting to connect to wss://api.india.delta.exchange:2096...
  Still connecting... (0s)
  Still connecting... (1s)
✓ _on_open called - WebSocket connection established!
✓ WebSocket connected successfully!
```

If you see error messages, note them down.

### Step 2: Common Issues and Solutions

#### Issue: Connection Timeout
**Console shows:**
```
✗ Connection timeout after 10 seconds
```

**Solutions:**
1. Check your internet connection
2. Verify Delta Exchange API is accessible:
   ```bash
   curl https://api.india.delta.exchange/v2/products
   ```
3. Check if firewall is blocking WebSocket connections
4. Try disabling VPN if you're using one

#### Issue: SSL Certificate Error
**Console shows:**
```
✗ WebSocket error: [SSL: CERTIFICATE_VERIFY_FAILED]
```

**Solution:** The code already includes `ssl.CERT_NONE` to skip verification. This should not happen.

#### Issue: Connection Refused or Timeout
**Console shows:**
```
✗ WebSocket error: Connection refused
✗ Connection timeout after 10 seconds
[WinError 10060] A connection attempt failed...
```

**Solutions:**
1. **FIXED**: The code now uses the correct WebSocket endpoint: `wss://production-esocket.delta.exchange`
2. Verify Delta Exchange API is up: https://status.delta.exchange/
3. If still failing, try alternative endpoints in `delta_websocket_client.py`:
   ```python
   # Option 1: Production (default, recommended)
   def __init__(self, base_url="wss://production-esocket.delta.exchange"):

   # Option 2: Testnet (if production doesn't work)
   def __init__(self, base_url="wss://testnet-esocket.delta.exchange"):
   ```

#### Issue: No Console Output at All
**Nothing appears in console**

**Solutions:**
1. Make sure you're running from terminal/command prompt
2. Check if `websocket-client` is installed:
   ```bash
   pip show websocket-client
   ```
3. If not installed:
   ```bash
   pip install websocket-client
   ```

### Step 3: Test WebSocket Manually

Create a test file `test_ws.py`:

```python
from delta_websocket_client import DeltaWebSocketClient
import time

# Test connection
print("Testing WebSocket connection...")
client = DeltaWebSocketClient()

if client.connect():
    print("✓ Connection successful!")
    time.sleep(2)
    client.disconnect()
else:
    print("✗ Connection failed!")
```

Run it:
```bash
python test_ws.py
```

### Step 4: Check Delta Exchange Status

Visit: https://www.delta.exchange/
- Check if the exchange is operational
- Look for any maintenance announcements

### Step 5: Try Alternative Endpoint

Edit `delta_websocket_client.py` and try different endpoints:

```python
# Option 1: India (default)
base_url="wss://api.india.delta.exchange:2096"

# Option 2: Global
base_url="wss://api.delta.exchange:2096"

# Option 3: Without port (auto-detect)
base_url="wss://api.delta.exchange"
```

### Step 6: Enable Detailed Logging

Add to the top of `app.py`:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

This will show all WebSocket debug messages.

### Step 7: Check Network Restrictions

Some networks block WebSocket connections. Try:
1. Switching to mobile hotspot
2. Using a different network
3. Checking corporate firewall settings

### Step 8: Verify API Credentials

Even though WebSocket might not need auth, ensure your Delta Exchange API keys are valid:
1. Log in to https://www.delta.exchange/
2. Go to API settings
3. Verify your API key and secret
4. Check if API access is enabled for your account

## Still Not Working?

### Fallback: View Without WebSocket

The app should still show options chain data without WebSocket. You just won't see real-time taker activity.

### Report Issue

If none of the above work, please report the issue with:
1. Your console output (full)
2. Operating system
3. Python version: `python --version`
4. websocket-client version: `pip show websocket-client`
5. Any error messages

Create an issue at: https://github.com/[your-repo]/issues

## Quick Diagnostic Command

Run this in Python:

```python
import ssl
import websocket

def test_connection():
    ws_url = "wss://api.india.delta.exchange:2096"
    print(f"Testing connection to {ws_url}")

    try:
        ws = websocket.create_connection(
            ws_url,
            sslopt={"cert_reqs": ssl.CERT_NONE}
        )
        print("✓ Connected successfully!")
        ws.close()
        return True
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return False

test_connection()
```

Save as `quick_test.py` and run: `python quick_test.py`
