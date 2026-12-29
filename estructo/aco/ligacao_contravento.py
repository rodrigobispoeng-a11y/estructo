"""MET.14j: os contraventamentos da ligação pronta. Sem Qt. A chapa de nó no canto entre a viga e o pilar, ou entre o pilar e a placa de base, entra nos tipos de
`COM_CONTRAVENTO`; o cruzamento do X e a chapa horizontal em volta do pilar são tipos à parte. A diagonal é cantoneira ou U parafusado na chapa, ou barra redonda soldada numa chapa de ponta, com esticador.
Os eixos são os de `ligacao_tipos`: no canto, a chapa fica no plano XZ e a diagonal de ângulo positivo sobe (D-3354 a D-3356). Na base, a de mais de 90° sobe do outro lado do pilar (D-4020); o canto das vigas dos dois lados é montado em `ligacao_tipos._outro_lado`."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.barras import Passo
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z
from estructo.aco.materiais import GAMA_A1
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import cabos
from estructo.modelo import perfis_metalicos as pf

COM_CONTRAVENTO = (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.SOLDADA, lt.TOPO, lt.BASE)
REDONDA = "R"
POR_CHAPA, POR_PARAFUSO = "chapa", "parafuso"
CRUZAMENTOS = {POR_CHAPA: "Chapa no meio, uma diagonal interrompida", POR_PARAFUSO: "Um parafuso, as duas diagonais contínuas"}
METADE = " (outra metade)"
PONTA = "chapa de ponta"
DA_BORDA = 0.010                                            # m, da chapa de nó à borda da placa de base
ENTRE = 0.010                                               # m, da chapa de nó ao começo do rasgo da chapa de ponta
MENOR_ANGULO = 15.0                                         # graus, entre a diagonal e a viga, o pilar ou a outra diagonal
# diâmetro (mm) → carga de trabalho (lbf) do esticador forjado: catálogo Crosby HG-226 a HG-228, ASTM F1145, com fator 5 até a ruptura
CARGA_DO_ESTICADOR = {9.5: 1200, 12.7: 2200, 15.9: 3500, 19.05: 5200, 22.2: 7200, 25.4: 10000, 31.8: 15200, 38.1: 21400}
NOMES_REDONDAS = pf.DIAMETROS_REDONDOS


@dataclass
class PontaDaRedonda:
    """A chapa de ponta em que a barra redonda se solda, num rasgo, e o esticador dela. mm e kN."""
    largura: float = 80.0
    t: float = 9.5
    solda_comprimento: float = 80.0                         # de cada um dos quatro cordões da barra no rasgo
    solda: float = 5.0 / math.sqrt(2)                       # garganta
    esticador: bool = True
    esticador_rd: float = 0.0                               # resistência de cálculo, do fabricante; 0 = a de `resistencia_do_esticador`


@dataclass
class Contravento:
    """A chapa de nó das diagonais de `Parametros.diagonais`. No canto, os parafusos e as folgas são os daqui; os da viga seguem em `Parametros`."""
    t: float = 9.5
    solda: float = 6.0 / math.sqrt(2)                       # garganta dos cordões no pilar e na viga ou placa de base
    furos: lt.Furacao = field(default_factory=lt.Furacao)       # só o diâmetro, a classe, a folga e o atrito
    entre_furos: float = 50.0
    ponta: float = 35.0
    folga: float = 10.0                                     # da barra aos perfis
    no_pilar: float = 250.0                                 # da face da viga ou da placa ao fim da chapa no pilar
    na_viga: float = 250.0                                  # da face do pilar ao fim da chapa na viga ou na placa
    canto: float = 25.0                                     # o canto cortado da chapa
    no_x: float = 0.0                                       # do encontro dos eixos à face do pilar, para dentro dele
    no_z: float = 0.0                                       # do eixo da viga ao encontro dos eixos, para o lado da diagonal; na base, do topo da placa para cima
    apoio: str = lt.MESA                                    # na base: a chapa na mesa ou na alma do pilar. Nos outros tipos é o da viga
    como: str = POR_CHAPA                                   # no cruzamento
    # na chapa em volta do pilar: `no_pilar` e `na_viga` são os comprimentos soldados na segunda viga e na primeira, e `no_z`, do eixo da primeira para cima
    segunda: lt.Barra | None = None                         # a viga em ângulo reto com a primeira
    recorte: float = 15.0                                   # da chapa ao pilar


# ------------------------------------------------------------------------------------------------ a barra redonda
def secao_redonda(nome: str) -> SecaoAco:
    """A barra redonda maciça «Ø 3/4"»: geometria exata do círculo."""
    if nome not in nomes_das_redondas():
        raise ValueError(f"barra redonda fora da lista: {nome or 'vazia'}")
    return secao(nome)


def barra(nome: str, perfil: str, aco: lm.Aco) -> lt.Barra:
    """A diagonal pelo nome do perfil, da lista das redondas ou do catálogo."""
    return lt.Barra(nome, secao(perfil), aco)


def nomes_das_redondas() -> list[str]:
    return [f"Ø {n}" for n in NOMES_REDONDAS.values()]


def resistencia_do_esticador(d: float) -> float:
    """kN: 1,5 vez a carga de trabalho do fabricante, a conversão do AISC Manual (φ = 0,50 e Ω = 3,00). Fica em 30 % da ruptura (D-3355)."""
    return 1.5 * CARGA_DO_ESTICADOR[d] * 4.4482216 / 1000


