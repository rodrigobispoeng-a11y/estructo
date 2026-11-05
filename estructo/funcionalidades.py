"""Funcionalidades por projeto (ADR-0003, ACESSO-FERRAMENTAS 3.12), item D.2B.6. Sem Qt.

Concreto armado está sempre ligado. As demais se ligam por projeto; o que está desligado sai do
ribbon e aparece na busca com a oferta de ativar. Projeto novo começa só com o essencial do
escopo inicial (vigas, pilares, lajes maciças) e com incêndio, que o projeto já pede (TRRF, C.8).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Funcionalidade:
    chave: str
    nome: str
    descricao: str
    obrigatoria: bool = False


CATALOGO: tuple[Funcionalidade, ...] = (
    Funcionalidade("concreto_armado", "Concreto armado", "Vigas, pilares, lajes maciças e fundações diretas.", True),
    Funcionalidade("incendio", "Incêndio", "TRRF e verificação em situação de incêndio (NBR 15200)."),
    Funcionalidade("protensao", "Protensão", "Cabos, perdas e dimensionamento de elementos protendidos."),
    Funcionalidade("fundacoes_profundas", "Fundações profundas", "Estacas, tubulões e blocos sobre estacas."),
    Funcionalidade("lajes_nervuradas", "Lajes nervuradas e treliçadas", "Nervuras, capitéis e lajes pré-fabricadas."),
    Funcionalidade("pre_moldados", "Pré-moldados", "Elementos pré-moldados e ligações."),
    Funcionalidade("alvenaria_estrutural", "Alvenaria estrutural", "Paredes de alvenaria estrutural."),
    Funcionalidade("sismo", "Sismo", "Ações sísmicas (NBR 15421)."),
    Funcionalidade("instalacoes", "Instalações", "Furos, shafts, tubos e interferências."),
    Funcionalidade("mista", "Mista aço-concreto", "Elementos mistos de aço e concreto."),
)
POR_CHAVE = {f.chave: f for f in CATALOGO}
OBRIGATORIAS = tuple(f.chave for f in CATALOGO if f.obrigatoria)
PADRAO_PROJETO_NOVO = ("incendio",)   # além das obrigatórias


def ligadas(escolhidas) -> set[str]:
    """Funcionalidades efetivamente ligadas: as obrigatórias mais as escolhidas conhecidas."""
    if not isinstance(escolhidas, (list, tuple, set)):
        return set(OBRIGATORIAS)
    return set(OBRIGATORIAS) | {c for c in escolhidas if isinstance(c, str) and c in POR_CHAVE}


def nome(chave: str) -> str:
    return POR_CHAVE[chave].nome if chave in POR_CHAVE else chave
