"""As fixações e as vedações das telhas e dos painéis (AS.2z6), pelos manuais de instalação do fabricante: o parafuso de cada apoio, onde ele entra, a costura,
as fitas, a massa, os limites e as dobras dos acabamentos. Medidas em mm. Sem Qt.

Fontes, da Kingspan Isoeste: Manual de Instalação da telha TP-40, v08; da Isotelha Trapezoidal, v09; do Painel Isofachada (horizontal e vertical); do Isofachada RB, v14.
O que é conta (quantos parafusos bastam para a sucção) fica em `aco.fixadores_telha`; aqui está o que se desenha."""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo import produtos_fechamento as pr

TP40, ISOTELHA = "Kingspan Isoeste, telha TP-40, v08", "Kingspan Isoeste, Isotelha Trapezoidal, v09"
ISOFACHADA, ISOFACHADA_RB = "Kingspan Isoeste, Painel Isofachada", "Kingspan Isoeste, Isofachada RB, v14"
ONDA_BAIXA, ONDA_ALTA = "onda baixa", "onda alta"


@dataclass(frozen=True)
class Parafuso:
    texto: str
    compr: float              # mm, debaixo da cabeça à ponta
    d: float = 5.5            # mm


NA_ONDULADA = Parafuso('PFS 10-16x3/4"', 19.0, 4.8)                                # Ananda
NA_TRAPEZOIDAL = Parafuso('PFS 12-14x3/4"', 19.0)
COSTURA = Parafuso('PFS 1/4"-14x7/8"', 22.0, 6.3)
# pela crista da Isotelha, pela espessura do isolante (m)
NA_ISOTELHA = {0.020: Parafuso('PFS 12-14x3.1/4"', 83.0), 0.030: Parafuso('PFS 12-14x4"', 102.0), 0.050: Parafuso('PFS 12-14x5"', 127.0), 0.070: Parafuso('PFS 12-14x6"', 152.0),
               0.100: Parafuso("PFS 12-14x172 mm", 172.0)}
PELO_NUCLEO = {0.030: Parafuso('PFS 12-14x2.3/8"', 60.0), 0.050: Parafuso('PFS 12-14x3.1/4"', 83.0)}                                   # Ananda, as outras termoacústicas
NO_CLIPE = Parafuso('PFS 12-14x1.1/2"', 38.0)
# que atravessa o painel: na ponta cortada e no rufo do Isofachada
PASSANTE = {0.050: Parafuso('PFS 12-14x3.1/4"', 83.0), 0.070: Parafuso('PFS 12-14x4"', 102.0), 0.100: Parafuso('PFS 12-14x5"', 127.0)}
# no encaixe do Isofachada RB, que não leva clipe
NO_ENCAIXE_RB = {0.050: Parafuso('PFS 12-14x2"', 51.0), 0.070: Parafuso('PFS 12-14x3.1/4"', 83.0), 0.100: Parafuso('PFS 12-14x5"', 127.0)}
NA_EMENDA_RB = {0.050: Parafuso('PFS 12-14x2.1/4"', 57.0), 0.070: Parafuso('PFS 12-14x3.1/4"', 83.0), 0.100: Parafuso('PFS 12-14x5"', 127.0)}     # de cabeça chata com asa; no outro, o passante

CADA_COSTURA, CADA_REBITE, CADA_BUCHA, CADA_EMENDA = 500.0, 200.0, 500.0, 500.0
CADA_NA_LONGARINA = 1000.0                        # o rufo na estrutura
CADA_NO_TRANSPASSE = 100.0                        # o parafuso de um rufo no outro
FITA_DA_COSTURA, FITA_DO_TRANSPASSE = "FITA TACKY 9,5 mm", "FITA TACKY 22,2 mm"
MASSA = "MASSA VEDANTE"
REBITE = "REBITE POP 4,0x15 mm"
DO_TRANSPASSE, DO_RUFO = 250.0, 200.0             # das telhas, no apoio; de um rufo sobre o outro
BARRA_DO_RUFO = 3000.0
PINGADEIRA, BAINHA, GRAUS_DA_PINGADEIRA = 20.0, 10.0, 135.0
MESA, MESA_NO_TRANSPASSE, MESA_DO_PAINEL, MESA_NA_EMENDA = 40.0, 80.0, 70.0, 127.0                # a menor largura do apoio
FRESTA_DA_EMENDA = 35.0                           # entre os painéis, no perfil de alumínio
ALEM_DO_PAINEL = 300.0                            # do apoio à ponta do painel
ABA_DO_U, CANTONEIRA = 19.0, 50.0                 # do perfil U do piso; do canto
DO_CLIPE = 100.0                                  # comprimento desenhado; o manual não o cota


