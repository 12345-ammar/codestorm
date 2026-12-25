import os
import tempfile
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is missing.")

app = FastAPI(title="AI PDF Chatbot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, replace * with your frontend URL.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

vector_store: Optional[FAISS] = None
document_name: Optional[str] = None

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=API_KEY,
    temperature=0.2,
)

prompt = PromptTemplate.from_template(
    """Answer the question using only the information in the context below.
If the answer is not present in the context, clearly say:
"I couldn't find this information in the uploaded PDF."

Context:
{context}

Question:
{question}

Answer:"""
)


class AskRequest(BaseModel):
    question: str


@app.get("/")
def root():
    return {"message": "AI PDF Chatbot API is running"}


@app.get("/health")
def health():
    return {"status": "ok", "document_loaded": vector_store is not None}


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    global vector_store, document_name

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded PDF is empty.")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp:
            temp.write(content)
            temp_path = temp.name

        documents = PyPDFLoader(temp_path).load()
        if not documents:
            raise HTTPException(status_code=400, detail="No readable text found in this PDF.")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=30
        )
        chunks = splitter.split_documents(documents)

        if not chunks:
            raise HTTPException(status_code=400, detail="Could not create text chunks from this PDF.")

        # Build FAISS from chunks (not the original unsplit documents).
        vector_store = FAISS.from_documents(chunks, embeddings)
        document_name = file.filename

        return {
            "message": "PDF processed successfully.",
            "filename": document_name,
            "pages": len(documents),
            "chunks": len(chunks),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF processing failed: {str(exc)}")
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/ask")
def ask_question(request: AskRequest):
    if vector_store is None:
        raise HTTPException(status_code=400, detail="Upload a PDF before asking questions.")

    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        retriever = vector_store.as_retriever(search_kwargs={"k": 3})
        retrieved_docs = retriever.invoke(question)

        if not retrieved_docs:
            return {"answer": "I couldn't find relevant information in the uploaded PDF."}

        context = "\n\n".join(doc.page_content for doc in retrieved_docs)
        formatted_prompt = prompt.format(context=context, question=question)
        response = llm.invoke(formatted_prompt)

        sources = sorted({
            int(doc.metadata.get("page", 0)) + 1
            for doc in retrieved_docs
            if str(doc.metadata.get("page", "")).isdigit()
        })

        return {
            "answer": response.content if isinstance(response.content, str) else str(response.content),
            "source_pages": sources,
            "document": document_name,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Answer generation failed: {str(exc)}")
