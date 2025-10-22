import streamlit as st
import os, json, re, html, random
import chromadb
from datetime import datetime
from ingest import ingest_file
from vectorstore import load_vectorstore
from prompt import multiple_choice_prompt, flashcard_prompt
from llm import llm_model

st.set_page_config(page_title="AI Flashcard Generator", page_icon="🧠", layout="wide")
st.title("🧠 Flashcard / Multiple Choice Generator")

DATA_DIR = "data/vectordb"
UPLOAD_DIR = "uploads"
HISTORY_FILE = "data/history.json"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# --- Load/Save History Functions ---
def load_history():
    """Load lịch sử từ file JSON"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            st.sidebar.warning(f"⚠️ Không thể load history: {str(e)}")
            return []
    return []

def save_history(history):
    """Lưu lịch sử vào file JSON"""
    try:
        os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.sidebar.error(f"❌ Lỗi lưu history: {str(e)}")

# --- Khởi tạo session state ---
if 'questions' not in st.session_state:
    st.session_state.questions = []
if 'flashcards' not in st.session_state:
    st.session_state.flashcards = []
if 'user_answers' not in st.session_state:
    st.session_state.user_answers = {}
if 'show_answers' not in st.session_state:
    st.session_state.show_answers = False
if 'current_flashcard' not in st.session_state:
    st.session_state.current_flashcard = 0
if 'show_flashcard_answer' not in st.session_state:
    st.session_state.show_flashcard_answer = False
if 'active_tab' not in st.session_state:
    st.session_state.active_tab = "chat"
if 'chat_messages' not in st.session_state:
    st.session_state.chat_messages = []
if 'last_generated' not in st.session_state:
    st.session_state.last_generated = False
if 'history' not in st.session_state:
    st.session_state.history = load_history()  # Load từ file JSON

# --- Upload file ---
st.sidebar.header("📤 Upload tài liệu")
uploaded_file = st.sidebar.file_uploader("Chọn file PDF, DOCX, TXT", type=["pdf", "docx", "txt"])
if uploaded_file:
    file_path = os.path.join(UPLOAD_DIR, uploaded_file.name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    if st.sidebar.button("Ingest vào VectorDB"):
        with st.spinner("Đang xử lý tài liệu..."):
            collection_name = ingest_file(file_path)
            st.sidebar.success(f"✅ Đã lưu vào collection: **{collection_name}**")
            st.rerun()

# --- Chọn file đã ingest ---
st.sidebar.header("📂 Chọn file để sinh câu hỏi")
try:
    client = chromadb.PersistentClient(path=DATA_DIR)
    collections = [col.name for col in client.list_collections()]
    if not collections:
        st.sidebar.warning("⚠️ Chưa có collection nào. Vui lòng upload tài liệu.")
        selected_collections = []
    else:
        selected_collections = st.sidebar.multiselect(
            "Chọn collection(s)",
            options=collections,
            help="Có thể chọn nhiều collections để sinh câu hỏi"
        )
        st.sidebar.info(f"📊 Đã chọn {len(selected_collections)}/{len(collections)} collection(s)")
except Exception as e:
    st.sidebar.error(f"❌ Lỗi khi load collections: {str(e)}")
    selected_collections = []

def clean_json_string(json_str: str) -> str:
    return re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', json_str)

@st.cache_data(show_spinner=False)
def get_vectorstore_data(collection_name: str, query: str):
    """Cache vectorstore retrieval để tránh load lại nhiều lần"""
    vectordb = load_vectorstore(collection_name=collection_name, persist_dir=DATA_DIR)
    retriever = vectordb.as_retriever(search_kwargs={"k": 5})
    docs = retriever.invoke(query)
    return docs

def generate_content(prompt_text: str, gen_mcq: bool, gen_flashcard: bool, num_items: int):
    """Hàm generate nội dung dựa trên prompt và lựa chọn"""
    try:
        all_docs = []
        for collection_name in selected_collections:
            docs = get_vectorstore_data(collection_name, prompt_text)
            all_docs.extend(docs)

        if not all_docs:
            return None, "❌ Không retrieve được documents từ các collection!"
        
        context = "\n\n".join([d.page_content for d in all_docs])
        llm = llm_model
        results = {}

        if gen_mcq:
            prompt_mc = multiple_choice_prompt.format(text=context, num_questions=num_items)
            response_mc = llm.invoke(prompt_mc)
            try:
                content_mc = clean_json_string(response_mc.content.strip())
                start_idx = content_mc.find('[')
                end_idx = content_mc.rfind(']') + 1
                if start_idx != -1 and end_idx > start_idx:
                    data_mc = json.loads(content_mc[start_idx:end_idx], strict=False)
                    if isinstance(data_mc, list) and len(data_mc) > 0:
                        results['mcq'] = data_mc
            except Exception as e:
                return None, f"❌ Lỗi parse JSON Multiple Choice: {str(e)}"

        if gen_flashcard:
            prompt_fc = flashcard_prompt.format(text=context, num_flashcards=num_items)
            response_fc = llm.invoke(prompt_fc)
            try:
                content_fc = clean_json_string(response_fc.content.strip())
                start_idx = content_fc.find('[')
                end_idx = content_fc.rfind(']') + 1
                if start_idx != -1 and end_idx > start_idx:
                    data_fc = json.loads(content_fc[start_idx:end_idx], strict=False)
                    if isinstance(data_fc, list) and len(data_fc) > 0:
                        results['flashcard'] = data_fc
            except Exception as e:
                return None, f"❌ Lỗi parse JSON Flashcard: {str(e)}"

        return results, None
    except Exception as e:
        return None, f"❌ Lỗi: {str(e)}"

# --- Chuyển tab ---
tab_labels = {"chat": "💬 Chat & Generate", "mc": "📝 Multiple Choice", "fc": "🃏 Flashcard"}

# Tạo columns cho tabs
cols = st.columns(3)
tab_keys = list(tab_labels.keys())

for idx, (key, label) in enumerate(tab_labels.items()):
    with cols[idx]:
        is_active = st.session_state.active_tab == key
        if st.button(
            label,
            key=f"tab_btn_{key}",
            use_container_width=True,
            type="primary" if is_active else "secondary"
        ):
            st.session_state.active_tab = key
            st.rerun()

# ============ TAB CHAT & GENERATE ============
if st.session_state.active_tab == "chat":
    st.header("💬 Chat & Generate Content")
    
    if not selected_collections:
        st.warning("⚠️ Vui lòng chọn ít nhất một collection từ sidebar để bắt đầu!")
    else:
        # Chat input với form
        with st.form(key="chat_form", clear_on_submit=True):
            st.markdown("### ⚙️ Cấu hình Generate")
            
            col1, col2 = st.columns(2)
            with col1:
                num_items = st.number_input(
                    "Số lượng items",
                    min_value=1,
                    value=5,
                    help="Số lượng câu hỏi/flashcard muốn tạo"
                )
            with col2:
                gen_mcq = st.checkbox("📝 Generate Multiple Choice", value=True)
                gen_flashcard = st.checkbox("🃏 Generate Flashcard", value=True)
            
            prompt_text = st.text_area(
                "Nhập nội dung muốn generate",
                placeholder="Ví dụ: Tạo câu hỏi về các khái niệm chính, định nghĩa quan trọng trong tài liệu...",
                height=100,
                help="Mô tả nội dung bạn muốn tạo câu hỏi hoặc flashcard"
            )
            
            submit_btn = st.form_submit_button("🚀 Generate", type="primary", use_container_width=True)
        
        if submit_btn:
            if not prompt_text.strip():
                st.error("❌ Vui lòng nhập nội dung muốn generate!")
            elif not gen_mcq and not gen_flashcard:
                st.error("❌ Vui lòng chọn ít nhất một loại để generate!")
            else:
                with st.spinner("🤖 Đang generate..."):
                    results, error = generate_content(prompt_text, gen_mcq, gen_flashcard, num_items)
                
                if error:
                    st.error(error)
                else:
                    history_item = {
                        "prompt": prompt_text,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "num_items": num_items,
                        "collections": selected_collections,
                        "mcq": None,
                        "flashcard": None
                    }
                    
                    if 'mcq' in results:
                        st.session_state.questions = results['mcq']
                        st.session_state.user_answers = {}
                        st.session_state.show_answers = False
                        history_item["mcq"] = results['mcq']
                        st.success(f"✅ Đã tạo {len(results['mcq'])} câu hỏi Multiple Choice!")
                    
                    if 'flashcard' in results:
                        st.session_state.flashcards = results['flashcard']
                        st.session_state.current_flashcard = 0
                        st.session_state.show_flashcard_answer = False
                        history_item["flashcard"] = results['flashcard']
                        st.success(f"✅ Đã tạo {len(results['flashcard'])} Flashcard!")
                    
                    # Lưu vào history
                    st.session_state.history.append(history_item)
                    save_history(st.session_state.history)  # Lưu vào file JSON
                    st.session_state.last_generated = True
                    
                    st.info("👉 Chuyển sang tab tương ứng để xem kết quả!")
        
        # Hiển thị lịch sử generate
        if st.session_state.history:
            st.markdown("---")
            st.markdown("### 📚 Lịch sử Generate")
            
            for idx, item in enumerate(reversed(st.session_state.history)):
                real_idx = len(st.session_state.history) - 1 - idx
                with st.expander(f"🔖 #{real_idx + 1} - {item['prompt'][:60]}...", expanded=False):
                    col_info1, col_info2 = st.columns(2)
                    with col_info1:
                        st.caption(f"⏰ {item['timestamp']}")
                    with col_info2:
                        st.caption(f"📊 {item['num_items']} items | 📂 {len(item.get('collections', []))} collection(s)")
                    
                    st.markdown(f"**Prompt:** {item['prompt']}")
                    st.markdown("")  # Spacing
                    
                    # Hiển thị buttons cho MCQ và Flashcard
                    has_mcq = item.get('mcq') and len(item['mcq']) > 0
                    has_flashcard = item.get('flashcard') and len(item['flashcard']) > 0
                    
                    if has_mcq or has_flashcard:
                        # Tạo columns cho buttons
                        if has_mcq and has_flashcard:
                            col_mcq, col_fc = st.columns(2)
                        elif has_mcq:
                            col_mcq = st.container()
                            col_fc = None
                        else:
                            col_mcq = None
                            col_fc = st.container()
                        
                        # Button xem MCQ
                        if has_mcq:
                            with (col_mcq if col_mcq else st):
                                st.info(f"� {len(item['mcq'])} câu hỏi Multiple Choice")
                                if st.button("👁️ Xem MCQ", key=f"view_mcq_{real_idx}", use_container_width=True, type="primary"):
                                    st.session_state.questions = item['mcq']
                                    st.session_state.user_answers = {}
                                    st.session_state.show_answers = False
                                    st.session_state.active_tab = "mc"
                                    st.rerun()
                        
                        # Button xem Flashcard
                        if has_flashcard:
                            with (col_fc if col_fc else st):
                                st.info(f"🃏 {len(item['flashcard'])} Flashcard")
                                if st.button("👁️ Xem Flashcard", key=f"view_fc_{real_idx}", use_container_width=True, type="primary"):
                                    st.session_state.flashcards = item['flashcard']
                                    st.session_state.current_flashcard = 0
                                    st.session_state.show_flashcard_answer = False
                                    st.session_state.active_tab = "fc"
                                    st.rerun()
                    else:
                        st.warning("⚠️ Không có dữ liệu MCQ hoặc Flashcard")

# ============ TAB MULTIPLE CHOICE ============
elif st.session_state.active_tab == "mc":
    if st.session_state.questions:
        st.success(f"✅ Có {len(st.session_state.questions)} câu hỏi!")
        for i, q in enumerate(st.session_state.questions, start=1):
            st.markdown(f"### ❓ Câu {i}: {q['question']}")
            selected = st.radio(
                "Chọn đáp án:",
                options=q["options"],
                key=f"q_{i}_{id(q)}",  # Thêm unique identifier
                index=None,
                label_visibility="collapsed"
            )
            if selected:
                st.session_state.user_answers[i] = selected

            if st.session_state.show_answers:
                if i in st.session_state.user_answers:
                    user_ans = st.session_state.user_answers[i]
                    correct_ans = q['correct']
                    if user_ans == correct_ans:
                        st.success(f"✅ Chính xác! Đáp án đúng: **{correct_ans}**")
                    else:
                        st.error(f"❌ Sai rồi! Bạn chọn: **{user_ans}**")
                        st.info(f"✅ Đáp án đúng: **{correct_ans}**")
                else:
                    st.warning(f"⚠️ Bạn chưa chọn đáp án! Đáp án đúng: **{q['correct']}**")
                if q.get("explanation"):
                    st.caption(f"🧠 Giải thích: {q['explanation']}")

            st.divider()

        col1, col2 = st.columns([1, 5])
        with col1:
            if st.button("📝 Chấm bài", type="primary", key="submit_answers"):
                st.session_state.show_answers = True
                st.rerun()
        with col2:
            if st.button("🔄 Làm lại", key="reset_answers"):
                st.session_state.user_answers = {}
                st.session_state.show_answers = False
                st.rerun()

        if st.session_state.show_answers:
            correct_count = sum(
                1 for idx, ans in st.session_state.user_answers.items()
                if ans == st.session_state.questions[idx - 1]['correct']
            )
            total = len(st.session_state.questions)
            score = (correct_count / total) * 100 if total > 0 else 0
            st.markdown(f"## 🎯 Kết quả: {correct_count}/{total} câu đúng ({score:.1f}%)")
    else:
        st.info("💡 Chưa có câu hỏi. Vui lòng vào tab 'Chat & Generate' để tạo câu hỏi!")

# ============ TAB FLASHCARD ============
elif st.session_state.active_tab == "fc":
    if st.session_state.flashcards:
        total_cards = len(st.session_state.flashcards)
        current_idx = st.session_state.current_flashcard

        st.markdown(
            """
            <style>
            .fc-container {
                display: flex;
                justify-content: center;
                align-items: center;
                margin: 20px auto;
                max-width: 900px;
            }
            .fc-card {
                width: 100%;
                max-width: 700px;
                perspective: 1600px;
            }
            .fc-card-inner {
                position: relative;
                width: 100%;
                min-height: 400px;
                height: auto;
                border-radius: 20px;
                transition: transform 0.6s ease;
                transform-style: preserve-3d;
                box-shadow: 0 12px 32px rgba(15, 23, 42, 0.25);
            }
            .fc-card-inner.fc-flipped {
                transform: rotateY(180deg);
            }
            .fc-card-face {
                position: absolute;
                top: 0;
                left: 0;
                width: 100%;
                min-height: 400px;
                padding: 25px 30px;
                border-radius: 20px;
                display: flex;
                flex-direction: column;
                justify-content: center;
                gap: 12px;
                backface-visibility: hidden;
                box-sizing: border-box;
            }
            .fc-card-front {
                background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
                color: #fff;
            }
            .fc-card-back {
                background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
                color: #fff;
                transform: rotateY(180deg);
            }
            .fc-meta {
                font-size: 0.85rem;
                opacity: 0.85;
                text-align: center;
                word-wrap: break-word;
                overflow-wrap: break-word;
                margin-bottom: 5px;
            }
            .fc-question {
                font-size: 1.3rem;
                font-weight: 700;
                line-height: 1.3;
                text-align: center;
                margin: 5px 0;
                word-wrap: break-word;
                overflow-wrap: break-word;
                max-width: 100%;
            }
            .fc-options {
                display: flex;
                flex-direction: column;
                gap: 8px;
                margin-top: 8px;
                max-width: 100%;
            }
            .fc-option {
                background: rgba(255, 255, 255, 0.18);
                border: 1px solid rgba(255, 255, 255, 0.3);
                border-radius: 10px;
                padding: 8px 12px;
                font-size: 0.95rem;
                font-weight: 500;
                word-wrap: break-word;
                overflow-wrap: break-word;
                max-width: 100%;
                box-sizing: border-box;
            }
            .fc-hint {
                font-size: 0.85rem;
                opacity: 0.75;
                text-align: center;
                margin-top: 8px;
                word-wrap: break-word;
                overflow-wrap: break-word;
            }
            .fc-answer-title {
                font-weight: 700;
                font-size: 1.2rem;
                color: #fff;
                text-align: center;
                word-wrap: break-word;
                overflow-wrap: break-word;
            }
            .fc-answer-text {
                font-size: 1.05rem;
                line-height: 1.5;
                font-weight: 600;
                text-align: center;
                word-wrap: break-word;
                overflow-wrap: break-word;
                max-width: 100%;
            }
            .fc-explanation {
                font-size: 0.85rem;
                padding-top: 10px;
                border-top: 1px solid rgba(255, 255, 255, 0.3);
                margin-top: 8px;
                word-wrap: break-word;
                overflow-wrap: break-word;
                max-width: 100%;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        st.success(f"✅ Có {total_cards} flashcard!")
        progress_value = (current_idx + 1) / total_cards
        st.progress(progress_value)
        st.caption(f"📚 Flashcard {current_idx + 1}/{total_cards}")

        card = st.session_state.flashcards[current_idx]
        question_text = html.escape(str(card.get("question", ""))).replace("\n", "<br>")
        options_html = "".join(
            '<div class="fc-option">' + html.escape(str(opt)).replace("\n", "<br>") + "</div>"
            for opt in card.get("options", [])
        ) or '<div class="fc-option">Không có lựa chọn</div>'
        correct_text = html.escape(str(card.get("correct", "—"))).replace("\n", "<br>")
        explanation_raw = str(card.get("explanation", "") or "")
        explanation_text = html.escape(explanation_raw).replace("\n", "<br>")
        explanation_html = f'<div class="fc-explanation">💡 <b>Giải thích:</b> {explanation_text}</div>' if explanation_text else ""

        card_inner_class = "fc-card-inner fc-flipped" if st.session_state.show_flashcard_answer else "fc-card-inner"
        card_html = f'''
        <div class="fc-container">
            <div class="fc-card">
                <div class="{card_inner_class}">
                    <div class="fc-card-face fc-card-front">
                        <div class="fc-meta">🃏 Flashcard {current_idx + 1}/{total_cards}</div>
                        <div class="fc-question">{question_text}</div>
                        <div class="fc-options">{options_html}</div>
                        <div class="fc-hint">Bấm "🔁 Lật thẻ" để xem đáp án đúng.</div>
                    </div>
                    <div class="fc-card-face fc-card-back">
                        <div class="fc-meta">🃏 Flashcard {current_idx + 1}/{total_cards}</div>
                        <div class="fc-answer-title">✅ Đáp án đúng</div>
                        <div class="fc-answer-text">{correct_text}</div>
                        {explanation_html}
                    </div>
                </div>
            </div>
        </div>
        '''
        st.markdown(card_html, unsafe_allow_html=True)
        st.write("")

        cols = st.columns([1, 1, 1, 1])
        with cols[0]:
            if st.button("⬅️ Trước", disabled=(current_idx == 0), use_container_width=True, key="prev_card"):
                st.session_state.current_flashcard -= 1
                st.session_state.show_flashcard_answer = False
                st.rerun()

        with cols[1]:
            if st.button("🔁 Lật thẻ", key=f"toggle_ans_{current_idx}", use_container_width=True, type="primary"):
                st.session_state.show_flashcard_answer = not st.session_state.show_flashcard_answer
                st.rerun()

        with cols[2]:
            if st.button("Sau ➡️", disabled=(current_idx >= total_cards - 1), use_container_width=True, key="next_card"):
                st.session_state.current_flashcard += 1
                st.session_state.show_flashcard_answer = False
                st.rerun()

        with cols[3]:
            if st.button("🔀 Shuffle", key="shuffle_btn", use_container_width=True):
                random.shuffle(st.session_state.flashcards)
                st.session_state.current_flashcard = 0
                st.session_state.show_flashcard_answer = False
                st.rerun()
    else:
        st.info("💡 Chưa có flashcard. Vui lòng vào tab 'Chat & Generate' để tạo flashcard!")