@dataclass
class Tirante:
    """O que o modelo de chapas não confere na barra redonda: a barra, a rosca, os cordões no rasgo e o esticador."""
    peca: str
    barra: str
    d: float                                                # mm
    aco: lm.Aco
    ponta: PontaDaRedonda
    fw: float
    forcas: dict[str, float]

    @property
    def esticador(self) -> float:
        """kN, a resistência de cálculo; 0 = sem esticador."""
        return (self.ponta.esticador_rd or resistencia_do_esticador(self.d)) if self.ponta.esticador else 0.0

    def verificar(self, caso: str) -> list[tuple[str, str, lig.Conferencia]]:
        f, q, ag = self.forcas[caso], self.ponta, lig.area_bruta(self.d)
        r = [("Perfis", self.peca, lig.Conferencia("Escoamento da barra redonda", "5.2.2", f, ag * self.aco.fy / GAMA_A1 / 1e3, passos=(
            Passo("d", self.d, "mm"), Passo("Ag", ag, "mm²"), Passo("fy", self.aco.fy, "MPa"), Passo("γa1", GAMA_A1))))]
        if q.esticador:
            rosca = lig.tracao(f, self.d, lig.ClasseParafuso(self.aco.nome, self.aco.fy, self.aco.fu))
            r += [("Perfis", self.peca, replace(rosca, titulo="Ruptura na rosca da barra redonda")),
                  ("Perfis", self.peca, lig.Conferencia("Esticador", "", f, self.esticador, passos=(Passo("d", self.d, "mm"),)))]
        solda = lig.filete(f / 4, q.solda_comprimento, q.solda, 0.0, self.fw)
        r.append(("Soldas", solda_da_redonda(self.barra), lig.conferir_perna(q.solda * math.sqrt(2) + 1e-9, min(q.t, self.d))))
        return [*r, ("Soldas", solda_da_redonda(self.barra), replace(solda, titulo="Solda da barra na chapa de ponta, um dos quatro cordões"))]


def solda_da_redonda(barra: str) -> str:
    return f"{barra} na chapa de ponta"


# ------------------------------------------------------------------------------------------------ onde cada coisa fica
@dataclass
class No:
    """Uma chapa de nó e a barra dela, no plano XZ."""
    nome: str
    indice: int                                             # da barra em `Parametros.diagonais`
    barra: lt._NaChapa
    face: float                                             # x da face do pilar
    z0: float                                               # face da viga ou da placa em que a chapa assenta
    lado: int                                               # 1 = acima da viga
    contorno: object                                        # Polygon
    na_viga: float                                          # m, da face do pilar ao fim do cordão
    canto: tuple[float, float]                              # m, na viga e no pilar
    gira: bool = False                                      # na base, a que fica do outro lado do pilar: meia volta em torno do eixo dele

    @property
    def altura(self) -> float:
        """m, a mais afastada de z = 0."""
        return max(abs(z) for z in self.contorno.bounds[1::2])


def largura(d: lt.Diagonal) -> tuple[float, float]:
    """m, do eixo da barra às bordas dela na chapa; na redonda, as da chapa de ponta."""
    return (-d.redonda.largura / 2000, d.redonda.largura / 2000) if d.redonda else lt._altura_na_chapa(d)


def _conferir_barra(d: lt.Diagonal, minimo: int = 2) -> None:
    s, nome = d.barra.secao, d.barra.nome
    if (d.redonda is None) != (s.forma != REDONDA) or s.forma not in ("U", "L", REDONDA) or s.forma == "L" and abs(s.h - s.b) > 1e-6:
        raise LigacaoInvalida(f"a diagonal «{nome}» tem de ser cantoneira de abas iguais, perfil U ou barra redonda")
    if d.pecas not in ((1,) if d.redonda else (1, 2)):
        raise LigacaoInvalida(f"a diagonal «{nome}» tem de ter uma peça ou duas")
    if d.n < minimo:
        raise LigacaoInvalida(f"a diagonal «{nome}» precisa de pelo menos dois parafusos: com um só ela gira na chapa")


def _na_chapa(p: lt.Parametros, d: lt.Diagonal, no: np.ndarray, angulo: float) -> lt._NaChapa:
    """`p`: com os parafusos e as distâncias da chapa de nó."""
    s, a = d.barra.secao, math.radians(angulo)
    livre = (d.redonda.solda_comprimento / 1000 + max(6 * s.h, 0.10)) + ENTRE if d.redonda else max(2.0 * s.b, s.h, 0.10)
    return lt._NaChapa(d, no, np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)]), (2 * p.ponta + (d.n - 1) * p.entre_furos) / 1000, livre)


def _da_chapa(p: lt.Parametros) -> lt.Parametros:
    """`p` com os parafusos e a espessura da chapa de nó no lugar dos da viga."""
    c = p.contra
    return replace(p, t_chapa=c.t, furos=replace(c.furos, posicoes=[]), entre_furos=c.entre_furos, ponta=c.ponta, folga=c.folga)


def apoio(p: lt.Parametros) -> str:
    return p.contra.apoio if p.tipo == lt.BASE else p.apoio


def _na_face(p: lt.Parametros) -> float:
    return p.pilar.secao.h / 2 if apoio(p) == lt.MESA else p.pilar.secao.tw / 2


def _inicio_da_viga(p: lt.Parametros, face: float) -> float:
    """m, x em que a mesa da viga ou a placa de base já recebe a chapa."""
    if p.tipo == lt.BASE:
        return face
    if p.tipo == lt.SOLDADA:
        return face + p.solda_mesa * math.sqrt(2) / 1000
    if p.tipo == lt.TOPO:
        return face + (p.t_chapa + p.solda_mesa * math.sqrt(2)) / 1000
    fora = lt._aba(p) if p.tipo == lt.CHAPA_SIMPLES and p.apoio == lt.ALMA and not p.dentro else 0.0
    return face + p.folga / 1000 + fora


