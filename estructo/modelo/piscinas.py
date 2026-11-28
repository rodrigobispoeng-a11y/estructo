"""PS.3: paredes de concreto e piscinas no modelo do pavimento. Sem Qt e sem cálculo (o cálculo é `estructo.piscinas`).

Pedido do Eng. Rodrigo (28/11/2026 14h11 Cuiabá): «o detalhamento de piscinas é lançado no modelador como paredes e
lajes, com desnível, escadas, enchimentos (volumes sem função estrutural, como alvenarias, para representar bancos)».

- `Parede`: parede de concreto armado lançada por uma linha (a linha média, como o eixo do muro). Topo na cota da
  planta menos `dfs` (positivo para baixo, a convenção do DFS da viga) e `altura` do topo para baixo, até a face
  inferior da laje de fundo (a parede inclui a espessura da laje, como a viga inclui a da laje no TQS).
- `Piscina`: o conjunto que se calcula junto: as paredes e as lajes de fundo (lajes comuns do modelador; desnível =
  rebaixo da laje), as escadas e os enchimentos (objetos de volumetria com `peso_especifico` > 0, que viram carga
  na laje), o nível d'água interno e o solo em volta.
- O solo herda o empuxo do edifício (`Edificio.empuxo`, os padrões do MuroCalc); a piscina sobrepõe campo a campo.

Comandos: os genéricos (`comandos.criar`, `alterar`, `apagar`) pelos tipos "Parede" e "Piscina" (`LISTAS`).
Unidades: m, kN, kPa, kN/m³; ângulos em rad (ADR-0001).
"""
from __future__ import annotations

import itertools
import math
import uuid
from dataclasses import dataclass, field
from typing import Any


def _novo_id() -> str:
    return str(uuid.uuid4())


@dataclass
class Parede:
    nome: str = "PA1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # linha média (m, planta)
    espessura: float = 0.20            # m
    altura: float = 1.65               # m, do topo à face inferior da laje de apoio
    dfs: float = 0.0                   # m, desnível do topo, positivo para baixo da cota da planta
    fck: float | None = None           # MPa; None = o do edifício
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class Piscina:
    nome: str = "PIS1"
    id: str = field(default_factory=_novo_id)
    paredes: list[str] = field(default_factory=list)        # ids das paredes
    lajes: list[str] = field(default_factory=list)          # ids das lajes de fundo (desnível pelo rebaixo)
    escadas: list[str] = field(default_factory=list)        # ids das escadas (carga no fundo, D-819)
    enchimentos: list[str] = field(default_factory=list)    # ids dos objetos de volumetria com peso (bancos)
    folga_agua: float = 0.10           # m: nível d'água interno abaixo do topo da parede mais baixa (extravasor)
    desnivel_terreno: float = 0.0      # m: topo do aterro abaixo da cota da planta (positivo para baixo)
    nivel_agua_externo: float | None = None   # m, cota absoluta do lençol; None = o do edifício
    gama: float | None = None          # kN/m³ do aterro; None = o do edifício
    gama_sat: float | None = None      # kN/m³; None = o do edifício (ou o critério muros_gama_sat)
    phi: float | None = None           # rad; None = o do edifício
    sobrecarga: float | None = None    # kPa no terreno; None = o do edifício
    tensao_admissivel: float = 150.0   # kPa: para o kv de Bowles (D-816) e a conferência das tensões no solo
    kv: float | None = None            # kN/m³; None = Bowles com a tensão admissível
    fck: float | None = None           # MPa; None = o do edifício
    revisao: int = 0


def construir_parede(dados: dict[str, Any], construir) -> Parede:
    from estructo.modelo.elementos import _geometria_do_arquivo
    return construir(Parede, _geometria_do_arquivo(dados), "parede")


def construir_piscina(dados: dict[str, Any], construir) -> Piscina:
    return construir(Piscina, dados, "piscina")


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validar_parede(p: Parede, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    erros = []
    pts = p.pontos if isinstance(p.pontos, list) else []
    ok = len(pts) >= 2 and all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(v) for v in q) for q in pts)
    if not ok or any(math.dist(a, b) < 1e-6 for a, b in itertools.pairwise(pts)):
        erros.append(Problema(ERRO, f"{base}.pontos", f"{p.nome}: a linha da parede precisa de dois pontos distintos ou "
                                                       "mais."))
    if not (_finito(p.espessura) and p.espessura > 0):
        erros.append(Problema(ERRO, f"{base}.espessura", f"{p.nome}: espessura deve ser positiva."))
    if not (_finito(p.altura) and p.altura > 0):
        erros.append(Problema(ERRO, f"{base}.altura", f"{p.nome}: altura deve ser positiva."))
    if not _finito(p.dfs):
        erros.append(Problema(ERRO, f"{base}.dfs", f"{p.nome}: desnível inválido."))
    return erros


def validar_piscina(pis: Piscina, pavimento, base: str) -> list:
    """Referências e faixas. A geometria que o cálculo não trata (D-810) sai na hora de calcular, na Central."""
    from estructo.modelo import AVISO, ERRO, Problema
    erros = []
    ids = {"paredes": {x.id for x in getattr(pavimento, "paredes", [])},
           "lajes": {x.id for x in pavimento.lajes},
           "escadas": {x.id for x in pavimento.escadas},
           "enchimentos": {x.id for x in pavimento.volumetria}}
    for campo, existentes in ids.items():
        faltam = [i for i in getattr(pis, campo) if i not in existentes]
        if faltam:
            erros.append(Problema(ERRO, f"{base}.{campo}", f"{pis.nome}: {campo} que não existem na planta ({len(faltam)})."))
    if not pis.lajes:
        erros.append(Problema(ERRO, f"{base}.lajes", f"{pis.nome}: a piscina precisa de ao menos uma laje de fundo."))
    if not pis.paredes:
        erros.append(Problema(AVISO, f"{base}.paredes", f"{pis.nome}: piscina sem paredes."))
    for campo, minimo in (("folga_agua", 0.0), ("tensao_admissivel", 1e-9)):
        v = getattr(pis, campo)
        if not (_finito(v) and v >= minimo):
            erros.append(Problema(ERRO, f"{base}.{campo}", f"{pis.nome}: {campo} inválido."))
    if pis.kv is not None and not (_finito(pis.kv) and pis.kv > 0):
        erros.append(Problema(ERRO, f"{base}.kv", f"{pis.nome}: kv deve ser positivo."))
    for v in getattr(pavimento, "volumetria", []):
        if v.id in pis.enchimentos and not (getattr(v, "peso_especifico", 0.0) or 0.0) > 0:
            erros.append(Problema(AVISO, f"{base}.enchimentos", f"{pis.nome}: o enchimento {v.nome} não tem peso "
                                                                "específico (não vira carga)."))
    return erros


def proximo_nome(lista, prefixo: str) -> str:
    usados = {x.nome for x in lista}
    k = 1
    while f"{prefixo}{k}" in usados:
        k += 1
    return f"{prefixo}{k}"
