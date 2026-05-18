from flask import Flask, request, jsonify
import requests
import logging
from datetime import datetime
import os

app = Flask(__name__)

# Get credentials from environment variables
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN', '')
CHAT_ID = os.environ.get('CHAT_ID', '')
WEBHOOK_SECRET = os.environ.get('WEBHOOK_SECRET', 'mnq123')

# Account tracking
account = {
    "balance": 100.00,
    "daily_pnl": 0.0,
    "last_day": None,
    "max_daily_loss": 10.0,
    "max_daily_profit": 20.0,
    "trades": []
}

logging.basicConfig(level=logging.INFO)

def send_telegram(message):
    """Send message to Telegram"""
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("⚠️ Telegram not configured")
        return
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code == 200:
            print("✅ Telegram sent")
        else:
            print(f"❌ Telegram error: {response.text}")
    except Exception as e:
        print(f"Telegram error: {e}")

@app.route('/webhook', methods=['POST'])
def webhook():
    """Receive TradingView alerts"""
    global account
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data"}), 400
    
    message = data.get('message', '')
    print(f"📨 Received: {message}")
    
    # Parse: LONG|MNQ|MNQ1!|18500.25
    parts = message.split('|')
    
    if len(parts) >= 4:
        direction = parts[0]
        symbol = parts[1]
        ticker = parts[2]
        price = parts[3]
        
        # Check daily reset
        today = datetime.now().date().isoformat()
        if account["last_day"] != today:
            account["daily_pnl"] = 0.0
            account["last_day"] = today
            send_telegram("📊 <b>NEW TRADING DAY</b>\n\nLoss Limit: -$10\nProfit Limit: +$20\nRisk per trade: $5")
        
        # Check daily limits
        if account["daily_pnl"] <= -account["max_daily_loss"]:
            send_telegram("❌ <b>DAILY LOSS LIMIT HIT</b>\nTrading stopped until tomorrow.\nLoss: -$10")
            return jsonify({"error": "Daily loss limit"}), 403
        
        if account["daily_pnl"] >= account["max_daily_profit"]:
            send_telegram("✅ <b>DAILY PROFIT LIMIT HIT</b>\nTrading stopped until tomorrow.\nProfit: +$20")
            return jsonify({"error": "Daily profit limit"}), 403
        
        # Create alert message
        emoji = "🟢" if direction == "LONG" else "🔴"
        alert_message = f"""{emoji} <b>{direction} SIGNAL</b>

📊 {symbol}:{ticker}
💰 Entry: {price}
💵 Account: ${account['balance']:.2f}
⏰ Time: {datetime.now().strftime('%H:%M:%S')}

📏 <b>Risk Rules:</b>
• Stop Loss: 1 point ($5)
• Take Profit: 2 points ($10)
• Max Daily Loss: $10
• Max Daily Profit: $20

🎯 <i>Execute with 1 micro contract only!</i>"""
        
        send_telegram(alert_message)
        
        # Store trade record
        account["trades"].append({
            "timestamp": datetime.now().isoformat(),
            "direction": direction,
            "symbol": symbol,
            "price": price,
            "balance": account["balance"]
        })
        
        return jsonify({
            "status": "success",
            "direction": direction,
            "price": price,
            "telegram_sent": True
        }), 200
    
    return jsonify({"error": "Invalid format"}), 400

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        "status": "online",
        "bot": "MNQ $100 Trading Bot",
        "version": "1.0"
    })

@app.route('/status', methods=['GET'])
def status():
    return jsonify({
        "status": "running",
        "balance": account["balance"],
        "daily_pnl": account["daily_pnl"],
        "total_signals": len(account["trades"])
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)