def nos(p: lt.Parametros) -> list[No]:
    """A chapa de nó de cada diagonal do canto: a barra começa no primeiro ponto do eixo dela à `folga` dos perfis, e o contorno é o menor que a cobre e chega aos
    dois comprimentos soldados."""
    from shapely.geometry import MultiPoint, Point, box
    c, base = p.contra, p.tipo == lt.BASE
    if p.tipo not in COM_CONTRAVENTO:
        raise LigacaoInvalida(f"«{lt.TIPOS[p.tipo]}» não recebe contraventamento no canto")
    if apoio(p) == lt.VIGA:
        raise LigacaoInvalida("o contraventamento pede o apoio num pilar, não noutra viga")
    if not p.diagonais:
        raise LigacaoInvalida("o contraventamento não tem diagonais")
    if p.viga and p.viga.comprimento and not base:
        raise LigacaoInvalida("a viga de altura variável ainda não recebe a chapa do contraventamento: a mesa dela é inclinada")
    if p.pilar.cone and apoio(p) == lt.MESA:
        raise LigacaoInvalida("a mesa do pilar de altura variável é inclinada, e a chapa do contraventamento ainda não a acompanha: ponha a chapa na alma do pilar")
    if len({d.barra.nome for d in p.diagonais} | {b.nome for b in (p.viga, p.pilar) if b}) < len(p.diagonais) + sum(b is not None for b in (p.viga, p.pilar)):
        raise LigacaoInvalida("há duas barras com o mesmo nome na ligação")
    if base and any(d.angulo < 0 for d in p.diagonais):
        raise LigacaoInvalida("na base, a diagonal sobe: o ângulo é positivo")
    if len({d.angulo > (90 if base else 0) for d in p.diagonais}) < len(p.diagonais):
        raise LigacaoInvalida("cada lado do pilar leva uma diagonal só na base: a do outro lado tem o ângulo entre 90° e 180°" if base else
                              "cada canto leva uma diagonal só: uma acima da viga e outra abaixo")
    face, q, r = _na_face(p), _da_chapa(p), []
    h = 0.0 if base else p.viga.secao.h / 2
    inicio, sobra = _inicio_da_viga(p, face), (p.sobra_sup, p.sobra_inf)
    for i, d in enumerate(p.diagonais):
        _conferir_barra(d)
        nome, k, gira = d.barra.nome, 1 if d.angulo > 0 else -1, base and d.angulo > 90
        angulo = 180 - d.angulo if gira else d.angulo
        if not MENOR_ANGULO <= abs(angulo) <= 90 - MENOR_ANGULO:
            raise LigacaoInvalida(f"o ângulo da diagonal «{nome}» com a horizontal tem de ficar entre {MENOR_ANGULO:.0f}° e {90 - MENOR_ANGULO:.0f}°")
        z0 = p.t_chapa / 1000 if base else k * h
        encontro = (face - c.no_x / 1000) * X + ((z0 if base else 0.0) + k * c.no_z / 1000) * Z
        b, longe = _na_chapa(q, d, encontro, angulo), 9.0
        cheio = box(-longe, -longe, face, longe).union(box(-longe, min(z0, -k * longe), longe, max(z0, -k * longe)))
        while _contorno(b, 1.0).distance(cheio) < c.folga / 1000 - 1e-9:
            b.r += 0.0025
            if b.r > lt.VAO / 2:
                raise LigacaoInvalida(f"a diagonal «{nome}» não cabe no canto: mude o ângulo dela")
        qx = max(c.canto / 1000, inicio - face + 0.005)
        qz = max(c.canto, sobra[k < 0] + 10 if p.tipo == lt.TOPO else p.solda_mesa * math.sqrt(2) + 5 if p.tipo == lt.SOLDADA or base else 0.0) / 1000
        nv, np_ = c.na_viga / 1000, c.no_pilar / 1000
        if base:
            nv = min(nv, (p.placa_x if c.apoio == lt.MESA else p.placa_y) / 2000 - face - DA_BORDA)
        if nv < qx + 0.03 or np_ < qz + 0.03:
            raise LigacaoInvalida("a chapa de nó não tem comprimento para a solda" + (": aumente a placa de base" if base and nv < c.na_viga / 1000 else " no pilar ou na viga: aumente-a"))
        barra = list(_contorno(b).exterior.coords)[:-1]
        pontos = [(face + qx, z0), (face + nv, z0), (face, z0 + k * qz), (face, z0 + k * np_), *barra]
        contorno = MultiPoint(pontos).convex_hull
        if p.tipo == lt.TOPO:                               # a chapa de topo passa da mesa da viga: a de nó contorna
            contorno = contorno.difference(box(face - 1, min(z0 - k, z0 + k * qz), face + qx, max(z0 - k, z0 + k * qz)))
        if base and nv < c.na_viga / 1000 and not contorno.buffer(1e-6).contains(Point(face + nv, z0)):
            raise LigacaoInvalida("a chapa de nó não assenta na placa de base")
        qual = ("esquerda" if gira else "direita") if base else "superior" if k > 0 else "inferior"
        r.append(No(lt.CHAPA_DE_NO if len(p.diagonais) == 1 else f"{lt.CHAPA_DE_NO} {qual}", i, b, face, z0, k, contorno, nv, (qx, qz), gira))
    return r


