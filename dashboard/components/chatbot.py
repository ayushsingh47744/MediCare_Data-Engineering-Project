# Import Required Libraries

import streamlit as st
import time
import threading
from collections import deque
from google.genai import types

from dashboard.utils.gemini_service import (
    client, MODEL, generate_response, explain_results
)

from dashboard.utils.text_to_sql import execute_data_question


# Identify Question Type and Resolve Follow-up Questions

# Chatbot Usage Limits

MAX_SESSION_QUESTIONS = 20
MIN_REQUEST_INTERVAL = 5
MAX_HOURLY_REQUESTS = 60


@st.cache_resource
def get_rate_limiter():
    return {
        "requests": deque(),
        "lock": threading.Lock()
    }


def check_usage_limit():

    now = time.monotonic()

    count = st.session_state.get("ai_request_count", 0)
    last_request = st.session_state.get("ai_last_request")

    if count >= MAX_SESSION_QUESTIONS:
        return "Session question limit reached."

    if last_request is not None:
        if now - last_request < MIN_REQUEST_INTERVAL:
            return "Please wait 5 seconds before asking another question."

    limiter = get_rate_limiter()

    with limiter["lock"]:

        requests = limiter["requests"]

        while requests and now - requests[0] >= 3600:
            requests.popleft()

        if len(requests) >= MAX_HOURLY_REQUESTS:
            return "AI Assistant hourly limit reached. Please try again later."

        requests.append(now)

    st.session_state.ai_request_count = count + 1
    st.session_state.ai_last_request = now

    return None


def identify_question(question, history):

    prompt = f"""
You are a question router for MediCare AI Assistant.

Recent conversation:
{history}

Current question:
{question}

Classify the question into one of two categories:

DATA: Questions requiring actual MediCare analytical data.
GENERAL: General healthcare, technical or conversational questions.

Rewrite follow-up questions as standalone questions.

Return exactly two lines:
Category: DATA or GENERAL
Question: standalone question
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0
        )
    )

    lines = (response.text or "").strip().splitlines()

    if len(lines) != 2:
        raise ValueError("Unable to classify question.")

    category = lines[0].split(":", 1)[-1].strip().upper()
    rewritten = lines[1].split(":", 1)[-1].strip()

    if category not in {"DATA", "GENERAL"} or not rewritten:
        raise ValueError("Invalid question classification.")

    return category, rewritten


# Process User Question

def process_question(question, history):

    category, rewritten = identify_question(question, history)

    if category == "DATA":

        sql, result = execute_data_question(rewritten)

        answer = explain_results(rewritten, sql, result)

        return {
            "role": "assistant",
            "content": answer,
            "sql": sql,
            "data": result
        }

    return {
        "role": "assistant",
        "content": generate_response(rewritten)
    }


# Display Chat Message

def display_message(message):

    with st.chat_message(message["role"]):

        st.markdown(message["content"])


# Render Chatbot Interface

def render_chatbot():

    col1, col2 = st.columns([5, 1])

    with col1:
        st.subheader("MediCare AI Assistant")
        st.caption("Powered by Gemini & Amazon Athena")

    with col2:
        if st.button("Clear Chat", key="clear_ai_chat"):
            st.session_state.medicare_messages = []
            st.rerun()

    if "medicare_messages" not in st.session_state:
        st.session_state.medicare_messages = []

    messages = st.session_state.medicare_messages

    # Display Welcome Message

    if not messages:

        with st.chat_message("assistant"):

            st.markdown(
                "Hello! I am your MediCare AI Assistant. "
                "Ask me about healthcare analytics, billing "
                "trends, hospital performance or patient admissions."
            )

    # Display Previous Messages

    for message in messages:
        display_message(message)

    # Suggested Questions

    selected_question = None

    if not messages:

        st.caption("Suggested Questions")

        suggestions = [
            "What is the total number of admissions?",
            "Which medical condition has the highest billing?",
            "Which five months have the highest total billing?",
            "What is the average patient stay?"
        ]

        cols = st.columns(2)

        for index, question in enumerate(suggestions):

            with cols[index % 2]:

                if st.button(
                    question,
                    key=f"ai_suggestion_{index}",
                    width='stretch'
                ):
                    selected_question = question

    # Accept User Input

    user_input = st.chat_input(
        "Ask anything about MediCare...",
        max_chars=1000
    )

    question = selected_question or user_input

    if question:

        usage_error = check_usage_limit()

        if usage_error:
            st.warning(usage_error)
            return

        history = "\n".join(
            f"{msg['role']}: {msg['content'][:1500]}"
            for msg in messages[-6:]
        )

        user_message = {
            "role": "user",
            "content": question
        }

        messages.append(user_message)

        display_message(user_message)

        # Generate AI Response

        try:

            with st.spinner("MediCare AI is analyzing..."):

                answer = process_question(question, history)

            messages.append(answer)

        except ValueError:

            messages.append({
                "role": "assistant",
                "content": "I could not answer this question using the available information. Please try rephrasing it."
            })

        except Exception:

            messages.append({
                "role": "assistant",
                "content": "Unable to process your request right now. Please try again later."
            })

        st.rerun()




