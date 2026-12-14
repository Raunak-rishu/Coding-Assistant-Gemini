# 🧠 Coding Assistant

A ChatGPT/Claude-style coding assistant built with **Streamlit**, **LangChain** and **Google Gemini**. It remembers every conversation, keeps a searchable history, and can bring up relevant things you asked in earlier chats.

## Features

- **Persistent memory**: all chats and messages are saved to a local SQLite database, so history survives refreshes and restarts
- **Chat history sidebar**: open, search, rename and delete past chats, or clear everything
- **Cross-chat recall**: before answering, the assistant looks through your other chats for related questions and uses them as context
- **Full conversation context**: Gemini sees the whole current chat, not just the last message
- **Streaming answers** in a chat-style interface
- **Domain focus**: General, Python, DSA, Java, SQL, Cyber Security, Web Development, each with example questions

## Project structure

| File | Purpose |
|------|---------|
| `app.py` | Streamlit UI only |
| `memory.py` | SQLite storage and cross-chat recall |
| `llm_engine.py` | Gemini and LangChain logic |
| `ui_templates.py` | HTML snippets |
| `styles.css` | Styling |
| `domains.py` | Domains and example questions |
| `requirements.txt` | Python dependencies |

## Setup

1. **Clone the repo**
   ```bash
   git clone https://github.com/Arman-Raj-git/Coding-Assistant.git
   cd Coding-Assistant
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Add your Gemini API key.** Get one from [Google AI Studio](https://aistudio.google.com/apikey), then create a file named `.env` in the project folder:
   ```
   GOOGLE_API_KEY=your_key_here
   ```

4. **Run the app**
   ```bash
   streamlit run app.py
   ```
   It opens at http://localhost:8501.

## How the memory works

- Every chat is stored in `chat_history.db`, created automatically on first run.
- When you ask a question, `memory.py` extracts keywords and searches your other chats for related questions and their answers.
- Matches are passed to Gemini as "Related past chats", so it can say things like *"Earlier you asked about…"*.

Recall is keyword-based. A future upgrade could use embeddings and a vector store for semantic search.

## Notes

- `.env` and `chat_history.db` are in `.gitignore`. Never commit your API key.
- The default model is `gemini-2.5-flash`. Change `MODEL_NAME` in `llm_engine.py` to switch.

## Tech stack

Python · Streamlit · LangChain · Google Gemini · SQLite