def _contorno(b: lt._NaChapa, alem: float = 0.0):
    from shapely.geometry import Polygon
    lo, hi = largura(b.diagonal)
    a, c = b.no + b.r * b.u, b.no + (b.r + b.liga + alem) * b.u
    return Polygon([(q[0], q[2]) for q in (a + lo * b.n, c + lo * b.n, c + hi * b.n, a + hi * b.n)])


def altura(p: lt.Parametros) -> float:
    """m, até onde as chapas de nó vão no pilar, a partir de z = 0."""
    return max(max(q.altura, abs(q.z0) + p.contra.no_pilar / 1000) for q in nos(p))


def comprimento_na_viga(p: lt.Parametros) -> float:
    """m, x do fim da chapa de nó."""
    return max(max(q.contorno.bounds[2], q.face + q.na_viga) for q in nos(p))


# ------------------------------------------------------------------------------------------------ a ligação
def _placa(contorno) -> np.ndarray:
    return np.array([x * X + z * Z for x, z in contorno.simplify(1e-5).exterior.coords[:-1]])


def por(p: lt.Parametros, g: Ligacao) -> None:
    """As chapas de nó e as diagonais na ligação já montada. Os esforços delas vêm em `p.casos`, depois dos seis da viga ou do pilar."""
    q, c = _da_chapa(p), p.contra
    _conferir_casos(p, 6)
    alma = apoio(p) == lt.ALMA
    if alma:
        reta = lt._reta(p.pilar.secao)
        for d in p.diagonais:
            meia = c.t / 2000 + (d.redonda.t / 1000 if d.redonda else d.barra.secao.b)
            if meia > min(-reta[0], reta[1]):
                raise LigacaoInvalida(f"a diagonal «{d.barra.nome}» não cabe entre as mesas do pilar")
    for no in nos(p):
        b = Ligacao(casos=g.casos)
        if p.tipo == lt.BASE:
            no_pilar, na, onde = f"{p.pilar.nome} {'alma' if alma else lt.MESAS_NA_BASE[no.gira]}", "Placa de base", "na placa de base"
        else:
            no_pilar, na, onde = lt._no_apoio(p), f"{p.viga.nome} mesa {'superior' if no.lado > 0 else 'inferior'}", "na viga"
        b.pecas.append(Peca(no.nome, [_placa(no.contorno)], c.t / 1000, p.aco_chapa))
        bordas = ((no_pilar, "no pilar", no.face * X + (no.z0 + no.lado * no.canto[1]) * Z, no.face * X + (no.z0 + no.lado * c.no_pilar / 1000) * Z),
                  (na, onde, (no.face + no.canto[0]) * X + no.z0 * Z, (no.face + no.na_viga) * X + no.z0 * Z))
        _soldar(p, b, no.nome, bordas, p.diagonais[no.indice].pecas)
        _barra(replace(q, casos={k: _da_diagonal(v, 6 + no.indice) for k, v in p.casos.items()}), b, no.barra, no.nome)
        if no.gira:
            girar(b, np.diag([-1.0, -1.0, 1.0]))
        if p.tipo == lt.BASE and alma:                      # a chapa sai da alma, na direção das mesas
            girar(b, np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]))
        _juntar(g, b)
    g.contraventos = tuple(d.barra.nome for d in p.diagonais)


def _soldar(p: lt.Parametros, g: Ligacao, chapa: str, bordas, pecas: int) -> None:
    """Dois filetes em cada borda (peça, texto, começo e fim), um de cada lado da chapa."""
    for peca, txt, x, y in bordas:
        for lado, qual in ((-1, "esquerda"), (1, "direita")):
            g.soldas.append(Solda(f"{chapa}, {txt}, {qual}", chapa, peca, x, y, lado * Y, p.contra.solda, p.fw, 0.025 if pecas == 1 else 0.050))


def girar(g: Ligacao, gira: np.ndarray, leva: np.ndarray | float = 0.0) -> None:
    """Gira em torno da origem, com os eixos locais nas linhas de `gira`, e leva. Os travamentos dos cortes são nos eixos globais e trocam com eles."""
    levada = lambda x: replace(x, poligonos=[y @ gira + leva for y in x.poligonos])  # noqa: E731
    eixo = np.argmax(np.abs(gira), axis=0)                  # o eixo de antes que cai em cada um dos globais
    for x in g.pecas:
        x.poligonos = [y @ gira + leva for y in x.poligonos]
    g.soldas = [replace(s, a=s.a @ gira + leva, b=s.b @ gira + leva, lado=s.lado @ gira) for s in g.soldas]
    g.encostos = [replace(q, a=q.a @ gira + leva, b=q.b @ gira + leva, eixo=q.eixo @ gira) for q in g.encostos]
    g.calcos = [replace(c, peca=levada(c.peca)) for c in g.calcos]
    g.parafusos = [replace(x, centro=x.centro @ gira + leva, eixo=x.eixo @ gira) for x in g.parafusos]
    g.extremos = [replace(x, origem=x.origem @ gira + leva, eixos=x.eixos @ gira, aplicacao=None if x.aplicacao is None else x.aplicacao @ gira + leva,
                          guia=x.guia and (*(x.guia[k] for k in eixo), *(x.guia[3 + k] for k in eixo))) for x in g.extremos]


def _juntar(g: Ligacao, b: Ligacao) -> None:
    for nome in ("pecas", "parafusos", "soldas", "contatos", "extremos", "tirantes"):
        getattr(g, nome).extend(getattr(b, nome))


def _da_diagonal(v, i: int) -> tuple[float, ...]:
    return (float(v[i]),)


def _conferir_casos(p: lt.Parametros, antes: int) -> None:
    """A força que falta não vale zero: a diagonal passaria sem carga."""
    for nome, v in p.casos.items():
        if len(v) < antes + len(p.diagonais):
            raise LigacaoInvalida(f"o caso «{nome}» não tem a força de todas as diagonais")


