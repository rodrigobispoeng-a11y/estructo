"""Macro da escada metálica reta (AS.5, D-3630 a D-3633): longarinas com patamares, degraus de chapa ou de grade, pé e topo ligados. Sem Qt.

A linha da macro vai do pé, na borda do primeiro espelho, à face da viga de cima. As longarinas e as travessas do patamar são barras do
pórtico; degraus, patamares, chapas de ligação, parafusos e soldas são as peças comuns de `pecas_soldadas`, e a carga delas chega às barras
por metro. Contas em metros; as chapas, em milímetros, como em `geometria.ligacoes_metalicas`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.perfis_metalicos import perfil

IDEAL = 0.63                             # m: 2e + p, a relação de Blondel; a NBR 9050:2020, 6.8.2, aceita de 0,63 a 0,65
ESPELHOS = (0.10, 0.25)                  # m: fora daqui a macro recusa
PISO_MINIMO = 0.18                       # m
CONFORTO = ((0.16, 0.18), (0.28, 0.32), (0.63, 0.65))      # m: espelho, piso e 2e + p da NBR 9050:2020, 6.8.2
FORMAS = ("U", "Ue", "I")
FOLGA = 0.001                            # m, de cada lado do degrau parafusado
PASSA = 0.01                              # m: quanto a lateral do degrau pode sobrar de cada lado das costas do U, que são lisas
FRENTE_DA_GRADE = 70.0                    # mm
ENTALHE = 0.05                            # m: o canto de trás do último degrau sai, para os parafusos da ligação do topo
BORDA_NO_TOPO = 0.035
FOLGA_NO_TOPO = 0.010                    # m, da mesa da viga à ponta da longarina
CORTE = 1e-6                             # m: o corte de esquadria na ponta de quem começa nela precisa de um trecho a tirar
ALEM = 0.60                              # m para lá da ponta, no que se corta
ESQUADRO = math.cos(math.radians(2.0))
Z = np.array([0.0, 0.0, 1.0])


@dataclass(frozen=True)
class Degrau:
    k: int                               # a que espelho corresponde
    x: float                             # m do pé: a borda, sem o bocel
    comprimento: float
    z: float                             # m do pé: a face de cima
    patamar: bool = False


@dataclass
class Apoio:
    """A viga ou a barra em que a escada chega."""
    id: str
    face: float                          # m do pé
    alma: float                          # onde a chapa soldada encosta; na viga de concreto, a face
    eixo: float
    topo: float                          # cota, m
    fundo: float
    livre: tuple[float, float] = (0.0, 0.0)          # cotas entre as mesas, na face da alma
    aco: bool = True


@dataclass
class Escada:
    """A geometria resolvida, com x a partir do pé e z a partir da cota dele."""
    O: np.ndarray
    d: np.ndarray
    w: np.ndarray                        # para a esquerda de quem sobe
    H: float
    L: float
    n: int
    e: float
    p: float
    degraus: list[Degrau]
    lances: list[int]                    # espelhos de cada um
    alt: float                           # m: altura da frente do degrau
    bocel: float
    largura: float                       # livre
    y0: float                            # do eixo da escada à linha marcada
    apoio: Apoio | None
    nos: list[tuple[float, float]] = field(default_factory=list)               # (x, z) do eixo da longarina
    trechos: list[tuple[str, int]] = field(default_factory=list)               # («lance» ou «patamar», índice)

    def fundo(self, g: Degrau) -> float:
        """x em que as laterais do degrau param: na borda de trás dele ou, no último, antes da chapa do topo."""
        fim = g.x + g.comprimento
        if g is self.degraus[-1] and self.apoio is not None and self.apoio.aco:
            return min(fim, self.apoio.face - FOLGA_NO_TOPO - 2 * BORDA_NO_TOPO - 0.005)
        return fim

    def ponto(self, x: float, y: float, z: float) -> np.ndarray:
        """y a partir do eixo da escada."""
        return self.O + x * self.d + (y + self.y0) * self.w + z * Z

    @property
    def rampa(self) -> float:
        return self.e / self.p

    def trecho(self, x: float) -> int:
        """O índice do trecho da longarina em x."""
        return next((i for i, (x1, _z) in enumerate(self.nos[1:]) if x <= x1 + 1e-6), len(self.nos) - 2)

    def eixo(self, x: float) -> float:
        """A altura do eixo da longarina em x."""
        for (x0, z0), (x1, z1) in zip(self.nos, self.nos[1:]):
            if x <= x1 + 1e-9:
                break
        return z0 + (z1 - z0) * (x - x0) / (x1 - x0)

    @property
    def resumo(self) -> str:
        from estructo.unidades import formatar_numero as fn
        m = sum(g.patamar for g in self.degraus)
        texto = (f"{self.n} espelhos de {fn(100 * self.e, 1)} cm, pisos de {fn(100 * self.p, 1)} cm, 2e + p = {fn(100 * (2 * self.e + self.p), 1)} cm"
                 + (f", {m} patamar" + ("es" if m > 1 else "") if m else "") + ".")
        fora = [nome for nome, x, (a, b) in zip(("o espelho", "o piso", "2e + p"), (self.e, self.p, 2 * self.e + self.p), CONFORTO)
                if not a - 5e-4 <= x <= b + 5e-4]
        return texto + (f" Fora da faixa da NBR 9050: {', '.join(fora)}." if fora else "")


def _lances(n: int, m: int) -> list[int]:
    """Os espelhos de cada lance, com os maiores embaixo."""
    base, resto = divmod(n, m + 1)
    return [base + (k < resto) for k in range(m + 1)]


def _espelhos(v: dict, H: float, corre, patamares: int | None) -> tuple[int, int]:
    """(espelhos, patamares). `corre(n, m)`: o piso do degrau."""
    def serve(n, m) -> bool:
        return n >= 2 * (m + 1) and corre(n, m) >= PISO_MINIMO - 1e-9 and ESPELHOS[0] - 1e-9 <= H / n <= ESPELHOS[1] + 1e-9

    def passa_do_lance(n, m) -> bool:
        return max(_lances(n, m)) * H / n > v["lance_maximo"] + 1e-6
    quais = [v["espelhos"]] if v["espelhos"] else range(2, 400)
    for m in range(40) if patamares is None else (patamares,):
        cabem = [n for n in quais if serve(n, m) and (patamares is not None or not passa_do_lance(n, m))]
        if cabem:
            return min(cabem, key=lambda n: (abs(2 * H / n + corre(n, m) - IDEAL), n)), m
    raise ConjuntoInvalido(f"não cabe escada aqui: o piso passa de {100 * PISO_MINIMO:.0f} cm e o espelho fica entre {100 * ESPELHOS[0]:.0f} e "
                           f"{100 * ESPELHOS[1]:.0f} cm. Afaste o pé, mude os espelhos ou os patamares")


def resolver(c, v: dict, edificio=None) -> Escada:
    pe, topo = (np.array(p, float) for p in c.pontos)
    if v["subida"] == cj.PELA_ALTURA:
        topo[2] = pe[2] + v["altura"]
    if topo[2] < pe[2]:
        pe, topo = topo, pe
    H = float(topo[2] - pe[2])
    if H < 0.30:
        raise ConjuntoInvalido("marque o pé e o topo da escada, com pelo menos 30 cm de desnível entre eles")
    d = (topo - pe) * (1.0, 1.0, 0.0)
    L = float(np.linalg.norm(d))
    if L < 0.20:
        raise ConjuntoInvalido("o pé e o topo da escada estão na mesma prumada")
    d /= L
    w = np.array([-d[1], d[0], 0.0])
    larg = v["largura"]
    y0 = {cj.NO_CENTRO: 0.0, cj.NA_ESQUERDA: -larg / 2, cj.NA_DIREITA: larg / 2}[v["linha"]]
    apoio = _apoio(edificio, set(c.barras.values()), topo + y0 * w, d, larg) if edificio is not None else None
    chega = float(topo @ d) + (apoio.face if apoio else 0.0)               # ao longo de d, na origem do edifício
    patamares = None if v["patamares"] == cj.AUTOMATICO else 0 if v["patamares"] == cj.SEM_PATAMAR else int(v["patamares"])
    ultimo, Lp = v["ultimo"], v["patamar"]
    pisos = (lambda n: n) if ultimo else (lambda n: n - 1)
    if v["medida"] == cj.PELO_PISO:
        n, m = _espelhos(v, H, lambda _n, _m: v["piso"], patamares)
        p = v["piso"]
        L = (pisos(n) - m) * p + m * Lp
        pe = pe + (chega - L - float(pe @ d)) * d                          # a face de cima fica; o pé anda
    else:
        L = chega - float(pe @ d)
        n, m = _espelhos(v, H, lambda n, m: (L - m * Lp) / max(1, pisos(n) - m), patamares)
        p = (L - m * Lp) / (pisos(n) - m)
    if m and Lp <= p + 0.05:
        raise ConjuntoInvalido("o patamar é mais curto que um degrau")
    lances, e = _lances(n, m), H / n
    em = set(np.cumsum(lances)[:-1].tolist())
    degraus, x = [], 0.0
    for k in range(1, pisos(n) + 1):
        comp = Lp if k in em else p
        degraus.append(Degrau(k, x, comp, k * e, k in em))
        x += comp
    s = Escada(pe, d, w, H, L, n, e, p, degraus, lances, _frente(v) / 1000, v["bocel"], larg, y0, None)
    if apoio is not None:
        muda = chega - float(pe @ d) - apoio.face                          # do topo marcado ao pé
        s.apoio = Apoio(apoio.id, *(a + muda for a in (apoio.face, apoio.alma, apoio.eixo)), apoio.topo, apoio.fundo, apoio.livre, apoio.aco)
    _eixo_da_longarina(s, ultimo)
    return s


def _piso_do_degrau(v: dict) -> float:
    """mm, a espessura do piso."""
    return ps.altura_da_grade(v["grade"]) if v["degrau"] == cj.DE_GRADE else v["espessura"]


def _frente(v: dict) -> float:
    """mm: a pedida ou a que deixa o parafuso passar por baixo do piso com 1,25 ø até as bordas. Na grade as frentes levam quase toda a carga
    concentrada, e a altura não desce de 70 mm."""
    if v["prender"] != cj.PARAFUSADO:
        return max(v["frente"], FRENTE_DA_GRADE if v["degrau"] == cj.DE_GRADE else 0.0)
    from estructo.aco.fabricacao import PARAFUSOS
    minima = FRENTE_DA_GRADE if v["degrau"] == cj.DE_GRADE else 0.0
    return max(v["frente"], minima, _acima(_piso_do_degrau(v) + 2.5 * PARAFUSOS[v["diametro"]][0]))


def _eixo_da_longarina(s: Escada, ultimo: bool) -> None:
    """O eixo passa pelo meio do degrau: no lance, na inclinação dele; no patamar e no degrau no nível do piso, em nível."""
    u0, meia, fim = (s.p - s.bocel) / 2, s.alt / 2, s.apoio.eixo if s.apoio else s.L
    s.nos = [(u0 - (s.e - meia) / s.rampa, 0.0)]
    s.trechos = [("lance", 0)]
    k = 0
    for g in s.degraus:
        if g.patamar:
            s.nos += [(g.x + u0, g.z - meia), (g.x + g.comprimento + u0 - s.p, g.z - meia)]
            s.trechos += [("patamar", k), ("lance", k + 1)]
            k += 1
    if ultimo:
        s.nos += [(s.degraus[-1].x + u0, s.H - meia), (fim, s.H - meia)]
        s.trechos.append(("chegada", 0))
    else:
        s.nos.append((fim, s.H - meia + (fim - s.L - u0) * s.rampa))


# --- a viga de cima -------------------------------------------------------------------------------------------------
def _apoio(edificio, minhas: set, topo, d, larg: float) -> Apoio | None:
    """A viga ou barra horizontal, perpendicular à escada, em que o ponto do topo cai ou encosta. As distâncias saem do ponto marcado."""
    from shapely.geometry import LineString, Polygon

    from estructo.geometria.pecas_de_aco import prismas
    from estructo.geometria.solidos import solidos_da_viga
    raio = LineString([(topo - 1.5 * d)[:2], (topo + 1.5 * d)[:2]])
    achados = []

    def tentar(ident, contorno, z0, z1, aco):
        corte = Polygon(contorno).intersection(raio)
        if corte.is_empty or corte.geom_type != "LineString" or corte.length < 1e-3:
            return
        t = sorted(float((np.array(q) - topo[:2]) @ d[:2]) for q in corte.coords)
        if t[0] - 0.05 <= 0.0 <= t[-1] + 0.05 and z1 - 0.10 <= topo[2] <= z1 + 0.35:
            achados.append((abs(topo[2] - z1), abs(t[0]), ident, t[0], t[-1], z0, z1, aco))
    for pav in edificio.pavimentos:
        for viga in pav.vigas:
            if not any(math.dist(topo[:2], q[:2]) < 60.0 for q in viga.pontos):
                continue
            for q in solidos_da_viga(edificio, viga, pav.id):
                tentar(viga.id, q.contorno, q.z0, q.z1, bool(viga.perfil))
    for b in edificio.barras_metalicas:
        if b.id in minhas or b.funcao in bm.DA_ESCADA or abs(b.fim[2] - b.inicio[2]) > 0.01 * b.comprimento:
            continue
        p = perfil(b.perfil)
        (_x, lado, _a), a, c = bm.eixos_locais(b.inicio, b.fim), np.array(b.inicio[:2]), np.array(b.fim[:2])
        meia = np.array(lado[:2]) * p.b / 2000
        tentar(b.id, [a - meia, c - meia, c + meia, a + meia], b.inicio[2] - p.h / 2000, b.inicio[2] + p.h / 2000, True)
    if not achados:
        return None
    _z, _t, ident, face, fim, z0, z1, aco = min(achados)
    saida = Apoio(ident, face, face, (face + fim) / 2, z1, z0, (z0, z1), aco)
    if aco:
        meio = topo + (face - 0.05) * d
        q = next((q for q in prismas(edificio, {ident}, inteiras=True) if q.trechos((*meio[:2], (z0 + z1) / 2), d)), None)
        if q is None or abs(float(q.R[:, 0] @ d)) > math.sin(math.radians(2.0)):
            return None                                      # chega de viés: a ligação fica com quem projeta
        saida.alma = face - 0.05 + q.trechos((*meio[:2], (z0 + z1) / 2), d)[0][0]
        p = perfil(q.nome)
        if saida.alma > face + 0.004:
            saida.livre = (z0 + p.tf / 1000, z1 - p.tf / 1000)
    return saida


# --- as peças -------------------------------------------------------------------------------------------------------
def escada(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v, edificio), _Barras()
    saida.feito, saida.resumo = Feito(), s.resumo
    saida.feito.de_fora = {s.apoio.id} if s.apoio is not None and s.apoio.aco else set()                   # a chapa do topo se solda na viga
    try:
        _montar(s, v, saida)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    return saida


def _montar(s: Escada, v: dict, saida: _Barras) -> None:
    f, p = saida.feito, perfil(v["longarina"])
    if p.forma not in FORMAS:
        raise ConjuntoInvalido("Longarinas: use um perfil U, U enrijecido ou I")
    cos = s.p / math.hypot(s.e, s.p)
    seno = s.rampa * cos
    util = (p.h - (2 * p.tf if p.forma == "I" else 0.0)) / 1000
    pede = (s.p + s.bocel) * seno + s.alt * cos
    if pede > util + (2 * PASSA if p.forma != "I" else 0.0) + 1e-6:
        raise ConjuntoInvalido(f"o degrau pede {1000 * pede:.0f} mm de longarina e o {v['longarina']} tem {1000 * util:.0f}: use um perfil mais alto")
    # do eixo do perfil à face da alma em que o degrau encosta: as costas do U; no I, um lado da alma
    ate_a_face = p.b / 2000 if p.forma != "I" else p.tw / 2000
    lados = (("E", 1, 0.0), ("D", -1, math.pi if p.forma != "I" else 0.0))
    y = s.largura / 2 + ate_a_face
    _degraus(s, v, f)
    cargas = _cargas(s, v, f)
    travessas = _patamares(s, v, saida, y)
    ultimo = len(s.trechos)
    for letra, lado, giro in lados:
        chaves = []
        for i, ((x0, z0), (x1, z1)) in enumerate(zip(s.nos, s.nos[1:]), 1):
            a, b, chave = s.ponto(x0, lado * y, z0), s.ponto(x1, lado * y, z1), f"L{letra}{i}"
            g, q = cargas.get(s.trechos[i - 1], (0.0, 0.0))
            saida.por(chave, a, b, v["longarina"], bm.LONGARINA_DE_ESCADA, (i == 1, i == ultimo), carga_permanente=round(g / math.dist(a, b), 6),
                      carga_variavel=round(q / math.dist(a, b), 6))
            if chave not in saida:
                raise ConjuntoInvalido("um trecho da longarina ficou curto demais: mude o último degrau ou o topo")
            saida[chave].angulo = giro
            chaves.append(chave)
        for i, (de, para) in enumerate(zip(chaves, chaves[1:]), 1):          # a esquadria no meio do ângulo
            J, u1, u2 = np.array(saida[de].fim), _rumo(saida[de]), _rumo(saida[para])
            n = (u1 + u2) / np.linalg.norm(u1 + u2)
            f.cortar(de, J, J + ALEM * u1, n)
            f.cortar(para, J + CORTE * u2, J - ALEM * u2, n)
            f.soldar(f"SE{letra}{i}", de, [para], {"perna": 0.0, "lados": ps.CONTORNO})
        _prender_degraus(s, v, saida, letra, lado, chaves)
        for i, ks in travessas.items():
            f.soldar(f"ST{letra}{i + 1}", chaves[i], ks, {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        _pe(s, v, f, p, chaves[0], letra, lado * y, _rumo(saida[chaves[0]]), giro)
        _topo(s, v, f, saida, p, chaves[-1], letra, lado, y)
    if s.apoio is None:
        saida.avisos.append("nenhuma viga perpendicular no topo: a longarina ficou solta ali.")


def _rumo(b) -> np.ndarray:
    u = np.array(b.fim, float) - np.array(b.inicio, float)
    return u / np.linalg.norm(u)


def _tira(f, chave: str, s: Escada, x0: float, x1: float, y0: float, y1: float, z: float, t: float, aco: str, grade: str = "",
          patamar: bool = False) -> None:
    """Chapa deitada com a face de cima em `z`. A grade tem as barras portantes de longarina a longarina no degrau e, no patamar, de travessa a
    travessa."""
    O = s.ponto(x0, y0, z - t / 2000)
    f.chapa(chave, O, *((s.d, s.w, _ret(x1 - x0, y1 - y0)) if patamar else (s.w, s.d, _ret(y1 - y0, x1 - x0))), t, aco)
    f.chapas[chave].grade = grade


def _ret(a: float, b: float) -> list:
    return [(0.0, 0.0), (1000 * a, 0.0), (1000 * a, 1000 * b), (0.0, 1000 * b)]


def _degraus(s: Escada, v: dict, f) -> None:
    grade = v["degrau"] == cj.DE_GRADE
    t = _piso_do_degrau(v)
    parafusado = v["prender"] == cj.PARAFUSADO
    tl = v["t_lateral"] if parafusado else 0.0
    if s.alt < t / 1000 + 0.010:
        raise ConjuntoInvalido("a frente do degrau é mais baixa que o piso dele")
    for g in s.degraus:
        folga = FOLGA + tl / 1000 if parafusado and not g.patamar else 0.0
        y0, y1, nome = -s.largura / 2 + folga, s.largura / 2 - folga, f"{'PT' if g.patamar else 'DG'}{g.k}"
        tf = v["espessura"]
        x0, x1 = g.x - s.bocel, g.x + g.comprimento
        # na grade as frentes sobem até o piso, dos dois lados dela
        a, b, cima = (x0 + tf / 1000, x1 - tf / 1000, g.z) if grade else (x0, x1, g.z - t / 1000)
        fundo = s.fundo(g)
        canto = ENTALHE if fundo < x1 - 1e-6 else 0.0
        if canto and fundo - x0 < 0.12:
            raise ConjuntoInvalido("o último degrau é curto para a ligação do topo")
        _tira(f, nome, s, a, b, y0, y1, g.z, t, v["aco"], v["grade"] if grade else "", g.patamar)
        if canto:
            c, e, k = 1000 * (y1 - y0), 1000 * (fundo - a), 1000 * canto
            f.chapas[nome].contorno = [(round(x / 1000, 7), round(y / 1000, 7)) for x, y in (
                (0.0, 0.0), (c, 0.0), (c, e), (c - k, e), (c - k, 1000 * (b - a)), (k, 1000 * (b - a)), (k, e), (0.0, e))]
        juntas = []
        for sufixo, x in (("F", x0 + tf / 2000), ("T", x1 - tf / 2000)):
            alto = cima - (g.z - s.alt)
            fora = canto if sufixo == "T" else 0.0
            f.chapa(nome + sufixo, s.ponto(x, y0 + fora, g.z - s.alt), s.w, Z, _ret(y1 - y0 - 2 * fora, alto), tf, v["aco"])
            juntas.append(nome + sufixo)
        if parafusado and canto:                                         # a traseira não chega às laterais: outra fecha o degrau na ponta delas
            f.chapa(nome + "R", s.ponto(fundo - tf / 2000, y0, g.z - s.alt), s.w, Z, _ret(y1 - y0, g.z - t / 1000 - (g.z - s.alt)), tf, v["aco"])
            juntas.append(nome + "R")
        if parafusado and not g.patamar:
            for sufixo, lado in (("E", 1), ("D", -1)):
                f.chapa(nome + sufixo, s.ponto(x0, lado * (s.largura / 2 - FOLGA - tl / 2000), g.z - s.alt), s.d, Z, _ret(fundo - x0, s.alt), tl, v["aco"])
                juntas.append(nome + sufixo)
        f.soldar("S" + nome, nome, juntas, {"perna": _perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
        if parafusado and not g.patamar:                                 # sem isto a lateral trabalha em balanço, só presa ao piso (D-3723)
            for lado in "ED":
                f.soldar(f"SL{g.k}{lado}", nome + lado, [nome + x for x in ("FR" if canto else "FT")], {"perna": _perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)


def _perna(v: dict, na_longarina: bool = False) -> float:
    """mm: os filetes do degrau levam o que a chapa escoando manda (D-3723), e não só a perna mínima; soldado direto na longarina, a espessura dela."""
    from estructo.aco.ligacoes import perna_minima
    minima, pedida = perna_minima(v["espessura"]), math.ceil((1.0 if na_longarina else 0.75) * v["espessura"] - 1e-9)
    if v["degrau"] == cj.DE_GRADE:                                       # as portantes, mais finas, não acompanham
        pedida = min(pedida, math.floor(ps.medidas_da_grade(v["grade"])[1]))
    return max(minima, pedida)


def _cargas(s: Escada, v: dict, f) -> dict:
    """(tipo, índice) do trecho → (permanente, variável) em kN na barra de cada lado: a metade do que está nos degraus dele."""
    saida, k = {}, 0
    for g in s.degraus:
        if g.patamar:
            k += 1
            continue
        nome = f"DG{g.k}"
        area = g.comprimento * s.largura
        fixa = peso([c for n, c in f.chapas.items() if n == nome or n[:-1] == nome and n[-1] in "FTEDR"]) + area * v["permanente"]
        antes = saida.get(("lance", k), (0.0, 0.0))
        saida[("lance", k)] = (antes[0] + fixa / 2, antes[1] + area * v["variavel"] / 2)
    return saida


def peso(chapas) -> float:
    """kN."""
    from estructo.aco.materiais import PESO_ESPECIFICO
    return sum(c.area * c.espessura / 1000 * c.cheio for c in chapas) * PESO_ESPECIFICO


def _patamares(s: Escada, v: dict, saida: _Barras, y: float) -> dict[int, list[str]]:
    """Trecho da longarina → as travessas que chegam nele e levam o piso do patamar."""
    f, p, feitas = saida.feito, perfil(v["travessa"]), {}
    if p.forma == "L":
        raise ConjuntoInvalido("Travessas do patamar: use um perfil U, I ou tubo")
    for i, (tipo, k) in enumerate(s.trechos):
        if tipo != "patamar":
            continue
        g = [g for g in s.degraus if g.patamar][k]
        piso = f.chapas[f"PT{g.k}"].espessura / 1000
        meia, z = p.b / 2000, g.z - piso - p.h / 2000
        x0, x1 = g.x + meia, s.nos[i + 1][0] - meia
        if x1 - x0 < 0.05:
            raise ConjuntoInvalido("o patamar é curto para as travessas: aumente o comprimento dele")
        baixo = (perfil(v["longarina"]).h / 2000) * math.hypot(1.0, s.rampa)
        if z - p.h / 2000 < min(s.eixo(x0), s.eixo(x1)) - baixo:
            raise ConjuntoInvalido("a travessa do patamar passa por baixo da longarina: use uma mais baixa")
        n = max(2, cj._partes(x1 - x0, v["vao_piso"]) + 1)  # noqa: SLF001
        xs = [x0 + (x1 - x0) * j / (n - 1) for j in range(n)]
        limites = [g.x, *((a + b) / 2 for a, b in zip(xs, xs[1:])), g.x + g.comprimento]
        fixa = peso([f.chapas[f"PT{g.k}{t}"] for t in ("", "F", "T")]) / g.comprimento / s.largura + v["permanente"]
        chaves = []
        for j, (x, a, b) in enumerate(zip(xs, limites, limites[1:]), 1):
            chave, h = f"T{g.k}.{j}", s.eixo(x)
            A, B = s.ponto(x, -y, h), s.ponto(x, y, h)
            faixa = (b - a) * s.largura / (2 * y)                 # a barra vai de eixo a eixo e a carga, só na largura livre
            saida.por(chave, A, B, v["travessa"], bm.TRAVESSA_DE_ESCADA, carga_permanente=round(faixa * fixa, 6),
                      carga_variavel=round(faixa * v["variavel"], 6))
            for ponta, fora in ((0, -1), (1, 1)):
                f.desvios.append((chave, ponta, tuple((z - h) * Z)))
                f.cortar(chave, s.ponto(x, fora * s.largura / 2, z), s.ponto(x, fora * (y + 0.05), z), fora * s.w)
            chaves.append(chave)
            feitas.setdefault(s.trecho(x), []).append(chave)
        f.soldar(f"SP{g.k}", f"PT{g.k}", chaves, {"perna": 0.0, "lados": ps.DOIS_LADOS})
    return feitas


def _prender_degraus(s: Escada, v: dict, saida: _Barras, letra: str, lado: int, chaves) -> None:
    f, soldadas = saida.feito, {}
    for g in s.degraus:
        if g.patamar:
            continue
        if v["prender"] != cj.PARAFUSADO:
            aqui, fim = chaves[s.trecho(g.x + (g.comprimento - s.bocel) / 2)], g.x + g.comprimento
            pecas = soldadas.setdefault(aqui, [])
            pecas += [f"DG{g.k}", f"DG{g.k}F"]
            if g is not s.degraus[-1]:
                pecas.append(f"DG{g.k}T")
            # no último, a traseira cai na chegada ou passa da ponta da longarina
            elif s.fundo(g) > fim - 1e-6 and (s.apoio is None or fim < s.apoio.face - v["t_topo"] / 1000 + 1e-6):
                soldadas.setdefault(chaves[s.trecho(fim)], []).append(f"DG{g.k}T")
            continue
        x0, x1 = g.x - s.bocel, s.fundo(g)
        z = g.z - (_piso_do_degrau(v) / 1000 + s.alt) / 2
        lugares = [s.ponto(x, lado * s.largura / 2, z) for x in (x0 + 0.045, x1 - 0.045)]
        f.parafusar(f"P{letra}{g.k}", lugares, lado * s.w, {"diametro": v["diametro"], "classe": "ASTM A325"})
    for chave, pecas in soldadas.items():
        f.soldar(f"SD{chave[1:]}", chave, pecas, {"perna": _perna(v, True), "lados": ps.DOIS_LADOS})


def _pe(s: Escada, v: dict, f, p, chave: str, letra: str, y: float, rumo, giro: float) -> None:
    if v["pe"] == cj.SEM_CHAPA:
        return
    t, graute = v["t_pe"], v["graute"]
    z = (t + graute) / 1000
    x = s.nos[0][0]
    a = np.array([x, 0.0]) + z / s.rampa * np.array([1.0, s.rampa])          # o eixo na face de cima da placa
    f.cortar(chave, s.ponto(a[0], y, a[1]), s.ponto(a[0], y, a[1]) - ALEM * rumo, -Z)
    meia, sobra = p.h / 2000 / float(rumo[2]), 0.060
    larg = max(_acima(p.b + 60.0), 150.0)
    comp = _acima(2000 * (meia + sobra), 10.0)
    furos = [(i * (comp / 2 - 30.0), j * (larg / 2 - 35.0)) for i in (-1, 1) for j in (-1, 1)]
    centro = s.ponto(a[0], y, z - t / 2000)
    f.chapa(f"PB{letra}", centro, s.d, s.w, [(-comp / 2, -larg / 2), (comp / 2, -larg / 2), (comp / 2, larg / 2), (-comp / 2, larg / 2)], t, v["aco"])
    f.soldar(f"SB{letra}", chave, [f"PB{letra}"], {"perna": 0.0, "lados": ps.CONTORNO})
    _chumbar(f, f"CB{letra}", [centro + (i * s.d + j * s.w + t / 2 * Z) / 1000 for i, j in furos], -Z, v, graute)


def _chumbar(f, chave: str, lugares, direcao, v: dict, graute: float = 0.0) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["chumbador"]][0]
    f.parafusar(chave, lugares, direcao, {"diametro": v["chumbador"], "classe": "Do catálogo"}, tipo=ps.PARABOLT, embutimento=_acima(6 * d, 10.0),
                graute=float(graute))


def _acima(x: float, passo: float = 5.0) -> float:
    return passo * math.ceil(x / passo - 1e-9)


def _topo(s: Escada, v: dict, f, saida: _Barras, p, chave: str, letra: str, lado: int, y: float) -> None:
    """Na viga de aço, uma chapa soldada na alma dela e parafusada na da longarina; na de concreto, chapa de topo chumbada na face."""
    q = s.apoio
    if q is None:
        return
    rumo, z0 = _rumo(saida[chave]), float(s.O[2])
    inclina = rumo[2] / math.hypot(rumo[0], rumo[1])

    def no_eixo(x):
        return s.ponto(x, lado * y, s.eixo(x))
    if not q.aco:
        t = v["t_topo"]
        x = q.face - t / 1000
        f.cortar(chave, no_eixo(x), no_eixo(x) + ALEM * rumo, s.d)
        meia = p.h / 2000 * math.hypot(1.0, inclina) + abs(inclina) * t / 1000
        alto, baixo = min(q.topo - z0, s.eixo(x) + meia + 0.02), s.eixo(x) - meia - 0.02
        larg = _acima(p.b + 2 * 70.0)
        if alto - baixo < 0.12:
            saida.avisos.append("a viga de cima não tem face para a chapa do topo.")
            return
        f.chapa(f"CT{letra}", s.ponto(x + t / 2000, lado * y, baixo), s.w, Z,
                [(-larg / 2, 0.0), (larg / 2, 0.0), (larg / 2, 1000 * (alto - baixo)), (-larg / 2, 1000 * (alto - baixo))], t, v["aco"])
        f.soldar(f"SC{letra}", chave, [f"CT{letra}"], {"perna": 0.0, "lados": ps.CONTORNO})
        _chumbar(f, f"CC{letra}", [s.ponto(x, lado * y + j * (larg / 2 - 35.0) / 1000, z) for z in (baixo + 0.05, alto - 0.05) for j in (-1, 1)], s.d, v)
        return
    x = q.face - FOLGA_NO_TOPO
    f.cortar(chave, no_eixo(x), no_eixo(x) + ALEM * rumo, s.d)
    da_alma = p.tw / 1000 + s.largura / 2                                   # a face de fora da alma, onde a chapa encosta
    t, borda = v["t_topo"], BORDA_NO_TOPO
    furo = x - borda
    cabe = (p.h / 2000 - (p.tf + 8.0) / 1000) * math.hypot(1.0, inclina)
    alto = min(q.livre[1] - z0 - 0.005, s.eixo(furo) + cabe - abs(inclina) * borda)
    baixo = max(q.livre[0] - z0 + 0.005, s.eixo(furo) - cabe + abs(inclina) * borda)
    n = 2 if alto - baixo < 0.20 else 3
    if alto - baixo < 0.115:
        saida.avisos.append("a longarina passa por cima ou por baixo da viga do topo: a ligação dali não foi criada.")
        return
    meio, comp = s.ponto(q.alma, lado * (da_alma + t / 2000), baixo), 1000 * (q.alma - furo + borda)
    f.chapa(f"CT{letra}", meio, s.d, Z, [(-comp, 0.0), (0.0, 0.0), (0.0, 1000 * (alto - baixo)), (-comp, 1000 * (alto - baixo))], t, v["aco"])
    f.soldar(f"SC{letra}", q.id, [f"CT{letra}"], {"perna": 0.0, "lados": ps.DOIS_LADOS})
    zs = [baixo + borda + (alto - baixo - 2 * borda) * j / (n - 1) for j in range(n)]
    f.parafusar(f"PT{letra}", [s.ponto(furo, lado * da_alma, z) for z in zs], -lado * s.w, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})


# --- para o guarda-corpo ---------------------------------------------------------------------------------------------
def falta_no_topo(c, edificio) -> dict[str, float]:
    """id da longarina de cima de cada lado → m, em planta, do fim do aço dela ao fim do eixo, que vai até a viga."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    s = resolver(c, v, edificio)
    if s.apoio is None:
        return {}
    falta = s.apoio.eixo - s.apoio.face + (FOLGA_NO_TOPO if s.apoio.aco else v["t_topo"] / 1000)
    return {i: falta for k, i in c.barras.items() if k in (f"LE{len(s.trechos)}", f"LD{len(s.trechos)}")}


