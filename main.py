
import logging

from config import Config

from backend.bot.discord_bot import DiscordBot
from backend.bot.message_handler import MessageHandler

from backend.services.groq_client import GroqClient
from backend.services.context_manager import ContextManager
from backend.services.history_manager import HistoryManager
from backend.services.token_limiter import TokenLimiter


# ==============================================
# LOGS
# ==============================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

log = logging.getLogger("discordbot")


# ==============================================
# APLICAÇÃO
# ==============================================

class Aplicacao:

    def __init__(self):

        self.config = Config.carregar()

        self.config.validar()

        self.bot = self._criar_bot()

    def _criar_bot(self):

        # Controle de tokens
        token_limiter = TokenLimiter(
            limite=self.config.limite_tpm,
            janela=self.config.janela_tpm,
            tokens_resposta=self.config.max_completion_tokens
        )

        # Histórico
        history_manager = HistoryManager(
            limite=self.config.historico_max
        )

        # Contexto externo
        context_manager = ContextManager(
            arquivo=self.config.contexto_arquivo,
            limite_caracteres=self.config.max_context_chars
        )

        # Cliente Groq
        groq_client = GroqClient(
            api_key=self.config.groq_api_key,
            url=self.config.groq_url,
            modelo=self.config.modelo,
            timeout=self.config.timeout_api,
            max_completion_tokens=self.config.max_completion_tokens,
            token_limiter=token_limiter
        )

        # Processador de mensagens
        message_handler = MessageHandler(
            config=self.config,
            bot=None,
            groq_client=groq_client,
            context_manager=context_manager,
            history_manager=history_manager
        )

        # Bot Discord
        bot = DiscordBot(
            config=self.config,
            message_handler=message_handler
        )

        # Injeta a instância real do Discord no processador
        message_handler.bot = bot

        return bot

    def iniciar(self):

        log.info("Inicializando aplicação...")

        self.bot.run(
            self.config.discord_token
        )


# ==============================================
# EXECUÇÃO
# ==============================================

if __name__ == "__main__":

    aplicacao = Aplicacao()

    aplicacao.iniciar()