MENOR_PAINEL = 0.030         # m: abaixo disto o encaixe com o clipe não cabe


def do_isofachada(produto) -> bool:
    return produto.linha == pr.ISOTERMICO and "Isofachada" in produto.nome


def com_detalhe(produto, variante) -> bool:
    """O painel de que os manuais tratam, com espessura para o encaixe caber."""
    return do_isofachada(produto) and (variante.nucleo or variante.e) >= MENOR_PAINEL


def rb(produto) -> bool:
    return do_isofachada(produto) and "RB" in produto.nome.split()


def da_isotelha(produto) -> bool:
    return produto.linha == pr.TERMICA and "Isotelha trapezoidal" in produto.nome


def onde(produto) -> str:
    """A onda em que entra o parafuso do apoio: a Isotelha prende pela crista, com o isolante embaixo dela."""
    return ONDA_ALTA if da_isotelha(produto) else ONDA_BAIXA


def no_apoio(produto, variante) -> Parafuso | None:
    """O parafuso da telha no apoio; None quando o manual não a cobre."""
    if produto.linha not in (pr.TELHA, pr.TERMICA):
        return None
    if variante.nucleo:
        n = round(variante.nucleo, 3)
        if da_isotelha(produto):
            return NA_ISOTELHA.get(n) or _pela_espessura(variante.nucleo + produto.altura)
        return PELO_NUCLEO.get(n) or _pela_espessura(variante.nucleo)
    return NA_TRAPEZOIDAL if produto.crista else NA_ONDULADA


def _pela_espessura(m: float) -> Parafuso:
    return Parafuso("PFS PELA ESPESSURA DA TELHA", 1000 * m + 30.0)


def do_painel(tabela: dict, variante) -> Parafuso:
    """O da espessura do painel ou, entre duas do manual, o da maior."""
    e = variante.nucleo or variante.e
    return next((p for k, p in sorted(tabela.items()) if k >= e - 1e-4), None) or Parafuso("PFS PELA ESPESSURA DO PAINEL", 1000 * e + 30.0)


def costura_no_transpasse(produto) -> int:
    """Os parafusos de costura de cada telha na onda alta do transpasse longitudinal."""
    return 4 if da_isotelha(produto) else 3


def maior_balanco(produto) -> float:
    """O maior trecho livre no beiral."""
    return 200.0 if fonte(produto) == TP40 else 300.0


def menor_inclinacao(produto) -> float:
    return 0.06 if da_isotelha(produto) else 0.0


def fonte(produto) -> str:
    """O manual que trata do produto, ou nada."""
    if rb(produto):
        return ISOFACHADA_RB
    if do_isofachada(produto):
        return ISOFACHADA
    if da_isotelha(produto):
        return ISOTELHA
    return TP40 if produto.linha == pr.TELHA and produto.crista else ""


# --- acabamentos do Isofachada, em pontos (x para fora, y para cima) a partir do canto de dentro do painel -----------------------------------------------
def perfil_do_pe(e: float) -> list[tuple[float, float]]:
    """O do painel que começa suspenso: 30 por dentro, a espessura, 30 por fora e a pingadeira de 20."""
    return [(0.0, 30.0), (0.0, 0.0), (e, 0.0), (e, -20.0), (e, 30.0)]


def perfil_do_alto(e: float) -> list[tuple[float, float]]:
    """O do topo: 50 por dentro, a tampa 20 maior que o painel, 100 por fora, 20 de volta e 20 para cima."""
    return [(0.0, -50.0), (0.0, 0.0), (e + 20.0, 0.0), (e + 20.0, -100.0), (e, -100.0), (e, -80.0)]


def desenvolvimento(pontos, bainhas: int = 0) -> float:
    """A largura da chapa antes das dobras, com as bainhas de 10. O trecho que volta sobre si mesmo conta duas vezes."""
    from math import dist
    return sum(dist(a, b) for a, b in zip(pontos, pontos[1:])) + bainhas * BAINHA
