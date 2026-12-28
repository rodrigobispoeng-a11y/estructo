"""As chapas a mais que o Advance Steel e o Tekla põem na placa de base e na chapa simples (MET.38d, pedido do Eng. Rodrigo de 27/12/2026): nervuras,
travessas e barra de cisalhamento na base; chapa de mesa a mesa, travas e enrijecedor atrás da alma na chapa simples.

Os contornos e as alturas de partida são os da calculadora «Ligação metálica» (`aco/ligacao_reforcos.py`, MET.38e), que dimensiona todas elas (D-4320).
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacao_reforcos as rf
from estructo.aco.ligacao_reforcos import BORDA_LIVRE, CHANFRO, RECUO
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf


def _comercial(t: float) -> float:
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS
    return next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.4), CHAPAS_COMERCIAIS[-1])


def _esbelta(b: float, minima: float) -> float:
    """A espessura que deixa a chapa de largura livre `b` compacta em aço de 250 MPa."""
    return _comercial(max(minima, b / (BORDA_LIVRE * math.sqrt(200000.0 / 250.0))))


def _faixa(a, b, t: float):
    """O rastro da chapa em pé, de `a` a `b` na placa."""
    from shapely.geometry import LineString
    return LineString([a, b]).buffer(t / 2, cap_style="flat")


def alem_do_perfil(v: dict) -> tuple[float, float]:
    """mm, o que a placa automática passa do perfil, na largura e no comprimento, para as nervuras caberem com os chumbadores por fora."""
    return {lm.NAS_MESAS: (0.0, 130.0), lm.NA_ALMA: (130.0, 0.0), lm.NAS_DUAS: (130.0, 130.0),
            lm.TRAVESSAS: ((v["t_nervura"] or 12.5) + 110.0, 170.0)}.get(v["nervuras"], (0.0, 0.0))


# --- a placa de base ------------------------------------------------------------------------------------------------------
def na_base(ident: str, v: dict, f, q, pe, s: str, p, do_pe, largura: float, comprimento: float, furos, d: float):
    """As nervuras e a barra de cisalhamento de um pé. Devolve o que elas ocupam na placa, do centro dela, em mm, para os furos de graute desviarem."""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    X, Y, Z = q.R[:, 1], q.R[:, 2], np.array([0.0, 0.0, 1.0])
    dx, dy, topo = v["desvio_x"], v["desvio_y"], v["graute"] + v["espessura"]
    ocupa, nome_da_chapa = [], f"CH{s}"

    def no_lugar(x, y, z) -> np.ndarray:                     # x e y do centro do pilar
        return pe + (x * X + y * Y + z * Z) / 1000.0

    def marcar(a, b, t: float, o_que: str) -> None:
        faixa = _faixa((a[0] - dx, a[1] - dy), (b[0] - dx, b[1] - dy), t)
        if any(faixa.distance(Point(x, y)) < 0.9 * d for x, y, _o in furos):
            raise lm.LigacaoInvalida(f"há chumbador em cima d{o_que}: mude o espaçamento ou a quantidade deles")
        ocupa.append(faixa)

    # (raiz na face do perfil, direção para fora, até onde a placa vai)
    raizes = []
    fechado = p.forma in pf.FECHADAS
    if v["nervuras"] in (lm.NA_ALMA, lm.NAS_DUAS):
        a, b = (-p.b / 2, p.b / 2) if fechado else gl._alma(q)  # noqa: SLF001
        raizes += [("A", (b, 0.0), X, (1.0, 0.0), largura / 2 + dx - b), ("B", (a, 0.0), -X, (-1.0, 0.0), largura / 2 - dx + a)]
    if v["nervuras"] in (lm.NAS_MESAS, lm.NAS_DUAS):
        eixo = 0.0 if p.forma in ("I", *pf.FECHADAS) else sum(gl._alma(q)) / 2  # noqa: SLF001 — no U, no plano da alma
        raizes += [("C", (eixo, p.h / 2), Y, (0.0, 1.0), comprimento / 2 + dy - p.h / 2), ("D", (eixo, -p.h / 2), -Y, (0.0, -1.0), comprimento / 2 - dy - p.h / 2)]
    if raizes:
        maior = max(r[-1] for r in raizes) - RECUO
        alta = v["h_nervura"] or rf.altura_da_nervura(maior)
        t = v["t_nervura"] or _esbelta(maior, 9.5)
        f.auto.update(h_nervura=rf.altura_da_nervura(maior), t_nervura=_esbelta(maior, 9.5))
        feitas = []
        for letra, (x, y), fora, (i, j), sobra in raizes:
            longa = math.floor(sobra - RECUO)
            if longa < rf.LARGURA_MINIMA:
                raise lm.LigacaoInvalida("a placa quase não passa do perfil, e as nervuras não cabem: aumente a placa")
            marcar((x, y), (x + i * longa, y + j * longa), t, "a nervura")
            f.chapa(f"NV{letra}{s}", no_lugar(x, y, topo), fora, Z, rf.nervura(longa, alta), t, v["aco"])
            feitas.append(f"NV{letra}{s}")
        _soldar(f, v, f"SN{s}", ident, feitas)
        _soldar(f, v, f"SP{s}", nome_da_chapa, feitas)
    if v["nervuras"] == lm.TRAVESSAS:
        if p.forma not in ("I", "RQ", "RR") and not fechado or p.forma == "TC":
            raise lm.LigacaoInvalida("as travessas pedem perfil I ou tubo de faces planas")
        longa = rf.comprimento_da_travessa(comprimento, dy)
        if longa < p.h + 2 * CHANFRO:
            raise lm.LigacaoInvalida("a placa quase não passa do perfil, e as travessas não cabem: aumente a placa")
        t = v["t_nervura"] or _comercial(12.5)
        alta = v["h_nervura"] or rf.altura_da_travessa(longa, p.h)
        f.auto.update(t_nervura=_comercial(12.5), h_nervura=rf.altura_da_travessa(longa, p.h))
        if p.b / 2 + t + RECUO > largura / 2 - abs(dx) + 0.5:
            raise lm.LigacaoInvalida("a placa é estreita para as travessas: aumente a largura")
        m, contorno = longa / 2, rf.travessa(longa, alta, p.h)
        feitas = []
        for letra, lado in (("A", 1), ("B", -1)):
            x = lado * (p.b + t) / 2
            marcar((x, -m), (x, m), t, "a travessa")
            f.chapa(f"TV{letra}{s}", no_lugar(x, 0.0, topo), Y, Z, contorno, t, v["aco"])
            feitas.append(f"TV{letra}{s}")
        _soldar(f, v, f"SN{s}", ident, feitas)
        _soldar(f, v, f"SP{s}", nome_da_chapa, feitas)
    if v["barra"] != lm.SEM_BARRA:
        larga = v["b_barra"] or gl._abaixo(max(80.0, 0.6 * p.b), 10.0)  # noqa: SLF001
        funda, t = v["h_barra"] or v["graute"] + 75.0, v["t_barra"] or 25.0
        f.auto.update(b_barra=gl._abaixo(max(80.0, 0.6 * p.b), 10.0), h_barra=v["graute"] + 75.0, t_barra=25.0)  # noqa: SLF001
        if funda < v["graute"] + 25.0:
            raise lm.LigacaoInvalida("a barra de cisalhamento quase não passa do graute: aumente a altura dela")
        feitas = [f"BC{s}"]
        marcar((-larga / 2, 0.0), (larga / 2, 0.0), t, "a barra de cisalhamento")
        f.chapa(f"BC{s}", no_lugar(0.0, 0.0, v["graute"]), X, -Z, gl._retangulo(-larga / 2, larga / 2, 0.0, funda), t, v["aco"])  # noqa: SLF001
        if v["barra"] == lm.EM_CRUZ:
            for letra, lado in (("A", 1), ("B", -1)):
                marcar((0.0, lado * t / 2), (0.0, lado * larga / 2), t, "a barra de cisalhamento")
                f.chapa(f"BC{letra}{s}", no_lugar(0.0, lado * t / 2, v["graute"]), lado * Y, -Z, gl._retangulo(0.0, (larga - t) / 2, 0.0, funda), t, v["aco"])  # noqa: SLF001
                feitas.append(f"BC{letra}{s}")
            _soldar(f, v, f"SC{s}", feitas[0], feitas[1:])
        # penetração total, como na Figura 24 da NBR 8800 e no cálculo
        f.soldar(f"SB{s}", nome_da_chapa, feitas, {**v, "solda": ps.TOTAL, "perna": None}, lados=ps.DOIS_LADOS)
    return unary_union(ocupa) if ocupa else None


def _soldar(f, v: dict, chave: str, principal: str, secundarias) -> None:
    """Filete dos dois lados de cada chapa, com a perna pedida ou, sem ela, a mínima."""
    f.soldar(chave, principal, secundarias, {**v, "solda": ps.FILETE, "perna": v["perna_reforco"]}, lados=ps.DOIS_LADOS)


# --- a chapa simples ------------------------------------------------------------------------------------------------------
def altura_livre(e, w) -> tuple[float, float]:
    """mm, na viga de apoio: de uma mesa à outra, da altura do encontro."""
    z0, z1 = gl._extensao(e.w, e, e.Z)  # noqa: SLF001
    return z0 + w.tf, z1 - w.tf


def de_mesa_a_mesa(v: dict, e, w, aba: float, contorno: list, largura: float, meio: float, altura: float, desce: float) -> list:
    """O contorno da chapa que enche a viga de apoio até a ponta das mesas e segue até os parafusos."""
    if e.em_pe or not aba:
        raise lm.LigacaoInvalida("a chapa de mesa a mesa é para a viga que chega à alma de outra viga")
    if v["inclinada"] and e.segue or gl._queda(e)[0]:  # noqa: SLF001
        raise lm.LigacaoInvalida("a chapa de mesa a mesa pede a viga e o apoio de nível")
    baixo, cima = (z - desce for z in altura_livre(e, w))
    if meio + altura / 2 > cima + 0.5 or meio - altura / 2 < baixo - 0.5:
        raise lm.LigacaoInvalida("a viga que chega passa das mesas do apoio: use a chapa simples comum")
    return rf.mesa_a_mesa(baixo, cima, meio - altura / 2, meio + altura / 2, aba, largura, min(rf.canto_da_alma(w.tf, gl._raio(e.w.nome)), aba / 2))  # noqa: SLF001


def na_simples(obra, v: dict, f, e, w, apoio: str, s: str, aba: float, chapas: list, meio: float, altura: float, desce: float) -> None:
    """As travas entre as mesas do pilar, em cima e embaixo da chapa, e o enrijecedor do outro lado da alma."""
    if v["travas"]:
        if not e.em_pe or not aba or v["dentro"]:
            raise lm.LigacaoInvalida("as travas são para a viga que chega à alma do pilar e para antes das mesas dele")
        if w.forma != "I":
            raise lm.LigacaoInvalida("as travas pedem pilar de perfil I")
        t = v["t_reforco"] or v["espessura"]
        y0, y1 = (y + lado * w.tf for y, lado in zip(gl._extensao(e.w, e, e.Y), (1, -1)))  # noqa: SLF001
        fundo = math.floor(aba)
        c = rf.canto_do_enrijecedor(rf.acima(gl._raio(e.w.nome), 5.0), fundo, y1 - y0)  # noqa: SLF001
        feitas = []
        for letra, z in (("C", meio + altura / 2 + t / 2), ("B", meio - altura / 2 - t / 2)):
            f.chapa(f"TR{letra}{s}", e.p(0.0, 0.0, z + desce), e.X, e.Y, [(0.0, y0 + c), (c, y0), (fundo, y0), (fundo, y1), (c, y1), (0.0, y1 - c)], t, v["aco"])
            feitas.append(f"TR{letra}{s}")
        _soldar(f, v, f"ST{s}", apoio, feitas)
        _soldar(f, v, f"SA{s}", chapas[0], [*feitas, *chapas[1:]][:2])
    if v["atras"]:
        if w.forma != "I" or not aba:
            raise lm.LigacaoInvalida("o enrijecedor atrás é para a alma de um perfil I")
        t = v["t_reforco"] or v["espessura"]
        if e.em_pe:
            raise lm.LigacaoInvalida("o enrijecedor atrás é para a viga de apoio; no pilar, use as travas")
        baixo, cima = altura_livre(e, w)
        fundo = math.floor((w.b - w.tw) / 2)
        c = rf.canto_do_enrijecedor(rf.canto_da_alma(w.tf, gl._raio(e.w.nome)), fundo, cima - baixo)  # noqa: SLF001
        # no plano do meio das chapas da frente
        longe = [float((np.array(f.chapas[i].origem) - e.o) @ e.Y) * 1000 for i in chapas]
        f.chapa(f"EA{s}", e.p(-w.tw, sum(longe) / len(longe), 0.0), -e.X, e.Z, gl._retangulo(0.0, fundo, baixo, cima, c, (0, 3)), t, v["aco"])  # noqa: SLF001
        _soldar(f, v, f"SE{s}", apoio, [f"EA{s}"])
    if v["travas"] or v["atras"]:
        f.auto["t_reforco"] = v["espessura"]
