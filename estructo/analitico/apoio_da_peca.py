"""PRE.6b (ADR-0022, D-2837 e D-2838): a peça pré-moldada assenta fora do eixo do apoio, no consolo, na aba ou em metade do topo.

Do nó do apoio ao ponto em que ela assenta há uma ligação rígida: na grelha, uma barra (`elo_rigido` com seção e material RIGID);
no pórtico, o offset da ponta da barra. Este módulo acha essas ligações no modelo pronto, para as cargas, os diagramas e o
consolo. Sem Qt. Unidades: kN, m.

PRE.6j (D-2975): a viga solidarizada com o pilar só assenta no consolo nos casos articulados (o peso próprio). O modelo tem então, na grelha
e no pórtico, os dois caminhos: a barra rígida até o ponto de apoio, solta nos outros casos, e a própria viga até o nó do pilar, solta dele
nos articulados.
"""
from __future__ import annotations

import math
import weakref
from dataclasses import dataclass, replace

from estructo.analitico import articulacao
from estructo.analitico import contrato as ct

MOTIVO_APOIO_DA_PECA = "apoio_da_peca"
MOTIVO_CARGA = "trecho_ate_o_eixo"
CASO_DO_PESO = "PP"                      # o caso articulado: a peça montada, a laje e a capa
_RIGIDAS: dict = {}


@dataclass(frozen=True)
class PontaAssentada:
    barra: ct.BarraAnalitica                 # a primeira da peça, do ponto de apoio para o vão
    ponta: str                               # "i" ou "j": a dela no ponto de apoio
    apoio: tuple[float, float]               # (x, y) do nó do apoio
    fora: tuple[float, float]                # (x, y) do ponto em que a peça assenta
    rigida: ct.BarraAnalitica | None         # a barra rígida da grelha; None no pórtico
    coberto: float = 0.0                     # m, do trecho rígido com barra da peça por cima (linhas da laje na grelha)
    trecho: tuple[str, ...] = ()             # PRE.6j: as barras da viga entre o ponto de apoio e o nó do pilar; vazio na que fica no consolo

    @property
    def comprimento(self) -> float:
        return math.dist(self.apoio, self.fora)

    @property
    def so_no_peso(self) -> bool:
        """A viga assenta aqui só no peso próprio, e depois vai até o pilar (PRE.6j)."""
        return bool(self.trecho) and bool(self.rigida.liberacoes_caso_i or self.rigida.liberacoes_caso_j)


def barra_do_consolo(rigida: ct.BarraAnalitica, ligacao: dict, liberadas) -> ct.BarraAnalitica:
    """PRE.6j: a barra rígida da viga que vai até o pilar: solta no ponto de apoio e, no peso próprio, com os GL `liberadas` livres nele. Na
    solidarizada na montagem não trabalha em caso nenhum."""
    p = "j" if ligacao["lado"] == "inicio" else "i"
    campos = {f"liberacoes_{p}": articulacao.SOLTA}
    if ligacao.get("rotula_no_peso"):
        campos[f"liberacoes_caso_{p}"] = tuple(gl in liberadas for gl in range(6))
    return replace(rigida, **campos)


def barras_rigidas(snap: ct.AnalysisSnapshot) -> dict[str, list[ct.BarraAnalitica]]:
    """{viga: barras rígidas} da grelha; guardado pela identidade do snapshot, enquanto ele vive."""
    g = _RIGIDAS.get(id(snap))
    if g is not None and g[0]() is snap and g[1] is snap.barras:
        return g[2]
    indice: dict = {}
    for b in snap.barras:
        if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == MOTIVO_APOIO_DA_PECA:
            indice.setdefault(b.origem[0].elemento_id, []).append(b)
    chave = id(snap)
    _RIGIDAS[chave] = (weakref.ref(snap), snap.barras, indice)
    weakref.finalize(snap, _RIGIDAS.pop, chave, None)
    return indice


def pontas_assentadas(snap: ct.AnalysisSnapshot, viga_id: str, barras) -> list[PontaAssentada]:
    """As pontas da viga pré-moldada fora do eixo do apoio; `barras`: as deformáveis dela, da grelha ou do pórtico."""
    def xy(no: str) -> tuple[float, float]:
        n = snap.no(no)
        return n.x, n.y
    saida = []
    if any(b.offset_i or b.offset_j for b in barras):
        offsets = {o.id: o for o in snap.offsets if o.motivo == MOTIVO_APOIO_DA_PECA}
        for b in barras if offsets else ():
            for no, off, ponta in ((b.no_i, b.offset_i, "i"), (b.no_j, b.offset_j, "j")):
                if off in offsets:
                    (x, y), v = xy(no), offsets[off].vetor
                    saida.append(PontaAssentada(b, ponta, (x, y), (x + v[0], y + v[1]), None))
    rigidas = barras_rigidas(snap).get(viga_id, ())
    fora_do_no = {o.id: o.vetor for o in snap.offsets} if any(r.offset_i or r.offset_j for r in rigidas) else {}

    def ponta(b, no: str) -> tuple[float, float]:   # no pórtico, com a viga fora do centro do pilar (PRE.6j)
        (x, y), v = xy(no), fora_do_no.get(b.offset_i if no == b.no_i else b.offset_j, (0.0, 0.0, 0.0))
        return x + v[0], y + v[1]
    for rigida in rigidas:                          # sentido 1: do apoio (nó i) à peça; −1: da peça ao apoio (nó j)
        apoio, fora = (rigida.no_i, rigida.no_j) if rigida.origem[0].sentido > 0 else (rigida.no_j, rigida.no_i)
        f, a = ponta(rigida, fora), ponta(rigida, apoio)
        L = math.dist(a, f)
        u = ((f[0] - a[0]) / L, (f[1] - a[1]) / L)
        solta = all(rigida.liberacoes_i) or all(rigida.liberacoes_j)
        coberto, primeira, trecho = 0.0, None, []
        for b in barras:
            t = [(p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] for p in (ponta(b, b.no_i), ponta(b, b.no_j))]
            lado = max(abs((p[0] - a[0]) * u[1] - (p[1] - a[1]) * u[0]) for p in (ponta(b, b.no_i), ponta(b, b.no_j)))
            if lado <= 1e-3 and min(t) > (-1e-6 if solta else 1e-6) and max(t) <= L + 1e-6:
                coberto += abs(t[1] - t[0])
                trecho += [b.id] if solta else []
            elif fora in (b.no_i, b.no_j) and max(t) > L + 1e-6:
                primeira = b
        if primeira is not None:
            saida.append(PontaAssentada(primeira, "i" if primeira.no_i == fora else "j", a, f, rigida, coberto, tuple(trecho)))
    return saida


