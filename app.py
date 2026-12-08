import uuid

import streamlit as st

from src.config import DATABASES, MAX_ROWS
from src.database import import_file
from src.pipeline import answer_question

st.set_page_config(page_title="ClariQuery AI", page_icon="💬", layout="wide")

# ---------- Custom styling ----------
st.markdown(
    """
    <style>
    /* hide Streamlit's own menu, footer and Deploy button */
    #MainMenu, footer {visibility: hidden;}
    [data-testid="stAppDeployButton"], .stDeployButton {display: none;}

    /* keep the chat at a comfortable reading width */
    .block-container {max-width: 1000px; padding-top: 2rem;}

    /* rounded chat bubbles */
    [data-testid="stChatMessage"] {
        border-radius: 14px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.4rem;
    }

    /* rounded buttons and input box */
    .stButton button {border-radius: 10px;}
        
    
    [data-testid="stBottom"] > div {background: #FFFFFF;}

    [data-testid="stChatInput"] {
        background: #F3F4F6;
        border: none;
        border-radius: 28px;
        box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
        padding: 4px 8px;
        max-width: 780px;
        margin: 0 auto;
    }

    /* remove the inner rectangle: every layer inside the pill is transparent */
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] div[data-baseweb="textarea"],
    [data-testid="stChatInput"] div[data-baseweb="base-input"],
    [data-testid="stChatInput"] textarea {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        outline: none !important;
    }

    /* no coloured ring when you click into it */
    [data-testid="stChatInput"]:focus-within {
        box-shadow: 0 2px 16px rgba(0, 0, 0, 0.10);
    }

    /* round send button: dark when active, soft grey when the box is empty */
    [data-testid="stChatInputSubmitButton"] {
        border-radius: 50%;
        background: #374151;
        color: #FFFFFF;
    }
    [data-testid="stChatInputSubmitButton"]:disabled {
        background: #D1D5DB;
        color: #FFFFFF;
    }

    /* sidebar: left-align the chat titles */
    section[data-testid="stSidebar"] .stButton button {
        justify-content: flex-start;
        text-align: left;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

AVATARS = {"user": "🧑", "assistant": "🤖"}

available = {name: path for name, path in DATABASES.items() if path.exists()}
names = list(available)

EXAMPLES = {
    "Sample shop": [
        "How many customers are in each city?",
        "Show me the top customers",
        "Which city has the highest average order amount?",
    ],
    "Music store (Chinook)": [
        "How many tracks are there?",
        "Which country has the most customers?",
        "How many albums does each artist have?",
    ],
}


def new_chat(db_name):
    chat_id = uuid.uuid4().hex[:8]
    st.session_state.chats[chat_id] = {
        "title": "New chat",
        "db": db_name,
        "messages": [],
        "pending": None,      # set when the assistant is waiting for a clarification
    }
    st.session_state.order.insert(0, chat_id)   # newest chat first
    st.session_state.current = chat_id


def start_chat(db_name):
    """Open a fresh chat, or reuse the current one if it is still empty."""
    current = st.session_state.chats[st.session_state.current]
    if current["messages"]:
        new_chat(db_name)
    else:
        current["db"] = db_name


def to_message(result):
    status = result["status"]
    if status == "clarify":
        return {"role": "assistant", "content": result["message"]}
    if status == "success":
        return {"role": "assistant", "content": "Here is what I found:",
                "sql": result["sql"], "table": result["table"]}
    if status == "unanswerable":
        return {"role": "assistant",
                "content": "That information is not available in the database."}
    if status == "crash":
        return {"role": "assistant",
                "content": f"Something went wrong: {result['message']}\n\n"
                           "Check that the Ollama app is running."}
    if "Only SELECT" in result.get("message", ""):
        return {"role": "assistant",
                "content": "ClariQuery is read-only, so I can't add, change or "
                           "delete data. I can only answer questions about it."}
    return {"role": "assistant",
            "content": "Sorry, I could not answer that. Try rephrasing the question."}


# ---------- First run ----------
if "chats" not in st.session_state:
    st.session_state.chats = {}
    st.session_state.order = []
    st.session_state.db_name = names[0]
    new_chat(names[0])
if st.session_state.db_name not in available:
    st.session_state.db_name = names[0]

# ---------- Page title ----------
st.markdown(
    """
    <h1 style="margin-bottom:0;">ClariQuery <span style="color:#6C63FF;">AI</span></h1>
    <p style="opacity:0.7; margin-top:0.2rem;">
    Ask your data in plain English. I ask a follow-up before I guess.
    </p>
    """,
    unsafe_allow_html=True,
)

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Database")
    choice = st.selectbox(
        "Choose a database", names,
        index=names.index(st.session_state.db_name),
    )
    if choice != st.session_state.db_name:
        st.session_state.db_name = choice
        start_chat(choice)
        st.rerun()

    st.divider()
    if st.button("➕ New chat", use_container_width=True):
        start_chat(st.session_state.db_name)
        st.rerun()

    # only chats that have messages are listed
    history = [c for c in st.session_state.order
               if st.session_state.chats[c]["messages"]]
    if history:
        st.caption("Recent chats")
    for chat_id in history:
        is_current = chat_id == st.session_state.current
        if st.button(
            st.session_state.chats[chat_id]["title"],
            key=f"chat_{chat_id}",
            use_container_width=True,
            type="primary" if is_current else "secondary",
        ):
            st.session_state.current = chat_id
            st.rerun()

    st.divider()
    st.header("Upload a file")
    st.caption("CSV, TSV, Excel or JSON")
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))
    uploaded = st.file_uploader(
        "Choose a file", type=["csv", "tsv", "xlsx", "xls", "json"]
    )
    if uploaded and st.button("Import this file"):
        try:
            imported = import_file(uploaded, uploaded.name)
            summary = ", ".join(f"'{n}' ({r} rows)" for n, r in imported)
            st.session_state.notice = (
                f"Imported {summary}. Choose 'My uploads' above to ask about it."
            )
            st.rerun()
        except Exception as e:
            st.error(f"Could not import: {e}")

# ---------- Main area: the current chat ----------
chat = st.session_state.chats[st.session_state.current]
db_path = available.get(chat["db"])
if db_path is None:
    st.warning("The database for this chat is no longer available. Start a new chat.")
    st.stop()

st.caption(f"Database: {chat['db']}")

question = st.chat_input("Ask a question about your data")
if not question and "queued" in st.session_state:
    question = st.session_state.pop("queued")     # an example button was clicked

for i, m in enumerate(chat["messages"]):
    with st.chat_message(m["role"], avatar=AVATARS[m["role"]]):
        st.write(m["content"])
        if "table" in m:
            df = m["table"]
            st.dataframe(df, height=min(400, 38 + 35 * len(df)))
            note = " (showing the first rows only)" if len(df) >= MAX_ROWS else ""
            st.caption(f"{len(df)} row{'s' if len(df) != 1 else ''}{note}")
            st.download_button(
                "⬇ Download CSV", df.to_csv(index=False),
                file_name="result.csv", mime="text/csv",
                key=f"download_{st.session_state.current}_{i}",
            )
        if "sql" in m:
            with st.expander("Show SQL"):
                st.code(m["sql"], language="sql")

# welcome screen for an empty chat
if not chat["messages"] and not question:
    st.subheader("What would you like to know?")
    st.write("Try one of these:")
    for i, example in enumerate(EXAMPLES.get(chat["db"], [])):
        if st.button(example, key=f"example_{i}"):
            st.session_state.queued = example
            st.rerun()

# ---------- Handle a new message ----------
if question:
    if chat["title"] == "New chat":                # the first question names the chat
        chat["title"] = question if len(question) <= 32 else question[:30] + "…"

    chat["messages"].append({"role": "user", "content": question})
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.write(question)

    with st.spinner("Thinking... (the first answer can take up to 30 seconds)"):
        try:
            if chat["pending"]:                    # this message answers a follow-up
                p = chat["pending"]
                full = (f"{p['question']}. Clarification asked: {p['message']} "
                        f"User answered: {question}")
                result = answer_question(full, skip_clarify=True, db_path=db_path)
                chat["pending"] = None
            else:
                result = answer_question(question, db_path=db_path)
                if result["status"] == "clarify":
                    chat["pending"] = {"question": question,
                                       "message": result["message"]}
        except Exception as e:                     # show the real reason in the chat
            result = {"status": "crash", "message": str(e)}

    chat["messages"].append(to_message(result))
    st.rerun()
    