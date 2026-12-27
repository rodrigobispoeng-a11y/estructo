"""A tampa na ponta de um perfil, como a «Cap plate» do Advance Steel e do Tekla (MET.38f, pedido do Eng. Rodrigo de 27/12/2026): fecha o tubo ou o topo
do pilar com uma chapa soldada em volta. Sem Qt.

A tampa não recebe carga de outra peça: a do pilar em que uma viga se apoia é a «Viga sobre o apoio». As medidas são de partida (D-4350).
"""
from __future__ import annotations

import math

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

NA_PONTA = 0.40                  # m: a ligação que corta a peça mais perto da ponta do que isto é a dela
LADOS_DO_CIRCULO = 48
DO_FURO_A_PAREDE = 3.0           # mm, do furo de respiro à parede do tubo


def _pontas(obra, ident: str, onde: str) -> list[tuple]:
    """[(prisma, ponta, direção para fora, contorno da seção ali em mm)], uma ou duas por linha da peça."""
    quais = {lm.NO_COMECO: (0,), lm.NO_FIM: (1,), lm.NAS_DUAS_PONTAS: (0, 1)}[onde]
    linhas = [obra.pontas(ident)] if ident in obra.arcos else []
    for qs, _inicio, a in () if linhas else gl._linhas(obra, ident):  # noqa: SLF001
        ultimo = max(qs, key=lambda q, a=a: float((q.origem + q.s1 * a) @ a))
        linhas.append([(qs[0], *gl._pontas(qs[0])[0]), (ultimo, *gl._pontas(ultimo)[1])])  # noqa: SLF001
    saida = []
    for linha in linhas:
        for k in quais:
            q, p, n = linha[k]
            secao = q.secao1 if q.secao1 and k else q.secao
            saida.append((q, p, n, [(1000 * u, 1000 * v) for u, v in secao]))
    return saida


def _alcance(obra, ident: str) -> float:
    """m: até onde um corte é da ponta; na peça curta, a metade dela, para não tomar o da outra."""
    pontos = [p for _q, p, _n, _s in _pontas(obra, ident, lm.NAS_DUAS_PONTAS)]
    return min([NA_PONTA, *(math.dist(a, b) / 2 for a, b in zip(pontos[::2], pontos[1::2]))])


def _quem_ja_esta(obra, ident: str, ponta) -> str:
    """O nome da ligação que já corta ou fecha esta ponta."""
    perto = _alcance(obra, ident)
    for y in obra.e.ligacoes_metalicas:
        if y.id == obra.x.id or ident not in y.pecas:
            continue
        if any(i == ident and min(math.dist(a, ponta), math.dist(b, ponta)) < perto for i, a, b, _n in y.cortes):
            return y.nome
        if y.tipo == lm.TAMPA:
            feitas = set(y.criadas.values())
            if any(c.id in feitas and math.dist(c.origem, ponta) < perto for c in obra.e.chapas_metalicas):
                return y.nome
    return ""


def sem_a_tampa(edificio, x, f) -> None:
    """`LigacaoInvalida` quando `x` corta a peça na ponta que já tem uma «Tampa de perfil»."""
    for y in edificio.ligacoes_metalicas:
        if y.tipo != lm.TAMPA or y.pecas[0] not in x.pecas:
            continue
        feitas, perto = set(y.criadas.values()), _alcance(gl._Obra(edificio, x), y.pecas[0])  # noqa: SLF001
        for c in (c for c in edificio.chapas_metalicas if c.id in feitas):
            if any(i == y.pecas[0] and min(math.dist(a, c.origem), math.dist(b, c.origem)) < perto for i, a, b, _n in f.cortes):
                raise LigacaoInvalida(f"a ponta da peça já é da tampa {y.nome}: apague-a antes")


def fazer(obra, v: dict, f) -> None:
    ident = obra.x.pecas[0]
    for k, (q, ponta, fora, secao) in enumerate(_pontas(obra, ident, v["ponta"])):
        if ja := _quem_ja_esta(obra, ident, ponta):
            raise LigacaoInvalida(f"esta ponta de {obra.nome(ident)} já é de {ja}: escolha a outra")
        _uma(obra, v, f, ident, q, ponta, fora, secao, gl._numero(k))  # noqa: SLF001


