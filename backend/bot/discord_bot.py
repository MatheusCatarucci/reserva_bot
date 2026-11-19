
import asyncio
import logging
import aiohttp
import discord

from discord.ext import commands

log = logging.getLogger("discordbot")


class DiscordBot(commands.Bot):

    def __init__(self, config, message_handler):

        intents = discord.Intents.default()

        intents.message_content = True
        intents.members = True

        super().__init__(
            command_prefix="!",
            intents=intents
        )

        self.config = config
        self.handler = message_handler

    # ==============================================
    # CONEXÃO
    # ==============================================

    async def setup_hook(self):

        # Inicializa Groq
        await self.handler.groq.iniciar()

        log.info("Cliente Groq inicializado.")

        # Carrega Cogs
        await self.load_extension(
            "backend.bot.cogs.nivel"
        )

        log.info("Cog de níveis carregado.")

    async def close(self):

        await self.handler.groq.fechar()

        await super().close()

    @staticmethod
    def dividir_resposta(texto: str):

        return MessageHandlerDivisor.dividir(texto)

    # ==============================================
    # EVENTOS
    # ==============================================

    async def on_ready(self):

        log.info("=" * 45)

        log.info("Bot conectado: %s", self.user)
        log.info("Provedor: Groq Cloud")
        log.info("Modelo: %s", self.config.modelo)

        log.info(
            "Limite estimado: %s tokens/minuto",
            self.config.limite_tpm
        )

        if self.config.canal_principal_id:

            log.info(
                "Canal principal: %s",
                self.config.canal_principal_id
            )

        else:

            log.warning(
                "Nenhum canal principal configurado."
            )

        log.info("Sistema inicializado.")
        log.info("=" * 45)

    async def on_message(self, msg: discord.Message):

        if msg.author.bot:
            return

        # Processa XP dos Cogs
        await self.process_commands(msg)

        # Processa mensagens com IA
        await self.handler.processar(msg)

    # ==============================================
    # ENTRADA DE MEMBROS
    # ==============================================

    async def on_member_join(self, membro: discord.Member):

        cargo = discord.utils.get(
            membro.guild.roles,
            name="Membro"
        )

        if cargo is None:

            log.warning(
                "Cargo 'Membro' não encontrado no servidor %s.",
                membro.guild.name
            )

            return

        try:

            await membro.add_roles(
                cargo,
                reason="Entrada automática no servidor"
            )

            log.info(
                "Cargo Membro atribuído para %s.",
                membro.name
            )

        except discord.Forbidden:

            log.error(
                "Sem permissão para atribuir cargos. "
                "Verifique a hierarquia de cargos."
            )

        except discord.HTTPException as erro:

            log.error(
                "Erro ao atribuir cargo: %s",
                erro
            )

    # ==============================================
    # RESPOSTAS
    # ==============================================

    async def processar_mensagem(
        self,
        msg,
        canal_id,
        autor,
        texto
    ):

        log.info(
            "[%s] %s: %s",
            canal_id,
            autor,
            texto
        )

        try:

            async with msg.channel.typing():

                resposta = await self.handler.gerar_resposta(
                    canal_id,
                    autor,
                    texto
                )

            partes = self.handler.dividir(resposta)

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
                    "Aguarde e tente novamente."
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

            log.exception("Erro ao processar mensagem.")

            await msg.reply(
                "⚠️ Ocorreu um erro ao processar sua mensagem.",
                mention_author=False
            )


class MessageHandlerDivisor:

    @staticmethod
    def dividir(texto: str, limite: int = 1900):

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
