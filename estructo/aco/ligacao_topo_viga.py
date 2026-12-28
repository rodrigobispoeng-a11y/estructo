"""MET.14i2: a chapa de topo da viga que chega à alma de outra viga, nos dois arranjos que levam momento. Sem Qt. Os eixos são os de `ligacao_tipos`.

Compensada: a viga perde as mesas no recorte, e chapas horizontais dos dois lados da alma dela, logo para dentro do corte, levam a força das mesas até a chapa de topo.
Frontal: a viga não se recorta; ela se parafusa numa chapa que fica por fora das mesas da viga de apoio, presa à alma dela por uma nervura em pé (D-4034)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z

COMPENSADA, FRONTAL = "compensada", "frontal"
COMO = {COMPENSADA: "Com chapas no lugar das mesas recortadas", FRONTAL: "Numa chapa por fora das mesas do apoio, com nervura"}
CHAPA_DE = {1: "Chapa de compensação de cima", -1: "Chapa de compensação de baixo"}
CHAPA_FRONTAL, NERVURA, NERVURA_DE_TRAS = "Chapa frontal", "Nervura da chapa frontal", "Nervura de trás"
LADOS = (-1, "esquerda"), (1, "direita")
ALEM_DO_RECORTE = 50.0                                      # mm, o mínimo que a chapa segue na parte da viga que ainda tem mesa
PASSA_DA_PORCA = 1.7                                        # diâmetros atrás da chapa frontal: a porca, de 0,8·d, e a meia largura da chave, de 0,866·d


@dataclass
class NaViga:
    """mm. `t` é a espessura das chapas de compensação ou a da chapa frontal; `solda`, a garganta dos cordões delas e da nervura."""
    como: str = COMPENSADA
    t: float = 9.5
    solda: float = 6.0 / math.sqrt(2)
    largura: float = 70.0                                   # de cada chapa de compensação, da face da alma para fora
    comprimento: float = 250.0                              # delas, da chapa de topo para dentro da viga
    recuo: float = 15.0                                     # da borda do recorte à face da chapa
    fora: float = 35.0                                      # da ponta da mesa do apoio à chapa frontal
    nervura: float = 9.5
    atras: bool = False                                     # outra nervura do outro lado da alma do apoio


def _de(p: lt.Parametros, como: str) -> bool:
    return p.na_viga is not None and p.tipo == lt.TOPO and p.apoio == lt.VIGA and p.na_viga.como == como


def compensada(p: lt.Parametros) -> bool:
    return _de(p, COMPENSADA)


def frontal(p: lt.Parametros) -> bool:
    return _de(p, FRONTAL)


def conferir(p: lt.Parametros) -> None:
    if p.na_viga.como not in COMO:
        raise LigacaoInvalida("escolha o arranjo da chapa de topo na alma da outra viga")
    if p.tipo != lt.TOPO or p.apoio != lt.VIGA:
        raise LigacaoInvalida("as chapas de compensação e a chapa frontal são da chapa de topo ligada à alma de outra viga")
    for q in filter(None, (p, p.outra)):
        if q.viga.secao.forma != "I" or q.viga.sobe:
            raise LigacaoInvalida(f"as chapas de compensação e a chapa frontal são para perfil I na horizontal: troque a viga «{q.viga.nome}» ou ligue-a direto na alma")
        if q.reforco > 0:
            raise LigacaoInvalida("as chapas de reforço da alma ocupam o lugar das de compensação: use umas ou outras")
    if p.outra is not None and any(q.na_viga is not None and q.na_viga.atras for q in (p, p.outra)):
        raise LigacaoInvalida("a viga do outro lado ocupa o lugar da nervura de trás: tire uma das duas")


# ------------------------------------------------------------------------------------------------ as chapas de compensação
def alturas(p: lt.Parametros) -> list[tuple[int, float]]:
    """(lado, z do meio em m) das chapas, só onde a mesa sai no recorte."""
    h, q = p.viga.secao.h / 2, p.na_viga
    return [(k, k * (h - (corte + q.recuo + q.t / 2) / 1000)) for k, corte in ((1, p.recorte_cima), (-1, p.recorte_baixo)) if corte > 0]


def faixa_livre(p: lt.Parametros, d: float) -> tuple[float, float]:
    """mm, entre que alturas uma fila de parafusos de diâmetro `d` livra as chapas de compensação e os cordões delas."""
    longe = p.na_viga.t / 2 + p.na_viga.solda * math.sqrt(2) + 0.866 * d + 2
    z = {k: 1000 * v - k * longe for k, v in alturas(p)}
    return z.get(-1, -math.inf), z.get(1, math.inf)


def por_as_chapas(p: lt.Parametros, g: Ligacao, face: float) -> None:
    """Dos dois lados da alma da viga, com cordões por cima e por baixo na alma e na chapa de topo; o canto das duas livra o cordão da alma."""
    q, s, topo = p.na_viga, p.viga.secao, "Chapa de topo"
    pe, t, larg = q.solda * math.sqrt(2), q.t / 1000, q.largura / 1000
    if p.viga.cone:
        raise LigacaoInvalida("as chapas de compensação ainda não aceitam viga de altura variável")
    if not alturas(p):
        raise LigacaoInvalida("nenhuma mesa da viga sai no recorte: não há o que compensar")
    if q.recuo < pe - 0.05:
        raise LigacaoInvalida(f"o recuo da chapa de compensação é menor que a perna do cordão dela, de {pe:.0f} mm: aumente-o")
    meia = s.tw / 2 + larg
    if meia > max(b for b, _ in lt._mesas(s)) / 2 + p.sobra_lat / 1000 + 1e-6:
        raise LigacaoInvalida("a chapa de compensação é mais larga que a chapa de topo: diminua a largura dela")
    x0 = face + p.t_chapa / 1000
    x1, c = x0 + q.comprimento / 1000, p.chanfro / 1000
    if x1 < face + (p.recorte_comprimento + ALEM_DO_RECORTE) / 1000 - 1e-6:
        raise LigacaoInvalida(f"a chapa de compensação tem de passar ao menos {ALEM_DO_RECORTE:.0f} mm do recorte, até onde a viga tem mesa: aumente o comprimento dela")
    if c > larg - 0.020 + 1e-6:
        raise LigacaoInvalida(f"o chanfro de {p.chanfro:.0f} mm não deixa lugar para a solda da chapa de compensação: diminua-o")
    inf, sup = lt._altura_da_chapa(p)
    baixo, cima = faixa_livre(p, p.furos.d)
    if len(z := alturas(p)) == 2 and z[0][1] - z[1][1] < t + 0.040:
        raise LigacaoInvalida("as chapas de compensação de cima e de baixo ficam uma em cima da outra: a alma que sobra é baixa demais")
    if any(not baixo - 2 <= v <= cima + 2 for _, v in p.furos.posicoes):
        raise LigacaoInvalida("há parafusos em cima das chapas de compensação ou sem lugar para a porca junto delas: mude as filas ou o recuo")
    for k, z in alturas(p):
        if (sup - z if k > 0 else z - inf) < t / 2 + pe / 1000 - 5e-5:
            raise LigacaoInvalida(f"a chapa de topo acaba antes da «{CHAPA_DE[k].lower()}» e do cordão dela: aumente a sobra")
        for lado, txt in LADOS:
            nome = f"{CHAPA_DE[k]}, {txt}"
            em = lambda x, y: x * X + lado * (s.tw / 2 + y) * Y + z * Z  # noqa: B023, E731
            canto = [em(x0, c), em(x0 + c, 0.0)] if c else [em(x0, 0.0)]
            g.pecas.append(Peca(nome, [np.array([*canto, em(x1, 0.0), em(x1, larg), em(x0, larg)])], t, p.aco_chapa))
            for v, onde in ((1, "por cima"), (-1, "por baixo")):
                g.soldas += [Solda(f"{nome}, na alma, {onde}", nome, f"{p.viga.nome} alma", em(x0 + c, 0.0), em(x1, 0.0), v * Z, q.solda, p.fw),
                             Solda(f"{nome}, na chapa de topo, {onde}", nome, topo, em(x0, c), em(x0, larg), v * Z, q.solda, p.fw)]


# ------------------------------------------------------------------------------------------------ a chapa frontal
def face_da_frontal(p: lt.Parametros) -> float:
    """m, do eixo do apoio à face da chapa frontal em que a chapa de topo encosta."""
    return max(b for b, _ in lt._mesas(p.pilar.secao)) / 2 + (p.na_viga.fora + p.na_viga.t) / 1000


def montar_frontal(p: lt.Parametros, g: Ligacao) -> None:
    q, a, no = p.na_viga, p.pilar.secao, lt._no_apoio(p)
    if p.recorte_cima or p.recorte_baixo:
        raise LigacaoInvalida("com a chapa frontal a viga não se recorta: ela para antes das mesas da viga de apoio")
    if p.pilar.cone:
        raise LigacaoInvalida("a chapa frontal ainda não aceita viga de apoio de altura variável")
    na_alma, face = lt._apoiar(p, g), face_da_frontal(p)
    lt._conferir_chapa_de_topo(p)
    inf, sup = lt._altura_da_chapa(p)
    _livrar_as_porcas(p)
    t = p.t_chapa / 1000
    g.pecas += [replace(lt._chapa_de_topo(p, CHAPA_FRONTAL, face - q.t / 2000, p.viga.cunha.faces(t)), t=q.t / 1000),
                lt._chapa_de_topo(p, "Chapa de topo", face + t / 2, p.viga.cunha.faces(t))]
    # os esforços valem na alma do apoio, como nas outras ligações com ela: o que há daí à chapa frontal é flexão dos parafusos e da nervura
    lt._ponta_da_viga(p if p.distancia is not None else replace(p, distancia=1000 * na_alma), g, face + t, face)
    g.contatos.append((CHAPA_FRONTAL, "Chapa de topo"))
    g.soldas += [lt._levada(s, face) for s in lt._soldas_na_ponta(p, p.viga, p.viga.cunha, t, "Chapa de topo", "")]
    lt._parafusos(p.furos, g, face * X, Y, Z, -X, ("Chapa de topo", CHAPA_FRONTAL))
    (bs, ts), (bi, ti) = lt._mesas(a)
    m, c = lt._meio_do_apoio(p), max(p.chanfro / 1000, a.raio)
    z0, z1, dentro = m - a.h / 2 + ti, m + a.h / 2 - ts, face - q.t / 1000
    f0, f1, borda = max(z0, inf), min(z1, sup), min(bs, bi) / 2
    pe = q.solda * math.sqrt(2) / 1000
    if f1 - f0 < 0.060:
        raise LigacaoInvalida("a chapa frontal pega menos de 60 mm da nervura, que vai de mesa a mesa da viga de apoio: mude o desnível")
    if c > min(borda - na_alma - 0.020, (z1 - z0) / 2 - 0.020) + 1e-6:
        raise LigacaoInvalida("o canto da nervura junto da alma do apoio não deixa lugar para a solda: diminua o chanfro")
    if q.fora < pe * 1000 - 0.05:
        raise LigacaoInvalida(f"a chapa frontal está perto demais da mesa do apoio para o cordão da nervura, de {1000 * pe:.0f} mm: aumente a distância")
    if any(abs(y) < q.nervura / 2 + 0.866 * p.furos.d + 1000 * pe for y, _ in p.furos.posicoes):
        raise LigacaoInvalida("as porcas batem na nervura da chapa frontal: afaste as colunas de parafusos")
    em = lambda x, z: x * X + z * Z  # noqa: E731
    frente = [em(borda, z0), em(dentro, f0), em(dentro, f1), em(borda, z1)]
    _nervura(p, g, NERVURA, 1, na_alma, borda, (z0, z1), c, frente)
    for lado, txt in LADOS:
        g.soldas.append(Solda(f"{NERVURA}, na chapa frontal, {txt}", NERVURA, CHAPA_FRONTAL, em(dentro, f0), em(dentro, f1), lado * Y, q.solda, p.fw))
    if q.atras:
        _nervura(p, g, NERVURA_DE_TRAS, -1, na_alma, borda, (z0, z1), c, [em(borda, z0), em(borda, z1)])
    assert no == f"{p.pilar.nome} alma"


def _nervura(p: lt.Parametros, g: Ligacao, nome: str, sentido: int, alma: float, borda: float, z: tuple[float, float], c: float, frente: list[np.ndarray]) -> None:
    """A chapa em pé no plano da alma da viga que chega, da alma do apoio à borda das mesas dele e daí até `frente`, com os cantos da alma chanfrados."""
    q, (z0, z1), ap = p.na_viga, z, p.pilar.nome
    vira = np.array([sentido, 1.0, 1.0])
    em = lambda x, zz: np.array([sentido * x, 0.0, zz])  # noqa: E731
    pol = [em(alma, z0 + c), em(alma + c, z0), *(f * vira for f in frente), em(alma + c, z1), em(alma, z1 - c)]
    g.pecas.append(Peca(nome, [np.array(pol)], q.nervura / 1000, p.aco_chapa))
    for lado, txt in LADOS:
        for onde, na, a, b in (("na alma", f"{ap} alma", em(alma, z0 + c), em(alma, z1 - c)), ("na mesa de cima", f"{ap} mesa superior", em(alma + c, z1), em(borda, z1)),
                               ("na mesa de baixo", f"{ap} mesa inferior", em(alma + c, z0), em(borda, z0))):
            g.soldas.append(Solda(f"{nome}, {onde}, {txt}", nome, na, a, b, lado * Y, q.solda, p.fw))


def _livrar_as_porcas(p: lt.Parametros) -> None:
    """Atrás da chapa frontal, a porca que cai na altura de uma mesa do apoio tem de caber antes dela."""
    a, m, d = p.pilar.secao, 1000 * lt._meio_do_apoio(p), p.furos.d
    mesas = [(m + k * 500 * (a.h - t), 1000 * t) for k, (_, t) in zip((1, -1), lt._mesas(a))]
    if p.na_viga.fora < PASSA_DA_PORCA * d - 0.05 and not all(lt._livre_de(z, d, mesas) for _, z in p.furos.posicoes):
        raise LigacaoInvalida(f"as porcas atrás da chapa frontal batem na mesa da viga de apoio: afaste a chapa ao menos {math.ceil(PASSA_DA_PORCA * d)} mm dela")


# ------------------------------------------------------------------------------------------------ medidas de partida
def _acima(v: float) -> float:
    return 5.0 * math.ceil(v / 5 - 1e-9)


def sugerir_compensada(p: lt.Parametros) -> None:
    """Chapas da espessura da mesa e da largura dela. O trecho depois do recorte tem cordão para a força que escoa a chapa: `t`·largura·fy/γa1 em dois filetes de
    0,6·fw·garganta/γw2 por milímetro."""
    s = p.viga.secao
    b, tf = 1000 * min(x for x, _ in lt._mesas(s)), 1000 * max(t for _, t in lt._mesas(s))
    q = p.na_viga = NaViga(COMPENSADA, t=lt._chapa(tf))
    pe = max(5.0, lig.perna_minima(min(q.t, 1000 * s.tw)), float(round(0.6 * q.t)))
    q.solda, q.largura, q.recuo = pe / math.sqrt(2), 5.0 * math.floor((b - 1000 * s.tw) / 2 / 5 + 1e-9), _acima(pe + 5)
    # o raio de concordância do apoio pode fazer a chapa de topo acabar antes do recorte: a de compensação desce com ela
    q.recuo = max(q.recuo, *(_acima(pe - sobra - corte) for sobra, corte in ((p.sobra_sup, p.recorte_cima), (p.sobra_inf, p.recorte_baixo)) if corte), 0.0)
    por_mm = 2 * 0.6 * p.fw * q.solda / 1.35
    q.comprimento = _acima(p.recorte_comprimento - p.t_chapa + max(ALEM_DO_RECORTE, q.t * q.largura * p.aco_chapa.fy / lt.lm.GAMA_A1 / por_mm))


def sugerir_frontal(p: lt.Parametros, d: float, gabarito: float) -> None:
    """Uma fila junto de cada mesa da viga e, na alta, outra no meio. As duas chapas são iguais, e a nervura tem a espessura da alma da viga ou mais."""
    s, borda = p.viga.secao, _acima(1.75 * d)
    h, tf, tw = 1000 * s.h, 1000 * max(t for _, t in lt._mesas(s)), 1000 * s.tw
    p.recorte_cima = p.recorte_baixo = p.recorte_comprimento = p.recorte_raio = 0.0
    p.t_chapa = lt._chapa(0.8 * d)
    sobra = _acima(p.solda_mesa * math.sqrt(2) + 5)
    p.sobra_sup = p.sobra_inf = sobra
    p.sobra_lat = 10.0
    q = p.na_viga = replace(p.na_viga, como=FRONTAL, t=p.t_chapa, fora=_acima(PASSA_DA_PORCA * d), nervura=lt._chapa(max(8.0, tw, 1000 * p.pilar.secao.tw)))
    q.solda = max(5.0, lig.perna_minima(min(q.t, q.nervura)), float(round(0.7 * q.nervura))) / math.sqrt(2)
    y = max(gabarito / 2, _acima(q.nervura / 2 + 0.866 * d + q.solda * math.sqrt(2) + 1))
    dentro = 5.0 * math.floor((h / 2 - tf - borda) / 5)
    if 2 * dentro < 2.7 * d:
        raise LigacaoInvalida("não cabem duas filas de parafusos entre as mesas da viga: use a chapa simples")
    zs = [-dentro, dentro] if h < 450 else [-dentro, 0.0, dentro]
    p.sobra_lat = max(p.sobra_lat, y + borda - 500 * max(b for b, _ in lt._mesas(s)))
    p.furos = lt.Furacao(d, posicoes=[(k * y, z) for z in zs for k in (-1, 1)])
