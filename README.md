# 🎓 AI Flashcard Generator

Ứng dụng tạo flashcard học tập thông minh từ tài liệu sử dụng LangChain và Streamlit.

## ✨ Tính năng

- 📄 **Upload tài liệu**: Hỗ trợ PDF, DOCX, TXT
- 🤖 **AI tự động tạo flashcard**: Sử dụng GPT-3.5/GPT-4
- 🔍 **Vector Store**: Lưu trữ và tìm kiếm tài liệu thông minh
- 📝 **Text Splitting**: Chia nhỏ tài liệu hiệu quả
- 💾 **Xuất flashcard**: JSON, Anki CSV
- 🎨 **Giao diện thân thiện**: Streamlit UI đẹp mắt

## 📁 Cấu trúc dự án

```
final/
├── app.py              # Ứng dụng Streamlit chính
├── config.py           # Cấu hình
├── text_split.py       # Module chia nhỏ văn bản
├── embedding.py        # Module embedding
├── vectorstore.py      # Module vector store
├── prompt.py           # Module prompt templates
├── requirements.txt    # Dependencies
├── .env.example        # Ví dụ file môi trường
└── README.md          # Hướng dẫn
```

## 🚀 Cài đặt

### 1. Tạo môi trường ảo (nếu chưa có)

```powershell
# Windows PowerShell
python -m venv env
.\env\Scripts\Activate.ps1
```

### 2. Cài đặt dependencies

```powershell
pip install -r requirements.txt
```

### 3. Cấu hình API Key

Tạo file `.env` từ `.env.example`:

```powershell
Copy-Item .env.example .env
```

Sau đó mở file `.env` và thêm OpenAI API key:

```
OPENAI_API_KEY=sk-your-api-key-here
```

## 🎯 Sử dụng

### Chạy ứng dụng

```powershell
streamlit run app.py
```

Ứng dụng sẽ mở tại: `http://localhost:8501`

### Hướng dẫn sử dụng

1. **Nhập API Key**: Nhập OpenAI API key (hoặc chọn HuggingFace miễn phí)
2. **Upload tài liệu**: Chọn file PDF/DOCX/TXT hoặc nhập văn bản
3. **Tùy chỉnh**: Chọn số lượng flashcard, kích thước chunk
4. **Tạo flashcard**: Nhấn nút "Tạo Flashcard"
5. **Quản lý**: Xem, chỉnh sửa, xuất flashcard

## 📚 Sử dụng module riêng lẻ

### Text Splitting

```python
from text_split import TextSplitter

splitter = TextSplitter(chunk_size=1000, chunk_overlap=200)
chunks = splitter.split_text("Nội dung văn bản dài...")
print(f"Số chunk: {len(chunks)}")
```

### Embedding

```python
from embedding import EmbeddingManager

# OpenAI embeddings
embedding_manager = EmbeddingManager(embedding_type="openai")

# Hoặc HuggingFace (miễn phí)
embedding_manager = EmbeddingManager(embedding_type="huggingface")

# Tạo embedding
embeddings = embedding_manager.embed_documents(["Text 1", "Text 2"])
```

### Vector Store

```python
from vectorstore import VectorStoreManager
from embedding import EmbeddingManager
from langchain.schema import Document

# Tạo documents
documents = [Document(page_content="Nội dung...")]

# Tạo vector store
embedding_manager = EmbeddingManager(embedding_type="huggingface")
vs_manager = VectorStoreManager(
    embedding_manager=embedding_manager,
    store_type="faiss"
)

vs_manager.create_vector_store(documents)

# Tìm kiếm
results = vs_manager.similarity_search("query", k=3)
```

### Prompt Templates

```python
from prompt import FlashcardPromptManager

manager = FlashcardPromptManager()

# Tạo prompt cho flashcard
prompt = manager.get_flashcard_prompt(
    context="Nội dung học tập...",
    num_cards=5
)

# Tạo prompt cho câu hỏi trắc nghiệm
mcq_prompt = manager.get_mcq_prompt(
    context="Nội dung...",
    num_questions=3
)
```

## 🔧 Cấu hình nâng cao

### config.py

```python
# Model Configuration
MODEL_NAME = "gpt-3.5-turbo"  # Hoặc "gpt-4"
EMBEDDING_MODEL = "text-embedding-ada-002"
TEMPERATURE = 0.7

# Text Splitting
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# Flashcard
DEFAULT_NUM_FLASHCARDS = 5
MAX_FLASHCARDS = 20
```

## 🌟 Tính năng nâng cao

### Vector Store

- **ChromaDB**: Vector database mạnh mẽ
- **FAISS**: Tìm kiếm similarity nhanh
- Lưu trữ và truy xuất tài liệu hiệu quả

### Multiple Embedding Options

- **OpenAI**: Chất lượng cao (có phí)
- **HuggingFace**: Miễn phí, chạy local

### Export Formats

- **JSON**: Dễ dàng xử lý programmatically
- **Anki CSV**: Import trực tiếp vào Anki

## 🐛 Xử lý lỗi

### Lỗi import module

```powershell
pip install --upgrade -r requirements.txt
```

### Lỗi API key

Kiểm tra file `.env` và đảm bảo API key đúng format.

### Lỗi memory khi xử lý file lớn

Giảm `CHUNK_SIZE` trong config.py hoặc sidebar.

## 📝 Ví dụ

### Tạo flashcard từ PDF

```python
# Trong app.py đã implement sẵn
# Upload file PDF -> Nhấn "Tạo Flashcard"
```

### Tạo flashcard từ văn bản

```python
# Chuyển sang tab "Nhập Văn bản"
# Paste nội dung -> Nhấn "Tạo Flashcard từ văn bản"
```

## 🤝 Đóng góp

Mọi đóng góp đều được chào đón! Vui lòng:

1. Fork project
2. Tạo branch mới (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Mở Pull Request

## 📄 License

MIT License

## 👥 Tác giả

Dự án thạc sĩ - Học tập thông minh với AI

## 🔗 Tài nguyên

- [LangChain Documentation](https://python.langchain.com/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [OpenAI API](https://platform.openai.com/docs/)

## ⭐ Roadmap

- [ ] Thêm hỗ trợ nhiều ngôn ngữ
- [ ] Tích hợp thêm LLM models
- [ ] Tạo câu hỏi trắc nghiệm
- [ ] Gamification cho việc học
- [ ] Mobile app

---

**Happy Learning! 🎓📚**
