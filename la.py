"""
Deriv Gold Trading Bot with Live Signals
Integrates with Deriv API for automated gold (XAUUSD) trading
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional
import websockets

# =====================================
DERIV_API_TOKEN = "***********W2iY"
ACCOUNT_TYPE = "real"

# =====================================
DERIV_API_TOKEN = "y82UoBHlPmmW2iY"  # Replace with your actual token
DERIV_APP_ID = "1"  # Deriv's default app ID for testing
DERIV_WEBSOCKET_URL = "wss://ws.binaryws.com/websockets/v3"

# Trading Configuration
TRADING_SYMBOL = "XAUUSD"  # Gold symbol
ACCOUNT_TYPE = "real"  # or "demo"
DEFAULT_STAKE = 10  # Trade amount in USD
SIGNAL_THRESHOLD = 2.0  # Percentage move threshold for signals

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DerivGoldTradingBot:
    """
    Gold Trading Bot that connects to Deriv API and generates live trading signals
    """

    def __init__(self, token: str, app_id: str = DERIV_APP_ID):
        """
        Initialize the trading bot
        
        Args:
            token: Deriv API token
            app_id: Deriv application ID
        """
        self.token = token
        self.app_id = app_id
        self.websocket = None
        self.is_connected = False
        self.request_id = 1
        self.price_history: List[Dict] = []
        self.max_history = 50
        self.trading_active = False
        self.open_positions: List[Dict] = []

    async def connect(self) -> bool:
        """
        Establish WebSocket connection to Deriv API
        
        Returns:
            bool: True if connection successful
        """
        try:
            self.websocket = await websockets.connect(DERIV_WEBSOCKET_URL)
            self.is_connected = True
            logger.info("✓ Connected to Deriv API")
            
            # Authorize with token
            await self.authorize()
            return True
        except Exception as e:
            logger.error(f"✗ Connection failed: {e}")
            self.is_connected = False
            return False

    async def authorize(self) -> None:
        """
        Authorize with Deriv API using token
        """
        auth_request = {
            "authorize": self.token,
            "req_id": self._get_request_id()
        }
        
        try:
            await self.websocket.send(json.dumps(auth_request))
            response = await self.websocket.recv()
            data = json.loads(response)
            
            if data.get("authorize"):
                logger.info(f"✓ Authorized - Account: {data['authorize']['loginid']}")
            else:
                logger.error(f"✗ Authorization failed: {data}")
        except Exception as e:
            logger.error(f"✗ Authorization error: {e}")

    async def subscribe_to_ticks(self, symbol: str = TRADING_SYMBOL) -> None:
        """
        Subscribe to live price ticks for the symbol
        
        Args:
            symbol: Trading symbol (e.g., 'XAUUSD' for gold)
        """
        tick_request = {
            "ticks": symbol,
            "subscribe": 1,
            "req_id": self._get_request_id()
        }
        
        try:
            await self.websocket.send(json.dumps(tick_request))
            logger.info(f"✓ Subscribed to live ticks for {symbol}")
        except Exception as e:
            logger.error(f"✗ Failed to subscribe to ticks: {e}")

    async def get_contract_list(self) -> None:
        """
        Get available trading contracts (barrier options)
        """
        contracts_request = {
            "contracts_for": TRADING_SYMBOL,
            "req_id": self._get_request_id()
        }
        
        try:
            await self.websocket.send(json.dumps(contracts_request))
            response = await self.websocket.recv()
            data = json.loads(response)
            
            if "contracts_for" in data:
                logger.info(f"✓ Retrieved contracts for {TRADING_SYMBOL}")
                return data["contracts_for"]
        except Exception as e:
            logger.error(f"✗ Failed to get contracts: {e}")

    def analyze_price_action(self) -> Optional[str]:
        """
        Analyze price history to generate trading signals
        
        Returns:
            str: Signal type ('BUY', 'SELL', or None if no clear signal)
        """
        if len(self.price_history) < 5:
            return None

        recent_prices = [p["price"] for p in self.price_history[-10:]]
        current_price = recent_prices[-1]
        previous_price = recent_prices[0]
        
        price_change_percent = ((current_price - previous_price) / previous_price) * 100
        
        # Simple momentum-based signal generation
        if price_change_percent > SIGNAL_THRESHOLD:
            return "BUY"  # Price rising strongly
        elif price_change_percent < -SIGNAL_THRESHOLD:
            return "SELL"  # Price falling strongly
        
        return None

    async def place_trade(self, signal: str, stake: int = DEFAULT_STAKE) -> None:
        """
        Place a trade based on the generated signal
        
        Args:
            signal: 'BUY' or 'SELL'
            stake: Trade amount in USD
        """
        if not self.is_connected:
            logger.warning("⚠ Not connected to API, cannot place trade")
            return

        contract_type = "CALL" if signal == "BUY" else "PUT"
        
        trade_request = {
            "buy": 1,
            "contract_type": contract_type,
            "currency": "USD",
            "symbol": TRADING_SYMBOL,
            "duration": 60,  # 60 seconds
            "duration_unit": "s",
            "stake": stake,
            "req_id": self._get_request_id()
        }
        
        try:
            await self.websocket.send(json.dumps(trade_request))
            response = await self.websocket.recv()
            data = json.loads(response)
            
            if "buy" in data:
                trade_id = data["buy"]["transaction_id"]
                self.open_positions.append({
                    "id": trade_id,
                    "type": contract_type,
                    "timestamp": datetime.now(),
                    "stake": stake
                })
                logger.info(f"✓ {signal} Trade placed - ID: {trade_id}, Stake: ${stake}")
            else:
                logger.error(f"✗ Trade failed: {data}")
        except Exception as e:
            logger.error(f"✗ Trade placement error: {e}")

    async def handle_messages(self) -> None:
        """
        Handle incoming WebSocket messages from Deriv API
        """
        try:
            while self.is_connected:
                message = await self.websocket.recv()
                data = json.loads(message)
                
                # Handle tick data
                if "tick" in data:
                    tick = data["tick"]
                    self.price_history.append({
                        "price": tick["quote"],
                        "bid": tick.get("bid"),
                        "ask": tick.get("ask"),
                        "timestamp": datetime.fromtimestamp(tick["epoch"])
                    })
                    
                    # Keep history size manageable
                    if len(self.price_history) > self.max_history:
                        self.price_history.pop(0)
                    
                    # Generate and execute signals
                    if self.trading_active:
                        signal = self.analyze_price_action()
                        if signal:
                            logger.info(f"📊 SIGNAL GENERATED: {signal}")
                            logger.info(f"   Current Price: ${tick['quote']}")
                            await self.place_trade(signal)
                
                # Handle trade results
                elif "buy" in data:
                    logger.info(f"✓ Trade confirmed: {data}")
                
                # Handle errors
                elif "error" in data:
                    logger.error(f"✗ API Error: {data['error']}")
                
        except websockets.exceptions.ConnectionClosed:
            logger.warning("⚠ WebSocket connection closed")
            self.is_connected = False
        except Exception as e:
            logger.error(f"✗ Message handling error: {e}")

    async def start_trading(self) -> None:
        """
        Start the trading bot
        """
        if not await self.connect():
            logger.error("Failed to connect to Deriv API")
            return

        try:
            # Subscribe to live ticks
            await self.subscribe_to_ticks()
            
            # Get available contracts
            await self.get_contract_list()
            
            # Enable trading
            self.trading_active = True
            logger.info("🤖 Trading bot started - Monitoring XAUUSD...")
            
            # Handle incoming messages
            await self.handle_messages()
            
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        except Exception as e:
            logger.error(f"✗ Trading error: {e}")
        finally:
            await self.stop_trading()

    async def stop_trading(self) -> None:
        """
        Stop the trading bot and close connections
        """
        self.trading_active = False
        if self.websocket:
            await self.websocket.close()
        self.is_connected = False
        logger.info("✓ Trading bot stopped")

    def _get_request_id(self) -> int:
        """Get next request ID"""
        current_id = self.request_id
        self.request_id += 1
        return current_id

    def get_account_balance(self) -> Optional[Dict]:
        """Get current account balance"""
        return self.price_history[-1] if self.price_history else None

    def get_open_positions(self) -> List[Dict]:
        """Get list of open trading positions"""
        return self.open_positions

    def get_price_history(self, limit: int = 10) -> List[Dict]:
        """Get recent price history"""
        return self.price_history[-limit:]


async def main():
    """
    Main entry point for the trading bot
    """
    # =====================================
    DERIV_API_TOKEN = "***********W2iY"
    ACCOUNT_TYPE = "real"
    # =====================================
    api_token = DERIV_API_TOKEN  # TODO: Replace with your actual token
    
    # Create and start the bot
    bot = DerivGoldTradingBot(token=api_token)
    await bot.start_trading()


if __name__ == "__main__":
    asyncio.run(main())