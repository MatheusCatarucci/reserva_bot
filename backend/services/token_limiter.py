
import asyncio
import logging
import time

from collections import deque


log = logging.getLogger("discordbot")


class TokenLimiter:

    def __init__(
        self,
        limite: int,
        janela: int,
        tokens_resposta: int
    ):

        self.limite = limite
        self.janela = janela
        self.tokens_resposta = tokens_resposta

        self.uso = deque()

        self.trava = asyncio.Lock()

    def estimar(self, mensagens: list[dict]) -> int:

        caracteres = sum(
            len(mensagem["content"])
            for mensagem in mensagens
        )

        return (
            (caracteres + 1) // 2
            + self.tokens_resposta
        )

    async def aguardar(self, tokens: int):

        if tokens > self.limite:

            raise ValueError(
                "A requisição excede o limite de tokens por minuto."
            )

        async with self.trava:

            while True:

                agora = time.monotonic()

                while (
                    self.uso
                    and agora - self.uso[0][0] >= self.janela
                ):

                    self.uso.popleft()

                total = sum(
                    quantidade
                    for _, quantidade in self.uso
                )

                if total + tokens <= self.limite:
                    break

                tempo = (
                    self.uso[0][0]
                    + self.janela
                    - agora
                )

                log.warning(
                    "Limite TPM atingido. Aguardando %.1f segundos.",
                    tempo
                )

                await asyncio.sleep(max(1, tempo))

            self.uso.append(
                (time.monotonic(), tokens)
            )
