"""PRE.23j (D-4102 a D-4104): o aço que o vento no diafragma pede (`diafragma_pre`), em barras. Sem Qt.

Uma armadura por planta, com o maior de todas as repetições dela e de todas as direções do vento:
- borda: barras retas corridas na capa, rentes por dentro à face dos pilares, para passarem sem furo neles. A do lado que forma o ângulo a com
  a corda do diafragma leva As/cos a. O braço da conta (`diafragma_pre.braco`) encolhe quando as barras, afastadas da borda, não o alcançam;
- ligação com o pilar: barras horizontais por bainha grauteada (D-2979), num eixo só da seção. Ao longo delas a força N é tração; de través, V
  passa por atrito-cisalhamento nas faces que têm laje, As = N/fyd + V/(n·µ·fyd), com n = 1 ou 2 faces e µ = 0,6 da face lisa (NBR 9062:2017, 7.3);
- ligação com o pilar que termina no piso (PRE.23o, D-4108): a peça acaba no fundo da capa, que passa por cima dela. Barras retas saem do topo e dobram
  na capa, para os lados em que há laje: As = √(N² + V²)/(µ·fyd) na junta do topo e, na face do pilar, a conta de cima;
- junta: tela soldada a mais, só nas faixas em que a junta passa da dispensa.

A viga que liga os pedaços da laje: `diafragma_viga` (PRE.23t, D-4211). A laje sem capa leva esse aço na cinta sobre as vigas: `diafragma_cinta` (PRE.23n, D-4210).

Ancoragem e traspasse: NBR 6118:2023, 9.4.2 e 9.5.2, em boa aderência (a capa é concretada de uma vez e tem poucos cm).

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_pre as dg
from estructo.lajes.nervurada import TELAS_Q, area_tela
from estructo.modelo import alveolares as al
from estructo.modelo.bainhas_da_capa import CONCRETO_NA_BAINHA, BainhaDaCapa

BITOLAS_BORDA = (8.0, 10.0, 12.5)    # a capa tem de cobrir a barra e as duas telas
BITOLAS_LIGACAO = (10.0, 12.5, 16.0)
BITOLAS_TOPO = (6.3, 8.0, 10.0, 12.5)
RAIO_DA_DOBRA = 3.0                  # bitolas, até o eixo: pino de 5φ do CA-50 (NBR 6118:2023, tabela 9.1)
ENTRE_ESPERAS = 0.04                 # m, entre os eixos das barras do topo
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
JUNTO_DA_JUNTA = 0.01                # m, do topo da peça ao fundo da capa
LADO_MINIMO = 1.0                    # m: o lado mais curto do contorno é dente, e a barra passa reto por ele
DENTE = 0.30                         # m, até onde os dentes do contorno se alinham
TELA_ALEM = 0.30                     # m, da tela além da faixa que a pede
COSSENO_MINIMO = 0.5
MESMA_LAJE = 0.01                    # m²: até aqui, a laje de duas repetições é a mesma
GRUPO = "ligação do piso com o pilar"
SEM_ALTURA = "a altura da cinta não dá para as bainhas das duas direções, uma embaixo da outra: preveja a capa ou painéis mais altos"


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
    curta: bool = False              # no canto reentrante, sem o comprimento para passar a força à fila vizinha
    largura: float = 0.0             # PRE.23n: m, da cinta; 0 = na capa
    por_dentro: bool = False         # PRE.23v: depois de um canto reentrante, na cinta da viga de dentro, entre dois painéis
    antes: float = 0.0               # e m, da linha da borda ao começo dela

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
class EsperaDoTopo:
    """Uma barra que sai reta do topo do pilar e, na obra, dobra na capa. m, no canto da seção da peça."""
    u: float
    v: float
    eixo: str                        # "u" ou "v": para onde dobra
    sentido: float                   # +1 ou −1
    phi: float                       # mm
    embutida: float                  # do topo da peça para baixo
    altura: float                    # do topo da peça ao eixo da aba
    aba: float                       # da barra em pé à ponta

    @property
    def comprimento(self) -> float:
        """De corte, pelo eixo, com a dobra, em cm inteiros."""
        r = RAIO_DA_DOBRA * self.phi / 1000.0
        return _para_cima(self.embutida + self.altura + self.aba - (2.0 - math.pi / 2.0) * r, 0.01)

    @property
    def para_fora(self) -> float:
        """O que sai do topo antes de dobrar."""
        return self.comprimento - self.embutida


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
    cruza: bool = False              # com a bainha de uma viga, na outra direção e na mesma altura
    desce: float = 0.0               # PRE.23v: m, do meio da cinta para baixo, no pilar com bainhas nas duas direções; negativo, para cima
    esperas: tuple = ()              # PRE.23o: `EsperaDoTopo`, no pilar que termina no piso; `a`, `b`, `posicoes` e as bainhas ficam vazios
    motivo: str = ""                 # por que não se detalha

    @property
    def comprimento(self) -> float:
        if self.esperas:
            return self.esperas[0].comprimento
        return math.dist(self.a, self.b) if self.a else 0.0


@dataclass(frozen=True)
class BarraDaPonta:
    """PRE.23n: a barra na junta entre dois painéis alveolares, sobre a viga. De `a`, dentro da junta, a `b`: na outra junta, em frente, ou na cinta, com
    o gancho deitado até `gancho`."""
    laje_id: str
    a: tuple
    b: tuple
    phi: float
    necessaria: float                # cm²
    na_junta: float                  # m, da ponta do painel para dentro dela
    na_cinta: float                  # m, de concreto entre as pontas ou, com gancho, da ponta ao fim da barra
    gancho: tuple = ()
    peca: str = ""                   # PRE.23u: do painel π, a barra que já vem na mesa dele
    n: int = 0                       # quantas em cada ponta dele

    @property
    def pontos(self) -> list:
        return [self.a, self.b, *([self.gancho] if self.gancho else [])]

    @property
    def comprimento(self) -> float:
        """De corte, pelo eixo, em cm inteiros."""
        p = self.pontos
        r = RAIO_DA_DOBRA * self.phi / 1000.0
        return _para_cima(sum(math.dist(x, y) for x, y in zip(p, p[1:])) - (len(p) - 2) * (2.0 - math.pi / 2.0) * r, 0.01)


@dataclass(frozen=True)
class ArmaduraDoPiso:
    pavimento_id: str
    capa: float                      # sem ela, a altura da cinta
    fck: float
    bordas: tuple = ()
    ligacoes: tuple = ()
    tela: str = ""
    tela_nec: float = 0.0            # cm²/m
    onde: tuple = ()                 # polígonos (shapely) da tela a mais
    avisos: tuple = ()
    cinta: bool = False              # PRE.23n: laje sem capa, com o aço na cinta sobre as vigas
    mista: bool = False              # PRE.23w: com capa em parte do piso; o aço vai todo na cinta
    pontas: tuple = ()               # `BarraDaPonta`
    vigas: tuple = ()                # PRE.23t: `diafragma_viga.LigacaoDaViga`


def _area(phi: float) -> float:
    return math.pi * (phi / 10.0) ** 2 / 4.0


def _para_cima(v: float, passo: float = 0.05) -> float:
    return round(math.ceil(v / passo - 1e-6) * passo, 4)


def do_edificio(projeto, edificio, diafragmas, ocupadas=None, pavimentos=None) -> list[ArmaduraDoPiso]:
    """Uma por planta com painéis e diafragma verificado: na capa ou, se alguma laje não a tem, na cinta (D-4210, D-4214). `ocupadas`: {id do pilar: [BainhaDaCapa]}, as da armadura das vigas."""
    por_pav: dict[str, list] = {}
    for d in diafragmas or ():
        por_pav.setdefault(d.pavimento_id, []).append(d)
    from estructo.lajes import diafragma_cinta as dc
    from estructo.lajes import ponta_pi
    esperas = ponta_pi.do_edificio(projeto, edificio, diafragmas)
    return [_do_piso(projeto, edificio, pav, por_pav[pav.id], ocupadas or {}) if com_capa(pav) else dc.do_piso(projeto, edificio, pav, por_pav[pav.id], ocupadas or {}, esperas) for pav in edificio.pavimentos
            if any(not d.motivo for d in por_pav.get(pav.id, ())) and (pavimentos is None or pav.id in pavimentos)]


def com_capa(pav) -> bool | None:
    """Se as lajes de painéis do pavimento têm capa; None: umas têm e outras não."""
    deles = {float(x.nervura.capa) > 0.0 for x in pav.lajes if x.contorno and al.e_de_paineis(x)}
    return deles.pop() if len(deles) == 1 else None


def _do_piso(projeto, edificio, pav, lista, ocupadas) -> ArmaduraDoPiso:
    piso = dg.Piso(edificio, pav, 1)
    outros = [dg.Piso(edificio, pav, k) for k in sorted({d.ocorrencia for d in lista} - {1})]
    if any(x.tudo.symmetric_difference(piso.tudo).area > MESMA_LAJE or [c for _p, c in x.capas] != [c for _p, c in piso.capas] for x in outros):
        return ArmaduraDoPiso(pav.id, 0.0, piso.fck, avisos=("a laje muda entre as repetições do pavimento, e a armadura do diafragma não foi desenhada: "
                                                              "separe-as em pavimentos diferentes",))
    capa, valem = min(c for _p, c in piso.capas), [d for d in lista if not d.motivo]
    avisos = [f"vento a {d.direcao}{f', {d.ocorrencia}ª repetição' if d.ocorrencia > 1 else ''}{f', pedaço {d.pedaco}' if d.pedaco else ''}: {d.motivo}; o aço dessa direção não está no desenho"
              for d in lista if d.motivo]
    if any(not d.ok for d in valem):
        avisos.append("a capa não leva a compressão das juntas: aumente a espessura dela")
    pilares = dg.secoes_dos_pilares(edificio, [i.cota for i in edificio.instancias_de(pav.id)])
    bordas, faltas, ligacoes = (), [], []
    partes = [(k, piso.so(k), [d for d in valem if d.pedaco == k]) for k in sorted({d.pedaco for d in valem})]
    for k, este, deles in partes:
        mais, falta = _bordas(este, pilares, deles)
        bordas += mais
        faltas += [f"pedaço {k}, {x}" if k else x for x in falta]
    vigas, ocupadas = _das_vigas(projeto, edificio, pav, piso, capa, valem, bordas, pilares, ocupadas)
    for _k, este, deles in partes:
        ligacoes += [_ligacao(projeto, edificio, pav, q, este, min(c for _p, c in este.capas), deles, ocupadas.get(q.id, ())) for q in edificio.pilares
                     if any(i == q.id for d in deles for i, _f in d.por_pilar)]
    avisos += _vigas_sem_ligacao(vigas)
    sem_capa = [v.nome for v in pav.vigas if float(getattr(v, "capa_h", 0.0) or 0.0) <= 0.0]
    if sem_capa:
        avisos.append(f"{', '.join(sem_capa)}: viga sem capa no modelo. As barras passam por cima dela: preveja a capa sobre a viga")
    porque: dict[str, list] = {}
    for x in ligacoes:
        if x.motivo:
            porque.setdefault(x.motivo, []).append(x.nome)
    cruzam = [x.nome for x in ligacoes if x.cruza]
    if cruzam:
        avisos.append(f"{', '.join(cruzam)}: a bainha da ligação cruza a de uma viga, na outra direção e na mesma altura: desça uma das duas")
    avisos += [*faltas, *(f"{', '.join(nomes)}: ligação com o piso não detalhada, {motivo}" for motivo, nomes in porque.items())]
    tela, nec, onde, falta = _tela(valem, [(este, deles) for _k, este, deles in partes])
    avisos += falta
    return ArmaduraDoPiso(pav.id, capa, piso.fck, bordas, tuple(ligacoes), tela, nec, onde, tuple(dict.fromkeys(avisos)), vigas=tuple(vigas))


def _das_vigas(projeto, edificio, pav, piso, altura: float, lista, bordas, pilares: dict, ocupadas: dict, cinta: bool = False) -> tuple[list, dict]:
    """PRE.23t: (as ligações das vigas entre os pedaços, `ocupadas` com as bainhas delas)."""
    from estructo.lajes import diafragma_viga as dv
    vigas = dv.do_piso(projeto, edificio, pav, piso, altura, lista, bordas, pilares, ocupadas, cinta)
    com = {k: list(v) for k, v in ocupadas.items()}
    for b in (b for x in vigas for b in x.bainhas):
        com.setdefault(b.pilar_id, []).append(b)
    return vigas, com


def _vigas_sem_ligacao(vigas) -> list[str]:
    porque: dict[str, list] = {}
    for x in vigas:
        if x.motivo:
            porque.setdefault(x.motivo, []).append(x)
    cruzam = list(dict.fromkeys(nome for x in vigas for nome in x.cruza))
    return [*([f"{', '.join(cruzam)}: a bainha da ligação da viga com a laje cruza a de outra viga na mesma altura: desça uma das duas"] if cruzam else []),
            *(f"as vigas que ligam a laje ao resto do piso levam até {dg._n(max(x.maior for x in deles) / dg.KN_POR_TF)} tf no plano "  # noqa: SLF001
            f"({', '.join(dict.fromkeys(x.nome for x in deles))}): ligação delas não detalhada, {motivo}" for motivo, deles in porque.items())]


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


def _com_aco(todos, lista) -> dict[int, tuple]:
    """{lado: (a, b, versor, para dentro, cm², z da conta, até as filas vizinhas)} dos que o vento traciona."""
    com_aco = {}
    for k, (a, b) in enumerate(todos):
        u, nec, z = _versor(a, b), 0.0, 0.0
        for d in lista:
            t = dg.vt._transversal(math.radians(d.graus))  # noqa: SLF001
            c = abs(u[0] * t[0] + u[1] * t[1])
            if c >= COSSENO_MINIMO and d.borda / c > nec:
                nec, z = d.borda / c, d.md / (d.borda * FYD) * 10.0
        if nec > 0.0:
            # no canto reentrante a força passa para a fila vizinha, afastada do comprimento do lado entre as duas
            alem = [_degrau(todos, k, s) for s in (-1, 1)]
            com_aco[k] = (a, b, u, (-u[1], u[0]), nec, z, alem)
    return com_aco


def _bordas(piso, pilares: dict, lista) -> tuple[tuple, list[str]]:
    avisos, contornos = [], unary_union(list(pilares.values())) if pilares else Polygon()
    miolo = piso.tudo.buffer(-COBRIMENTO, join_style=2).difference(contornos.buffer(COBRIMENTO))
    todos = lados(piso.tudo)
    com_aco = _com_aco(todos, lista)
    feitas: dict = {}
    centros: dict = {}               # o maior de cada lado até aqui: só cresce, e por isso a conta fecha
    for _volta in range(60):
        antes, feitas = feitas, {}
        for k, (a, b, u, dentro, nec, z, alem) in com_aco.items():
            opostas = [x for i, x in centros.items() if com_aco[i][3][0] * dentro[0] + com_aco[i][3][1] * dentro[1] < -COSSENO_MINIMO]
            feitas[k] = _do_lado(a, b, u, dentro, nec, z, max(opostas, default=None), alem, contornos, miolo, piso.fck)
        for k, x in feitas.items():
            if not isinstance(x, str):
                centros[k] = max(centros.get(k, 0.0), _centro(x))
        if feitas == antes:
            break
    else:
        avisos.append("o braço entre as barras das bordas opostas não fechou: confira o aço delas")
    for k, x in feitas.items():
        onde = _onde(*todos[k], piso.tudo)
        if isinstance(x, str):
            avisos.append(f"borda {onde}: {x}")
        elif x.curta:
            avisos.append(f"borda {onde}: no canto reentrante não cabe o traspasse com a fila vizinha, por falta de laje ou por um pilar: "
                          "reforce o canto ou mude o recorte")
    return tuple(x for x in feitas.values() if not isinstance(x, str)), avisos


def _degrau(todos, k: int, sentido: int) -> float | None:
    """m, até a fila do lado anterior (−1) ou seguinte (+1), se o canto é reentrante; None no saliente, onde a fila acaba. O lado vizinho paralelo é o
    do outro lado de um dente curto."""
    (a, b), (c, d) = todos[k], todos[(k + sentido) % len(todos)]
    (ux, uy), (vx, vy) = _versor(a, b), _versor(c, d)
    gira = (ux * vy - uy * vx) * sentido                     # contorno anti-horário: à esquerda é saliente
    if abs(gira) > 0.1:
        return math.dist(c, d) if gira < 0.0 else None
    para_dentro = (c[0] - a[0]) * -uy + (c[1] - a[1]) * ux
    return -para_dentro if para_dentro < -1e-6 else None


def _centro(x: BarrasDaBorda) -> float:
    """m, da borda ao centro do grupo."""
    return x.recuo + (x.n - 1) * ENTRE_BARRAS / 2.0


def _do_lado(a, b, u, dentro, nec: float, z: float, oposta: float | None, alem, contornos, miolo, fck: float):
    """`BarrasDaBorda`, ou por que não se armam. `oposta`: da borda do outro lado do piso ao centro das barras dela; None = como as daqui."""
    melhor, muitas = None, False
    for phi in BITOLAS_BORDA:
        n = MINIMA_NA_LIGACAO
        while n <= MAXIMO_NA_BORDA:
            recuo = _recuo(a, b, u, dentro, n, phi, contornos)
            if recuo is None:
                break
            # de fila a fila sobra h menos os dois afastamentos, com h ≥ z/0,8
            centro = recuo + (n - 1) * ENTRE_BARRAS / 2.0
            alcanca = z / 0.8 - centro - (centro if oposta is None else oposta)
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
    lt = traspasse(fck, phi)
    fim = _pontas(a, b, u, dentro, recuo, (n - 1) * ENTRE_BARRAS, miolo, [None if x is None else lt + x + recuo for x in alem])
    if fim is None:
        return "uma abertura interrompe as barras: ligue os dois lados dela com um reforço em volta"
    return BarrasDaBorda(*fim[:2], dentro, recuo, pede, phi, n, dividir(math.dist(*fim[:2]), lt), lt, fim[2])


def _entre_as_barras(borda: BarrasDaBorda, pontos) -> float:
    """m, de través, da barra mais isolada, da borda ou da ligação (em `pontos`), à mais perto das outras: o que o traspasse cresce quando elas não se encostam
    (EN 1992-1-1:2004, 8.7.2(3))."""
    ds = [(p[0] - borda.a[0]) * borda.dentro[0] + (p[1] - borda.a[1]) * borda.dentro[1] for p in pontos]
    da_borda = [i * ENTRE_BARRAS for i in range(borda.n)]
    return max(*(min(abs(d - q) for q in da_borda) for d in ds), *(min(abs(d - q) for d in ds) for q in da_borda))


def traspasse(fck: float, phi: float) -> float:
    return _para_cima(max(ALFA_0T * anc.lb(fck, phi) / 1000.0, 15.0 * phi / 1000.0, 0.20))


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


def _pontas(a, b, u, dentro, recuo: float, faixa: float, miolo, alem) -> tuple | None:
    """As pontas comuns às barras do grupo, até o cobrimento da borda ou, no canto reentrante, `alem` (começo e fim) depois dele; e se faltou lugar."""
    trechos, comprimento = [], math.dist(a, b)
    s0, s1 = -(alem[0] or 0.0), comprimento + (alem[1] or 0.0)
    for d in (recuo, recuo + faixa):
        p, _q = _linha(a, b, dentro, d)
        x = LineString([(p[0] + u[0] * s, p[1] + u[1] * s) for s in (s0, s1)]).intersection(miolo)
        partes = [sorted((c[0] - p[0]) * u[0] + (c[1] - p[1]) * u[1] for c in (g.coords[0], g.coords[-1]))
                  for g in getattr(x, "geoms", [x]) if g.geom_type == "LineString" and g.length > 0.0]
        dele = max(partes, key=lambda t: min(t[1], comprimento) - max(t[0], 0.0), default=None)
        if dele is None or min(dele[1], comprimento) - max(dele[0], 0.0) < comprimento - 2.0 * (DENTE + COBRIMENTO):
            return None
        trechos.append(dele)
    de, ate = max(t[0] for t in trechos), min(t[1] for t in trechos)
    p, _q = _linha(a, b, dentro, recuo)
    curta = (alem[0] is not None and de > s0 + 0.01) or (alem[1] is not None and ate < s1 - 0.01)
    return *(((round(p[0] + u[0] * s, 4), round(p[1] + u[1] * s, 4)) for s in (de, ate))), curta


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
def as_da_ligacao(n: float, v: float, faces: int) -> float:
    """cm², para a força `n` ao longo das barras e `v` de través, com laje em 1 ou 2 faces do pilar."""
    return (abs(n) + abs(v) / (faces * MU_PILAR)) / FYD * 10.0


def _ligacao(projeto, edificio, pav, pilar, piso, capa: float, lista, ocupadas, corre: BarrasDaBorda | None = None, na: str = "capa", desce: float = 0.0) -> LigacaoDoPilar:
    """`corre`, na cinta (`na`) que o pilar interrompe: as `BarrasDaBorda`, cuja força as da ligação também levam. `desce`: m, do meio da altura para baixo; negativo, para cima."""
    from estructo.geometria.solidos import PilarDeAco
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo import topo_na_capa
    vazia = LigacaoDoPilar(pilar.id, pilar.nome)
    if not pc._pre_moldada(pilar):  # noqa: SLF001
        return replace(vazia, motivo="o pilar não é pré-moldado")
    prismas = topo_na_capa.solidos(edificio, pilar)
    if getattr(pilar, "inclinado", False) or any(isinstance(p, PilarDeAco) for p in prismas):
        return replace(vazia, motivo="pilar inclinado ou de aço")
    raio = pc.diametro_do_furo(BITOLAS_LIGACAO[0] / 1000.0, pc._criterio("pre_moldados_furo_pino", edificio, projeto.criterios)) / 2.0  # noqa: SLF001
    cotas = [(i.cota - capa / 2.0 - desce, i.cota) for i in edificio.instancias_de(pav.id)]
    topo = max(p.z1 for p in prismas)
    no_topo = any(topo - z < raio + CONCRETO_NA_BAINHA - 1e-3 for z, _n in cotas)
    if no_topo and na == "cinta" and topo < cotas[0][1] - 1e-3:
        return replace(vazia, motivo="o pilar termina abaixo do nível do piso e não tem altura para as bainhas da cinta: leve-o acima do piso ou, se ele para no fundo da capa, diminua-a")
    if no_topo:
        if len(cotas) > 1:
            return replace(vazia, motivo="o pilar termina numa das repetições do pavimento: separe-a, para a ligação do topo dele")
        if not -JUNTO_DA_JUNTA <= cotas[0][1] - capa - topo <= JUNTO_DA_JUNTA:
            return replace(vazia, motivo="o topo do pilar não está no fundo da capa (lajes em volta com níveis ou capas diferentes, outro pilar em cima dele ou topo digitado): a força "
                           "tem de ir pelas vigas e pelos pinos")
    secoes = [next((p.contorno for p in prismas if p.z0 - 1e-3 <= min(z, topo - 0.01) < p.z1), None) for z, _n in cotas]
    if None in secoes:
        return replace(vazia, motivo="o pilar não passa por este piso")
    if any(Polygon(x).symmetric_difference(Polygon(secoes[0])).area > 1e-4 for x in secoes[1:]):
        return replace(vazia, motivo="a seção do pilar muda entre as repetições do pavimento: separe-as em pavimentos diferentes")
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    local = [((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in secoes[0]]
    canto = [min(p[k] for q in prismas for p in [((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in q.contorno])
             for k in (0, 1)]
    faces = [(min(p[k] for p in local), max(p[k] for p in local)) for k in (0, 1)]
    if Polygon(local).area < 0.98 * (faces[0][1] - faces[0][0]) * (faces[1][1] - faces[1][0]):
        return replace(vazia, motivo="a seção do pilar não é retangular")
    casos = [(fx * c + fy * s, -fx * s + fy * c) for d in lista for k, f in d.por_pilar if k == pilar.id for fx, fy in f] or [(0.0, 0.0)]
    if no_topo:
        return _no_topo(vazia, pilar, piso, capa, cotas[0][1] - topo, faces, canto, casos, float(edificio.pre_moldado.pilar.fck))
    fck_no_pilar = min(FCK_GRAUTE, float(edificio.pre_moldado.pilar.fck))

    def mundo(u, v):
        return pilar.x + u * c - v * s, pilar.y + u * s + v * c
    opcoes, porque, laje = [], [(3, f"não há {'laje' if na == 'capa' else na} ao lado do pilar para ancorar as barras")], prep(piso.tudo.buffer(1e-3))
    biela = dg.resistencias(piso.fck, capa)[1]                # kN/m, como nas juntas (NBR 6118:2023, 17.4.2.2)
    for k, eixo in enumerate(("u", "v")):
        if corre and abs(corre.dentro[0] * (c, -s)[k] + corre.dentro[1] * (s, c)[k]) > 0.04:
            porque.append((4, "a cinta não corre ao longo de um dos eixos dele, e as barras de borda param nele"))
            continue
        de, ate = faces[k]
        t0, t1 = faces[1 - k]

        def ponto(ao_longo, de_traves, k=k):
            return mundo(ao_longo, de_traves) if k == 0 else mundo(de_traves, ao_longo)
        for phi in BITOLAS_LIGACAO:
            lb = traspasse(piso.fck, max(phi, corre.phi)) if corre else _para_cima(anc.lb(piso.fck, phi) / 1000.0)
            furo = pc.diametro_do_furo(phi / 1000.0, 2.0 * raio)
            if desce and capa / 2.0 - abs(desce) - furo / 2.0 < CONCRETO_NA_BAINHA - 1e-6:
                porque.append((1, SEM_ALTURA))
                break
            r = COBRIMENTO + phi / 2000.0

            def na_laje(lados_, p, lb=lb, r=r, de=de, ate=ate, ponto=ponto):
                """Se a barra em `p`, com o cobrimento, tem laje em todas as faces de `lados_`."""
                return all(laje.covers(Polygon([ponto(x, p - r), ponto(x + sg * (lb + COBRIMENTO), p - r), ponto(x + sg * (lb + COBRIMENTO), p + r), ponto(x, p + r)]))
                           for x, sg in (((de, -1.0), (ate, 1.0))[i] for i in lados_))
            dela = [b for b in ocupadas if b.eixo == eixo and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 + CONCRETO_NA_BAINHA for z, _q in cotas)]
            for faces_com_laje in ((0, 1),) if corre else ((0, 1), (0,), (1,)):
                faixa = _faixa(t0, t1, lambda p, f=faces_com_laje, na_laje=na_laje: na_laje(f, p))
                if faixa is None:
                    continue
                if len(faces_com_laje) == 1 and ate - de - COBRIMENTO < anc.lb(fck_no_pilar, phi) / 1000.0 - 1e-9:
                    porque.append((2, "a barra não ancora na largura do pilar: alargue-o ou use placa e porca na face de fora"))
                    continue
                nec, n_kn, v_kn = max((as_da_ligacao(f[k], f[1 - k], len(faces_com_laje)) + (corre.necessaria if corre else 0.0), abs(f[k]), abs(f[1 - k])) for f in casos)
                if max(abs(f[1 - k]) for f in casos) > biela * (faixa[1] - faixa[0] + 2.0 * r) * len(faces_com_laje):
                    porque.append((0, f"o concreto da {na} encostado no pilar não leva a força de través: aumente a {na} ou alargue o pilar"))
                    continue
                n = max(math.ceil(nec / _area(phi) - 1e-9), MINIMA_NA_LIGACAO)
                posicoes = _lugares(n, t0, t1, furo, dela, canto[1 - k], faixa)
                if posicoes is None:
                    porque.append((1, f"{n} bainhas de ø{furo * 1000:.0f} mm não cabem na largura do pilar que tem laje ao lado, com as que já passam"))
                    continue
                if corre:
                    lb = _para_cima(traspasse(piso.fck, max(phi, corre.phi)) + _entre_as_barras(corre, [ponto((de + ate) / 2.0, p) for p in posicoes]) + abs(desce))
                    if not all(na_laje(faces_com_laje, p, lb) for p in posicoes):
                        porque.append((2, "o traspasse com as barras da borda não cabe na cinta"))
                        continue
                cruza = any(b.eixo != eixo and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 for z, _q in cotas) for b in ocupadas)
                pontas = [x + sg * lb if i in faces_com_laje else x - sg * COBRIMENTO for i, (x, sg) in enumerate(((de, -1.0), (ate, 1.0)))]
                bainhas = tuple(BainhaDaCapa(pilar.id, round(z, 4), eixo, round(p - canto[1 - k], 4), furo, phi, GRUPO, min(p - t0, t1 - p), topo - z, nivel)
                                for z, nivel in cotas for p in posicoes)
                meio = (posicoes[0] + posicoes[-1]) / 2.0
                x = replace(vazia, n_kn=n_kn, v_kn=v_kn, necessaria=nec, phi=phi, n=n, eixo=eixo, posicoes=tuple(round(p - canto[1 - k], 4) for p in posicoes),
                            a=ponto(pontas[0], meio), b=ponto(pontas[1], meio), ancoragem=lb, passa=len(faces_com_laje) == 2, bainha=furo, bainhas=bainhas, cruza=cruza, desce=desce)
                opcoes.append(((cruza, n * _area(phi) * x.comprimento), len(opcoes), x))
                break
    return min(opcoes)[2] if opcoes else replace(vazia, motivo=min(porque)[1])


def as_no_topo(n: float, v: float, lados_: int) -> float:
    """cm² de cada lado para onde as barras dobram: na face do pilar, a de `as_da_ligacao` com a tração toda num lado só; na junta horizontal do topo, a
    resultante por atrito-cisalhamento, com as barras de todos os lados."""
    na_face = (abs(n) + abs(v) / (lados_ * MU_PILAR)) / FYD * 10.0
    return max(na_face, math.hypot(n, v) / (MU_PILAR * FYD) * 10.0 / lados_)


def _no_topo(vazia, pilar, piso, capa: float, sobre: float, faces, canto, casos, fck_pilar: float) -> LigacaoDoPilar:
    """A ligação do pilar que termina no fundo da capa. `sobre`: m, do topo da peça ao nível do piso."""
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    laje = prep(piso.tudo.buffer(1e-3))
    altura = sobre - capa / 2.0                               # a aba fica no meio da capa
    bitolas = [phi for phi in BITOLAS_TOPO if RAIO_DA_DOBRA * phi / 1000.0 <= altura + 1e-9]
    bitolas = bitolas[1:] or bitolas                          # a de 6,3 entorta no transporte: só na capa em que a de 8 não dobra
    if not bitolas:
        return replace(vazia, motivo="a capa é fina para dobrar as barras do topo do pilar: use pelo menos 4 cm")
    biela = dg.resistencias(piso.fck, capa)[1]
    opcoes, porque = [], [(3, "não há laje ao lado do pilar para ancorar as barras")]
    for k, eixo in enumerate(("u", "v")):
        (de, ate), (t0, t1) = faces[k], faces[1 - k]
        dentro = min(LONGE_DO_CANTO, (ate - de) / 3.0)        # da face à barra em pé, por dentro das longitudinais dele

        def ponto(ao_longo, de_traves, k=k):
            u, v = (ao_longo, de_traves) if k == 0 else (de_traves, ao_longo)
            return pilar.x + u * c - v * s, pilar.y + u * s + v * c
        for phi in bitolas:
            lb = _para_cima(anc.lb(piso.fck, phi) / 1000.0)
            r = COBRIMENTO + phi / 2000.0

            def na_laje(lados_, p, lb=lb, r=r, de=de, ate=ate, dentro=dentro, ponto=ponto):
                """Se a barra em `p`, do pé dela à ponta, tem laje em volta em todos os lados de `lados_`."""
                return all(laje.covers(Polygon([ponto(x - sg * dentro, p - r), ponto(x + sg * (lb + COBRIMENTO), p - r), ponto(x + sg * (lb + COBRIMENTO), p + r),
                                                ponto(x - sg * dentro, p + r)])) for x, sg in (((de, -1.0), (ate, 1.0))[i] for i in lados_))
            for com_laje in ((0, 1), (0,), (1,)):
                faixa = _faixa(t0, t1, lambda p, f=com_laje, na_laje=na_laje: na_laje(f, p))
                if faixa is None:
                    continue
                nec, n_kn, v_kn = max((as_no_topo(f[k], f[1 - k], len(com_laje)), abs(f[k]), abs(f[1 - k])) for f in casos)
                if max(abs(f[1 - k]) for f in casos) > biela * (faixa[1] - faixa[0] + 2.0 * r) * len(com_laje):
                    porque.append((0, "o concreto da capa encostado no pilar não leva a força de través: aumente a capa ou alargue o pilar"))
                    continue
                n = max(math.ceil(nec / _area(phi) - 1e-9), MINIMA_NA_LIGACAO)
                posicoes = _lugares_no_topo(n, t0, t1, faixa)
                if posicoes is None:
                    porque.append((1, f"{n} barras ø {dg._n(phi, 1).removesuffix(',0')} de cada lado não cabem no topo do pilar"))  # noqa: SLF001
                    continue
                embutida = _para_cima(anc.lb(fck_pilar, phi, boa_aderencia=False) / 1000.0)      # a peça é concretada deitada (9.3.2.1)
                esperas = tuple(EsperaDoTopo(*(round(q - x, 4) for q, x in zip((pe, p) if k == 0 else (p, pe), canto)), eixo, sg, phi, embutida, round(altura, 4),
                                             round(dentro + lb, 4))
                                for i in com_laje for pe, sg in (((de + dentro, -1.0), (ate - dentro, 1.0))[i],) for p in posicoes)
                x = replace(vazia, n_kn=n_kn, v_kn=v_kn, necessaria=nec * len(com_laje), phi=phi, n=len(esperas), eixo=eixo, ancoragem=lb, passa=len(com_laje) == 2,
                            esperas=esperas)
                opcoes.append((len(esperas) * _area(phi) * x.comprimento, len(opcoes), x))
                break
    return min(opcoes)[2] if opcoes else replace(vazia, motivo=min(porque)[1])


def _lugares_no_topo(n: int, t0: float, t1: float, faixa: tuple) -> list[float] | None:
    """m, no eixo local, das `n` barras de um lado: por igual, longe das faces de través, onde a laje as cobre."""
    margem = min(LONGE_DO_CANTO, (t1 - t0) / 4.0)
    a, b = max(t0 + margem, faixa[0]), min(t1 - margem, faixa[1])
    if b - a < (n - 1) * ENTRE_ESPERAS - 1e-6:
        return None
    return [round(a + (b - a) * i / (n - 1), 4) for i in range(n)]


def _faixa(t0: float, t1: float, serve) -> tuple | None:
    """m, de través: o maior trecho seguido da largura do pilar, de 1 em 1 cm, em que a barra serve."""
    trechos: list = []
    for i in range(int((t1 - t0) * 100.0 + 1e-6) + 1):
        p = t0 + i / 100.0
        if not serve(p):
            trechos.append(None)
        elif trechos and trechos[-1]:
            trechos[-1] = (trechos[-1][0], p)
        else:
            trechos.append((p, p))
    return max((x for x in trechos if x), key=lambda x: x[1] - x[0], default=None)


def _lugares(n: int, t0: float, t1: float, furo: float, ocupadas, canto: float, faixa: tuple | None = None) -> list[float] | None:
    """m, no eixo local, de cada barra dentro da `faixa` que tem laje: espalhadas por igual em torno do meio do pilar, longe das barras dos cantos dele,
    se couber; ou na faixa toda; ou nos vãos entre as bainhas que já passam."""
    borda, passo, meio = furo / 2.0 + CONCRETO_NA_BAINHA, furo + CONCRETO_NA_BAINHA, (t0 + t1) / 2.0
    de, ate = faixa or (t0, t1)
    folgada = max(borda, (t1 - t0) / 5.0 if n == 2 else min(LONGE_DO_CANTO, (t1 - t0) / 5.0))
    dos_outros = [(x.posicao + canto, x.diametro) for x in ocupadas]

    def livre(p):
        return all(abs(p - q) >= (furo + d) / 2.0 + CONCRETO_NA_BAINHA - 1e-6 for q, d in dos_outros)
    for margem in (folgada, borda):
        a, b = max(t0 + margem, de), min(t1 - margem, ate)
        metade = min(meio - a, b - meio)
        for p, q in ((meio - metade, meio + metade), (a, b)):
            if q - p < (n - 1) * passo - 1e-6:
                continue
            iguais = [p + (q - p) * i / (n - 1) for i in range(n)]
            if all(livre(x) for x in iguais):
                return iguais
    saida, p = [], max(t0 + borda, de)
    while p <= min(t1 - borda, ate) + 1e-6 and len(saida) < n:
        if livre(p):
            saida.append(p)
            p += passo
        else:
            p += 0.005
    return saida if len(saida) == n else None


# --- tela ----------------------------------------------------------------------------------------------------------------
def _tela(lista, partes) -> tuple[str, float, tuple, list[str]]:
    """(a tela a mais nas juntas da capa, cm²/m, onde, avisos). `partes`: [(piso, os diafragmas dele)]."""
    nec = max(d.tela for d in lista)
    if nec <= 0.0:
        return "", nec, (), []
    tela = next((t for t in sorted(TELAS_Q, key=area_tela) if area_tela(t) >= nec - 1e-9), "")
    return (tela, nec, tuple(p for este, deles in partes for p in _onde_a_tela(este, deles)),
            [] if tela else [f"a junta pede {dg._n(nec)} cm²/m de tela, mais que a maior: aumente a capa"])  # noqa: SLF001


def _onde_a_tela(piso, lista) -> tuple:
    """As faixas dos painéis com capa em que a junta passa da dispensa, com `TELA_ALEM` de cada lado."""
    paineis = unary_union([p for p, c in piso.capas if c > 0.0]).buffer(0.01, join_style=2).buffer(-0.01, join_style=2)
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


def esperas(lista) -> dict[str, tuple]:
    """{id do pilar: (EsperaDoTopo, …)} dos que terminam no piso."""
    return {lig.pilar_id: lig.esperas for x in lista for lig in x.ligacoes if lig.esperas}


def bainhas(lista) -> dict[str, list]:
    """{id do pilar: [BainhaDaCapa]} das ligações."""
    saida: dict[str, list] = {}
    for x in lista:
        for b in (b for lig in (*x.ligacoes, *x.vigas) for b in lig.bainhas):
            saida.setdefault(b.pilar_id, []).append(b)
    return saida
