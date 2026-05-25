import streamlit as st
import pandas as pd
import sqlite3
import os

st.set_page_config(page_title="Analytics Dashboard", page_icon="📊", layout="wide")

st.title("Inference Analytics Dashboard")

DB_PATH = os.environ.get("DB_PATH", "backend/llm_inference.db")

# This connects directly to the DB for the sake of the dashboard.
# In a robust production setup, you'd fetch this via the FastAPI backend instead.
def load_data():
    try:
        conn = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query("SELECT * FROM inference_logs", conn)
        conn.close()
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df
    except Exception as e:
        st.error(f"Failed to load dashboard data. Are you running this via Docker Compose? Error: {e}")
        return pd.DataFrame()

df = load_data()

if df.empty:
    st.info("No inference logs found yet! Go chat with the model to populate the dashboard.")
else:
    total_calls = len(df)
    avg_latency = df['latency'].mean()
    error_rate = (len(df[df['status'] == 'error']) / total_calls) * 100
    total_tokens_consumed = df['total_tokens'].sum()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total API Calls", total_calls)
    col2.metric("Avg Latency (s)", f"{avg_latency:.2f}")
    col3.metric("Error Rate", f"{error_rate:.1f}%")
    col4.metric("Total Tokens", total_tokens_consumed)
    
    st.divider()

    st.subheader("Latency Over Time")
    st.line_chart(df.set_index("timestamp")["latency"])

    st.divider()
    
    colA, colB = st.columns(2)
    with colA:
        st.subheader("Calls By Provider")
        provider_counts = df['provider'].value_counts()
        st.bar_chart(provider_counts)
        
    with colB:
        st.subheader("Tokens Consumed by Model")
        token_usage = df.groupby('model')['total_tokens'].sum()
        st.bar_chart(token_usage)

    st.subheader("Raw Telemetry Log")
    st.dataframe(df.sort_values(by="timestamp", ascending=False).head(50))
