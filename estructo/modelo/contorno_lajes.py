"""J.3c: laje sem contorno fechado (pedido do Eng. Rodrigo, 09/11/2026 22h21 e 22h22). Sem Qt.

Como no TQS, o título define a laje e o contorno vem das vigas e dos fechamentos de bordo. Quando um comando tira o
apoio de um lado do contorno (apagar ou mover a viga ou o bordo daquele lado), a laje perde a geometria: some da planta
e do 3D e fica só o título, em vermelho, no mesmo lugar (`Laje.ponto_titulo`). Quando outro comando fecha de novo um
painel em volta desse título (viga ou fechamento de bordo novo), a laje volta com o contorno do painel.

Regras (hipóteses D-44):
- só abre a laje cujos lados estavam todos sobre eixos de viga ou bordo antes do comando e deixam de estar depois
  (a laje desenhada à mão, sem vigas em volta, não é afetada);
- fecha a laje sem contorno quando o título cai dentro de um painel do arranjo dos eixos (`planta.paineis`) em que não
  há outra laje (área em comum) nem outro título de laje sem contorno;
- furos ficam guardados e voltam junto; o deslocamento do título vira automático ao fechar.
"""
from __future__ import annotations

import copy
import dataclasses
import math
from typing import Sequence

from estructo.geometria import poligonos as pg

TOL = 1e-6              # m: colinearidade e cobertura dos lados


def _lado_coberto(a, b, eixos: Sequence[Sequence[tuple[float, float]]], tol: float = TOL) -> bool:
    """O lado a→b inteiro fica sobre a união dos trechos colineares dos eixos (projeção no parâmetro t ∈ [0, L])."""
    comp = math.dist(a, b)
    if comp <= tol:
        return True
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    trechos = []
    for eixo in eixos:
        for c, d in zip(eixo, eixo[1:]):
            dc = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
            dd = abs((d[0] - a[0]) * uy - (d[1] - a[1]) * ux)
            if dc > tol or dd > tol:
                continue
            tc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
            td = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
            trechos.append((min(tc, td), max(tc, td)))
    alcance = 0.0
    for lo, hi in sorted(trechos):
        if lo > alcance + tol:
            return False
        alcance = max(alcance, hi)
        if alcance >= comp - tol:
            return True
    return alcance >= comp - tol


def contorno_coberto(contorno: Sequence[tuple[float, float]], eixos) -> bool:
    """Todos os lados do contorno sobre eixos de viga ou bordo."""
    if len(contorno) < 3:
        return False
    lados = zip(contorno, list(contorno[1:]) + [contorno[0]])
    return all(_lado_coberto(a, b, eixos) for a, b in lados)


def posicao_do_titulo(laje) -> tuple[float, float]:
    """Onde está o título: o ponto guardado (laje sem contorno) ou o centroide mais o deslocamento do grip."""
    if laje.ponto_titulo is not None and len(laje.contorno) < 3:
        return tuple(laje.ponto_titulo)
    c = pg.centroide(laje.contorno)
    d = laje.deslocamento_titulo or (0.0, 0.0)
    return (c[0] + d[0], c[1] + d[1])


def _estado_depois(edificio, dif, pav):
    """Vigas, bordos e lajes do pavimento como ficam depois da diferença (sem aplicá-la)."""
    apagados = {e.id for e in dif.apagados}
    alterados = {e.id: e.depois for e in dif.alterados}

    def lista(objetos, tipo):
        saida = [alterados.get(o.id, o) for o in objetos if o.id not in apagados]
        saida += [e.objeto for e in dif.criados if e.tipo == tipo and e.pavimento_id == pav.id]
        return saida
    return lista(pav.vigas, "Viga"), lista(pav.bordos, "FechamentoBordo"), lista(pav.lajes, "Laje")


