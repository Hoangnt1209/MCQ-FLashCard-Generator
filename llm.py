import os
from langchain.chat_models import init_chat_model
from config import MODEL_API_KEY,MODEL_NAME, MODEL_PROVIDER

llm_model = init_chat_model(model = MODEL_NAME,
                            model_provider=MODEL_PROVIDER,
                            api_key=MODEL_API_KEY)


# response = llm_model.invoke("Why do parrots talk?")
# print(response.content)