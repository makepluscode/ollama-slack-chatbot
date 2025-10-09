"""Slack message event handlers."""


from slack_bolt import App, Say
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from src.chains.ollama_chain import OllamaChain, OllamaConnectionError
from src.config import settings
from src.utils.logger import get_logger, log_with_context, mask_sensitive_data
from src.utils.metrics import format_performance_metrics

logger = get_logger(__name__)


class MessageHandler:
    """Handler for Slack message events."""

    def __init__(self, ollama_chain: OllamaChain):
        """Initialize message handler.

        Args:
            ollama_chain: Initialized OllamaChain instance.
        """
        self.ollama_chain = ollama_chain
        self.monitored_channels = settings.get_monitored_channels()

        logger.info(f"MessageHandler initialized for channels: {self.monitored_channels}")

    def register(self, app: App) -> None:
        """Register message event handlers with Slack app.

        Args:
            app: Slack Bolt application instance.
        """

        @app.event("message")
        def handle_message(event: dict, say: Say, client: WebClient) -> None:
            """Handle incoming Slack messages.

            Args:
                event: Slack message event data.
                say: Function to send messages to the channel.
                client: Slack WebClient for API calls.
            """
            # Ignore bot messages (prevent infinite loops)
            if event.get("bot_id") or event.get("subtype") == "bot_message":
                return

            # Ignore message edits and deletions
            if event.get("subtype") in ("message_changed", "message_deleted"):
                return

            # Check if message is in monitored channels
            channel = event.get("channel")
            if channel not in self.monitored_channels:
                return

            # Get message text
            text = event.get("text", "").strip()
            if not text:
                logger.debug("Empty message received, skipping")
                return

            # Get user ID for logging
            user_id = event.get("user", "unknown")

            log_with_context(
                logger,
                20,  # INFO
                "Message received",
                channel=channel,
                user=user_id,
                text_preview=mask_sensitive_data(text[:50]),
            )

            try:
                # Send "thinking" message
                thinking_response = client.chat_postMessage(channel=channel, text="🤔 생각 중...")
                thinking_ts = thinking_response["ts"]

                # Generate response using Ollama chain
                response_text, metadata = self.ollama_chain.invoke(text)

                # Format performance metrics
                metrics_text = format_performance_metrics(metadata)

                # Combine response with metrics
                full_response = response_text + metrics_text

                # Update "thinking" message with actual response
                client.chat_update(channel=channel, ts=thinking_ts, text=full_response)

                log_with_context(
                    logger,
                    20,  # INFO
                    "Response sent successfully",
                    channel=channel,
                    user=user_id,
                    response_length=len(response_text),
                    total_time=metadata.get("total_duration", 0) / 1e9,
                )

            except OllamaConnectionError as e:
                logger.error(f"Ollama connection error: {e}")
                self._send_error_message(
                    client,
                    channel,
                    "❌ Ollama 서버에 연결할 수 없습니다. "
                    "서버 상태를 확인하고 다시 시도해주세요.",
                )

            except TimeoutError as e:
                logger.error(f"Ollama timeout error: {e}")
                self._send_error_message(
                    client,
                    channel,
                    f"⏱️ 응답 시간이 초과되었습니다 ({settings.ollama_timeout}초). "
                    "질문을 더 간단하게 하거나 나중에 다시 시도해주세요.",
                )

            except SlackApiError as e:
                logger.error(f"Slack API error: {e}")
                # Don't send error message to avoid potential loop
                # Just log the error

            except Exception as e:
                logger.exception(f"Unexpected error processing message: {e}")
                self._send_error_message(
                    client,
                    channel,
                    "❌ 예상치 못한 오류가 발생했습니다. 나중에 다시 시도해주세요.",
                )

    def _send_error_message(self, client: WebClient, channel: str, message: str) -> None:
        """Send an error message to the channel.

        Args:
            client: Slack WebClient.
            channel: Channel ID to send message to.
            message: Error message to send.
        """
        try:
            client.chat_postMessage(channel=channel, text=message)
        except SlackApiError as e:
            logger.error(f"Failed to send error message: {e}")
