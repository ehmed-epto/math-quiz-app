import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel
import json
import re

# Page configuration
st.set_page_config(page_title="Math Quiz Generator", page_icon="📐", layout="centered")
st.title("📐 Math PDF Quiz Generator")

# Function to repair broken LaTeX escape characters and wrap bare LaTeX in options
def fix_latex(text: str) -> str:
    if not text:
        return text
    # Fix \f (form feed) -> \frac
    text = text.replace("\x0crac", "\\frac")
    text = re.sub(r'(?<!\\)\brac\{', r'\\frac{', text)
    # Fix \t (tab) -> \times, \tan, \theta, \text
    text = text.replace("\x09imes", "\\times")
    text = text.replace("\x09an", "\\tan")
    text = text.replace("\x09heta", "\\theta")
    text = text.replace("\x09ext", "\\text")
    # Fix \b (backspace) -> \beta, \binom
    text = text.replace("\x08eta", "\\beta")
    text = text.replace("\x08inom", "\\binom")
    # Fix broken \cdots
    text = text.replace("itsdots", "\\cdots")
    text = re.sub(r'(?<!\\)\bcdots\b', r'\\cdots', text)

    # Wrap bare LaTeX in options (e.g., "A) \frac{1}{3}" -> "A) $\frac{1}{3}$")
    match = re.match(r'^([A-D]\)\s*)(.+)$', text.strip())
    if match and '$' not in text:
        prefix, body = match.groups()
        if any(sym in body for sym in ['\\', '^', '_']):
            text = f"{prefix}${body}$"

    return text

# Pydantic schema: explanation comes BEFORE options so the model solves the math first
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
    try:
        secret_key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        secret_key = ""
    api_key = secret_key or st.text_input("Enter Gemini API Key:", type="password")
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
        with st.spinner("Analyzing concepts & generating brand-new exam problems..."):
            try:
                client = genai.Client(api_key=api_key)
                
                contents_list = []
                for pdf_file in uploaded_files:
                    pdf_bytes = pdf_file.read()
                    contents_list.append(
                        types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
                    )
                
                prompt = f"""
                You are a university-level mathematics professor writing a brand-new final exam. 
                Analyze the theorems, formulas, and problem types in the uploaded PDF files, then INVENT 10 completely original multiple-choice questions (4 options: A, B, C, D).
                
                STRICT ORIGINALITY & ANTI-COPYING RULES:
                1. NEVER copy-paste or reuse exact problems, equations, vectors, or coordinates from the uploaded PDFs.
                2. Use the uploaded exercises ONLY as inspiration for the topic scope, mathematical depth, and exam style, then create fresh problems with new numbers, new points, and slightly varied conditions.
                3. Ensure clean, realistic numbers so intermediate steps are manageable without a calculator, while keeping exact fractions and radicals in final answers.
                
                CRITICAL MATH, NOTATION & LATEX FORMATTING RULES:
                4. Follow the EXACT notation and indexing conventions used in the uploaded PDFs! Specifically, if sequences in the lecture notes start at index 0 ($a_0$, with general term $a_n = a_0 + nd$ or $a_n = a_0 r^n$, and the sum of the first $n$ terms ending at $a_{{n-1}}$), you MUST strictly use 0-based indexing ($a_0$) in your questions and solutions—NEVER default to 1-based indexing ($a_1$). When using 0-based indexing ($a_0$), refer to $a_k$ as 'the term $a_k$' (or 'the $(k+1)$-th term')—never call $a_{{40}}$ the '40th term'.
                5. For EVERY question, first compute the complete step-by-step mathematical solution in the 'explanation' field and double-check all arithmetic, signs, dot/cross products, and square roots.
                6. Only AFTER finding the exact verified result in 'explanation', write the 4 'options' ("A) ...", "B) ...", "C) ...", "D) ...") and ensure that exact verified result is one of the options.
                7. All text must be written in {language}.
                8. ALWAYS wrap ALL mathematical expressions—including inside 'options' (e.g., "A) $\\\\frac{{1}}{{3}}$", "D) $\\\\infty$", "C) $e^6$")—in single dollar signs $...$, and double-escape backslashes in LaTeX commands (e.g., \\\\frac{{a}}{{b}}, \\\\cdots, \\\\times, \\\\sqrt{{x}}, \\\\vec{{v}}) so they do not get corrupted into control characters.
                9. 'correct_answer' must match the exact string of the right option from 'options'.
                """
                
                contents_list.append(prompt)

                try:
                    response = client.models.generate_content(
                        model="gemini-3-flash-preview",
                        contents=contents_list,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=Quiz,
                            temperature=0.6
                        )
                    )
                except Exception:
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=contents_list,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=Quiz,
                            temperature=0.6
                        )
                    )
                
                raw_questions = json.loads(response.text)["questions"]
                
                # Clean LaTeX formatting across all fields
                cleaned_questions = []
                for q in raw_questions:
                    cleaned_questions.append({
                        "question": fix_latex(q["question"]),
                        "explanation": fix_latex(q["explanation"]),
                        "options": [fix_latex(opt) for opt in q["options"]],
                        "correct_answer": fix_latex(q["correct_answer"])
                    })
                
                st.session_state.quiz_data = cleaned_questions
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