def ajustar_lajes(edificio, dif):
    """A diferença com as lajes abertas ou fechadas pelo comando (J.3c), na mesma ação (um Ctrl+Z desfaz tudo)."""
    from estructo.modelo.comandos import Diferenca, Entrada
    from estructo.planta import paineis
    from estructo.geometria.encontros import area_em_comum
    tocados = {e.pavimento_id for e in (*dif.criados, *dif.alterados, *dif.apagados)
               if e.tipo in ("Viga", "FechamentoBordo", "Laje")}
    if not tocados:
        return dif
    alterados = list(dif.alterados)
    indice = {e.id: k for k, e in enumerate(alterados)}
    criados_ids = {e.id for e in dif.criados}
    apagados_ids = {e.id for e in dif.apagados}
    mudou = False
    for pav in edificio.pavimentos:
        if pav.id not in tocados:
            continue
        eixos_antes = [list(v.pontos) for v in pav.vigas] + [list(b.pontos) for b in pav.bordos]
        vigas, bordos, lajes = _estado_depois(edificio, dif, pav)
        eixos = [list(v.pontos) for v in vigas] + [list(b.pontos) for b in bordos]
        originais = {lj.id: lj for lj in pav.lajes}
        novas: dict[str, object] = {}
        for lj in lajes:
            if lj.id in criados_ids or lj.id in apagados_ids or lj.sem_contorno:
                continue
            antes = originais.get(lj.id)
            if antes is None or not contorno_coberto(antes.contorno, eixos_antes):
                continue                               # laje desenhada à mão: fora da regra
            if [tuple(p) for p in antes.contorno] != [tuple(p) for p in lj.contorno]:
                continue                               # o próprio comando mudou a laje (mover a laje): fica como ficou
            if contorno_coberto(lj.contorno, eixos):
                continue
            aberta = copy.deepcopy(lj)
            aberta.ponto_titulo = posicao_do_titulo(lj)
            aberta.contorno, aberta.vigas_contorno, aberta.deslocamento_titulo = [], [], None
            novas[lj.id] = aberta
        # fechar: as lajes sem contorno (as de antes e as que este comando abriu, revisor M1: mover a viga só muda o
        # painel) voltam com o painel que contém o título, se nele não há outro título nem outra laje
        fechadas_ok = [novas.get(lj.id, lj) for lj in lajes]
        com_contorno = [lj.contorno for lj in fechadas_ok if len(lj.contorno) >= 3]
        titulos_abertos = [lj.ponto_titulo for lj in fechadas_ok if lj.sem_contorno]
        ids_vigas = [(v.id, v.pontos) for v in vigas] + [(b.id, b.pontos) for b in bordos]
        for painel in paineis(eixos) if titulos_abertos else ():
            dentro = [lj for lj in fechadas_ok if lj.sem_contorno
                      and pg.ponto_no_poligono(lj.ponto_titulo, painel) == pg.DENTRO]
            if len(dentro) != 1:
                continue
            if sum(pg.ponto_no_poligono(t, painel) != pg.FORA for t in titulos_abertos) != 1:
                continue
            if any(area_em_comum(painel, c) > 1e-6 for c in com_contorno):
                continue
            lj = dentro[0]
            if lj.id in novas and lj.id in originais:     # aberta e refechada no mesmo comando: título no lugar de antes
                d0 = originais[lj.id].deslocamento_titulo
                lj = dataclasses.replace(lj, deslocamento_titulo=None if d0 is None else (
                    lj.ponto_titulo[0] - pg.centroide(painel)[0], lj.ponto_titulo[1] - pg.centroide(painel)[1]))
            fechada = copy.deepcopy(lj)
            fechada.contorno = [tuple(p) for p in painel]
            fechada.ponto_titulo = None
            if lj.id not in novas:
                fechada.deslocamento_titulo = None
            fechada.vigas_contorno = [i for i, pts in ids_vigas if _no_painel(pts, painel)]
            fechada.furos = [f for f in fechada.furos if pg.contido_estritamente(f, fechada.contorno)]
            novas[lj.id] = fechada
        for ident, depois in novas.items():
            mudou = True
            if ident in indice:                        # a laje já estava na diferença (apagar tira a viga da lista)
                e = alterados[indice[ident]]
                alterados[indice[ident]] = dataclasses.replace(e, depois=depois)
            else:
                alterados.append(Entrada(ident, "Laje", pav.id, antes=copy.deepcopy(originais[ident]), depois=depois))
    if not mudou:
        return dif
    return Diferenca(dif.descricao, dif.edificio_id, criados=dif.criados, alterados=tuple(alterados),
                     apagados=dif.apagados)


def _no_painel(pontos, painel) -> bool:
    lados = list(zip(painel, list(painel[1:]) + [painel[0]]))
    return any(_lado_coberto(a, b, [list(pontos)]) or _parcial(a, b, c, d)
               for a, b in lados for c, d in zip(pontos, pontos[1:]))


def _parcial(a, b, c, d, tol: float = TOL) -> bool:
    from estructo.planta import _sobrepoe
    return _sobrepoe(a, b, c, d, tol)
