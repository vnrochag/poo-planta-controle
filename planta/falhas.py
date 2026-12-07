"""Falhas programadas de atuadores com comandos válidos em vigor."""

from dataclasses import dataclass


CENARIOS = {
    "bomba-travada-desligada": {"bomba": 0.0},
    "bomba-travada-ligada": {"bomba": 100.0},
    "aquecedor-travado-desligado": {"aquecedor": 0.0},
    "aquecedor-travado-ligado": {"aquecedor": 100.0},
    "ambos-travados-desligados": {"bomba": 0.0, "aquecedor": 0.0},
    "ambos-travados-ligados": {"bomba": 100.0, "aquecedor": 100.0},
}


DURACOES_MENU = (80, 30, 65, 35, 80, 35)
ROTULOS_MENU = (
    "Bomba travada desligada",
    "Bomba travada ligada",
    "Aquecedor travado desligado",
    "Aquecedor travado ligado",
    "Bomba e aquecedor travados desligados",
    "Bomba e aquecedor travados ligados",
)


def escolher_falha():
    escolhas = list(zip(CENARIOS, DURACOES_MENU, ROTULOS_MENU, strict=True))
    print("0 — Operação normal")
    for numero, (_, _, rotulo) in enumerate(escolhas, start=1):
        print(f"{numero} — {rotulo}")

    while True:
        try:
            opcao = input("Selecione [0]: ").strip()
        except EOFError:
            return None
        if opcao in ("", "0"):
            return None
        if opcao in "123456" and len(opcao) == 1:
            tipo, duracao, _ = escolhas[int(opcao) - 1]
            return FalhaAtuador(tipo, inicio=30, duracao=duracao)
        print("Digite um número de 0 a 6.")


@dataclass(frozen=True)
class FalhaAtuador:
    tipo: str
    inicio: int
    duracao: int

    def __post_init__(self):
        if self.tipo not in CENARIOS:
            raise ValueError("tipo de falha desconhecido")
        if any(type(x) is not int or x < 1 for x in (self.inicio, self.duracao)):
            raise ValueError("início e duração da falha devem ser inteiros positivos")

    def ativa(self, ciclo):
        return self.inicio <= ciclo < self.inicio + self.duracao

    def aplicar(self, atuadores):
        """Calcula a potência aplicada sem alterar a solicitação aceita."""
        return {**atuadores, **CENARIOS[self.tipo]}
