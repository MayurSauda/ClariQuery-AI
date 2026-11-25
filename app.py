import streamlit as st
from src.database import get_schema_dict, import_csv
from src.pipeline import answer_question

st.set_page_config(page_title="Text to SQL", page_icon="💬")
st.title("Ask your data")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending" not in st.session_state:
    st.session_state.pending = None   # holds a question waiting for the user's clarification


def to_message(result):
    status = result["status"]
    if status == "clarify":
        return {"role": "assistant", "content": result["message"]}
    if status == "success":
        return {
            "role": "assistant",
            "content": "Here is what I found:",
            "sql": result["sql"],
            "table": result["table"],
        }
    if status == "unanswerable":
        return {"role": "assistant",
                "content": "That information is not available in the database."}
    return {"role": "assistant",
            "content": "Sorry, I could not answer that. Try rephrasing the question."}


# ---------- Sidebar: upload data + show tables ----------
with st.sidebar:
    st.header("Your data")
    uploaded = st.file_uploader("Upload a CSV", type="csv")
    if uploaded and st.button("Import this file"):
        try:
            name, rows = import_csv(uploaded, uploaded.name.rsplit(".", 1)[0])
            st.success(f"Imported {rows} rows into table '{name}'")
        except Exception as e:
            st.error(f"Could not import: {e}")

    st.divider()
    st.caption("Tables you can ask about:")
    for table, cols in get_schema_dict().items():
        with st.expander(table):
            st.write(", ".join(sorted(cols)))

# ---------- Show the chat so far ----------
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])
        if "table" in m:
            st.dataframe(m["table"])
        if "sql" in m:
            with st.expander("Show SQL"):
                st.code(m["sql"], language="sql")

# ---------- Handle a new message ----------
question = st.chat_input("Ask a question about your data")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)

    with st.spinner("Thinking..."):
        if st.session_state.pending:      # this message is the answer to a follow-up
            p = st.session_state.pending
            full = (f"{p['question']}. Clarification asked: {p['message']} "
                    f"User answered: {question}")
            result = answer_question(full, skip_clarify=True)
            st.session_state.pending = None
        else:
            result = answer_question(question)
            if result["status"] == "clarify":
                st.session_state.pending = {
                    "question": question, "message": result["message"]
                }

    st.session_state.messages.append(to_message(result))
    st.rerun()