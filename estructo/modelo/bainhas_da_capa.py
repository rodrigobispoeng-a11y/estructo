"""As bainhas do pilar pré-moldado por onde passa a armadura negativa da capa (PRE.13b, D-2979). Sem Qt; m.

A bainha corrugada atravessa o pilar de face a face, na posição de cada barra; a barra entra na obra e é grauteada, como o pino no furo da
viga (D-2976). Só há bainha onde o pilar segue acima das barras: no que termina na junta, elas passam por cima dele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

CONCRETO_NA_BAINHA = 0.025          # m, da bainha à face, ao topo do pilar e à bainha vizinha
TOL = 1e-3


@dataclass(frozen=True)
class BainhaDaCapa:
    pilar_id: str
    cota: float                     # do eixo dela
    eixo: str                       # "u" ou "v": o eixo da seção do pilar ao longo do qual ela corre
    posicao: float                  # no outro eixo, do canto da peça
    diametro: float                 # interno
    barra: float                    # mm

    @property
    def lugar(self) -> tuple:
        return self.pilar_id, round(self.cota, 3), self.eixo, round(self.posicao, 3)


def _seno_do_giro(a: float) -> float:
    return abs(math.sin(math.remainder(a, math.pi)))


def no_apoio(edificio, pav, viga, entrada, apoio, h_peca: float, meio_da_capa: float, criterio: float) -> tuple[list[BainhaDaCapa], list[str]]:
    """(bainhas das barras do `apoio` da capa em cada repetição da planta, avisos). `apoio`: o `ApoioDaCapa`, com as `posicoes`;
    `meio_da_capa`: do eixo da largura da peça ao da faixa das barras; `criterio`: o diâmetro mínimo do furo."""
    from estructo.geometria.solidos import faixa_viga, solidos_do_pilar
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.vigas.entrada import PILAR
    na_viga = next(a for a in entrada.apoios if a.nome == apoio.nome)
    pilar = next((q for q in edificio.pilares if q.nome == apoio.nome), None)
    if na_viga.tipo != PILAR or pilar is None or not pc._pre_moldada(pilar):
        return [], []
    (xa, ya), (xb, yb) = (tuple(map(float, entrada.eixo[k])) for k in (0, -1))
    comprimento = math.hypot(xb - xa, yb - ya)
    ux, uy = (xb - xa) / comprimento, (yb - ya) / comprimento
    da_viga = [(x - xa) * -uy + (y - ya) * ux for x, y in faixa_viga((xa, ya), (xb, yb), float(viga.b), viga.alinhamento, float(viga.excentricidade))]
    meio = (min(da_viga) + max(da_viga)) / 2.0 + meio_da_capa
    giro = math.atan2(uy, ux) - pilar.angulo
    ao_longo = "u" if _seno_do_giro(giro) < TOL else "v" if _seno_do_giro(giro - math.pi / 2) < TOL else None
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    prismas = solidos_do_pilar(edificio, pilar)
    locais = [[((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in p.contorno] for p in prismas]
    if not prismas:
        return [], []
    canto = [min(q[k] for contorno in locais for q in contorno) for k in (0, 1)]
    topo_da_peca = pc._topo(viga, entrada, na_viga.centro)
    saida, no_topo, na_face = [], [], False
    for inst in edificio.instancias_de(pav.id):
        for x, y, phi, _marca in apoio.posicoes:
            cota, raio = inst.cota - topo_da_peca + y - h_peca, pc.diametro_do_furo(phi / 1000.0, criterio) / 2.0
            aqui = next((k for k, p in enumerate(prismas) if p.z0 - TOL <= cota < p.z1 - TOL), None)
            if aqui is None:
                continue                                       # a barra passa por cima do pilar
            livre = max(p.z1 for p in prismas) - cota
            if livre < raio + CONCRETO_NA_BAINHA - TOL:
                no_topo.append(livre)
                continue
            if ao_longo is None or getattr(pilar, "inclinado", False):
                return [], [f"o pilar {pilar.nome} é inclinado ou a viga chega nele em ângulo: as bainhas da armadura da capa não saem na fôrma dele"]
            lado = meio + x - apoio.largura / 2.0
            px, py = xa + ux * na_viga.centro - uy * lado - pilar.x, ya + uy * na_viga.centro + ux * lado - pilar.y
            k = 1 if ao_longo == "u" else 0
            na_secao = (px * c + py * s, -px * s + py * c)[k]
            faces = [q[k] for q in locais[aqui]]
            livre = min(na_secao - min(faces), max(faces) - na_secao)
            if livre < 0.0:
                continue                                       # a barra passa ao lado do pilar
            na_face = na_face or livre < raio + CONCRETO_NA_BAINHA - TOL
            saida.append(BainhaDaCapa(pilar.id, round(cota, 4), ao_longo, round(na_secao - canto[k], 4), 2.0 * raio, phi))
    avisos = []
    if no_topo:
        avisos.append(f"as barras da capa passam a {pc._numero(min(no_topo) * 100, 1)} cm do topo do pilar {pilar.nome}, sem concreto para a bainha: "
                      "termine o pilar no nível da junta com a capa, para elas passarem por cima, ou suba o pilar")
    if na_face:
        avisos.append(f"no pilar {pilar.nome}, a bainha fica a menos de {pc._numero(CONCRETO_NA_BAINHA * 100, 1)} cm da face lateral: estreite a faixa das barras")
    return saida, avisos


def conferir(bainhas) -> list[str]:
    """Os avisos das bainhas de um pilar que se encostam ou se cruzam."""
    lista = list({b.lugar: b for b in bainhas}.values())
    juntas = cruzam = False
    for i, a in enumerate(lista):
        for b in lista[i + 1:]:
            raios, dz = (a.diametro + b.diametro) / 2.0, a.cota - b.cota
            if a.eixo != b.eixo:
                cruzam = cruzam or abs(dz) < raios - TOL
            else:
                juntas = juntas or math.hypot(dz, a.posicao - b.posicao) < raios + CONCRETO_NA_BAINHA - TOL
    avisos = []
    if juntas:
        avisos.append("bainhas da armadura da capa a menos de 2,5 cm uma da outra: use menos barras, mais grossas, ou alargue a faixa delas")
    if cruzam:
        avisos.append("as bainhas das vigas das duas direções se cruzam na mesma altura: desça as barras da capa de uma delas")
    return avisos


def encontram_barras(bainhas, arranjo, b: float, h: float, cobrimento: float, estribo_mm: float) -> bool:
    """Se alguma bainha bate numa barra longitudinal do pilar de seção b × h."""
    for barra in arranjo.barras(b, h, cobrimento=cobrimento, estribo_mm=estribo_mm):
        na_peca = {"u": barra.y + h / 2.0, "v": barra.x + b / 2.0}
        if any(abs(x.posicao - na_peca[x.eixo]) < x.diametro / 2.0 + barra.bitola_mm / 2000.0 - TOL for x in bainhas):
            return True
    return False
