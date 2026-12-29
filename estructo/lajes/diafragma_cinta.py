"""PRE.23n (D-4210): o aço do vento no piso de painéis sem capa, na cinta concretada sobre as vigas. Sem Qt.

A cinta é o concreto entre as pontas dos painéis, da altura deles, e o pilar a interrompe:
- borda: barras retas de pilar a pilar, no meio da altura da cinta. A área é a mesma da laje com capa, com o mesmo cuidado do braço (`diafragma_armadura`);
- canto reentrante (PRE.23v, D-4213): as barras seguem pela cinta da viga de dentro, em linha com a borda, até a força passar para os painéis, e o pilar do canto
  leva bainhas nas duas direções, uma embaixo da outra;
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
from dataclasses import dataclass

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import ponta_pi
from estructo.lajes.nervurada import TELAS_Q
from estructo.modelo import alveolares as al
from estructo.modelo.bainhas_da_capa import CONCRETO_NA_BAINHA

BITOLAS = (10.0, 12.5, 16.0)
ESTRIBO = 0.005                      # m, o da viga que envolve as barras
FIO_NA_CINTA = 5.0                   # mm, da tela a mais que uma cinta de 16 cm ainda ancora (D-4214)
ALTURA_NA_PI = 0.20                  # m: a π é alta, e a cinta fica só na parte de cima
PONTA_DO_GANCHO = 8.0                # bitolas, a parte reta do de 90° (NBR 6118:2023, 9.4.2.3)
EM_FRENTE = 0.02                     # m, de desalinhamento entre as juntas dos dois lados da viga
VAO_MINIMO = 0.10                    # m, de barra entre dois pilares
RECUO_NO_CANTO = 0.40                # m, da borda, até onde se procura a cinta da viga de dentro em linha com ela
DEGRAUS = ((-0.03, 0.04), (-0.04, 0.04), (-0.04, 0.05), (-0.05, 0.05))         # m, do meio da cinta às bainhas de cada direção, no mesmo pilar
ENTRE_FILAS = 0.03                   # m, entre os eixos de barras de duas filas na mesma cinta
DE_TRAVES = 0.35                     # m, o que o traspasse com a ligação do pilar cresce, no máximo, pela distância entre as barras
MAIOR_VIGA = 1.5                     # m, entre as pontas de painéis em frente


def do_piso(projeto, edificio, pav, lista, ocupadas, esperas) -> da.ArmaduraDoPiso:
    piso, valem = dg.Piso(edificio, pav, 1), [d for d in lista if not d.motivo]
    outros = [dg.Piso(edificio, pav, k) for k in sorted({d.ocorrencia for d in lista} - {1})]
    if any(x.tudo.symmetric_difference(piso.tudo).area > da.MESMA_LAJE for x in outros):
        return da.ArmaduraDoPiso(pav.id, 0.0, piso.fck, avisos=("a laje muda entre as repetições do pavimento, e a cinta não foi desenhada: separe-as em pavimentos "
                                                                "diferentes",), cinta=True)
    altura = min(altura_no_painel(x) for x in piso.lajes)
    mista = any(c > 0.0 for _p, c in piso.capas)              # PRE.23w: a capa leva a força das juntas dela até a cinta, concretada junto
    avisos = [f"vento a {d.direcao}{f', {d.ocorrencia}ª repetição' if d.ocorrencia > 1 else ''}{f', pedaço {d.pedaco}' if d.pedaco else ''}: {d.motivo}; o aço dessa direção não está "
              "no desenho" for d in lista if d.motivo]
    if any(not d.ok for d in valem):
        avisos.append(f"as juntas{' ou a capa' if mista else ''} não levam a força do vento: veja o relatório das peças pré-moldadas")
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
        for q in (q for q in edificio.pilares if q.id in com_forca):
            ligacoes += _do_pilar(projeto, edificio, pav, q, _sem_os_outros(este, pilares, q.id), altura, deles, ocupadas.get(q.id, ()), passam.get(q.id, ()))
        faltas += [f"{next(q.nome for q in edificio.pilares if q.id == i)}: interrompe a cinta e não recebe força do piso: ligue os dois lados dela"
                   for i in passam if i not in com_forca]
        mais, falta = _pontas(este, pilares, max(d.junta_sem_capa if mista else d.junta for d in deles))
        pontas += mais
        faltas += [nome + x for x in falta]
    avisos += da._vigas_sem_ligacao(vigas)  # noqa: SLF001
    baixas: dict[float, list] = {}
    for v in pav.vigas:
        eixo, alcance = LineString(v.pontos), float(v.b) / 2.0 + 0.05          # o contorno da laje pode ir ao eixo da viga ou parar na face
        # a cinta é tão alta quanto o painel mais alto que a viga apoia
        pede = max((altura_no_painel(x) for x, (p, _c) in zip(piso.lajes, piso.capas) if p.buffer(alcance).intersection(eixo).length > alcance + 0.25), default=altura)
        if float(getattr(v, "capa_h", 0.0) or 0.0) + float(getattr(v, "capa_alma_h", 0.0) or 0.0) < pede - 0.01 and _faixa_da_viga(v).intersection(faixa).area > 0.01:
            baixas.setdefault(round(pede, 3), []).append(v.nome)
    for pede, nomes in sorted(baixas.items()):
        avisos.append(f"{', '.join(nomes)}: no modelo, a parte concretada no local é mais baixa que a cinta de {pede * 100:.0f} cm. O topo da peça tem de ficar no "
                      "fundo dos painéis")
    da_pi, falta = ponta_pi.no_piso(edificio, pav, piso, esperas)
    pontas += da_pi
    faltas += falta
    tela, nec, onde, falta = da._tela(valem, [(este, deles) for _nome, este, deles, _p in partes])  # noqa: SLF001
    faltas += falta
    if mista and tela and TELAS_Q[tela][0] > FIO_NA_CINTA:
        faltas.append(f"a cinta entre a laje com capa e a sem capa pode não ancorar a tela {tela} a mais: confira, ou leve a capa às duas")
    porque: dict[str, list] = {}
    for x in ligacoes:
        if x.motivo:
            porque.setdefault(x.motivo, []).append(x.nome)
    porque = {k: list(dict.fromkeys(v)) for k, v in porque.items()}
    cruzam = [x.nome for x in ligacoes if x.cruza]
    if cruzam:
        avisos.append(f"{', '.join(cruzam)}: a bainha da ligação cruza a de uma viga, na outra direção e na mesma altura: desça uma das duas")
    avisos += [*faltas, *(f"{', '.join(nomes)}: ligação com o piso não detalhada, {motivo}" for motivo, nomes in porque.items())]
    return da.ArmaduraDoPiso(pav.id, altura, piso.fck, tuple(bordas), tuple(ligacoes), tela, nec, onde, tuple(dict.fromkeys(avisos)), cinta=True, mista=mista, pontas=tuple(pontas),
                              vigas=tuple(vigas))


def _sem_os_outros(piso, pilares: dict, dele: str):
    """O `piso` sem os outros pilares: a barra que atravessa um não pode entrar no vizinho."""
    x = copy.copy(piso)
    x.tudo = piso.tudo.difference(unary_union([p.buffer(1e-3) for i, p in pilares.items() if i != dele]))
    return x


def _do_pilar(projeto, edificio, pav, pilar, piso, altura: float, lista, ocupadas, correm) -> list:
    """A ligação do pilar e, quando ele interrompe a cinta nas duas direções, a segunda embaixo dela, só com a força da borda."""
    def ligar(casos, corre, desce=0.0, ja=()):
        return da._ligacao(projeto, edificio, pav, pilar, piso, altura, casos, [*ocupadas, *ja], corre, "cinta", desce)  # noqa: SLF001
    sozinha = ligar(lista, next(iter(correm), None))
    if len(correm) < 2 or sozinha.motivo:
        return [sozinha]
    for sobe, desce in DEGRAUS:
        em_cima = ligar(lista, correm[0], sobe)
        embaixo = ligar((), correm[1], desce, em_cima.bainhas)
        if em_cima.motivo or embaixo.motivo:
            break
        if desce - sobe >= (em_cima.bainha + embaixo.bainha) / 2.0 + CONCRETO_NA_BAINHA - 1e-6:
            return [em_cima, embaixo]
    return [sozinha, embaixo if embaixo.motivo else da.LigacaoDoPilar(pilar.id, pilar.nome, motivo=da.SEM_ALTURA)]


def altura_no_painel(laje) -> float:
    """m, da cinta ao lado dos painéis da `laje`, do nível do piso para baixo."""
    return min(laje.nervura.painel.altura, ALTURA_NA_PI) if al.e_laje_pi(laje) else laje.nervura.painel.altura + float(laje.nervura.capa)


def _faixa_da_viga(viga):
    return LineString(viga.pontos).buffer(float(viga.b) / 2.0, cap_style=2)


def _cinta(piso):
    """O piso sem os painéis: o que se concreta sobre as vigas. As frestas entre painéis saem."""
    paineis = unary_union([Polygon(p.contorno, p.furos).buffer(0) for x in piso.lajes for p in x.nervura.paineis])
    fresta = al.FRESTA
    return piso.tudo.difference(paineis).buffer(-fresta, join_style=2).buffer(fresta, join_style=2)


# --- borda ---------------------------------------------------------------------------------------------------------------
def _bordas(inteiro, cinta, pilares: dict, lista, fck: float) -> tuple[list, dict, list[str]]:
    """(barras de cada vão, {id do pilar que as interrompe: as barras, uma de cada direção, a de mais aço na frente}, avisos)."""
    todos = da.lados(inteiro)
    feitas, passam, avisos = [], {}, []
    folga = min((min(d.biela - d.junta, d.biela if d.folga is None else d.folga) for d in lista), default=0.0)                 # kN/m, que as juntas ainda levam

    def aceitar(x, dentro):
        barras, no_meio = x
        feitas.extend(barras)
        for i in no_meio:
            ja = next((q for q in passam.setdefault(i, []) if abs(q.dentro[0] * dentro[0] + q.dentro[1] * dentro[1]) > 0.7), None)
            if ja is None:
                passam[i].append(barras[0])
            elif barras[0].necessaria > ja.necessaria:
                passam[i][passam[i].index(ja)] = barras[0]
    com_aco = da._com_aco(todos, lista)  # noqa: SLF001
    filas = _em_linha(com_aco, folga)
    for fila in sorted(filas, key=lambda f: len(f) > 1 or any(v is not None for v in com_aco[f[0]][6])):       # as do canto por último: desviam das outras
        a, b, u, dentro, nec, z, alem = com_aco[fila[0]]
        no_canto = None
        if len(fila) > 1 or any(v is not None for v in alem):
            deles = [com_aco[k] for k in fila]
            no_canto = _NoCanto([alem[0], deles[-1][6][1]], folga, inteiro)
            juntos = [((q[0][0] - a[0]) * u[0] + (q[0][1] - a[1]) * u[1], (q[1][0] - a[0]) * u[0] + (q[1][1] - a[1]) * u[1]) for q in deles]
            x = _do_lado(a, deles[-1][1], u, dentro, max(q[4] for q in deles), min(q[5] for q in deles), cinta, pilares, fck, no_canto, feitas, juntos)
            if not isinstance(x, str):
                aceitar(x, dentro)
                continue
            avisos.append(f"borda {da._onde(a, b, inteiro)}: a força das barras não passa do canto reentrante, {'' if x.startswith('porque') else 'porque '}{x}")  # noqa: SLF001
        for k in fila:
            a, b, u, dentro, nec, z, _alem = com_aco[k]
            x = _do_lado(a, b, u, dentro, nec, z, cinta, pilares, fck, None, feitas)
            if isinstance(x, str):
                avisos.append(f"borda {da._onde(a, b, inteiro)}: {x}")  # noqa: SLF001
            else:
                aceitar(x, dentro)
    return feitas, {i: sorted(v, key=lambda q: -q.necessaria) for i, v in passam.items()}, avisos


def _em_linha(com_aco: dict, folga: float) -> list[list]:
    """Os lados que levam uma fila só de barras: os que ficam em linha, dos dois lados de uma parte mais larga do piso, e cujas barras se encontrariam nela."""
    def entra(q, k):                                          # m, no máximo, para dentro da parte larga
        return max(q[6][k], q[4] * da.FYD / 10.0 / max(folga, 1.0)) + 2.0
    saida = [[k] for k in com_aco]
    for k, (a, b, u, dentro, *_r) in com_aco.items():
        frente = []
        for i, (c, _d, _u, para, *_s) in com_aco.items():
            ao_longo, de_lado = (sum((c[j] - b[j]) * v[j] for j in (0, 1)) for v in (u, dentro))
            if i != k and dentro[0] * para[0] + dentro[1] * para[1] > 0.9994 and abs(de_lado) < 0.02 and ao_longo > 0.0:
                frente.append((ao_longo, i))
        if not frente or com_aco[k][6][1] is None:
            continue
        ao_longo, i = min(frente)
        if com_aco[i][6][0] is None or ao_longo > entra(com_aco[k], 1) + entra(com_aco[i], 0):
            continue
        x, y = next(f for f in saida if k in f), next(f for f in saida if i in f)
        if x is not y and x[-1] == k and y[0] == i:
            x += y
            saida.remove(y)
    return saida


@dataclass(frozen=True)
class _NoCanto:
    alem: list                       # m, no começo e no fim, até a fila vizinha; None no canto saliente
    folga: float                     # kN/m
    inteiro: object                  # o piso, com os painéis

    def comprimentos(self, forca: float, lt: float, recuo: float) -> list:
        """[(o que se quer, o que basta)] depois de cada canto, m: o traspasse, o recuo e o trecho em que as juntas recebem a `forca` (kN); o que se quer vai pelo menos até a
        distância da fila vizinha."""
        passa = forca / self.folga
        return [None if x is None else (lt + recuo + max(x, passa), lt + recuo + passa) for x in self.alem]


def _do_lado(a, b, u, dentro, nec: float, z: float, cinta, pilares: dict, fck: float, no_canto: _NoCanto | None, feitas=(), juntos=()):
    """([BarrasDaBorda] de vão em vão, os pilares entre eles), com a menor área que cabe na cinta; ou por que não se arma. Com `no_canto`, elas passam dos cantos
    reentrantes. `feitas`: as filas já prontas, de que elas desviam. `juntos`: [(s0, s1)] dos lados que a fila cobre, a partir de `a`; em branco, ele todo."""
    melhor, apertada, porque = None, "", "não há cinta entre a borda e os painéis"
    if no_canto is not None and no_canto.folga <= 0.0 and any(v is not None for v in no_canto.alem):
        return "porque as juntas não têm folga para recebê-la"
    livre = cinta.buffer(-da.COBRIMENTO, join_style=2)
    if pilares:
        livre = livre.difference(unary_union([p.buffer(da.COBRIMENTO, join_style=2) for p in pilares.values()]))
    for phi in BITOLAS:
        primeiro, lt = math.ceil((da.COBRIMENTO + ESTRIBO + phi / 2000.0) * 100.0 - 1e-6) / 100.0, da.traspasse(fck, phi)
        for n in range(da.MINIMA_NA_LIGACAO, da.MAXIMO_NA_BORDA + 1):
            recuo, feito = primeiro, None
            while feito is None or (isinstance(feito[0], str) and no_canto is not None and recuo < RECUO_NO_CANTO):
                recuo = primeiro if feito is None else round(recuo + 0.01, 2)
                alcanca = z / 0.8 - 2.0 * (recuo + (n - 1) * da.ENTRE_BARRAS / 2.0)
                pede = nec * z / min(z, alcanca) if alcanca > 0.0 else math.inf
                if no_canto is None or not math.isfinite(pede):
                    vaos = _vaos(a, b, u, dentro, recuo, n, livre, pilares)
                else:
                    vaos = _depois_do_canto(a, b, u, dentro, recuo, n, livre, pilares, no_canto, pede * da.FYD / 10.0, lt)
                if not isinstance(vaos, str) and any(_encostam(a, u, dentro, recuo, n, s0, s1, x) for s0, s1 in vaos[0] for x in feitas):
                    vaos = apertada = f"{'porque ' if no_canto else ''}a cinta é estreita para as duas filas de barras que se encontram nela: diminua a entrada dos painéis na viga"
                feito = feito if feito is not None and isinstance(vaos, str) else (vaos, pede, recuo)
            vaos, pede, recuo = feito
            if isinstance(vaos, str):
                porque = vaos if n == da.MINIMA_NA_LIGACAO else "o aço não cabe na largura da cinta: diminua a entrada dos painéis na viga"
                break
            if n * da._area(phi) >= pede - 1e-9:  # noqa: SLF001
                if melhor is None or (n * da._area(phi), n) < melhor[0]:  # noqa: SLF001
                    melhor = (n * da._area(phi), n), phi, recuo, pede, vaos  # noqa: SLF001
                break
    if melhor is None:
        return apertada or porque
    (_as, n), phi, recuo, pede, (trechos, no_meio) = melhor
    lt, saida, comprimento = da.traspasse(fck, phi), [], math.dist(a, b)
    for s0, s1 in trechos:
        p, q = (tuple(round(a[i] + dentro[i] * recuo + u[i] * s, 4) for i in (0, 1)) for s in (s0, s1))
        meio = (s0 + s1) / 2.0
        por_dentro = not any(t0 <= meio <= t1 for t0, t1 in juntos or [(0.0, comprimento)])
        antes, largura = _na_viga_de_dentro(a, u, dentro, meio, recuo, cinta) if por_dentro else (0.0, _largura(a, u, dentro, meio, cinta))
        saida.append(da.BarrasDaBorda(p, q, dentro, recuo, pede, phi, n, da.dividir(math.dist(p, q), lt), lt, largura=largura, por_dentro=por_dentro, antes=antes))
    return sorted(saida, key=lambda x: x.por_dentro), no_meio


def _encostam(a, u, dentro, recuo: float, n: int, s0: float, s1: float, feita) -> bool:
    """Se as `n` barras de `s0` a `s1` ficam a menos de `ENTRE_FILAS` das de uma fila paralela."""
    if abs(u[0] * feita.dentro[0] + u[1] * feita.dentro[1]) > 0.02:
        return False
    ss, ds = zip(*(tuple(sum((p[i] - a[i]) * v[i] for i in (0, 1)) for v in (u, dentro)) for p in (feita.a, feita.b)))
    if min(max(ss), s1) - max(min(ss), s0) < -ENTRE_FILAS:
        return False
    sinal = 1.0 if dentro[0] * feita.dentro[0] + dentro[1] * feita.dentro[1] > 0.0 else -1.0
    delas = [ds[0] + sinal * i * da.ENTRE_BARRAS for i in range(feita.n)]
    return any(abs(recuo + i * da.ENTRE_BARRAS - d) < ENTRE_FILAS - 1e-6 for i in range(n) for d in delas)


def _na_viga_de_dentro(a, u, dentro, s: float, recuo: float, cinta) -> tuple[float, float]:
    """(m da linha da borda ao começo da cinta, negativo para fora dela; a largura) onde a primeira barra passa entre dois painéis."""
    def ponto(d):
        return tuple(a[i] + u[i] * s + dentro[i] * d for i in (0, 1))
    x = LineString([ponto(-MAIOR_VIGA), ponto(MAIOR_VIGA)]).intersection(cinta)
    dela = min(getattr(x, "geoms", [x]), key=lambda g: g.distance(Point(ponto(recuo))))
    ds = sorted((c[0] - a[0]) * dentro[0] + (c[1] - a[1]) * dentro[1] for c in (dela.coords[0], dela.coords[-1]))
    return round(ds[0], 3), round(ds[1] - ds[0], 3)


def _depois_do_canto(a, b, u, dentro, recuo: float, n: int, livre, pilares: dict, no_canto: _NoCanto, forca: float, lt: float):
    """`_vaos` da borda e do que as barras andam depois dos cantos reentrantes, em `s` a partir de `a`; ou por que não passam."""
    comprimento, linha = math.dist(a, b), tuple(a[i] + dentro[i] * recuo for i in (0, 1))
    quer = [0.0, 0.0]
    for k, x in enumerate(no_canto.comprimentos(forca, lt, recuo)):
        if x is None:
            continue
        canto, sentido = (0.0, -1.0) if k == 0 else (comprimento, 1.0)
        p, q = (tuple(linha[i] + u[i] * (canto + sentido * d) for i in (0, 1)) for d in (1e-3, 1000.0))
        g = LineString([p, q]).intersection(no_canto.inteiro)
        ate = max((q.length for q in getattr(g, "geoms", [g]) if q.length and q.distance(Point(p)) < 1e-3), default=0.0) - da.COBRIMENTO
        if ate < x[1]:
            if x[1] > 30.0:
                return "porque as juntas quase não têm folga para recebê-la"
            return f"porque a laje depois dele é curta: faltam {math.ceil((x[1] - max(ate, 0.0)) * 100.0)} cm para as juntas a receberem"
        quer[k] = min(x[0], ate), x[1], ate
    limites = [q if isinstance(q, tuple) else (0.0, 0.0, 0.0) for q in quer]
    alem = [q[0] for q in limites]
    for _volta in range(6):
        p, q = tuple(a[i] - u[i] * alem[0] for i in (0, 1)), tuple(b[i] + u[i] * alem[1] for i in (0, 1))
        x = _vaos(p, q, u, dentro, recuo, n, livre, pilares)
        if isinstance(x, str):
            return "porque não há cinta em linha com elas do outro lado: preveja uma viga com cinta ou uma capa" if not isinstance(_vaos(a, b, u, dentro, recuo, n, livre, pilares), str) else x
        vaos, no_meio = x
        total, mudou = comprimento + sum(alem), False
        for k, (_quer, basta, ate) in enumerate(limites):
            if not ate:
                continue
            ponta, do_fim = (vaos[0], vaos[0][0]) if k == 0 else (vaos[-1], total - vaos[-1][1])
            if do_fim > 0.01 and alem[k] - do_fim < basta - 1e-6 or (len(vaos) > 1 and ponta[1] - ponta[0] < lt + DE_TRAVES - 1e-6):
                novo = min(alem[k] + max(do_fim, 0.0) + lt + DE_TRAVES, ate)     # para num pilar ou logo depois dele: passa adiante
                if novo <= alem[k] + 1e-6:
                    if alem[k] - do_fim >= basta - 1e-6:
                        continue
                    return "porque um pilar no fim da cinta não deixa comprimento para as juntas a receberem"
                alem[k], mudou = novo, True
        if not mudou:
            return [(round(s0 - alem[0], 4), round(s1 - alem[0], 4)) for s0, s1 in vaos], no_meio
    return "porque os pilares não deixam comprimento para as juntas a receberem"


def _largura(a, u, dentro, s: float, cinta) -> float:
    """m, da borda aos painéis, no meio do vão."""
    p = (a[0] + u[0] * s, a[1] + u[1] * s)
    x = LineString([p, (p[0] + dentro[0] * 5.0, p[1] + dentro[1] * 5.0)]).intersection(cinta.buffer(1e-4))
    return round(max((g.length for g in getattr(x, "geoms", [x]) if g.distance(LineString([p, p])) < 1e-3), default=0.0), 3)


def _vaos(a, b, u, dentro, recuo: float, n: int, livre, pilares: dict):
    """([(s0, s1)], [ids dos pilares entre eles]) das `n` barras a partir de `recuo`; ou o que as interrompe."""
    comprimento = math.dist(a, b)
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

    def so_pilares(s0, s1, deles, folga=0.01) -> bool:
        """Se, fora os pilares e o cobrimento deles, a cinta não é interrompida por mais que a `folga`, m."""
        fora = unary_union([pilares[k].buffer(da.COBRIMENTO + 0.005, join_style=2) for k in deles])
        for d in (recuo, fim):
            linha = LineString([tuple(a[i] + u[i] * s + dentro[i] * d for i in (0, 1)) for s in (s0, s1)])
            if linha.difference(fora).difference(livre).length > folga:
                return False
        return True
    for (_s0, s1), (t0, _t1) in zip(vaos, vaos[1:]):
        deles = pilares_entre(s1, t0)
        if not deles or not so_pilares(s1, t0, deles):
            return "um painel ou uma abertura interrompe a cinta"
        no_meio += deles
    for s0, s1, ponta in ((0.0, vaos[0][0], 0.0), (vaos[-1][1], comprimento, comprimento)):
        deles = pilares_entre(s0, s1)
        if s1 - s0 > da.DENTE + da.COBRIMENTO and not (deles and so_pilares(s0, s1, deles, da.DENTE + da.COBRIMENTO)):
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
    """As barras das pontas dos painéis alveolares sem capa do piso, e o que falta. `piso.tudo`: a cinta."""
    juntas = [(x.id, x.nome, *j) for x in piso.lajes if not al.e_laje_pi(x) and float(x.nervura.capa) <= 0.0 for j in _juntas(x)]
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