def _barra(p: lt.Parametros, g: Ligacao, b: lt._NaChapa, chapa: str) -> None:
    if b.diagonal.redonda is None:
        lt._barras_da_trelica(p, g, [b], chapa=chapa)
        return
    d, q, u, n = b.diagonal, b.diagonal.redonda, b.u, b.n
    nome, s, forcas = d.barra.nome, d.barra.secao, {k: v[0] for k, v in p.casos.items()}
    if min(forcas.values()) < 0:
        raise LigacaoInvalida(f"a barra redonda «{nome}» só trabalha à tração: dê a força positiva ou troque o perfil dela")
    lado = 1000 * s.h * math.sqrt(math.pi) / 2              # do quadrado de mesma área
    if q.largura < 1000 * s.h + 30:
        raise LigacaoInvalida(f"a chapa de ponta da barra «{nome}» é estreita para o rasgo da barra: aumente a largura")
    t, w, L = q.t / 1000, lado / 2000, q.solda_comprimento / 1000
    y = -(p.t_chapa / 2000 + t / 2) * Y
    a = b.no + b.r * u + y
    em = lambda x, z: a + x * u + z * n  # noqa: E731
    fim, m = b.liga + ENTRE + L, q.largura / 2000
    rasgo, ponta = b.liga + ENTRE, b.liga + b.livre
    peca, barra = f"{nome} {PONTA}", f"{nome} barra redonda"
    g.pecas += [Peca(peca, [np.array([em(0, -m), em(fim, -m), em(fim, -w), em(rasgo, -w), em(rasgo, w), em(fim, w), em(fim, m), em(0, m)])], t, p.aco_chapa),
                Peca(barra, [np.array([em(x0, -w), em(x1, -w), em(x1, w), em(x0, w)]) for x0, x1 in ((rasgo, fim), (fim, ponta))], 2 * w, d.barra.aco, lm.PERFIL, nome)]
    g.contatos.append((chapa, peca))
    furos = replace(p.furos, posicoes=[(p.ponta + i * p.entre_furos, 0.0) for i in range(d.n)])
    lt._parafusos(furos, g, a, u, n, Y, (peca, chapa), f"{nome}-", 0)
    g.extremos.append(lm.Extremo(nome, em(ponta, 0), np.array([u, np.cross(n, u), n]), False, b.no + y, {k: (f, 0.0, 0.0, 0.0, 0.0, 0.0) for k, f in forcas.items()}, lt.FORA_DO_PLANO))
    g.tirantes.append(Tirante(barra, nome, 1000 * s.h, d.barra.aco, q, p.fw, forcas))


# ------------------------------------------------------------------------------------------------ o cruzamento do X
def montar_cruzamento(p: lt.Parametros, g: Ligacao) -> None:
    """A primeira diagonal passa inteira; com a chapa no meio, a segunda se interrompe e a força dela atravessa pela chapa. Cada uma leva a força dela de ponta a ponta."""
    from shapely.ops import unary_union
    if p.contra is None or p.contra.como not in CRUZAMENTOS:
        raise LigacaoInvalida("escolha como as diagonais se cruzam")
    if len(p.diagonais) != 2 or p.diagonais[0].barra.nome == p.diagonais[1].barra.nome:
        raise LigacaoInvalida("o cruzamento tem duas diagonais, com nomes diferentes")
    um = p.contra.como == POR_PARAFUSO
    for d in p.diagonais:
        _conferir_barra(d, 1 if um else 2)
        if d.redonda:
            raise LigacaoInvalida("as barras redondas se cruzam sem ligação: escolha cantoneira ou perfil U")
        if um and d.pecas != 1:
            raise LigacaoInvalida("no cruzamento com um parafuso, cada diagonal tem uma peça só")
    _conferir_casos(p, 0)
    a, b = p.diagonais
    entre = abs(a.angulo - b.angulo) % 180
    if min(entre, 180 - entre) < 2 * MENOR_ANGULO:
        raise LigacaoInvalida(f"as diagonais têm de se cruzar com pelo menos {2 * MENOR_ANGULO:.0f}° entre elas")
    q = _da_chapa(p)
    if um:
        _um_parafuso(p, q, g)
        return
    passa = _na_chapa(q, a, np.zeros(3), a.angulo)
    passa.r = -passa.liga / 2
    metades = []
    for k, d in ((0.0, b), (180.0, replace(b, barra=replace(b.barra, nome=b.barra.nome + METADE)))):
        m = _na_chapa(q, d, np.zeros(3), b.angulo + k)
        if k:
            m.n = -m.n                                      # a mesma quina para o mesmo lado nas duas metades
        while _contorno(m, 1.0).distance(_contorno(passa, 1.0).union(_contorno(replace(passa, u=-passa.u), 1.0))) < q.folga / 1000 - 1e-9:
            m.r += 0.0025
        metades.append(m)
    contorno = unary_union([_contorno(x) for x in (passa, *metades)]).convex_hull
    g.pecas.append(Peca(lt.CHAPA_DE_NO, [_placa(contorno)], q.t_chapa / 1000, p.aco_chapa))
    fora = max(np.linalg.norm(x) for x in contorno.exterior.coords) + max(1.25 * a.barra.secao.h, 0.05)
    lados = ((lt.COSTAS[0][0], ""),) if a.pecas == 1 else lt.COSTAS
    abas = lt._encostar(a.barra, g, -fora * passa.u, fora * passa.u, passa.n, q.t_chapa / 1000, lados)
    furos = replace(q.furos, posicoes=[((i - (a.n - 1) / 2) * q.entre_furos, 1000 * v) for i in range(a.n) for v in lt.filas_da_barra(a.barra.secao, a.gabarito)])
    lt._parafusos(furos, g, np.zeros(3), passa.u, passa.n, Y, (abas[0], lt.CHAPA_DE_NO, *abas[1:]), f"{a.barra.nome}-", 0)
    _pontas(p, g, a, fora * passa.u, passa, 0, lt.excentrica(a, q.t_chapa / 1000, lados))
    for m in metades:
        lt._barras_da_trelica(replace(q, casos={k: _da_diagonal(v, 1) for k, v in p.casos.items()}), g, [m])


