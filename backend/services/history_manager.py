
from collections import defaultdict, deque


class HistoryManager:

    def __init__(self, limite: int):

        self.limite = limite

        self.historicos = defaultdict(
            lambda: deque(maxlen=self.limite)
        )

    def adicionar_usuario(
        self,
        canal_id: int,
        autor: str,
        texto: str
    ):

        self.historicos[canal_id].append({
            "role": "user",
            "content": f"{autor}: {texto}"
        })

    def adicionar_assistente(
        self,
        canal_id: int,
        resposta: str
    ):

        self.historicos[canal_id].append({
            "role": "assistant",
            "content": resposta
        })

    def obter(self, canal_id: int) -> list[dict]:

        return list(self.historicos[canal_id])

    def limpar(self, canal_id: int):

        self.historicos.pop(canal_id, None)

    def montar_mensagens(
        self,
        canal_id: int,
        system_prompt: str,
        limite_caracteres: int
    ) -> list[dict]:

        mensagens = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        espaco = limite_caracteres - len(system_prompt)

        selecionadas = []

        historico = self.obter(canal_id)

        for mensagem in reversed(historico):

            tamanho = len(mensagem["content"])

            if tamanho > espaco:
                continue

            selecionadas.append(mensagem)

            espaco -= tamanho

        selecionadas.reverse()

        mensagens.extend(selecionadas)

        return mensagens
