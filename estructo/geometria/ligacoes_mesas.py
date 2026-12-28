"""A macro das chapas nas mesas da viga, com a chapa simples na alma, no 3D (MET.38b). Sem Qt.

A ligação é a da calculadora: `aco.ligacao_mesas` sugere as medidas e monta as peças num sistema próprio, com o eixo da viga em Z = 0 e o do pilar em X = 0.
Aqui se lê o encontro no modelo, monta-se a ligação com os perfis dele e leva-se o resultado ao lugar, como na macro do assento.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.fabricacao import PARAFUSOS
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.ligacoes_metalicas import Feito, Vista, _conferir_furos, _Obra, _retangulo
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

VIGA, PILAR = la.VIGA, la.PILAR
COMO = {lm.PARAFUSADA: ms.PARAFUSADAS, lm.SOLDADA: ms.SOLDADAS}
DE_CIMA, DE_BAIXO, DA_ALMA = "CM1", "CM2", "CA"
MESMO_LUGAR = 0.040                                         # m: o enrijecedor que a ligação do outro lado do pilar já pôs


def medidas(v: dict, viga: str, pilar: str, auto: dict | None = None) -> lt.Parametros:
    """Os `Parametros` da calculadora com o que o usuário pediu; em `auto`, o que ele deixou em aberto."""
    auto = {} if auto is None else auto
    parafusada = v["prender"] == lm.PARAFUSADA
    d = PARAFUSOS[v["diametro"]][0] if v["diametro"] != lm.AUTOMATICO else 22.2
    p = ms.sugerir(la._barra(VIGA, viga), la._barra(PILAR, pilar), d, COMO[v["prender"]])  # noqa: SLF001
    p.casos = {"Geometria": (0.0,) * 6}

    def pedido(chave: str, sugerido: float) -> float:
        auto[chave] = sugerido
        return sugerido if v[chave] is None else float(v[chave])
    p.t_tala = pedido("t_mesa", p.t_tala)
    for chave, campo in (("perna_mesa", "solda_mesa"), ("perna", "solda_alma")):
        setattr(p, campo, pedido(chave, round(math.sqrt(2) * getattr(p, campo), 1)) / math.sqrt(2))
    if not parafusada:
        p.mesas.solda = pedido("perna_viga", round(math.sqrt(2) * p.mesas.solda, 1)) / math.sqrt(2)
    p = ms.com_folga(p, pedido("folga", max(p.folga, gl._acima(ms.folga_minima(p)))))  # noqa: SLF001
    diametro = v["diametro"] if v["diametro"] != lm.AUTOMATICO else min(PARAFUSOS, key=lambda k: abs(PARAFUSOS[k][0] - p.furos.d))
    d, furo = PARAFUSOS[diametro][:2]
    auto["diametro"] = diametro
    comum = {"d": d, "classe": v["classe"], "folga": furo - d}
    if parafusada:
        xs, ys = (sorted({q[k] for q in p.furos_mesa.posicoes}) for k in (0, 1))
        vaos = la._filas(v, "na_mesa", "passos_mesa", xs)  # noqa: SLF001
        comeca, gabarito = pedido("borda_mesa", xs[0]), pedido("gabarito", ys[-1] - ys[0])
        p.furos_mesa = replace(p.furos_mesa, posicoes=[(comeca + sum(vaos[:k]), y) for k in range(len(vaos) + 1) for y in (-gabarito / 2, gabarito / 2)], **comum)
        auto.update(na_mesa=len(vaos) + 1, **({"passos_mesa": la._texto(vaos)} if vaos else {}))  # noqa: SLF001
        minima = float(math.ceil(gabarito + 2 * lig.borda_minima(d) - 1e-9))
        p.mesas.largura_sup, p.mesas.largura_inf = max(p.mesas.largura_sup, minima), max(p.mesas.largura_inf, minima)
    else:
        p.mesas.comprimento = pedido("comprimento", p.mesas.comprimento)
    p.mesas.largura_sup, p.mesas.largura_inf = pedido("largura_cima", p.mesas.largura_sup), pedido("largura_baixo", p.mesas.largura_inf)
    # a chapa da alma acompanha as linhas
    zs, x = sorted({z for _x, z in p.furos.posicoes}), p.furos.posicoes[0][0]
    na_altura, na_ponta = p.altura_chapa - (zs[-1] - zs[0]), p.largura_chapa - x
    vaos = la._filas(v, "linhas", "passos", zs)  # noqa: SLF001
    auto.update(linhas=len(vaos) + 1, **({"passos": la._texto(vaos)} if vaos else {}))  # noqa: SLF001
    x = pedido("borda", x)
    p.altura_chapa, p.largura_chapa, p.t_chapa = pedido("altura", sum(vaos) + na_altura), pedido("largura", x + na_ponta), pedido("espessura", p.t_chapa)
    p.furos = replace(p.furos, posicoes=[(x, sum(vaos[:k]) - sum(vaos) / 2) for k in range(len(vaos) + 1)], **comum)
    if v["enrijecer"]:
        p.enrijecedores = pedido("t_enrijecedor", p.enrijecedores)
    else:
        p.enrijecedores = 0.0
    p.chanfro = pedido("chanfro_enrijecedor", p.chanfro)
    return p


def montar(v: dict, viga: str, pilar: str, auto: dict | None = None) -> tuple[lt.Parametros, mef.Ligacao]:
    try:
        p = medidas(v, viga, pilar, auto)
        return p, lt.montar(p)
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None


def _conferir(obra: _Obra, e, viga: str, pilar: str) -> None:
    for i in (viga, pilar):
        if pf.perfil(obra.de[i][0].nome).forma != "I":
            raise LigacaoInvalida(f"{obra.nome(i)} não é um perfil I ou H: as chapas nas mesas são ligação deles")
    if not e.em_pe:
        raise LigacaoInvalida("as chapas nas mesas da viga vão num pilar: entre duas vigas, use a chapa simples ou as cantoneiras")
    if gl._extensao(e.w, e, e.X)[1] > 1.0:  # noqa: SLF001
        raise LigacaoInvalida(f"{obra.nome(viga)} chega à alma de {obra.nome(pilar)}: as chapas das mesas se soldam na mesa do pilar. Gire o pilar ou use outra ligação")
    if abs(la._graus(e.tan)) > 0:  # noqa: SLF001
        raise LigacaoInvalida(f"{obra.nome(viga)} chega inclinada: as chapas das mesas pedem viga de nível. Use a chapa de topo ou a viga soldada")


def _caber_no_pilar(obra: _Obra, e, p: lt.Parametros, pilar: str) -> None:
    """As chapas se soldam na mesa do pilar com o filete por cima e por baixo: ele tem de passar delas."""
    ate = p.viga.secao.h / 2 + (p.t_tala + math.sqrt(2) * p.solda_mesa) / 1000
    zs = [float((q.origem + s * q.R[:, 0] - e.o) @ e.Z) for q in obra.de[pilar] for s in (q.s0, q.s1)]
    for falta, onde, faz in ((ate - max(zs), "em cima", "suba"), (ate + min(zs), "embaixo", "desça")):
        if falta > 1e-6:
            raise LigacaoInvalida(f"{obra.nome(pilar)} acaba antes da chapa de {onde}: {faz} o pilar {math.ceil(1000 * falta)} mm ou use a chapa de topo ou a viga soldada")


def _ja_postos(obra: _Obra, f: Feito, lugar, g: mef.Ligacao) -> set[str]:
    """Os enrijecedores da montagem que a viga do outro lado do pilar já pôs à mesma altura."""
    minhas = set(obra.x.criadas.values())
    outras = [c for c in (*obra.e.chapas_metalicas, *f.chapas.values()) if c.id not in minhas and abs(c.normal[2]) > 0.99]
    centro = lambda c: np.mean([c.ponto(*q) for q in c.contorno], axis=0)  # noqa: E731
    postas = [centro(c) for c in outras]
    saem = set()
    for x in g.pecas:
        if x.nome.startswith("Enrijecedor"):
            aqui = lugar.ponto(x.poligonos[0].mean(0))
            if any(abs(c[2] - aqui[2]) < MESMO_LUGAR and math.dist(c[:2], aqui[:2]) < MESMO_LUGAR for c in postas):
                saem.add(x.nome)
    return saem


def fazer(obra: _Obra, v: dict, f: Feito) -> None:
    viga, pilar = obra.x.pecas[:2]
    for k, e in enumerate(gl._encontros(obra, viga, pilar)):  # noqa: SLF001
        s, e = gl._numero(k), la._para_cima(e)  # noqa: SLF001
        _conferir(obra, e, viga, pilar)
        p, g = montar(v, e.q.nome, e.w.nome, f.auto)
        _caber_no_pilar(obra, e, p, pilar)
        # D-4245: a chapa da alma fica de um lado só dela, e na viga espelhada a montagem é o reflexo
        refletida = sum(viga in getattr(obra.x, c) for c in lm.DO_ESPELHO) % 2 == 1
        lugar = la._Lugar(np.column_stack([e.X, (-1.0 if refletida else 1.0) * np.cross(e.Z, e.X), e.Z]), lt._face(p) * lt.X, e.o)  # noqa: SLF001
        chaves = {ms.CHAPA_DE[1]: DE_CIMA, ms.CHAPA_DE[-1]: DE_BAIXO, "Chapa simples": DA_ALMA}
        ja, enrijecedores = _ja_postos(obra, f, lugar, g), []
        for x in sorted(g.pecas, key=lambda x: x.nome not in chaves):          # os enrijecedores por último: a tela escolhe a primeira, que tem alças
            if x.barra or x.nome in ja:
                continue
            if x.nome not in chaves:
                enrijecedores.append(f"EN{len(enrijecedores) + 1}{s}")
            la._chapa(f, chaves[x.nome] + s if x.nome in chaves else enrijecedores[-1], x, lugar, v["aco"])  # noqa: SLF001
        la._parafusos(obra, f, g, lugar, v, s)  # noqa: SLF001
        _soldar(f, v, p, viga, pilar, enrijecedores, s)
        f.cortar(viga, *e.corte(p.folga), -e.X)
        if f.vista is None:
            _vista(f, p, e, v)


def _soldar(f: Feito, v: dict, p: lt.Parametros, viga: str, pilar: str, enrijecedores: list[str], s: str) -> None:
    filete = lambda garganta: {"solda": ps.FILETE, "perna": round(math.sqrt(2) * garganta, 1)}  # noqa: E731
    f.soldar(f"S1{s}", pilar, [DE_CIMA + s, DE_BAIXO + s], filete(p.solda_mesa), lados=ps.DOIS_LADOS)
    f.soldar(f"S2{s}", pilar, [DA_ALMA + s], filete(p.solda_alma), lados=ps.DOIS_LADOS)
    if enrijecedores:
        f.soldar(f"SE{s}", pilar, enrijecedores, filete(p.solda_alma), lados=ps.CONTORNO)
    if v["prender"] == lm.SOLDADA:                          # a mais estreita que a mesa leva o cordão da ponta; a mais larga, só os da borda da mesa
        b = 1000 * p.viga.secao.b
        for j, (chave, largura) in enumerate(((DE_CIMA, p.mesas.largura_sup), (DE_BAIXO, p.mesas.largura_inf)), 3):
            f.soldar(f"S{j}{s}", viga, [chave + s], filete(p.mesas.solda), ps.OBRA, ps.CONTORNO if largura < b else ps.DOIS_LADOS)


def _vista(f: Feito, p: lt.Parametros, e, v: dict) -> None:
    """A chapa de cima, vista de cima, com a viga e o pilar."""
    larg, b, bp = p.mesas.largura_sup / 2, pf.perfil(e.q.nome).b / 2, pf.perfil(e.w.nome).b / 2
    comprimento = 1000 * ms._alem_dos_furos(p.furos_mesa) if v["prender"] == lm.PARAFUSADA else p.mesas.comprimento  # noqa: SLF001
    contorno = _retangulo(-larg, larg, 0.0, comprimento)
    furos = [(y, x, p.furos_mesa.d + p.furos_mesa.folga) for x, y in p.furos_mesa.posicoes] if v["prender"] == lm.PARAFUSADA else []
    if furos:
        _conferir_furos(f, contorno, furos, p.furos_mesa.d)
    larga = max(larg, bp) + 20
    f.vista = Vista(contorno, furos, [_retangulo(-b, b, p.folga, comprimento + 80), _retangulo(-larga, larga, -30.0, 0.0)], "Chapa da mesa de cima, vista de cima")
