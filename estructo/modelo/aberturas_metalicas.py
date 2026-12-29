"""Portas e janelas no fechamento do edifício metálico (MET.20h, D-3362): a verga, o peitoril e as ombreiras. Sem Qt.

A abertura é uma macro à parte, com o retângulo dela na parede. O fechamento lê o retângulo e corta nele as longarinas e as correntes
(`macros_secundarias`); aqui saem as peças em volta do vão. O vento na folha está em `analitico.vento_paredes`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras, _escalar, _soma, _unitario

NA_PAREDE = 0.05             # m: folga entre o plano da abertura e o da parede
NO_PONTO = 0.02              # m: o mesmo ponto
NO_APOIO = 0.15              # m: a ombreira a menos disto do pilar ou montante é ele mesmo
JUNTO = 0.10                 # m: a longarina a menos disto da verga ou do peitoril dá lugar a eles
MENOR = 0.30                 # m: largura e altura mínimas do vão


@dataclass(frozen=True)
class Vao:
    """O retângulo da abertura na parede."""
    nome: str
    id: str                                   # da macro
    p: cj.Ponto3                              # canto de baixo, à esquerda
    u: cj.Ponto3
    largura: float
    altura: float
    v: dict                                   # os parâmetros da macro
    contorno: tuple = ()                      # AS.9z3: os vértices do vão poligonal, em (ao longo, para cima) a partir de `p`

    @cached_property
    def area(self) -> float:
        """m² de telha que faltam."""
        from shapely.geometry import Polygon
        return Polygon(self.contorno).area if self.contorno else self.largura * self.altura

    @property
    def vento_na_verga(self) -> bool:
        """Se o vento do vão vai à verga e ao peitoril. No poligonal sem folha, vai: a telha que sobra entre ele e as peças em volta se prende nelas (AS.9z3)."""
        return self.v["folha"] == cj.FOLHA_EM_PE or bool(self.contorno) and self.v["folha"] != cj.FOLHA_NOS_LADOS

    def na_parede(self, pe, u):
        """O polígono do vão em (ao longo da parede que começa em `pe`, cota)."""
        from shapely.geometry import Polygon
        x, sinal = _escalar([a - b for a, b in zip(self.p, pe)], u), _escalar(self.u, u)
        return Polygon([(x + sinal * q, self.z0 + z) for q, z in self.contorno or ((0.0, 0.0), (self.largura, 0.0), (self.largura, self.altura), (0.0, self.altura))])

    @property
    def z0(self) -> float:
        return self.p[2]

    @property
    def z1(self) -> float:
        return self.p[2] + self.altura

    @property
    def q(self) -> cj.Ponto3:
        return _soma(self.p, (self.largura, self.u))

    @property
    def inteira(self) -> bool:
        return self.v["ombreiras"] == cj.INTEIRAS

    @property
    def dominante(self) -> bool:
        """Se conta como abertura dominante na pressão interna (NBR 6123:2023, 6.3.2.1 c)."""
        return self.v["folha"] == cj.SEM_FOLHA or bool(self.v["aberta"])


def vaos(aberturas) -> list[Vao]:
    """Um por repetição de cada macro de abertura."""
    saida = []
    for c in aberturas:
        if c.tipo != cj.ABERTURA or len(c.pontos) != 4 and len(c.pontos) < 7:
            continue
        v = {**cj.padroes(cj.ABERTURA), **c.parametros}
        a, b, _topo_b, topo_a = c.pontos[:4]
        if min(math.dist(a, b), math.dist(a, topo_a)) < 0.05 or abs(a[2] - b[2]) > NA_PAREDE or math.dist(a[:2], topo_a[:2]) > NA_PAREDE:
            raise ConjuntoInvalido("marque dois cantos opostos do vão, numa vista de pé")
        u, marcada = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), math.dist(a[:2], b[:2])
        largura, altura = v["largura"] or marcada, v["altura"] or topo_a[2] - a[2]
        if min(largura, altura) < MENOR:
            raise ConjuntoInvalido("a abertura tem pelo menos 30 cm de largura e de altura")
        contorno = _contorno(c, a, u, largura / marcada, altura / (topo_a[2] - a[2]))
        pe = _soma(a, (v["andar"] + (marcada - largura) / 2, u), (v["subir"], (0.0, 0.0, 1.0)))
        n = _unitario(c.normal) if v["quantidade"] > 1 else (0.0, 0.0, 0.0)
        for r in range(v["quantidade"]):
            nome = f"{c.nome}.{r + 1}" if v["quantidade"] > 1 else c.nome
            saida.append(Vao(nome, c.id, _soma(pe, (r * v["afastamento"], n)), u, largura, altura, v, contorno))
    return saida


def _contorno(c, a, u, em_x: float, em_z: float) -> tuple:
    if len(c.pontos) == 4:
        return ()
    from shapely.geometry import Polygon
    q = tuple((em_x * _escalar([p - o for p, o in zip(w, a)], u), em_z * (w[2] - a[2])) for w in c.pontos[4:])
    if not (forma := Polygon(q)).is_valid or forma.area < MENOR ** 2 / 2:
        raise ConjuntoInvalido("o contorno da abertura se cruza ou é pequeno demais: marque os vértices em volta dela")
    return q


def na_parede(vao: Vao, pe, u, largura: float) -> tuple[float, float] | None:
    """O trecho [x0, x1] que o vão ocupa na parede que começa em `pe` e corre `largura` em `u`; None se ele não está nela."""
    n = (-u[1], u[0], 0.0)
    pontas = [[a - b for a, b in zip(q, pe)] for q in (vao.p, vao.q)]
    if any(abs(_escalar(d, n)) > NA_PAREDE for d in pontas):
        return None
    x0, x1 = sorted(_escalar(d, u) for d in pontas)
    return (x0, x1) if min(x1, largura) - max(x0, 0.0) > NA_PAREDE else None


def passa(p, q, x: tuple[float, float], z: tuple[float, float]) -> bool:
    """Se o segmento de p a q, em (ao longo da parede, cota), entra no retângulo (recorte de Liang-Barsky)."""
    t0, t1 = 0.0, 1.0
    for i, (de, ate) in enumerate((x, z)):
        d = q[i] - p[i]
        if abs(d) < 1e-9:
            if not de < p[i] < ate:
                return False
            continue
        s, t = sorted(((de - p[i]) / d, (ate - p[i]) / d))
        t0, t1 = max(t0, s), min(t1, t)
    return t1 - t0 > 1e-9


def atravessadas(edificio) -> list[str]:
    """Os avisos das barras que cruzam o vão de uma porta ou janela, como a diagonal do contraventamento."""
    saida = []
    for vao in vaos(edificio.conjuntos_metalicos):
        n, nomes = (-vao.u[1], vao.u[0], 0.0), []
        for b in edificio.barras_metalicas:
            d = [[a - o for a, o in zip(q, vao.p)] for q in (b.inicio, b.fim)]
            if all(abs(_escalar(w, n)) <= 0.30 for w in d) and passa(*((_escalar(w, vao.u), q[2]) for w, q in zip(d, (b.inicio, b.fim))),
                                                                     (NA_PAREDE, vao.largura - NA_PAREDE), (vao.z0 + NA_PAREDE, vao.z1 - NA_PAREDE)):
                nomes.append(b.nome)
        if nomes:
            saida.append(f"{vao.nome}: {', '.join(nomes[:8])} {'passam' if len(nomes) > 1 else 'passa'} pelo vão. Mude a abertura ou o contraventamento.")
    return saida


def lugar(fechamento, vao: Vao) -> tuple[float, float, float, float, float]:
    """(ao longo, cota, afastamento, largura, altura) do vão a partir do primeiro canto da parede."""
    a, b = fechamento.pontos[:2]
    u, d = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), [p - q for p, q in zip(vao.p, a)]
    return tuple(round(x, 3) + 0.0 for x in (_escalar(d, u), d[2], _escalar(d, (-u[1], u[0], 0.0)), vao.largura, vao.altura))


def conferir_apoios(pecas, barras, do_edificio) -> None:
    """Recusa a longarina, a verga ou a ombreira que ficaria com uma ponta no ar: cada ponta cai noutra peça, num pilar, numa viga ou na base."""
    apoiam = [b for b in barras if b.funcao not in (*bm.PASSAM, bm.CORRENTE)]
    a, u = np.array([b.inicio for b in apoiam]), np.array([np.subtract(b.fim, b.inicio) for b in apoiam])
    n2, onde = (u * u).sum(axis=1), {b.id: k for k, b in enumerate(apoiam)}
    for b in pecas:
        if b.funcao not in (bm.LONGARINA, bm.OMBREIRA):
            continue
        for p in (b.inicio, b.fim):
            t = np.clip(((np.array(p) - a) * u).sum(axis=1) / n2, 0.0, 1.0)
            longe = np.linalg.norm(np.array(p) - a - t[:, None] * u, axis=1)
            longe[onde[b.id]] = np.inf
            if longe.min() <= NO_PONTO or any(math.dist(p[:2], q) <= NO_APOIO for q in do_edificio["pilares"]) or \
                    b.funcao == bm.OMBREIRA and p[2] <= do_edificio["base"] + NA_PAREDE or na_viga(p, do_edificio["vigas"]):
                continue
            raise ConjuntoInvalido(f"{b.nome} ficaria com uma ponta sem apoio; mude a abertura, ou escolha ombreiras do pé ao alto da parede num vão que o "
                                   "fechamento cubra")


def na_viga(p, vigas) -> bool:
    """`vigas`: (ponta, ponta, cota do topo, altura)."""
    for i, j, cota, h in vigas:
        comp = math.dist(i, j)
        if comp > NO_PONTO and -h - NA_PAREDE <= p[2] - cota <= h / 2:
            t = min(1.0, max(0.0, ((p[0] - i[0]) * (j[0] - i[0]) + (p[1] - i[1]) * (j[1] - i[1])) / comp ** 2))
            if math.dist(p[:2], (i[0] + t * (j[0] - i[0]), i[1] + t * (j[1] - i[1]))) <= NA_PAREDE:
                return True
    return False


def na_macro(fechamento, vao: Vao) -> bool:
    """Se o vão cai numa das paredes do fechamento; no oitão a parede sobe até a cobertura."""
    a, b = fechamento.pontos[:2]
    v = {**cj.padroes(cj.FECHAMENTO), **fechamento.parametros}
    u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
    return vao.z1 > a[2] and (v["oitao"] or vao.z0 < fechamento.pontos[3][2]) and any(
        na_parede(vao, _soma(a, (1.0, desvio)), u, math.dist(a, b)) for _r, desvio in cj._repeticoes(v, fechamento.normal))  # noqa: SLF001


def abertura(c, v: dict, barras, paredes, pilares=()) -> _Barras:
    """A verga, o peitoril quando o vão não chega ao pé da parede, e as ombreiras até as longarinas vizinhas. As ombreiras do pé ao alto são do
    fechamento, que as conta como montantes."""
    saida = _Barras()
    todos = vaos([c])
    for r, vao in enumerate(todos, 1):
        prefixo = f"{r}|" if len(todos) > 1 else ""
        parede = next((f for f in paredes if na_macro(f, vao)), None)
        if parede is None:
            raise ConjuntoInvalido("lance antes o fechamento desta parede")
        pe = parede.pontos[0][2]
        if vao.z0 < pe - NA_PAREDE:
            raise ConjuntoInvalido("a abertura começa abaixo do pé da parede")
        n = (-vao.u[1], vao.u[0], 0.0)
        n = n if _escalar(n, parede.normal) >= 0 else tuple(-x for x in n)
        dela, apoios = set(parede.barras.values()), []       # os apoios: pilares e montantes, na mesma medida das longarinas
        for x, y in pilares:
            w = (x - vao.p[0], y - vao.p[1], 0.0)
            if abs(_escalar(w, n)) <= NA_PAREDE:
                apoios.append(_escalar(w, vao.u))
        linhas = []                                          # (cota, x0, x1) das longarinas da parede, medidas do canto do vão
        for b in barras:
            if b.funcao in (bm.MONTANTE, "Banzo", "Barra", bm.PILAR) and math.dist(b.inicio[:2], b.fim[:2]) <= NA_PAREDE \
                    and min(b.inicio[2], b.fim[2]) <= vao.z0 + NA_PAREDE and max(b.inicio[2], b.fim[2]) >= vao.z1 - NA_PAREDE:
                w = [a - o for a, o in zip(b.inicio, vao.p)]
                if abs(_escalar(w, n)) <= NA_PAREDE:
                    apoios.append(_escalar(w, vao.u))
            if b.id not in dela or b.funcao != bm.LONGARINA or abs(b.inicio[2] - b.fim[2]) > NA_PAREDE:
                continue
            d = [[a - o for a, o in zip(q, vao.p)] for q in (b.inicio, b.fim)]
            if all(abs(_escalar(w, n)) <= NA_PAREDE for w in d):
                linhas.append((b.inicio[2], *sorted(_escalar(w, vao.u) for w in d)))
        inteiras = [(z, x0, x1) for z, x0, x1 in linhas if x0 <= NO_APOIO and x1 >= vao.largura - NO_APOIO]
        acima = min((q for q in inteiras if q[0] > vao.z1 + JUNTO), default=None)
        abaixo = max((q for q in inteiras if q[0] < vao.z0 - JUNTO), default=None)
        if acima is None and not vao.inteira:
            raise ConjuntoInvalido("não há longarina de lado a lado acima da abertura; escolha ombreiras do pé ao alto da parede ou mude a abertura")
        # o vão que encosta no pilar ou no montante usa ele
        lados = [min((a for a in apoios if abs(a - x) <= NO_APOIO), key=lambda a, x=x: abs(a - x), default=None) for x in (0.0, vao.largura)]
        x0, x1 = (x if a is None else a for a, x in zip(lados, (0.0, vao.largura)))

        def ponto(x, z, vao=vao):
            return _soma((vao.p[0], vao.p[1], z), (x, vao.u))
        folha = v["peso"] * vao.area / vao.largura if v["folha"] != cj.SEM_FOLHA else 0.0
        folha += v["permanente"] * (vao.altura - vao.area / vao.largura)                # AS.9z3: a telha entre o polígono e as peças em volta
        com_peitoril = vao.z0 > pe + JUNTO
        telha = (acima[0] - vao.z1) / 2 if acima else 0.0
        saida.por(f"{prefixo}V", ponto(x0, vao.z1), ponto(x1, vao.z1), v["perfil"], bm.LONGARINA, (True, True), n,
                  carga_permanente=round(v["permanente"] * telha + (0.0 if com_peitoril else folha), 6))
        if com_peitoril:
            telha = (vao.z0 - abaixo[0]) / 2 if abaixo else vao.z0 - pe
            saida.por(f"{prefixo}P", ponto(x0, vao.z0), ponto(x1, vao.z0), v["perfil"], bm.LONGARINA, (True, True), n,
                      carga_permanente=round(v["permanente"] * telha + folha, 6))
        for k, x in enumerate((x0, x1)):
            if not vao.inteira and lados[k] is None:
                saida.por(f"{prefixo}O{k + 1}", ponto(x, abaixo[0] if abaixo and com_peitoril else pe), ponto(x, acima[0]), v["perfil_ombreira"], bm.OMBREIRA,
                          (True, True), n)
    return saida
