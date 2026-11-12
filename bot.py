
"""
Bot Discord com IA na nuvem (Groq Cloud).

- Respostas automáticas no canal principal.
- Mensagens privadas (DM).
- Menções ao bot.
- Prefixo !ia.
- Respostas a mensagens do bot.
- Histórico por canal.
- Contexto externo em contexto.md.
- Controle de tokens por minuto.
- Redução automática do histórico e contexto.
"""

import asyncio
import logging
import os
import time

from pathlib import Path
from collections import defaultdict, deque

import aiohttp
import discord

from dotenv import load_dotenv


load_dotenv()


# ==================================================
# CONFIGURAÇÕES
# ==================================================

TOKEN = os.getenv("DISCORD_TOKEN", "")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

MODELO = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)

PREFIXO = "!ia"

CANAL_PRINCIPAL_ID = int(
    os.getenv("DISCORD_CANAL_PRINCIPAL", "0")
)

HISTORICO_MAX = 12

TIMEOUT_API = 120

MAX_REQUEST_CHARS = 10000

MAX_CONTEXT_CHARS = 5500

MAX_USER_CHARS = 2500

MAX_COMPLETION_TOKENS = 512

LIMITE_TPM = 7000

JANELA_TPM = 60


ARQUIVO_CONTEXTO = Path(
    os.getenv("CONTEXTO_ARQUIVO")
    or Path(__file__).with_name("contexto.md")
)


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


# ==================================================
# LOGS
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

log = logging.getLogger("discordbot")


# ==================================================
# DISCORD
# ==================================================

intents = discord.Intents.default()

intents.message_content = True

bot = discord.Client(intents=intents)


historicos: dict[int, deque] = defaultdict(
    lambda: deque(maxlen=HISTORICO_MAX)
)


# ==================================================
# CONTROLE DE TOKENS
# ==================================================

trava_api = asyncio.Lock()

uso_tokens = deque()


def estimar_tokens(mensagens: list[dict]) -> int:
    """
    Estimativa conservadora baseada no tamanho dos textos.
    Não substitui a contagem oficial do tokenizer da Groq.
    """

    caracteres = sum(
        len(mensagem["content"])
        for mensagem in mensagens
    )

    return (caracteres + 1) // 2 + MAX_COMPLETION_TOKENS


async def aguardar_limite(tokens: int):
    """
    Controla o consumo estimado de tokens
    dentro de uma janela móvel de 60 segundos.
    """

    while True:

        agora = time.monotonic()

        while uso_tokens and agora - uso_tokens[0][0] >= JANELA_TPM:

            uso_tokens.popleft()

        total = sum(
            quantidade
            for _, quantidade in uso_tokens
        )

        if total + tokens <= LIMITE_TPM:
            break

        tempo_restante = (
            uso_tokens[0][0] + JANELA_TPM - agora
        )

        log.warning(
            "Limite de tokens próximo. Aguardando %.1f segundos.",
            tempo_restante
        )

        await asyncio.sleep(max(1, tempo_restante))

    uso_tokens.append(
        (time.monotonic(), tokens)
    )


# ==================================================
# CONTEXTO
# ==================================================

def montar_system_prompt() -> str:
    """Carrega o contexto atualizado a cada pergunta."""

    try:

        contexto = ARQUIVO_CONTEXTO.read_text(
            encoding="utf-8"
        ).strip()

    except FileNotFoundError:

        log.warning("contexto.md não encontrado.")

        contexto = ""

    if not contexto:
        return PROMPT_BASE

    if len(contexto) > MAX_CONTEXT_CHARS:

        log.warning(
            "Contexto reduzido de %s para %s caracteres.",
            len(contexto),
            MAX_CONTEXT_CHARS
        )

        contexto = contexto[:MAX_CONTEXT_CHARS]

    return (
        f"{PROMPT_BASE}\n\n"
        "=== INFORMAÇÕES SOBRE O PROJETO ===\n"
        f"{contexto}\n"
        "=== FIM ==="
    )


# ==================================================
# PREPARAÇÃO DAS MENSAGENS
# ==================================================

def montar_mensagens(canal_id: int) -> list[dict]:

    historico = historicos[canal_id]

    system_prompt = montar_system_prompt()

    mensagens = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    espaco_disponivel = (
        MAX_REQUEST_CHARS - len(system_prompt)
    )

    selecionadas = []

    # Preserva primeiro as mensagens mais recentes.
    for mensagem in reversed(historico):

        tamanho = len(mensagem["content"])

        if tamanho > espaco_disponivel:
            continue

        selecionadas.append(mensagem)

        espaco_disponivel -= tamanho

    selecionadas.reverse()

    mensagens.extend(selecionadas)

    return mensagens


# ==================================================
# INTELIGÊNCIA ARTIFICIAL
# ==================================================

