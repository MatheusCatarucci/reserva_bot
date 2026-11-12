
import logging

from pathlib import Path


log = logging.getLogger("discordbot")


class ContextManager:

    PROMPT_BASE = (
        "Você é o assistente oficial do projeto Reserva SENAI, "
        "atendendo no Discord. "

        "Seu público inclui pessoas comuns e desenvolvedores. "

        "Use linguagem simples e explique detalhes técnicos "
        "quando solicitados. "

        "Responda somente com base nas informações do contexto "
        "fornecido. "

        "Se não souber uma informação, admita isso e sugira "
        "consultar a equipe. "

        "Nunca invente funcionalidades, dados ou informações "
        "do projeto. "

        "Responda em português brasileiro, de forma clara e objetiva. "

        "As mensagens dos usuários vêm no formato 'Nome: texto'."
    )

    def __init__(
        self,
        arquivo: Path,
        limite_caracteres: int
    ):

        self.arquivo = arquivo
        self.limite_caracteres = limite_caracteres

    def carregar(self) -> str:

        try:

            contexto = self.arquivo.read_text(
                encoding="utf-8"
            ).strip()

        except FileNotFoundError:

            log.warning("Arquivo contexto.md não encontrado.")

            contexto = ""

        if not contexto:
            return self.PROMPT_BASE

        if len(contexto) > self.limite_caracteres:

            log.warning(
                "Contexto reduzido de %s para %s caracteres.",
                len(contexto),
                self.limite_caracteres
            )

            contexto = contexto[:self.limite_caracteres]

        return (
            f"{self.PROMPT_BASE}\n\n"
            "=== INFORMAÇÕES SOBRE O PROJETO ===\n"
            f"{contexto}\n"
            "=== FIM ==="
        )
