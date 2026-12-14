import os

import streamlit as st
from dotenv import load_dotenv

import memory
import ui_templates as ui
from domains import DOMAIN_EXAMPLES
from llm_engine import build_chain, stream_answer

# -----------------------------------
# SETUP
# -----------------------------------
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

st.set_page_config(page_title="Coding Assistant (Gemini)", page_icon="🧠", layout="wide")
st.markdown(ui.load_css(), unsafe_allow_html=True)
memory.init_db()


@st.cache_resource
def load_chain(api_key: str):
    return build_chain(api_key)


if "active_id" not in st.session_state:
    st.session_state.active_id = None      # id of the open chat (None = new chat)
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None  # set when an example question is clicked
if "domain" not in st.session_state:
    st.session_state.domain = "General"
if "confirm_clear" not in st.session_state:
    st.session_state.confirm_clear = False


def open_chat(conv_id):
    st.session_state.active_id = conv_id


# -----------------------------------
# SIDEBAR
# -----------------------------------
with st.sidebar:
    st.markdown("## ⚙️ Settings")
    st.selectbox("Preferred Domain", list(DOMAIN_EXAMPLES.keys()), key="domain")

    if st.button("➕ New chat", use_container_width=True):
        open_chat(None)
        st.rerun()

    st.markdown("---")
    st.markdown("## 💬 History")

    search = st.text_input(
        "Search history",
        placeholder="Search all chats...",
        label_visibility="collapsed",
    )
    conversations = memory.list_conversations(search)

    if not conversations:
        st.caption("No history found.")
    else:
        for conv in conversations:
            is_active = conv["id"] == st.session_state.active_id
            label = ("▶ " if is_active else "") + conv["title"][:42]
            if st.button(
                label,
                key=f"conv_{conv['id']}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                open_chat(conv["id"])
                st.rerun()

    # manage the open chat
    active = (
        memory.get_conversation(st.session_state.active_id)
        if st.session_state.active_id
        else None
    )
    if st.session_state.active_id and not active:
        st.session_state.active_id = None  # chat was deleted

    if active:
        st.markdown("---")
        with st.expander("✏️ Rename / Delete this chat"):
            new_title = st.text_input("Title", value=active["title"], key=f"title_{active['id']}")
            c1, c2 = st.columns(2)
            if c1.button("Save", key="rename_btn"):
                memory.rename_conversation(active["id"], new_title)
                st.rerun()
            if c2.button("Delete", key="delete_btn"):
                memory.delete_conversation(active["id"])
                open_chat(None)
                st.rerun()

    if conversations:
        st.markdown("---")
        st.session_state.confirm_clear = st.checkbox(
            "Tick to allow deleting everything", value=st.session_state.confirm_clear
        )
        if st.button("🗑️ Clear all history", disabled=not st.session_state.confirm_clear):
            memory.delete_all()
            open_chat(None)
            st.session_state.confirm_clear = False
            st.rerun()

# -----------------------------------
# MAIN
# -----------------------------------
active_conv = (
    memory.get_conversation(st.session_state.active_id)
    if st.session_state.active_id
    else None
)
shown_domain = active_conv["domain"] if active_conv else st.session_state.domain

st.markdown(
    ui.header_html(shown_domain, len(memory.list_conversations())),
    unsafe_allow_html=True,
)

history = memory.get_messages(active_conv["id"]) if active_conv else []

# show saved messages of the open chat
for msg in history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# empty chat -> welcome + example questions
if not history:
    st.markdown(ui.empty_state_html(shown_domain), unsafe_allow_html=True)
    examples = DOMAIN_EXAMPLES[st.session_state.domain]
    cols = st.columns(len(examples))
    for col, ex in zip(cols, examples):
        if col.button(ex, key=f"ex_{ex}", use_container_width=True):
            st.session_state.pending_prompt = ex
            st.rerun()

# -----------------------------------
# ASK LOGIC
# -----------------------------------
prompt = st.chat_input("Type your coding question…")
if not prompt and st.session_state.pending_prompt:
    prompt = st.session_state.pending_prompt
st.session_state.pending_prompt = None

if prompt and prompt.strip():
    if not GOOGLE_API_KEY:
        st.error("GOOGLE_API_KEY not found. Add it to your .env file and restart.")
        st.stop()

    # 1) recall related things from OTHER chats, BEFORE saving this question
    recalled = memory.recall_relevant(prompt, exclude_conv_id=st.session_state.active_id)

    # 2) create the chat if it is new, then save the question
    if st.session_state.active_id is None:
        st.session_state.active_id = memory.create_conversation(
            prompt, st.session_state.domain
        )
    conv_id = st.session_state.active_id
    domain = (memory.get_conversation(conv_id) or {}).get("domain", st.session_state.domain)

    with st.chat_message("user"):
        st.markdown(prompt)
    memory.add_message(conv_id, "user", prompt)

    # 3) stream the answer and save it
    try:
        with st.chat_message("assistant"):
            answer = st.write_stream(
                stream_answer(load_chain(GOOGLE_API_KEY), prompt, history, recalled, domain)
            )
        memory.add_message(conv_id, "assistant", answer)
    except Exception as e:
        st.error(f"Something went wrong while contacting Gemini: {e}")
        st.stop()

    st.rerun()  # refresh the sidebar history

st.markdown(ui.footer_html(), unsafe_allow_html=True)
