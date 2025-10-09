"""Slack slash command handlers."""

from typing import Any

import httpx
from slack_bolt import Ack, App
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from src.chains.ollama_chain import OllamaChain
from src.config import settings
from src.utils.logger import get_logger, log_with_context

logger = get_logger(__name__)


class CommandHandler:
    """Handler for Slack slash commands."""

    def __init__(self, ollama_chain: OllamaChain):
        """Initialize command handler.

        Args:
            ollama_chain: Initialized OllamaChain instance.
        """
        self.ollama_chain = ollama_chain
        logger.info("CommandHandler initialized")

    def register(self, app: App) -> None:
        """Register command handlers with Slack app.

        Args:
            app: Slack Bolt application instance.
        """

        @app.command("/model")
        def handle_model_command(ack: Ack, command: dict, client: WebClient) -> None:
            """Handle /model slash command to select Ollama model.

            Args:
                ack: Function to acknowledge the command.
                command: Slack command data.
                client: Slack WebClient for API calls.
            """
            ack()  # Acknowledge command immediately

            channel_id = command.get("channel_id")
            user_id = command.get("user_id")

            log_with_context(
                logger,
                20,  # INFO
                "Model command received",
                channel=channel_id,
                user=user_id,
            )

            # Get available Ollama models
            models = self._get_ollama_models()

            if not models:
                self._send_error(
                    client,
                    channel_id,
                    "❌ 설치된 모델을 찾을 수 없습니다. "
                    "Ollama 서버를 확인해주세요.\n\n"
                    f"Ollama 호스트: `{settings.ollama_host}`",
                )
                return

            # Get current model
            current_model = self.ollama_chain.get_current_model()

            # Build model selection options
            options = []
            for model in models:
                model_name = model.get("name", "unknown")
                # Mark current model with checkmark
                display_name = f"✓ {model_name}" if model_name == current_model else model_name

                # Add model size info if available
                size = model.get("size", 0)
                if size > 0:
                    size_gb = size / (1024**3)
                    display_name += f" ({size_gb:.1f}GB)"

                options.append(
                    {
                        "text": {"type": "plain_text", "text": display_name},
                        "value": model_name,
                    }
                )

            # Create Block Kit message with model selector
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "*사용할 Ollama 모델을 선택하세요*\n"
                        f"현재 모델: `{current_model}`",
                    },
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "모델 선택:"},
                    "accessory": {
                        "type": "static_select",
                        "action_id": "model_select",
                        "placeholder": {
                            "type": "plain_text",
                            "text": "모델을 선택하세요",
                        },
                        "options": options,
                    },
                },
            ]

            try:
                client.chat_postMessage(channel=channel_id, blocks=blocks, text="모델 선택")
            except SlackApiError as e:
                logger.error(f"Failed to send model selection message: {e}")

        @app.action("model_select")
        def handle_model_selection(ack: Ack, body: dict, action: dict) -> None:
            """Handle model selection from dropdown.

            Args:
                ack: Function to acknowledge the action.
                body: Slack interaction payload.
                action: Action data from the interaction.
            """
            ack()  # Acknowledge action immediately

            channel_id = body["channel"]["id"]
            user_id = body["user"]["id"]
            selected_model = action["selected_option"]["value"]

            log_with_context(
                logger,
                20,  # INFO
                "Model selection received",
                channel=channel_id,
                user=user_id,
                selected_model=selected_model,
            )

            try:
                # Update the Ollama chain model
                self.ollama_chain.update_model(selected_model)

                # Send confirmation message
                message = (
                    f"✅ 모델이 *{selected_model}*(으)로 변경되었습니다.\n"
                    f"이제부터 이 모델로 응답을 생성합니다."
                )

                # Get the web client from the app
                client = WebClient(token=settings.slack_bot_token)

                client.chat_postMessage(channel=channel_id, text=message)

                logger.info(f"Model changed to {selected_model} by user {user_id}")

            except Exception as e:
                logger.exception(f"Failed to update model: {e}")

                error_message = f"❌ 모델 변경 중 오류가 발생했습니다.\n" f"에러: {str(e)}"

                client = WebClient(token=settings.slack_bot_token)
                client.chat_postMessage(channel=channel_id, text=error_message)

    def _get_ollama_models(self) -> list[dict[str, Any]]:
        """Get list of installed Ollama models.

        Returns:
            List of model information dictionaries.
        """
        try:
            response = httpx.get(f"{settings.ollama_host}/api/tags", timeout=10.0)
            response.raise_for_status()
            data = response.json()
            models = data.get("models", [])

            logger.info(f"Retrieved {len(models)} Ollama models")
            return models

        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to Ollama server: {e}")
            return []

        except httpx.TimeoutException as e:
            logger.error(f"Timeout connecting to Ollama server: {e}")
            return []

        except Exception as e:
            logger.exception(f"Failed to fetch Ollama models: {e}")
            return []

    def _send_error(self, client: WebClient, channel_id: str, message: str) -> None:
        """Send an error message to the channel.

        Args:
            client: Slack WebClient.
            channel_id: Channel ID to send message to.
            message: Error message to send.
        """
        try:
            client.chat_postMessage(channel=channel_id, text=message)
        except SlackApiError as e:
            logger.error(f"Failed to send error message: {e}")
