"""MET.22b5: a chapa de base do pilar para a chapa de nó do contraventamento que chega nela, e se as duas batem nos chumbadores (D-3405). Sem Qt."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

ARRUELA = 9.5                    # mm, a da macro e a dos critérios
LIVRE = 5.0                      # mm, entre a chapa ou a barra e a porca ou a arruela
PONTOS = 25                      # do chumbador, em que se mede a distância à barra
FOLGAS = range(15, 215, 10)      # mm, da barra ao topo da chapa de base
MEDIDAS = 5.0                    # mm, de que as medidas da chapa de nó são múltiplos
PE_NA_BASE = 40.0                # mm, o menor pé da chapa de nó entre o pilar e o chumbador
CHANFROS = (30.0, 20.0, 10.0, 0.0)           # mm, no canto do recorte em volta do chumbador
DESCE = "a ponta desce até a placa de base: suba o nó no pilar"
ACIMA_DA_PLACA = 15.0            # mm, da placa de base à chapa de nó que não se solda nela (D-4502)
NO_CHUMBADOR = "a chapa de nó ou a barra bate no chumbador: suba o nó no pilar"


def lancada(edificio, pilar: str) -> gl.Base | None:
    """A chapa de base que a macro «Placa de base» pôs no pilar."""
    from estructo.aco.fabricacao import PARAFUSOS
    for x in edificio.ligacoes_metalicas:
        if x.tipo != lm.BASE or not x.pecas or x.pecas[0] != pilar:
            continue
        c = next((c for c in edificio.chapas_metalicas if c.id == x.criadas.get("CH")), None)
        g = next((g for g in edificio.parafusos_metalicos if g.id == x.criadas.get("CB")), None)
        if c is None or g is None:
            continue
        d = PARAFUSOS[g.diametro][0]
        topo = max(c.ponto(*p, z)[2] for z in c.faixa for p in c.contorno)
        return gl.Base(topo, tuple(tuple(c.ponto(*p)[:2]) for p in c.contorno), tuple(tuple(p[:2]) for p in g.lugares), d, acima_da_chapa(d), c.id)
    return None


def do_pilar(edificio, r, prismas) -> gl.Base:
    """A placa de base lançada no pilar ou, sem ela, a dos critérios (`fabricacao`). `prismas`: os do pilar."""
    from estructo.aco import fabricacao as fb
    from estructo.aco.fabricacao import PARAFUSOS
    q = min(prismas, key=lambda q: float(q.origem[2]) + q.s0)
    if (feita := lancada(edificio, q.id)) is not None:
        return feita
    parte = fb.base_tipica(r, q.nome)
    d = PARAFUSOS[r.chumbador][0]
    us, vs = [p[0] for p in q.secao], [p[1] for p in q.secao]
    o = np.array(q.origem, float) + (min(us) + max(us)) / 2 * q.R[:, 1] + (min(vs) + max(vs)) / 2 * q.R[:, 2]

    def no_plano(u, v) -> tuple:
        return tuple((o + u / 1000 * q.R[:, 1] + v / 1000 * q.R[:, 2])[:2])
    _s0, t, u0, u1, v0, v1 = parte.caixa
    return gl.Base(float(q.origem[2]) + q.s0 + (r.grout + t) / 1000, tuple(no_plano(*p) for p in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))),
                   tuple(no_plano(f.u, f.v) for f in parte.furos), d, acima_da_chapa(d))


def acima_da_chapa(d: float) -> float:
    return ARRUELA + 3 * d + 20.0                            # porca, contraporca e folga (`Regras.rosca_do_chumbador`), com o arredondamento


def bate(base: gl.Base, edificio, feito) -> bool:
    """A chapa de nó ou uma das barras cortadas fica a menos de 5 mm de uma arruela ou de uma porca."""
    porca, arruela = 1.625 * base.d / math.sqrt(3), 2.5 * math.ceil(3 * base.d / 5.0) * math.sqrt(2)          # raios: do sextavado e do canto da arruela
    trechos = []
    for x, y in base.chumbadores:
        pe = np.array((x, y, base.topo))
        trechos += [(pe, pe + (0, 0, ARRUELA / 1000), arruela), (pe, pe + (0, 0, base.alto / 1000), porca)]
    barras = {b.id: b for b in edificio.barras_metalicas}
    desvios = {i: np.array(d, float) for i, _k, d in feito.desvios}
    for a, z, raio in trechos:
        if any(_da_chapa(c, a, z) < raio + LIVRE for c in feito.chapas.values()):
            return True
        for i, corte, _b, n in feito.cortes:
            if i in barras and _da_barra(barras[i], np.array(corte, float) + desvios.get(i, 0.0), -np.array(n, float), a, z) < raio + LIVRE:
                return True
    return False


def _da_barra(b, inicio, dentro, a, z) -> float:
    """mm, do trecho vertical do chumbador à barra que começa em `inicio`, no lugar em que ela encosta na chapa."""
    from shapely import distance, points
    from shapely.geometry import Polygon
    _s, u, v = (np.array(q, float) for q in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    p = a + np.linspace(0.0, 1.0, PONTOS)[:, None] * (z - a) - inicio
    fora = distance(Polygon(pf.contorno(pf.perfil(b.perfil))), points(np.column_stack([p @ u, p @ v])))
    return 1000.0 * float(np.hypot(np.maximum(0.0, -(p @ dentro)), fora).min())


def _da_chapa(c, a, z) -> float:
    """mm, do trecho vertical do chumbador à chapa."""
    from shapely.geometry import LineString, Polygon
    o = np.array(c.ponto(0.0, 0.0), float)
    x, y = np.array(c.ponto(1.0, 0.0)) - o, np.array(c.ponto(0.0, 1.0)) - o
    n = np.cross(x, y)
    lado = max(0.0, 1000 * abs(float((a - o) @ n)) - c.espessura / 2)
    no_plano = 1000 * LineString([((q - o) @ x, (q - o) @ y) for q in (a, z)]).distance(Polygon(c.contorno))
    return math.hypot(lado, no_plano)


def meia(edificio, i: str, d) -> float:
    """m, do eixo da barra ao ponto da seção mais longe dele na direção `d`."""
    b = next(b for b in edificio.barras_metalicas if b.id == i)
    _s, eu, ev = (np.array(q) for q in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    return max(abs(u * float(eu @ d) + v * float(ev @ d)) for u, v in pf.contorno(pf.perfil(b.perfil)))


def aparar(contorno, altura) -> list:
    """O contorno sem a parte de `altura` negativa (uma por vértice, linear entre eles)."""
    fica = []
    for (a, ha), (b, hb) in zip(zip(contorno, altura), zip((*contorno[1:], contorno[0]), (*altura[1:], altura[0]))):
        if ha >= 0:
            fica.append(a)
        if ha * hb < 0:
            fica.append(tuple(round(x + (y - x) * ha / (ha - hb), 7) for x, y in zip(a, b)))
    return fica


def chapas_de_ponta(feito) -> list:
    """As dos tirantes flexíveis, com as peças compradas dos cabos: não se aparam."""
    return [*(feito.chapas[b.chapa] for no in feito.nos for b in no.barras if b.chapa), *(c for c in feito.chapas.values() if c.esticador)]


def acima(edificio, base: gl.Base, feito) -> str:
    """Para a chapa de nó em cima da chapa de base; «» ou o que não deixa: a ponta que desce até ela ou o chumbador."""
    from estructo.aco.fabricacao import PARAFUSOS
    limite = base.topo
    d = max((PARAFUSOS[g.diametro][0] for g in feito.parafusos.values()), default=0.0)
    folga = 0.0 if feito.parafusos else FOLGAS[0] / 1000.0 - 1e-6                # o tubo soldado na obra pede espaço embaixo
    if any(q[2] < limite + lg.borda_minima(d) / 1000.0 for g in feito.parafusos.values() for q in g.lugares) or \
            any(a[2] - meia(edificio, i, (0.0, 0.0, 1.0)) < limite + folga for i, a, _b, _n in feito.cortes) or \
            any(c.ponto(x, y)[2] < limite for c in chapas_de_ponta(feito) for x, y in c.contorno):
        return DESCE
    for c in feito.chapas.values():
        altura = [c.ponto(x, y)[2] - limite for x, y in c.contorno]
        if min(altura) > -1e-6:
            continue
        c.contorno = aparar(c.contorno, altura)
    return NO_CHUMBADOR if bate(base, edificio, feito) else ""


def por_cima(base: gl.Base) -> gl.Base:
    """O nível acima das pontas dos chumbadores, em que nada se solda (D-3559)."""
    return replace(base, topo=base.topo + (base.alto + LIVRE) / 1000, chumbadores=(), solda=False)


def descer(edificio, apoio: str, base: gl.Base, feito, qual: int, livre=lambda: True) -> bool:
    """O pé que a chapa de nó presa só no pilar ganha entre ele e o chumbador, soldado também na chapa de base: o mais largo que não bate, com o canto do
    recorte chanfrado. Sem lugar para o pé mínimo, ela fica como estava, e a resposta é falsa.
    `livre`: a chapa com o pé não bate em outra."""
    from shapely.geometry import Polygon
    no = feito.nos[qual]
    if no.apoios[0][0] != apoio or len(no.apoios) > 1:                 # com a viga no canto, a chapa já tem duas bordas presas
        return False
    c = feito.chapas[no.chave]
    sobe, fora, face = np.array([c.u[2], c.v[2]]), np.array(no.apoios[0][1], float), no.apoios[0][2]
    if abs(float(np.linalg.norm(sobe)) - 1.0) > 1e-6 or abs(float(sobe @ fora)) > 1e-6:
        return False
    antes = c.contorno
    casco = np.array([(1000 * float(np.dot(q, fora)), 1000 * float(np.dot(q, sobe))) for q in antes])               # mm: da chapa para fora do pilar e para cima
    chao, baixo = 1000 * (base.topo - c.origem[2]), float(casco[:, 1].min())
    no_fundo = casco[np.abs(casco[:, 1] - baixo) < 0.05, 0]
    if len(no_fundo) < 2 or no_fundo.min() > face + 0.05 or baixo <= chao:
        return False
    para = fora[0] * np.array(c.u) + fora[1] * np.array(c.v)
    limite = min(base.alcance(c.origem, para) - gl.DA_BORDA_DA_BASE, float(no_fundo.max()))

    def no_plano(q) -> list:
        pontos = [(round(float(a), 7), round(float(b), 7)) for a, b in (np.array(q.exterior.coords[:-1]) / 1000) @ np.array([fora, sobe])]
        return pontos if Polygon(pontos).exterior.is_ccw else pontos[::-1]
    for largura in np.arange(MEDIDAS * math.floor((limite - face) / MEDIDAS + 1e-6), PE_NA_BASE - 1e-6, -MEDIDAS):
        for chanfro in CHANFROS:
            x = face + float(largura)
            if x + chanfro > no_fundo.max() or baixo - chanfro < chao:
                continue
            pe = Polygon([(face, chao), (x, chao), (x, baixo - chanfro), (x + chanfro, baixo), (x + chanfro, baixo + 1.0), (face, baixo + 1.0)])
            junta = Polygon(casco).union(pe).simplify(0.02)
            if junta.geom_type != "Polygon" or junta.interiors:
                continue
            # a parte que já existia passa por cima da ponta do chumbador; ao lado dele, só o pé
            if bate(base, edificio, gl.Feito(chapas={no.chave: replace(c, contorno=no_plano(pe))})):
                continue
            c.contorno = no_plano(junta)
            if livre():
                feito.nos[qual] = replace(no, apoios=(*no.apoios, (gl.NA_BASE, tuple(sobe), chao)), na_base=(tuple(fora), limite))
                if base.chapa:                           # a dos critérios já é do conjunto do pilar
                    k = next(k for k, s in feito.soldas.items() if s.principal == apoio and no.chave in s.secundarias)
                    feito.soldas[f"SP{no.chave[2:]}"] = replace(feito.soldas[k], nome=f"SP{no.chave[2:]}", id=ps._novo_id(), principal=base.chapa)
                return True
    c.contorno = antes
    return False


# --- a chapa de nó lançada no modelo (MET.20v) --------------------------------------------------------------------------
def na_lancada(edificio, x: lm.LigacaoMetalica, base: gl.Base) -> gl.Feito:
    """A chapa de nó da macro sobre a placa de base, com o desenho dela no painel como a chapa ficou."""
    feito = _na_lancada(edificio, x, base)
    primeira = feito.chapas[feito.nos[0].chave]
    feito.vista = replace(feito.vista, contorno=[(round(1000 * a, 2), round(1000 * b, 2)) for a, b in primeira.contorno])
    return feito


def _na_lancada(edificio, x: lm.LigacaoMetalica, base: gl.Base) -> gl.Feito:
    """A chapa de nó da macro no pé do pilar com placa de base: como a típica, solda-se também na placa quando desce até ela, e contorna o chumbador que está no
    plano dela (D-3757). A que não se solda para acima da placa e, com chumbador no caminho, acima dele (D-4502). Com medidas dadas que não deixam, fica como sem a placa, com o aviso."""
    solda = lm.solda_na_base(lm.conferir(x.tipo, x.parametros))
    livre = base if solda else replace(base, topo=base.topo + ACIMA_DA_PLACA / 1000, solda=False)

    def tenta(nivel=None):
        feito = gl.gerar(edificio, x, base=nivel, ve_a_placa=False)
        if not solda and nivel is None and any(c.ponto(*p)[2] < livre.topo - 1e-6 for c in feito.chapas.values() for p in c.contorno):
            return feito, DESCE
        return feito, acima(edificio, nivel or base, feito) if solda or nivel is None else acima(edificio, replace(nivel, chumbadores=()), feito) or (
            NO_CHUMBADOR if bate(base, edificio, feito) else "")
    try:
        feito, motivo = tenta()
    except lm.LigacaoInvalida as erro:                       # sem a placa ela passaria da ponta do pilar
        motivo = str(erro)
    if not motivo:
        return feito
    try:
        for folga in FOLGAS:
            feito, motivo = tenta(replace(livre, folga=float(folga)))
            if not motivo:
                return feito
        feito, motivo = tenta(por_cima(base))
        if not motivo:
            for k in range(len(feito.nos)) if solda else ():
                descer(edificio, x.pecas[0], base, feito, k)
            return feito
    except lm.LigacaoInvalida as erro:
        motivo = motivo if motivo == NO_CHUMBADOR else str(erro)           # o recuo dado que não deixa subir esconderia o chumbador
    feito = gl.gerar(edificio, x, ve_a_placa=False)
    feito.avisar(f"A chapa de nó não {'se soldou na' if solda else 'ficou acima da'} placa de base: {motivo}.")
    return feito


def na_placa_do_detalhe(edificio, x: lm.LigacaoMetalica, base: gl.Base) -> gl.Feito | None:
    """A chapa de nó da macro `x` refeita sobre outra placa, a do detalhe da ligação; nada quando ela não se solda em placa nenhuma ou não se refaz."""
    try:
        v = lm.conferir(x.tipo, x.parametros)
        return na_lancada(edificio, x, base) if lm.solda_na_base(v) else None
    except lm.LigacaoInvalida:
        return None
