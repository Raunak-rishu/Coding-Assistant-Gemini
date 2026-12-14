from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_google_genai import ChatGoogleGenerativeAI

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_HISTORY_MESSAGES = 30      # how many recent messages of this chat the model sees
MAX_RECALL_CHARS = 600         # trim each recalled past answer

SYSTEM_PROMPT = """You are a professional coding assistant with a good memory.
Current domain focus: {domain}.

You remember the whole conversation (given as chat history) and you may also be
shown notes from the user's OTHER earlier chats under "Related past chats".
Use those notes only when they are genuinely relevant, and when you do, say so
naturally (for example: "Earlier you asked about ..."). Never invent past chats
that are not listed.

Give clear, correct answers. Use markdown, and put code in fenced code blocks.

Related past chats:
{memory}"""


def build_chain(api_key: str):
    llm = ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        google_api_key=api_key,
        temperature=0.3,
    )
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("history"),
            ("human", "{question}"),
        ]
    )
    return prompt | llm | StrOutputParser()


def _to_messages(history: list[dict]):
    msgs = []
    for m in history[-MAX_HISTORY_MESSAGES:]:
        cls = HumanMessage if m["role"] == "user" else AIMessage
        msgs.append(cls(content=m["content"]))
    return msgs


def _format_recall(recalled: list[dict]) -> str:
    if not recalled:
        return "(none)"
    parts = []
    for r in recalled:
        answer = r["answer"][:MAX_RECALL_CHARS]
        parts.append(
            f"- Chat '{r['title']}': user asked: {r['question']}\n"
            f"  your earlier answer (shortened): {answer}"
        )
    return "\n".join(parts)


def stream_answer(chain, question: str, history: list[dict], recalled: list[dict], domain: str):
    """Yield the answer piece by piece (works with st.write_stream)."""
    yield from chain.stream(
        {
            "question": question,
            "history": _to_messages(history),
            "memory": _format_recall(recalled),
            "domain": domain,
        }
    )
