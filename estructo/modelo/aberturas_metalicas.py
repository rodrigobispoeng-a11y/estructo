"""Portas e janelas no fechamento do edifício metálico (MET.20h, D-3362): a verga, o peitoril e as ombreiras. Sem Qt.

A abertura é uma macro à parte, com o retângulo dela na parede. O fechamento lê o retângulo e corta nele as longarinas e as correntes
(`macros_secundarias`); aqui saem as peças em volta do vão. O vento na folha está em `analitico.vento_paredes`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras, _escalar, _soma, _unitario

NA_PAREDE = 0.05             # m: folga entre o plano da abertura e o da parede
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
        if c.tipo != cj.ABERTURA or len(c.pontos) != 4:
            continue
        v = {**cj.padroes(cj.ABERTURA), **c.parametros}
        a, b, _topo_b, topo_a = c.pontos
        if min(math.dist(a, b), math.dist(a, topo_a)) < 0.05 or abs(a[2] - b[2]) > NA_PAREDE or math.dist(a[:2], topo_a[:2]) > NA_PAREDE:
            raise ConjuntoInvalido("marque dois cantos opostos do vão, numa vista de pé")
        u, marcada = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), math.dist(a[:2], b[:2])
        largura, altura = v["largura"] or marcada, v["altura"] or topo_a[2] - a[2]
        if min(largura, altura) < MENOR:
            raise ConjuntoInvalido("a abertura tem pelo menos 30 cm de largura e de altura")
        pe = _soma(a, (v["andar"] + (marcada - largura) / 2, u), (v["subir"], (0.0, 0.0, 1.0)))
        n = _unitario(c.normal) if v["quantidade"] > 1 else (0.0, 0.0, 0.0)
        for r in range(v["quantidade"]):
            nome = f"{c.nome}.{r + 1}" if v["quantidade"] > 1 else c.nome
            saida.append(Vao(nome, c.id, _soma(pe, (r * v["afastamento"], n)), u, largura, altura, v))
    return saida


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


def na_macro(fechamento, vao: Vao) -> bool:
    """Se o vão cai numa das paredes do fechamento; no oitão a parede sobe até a cobertura."""
    a, b = fechamento.pontos[:2]
    v = {**cj.padroes(cj.FECHAMENTO), **fechamento.parametros}
    u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
    return vao.z1 > a[2] and (v["oitao"] or vao.z0 < fechamento.pontos[3][2]) and any(
        na_parede(vao, _soma(a, (1.0, desvio)), u, math.dist(a, b)) for _r, desvio in cj._repeticoes(v, fechamento.normal))  # noqa: SLF001


def abertura(c, v: dict, barras, paredes) -> _Barras:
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
        linhas = []                                          # (cota, x0, x1) das longarinas da parede, medidas do canto do vão
        for b in barras:
            if b.funcao != bm.LONGARINA or abs(b.inicio[2] - b.fim[2]) > NA_PAREDE:
                continue
            d = [[a - o for a, o in zip(q, vao.p)] for q in (b.inicio, b.fim)]
            if all(abs(_escalar(w, n)) <= NA_PAREDE for w in d):
                linhas.append((b.inicio[2], *sorted(_escalar(w, vao.u) for w in d)))
        inteiras = [(z, x0, x1) for z, x0, x1 in linhas if x0 <= NO_APOIO and x1 >= vao.largura - NO_APOIO]
        acima = min((q for q in inteiras if q[0] > vao.z1 + JUNTO), default=None)
        abaixo = max((q for q in inteiras if q[0] < vao.z0 - JUNTO), default=None)
        if acima is None and not vao.inteira:
            raise ConjuntoInvalido("não há longarina de lado a lado acima da abertura; escolha ombreiras do pé ao alto da parede ou mude a abertura")
        x0, x1 = 0.0, vao.largura
        no_apoio = [False, False]
        if perto := acima or abaixo:                         # o vão que encosta no pilar usa o pilar
            no_apoio = [abs(perto[1]) <= NO_APOIO, abs(perto[2] - vao.largura) <= NO_APOIO]
            x0, x1 = perto[1] if no_apoio[0] else x0, perto[2] if no_apoio[1] else x1

        def ponto(x, z, vao=vao):
            return _soma((vao.p[0], vao.p[1], z), (x, vao.u))
        folha = v["peso"] * vao.altura if v["folha"] != cj.SEM_FOLHA else 0.0
        com_peitoril = vao.z0 > pe + JUNTO
        telha = (acima[0] - vao.z1) / 2 if acima else 0.0
        saida.por(f"{prefixo}V", ponto(x0, vao.z1), ponto(x1, vao.z1), v["perfil"], bm.LONGARINA, (True, True), n,
                  carga_permanente=round(v["permanente"] * telha + (0.0 if com_peitoril else folha), 6))
        if com_peitoril:
            telha = (vao.z0 - abaixo[0]) / 2 if abaixo else vao.z0 - pe
            saida.por(f"{prefixo}P", ponto(x0, vao.z0), ponto(x1, vao.z0), v["perfil"], bm.LONGARINA, (True, True), n,
                      carga_permanente=round(v["permanente"] * telha + folha, 6))
        for k, x in enumerate((x0, x1)):
            if not vao.inteira and not no_apoio[k]:
                saida.por(f"{prefixo}O{k + 1}", ponto(x, abaixo[0] if abaixo and com_peitoril else pe), ponto(x, acima[0]), v["perfil_ombreira"], bm.OMBREIRA,
                          (True, True), n)
    return saida