def cota_de_chegada(c, edificio) -> dict[str, float]:
    """id da longarina de cima de cada lado → cota do piso em que a escada chega."""
    s = resolver(c, cj.conferir(cj.ESCADA, c.parametros), edificio)
    return {i: float(s.O[2]) + s.H for k, i in c.barras.items() if k in (f"LE{len(s.trechos)}", f"LD{len(s.trechos)}")}


def passo_dos_degraus(edificio) -> dict[str, float]:
    """id da longarina de lance → m, na inclinação, entre os degraus que a travam, nas escadas com a opção «Travam a longarina» (D-3631)."""
    saida = {}
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.ESCADA and cj.conferir(cj.ESCADA, c.parametros)["travam"]:
            try:
                s = resolver(c, cj.conferir(cj.ESCADA, c.parametros), edificio)
            except ConjuntoInvalido:                         # a viga do topo mudou e a escada ainda não: sem travamento, a favor da segurança
                continue
            saida.update({i: math.hypot(s.p, s.e) for k, i in c.barras.items() if k[0] == "L" and s.trechos[int(k[2:]) - 1][0] == "lance"})
    return saida


def piso_nas_longarinas(c, edificio) -> dict[str, float]:
    """id da longarina → m, na vertical, do eixo dela à linha em que se pisa: as bordas dos degraus no lance, o piso no patamar."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    s = resolver(c, v, edificio)
    alturas = {"lance": s.alt / 2 + s.e / 2 * (1 + s.bocel / s.p)}
    return {i: alturas.get(s.trechos[int(k[2:]) - 1][0], s.alt / 2) for k, i in c.barras.items() if k[:2] in ("LE", "LD")}
