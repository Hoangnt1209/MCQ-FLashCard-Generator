# app.py
import streamlit as st
import os, json, re, html, random
import chromadb
from ingest import ingest_file
from vectorstore import load_vectorstore
from prompt import multiple_choice_prompt, flashcard_prompt
from llm import llm_model

st.set_page_config(page_title="AI Flashcard Generator", page_icon="🧠", layout="wide")
st.title("🧠 Flashcard / Multiple Choice Generator")

DATA_DIR = "data/vectordb"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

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
    st.session_state.active_tab = "mc"

# --- Upload file ---
st.sidebar.header("📤 Upload tài liệu")
uploaded_file = st.sidebar.file_uploader("Chọn file PDF, DOCX, TXT", type=["pdf", "docx", "txt"])
if uploaded_file:
    file_path = os.path.join(UPLOAD_DIR, uploaded_file.name)
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    if st.sidebar.button("Ingest vào VectorDB"):
        collection_name = ingest_file(file_path)
        st.sidebar.success(f"✅ Đã lưu vào collection: **{collection_name}**")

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

# --- Cấu hình số lượng ---
st.sidebar.header("⚙️ Cấu hình")
num_questions = st.sidebar.number_input(
    "📝 Số lượng Multiple Choice",
    min_value=0,
    max_value=20,
    value=5,
    help="Số câu hỏi trắc nghiệm muốn tạo"
)
num_flashcards = st.sidebar.number_input(
    "🃏 Số lượng Flashcard",
    min_value=0,
    max_value=20,
    value=5,
    help="Số flashcard muốn tạo"
)
generate_btn = st.sidebar.button("🚀 Tạo cả hai", type="primary")

def clean_json_string(json_str: str) -> str:
    return re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', json_str)

# --- Sinh câu hỏi/flashcard ---
if generate_btn and selected_collections:
    if num_questions == 0 and num_flashcards == 0:
        st.error("❌ Vui lòng chọn ít nhất 1 Multiple Choice hoặc 1 Flashcard!")
    else:
        try:
            all_docs = []
            for collection_name in selected_collections:
                vectordb = load_vectorstore(collection_name=collection_name, persist_dir=DATA_DIR)
                collection_data = vectordb.get()
                total_docs = len(collection_data['ids'])
                st.info(f"📚 Collection '{collection_name}' có {total_docs} documents")
                if total_docs > 0:
                    retriever = vectordb.as_retriever(search_kwargs={"k": min(10, total_docs)})
                    docs = retriever.invoke("Các khái niệm, định nghĩa, đặc điểm, phân loại và nội dung chính")
                    all_docs.extend(docs)

            if not all_docs:
                st.error("❌ Không retrieve được documents từ các collection!")
            else:
                context = "\n\n".join([d.page_content for d in all_docs])
                llm = llm_model

                if num_questions > 0:
                    prompt_mc = multiple_choice_prompt.format(text=context, num_questions=num_questions)
                    with st.spinner(f"🤖 Đang sinh {num_questions} Multiple Choice..."):
                        response_mc = llm.invoke(prompt_mc)
                    try:
                        content_mc = clean_json_string(response_mc.content.strip())
                        start_idx = content_mc.find('[')
                        end_idx = content_mc.rfind(']') + 1
                        if start_idx != -1 and end_idx > start_idx:
                            data_mc = json.loads(content_mc[start_idx:end_idx], strict=False)
                            if isinstance(data_mc, list) and len(data_mc) > 0:
                                st.session_state.questions = data_mc
                                st.session_state.user_answers = {}
                                st.session_state.show_answers = False
                        else:
                            st.error("❌ Không tìm thấy JSON array trong response Multiple Choice!")
                    except json.JSONDecodeError as e:
                        st.error(f"❌ Lỗi parse JSON Multiple Choice: {str(e)}")
                        st.error("📄 Nội dung gây lỗi:")
                        st.code(content_mc, language="text")
                    except Exception as e:
                        st.error(f"❌ Lỗi Multiple Choice: {str(e)}")

                if num_flashcards > 0:
                    prompt_fc = flashcard_prompt.format(text=context, num_flashcards=num_flashcards)
                    with st.spinner(f"🤖 Đang sinh {num_flashcards} Flashcard..."):
                        response_fc = llm.invoke(prompt_fc)
                    try:
                        content_fc = clean_json_string(response_fc.content.strip())
                        start_idx = content_fc.find('[')
                        end_idx = content_fc.rfind(']') + 1
                        if start_idx != -1 and end_idx > start_idx:
                            data_fc = json.loads(content_fc[start_idx:end_idx], strict=False)
                            if isinstance(data_fc, list) and len(data_fc) > 0:
                                st.session_state.flashcards = data_fc
                                st.session_state.current_flashcard = 0
                                st.session_state.show_flashcard_answer = False
                        else:
                            st.error("❌ Không tìm thấy JSON array trong response Flashcard!")
                    except json.JSONDecodeError as e:
                        st.error(f"❌ Lỗi parse JSON Flashcard: {str(e)}")
                        st.error("📄 Nội dung gây lỗi:")
                        st.code(content_fc, language="text")
                    except Exception as e:
                        st.error(f"❌ Lỗi Flashcard: {str(e)}")
        except Exception as e:
            st.error(f"❌ Lỗi: {str(e)}")

