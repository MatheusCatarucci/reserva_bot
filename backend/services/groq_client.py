
import logging

import aiohttp


log = logging.getLogger("discordbot")


class GroqClient:

    def __init__(
        self,
        api_key: str,
        url: str,
        modelo: str,
        timeout: int,
        max_completion_tokens: int,
        token_limiter
    ):

        self.api_key = api_key
        self.url = url
        self.modelo = modelo

        self.timeout = timeout

        self.max_completion_tokens = max_completion_tokens

        self.token_limiter = token_limiter

        self.sessao = None

    async def iniciar(self):

        self.sessao = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(
                total=self.timeout
            )
        )

    async def fechar(self):

        if self.sessao and not self.sessao.closed:

            await self.sessao.close()

    async def perguntar(
        self,
        mensagens: list[dict]
    ) -> str:

        if not self.sessao or self.sessao.closed:

            raise RuntimeError(
                "Cliente Groq não foi inicializado."
            )

        tokens = self.token_limiter.estimar(mensagens)

        await self.token_limiter.aguardar(tokens)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.modelo,
            "messages": mensagens,
            "stream": False,
            "max_completion_tokens": self.max_completion_tokens,
            "reasoning_effort": "low"
        }

        log.info(
            "Enviando requisição para Groq. Tokens estimados: %s",
            tokens
        )

        async with self.sessao.post(
            self.url,
            headers=headers,
            json=payload
        ) as resposta:

            if resposta.status != 200:

                erro = await resposta.text()

                log.error(
                    "Erro Groq HTTP %s: %s",
                    resposta.status,
                    erro
                )

                raise aiohttp.ClientResponseError(
                    resposta.request_info,
                    resposta.history,
                    status=resposta.status,
                    message=erro,
                    headers=resposta.headers
                )

            dados = await resposta.json()

        texto = (
            dados["choices"][0]["message"]["content"] or ""
        ).strip()

        if not texto:

            raise ValueError(
                "A Groq retornou uma resposta vazia."
            )

        return texto
