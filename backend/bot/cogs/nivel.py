import sqlite3
import discord
from discord.ext import commands
import random
import time


def calcular_nivel(xp):
    return int((xp / 100) ** 0.5)


# CLASSE QUE CRIA TABELA E CONEXÃO
class Niveis(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conexao = sqlite3.connect("niveis.db")
        self.cursor = self.conexao.cursor()
        self.cursor.execute(
            '''
            CREATE TABLE IF NOT EXISTS xp (
                guild_id INTEGER,
                user_id INTEGER,
                xp INTEGER DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
            '''
        )
        self.conexao.commit()
        self.ultimo = {}

    def get_xp(self, guild_id, user_id):
        self.cursor.execute(
            "SELECT xp FROM xp WHERE guild_id=? AND user_id=?",
            (guild_id, user_id)
        )
        linha = self.cursor.fetchone()

        if linha:
            return linha[0]
        return 0

    @commands.Cog.listener()
    async def on_message(self, msg):
        if msg.author.bot or not msg.guild:
            return

        chave = (msg.guild.id, msg.author.id)
        tempo_atual = time.time()

        if tempo_atual - self.ultimo.get(chave, 0) < 60:
            return
        self.ultimo[chave] = tempo_atual

        antigo = self.get_xp(msg.guild.id, msg.author.id)
        ganho = random.randint(11, 19)
        novo = antigo + ganho

        self.cursor.execute(
            '''
            INSERT INTO xp (guild_id, user_id, xp)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, user_id)
            DO UPDATE SET xp = xp + excluded.xp
            ''',
            (msg.guild.id, msg.author.id, ganho)
        )
        self.conexao.commit()

        if calcular_nivel(novo) > calcular_nivel(antigo):
            await msg.channel.send(
                f"🎉 {msg.author.mention} subiu para o **nível {calcular_nivel(novo)}**!"
            )


async def setup(bot):
    await bot.add_cog(Niveis(bot))