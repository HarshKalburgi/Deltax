"""
Trade aggregator for tracking taker buy/sell volumes from WebSocket data
"""
from collections import defaultdict
from datetime import datetime, timedelta
import threading


class TradeAggregator:
    """Aggregates trade data to calculate taker buy/sell volumes"""

    def __init__(self, window_minutes=60):
        """
        Initialize trade aggregator

        Args:
            window_minutes: Time window for aggregating trades (default: 60 minutes)
        """
        self.window_minutes = window_minutes
        self.lock = threading.Lock()

        # Structure: {symbol: {'call_buy': float, 'call_sell': float, 'put_buy': float, 'put_sell': float}}
        self.volumes = defaultdict(lambda: {
            'call_buy': 0.0,
            'call_sell': 0.0,
            'put_buy': 0.0,
            'put_sell': 0.0
        })

        # Store individual trades with timestamps for time-windowing
        # Structure: {symbol: [{'timestamp': datetime, 'volume': float, 'side': str, 'option_type': str}]}
        self.trade_history = defaultdict(list)

    def process_trade(self, trade_data):
        """
        Process incoming trade data from WebSocket

        Expected trade_data format:
        {
            'symbol': 'BTC-95000-C-28MAR25',
            'price': 1234.5,
            'size': 10,
            'buyer_role': 'taker',  # or 'maker'
            'timestamp': '2025-11-05T12:34:56Z'  # optional
        }
        """
        with self.lock:
            symbol = trade_data.get('symbol')
            if not symbol:
                return

            size = float(trade_data.get('size', 0))
            if size == 0:
                return

            buyer_role = trade_data.get('buyer_role', '')

            # Determine if this is a taker trade
            # When buyer_role is 'taker', this is a buy order (taker bought)
            # When buyer_role is 'maker', this is a sell order (taker sold, maker bought)
            is_taker_buy = (buyer_role == 'taker')

            # Determine option type from symbol
            option_type = self._parse_option_type(symbol)
            if not option_type:
                return

            # Get timestamp
            timestamp = datetime.now()
            if 'timestamp' in trade_data:
                try:
                    timestamp = datetime.fromisoformat(trade_data['timestamp'].replace('Z', '+00:00'))
                except:
                    pass

            # Determine the volume key
            if option_type == 'call':
                volume_key = 'call_buy' if is_taker_buy else 'call_sell'
            else:  # put
                volume_key = 'put_buy' if is_taker_buy else 'put_sell'

            # Add to current volumes
            self.volumes[symbol][volume_key] += size

            # Store in history for time-windowing
            self.trade_history[symbol].append({
                'timestamp': timestamp,
                'volume': size,
                'side': 'buy' if is_taker_buy else 'sell',
                'option_type': option_type
            })

            # Clean old trades
            self._clean_old_trades()

    def _parse_option_type(self, symbol):
        """
        Parse option type (call/put) from symbol

        Examples:
            'BTC-95000-C-28MAR25' -> 'call'
            'BTC-80000-P-28MAR25' -> 'put'
        """
        parts = symbol.split('-')
        if len(parts) >= 3:
            option_indicator = parts[2].upper()
            if option_indicator in ('C', 'CALL'):
                return 'call'
            elif option_indicator in ('P', 'PUT'):
                return 'put'
        return None

    def _clean_old_trades(self):
        """Remove trades older than the time window"""
        cutoff_time = datetime.now() - timedelta(minutes=self.window_minutes)

        for symbol in list(self.trade_history.keys()):
            # Filter out old trades
            self.trade_history[symbol] = [
                trade for trade in self.trade_history[symbol]
                if trade['timestamp'] > cutoff_time
            ]

            # Recalculate volumes from history
            self.volumes[symbol] = {
                'call_buy': 0.0,
                'call_sell': 0.0,
                'put_buy': 0.0,
                'put_sell': 0.0
            }

            for trade in self.trade_history[symbol]:
                option_type = trade['option_type']
                side = trade['side']
                volume_key = f"{option_type}_{side}"
                self.volumes[symbol][volume_key] += trade['volume']

    def get_volumes(self, symbol=None):
        """
        Get aggregated volumes

        Args:
            symbol: Optional symbol to get volumes for. If None, returns all symbols.

        Returns:
            Dict with volumes or dict of all symbols' volumes
        """
        with self.lock:
            if symbol:
                return dict(self.volumes.get(symbol, {
                    'call_buy': 0.0,
                    'call_sell': 0.0,
                    'put_buy': 0.0,
                    'put_sell': 0.0
                }))
            else:
                return {sym: dict(vols) for sym, vols in self.volumes.items()}

    def get_aggregated_volumes_by_type(self, symbols=None):
        """
        Get aggregated volumes across all provided symbols, grouped by option type

        Args:
            symbols: Optional list of symbols to aggregate. If None, aggregates all.

        Returns:
            Dict: {'call_buy': float, 'call_sell': float, 'put_buy': float, 'put_sell': float}
        """
        with self.lock:
            result = {
                'call_buy': 0.0,
                'call_sell': 0.0,
                'put_buy': 0.0,
                'put_sell': 0.0
            }

            symbols_to_aggregate = symbols if symbols else list(self.volumes.keys())

            for symbol in symbols_to_aggregate:
                if symbol in self.volumes:
                    for key in result.keys():
                        result[key] += self.volumes[symbol][key]

            return result

    def reset(self):
        """Clear all collected data"""
        with self.lock:
            self.volumes.clear()
            self.trade_history.clear()
