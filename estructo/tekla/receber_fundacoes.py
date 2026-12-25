"""Fundações do modelo do Tekla → sapatas e blocos sobre estacas do Estructo (TK.3b). Sem Qt.

A placa (ou o bloco lançado como peça de prumo) com estacas embaixo é bloco; sem elas, sapata. O chanfro da sapata sai do volume da peça:
o topo plano é o do Estructo (a caixa dos pilares mais a folga), e a altura da borda é a que dá o mesmo volume.
"""
from __future__ import annotations

import math
import re

from shapely.geometry import Point, Polygon

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.geometria.solidos import COMPRIMENTO_ESTACA_VISTA, _anti_horario
from estructo.modelo import sapatas as sp
from estructo.modelo.blocos import para_local
from estructo.modelo.elementos import BlocoEstacas, Sapata

ENCOSTA = 0.30            # m: entre o topo da fundação e a base do pilar
EMBUTIMENTO = 0.05        # m: o do lançamento de blocos, quando a peça não diz
CABECA = 0.30             # m: a estaca pode parar a até isto abaixo do fundo do bloco
CHANFRO = 0.995           # parte do volume do prisma acima da qual a sapata é reta
CORRIDA = re.compile(r"CORRIDA|STRIP", re.I)
BLOCO = re.compile(r"BLOCO|PILE ?CAP", re.I)
ESTACA = re.compile(r"ESTACA|PILE(?! ?CAP)", re.I)


def montar(r) -> None:
    """Põe em `r.e` as fundações das peças de `r.fundacoes`; depois dos pilares."""
    placas, estacas = [], []
    r.sem_embutimento = []
    for p in r.fundacoes:
        if (p.tipo == "Estaca" or not p.tipo and ESTACA.search(p.nome)) and p.secao and p.secao[0] == "Circular":
            estacas.append(p)
        elif p.tipo in ("VigaAlavanca", "Tubulão", "Tubulao") or CORRIDA.search(p.nome) or not p.contorno:
            r.fora["outras fundações (tubulões, vigas-alavanca, sapatas corridas)"] += 1
        else:
            placas.append(p)
    livres = list(estacas)
    for p in placas:
        planta = Polygon(p.contorno)
        dela = [q for q in livres if p.z0 - CABECA <= q.z1 < p.z1 and planta.contains(Point(q.linha[0][:2]))]
        livres = [q for q in livres if q not in dela]
        pilares = [q for q in r.e.pilares if planta.buffer(0.01).contains(Point(q.x, q.y)) and abs(r.origem[q.id][0].z0 - p.z1) <= ENCOSTA]
        pav = _pavimento(r, p, pilares)
        pilares = [q for q in pilares if q.nasce_pavimento_id == pav.id]
        if dela:
            _bloco(r, p, pav, pilares, dela)
        elif p.tipo == "Bloco" or not p.tipo and BLOCO.search(p.nome) and not re.search("SAPATA|FOOTING", p.nome, re.I):
            r.fora["blocos sem estacas"] += 1
        else:
            _sapata(r, p, pav, pilares)
    if livres:
        r.fora["estacas soltas"] += len(livres)
    if r.sem_embutimento:
        r.avisos.append(f"Blocos {', '.join(r.sem_embutimento)}: as estacas param no fundo do bloco no Tekla; ficaram embutidas {EMBUTIMENTO * 100:.0f} cm. "
                        "Confira.")
    for pav in r.e.pavimentos:
        r._numerar(pav.sapatas, "S", [(s.id, s.origem) for s in pav.sapatas])
        r._numerar(pav.blocos, "B", [(b.id, b.origem) for b in pav.blocos])


def _pavimento(r, p, pilares):
    """A planta em que os pilares dela nascem; sem pilar, a gravada na peça ou a mais próxima do topo."""
    if pilares:
        return next(q for q in r.e.pavimentos if q.id == pilares[0].nasce_pavimento_id)
    try:
        cota = float(str(p.dados.get("pavimento") or "").rpartition("|")[2])
    except ValueError:
        cota = p.z1
    return min(r.e.pavimentos, key=lambda q: abs(q.cota - cota))


