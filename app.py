import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel
import json

# Page configuration
st.set_page_config(page_title="Math Quiz Generator", page_icon="📐", layout="centered")
st.title("📐 Math PDF Quiz Generator")

# Pydantic schema: explanation comes BEFORE options so the model solves the math first!
class Question(BaseModel):
    question: str
    explanation: str
    options: list[str]
    correct_answer: str

class Quiz(BaseModel):
    questions: list[Question]

# Sidebar settings
with st.sidebar:
    st.header("⚙️ Settings")
    api_key = st.text_input("Enter Gemini API Key:", type="password")
    language = st.selectbox("Quiz Language:", ["English", "Azerbaijani"])
    st.info("You can get a free API key at aistudio.google.com.")

# Session state variables
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False

# Multiple PDF Upload
uploaded_files = st.file_uploader(
    "Upload your math notes, exercise sheets, or past exams (PDF)", 
    type=["pdf"], 
    accept_multiple_files=True
)

if uploaded_files and api_key:
    if st.button("🚀 Generate 10-Question Quiz"):
        with st.spinner("Solving and verifying math problems..."):
            try:
                client = genai.Client(api_key=api_key)
                
                contents_list = []
                for pdf_file in uploaded_files:
                    pdf_bytes = pdf_file.read()
                    contents_list.append(
                        types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
                    )
                
                prompt = f"""
                You are a strict university-level mathematics professor. Based on the rules, theorems, and exercises 
                in ALL the uploaded PDF files, create a 10-question multiple-choice quiz (4 options: A, B, C, D).
                
                CRITICAL MATH ACCURACY RULES:
                1. For EVERY question, you MUST first compute the complete step-by-step mathematical solution in the 'explanation' field and double-check all arithmetic, signs, dot/cross products, and square roots.
                2. Only AFTER finding the exact verified result in 'explanation', write the 4 'options' ("A) ...", "B) ...", "C) ...", "D) ...") and ensure that exact verified result is one of the options.
                3. Do NOT guess or approximate numbers; keep exact fractions and radicals (e.g., $\\sqrt{{\\frac{{374}}{{35}}}}$).
                4. Combine concepts from the lecture notes and match the problem style of the exercise sheets.
                5. All text must be written in {language}.
                6. Write all mathematical formulas in clean LaTeX format (e.g., $x^2 + y^2 = r^2$).
                7. 'correct_answer' must match the exact string of the right option from 'options'.
                """
                
                contents_list.append(prompt)

                # Əvvəlcə güclü modeli yoxlayır, əgər açarda aktiv deyilsə ehtiyat modelə keçir
                try:
                    response = client.models.generate_content(
                        model="gemini-3-flash-preview",
                        contents=contents_list,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=Quiz,
                            temperature=0.2
                        )
                    )
                except Exception:
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=contents_list,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=Quiz,
                            temperature=0.2
                        )
                    )
                
                st.session_state.quiz_data = json.loads(response.text)["questions"]
                st.session_state.submitted = False
                st.rerun()
                
            except Exception as e:
                st.error(f"An error occurred: {e}")

elif uploaded_files and not api_key:
    st.warning("⚠️ Please enter your Gemini API Key in the sidebar on the left.")

# Display the Quiz
if st.session_state.quiz_data:
    st.divider()
    questions = st.session_state.quiz_data
    user_answers = {}

    with st.form("quiz_form"):
        for idx, q in enumerate(questions):
            st.markdown(f"**Question {idx + 1}:** {q['question']}")
            user_answers[idx] = st.radio(
                f"Select your answer (Question {idx + 1}):",
                q["options"],
                key=f"q_{idx}",
                index=None,
                label_visibility="collapsed"
            )
            st.write("")
        
        submit_btn = st.form_submit_button("✅ Submit Quiz & View Results")
        if submit_btn:
            st.session_state.submitted = True

    # Calculate results and explain mistakes
    if st.session_state.submitted:
        st.divider()
        correct_count = 0
        wrong_questions = []

        for idx, q in enumerate(questions):
            selected = user_answers[idx]
            if selected == q["correct_answer"]:
                correct_count += 1
            else:
                wrong_questions.append((idx + 1, q, selected))

        wrong_count = len(questions) - correct_count
        
        col1, col2 = st.columns(2)
        col1.success(f"✅ Correct Answers: {correct_count} / {len(questions)}")
        col2.error(f"❌ Wrong / Unanswered: {wrong_count} / {len(questions)}")

        if wrong_questions:
            st.subheader("📝 Explanations for Your Mistakes:")
            for q_num, q, selected in wrong_questions:
                with st.expander(f"Question {q_num} — View Solution", expanded=True):
                    st.markdown(f"**Question:** {q['question']}")
                    st.markdown(f"**Your Answer:** `{selected if selected else 'Unanswered'}`")
                    st.markdown(f"**Correct Answer:** `{q['correct_answer']}`")
                    st.info(f"**Step-by-Step Solution:**\n\n{q['explanation']}")
        else:
            st.balloons()
            st.success("Perfect! You answered all questions correctly! 🎉")