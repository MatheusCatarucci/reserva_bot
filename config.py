import os

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Config:

    # Discord
    discord_token: str
    canal_principal_id: int
    prefixo: str

    # Groq
    groq_api_key: str
    groq_url: str
    modelo: str

    # Histórico
    historico_max: int

    # Limites
    timeout_api: int
    max_request_chars: int
    max_context_chars: int
    max_user_chars: int
    max_completion_tokens: int

    # Tokens
    limite_tpm: int
    janela_tpm: int

    # Arquivos
    contexto_arquivo: Path

    @classmethod
    def carregar(cls):

        return cls(
            discord_token=os.getenv("DISCORD_TOKEN", ""),

            canal_principal_id=int(
                os.getenv("DISCORD_CANAL_PRINCIPAL", "0")
            ),

            prefixo=os.getenv("BOT_PREFIXO", "!ia"),

            groq_api_key=os.getenv("GROQ_API_KEY", ""),

            groq_url="https://api.groq.com/openai/v1/chat/completions",

            modelo=os.getenv(
                "GROQ_MODEL",
                "openai/gpt-oss-20b"
            ),

            historico_max=12,

            timeout_api=120,

            max_request_chars=10000,

            max_context_chars=5500,

            max_user_chars=2500,

            max_completion_tokens=512,

            limite_tpm=7000,

            janela_tpm=60,

            contexto_arquivo=Path(
                os.getenv("CONTEXTO_ARQUIVO")
                or Path(__file__).with_name("contexto.md")
            )
        )

    def validar(self):

        if not self.discord_token:
            raise ValueError("DISCORD_TOKEN não configurado.")

        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY não configurada.")

        if self.limite_tpm <= 0:
            raise ValueError("LIMITE_TPM precisa ser positivo.")
