"""
Chat Component for Streamlit UI
Streaming chat interface
"""

import streamlit as st
from typing import List, Dict, Any, Optional


def render_chat_history(messages: List[Dict[str, Any]]):
    """
    Render the chat message history.

    Args:
        messages: List of message dictionaries with 'role' and 'content'
    """
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")

        if role == "user":
            with st.chat_message("user", avatar="👤"):
                st.markdown(content)
        else:
            with st.chat_message("assistant", avatar="🛢️"):
                st.markdown(content)


def get_chat_input(prompt: str = "Ask about oil & gas production...") -> Optional[str]:
    """
    Get chat input from user.

    Args:
        prompt: Placeholder text for the input

    Returns:
        User input string or None
    """
    return st.chat_input(prompt)


def render_followup_questions(
    questions: List[str],
    on_click: callable
):
    """
    Render follow-up question suggestions as clickable buttons.

    Args:
        questions: List of follow-up question strings
        on_click: Callback function to handle question click
    """
    if not questions:
        return

    st.markdown("**Suggested follow-up questions:**")

    # Create columns for buttons
    cols = st.columns(len(questions)) if len(questions) <= 3 else st.columns(3)

    for i, question in enumerate(questions[:3]):
        col = cols[i] if i < len(cols) else st
        if col.button(f"💬 {question[:40]}{'...' if len(question) > 40 else ''}", key=f"followup_{i}"):
            on_click(question)


def render_typing_indicator():
    """Render a typing indicator while agent is processing"""
    return st.markdown("""
    <div class="typing-indicator">
        <span>🛢️ Analyzing...</span>
    </div>
    <style>
    .typing-indicator {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 12px;
        color: #888;
    }
    </style>
    """, unsafe_allow_html=True)


def stream_text(text: str, delay: float = 0.01):
    """
    Generator to stream text character by character.

    Args:
        text: Text to stream
        delay: Delay between characters

    Yields:
        Character string
    """
    for char in text:
        yield char
        import time
        time.sleep(delay)


def render_error(message: str):
    """
    Render an error message.

    Args:
        message: Error message to display
    """
    st.error(f"❌ Error: {message}")


def render_warning(message: str):
    """
    Render a warning message.

    Args:
        message: Warning message to display
    """
    st.warning(f"⚠️ {message}")


def render_success(message: str):
    """
    Render a success message.

    Args:
        message: Success message to display
    """
    st.success(f"✓ {message}")