# --- Chuyển tab ---
tab_labels = {"mc": "📝 Multiple Choice", "fc": "🃏 Flashcard"}
default_index = 0 if st.session_state.active_tab == "mc" else 1
selected_label = st.radio(
    "Chế độ hiển thị",
    list(tab_labels.values()),
    index=default_index,
    horizontal=True,
    label_visibility="collapsed"
)
st.session_state.active_tab = "mc" if selected_label == tab_labels["mc"] else "fc"

# ============ TAB MULTIPLE CHOICE ============
if st.session_state.active_tab == "mc":
    if st.session_state.questions:
        st.success(f"✅ Sinh được {len(st.session_state.questions)} câu hỏi!")
        for i, q in enumerate(st.session_state.questions, start=1):
            st.markdown(f"### ❓ Câu {i}: {q['question']}")
            selected = st.radio(
                "Chọn đáp án:",
                options=q["options"],
                key=f"q_{i}",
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
            if st.button("📝 Chấm bài", type="primary"):
                st.session_state.show_answers = True
                st.session_state.active_tab = "mc"
                st.rerun()
        with col2:
            if st.button("🔄 Làm lại"):
                st.session_state.user_answers = {}
                st.session_state.show_answers = False
                st.session_state.active_tab = "mc"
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
        st.info("💡 Chưa có câu hỏi. Vui lòng chọn collection và bấm 'Tạo cả hai'")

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
                margin: 20px 0;
            }
            .fc-card {
                width: 700px;
                max-width: 90vw;
                perspective: 1600px;
            }
            .fc-card-inner {
                position: relative;
                width: 100%;
                min-height: 340px;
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
                inset: 0;
                padding: 36px;
                border-radius: 20px;
                display: flex;
                flex-direction: column;
                justify-content: center;
                gap: 18px;
                backface-visibility: hidden;
            }
            .fc-card-front {
                background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
                color: #fff;
            }
            .fc-card-back {
                background: linear-gradient(135deg, #f8fafc 0%, #e0f2fe 100%);
                color: #0f172a;
                transform: rotateY(180deg);
            }
            .fc-meta {
                font-size: 0.95rem;
                opacity: 0.85;
            }
            .fc-question {
                font-size: 1.85rem;
                font-weight: 700;
                line-height: 1.4;
            }
            .fc-options {
                display: flex;
                flex-direction: column;
                gap: 12px;
                margin-top: 8px;
            }
            .fc-option {
                background: rgba(255, 255, 255, 0.18);
                border: 1px solid rgba(255, 255, 255, 0.3);
                border-radius: 14px;
                padding: 12px 16px;
                font-size: 1.15rem;
                font-weight: 500;
            }
            .fc-hint {
                font-size: 1rem;
                opacity: 0.75;
            }
            .fc-answer-title {
                font-weight: 700;
                font-size: 1.35rem;
                color: #2563eb;
            }
            .fc-answer-text {
                font-size: 1.2rem;
                line-height: 1.6;
                font-weight: 600;
            }
            .fc-explanation {
                font-size: 1rem;
                padding-top: 14px;
                border-top: 1px solid rgba(15, 23, 42, 0.12);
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
            if st.button("⬅️ Trước", disabled=(current_idx == 0), use_container_width=True):
                st.session_state.current_flashcard -= 1
                st.session_state.show_flashcard_answer = False
                st.session_state.active_tab = "fc"
                st.rerun()

        with cols[1]:
            if st.button("🔁 Lật thẻ", key=f"toggle_ans_{current_idx}", use_container_width=True, type="primary"):
                st.session_state.show_flashcard_answer = not st.session_state.show_flashcard_answer
                st.session_state.active_tab = "fc"
                st.rerun()

        with cols[2]:
            if st.button("Sau ➡️", disabled=(current_idx >= total_cards - 1), use_container_width=True):
                st.session_state.current_flashcard += 1
                st.session_state.show_flashcard_answer = False
                st.session_state.active_tab = "fc"
                st.rerun()

        with cols[3]:
            if st.button("🔀 Shuffle", key="shuffle_btn", use_container_width=True):
                random.shuffle(st.session_state.flashcards)
                st.session_state.current_flashcard = 0
                st.session_state.show_flashcard_answer = False
                st.session_state.active_tab = "fc"
                st.rerun()
    else:
        st.info("💡 Chưa có flashcard. Vui lòng chọn collection và bấm 'Tạo cả hai'")