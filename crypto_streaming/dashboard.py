"""Local visualization of the separate streaming PostgreSQL output."""

from datetime import UTC, datetime

import plotly.graph_objects as go
import psycopg
import streamlit as st
from dashboard_data import load_candles
from plotly.subplots import make_subplots

st.set_page_config(page_title="Dữ liệu streaming", layout="wide")
st.title("Dữ liệu streaming theo phút")
st.caption("Nguồn: PostgreSQL streaming ngày 21 · Thời gian UTC · Tự cập nhật mỗi 30 giây")


@st.fragment(run_every=30)
def dashboard():
    try:
        symbols, selected, rows = load_candles(st.session_state.get("symbol"))
        if not symbols:
            st.info("Chưa có dữ liệu. Hãy khởi động pipeline streaming hoặc nạp dữ liệu thử.")
            return
        symbol = st.selectbox("Chọn mã", symbols, index=symbols.index(selected), key="symbol")
        if symbol != selected:
            _, _, rows = load_candles(symbol)
    except (psycopg.Error, ValueError):
        st.error(
            "Không đọc được dữ liệu. Kiểm tra kết nối và quyền chỉ đọc của PostgreSQL streaming."
        )
        return
    if not rows:
        st.info("Chưa có cửa sổ dữ liệu cho mã này.")
        return
    times = [datetime.fromtimestamp(row["window_ms"] / 1000, UTC) for row in rows]
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, row_heights=[0.7, 0.3], vertical_spacing=0.05
    )
    fig.add_trace(
        go.Candlestick(
            x=times,
            open=[r["open"] for r in rows],
            high=[r["high"] for r in rows],
            low=[r["low"] for r in rows],
            close=[r["close"] for r in rows],
            name="OHLC",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(go.Bar(x=times, y=[r["volume"] for r in rows], name="Khối lượng"), row=2, col=1)
    fig.update_layout(xaxis_rangeslider_visible=False, height=650, showlegend=False)
    fig.update_yaxes(title_text="Giá", row=1, col=1)
    fig.update_yaxes(title_text="Khối lượng", row=2, col=1)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"{len(rows)} cửa sổ · Mới nhất: {times[-1]:%Y-%m-%d %H:%M UTC}")


dashboard()
