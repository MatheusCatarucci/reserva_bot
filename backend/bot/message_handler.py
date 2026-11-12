
import discord


class MessageHandler:

    def __init__(
        self,
        config,
        bot,
        groq_client,
        context_manager,
        history_manager
    ):

        self.config = config
        self.bot = bot

        self.groq = groq_client

        self.context = context_manager
        self.history = history_manager

    # ==============================================
    # IDENTIFICAÇÃO
    # ==============================================

    def foi_chamado(
        self,
        msg: discord.Message
    ) -> tuple[bool, str]:

        texto = msg.content.strip()

        # Mensagens privadas
        if msg.guild is None:
            return True, texto

        # Canal principal
        if (
            self.config.canal_principal_id != 0
            and msg.channel.id == self.config.canal_principal_id
        ):

            texto = self.remover_mencao(texto)

            return True, texto

        # Menções ao bot
        if self.bot.user and self.bot.user in msg.mentions:

            texto = self.remover_mencao(texto)

            return True, texto

        # Prefixo !ia
        prefixo = self.config.prefixo

        if texto.lower().startswith(prefixo.lower()):

            return True, texto[len(prefixo):].strip()

        # Resposta a uma mensagem do bot
        referencia = (
            msg.reference.resolved
            if msg.reference
            else None
        )

        if (
            isinstance(referencia, discord.Message)
            and self.bot.user
            and referencia.author.id == self.bot.user.id
        ):

            return True, texto

        return False, ""

    def remover_mencao(self, texto: str) -> str:

        if not self.bot.user:
            return texto

        return (
            texto.replace(
                f"<@{self.bot.user.id}>", ""
            )
            .replace(
                f"<@!{self.bot.user.id}>", ""
            )
            .strip()
        )

    # ==============================================
    # PREPARAÇÃO DA CONVERSA
    # ==============================================

    async def gerar_resposta(
        self,
        canal_id: int,
        autor: str,
        texto: str
    ) -> str:

        texto = texto[:self.config.max_user_chars]

        self.history.adicionar_usuario(
            canal_id,
            autor,
            texto
        )

        system_prompt = self.context.carregar()

        mensagens = self.history.montar_mensagens(
            canal_id,
            system_prompt,
            self.config.max_request_chars
        )

        resposta = await self.groq.perguntar(
            mensagens
        )

        self.history.adicionar_assistente(
            canal_id,
            resposta
        )

        return resposta

    # ==============================================
    # DIVISÃO DE MENSAGENS
    # ==============================================

    @staticmethod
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

    # ==============================================
    # PROCESSAMENTO
    # ==============================================

    async def processar(
        self,
        msg: discord.Message
    ):

        chamado, texto = self.foi_chamado(msg)

        if not chamado or not texto:
            return

        canal_id = msg.channel.id

        autor = msg.author.display_name

        await self.bot.processar_mensagem(
            msg,
            canal_id,
            autor,
            texto
        )
