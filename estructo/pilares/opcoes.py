"""Opções do dimensionamento de pilares lidas da Central de critérios (U.10e; regra do Eng. Rodrigo de 13/11/2026:
toda opção configurável, normativa ou de decisão do engenheiro, fica nos critérios, categoria Pilares).

`opcoes_dos_criterios` dá o valor efetivo de cada chave `pilares_*` no ponto pedido (escritório, edifício,
pavimento, elemento) e `OpcoesPilar.kw_lance()` / `kw_arranjo()` os repassam aos motores (`secoes_lance`,
`arranjos`, `transversal`). Sem Qt.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.pilares.arranjos import BITOLAS_PADRAO
from estructo.pilares.esbeltez import (
    CASO_D_MAIOR_EXTREMO,
    CASO_D_QUALQUER_EXTREMO,
    M1D_MIN_COEF,
)

NORMA_PADRAO = "NBR 6118:2023 + Emenda 2026"


def chave_bitola(bitola_mm: float) -> str:
    return "pilares_bitola_" + str(float(bitola_mm)).replace(".", "_")


@dataclass(frozen=True)
class OpcoesPilar:
    caso_d: str = CASO_D_MAIOR_EXTREMO
    altera_mb_tqs: bool = False
    m1d_min_coef: tuple[float, float] = M1D_MIN_COEF
    gama_f_max_m0: float = 1.5
    emenda_traspasse: bool = True
    fator_vertice: float = 1.25
    bitolas: tuple[float, ...] = BITOLAS_PADRAO

    def kw_lance(self) -> dict:
        """Argumentos de `secoes_lance.analisar_lance_pilar_padrao`."""
        return {"caso_d": self.caso_d, "altera_mb_tqs": self.altera_mb_tqs, "m1d_min_coef": self.m1d_min_coef}

    def kw_cortante(self) -> dict:
        """Argumentos de `transversal.cortante_modelo_i`."""
        return {"gama_f_max": self.gama_f_max_m0}

    def kw_arranjo(self) -> dict:
        """Argumentos de `arranjos.menor_arranjo` (inclui os do lance)."""
        return {"bitolas": self.bitolas, "emenda_traspasse": self.emenda_traspasse,
                "fator_vertice": self.fator_vertice, **self.kw_lance()}


def opcoes_dos_criterios(sobrescritas=(), norma: str = NORMA_PADRAO, **escopo) -> OpcoesPilar:
    """Opções efetivas no ponto dado (`edificio`, `pavimento`, `elemento` como em `criterios.valor_efetivo`)."""
    from estructo.criterios import valor_efetivo

    def v(chave):
        return valor_efetivo(chave, sobrescritas, norma, **escopo).valor

    bitolas = tuple(b for b in BITOLAS_PADRAO if v(chave_bitola(b)) >= 0.5)
    if not bitolas:
        raise ValueError("nenhuma bitola longitudinal disponível nos critérios de pilares")
    return OpcoesPilar(
        caso_d=CASO_D_QUALQUER_EXTREMO if v("pilares_alfa_b_caso_d") >= 0.5 else CASO_D_MAIOR_EXTREMO,
        altera_mb_tqs=v("pilares_m1d_min_altera_mb") >= 0.5,
        m1d_min_coef=(v("pilares_m1d_min_parcela_fixa"), v("pilares_m1d_min_parcela_h")),
        gama_f_max_m0=v("pilares_gama_f_max_m0"),
        emenda_traspasse=v("pilares_emenda_traspasse") >= 0.5,
        fator_vertice=v("pilares_tolerancia_vertice"),
        bitolas=bitolas)
