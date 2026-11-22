"""Paredes pré-definidas para a carga linear (frente de cargas, 22/11/2026, pedido do Eng. Rodrigo; D-463).

O usuário escolhe a parede e informa só a altura; a carga linear sai de peso × altura:

    q (kN/m) = γ_parede (kN/m²) × h (m)

Pesos por área de parede da NBR 6120:2019 (tabela de pesos de alvenarias, Tabela 2, coluna de 2 cm de revestimento por
face). Simplificação do escritório (22/11/2026): só paredes de 14 cm e 19 cm, cerâmicas ou de concreto, com 2 cm de
revestimento em cada lado, e PIOR CASO: linhas de alvenaria ESTRUTURAL (decisão do Eng. Rodrigo, D-463). Os valores são
citados pelo número (não se reproduz o texto da norma):

- bloco cerâmico 14 cm → 2,7 kN/m² (vazado com paredes maciças, o maior dos cerâmicos de 14 cm);
- bloco cerâmico 19 cm → 3,1 kN/m² (vazado com paredes vazadas, único cerâmico estrutural de 19 cm);
- bloco de concreto vazado, classes A e B: 14 cm → 2,7 kN/m²; 19 cm → 3,4 kN/m².

Acrescentados no mesmo dia (pedido do Eng. Rodrigo): NBR 6120:2019, Tabela 3 (divisórias e caixilhos): drywall
0,5 kN/m²; caixilho de alumínio 0,2, de ferro 0,3 e de piso a piso (h ≤ 4,0 m) 0,5 kN/m²; e o parapeito, em bloco de
concreto de 19 cm (3,4 kN/m², Tabela 2) com altura padrão de 1,10 m.

A carga lançada guarda a escolha em `origem` ({"alvenaria": código, "altura": m, "peso": kN/m², "fonte": ...}), para
a janela reabrir com a mesma parede e a mesma altura; mudar esta tabela depois não muda a carga já lançada.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

FONTE = "NBR 6120:2019, Tabela 2 (alvenaria estrutural, pior caso; 2 cm de revestimento por face)"
FONTE_DIVISORIAS = "NBR 6120:2019, Tabela 3 (divisórias e caixilhos)"
ALTURA_PADRAO = 2.80          # m, sugestão da janela para paredes (o usuário digita a do projeto)


@dataclass(frozen=True)
class Alvenaria:
    codigo: str
    descricao: str
    espessura_cm: float           # espessura nominal do bloco (sem revestimento)
    peso: float                   # kN/m² de parede, já com 2 cm de revestimento em cada face
    altura_padrao: float = ALTURA_PADRAO
    fonte: str = FONTE


ALVENARIAS = (
    Alvenaria("CER14", "Bloco cerâmico 14 cm", 14.0, 2.7),
    Alvenaria("CER19", "Bloco cerâmico 19 cm", 19.0, 3.1),
    Alvenaria("CON14", "Bloco de concreto 14 cm", 14.0, 2.7),
    Alvenaria("CON19", "Bloco de concreto 19 cm", 19.0, 3.4),
    Alvenaria("PARAP", "Parapeito, bloco de concreto 19 cm", 19.0, 3.4, 1.10),
    Alvenaria("DRY", "Drywall", 0.0, 0.5, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXALU", "Caixilho de alumínio", 0.0, 0.2, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXFER", "Caixilho de ferro", 0.0, 0.3, fonte=FONTE_DIVISORIAS),
    Alvenaria("CXPP", "Caixilho de piso a piso (h ≤ 4,0 m)", 0.0, 0.5, fonte=FONTE_DIVISORIAS),
)
POR_CODIGO = {a.codigo: a for a in ALVENARIAS}


def alvenaria(codigo: str) -> Alvenaria:
    try:
        return POR_CODIGO[codigo]
    except KeyError:
        raise ValueError(f"parede desconhecida: {codigo}") from None


def carga_linear(codigo: str, altura: float) -> float:
    """q = γ × h (kN/m), altura em metros (positiva e finita)."""
    if not (isinstance(altura, (int, float)) and math.isfinite(altura) and altura > 0.0):
        raise ValueError("a altura da parede precisa ser positiva")
    a = alvenaria(codigo)
    if codigo == "CXPP" and altura > 4.0:
        raise ValueError("caixilho de piso a piso só até 4,0 m de altura (NBR 6120:2019, Tabela 3)")
    return a.peso * float(altura)


def origem(codigo: str, altura: float) -> dict:
    a = alvenaria(codigo)
    return {"alvenaria": a.codigo, "altura": float(altura), "peso": a.peso, "fonte": a.fonte}


def descricao(codigo: str, altura: float) -> str:
    """«Bloco cerâmico 14 cm, h = 2,80 m» (vírgula decimal, como os campos da tela)."""
    return f"{alvenaria(codigo).descricao}, h = {altura:.2f} m".replace(".", ",")


def da_origem(origem_carga) -> tuple[str, float] | None:
    """(código, altura) se a carga veio de uma parede pré-definida; None se não."""
    if isinstance(origem_carga, dict) and origem_carga.get("alvenaria") in POR_CODIGO:
        try:
            return origem_carga["alvenaria"], float(origem_carga.get("altura", 0.0))
        except (TypeError, ValueError):
            return None
    return None
