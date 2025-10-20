import os
import re
from unidecode import unidecode
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader, TextLoader
from vectorstore import create_vectorstore

def sanitize_collection_name(filename: str) -> str:
    """
    Chuẩn hóa tên file thành tên collection hợp lệ cho ChromaDB.
    Quy tắc: 3-512 ký tự từ [a-zA-Z0-9._-], bắt đầu và kết thúc bằng [a-zA-Z0-9]
    """
    # Loại bỏ extension
    name = os.path.splitext(filename)[0]
    
    # Chuyển tiếng Việt có dấu thành không dấu
    name = unidecode(name)
    
    # Thay thế khoảng trắng và ký tự đặc biệt bằng dấu gạch dưới
    name = re.sub(r'[^a-zA-Z0-9._-]', '_', name)
    
    # Loại bỏ dấu gạch dưới liên tiếp
    name = re.sub(r'_+', '_', name)
    
    # Loại bỏ dấu gạch dưới ở đầu và cuối
    name = name.strip('_.-')
    
    # Đảm bảo tên bắt đầu và kết thúc bằng chữ cái hoặc số
    name = re.sub(r'^[^a-zA-Z0-9]+', '', name)
    name = re.sub(r'[^a-zA-Z0-9]+$', '', name)
    
    # Giới hạn độ dài 3-512 ký tự
    if len(name) < 3:
        name = name + "_doc"
    if len(name) > 512:
        name = name[:512]
    
    # Đảm bảo tên kết thúc bằng ký tự hợp lệ sau khi cắt
    name = re.sub(r'[^a-zA-Z0-9]+$', '', name)
    
    return name

def ingest_file(file_path: str):
    """
    Đọc file và lưu vào ChromaDB với tên collection được chuẩn hóa từ tên file
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    # Load document based on file type
    if ext == ".pdf":
        loader = PyPDFLoader(file_path)
    elif ext == ".docx":
        loader = Docx2txtLoader(file_path)
    elif ext == ".txt":
        loader = TextLoader(file_path, encoding='utf-8')
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    
    documents = loader.load()
    
    # Split documents
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )
    splits = text_splitter.split_documents(documents)
    
    # Tạo tên collection hợp lệ từ tên file
    filename = os.path.basename(file_path)
    collection_name = sanitize_collection_name(filename)
    
    print(f"📁 File gốc: {filename}")
    print(f"📦 Collection name: {collection_name}")
    
    # Create vector store với collection name đã chuẩn hóa
    create_vectorstore(splits, collection_name=collection_name)
    
    return collection_name