"""Macro da escada metálica em L ou em U (AS.11, D-4340 a D-4342, D-4348 e D-4349): dois ou três lances retos e os patamares em que ela vira. Sem Qt.

Cada lance é uma `Escada` de `macros_escada`, com as mesmas longarinas, degraus e ligações. O primeiro chega na viga da frente do patamar; o segundo sai
dela, no U, ou da viga do lado, no L. O patamar é um quadro de perfis U de costas para dentro, com travessas e piso, sobre quatro pilaretes de tubo
engastados no pé ou preso nos pilares e nas vigas do edifício. As chaves das peças dos lances levam «1.», «2.» ou «3.» na frente; as do segundo patamar, «b.»; as do
primeiro, nada.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import macros_escada as me
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import FOLGA_NO_TOPO, Apoio, Degrau, Escada, Lance, Z
from estructo.modelo.perfis_metalicos import perfil

PATAMAR_MINIMO = 1.20                    # m: NBR 9050:2020, 6.8.4
ATE_A_VIGA = 1.50                        # m: quanto a escada anda para o topo encostar na viga de cima
LANCE_ALTO = 3.20                        # m, o valor de partida da D-3630 para o lance sem patamar
PERNA_DA_TAMPA = 6.0                      # mm: a força do canto chega à tampa só embaixo das almas, e o filete mínimo não basta com o guarda-corpo
SOLDA_NO_CANTO = 0.015                   # m, da chapa que prende o segundo lance às costas da viga do canto
FILETE = 12.0                            # mm: da ponta da mesa à tampa do pilarete e da tampa ao tubo
DO_CHUMBADOR = 0.035                     # m, da ponta da mesa da viga do patamar ao chumbador da chapa de topo
PREFIXOS = ("", "b.")                    # das peças do primeiro e do segundo patamar
ALTURA_LIVRE = 2.10                      # m, de quem passa embaixo do patamar
DA_BORDA = 30.0                          # mm, do chumbador do pilarete à borda da placa
ATE_O_CHUMBADOR = 35.0                   # mm, da face do pilarete ao chumbador
ATE_O_EDIFICIO = 0.50                    # m, da borda do patamar à face do pilar ou da viga em que ele se prende
PARA_CHUMBAR = 0.060                     # m, o mínimo na face de concreto: a chapa e as porcas não batem na longarina
DA_BORDA_DE_CIMA = 0.12                  # m, do chumbador ao alto da viga de concreto: a borda dela segura o cortante
PARA_A_CHAPA = 0.015                     # m, o mínimo na peça de aço
SEM_VIGA_DO_LADO = 0.120                 # m, da viga do lado à face em que o patamar se prende: a ligação fica entre as duas
NO_PILAR_DE_ACO, NO_PILAR, NA_VIGA = "pilar de aço", "pilar", "viga"
VIGAS = ("V1", "V2", "VE", "VD")         # a da frente, a de trás, a da esquerda e a da direita de quem sobe o primeiro lance


@dataclass
class Preso:
    """Onde uma ponta das vigas V1 ou V2 se prende no edifício, em m a partir da borda do patamar."""
    q: Apoio
    onde: str                            # NO_PILAR_DE_ACO, NO_PILAR ou NA_VIGA
    parede: float = 0.0                  # mm: a alma, a mesa ou a parede do perfil em que a chapa se solda
    perfil: str = ""
    borda: float = 0.0                   # do eixo da viga do patamar à borda da face de concreto, na horizontal
    espessura: float = 0.0               # do concreto atrás da face


@dataclass
class Virada:
    """Um patamar e os dois lances que se encontram nele."""
    primeiro: Escada
    segundo: Escada
    ya: float                            # m: as faces de fora do patamar, da direita à esquerda do primeiro lance
    yb: float
    comprimento: float                   # do patamar
    saida: str                           # a viga de que o segundo lance sai
    prefixo: str = ""                    # das chaves das peças
    chao: float = 0.0                    # m, do pé do primeiro lance dele ao piso em que os pilaretes se chumbam: o pé da escada
    presos: dict[int, tuple[Preso, Preso]] = field(default_factory=dict)       # lado (−1 em ya, 1 em yb) → a ponta da V1 e a da V2

    @property
    def frente(self) -> float:
        """x da face da viga da frente, no primeiro lance."""
        return self.primeiro.L

    def recuo(self, lado: int) -> float:
        """m, da borda do patamar à viga daquele lado, que dá lugar à ligação das outras duas com o edifício."""
        if lado not in self.presos:
            return 0.0
        return max(0.0, SEM_VIGA_DO_LADO - min(x.q.face for x in self.presos[lado]))


@dataclass
class ComGiro:
    viradas: list[Virada]
    andou: float                         # m, ao longo do último lance
    avisos: list[str]

    @property
    def lances(self) -> list[Escada]:
        return [self.viradas[0].primeiro, *(x.segundo for x in self.viradas)]

    @property
    def resumo(self) -> str:
        from estructo.unidades import formatar_numero as fn
        inteira = copy.copy(self.lances[0])
        inteira.n = sum(s.n for s in self.lances)
        ns = [str(s.n) for s in self.lances]
        medidas = [f"{fn(x.comprimento, 2)} × {fn(x.yb - x.ya, 2)}" for x in self.viradas]
        return (f"{Escada.resumo.fget(inteira)} Lances de {', '.join(ns[:-1])} e {ns[-1]} espelhos, {'patamar' if len(medidas) == 1 else 'patamares'} de {' e de '.join(medidas)} m."
                + (f" A escada andou {fn(100 * abs(self.andou), 0)} cm {'para a frente' if self.andou > 0 else 'para trás'} para encostar na viga de cima." if abs(self.andou) > 0.005 else ""))


def _da_reta(v: dict) -> dict:
    """Os parâmetros da escada reta que vale para os dois lances."""
    return cj.conferir(cj.ESCADA, {**{k: v[k] for k in cj.padroes(cj.ESCADA) if k in v and k != "patamar"}, "subida": cj.ATE_O_PONTO, "medida": cj.PELO_PISO,
                                   "patamares": cj.SEM_PATAMAR, "ultimo": False})


def resolver(c, v: dict, edificio=None) -> ComGiro:
    pe, rumo = (np.array(p, float) for p in c.pontos)
    H = v["altura"] if v["subida"] == cj.PELA_ALTURA else float(rumo[2] - pe[2])
    if H < 0.60:
        raise ConjuntoInvalido("marque o pé e depois um ponto no rumo do primeiro lance, na cota do piso de cima; na planta, dê a altura")
    d = (rumo - pe) * (1.0, 1.0, 0.0)
    if np.linalg.norm(d) < 0.20:
        raise ConjuntoInvalido("os dois pontos estão na mesma prumada: o segundo dá o rumo do primeiro lance")
    d /= np.linalg.norm(d)
    w = np.array([-d[1], d[0], 0.0])
    lado = 1 if v["giro"] == cj.VIRA_A_ESQUERDA else -1
    viga, longarina = perfil(v["viga"]), perfil(v["longarina"])
    if viga.forma != "U":
        raise ConjuntoInvalido("Vigas do patamar: use um perfil U, sem as abas do enrijecido")
    if longarina.forma not in me.FORMAS:
        raise ConjuntoInvalido("Longarinas: use um perfil U, U enrijecido ou I")
    # --- os espelhos
    p, larg, tres = v["piso"], v["largura"], v["lances"] == cj.TRES_LANCES
    n, _m = me._espelhos({"espelhos": v["espelhos"], "lance_maximo": math.inf}, H, lambda _n, _m: p, 0)  # noqa: SLF001
    ns = _repartir(n, v["primeiro"], v["segundo"] if tres else 0, 3 if tres else 2)
    e = H / n
    # --- as medidas em planta
    b = viga.b / 1000
    fora = larg + 2 * ((longarina.b if longarina.forma != "I" else (longarina.b + longarina.tw) / 2) / 1000)               # de ponta a ponta das mesas de um lance
    y0 = {cj.NO_CENTRO: 0.0, cj.NA_ESQUERDA: -larg / 2, cj.NA_DIREITA: larg / 2}[v["linha"]]
    frente, bocel = me._frente(v) / 1000, v["bocel"]  # noqa: SLF001
    topo_da_viga = -me._piso_do_patamar(v) / 1000                           # do piso do patamar para baixo  # noqa: SLF001
    livre = (topo_da_viga - (viga.h - viga.tf) / 1000, topo_da_viga - viga.tf / 1000)
    ate = p + bocel + FOLGA_NO_TOPO                                        # o lance que sai do patamar tem um degrau no nível dele, para a longarina alcançar a viga
    # --- onde cada lance começa: (origem, rumo), e o patamar que o antecede: (ya, yb, comprimento, a viga de que ele sai)
    giros = [(v["forma"], v["giro"]), *([(v["forma2"], v["giro2"])] if tres else [])]
    partem, patamares, onde = [(pe + y0 * w, d)], [], [float(pe[2])]
    for (forma, giro), k in zip(giros, ns):
        O, d1 = partem[-1]
        w1, L, lado, em_l = np.array([-d1[1], d1[0], 0.0]), (k - 1) * p, 1 if giro == cj.VIRA_A_ESQUERDA else -1, forma == cj.EM_L
        # em L, a chapa que prende o lance de cima cai na viga do lado, entre as costas da frente e do fundo, e com lugar para a solda
        canto = max(0.0, b + SOLDA_NO_CANTO - (fora - larg) / 2 + (longarina.tw + v["t_topo"]) / 1000) if em_l else 0.0
        cabe = fora + 2 * canto
        comprimento = v["patamar"] or max(PATAMAR_MINIMO, 0.01 * math.ceil(100 * cabe - 1e-6))
        if em_l and comprimento < cabe - 1e-6:
            raise ConjuntoInvalido(f"o patamar é mais curto que o lance que sai dele, que pede {math.ceil(100 * cabe - 1e-6)} cm com as ligações")
        if comprimento < larg - 1e-6 and not em_l:
            raise ConjuntoInvalido("o patamar é mais curto que a largura do lance")
        outro = fora + v["entre"]                                          # de eixo a eixo dos lances, no U
        ya, yb = (-fora / 2, fora / 2) if em_l else sorted((-lado * fora / 2, lado * (outro + fora / 2)))
        patamares.append((ya, yb, comprimento, "V1" if not em_l else "VE" if lado > 0 else "VD"))
        d2 = lado * w1 if em_l else -d1
        O2 = O + (L + comprimento - canto - fora / 2) * d1 + (lado * fora / 2 + lado * ate) * w1 if em_l else O + (L - ate) * d1 + lado * outro * w1
        partem.append((O2 + k * e * Z, d2))
        onde.append(onde[-1] + k * e)
    avisos, andou, chega, minhas = [], 0.0, None, set(c.barras.values())
    O, d2 = partem[-1]
    ultimo = (ns[-1] - 1) * p
    if edificio is not None:
        chega = me._apoio(edificio, minhas, O + ultimo * d2 + ns[-1] * e * Z, d2, larg, alcance=ATE_A_VIGA)  # noqa: SLF001
        if chega is None:
            avisos.append(f"nenhuma viga no rumo do {'terceiro' if tres else 'segundo'} lance a até {ATE_A_VIGA:.1f} m do topo: a longarina ficou solta ali.".replace(".", ",", 1))
        else:
            andou = chega.face - larg / 2 * abs(chega.tan)                 # de viés, vale o canto que chega antes
            chega = replace(chega, **{k: ultimo - andou + getattr(chega, k) for k in ("face", "alma", "eixo")})

    def da_viga(ident: str, face: float, sinal: int, piso: float) -> Apoio:
        """`sinal`: para onde, no lance, a viga fica da face dela."""
        return Apoio(ident, face, face + sinal * (viga.b - viga.tw) / 1000, face + sinal * b / 2, piso + topo_da_viga, piso + topo_da_viga - viga.h / 1000,
                     (piso + livre[0], piso + livre[1]))
    lances = []
    for i, ((O, d1), k) in enumerate(zip(partem, ns)):
        L, sai = (k - 1) * p, i > 0
        topo = chega if i == len(ns) - 1 else da_viga(PREFIXOS[i] + "V1", L, 1, onde[i + 1])
        lances.append(Escada(O + andou * d2, d1, np.array([-d1[1], d1[0], 0.0]), k * e, L, k, e, p, [Degrau(j, (j - 1) * p, p, j * e) for j in range(0 if sai else 1, k)], [k],
                             frente, bocel, larg, 0.0, topo, partida=da_viga(PREFIXOS[i - 1] + patamares[i - 1][3], -ate, -1, onde[i]) if sai else None))
        me._completar(lances[-1], _da_reta(v), False)  # noqa: SLF001
        if lances[-1].H > LANCE_ALTO + 1e-6:
            avisos.append(f"um lance tem {lances[-1].H:.2f} m de altura: confira o limite da legislação do local.".replace(".", ",", 1))
    viradas = [Virada(a, z, ya, yb, comp, de, prefixo, float(pe[2] - a.O[2])) for a, z, (ya, yb, comp, de), prefixo in zip(lances, lances[1:], patamares, PREFIXOS)]
    baixos = _cruza_baixo(viradas, topo_da_viga - viga.h / 1000, longarina) if tres else []
    if tres and giros[0][0] == cj.EM_U and giros[0][1] == giros[1][1]:     # o segundo patamar, ou o terceiro lance, passa por cima do pé
        if ns[1] < ns[0] and giros[1][0] == cj.EM_U:
            raise ConjuntoInvalido("com as duas viradas em U para o mesmo lado, o segundo lance precisa de pelo menos tantos espelhos quanto o primeiro: o patamar fica em cima do pé")
        sobra = (ns[0] + ns[1]) * e + topo_da_viga - viga.h / 1000
        if sobra < ALTURA_LIVRE:
            baixos.append((sobra, f"sobram {sobra:.2f} m embaixo do segundo patamar, por onde se chega ao primeiro lance: menos que 2,10 m.".replace(".", ",", 1)))
    avisos += [min(baixos)[1]] if baixos else []                           # só o pior
    if v["apoio"] == cj.NO_EDIFICIO and edificio is not None:
        for g in viradas:
            avisos += _prender(edificio, minhas, g, viga, float(g.primeiro.O[2]) + g.primeiro.H + topo_da_viga, v)
    return ComGiro(viradas, andou, avisos)


def _cruza_baixo(viradas: list[Virada], ate_o_fundo: float, longarina) -> list[tuple[float, str]]:
    """(m, aviso) do pior ponto, quando o segundo patamar ou o terceiro lance passa a menos de 2,10 m do piso do primeiro lance ou do primeiro patamar. A altura é a vertical
    do piso à face de baixo da viga ou da longarina, no ponto mais baixo do cruzamento em planta. `ate_o_fundo`: do piso do patamar ao fundo da viga dele, negativo."""
    from shapely.geometry import Polygon
    (g1, g2), s1, s3 = viradas, viradas[0].primeiro, viradas[1].segundo

    def planta(s: Escada, x0: float, x1: float, y0: float, y1: float) -> Polygon:
        return Polygon([s.ponto(x, y, 0.0)[:2] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])

    def do_patamar(g: Virada) -> tuple[Polygon, float]:
        return planta(g.primeiro, g.frente, g.frente + g.comprimento, g.ya, g.yb), float(g.primeiro.O[2]) + g.primeiro.H
    meia, fundo = sum(s3.mesa), longarina.h / 2000 * math.hypot(1.0, s3.rampa)
    patamar, piso = do_patamar(g2)
    de_cima = [("o segundo patamar", patamar, lambda _x: piso + ate_o_fundo)]
    for (x0, _z0), (x1, _z1) in zip(s3.nos, s3.nos[1:]):                        # reto em cada trecho: o mais baixo está num canto do cruzamento
        de_cima.append(("o terceiro lance", planta(s3, x0, x1, -meia, meia), lambda x: float(s3.O[2]) + s3.eixo(x) - fundo))
    de_baixo = [("o primeiro lance", planta(s1, k.x - s1.bocel, k.x + k.comprimento, -s1.largura / 2, s1.largura / 2), float(s1.O[2]) + k.z) for k in s1.degraus]
    de_baixo.append(("o primeiro patamar", *do_patamar(g1)))
    pior = (ALTURA_LIVRE - 0.0005, "", "")
    for cima, contorno, altura in de_cima:
        for baixo, pisado, z in de_baixo:
            comum = contorno.intersection(pisado)
            if comum.area > 1e-4:
                livre = min(altura(float((np.array(q) - s3.O[:2]) @ s3.d[:2])) for q in comum.exterior.coords) - z
                pior = min(pior, (livre, cima, baixo))
    livre, cima, baixo = pior
    if not cima:
        return []
    texto = f"{cima} atravessa {baixo}: " if livre <= 0.0 else f"sobram {livre:.2f} m entre {cima} e {baixo}, embaixo dele: menos que 2,10 m. ".replace(".", ",", 1)
    return [(livre, texto + ("mude" if livre <= 0.0 else "Mude") + " os espelhos de cada lance ou o lado das viradas.")]


def _repartir(n: int, primeiro: int, segundo: int, quantos: int) -> list[int]:
    """Os espelhos de cada lance. Com dois, meio a meio e o maior embaixo; com três, o do meio não fica menor que o primeiro."""
    if quantos == 2:
        ns = [primeiro or math.ceil(n / 2)]
    else:
        do_meio = segundo or max(math.ceil((n - primeiro) / 2) if primeiro else math.ceil(n / 3), 0)
        ns = [primeiro or math.ceil((n - do_meio) / 2), do_meio]
    ns.append(n - sum(ns))
    if min(ns) < 2:
        pedidos = " e ".join(str(x) for x in (primeiro, segundo) if x)
        raise ConjuntoInvalido(f"cada lance tem pelo menos dois espelhos: a escada tem {n}" + (f" e o painel pede {pedidos} antes do último lance" if pedidos else ""))
    return ns


# --- o patamar preso no edifício ------------------------------------------------------------------------------------
def _prender(edificio, minhas: set, g: Virada, viga, topo: float, v: dict) -> list[str]:
    """Acha, de cada lado do patamar, o pilar ou a viga em que as pontas da V1 e da V2 se prendem (D-4348). O lado em que uma das duas não acha fica com os pilaretes, com
    aviso. `topo`: a cota da face de cima das vigas do patamar."""
    s, avisos, faltam = g.primeiro, [], []
    for lado, y, nome in ((-1, g.ya, "VD"), (1, g.yb, "VE")):
        minimo = SEM_VIGA_DO_LADO if g.saida == nome else 0.0
        achados = []
        for x in (g.frente + viga.b / 2000, g.frente + g.comprimento - viga.b / 2000):
            de = s.ponto(x, y, 0.0)
            achados.append(_no_edificio(edificio, minhas, np.array([de[0], de[1], topo]), lado * s.w, viga, v, minimo))
        if all(isinstance(x, Preso) for x in achados):
            g.presos[lado] = tuple(achados)
        else:
            motivo = next((x for x in achados if isinstance(x, str) and x), f"falta um pilar ou uma viga na altura do patamar, a até {100 * ATE_O_EDIFICIO:.0f} cm da borda e na linha das vigas da frente e de trás")
            faltam.append(f"{'à esquerda' if lado > 0 else 'à direita'}, {motivo}")
    if faltam:
        avisos.append(f"{'segundo patamar' if g.prefixo else 'patamar'} com pilaretes no lugar do apoio no edifício: {'; '.join(faltam)}.")
    return avisos


def _no_edificio(edificio, minhas: set, de, rumo, viga, v: dict, minimo: float) -> Preso | str:
    """O primeiro pilar ou viga que a linha do alto da viga do patamar encontra, da borda dele para fora; o motivo, quando não serve."""
    from shapely.geometry import LineString, Polygon

    from estructo.geometria.pecas_de_aco import prismas
    from estructo.geometria.solidos import solidos_do_pilar
    h, meia = viga.h / 1000, viga.b / 2000 + DO_CHUMBADOR + me.DA_BORDA_NO_PE / 1000
    meio, achados = de - h / 2 * Z, []
    raio = LineString([(de - 0.05 * rumo)[:2], (de + (ATE_O_EDIFICIO + 0.05) * rumo)[:2]])
    inteiro = LineString([(de - 0.05 * rumo)[:2], (de + 10.0 * rumo)[:2]])                      # a espessura do pilar passa do alcance da busca
    q = me._apoio(edificio, minhas, de, rumo, 0.0, vies=math.radians(1.0), alcance=ATE_O_EDIFICIO)  # noqa: SLF001
    if q is not None and 0.0 < q.face <= ATE_O_EDIFICIO:
        dela = next((x.perfil for y in edificio.pavimentos for x in y.vigas if x.id == q.id), "") or next((x.perfil for x in edificio.barras_metalicas if x.id == q.id), "")
        if q.aco:
            na_mesa = q.alma <= q.face + 0.004
            achados.append(Preso(q, NA_VIGA, perfil(dela).tf if na_mesa and perfil(dela).forma != "TR" else perfil(dela).tw, dela))
        else:
            achados.append(Preso(q, NA_VIGA, espessura=2 * (q.eixo - q.face)))
    for pilar in edificio.pilares:
        for x in solidos_do_pilar(edificio, pilar):
            if not x.z0 <= meio[2] <= x.z1:
                continue
            if not Polygon(x.contorno).intersects(raio):
                continue
            corte = Polygon(x.contorno).intersection(inteiro)
            if corte.is_empty or corte.geom_type != "LineString" or corte.length < 1e-3:
                continue
            t = sorted(float((np.array(p) - de[:2]) @ rumo[:2]) for p in corte.coords)
            nome = getattr(x, "perfil", "")
            q = Apoio(pilar.id, t[0], t[0], t[0] + 0.005, x.z1, x.z0, (x.z0, x.z1), bool(nome))
            if nome:
                achado = _no_perfil(prismas(edificio, {pilar.id}, inteiras=True), meio, rumo, viga)
                if achado is None:
                    continue
                q.face, q.alma, parede = achado
                q.eixo = q.alma + 0.005                                     # dentro do contorno dele: o pórtico faz o braço até o eixo do pilar
                achados.append(Preso(q, NO_PILAR_DE_ACO, parede, nome))
            else:
                p = (np.array(x.contorno, float) - de[:2]) @ np.column_stack([rumo[:2], [-rumo[1], rumo[0]]])
                na_face = p[np.abs(p[:, 0] - t[0]) < 0.002]                 # os dois cantos da face, quando ela está no esquadro
                borda = min(-na_face[:, 1].min(), na_face[:, 1].max()) if len(na_face) >= 2 else 0.0
                achados.append(Preso(q, NO_PILAR, borda=float(borda), espessura=t[1] - t[0]))
    for x in edificio.barras_metalicas:
        if x.funcao != bm.PILAR or x.id in minhas or not min(x.inicio[2], x.fim[2]) <= meio[2] <= max(x.inicio[2], x.fim[2]) or math.dist(x.inicio[:2], de[:2]) > 1.5:
            continue
        ao_eixo, achado = np.array(x.inicio, float) - de, _no_perfil(prismas(edificio, {x.id}, inteiras=True), meio, rumo, viga)
        if achado is not None and achado[0] > 0.0 and abs(float(ao_eixo[:2] @ [-rumo[1], rumo[0]])) <= 0.02:           # no pórtico a barra só se liga no eixo dela
            z0, z1 = sorted((float(x.inicio[2]), float(x.fim[2])))
            achados.append(Preso(Apoio(x.id, achado[0], achado[1], float(ao_eixo @ rumo), z1, z0, (z0, z1)), NO_PILAR_DE_ACO, achado[2], x.perfil))
    if not achados:
        return ""
    x = min(achados, key=lambda k: k.q.face)
    menor = max(minimo, PARA_A_CHAPA if x.q.aco else PARA_CHUMBAR)
    if x.q.face < menor - 1e-6:
        return f"a face do edifício está a menos de {100 * menor:.0f} cm da borda"
    if x.q.face > ATE_O_EDIFICIO:
        return ""
    if x.q.aco:
        alto, baixo = _altura_da_chapa(x.q, float(de[2]), viga)
        return x if alto - baixo >= 0.115 else "a viga do edifício não tem alma na altura da viga do patamar"
    if x.onde == NO_PILAR and x.borda < meia:
        return f"a face do pilar é estreita para a chapa, ou está fora do esquadro: ela pede {200 * meia:.0f} cm centrados na viga do patamar"
    if x.onde == NA_VIGA and min(float(de[2]) - 0.03, x.q.topo - DA_BORDA_DE_CIMA) - (float(de[2]) - h + 0.03) < 0.08 - 1e-9:
        return "o alto da viga do edifício está baixo demais para os chumbadores"
    if de[2] - h - 0.02 < x.q.fundo or de[2] > x.q.topo + 1e-6:
        return "a viga do edifício não cobre a altura da viga do patamar"
    return x


def _no_perfil(prismas, meio, rumo, viga) -> tuple[float, float, float] | None:
    """(face, onde a chapa se solda, m; parede dela, mm) no pilar de aço à frente de `meio`. Entre as mesas do I a chapa vai até a alma, e a viga do patamar também entra ali
    quando cabe. Fora do esquadro, ou num tubo redondo, não serve."""
    x = next((y for y in prismas if y.trechos(meio, rumo)), None)
    if x is None or perfil(x.nome).forma not in ("I", "TR") or min(abs(float(x.R[:, k] @ rumo)) for k in (1, 2)) > 0.02:
        return None
    (a, b), p = x.trechos(meio, rumo)[0], perfil(x.nome)
    if p.forma == "TR":
        return a, a, p.tw
    if b - a > 2 * p.tw / 1000:                              # a mesa, com a alma atrás
        return a, a, p.tf
    pontas = min(float((x.origem + x.R[:, 1] * u + x.R[:, 2] * w - meio) @ rumo) for u, w in x.secao)
    return (a if p.h - 2 * p.tf >= viga.b + 40.0 else pontas), a, p.tw


def _altura_da_chapa(q: Apoio, topo: float, viga) -> tuple[float, float]:
    """Cotas do alto e do fundo da chapa do lado da alma da viga do patamar: entre as mesas dela e as da viga do edifício."""
    mesa = (viga.tf + 8.0) / 1000
    return min(q.livre[1] - 0.005, topo - mesa), max(q.livre[0] + 0.005, topo - viga.h / 1000 + mesa)


def _ligar_no_edificio(g: Virada, v: dict, f, viga, k: int, lado: int, y: float, x: Preso, na_frente: bool, topo: float) -> None:
    """A ponta da V1 ou da V2 no edifício: na peça de aço, uma chapa soldada nela e parafusada nas costas do U; no concreto, chapa de topo chumbada."""
    s, q, chave, z0 = g.primeiro, x.q, "V1" if na_frente else "V2", float(g.primeiro.O[2])
    b, h, sentido = viga.b / 1000, viga.h / 1000, 1 if na_frente else -1
    no_eixo = g.frente + (b / 2 if na_frente else g.comprimento - b / 2)
    rumo, topo_ = lado * s.w, topo - z0
    if not q.aco:
        t = v["t_topo"]
        fim = y + lado * (q.face - t / 1000)
        f.cortar(chave, s.ponto(no_eixo, fim, topo_ - h / 2), s.ponto(no_eixo, fim + lado * me.ALEM, topo_ - h / 2), rumo)
        alto, baixo = min(q.topo - z0, topo_ + 0.02), topo_ - h - 0.02
        de_cima = min(alto - 0.05, q.topo - z0 - DA_BORDA_DE_CIMA) if x.onde == NA_VIGA else alto - 0.05
        meia = 1000 * (b / 2 + DO_CHUMBADOR) + me.DA_BORDA_NO_PE
        f.chapa(f"CE{k}", s.ponto(no_eixo, fim + lado * t / 2000, baixo), s.d, Z, [(-meia, 0.0), (meia, 0.0), (meia, 1000 * (alto - baixo)), (-meia, 1000 * (alto - baixo))], t, v["aco"])
        f.soldar(f"SE{k}", chave, [f"CE{k}"], {"perna": 0.0, "lados": ps.CONTORNO})
        me._chumbar(f, f"CC{k}", [s.ponto(no_eixo + i * (b / 2 + DO_CHUMBADOR), fim, z) for z in (baixo + 0.05, de_cima) for i in (-1, 1)], rumo, v)  # noqa: SLF001
        return
    fim = y + lado * (q.face - FOLGA_NO_TOPO)
    f.cortar(chave, s.ponto(no_eixo, fim, topo_ - h / 2), s.ponto(no_eixo, fim + lado * me.ALEM, topo_ - h / 2), rumo)
    alto, baixo = (z - z0 for z in _altura_da_chapa(q, topo, viga))
    costas, t, borda = g.frente + (b if na_frente else g.comprimento - b), v["t_topo"], me.BORDA_NO_TOPO
    furo = fim - lado * borda
    comp = 1000 * (abs(y + lado * q.alma - furo) + borda)
    n = 2 if alto - baixo < 0.20 else 3
    f.chapa(f"CE{k}", s.ponto(costas + sentido * t / 2000, y + lado * q.alma, baixo), rumo, Z, [(-comp, 0.0), (0.0, 0.0), (0.0, 1000 * (alto - baixo)), (-comp, 1000 * (alto - baixo))], t, v["aco"])
    f.soldar(f"SE{k}", q.id, [f"CE{k}"], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
    f.parafusar(f"PE{k}", [s.ponto(costas, furo, baixo + borda + (alto - baixo - 2 * borda) * j / (n - 1)) for j in range(n)], -sentido * s.d, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})


# --- as peças -------------------------------------------------------------------------------------------------------
def escada_com_giro(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    g, reta, saida = resolver(c, v, edificio), _da_reta(v), _Barras()
    saida.feito, saida.resumo, saida.avisos = Feito(), g.resumo, list(g.avisos)
    de_aco = [g.lances[-1].apoio, *(x.q for y in g.viradas for par in y.presos.values() for x in par)]
    saida.feito.de_fora = {q.id for q in de_aco if q is not None and q.aco}
    try:
        for x in g.viradas:
            _juntar(saida, _separado(_patamar, x, v), x.prefixo)
        for k, s in enumerate(g.lances, 1):
            _juntar(saida, _separado(me._montar, s, reta), f"{k}.")  # noqa: SLF001
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    saida.resumo += me.texto_do_concreto(saida.feito.chapas.values())
    saida.avisos = [x for x in saida.avisos if not x.startswith("nenhuma viga no topo")]
    return saida


def _separado(monta, geometria, v: dict) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    saida = _Barras()
    saida.feito = Feito()
    monta(geometria, v, saida)
    return saida


def _juntar(saida: _Barras, lance: _Barras, prefixo: str) -> None:
    de, para = lance.feito, saida.feito
    meus = {*lance, *de.objetos()}

    def nome(k: str) -> str:
        return prefixo + k if k in meus else k
    for k, b in lance.items():
        saida[nome(k)] = b
    for campo in ("chapas", "parafusos", "soldas"):
        for k, x in getattr(de, campo).items():
            if campo == "soldas":
                x.principal, x.secundarias = nome(x.principal), [nome(i) for i in x.secundarias]
            getattr(para, campo)[nome(k)] = x
    for campo in ("cortes", "desvios"):
        getattr(para, campo).extend((nome(k), *resto) for k, *resto in getattr(de, campo))
    saida.avisos += [x for x in lance.avisos if x not in saida.avisos]


def pe_do_pilarete(v: dict) -> tuple[float, float]:
    """mm: (lado da placa, do centro ao chumbador)."""
    a = perfil(v["pilarete"]).h / 2 + ATE_O_CHUMBADOR
    lado = me._acima(2 * (a + DA_BORDA), 10.0)  # noqa: SLF001
    return lado, lado / 2 - DA_BORDA


def recuo_do_pilarete(viga, poste) -> float:
    """Da borda do patamar ao eixo do pilarete, na unidade dos perfis: as duas paredes de fora do tubo ficam embaixo das almas das duas vigas do canto."""
    return viga.b - viga.tw / 2 + (poste.h - poste.tw) / 2


def _patamar(g: Virada, v: dict, saida: _Barras) -> None:
    s, f, viga, trav, poste = g.primeiro, saida.feito, perfil(v["viga"]), perfil(v["travessa"]), perfil(v["pilarete"])
    if trav.forma == "L":
        raise ConjuntoInvalido("Travessas do patamar: use um perfil U, I ou tubo")
    if poste.forma != "TR" or abs(poste.h - poste.b) > 0.1:
        raise ConjuntoInvalido("Pilaretes: use um tubo quadrado")
    if trav.h > viga.h - 2 * viga.tf:
        raise ConjuntoInvalido("as travessas do patamar são mais altas que as vigas dele")
    b, h, piso, espessura = viga.b / 1000, viga.h / 1000, s.H, me._piso_do_patamar(v) / 1000  # noqa: SLF001
    cima = piso - espessura
    z, x1, x2 = cima - h / 2, g.frente + b / 2, g.frente + g.comprimento - b / 2
    # a V1 e a V2 seguem até o edifício do lado em que se prendem nele, e a viga daquele lado recua
    ya1, ya2 = (g.ya - (g.presos[-1][k].q.eixo if -1 in g.presos else 0.0) for k in (0, 1))
    yb1, yb2 = (g.yb + (g.presos[1][k].q.eixo if 1 in g.presos else 0.0) for k in (0, 1))
    y0, y1 = g.ya + g.recuo(-1) + b / 2, g.yb - g.recuo(1) - b / 2
    pontas = {"V1": ((x1, ya1), (x1, yb1)), "V2": ((x2, yb2), (x2, ya2)), "VE": ((x1, y1), (x2, y1)), "VD": ((x2, y0), (x1, y0))}
    soltas = {"V1": (-1 in g.presos, 1 in g.presos), "V2": (1 in g.presos, -1 in g.presos)}
    # --- o piso e a carga dele
    grade = v["degrau"] == cj.DE_GRADE
    me._tira(f, "PT", s, g.frente, g.frente + g.comprimento, g.ya, g.yb, piso, 1000 * espessura, v["aco"], v["grade"] if grade else "")  # noqa: SLF001
    dg.com_relevo(f.chapas["PT"], v)
    n = cj._partes(y1 - y0, v["vao_piso"])  # noqa: SLF001
    ys = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    limites = [g.ya, *((p + q) / 2 for p, q in zip(ys, ys[1:])), g.yb]
    fixa = me.peso([f.chapas["PT"]]) / (g.comprimento * (g.yb - g.ya)) + v["permanente"]
    faixas = [(p, q) for p, q in zip(limites, limites[1:])]
    carga = [{"carga_permanente": round(fixa * (q - p) * g.comprimento / (x2 - x1), 6),            # a barra vai de eixo a eixo e leva o que passa deles
              "carga_variavel": round(v["variavel"] * (q - p) * g.comprimento / (x2 - x1), 6)} for p, q in faixas]
    # --- as vigas, de costas para dentro
    for chave, (de, ate) in pontas.items():
        saida.por(chave, s.ponto(*de, z), s.ponto(*ate, z), v["viga"], bm.TRAVESSA_DE_ESCADA, soltas.get(chave, (False, False)),
                  **(carga[-1] if chave == "VE" else carga[0] if chave == "VD" else {}))
        if chave not in saida:
            raise ConjuntoInvalido("o patamar é curto demais")
    lados = ((0, g.frente + b, 1), (1, g.frente + g.comprimento - b, -1))                         # (ponta, a face das costas da V1 e da V2, para onde fica a peça)
    chaves = []
    for k, y in enumerate(ys[1:-1], 1):
        chave = f"T{k}"
        desce = cima - trav.h / 2000 - z
        saida.por(chave, s.ponto(x1, y, z), s.ponto(x2, y, z), v["travessa"], bm.TRAVESSA_DE_ESCADA, (False, False), **carga[k])
        f.desvios += [(chave, 0, tuple(desce * Z)), (chave, 1, tuple(desce * Z))]
        chaves.append((chave, y, cima - trav.h / 2000))
    for chave, y, alto in (("VE", y1, z), ("VD", y0, z), *chaves):
        for _ponta, x, para in lados:
            f.cortar(chave, s.ponto(x, y, alto), s.ponto(x - para * (b + 0.05), y, alto), -para * s.d)
    for nome, quem in (("SV1", "V1"), ("SV2", "V2")):
        f.soldar(nome, quem, ["VE", "VD", *(k for k, _y, _a in chaves)], {"perna": 0.0, "lados": ps.CONTORNO})
    f.soldar("SPT", "PT", [*VIGAS, *(k for k, _y, _a in chaves)], {"perna": 0.0, "lados": ps.DOIS_LADOS})
    # --- os pilaretes
    t, graute, tampa = v["t_pe"] / 1000, v["graute"] / 1000, v["t_topo"] / 1000
    recuo, meio = FILETE / 1000, poste.h / 2000
    lado_da_tampa = 2 * (meio + recuo)
    ate = recuo_do_pilarete(viga, poste) / 1000
    for lado, y, ks in ((-1, g.ya, (1, 3)), (1, g.yb, (2, 4))):
        for k, na_frente, x in zip(ks, (True, False), g.presos.get(lado, ())):
            _ligar_no_edificio(g, v, f, viga, k, lado, y, x, na_frente, float(s.O[2]) + cima)
    if len(g.presos) < 2 and min(g.comprimento, g.yb - g.ya) < 2 * ate + lado_da_tampa + 0.05 or len(g.presos) < 2 and (ate < meio + recuo or z - h / 2 - tampa - t - graute - g.chao < 0.10):
        raise ConjuntoInvalido("não cabe pilarete embaixo do patamar: suba o patamar ou troque o pilarete")
    chumbado, (placa, a) = v["pe"] != cj.SEM_CHAPA, pe_do_pilarete(v)
    quatro = [(i, j) for i in (-1, 1) for j in (-1, 1)]
    for k, (na_frente, y, para) in enumerate(((True, g.ya, 1), (True, g.yb, -1), (False, g.ya, 1), (False, g.yb, -1)), 1):
        if -para in g.presos:
            continue
        x = g.frente + (ate if na_frente else g.comprimento - ate)
        y, chave, embaixo = y + para * ate, f"P{k}", z - h / 2 - tampa
        saida.por(chave, s.ponto(x, y, g.chao), s.ponto(x, y, z), v["pilarete"], bm.PILAR, (False, False), s.d)
        f.cortar(chave, s.ponto(x, y, embaixo), s.ponto(x, y, z + 0.05), Z)
        lt = 1000 * lado_da_tampa
        f.chapa(f"TP{k}", s.ponto(x, y, embaixo + tampa / 2), s.d, s.w, _quadrado(lt), v["t_topo"], v["aco"])
        f.soldar(f"ST{k}", chave, [f"TP{k}"], {"perna": PERNA_DA_TAMPA, "lados": ps.CONTORNO})
        f.soldar(f"SA{k}", "V1" if na_frente else "V2", [f"TP{k}"], {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        f.soldar(f"SL{k}", "VD" if para > 0 else "VE", [f"TP{k}"], {"perna": PERNA_DA_TAMPA, "lados": ps.CONTORNO}, ps.OBRA)       # a tampa pega as duas vigas do canto
        if not chumbado:
            continue
        pe = g.chao + t + graute
        f.cortar(chave, s.ponto(x, y, pe), s.ponto(x, y, g.chao - 0.05), -Z)
        centro = s.ponto(x, y, pe - t / 2)
        f.chapa(f"PB{k}", centro, s.d, s.w, _quadrado(placa), v["t_pe"], v["aco"])
        f.soldar(f"SB{k}", chave, [f"PB{k}"], {"perna": 0.0, "lados": ps.CONTORNO})
        me._chumbar(f, f"CB{k}", [centro + (i * a * s.d + j * a * s.w) / 1000 + t / 2 * Z for i, j in quatro], -Z, v, v["graute"])  # noqa: SLF001


def _quadrado(lado: float) -> list:
    m = lado / 2
    return [(-m, -m), (m, -m), (m, m), (-m, m)]


# --- para as contas -------------------------------------------------------------------------------------------------
def lances(c, edificio) -> list[Lance]:
    """Os lances como escadas retas, com as peças deles nas chaves de lá. As vigas do patamar vêm com o id da barra."""
    v = cj.conferir(cj.ESCADA_LU, c.parametros)
    reta = _da_reta(v)
    try:
        g = resolver(c, v, edificio)
        resolvidas = g.lances
        for s in resolvidas:
            for q in (s.apoio, s.partida):
                if q is not None:
                    q.id = c.barras.get(q.id, q.id)
    except ConjuntoInvalido:
        resolvidas = [None] * (3 if v["lances"] == cj.TRES_LANCES else 2)
    saida = []
    for k, s in enumerate(resolvidas, 1):
        prefixo = f"{k}."
        barras, criadas = ({x[2:]: i for x, i in de.items() if x.startswith(prefixo)} for de in (c.barras, c.criadas))
        saida.append(Lance(f"{c.nome} lance {k}", cj.ESCADA, c.pontos, c.u, c.normal, [], reta, barras, c.revisao, f"{c.id}|{k}", criadas=criadas, resolvida=s, dona=c.id))
    return saida


def piso_sobre_as_vigas(conjuntos) -> dict[str, float]:
    """id da viga do patamar → m de piso em cima dela: o guarda-corpo vai por cima dele."""
    saida = {}
    for c in conjuntos or ():
        if c.tipo == cj.ESCADA_LU:
            espessura = me._piso_do_patamar(cj.conferir(cj.ESCADA_LU, c.parametros)) / 1000  # noqa: SLF001
            saida.update({c.barras[x + k]: espessura for x in PREFIXOS for k in VIGAS if x + k in c.barras})
    return saida


def lado_do_piso(conjuntos, barras) -> dict[str, int]:
    """id da viga do patamar → de que lado dela, de uma ponta à outra, está o piso: 1 à esquerda, −1 à direita. Pelo lugar das quatro vigas, porque
    no espelho a barra mantém as pontas e o lado se inverte (D-4243)."""
    por_id, saida = {b.id: b for b in barras}, {}
    for c in conjuntos or ():
        for x in PREFIXOS if c.tipo == cj.ESCADA_LU else ():
            vigas = [por_id[c.barras[x + k]] for k in VIGAS if c.barras.get(x + k) in por_id]
            meios = {b.id: (np.array(b.inicio[:2], float) + np.array(b.fim[:2], float)) / 2 for b in vigas}
            for b in vigas:
                (dx, dy), (px, py) = np.subtract(b.fim, b.inicio)[:2], np.mean(list(meios.values()), axis=0) - meios[b.id]
                saida[b.id] = 1 if dx * py - dy * px > 0.0 else -1
    return saida


# o pilarete de cada canto, embaixo das duas vigas que se encontram nele: (viga do lado, ponta) → pilarete
CANTOS = {("VD", 1): "P1", ("VE", 0): "P2", ("VD", 0): "P3", ("VE", 1): "P4"}


def vigas_do_patamar(edificio) -> tuple[set[str], set[str]]:
    """Os ids das quatro vigas e os das travessas dos patamares, soldadas nelas."""
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.ESCADA_LU]
    return ({c.barras[x + k] for c in macros for x in PREFIXOS for k in VIGAS if x + k in c.barras},
            {i for c in macros for k, i in c.barras.items() if k.removeprefix(PREFIXOS[1])[0] == "T"})


def presas_no_edificio(edificio) -> set[str]:
    """Os ids das vigas de patamar com uma ponta no edifício: a ligação dali não segura o giro em torno do eixo delas (D-4348)."""
    return {c.barras[x + k] for c in edificio.conjuntos_metalicos if c.tipo == cj.ESCADA_LU for x in PREFIXOS for k in ("V1", "V2")
            if x + k in c.barras and any(x + f"CE{j}" in c.criadas for j in ((1, 2) if k == "V1" else (3, 4)))}


def no_patamar(edificio) -> dict[tuple[str, int], tuple[str, bool]]:
    """(id da barra, ponta 0 ou 1) → (id da viga do patamar em que ela se apoia, se é num canto do quadro), nas escadas em L ou em U: as linhas não se
    tocam (D-4340). Também a viga do edifício lançada como barra em que a do patamar se prende."""
    saida, soldas = {}, {x.id: x.principal for x in edificio.soldas_metalicas}
    deitadas = {x.id for x in edificio.barras_metalicas if x.funcao != bm.PILAR}
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.ESCADA_LU:
            continue
        # D-4348: a ponta presa numa viga lançada como barra, que tem o eixo noutra cota
        for x in PREFIXOS:
            for k, (viga, ponta) in enumerate((("V1", 0), ("V1", 1), ("V2", 1), ("V2", 0)), 1):
                apoio = soldas.get(c.criadas.get(x + f"SE{k}"))
                if apoio in deitadas and apoio not in c.barras.values() and x + viga in c.barras:
                    saida[(c.barras[x + viga], ponta)] = (apoio, False)
        v = cj.conferir(cj.ESCADA_LU, c.parametros)
        for n, (x, forma, giro) in enumerate(zip(PREFIXOS, (v["forma"], v["forma2"]), (v["giro"], v["giro2"])), 1):
            de = "V1" if forma == cj.EM_U else "VE" if giro == cj.VIRA_A_ESQUERDA else "VD"
            # as vigas dos lados primeiro: a longarina que cai na ponta de uma delas segue para onde ela chega
            onde = {("VE", 0): "V1", ("VE", 1): "V2", ("VD", 0): "V2", ("VD", 1): "V1", ("P1", 1): "V1", ("P2", 1): "V1", ("P3", 1): "V2", ("P4", 1): "V2"}
            for k in c.barras:
                if k.startswith(x + "T"):
                    onde.update({(k[len(x):], 0): "V1", (k[len(x):], 1): "V2"})
            onde = {(x + k, ponta): (x + q, x + CANTOS[k, ponta] in c.barras if (k, ponta) in CANTOS else k in CANTOS.values()) for (k, ponta), q in onde.items()}
            onde.update({(f"{n + sai}.L{letra}1", 0 if sai else 1): (x + (de if sai else "V1"), False) for sai in (0, 1) for letra in "ED"})
            saida.update({(c.barras[k], ponta): (c.barras[q], canto) for (k, ponta), (q, canto) in onde.items() if k in c.barras and q in c.barras})
    return saida
