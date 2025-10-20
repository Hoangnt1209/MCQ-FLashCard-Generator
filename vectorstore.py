import os
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from config import embedding_model_name
UPLOAD_DIR = "uploads"
VECTOR_DB_DIR = os.path.join("data", "vectordb")

def get_embeddings():
    return HuggingFaceEmbeddings(model_name=embedding_model_name)


def create_vectorstore(documents, collection_name="default", persist_dir="data/vectordb"):
    """Tạo và lưu vectorstore với collection name"""
    os.makedirs(persist_dir, exist_ok=True)
    vectordb = Chroma.from_documents(
        documents=documents,
        embedding=get_embeddings(),
        persist_directory=persist_dir,
        collection_name=collection_name
    )
    return vectordb

def save_to_vectorstore(documents, persist_dir="data/vectordb", collection_name="default"):
    os.makedirs(persist_dir, exist_ok=True)
    vectordb = Chroma.from_documents(
        documents=documents,
        embedding=get_embeddings(),
        persist_directory=persist_dir,
        collection_name=collection_name
    )
    vectordb.persist()


def load_vectorstore(persist_dir="data/vectordb", collection_name="default"):
    return Chroma(
        embedding_function=get_embeddings(),
        persist_directory=persist_dir,
        collection_name=collection_name
    )