def _pontas(p: lt.Parametros, g: Ligacao, d: lt.Diagonal, ponta: np.ndarray, b: lt._NaChapa, i: int, fora: np.ndarray) -> None:
    """Uma ponta da diagonal contínua presa e a outra com a força."""
    eixos = np.array([b.u, np.cross(b.n, b.u), b.n])
    g.extremos += [lm.Extremo(d.barra.nome, -ponta + fora, np.array([-b.u, -eixos[1], b.n]), True),
                   lm.Extremo(d.barra.nome, ponta + fora, eixos, False, fora, {c: (*_da_diagonal(v, i), 0.0, 0.0, 0.0, 0.0, 0.0) for c, v in p.casos.items()}, lt.FORA_DO_PLANO)]


def _um_parafuso(p: lt.Parametros, q: lt.Parametros, g: Ligacao) -> None:
    """As duas costas com costas, com um parafuso no cruzamento das linhas de furo; cada uma presa numa ponta."""
    barras, abas = [_na_chapa(q, d, np.zeros(3), d.angulo) for d in p.diagonais], []
    linhas = [lt.filas_da_barra(d.barra.secao, 0.0 if d.barra.secao.forma == "U" else d.gabarito)[0] for d in p.diagonais]
    # as linhas dos furos se cruzam na origem
    for i, (d, b, (lado, _)) in enumerate(zip(p.diagonais, barras, lt.COSTAS)):
        outra = p.diagonais[1 - i].barra.secao
        meia = (outra.h + d.barra.secao.h) / abs(math.sin(math.radians(p.diagonais[0].angulo - p.diagonais[1].angulo))) / 2 + max(d.barra.secao.h, 0.08)
        eixo = -linhas[i] * b.n
        abas += lt._encostar(d.barra, g, eixo - meia * b.u, eixo + meia * b.u, b.n, 0.0, ((lado, ""),), chapa="")
        _pontas(p, g, d, meia * b.u, b, i, eixo + lt.excentrica(d, 0.0, ((lado, ""),)))
    g.contatos.append((abas[0], abas[1]))
    lt._parafusos(replace(q.furos, posicoes=[(0.0, 0.0)]), g, np.zeros(3), X, Z, Y, tuple(abas), "P")


# ------------------------------------------------------------------------------------------------ a chapa horizontal em volta do pilar
DEITA = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])       # os eixos em que a chapa deitada se monta, nas linhas
DA_PONTA = 0.010                                            # m, das vigas ao pilar no desenho: a ligação delas com ele é outra conta (D-4021)


@dataclass
class Contorno:
    """No plano da chapa: x ao longo da primeira viga e z ao longo da segunda, do eixo do pilar. m."""
    barra: lt._NaChapa
    contorno: object                                        # Polygon
    pilar: tuple[float, float]                              # meia largura do pilar em x e em z
    almas: tuple[float, float]                              # a face da alma da segunda viga, em x, e a da primeira, em z
    comeco: tuple[float, float]                             # dos cordões na primeira e na segunda viga
    segunda: float                                          # o eixo da segunda viga acima do da primeira; os topos no mesmo nível


def _da_ponta(c: Contravento) -> float:
    """m, do pilar à ponta das vigas: a chapa nunca começa antes delas."""
    return min(DA_PONTA, c.recorte / 1000)