def _lugar(p, pilares) -> tuple[tuple[float, float], float, list]:
    """(origem, giro, contorno local) da peça em planta: a origem no pilar, quando é um só."""
    planta = Polygon(p.contorno)
    cantos = _anti_horario(p.contorno)
    lados = sorted(zip(cantos, (*cantos[1:], cantos[0])), key=lambda s: -math.dist(*s))
    (a, b), quarto = lados[0], math.pi / 2
    giro = math.remainder(math.atan2(b[1] - a[1], b[0] - a[0]), quarto)
    if len(pilares) == 1 and pilares[0].forma == "Retangular" and abs(math.remainder(pilares[0].angulo - giro, quarto)) < 1e-3:
        giro = pilares[0].angulo                                          # no giro do pilar, quando os lados acompanham os dele
    giro = 0.0 if abs(giro) < 1e-6 else giro
    origem = (pilares[0].x, pilares[0].y) if len(pilares) == 1 else (planta.centroid.x, planta.centroid.y)
    quadro = BlocoEstacas(origem=origem, angulo=giro)
    local = [para_local(quadro, q) for q in cantos]
    if len(local) == 4:                                                   # o retângulo com os lados exatos, que a chanfrada pede
        us, vs = sorted(q[0] for q in local), sorted(q[1] for q in local)
        if us[1] - us[0] < 2e-3 and us[3] - us[2] < 2e-3 and vs[1] - vs[0] < 2e-3 and vs[3] - vs[2] < 2e-3:
            u0, u1, v0, v1 = (round(q, 4) for q in ((us[0] + us[1]) / 2, (us[2] + us[3]) / 2, (vs[0] + vs[1]) / 2, (vs[2] + vs[3]) / 2))
            local = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return origem, giro, [(round(u, 6), round(v, 6)) for u, v in local]


def _bloco(r, p, pav, pilares, estacas) -> None:
    origem, giro, contorno = _lugar(p, pilares)
    bloco = BlocoEstacas(p.nome or "Bloco", origem=origem, angulo=giro, contorno=contorno, altura=round(p.z1 - p.z0, 4),
                         desnivel_topo=round(pav.cota - p.z1, 4), pilares=[q.id for q in pilares])
    cabeca = max(q.z1 for q in estacas)
    bloco.embutimento = round(max(cabeca - p.z0, 0.0), 4)
    if bloco.embutimento < 0.005:                                         # a peça da estaca para no fundo do bloco
        bloco.embutimento = EMBUTIMENTO
        r.sem_embutimento.append(p.nome or "Bloco")
    locais = sorted((*para_local(bloco, q.linha[0][:2]), q.secao[1], q.z1 - q.z0, q.tipo) for q in estacas)
    for k, (u, v, d, c, tipo) in enumerate(sorted(locais, key=lambda q: (-round(q[1], 2), q[0])), start=1):
        # a estaca sem comprimento vai ao Tekla como um toco, só para a vista
        toco = tipo == "Estaca" and c <= COMPRIMENTO_ESTACA_VISTA + 1e-3
        bloco.estacas.append(Estaca(f"E{k}", round(u, 4) + 0.0, round(v, 4) + 0.0, round(d, 3), comprimento=None if toco else round(c, 3)))
    r.origem[bloco.id] = [p, *estacas]
    pav.blocos.append(bloco)


def _sapata(r, p, pav, pilares) -> None:
    origem, giro, contorno = _lugar(p, pilares)
    h = round(p.z1 - p.z0, 4)
    s = Sapata(p.nome or "Sapata", tipo="Associada" if len(pilares) > 1 else "Isolada", origem=origem, angulo=giro, contorno=contorno, altura=h,
               altura_borda=h, desnivel_topo=round(pav.cota - p.z1, 4), pilares=[q.id for q in pilares])
    base = Polygon(contorno).area
    volume = float(p.dados.get("volume") or 0.0) / 1e9
    if volume and volume < CHANFRO * base * h:
        s.altura_borda = h / 2
        topo = sp.plataforma(r.e, pav.id, s)
        borda = None
        if topo is not None:
            u0, u1, v0, v1 = topo
            us, vs = [q[0] for q in contorno], [q[1] for q in contorno]
            meia = (max(us) - min(us) + u1 - u0) / 2 * (max(vs) - min(vs) + v1 - v0) / 2
            tronco = (base + 4 * meia + (u1 - u0) * (v1 - v0)) / 6
            borda = (volume - h * tronco) / (base - tronco) if base - tronco > 1e-6 else None
        if borda is not None and 0.01 < borda < h:
            s.altura_borda = round(borda, 3)
        else:
            s.altura_borda = h
            r.avisos.append(f"{p.nome or 'Sapata'}: a forma do topo não é a da sapata chanfrada do Estructo; entrou reta, com {h * 100:.0f} cm.")
    r.origem[s.id] = [p]
    pav.sapatas.append(s)