def cargas_ate_o_eixo(snap: ct.AnalysisSnapshot, vigas, cargas) -> list[ct.CargaConcentrada]:
    """D-2838: o que a peça recebe por metro entre o eixo do apoio e o ponto em que assenta. As barras param no ponto de apoio, e
    a carga desse trecho sumiria do pilar e do consolo; vai como força ao ponto de apoio, sem fazer momento no vão. O trecho é
    contado até o eixo, como na viga moldada no local. `vigas` = [(viga, ocorrência, barras)]; `cargas`: as distribuídas prontas."""
    por_ponta: dict[str, list] = {}
    for viga, ocorrencia, barras in vigas:
        for p in pontas_assentadas(snap, viga.id, barras):
            falta = p.comprimento - p.coberto
            if falta > 1e-6:
                por_ponta.setdefault(p.barra.id, []).append((viga, ocorrencia, p, falta))
    if not por_ponta:
        return []
    comprimentos = {}
    offsets = {o.id: o.vetor for o in snap.offsets}
    for bid, lista in por_ponta.items():
        b = lista[0][2].barra
        pontas = [tuple(c + d for c, d in zip((n.x, n.y, n.z), offsets.get(off, (0.0, 0.0, 0.0))))
                  for n, off in ((snap.no(b.no_i), b.offset_i), (snap.no(b.no_j), b.offset_j))]
        comprimentos[bid] = math.dist(*pontas)
    soma: dict[tuple, list] = {}
    for c in cargas:
        if c.trecho is None:
            for viga, ocorrencia, p, falta in por_ponta.get(c.barra_id, ()):
                soma.setdefault((c.barra_id, p.ponta, c.caso), [viga, ocorrencia, []])[2].append(c.q[2] * falta)
    return [ct.CargaConcentrada(ct.id_curto("P", caso, bid, ponta, MOTIVO_CARGA), caso, bid,
                                0.0 if ponta == "i" else ct.arred(comprimentos[bid]), (0.0, 0.0, math.fsum(partes)), (0.0, 0.0, 0.0),
                                (ct.OrigemAnalitica(viga.id, viga.revisao, "carga", None, ocorrencia, 1, MOTIVO_CARGA),))
            for (bid, ponta, caso), (viga, ocorrencia, partes) in soma.items()]


def peso_no_ponto_de_apoio(snap: ct.AnalysisSnapshot, vigas, cargas) -> tuple[list, list[ct.CargaConcentrada]]:
    """PRE.6j: (`cargas` sem o peso próprio das barras entre o ponto de apoio e o pilar, esse peso como força no ponto de apoio). É a regra
    da D-2838, sem alívio do momento do vão pelo balanço. `vigas` como em `cargas_ate_o_eixo`."""
    destino = {b: (viga, ocorrencia, p) for viga, ocorrencia, barras in vigas for p in pontas_assentadas(snap, viga.id, barras) if p.so_no_peso
               for b in p.trecho}
    if not destino:
        return list(cargas), []

    offsets = {o.id: o.vetor for o in snap.offsets}

    def comprimento(b) -> float:
        a, c = (tuple(p + d for p, d in zip((n.x, n.y, n.z), offsets.get(off, (0.0, 0.0, 0.0))))
                for n, off in ((snap.no(b.no_i), b.offset_i), (snap.no(b.no_j), b.offset_j)))
        return math.dist(a, c)
    por_id = {b.id: b for b in snap.barras}
    ficam, soma = [], {}
    for c in cargas:
        if c.caso != CASO_DO_PESO or c.barra_id not in destino:
            ficam.append(c)
            continue
        viga, ocorrencia, p = destino[c.barra_id]
        L = c.trecho[1] - c.trecho[0] if c.trecho is not None else comprimento(por_id[c.barra_id])
        soma.setdefault((p.barra.id, p.ponta), [viga, ocorrencia, p, []])[3].append(c.q[2] * L)
    return ficam, [ct.CargaConcentrada(ct.id_curto("P", CASO_DO_PESO, bid, ponta, "peso", MOTIVO_CARGA), CASO_DO_PESO, bid,
                                       0.0 if ponta == "i" else ct.arred(comprimento(p.barra)), (0.0, 0.0, math.fsum(partes)), (0.0, 0.0, 0.0),
                                       (ct.OrigemAnalitica(viga.id, viga.revisao, "carga", None, ocorrencia, 1, MOTIVO_CARGA),))
                   for (bid, ponta), (viga, ocorrencia, p, partes) in soma.items()]
