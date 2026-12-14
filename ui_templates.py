"""
ui_templates.py - all HTML snippets and CSS loading.
app.py never contains raw HTML; it just calls these functions.
"""
from html import escape
from pathlib import Path

CSS_PATH = Path(__file__).parent / "styles.css"


def load_css() -> str:
    return f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>"


def header_html(domain: str, total_chats: int) -> str:
    return f"""
    <div class="app-header">
        <h1>🧠 Coding Assistant</h1>
        <div class="subtitle">
            <span class="badge">Domain: {escape(domain)}</span>
            <span class="badge">Memory: saved on disk</span>
            <span class="badge">{total_chats} saved chat{'s' if total_chats != 1 else ''}</span>
        </div>
    </div>
    """


def empty_state_html(domain: str) -> str:
    return f"""
    <div class="empty-state">
        <h2>What do you want to learn today?</h2>
        <div>Ask anything about <b>{escape(domain)}</b> — I remember all your chats.</div>
    </div>
    """


def history_meta_html(text: str) -> str:
    return f"<div class='history-meta'>{escape(text)}</div>"


def footer_html() -> str:
    return "<div class='app-footer'>⚡ Powered by Gemini · LangChain · Streamlit</div>"
