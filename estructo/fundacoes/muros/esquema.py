"""P.12b9a: seção transversal ESQUEMÁTICA do muro da calculadora, para conferir os dados enquanto são digitados
(pedido do Eng. Rodrigo de 29/11/2026, RV-845). Sem Qt: só a geometria, em m, na convenção do motor do MuroCalc
(`motor/secao.py`): x a partir da face externa da ponta, y a partir do fundo da base; face livre do fuste vertical em
x = a; face do aterro de (a + t_base, h) a (a + t_topo, H) (hipótese D-08 do app).

É um esquema de dados, não um desenho do modelo nem resultado: as estacas aparecem cortadas (comprimento simbólico) e
o aterro e a sobrecarga são os da obra pronta. Cada cota leva a chave do campo da calculadora (`Cota.chave`), para a
tela destacar a cota do campo em edição.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo.muros import FOLGA_ESTACA_BORDA

Ponto = tuple[float, float]


@dataclass(frozen=True)
class Cota:
    chave: str                 # o campo da calculadora (altura, altura_base, largura_base, ponta, espessura_topo…)
    a: Ponto
    b: Ponto
    lado: str                  # "esquerda", "direita", "acima", "abaixo": para onde a linha de cota sai
    texto: str
    afastamento: float = 1.0   # em múltiplos do passo de cota da tela (as cotas de fora vão mais longe)


@dataclass
class Esquema:
    concreto: list[Ponto]                          # contorno da seção (base + fuste), anti-horário
    aterro: list[Ponto]                            # região do aterro (para a hachura)
    superficie: tuple[Ponto, Ponto]                # linha do terrapleno (com o β)
    frente: list[Ponto] | None = None              # solo à frente da ponta
    na: tuple[Ponto, Ponto] | None = None          # nível d'água (do fundo da base)
    sobrecarga: list[Ponto] = field(default_factory=list)      # pés das setas de q sobre o terrapleno
    texto_q: str = ""
    estacas: list[tuple[float, float, float, float]] = field(default_factory=list)   # (x0, y0, x1, y1) cortadas
    texto_estacas: str = ""
    cotas: list[Cota] = field(default_factory=list)
    caixa: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)   # x0, y0, x1, y1 do que é desenhado


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def esquema(d, unidade_q: str = "kPa", q_tela: float | None = None) -> Esquema:
    """O esquema dos `DadosMuroIsolado` (sem validar: desenha o que dá, para o engenheiro ver o erro). `q_tela`: a
    sobrecarga já na unidade da tela (`unidade_q`); None = a do dado, em kPa."""
    H, h, B, a = float(d.altura), float(d.altura_base), float(d.largura_base), float(d.ponta)
    tt, tb = float(d.espessura_topo), float(d.espessura_base)
    h = min(max(h, 0.0), H)
    concreto = [(0.0, 0.0), (B, 0.0), (B, h), (a + tb, h), (a + tt, H), (a, H), (a, h), (0.0, h)]
    if a <= 1e-9:
        concreto = [p for p in concreto if p != (0.0, h)]
    larg = max(B, a + max(tt, tb)) + 0.25 * H + 0.5                 # o aterro passa um pouco da base
    beta = float(getattr(d, "inclinacao_aterro", 0.0) or 0.0)
    x_sup = a + tt
    y_fim = H + (larg - x_sup) * math.tan(beta)
    superficie = ((x_sup, H), (larg, y_fim))
    pe = a + tb
    aterro = [(pe, h), (B, h), (B, 0.0), (larg, 0.0), (larg, y_fim), (x_sup, H)]
    e = Esquema(concreto, aterro, superficie)
    if d.sobrecarga and d.sobrecarga > 0:
        n = 5
        e.sobrecarga = [(x_sup + (larg - x_sup) * (i + 0.5) / n, H + (larg - x_sup) * (i + 0.5) / n * math.tan(beta))
                        for i in range(n)]
        e.texto_q = f"q = {_n(d.sobrecarga if q_tela is None else q_tela, 2)} {unidade_q}"
    if d.na_acima_do_fundo is not None:
        y = float(d.na_acima_do_fundo)
        e.na = ((pe if y >= h else B, y), (larg, y))
    sf = float(getattr(d, "solo_frente", 0.0) or 0.0)
    x_esq = -0.15 * H - 0.3
    if sf > 1e-9:
        e.frente = [(x_esq, 0.0), (0.0, 0.0), (0.0, min(sf, h)), (a, min(sf, h)), (a, sf), (x_esq, sf)]
    y_min = 0.0
    est = getattr(d, "estacas", None)
    xf = xt = 0.0
    if est is not None:
        r = float(est.diametro) / 2.0
        xf, xt = FOLGA_ESTACA_BORDA + r, B - FOLGA_ESTACA_BORDA - r
        comp = min(float(est.comprimento), max(0.35 * H, 1.0))        # cortadas: o comprimento real vai no texto
        y_min = -comp
        e.estacas = [(xf - r, -comp, xf + r, 0.0), (xt - r, -comp, xt + r, 0.0)]
        e.texto_estacas = (f"Ø{_n(100 * float(est.diametro), 0)} c/ {_n(float(est.espacamento))} m, "
                           f"L = {_n(float(est.comprimento))} m")
    pe = a + tb
    # embaixo: a corrente ponta | t na base | talão, depois os eixos das estacas, depois B (NBR 10126: as parciais
    # mais perto da peça, a total por fora)
    linha = 1.0
    x_h = x_esq if e.frente is not None else 0.0          # H por fora do solo à frente
    partes = [("ponta", 0.0, a, f"{_n(a)}"), ("espessura_base", a, pe, f"{_n(tb)}"), ("talao", pe, B, f"{_n(B - pe)}")]
    for chave, x0, x1, txt in partes:
        if x1 - x0 > 1e-9:
            e.cotas.append(Cota(chave, (x0, y_min), (x1, y_min), "abaixo", txt, linha))
    if est is not None:
        linha += 1.0
        e.cotas.append(Cota("estacas_eixos", (xf, y_min), (xt, y_min), "abaixo", f"e = {_n(xt - xf)}", linha))
    e.cotas += [
        Cota("largura_base", (0.0, y_min), (B, y_min), "abaixo", f"B = {_n(B)}", linha + 1.0),
        Cota("altura_base", (x_h, 0.0), (x_h, h), "esquerda", f"{_n(h)}", 1.0),
        Cota("altura", (x_h, 0.0), (x_h, H), "esquerda", f"H = {_n(H)}", 2.0),
        Cota("espessura_topo", (a, H), (a + tt, H), "acima", f"t = {_n(tt)}", 1.0),
    ]
    xs = [p[0] for p in concreto] + [larg, x_esq if e.frente else 0.0]
    ys = [y_min, H, y_fim] + ([float(d.na_acima_do_fundo)] if e.na else [])
    e.caixa = (min(xs), min(ys), max(xs), max(ys))
    return e
