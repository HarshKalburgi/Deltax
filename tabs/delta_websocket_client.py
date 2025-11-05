"""
Delta Exchange WebSocket Client for real-time trading data
"""
import json
import threading
import time
from websocket import WebSocketApp
import logging
logger = logging.getLogger(__name__)


class DeltaWebSocketClient:
    """WebSocket client for Delta Exchange"""

    def __init__(self, base_url="wss://production-esocket.delta.exchange"):
        """
        Initialize Delta WebSocket client

        Args:
            base_url: WebSocket endpoint URL (default: Production WebSocket)
        """
        self.base_url = base_url
        self.ws = None
        self.connected = False
        self.subscriptions = {}
        self.callbacks = {}
        self.thread = None
        self.running = False

    def connect(self):
        """Establish WebSocket connection"""
        if self.connected:
            logger.warning("Already connected")
            return True

        try:
            self.ws = WebSocketApp(
                self.base_url,
                on_open=self._on_open,
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close
            )

            # Run in separate thread
            self.running = True
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

            # Wait for connection (max 10 seconds)
            print(f"🔌 Connecting to {self.base_url}...")
            for i in range(100):
                if self.connected:
                    print(f"✅ WebSocket connected!")
                    return True
                time.sleep(0.1)

            print(f"❌ Connection timeout (10s)")
            return False

        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False

    def _run(self):
        """Run WebSocket connection"""
        try:
            import ssl
            # ensure self.ws is available before calling run_forever to avoid calling attribute on None
            ws = self.ws
            if ws is None:
                logger.error("WebSocketApp is None, aborting run loop")
                return
            ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})
        except Exception as e:
            print(f"❌ WebSocket error: {e}")
        finally:
            self.running = False
            self.connected = False

    def _on_open(self, ws):
        """Handle connection opened"""
        self.connected = True

        # Resubscribe to existing channels
        if self.subscriptions:
            for channel_name, symbols in self.subscriptions.items():
                self._send_subscribe(channel_name, symbols)

    def _on_message(self, ws, message):
        """Handle incoming message"""
        try:
            data = json.loads(message)
            msg_type = data.get("type")

            if msg_type == "subscriptions":
                print(f"✅ Subscribed to: {', '.join([c['name'] for c in data.get('channels', [])])}")

            elif msg_type in self.callbacks:
                callback = self.callbacks[msg_type]
                if callback:
                    callback(data)
            else:
                print(f"⚠️ Unknown message type: {msg_type}")

        except Exception as e:
            print(f"❌ Message error: {e}")

    def _on_error(self, ws, error):
        """Handle WebSocket error"""
        print(f"❌ WebSocket error: {error}")

    def _on_close(self, ws, close_status_code, close_msg):
        """Handle connection closed"""
        if close_status_code:
            print(f"🔌 WebSocket closed: {close_status_code}")
        self.connected = False

    def _send_subscribe(self, channel_name, symbols):
        """Send subscription message"""
        if not self.connected:
            return False

        message = {
            "type": "subscribe",
            "payload": {
                "channels": [
                    {
                        "name": channel_name,
                        "symbols": symbols
                    }
                ]
            }
        }

        try:
            self.ws.send(json.dumps(message))
            print(f"📡 Subscribing to '{channel_name}' ({len(symbols)} symbols)...")
            return True
        except Exception as e:
            print(f"❌ Subscription failed: {e}")
            return False

    def subscribe_all_trades(self, symbols, callback):
        """
        Subscribe to all_trades channel

        Args:
            symbols: List of symbol strings (e.g., ['BTC-95000-C-28MAR25'])
            callback: Function to call when trade data arrives
        """
        channel_name = "all_trades"
        self.subscriptions[channel_name] = symbols
        self.callbacks[channel_name] = callback

        if self.connected:
            return self._send_subscribe(channel_name, symbols)
        return False

    def unsubscribe(self, channel_name):
        """Unsubscribe from a channel"""
        if channel_name in self.subscriptions:
            symbols = self.subscriptions[channel_name]

            message = {
                "type": "unsubscribe",
                "payload": {
                    "channels": [
                        {
                            "name": channel_name,
                            "symbols": symbols
                        }
                    ]
                }
            }

            try:
                if self.connected and self.ws:
                    self.ws.send(json.dumps(message))
                    logger.info(f"Unsubscribed from {channel_name}")

                del self.subscriptions[channel_name]
                if channel_name in self.callbacks:
                    del self.callbacks[channel_name]
                return True
            except Exception as e:
                logger.error(f"Unsubscribe failed: {e}")
                return False
        return False

    def disconnect(self):
        """Close WebSocket connection"""
        self.running = False
        if self.ws:
            self.ws.close()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)
        self.connected = False
        logger.info("WebSocket disconnected")