def _uma(obra, v: dict, f, ident: str, q, ponta, fora, secao: list, s: str) -> None:
    from shapely.geometry import Point, Polygon
    p, X, Y = pf.perfil(q.nome), q.R[:, 1], q.R[:, 2]
    us, vs = [c[0] for c in secao], [c[1] for c in secao]
    b, h, meio = max(us) - min(us), max(vs) - min(vs), ((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2)
    f.auto["espessura"] = 6.3 if max(b, h) <= 150.0 else 8.0 if max(b, h) <= 250.0 else 9.5
    t = v["espessura"] or f.auto["espessura"]
    f.auto["sobra"] = gl._acima((v["perna"] or 5.0) + 5.0) if v["solda"] == ps.FILETE else 0.0  # noqa: SLF001 — o cordão e a borda para ele
    sobra = f.auto["sobra"] if v["sobra"] is None else v["sobra"]
    redonda = v["forma"] == lm.REDONDA or v["forma"] == lm.AUTOMATICO and p.forma == "TC"
    if redonda:
        r = max(math.dist(c, meio) for c in secao) + sobra
        contorno = [(r * math.cos(2 * math.pi * j / LADOS_DO_CIRCULO), r * math.sin(2 * math.pi * j / LADOS_DO_CIRCULO)) for j in range(LADOS_DO_CIRCULO)]
    else:
        contorno = gl._retangulo(-b / 2 - sobra, b / 2 + sobra, -h / 2 - sobra, h / 2 + sobra)  # noqa: SLF001
    chapa = Polygon(contorno)
    no_meio = Polygon([(x - meio[0], y - meio[1]) for x, y in secao], [[(1000 * x - meio[0], 1000 * y - meio[1]) for x, y in q.vazio]] if q.vazio else [])
    if sobra < 0 and (not q.vazio or chapa.intersection(no_meio).area < 0.5 * no_meio.area or not chapa.contains(Polygon(no_meio.interiors[0]))):
        raise LigacaoInvalida("a tampa menor que o perfil é só para o tubo, e apoia em metade da parede dele: diminua a sobra negativa")
    furos = []
    if v["respiro"] != lm.NENHUM:
        if not q.vazio:
            raise LigacaoInvalida(f"{obra.nome(ident)} não é tubo: a tampa dele não pede furo de respiro")
        d = v["d_respiro"]
        dentro = Polygon(no_meio.interiors[0]).buffer(-d / 2 - DO_FURO_A_PAREDE)
        passo = max(b, h) / 4
        centros = [(0.0, 0.0)] if v["respiro"] == "1" else [(passo, 0.0), (-passo, 0.0)] if b >= h else [(0.0, passo), (0.0, -passo)]
        if any(not dentro.contains(Point(c)) for c in centros) or len(centros) > 1 and 2 * passo < d + 10.0:
            raise LigacaoInvalida("o furo de respiro não cabe dentro do tubo: diminua o diâmetro")
        furos = [(x, y, d) for x, y in centros]
    centro = np.asarray(ponta, float) + (meio[0] * X + meio[1] * Y) / 1000.0
    f.chapa(f"CH{s}", centro + (-1.0 if v["encurtar"] else 1.0) * t / 2000.0 * fora, X, Y, contorno, t, v["aco"], furos)
    f.soldar(f"S{s}", ident, [f"CH{s}"], v)
    if v["encurtar"]:
        f.cortar(ident, np.asarray(ponta, float) - t / 1000.0 * fora, np.asarray(ponta, float) + 0.005 * fora, fora)
    if f.vista is None:
        perfil = [list(no_meio.exterior.coords)[:-1], *(list(a.coords)[:-1] for a in no_meio.interiors)]
        f.vista = gl.Vista(contorno, furos, perfil, "Tampa, vista de topo")
