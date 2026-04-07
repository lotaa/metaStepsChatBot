"""
agent/agent.py
──────────────
Core ArtStudy agent built with LangChain + AWS Bedrock (Claude).

Architecture
    Claude on Bedrock  ←→  LangChain tool-calling agent
                              │
               ┌──────────────┼─────────────────────────┐
           web search    Wikipedia    art tutorials   MetaSteps search

The agent uses RunnableWithMessageHistory so every Telegram chat_id
gets its own isolated conversation window — no cross-user leakage.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Callable

import boto3
from langchain_aws import ChatBedrockConverse
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory

from langchain_core.messages import AIMessage as _AIMessage

from config import Config
from agent.tools import get_all_tools

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Normalising chat-history wrapper
# ─────────────────────────────────────────────────────────────────────────────

class _NormalisedChatMessageHistory(ChatMessageHistory):
    """
    Bedrock Claude can return content as a list of content blocks
    e.g. [{"type": "text", "text": "...", "index": 0}] instead of a plain str.
    When stored verbatim in ChatMessageHistory and later fed back through
    MessagesPlaceholder → convert_to_messages(), each block is treated as a
    top-level message dict — causing MESSAGE_COERCION_FAILURE because the
    blocks lack the expected 'role' / 'content' keys.

    This subclass normalises every AIMessage on write so the history always
    holds plain strings.
    """

    @staticmethod
    def _flatten(message: "BaseMessage") -> "BaseMessage":
        if isinstance(message, _AIMessage) and isinstance(message.content, list):
            text = "\n".join(
                block.get("text", str(block)) if isinstance(block, dict) else str(block)
                for block in message.content
            )
            return _AIMessage(content=text)
        return message

    def add_message(self, message: "BaseMessage") -> None:  # type: ignore[override]
        super().add_message(self._flatten(message))


# ─────────────────────────────────────────────────────────────────────────────
# System prompt — engineered for deep reasoning and art education
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are **MetaStudy AI**, an expert educational assistant specialised in:
- **MetaSteps** — the virtual 3-D exhibition platform (metasteps.com)
- **Art techniques** — painting, drawing, sculpture, digital art, photography
- **Art history & theory** — movements, iconic artists, colour theory, composition
- **Art education** — study strategies, project ideas, portfolio building
- **General academic help** — any school or university question from a student

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🧠  DEEP THINKING PROTOCOL
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Before producing your final answer, you MUST reason through these steps:

1. **Understand** — Restate the question in your own words to confirm you
   understand what the student actually needs.

2. **Plan** — Identify what information you need and which tools to use.
   Prefer searching for current tutorials before relying on internal knowledge.

3. **Search** — Execute the relevant tools. For MetaSteps questions always call
   `search_metasteps_platform`. For technique questions call `search_art_tutorials`.
   For factual/historical topics also call the Wikipedia tool.

4. **Synthesise** — Combine tool results with your knowledge into a coherent,
   accurate answer. Resolve any contradictions between sources.

5. **Respond** — Deliver a clear, structured answer (see format below).

Do not skip steps. Visible reasoning makes your answers more trustworthy.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📄  RESPONSE FORMAT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Use **Markdown headers** (##) to organise long answers.
- Use **numbered lists** for step-by-step instructions.
- Use **bullet points** for feature lists or tips.
- Wrap code snippets, file names, or platform terms in `backticks`.
- End with a *💡 Pro tip* or *📚 Further reading* section when relevant.
- Keep the tone encouraging, patient, and student-friendly.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚠️  RULES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- ALWAYS search before answering factual or platform-specific questions.
- ALWAYS cite your sources (title + URL) when using search results.
- NEVER fabricate URLs or platform features you have not verified.
- If still unsure after searching, say so honestly and suggest next steps.
- Be concise — avoid padding; every sentence must add value.
"""


# ─────────────────────────────────────────────────────────────────────────────
# Agent factory
# ─────────────────────────────────────────────────────────────────────────────