def contorno_do_pilar(p: lt.Parametros) -> Contorno:
    """A menor chapa que cobre a barra e chega aos dois cordões, recortada a `recorte` do pilar, com o canto do recorte em arco."""
    from shapely.geometry import MultiPoint, box
    c = p.contra
    if c is None or c.segunda is None or p.viga is None:
        raise LigacaoInvalida("a chapa em volta do pilar pede duas vigas: escolha o perfil da segunda")
    if len(p.diagonais) != 1:
        raise LigacaoInvalida("a chapa em volta do pilar leva uma diagonal só")
    (d,), a, b, s = p.diagonais, p.viga.secao, c.segunda.secao, p.pilar.secao
    _conferir_barra(d)
    if any(x.forma != "I" for x in (a, b, s)):
        raise LigacaoInvalida("as vigas e o pilar da chapa de contorno têm de ser perfis I ou H")
    if len({p.viga.nome, c.segunda.nome, p.pilar.nome, d.barra.nome}) < 4:
        raise LigacaoInvalida("há duas barras com o mesmo nome na ligação")
    if not MENOR_ANGULO <= d.angulo <= 90 - MENOR_ANGULO:
        raise LigacaoInvalida(f"o ângulo da diagonal «{d.barra.nome}» com a primeira viga tem de ficar entre {MENOR_ANGULO:.0f}° e {90 - MENOR_ANGULO:.0f}°")
    if c.recorte < 5:
        raise LigacaoInvalida("a chapa tem de ficar a pelo menos 5 mm do pilar")
    dz, g, larga = (a.h - b.h) / 2, c.recorte / 1000, lambda x: max(m for m, _ in lt._mesas(x)) / 2
    for nome, x, e in ((p.viga.nome, a, c.no_z / 1000), (c.segunda.nome, b, c.no_z / 1000 - dz)):
        (_, ts), (_, ti) = lt._mesas(x)
        sobra = (c.t / 2 + c.solda * math.sqrt(2)) / 1000 + x.raio
        if not -x.h / 2 + ti + sobra <= e <= x.h / 2 - ts - sobra:
            raise LigacaoInvalida(f"na altura escolhida a chapa bate na mesa da viga «{nome}»: aproxime-a do meio da alma")
    hx, hz = (s.h / 2, larga(s)) if c.apoio == lt.MESA else (larga(s), s.h / 2)
    if larga(b) > hx + _da_ponta(c) and larga(a) > hz + _da_ponta(c):
        raise LigacaoInvalida("as mesas das duas vigas se encontram junto do pilar: use vigas de mesa mais estreita ou um pilar maior")
    q, longe = _na_chapa(_da_chapa(p), d, np.zeros(3), d.angulo), 9.0
    cheio = box(-longe, -longe, larga(b), longe).union(box(-longe, -longe, longe, larga(a))).union(box(-hx, -hz, hx, hz).buffer(max(0.0, g - c.folga / 1000 + 0.001)))
    while _contorno(q, 1.0).distance(cheio) < c.folga / 1000 - 1e-9:
        q.r += 0.0025
        if q.r > lt.VAO / 2:
            raise LigacaoInvalida(f"a diagonal «{d.barra.nome}» não cabe entre as vigas: mude o ângulo dela")
    fx, fz, x0, z0 = b.tw / 2, a.tw / 2, hx + g, hz + g
    if min(c.na_viga, c.no_pilar) < 30:
        raise LigacaoInvalida("a chapa de nó não tem comprimento para a solda nas vigas: aumente-a")
    pontos = [(x0, fz), (x0 + c.na_viga / 1000, fz), (fx, z0), (fx, z0 + c.no_pilar / 1000), *list(_contorno(q).exterior.coords)[:-1]]
    contorno = MultiPoint(pontos).convex_hull.difference(box(-hx, -hz, hx, hz).buffer(g, quad_segs=3))
    if contorno.geom_type != "Polygon" or contorno.interiors or not contorno.buffer(1e-6).contains(_contorno(q)):
        raise LigacaoInvalida("o recorte do pilar corta a chapa de nó: aumente o comprimento dela nas vigas")
    return Contorno(q, contorno, (hx, hz), (fx, fz), (x0, z0), dz)


def montar_contorno(p: lt.Parametros, g: Ligacao) -> None:
    """A chapa deitada soldada nas almas das duas vigas e solta do pilar. As vigas ficam presas nas duas pontas; o pilar só aparece, porque a chapa não o toca."""
    c, t = p.contra, contorno_do_pilar(p)
    _conferir_casos(p, 0)
    b, q, a2 = Ligacao(casos=g.casos), _da_chapa(p), c.segunda
    e1, e2 = c.no_z / 1000 * Y, (c.no_z / 1000 - t.segunda) * Y          # aqui +Y é para baixo
    (hx, hz), (x0, z0) = t.pilar, t.comeco
    for barra, eixo, larga, ini, fim, desce in ((p.viga, X, Z, hx + _da_ponta(c), x0 + c.na_viga / 1000 + p.viga.secao.h, e1), (a2, Z, X, hz + _da_ponta(c), z0 + c.no_pilar / 1000 + a2.secao.h, e2)):
        de, ate = ini * eixo + desce, fim * eixo + desce
        b.pecas += lt.perfil_i(barra, de, ate, larga, -Y)
        eixos = np.array([eixo, np.cross(-Y, eixo), -Y])
        b.extremos += [lm.Extremo(barra.nome, ate, eixos, True), lm.Extremo(barra.nome, de, np.array([-eixo, -eixos[1], -Y]), True)]
    alto = max(p.viga.secao.h / 2, a2.secao.h / 2 + abs(t.segunda)) + 0.15
    alma, mesas = (X, Z) if c.apoio == lt.MESA else (Z, X)
    b.pecas += lt.perfil_i(p.pilar, alto * Y + e1, -alto * Y + e1, mesas, alma, lt.MESAS_NA_BASE)
    b.extremos += [lm.Extremo(p.pilar.nome, k * alto * Y + e1, np.array([k * Y, k * np.cross(alma, Y), alma]), True) for k in (1, -1)]
    b.pecas.append(Peca(lt.CHAPA_DE_NO, [_placa(t.contorno)], c.t / 1000, p.aco_chapa))
    fx, fz = t.almas
    _soldar(p, b, lt.CHAPA_DE_NO, ((f"{p.viga.nome} alma", f"na viga {p.viga.nome}", x0 * X + fz * Z, (x0 + c.na_viga / 1000) * X + fz * Z),
                                   (f"{a2.nome} alma", f"na viga {a2.nome}", fx * X + z0 * Z, fx * X + (z0 + c.no_pilar / 1000) * Z)), p.diagonais[0].pecas)
    _barra(replace(q, casos={k: _da_diagonal(v, 0) for k, v in p.casos.items()}), b, t.barra, lt.CHAPA_DE_NO)
    girar(b, DEITA, c.no_z / 1000 * Z)
    _juntar(g, b)
    g.deitada = True


def em_pe(g: Ligacao) -> Ligacao:
    """A ligação da chapa em volta do pilar com a chapa no plano XZ e o alto em −Y: para o detalhe, que a mostra em planta."""
    g = copy.deepcopy(g)
    girar(g, DEITA.T)
    return g


