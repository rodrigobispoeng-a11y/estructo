"""A folha e as vistas dos desenhos da estrutura metálica (MET.22): textos, cotas, marcas, soldas e a peça projetada em arestas. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco.conjuntos_soldados import no_lugar, paredes_da_alma
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.cotas_metalica import comeco_da_chamada
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.geometria import abertura_na_alma as aa
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria.canto_do_recorte import arco
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import DesenhoPlanta

TIPO, APLICACAO, PASTA = "estrutura_metalica", "estrutura_metalica", "metalicas"
QUADRO = "Quadro de nós"
GABARITO = "gabarito"            # em `aplicacao`: o desenho em tamanho real da ponta do tubo (MET.34c)
ITEM = "item"                    # em `aplicacao`: o item do inventário («Plantas de montagem») de que o desenho faz parte
N_PERFIL, N_CHAPA, N_FURO, N_OCULTA, N_MARCA, N_CORTE, N_EIXO, N_QUADRO, N_CONCRETO, N_CHUMBADOR, N_SUBTITULO, N_SOLDA = (
    225, 232, 233, 240, 235, 241, 236, 242, 231, 234, 227, 237)
NIVEIS = ((N_PERFIL, "Perfis"), (N_CHAPA, "Chapas"), (N_FURO, "Furos e parafusos"), (N_OCULTA, "Linhas encobertas"),
          (N_MARCA, "Marcas das peças"), (N_CORTE, "Marcas dos cortes"), (N_EIXO, "Eixos"), (N_QUADRO, "Quadros e notas"),
          (N_CONCRETO, "Concreto e grout"), (N_CHUMBADOR, "Chumbadores"), (N_SOLDA, "Símbolos de solda"),
          (N_SUBTITULO, "Títulos das vistas"), (N_COTA, "Cotas e níveis"), (N_TITULO, "Título"))
MONTAGEM, LIGACOES, CONJUNTOS, CHAPAS = "met_montagem", "met_ligacoes", "met_conjuntos", "met_chapas"        # `gerar_folhas.SUFIXOS_FOLHA`
LISTAS = "met_lista"                                         # AS.2w: a lista de material sozinha, no fim
SUBTITULO_MM = 2.8
ESCALAS_DE_PLANTA = (50, 75, 100, 125, 150, 200, 250, 500)
ESCALAS_DE_PECA = (10, 15, 20, 25, 30, 40, 50, 75, 100)
PLANTA_MM, PECA_MM, BARRA_MM, PECA_ALTA_MM = (620.0, 420.0), 560.0, 260.0, 130.0       # o que o desenho pode ocupar no papel
ESCALA_DO_CORTE, ESCALA_DA_CHAPA, ESCALA_DA_LISTA = 10, 10, 10
COTA_1, COTA_2 = 4.0, 8.0            # afastamento das linhas de cota (em t = 2 mm de papel)
ENTRE_ACUMULADAS_MM = 2.9
ENTRE_ROTULOS_MM = 3.4
LINHA_MM = 5.0
TRACO_PONTO = (8.0, 1.5, 1.5, 1.5)   # mm de papel
PERTO_DO_EIXO = 0.30                 # m: a peça é do eixo
MESMO_GRUPO = 300.0                  # mm: chapas e furos do mesmo corte
QUEBRA = 0.65                        # do trecho de viga mostrado na ligação, em alturas do perfil


def _mm(v: float) -> str:
    v = round(v, 1)
    return f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ",")


def _dec(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _nivel(mm: float) -> str:
    return f"{mm / 1000:+.2f}".replace(".", ",").replace("+0,00", "±0,00").replace("-0,00", "±0,00")


def letra(n: int) -> str:
    return (letra(n // 26 - 1) if n >= 26 else "") + chr(65 + n % 26)


def _largura(texto: str, mm: float) -> float:
    return largura_do_texto(texto, mm)


class _Folha(sd._Folha):
    """A folha com um lugar e uma escala para as peças em mm: (x, y) em mm da peça."""

    def __init__(self, escala: int) -> None:
        super().__init__(escala)
        self.x0 = self.y0 = 0.0
        self.k = 1.0
        self.vistas: list[dict] = []              # MET.30: como as vistas fora da escala levam o desenho à peça (`desenho.cotas_metalica`)
        self.soldas_dos_cortes: dict[str, str] = {}             # {marca da chapa: id do símbolo da solda num corte}
        self.com_meio = False                     # MET.30b: as correntes escrevem o meio milímetro (12,5)
        self._desde = 0                           # o primeiro objeto feito na ampliação atual

    def texto(self, nivel, texto, centro, altura_mm=sd.TEXTO_MM, angulo=0.0, alinhar="centro") -> None:
        """Pela largura exata da letra: as tabelas e as chamadas ficam justas."""
        w = _largura(texto, altura_mm) * self.mm
        d = {"centro": -w / 2, "direita": -w}.get(alinhar, 0.0)
        super().texto(nivel, texto, (centro[0] + d * math.cos(angulo), centro[1] + d * math.sin(angulo)), altura_mm, angulo, "esquerda")

    def solda(self, nivel: int, alvo, joelho, espec: dict) -> None:
        """O símbolo de solda como um objeto só, com a ponta em `alvo`: o editor o arrasta inteiro."""
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Solda", id=dd._novo_id(), pontos=[tuple(map(float, alvo)), tuple(map(float, joelho))],
                                                                               conteudo=espec, altura_texto=sd.TEXTO_MM)))

    def caixa(self, objetos=None) -> tuple:
        """O símbolo de solda conta inteiro, com o trecho horizontal e a cauda, e não só a ponta e o joelho."""
        from estructo.aplicacoes.metalica_editor import caixa_da_marca
        lista = self.objetos if objetos is None else objetos
        soldas = [caixa_da_marca(o.anotacao, self.mm) for o in lista if o.anotacao is not None and o.anotacao.tipo == "Solda"]
        x0, y0, x1, y1 = zip(super().caixa(lista), *soldas)
        return min(x0), min(y0), max(x1), max(y1)

    def guardar_ampliada(self) -> None:
        """O que se desenhou com `k` diferente de 1 vira uma vista, para a cota do editor sair na medida da peça."""
        feitos = [c for o in self.objetos[self._desde:] for c in [dd.caixa_objeto(o)] if c is not None]
        if abs(self.k - 1.0) > 1e-9 and feitos:
            caixa = [min(c[0] for c in feitos), min(c[1] for c in feitos), max(c[2] for c in feitos), max(c[3] for c in feitos)]
            self.vistas.append({"caixa": [round(float(v), 5) for v in caixa], "eixo": "", "k": float(self.k), "passos": []})

    def juntar(self, prefixo: str, desde: int) -> None:
        """MET.30: os objetos a partir de `desde` saem num grupo só (a corrente de cotas, a chamada), que o editor escolhe de uma vez."""
        for o in self.objetos[desde:]:
            o.conjunto = f"{prefixo} {desde}"

    def em(self, x0: float, y0: float, k: float = 1.0) -> _Folha:
        self.guardar_ampliada()
        self._desde = len(self.objetos)
        self.x0, self.y0, self.k = x0, y0, k
        return self

    def p(self, q) -> tuple[float, float]:
        return self.x0 + q[0] * self.k / 1000.0, self.y0 + q[1] * self.k / 1000.0

    def reta(self, nivel: int, a, b, cheia: bool = True) -> None:
        a, b = self.p(a), self.p(b)
        if math.dist(a, b) < 1e-9:
            return
        if cheia:
            self.prim(nivel, "Linha", [a, b])
        else:
            _tracejar(self, N_OCULTA, a, b, (2.5, 1.2))

    def anel(self, nivel: int, pontos) -> None:
        self.prim(nivel, "Polilinha", [self.p(q) for q in pontos], fechada=True)

    def furo(self, q, d: float, nivel: int = N_FURO) -> None:
        x, y = self.p(q)
        r = d / 2 * self.k / 1000.0
        self.prim(nivel, "Círculo", [(x, y)], raio=r)
        a = max(1.5 * r, 0.8 * self.mm)
        self.prim(nivel, "Linha", [(x - a, y), (x + a, y)])
        self.prim(nivel, "Linha", [(x, y - a), (x, y + a)])

    def medida(self, a, b, lado, afastamento: float, texto: str | None = None) -> None:
        """Cota entre dois pontos em mm da peça, com o valor em mm."""
        v = math.dist(a, b)
        if v < 0.05:
            return
        self.cota(self.p(a), self.p(b), lado, afastamento * self.t, 0.0, texto=texto or _mm(v))

    def cadeia(self, valores, ponto, lado, afastamento: float) -> bool:
        """Uma corrente de cotas. Onde o número não cabe, ele sai para além da ponta da corrente ou, no meio dela, para fora da linha.
        Verdadeiro se saiu pela primeira ponta (a corrente vizinha se afasta)."""
        vs, saiu = _unicos(valores), False
        em_pe = lado[0] != 0.0
        for n, (a, b) in enumerate(pairwise(vs)):
            texto, ultimo = _mm(b - a), n == len(vs) - 2
            cabe = (b - a) * self.k / 1000.0 > (_largura(texto, sd.TEXTO_MM) - 0.3) * self.mm
            self.medida(ponto(a), ponto(b), lado, afastamento, texto if cabe else " ")
            if not cabe:
                saiu = saiu or n == 0
                largo = _largura(texto, sd.TEXTO_MM) / 2 + 2.0
                alem = (a if n == 0 else b) + (-1 if n == 0 else 1) * largo * self.mm * 1000.0 / self.k if n == 0 or ultimo else (a + b) / 2
                m, fora = self.p(ponto(alem)), (afastamento if n == 0 or ultimo else afastamento + 1.7) * self.t
                self.texto(N_COTA, texto, (m[0] + lado[0] * fora, m[1] + lado[1] * fora), alinhar="centro",
                           angulo=math.pi / 2 if em_pe else 0.0)
        return saiu

    def chamada_da_cota(self, peca, fim) -> None:
        """A linha de chamada da cota, do ponto medido até `fim` (m da folha), sem encostar no desenho (MET.37)."""
        self.prim(N_COTA, "Linha", [comeco_da_chamada(peca, fim, self.mm), tuple(fim)])

    def acumuladas(self, valores, y: float, afastamento: float, origem: float = 0.0) -> float:
        """As distâncias desde a ponta da peça, em pé, embaixo da linha. Devolve o fundo (m)."""
        vs = _unicos(valores)
        xs = [self.p((v, 0))[0] for v in vs]
        linha = self.p((0, y))[1] - afastamento * self.t
        lugares = _espalhar(xs, ENTRE_ACUMULADAS_MM * self.mm)
        maior = 0.0
        self.prim(N_COTA, "Linha", [(xs[0], linha), (xs[-1], linha)])
        for v, x, lugar in zip(vs, xs, lugares):
            texto = _mm(v - origem)
            maior = max(maior, _largura(texto, sd.TEXTO_MM) * self.mm)
            self.prim(N_COTA, "Linha", [(x, linha + 0.7 * self.t), (x, linha)])
            self.prim(N_COTA, "Linha", [(x, linha), (lugar, linha - 0.9 * self.t)])
            w = _largura(texto, sd.TEXTO_MM) * self.mm / 2
            self.texto(N_COTA, texto, (lugar, linha - 1.4 * self.t - w), angulo=math.pi / 2)
        return linha - 1.4 * self.t - maior

    def rotulos(self, itens, y: float, afastamento: float, sinal: float = 1.0, entre=(-math.inf, math.inf)) -> float:
        """Marcas de chapas numa linha acima (ou abaixo) da peça, cada uma com a seta. `itens`: (texto, ponto apontado em mm); `entre`: as
        pontas da peça (mm), por onde sobem as linhas das cotas."""
        itens = sorted(itens, key=lambda i: (i[1][0], i[1][1]))
        larguras = [_largura(i[0], sd.TEXTO_MM) + 4.0 for i in itens]
        a, b = (self.p((v, 0))[0] for v in entre)
        xs = _espalhar([max(a + w * self.mm / 2, min(b - w * self.mm / 2, self.p(i[1])[0])) for i, w in zip(itens, larguras)], [w * self.mm for w in larguras])
        alto = self.p((0, y))[1] + sinal * afastamento * self.t
        for (texto, alvo), x in zip(itens, xs):
            self.texto(N_MARCA, texto, (x, alto + sinal * 0.8 * self.t))
            self.seta(N_MARCA, (x, alto), self.p(alvo))
        return alto + sinal * 1.6 * self.t

    def seta(self, nivel: int, a, b) -> None:
        self.prim(nivel, "Linha", [a, b])
        n = math.dist(a, b)
        if n > 1e-9:
            d = ((a[0] - b[0]) / n, (a[1] - b[1]) / n)
            c, w = 1.6 * self.mm, 0.45 * self.mm
            q = (b[0] + d[0] * c, b[1] + d[1] * c)
            self.prim(nivel, "Polilinha", [b, (q[0] - d[1] * w, q[1] + d[0] * w), (q[0] + d[1] * w, q[1] - d[0] * w)], fechada=True)

    def sublinhado(self, texto: str, p, escala: str = "", altura: float = SUBTITULO_MM, nivel: int = N_SUBTITULO) -> None:
        """O título da vista com a linha dupla e a escala embaixo, a partir da esquerda."""
        x, y = p
        w = _largura(texto, altura) * self.mm
        self.texto(nivel, texto, (x, y), altura_mm=altura, alinhar="esquerda")
        for dy in (0.5, 0.75):
            self.prim(nivel, "Linha", [(x, y - (altura / 4 + dy) * self.t), (x + w, y - (altura / 4 + dy) * self.t)])
        if escala:
            self.texto(N_QUADRO, f"ESCALA {escala}", (x, y - (altura / 4 + 1.8) * self.t), alinhar="esquerda")


def _tracejar(f, nivel: int, a, b, padrao) -> None:
    n = math.dist(a, b)
    if n < 1e-9:
        return
    d, s, k = ((b[0] - a[0]) / n, (b[1] - a[1]) / n), 0.0, 0
    while s < n - 1e-9:
        e = min(n, s + padrao[k % len(padrao)] * f.mm)
        if k % 2 == 0:
            f.prim(nivel, "Linha", [(a[0] + d[0] * s, a[1] + d[1] * s), (a[0] + d[0] * e, a[1] + d[1] * e)])
        s, k = e, k + 1


def _unicos(valores, tol: float = 1.0) -> list[float]:
    saida: list[float] = []
    for v in sorted(valores):
        if not saida or v - saida[-1] > tol:
            saida.append(v)
    return saida


def _espalhar(xs, passo) -> list[float]:
    """Os lugares dos textos, na ordem, o mais perto possível de `xs` sem ficar a menos do passo (ou das larguras) um do outro."""
    n = len(xs)
    larguras = list(passo) if isinstance(passo, (list, tuple)) else [passo] * n
    grupos: list[list] = []                       # [centro desejado médio, largura total, quantos]
    for x, w in zip(xs, larguras):
        grupos.append([x, w, [(x, w)]])
        while len(grupos) > 1 and grupos[-2][0] + grupos[-2][1] / 2 > grupos[-1][0] - grupos[-1][1] / 2 + 1e-12:
            b, a = grupos.pop(), grupos.pop()
            itens, largura = a[2] + b[2], a[1] + b[1]
            s, soma = 0.0, 0.0
            for q, w2 in itens:
                soma += q - (s + w2 / 2)
                s += w2
            grupos.append([soma / len(itens) + largura / 2, largura, itens])
    saida = []
    for centro, largura, itens in grupos:
        s = centro - largura / 2
        for _q, w in itens:
            saida.append(s + w / 2)
            s += w
    return saida


# --- a peça vista de um lado -----------------------------------------------------------------------------------------
def _arestas(c: fb.Conjunto):
    """[(ponto, ponto, encoberta de lado, encoberta de cima)] do perfil, em (s, u, v), já com os recortes das mesas."""
    p = pf.perfil(c.perfil)
    secoes = [[(u * 1000, v * 1000) for u, v in (bl.adensada(anel, p.forma) if c.bocas else anel)] for q in pf.contornos(p) for anel in (q.contorno, q.vazio) if anel]
    if p.forma in ("TC", "R"):                    # do tubo circular e da barra redonda só os quatro lados
        r = p.b / 2
        geratrizes = [(r, 0.0), (0.0, r), (-r, 0.0), (0.0, -r)]
    else:
        geratrizes = [(u * 1000, v * 1000) for u, v in pf.contorno_vivo(p)]        # as faces: o raio não tem aresta (MET.33)
    if p.forma == "2LU":                          # as de cada cantoneira
        um = [(u * 1000 - (p.b - p.h) / 2, v * 1000) for u, v in pf.contorno_vivo(pf.componente(p))]
        geratrizes = [*um, *((-u, v) for u, v in um)]
    if c.curva is not None:                                                          # AS.4c: as linhas no arco e o contorno das duas pontas
        linhas = [c.curva.linha(q) for q in geratrizes] + [np.vstack([a, a[:1]]) for q in secoes for a in (c.curva.seccao(q, 0.0), c.curva.seccao(q, 1.0))]
        return [(tuple(a), tuple(b), False, False) for x in linhas for a, b in pairwise(x.tolist())]
    saida = []
    for u, v in geratrizes:
        livres = [(c.s0, c.s1)]
        for a, b, v0, v1, _raio in c.recortes:
            if v0 - 0.01 <= v <= v1 + 0.01:
                livres = [x for i, j in livres for x in ((i, min(j, a)), (max(i, b), j)) if x[1] - x[0] > 0.1]
        de_cima = p.forma not in (*pf.FECHADAS, "L", "2L", "2LU") and abs(v) < p.h / 2 - 0.01 and abs(u) < p.b / 2 - 0.01
        saida += [((a, u, v), (b, u, v), False, de_cima) for a, b in livres]
    pontas = [(c.s0, [r for r in c.recortes if r[0] <= c.s0 + 0.1]), (c.s1, [r for r in c.recortes if r[1] >= c.s1 - 0.1])]
    for s, rec in pontas:
        baixo, alto = max([-p.h / 2, *(r[3] for r in rec if r[2] <= -p.h / 2 + 0.1)]), min([p.h / 2, *(r[2] for r in rec if r[3] >= p.h / 2 - 0.1)])
        for (u0, v0), (u1, v1) in (r for secao in secoes for r in zip(secao, [*secao[1:], secao[0]])):
            a, b = min(max(v0, baixo), alto), min(max(v1, baixo), alto)
            if (v0 < baixo and v1 < baixo) or (v0 > alto and v1 > alto) or (a, b) != (v0, v1) and abs(a - b) < 0.1:
                continue
            saida.append(((s, u0, a), (s, u1, b), False, False))
    alma = (-p.tw / 2, p.tw / 2)
    if p.forma in ("U", "Ue"):                    # a alma fica nas costas, e não no meio da largura
        us = [u0 + (u1 - u0) * v0 / (v0 - v1) for (u0, v0), (u1, v1) in zip(secoes[0], [*secoes[0][1:], secoes[0][0]]) if v0 * v1 < 0]
        alma = min(us), max(us)
    for a, b, v0, v1, raio in c.recortes:
        fora, dentro = (a, b) if a <= c.s0 + 0.1 else (b, a)
        nivel, mesa = (v0, v1) if v1 >= p.h / 2 - 0.1 else (v1, v0)
        canto = arco(dentro, nivel, 1 if dentro > fora else -1, 1 if mesa > nivel else -1, raio) if raio else [(dentro, nivel)]
        borda = [(fora, nivel), *canto, (dentro, mesa)]
        saida += [((s, u, v), (t, u, w), False, True) for (s, v), (t, w) in zip(borda, borda[1:]) for u in alma]
        saida.append(((dentro, -p.b / 2, mesa), (dentro, p.b / 2, mesa), False, False))
    for r in c.aberturas:                                                            # MET.42d
        volta = aa.contorno(*r)
        us = paredes_da_alma(secoes[0])
        saida += [((s, u, v), (t, u, w), False, True) for (s, v), (t, w) in zip(volta, (*volta[1:], volta[0])) for u in us]
        saida += [((volta[i][0], us[0], volta[i][1]), (volta[i][0], us[1], volta[i][1]), False, True) for i in aa.extremos(volta)]
    if any(c.pontas) or c.bocas or c.variacao:                                       # AS.4b, MET.28 e MET.34b
        inteira = [(u * 1000, v * 1000) for u, v in pf.contorno(p)]
        saida = [(*map(tuple, no_lugar(c, inteira, [a, b]).tolist()), *resto) for a, b, *resto in saida]
    return saida


def _caixa_da_parte(q: fb.Parte):
    """As doze arestas da chapa."""
    s0, s1, u0, u1, v0, v1 = q.caixa
    c = [(s, u, v) for s in (s0, s1) for u in (u0, u1) for v in (v0, v1)]
    return [(c[a], c[b]) for a in range(8) for b in range(a + 1, 8) if sum(x != y for x, y in zip(c[a], c[b])) == 1]


def _sem_repetir(retas) -> list:
    vistas, saida = set(), []
    for a, b, *resto in retas:
        k = frozenset((tuple(round(x, 1) + 0.0 for x in a), tuple(round(x, 1) + 0.0 for x in b)))
        if len(k) > 1 and k not in vistas:
            vistas.add(k)
            saida.append((a, b, *resto))
    return saida


def _de_lado(q):
    return q[0], q[2]


def _de_cima(q):
    return q[0], q[1]


def _de_ponta(q):
    return q[1], q[2]


def _vista(f: _Folha, c: fb.Conjunto, projetar) -> None:
    """A peça deitada, vista de lado (alma) ou de cima (mesa): perfil, chapas e furos de frente."""
    coluna = 3 if projetar is _de_cima else 2
    cheias = _sem_repetir([(projetar(e[0]), projetar(e[1]), e[coluna]) for e in sorted(_arestas(c), key=lambda e: e[coluna])])
    for a, b, oculta in cheias:
        f.reta(N_PERFIL, a, b, not oculta)
    normal = "v" if projetar is _de_cima else "u"
    for q in c.partes:
        # de cima, a chapa que está entre as mesas fica encoberta por elas
        p = pf.perfil(c.perfil)
        meio = [(q.caixa[2 * k] + q.caixa[2 * k + 1]) / 2 for k in range(3)]
        oculta = projetar is _de_cima and p.forma == "I" and max(abs(q.caixa[4]), abs(q.caixa[5])) < p.h / 2 and c.s0 < meio[0] < c.s1
        for a, b in _sem_repetir([(projetar(x), projetar(y)) for x, y in _caixa_da_parte(q)]):
            cortes = sorted({a[1], b[1], *(m for m in (-p.b / 2, p.b / 2) if min(a[1], b[1]) < m < max(a[1], b[1]))}) if oculta else ()
            if len(cortes) > 1:                                  # a chapa simples passa da mesa: só o que está debaixo dela é tracejado
                for d, e in pairwise(cortes):
                    f.reta(N_CHAPA, (a[0], d), (a[0], e), abs(d + e) / 2 > p.b / 2)
            else:
                f.reta(N_CHAPA, a, b, not oculta or abs(a[1]) > p.b / 2 + 1)
        for x in q.furos:
            if x.eixo == normal:
                f.furo(projetar((x.s, x.u, x.v)), x.d)
    for x in c.furos:
        if x.eixo == normal:
            f.furo(projetar((x.s, x.u, x.v)), x.d)
        elif x.eixo != "s":
            s, w = projetar((x.s, x.u, x.v))                       # de perfil: a linha de centro atravessa a chapa furada
            p = pf.perfil(c.perfil)
            borda = p.h / 2 if normal == "u" else p.tw / 2
            t = pf.mesa_do_lado(p, x.v)[1] if normal == "u" else p.tw
            lados = [math.copysign(borda, w if normal == "u" else 1.0)] if normal == "u" else [0.0]
            for lado in lados:
                f.reta(N_FURO, (s, lado - 1.6 * t), (s, lado + 1.6 * t))


# --- os documentos ----------------------------------------------------------------------------------------------------
@dataclass
class _Obra:
    edificio: object
    f: fb.Fabricacao
    r: fb.Regras
    marcas: dict                  # id do elemento → [(Marca, peça)]
    eixos: list                   # (nome, ponto, direção)
    criterios: tuple = ()
    cena: object = None           # metalica_cena.Cena
    cantos: frozenset = frozenset()                          # as macros dos cantos de treliça calculados (`importar_ligacoes.cantos_aceitos`)
    norte: float = 0.0            # rad, a partir de Y, horário (Projeto.norte)
    localizacao_na_folha: bool = False                       # AS.2w: o esquema dos pilares sai uma vez em cada folha deles, e não no desenho de cada um
    escalas: dict = field(default_factory=dict)              # {nome do desenho: escala escolhida pelo projetista} (`metalica_escala`)

    interrupcoes: dict = field(default_factory=dict)         # {nome do desenho: (vão, quanto da peça aparece)} (`metalica_propriedades`)

    def escala(self, nome: str, padrao: int) -> int:
        return self.escalas.get(nome) or padrao

    def escala_tipica(self, qual: str) -> int:
        """A dos detalhes típicos (`ligacao` ou `base`), pelo critério."""
        from estructo.criterios import valor_efetivo
        return int(valor_efetivo(f"metalicas_detalhe_escala_{qual}", self.criterios, self.edificio.norma, edificio=self.edificio.id).valor)

    def r_solda(self, peca, base) -> float:
        """A perna do filete da base, pela mais fina das partes (NBR 8800:2024, Tabela 12)."""
        t = max((b - a for _c, a, b in base.chapas), default=self.r.t_base)
        return fb.lg.perna_minima(min(t, pf.perfil(peca.perfil).tf))


def _eixos(edificio, f: fb.Fabricacao) -> list[tuple]:
    """Os eixos retos do edifício; sem eles, os alinhamentos dos pilares: números na direção de x, letras na de y."""
    saida = []
    for e in edificio.eixos:
        if len(e.pontos) == 2 and math.dist(*e.pontos) > 0.1:
            (x0, y0), (x1, y1) = e.pontos
            n = math.dist(*e.pontos)
            saida.append((e.nome, (x0, y0), ((x1 - x0) / n, (y1 - y0) / n)))
    if saida:
        return saida
    centros = [x.origem[0] for m in f.pilares for x in m.pecas] or \
        [p for m in f.vigas for x in m.pecas for p in (x.ponto(x.s0, 0, 0), x.ponto(x.s1, 0, 0))]
    for k, direcao in ((0, (0.0, 1.0)), (1, (1.0, 0.0))):
        for n, v in enumerate(_unicos((c[k] / 1000 for c in centros), 0.10)):
            nome = str(n + 1) if k == 0 else letra(n)
            saida.append((nome, (v, 0.0) if k == 0 else (0.0, v), direcao))
    return saida


def _documento(f: _Folha, nome: str, folha: str, ordem: int, **dados) -> dd.DocumentoDesenho:
    from estructo.aplicacoes import trelicada_desenho as td
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=nome, escala=f.escala, niveis=[dd.NivelDesenho(n, x) for n, x in NIVEIS], objetos=list(f.objetos))
    doc.pasta = PASTA
    f.guardar_ampliada()
    doc.aplicacao = {"tipo": APLICACAO, td.FOLHA_LAJES: folha, td.ORDEM_NA_FOLHA: ordem, **dados, **({"vistas": f.vistas} if f.vistas else {}),
                     "objetos": [x.id for x in doc.objetos]}
    return doc


def _escala(lista, *tamanhos) -> int:
    """A maior em que tudo cabe: (mm da peça, mm de papel)."""
    return next((e for e in lista if all(a / e <= b for a, b in tamanhos)), lista[-1])


