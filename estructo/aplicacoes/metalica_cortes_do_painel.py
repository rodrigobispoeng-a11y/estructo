"""AS.2z7: os cortes da parede de Isofachada, no padrão das figuras dos manuais (`modelo.fixacoes_fechamento`): o painel com o isolante, o clipe cheio, as longarinas da
obra e o perfil do acabamento com as dobras, os rebites e a massa. A estrutura atrás do painel que não o segura não entra. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_fixacoes_paineis as mp
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_figuras import (
    em_coluna,
    grossa,
    isolante,
    massa,
    painel_em_pe,
    rebite,
)
from estructo.aplicacoes.metalica_folha import COTA_1, COTA_2, N_CHAPA, N_PERFIL, _Folha
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import pecas_detalhadas as pd

PE, TOPO, VERGA, PEITORIL, CANTO, OMBREIRA = "PÉ DA PAREDE", "TOPO DA PAREDE", "VERGA", "PEITORIL", "CANTO", "OMBREIRA"
TITULOS = (PE, TOPO, VERGA, PEITORIL, CANTO, OMBREIRA)
SEGURAM = (bm.LONGARINA, bm.OMBREIRA, bm.MONTANTE)
ATRAS, NA_BORDA, JUNTO_DO_VAO = 95.0, 45.0, 150.0                                # o que se vê atrás do corte; a longarina que o painel cobre até a ponta
NA_MESA = (14.0, 38.0)                                       # da ponta do painel aos dois parafusos, debaixo do perfil da abertura
REBITE = [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"]


def e_deste(edificio, d, c) -> bool:
    return fx.do_isofachada(d.p.produto) and fx.com_detalhe(d.p.produto, d.p.variante) and c.titulo in TITULOS and (c.titulo != CANTO or _outro_isofachada(d, c, edificio))


def corte(f: _Folha, o, d, c, tudo, perfil, no_piso: bool) -> tuple:
    """O corte em volta da origem da folha. Devolve a caixa dele (m)."""
    desde = len(f.objetos)
    {OMBREIRA: _deitado, CANTO: _canto}.get(c.titulo, _em_pe)(f, o, d, c, tudo, mp.Painel([d], perfil), no_piso)
    return f.caixa(f.objetos[desde:])


def _barras(o) -> dict:
    return {b.id: b for b in o.edificio.barras_metalicas}


def _do_outro_lado(tudo, d) -> list:
    """Sem as peças desta macro: o painel e o arremate dela se desenham aqui."""
    nomes = (f"{d.nome}-", mt.caixa_alta(d))
    return [x for x in tudo if not (x.tipo == pd.CHAPA and isinstance(x.dados, str) and x.dados.startswith(nomes))]


def _linhas(f, o, c, tudo, serve, fundo: float = ATRAS) -> list:
    """As das peças que servem, com as interrupções, já na folha: [(linha, corpo)]."""
    saida = []
    for meia in c.partes:
        perto = mv.na_caixa([x for x in tudo if serve(x)], *mv.caixa_da_janela(c.centro, c.direita, c.cima, meia, 0.0, fundo))
        borda = [v for m in meia for v in m]
        nela = [x for x in mv.linhas(f, perto, c.centro, c.direita, c.cima, mv.janela(c.centro, c.direita, c.cima, meia, 0.0, fundo)) if not x.oculta and not mt.na_janela(x, borda)]
        mt.quebras(f, nela, meia, c.mapa)
        saida += [type(x)(tuple(c.mapa(x.a)), tuple(c.mapa(x.b)), x.oculta, x.cortada, x.corpo) for x in nela]
    return saida


def _nome(o, corpo) -> str:
    return f"{o.cena.nome(corpo.dono.marca)}  {corpo.dono.perfil}"


def _marca(d, face: int, tipo: str) -> str:
    return next((m for x, m in d.arremates if x.face == face and x.tipo == tipo), "")


def _em_pe(f: _Folha, o, d, c, tudo, p: mp.Painel, no_piso: bool) -> None:
    """O de fora à direita, com a face de dentro do painel em x = 0 e a ponta dele em y = 0."""
    barras = _barras(o)
    e, sobe = p.e, c.titulo in (PE, VERGA)                   # o painel vai da ponta para cima

    def serve(x) -> bool:
        if x.tipo != pd.PERFIL:
            return c.titulo == TOPO and x.tipo == pd.CHAPA and isinstance(x.dados, str)             # a telha da cobertura e o rufo dela
        b = barras.get(getattr(x.dono, "elemento_id", ""))
        return b is not None and b.funcao == bm.LONGARINA
    ls = [x for x in _linhas(f, o, c, _do_outro_lado(tudo, d), serve) if x.cortada or x.corpo.tipo == pd.CHAPA]
    mv.desenhar(f, ls)
    ponta = 3.0 if c.titulo == PE else 0.0
    for k, (_x, (y0, y1)) in enumerate(c.partes):
        a, b = (c.mapa((0.0, y))[1] for y in (y0, y1))
        if sobe:
            a, com = max(a, ponta), (y0 > 0, True)
        else:
            b, com = min(b, -ponta if c.titulo != TOPO else -3.0), (True, y1 < 0)
        if b - a > 5.0:
            painel_em_pe(f, e, a, b, cortado=com)
    notas, seguram = [([mt.caixa_alta(d)], (e, _meio_do_painel(c, sobe)), 1.0)], {}
    for x in ls:
        if x.corpo.tipo == pd.PERFIL:
            seguram.setdefault(id(x.corpo), (x.corpo, []))[1].extend((x.a, x.b))
    da_ponta = False
    for corpo, qs in seguram.values():
        xs, ys = zip(*qs)
        if max(xs) < -5.0:
            continue
        z = (min(ys) + max(ys)) / 2
        notas.append(([_nome(o, corpo)], (min(xs), z), -1.0))
        if abs(z) <= NA_BORDA:                               # a ponta do painel está na mesa dela: o parafuso passa por ele
            da_ponta = True
            x = fx.do_painel(fx.PASSANTE, d.p.variante)
            sinal = 1.0 if sobe else -1.0
            for v in NA_MESA:
                mt.parafuso(f, (e, sinal * v), (1.0, 0.0), x.compr)
            notas.append(([x.texto, "02x POR PAINEL"], (e + 6.0, sinal * NA_MESA[1]), 1.0))
            continue
        parafuso, clipe = mp._presa(f, p, z)  # noqa: SLF001
        notas.append((mp._consumo(p), parafuso, 1.0))  # noqa: SLF001
        if clipe:
            notas.append(([p.clipe, "01x POR PAINEL EM CADA LONGARINA"], clipe, 1.0))
    notas += _de_cima(d, c, ls)
    caixa = [c.meia[0][0], c.mapa((0.0, c.meia[1][0]))[1], e, c.mapa((0.0, c.meia[1][1]))[1]]
    if c.titulo == PE:
        if no_piso:
            (_a, baixo, direita), do_perfil = mp.o_do_piso(f, p)
            caixa[1], caixa[2] = min(caixa[1], baixo), direita
        else:
            do_perfil = mp.o_do_pe(f, p)
        notas += do_perfil
    elif c.titulo == TOPO:
        notas += mp.o_do_topo(f, p)
        caixa[2] = max([e + 20.0, *(v[0] for x in ls for v in (x.a, x.b))])
    else:
        notas += _na_abertura(f, d, c, e, lambda u, h: (h, u if sobe else -u), da_ponta)
        caixa[2] = e + 20.0
    if seguram:
        caixa[0] = min(q[0] for _c, qs in seguram.values() for q in qs)
    fora = 0.0
    for a, b, _lado in c.medidas:                            # da ponta à longarina, do lado de dentro
        ya, yb = (float(c.mapa((0.0, (np.asarray(q, float) - c.centro) @ c.cima))[1]) for q in (a, b))
        f.medida((-60.0, ya), (-60.0, yb), (-1.0, 0.0), COTA_1, f"{np.linalg.norm(np.subtract(a, b)):.0f}")
        fora = 1.0
    f.medida(*(((0.0, y), (e, y)) if (y := caixa[3] if sobe else caixa[1]) is not None else ()), (0.0, 1.0 if sobe else -1.0), COTA_2, f"{e:.0f}")
    em_coluna(f, caixa, notas, 14.0 if c.titulo in (VERGA, PEITORIL) else 6.0 + 2.0 * fora)


def _meio_do_painel(c, sobe: bool) -> float:
    """Perto da ponta cortada, longe das fixações."""
    y = c.meia[1][1] if sobe else c.meia[1][0]
    return float(c.mapa((0.0, y))[1]) + (-22.0 if sobe else 22.0)


def _de_cima(d, c, ls) -> list:
    """As chamadas da telha da cobertura, do rufo e da terça que aparecem no topo."""
    alvos: dict[str, tuple] = {}
    for x in ls:
        texto = x.corpo.dados if x.corpo.tipo == pd.CHAPA and isinstance(x.corpo.dados, str) else ""
        n = math.dist(x.a, x.b)
        if texto and n > alvos.get(texto, (20.0, None))[0]:
            direita = max(x.a, x.b)
            alvos[texto] = (n, tuple(direita + 0.15 * (np.array(min(x.a, x.b)) - direita)))
    return [([t], q, 1.0) for t, (_n, q) in alvos.items()]


def _na_abertura(f: _Folha, d, c, e: float, leva, na_longarina: bool) -> list:
    """O perfil da abertura na ponta do painel, com os rebites e a massa, e a pingadeira embaixo da verga. `leva`: de (do vão para o painel, para fora) à folha."""
    if not _marca(d, c.face, ar.CONTORNO):
        return []
    tampa = fx.tampa_da_abertura(e, 1000 * d.valores["rufo"])
    dobras = [(u - 1.0 if u <= 0 else u, h if h != e else e + 1.0) for u, h in fx.perfil_da_abertura(e, tampa)]
    lado = 1.0
    grossa(f, N_PERFIL, [leva(*q) for q in dobras], 1.2)
    aba, fora, encosta, _pinga = fx.NA_ABERTURA
    eu, eh = (np.subtract(leva(*q), leva(0.0, 0.0)) for q in ((1.0, 0.0), (0.0, 1.0)))
    u0 = fora + 0.5 * encosta
    rebite(f, leva(u0, e + 1.6), eh)
    massa(f, leva(fora + encosta + 2.0, e + 2.0), 2.2)
    notas = [([f"{_marca(d, c.face, ar.CONTORNO)}  PERFIL DA ABERTURA"], leva(0.55 * fora, e + aba), lado), (REBITE, leva(u0, e + 3.0), lado), ([fx.MASSA, "AO LONGO DO PERFIL"], leva(fora + encosta + 4.0, e + 3.0), lado)]
    for (a, b), texto in (((dobras[2], dobras[3]), f"{fora:.0f}"),):
        f.medida(leva(0.0, a[1]), leva(fora, b[1]), eh, COTA_1, texto)
    if c.titulo == VERGA and (m := _marca(d, c.face, ar.DA_VERGA)):
        g = [(u - 2.6 if u <= 0 else u, h if h else -0.5) for u, h in fx.pingadeira_da_verga(e, tampa)]
        grossa(f, N_PERFIL, [leva(*q) for q in (*g[:2], g[5], g[6])], 1.2)
        f.reta(N_PERFIL, leva(g[1][0], -0.4), leva(fx.SOBE_NA_VERGA, -0.4))
        notas.append(([f"{m}  {ar.NOMES[ar.DA_VERGA].upper()}"], leva(-2.6, e + 0.5 * aba), lado))
    if na_longarina:
        rebite(f, leva(-3.4 if c.titulo == VERGA else -1.6, -14.0), -eu)
        massa(f, leva(-1.0, e + aba - tampa - 2.0), 2.2)
    return notas


def _ate_a_de_baixo(face, s: float) -> tuple[float, float]:
    """(mm do corte até embaixo da longarina que se vê, a cota dela)."""
    a = max((a for a in face.apoios if a < s - 0.1), default=min(face.apoios, default=s))
    return max(1000 * (s - a), 0.0) + 150.0, float(face.no_espaco(0.0, a, 0.0)[2])


def _deitado(f: _Folha, o, d, c, tudo, p: mp.Painel, _no_piso: bool) -> None:
    """Visto do alto, com o de fora embaixo: o painel, o perfil da abertura, a barra que fica ao lado do vão e a longarina de baixo."""
    barras, face = _barras(o), d.p.faces[c.face]
    (x0, x1), _y = c.meia
    lado, s = (1.0 if x1 > -x0 else -1.0), c.pontas[0][1]
    e, longe = p.e, abs(x1 if x1 > -x0 else x0)
    fundo, debaixo = _ate_a_de_baixo(face, s)

    def serve(x) -> bool:
        b = barras.get(getattr(x.dono, "elemento_id", "")) if x.tipo == pd.PERFIL else None
        if b is None or b.funcao not in SEGURAM:
            return False
        if b.funcao == bm.LONGARINA:
            return abs(b.inicio[2] - debaixo) < 0.01
        return abs(float((1000 * (np.array(b.inicio) + np.array(b.fim)) / 2 - c.centro) @ c.direita)) < JUNTO_DO_VAO
    ls = [x for x in _linhas(f, o, c, tudo, serve, fundo) if x.cortada or barras[x.corpo.dono.elemento_id].funcao == bm.LONGARINA]
    mv.desenhar(f, ls)

    def leva(u, h) -> tuple:
        return (lado * u, -h)
    for h in (0.0, e):
        f.reta(N_CHAPA, leva(0.0, h), leva(longe, h))
    f.reta(N_CHAPA, leva(0.0, 0.0), leva(0.0, e))
    mt.quebra(f, leva(longe, -2.0), leva(longe, e + 2.0))
    isolante(f, 2.0, longe - 2.0, 1.0, e - 1.0, lambda q: leva(*q))
    notas, caixa = [([mt.caixa_alta(d)], leva(0.75 * longe, e), lado)], [x0, -e - 20.0, x1, 0.0]
    x = fx.do_painel(fx.PASSANTE, d.p.variante)
    mt.parafuso(f, leva(25.0, e), (0.0, -1.0), x.compr)
    notas.append(([x.texto, "02x POR PAINEL EM CADA LONGARINA"], leva(25.0, 8.0 - x.compr + e), lado))
    achadas: dict = {}
    for linha in ls:
        achadas.setdefault(id(linha.corpo), (linha.corpo, []))[1].extend((linha.a, linha.b))
    encosta = False
    for corpo, qs in achadas.values():
        xs, ys = zip(*qs)
        caixa[3] = max(caixa[3], *ys)
        da_longarina = barras[corpo.dono.elemento_id].funcao == bm.LONGARINA
        encosta = encosta or not da_longarina and min(ys) < 5.0
        alvo = (lado * longe, (min(ys) + min(max(ys), c.meia[1][1])) / 2) if da_longarina else ((min(xs) + max(xs)) / 2, max(ys))
        notas.append(([_nome(o, corpo)], alvo, lado if da_longarina else -lado))
    notas += [(t, q, -lado if "PERFIL DA" in t[0] else lado) for t, q, _l in _na_abertura(f, d, c, e, leva, encosta)]
    em_coluna(f, caixa, notas, 8.0)


def _canto(f: _Folha, o, d, c, tudo, p: mp.Painel, _no_piso: bool) -> None:
    """Visto do alto, com o de fora embaixo: os dois painéis cortados a 45°, a cantoneira de fora da obra, a de dentro do manual e as longarinas de baixo."""
    barras, e, dentro = _barras(o), p.e, fx.CANTONEIRA
    x, aba = next((x, 1000 * x.aba) for x, _m in d.arremates if x.face == c.face and x.tipo == ar.CANTOS and _passa(c, x))
    (x0, x1), (_y0, y1) = c.meia
    lado, fundo = (-1.0 if x1 > -x0 else 1.0), _ate_a_de_baixo(d.p.faces[c.face], c.pontas[0][1])
    de_fora = float((1000 * np.array(x.abas[0][0]) - c.centro) @ c.direita) - 1000 * ar.FOLGA * lado
    longe, sobe = abs((x0 if lado > 0 else x1) - de_fora), y1 + e

    def serve(q) -> bool:
        b = barras.get(getattr(q.dono, "elemento_id", "")) if q.tipo == pd.PERFIL else None
        return b is not None and b.funcao == bm.LONGARINA and abs(b.inicio[2] - fundo[1]) < 0.01
    ls = _linhas(f, o, c, tudo, serve, fundo[0])
    mv.desenhar(f, ls)

    def leva(u, v) -> tuple:
        """u: do canto de fora ao longo desta parede; v: ao longo da outra."""
        return (de_fora - lado * u, v - e)
    for a, b in (((0.0, 0.0), (longe, 0.0)), ((e, e), (longe, e)), ((0.0, 0.0), (0.0, sobe)), ((e, e), (e, sobe)), ((0.0, 0.0), (e, e))):
        f.reta(N_CHAPA, leva(*a), leva(*b))
    mt.quebra(f, leva(longe, -2.0), leva(longe, e + 2.0))
    mt.quebra(f, leva(-2.0, sobe), leva(e + 2.0, sobe))
    isolante(f, e + 2.0, longe - 2.0, 1.0, e - 1.0, lambda q: leva(*q))
    isolante(f, 1.0, e - 1.0, e + 2.0, sobe - 2.0, lambda q: leva(*q))
    grossa(f, N_PERFIL, [leva(*q) for q in ((aba, -1.2), (-1.2, -1.2), (-1.2, aba))], 1.2)
    grossa(f, N_PERFIL, [leva(*q) for q in ((e + dentro, e + 1.0), (e + 1.0, e + 1.0), (e + 1.0, e + dentro))], 1.2)
    eu, ev = np.array((-lado, 0.0)), np.array((0.0, 1.0))
    for q, n in (((aba - 12.0, -1.8), -ev), ((-1.8, aba - 12.0), -eu), ((e + dentro - 10.0, e + 1.6), ev), ((e + 1.6, e + dentro - 10.0), eu)):
        rebite(f, leva(*q), n)
    for q in ((aba + 2.0, -1.5), (-1.5, aba + 2.0), (e + dentro + 2.0, e + 1.5), (e + 1.5, e + dentro + 2.0)):
        massa(f, leva(*q), 2.2)
    nomes: dict = {}
    for q in ls:
        nomes.setdefault(_nome(o, q.corpo), []).extend((q.a, q.b))
    notas = [([f"{_marca(d, c.face, ar.CANTOS)}  CANTONEIRA DE FORA {aba:.0f}x{aba:.0f} mm"], leva(-1.8, 0.35 * aba), lado), ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], leva(-3.6, aba - 12.0), lado),
             ([fx.MASSA, "NA PONTA DAS ABAS"], leva(-3.5, aba + 3.0), lado), ([mt.caixa_alta(d)], leva(0.0, 0.8 * sobe), lado),
             ([f"CANTONEIRA DE DENTRO {dentro:.0f}x{dentro:.0f} mm"], leva(e + 1.5, e + 0.3 * dentro), -lado)]
    for nome, qs in nomes.items():                           # a chamada chega ao lado de dentro da longarina
        xs, ys = zip(*qs)
        notas.append(([nome], (min(xs) if lado > 0 else max(xs), (min(ys) + max(ys)) / 2), -lado))
    f.medida(leva(0.0, -1.8), leva(aba, -1.8), -ev, COTA_1, f"{aba:.0f}")
    em_coluna(f, (min(x0, de_fora), -e, max(x1, de_fora), y1), notas, 8.0)


def _passa(c, x) -> bool:
    """O corte passa na altura desta cantoneira, perto do canto."""
    z = [q[2] for aba in x.abas for q in aba]
    return min(z) < c.centro[2] / 1000 < max(z) and abs(float((1000 * np.array(x.abas[0][0]) - c.centro) @ c.direita)) < 1000 * ar.MESMO_CANTO


def _outro_isofachada(d, c, edificio) -> bool:
    """O canto é de fora e a outra parede também é de Isofachada da mesma espessura: os dois painéis se encontram a 45°."""
    x = next((x for x, _m in d.arremates if x.face == c.face and x.tipo == ar.CANTOS and _passa(c, x)), None)
    if x is None or float((np.array(x.abas[1][2]) - np.array(x.abas[1][0])) @ c.cima) < 0.0:          # a aba do canto de dentro vira para o lado de quem está fora
        return False
    return ar.painel_do_encontro(edificio, d, c.face, x) == (d.p.produto.nome, d.p.variante.nome)
