"""MET.9d: caixão de dois U ou Ue dobrados iguais, soldados ponta com ponta das mesas: geometria e flambagem elástica (NBR 14762:2010,
9.7.2, 9.8.2 e 9.7.5). mm e MPa. Sem Qt.

Com solda contínua a seção é fechada e é analisada inteira nas faixas finitas (casos d da Tabela 9 e c da Tabela 12). Com solda intermitente
a norma manda tomar a flambagem local de cada perfil isolado; aqui também a distorcional dele, entre um cordão e outro (D-3067).
As contas de resistência são as de `estructo.aco.dobrados`.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import faixas_finitas as ff
from estructo.aco import perfis_dobrados as pd
from estructo.aco.perfis_dobrados import LinhaMedia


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

