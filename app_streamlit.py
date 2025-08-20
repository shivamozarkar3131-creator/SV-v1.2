import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from sr_core import analyze, SRConfig
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh
import requests
import json, os, time

# --------------------------
# Persistent Watchlist Helpers
# --------------------------
WATCHLIST_FILE = "watchlist.json"

def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        try:
            with open(WATCHLIST_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return [str(x).upper() for x in data]
        except Exception:
            pass
    return []

def save_watchlist(watchlist):
    try:
        with open(WATCHLIST_FILE, "w") as f:
            json.dump(watchlist, f)
    except Exception:
        pass

# --------------------------
# Page Config
# --------------------------
st.set_page_config(page_title="Trading Dashboard", layout="wide")
st.title("📈 Trading Dashboard: S/R + RSI + MACD + Volume")

# --------------------------
# Auto Refresh with Countdown + Counter
# --------------------------
refresh_rate = st.sidebar.slider("🔄 Refresh every (seconds)", 1, 30, 10)

# placeholders
countdown_placeholder = st.sidebar.empty()
refresh_info_placeholder = st.sidebar.empty()

# Track last refresh time
if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = int(time.time())

# Track refresh count
if "refresh_count" not in st.session_state:
    st.session_state.refresh_count = 0

# Compute remaining time
current_time = int(time.time())
elapsed = current_time - st.session_state.last_refresh
remaining = refresh_rate - (elapsed % refresh_rate)
countdown_placeholder.markdown(f"⏱️ Next refresh in: **{remaining}s**")

# Show refresh stats
refresh_info_placeholder.markdown(
    f"🔄 Refresh Count: **{st.session_state.refresh_count}**  \n"
    f"🕒 Last Refresh: **{time.strftime('%H:%M:%S', time.localtime(st.session_state.last_refresh))}**"
)

# Trigger auto refresh
st_autorefresh(interval=refresh_rate * 1000, key="data_refresh")
st.session_state.last_refresh = current_time
st.session_state.refresh_count += 1

# --------------------------
# Sidebar Tabs
# --------------------------
tab = st.sidebar.radio("📌 Navigation", ["Home", "Watchlist"])

# --------------------------
# Watchlist Management
# --------------------------
if "watchlist" not in st.session_state:
    loaded = load_watchlist()
    st.session_state.watchlist = loaded if loaded else [
        "TATAMOTORS.NS", "IDFCFIRSTB.NS", "WIPRO.NS", "NBCC.NS",
        "ZENSARTECH.NS", "EPL.NS", "BERGEPAINT.NS", "RECLTD.NS", "AARON.NS"
    ]

with st.sidebar.expander("📋 Manage Watchlist", expanded=True):
    st.write("Current Watchlist:")
    st.write(", ".join(st.session_state.watchlist))

    new_symbol = st.text_input("➕ Add Symbol (e.g., HDFCBANK.NS)")
    if st.button("Add Symbol"):
        new_symbol = new_symbol.upper().strip()
        if new_symbol and new_symbol not in st.session_state.watchlist:
            st.session_state.watchlist.append(new_symbol)
            save_watchlist(st.session_state.watchlist)  # ✅ save full list
            st.success(f"Added {new_symbol} to watchlist")
        elif new_symbol in st.session_state.watchlist:
            st.info(f"{new_symbol} already in watchlist")

    remove_symbol = st.selectbox("➖ Remove Symbol", [""] + st.session_state.watchlist)
    if st.button("Remove Symbol"):
        if remove_symbol in st.session_state.watchlist:
            st.session_state.watchlist.remove(remove_symbol)
            save_watchlist(st.session_state.watchlist)  # ✅ save after remove
            st.warning(f"Removed {remove_symbol} from watchlist")

# --------------------------
# General Inputs
# --------------------------
with st.sidebar.expander("⚙️ Analysis Options", expanded=False):
    symbol_input = st.text_input("Stock Symbol for Home", "RELIANCE.NS")
    period = st.selectbox("Period", ["1mo", "3mo", "6mo", "1y", "2y"])
    interval = st.selectbox("Interval", ["5m", "15m", "30m", "1h", "2h", "1d"])
    distance = st.number_input("SR Distance", 1, 50, 5, 1)
    tolerance = st.number_input("SR Tolerance", 0.001, 0.05, 0.01, 0.001)

with st.sidebar.expander("📊 Indicators", expanded=False):
    show_rsi = st.checkbox("Show RSI Chart", value=True)
    show_macd = st.checkbox("Show MACD Chart", value=True)
    enable_volume_filter = st.checkbox("Enable Volume Confirmation", value=True)

with st.sidebar.expander("🔔 Alerts", expanded=False):
    enable_sound_alert = st.checkbox("Sound Alerts")
    enable_email_alert = st.checkbox("Email Alerts")

# --------------------------
# Indicator Parameters
# --------------------------
with st.sidebar.expander("📐 Indicator Parameters", expanded=False):
    rsi_period = st.number_input("RSI Period", 5, 50, 14, 1)
    macd_fast = st.number_input("MACD Fast EMA", 5, 50, 12, 1)
    macd_slow = st.number_input("MACD Slow EMA", 10, 100, 26, 1)
    macd_signal = st.number_input("MACD Signal EMA", 5, 30, 9, 1)

# --------------------------
# Alerts Config
# --------------------------
telegram_token = st.secrets.get("telegram_token", "")
telegram_chat_id = st.secrets.get("telegram_chat_id", "")
email_sender = st.secrets.get("email_sender", "")
email_password = st.secrets.get("email_password", "")
email_receiver = st.secrets.get("email_receiver", "")

with st.sidebar.expander("📲 Test Alerts", expanded=False):
    if st.button("Send Test Telegram"):
        if telegram_token and telegram_chat_id:
            try:
                url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
                payload = {"chat_id": telegram_chat_id, "text": "✅ Test Alert!"}
                requests.post(url, data=payload)
                st.success("Telegram alert sent!")
            except Exception as e:
                st.error(f"Failed: {e}")
        else:
            st.warning("Please set Telegram credentials in secrets.toml")

# --------------------------
# Helper Functions
# --------------------------
def send_email_alert(subject, body, from_email, password, to_email):
    from email.mime.text import MIMEText
    import smtplib
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = from_email
    msg['To'] = to_email
    try:
        with smtplib.SMTP('smtp.office365.com', 587) as server:
            server.starttls()
            server.login(from_email, password)
            server.send_message(msg)
    except Exception as e:
        st.error(f"Email failed: {e}")

def send_telegram_alert(message, token, chat_id):
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        requests.post(url, data={"chat_id": chat_id, "text": message})
    except Exception as e:
        st.error(f"Telegram failed: {e}")

# --------------------------
# Stock Display Function
# --------------------------
def show_stock(symbol, hide_sr=False):
    st.subheader(f"🔹 {symbol}")
    try:
        if "last_alert" not in st.session_state:
            st.session_state.last_alert = {}
        if symbol not in st.session_state.last_alert:
            st.session_state.last_alert[symbol] = None

        cfg = SRConfig(distance=distance, tolerance=tolerance, min_touches=2)
        sr, df, signals = analyze(
            symbol=symbol, period=period, interval=interval, cfg=cfg,
            rsi_period=rsi_period, macd_fast=macd_fast, macd_slow=macd_slow,
            macd_signal=macd_signal, use_volume=enable_volume_filter,
            last_signal=st.session_state.last_alert.get(symbol)
        )

        if not hide_sr:
            st.write("### Support & Resistance Levels")
            st.dataframe(pd.DataFrame(sr), use_container_width=True)

        st.write("### 🚨 Live Alerts")
        for sig in signals:
            alert_text = f"{sig['signal']} | Price: {sig['price']} | {sig['reason']}"
            color = "green" if sig["signal"] == "BUY" else "red" if sig["signal"] == "SELL" else "blue"
            st.markdown(
                f"<div style='padding:10px; border-radius:5px; background:#f9f9f9; color:{color}; font-weight:bold'>{alert_text}</div>",
                unsafe_allow_html=True
            )

        if not hide_sr:
            if show_rsi:
                st.write("### RSI Indicator")
                fig_rsi = go.Figure()
                fig_rsi.add_trace(go.Scatter(x=df.index, y=df["RSI"], mode="lines", name="RSI"))
                fig_rsi.add_hline(y=70, line_dash="dot", line_color="red")
                fig_rsi.add_hline(y=30, line_dash="dot", line_color="green")
                st.plotly_chart(fig_rsi, use_container_width=True)

            if show_macd:
                st.write("### MACD Indicator")
                fig_macd = go.Figure()
                fig_macd.add_trace(go.Scatter(x=df.index, y=df["MACD"], mode="lines", name="MACD"))
                fig_macd.add_trace(go.Scatter(x=df.index, y=df["MACD_Signal"], mode="lines", name="Signal"))
                st.plotly_chart(fig_macd, use_container_width=True)

    except Exception as e:
        st.error(f"Error fetching {symbol}: {e}")

# --------------------------
# Main Display
# --------------------------
if tab == "Home":
    selected_stock = st.sidebar.selectbox("Select stock from watchlist", st.session_state.watchlist)
    if selected_stock:
        show_stock(selected_stock, hide_sr=False)
else:
    st.header("📊 Watchlist Dashboard")
    if "watchlist_df" not in st.session_state:
        st.session_state["watchlist_df"] = None

    if st.session_state.watchlist:
        results = []
        for symbol in st.session_state.watchlist:
            try:
                sr, df, signals = analyze(
                    symbol=symbol, period="1mo", interval="1d",
                    cfg=SRConfig(distance=distance, tolerance=tolerance, min_touches=2),
                    rsi_period=rsi_period, macd_fast=macd_fast, macd_slow=macd_slow,
                    macd_signal=macd_signal, use_volume=enable_volume_filter,
                    last_signal=st.session_state.get(f"last_{symbol}")
                )
                if signals:
                    last_signal = signals[-1]
                    st.session_state[f"last_{symbol}"] = last_signal["signal"]
                    results.append({
                        "Symbol": symbol,
                        "Price": round(last_signal["price"], 2),
                        "Signal": last_signal["signal"],
                        "Reason": last_signal["reason"],
                        "Time": last_signal["time"].strftime("%Y-%m-%d %H:%M")
                    })
            except Exception as e:
                st.warning(f"⚠️ {symbol}: {e}")

        if results:
            df_signals = pd.DataFrame(results)
            st.session_state["watchlist_df"] = df_signals

            def color_signal(val):
                if val == "BUY":
                    return "color: green; font-weight: bold"
                elif val == "SELL":
                    return "color: red; font-weight: bold"
                return "color: gray"

            st.dataframe(
                df_signals.style.applymap(color_signal, subset=["Signal"]),
                use_container_width=True, hide_index=True
            )
        elif st.session_state["watchlist_df"] is not None:
            st.dataframe(
                st.session_state["watchlist_df"].style.applymap(
                    lambda v: "color: green; font-weight: bold" if v == "BUY"
                    else "color: red; font-weight: bold" if v == "SELL"
                    else "color: gray",
                    subset=["Signal"]
                ),
                use_container_width=True, hide_index=True
            )
        else:
            st.info("No signals yet for your watchlist.")
    else:
        st.info("Your watchlist is empty. Add symbols from sidebar.")
