"""Modelos de vista e arranjo das janelas do modelador (D.2M, pedidos MOD-05, MOD-06 e VIS-03). Sem Qt.

Como os modelos de vista do Revit: cada janela (planta, 3D, elevação) usa um modelo com o que
aparece e como aparece. Os três modelos iniciais (modelagem, fôrmas, verificação) podem ser
editados e copiados por projeto. Só apresentação: nada aqui muda o modelo estrutural.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ARRANJOS_MODELADOR = ("Só planta", "Planta e 3D", "Planta e elevação", "Planta, 3D e elevação")   # J.5: as três
ARRANJO_PADRAO = "Planta e 3D"
TIPOS_JANELA = ("Planta", "3D", "Elevação")
ELEMENTOS_VISIVEIS = ("Pilares", "Vigas", "Lajes", "Fundações", "Eixos", "Cargas", "Furos", "Referências")
FUNDOS = ("Claro", "Escuro")
DETALHES = ("Baixo", "Médio", "Alto")


@dataclass
class ModeloVista:
    nome: str
    fundo: str = "Claro"
    detalhe: str = "Médio"
    elementos: list[str] = field(default_factory=lambda: list(ELEMENTOS_VISIVEIS))
    nomes: bool = True          # títulos dos elementos (P1, V3…)
    secoes: bool = False        # seções escritas junto do título
    cotas: bool = False
    notas: bool = False         # notas do padrão de títulos
    hachuras: bool = True       # hachura cinza-claro: vigas com desnível e pilares com variação de seção (planta)

    def validar(self) -> list[str]:
        erros = []
        if not self.nome.strip():
            erros.append("Modelo de vista sem nome.")
        if self.fundo not in FUNDOS:
            erros.append(f"{self.nome}: fundo '{self.fundo}' desconhecido.")
        if self.detalhe not in DETALHES:
            erros.append(f"{self.nome}: nível de detalhe '{self.detalhe}' desconhecido.")
        erros += [f"{self.nome}: elemento '{e}' desconhecido." for e in self.elementos if e not in ELEMENTOS_VISIVEIS]
        return erros


def modelos_iniciais() -> list[ModeloVista]:
    return [
        # secoes=True: a planta passou a obedecer ao modelo (10/11/2026) e a modelagem mostra a seção junto do título
        ModeloVista("Modelagem", "Escuro", "Médio", list(ELEMENTOS_VISIVEIS), nomes=True, secoes=True),
        ModeloVista("Fôrmas", "Claro", "Alto", ["Pilares", "Vigas", "Lajes", "Eixos", "Furos"],
                    nomes=True, secoes=True, cotas=True, notas=True,
                    hachuras=False),          # 23/11/2026 10h26 (Eng. Rodrigo): sem hachuras nem cargas por padrão
        ModeloVista("Verificação", "Claro", "Baixo", ["Pilares", "Vigas", "Lajes", "Fundações", "Cargas"],
                    nomes=True, secoes=True),
    ]


def janelas_do_arranjo(arranjo: str) -> tuple[str, ...]:
    if arranjo not in ARRANJOS_MODELADOR:
        raise ValueError(f"arranjo desconhecido: {arranjo}")
    return {"Só planta": ("Planta",), "Planta e 3D": ("Planta", "3D"),
            "Planta e elevação": ("Planta", "Elevação"),
            "Planta, 3D e elevação": ("Planta", "3D", "Elevação")}[arranjo]


def modelo_padrao_da_janela(tipo: str) -> str:
    """Modelo inicial de cada janela: a planta e o 3D para modelar; a elevação mostra as fôrmas."""
    return "Fôrmas" if tipo == "Elevação" else "Modelagem"


def validar_modelos(modelos: list[ModeloVista]) -> list[str]:
    erros = [e for m in modelos for e in m.validar()]
    nomes = [m.nome for m in modelos]
    erros += [f"Modelo de vista '{n}' repetido." for n in sorted({n for n in nomes if nomes.count(n) > 1})]
    if not modelos:
        erros.append("O projeto precisa de pelo menos um modelo de vista.")
    return erros
