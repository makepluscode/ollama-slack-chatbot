"""LangChain-based Ollama conversation chain."""

import threading
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_ollama import ChatOllama
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.config import settings
from src.utils.logger import get_logger, log_with_context

logger = get_logger(__name__)


class OllamaConnectionError(Exception):
    """Raised when connection to Ollama server fails."""

    pass


class OllamaChain:
    """Thread-safe LangChain pipeline for Ollama LLM."""

    def __init__(self, model_name: Optional[str] = None):
        """Initialize Ollama chain with optional model override.

        Args:
            model_name: Ollama model name. If None, uses default from settings.
        """
        self._lock = threading.Lock()
        self.model_name = model_name or settings.ollama_model
        self.base_url = settings.ollama_host
        self.timeout = settings.ollama_timeout

        self.llm = self._create_llm()
        self.chain = self._create_chain()

        log_with_context(
            logger,
            20,  # INFO
            "Initialized OllamaChain",
            model=self.model_name,
            base_url=self.base_url,
        )

    def _create_llm(self) -> ChatOllama:
        """Create ChatOllama LLM instance.

        Returns:
            Configured ChatOllama instance.
        """
        return ChatOllama(
            model=self.model_name,
            base_url=self.base_url,
            temperature=0.7,
            timeout=self.timeout,
        )

    def _create_chain(self):
        """Create LCEL-based conversation chain.

        Returns:
            Configured LangChain runnable chain.
        """
        # System prompt for the AI assistant
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "당신은 친절하고 도움이 되는 AI 어시스턴트입니다. "
                    "사용자의 질문에 정확하고 명확하게 답변해주세요. "
                    "한국어로 답변하되, 필요시 영어나 다른 언어도 사용할 수 있습니다.",
                ),
                ("human", "{question}"),
            ]
        )

        # Create LCEL chain (without StrOutputParser to preserve metadata)
        chain = {"question": RunnablePassthrough()} | prompt | self.llm

        return chain

    @retry(
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        stop=stop_after_attempt(lambda: settings.ollama_max_retries),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def invoke(self, question: str) -> tuple[str, dict]:
        """Generate response for a question with retry logic.

        Args:
            question: User's question or message.

        Returns:
            Tuple of (response_text, metadata_dict).

        Raises:
            OllamaConnectionError: If unable to connect to Ollama server.
            TimeoutError: If request times out after retries.
        """
        if not question or not question.strip():
            logger.warning("Empty question received, skipping")
            return "질문을 입력해주세요.", {}

        try:
            log_with_context(
                logger,
                20,  # INFO
                "Processing question",
                question_length=len(question),
                model=self.model_name,
            )

            # Invoke chain and get AIMessage with metadata
            ai_message = self.chain.invoke(question)

            # Extract text content and metadata
            response_text = ai_message.content
            metadata = ai_message.response_metadata

            log_with_context(
                logger,
                20,  # INFO
                "Generated response",
                response_length=len(response_text),
                model=self.model_name,
                prompt_tokens=metadata.get("prompt_eval_count", 0),
                output_tokens=metadata.get("eval_count", 0),
                total_duration_sec=metadata.get("total_duration", 0) / 1e9,
            )

            return response_text, metadata

        except ConnectionError as e:
            logger.error(f"Ollama connection failed: {e}")
            raise OllamaConnectionError(
                "Ollama 서버에 연결할 수 없습니다. 서버 상태를 확인해주세요."
            ) from e

        except TimeoutError as e:
            logger.error(f"Ollama request timeout: {e}")
            raise TimeoutError(
                f"응답 시간이 초과되었습니다 ({self.timeout}초). 다시 시도해주세요."
            ) from e

        except Exception as e:
            logger.exception(f"Unexpected error during chain invocation: {e}")
            raise

    def update_model(self, model_name: str) -> None:
        """Update the Ollama model used by the chain (thread-safe).

        Args:
            model_name: New Ollama model name to use.
        """
        with self._lock:
            old_model = self.model_name
            self.model_name = model_name

            try:
                self.llm = self._create_llm()
                self.chain = self._create_chain()

                log_with_context(
                    logger,
                    20,  # INFO
                    "Model updated successfully",
                    old_model=old_model,
                    new_model=model_name,
                )

            except Exception as e:
                # Rollback on failure
                self.model_name = old_model
                self.llm = self._create_llm()
                self.chain = self._create_chain()

                logger.error(f"Failed to update model, rolled back to {old_model}: {e}")
                raise

    def get_current_model(self) -> str:
        """Get the currently active model name.

        Returns:
            Current Ollama model name.
        """
        return self.model_name

    def get_model_info(self) -> dict[str, str]:
        """Get information about the current model configuration.

        Returns:
            Dictionary with model configuration details.
        """
        return {
            "model": self.model_name,
            "base_url": self.base_url,
            "timeout": str(self.timeout),
        }
