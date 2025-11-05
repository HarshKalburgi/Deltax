import streamlit as st
import pandas as pd
from datetime import datetime
import plotly.graph_objects as go
import time

try:
    from tabs.delta_websocket_client import DeltaWebSocketClient
    from tabs.trade_aggregator import TradeAggregator
    WS_AVAILABLE = True
except ImportError:
    WS_AVAILABLE = False

def render(rest_get):
    """Render the Options Chain tab"""
    st.header("Options Chain (BTC)")
    st.write("List expiries from /v2/products then fetch tickers for selected expiry.")

    # Initialize session state
    if "expiries_list" not in st.session_state:
        st.session_state.expiries_list = []
    if "selected_underlying" not in st.session_state:
        st.session_state.selected_underlying = "BTC"
    if "oc_is_polling" not in st.session_state:
        st.session_state.oc_is_polling = False
    if "oc_last_poll_time" not in st.session_state:
        st.session_state.oc_last_poll_time = 0
    if "oc_selected_expiry" not in st.session_state:
        st.session_state.oc_selected_expiry = None
    if "oc_historical_data" not in st.session_state:
        st.session_state.oc_historical_data = []  # List of {timestamp, strike, call_oi, put_oi}
    if "oc_change_snapshots" not in st.session_state:
        st.session_state.oc_change_snapshots = []  # List of {timestamp, call_change, put_change}

    # WebSocket session state
    if "ws_client" not in st.session_state:
        st.session_state.ws_client = None
    if "trade_aggregator" not in st.session_state:
        st.session_state.trade_aggregator = None
    if "ws_enabled" not in st.session_state:
        st.session_state.ws_enabled = False
    if "ws_connected" not in st.session_state:
        st.session_state.ws_connected = False

    underlying_for_chain = st.text_input("Underlying for chain", value="BTC")

    if st.button("List expiries (REST)"):
        prods_res = rest_get("/v2/products")
        if prods_res is None:
            st.warning("Failed to get products.")
        else:
            prods = prods_res.get("result", [])

            # Filter for call/put options - try multiple field names
            opts = []
            for p in prods:
                contract_type = p.get("contract_type", "")
                if contract_type not in ("call_options", "put_options"):
                    continue

                # Check underlying asset symbol in multiple ways
                underlying_symbol = None
                if p.get("underlying_asset_symbol"):
                    underlying_symbol = p.get("underlying_asset_symbol")
                elif isinstance(p.get("underlying_asset"), dict):
                    underlying_symbol = p.get("underlying_asset", {}).get("symbol")

                # Also check if symbol starts with the underlying
                symbol = p.get("symbol", "")
                if underlying_symbol == underlying_for_chain or symbol.startswith(underlying_for_chain + "-"):
                    opts.append(p)

            st.write(f"Found {len(opts)} options for {underlying_for_chain}")

            if not opts:
                st.warning(f"No options found for {underlying_for_chain}. Try checking available products first.")
                # Show a sample product for debugging
                if prods:
                    sample_opts = [p for p in prods if p.get("contract_type") in ("call_options", "put_options")]
                    if sample_opts:
                        st.write("Sample option product:", sample_opts[0].get("symbol", "N/A"))
                st.session_state.expiries_list = []
            else:
                # Extract expiries
                expiries = set()
                for p in opts:
                    exp_time = p.get("expiry_time") or p.get("settlement_time")
                    if exp_time:
                        # Handle different date formats
                        if isinstance(exp_time, str):
                            if len(exp_time) >= 10:
                                expiries.add(exp_time[:10])  # YYYY-MM-DD
                        else:
                            expiries.add(str(exp_time))

                expiries = sorted(list(expiries))
                st.write(f"Found {len(expiries)} expiries")

                # Store in session state
                st.session_state.expiries_list = expiries
                st.session_state.selected_underlying = underlying_for_chain

    # Display expiries selector if we have expiries
    if st.session_state.expiries_list:
        st.markdown("---")
        expiry_choice = st.selectbox("Choose expiry", st.session_state.expiries_list)

        # Live polling controls
        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            poll_interval = st.number_input("Refresh interval (seconds)", min_value=5, max_value=300, value=30, step=5)
        with col2:
            if st.button("▶️ Start Live Updates", disabled=st.session_state.oc_is_polling):
                st.session_state.oc_is_polling = True
                st.session_state.oc_selected_expiry = expiry_choice
                st.session_state.oc_last_poll_time = 0  # Force immediate fetch
                st.rerun()
        with col3:
            if st.button("⏹️ Stop Updates", disabled=not st.session_state.oc_is_polling):
                st.session_state.oc_is_polling = False
                st.rerun()

        # Auto-fetch when polling
        if st.session_state.oc_is_polling:
            current_time = time.time()
            if current_time - st.session_state.oc_last_poll_time >= poll_interval:
                st.session_state.oc_last_poll_time = current_time
                fetch_and_display = True
                expiry_choice = st.session_state.oc_selected_expiry
            else:
                fetch_and_display = False

            # Show countdown
            time_until_next = poll_interval - (current_time - st.session_state.oc_last_poll_time)
            if time_until_next > 0:
                st.info(f"⏱️ Next update in {time_until_next:.1f} seconds... (Last update: {datetime.fromtimestamp(st.session_state.oc_last_poll_time).strftime('%H:%M:%S')})")
        else:
            fetch_and_display = False

        if fetch_and_display:
            # Show refreshing indicator
            with st.spinner("🔄 Fetching fresh options data..."):
                params = {"contract_types": "call_options,put_options", "underlying_asset_symbols": st.session_state.selected_underlying}
                res = rest_get("/v2/tickers", params=params)

            if res:
                all_data = res.get("result", [])

                # Display last update time
                st.success(f"✅ Data updated at {datetime.now().strftime('%H:%M:%S')} | Total tickers: {len(all_data)}")

                # Filter by expiry date using multiple methods
                filtered_data = []

                # Parse the selected expiry date
                try:
                    if expiry_choice is not None:
                        selected_date = datetime.strptime(expiry_choice, "%Y-%m-%d")
                    else:
                        selected_date = None
                except:
                    selected_date = None

                # Generate all possible expiry format variations
                expiry_formats = set()
                if selected_date:
                    day = str(selected_date.day)
                    day_padded = selected_date.strftime("%d")
                    month = selected_date.strftime("%m")
                    month_short = selected_date.strftime("%b").upper()
                    month_full = selected_date.strftime("%B").upper()
                    year_short = selected_date.strftime("%y")
                    year_full = selected_date.strftime("%Y")

                    # Add all format variations
                    if expiry_choice:
                        expiry_formats.add(expiry_choice)  # 2025-11-05
                        expiry_formats.add(expiry_choice.replace("-", ""))  # 20251105
                        expiry_formats.add(expiry_choice[2:].replace("-", ""))  # 251105
                    expiry_formats.add(f"{day_padded}{month_short}{year_short}")  # 05NOV25
                    expiry_formats.add(f"{day}{month_short}{year_short}")  # 5NOV25
                    expiry_formats.add(f"{day_padded}{month_full}{year_short}")  # 05NOVEMBER25
                    expiry_formats.add(f"{day_padded}{month}{year_short}")  # 051125
                    expiry_formats.add(f"{day}{month}{year_short}")  # 51125
                    expiry_formats.add(f"{year_full}{month}{day_padded}")  # 20251105
                    expiry_formats.add(f"{day_padded}-{month_short}-{year_short}")  # 05-NOV-25
                    expiry_formats.add(f"{day}-{month_short}-{year_short}")  # 5-NOV-25
                    expiry_formats.add(f"{year_short}{month}{day_padded}")  # 251105
                    expiry_formats.add(f"{month_short}{day_padded}{year_short}")  # NOV0525
                    expiry_formats.add(f"{month_short}{day}{year_short}")  # NOV525

                for item in all_data:
                    symbol = item.get("symbol", "").upper()

                    # Method 1: Check symbol against all expiry formats
                    matched = False
                    for exp_fmt in expiry_formats:
                        if exp_fmt.upper() in symbol:
                            filtered_data.append(item)
                            matched = True
                            break

                    if matched:
                        continue

                    # Method 2: Check if item has expiry_time or settlement_time field
                    if not matched and selected_date:
                        item_expiry = item.get("expiry_time") or item.get("settlement_time")
                        if item_expiry:
                            # Extract date part from timestamp
                            if isinstance(item_expiry, str) and len(item_expiry) >= 10:
                                item_expiry_date = item_expiry[:10]
                                if item_expiry_date == expiry_choice:
                                    filtered_data.append(item)

                if not filtered_data:
                    st.warning(f"No tickers found for expiry {expiry_choice}. Try selecting a different expiry date.")
                else:
                    # Separate calls and puts
                    call_options = [d for d in filtered_data if d.get("contract_type") == "call_options"]
                    put_options = [d for d in filtered_data if d.get("contract_type") == "put_options"]

                    st.subheader(f"📊 Options Chain for {expiry_choice}")

                    # Group by strike price
                    options_by_strike = {}

                    def extract_strike_from_symbol(symbol):
                        """Extract strike price from symbol like BTC-95000-C-28MAR25 or BTC-80000-P"""
                        if not symbol or "-" not in symbol:
                            return None

                        parts = symbol.split("-")
                        # Try each part that could be a number
                        for part in parts[1:]:  # Skip first part (usually asset name)
                            try:
                                # Try to convert to float
                                strike = float(part)
                                # Reasonable strike price range check (avoid timestamps, etc.)
                                if 1000 < strike < 10000000:
                                    return strike
                            except:
                                continue
                        return None

                    for opt in call_options + put_options:
                        symbol = opt.get("symbol", "")
                        contract_type = opt.get("contract_type", "")

                        strike = extract_strike_from_symbol(symbol)

                        if strike is not None:
                            if strike not in options_by_strike:
                                options_by_strike[strike] = {"call": None, "put": None}

                            if contract_type == "call_options":
                                options_by_strike[strike]["call"] = opt
                            elif contract_type == "put_options":
                                options_by_strike[strike]["put"] = opt

                    if options_by_strike:
                        # Create option chain dataframe
                        chain_data = []
                        for strike in sorted(options_by_strike.keys()):
                            call_opt = options_by_strike[strike]["call"]
                            put_opt = options_by_strike[strike]["put"]

                            # Get OI field (could be 'oi' or 'open_interest')
                            call_oi = call_opt.get("oi", call_opt.get("open_interest", "-")) if call_opt else "-"
                            put_oi = put_opt.get("oi", put_opt.get("open_interest", "-")) if put_opt else "-"

                            # Convert volume to float, use 0 for missing values
                            call_volume = call_opt.get("volume", 0) if call_opt else 0
                            put_volume = put_opt.get("volume", 0) if put_opt else 0

                            try:
                                call_volume = float(call_volume) if call_volume not in ["-", None, ""] else 0
                            except:
                                call_volume = 0

                            try:
                                put_volume = float(put_volume) if put_volume not in ["-", None, ""] else 0
                            except:
                                put_volume = 0

                            # Convert mark price to float, use 0 for missing values
                            call_mark_price = call_opt.get("mark_price", 0) if call_opt else 0
                            put_mark_price = put_opt.get("mark_price", 0) if put_opt else 0

                            try:
                                call_mark_price = float(call_mark_price) if call_mark_price not in ["-", None, ""] else 0
                            except:
                                call_mark_price = 0

                            try:
                                put_mark_price = float(put_mark_price) if put_mark_price not in ["-", None, ""] else 0
                            except:
                                put_mark_price = 0

                            # Convert OI to float for consistency
                            call_oi_val = call_oi
                            put_oi_val = put_oi

                            try:
                                call_oi_val = float(call_oi_val) if call_oi_val not in ["-", None, ""] else 0
                            except:
                                call_oi_val = 0

                            try:
                                put_oi_val = float(put_oi_val) if put_oi_val not in ["-", None, ""] else 0
                            except:
                                put_oi_val = 0

                            row = {
                                "Call OI": call_oi_val,
                                "Call Volume": call_volume,
                                "Call Mark Price": call_mark_price,
                                "Call Symbol": call_opt.get("symbol", "-") if call_opt else "-",
                                "Strike Price": strike,
                                "Put Symbol": put_opt.get("symbol", "-") if put_opt else "-",
                                "Put Mark Price": put_mark_price,
                                "Put Volume": put_volume,
                                "Put OI": put_oi_val,
                            }
                            chain_data.append(row)

                        chain_df = pd.DataFrame(chain_data)

                        # Display with proper formatting
                        st.dataframe(
                            chain_df,
                            width='stretch',
                            column_config={
                                "Strike Price": st.column_config.NumberColumn(
                                    "Strike Price ($)",
                                    format="%.2f"
                                ),
                                "Call Mark Price": st.column_config.NumberColumn(
                                    "Call Mark Price ($)",
                                    format="%.4f"
                                ),
                                "Put Mark Price": st.column_config.NumberColumn(
                                    "Put Mark Price ($)",
                                    format="%.4f"
                                ),
                                "Call Volume": st.column_config.NumberColumn(
                                    "Call Volume (Contracts)",
                                    format="%.2f"
                                ),
                                "Put Volume": st.column_config.NumberColumn(
                                    "Put Volume (Contracts)",
                                    format="%.2f"
                                ),
                                "Call OI": st.column_config.NumberColumn(
                                    "Call OI (Contracts)",
                                    format="%.2f"
                                ),
                                "Put OI": st.column_config.NumberColumn(
                                    "Put OI (Contracts)",
                                    format="%.2f"
                                ),
                            }
                        )

                        # Create OI visualization
                        st.markdown("---")
                        st.subheader("📊 Open Interest by Strike")

                        # Prepare data for plotting
                        chart_data = []
                        for strike in sorted(options_by_strike.keys()):
                            call_opt = options_by_strike[strike]["call"]
                            put_opt = options_by_strike[strike]["put"]

                            # Get OI values and convert to float
                            call_oi_val = call_opt.get("oi", call_opt.get("open_interest", 0)) if call_opt else 0
                            put_oi_val = put_opt.get("oi", put_opt.get("open_interest", 0)) if put_opt else 0

                            # Convert to float, handle strings and None
                            try:
                                call_oi_val = float(call_oi_val) if call_oi_val not in ["-", None, ""] else 0
                            except:
                                call_oi_val = 0

                            try:
                                put_oi_val = float(put_oi_val) if put_oi_val not in ["-", None, ""] else 0
                            except:
                                put_oi_val = 0

                            chart_data.append({
                                "Strike": strike,
                                "Call OI": call_oi_val,
                                "Put OI": put_oi_val
                            })

                        if chart_data:
                            oi_df = pd.DataFrame(chart_data)

                            # Store historical OI data for change tracking
                            current_timestamp = datetime.now()
                            for row in chart_data:
                                st.session_state.oc_historical_data.append({
                                    "timestamp": current_timestamp,
                                    "strike": row["Strike"],
                                    "call_oi": row["Call OI"],
                                    "put_oi": row["Put OI"]
                                })

                            # Fetch current BTC price from perpetual futures
                            btc_price = None
                            try:
                                btc_params = {"contract_types": "perpetual_futures", "underlying_asset_symbols": st.session_state.selected_underlying}
                                btc_res = rest_get("/v2/tickers", params=btc_params)
                                if btc_res and btc_res.get("result"):
                                    btc_data = btc_res["result"]
                                    if btc_data:
                                        btc_price = btc_data[0].get("close") or btc_data[0].get("mark_price")
                            except:
                                pass  # If fetching BTC price fails, just don't show it

                            # Create plotly bar chart with custom colors
                            fig = go.Figure()

                            # Add Call OI bars (red)
                            fig.add_trace(go.Bar(
                                x=oi_df['Strike'],
                                y=oi_df['Call OI'],
                                name='Call OI',
                                marker_color='red',
                                text=oi_df['Call OI'].apply(lambda x: f'{x:,.2f}' if x > 0 else ''),
                                textposition='auto',
                                hovertemplate='<b>Strike:</b> %{x}<br>' +
                                              '<b>Call OI:</b> %{y:,.2f} contracts<br>' +
                                              '<extra></extra>'
                            ))

                            # Add Put OI bars (green)
                            fig.add_trace(go.Bar(
                                x=oi_df['Strike'],
                                y=oi_df['Put OI'],
                                name='Put OI',
                                marker_color='green',
                                text=oi_df['Put OI'].apply(lambda x: f'{x:,.2f}' if x > 0 else ''),
                                textposition='auto',
                                hovertemplate='<b>Strike:</b> %{x}<br>' +
                                              '<b>Put OI:</b> %{y:,.2f} contracts<br>' +
                                              '<extra></extra>'
                            ))

                            # Add BTC price line (if available)
                            if btc_price is not None:
                                # Create a vertical line at the BTC price
                                fig.add_vline(
                                    x=btc_price,
                                    line_dash="dot",
                                    line_color="blue",
                                    line_width=3,
                                    annotation_text=f"BTC Price: ${btc_price:,.2f}",
                                    annotation_position="top"
                                )

                            # Update layout
                            fig.update_layout(
                                barmode='group',
                                xaxis_title='Strike Price ($)',
                                yaxis_title='Open Interest (Contracts)',
                                hovermode='x unified',
                                showlegend=True,
                                height=500,
                                xaxis={'type': 'linear'}  # Changed from 'category' to 'linear' for price line
                            )

                            # Display the chart
                            st.plotly_chart(fig, width='stretch')

                            # Show summary statistics (recalculated with fresh data)
                            st.markdown("### 📈 Summary Statistics")

                            total_call_oi = oi_df['Call OI'].sum()
                            total_put_oi = oi_df['Put OI'].sum()
                            total_oi = total_call_oi + total_put_oi
                            put_call_ratio = total_put_oi / total_call_oi if total_call_oi > 0 else 0

                            # Display metrics
                            col1, col2, col3, col4 = st.columns(4)
                            with col1:
                                st.metric("Total Call OI (Contracts)", f"{total_call_oi:,.2f}")
                            with col2:
                                st.metric("Total Put OI (Contracts)", f"{total_put_oi:,.2f}")
                            with col3:
                                st.metric("Combined OI (Contracts)", f"{total_oi:,.2f}")
                            with col4:
                                st.metric("Put/Call Ratio", f"{put_call_ratio:.2f}")

                            # Create total OI comparison bar chart
                            st.markdown("### 📊 Total Open Interest Comparison")
                            fig_total = go.Figure()

                            # Add Total Call OI bar (red)
                            fig_total.add_trace(go.Bar(
                                x=['Total Call OI'],
                                y=[total_call_oi],
                                name='Total Call OI',
                                marker_color='red',
                                text=[f'{total_call_oi:,.2f} contracts'],
                                textposition='auto'
                            ))

                            # Add Total Put OI bar (green)
                            fig_total.add_trace(go.Bar(
                                x=['Total Put OI'],
                                y=[total_put_oi],
                                name='Total Put OI',
                                marker_color='green',
                                text=[f'{total_put_oi:,.2f} contracts'],
                                textposition='auto'
                            ))

                            # Update layout
                            fig_total.update_layout(
                                barmode='group',
                                yaxis_title='Open Interest (Contracts)',
                                showlegend=False,
                                height=400,
                                xaxis={'categoryorder': 'array', 'categoryarray': ['Total Call OI', 'Total Put OI']}
                            )

                            # Display the chart
                            st.plotly_chart(fig_total, width='stretch')

                            # OI Change Analysis
                            if len(st.session_state.oc_historical_data) > 0:
                                st.markdown("---")
                                st.markdown("### 📈 Open Interest Change Analysis")
                                st.info(f"Showing OI changes based on the refresh interval: {poll_interval} seconds")

                                # Use the same poll_interval for OI change calculations
                                interval_seconds = poll_interval
                                cutoff_time = current_timestamp - pd.Timedelta(seconds=interval_seconds)
                                selected_interval = f"Last {poll_interval} seconds"

                                # Filter historical data by time interval
                                hist_df = pd.DataFrame(st.session_state.oc_historical_data)
                                if not hist_df.empty:
                                    hist_df_filtered = hist_df[hist_df['timestamp'] >= cutoff_time]

                                    # If not enough data in the time window, use all available data
                                    if hist_df_filtered.empty or len(hist_df_filtered['timestamp'].unique()) < 2:
                                        hist_df_filtered = hist_df
                                        selected_interval = "Since start"
                                        st.warning(f"Not enough data in the last {poll_interval} seconds. Showing changes since tracking started.")

                                    # Calculate OI changes per strike
                                    if not hist_df_filtered.empty:
                                        # Group by strike and get first and last values
                                        oi_changes = []
                                        for strike in sorted(hist_df_filtered['strike'].unique()):
                                            strike_data = hist_df_filtered[hist_df_filtered['strike'] == strike].sort_values('timestamp')
                                            if len(strike_data) >= 1:
                                                first_record = strike_data.iloc[0]
                                                last_record = strike_data.iloc[-1]

                                                call_change = last_record['call_oi'] - first_record['call_oi']
                                                put_change = last_record['put_oi'] - first_record['put_oi']

                                                oi_changes.append({
                                                    "Strike": strike,
                                                    "Call OI Change": call_change,
                                                    "Put OI Change": put_change,
                                                    "Initial Call OI": first_record['call_oi'],
                                                    "Current Call OI": last_record['call_oi'],
                                                    "Initial Put OI": first_record['put_oi'],
                                                    "Current Put OI": last_record['put_oi']
                                                })

                                        if oi_changes:
                                            oi_change_df = pd.DataFrame(oi_changes)

                                            # Display OI change metrics
                                            total_call_change = oi_change_df['Call OI Change'].sum()
                                            total_put_change = oi_change_df['Put OI Change'].sum()

                                            # Store snapshot for accumulated chart (avoid duplicates by checking timestamp)
                                            if not st.session_state.oc_change_snapshots or \
                                               st.session_state.oc_change_snapshots[-1]['timestamp'] != current_timestamp:
                                                st.session_state.oc_change_snapshots.append({
                                                    'timestamp': current_timestamp,
                                                    'call_change': total_call_change,
                                                    'put_change': total_put_change
                                                })

                                            col1, col2 = st.columns(2)
                                            with col1:
                                                st.metric(
                                                    f"Total Call OI Change ({selected_interval})",
                                                    f"{total_call_change:.2f} contracts",
                                                    delta=f"{total_call_change:.2f} contracts"
                                                )
                                            with col2:
                                                st.metric(
                                                    f"Total Put OI Change ({selected_interval})",
                                                    f"{total_put_change:.2f} contracts",
                                                    delta=f"{total_put_change:.2f} contracts"
                                                )
                                        else:
                                            st.info(f"Not enough data points in the selected interval ({selected_interval}) to calculate changes. Need at least 2 data points per strike.")
                                    else:
                                        st.info(f"No historical data available for the selected interval ({selected_interval}).")
                                else:
                                    st.info("No historical data collected yet. Start live updates to begin tracking OI changes.")

                                # Display accumulated OI change chart (outside the conditions to show only once)
                                if len(st.session_state.oc_change_snapshots) > 0:
                                    st.markdown("---")
                                    st.markdown(f"#### OI Change Over Time")

                                    snapshots_df = pd.DataFrame(st.session_state.oc_change_snapshots)

                                    fig_timeline = go.Figure()

                                    # Add Call OI Change bars (red)
                                    fig_timeline.add_trace(go.Bar(
                                        x=snapshots_df['timestamp'].apply(lambda x: x.strftime('%H:%M:%S')),
                                        y=snapshots_df['call_change'],
                                        name='Call OI Change',
                                        marker_color='red',
                                        text=snapshots_df['call_change'].apply(lambda x: f'{x:.2f}'),
                                        textposition='auto',
                                        hovertemplate='<b>Time:</b> %{x}<br>' +
                                                      '<b>Call OI Change:</b> %{y:.2f} contracts<br>' +
                                                      '<extra></extra>'
                                    ))

                                    # Add Put OI Change bars (green)
                                    fig_timeline.add_trace(go.Bar(
                                        x=snapshots_df['timestamp'].apply(lambda x: x.strftime('%H:%M:%S')),
                                        y=snapshots_df['put_change'],
                                        name='Put OI Change',
                                        marker_color='green',
                                        text=snapshots_df['put_change'].apply(lambda x: f'{x:.2f}'),
                                        textposition='auto',
                                        hovertemplate='<b>Time:</b> %{x}<br>' +
                                                      '<b>Put OI Change:</b> %{y:.2f} contracts<br>' +
                                                      '<extra></extra>'
                                    ))

                                    fig_timeline.update_layout(
                                        barmode='group',
                                        xaxis_title='Time',
                                        yaxis_title='OI Change (Contracts)',
                                        hovermode='x unified',
                                        showlegend=True,
                                        height=500,
                                        xaxis={'tickangle': -45}
                                    )

                                    st.plotly_chart(fig_timeline, width='stretch')

                            # Trading Volume Analysis - Real-time Taker Activity
                            st.markdown("---")
                            st.markdown("### 📊 Real-Time Takers Activity")

                            if not WS_AVAILABLE:
                                st.error("⚠️ WebSocket not available. Install 'websocket-client' package:")
                                st.code("pip install websocket-client")
                            else:
                                # Auto-enable WebSocket when polling starts
                                if st.session_state.oc_is_polling and not st.session_state.ws_enabled:
                                    st.info("🔄 Initializing WebSocket connection...")

                                    # Initialize and connect WebSocket automatically
                                    st.session_state.ws_enabled = True

                                    if st.session_state.trade_aggregator is None:
                                        st.session_state.trade_aggregator = TradeAggregator(window_minutes=60)

                                    if st.session_state.ws_client is None or not st.session_state.ws_connected:
                                        # Create new client
                                        st.session_state.ws_client = DeltaWebSocketClient()

                                        def on_trade(data):
                                            """Handle incoming trade data"""
                                            if st.session_state.trade_aggregator:
                                                trades = data.get('trades', [data])
                                                for trade in trades:
                                                    st.session_state.trade_aggregator.process_trade(trade)

                                        # Try to connect with status display
                                        with st.spinner("Connecting to WebSocket..."):
                                            connection_success = st.session_state.ws_client.connect()

                                        if connection_success:
                                            st.session_state.ws_connected = True
                                            # Subscribe to all option symbols
                                            all_symbols = [opt.get('symbol') for opt in call_options + put_options]
                                            if all_symbols:
                                                st.session_state.ws_client.subscribe_all_trades(all_symbols, on_trade)
                                                st.success(f"✅ Subscribed to {len(all_symbols)} option symbols")
                                        else:
                                            st.error("❌ WebSocket connection failed. Check console for details.")
                                            st.session_state.ws_enabled = False

                                # Stop WebSocket when polling stops
                                elif not st.session_state.oc_is_polling and st.session_state.ws_enabled:
                                    if st.session_state.ws_client:
                                        st.session_state.ws_client.disconnect()
                                        st.session_state.ws_client = None
                                    st.session_state.ws_enabled = False
                                    st.session_state.ws_connected = False

                                # Show connection status
                                if st.session_state.ws_connected:
                                    st.success("🟢 Live - Connected to WebSocket 'all_trades' channel")
                                elif st.session_state.ws_enabled:
                                    st.info("🟡 Connecting to WebSocket...")
                                else:
                                    st.info("⚪ Start Live Updates above to enable real-time taker data")

                                # Get real taker data from WebSocket
                                if st.session_state.ws_connected and st.session_state.trade_aggregator:
                                    all_symbols = [opt.get('symbol') for opt in call_options + put_options]
                                    ws_volumes = st.session_state.trade_aggregator.get_aggregated_volumes_by_type(all_symbols)

                                    call_buys = ws_volumes['call_buy']
                                    call_sells = ws_volumes['call_sell']
                                    put_buys = ws_volumes['put_buy']
                                    put_sells = ws_volumes['put_sell']

                                    # Display metrics
                                    col1, col2, col3, col4 = st.columns(4)
                                    with col1:
                                        st.metric("Call Buys (Live)", f"{call_buys:,.2f}", delta=None)
                                    with col2:
                                        st.metric("Call Sells (Live)", f"{call_sells:,.2f}", delta=None)
                                    with col3:
                                        st.metric("Put Buys (Live)", f"{put_buys:,.2f}", delta=None)
                                    with col4:
                                        st.metric("Put Sells (Live)", f"{put_sells:,.2f}", delta=None)

                                    # Display chart
                                    fig_volumes = go.Figure()

                                    fig_volumes.add_trace(go.Bar(
                                        x=['Call Buys', 'Call Sells', 'Put Buys', 'Put Sells'],
                                        y=[call_buys, call_sells, put_buys, put_sells],
                                        marker_color=['#00CC00', '#FF6666', '#66FF66', '#CC0000'],
                                        text=[f'{call_buys:,.2f}', f'{call_sells:,.2f}',
                                              f'{put_buys:,.2f}', f'{put_sells:,.2f}'],
                                        textposition='auto',
                                        showlegend=False,
                                        hovertemplate='<b>%{x}</b><br>' +
                                                      '<b>Live Volume:</b> %{y:,.2f} contracts<br>' +
                                                      '<extra></extra>'
                                    ))

                                    fig_volumes.update_layout(
                                        yaxis_title='Live Taker Volume (Contracts)',
                                        height=400,
                                        xaxis={'categoryorder': 'array',
                                              'categoryarray': ['Call Buys', 'Call Sells', 'Put Buys', 'Put Sells']}
                                    )

                                    st.plotly_chart(fig_volumes, width='stretch')

                                    # Show data collection info
                                    st.caption(f"📊 Aggregating trades over 60-minute rolling window | Last updated: {datetime.now().strftime('%H:%M:%S')}")
                                else:
                                    st.info("⏸️ Waiting for WebSocket connection and trade data...")

                    else:
                        st.info("No options with identifiable strike prices found.")
            else:
                st.info("No option tickers for this expiry.")

        # Auto-refresh when polling is active
        if st.session_state.oc_is_polling:
            time.sleep(1)
            st.rerun()
