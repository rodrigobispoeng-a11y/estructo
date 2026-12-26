"""PRE.23j (D-4102 a D-4104): o aço que o vento no diafragma pede (`diafragma_pre`), em barras. Sem Qt.

Uma armadura por planta, com o maior de todas as repetições dela e de todas as direções do vento:
- borda: barras retas corridas na capa, rentes por dentro à face dos pilares, para passarem sem furo neles. A do lado que forma o ângulo a com
  a corda do diafragma leva As/cos a. O braço da conta (`diafragma_pre.braco`) encolhe quando as barras, afastadas da borda, não o alcançam;
- ligação com o pilar: barras horizontais por bainha grauteada (D-2979), num eixo só da seção. Ao longo delas a força N é tração; de través, V
  passa por atrito-cisalhamento nas faces que têm laje, As = N/fyd + V/(n·µ·fyd), com n = 1 ou 2 faces e µ = 0,6 da face lisa (NBR 9062:2017, 7.3);
- junta: tela soldada a mais, só nas faixas em que a junta passa da dispensa.

Ancoragem e traspasse: NBR 6118:2023, 9.4.2 e 9.5.2, em boa aderência (a capa é concretada de uma vez e tem poucos cm).

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_pre as dg
from estructo.lajes.nervurada import TELAS_Q, area_tela
from estructo.modelo.bainhas_da_capa import CONCRETO_NA_BAINHA, BainhaDaCapa

BITOLAS_BORDA = (8.0, 10.0, 12.5)    # a capa tem de cobrir a barra e as duas telas
BITOLAS_LIGACAO = (10.0, 12.5, 16.0)
MAXIMO_NA_BORDA = 8                  # barras
ENTRE_BARRAS = 0.05                  # m, na borda
COBRIMENTO = 0.03                    # m, da barra ao pilar e à borda da laje
BARRA = 12.0                         # m, a comercial
ALFA_0T = 2.0                        # todas emendadas na mesma seção (NBR 6118:2023, tabela 9.4)
MU_PILAR = 0.6
FCK_GRAUTE = 30.0                    # MPa (D-2979)
FYD = dg.FYD
MINIMA_NA_LIGACAO = 2
LONGE_DO_CANTO = 0.10                # m, da face do pilar à bainha, fora das barras do canto dele
LADO_MINIMO = 1.0                    # m: o lado mais curto do contorno é dente, e a barra passa reto por ele
DENTE = 0.30                         # m, até onde os dentes do contorno se alinham
TELA_ALEM = 0.30                     # m, da tela além da faixa que a pede
COSSENO_MINIMO = 0.5
GRUPO = "ligação do piso com o pilar"


@dataclass(frozen=True)
class BarrasDaBorda:
    """As barras de um lado do contorno: `a` e `b`, as pontas da primeira linha, a de fora; as outras para dentro, a cada `ENTRE_BARRAS`."""
    a: tuple
    b: tuple
    dentro: tuple                    # versor
    recuo: float                     # m, da borda à primeira
    necessaria: float                # cm²
    phi: float
    n: int
    pecas: tuple                     # m, de cada barra da fila, com o traspasse
    traspasse: float

    @property
    def adotada(self) -> float:
        return self.n * _area(self.phi)

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)

    def inicios(self) -> list[float]:
        """m, ao longo da fila, onde começa cada barra: a última acaba na ponta."""
        sobra = (sum(self.pecas) - self.comprimento) / max(len(self.pecas) - 1, 1)
        return [sum(self.pecas[:k]) - k * sobra for k in range(len(self.pecas))]


@dataclass(frozen=True)
class LigacaoDoPilar:
    pilar_id: str
    nome: str
    n_kn: float = 0.0                # no caso que manda, ao longo das barras
    v_kn: float = 0.0                # e de través
    necessaria: float = 0.0          # cm²
    phi: float = 0.0
    n: int = 0
    eixo: str = ""                   # "u" ou "v", da seção do pilar
    posicoes: tuple = ()             # m, do canto da seção, no outro eixo
    a: tuple = ()                    # as pontas da barra do meio do grupo
    b: tuple = ()
    ancoragem: float = 0.0           # m, na capa
    passa: bool = True               # laje dos dois lados
    bainha: float = 0.0              # m, o diâmetro interno
    bainhas: tuple = ()              # `BainhaDaCapa`, uma por barra e repetição
    motivo: str = ""                 # por que não se detalha

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b) if self.a else 0.0


@dataclass(frozen=True)
class ArmaduraDoPiso:
    pavimento_id: str
    capa: float
    fck: float
    bordas: tuple = ()
    ligacoes: tuple = ()
    tela: str = ""
    tela_nec: float = 0.0            # cm²/m
    onde: tuple = ()                 # polígonos (shapely) da tela a mais
    avisos: tuple = ()


def _area(phi: float) -> float:
    return math.pi * (phi / 10.0) ** 2 / 4.0


def _para_cima(v: float, passo: float = 0.05) -> float:
    return round(math.ceil(v / passo - 1e-6) * passo, 4)


def do_edificio(projeto, edificio, diafragmas, ocupadas=None, pavimentos=None) -> list[ArmaduraDoPiso]:
    """Uma por planta com painéis e diafragma verificado. `ocupadas`: {id do pilar: [BainhaDaCapa]}, as da armadura das vigas."""
    por_pav: dict[str, list] = {}
    for d in diafragmas or ():
        por_pav.setdefault(d.pavimento_id, []).append(d)
    return [_do_piso(projeto, edificio, pav, por_pav[pav.id], ocupadas or {}) for pav in edificio.pavimentos
            if any(not d.motivo for d in por_pav.get(pav.id, ())) and (pavimentos is None or pav.id in pavimentos)]


def _do_piso(projeto, edificio, pav, lista, ocupadas) -> ArmaduraDoPiso:
    piso = dg.Piso(edificio, pav, 1)
    capa, valem = min(c for _p, c in piso.capas), [d for d in lista if not d.motivo]
    avisos = [f"vento a {d.direcao}{f', {d.ocorrencia}ª repetição' if d.ocorrencia > 1 else ''}: {d.motivo}; o aço dessa direção não está no desenho"
              for d in lista if d.motivo]
    if any(not d.ok for d in valem):
        avisos.append("a capa não leva a compressão das juntas: aumente a espessura dela")
    pilares = _pilares_no_piso(edificio, pav)
    bordas, faltas = _bordas(piso, pilares, valem)
    ligacoes = tuple(_ligacao(projeto, edificio, pav, q, piso, capa, valem, ocupadas.get(q.id, ())) for q in edificio.pilares
                     if any(k == q.id for d in valem for k, _f in d.por_pilar))
    sem_capa = [v.nome for v in pav.vigas if float(getattr(v, "capa_h", 0.0) or 0.0) <= 0.0]
    if sem_capa:
        avisos.append(f"{', '.join(sem_capa)}: viga sem capa no modelo. As barras passam por cima dela: preveja a capa sobre a viga")
    porque: dict[str, list] = {}
    for x in ligacoes:
        if x.motivo:
            porque.setdefault(x.motivo, []).append(x.nome)
    avisos += [*faltas, *(f"{', '.join(nomes)}: ligação com o piso não detalhada, {motivo}" for motivo, nomes in porque.items())]
    nec = max(d.tela for d in valem)
    tela, onde = "", ()
    if nec > 0.0:
        tela = next((t for t in sorted(TELAS_Q, key=area_tela) if area_tela(t) >= nec - 1e-9), "")
        onde = _onde_a_tela(piso, valem)
        if not tela:
            avisos.append(f"a junta pede {dg._n(nec)} cm²/m de tela, mais que a maior: aumente a capa")  # noqa: SLF001
    return ArmaduraDoPiso(pav.id, capa, piso.fck, bordas, ligacoes, tela, nec, onde, tuple(dict.fromkeys(avisos)))


# --- borda ---------------------------------------------------------------------------------------------------------------
def lados(planta) -> list[tuple]:
    """[(a, b)] do contorno de fora, em sentido anti-horário, com os dentes de até `DENTE` alinhados pela linha mais de dentro."""
    from shapely.geometry.polygon import orient
    p = orient(planta.simplify(0.002), 1.0)
    c = list(p.exterior.coords)[:-1]
    trechos = [(a, b) for a, b in zip(c, c[1:] + c[:1]) if math.dist(a, b) >= LADO_MINIMO]
    saida: list = []
    for a, b in trechos:
        if saida and _alinhados(saida[-1], (a, b)):
            saida[-1] = _juntar(saida[-1], (a, b))
        else:
            saida.append((a, b))
    if len(saida) > 1 and _alinhados(saida[-1], saida[0]):
        saida[0] = _juntar(saida.pop(), saida[0])
    return saida


def _versor(a, b) -> tuple:
    n = math.dist(a, b)
    return (b[0] - a[0]) / n, (b[1] - a[1]) / n


def _alinhados(m, n) -> bool:
    (ux, uy), (vx, vy) = _versor(*m), _versor(*n)
    fora = abs((n[0][0] - m[1][0]) * -uy + (n[0][1] - m[1][1]) * ux)
    ao_longo = (n[0][0] - m[1][0]) * ux + (n[0][1] - m[1][1]) * uy
    return ux * vx + uy * vy > 0.9994 and fora <= DENTE and abs(ao_longo) < LADO_MINIMO


def _juntar(m, n) -> tuple:
    ux, uy = _versor(*m)
    # a normal para dentro, no sentido anti-horário, é (−uy, ux)
    d = max((n[0][0] - m[0][0]) * -uy + (n[0][1] - m[0][1]) * ux, 0.0)
    a = (m[0][0] - uy * d, m[0][1] + ux * d)
    s = (n[1][0] - a[0]) * ux + (n[1][1] - a[1]) * uy
    return a, (a[0] + ux * s, a[1] + uy * s)


def _bordas(piso, pilares: dict, lista) -> tuple[tuple, list[str]]:
    saida, avisos = [], []
    contornos = unary_union(list(pilares.values())) if pilares else Polygon()
    miolo = piso.tudo.buffer(-COBRIMENTO, join_style=2)
    for a, b in lados(piso.tudo):
        u = _versor(a, b)
        dentro = (-u[1], u[0])
        nec, z = 0.0, 0.0
        for d in lista:
            t = dg.vt._transversal(math.radians(d.graus))  # noqa: SLF001
            c = abs(u[0] * t[0] + u[1] * t[1])
            if c >= COSSENO_MINIMO and d.borda / c > nec:
                nec, z = d.borda / c, d.md / (d.borda * FYD) * 10.0
        if nec <= 0.0:
            continue
        x = _do_lado(a, b, u, dentro, nec, z, contornos, miolo, piso.fck)
        if isinstance(x, str):
            avisos.append(f"borda {_onde(a, b, piso.tudo)}: {x}")
        else:
            saida.append(x)
    return tuple(saida), avisos


def _do_lado(a, b, u, dentro, nec: float, z: float, contornos, miolo, fck: float):
    """`BarrasDaBorda`, ou por que não se armam."""
    melhor, muitas = None, False
    for phi in BITOLAS_BORDA:
        n = MINIMA_NA_LIGACAO
        while n <= MAXIMO_NA_BORDA:
            recuo = _recuo(a, b, u, dentro, n, phi, contornos)
            if recuo is None:
                break
            # as duas filas ficam a h − 2·centro uma da outra, com h ≥ z/0,8
            alcanca = z / 0.8 - 2.0 * (recuo + (n - 1) * ENTRE_BARRAS / 2.0)
            pede = nec * z / min(z, alcanca) if alcanca > 0.0 else math.inf
            if n * _area(phi) >= pede - 1e-9:
                break
            n += 1
        else:
            muitas = True
            continue
        if recuo is None:
            continue
        x = (n * _area(phi), n, phi, recuo, pede)
        if melhor is None or x < melhor:
            melhor = x
    if melhor is None:
        return (f"{dg._n(nec)} cm² não cabem em {MAXIMO_NA_BORDA} barras: aumente a altura do piso na direção do vento ou a rigidez dos pilares"  # noqa: SLF001
                if muitas else "não há faixa de laje livre dos pilares para as barras")
    _as, n, phi, recuo, pede = melhor
    fim = _pontas(a, b, u, dentro, recuo, (n - 1) * ENTRE_BARRAS, miolo, fck, phi)
    if fim is None:
        return "uma abertura interrompe as barras: ligue os dois lados dela com um reforço em volta"
    lt = _para_cima(max(ALFA_0T * anc.lb(fck, phi) / 1000.0, 15.0 * phi / 1000.0, 0.20))
    return BarrasDaBorda(*fim, dentro, recuo, pede, phi, n, dividir(math.dist(*fim), lt), lt)


def _linha(a, b, dentro, d: float) -> tuple:
    return (a[0] + dentro[0] * d, a[1] + dentro[1] * d), (b[0] + dentro[0] * d, b[1] + dentro[1] * d)


def _recuo(a, b, u, dentro, n: int, phi: float, contornos) -> float | None:
    """m, da borda à primeira barra: a faixa das `n` mais perto da borda que não encontra pilar."""
    faixa, folga = (n - 1) * ENTRE_BARRAS, COBRIMENTO + phi / 2000.0
    for k in range(200):
        d = math.ceil(folga * 100.0 - 1e-6) / 100.0 + k * 0.01        # em cm inteiros, para a obra
        (p, q), (r, s) = _linha(a, b, dentro, d), _linha(a, b, dentro, d + faixa)
        grupo = Polygon([p, q, s, r]) if faixa > 0.0 else LineString([p, q])
        if grupo.buffer(folga - 1e-6).intersection(contornos).area < 1e-9:
            return round(d, 4)
    return None


def _pontas(a, b, u, dentro, recuo: float, faixa: float, miolo, fck: float, phi: float) -> tuple | None:
    """As pontas comuns às barras do grupo: até o cobrimento da borda ou, no canto reentrante, uma ancoragem além dele."""
    alem, trechos = anc.lb(fck, phi) / 1000.0, []
    comprimento = math.dist(a, b)
    for d in (recuo, recuo + faixa):
        p, q = _linha(a, b, dentro, d)
        reta = LineString([(p[0] - u[0] * alem, p[1] - u[1] * alem), (q[0] + u[0] * alem, q[1] + u[1] * alem)])
        x = reta.intersection(miolo)
        partes = [g for g in getattr(x, "geoms", [x]) if g.geom_type == "LineString"]
        maior = max(partes, key=lambda g: g.length, default=None)
        if maior is None or maior.length < comprimento - 2.0 * (DENTE + COBRIMENTO):
            return None
        s = sorted((c[0] - p[0]) * u[0] + (c[1] - p[1]) * u[1] for c in (maior.coords[0], maior.coords[-1]))
        trechos.append(s)
    s0, s1 = max(t[0] for t in trechos), min(t[1] for t in trechos)
    p, _q = _linha(a, b, dentro, recuo)
    return tuple((round(p[0] + u[0] * s, 4), round(p[1] + u[1] * s, 4)) for s in (s0, s1))


def dividir(total: float, traspasse: float) -> tuple:
    """m, em cm inteiros, de cada barra da fila: comerciais inteiras e o resto; o resto curto demais divide com a anterior. O arredondamento sobra no
    traspasse."""
    if total <= BARRA + 1e-9:
        return (math.floor(total * 100.0 + 1e-6) / 100.0,)
    n = math.ceil((total - traspasse) / (BARRA - traspasse) - 1e-9)
    resto = total + (n - 1) * traspasse - (n - 1) * BARRA
    if resto >= max(2.0 * traspasse, 2.0):
        return (*[BARRA] * (n - 1), _para_cima(resto, 0.01))
    meia = _para_cima((BARRA + resto) / 2.0, 0.01)
    return (*[BARRA] * (n - 2), meia, meia)


def _onde(a, b, planta) -> str:
    x0, y0, x1, y1 = planta.bounds
    mx, my, cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (x0 + x1) / 2, (y0 + y1) / 2
    if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
        return "de cima" if my > cy else "de baixo"
    return "da direita" if mx > cx else "da esquerda"


# --- ligação com o pilar -------------------------------------------------------------------------------------------------
def _pilares_no_piso(edificio, pav) -> dict:
    """{id: contorno em planta} dos pilares que chegam ao piso ou passam por ele."""
    from estructo.geometria.solidos import solidos_do_pilar
    cota, saida = edificio.instancias_de(pav.id)[0].cota, {}
    for q in edificio.pilares:
        aqui = [p for p in solidos_do_pilar(edificio, q) if p.z0 - 0.05 <= cota <= p.z1 + 0.05]
        if aqui:
            saida[q.id] = unary_union([Polygon(p.contorno) for p in aqui])
    return saida


def as_da_ligacao(n: float, v: float, faces: int) -> float:
    """cm², para a força `n` ao longo das barras e `v` de través, com laje em 1 ou 2 faces do pilar."""
    return (abs(n) + abs(v) / (faces * MU_PILAR)) / FYD * 10.0


def _ligacao(projeto, edificio, pav, pilar, piso, capa: float, lista, ocupadas) -> LigacaoDoPilar:
    from estructo.geometria.solidos import PilarDeAco, solidos_do_pilar
    from estructo.modelo import pecas_pre_moldadas as pc
    vazia = LigacaoDoPilar(pilar.id, pilar.nome)
    if not pc._pre_moldada(pilar):  # noqa: SLF001
        return replace(vazia, motivo="o pilar não é pré-moldado")
    prismas = solidos_do_pilar(edificio, pilar)
    if getattr(pilar, "inclinado", False) or any(isinstance(p, PilarDeAco) for p in prismas):
        return replace(vazia, motivo="pilar inclinado ou de aço")
    raio = pc.diametro_do_furo(BITOLAS_LIGACAO[0] / 1000.0, pc._criterio("pre_moldados_furo_pino", edificio, projeto.criterios)) / 2.0  # noqa: SLF001
    cotas = [(i.cota - capa / 2.0, i.cota) for i in edificio.instancias_de(pav.id)]
    topo = max(p.z1 for p in prismas)
    if any(topo - z < raio + CONCRETO_NA_BAINHA - 1e-3 for z, _n in cotas):
        return replace(vazia, motivo="o pilar termina neste piso, sem concreto para a bainha: a força tem de ir pelas vigas e pelos pinos dos consolos")
    aqui = next((p for p in prismas if p.z0 - 1e-3 <= cotas[0][0] < p.z1), None)
    if aqui is None:
        return replace(vazia, motivo="o pilar não passa por este piso")
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    local = [((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in aqui.contorno]
    canto = [min(p[k] for q in prismas for p in [((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in q.contorno])
             for k in (0, 1)]
    faces = [(min(p[k] for p in local), max(p[k] for p in local)) for k in (0, 1)]
    casos = [(fx * c + fy * s, -fx * s + fy * c) for d in lista for k, f in d.por_pilar if k == pilar.id for fx, fy in f]
    fck_no_pilar = min(FCK_GRAUTE, float(edificio.pre_moldado.pilar.fck))

    def mundo(u, v):
        return pilar.x + u * c - v * s, pilar.y + u * s + v * c
    opcoes, porque = [], "não há laje ao lado do pilar para ancorar as barras"
    for k, eixo in enumerate(("u", "v")):
        de, ate = faces[k]
        t0, t1 = faces[1 - k]
        meio = (t0 + t1) / 2.0

        def ponto(ao_longo, de_traves=meio, k=k):
            return mundo(ao_longo, de_traves) if k == 0 else mundo(de_traves, ao_longo)
        for phi in BITOLAS_LIGACAO:
            lb = _para_cima(anc.lb(piso.fck, phi) / 1000.0)
            tem = [piso.tudo.buffer(1e-3).covers(LineString([ponto(x), ponto(x + sg * (lb + COBRIMENTO))])) for x, sg in ((de, -1.0), (ate, 1.0))]
            if not any(tem):
                continue
            if not all(tem) and ate - de - COBRIMENTO < anc.lb(fck_no_pilar, phi) / 1000.0 - 1e-9:
                porque = "a barra não ancora na largura do pilar: alargue-o ou use placa e porca na face de fora"
                continue
            nec, n_kn, v_kn = max((as_da_ligacao(f[k], f[1 - k], sum(tem)), abs(f[k]), abs(f[1 - k])) for f in casos)
            n = max(math.ceil(nec / _area(phi) - 1e-9), MINIMA_NA_LIGACAO)
            furo = pc.diametro_do_furo(phi / 1000.0, 2.0 * raio)
            posicoes = _lugares(n, t0, t1, furo, [b for b in ocupadas if b.eixo == eixo and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 + CONCRETO_NA_BAINHA for z, _q in cotas)],
                                canto[1 - k])
            if posicoes is None:
                porque = f"{n} bainhas de ø{furo * 1000:.0f} mm não cabem na largura do pilar, com as que já passam"
                continue
            cruza = any(b.eixo != eixo and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 for z, _q in cotas) for b in ocupadas)
            pontas = [x + sg * lb if t else x - sg * COBRIMENTO for (x, sg), t in zip(((de, -1.0), (ate, 1.0)), tem)]
            bainhas = tuple(BainhaDaCapa(pilar.id, round(z, 4), eixo, round(p - canto[1 - k], 4), furo, phi, GRUPO, min(p - t0, t1 - p), topo - z, nivel)
                            for z, nivel in cotas for p in posicoes)
            x = replace(vazia, n_kn=n_kn, v_kn=v_kn, necessaria=nec, phi=phi, n=n, eixo=eixo, posicoes=tuple(round(p - canto[1 - k], 4) for p in posicoes),
                        a=ponto(pontas[0]), b=ponto(pontas[1]), ancoragem=lb, passa=all(tem), bainha=furo, bainhas=bainhas)
            opcoes.append(((cruza, n * _area(phi) * x.comprimento), len(opcoes), x))
    return min(opcoes)[2] if opcoes else replace(vazia, motivo=porque)


def _lugares(n: int, t0: float, t1: float, furo: float, ocupadas, canto: float) -> list[float] | None:
    """m, no eixo local, de cada barra: espalhadas por igual na largura, longe das barras dos cantos do pilar se couber, ou nos vãos entre as
    bainhas que já passam."""
    borda, passo = furo / 2.0 + CONCRETO_NA_BAINHA, furo + CONCRETO_NA_BAINHA
    margem = max(borda, (t1 - t0) / 5.0 if n == 2 else min(LONGE_DO_CANTO, (t1 - t0) / 5.0))
    if t1 - t0 - 2.0 * margem < (n - 1) * passo - 1e-6:
        margem = borda
    a, b = t0 + margem, t1 - margem
    if b - a < (n - 1) * passo - 1e-6:
        return None
    dos_outros = [(x.posicao + canto, x.diametro) for x in ocupadas]

    def livre(p):
        return all(abs(p - q) >= (furo + d) / 2.0 + CONCRETO_NA_BAINHA - 1e-6 for q, d in dos_outros)
    iguais = [a + (b - a) * i / (n - 1) for i in range(n)]
    if all(livre(p) for p in iguais):
        return iguais
    saida, p = [], t0 + borda
    while p <= t1 - borda + 1e-6 and len(saida) < n:
        if livre(p):
            saida.append(p)
            p += passo
        else:
            p += 0.005
    return saida if len(saida) == n else None


# --- tela ----------------------------------------------------------------------------------------------------------------
def _onde_a_tela(piso, lista) -> tuple:
    """As faixas dos painéis em que a junta passa da dispensa, com `TELA_ALEM` de cada lado."""
    paineis = unary_union([p for p, _c in piso.capas]).buffer(0.01, join_style=2).buffer(-0.01, join_style=2)
    x0, y0, x1, y1 = paineis.bounds
    longe, faixas = math.dist((x0, y0), (x1, y1)) + abs(x0) + abs(y0) + abs(x1) + abs(y1), []
    for d in lista:
        ang = math.radians(d.graus)
        (dx, dy), (tx, ty) = (math.cos(ang), math.sin(ang)), dg.vt._transversal(ang)  # noqa: SLF001
        for s0, s1 in d.onde_tela:
            faixas.append(Polygon([(s * tx + r * dx, s * ty + r * dy) for s, r in ((s0 - TELA_ALEM, -longe), (s1 + TELA_ALEM, -longe),
                                                                                  (s1 + TELA_ALEM, longe), (s0 - TELA_ALEM, longe))]))
    x = paineis.intersection(unary_union(faixas)) if faixas else Polygon()
    return tuple(g for g in getattr(x, "geoms", [x]) if g.geom_type == "Polygon" and g.area > 0.01)


def bainhas(lista) -> dict[str, list]:
    """{id do pilar: [BainhaDaCapa]} das ligações."""
    saida: dict[str, list] = {}
    for x in lista:
        for lig in x.ligacoes:
            if lig.bainhas:
                saida.setdefault(lig.pilar_id, []).extend(lig.bainhas)
    return saida
