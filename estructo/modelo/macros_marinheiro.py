"""Macro da escada marinheiro (AS.10, D-3710 a D-3713): montantes, degraus, gaiola e fixação na parede ou nos perfis atrás dela. Sem Qt.

A linha da macro sobe na face da parede ou do perfil, do piso de baixo ao de cima. As barras têm a função «Escada marinheiro» e ficam fora do
pórtico, como o guarda-corpo: o peso chega aos perfis em `cargas.guarda_corpos` e a escada se verifica num modelo próprio, em
`aco.marinheiro`. Os arcos e as barras da gaiola são barra chata: a curvada é a chapa do contorno visto de cima, com a altura da barra de
espessura. Medidas mínimas e máximas da NR-12, Anexo III, item 13. Contas em metros; as chapas, em milímetros.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import Z, _acima, _chumbar
from estructo.modelo.perfis_metalicos import perfil

LANCE_MAXIMO = 10.0                      # m, da escada de um lance (NR-12, Anexo III, 13)
SEM_GAIOLA_ATE = 3.50                    # m
PASSO = (0.25, 0.30)                     # m, entre degraus
DIAMETRO_DO_DEGRAU = (25.0, 38.0)        # mm
PASSA_DO_PISO = 1.10                     # m, dos montantes acima do piso de cima
NA_PRUMADA = 0.10                        # m: o quanto o pé e o topo podem sair da mesma prumada
ALCANCE = 0.60                           # m, da linha marcada ao perfil em que a escada se prende
PRIMEIRA = 0.50                          # m do piso à fixação de baixo
ABAIXO_DO_PISO = 0.25                    # m, da fixação mais alta ao piso de cima
NO_MONTANTE = 0.005                      # m: o arco começa a isto da face de trás do montante
MEIAS = 25                               # segmentos da meia volta da gaiola; ímpar, para a barra do fundo cair no meio de um
NA_FACE = 0.05                           # m do eixo do pilar a cada ponto em que a travessa soldada na face dele conta presa
JUNTAS = 0.30                            # m: fixações mais próximas que isto viram uma só


@dataclass(frozen=True)
class Fixacao:
    """Onde os dois montantes se prendem numa altura."""
    z: float                             # m do pé
    face: float                          # m da linha marcada, para o lado de quem sobe: onde a placa ou a travessa encosta
    id: str = ""                         # o perfil que segura; vazio, a parede
    travessa: bool = False               # vai de montante a montante, porque o pilar é mais estreito que a escada
    parafusos: float = 0.0               # mm: metade da distância entre os dois; zero, soldada no perfil
    placa: float = 0.0                   # mm: altura da placa do braço no perfil
    eixo: float = 0.0                    # m: y do eixo do pilar em que a travessa se prende
    mesas: tuple[float, float] | None = None     # m, desse eixo às faces de dentro e de fora das mesas do I, que ficam de topo para a travessa


@dataclass
class Marinheiro:
    """A geometria resolvida: y para a direita de quem sobe, x da face para quem sobe, z do pé."""
    O: np.ndarray
    n: np.ndarray
    w: np.ndarray
    H: float
    topo: float                          # m do pé ao alto dos montantes
    e: float                             # entre degraus
    degraus: int
    x: float                             # do eixo dos montantes e dos degraus
    y: float                             # do meio da escada ao eixo do montante
    fixacoes: list[Fixacao]
    arcos: list[float] = field(default_factory=list)             # z do meio de cada um
    linha: list[tuple[float, float]] = field(default_factory=list)               # (x, y) do meio da barra do arco
    barras: list[tuple[float, float, float]] = field(default_factory=list)       # (x, y, ângulo da normal para fora) das barras verticais
    avisos: list[str] = field(default_factory=list)

    def ponto(self, x: float, y: float, z: float) -> np.ndarray:
        return self.O + x * self.n + y * self.w + z * Z

    @property
    def resumo(self) -> str:
        from estructo.unidades import formatar_numero as fn
        return (f"{self.degraus} degraus a cada {fn(100 * self.e, 1)} cm, {len(self.fixacoes)} alturas de fixação"
                + (f", gaiola com {len(self.arcos)} arcos" if self.arcos else ", sem gaiola") + ".")


def _pontos(c, v: dict) -> tuple[np.ndarray, np.ndarray, float]:
    """(pé, rumo para quem sobe, altura). Na planta, o segundo ponto diz o lado de quem sobe."""
    a, b = sorted((np.array(p, float) for p in c.pontos), key=lambda p: p[2]) if abs(c.pontos[0][2] - c.pontos[1][2]) > 0.01 else map(np.array, c.pontos)
    plano = (b - a) * (1.0, 1.0, 0.0)
    longe, H = float(np.linalg.norm(plano)), float(b[2] - a[2])
    if H < 0.01:
        if longe < 0.01:
            raise ConjuntoInvalido("os pontos coincidem")
        return np.asarray(a, float), plano / longe, v["altura"]
    if longe > NA_PRUMADA:
        raise ConjuntoInvalido("a escada marinheiro sobe na vertical: marque o pé e o topo na mesma prumada")
    u, frente = (np.array([*x[:2], 0.0], float) for x in (c.u, c.normal))
    n = {cj.A_DIREITA: u, cj.A_ESQUERDA: -u, cj.NA_FRENTE: frente, cj.ATRAS: -frente}[v["lado"]]
    if np.linalg.norm(n) < 0.01:
        raise ConjuntoInvalido("nesta vista, escolha outro lado para quem sobe")
    return np.array([*b[:2], a[2]]), n / np.linalg.norm(n), v["altura"] if v["subida"] == cj.PELA_ALTURA else H


def perna_do_degrau(degrau, poste) -> float | None:
    """mm: a que conta inteira ou, no tubo redondo, a maior que cabe na parte plana do montante; None, nem a mínima da NBR 8800 cabe."""
    from estructo.aco.ligacoes import perna_minima
    from estructo.aco.no_de_tubos import perna_no_tubo
    perna = perna_no_tubo(poste.tw, degrau.tw)
    if degrau.forma == "TR":
        return perna
    cabe = math.floor((poste.h - 4 * poste.tw - degrau.h) / 2 + 1e-6)
    return min(perna, float(cabe)) if cabe >= perna_minima(min(degrau.tw, poste.tw)) else None


def resolver(c, v: dict, edificio=None) -> Marinheiro:
    O, n, H = _pontos(c, v)
    poste, degrau = perfil(v["montante"]), perfil(v["degrau"])
    if poste.forma != "TR":
        raise ConjuntoInvalido("Montantes: use um tubo quadrado ou retangular")
    if degrau.forma not in ("TC", "TR"):
        raise ConjuntoInvalido("Degraus: use um tubo")
    # o filete em volta do tubo redondo cabe na parte plana da face, com raio de fora de 2t em cada canto do montante (D-3712)
    if degrau.forma == "TC" and perna_do_degrau(degrau, poste) is None:
        raise ConjuntoInvalido("a solda do degrau não cabe na parte plana do montante: use um tubo mais fino no degrau ou um montante mais fundo")
    if H > LANCE_MAXIMO + 1e-6:
        raise ConjuntoInvalido(f"um lance de escada marinheiro vai até {LANCE_MAXIMO:.0f} m (NR-12, Anexo III): divida a altura com uma plataforma")
    if H < 1.0:
        raise ConjuntoInvalido("a escada marinheiro vence pelo menos 1 m")
    quantos = cj._partes(H, v["passo"])  # noqa: SLF001
    s = Marinheiro(O, n, np.array([-n[1], n[0], 0.0]), H, H + v["passa"], H / quantos, quantos, 0.0, v["largura"] / 2 + poste.b / 2000, [])
    if s.e < PASSO[0] - 5e-4:
        s.avisos.append(f"os degraus ficaram a {100 * s.e:.1f} cm; a NR-12 pede de 25 a 30.".replace(".", ",", 1))
    if v["passa"] < PASSA_DO_PISO - 1e-6:
        s.avisos.append("a NR-12 pede montantes de 1,10 a 1,20 m acima do piso de cima.")
    if not DIAMETRO_DO_DEGRAU[0] - 0.1 <= degrau.h <= DIAMETRO_DO_DEGRAU[1] + 0.1:
        s.avisos.append("a NR-12 pede degraus de 25 a 38 mm.")
    # à parede ficam a folga pedida e meio degrau, ou o montante, se for mais fundo
    recuo = max(v["afastamento"] + degrau.h / 2000, poste.h / 2000 + bm.COMPRIMENTO_MINIMO + 0.02)
    if v["fixacao"] == cj.NA_PAREDE:
        s.x = recuo
        s.fixacoes = [Fixacao(z, 0.0) for z in _alturas(H, v["vao_fixacao"])]
    else:
        _nos_perfis(s, c, v, edificio, recuo, poste)
    if v["gaiola"] == cj.COM_GAIOLA or v["gaiola"] == cj.AUTOMATICO and H > SEM_GAIOLA_ATE + 1e-6:
        _gaiola(s, v, poste, degrau)
    return s


def _alturas(H: float, vao: float) -> list[float]:
    de, ate = min(PRIMEIRA, H / 4), H - min(ABAIXO_DO_PISO, H / 4)
    k = cj._partes(ate - de, vao)  # noqa: SLF001
    return [de + (ate - de) * i / k for i in range(k + 1)]


def _gaiola(s: Marinheiro, v: dict, poste, degrau) -> None:
    """O arco sai da face de fora dos montantes, abre até a largura da gaiola e fecha em meia volta."""
    t, tb, D = v["t_arco"] / 1000, v["t_vertical"] / 1000, v["diametro_gaiola"]
    h = v["h_arco"] / 1000
    fora, frente = s.y + poste.b / 2000 + t / 2, s.x + poste.h / 2000
    raio, meio = D / 2 + tb + t / 2, s.x + degrau.h / 2000 + D / 2
    if fora > raio + 0.05:
        raise ConjuntoInvalido("a gaiola é mais estreita que a escada: aumente o diâmetro dela ou diminua a largura livre")
    volta = [(meio + raio * math.cos(a), raio * math.sin(a)) for a in np.linspace(math.pi / 2, -math.pi / 2, MEIAS + 1)]
    s.linha = [(s.x - poste.h / 2000 + NO_MONTANTE, fora), (frente, fora), *volta, (frente, -fora), (s.x - poste.h / 2000 + NO_MONTANTE, -fora)]
    de, ate = v["inicio_gaiola"] + h / 2, s.topo - h / 2
    if ate - de < 0.30:
        raise ConjuntoInvalido("a gaiola começa acima do fim da escada: baixe o começo dela")
    k = cj._partes(ate - de, v["vao_arcos"])  # noqa: SLF001
    s.arcos = [de + (ate - de) * i / k for i in range(k + 1)]
    # as barras repartem o desenvolvimento de um montante ao outro; o número ímpar deixa uma no fundo
    livre = s.linha[1:-1]
    cumul = [0.0, *np.cumsum([math.dist(a, b) for a, b in zip(livre, livre[1:])])]
    k = cj._partes(cumul[-1], v["vao_barras"])  # noqa: SLF001
    k += k % 2
    for i in range(1, k):
        q = cumul[-1] * i / k
        j = next(j for j in range(len(livre) - 1) if q <= cumul[j + 1] + 1e-9)
        a, b = np.array(livre[j]), np.array(livre[j + 1])
        d = (b - a) / math.dist(a, b)
        p = a + (q - cumul[j]) * d
        # na meia volta a normal segue o raio e a barra encosta na corda; nos lados, perpendicular a eles
        s.barras.append((float(p[0]), float(p[1]), math.atan2(d[0], -d[1])))


# --- os perfis que seguram --------------------------------------------------------------------------------------------
def _perto(edificio, s: Marinheiro, minhas: set) -> list:
    """Os prismas das vigas, dos pilares e das barras que passam perto da escada, sem os das outras macros de escada."""
    from estructo.geometria.pecas_de_aco import prismas
    p, alcance = tuple(map(float, s.O[:2])), ALCANCE + s.y + 0.5

    def longe(a, b) -> float:
        dx, dy, px, py = b[0] - a[0], b[1] - a[1], p[0] - a[0], p[1] - a[1]
        L2 = dx * dx + dy * dy
        t = min(max((px * dx + py * dy) / L2, 0.0), 1.0) if L2 > 1e-12 else 0.0
        return math.hypot(px - t * dx, py - t * dy)
    ids = {b.id for b in edificio.barras_metalicas if b.id not in minhas and b.funcao not in bm.DA_ESCADA and longe(b.inicio, b.fim) < alcance}
    ids |= {q.id for q in edificio.pilares if math.dist((q.x, q.y), p) < alcance + 0.5}
    ids |= {q.id for pav in edificio.pavimentos for q in pav.vigas if q.perfil and any(longe(a, b) < alcance for a, b in zip(q.pontos, q.pontos[1:]))}
    return prismas(edificio, ids, inteiras=True) if ids else []


def _nos_perfis(s: Marinheiro, c, v: dict, edificio, recuo: float, poste) -> None:
    """As vigas e longarinas que passam atrás dos dois montantes seguram a escada; onde elas faltam, o pilar atrás do meio dela, com uma travessa.
    A escada encosta no perfil que mais avança, com a linha marcada no eixo ou na face dele."""
    achados = _perto(edificio, s, set(c.barras.values())) if edificio is not None else []
    vigas, pilares = [], []
    for q in achados:
        rumo, L = q.R[:, 0], q.s1 - q.s0
        z = float(q.origem[2] - s.O[2])

        def batida(y, z, q=q):
            """x da face do perfil que olha para a escada."""
            ts = q.trechos(s.ponto(ALCANCE, y, z), -s.n)
            return ALCANCE - ts[0][0] if ts and 0.0 <= ts[0][0] <= 2 * ALCANCE else None
        frente = max(float(a * (q.R[:, 1] @ s.n) + b * (q.R[:, 2] @ s.n)) for a, b in q.secao) + float((q.origem - s.O) @ s.n)
        if abs(float(rumo @ s.w)) > 0.9998 and 0.10 < z < s.H + 0.02:
            xs = [batida(y, z) for y in (s.y, -s.y)]
            if None not in xs and abs(xs[0] - xs[1]) < 1e-3:
                vigas.append((z, xs[0], frente, q))
        elif abs(rumo[2]) > 0.9998 and (x := batida(0.0, min(max(s.H / 2, q.origem[2] + q.s0 - s.O[2] + L / 2 - s.H / 2), s.H))) is not None:
            z0, z1 = sorted(float((q.origem + t * rumo)[2] - s.O[2]) for t in (q.s0, q.s1))
            pilares.append((z0, z1, x, frente, q))
    if not vigas and not pilares:
        raise ConjuntoInvalido("nenhum perfil atrás da escada: marque a linha na face de um pilar, de uma viga ou das longarinas, ou fixe na parede")
    avanca = max(x[-2] for x in (*vigas, *pilares))
    s.x = avanca + recuo + (_do_perfil(v["travessa"]).b / 1000 if not vigas else 0.0)
    escolhidas = []
    for z, x, _f, q in sorted(vigas, key=lambda a: a[0]):                         # as longarinas dobradas em pares ficam com uma fixação só
        if not escolhidas or z - escolhidas[-1].z > JUNTAS:
            escolhidas.append(Fixacao(z, x, q.id, False, *_na_viga(q, v)))
    vao = v["vao_fixacao"]
    marcos = [f.z for f in escolhidas]
    for de, ate in zip([None, *marcos], [*marcos, None]):
        novas = _alturas(s.H, vao) if de is None and ate is None else \
            [z for z in _alturas(s.H, vao) if z < ate - vao / 2] if de is None and ate > PRIMEIRA + vao / 2 else \
            [z for z in _alturas(s.H, vao) if z > de + vao / 2] if ate is None and s.H - de > ABAIXO_DO_PISO + vao / 2 else \
            [de + (ate - de) * i / k for k in [cj._partes(ate - de, vao)] for i in range(1, k)] if de is not None and ate is not None else []  # noqa: SLF001
        for z in novas:
            for z0, z1, x, frente, q in pilares:
                if z0 + 0.06 <= z <= z1 - 0.06:
                    mesas = _mesas_de_topo(q, s.n)
                    escolhidas.append(Fixacao(z, frente, q.id, True, _no_pilar(q, v, frente - x, mesas is not None), 0.0, float((q.origem - s.O) @ s.w), mesas))
                    break
    s.fixacoes = sorted(escolhidas, key=lambda f: f.z)
    zs = [0.0, *(f.z for f in s.fixacoes)]
    maior = max([b - a for a, b in zip(zs, zs[1:])] + [s.H - zs[-1]])
    if maior > vao + PRIMEIRA:
        s.avisos.append(f"há {maior:.2f} m sem perfil para prender a escada.".replace(".", ",", 1))


def _do_perfil(nome: str):
    p = perfil(nome)
    if p.forma not in ("U", "Ue"):
        raise ConjuntoInvalido("Travessa no pilar: use um perfil U")
    return p


def _na_viga(q, v: dict) -> tuple[float, float]:
    """mm: (do meio da placa a cada parafuso, um de cada lado do braço; altura da placa). Zeros quando ela não cabe ou não há como apertar."""
    from estructo.aco.fabricacao import PARAFUSOS
    p, braco = perfil(q.nome), perfil(v["braco"])
    if v["prender"] != cj.PARAFUSADO or p.forma not in ("I", "U", "Ue"):
        return 0.0, 0.0
    if abs(float(q.R[2, 2])) > 0.9:                          # a alma de pé, de frente para a escada
        livre = p.h - 2 * p.tf - (0.0 if p.forma == "Ue" else 20.0)
    elif p.forma == "I" or p.b / 2 - p.tw < PARAFUSOS[v["diametro"]][0]:
        return 0.0, 0.0                                      # a mesa de frente tem a alma atrás do parafuso
    else:
        livre = p.b
    alta = min(_acima(braco.h + 30.0), 5.0 * math.floor(livre / 5.0))
    return (_ate_o_parafuso(v, braco.b), alta) if alta >= braco.h + 20.0 else (0.0, 0.0)


def _no_pilar(q, v: dict, recuo: float, de_topo: bool) -> float:
    """mm do eixo do pilar a cada parafuso da travessa: no meio de cada aba do I. A alma ou a mesa que fica atrás da ponta das abas leva solda; `de_topo`: a
    alma está de frente, mesmo que o meio da escada caia na ponta de uma aba."""
    from estructo.aco.fabricacao import PARAFUSOS
    p, d = perfil(q.nome), PARAFUSOS[v["diametro"]][0]
    if v["prender"] != cj.PARAFUSADO or p.forma != "I" or de_topo or recuo > 0.002 or min(p.b / 4, p.b / 4 - p.tw / 2) < 1.25 * d:
        return 0.0
    return p.b / 4


def _mesas_de_topo(q, n) -> tuple[float, float] | None:
    p = perfil(q.nome)
    return ((p.h / 2 - p.tf) / 1000, p.h / 2000) if p.forma == "I" and abs(float(q.R[:, 1] @ n)) > 0.9998 else None


def _ate_o_parafuso(v: dict, lado: float) -> float:
    from estructo.aco.fabricacao import PARAFUSOS
    return _acima(lado / 2 + PARAFUSOS[v["diametro"]][0] + 10.0)


# --- as peças -------------------------------------------------------------------------------------------------------
def escada_marinheiro(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v, edificio), _Barras()
    saida.feito, saida.resumo, saida.avisos = Feito(), s.resumo, list(s.avisos)
    saida.apoios = [f.id for f in s.fixacoes if f.id]
    saida.feito.de_fora = set(saida.apoios)
    try:
        _montar(s, v, saida)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    return saida


LADOS = (("E", -1.0), ("D", 1.0))


def _montar(s: Marinheiro, v: dict, saida: _Barras) -> None:
    f, poste, funcao = saida.feito, perfil(v["montante"]), bm.MARINHEIRO
    com_placa = v["pe"] == cj.CHUMBADO
    pe = v["t_placa"] / 1000 if com_placa else v["folga_pe"]
    todo = {"perna": 0.0, "lados": ps.CONTORNO}
    for letra, lado in LADOS:
        saida.por(f"M{letra}", s.ponto(s.x, lado * s.y, pe), s.ponto(s.x, lado * s.y, s.topo), v["montante"], funcao, (False, False), s.n)
    meia = v["largura"] / 2
    degraus = []
    for k in range(1, s.degraus + 1):
        saida.por(f"DG{k}", s.ponto(s.x, meia, k * s.e), s.ponto(s.x, -meia, k * s.e), v["degrau"], funcao, (False, False), Z)
        degraus.append(f"DG{k}")
    for letra, _lado in LADOS:
        f.soldar(f"SD{letra}", f"M{letra}", degraus, {**todo, "perna": perna_do_degrau(perfil(v["degrau"]), poste)})
        if com_placa:
            _placa_do_pe(s, v, f, poste, letra, _lado)
    _fixar(s, v, saida, poste)
    if s.arcos:
        _pecas_da_gaiola(s, v, f)


def _retangulo(a: float, b: float) -> list:
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def _placa_do_pe(s: Marinheiro, v: dict, f, poste, letra: str, lado: float) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    t, d = v["t_placa"], PARAFUSOS[v["diametro"]][0]
    borda, furo = max(25.0, _acima(1.75 * d)), _acima(poste.h / 2 + d + 10.0)
    centro = s.ponto(s.x, lado * s.y, t / 2000)
    f.chapa(f"PP{letra}", centro, s.n, s.w, _retangulo(furo + borda, _acima(poste.b / 2 + 20.0)), t, v["aco"])
    f.soldar(f"SP{letra}", f"M{letra}", [f"PP{letra}"], {"perna": 0.0, "lados": ps.CONTORNO})
    _chumbar(f, f"CP{letra}", [centro + (i * furo * s.n + t / 2 * Z) / 1000 for i in (-1, 1)], -Z, {"chumbador": v["diametro"]})


def _fixar(s: Marinheiro, v: dict, saida: _Barras, poste) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.no_de_tubos import perna_no_tubo
    f, braco = saida.feito, perfil(v["braco"])
    if braco.forma != "TR":
        raise ConjuntoInvalido("Braços: use um tubo quadrado ou retangular")
    t, d = v["t_placa"], PARAFUSOS[v["diametro"]][0]
    atras, todo = s.x - poste.h / 2000, {"perna": 0.0, "lados": ps.CONTORNO}
    no_montante: dict[str, list[str]] = {"E": [], "D": []}
    for k, q in enumerate(s.fixacoes, 1):
        ate = q.face
        if q.travessa:
            ate = _travessa(s, v, saida, q, k, braco)
        placa = not q.id or not q.travessa and q.parafusos > 0
        de = ate + (t / 1000 if placa else 0.0)
        for letra, lado in LADOS:
            chave, y = f"B{letra}{k}", lado * s.y
            saida.por(chave, s.ponto(de, y, q.z), s.ponto(atras, y, q.z), v["braco"], bm.MARINHEIRO, (False, False), Z)
            if chave not in saida:
                raise ConjuntoInvalido("a escada está perto demais da face em que se prende: aumente o afastamento")
            no_montante[letra].append(chave)
            if not placa:
                if q.travessa:
                    f.soldar(f"SB{letra}{k}", f"TV{k}", [chave], todo)
                else:
                    f.soldar(f"SB{letra}{k}", q.id, [chave], todo, ps.OBRA)
                continue
            centro, nome = s.ponto(ate + t / 2000, y, q.z), f"PL{letra}{k}"
            borda = max(25.0, _acima(1.75 * d))
            if q.id:                                         # na alma, um de cada lado do braço
                furos = [(i * q.parafusos, 0.0) for i in (-1, 1)]
                f.chapa(nome, centro, s.w, Z, _retangulo(q.parafusos + borda, q.placa / 2), t, v["aco"])
            else:                                            # na parede, um em cima e o outro embaixo
                furos = [(0.0, j * _ate_o_parafuso(v, braco.h)) for j in (-1, 1)]
                f.chapa(nome, centro, s.w, Z, _retangulo(_acima(max(braco.b / 2 + 20.0, 2.5 * d)), furos[1][1] + borda), t, v["aco"])
            f.soldar(f"SB{letra}{k}", chave, [nome], todo)
            lugares = [centro + (i * s.w + j * Z + t / 2 * s.n) / 1000 for i, j in furos]
            if q.id:
                f.parafusar(f"PF{letra}{k}", lugares, -s.n, {"diametro": v["diametro"], "classe": "ASTM A325"})
            else:
                _chumbar(f, f"PF{letra}{k}", lugares, -s.n, {"chumbador": v["diametro"]})
    for letra, bracos in no_montante.items():
        f.soldar(f"SM{letra}", f"M{letra}", bracos, {**todo, "perna": perna_no_tubo(poste.tw, braco.tw)})


def pontas_da_travessa(s: Marinheiro, q: Fixacao, braco) -> tuple[float, float]:
    """y das duas, o menor primeiro: passam dos montantes, dos parafusos e, no I com a alma de frente, das mesas do pilar com o filete de fora (D-3812)."""
    sobra = _acima(braco.b / 2 + 15.0) / 1000
    no_pilar = q.mesas[1] + 0.015 if q.mesas else (q.parafusos + 25.0) / 1000 if q.parafusos else NA_FACE
    return min(-s.y - sobra, -_acima(1000 * (no_pilar - q.eixo)) / 1000), max(s.y + sobra, _acima(1000 * (q.eixo + no_pilar)) / 1000)


def _travessa(s: Marinheiro, v: dict, saida: _Barras, q: Fixacao, k: int, braco) -> float:
    """O U deitado na frente do pilar, com a alma nele e as abas para a escada. Devolve x da face da alma em que os braços encostam."""
    f, p = saida.feito, _do_perfil(v["travessa"])
    if p.h - 2 * p.tf < braco.h + 6.0:
        raise ConjuntoInvalido("Travessa no pilar: o braço não cabe entre as abas dela")
    if p.forma == "Ue" and p.b / 1000 > s.x:
        raise ConjuntoInvalido("Travessa no pilar: a aba é larga demais para este afastamento")
    x = q.face + p.b / 2000
    # as costas do U ficam no lado −largura do perfil: o sentido da barra as põe no pilar
    de, ate = pontas_da_travessa(s, q, braco)
    saida.por(f"TV{k}", s.ponto(x, ate, q.z), s.ponto(x, de, q.z), v["travessa"], bm.MARINHEIRO, (False, False), Z)
    if q.parafusos:
        lugares = [s.ponto(q.face + p.tw / 1000, q.eixo + i * q.parafusos / 1000, q.z) for i in (-1, 1)]
        f.parafusar(f"PT{k}", lugares, -s.n, {"diametro": v["diametro"], "classe": "ASTM A325"})
    else:
        f.soldar(f"ST{k}", q.id, [f"TV{k}"], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
    return q.face + p.tw / 1000


def contorno_do_arco(s: Marinheiro, t: float) -> list[tuple[float, float]]:
    """mm, em (x, y), da barra chata de espessura `t` (mm) vista de cima."""
    from shapely.geometry import LineString
    faixa = LineString(s.linha).buffer(t / 2000, cap_style="flat", join_style="mitre")
    return [(1000 * x, 1000 * y) for x, y in list(faixa.exterior.coords)[:-1]]


def _pecas_da_gaiola(s: Marinheiro, v: dict, f) -> None:
    from estructo.modelo.pecas_soldadas import nome_da_barra_chata
    h, t, larg, tb = v["h_arco"], v["t_arco"], v["l_vertical"], v["t_vertical"]
    todo = {"perna": 0.0, "lados": ps.DOIS_LADOS}
    contorno = contorno_do_arco(s, t)
    arcos = []
    for k, z in enumerate(s.arcos, 1):
        f.chapa(f"AR{k}", s.ponto(0.0, 0.0, z), s.n, s.w, contorno, h, v["aco"])
        f.chapas[f"AR{k}"].barra = nome_da_barra_chata(h, t)
        arcos.append(f"AR{k}")
    for letra, _lado in LADOS:
        f.soldar(f"SG{letra}", f"M{letra}", arcos, todo)
    de, ate = s.arcos[0] - h / 2000, s.arcos[-1] + h / 2000
    verticais = []
    for k, (x, y, a) in enumerate(s.barras, 1):
        fora = np.array([math.cos(a), math.sin(a)])
        x, y = np.array([x, y]) - (t + tb) / 2000 * fora
        nome = f"GV{k}"
        # u de través, v para cima: a normal da chapa é a do arco
        u = -math.sin(a) * s.n + math.cos(a) * s.w
        f.chapa(nome, s.ponto(x, y, (de + ate) / 2), u, Z, _retangulo(larg / 2, 500 * (ate - de)), tb, v["aco"])
        f.chapas[nome].barra = nome_da_barra_chata(larg, tb)
        verticais.append(nome)
    for k, arco in enumerate(arcos, 1):
        f.soldar(f"SV{k}", arco, verticais, todo)
