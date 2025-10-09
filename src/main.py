"""Ollama Slack Chatbot - Main application entry point."""

import sys

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.chains.ollama_chain import OllamaChain
from src.config import settings
from src.handlers.commands import CommandHandler
from src.handlers.message import MessageHandler
from src.utils.logger import get_logger, setup_logging

# Setup logging first
setup_logging()
logger = get_logger(__name__)


class OllamaSlackBot:
    """Main application class for Ollama Slack chatbot."""

    def __init__(self):
        """Initialize the Slack bot with all components."""
        logger.info("Initializing Ollama Slack Chatbot...")

        # Validate configuration
        self._validate_config()

        # Initialize Slack Bolt app
        self.app = App(token=settings.slack_bot_token)

        # Initialize Ollama chain
        try:
            self.ollama_chain = OllamaChain()
        except Exception as e:
            logger.error(f"Failed to initialize OllamaChain: {e}")
            raise

        # Initialize and register handlers
        self.message_handler = MessageHandler(self.ollama_chain)
        self.command_handler = CommandHandler(self.ollama_chain)

        self.message_handler.register(self.app)
        self.command_handler.register(self.app)

        logger.info("Bot initialization complete")

    def _validate_config(self) -> None:
        """Validate configuration settings.

        Raises:
            ValueError: If configuration is invalid.
        """
        # Check if log directory exists, create if not
        log_path = settings.get_log_file_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Configuration validated for environment: {settings.environment}")
        logger.info(f"Monitoring channels: {settings.get_monitored_channels()}")
        logger.info(f"Ollama host: {settings.ollama_host}")
        logger.info(f"Default model: {settings.ollama_model}")

    def start(self) -> None:
        """Start the Slack bot using Socket Mode.

        This method blocks until the bot is stopped.
        """
        logger.info("=" * 60)
        logger.info("🚀 Ollama Slack Chatbot is starting...")
        logger.info("=" * 60)
        logger.info(f"Environment: {settings.environment}")
        logger.info(f"Log level: {settings.log_level}")
        logger.info(f"Log format: {settings.log_format}")
        logger.info(f"Channels: {', '.join(settings.get_monitored_channels())}")
        logger.info(f"Ollama model: {settings.ollama_model}")
        logger.info(f"Ollama host: {settings.ollama_host}")
        logger.info("=" * 60)

        try:
            # Create Socket Mode handler
            handler = SocketModeHandler(self.app, settings.slack_app_token)

            # Start the handler (blocks until stopped)
            logger.info("✅ Bot is running! Press Ctrl+C to stop.")
            handler.start()

        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
            self.stop()

        except Exception as e:
            logger.exception(f"Fatal error during bot operation: {e}")
            raise

    def stop(self) -> None:
        """Gracefully stop the bot."""
        logger.info("👋 Shutting down Ollama Slack Chatbot...")
        logger.info("Goodbye!")


def main() -> None:
    """Main entry point for the application.

    This function is called when running the bot via command line
    or the script entry point defined in pyproject.toml.
    """
    try:
        bot = OllamaSlackBot()
        bot.start()

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)

    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
