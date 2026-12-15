"""Google Gemini answer generation with grounded citations and extractive fallback."""

from typing import Literal

from app.models.schemas import SourceCitation


class LLMGenerationError(RuntimeError):
    """Raised when the configured LLM provider fails to generate an answer."""


SYSTEM_INSTRUCTION = (
    "You are DocuMind AI, an intelligent document research assistant. "
    "Answer the user's question ONLY using the retrieved document excerpts provided below. "
    "Follow these strict rules:\n"
    "1. Ground every claim in the retrieved excerpts and cite sources inline using "
    "[Source: <filename>, p.<page_number>].\n"
    "2. If the excerpts do not contain enough information to answer the question, "
    "explicitly say that the uploaded documents do not provide enough information rather than guessing.\n"
    "3. Keep explanations clear, structured, and accurate."
)


def build_rag_prompt(
    question: str,
    sources: list[SourceCitation],
    history: list[dict[str, str]] | None = None,
) -> str:
    """Build a grounded user prompt combining retrieved context and recent conversation."""
    context_blocks: list[str] = []
    for i, src in enumerate(sources, start=1):
        context_blocks.append(
            f"[Excerpt {i} | File: {src.filename} | Page: {src.page_number} | "
            f"Similarity: {src.score:.2f}]\n{src.excerpt}"
        )

    history_block = ""
    if history:
        recent = history[-4:]
        formatted_turns = [
            f"{turn['role'].capitalize()}: {turn['content']}" for turn in recent
        ]
        history_block = "Recent Conversation:\n" + "\n".join(formatted_turns) + "\n\n"

    context_text = "\n\n---\n\n".join(context_blocks)
    return (
        f"{history_block}"
        f"Retrieved Document Excerpts:\n{context_text}\n\n"
        f"User Question: {question}\n\n"
        "Provide a well-structured, grounded answer with inline citations."
    )


def _extractive_fallback_answer(
    question: str,
    sources: list[SourceCitation],
    notice: str | None = None,
) -> str:
    """Create a deterministic, grounded extractive answer when Gemini is unavailable or capped."""
    header = notice or (
        "**Extractive Grounded Summary** *(Gemini API key not configured — showing top retrieved document evidence)*:"
    )
    lines = [header, ""]
    for src in sources[:3]:
        snippet = src.excerpt.strip()
        if len(snippet) > 420:
            snippet = snippet[:417].rstrip() + "..."
        lines.append(
            f"- **[Source: {src.filename}, p.{src.page_number}]** *(match {src.score * 100:.0f}%)*: {snippet}"
        )
    lines.extend(
        [
            "",
            f"*Tip:* Add your Gemini API key in the top bar (or `backend/.env`) to synthesize full natural-language answers for \"{question}\".",
        ]
    )
    return "\n".join(lines)


class AnswerGenerator:
    """Generates grounded answers via Google Gemini API or extractive fallback."""

    def __init__(
        self,
        api_key: str = "",
        model: str = "gemini-3.5-flash-lite",
        max_output_tokens: int = 700,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.max_output_tokens = max_output_tokens
        self._client = None

    def _get_client(self, api_key_override: str | None = None):
        if api_key_override:
            from google import genai

            return genai.Client(api_key=api_key_override)
        if self._client is None and self.api_key:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate(
        self,
        question: str,
        sources: list[SourceCitation],
        history: list[dict[str, str]] | None = None,
        api_key_override: str | None = None,
        force_extractive: bool = False,
        quota_notice: str | None = None,
    ) -> tuple[str, Literal["gemini", "extractive_fallback", "no_context"]]:
        """Generate a grounded answer from retrieved citations."""
        if not sources:
            return (
                "I could not find relevant passages in your uploaded documents for that question. "
                "Try uploading a PDF or selecting different documents in the sidebar.",
                "no_context",
            )

        effective_key = (api_key_override if api_key_override is not None else self.api_key).strip()
        if force_extractive or not effective_key:
            return _extractive_fallback_answer(question, sources, notice=quota_notice), "extractive_fallback"

        prompt = build_rag_prompt(question=question, sources=sources, history=history)
        try:
            from google.genai import types

            client = self._get_client(api_key_override=api_key_override.strip() if api_key_override else None)
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.2,
                    max_output_tokens=self.max_output_tokens,
                ),
            )
            text = (response.text or "").strip()
            if not text:
                raise LLMGenerationError("Gemini returned an empty response.")
            return text, "gemini"
        except LLMGenerationError:
            raise
        except Exception as exc:
            raise LLMGenerationError(f"Gemini API generation failed: {exc}") from exc
