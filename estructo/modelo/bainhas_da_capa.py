"""As bainhas do pilar pré-moldado por onde passa a armadura negativa da capa (PRE.13b, D-2979). Sem Qt; m.

A bainha corrugada atravessa o pilar de face a face, na posição de cada barra; a barra entra na obra e é grauteada, como o pino no furo da
viga (D-2976). Só há bainha onde o pilar segue acima das barras: no que termina na junta, elas passam por cima dele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

CONCRETO_NA_BAINHA = 0.025          # m, da bainha à face, ao topo do pilar e à bainha vizinha
FOLGA_DAS_BARRAS = 0.01            # a bainha é pelo menos isto maior que as barras dentro dela (D-2976)
TOL = 1e-3


@dataclass(frozen=True)
class BainhaDaCapa:
    pilar_id: str
    cota: float                     # do eixo dela
    eixo: str                       # "u" ou "v": o eixo da seção do pilar ao longo do qual ela corre
    posicao: float                  # no outro eixo, do canto da peça
    diametro: float                 # interno
    barra: float                    # mm
    viga: str = ""
    livre: float = math.inf         # m, do centro à face lateral mais perto
    livre_topo: float = math.inf    # m, do centro ao topo do pilar
    nivel: float = 0.0              # a cota do pavimento
    duas: tuple = ()                # as vigas que dividem a mesma bainha, com barras separadas

    @property
    def cabe(self) -> bool:
        """Se o furo, alargado para as barras de duas vigas, fica dentro do concreto."""
        return self.livre >= self.diametro / 2.0 - 1e-9 and self.livre_topo >= self.diametro / 2.0 + CONCRETO_NA_BAINHA - TOL

    @property
    def lugar(self) -> tuple:
        return self.pilar_id, round(self.cota, 3), self.eixo, round(self.posicao, 3)


def _seno_do_giro(a: float) -> float:
    return abs(math.sin(math.remainder(a, math.pi)))


def no_eixo(entrada, apoio) -> tuple[tuple[float, float], tuple[float, float], bool]:
    """(ponto do eixo no centro do apoio, direção ali, se o eixo dobra dentro do apoio)."""
    trechos, s = [], 0.0
    for a, b in zip(entrada.eixo, entrada.eixo[1:]):
        comp = math.dist(a, b)
        if comp > TOL:
            trechos.append((s, s + comp, a, ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)))
            s += comp

    def em(x):
        return next((t for t in trechos if x <= t[1] + 1e-9), trechos[-1])
    de, _ate, a, (ux, uy) = em(apoio.centro)
    direcoes = [em(x)[3] for x in (apoio.s0, apoio.s1)]
    dobra = any(abs(ux * q[1] - uy * q[0]) > TOL for q in direcoes)
    return (float(a[0]) + ux * (apoio.centro - de), float(a[1]) + uy * (apoio.centro - de)), (float(ux), float(uy)), dobra


def no_apoio(edificio, pav, viga, entrada, apoio, h_peca: float, meio_da_capa: float, criterio: float) -> tuple[list[BainhaDaCapa], list[str]]:
    """(bainhas das barras do `apoio` da capa em cada repetição da planta, avisos). `apoio`: o `ApoioDaCapa`, com as `posicoes`;
    `meio_da_capa`: do eixo da largura da peça ao da faixa das barras; `criterio`: o diâmetro mínimo do furo."""
    from estructo.geometria.solidos import faixa_viga
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo import topo_na_capa
    from estructo.vigas.entrada import PILAR
    na_viga = next(a for a in entrada.apoios if a.nome == apoio.nome)
    pilar = next((q for q in edificio.pilares if q.nome == apoio.nome), None)
    if na_viga.tipo != PILAR or pilar is None or not pc._pre_moldada(pilar):
        return [], []
    (x0, y0), (ux, uy), dobra = no_eixo(entrada, na_viga)
    da_viga = [(x - x0) * -uy + (y - y0) * ux for x, y in faixa_viga((x0, y0), (x0 + ux, y0 + uy), float(viga.b), viga.alinhamento, float(viga.excentricidade))]
    meio = (min(da_viga) + max(da_viga)) / 2.0 + meio_da_capa
    giro = math.atan2(uy, ux) - pilar.angulo
    ao_longo = None if dobra else "u" if _seno_do_giro(giro) < TOL else "v" if _seno_do_giro(giro - math.pi / 2) < TOL else None
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    prismas = topo_na_capa.solidos(edificio, pilar)
    locais = [[((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in p.contorno] for p in prismas]
    if not prismas:
        return [], []
    canto = [min(q[k] for contorno in locais for q in contorno) for k in (0, 1)]
    topo_da_peca = pc._topo(viga, entrada, na_viga.centro)
    saida, no_topo, rente = [], [], False
    for inst in edificio.instancias_de(pav.id):
        for x, y, phi, _marca in apoio.posicoes:
            cota, raio = inst.cota - topo_da_peca + y - h_peca, pc.diametro_do_furo(phi / 1000.0, criterio) / 2.0
            aqui = next((k for k, p in enumerate(prismas) if p.z0 - TOL <= cota < p.z1 - TOL), None)
            if aqui is None:
                continue                                       # a barra passa por cima do pilar
            livre_topo = max(p.z1 for p in prismas) - cota
            if livre_topo < raio + CONCRETO_NA_BAINHA - TOL:
                no_topo.append(livre_topo)
                continue
            if ao_longo is None or getattr(pilar, "inclinado", False):
                return [], [f"o pilar {pilar.nome} é inclinado, ou a viga chega nele em ângulo ou dobra nele: as bainhas da armadura da capa não saem na fôrma dele"]
            lado = meio + x - apoio.largura / 2.0
            px, py = x0 - uy * lado - pilar.x, y0 + ux * lado - pilar.y
            k = 1 if ao_longo == "u" else 0
            na_secao = (px * c + py * s, -px * s + py * c)[k]
            faces = [q[k] for q in locais[aqui]]
            livre = min(na_secao - min(faces), max(faces) - na_secao)
            if livre < raio:
                rente = rente or livre > -raio                 # além disso, a barra passa ao lado do pilar
                continue
            saida.append(BainhaDaCapa(pilar.id, round(cota, 4), ao_longo, round(na_secao - canto[k], 4), 2.0 * raio, phi, viga.nome,
                                      livre, livre_topo, inst.cota))
    avisos = []
    if no_topo:
        avisos.append(f"as barras da capa passam a {pc._numero(min(no_topo) * 100, 1)} cm do topo do pilar {pilar.nome}, sem concreto para a bainha: "
                      "termine o pilar no nível da junta com a capa, para elas passarem por cima, ou suba o pilar")
    if rente:
        avisos.append(f"no pilar {pilar.nome}, uma barra da capa passa rente à face lateral, sem lugar para a bainha: estreite a faixa das barras")
    return saida, avisos


def juntar(bainhas) -> list[BainhaDaCapa]:
    """As bainhas de um pilar. As barras de duas vigas quase no mesmo lugar (bitolas diferentes mudam a altura em milímetros) entram numa
    bainha só, em que as duas cabem lado a lado."""
    saida: list[BainhaDaCapa] = []
    for b in sorted(bainhas, key=lambda x: (*x.lugar, x.viga)):
        k = next((k for k, a in enumerate(saida) if a.eixo == b.eixo and math.hypot(a.cota - b.cota, a.posicao - b.posicao)
                  < (TOL if b.viga == a.viga else min(a.diametro, b.diametro) / 2.0)), None)
        if k is None:
            saida.append(b)
            continue
        a = saida[k]
        if b.viga in (a.viga, *a.duas):
            saida[k] = replace(a, diametro=max(a.diametro, b.diametro), barra=max(a.barra, b.barra))
            continue
        soma, fora = a.barra + b.barra, math.hypot(a.cota - b.cota, a.posicao - b.posicao)
        saida[k] = replace(a, diametro=max(a.diametro, b.diametro, soma / 1000.0 + fora + FOLGA_DAS_BARRAS), barra=soma, livre=min(a.livre, b.livre),
                           livre_topo=min(a.livre_topo, b.livre_topo), duas=(*(a.duas or (a.viga,)), b.viga))
    return saida


def conferir(bainhas) -> list[str]:
    """Os avisos das bainhas de um pilar: junto da face, encostadas, cruzadas ou com as barras de duas vigas."""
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
    if any(not b.cabe for b in lista):
        avisos.append("a bainha com as barras de duas vigas não cabe no concreto do pilar e não sai na fôrma")
    if any(b.cabe and b.livre < b.diametro / 2.0 + CONCRETO_NA_BAINHA - TOL for b in lista):
        avisos.append("a bainha da armadura da capa fica a menos de 2,5 cm da face lateral do pilar: estreite a faixa das barras")
    vigas = sorted({v for b in lista for v in b.duas})
    if vigas:
        avisos.append(f"as barras da capa de {' e '.join(vigas)} se encontram na mesma bainha: una as vigas numa só, para as barras passarem contínuas, ou desencontre as barras")
    if juntas:
        avisos.append("bainhas da armadura da capa a menos de 2,5 cm uma da outra: use menos barras, mais grossas, ou alargue a faixa delas")
    if cruzam:
        avisos.append("as bainhas da capa das duas direções se cruzam na mesma altura: desça as barras da capa das vigas de uma delas")
    return avisos


def encontram_barras(bainhas, arranjo, b: float, h: float, cobrimento: float, estribo_mm: float) -> bool:
    """Se alguma bainha bate numa barra longitudinal do pilar de seção b × h."""
    for barra in arranjo.barras(b, h, cobrimento=cobrimento, estribo_mm=estribo_mm):
        na_peca = {"u": barra.y + h / 2.0, "v": barra.x + b / 2.0}
        if any(abs(x.posicao - na_peca[x.eixo]) < x.diametro / 2.0 + barra.bitola_mm / 2000.0 - TOL for x in bainhas):
            return True
    return False
