# BTC Options Chain Dashboard - Delta Exchange

Real-time Bitcoin options chain dashboard with **live takers activity tracking** via WebSocket.

## 🚀 Features

### Options Chain Display
- List all available expiry dates for BTC options
- Display complete options chain with strike prices, volumes, and open interest
- Live polling with configurable refresh intervals (5-300 seconds)
- Real-time Open Interest visualization by strike price
- BTC spot price overlay on OI charts
- OI Change Analysis with historical tracking

### 📊 Real-Time Takers Activity (LIVE)
- **Automatic WebSocket connection** when live updates start
- Real-time trade data from Delta Exchange `all_trades` channel
- Tracks actual taker-initiated trades:
  - **Call Buys** - Takers buying call options
  - **Call Sells** - Takers selling call options
  - **Put Buys** - Takers buying put options
  - **Put Sells** - Takers selling put options
- 60-minute rolling window aggregation
- Live bar chart visualization with color coding
- **No fake or estimated data** - only real trades from WebSocket

## 📦 Installation

1. **Install Python dependencies:**
```bash
pip install -r requirements.txt
```

Required packages:
- streamlit
- pandas
- plotly
- requests
- delta-rest-client
- **websocket-client** (required for live taker data)

2. **Configure API credentials:**

Create `config.json`:
```json
{
  "api_key": "your_api_key_here",
  "api_secret": "your_api_secret_here"
}
```

Or use environment variables:
```bash
export DELTA_API_KEY="your_api_key"
export DELTA_API_SECRET="your_api_secret"
```

3. **Run the dashboard:**
```bash
streamlit run app.py
```

## 🎯 Usage

1. **List Expiries** - Click "List expiries (REST)" button to fetch available expiry dates
2. **Select Expiry** - Choose an expiry date from the dropdown
3. **Start Live Updates** - Click "▶️ Start Live Updates" button
   - Options chain data refreshes at configured interval
   - **WebSocket connects automatically** for real taker data
   - All charts update in real-time
4. **View Real-Time Takers Activity** - Scroll down to see live trading activity graph

## 🔌 How WebSocket Works

### Automatic Connection
- WebSocket connects **automatically** when you start live updates
- No manual toggle required - it's always live when polling is active
- Disconnects automatically when you stop updates

### Data Processing
1. Subscribes to Delta Exchange `all_trades` channel for all option symbols
2. Receives trade messages with `buyer_role` field:
   - `buyer_role='taker'` → Taker bought (Call Buy or Put Buy)
   - `buyer_role='maker'` → Taker sold (Call Sell or Put Sell)
3. Parses option type from symbol:
   - `BTC-95000-C-28MAR25` → Call option
   - `BTC-80000-P-28MAR25` → Put option
4. Aggregates volumes by option type and taker side
5. Maintains 60-minute rolling window (older trades auto-removed)

## 🏗️ Architecture

```
streamlit run app.py
    ↓
options_chain_tab.py
    ├── REST API → Options data, prices, OI
    └── WebSocket (auto-connects)
            ↓
        delta_websocket_client.py
            ↓
        trade_aggregator.py
            ↓
        📊 Live Takers Activity Display
```

## 📁 Project Structure

```
deltax/
├── app.py                          # Main Streamlit app
├── tabs/
│   ├── options_chain_tab.py        # Options chain UI + WebSocket
│   ├── delta_websocket_client.py   # WebSocket client
│   └── trade_aggregator.py         # Trade processing & aggregation
├── requirements.txt                # Python dependencies
└── config.json                     # API credentials (create this)
```

## 🌐 API Endpoints

- **REST API**: `https://api.india.delta.exchange`
- **WebSocket**: `wss://production-esocket.delta.exchange`
- **Channel**: `all_trades`

## 📊 Connection Status Indicators

- 🟢 **Connected** - Receiving live taker data from WebSocket
- 🟡 **Connecting** - Establishing WebSocket connection
- ⚪ **Disconnected** - Start Live Updates to connect automatically

## ⚙️ Configuration

### Polling Interval
- Configurable in UI: 5-300 seconds (default: 30 seconds)
- Affects both REST API refresh and UI updates
- WebSocket runs continuously in background

### Trade Aggregation Window
- Default: 60 minutes rolling window
- Can be modified in `trade_aggregator.py` initialization:
```python
TradeAggregator(window_minutes=60)  # Change value here
```

## 🛠️ Troubleshooting

### WebSocket Not Connecting
1. Check internet connection
2. Verify Delta Exchange API is accessible
3. Check browser console for errors
4. Ensure `websocket-client` is installed:
   ```bash
   pip install websocket-client
   ```

### No Taker Data Showing
- Wait for trades to occur (low-volume options may have sparse data)
- Time window starts from connection time
- Check connection status (should be 🟢 Connected)

### Connection Drops
- WebSocket auto-reconnects on connection loss
- Stop and restart live updates if issues persist

## 📚 Documentation

- [Delta Exchange API](https://docs.delta.exchange/)
- [WebSocket Feature Details](WEBSOCKET_FEATURE.md)
- [delta-rest-client (PyPI)](https://pypi.org/project/delta-rest-client/)

## 🔒 Security

- `config.json` is gitignored
- Never commit API keys to version control
- Keys can be entered via UI sidebar
- Environment variables supported

## 📝 License

Educational/demonstration project for Delta Exchange API integration.