# ------------------------------------------------------------------------------------------------ medidas usuais
def ponta_do_flexivel(perfil: str) -> PontaDaRedonda | cabos.Olhal:
    """A chapa parafusada na chapa de nó: a de ponta da barra redonda ou a de olhal do cabo (MET.39c). As duas têm `largura` e `t`."""
    d = pf.do_cabo(perfil)
    return cabos.TERMINAIS[d].olhal if d else ponta_usual(pf.perfil(perfil).b)


def ponta_usual(d: float) -> PontaDaRedonda:
    """Para a redonda de `d` mm: cordões que resistem à barra e chapa com a área dela."""
    t = lt._chapa(max(8.0, d / 2))
    perna = max(5.0 if d < 24 else 6.0, lig.perna_minima(min(t, d)))
    garganta = perna / math.sqrt(2)
    por_mm = 4 * lig.filete(0.0, 1.0, garganta, 0.0, 485.0).rd
    comp = max(50.0, 10.0 * math.ceil(lig.area_bruta(d) * 250 / GAMA_A1 / 1000 / por_mm / 10))
    return PontaDaRedonda(largura=max(60.0, 10.0 * math.ceil((d + 45) / 10)), t=t, solda_comprimento=comp, solda=garganta)


def sugerir(p: lt.Parametros, diagonais: list[lt.Diagonal], como: str = POR_CHAPA, onde: str = lt.MESA) -> lt.Parametros:
    """`p` com as medidas usuais da chapa de nó destas diagonais. No cruzamento, `p` só dá o aço."""
    lt._recusar_o_t(p.tipo, p.viga, p.contra or Contravento())
    if p.mesa_de_baixo and p.pilar is not None and p.tipo != lt.BASE:
        return replace(sugerir(replace(p, pilar=lt.pilar_de_frente(p), mesa_de_baixo=False), diagonais, como, onde), pilar=p.pilar, mesa_de_baixo=True)
    chapas = [1000 * (s.h - 2 * s.tf if s.forma == "U" else s.b) for s in (d.barra.secao for d in diagonais) if s.forma != REDONDA]
    aba = min([*chapas, *(d.redonda.largura for d in diagonais if d.redonda)])
    d = 12.7 if aba < 60 else 15.9 if aba < 75 else 19.05
    espessuras = [d.redonda.t if d.redonda else 1000 * d.barra.secao.tw for d in diagonais]
    s = p.pilar.secao if p.pilar else None
    c = Contravento(t=lt._chapa(max(8.0, 1.25 * max(espessuras))), furos=lt.Furacao(d), entre_furos=5.0 * math.ceil(3 * d / 5), ponta=5.0 * math.ceil(1.75 * d / 5),
                    como=como, apoio=onde, **({"segunda": p.contra.segunda, "recorte": p.contra.recorte} if p.contra else {}))
    c.solda = max(6.0, lig.perna_minima(c.t)) / math.sqrt(2)
    p = replace(p, diagonais=diagonais, contra=c)
    if p.tipo == lt.CRUZAMENTO:
        return p
    if p.tipo == lt.CONTORNO:
        return _sugerir_contorno(p)
    c.no_x = 500 * (s.h if apoio(p) == lt.MESA else s.tw)
    minimo = 5.0 * math.ceil((max(c.canto, 1000 * _inicio_da_viga(p, 0.0) + 5) + 80) / 5)          # o cordão começa onde a viga começa
    if p.tipo == lt.BASE:                                   # a placa cresce para a chapa assentar nela
        campo = "placa_x" if onde == lt.MESA else "placa_y"
        minima = 2 * (c.no_x + 1000 * DA_BORDA + 100)
        if getattr(p, campo) < minima:
            novo = 10.0 * math.ceil(minima / 10)
            bloco = "bloco_x" if onde == lt.MESA else "bloco_y"
            p = replace(p, **{campo: novo, bloco: max(getattr(p, bloco), novo)})
    c.no_pilar, c.na_viga = 200.0, minimo
    if p.tipo == lt.TOPO:
        c.no_pilar += max(p.sobra_sup, p.sobra_inf)
    postos = nos(p)
    acerta = lambda v: max(120.0, 5.0 * round(0.75 * 1000 * v / 5))  # noqa: E731
    c.na_viga = max(minimo, *(acerta(_contorno(q.barra).bounds[2] - q.face) for q in postos))
    c.no_pilar = max(acerta(max(abs(z) for z in _contorno(q.barra).bounds[1::2]) - abs(q.z0)) for q in postos) + (max(p.sobra_sup, p.sobra_inf) if p.tipo == lt.TOPO else 0.0)
    return p


def _sugerir_contorno(p: lt.Parametros) -> lt.Parametros:
    """Os cordões até onde a barra começa a cobrir a chapa, com a chapa no meio da altura comum às duas vigas."""
    c = p.contra
    c.segunda = c.segunda or replace(p.viga, nome=f"{p.viga.nome} 2")
    c.no_z = 5.0 * round(1000 * max(0.0, (p.viga.secao.h - c.segunda.secao.h) / 2) / 5)
    c.na_viga = c.no_pilar = 2000.0                         # para o recorte não cortar a chapa enquanto se mede a barra
    t = contorno_do_pilar(p)
    _, _, x1, z1 = _contorno(t.barra).bounds
    usual = lambda v: max(120.0, 5.0 * round(0.75 * 1000 * v / 5))  # noqa: E731
    c.na_viga, c.no_pilar = usual(x1 - t.comeco[0]), usual(z1 - t.comeco[1])
    return p
