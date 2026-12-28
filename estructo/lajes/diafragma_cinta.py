"""PRE.23n (D-4210): o aço do vento no piso de painéis sem capa, na cinta concretada sobre as vigas. Sem Qt.

A cinta é o concreto entre as pontas dos painéis, da altura deles, e o pilar a interrompe:
- borda: barras retas de pilar a pilar, no meio da altura da cinta. A área é a mesma da laje com capa, com o mesmo cuidado do braço (`diafragma_armadura`);
- pilar no meio de um lado: as barras da ligação passam por ele em bainhas grauteadas e levam também a força da borda, com traspasse inteiro de cada lado, mais a distância
  de través entre umas e outras (EN 1992-1-1:2004, 8.7.2(3));
- outros pilares: a ligação de sempre, com as barras ancoradas na cinta;
- ponta dos painéis alveolares: uma barra em cada junta grauteada. A força da junta passa para a cinta por atrito-cisalhamento, As = v·b/(µ·fyd), com b, a
  largura do painel, e µ = 0,6 da face lisa (NBR 9062:2017, 7.3). Reta até a junta em frente ou com gancho deitado na cinta;
- ponta dos painéis π: barras que já vêm na mesa deles (`ponta_pi`, D-4212).

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import copy
import math

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import ponta_pi
from estructo.modelo import alveolares as al

BITOLAS = (10.0, 12.5, 16.0)
ESTRIBO = 0.005                      # m, o da viga que envolve as barras
ALTURA_NA_PI = 0.20                  # m: a π é alta, e a cinta fica só na parte de cima
PONTA_DO_GANCHO = 8.0                # bitolas, a parte reta do de 90° (NBR 6118:2023, 9.4.2.3)
EM_FRENTE = 0.02                     # m, de desalinhamento entre as juntas dos dois lados da viga
VAO_MINIMO = 0.10                    # m, de barra entre dois pilares
MAIOR_VIGA = 1.5                     # m, entre as pontas de painéis em frente


def do_piso(projeto, edificio, pav, lista, ocupadas, esperas) -> da.ArmaduraDoPiso:
    piso, valem = dg.Piso(edificio, pav, 1), [d for d in lista if not d.motivo]
    outros = [dg.Piso(edificio, pav, k) for k in sorted({d.ocorrencia for d in lista} - {1})]
    if any(x.tudo.symmetric_difference(piso.tudo).area > da.MESMA_LAJE for x in outros):
        return da.ArmaduraDoPiso(pav.id, 0.0, piso.fck, avisos=("a laje muda entre as repetições do pavimento, e a cinta não foi desenhada: separe-as em pavimentos "
                                                                "diferentes",), cinta=True)
    altura = min(min(x.nervura.painel.altura, ALTURA_NA_PI) if al.e_laje_pi(x) else x.nervura.painel.altura for x in piso.lajes)
    avisos = [f"vento a {d.direcao}{f', {d.ocorrencia}ª repetição' if d.ocorrencia > 1 else ''}{f', pedaço {d.pedaco}' if d.pedaco else ''}: {d.motivo}; o aço dessa direção não está "
              "no desenho" for d in lista if d.motivo]
    if any(not d.ok for d in valem):
        avisos.append("as juntas não levam a força do vento: veja o relatório das peças pré-moldadas")
    pilares = dg.secoes_dos_pilares(edificio, [i.cota for i in edificio.instancias_de(pav.id)])
    faixa = _cinta(piso)
    bordas, ligacoes, pontas, faltas, partes = [], [], [], [], []
    for k in sorted({d.pedaco for d in valem}):
        este, deles = piso.so(k), [d for d in valem if d.pedaco == k]
        nome = f"pedaço {k}, " if k else ""
        este.tudo, inteiro = faixa.intersection(este.tudo), este.tudo
        mais, passam, falta = _bordas(inteiro, este.tudo, pilares, deles, este.fck)
        bordas += mais
        faltas += [nome + x for x in falta]
        partes.append((nome, este, deles, passam))
    da_cinta = copy.copy(piso)
    da_cinta.tudo = faixa.intersection(piso.tudo)
    vigas, ocupadas = da._das_vigas(projeto, edificio, pav, da_cinta, altura, valem, bordas, pilares, ocupadas, True)  # noqa: SLF001
    for nome, este, deles, passam in partes:
        com_forca = {i for d in deles for i, _f in d.por_pilar}
        ligacoes += [da._ligacao(projeto, edificio, pav, q, _sem_os_outros(este, pilares, q.id), altura, deles, ocupadas.get(q.id, ()), passam.get(q.id), "cinta")  # noqa: SLF001
                     for q in edificio.pilares if q.id in com_forca]
        faltas += [f"{next(q.nome for q in edificio.pilares if q.id == i)}: interrompe a cinta e não recebe força do piso: ligue os dois lados dela"
                   for i in passam if i not in com_forca]
        mais, falta = _pontas(este, pilares, max(d.junta for d in deles))
        pontas += mais
        faltas += [nome + x for x in falta]
    avisos += da._vigas_sem_ligacao(vigas)  # noqa: SLF001
    baixas = [v.nome for v in pav.vigas if float(getattr(v, "capa_h", 0.0) or 0.0) + float(getattr(v, "capa_alma_h", 0.0) or 0.0) < altura - 0.01
              and _faixa_da_viga(v).intersection(faixa).area > 0.01]
    if baixas:
        avisos.append(f"{', '.join(baixas)}: no modelo, a parte concretada no local é mais baixa que a cinta de {altura * 100:.0f} cm. O topo da peça tem de ficar no "
                      "fundo dos painéis")
    da_pi, falta = ponta_pi.no_piso(edificio, pav, piso, esperas)
    pontas += da_pi
    faltas += falta
    porque: dict[str, list] = {}
    for x in ligacoes:
        if x.motivo:
            porque.setdefault(x.motivo, []).append(x.nome)
    cruzam = [x.nome for x in ligacoes if x.cruza]
    if cruzam:
        avisos.append(f"{', '.join(cruzam)}: a bainha da ligação cruza a de uma viga, na outra direção e na mesma altura: desça uma das duas")
    avisos += [*faltas, *(f"{', '.join(nomes)}: ligação com o piso não detalhada, {motivo}" for motivo, nomes in porque.items())]
    return da.ArmaduraDoPiso(pav.id, altura, piso.fck, tuple(bordas), tuple(ligacoes), avisos=tuple(dict.fromkeys(avisos)), cinta=True, pontas=tuple(pontas),
                              vigas=tuple(vigas))


def _sem_os_outros(piso, pilares: dict, dele: str):
    """O `piso` sem os outros pilares: a barra que atravessa um não pode entrar no vizinho."""
    x = copy.copy(piso)
    x.tudo = piso.tudo.difference(unary_union([p.buffer(1e-3) for i, p in pilares.items() if i != dele]))
    return x


def _faixa_da_viga(viga):
    return LineString(viga.pontos).buffer(float(viga.b) / 2.0, cap_style=2)


def _cinta(piso):
    """O piso sem os painéis: o que se concreta sobre as vigas. As frestas entre painéis saem."""
    paineis = unary_union([Polygon(p.contorno, p.furos).buffer(0) for x in piso.lajes for p in x.nervura.paineis])
    fresta = al.FRESTA
    return piso.tudo.difference(paineis).buffer(-fresta, join_style=2).buffer(fresta, join_style=2)


# --- borda ---------------------------------------------------------------------------------------------------------------
def _bordas(inteiro, cinta, pilares: dict, lista, fck: float) -> tuple[list, dict, list[str]]:
    """(barras de cada vão, {id do pilar que as interrompe: as barras}, avisos)."""
    todos = da.lados(inteiro)
    feitas, passam, avisos = [], {}, []
    for k, (a, b, u, dentro, nec, z, alem) in da._com_aco(todos, lista).items():  # noqa: SLF001
        x = _do_lado(a, b, u, dentro, nec, z, cinta, pilares, fck)
        onde = da._onde(a, b, inteiro)  # noqa: SLF001
        if isinstance(x, str):
            avisos.append(f"borda {onde}: {x}")
            continue
        if any(v is not None for v in alem):
            avisos.append(f"borda {onde}: a passagem da força da cinta no canto reentrante não está detalhada")
        barras, no_meio = x
        feitas += barras
        for i in no_meio:
            if i not in passam or barras[0].necessaria > passam[i].necessaria:
                passam[i] = barras[0]
    return feitas, passam, avisos


def _do_lado(a, b, u, dentro, nec: float, z: float, cinta, pilares: dict, fck: float):
    """([BarrasDaBorda] de vão em vão, os pilares entre eles), com a menor área que cabe na cinta; ou por que não se arma."""
    melhor, porque = None, "não há cinta entre a borda e os painéis"
    for phi in BITOLAS:
        recuo = math.ceil((da.COBRIMENTO + ESTRIBO + phi / 2000.0) * 100.0 - 1e-6) / 100.0
        for n in range(da.MINIMA_NA_LIGACAO, da.MAXIMO_NA_BORDA + 1):
            vaos = _vaos(a, b, u, dentro, recuo, n, cinta, pilares)
            if isinstance(vaos, str):
                porque = vaos if n == da.MINIMA_NA_LIGACAO else "o aço não cabe na largura da cinta: diminua a entrada dos painéis na viga"
                break
            alcanca = z / 0.8 - 2.0 * (recuo + (n - 1) * da.ENTRE_BARRAS / 2.0)
            pede = nec * z / min(z, alcanca) if alcanca > 0.0 else math.inf
            if n * da._area(phi) >= pede - 1e-9:  # noqa: SLF001
                if melhor is None or (n * da._area(phi), n) < melhor[0]:  # noqa: SLF001
                    melhor = (n * da._area(phi), n), phi, recuo, pede, vaos  # noqa: SLF001
                break
    if melhor is None:
        return porque
    (_as, n), phi, recuo, pede, (trechos, no_meio) = melhor
    lt, saida = da.traspasse(fck, phi), []
    for s0, s1 in trechos:
        p, q = (tuple(round(a[i] + dentro[i] * recuo + u[i] * s, 4) for i in (0, 1)) for s in (s0, s1))
        saida.append(da.BarrasDaBorda(p, q, dentro, recuo, pede, phi, n, da.dividir(math.dist(p, q), lt), lt, largura=_largura(a, u, dentro, (s0 + s1) / 2.0, cinta)))
    return saida, no_meio


def _largura(a, u, dentro, s: float, cinta) -> float:
    """m, da borda aos painéis, no meio do vão."""
    p = (a[0] + u[0] * s, a[1] + u[1] * s)
    x = LineString([p, (p[0] + dentro[0] * 5.0, p[1] + dentro[1] * 5.0)]).intersection(cinta.buffer(1e-4))
    return round(max((g.length for g in getattr(x, "geoms", [x]) if g.distance(LineString([p, p])) < 1e-3), default=0.0), 3)


def _vaos(a, b, u, dentro, recuo: float, n: int, cinta, pilares: dict):
    """([(s0, s1)], [ids dos pilares entre eles]) das `n` barras a partir de `recuo`; ou o que as interrompe."""
    comprimento = math.dist(a, b)
    livre = cinta.buffer(-da.COBRIMENTO, join_style=2)
    barreira = unary_union([p.buffer(da.COBRIMENTO, join_style=2) for p in pilares.values()]) if pilares else Polygon()
    livre = livre.difference(barreira)
    comuns = [(0.0, comprimento)]
    for i in range(n):
        d = recuo + i * da.ENTRE_BARRAS
        p, q = da._linha(a, b, dentro, d)  # noqa: SLF001
        x = LineString([p, q]).intersection(livre)
        dela = [sorted((c[0] - p[0]) * u[0] + (c[1] - p[1]) * u[1] for c in (g.coords[0], g.coords[-1]))
                for g in getattr(x, "geoms", [x]) if g.geom_type == "LineString" and g.length > 0.0]
        comuns = [(max(s0, t0), min(s1, t1)) for s0, s1 in comuns for t0, t1 in dela if min(s1, t1) - max(s0, t0) > 0.0]
    vaos = sorted((s0, s1) for s0, s1 in comuns if s1 - s0 >= VAO_MINIMO)
    if not vaos:
        return "não há cinta livre: um painel ou uma abertura encosta na borda"
    no_meio, fim = [], recuo + (n - 1) * da.ENTRE_BARRAS

    def pilares_entre(s0, s1):
        p, q = (tuple(a[i] + u[i] * s for i in (0, 1)) for s in (s0, s1))
        trecho = Polygon([*(tuple(x[i] + dentro[i] * recuo for i in (0, 1)) for x in (p, q)), *(tuple(x[i] + dentro[i] * fim for i in (0, 1)) for x in (q, p))])
        return [k for k, x in pilares.items() if x.intersection(trecho).area > 1e-6]
    for (_s0, s1), (t0, _t1) in zip(vaos, vaos[1:]):
        deles = pilares_entre(s1, t0)
        if not deles:
            return "um painel ou uma abertura interrompe a cinta"
        no_meio += deles
    for s0, s1, ponta in ((0.0, vaos[0][0], 0.0), (vaos[-1][1], comprimento, comprimento)):
        deles = pilares_entre(s0, s1)
        if s1 - s0 > da.DENTE + da.COBRIMENTO and not deles:
            return "um painel ou uma abertura interrompe a cinta"
        if len(deles) > 1:                                    # encostados no do canto: só ele fica na ponta da cinta
            canto = Point(a[0] + u[0] * ponta, a[1] + u[1] * ponta)
            no_meio += sorted(deles, key=lambda k: pilares[k].distance(canto))[1:]
    return vaos, no_meio


# --- ponta dos painéis -----------------------------------------------------------------------------------------------------
def as_da_ponta(v: float, largura: float) -> float:
    """cm² em cada junta, para `v` kN/m no plano e painéis de `largura`."""
    return v * largura / (da.MU_PILAR * da.FYD) * 10.0


def _juntas(laje) -> list[tuple]:
    """[(ponto na ponta, versor para fora, largura do painel)] das duas pontas de cada junta entre painéis."""
    ang = math.radians(float(laje.nervura.angulo))
    ux, uy = math.cos(ang), math.sin(ang)
    deles = []
    for p in laje.nervura.paineis:
        ts = [-x * uy + y * ux for x, y in p.contorno]
        deles.append((min(ts), max(ts), Polygon([(x * ux + y * uy, -x * uy + y * ux) for x, y in p.contorno])))
    saida = []
    for i, (_a0, a1, p) in enumerate(deles):
        for b0, _b1, q in deles[:i] + deles[i + 1:]:
            if abs(b0 - a1) > al.FRESTA + 1e-6:
                continue
            t, faixas = (a1 + b0) / 2.0, []
            for x, dela in ((p, -1.0), (q, 1.0)):
                corte = x.intersection(LineString([(x.bounds[0] - 1.0, t + dela * al.FRESTA), (x.bounds[2] + 1.0, t + dela * al.FRESTA)]))
                faixas.append((corte.bounds[0], corte.bounds[2]) if not corte.is_empty else (0.0, 0.0))
            r0, r1 = max(f[0] for f in faixas), min(f[1] for f in faixas)
            if r1 - r0 < 1.0:
                continue
            for r, sg in ((r0, -1.0), (r1, 1.0)):
                saida.append(((r * ux - t * uy, r * uy + t * ux), (sg * ux, sg * uy), float(laje.nervura.painel.largura)))
    return saida


def _pontas(piso, pilares: dict, v: float) -> tuple[list, list[str]]:
    """As barras das pontas dos painéis alveolares do piso, e o que falta. `piso.tudo`: a cinta."""
    juntas = [(x.id, x.nome, *j) for x in piso.lajes if not al.e_laje_pi(x) for j in _juntas(x)]
    cinta = piso.tudo.buffer(2e-3)
    postes = unary_union([p.buffer(da.COBRIMENTO) for p in pilares.values()]) if pilares else Polygon()
    saida, faltas, usadas, no_pilar = [], {}, set(), 0
    for i, (laje, nome, p, o, largura) in enumerate(juntas):
        if i in usadas:
            continue
        frente = _em_frente(juntas, i, usadas)
        nec = as_da_ponta(v, max(largura, juntas[frente][4] if frente is not None else 0.0))
        phi = next((f for f in BITOLAS if da._area(f) >= nec - 1e-9), None)  # noqa: SLF001
        if phi is None:
            faltas.setdefault("a força da junta pede mais que uma barra ø16 em cada uma: preveja a capa", []).append(nome)
            continue
        lb = da._para_cima(anc.lb(piso.fck, phi) / 1000.0)  # noqa: SLF001
        dentro = tuple(round(p[k] - o[k] * lb, 4) for k in (0, 1))
        if frente is not None:
            q = juntas[frente][2]
            entre = max((q[0] - p[0]) * o[0] + (q[1] - p[1]) * o[1], 0.0)
            if LineString([p, q]).intersects(postes):
                usadas.add(frente)
                no_pilar += 1
                continue
            usadas.add(frente)
            fim = tuple(round(p[k] + o[k] * (entre + lb), 4) for k in (0, 1))
            saida.append(da.BarraDaPonta(laje, dentro, fim, phi, nec, lb, round(entre, 3)))
            continue
        alcance = LineString([p, tuple(p[k] + o[k] * (lb + da.COBRIMENTO) for k in (0, 1))])
        if alcance.intersects(postes):
            no_pilar += 1
            continue
        corte = alcance.intersection(cinta)
        livre = max((g.length for g in getattr(corte, "geoms", [corte]) if g.length and g.distance(LineString([p, p])) < 5e-3), default=0.0) - da.COBRIMENTO
        reta = math.floor(min(livre, lb) * 100.0 + 1e-6) / 100.0
        if reta < anc.lb_nec(piso.fck, phi, nec / da._area(phi), alfa=0.7) / 1000.0 - 1e-9:  # noqa: SLF001
            faltas.setdefault("a barra da ponta do painel não ancora na cinta: diminua a entrada dos painéis na viga ou alinhe as juntas dos dois vãos", []).append(nome)
            continue
        fim = tuple(p[k] + o[k] * reta for k in (0, 1))
        dobra = (PONTA_DO_GANCHO + da.RAIO_DA_DOBRA) * phi / 1000.0
        lados = [tuple(fim[k] + s * (-o[1], o[0])[k] * dobra for k in (0, 1)) for s in (1.0, -1.0)]
        gancho = next((g for g in lados if cinta.covers(LineString([fim, g])) and not LineString([fim, g]).intersects(postes)), None)
        if gancho is None:
            faltas.setdefault("o gancho da barra da ponta do painel não cabe na cinta", []).append(nome)
            continue
        saida.append(da.BarraDaPonta(laje, dentro, *((round(x, 4), round(y, 4)) for x, y in (fim,)), phi, nec, lb, reta, tuple(round(g, 4) for g in gancho)))
    avisos = [f"{', '.join(dict.fromkeys(nomes))}: {x}" for x, nomes in faltas.items()]
    if no_pilar:
        avisos.append(f"{no_pilar} {'junta dá' if no_pilar == 1 else 'juntas dão'} num pilar e {'fica' if no_pilar == 1 else 'ficam'} sem a barra da ponta")
    return saida, avisos


def _em_frente(juntas, i: int, usadas) -> int | None:
    """A ponta de junta do outro lado da viga, na mesma linha."""
    _l, _n, p, o, _b = juntas[i]
    perto = []
    for j, (_m, _k, q, w, _c) in enumerate(juntas):
        if j == i or j in usadas or o[0] * w[0] + o[1] * w[1] > -0.9994:
            continue
        ao_longo, de_lado = (q[0] - p[0]) * o[0] + (q[1] - p[1]) * o[1], abs(-(q[0] - p[0]) * o[1] + (q[1] - p[1]) * o[0])
        if de_lado <= EM_FRENTE and -0.01 <= ao_longo <= MAIOR_VIGA:
            perto.append((ao_longo, j))
    return min(perto)[1] if perto else None
