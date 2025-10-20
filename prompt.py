from langchain_core.prompts import PromptTemplate

multiple_choice_prompt = PromptTemplate.from_template("""
Bạn là một giáo viên tạo câu hỏi trắc nghiệm từ tài liệu học tập.

Dưới đây là nội dung tài liệu:

{text}

Hãy tạo CHÍNH XÁC {num_questions} câu hỏi trắc nghiệm từ nội dung trên.

YÊU CẦU QUAN TRỌNG:
- Trả về ĐÚNG định dạng JSON array
- Mỗi câu hỏi phải dựa trên nội dung tài liệu
- Đáp án phải chính xác theo tài liệu

Format JSON:
[
  {{
    "question": "Câu hỏi chi tiết dựa trên tài liệu?",
    "options": ["A. Đáp án 1", "B. Đáp án 2", "C. Đáp án 3", "D. Đáp án 4"],
    "correct": "A. Đáp án 1",
    "explanation": "Giải thích dựa trên tài liệu"
  }}
]

CHỈ trả về JSON array, KHÔNG thêm text giải thích nào khác.
""")

flashcard_prompt = PromptTemplate.from_template("""
Bạn là một giáo viên tạo flashcard học tập từ tài liệu.

Dưới đây là nội dung tài liệu:

{text}

Hãy tạo CHÍNH XÁC {num_flashcards} flashcard từ nội dung trên.

YÊU CẦU:
- Mỗi flashcard gồm câu hỏi ngắn gọn và 4 lựa chọn A, B, C, D
- Chỉ một đáp án đúng, ghi rõ theo định dạng "A. ..."
- Cung cấp giải thích súc tích dựa trên tài liệu
- Trả về đúng định dạng JSON array

Format JSON:
[
  {{
    "question": "Câu hỏi ngắn gọn?",
    "options": ["A. Lựa chọn 1", "B. Lựa chọn 2", "C. Lựa chọn 3", "D. Lựa chọn 4"],
    "correct": "A. Lựa chọn 1",
    "explanation": "Giải thích dựa trên tài liệu"
  }}
]

CHỈ trả về JSON array, KHÔNG thêm text giải thích nào khác.
""")