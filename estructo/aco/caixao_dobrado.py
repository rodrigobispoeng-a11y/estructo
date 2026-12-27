"""MET.9d: caixão de dois U ou Ue dobrados iguais, soldados ponta com ponta das mesas: geometria e flambagem elástica (NBR 14762:2010,
9.7.2, 9.8.2 e 9.7.5). mm e MPa. Sem Qt.

Com solda contínua a seção é fechada e é analisada inteira nas faixas finitas (casos d da Tabela 9 e c da Tabela 12). Com solda intermitente
a norma manda tomar a flambagem local de cada perfil isolado; aqui também a distorcional dele, entre um cordão e outro (D-3067).
As contas de resistência são as de `estructo.aco.dobrados`; a da solda das juntas está aqui (10.2), com as forças de `aco.perfil_mef`.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import faixas_finitas as ff
from estructo.aco import ligacoes as lg
from estructo.aco import perfis_dobrados as pd
from estructo.aco.barras import Passo
from estructo.aco.materiais import Aco
from estructo.aco.perfis_dobrados import LinhaMedia

T_MAXIMA_DA_SOLDA = 4.75e-3                                              # 10.2.1; acima vale a NBR 8800 (m)


def perfil_isolado(forma: str, h: float, b: float, t: float, d: float, raio: float, **malha) -> LinhaMedia:
    """O perfil da esquerda, com a alma em x = 0; `b` é a mesa de um perfil e a junta fica em x = b − t/2."""
    return pd.perfil_dobrado(pd.METADE[forma], h, b, t, d, raio, **malha)


def linha_fechada(forma: str, h: float, b: float, t: float, d: float, raio: float, **malha) -> LinhaMedia:
    """Linha média da caixa: os dois perfis e a solda. Nos U, as pontas das mesas se encontram; nos Ue, a solda liga as costas dos
    enrijecedores onde acaba a dobra."""
    um = perfil_isolado(forma, h, b, t, d, raio, **malha)
    nos, n, junta = np.array(um.nos), len(um.nos), b - t / 2
    outro = nos * (-1, 1) + (2 * junta, 0)
    if forma == pd.CAIXA_U:                                              # as pontas são o mesmo nó
        novo = {0: 0, n - 1: n - 1} | {i: n - 1 + i for i in range(1, n - 1)}
        paredes = [*um.paredes, *((novo[i], novo[j], t) for i, j, t in um.paredes)]
        return LinhaMedia((*um.nos, *map(tuple, outro[1:-1])), tuple(paredes), um.vertices, t)
    no_enrijecedor = [i for i in range(n) if abs(nos[i, 0] - (b - t)) < 1e-6]
    baixo = min(no_enrijecedor, key=lambda i: nos[i, 1])
    alto = max(no_enrijecedor, key=lambda i: nos[i, 1])
    paredes = [*um.paredes, *((n + i, n + j, t) for i, j, t in um.paredes), (baixo, n + baixo, t), (alto, n + alto, t)]
    return LinhaMedia((*um.nos, *map(tuple, outro)), tuple(paredes), um.vertices, t)


def torcao(h: float, b: float, t: float, raio: float) -> float:
    """J da caixa fechada (Bredt, mais a parcela aberta das paredes), sem contar os enrijecedores."""
    rm = raio + t / 2
    area = (2 * b - t) * (h - t) - (4 - math.pi) * rm ** 2
    perimetro = 2 * (2 * b + h - 2 * t) - (8 - 2 * math.pi) * rm
    return 4 * area ** 2 * t / perimetro + perimetro * t ** 3 / 3


def criticos(forma: str, h: float, b: float, t: float, d: float, raio: float, continua: bool, caso: str) -> ff.Criticos:
    """Tensões críticas na fibra mais comprimida; `caso` como em `dobrados`: "N", "x+" ou "y+" (a caixa é simétrica)."""
    if caso == "N":
        tensao = ff.Tensao(1.0)
    elif caso[0] == "x":                                                 # compressão em cima; y = 0 no eixo da mesa de baixo
        tensao = ff.Tensao(-(h - t) / h, 0.0, 2 / h)
    else:                                                                # a alma da esquerda comprimida, zero na junta
        tensao = ff.Tensao((b - t / 2) / b, -1 / b, 0.0)
    if not continua:
        return ff.criticos(perfil_isolado(forma, h, b, t, d, raio), tensao)
    linha = linha_fechada(forma, h, b, t, d, raio, por_face=6, por_dobra=2)
    secao, maior = ff.Secao(linha.nos, linha.paredes, tensao), max(h, 2 * b)
    # o modo da mesa que se move com o enrijecedor no meio também é mínimo da curva: vale o menor deles, como local
    minimos = ff._minimos(secao.fator, np.geomspace(maior / 10, 10 * maior, 30))
    if not minimos:
        return ff.Criticos(ff.Critico(secao.fator(maior), maior, ff.SEM_MINIMO), None)
    onda, fator = min(minimos, key=lambda m: m[1])
    return ff.Criticos(ff.Critico(fator, onda, ff.MINIMO), None)



def conferir_solda(forma: str, t: float, re: float, aco: Aco, longitudinal: float, lateral: float, vertical: float, momento: float,
                   fw: float) -> tuple[lg.Conferencia, ...]:
    """Uma junta do caixão, por metro de cordão: forças em kN/m, `momento` (que dobra a junta) em kN·m/m, `t` e o raio externo `re` em mm.

    Dois U: topo com penetração total, garganta igual à chapa (10.2.2). Dois Ue: solda entre as duas dobras, rente à face das mesas (10.2.4). O
    momento vira tensão normal na garganta, como numa chapa (D-3191)."""
    if forma == pd.CAIXA_U:
        normal = lateral + 6 * momento / (t / 1000)
        corte = math.hypot(longitudinal, vertical)
        n_rd, v_rd = t * aco.fy / 1.10, t * min(0.6 * fw / 1.25, 0.6 * aco.fy / 1.10)
        return (lg.Conferencia("Solda de topo, normal ao cordão", "10.2.2-a", normal, n_rd, "kN/m", passos=(
                    Passo("tef", t, "mm"), Passo("fy", aco.fy, "MPa"), Passo("γ", 1.10))),
                lg.Conferencia("Solda de topo, cisalhamento", "10.2.2-b", corte, v_rd, "kN/m", passos=(
                    Passo("tef", t, "mm"), Passo("fw", fw, "MPa"), Passo("fy", aco.fy, "MPa"))),
                lg.Conferencia("Solda de topo, normal e cisalhamento somados", "D-3191", math.hypot(normal / n_rd, corte / v_rd), 1.0, ""))
    tef = (0.5 if re <= 12.5 else 0.37) * re
    normal = math.hypot(lateral + 6 * momento / (tef / 1000), vertical)
    n_rd, v_rd = 0.83 * t * aco.fu / 1.65, 0.75 * t * aco.fu / 1.80
    passos = (Passo("tef", tef, "mm"), Passo("t", t, "mm"), Passo("fu", aco.fu, "MPa"))
    saida = [lg.Conferencia("Metal-base, força normal ao cordão", "10.2.4-a", normal, n_rd, "kN/m", passos=passos),
             lg.Conferencia("Metal-base, força ao longo do cordão", "10.2.4-b", longitudinal, v_rd, "kN/m", passos=passos),
             lg.Conferencia("Metal-base, normal e ao longo somadas", "D-3191", math.hypot(normal / n_rd, longitudinal / v_rd), 1.0, "")]
    if t > 2.5:
        saida.append(lg.Conferencia("Metal da solda", "10.2.4-c", math.hypot(normal, longitudinal), 0.75 * tef * fw / 1.65, "kN/m", passos=(
            *passos, Passo("fw", fw, "MPa"))))
    return tuple(saida)
