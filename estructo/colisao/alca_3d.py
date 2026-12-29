"""PRE.23d e PRE.23g (D-3883 e D-4100): a alça de içamento em «Ferros em 3D», no IFC, no Viewer e no Tekla. Sem Qt.

Eixos (m): x ao longo da peça, y na largura e z da face de baixo para a de cima, por onde o laço sai. Cada alça fica no lugar da prancha e anda
o preciso para não cair num estribo nem numa barra. Quem a chama põe as outras barras antes."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.colisao import barra3d as b3
from estructo.concreto import alca_icamento as ai
from estructo.geometria.poligonos import distancia_ponto_segmento

ALCA = "ALÇA"
ATRAVESSAM = ("estribo", "bainha")
FOLGA = 0.002                                   # m, às barras que correm ao lado dela
PASSAGEM = 0.0014                               # m, a folga somada dos dois lados quando a barra do meio dá passagem
APERTADAS = (FOLGA, 0.001, 0.0005, 0.0002)      # m: na alma estreita com barra no meio, a maior que cabe entre ela e a do canto (PRE.23p)
ANDA, FOLGA_DO_GANCHO = 0.04, 0.008             # m: o mais que ela anda e o que o gancho do estribo toma ao lado dele
AFASTA = 0.03                                   # m, o mais que o estribo sai do lugar para dar passagem à alça (PRE.23q)


def colocar(a: dict, lugares, comprimento: float, altura: float, barras, elemento: str) -> list[b3.Barra3D]:
    """`a`: {"lugar": m das pontas, "phi", "desce", "perna"}; `lugares`: [(y, na ponta final?, lado preferido ±1)], um por alça."""
    phi, raio = a["phi"] / 1000.0, ai.pino(a["phi"]) / 2000.0
    r, saida = raio + phi / 2, []                                       # no eixo; as duas pernas ficam a 2·r uma da outra
    fundo, alto, ponta = altura - a["desce"], altura + ai.FORA, r + a["perna"]
    lado = [(r, alto), *_pernas(r, phi, ponta, fundo)]
    para_fora = max(a["lugar"] - (ponta + r + phi / 2 + ai.ATE_A_PONTA), 0.0)
    for y, no_fim, prefere in lugares:
        da_ponta, sentido = (comprimento, -1.0) if no_fim else (0.0, 1.0)
        x, desvio = _lugar(a["lugar"], y, phi, r, ponta, fundo, para_fora, barras, da_ponta, prefere)
        x, v = da_ponta + sentido * x, y + desvio
        pontos = [(x - u, v, z) for u, z in reversed(lado)] + [(x + u, v, z) for u, z in lado]
        saida.append(b3.Barra3D(f"{ALCA}#{len(saida) + 1}", tuple(pontos), bitola=a["phi"], aco=b3.ACO_LISO, pino=ai.pino(a["phi"]),
                                envolvente=a["phi"], elemento=elemento, sai_por=(0.0, 0.0, 1.0, altura)))
    return saida


def _lugar(x: float, y: float, phi: float, r: float, ponta: float, fundo: float, para_fora: float, barras, da_ponta: float,
           prefere: float) -> tuple[float, float]:
    """(m da ponta da peça, m que ela sai do eixo): o menor desvio na largura e, nele, o menor ao longo da peça em que a alça não atravessa barra
    nem estribo. Sem lugar com a `FOLGA`, ela fica quase encostada nas barras, amarrada nelas; sem nenhum, onde entra menos nos estribos."""
    em_pe = _estribos(barras, y, da_ponta)
    ramos = [(q, b.diametro() / 2000.0) for b in barras if b.papel == "estribo" for q in (min(p[1] for p in b.pontos), max(p[1] for p in b.pontos))]
    para_o_lado = sorted((k * 0.001 for k in range(-round(ANDA * 1000), round(ANDA * 1000) + 1)), key=lambda v: (abs(v), -v * prefere))
    pernas = _pernas(r, phi, ponta, fundo)
    ao_longo = _ao_longo(barras, pernas, phi, da_ponta, x)
    # ela só anda mais que `ANDA` onde não teria lugar nenhum, como entre as pernas de um tirante comprido (PRE.23r)
    for anda, folga in [(q, f) for q in (ANDA, 2 * ANDA) for f in APERTADAS]:
        passos = sorted((k * 0.001 for k in range(-int(min(para_fora, anda) * 1000 + 1e-6), round(anda * 1000) + 1)), key=lambda dx: (abs(dx), -dx))
        for v in para_o_lado:
            if any(abs(y + v - q) < phi / 2 + rb + folga for q, rb in ramos):
                continue
            juntas = [(u0, u1) for q, rb, dz, u0, u1 in ao_longo if math.hypot(y + v - q, dz) < phi / 2 + rb + folga]
            livres = [x + dx for dx in passos if not any(u0 < x + dx < u1 for u0, u1 in juntas)]
            if livres:
                falta = _falta_nos_estribos(r, phi, em_pe, pernas, _travessas(barras, y + v, phi, da_ponta), x)
                return next((q for q in livres if falta(q) <= 0.0), None) or min(livres, key=falta), v
    return x, 0.0


def _pernas(r: float, phi: float, ponta: float, fundo: float) -> list[tuple[float, float]]:
    """(m do eixo da alça, z) do pé de uma perna em pé à ponta do gancho dela."""
    return [(r, fundo), (ponta + r, fundo), (ponta + r, fundo + 2 * r), (ponta - 2 * phi, fundo + 2 * r)]


def _ao_longo(barras, pernas, phi: float, da_ponta: float, x: float) -> list[tuple[float, float, float, float, float]]:
    """(y, raio, na altura, de, até) das barras ao longo da peça: o trecho dela, m da ponta, em que o eixo da alça não pode ficar se passar em `y`,
    e quanto a barra está abaixo ou acima das `pernas` deitadas. Mais em cima, ela só encontra as pernas em pé. `x`: o lugar da alça."""
    saida, meia, fundo = [], pernas[0][0] + phi / 2, pernas[0][1]
    alcance, alto = pernas[1][0] + pernas[0][0] + phi / 2, pernas[2][1]
    for b in barras:
        rb = b.diametro() / 2000.0
        junta = phi / 2 + rb + FOLGA
        for p, q in zip(b.pontos, b.pontos[1:]) if b.papel != "estribo" else ():
            z0, z1 = sorted((p[2], q[2]))
            if z1 <= fundo - junta:
                continue
            (u0, y0), (u1, y1) = sorted(((abs(p[0] - da_ponta), p[1]), (abs(q[0] - da_ponta), q[1])))
            for m, falta in ((meia, max(fundo - z1, 0.0)), (alcance, max(fundo - z1, z0 - alto, 0.0))):
                if falta < junta:                                       # a barra do meio que dá passagem segue torta: vale o trecho junto da alça
                    ys = {y0 + (y1 - y0) * min(max((v - u0) / (u1 - u0), 0.0), 1.0) for v in (x - m - ANDA, x + m + ANDA)} if u1 - u0 > 1e-9 else {y0, y1}
                    saida += [(y, rb, falta, u0 - m, u1 + m) for y in ys]
    return saida


def _estribos(barras, y: float, ponta: float) -> set[tuple[float, float]]:
    """(m até a ponta da peça, raio) dos estribos que passam pelos dois lados de `y`."""
    return {(round(abs(b.pontos[0][0] - ponta), 6), b.bitola / 2000.0) for b in barras
            if b.papel in ATRAVESSAM and min(p[1] for p in b.pontos) < y < max(p[1] for p in b.pontos)}


def _travessas(barras, y: float, phi: float, ponta: float) -> list[tuple[float, float, float]]:
    """(m até a ponta da peça, z, raio) de onde os ramos deitados dos estribos cruzam o plano da alça."""
    saida = []
    for b in barras:
        if b.papel not in ATRAVESSAM:
            continue
        r = b.diametro() / 2000.0
        perto, pontos = phi / 2 + r + FOLGA, list(b.pontos)
        for p, q in zip(pontos, pontos[1:] + pontos[:1] if b.fechada else pontos[1:]):
            lados = sorted((p[1], q[1]))
            if lados[0] < y + perto and lados[1] > y - perto and lados[1] - lados[0] > 2 * r:
                t = min(max((y - p[1]) / (q[1] - p[1]), 0.0), 1.0)
                saida.append((abs(p[0] - ponta), p[2] + t * (q[2] - p[2]), r))
    return saida


def _falta_nos_estribos(r: float, phi: float, em_pe, pernas, travessas, x: float):
    """m da ponta → quanto a alça ali entra nos estribos (zero ou menos, nada): as duas pernas em pé passam ao lado deles e as deitadas
    (`pernas`, no plano da alça) não encontram as `travessas`."""
    perto = [t for t in travessas if abs(t[0] - x) < max(u for u, _z in pernas) + 3 * ANDA]
    em_pe = [t for t in em_pe if abs(t[0] - x) < r + 3 * ANDA]

    def falta(q: float) -> float:
        ao_lado = max((phi / 2 + re + FOLGA_DO_GANCHO - abs(q + lado * r - xe) for xe, re in em_pe for lado in (-1.0, 1.0)), default=0.0)
        deitada = max((phi / 2 + re + FOLGA - min(distancia_ponto_segmento((abs(xe - q), ze), a, b) for a, b in zip(pernas, pernas[1:]))
                       for xe, ze, re in perto), default=0.0)
        return max(ao_lado, deitada)
    return falta


# --- PRE.23q: quem dá passagem à alça onde ela não tem lugar -------------------------------------------------------------------
def abrir_no_meio(a: dict, lugares, comprimento: float, altura: float, barras) -> list[b3.Barra3D]:
    """As barras, com a do meio da alma desviada para um lado na primeira alça e para o outro na segunda, só o que falta para a alça caber entre
    ela e a barra (ou o estribo) do lado. Ela segue reta de uma alça à outra e na mesma altura; onde nem assim cabe, fica no lugar."""
    phi, r, fundo = a["phi"] / 1000.0, ai.pino(a["phi"]) / 2000.0 + a["phi"] / 2000.0, altura - a["desce"]
    ponta, desvio, do_meio, cabe = r + a["perna"], 0.0, set(), math.inf
    for y, no_fim, _prefere in lugares:
        da_ponta = comprimento if no_fim else 0.0
        ao_lado, no_meio = [], []
        for b in barras:
            rb = b.diametro() / 2000.0
            if b.papel == "estribo":
                ao_lado += [abs(q - y) - rb for q in (min(p[1] for p in b.pontos), max(p[1] for p in b.pontos))]
                continue
            for q, raio, dz, u0, u1 in _ao_longo([b], _pernas(r, phi, ponta, fundo), phi, da_ponta, a["lugar"]):
                if u0 < a["lugar"] < u1 and dz <= 0.0:
                    (no_meio if abs(q - y) < raio else ao_lado).append(abs(q - y) - raio if abs(q - y) >= raio else (b.id, raio))
        if not no_meio or not ao_lado:
            continue
        raio, livre = max(q for _i, q in no_meio), min(ao_lado)
        falta = phi + raio + PASSAGEM - livre
        cabe = min(cabe, livre - raio)
        if falta > 0.0:
            desvio = max(desvio, falta)
            do_meio |= {i for i, _q in no_meio}
    if not do_meio or desvio * (comprimento / 2) / (comprimento / 2 - a["lugar"]) > cabe:      # ela segue reta até a ponta da peça
        return list(barras)
    lado = -lugares[0][2] * desvio / (comprimento / 2 - a["lugar"])

    def de_lado(p):
        return p[0], p[1] + lado * (comprimento / 2 - p[0]), p[2]
    return [replace(b, pontos=tuple(de_lado(p) for p in b.pontos)) if b.id in do_meio else b for b in barras]


def afastar_estribos(alcas, barras, comprimento: float, contatos=(), pode_ficar=None) -> list[b3.Barra3D]:
    """As barras, com o estribo que ainda encontra uma alça afastado ao longo da peça, o preciso, sem encontrar outra barra.
    `pode_ficar(estribo, x)`: se ele tem ali o cobrimento."""
    from estructo.colisao import ocorrencias as oc
    contatos, saida = tuple(contatos), list(barras)
    for k, b in enumerate(saida):
        if b.papel != "estribo":
            continue
        x = b.pontos[0][0]
        alca = next((c for c in alcas if min(p[0] for p in c.pontos) - AFASTA < x < max(p[0] for p in c.pontos) + AFASTA), None)
        if alca is None or not oc.interpenetracoes([b, alca], contatos):
            continue
        perto = [alca, *(c for c in saida if c.id != b.id and min(p[0] for p in c.pontos) < x + 2 * AFASTA and max(p[0] for p in c.pontos) > x - 2 * AFASTA)]
        antes = {o.ids for o in oc.interpenetracoes([b, *perto], contatos) if b.id in o.ids and alca.id not in o.ids}
        gancho = math.copysign(b.diametro() / 1000.0, comprimento / 2 - x)    # o lado que fecha fica um diâmetro ao lado, para o meio da peça

        def livre(dx, b=b, perto=perto, antes=antes, gancho=gancho) -> bool:
            for d in (dx, dx + gancho):
                q = replace(b, pontos=tuple((p[0] + d, p[1], p[2]) for p in b.pontos))
                if any(b.id in o.ids and o.ids not in antes for o in oc.interpenetracoes([q, *perto], contatos)):
                    return False
            return True
        passos = sorted((n * 0.001 for n in range(-round(AFASTA * 1000), round(AFASTA * 1000) + 1)), key=abs)
        dx = next((d for d in passos if d and (pode_ficar is None or pode_ficar(b, x + d)) and livre(d)), 0.0)
        saida[k] = replace(b, pontos=tuple((p[0] + dx, p[1], p[2]) for p in b.pontos))
    return saida


def encontram(alcas, barras, contatos=()) -> bool:
    """Alguma alça ainda encontra outra barra?"""
    from estructo.colisao import ocorrencias as oc
    for alca in alcas:
        x0, x1 = (f(p[0] for p in alca.pontos) for f in (min, max))
        perto = [b for b in barras if max(p[0] for p in b.pontos) > x0 - AFASTA and min(p[0] for p in b.pontos) < x1 + AFASTA]
        if any(alca.id in o.ids for o in oc.interpenetracoes([alca, *perto], tuple(contatos))):
            return True
    return False
