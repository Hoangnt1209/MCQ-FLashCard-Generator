import os
from dotenv import load_dotenv

load_dotenv()

# --------- LLM Configuration ---------
MODEL_API_KEY = os.getenv("MODEL_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")
MODEL_PROVIDER = os.getenv("MODEL_PROVIDER")

# --------- Text Splitter Configuration ---------
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# --------- Vector Store Configuration ---------
embedding_model_name = "sentence-transformers/all-MiniLM-L6-v2"