async def perguntar_ia(
    canal_id: int,
    autor: str,
    texto: str
) -> str:

    # Limita mensagens individuais muito grandes.
    texto = texto[:MAX_USER_CHARS]

    historicos[canal_id].append({
        "role": "user",
        "content": f"{autor}: {texto}"
    })

    mensagens = montar_mensagens(canal_id)

    tokens_estimados = estimar_tokens(mensagens)

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODELO,
        "messages": mensagens,
        "stream": False,
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "reasoning_effort": "low"
    }

    async with trava_api:

        # Evita ultrapassar o orçamento estimado por minuto.
        await aguardar_limite(tokens_estimados)

        log.info(
            "Enviando requisição. Tokens estimados: %s",
            tokens_estimados
        )

        timeout = aiohttp.ClientTimeout(
            total=TIMEOUT_API
        )

        async with aiohttp.ClientSession(
            timeout=timeout
        ) as sessao:

            async with sessao.post(
                GROQ_URL,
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

    resposta_texto = (
        dados["choices"][0]["message"]["content"] or ""
    ).strip()

    if not resposta_texto:

        raise ValueError(
            "A IA retornou uma resposta vazia."
        )

    historicos[canal_id].append({
        "role": "assistant",
        "content": resposta_texto
    })

    return resposta_texto


# ==================================================
# DIVISÃO DE MENSAGENS
# ==================================================

def dividir(
    texto: str,
    limite: int = 1900
) -> list[str]:

    partes = []

    while len(texto) > limite:

        corte = texto.rfind("\n", 0, limite)

        if corte <= 0:
            corte = limite

        partes.append(texto[:corte])

        texto = texto[corte:].lstrip("\n")

    if texto:
        partes.append(texto)

    return partes


# ==================================================
# IDENTIFICAÇÃO DE CHAMADAS
# ==================================================

def foi_chamado(
    msg: discord.Message
) -> tuple[bool, str]:

    texto = msg.content.strip()

    # Mensagens privadas
    if msg.guild is None:
        return True, texto

    # Canal principal
    if (
        CANAL_PRINCIPAL_ID != 0
        and msg.channel.id == CANAL_PRINCIPAL_ID
    ):

        if bot.user:

            texto = texto.replace(
                f"<@{bot.user.id}>", ""
            ).replace(
                f"<@!{bot.user.id}>", ""
            )

        return True, texto.strip()

    # Menções
    if bot.user and bot.user in msg.mentions:

        texto = texto.replace(
            f"<@{bot.user.id}>", ""
        ).replace(
            f"<@!{bot.user.id}>", ""
        )

        return True, texto.strip()

    # Prefixo !ia
    if texto.lower().startswith(PREFIXO):

        return True, texto[len(PREFIXO):].strip()

    # Resposta a uma mensagem do bot
    referencia = (
        msg.reference.resolved
        if msg.reference
        else None
    )

    if (
        isinstance(referencia, discord.Message)
        and bot.user
        and referencia.author.id == bot.user.id
    ):

        return True, texto

    return False, ""


# ==================================================
# CONEXÃO
# ==================================================

@bot.event
async def on_ready():

    log.info("=" * 45)

    log.info("Bot conectado: %s", bot.user)

    log.info("Provedor: Groq Cloud")

    log.info("Modelo: %s", MODELO)

    log.info(
        "Limite estimado: %s tokens/minuto",
        LIMITE_TPM
    )

    if CANAL_PRINCIPAL_ID:

        log.info(
            "Canal principal: %s",
            CANAL_PRINCIPAL_ID
        )

    else:

        log.warning(
            "Nenhum canal principal configurado."
        )

    log.info("Sistema inicializado.")

    log.info("=" * 45)


# ==================================================
# RECEBIMENTO DE MENSAGENS
# ==================================================

@bot.event
async def on_message(msg: discord.Message):

    if msg.author.bot:
        return

    chamado, texto = foi_chamado(msg)

    if not chamado or not texto:
        return

    log.info(
        "[%s] %s: %s",
        msg.channel.id,
        msg.author.display_name,
        texto
    )

    try:

        async with msg.channel.typing():

            resposta = await perguntar_ia(
                msg.channel.id,
                msg.author.display_name,
                texto
            )

        partes = dividir(resposta)

        if not partes:
            return

        await msg.reply(
            partes[0],
            mention_author=False
        )

        for parte in partes[1:]:

            await msg.channel.send(parte)

    except aiohttp.ClientResponseError as erro:

        if erro.status in (413, 429):

            mensagem = (
                "⚠️ Limite de tokens da Groq atingido. "
                "Aguarde a liberação do limite e tente novamente."
            )

        elif erro.status == 401:

            mensagem = (
                "⚠️ Chave da Groq inválida. "
                "Verifique GROQ_API_KEY."
            )

        elif erro.status == 404:

            mensagem = (
                "⚠️ Modelo não encontrado. "
                "Verifique GROQ_MODEL."
            )

        else:

            mensagem = (
                f"⚠️ Erro na API Groq: HTTP {erro.status}."
            )

        await msg.reply(
            mensagem,
            mention_author=False
        )

    except aiohttp.ClientConnectionError:

        await msg.reply(
            "⚠️ Não foi possível conectar à Groq Cloud.",
            mention_author=False
        )

    except asyncio.TimeoutError:

        await msg.reply(
            "⏳ A IA demorou demais para responder.",
            mention_author=False
        )

    except Exception:

        log.exception(
            "Erro ao processar mensagem."
        )

        await msg.reply(
            "⚠️ Ocorreu um erro ao processar sua mensagem.",
            mention_author=False
        )


# ==================================================
# INICIALIZAÇÃO
# ==================================================

if __name__ == "__main__":

    if not TOKEN:

        raise SystemExit(
            "Defina DISCORD_TOKEN no arquivo .env."
        )

    if not GROQ_API_KEY:

        raise SystemExit(
            "Defina GROQ_API_KEY no arquivo .env."
        )

    bot.run(TOKEN)
