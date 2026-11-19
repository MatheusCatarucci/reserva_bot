
from discord.ext import commands
import sqlite3
import discord
import random
import time


def calcular_nivel(xp):
    return int((xp / 100) ** 0.5)


def xp_proximo_nivel(nivel):
    return (nivel + 1) ** 2 * 100


class Niveis(commands.Cog):

    def __init__(self, bot):

        self.bot = bot

        self.conexao = sqlite3.connect("niveis.db")
        self.cursor = self.conexao.cursor()

        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS xp (
                guild_id INTEGER,
                user_id INTEGER,
                xp INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )

        self.conexao.commit()

        self.ultimo = {}

    # ==============================================
    # BANCO DE DADOS
    # ==============================================

    def get_xp(self, guild_id, user_id):

        self.cursor.execute(
            "SELECT xp FROM xp WHERE guild_id=? AND user_id=?",
            (guild_id, user_id)
        )

        linha = self.cursor.fetchone()

        return linha[0] if linha else 0

    # ==============================================
    # GANHO AUTOMÁTICO DE XP
    # ==============================================

    @commands.Cog.listener()
    async def on_message(self, msg):

        if msg.author.bot or not msg.guild:
            return

        chave = (msg.guild.id, msg.author.id)

        tempo_atual = time.time()

        if tempo_atual - self.ultimo.get(chave, 0) < 60:
            return

        self.ultimo[chave] = tempo_atual

        antigo = self.get_xp(
            msg.guild.id,
            msg.author.id
        )

        ganho = random.randint(11, 19)
        novo = antigo + ganho

        self.cursor.execute(
            """
            INSERT INTO xp (guild_id, user_id, xp)
            VALUES (?, ?, ?)

            ON CONFLICT(guild_id, user_id)
            DO UPDATE SET xp = xp + excluded.xp
            """,
            (msg.guild.id, msg.author.id, ganho)
        )

        self.conexao.commit()

        if calcular_nivel(novo) > calcular_nivel(antigo):

            nivel = calcular_nivel(novo)

            await msg.channel.send(
                f"🎉 {msg.author.mention} subiu para o **nível {nivel}**!"
            )

    # ==============================================
    # COMANDO !XP
    # ==============================================

    @commands.command(name="xp")
    @commands.guild_only()
    async def xp(self, ctx, membro: discord.Member = None):

        membro = membro or ctx.author

        xp = self.get_xp(
            ctx.guild.id,
            membro.id
        )

        embed = discord.Embed(
            title=f"✨ XP de {membro.display_name}",
            description=(
                f"{membro.mention} possui "
                f"**{xp:,} XP**!"
            ),
            color=discord.Color.blue()
        )

        embed.set_thumbnail(
            url=membro.display_avatar.url
        )

        await ctx.send(embed=embed)

    # ==============================================
    # COMANDO !NIVEL
    # ==============================================

    @commands.command(name="nivel")
    @commands.guild_only()
    async def nivel(self, ctx, membro: discord.Member = None):

        membro = membro or ctx.author

        xp = self.get_xp(
            ctx.guild.id,
            membro.id
        )

        nivel = calcular_nivel(xp)

        xp_atual_nivel = nivel ** 2 * 100
        xp_proximo = xp_proximo_nivel(nivel)

        progresso = xp - xp_atual_nivel
        necessario = xp_proximo - xp_atual_nivel

        porcentagem = int(
            (progresso / necessario) * 100
        )

        barra_preenchida = int(porcentagem / 10)

        barra = (
            "🟩" * barra_preenchida
            + "⬛" * (10 - barra_preenchida)
        )

        embed = discord.Embed(
            title=f"🏆 Nível de {membro.display_name}",
            color=discord.Color.gold()
        )

        embed.set_thumbnail(
            url=membro.display_avatar.url
        )

        embed.add_field(
            name="Nível",
            value=f"**{nivel}**",
            inline=True
        )

        embed.add_field(
            name="XP total",
            value=f"**{xp:,}**",
            inline=True
        )

        embed.add_field(
            name="Progresso",
            value=(
                f"{barra}\n"
                f"**{progresso:,} / {necessario:,} XP** "
                f"({porcentagem}%)"
            ),
            inline=False
        )

        await ctx.send(embed=embed)

    # ==============================================
    # COMANDO !RANK
    # ==============================================

    @commands.command(name="rank")
    @commands.guild_only()
    async def rank(self, ctx):

        self.cursor.execute(
            """
            SELECT user_id, xp
            FROM xp
            WHERE guild_id = ?
            ORDER BY xp DESC
            LIMIT 10
            """,
            (ctx.guild.id,)
        )

        resultados = self.cursor.fetchall()

        if not resultados:

            await ctx.send(
                "📊 Ainda não existem usuários no ranking."
            )

            return

        descricao = []

        for posicao, (user_id, xp) in enumerate(
            resultados, start=1
        ):

            membro = ctx.guild.get_member(user_id)

            nome = (
                membro.display_name
                if membro
                else f"Usuário {user_id}"
            )

            nivel = calcular_nivel(xp)

            medalha = {
                1: "🥇",
                2: "🥈",
                3: "🥉"
            }.get(posicao, f"`#{posicao}`")

            descricao.append(
                f"{medalha} **{nome}**\n"
                f"└ Nível {nivel} • {xp:,} XP"
            )

        embed = discord.Embed(
            title="🏆 Ranking de XP",
            description="\n\n".join(descricao),
            color=discord.Color.gold()
        )

        embed.set_footer(
            text=f"Servidor: {ctx.guild.name}"
        )

        await ctx.send(embed=embed)

    # ==============================================
    # ENCERRAMENTO
    # ==============================================

    def cog_unload(self):

        self.conexao.close()


async def setup(bot):
    await bot.add_cog(Niveis(bot))
