"""K.4b2: cargas nos geradores do Modelo IV (docs/analise/MODELO-ANALITICO.md, seção 7). Sem Qt e sem solver.

Leva as parcelas do somatório (K.4a/K.4b, `cargas.somatorios`) às barras do snapshot, caso a caso ("PP",
"Permanente", "Variável"), como carga distribuída uniforme no trecho deformável de cada barra (`CargaBarra`). O balanço
(soma das cargas nas barras = somatório) é o teste do gerador. Hipóteses em DUVIDAS D-59:
- laje (grelha): carga por área nas barras de laje pela área tributária, metade em cada direção da malha (as duas
  direções cobrem a mesma área): peso de cada barra = largura tributária × comprimento / 2. A soma desses pesos não é
  a área da laje nos bordos irregulares, nos furos, nos pilares e nas faixas das vigas; um fator linear em planta,
  f(x, y) = a + b·x + c·y no meio de cada barra, corrige os pesos para que a resultante e os momentos em torno dos
  dois eixos sejam os da carga uniforme na área da laje (contorno menos furos e aberturas), exatamente;
- o peso próprio da laje (γ × volume recortado, K.4b) entra como carga uniforme equivalente na mesma área;
- viga (grelha e pórtico): o total da viga (carga lançada × comprimento do eixo; peso próprio recortado) se reparte
  pelas barras dela na proporção do trecho do eixo que cada uma cobre (o trecho dentro do pilar não tem barra no
  pórtico, e a carga dele vai às barras vizinhas: resultante exata, momento aproximado);
- pilar (pórtico): γ × volume de cada lance (o sólido inteiro, como no somatório) nas barras do lance, na proporção da
  altura;
- lajes no pórtico: chegam pela transferência da grelha (ANA-02, K.3d); até lá o pórtico só leva vigas e pilares, com
  aviso.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

from estructo.analitico import contrato as ct
from estructo.cargas import somatorios as som
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos as sol
from estructo.modelo import pavimento_tipo as pt

MOTIVO = {"PP": "peso_proprio", "Permanente": "cargas_lancadas", "Variável": "cargas_lancadas"}
CORRECAO_GRANDE = 0.5        # |f − 1| acima disso, aviso (a malha cobre mal a laje)


def carregar_grelha(projeto, edificio, snap: ct.AnalysisSnapshot, pavimento_id: str,
                    ocorrencia: int = 1) -> ct.AnalysisSnapshot:
    """A grelha da ocorrência com as cargas das lajes e das vigas dela."""
    s = som.somar(projeto, edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    totais = _totais(s)
    cargas, diag = [], []
    geo = _Geometria(snap)
    aberturas = defaultdict(list)
    for a in pav.aberturas:
        ra = pt.ler(a, pavimento_id, ocorrencia)
        if len(ra.contorno) >= 3:
            aberturas[ra.laje_id].append([tuple(map(float, q)) for q in ra.contorno])
    for laje in sorted(pav.lajes, key=lambda x: x.id):
        if not any(e == laje.id for e, _c in totais):
            continue
        r = pt.ler(laje, pavimento_id, ocorrencia)
        barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id]
        partes, avisos = _partes_da_laje(geo, barras, [tuple(map(float, q)) for q in r.contorno],
                                         [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3]
                                         + aberturas[laje.id], r.nome, laje.id)
        diag += avisos
        cargas += _distribuir(geo, laje, ocorrencia, partes, totais, r.nome, diag)
    for viga in sorted(pav.vigas, key=lambda x: x.id):
        barras = [b for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == viga.id]
        cargas += _distribuir(geo, viga, ocorrencia, _partes_por_intervalo(barras), totais, viga.nome, diag)
    return _com_cargas(snap, cargas, diag, "grelha")


def carregar_portico(projeto, edificio, snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """O pórtico do edifício com o peso dos pilares e as cargas das vigas de todas as ocorrências."""
    gama = som.peso_especifico(projeto, edificio)
    geo = _Geometria(snap)
    cargas, diag = [], []
    z = {n.id: n.z for n in snap.nos}
    vigas, lances = defaultdict(list), defaultdict(list)
    for b in snap.barras:
        if b.tipo == "portico" and b.origem and b.origem[0].papel == "barra":
            o = b.origem[0]
            if o.motivo == "trecho_viga":            # a viga é de uma planta só: ID e ocorrência bastam
                vigas[(o.elemento_id, o.ocorrencia)].append(b)
            elif o.motivo == "lance_pilar":          # o lance se acha pela cota do meio da barra (os nós entre lances
                lances[o.elemento_id].append((b, (z[b.no_i] + z[b.no_j]) / 2))   # são comuns às duas plantas)
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        totais = _totais(som.somar(projeto, edificio, pav.id, inst.indice))
        for viga in sorted(pav.vigas, key=lambda x: x.id):
            barras = vigas.get((viga.id, inst.indice), [])
            cargas += _distribuir(geo, viga, inst.indice, _partes_por_intervalo(barras), totais, viga.nome, diag)
    for pilar in sorted(edificio.pilares, key=lambda x: x.id):
        for prisma in sol.solidos_do_pilar(edificio, pilar):
            barras = [b for b, zm in lances[pilar.id] if prisma.z0 < zm < prisma.z1]
            totais = {(pilar.id, "PP"): gama * prisma.volume}
            cargas += _distribuir(geo, pilar, prisma.ocorrencia, _partes_por_intervalo(barras), totais, pilar.nome,
                                  diag)
    if any(p.lajes for p in edificio.pavimentos):
        diag.append(ct.Diagnostico("aviso", "K4-LAJES-PORTICO", "as cargas das lajes chegam ao pórtico pela "
                                   "transferência da grelha (ANA-02, K.3d); ainda não aplicadas no pórtico"))
    return _com_cargas(snap, cargas, diag, "ELU_vertical")


def balanco(snap: ct.AnalysisSnapshot) -> dict[str, tuple[float, float, float]]:
    """Por caso: (força vertical para baixo, kN; momento dela em torno do eixo x, Σ F·y; em torno do eixo y, Σ F·x),
    com cada carga no meio do trecho deformável da barra."""
    geo = _Geometria(snap)
    saida = {c: [0.0, 0.0, 0.0] for c in som.CASOS}
    for c in snap.cargas:
        (xa, ya, _za), (xb, yb, _zb), comp = geo.trecho(c.barra_id)
        f = -c.q[2] * comp
        saida[c.caso][0] += f
        saida[c.caso][1] += f * (ya + yb) / 2
        saida[c.caso][2] += f * (xa + xb) / 2
    return {c: tuple(v) for c, v in saida.items()}


# --- auxiliares --------------------------------------------------------------------------------------------------
class _Geometria:
    def __init__(self, snap: ct.AnalysisSnapshot) -> None:
        self.nos = {n.id: (n.x, n.y, n.z) for n in snap.nos}
        self.offsets = {o.id: o.vetor for o in snap.offsets}
        self.barras = {b.id: b for b in snap.barras}

    def trecho(self, barra_id: str):
        """Pontas do trecho deformável (nó + offset) e o comprimento dele."""
        b = self.barras[barra_id]
        a = _soma(self.nos[b.no_i], self.offsets.get(b.offset_i, (0.0, 0.0, 0.0)))
        c = _soma(self.nos[b.no_j], self.offsets.get(b.offset_j, (0.0, 0.0, 0.0)))
        return a, c, math.dist(a, c)


def _soma(p, v):
    return (p[0] + v[0], p[1] + v[1], p[2] + v[2])


def _totais(s: som.Somatorio) -> dict[tuple[str, str], float]:
    """kN por (elemento, caso), das parcelas do somatório."""
    saida: dict[tuple[str, str], float] = defaultdict(float)
    for p in s.parcelas:
        saida[(p.elemento_id, p.caso)] += p.total
    return dict(saida)


def _partes_por_intervalo(barras) -> list[tuple[str, float]]:
    """(barra, fração do total): pelo trecho do eixo físico (viga) ou da altura (pilar) que a barra cobre."""
    medidas = [(b.id, b.origem[0].intervalo[1] - b.origem[0].intervalo[0]) for b in barras
               if b.origem[0].intervalo is not None]
    total = sum(m for _b, m in medidas)
    return [(b, m / total) for b, m in sorted(medidas)] if total > 0 else []


def _partes_da_laje(geo, barras, contorno, vazios, nome, laje_id):
    """(barra, fração) da laje: área tributária (largura × comprimento / 2) corrigida pelo fator linear que preserva a
    área e os momentos estáticos da laje (D-59)."""
    avisos = []
    area = abs(pg.area_assinada(contorno)) - sum(abs(pg.area_assinada(v)) for v in vazios)
    cx, cy = pg.centroide(contorno)
    sx, sy = abs(pg.area_assinada(contorno)) * cx, abs(pg.area_assinada(contorno)) * cy
    for v in vazios:
        a, (vx, vy) = abs(pg.area_assinada(v)), pg.centroide(v)
        sx, sy = sx - a * vx, sy - a * vy
    if area <= 0.0 or not barras:
        return [], avisos
    gx, gy = sx / area, sy / area                        # centroide da laje (referência, para condicionar)
    pesos = []
    for b in barras:
        (xa, ya, _), (xb, yb, _), comp = geo.trecho(b.id)
        pesos.append((b.id, b.largura_tributaria * comp / 2, (xa + xb) / 2 - gx, (ya + yb) / 2 - gy))
    m = [[0.0] * 3 for _ in range(3)]
    for _i, w, x, y in pesos:
        v = (1.0, x, y)
        for r in range(3):
            for c in range(3):
                m[r][c] += w * v[r] * v[c]
    alvo = [area, 0.0, 0.0]                              # momentos em torno do centroide da laje: zero
    coef = _resolver(m, alvo)
    if coef is None:
        soma = sum(w for _i, w, _x, _y in pesos)
        coef = (area / soma, 0.0, 0.0)
        avisos.append(ct.Diagnostico("aviso", "K4-MOMENTO", f"{nome}: barras da malha alinhadas; a carga da laje "
                                     "preserva a resultante mas não o momento", laje_id))
    a, b_, c = coef
    fatores = [(i, w, a + b_ * x + c * y) for i, w, x, y in pesos]
    if any(f <= 0.0 for _i, _w, f in fatores):
        # barra carregada para cima não é conservadora: fica só a resultante (fator único), com aviso (D-59)
        soma = sum(w for _i, w, _x, _y in pesos)
        fatores = [(i, w, area / soma) for i, w, _x, _y in pesos]
        avisos.append(ct.Diagnostico("aviso", "K4-FATOR-NEGATIVO", f"{nome}: preservar o momento carregaria barras para "
                                     "cima (a malha cobre mal a laje); a carga preserva só a resultante (D-59)", laje_id))
    if any(abs(f - 1.0) > CORRECAO_GRANDE for _i, _w, f in fatores):
        avisos.append(ct.Diagnostico("aviso", "K4-CORRECAO", f"{nome}: a área tributária das barras se afasta da área "
                                     "da laje; correção linear grande para preservar resultante e momento (D-59)",
                                     laje_id))
    return [(i, w * f / area) for i, w, f in sorted(fatores)], avisos


def _resolver(m, alvo):
    """Eliminação de Gauss com pivô parcial (3 × 3); None se singular."""
    a = [row[:] + [alvo[k]] for k, row in enumerate(m)]
    escala = max(abs(a[r][c]) for r in range(3) for c in range(3)) or 1.0
    for k in range(3):
        p = max(range(k, 3), key=lambda r: abs(a[r][k]))
        if abs(a[p][k]) <= 1e-12 * escala:
            return None
        a[k], a[p] = a[p], a[k]
        for r in range(k + 1, 3):
            f = a[r][k] / a[k][k]
            for c in range(k, 4):
                a[r][c] -= f * a[k][c]
    x = [0.0] * 3
    for k in (2, 1, 0):
        x[k] = (a[k][3] - sum(a[k][c] * x[c] for c in range(k + 1, 3))) / a[k][k]
    return tuple(x)


def _distribuir(geo, elemento, ocorrencia, partes, totais, nome, diag) -> list[ct.CargaBarra]:
    saida = []
    for caso in som.CASOS:
        total = totais.get((elemento.id, caso), 0.0)
        if total == 0.0:
            continue
        if not partes:
            diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{nome}: sem barra no modelo; {total:g} kN de "
                                       f"{caso} ficam fora do balanço", elemento.id))
            continue
        origem = (ct.OrigemAnalitica(elemento.id, elemento.revisao, "carga", None, ocorrencia, 1, MOTIVO[caso]),)
        for barra_id, fracao in partes:
            _a, _b, comp = geo.trecho(barra_id)
            q = total * fracao / comp
            saida.append(ct.CargaBarra(ct.id_curto("C", caso, barra_id, elemento.id, ocorrencia), caso, barra_id,
                                       (0.0, 0.0, -q), origem))
    return saida


def _com_cargas(snap, cargas, diag, conjunto) -> ct.AnalysisSnapshot:
    casos = tuple(ct.CasoAnalise(c, conjunto, "do somatório por pavimento (K.4a/K.4b)") for c in som.CASOS)
    juntas: dict[str, list] = defaultdict(list)
    for c in cargas:                                    # mesma barra, caso e elemento: uma carga só
        juntas[c.id].append(c)
    unicas = [replace(v[0], q=(0.0, 0.0, sum(x.q[2] for x in v))) for v in juntas.values()]
    diagnosticos = tuple(sorted(set(snap.diagnosticos) | set(diag),
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return ct.com_hash(replace(snap, casos=casos, cargas=tuple(sorted(unicas, key=lambda c: c.id)),
                               diagnosticos=diagnosticos))
