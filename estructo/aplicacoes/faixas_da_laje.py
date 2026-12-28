"""TK.4f (D-3657): as barras de uma faixa da planta de armação da laje, mudadas fora do editor, de volta aos ferros dela. Sem Qt.

A faixa é refeita com as barras como estão: as iguais e igualmente espaçadas ficam numa faixa só; as outras, em faixas ao lado. O ferro guarda o jeito
do desenho dele (lugar da chamada, medidas escritas e C da aplicação, que andam com a diferença medida).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from estructo.aplicacoes import ferro_na_laje as fl
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho.comandos_documento import ComandoRecusado

IGUAL = 0.003             # m: o que o Tekla e o arredondamento mudam sozinhos
LIMITE = 0.010            # m: a ponta da faixa andou
VARIA = 0.2               # entre o maior e o menor vão de um espaçamento só
MAIS_FAIXAS = 6           # acima disto, a faixa não tem espaçamento nenhum
FICA = 6.0                # quanto o ferro que já estava na planta resiste a mudar de lugar (`fl.mais_livre`)


@dataclass
class Trecho:
    """Barras de um tipo só, igualmente espaçadas: uma faixa da planta."""
    tipo: tuple                                             # (bitola, aço, forma)
    barras: list                                            # índices, na ordem do lugar


def corridas(onde: list[float]) -> list[list[int]]:
    """As barras (o lugar de cada uma, em ordem) no menor número de grupos de espaçamento único. O vão bem maior que os outros separa dois grupos."""
    n = len(onde)
    vaos = [b - a for a, b in zip(onde, onde[1:])]
    if any(v <= 0.001 for v in vaos):
        raise ComandoRecusado("há duas barras no mesmo lugar")
    comum = sorted(vaos)[(len(vaos) - 1) // 2] if vaos else 0.0
    custo = [(0.0, 0)] + [(math.inf, 0)] * n                 # até a barra i: (custo, onde o último grupo começa)
    for i in range(n):
        menor, maior = math.inf, 0.0
        for j in range(i + 1, n + 1):
            if j > i + 1:
                menor, maior = min(menor, vaos[j - 2]), max(maior, vaos[j - 2])
                if maior - menor > VARIA * maior:
                    break
            c = custo[i][0] + 1.0 + (maior - menor if maior else 0.0) + (1.0 if maior > 1.6 * comum else 0.0)
            if c < custo[j][0] - 1e-9:
                custo[j] = c, i
    grupos, j = [], n
    while j:
        i = custo[j][1]
        grupos.append(list(range(i, j)))
        j = i
    return grupos[::-1]


def pontas(eixo, u, raio: float) -> tuple[float, float, float, float]:
    """(começo, fim, dobra do começo, dobra do fim) pelas faces externas, ao longo de `u`. `raio`: meia bitola."""
    k = max(range(len(eixo) - 1), key=lambda j: math.dist(eixo[j], eixo[j + 1]))
    if k > 1 or len(eixo) - 2 - k > 1:
        raise ComandoRecusado("a barra tem mais de uma dobra numa ponta; mude no detalhe")
    pernas = [math.dist(eixo[0], eixo[1]) if k else 0.0, math.dist(eixo[-2], eixo[-1]) if k < len(eixo) - 2 else 0.0]
    s = [fl.ao_longo(eixo[k], u), fl.ao_longo(eixo[k + 1], u)]
    if s[0] > s[1]:
        s, pernas = s[::-1], pernas[::-1]
    a, b = pernas
    return s[0] - (raio if a else 0.0), s[1] + (raio if b else 0.0), a + 2 * raio * bool(a), b + 2 * raio * bool(b)


def so_troca_de_bitola(f) -> str:
    """Por que neste ferro só a bitola pode mudar; vazio se tudo pode."""
    if f.por_nervura or f.grupos != 1:
        return "a faixa conta as nervuras; mude no detalhe"
    if f.comprimento_variavel:
        return "as barras da faixa têm comprimento variável; mude no detalhe"
    k, u = _reto(f)
    if k > 1 or len(f.pontos) - 2 - k > 1:
        return "a barra tem mais de uma dobra numa ponta; mude no detalhe"
    if min(abs(u[0]), abs(u[1])) > 1e-6 and f.comprimento_cm is not None:      # sem o C do cálculo, foi trazida do Tekla assim
        return "a barra do cálculo acompanha o lado inclinado da laje; mude no detalhe"
    return ""


def _reto(f) -> tuple[int, tuple[float, float]]:
    p = [tuple(map(float, q)) for q in f.pontos]
    k = max(range(len(p) - 1), key=lambda j: math.dist(p[j], p[j + 1]))
    return k, fl.direcao(p[k], p[k + 1])


def direcao_do_ferro(f) -> tuple[float, float]:
    return _reto(f)[1]


def trocar_bitola(f, bitola: float, aco: str) -> None:
    if not any(abs(b - bitola) < 1e-6 for b in fe.BITOLAS.get(aco, ())):
        raise ComandoRecusado(f"ø {bitola:g} não é bitola do CA-{aco[:2]}")
    if abs(float(f.bitola) - bitola) > 1e-6 and f.arcos in (None, []):
        f.arcos = fl.arcos_da(bitola)
    f.bitola, f.aco, f.pino = float(bitola), aco, None


def refazer(doc, o, trechos: list[Trecho], antes: list, agora: list, marcas: dict) -> tuple[list, list[str]]:
    """Os ferros que ficam no lugar de `o`, na planta `doc` [(objeto, índices das barras)], e o que conferir. `antes` e `agora`: os eixos das barras (m, no
    sistema da planta) que a faixa tinha e tem; `marcas`: {tipo: número}."""
    f, u = o.ferro, direcao_do_ferro(o.ferro)
    lado = [sum(fl.ao_lado(q, u) for q in p) / len(p) for p in agora]
    era = sorted(sum(fl.ao_lado(q, u) for q in p) / len(p) for p in antes)
    retos = [t for t in trechos if _na_direcao(agora[t.barras[0]], u)]
    limites, notas = _limites(f, u, retos, lado, era)
    maior = max(range(len(trechos)), key=lambda k: (trechos[k].tipo[2] < 0 and trechos[k] in retos, marcas[trechos[k].tipo] == f.marca, len(trechos[k].barras)))
    saida, feitos = [], copy.copy(doc)
    feitos.objetos = [q for q in doc.objetos if q.id != o.id]
    for k in sorted(range(len(trechos)), key=lambda k: k != maior):
        t = trechos[k]
        novo = copy.deepcopy(o)
        if k != maior:
            novo.id = dd._novo_id()
        eixos = [agora[i] for i in t.barras]
        if t in retos:
            trocar_bitola(novo.ferro, *t.tipo[:2])
            novo.ferro.marca = marcas[t.tipo]
            novo.ferro = _refeito(feitos, f, novo.ferro, u, eixos, antes, limites[retos.index(t)], k == maior)
        else:
            novo.ferro = fl.na_planta(feitos, marcas[t.tipo], eixos, t.tipo[0], t.tipo[1])
        feitos.objetos.append(novo)
        saida.append((novo, t.barras))
    return saida, notas


def _na_direcao(eixo, u) -> bool:
    _k, v, _t = fl.deitada(eixo)
    return abs(u[0] * v[1] - u[1] * v[0]) < 1e-3 and len(eixo) <= 4


def _limites(f, u, trechos: list[Trecho], lado: list[float], era: list[float]) -> tuple[list[tuple[float, float]], list[str]]:
    """(começo, fim) da faixa de cada trecho, na normal. As pontas de fora andam com a primeira e a última barra; as de dentro ficam no meio do vão entre
    dois trechos seguidos, ou meio espaçamento além da barra."""
    nominal = float(f.faixa[2])
    a, b = sorted(fl.ao_lado(tuple(map(float, p)), u) for p in f.faixa[:2])
    fila = sorted((lado[i], k) for k, t in enumerate(trechos) for i in t.barras)
    if not fila:
        return [], []
    if len(era) == 1:                                       # a faixa de uma barra é um ponto
        a, b = era[0] - nominal / 2, era[0] + nominal / 2
    anda = [fila[0][0] - era[0], fila[-1][0] - era[-1]]
    a, b = (v + (w if abs(w) > LIMITE else 0.0) for v, w in zip((a, b), anda))
    maior_vao = 2 * max([q - p for p, q in zip(era, era[1:])] or [nominal])
    saida, notas = [], []
    pontas_dos = [(lado[t.barras[0]], lado[t.barras[-1]]) for t in trechos]
    for k, (t, (p, q)) in enumerate(zip(trechos, pontas_dos)):
        meio = ((q - p) / (len(t.barras) - 1) if len(t.barras) > 1 else nominal) / 2
        i, j = fila.index((p, k)), fila.index((q, k))
        ini, fim = max(p - meio, a), min(q + meio, b)
        if i == 0:
            ini = a
        elif pontas_dos[fila[i - 1][1]][1] < p and p - fila[i - 1][0] <= maior_vao:
            ini = (p + fila[i - 1][0]) / 2
        if j == len(fila) - 1:
            fim = b
        elif pontas_dos[fila[j + 1][1]][0] > q and fila[j + 1][0] - q <= maior_vao:
            fim = (q + fila[j + 1][0]) / 2
        saida.append((ini, fim))
    for (p, _k), (q, _j) in zip(fila, fila[1:]):
        if q - p > maior_vao:
            notas.append(f"há um trecho de {round(100 * (q - p))} cm sem barras no meio da faixa")
    return saida, notas


def _refeito(doc, f, g, u, eixos: list, antes: list, limites: tuple[float, float], o_mesmo: bool):
    """O ferro `f` com as barras `eixos`, na direção `u` dele. `g`: a cópia dele já com a bitola e o número novos."""
    n = len(eixos)
    lados = [sum(fl.ao_lado(q, u) for q in p) / len(p) for p in eixos]
    _forma(g, u, eixos[0], antes)
    s = (lados[-1] - lados[0]) / (n - 1) if n > 1 else float(f.faixa[2])
    era = float(f.faixa[2])
    s = era if abs(s - era) <= IGUAL else round(s, 3)
    g.sem_espacamento = n == 1 or f.sem_espacamento and int(f.faixa[3]) > 1
    g.quantidade = 1
    p = [tuple(map(float, q)) for q in g.pontos]
    k, _u = _reto(g)
    t0 = fl.ao_lado(p[k], u)
    a, b = sorted((fl.ao_longo(p[k], u), fl.ao_longo(p[k + 1], u)))
    na_barra = fl.ao_longo(tuple(map(float, f.faixa[0])), u)

    def com(t: float, s_faixa: float):
        h = copy.deepcopy(g)
        h.pontos = [fl.no_plano(fl.ao_longo(q, u), fl.ao_lado(q, u) + t - t0, u) for q in p]
        for campo in ("meio_chamada", "meio_reta", "chamada_externa"):
            v = getattr(h, campo, None)
            if v is not None:
                v = tuple(map(float, v))
                setattr(h, campo, list(fl.no_plano(fl.ao_longo(v, u), fl.ao_lado(v, u) + t - t0, u)))
        ini, fim = limites if n > 1 else (t, t)
        h.faixa = [*sorted(fl.no_plano(s_faixa, q, u) for q in (ini, fim)), s, n]
        return h
    # a barra desenhada fica onde estava, se ainda está na faixa; senão, numa das barras, a mais perto dela primeiro
    ordem = sorted(range(n), key=lambda i: abs(lados[i] - (t0 if o_mesmo else (lados[0] + lados[-1]) / 2)))
    lugares = [lados[i] for i in ordem[::max(1, math.ceil(n / fl.CANDIDATAS))]]
    onde = [a + fr * (b - a) for fr in fl.FRACOES]
    dentro = a < na_barra < b
    if dentro:
        onde.insert(0, na_barra)
    fica = o_mesmo and dentro and n > 1 and limites[0] < t0 < limites[1]
    if fica:                                                # com a largura da faixa escrita onde estava, se nada novo a cruza
        no_lugar = com(t0, na_barra)
        textos, linhas = fl.o_que_ja_ha(doc, {""})
        velho = fl.choques(f, float(doc.escala), textos, linhas)
        novo = fl.choques(no_lugar, float(doc.escala), textos, linhas)
        if novo <= velho + FICA and not fdz.validar_ferro(no_lugar):
            return no_lugar
    return fl.mais_livre(doc, ((com(t, w), 0.01 * i + 0.001 * m) for i, t in enumerate(lugares) for m, w in enumerate(onde)), {""})


def _forma(g, u, eixo, antes: list) -> None:
    """As pontas e as dobras de `g` andam a diferença entre a barra `eixo` e a mais perto dela em `antes`; o C da aplicação anda junto."""
    centro = [sum(c) / len(eixo) for c in zip(*eixo)]
    perto = min(antes, key=lambda p: math.dist([sum(c) / len(p) for c in zip(*p)], centro))
    raio = float(g.bitola) / 2000.0
    la, era = pontas(eixo, u, raio), pontas(perto, u, raio)
    d = [y - x if abs(y - x) > IGUAL else 0.0 for x, y in zip(era, la)]
    if not any(d):
        return
    p = [tuple(map(float, q)) for q in g.pontos]
    k, _u = _reto(g)
    if fl.ao_longo(p[k], u) > fl.ao_longo(p[k + 1], u):
        p, k = p[::-1], len(p) - 2 - k
    pernas = [fl.ao_lado(p[0], u) - fl.ao_lado(p[k], u) if k else 0.0, fl.ao_lado(p[-1], u) - fl.ao_lado(p[k + 1], u) if k < len(p) - 2 else 0.0]
    sobe = next((math.copysign(1.0, v) for v in pernas if v), 0.0) or math.copysign(1.0, _dobra(eixo))
    t = fl.ao_lado(p[k], u)
    s = [fl.ao_longo(p[k], u) + d[0], fl.ao_longo(p[k + 1], u) + d[1]]
    if s[1] - s[0] < 0.01:
        raise ComandoRecusado("a barra ficou sem o trecho reto; mude no detalhe")
    novas = []
    for q, v, w, x in zip(pernas, era[2:], la[2:], d[2:]):
        novas.append(0.0 if not w else sobe * (w if not v or not q else max(abs(q) + x, 0.01)))
    g.pontos = [*([fl.no_plano(s[0], t + novas[0], u)] if novas[0] else []), fl.no_plano(s[0], t, u), fl.no_plano(s[1], t, u),
                *([fl.no_plano(s[1], t + novas[1], u)] if novas[1] else [])]
    if g.comprimento_cm is not None:
        soma = [abs(v) for v in pernas], [abs(v) for v in novas]
        g.comprimento_cm = max(1, round(g.comprimento_cm + 100.0 * (d[1] - d[0] + sum(soma[1]) - sum(soma[0]))))
    for campo in ("meio_chamada", "meio_reta"):
        v = getattr(g, campo, None)
        if v is not None and not s[0] < fl.ao_longo(tuple(map(float, v)), u) < s[1]:
            setattr(g, campo, None)
            g.vao_chamada = None
    if any(d[:2]) and g.vao_chamada:
        g.vao_chamada = min(g.vao_chamada, s[1] - s[0])


def _dobra(eixo) -> float:
    """Para que lado a barra dobra: +1 para cima."""
    z = max(range(len(eixo) - 1), key=lambda j: math.dist(eixo[j], eixo[j + 1]))
    fora = max((q[2] - eixo[z][2] for q in eixo), key=abs)
    return fora or 1.0
