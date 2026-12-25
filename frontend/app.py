import os
import requests
import streamlit as st

st.set_page_config(
    page_title="AI PDF Chatbot",
    page_icon="📚",
    layout="centered"
)

API_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

st.title("📚 AI PDF Chatbot")
st.caption("Upload a PDF and ask questions. Answers are grounded in your document.")

if "uploaded" not in st.session_state:
    st.session_state.uploaded = False
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Your document")
    pdf = st.file_uploader("Upload a PDF file", type=["pdf"])

    if st.button("Process PDF", type="primary", disabled=pdf is None):
        with st.spinner("Reading PDF, creating chunks and building the vector index..."):
            try:
                response = requests.post(
                    f"{API_URL}/upload",
                    files={"file": (pdf.name, pdf.getvalue(), "application/pdf")},
                    timeout=300
                )
                response.raise_for_status()
                result = response.json()
                st.session_state.uploaded = True
                st.session_state.document_name = result.get("filename", pdf.name)
                st.session_state.messages = []
                st.success(
                    f"Ready! {result.get('pages')} pages · {result.get('chunks')} chunks"
                )
            except requests.RequestException as exc:
                st.error(f"Could not process PDF: {exc}")
                if getattr(exc, "response", None) is not None:
                    st.error(exc.response.text)

    if st.session_state.uploaded:
        st.info(f"Loaded: {st.session_state.get('document_name', 'PDF')}")
    st.caption("Upload a new PDF to replace the current document index.")

st.markdown("### Chat with your PDF")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input(
    "Ask something about your PDF...",
    disabled=not st.session_state.uploaded
)

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching your PDF and generating an answer..."):
            try:
                response = requests.post(
                    f"{API_URL}/ask",
                    json={"question": question},
                    timeout=180
                )
                response.raise_for_status()
                data = response.json()
                answer = data.get("answer", "No answer returned.")
                pages = data.get("source_pages", [])
                if pages:
                    answer += "\n\n**Source page(s):** " + ", ".join(map(str, pages))
                st.markdown(answer)
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer}
                )
            except requests.RequestException as exc:
                error_text = f"Backend request failed: {exc}"
                if getattr(exc, "response", None) is not None:
                    error_text += f"\n\n{exc.response.text}"
                st.error(error_text)
