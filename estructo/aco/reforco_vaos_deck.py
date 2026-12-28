"""Armadura em volta dos vãos médios da laje de steel deck (AS.9s, D-3908): NBR 6118:2023, 21.3.4, com as resistências do Anexo N da NBR 8800:2024. Sem Qt.

O vão corta a fôrma e a tela. De cada lado dele, uma faixa de laje com metade da largura do vão recebe barras dentro das nervuras até resistir ao mesmo momento que as duas
faixas e o vão resistiam juntos. Nas bordas de través, barras em cima da fôrma levam às faixas a carga das nervuras cortadas. kN, m e MPa; bitolas em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.aco import armadura_laje_mista as al
from estructo.aco import laje_mista as lm
from estructo.aco.balanco_deck import FYK, GAMA_S, ancoragem
from estructo.lajes.nervurada import area_tela

FYD = FYK / GAMA_S / 10                                   # kN/cm²
NAS_NERVURAS, DE_TRAVES = (8.0, 10.0, 12.5, 16.0, 20.0), (8.0, 10.0, 12.5, 16.0)
POR_LADO, POR_BORDA = 2, 4                                # barras, no máximo
SOBRE_A_FORMA = 0.020                                     # m de concreto entre a fôrma e a barra de través
FAIXA_DA_BORDA = 0.30                                     # m de laje que trabalha com as barras de través
ENTRE_BARRAS = 0.05                                       # m
SEM_BORDA = 0.10                                          # m: com a viga a menos disto da borda, não há nervura cortada a pendurar
FY_DA_FORMA = 280.0                                       # MPa, quando o catálogo não traz


@dataclass(frozen=True)
class Reforco:
    """O reforço de um vão, ou dos que contam como um só, em (t, s) da face da área."""
    nomes: tuple[str, ...]
    vao: tuple[float, float, float, float]    # t0, t1, s0, s1
    longas: tuple[tuple[float, float, float], ...]           # (t, s0, s1) de cada barra ao longo das nervuras
    curtas: tuple[tuple[float, float, float], ...]           # (s, t0, t1) de cada barra de través
    phi: float                                # das longas
    phi_traves: float
    necessaria: float                         # cm² das longas, nas duas faixas
    necessaria_traves: float                  # cm² em cada borda
    avisos: tuple[str, ...] = ()

    @property
    def massa(self) -> float:
        return al.ACO * math.pi / 4e6 * sum(phi ** 2 * (b - a) for phi, xs in ((self.phi, self.longas), (self.phi_traves, self.curtas)) for _x, a, b in xs)


def _cm2(phi: float, n: int = 1) -> float:
    return n * math.pi / 4 * (phi / 10) ** 2


def nas_faixas(b: float, npa: float, df: float, db: float, tc: float, fcd: float) -> float | None:
    """cm² de barras, a `db` da face de cima, para que duas faixas somando `b` de largura resistam ao momento de 2·b de laje. `npa`: kN/m da fôrma, a `df`; `fcd`: kN/m² do bloco.
    None quando a linha neutra entra na fôrma antes."""
    pede = 2 * b * npa * (df - npa / fcd / 2)
    # (N + F)·(...)  com a = (N + F)/(fcd·b): N·df + F·db − (N + F)²/(2·fcd·b) = pede
    n, k = npa * b, 2 * fcd * b
    p = k * db - 2 * n
    raiz = p * p / 4 - (n * n + k * (pede - n * df))
    if raiz < 0:
        return None
    f = p / 2 - math.sqrt(raiz)
    return f / FYD if (n + f) / (fcd * b) <= tc + 1e-9 else None


def momento_da_borda(q: float, nervura: float, b: float) -> float:
    """kN·m na borda de través: a metade da carga das nervuras cortadas, de `nervura` m, ao longo de `b`, pendurada no meio das duas faixas de b/2."""
    return q * nervura / 2 * b * b / 4


def cortante_das_faixas(q: float, vigas, s0: float, s1: float) -> float:
    """kN/m no apoio das faixas ao lado do vão: a carga delas e a metade da das nervuras cortadas, que chega nas bordas s0 e s1."""
    vao, antes, depois = vigas[1] - vigas[0], max(0.0, s0 - vigas[0]), max(0.0, vigas[1] - s1)
    return q * (vao / 2 + max(antes / 2 * (vao - antes) + depois ** 2 / 2, depois / 2 * (vao - depois) + antes ** 2 / 2) / vao)


def _escolher(serve, bitolas, maximo: int, minimo: int = 1) -> tuple[int, float] | None:
    """(quantas, bitola) com a menor área entre as que `serve(n, phi)` aceita."""
    boas = [(_cm2(phi, n), n, phi) for phi in bitolas for n in range(minimo, maximo + 1) if serve(n, phi)]
    return min(boas)[1:] if boas else None


def dimensionar(nomes, vao, vigas, largura_da_area: float, produto, d, peso: float, ht: float, fck: float, cobrimento: float, tela: str, q: float) -> Reforco:
    """`vigas`: s da viga antes e da depois; `peso`: kg/m² da fôrma; `q`: kN/m² de cálculo."""
    t0, t1, s0, s1 = vao
    b, tc, avisos = t1 - t0, ht - produto.altura, []
    area, fy, cg = d.area, d.fy, d.cg
    if not (area and fy and cg):                              # do peso da chapa, com o aço mais fraco das fôrmas do catálogo
        area, fy, cg = area or peso / al.ACO * 1e6, fy or FY_DA_FORMA, cg or 500 * produto.altura
        avisos.append("reforço calculado sem a área, o fy ou o centro da fôrma do catálogo, com valores estimados")
    npa, fcd = area * fy / lm.GAMA_A1 / 1000, 0.85 * lm.fragilidade(fck) * fck * 1000 / lm.GAMA_C

    def pedido(phi: float) -> float | None:
        return nas_faixas(b, npa, ht - cg / 1000, ht - cobrimento - phi / 2000, tc, fcd)

    def nas_duas_faixas(n: int, phi: float) -> bool:
        """Com a altura útil da bitola e o concreto que equilibra toda a armadura posta."""
        pede, posta = pedido(phi), 2 * _cm2(phi, n)
        return pede is not None and posta >= pede - 1e-9 and npa * b + posta * FYD <= fcd * b * tc + 1e-9
    longas = _escolher(nas_duas_faixas, NAS_NERVURAS, POR_LADO)
    if longas is None:
        avisos.append("as faixas de laje ao lado do vão não resistem com barras nas nervuras: use o requadro de aço")
        longas = POR_LADO, NAS_NERVURAS[-1]
    if cortante_das_faixas(q, vigas, s0, s1) > lm.cortante_vertical(produto, ht, fck):
        avisos.append("a força cortante não passa nas faixas de laje ao lado do vão: use o requadro de aço")
    n, phi = longas
    pede = pedido(phi)
    passo = produto.util / max(1, round(produto.util / produto.passo))
    eixos = [k * passo for k in range(int(largura_da_area / passo) + 2)]                # as nervuras, contadas do canto da área como na paginação
    meia = passo / 2 - produto.crista / 2 - produto.rampa                     # meia largura de baixo da nervura
    antes = max((x for x in eixos if x + meia <= t0 + 1e-6), default=t0 - meia)
    depois = min((x for x in eixos if x - meia >= t1 - 1e-6), default=t1 + meia)
    lado = [ENTRE_BARRAS * (k - (n - 1) / 2) for k in range(n)]
    das_longas = tuple((max(x + dx, cobrimento) if x is antes else min(x + dx, largura_da_area - cobrimento), *vigas) for x in (antes, depois) for dx in lado)
    # de través
    bordas, altura = [(s, k) for k, s, viga in ((-1, s0, vigas[0]), (1, s1, vigas[1])) if abs(s - viga) > SEM_BORDA], tc - SOBRE_A_FORMA
    m = max((momento_da_borda(q, abs(s - vigas[0 if k < 0 else 1]), b) for s, k in bordas), default=0.0)

    def pedido_t(phi: float) -> float:
        d = altura - phi / 2000
        x = d * (1 - math.sqrt(max(0.0, 1 - 2 * m / (fcd * FAIXA_DA_BORDA * d * d))))                # o bloco comprimido
        return max(m / (d - x / 2) / FYD, area_tela(tela) * b / 2)

    def na_borda(n: int, phi: float) -> bool:
        return pedido_t(phi) - 1e-9 <= _cm2(phi, n) <= 0.8 * 0.45 * (altura - phi / 2000) * fcd * FAIXA_DA_BORDA / FYD            # NBR 6118:2023, 14.6.4.3
    curtas = _escolher(na_borda, DE_TRAVES, POR_BORDA, 2) if bordas else (2, DE_TRAVES[0])
    if curtas is None:
        avisos.append("a borda de través do vão não resiste com barras na laje: use o requadro de aço")
        curtas = POR_BORDA, DE_TRAVES[-1]
    n, phi_t = curtas
    pede_t = pedido_t(phi_t) if bordas else 0.0
    passa = math.ceil(max(ancoragem(phi_t, fck, ht), b / 2) / 0.05 - 1e-6) * 0.05
    a, c = max(t0 - passa, cobrimento), min(t1 + passa, largura_da_area - cobrimento)
    if bordas and max(a - (t0 - passa), t1 + passa - c) > 1e-6:
        avisos.append("a barra de través chega à borda da laje antes de ancorar: termine-a em gancho")
    das_curtas = tuple((s + k * (cobrimento + phi_t / 2000 + ENTRE_BARRAS * j), a, c) for s, k in bordas for j in range(n))
    return Reforco(tuple(nomes), tuple(vao), das_longas, das_curtas, phi, phi_t, pede or 0.0, pede_t, tuple(f"{', '.join(nomes)}: {x}" for x in avisos))


def da_area(edificio, v: dict, face, cobrimento: float, tela: str, gama: float) -> list[Reforco]:
    """Um por vão médio, ou por grupo deles, da face."""
    from estructo.modelo import aberturas_piso as ap
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import catalogo_steel_deck as ct
    from estructo.modelo import produtos_fechamento as pr
    produto, variante = pr.do_painel(v)
    q = csd.por_area(v, gama)
    qd = lm.USO_ACO * q.chapa + lm.USO_CONCRETO * q.concreto + lm.USO_REVESTIMENTO * q.revestimento + lm.USO_VARIAVEL * q.sobrecarga
    saida, feitos = [], set()
    for x in face.domos:
        if x.classe != ap.REFORCO or x.grupo in feitos:
            continue
        feitos.add(x.grupo)
        try:
            d = ct.dados(edificio, produto.nome, variante.nome)
        except ValueError:
            d = ct.DadosDeck()                               # o aviso do catálogo sai na verificação da laje
        saida.append(dimensionar(x.juntos, x.grupo, ap.entre_vigas(x, face.donos), face.regiao.bounds[2], produto, d, variante.peso, v["laje"], v["fck"], cobrimento, tela, qd))
    if v["carga_concentrada"]:                               # `qd` é só por área
        saida = [replace(r, avisos=(*r.avisos, f"{', '.join(r.nomes)}: a carga concentrada não entra na armadura em volta do vão")) for r in saida]
    return saida