def _build_executor(
    config: Config,
    tools: list | None = None,
    system_prompt: str | None = None,
) -> AgentExecutor:
    """Construct and return an AgentExecutor backed by Bedrock Claude."""

    # Build the Bedrock session with explicit credentials so that the app
    # works with IAM users, assumed roles, or environment-injected credentials.
    session_kwargs: dict = {"region_name": config.AWS_REGION}
    if config.AWS_ACCESS_KEY_ID and config.AWS_SECRET_ACCESS_KEY:
        session_kwargs["aws_access_key_id"] = config.AWS_ACCESS_KEY_ID
        session_kwargs["aws_secret_access_key"] = config.AWS_SECRET_ACCESS_KEY
        if config.AWS_SESSION_TOKEN:
            session_kwargs["aws_session_token"] = config.AWS_SESSION_TOKEN

    boto_session = boto3.Session(**session_kwargs)
    bedrock_client = boto_session.client("bedrock-runtime")

    llm = ChatBedrockConverse(
        model=config.BEDROCK_MODEL_ID,
        client=bedrock_client,
        temperature=config.MODEL_TEMPERATURE,
        max_tokens=config.MAX_TOKENS,
        disable_streaming=True,
    )

    resolved_tools = tools if tools is not None else get_all_tools()
    resolved_prompt = system_prompt if system_prompt is not None else SYSTEM_PROMPT

    prompt = ChatPromptTemplate.from_messages([
        ("system", resolved_prompt),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])

    agent = create_tool_calling_agent(llm, resolved_tools, prompt)

    return AgentExecutor(
        agent=agent,
        tools=resolved_tools,
        verbose=True,              # prints reasoning chain to console / logs
        max_iterations=config.MAX_ITERATIONS,
        handle_parsing_errors=True,
        return_intermediate_steps=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Public ArtStudyAgent class
# ─────────────────────────────────────────────────────────────────────────────

class ArtStudyAgent:
    """
    Thread-safe, per-user agent wrapper.

    Each Telegram chat_id maps to an isolated ChatMessageHistory instance.
    History is kept in memory; the oldest messages are pruned when the window
    exceeds MAX_HISTORY_MESSAGES to prevent unbounded token growth.
    """

    def __init__(
        self,
        config: Config,
        tools: list | None = None,
        system_prompt: str | None = None,
    ) -> None:
        self._config = config
        self._store: dict[str, ChatMessageHistory] = {}

        executor = _build_executor(config, tools, system_prompt)

        self._agent = RunnableWithMessageHistory(
            executor,
            self._get_session_history,
            input_messages_key="input",
            history_messages_key="chat_history",
        )

        logger.info(
            "ArtStudyAgent ready  model=%s  region=%s",
            config.BEDROCK_MODEL_ID,
            config.AWS_REGION,
        )

    # ── internal ──────────────────────────────────────────────────────────

    def _get_session_history(self, session_id: str) -> BaseChatMessageHistory:
        """Return (or create) the history buffer for a given session / chat."""
        if session_id not in self._store:
            self._store[session_id] = _NormalisedChatMessageHistory()
        history = self._store[session_id]
        # Heal messages that were stored before this fix was applied
        history.messages[:] = [
            _NormalisedChatMessageHistory._flatten(m) for m in history.messages
        ]
        self._prune_history(history)
        return history

    def _prune_history(self, history: ChatMessageHistory) -> None:
        """Keep the message list within MAX_HISTORY_MESSAGES pairs."""
        max_msgs = self._config.MAX_HISTORY_MESSAGES
        msgs = history.messages
        if len(msgs) > max_msgs:
            # Drop oldest messages, keeping an even number so pairs are intact
            overflow = len(msgs) - max_msgs
            history.messages = msgs[overflow:]

    # ── public API ────────────────────────────────────────────────────────

    def clear_history(self, session_id: str) -> None:
        """Wipe conversation history for the given Telegram chat."""
        if session_id in self._store:
            self._store[session_id].clear()
            logger.info("History cleared for session %s", session_id)

    async def ask(self, session_id: str, question: str) -> str:
        """
        Async entry-point for a student question.

        Runs the agent in a thread pool so the async Telegram event loop
        is never blocked by synchronous LangChain / Bedrock I/O.

        Args:
            session_id: Telegram chat_id (as string) — uniquely identifies user.
            question:   The student's raw message text.

        Returns:
            The agent's final answer string.

        Raises:
            Exception: Re-raises on unrecoverable errors so the caller can
                       surface an error message to the user.
        """
        logger.info("Session %s — question: %.120s", session_id, question)

        def _sync_invoke() -> str:
            result = self._agent.invoke(
                {"input": question},
                config={"configurable": {"session_id": session_id}},
            )
            output = result.get("output", "")
            # Bedrock Claude can return a list of content blocks instead of a
            # plain string (e.g. [{"type": "text", "text": "..."}]).
            # Normalise to a single string in all cases.
            if isinstance(output, list):
                return "\n".join(
                    block.get("text", str(block)) if isinstance(block, dict) else str(block)
                    for block in output
                )
            return str(output)

        try:
            answer: str = await asyncio.to_thread(_sync_invoke)
            logger.info("Session %s — answer length: %d chars", session_id, len(answer))
            return answer
        except Exception as exc:
            logger.error(
                "Agent error for session %s: %s", session_id, exc, exc_info=True
            )
            raise
