import streamlit as st
import requests
import uuid
import os

API_URL = os.environ.get("API_URL", "http://backend:8000")

st.set_page_config(page_title="LLM Chat System", page_icon="💬", layout="wide")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

def fetch_conversations():
    try:
        response = requests.get(f"{API_URL}/conversations")
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return []

def load_conversation(session_id):
    try:
        response = requests.get(f"{API_URL}/conversations/{session_id}")
        if response.status_code == 200:
            data = response.json()
            st.session_state.session_id = data["id"]
            st.session_state.messages = [
                {"role": msg["role"], "content": msg["content"]} 
                for msg in data["messages"]
            ]
    except Exception as e:
        st.error(f"Failed to load conversation: {e}")

def delete_conversation(session_id):
    try:
        requests.delete(f"{API_URL}/conversations/{session_id}")
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.messages = []
    except Exception as e:
        st.error(f"Failed to delete conversation: {e}")

# Sidebar
st.sidebar.title("Chat Configuration")
provider = st.sidebar.selectbox("Provider", ["Gemini", "OpenAI", "Anthropic"])
if provider == "Gemini":
    model = st.sidebar.selectbox("Model", ["gemini-3.1-flash", "gemini-3.1-flash-lite"])
elif provider == "OpenAI":
    model = st.sidebar.selectbox("Model", ["gpt-4o", "gpt-4-turbo"])
else:
    model = st.sidebar.selectbox("Model", ["claude-3-haiku-20240307", "claude-3-opus-20240229"])

st.sidebar.divider()
st.sidebar.subheader("Conversations")

if st.sidebar.button("New Chat", key="new_chat"):
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.messages = []

for conv in fetch_conversations():
    preview = conv["id"][:8] + "..."
    if conv["messages"]:
        first_msg = conv["messages"][0]["content"]
        preview = (first_msg[:20] + "..") if len(first_msg) > 20 else first_msg
        
    cols = st.sidebar.columns([4, 1])
    if cols[0].button(f"💬 {preview}", key=f"load_{conv['id']}"):
        load_conversation(conv['id'])
    if cols[1].button("🗑️", key=f"del_{conv['id']}"):
        delete_conversation(conv['id'])
        st.rerun()

st.title("Generative AI Chat")
st.caption(f"Session: `{st.session_state.session_id}` (PII Redaction Active)")

# Display history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Type your message here..."):
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("model"):
        message_placeholder = st.empty()
        full_response = ""
        
        try:
            payload = {
                "session_id": st.session_state.session_id,
                "message": prompt,
                "provider": provider,
                "model": model
            }
            with requests.post(f"{API_URL}/chat", json=payload, stream=True) as res:
                if res.status_code == 200:
                    for chunk in res.iter_content(chunk_size=1024, decode_unicode=True):
                        if chunk:
                            full_response += chunk
                            message_placeholder.markdown(full_response + "▌")
                    message_placeholder.markdown(full_response)
                    st.session_state.messages.append({"role": "model", "content": full_response})
                else:
                    st.error(f"Backend error: {res.text}")
        except Exception as e:
            st.error(f"Communication failed: {e}")
