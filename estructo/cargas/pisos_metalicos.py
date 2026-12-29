"""AS.6 (D-3663): o piso de grade ou de chapa xadrez não é barra nem laje do modelo; o peso dele e as cargas da macro vão às vigas e às barras
em que cada peça assenta, como carga distribuída só no trecho que ela ocupa. Cada ponto da peça vai ao apoio mais próximo no sentido do vão."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np

E_PECA = re.compile(r"PL\d+\.\d+")
CASOS = ("Permanente", "Variável")


@dataclass(frozen=True)
class CargaDePiso:
    """kN/m sobre a viga `id`, na ocorrência dela, entre dois pontos da planta."""
    macro: str                       # nome
    id: str
    ocorrencia: int
    a: tuple[float, float]
    b: tuple[float, float]
    permanente: float
    variavel: float

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)

    def total(self, caso: str) -> float:
        return (self.permanente if caso == CASOS[0] else self.variavel) * self.comprimento


def pisos(edificio) -> list:
    from estructo.modelo.conjuntos_metalicos import PISO
    return [c for c in getattr(edificio, "conjuntos_metalicos", None) or () if c.tipo == PISO]


def pecas(c, chapas: dict, vigas, edificio) -> list[tuple[str, object, object, list]]:
    """[(chave, chapa, contorno em (s, t), faixas)] das peças da macro que ainda existem, com as vigas de agora embaixo delas. As faixas
    saem da peça sem os recortes dos montantes: a faixa cortada passa a reação às vizinhas, que assentam na mesma viga (D-3744)."""
    from shapely.geometry import Polygon

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import macros_piso as mp
    saida, feitos, folga = [], {}, cj.conferir(cj.PISO, c.parametros)["folga_pilar"] / 1000.0

    def cortes(z: float, t: float) -> list:
        nivel = round(z, 4), round(t, 5)
        if nivel not in feitos:
            feitos[nivel] = mp.dos_montantes(edificio, z, z + t)
        return feitos[nivel]
    for k, i in c.criadas.items():
        if i in chapas and E_PECA.fullmatch(k):
            q = chapas[i]
            forma, O = Polygon(q.contorno), np.array(q.origem) - (0.0, 0.0, q.espessura / 2000.0)
            eixos = O, np.array(q.u), np.array(q.v), float(O[2])
            local = lambda p: (float((np.array((*p[:2], O[2])) - O) @ eixos[1]), float((np.array((*p[:2], O[2])) - O) @ eixos[2]))
            formas = cortes(float(O[2]), q.espessura / 1000.0)
            aberturas = [mp.abertura_na_peca(Polygon([local(p) for p in x.contorno]), forma) if x.circulo is None else Polygon([local(p) for p in x.contorno])
                         for x in cj.aberturas(c)] if formas else []
            postes = [mp.em_volta(x, local, folga, aberturas) for x in formas]
            saida.append((k, q, forma, mp.peca(k, forma, postes, aberturas, mp.apoios(vigas, *eixos, forma), mp.ao_longo(vigas, *eixos)).faixas))
    return saida


def por_area(c, chapas: dict, barras: dict) -> tuple[float, float]:
    """kN/m² no piso: o peso de todas as chapas da macro, com grampos, rodapés e nervuras, mais a carga permanente; e a sobrecarga.
    O requadro fica de fora: ele é barra do pórtico e leva o próprio peso."""
    from estructo.aco.materiais import PESO_ESPECIFICO
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo.barras_metalicas import FORA_DO_PORTICO
    from estructo.modelo.macros_escada import peso
    from estructo.modelo.perfis_metalicos import catalogo
    v = cj.conferir(cj.PISO, c.parametros)
    minhas = {k: chapas[i] for k, i in c.criadas.items() if i in chapas}
    area = sum(q.area for k, q in minhas.items() if E_PECA.fullmatch(k))
    das_barras = sum(b.comprimento * catalogo()[b.perfil].area for i in c.barras.values() if (b := barras.get(i)) and b.funcao in FORA_DO_PORTICO and b.perfil in catalogo()) / 1e4 * PESO_ESPECIFICO
    return ((peso(minhas.values()) + das_barras) / area if area else 0.0) + v["permanente"], v["variavel"]


def cargas(edificio) -> list[CargaDePiso]:
    return _ler(edificio)[0]


def sem_apoio(edificio) -> list[tuple[object, float, float]]:
    """[(macro, kN de permanente, kN de sobrecarga)] das peças que não assentam em viga nenhuma nem têm uma por perto: ninguém sabe onde elas pesam."""
    return _ler(edificio)[1]


def _ler(edificio) -> tuple[list[CargaDePiso], list]:
    macros = pisos(edificio)
    if not macros:
        return [], []
    from estructo.modelo import macros_piso as mp
    chapas, vigas = {c.id: c for c in edificio.chapas_metalicas}, mp.vigas(edificio)
    barras = {b.id: b for b in edificio.barras_metalicas}
    saida, soltas = [], []
    for c in macros:
        g, q = por_area(c, chapas, barras)
        linhas: dict[tuple, list] = {}
        perdido = 0.0
        for _k, chapa, forma, fs in pecas(c, chapas, vigas, edificio):
            todos = {(x.viga, x.s): x for f in fs for x in f.apoios}
            O, d, w = np.array(chapa.origem[:2]), np.array(chapa.u[:2]), np.array(chapa.v[:2])
            if not todos:
                base = np.array(chapa.origem) - (0.0, 0.0, chapa.espessura / 2000.0)
                deitada = mp.deitada_em(fs, vigas, base, np.array(chapa.u), np.array(chapa.v), float(base[2]))
                if not deitada:
                    perto = _mais_perto(forma, vigas, base, d, w)
                    if perto is None:
                        perdido += forma.area
                    else:
                        linhas.setdefault(perto, []).extend(_projetadas(perto, forma, fs, O, d, w))
                    continue
                meio = (forma.bounds[1] + forma.bounds[3]) / 2                 # o pedaço que ficou em cima de uma viga pesa nela
                for viga, s0, s1 in deitada:
                    linhas.setdefault(viga, []).append((*(O + s * d + meio * w for s in (s0, s1)), forma.area / sum(b - a for _v, a, b in deitada)))
                continue
            medida = sum(f.largura * (f.b - f.a) for f in fs)
            for f in fs:
                meio = (f.t0 + f.t1) / 2
                quem = f.apoios or sorted(todos.values(), key=lambda x: (abs(x.s - (f.a + f.b) / 2) + max(0.0, x.t0 - meio, meio - x.t1), x.viga.id))[:1]
                s = [x.s for x in quem]
                beira = [min(x.s for x in todos.values()), max(x.s for x in todos.values())]
                limites = [f.a, *(min(max((m + n) / 2, f.a), f.b) for m, n in zip(s, s[1:])), f.b]
                # além da última viga da peça tudo é balanço, mesmo a tira que um recorte ali pendurou nas vizinhas
                livres = [x and (not p or abs(e - y) < 1e-6) for x, p, e, y in zip(f.no_ar, f.pende, beira, (s[0], s[-1]))]
                braco = _dos_balancos(s, f.a, f.b, livres)
                if not f.apoios:
                    quem, limites, braco = _alem_da_beira(f, quem[0], beira, todos.values(), limites)
                for x, m, n, mais in zip(quem, limites, limites[1:], braco):
                    # a viga que acaba antes da faixa recebe a carga na ponta dela
                    t0, t1 = min(max(f.t0, x.t0), x.t1), min(max(f.t1, x.t0), x.t1)
                    if t1 - t0 < 0.02:
                        t0, t1 = (max(x.t0, t1 - 0.02), t1) if t1 >= x.t1 - 1e-9 else (t0, min(x.t1, t0 + 0.02))
                    area = (n - m + mais) * f.largura * forma.area / medida
                    if abs(area) > 1e-9:
                        a, b = (O + x.s * d + t * w for t in (t0, t1))
                        linhas.setdefault(x.viga, []).append((a, b, area / (t1 - t0)))
        for viga, trechos in linhas.items():
            saida += [CargaDePiso(c.nome, viga.id, viga.ocorrencia, a, b, g * m, q * m) for a, b, m in _juntas(trechos)]
        if perdido:
            soltas.append((c, g * perdido, q * perdido))
    return saida, soltas


def _mais_perto(forma, vigas, base, d, w):
    """AS.6k (D-4439): a viga em que pesa a peça que não assenta em duas nem inteira numa: a que ela mais pisa ou, se não pisa nenhuma, a de mesa mais
    perto, a até `RECORTE`. None: não há viga ali, e não se sabe onde ela pesa."""
    from shapely.geometry import LineString

    from estructo.modelo import macros_piso as mp
    achadas = []
    for v in vigas:
        if abs(v.topo - float(base[2])) <= mp.NIVEL and math.dist(v.a, v.b) > 1e-6:
            mesa = LineString([(float((np.array(p) - base[:2]) @ d), float((np.array(p) - base[:2]) @ w)) for p in (v.a, v.b)]).buffer(v.meia, cap_style=2)
            if (longe := mesa.distance(forma)) <= mp.RECORTE:
                achadas.append((round(longe, 6), -round(mesa.intersection(forma).area, 6), v.id, v.ocorrencia, v))
    return min(achadas, key=lambda x: x[:4])[-1] if achadas else None


def _projetadas(viga, forma, fs, O, d, w) -> list[tuple]:
    """[(a, b, m de largura carregada)]: a área da peça inteira na `viga`, faixa por faixa, no trecho dela em frente a cada uma."""
    p, eixo = np.array(viga.a, float), np.subtract(viga.b, viga.a)
    comprimento = float(np.linalg.norm(eixo))
    eixo, medida, saida = eixo / comprimento, sum(f.largura * (f.b - f.a) for f in fs), []
    for f in fs:
        s = [float((O + x * d + t * w - p) @ eixo) for x in (f.a, f.b) for t in (f.t0, f.t1)]
        s0, s1 = (min(max(x, 0.0), comprimento) for x in (min(s), max(s)))
        if s1 - s0 < 0.02:                                   # fora do trecho da viga: na ponta dela
            s0, s1 = (max(0.0, s1 - 0.02), s1) if s1 >= comprimento - 1e-9 else (s0, min(comprimento, s0 + 0.02))
        saida.append((p + s0 * eixo, p + s1 * eixo, f.largura * (f.b - f.a) * forma.area / medida / (s1 - s0)))
    return saida


BALANCO = 0.15                   # m além do eixo do apoio: até aqui é a beira da peça na mesa dele


def _dos_balancos(s: list[float], a: float, b: float, livres) -> list[float]:
    """m de peça que o balanço da ponta passa do apoio de dentro para o da beira: c²/(2L), pelo equilíbrio do último vão (AS.6e, D-3746).
    `livres`: em cada ponta, se é balanço mesmo; a que um recorte tirou do apoio se pendura nas vizinhas e não faz braço."""
    mais = [0.0] * len(s)
    meios = [a, *(min(max((m + n) / 2, a), b) for m, n in zip(s, s[1:])), b]
    tem = [n - m for m, n in zip(meios, meios[1:])]                          # cada apoio só cede do que é dele
    if len(s) > 1:
        for c, beira, dentro, livre in ((s[0] - a, 0, 1, livres[0]), (b - s[-1], -1, -2, livres[1])):
            if livre and c > BALANCO:
                L = abs(s[dentro] - s[beira])
                passa = min(c * c / (2 * L), L / 2, tem[dentro] + mais[dentro])
                mais[beira] += passa
                mais[dentro] -= passa
    return mais


def _alem_da_beira(f, viga, beira, apoios, limites) -> tuple[list, list[float], list[float]]:
    """A tira sem apoio próprio que ficou do lado de fora de um recorte, além da última viga da peça: pesa nela pelo braço, aliviando a de dentro."""
    meio, t = (f.a + f.b) / 2, (f.t0 + f.t1) / 2
    fora = f.a >= beira[1] - 1e-6 or f.b <= beira[0] + 1e-6
    dentro = min((x for x in apoios if abs(x.s - viga.s) > 0.02 and x.cobre(t)), key=lambda x: abs(x.s - viga.s), default=None)
    if not fora or dentro is None or abs(meio - viga.s) <= BALANCO:
        return [viga], limites, [0.0]
    L = abs(dentro.s - viga.s)
    passa = min((f.b - f.a) * abs(meio - viga.s) / L, L / 2)
    return [viga, dentro], [*limites, limites[-1]], [passa, -passa]


def _juntas(trechos) -> list[tuple]:
    """[(a, b, m de largura carregada)] sem sobreposição: a soma das larguras em cada pedaço da viga."""
    O = trechos[0][0]
    d = max((b - a for a, b, _m in trechos), key=lambda v: float(v @ v))
    d = d / np.linalg.norm(d)
    linha = [(*sorted((float((a - O) @ d), float((b - O) @ d))), m) for a, b, m in trechos]
    cortes = []
    for x in sorted(y for s0, s1, _m in linha for y in (s0, s1)):
        if not cortes or x - cortes[-1] > 1e-6:
            cortes.append(x)
    saida: list[list] = []
    for s0, s1 in zip(cortes, cortes[1:]):
        m = sum(q for a, b, q in linha if a < (s0 + s1) / 2 < b)
        if m <= 0.0:
            continue
        if saida and abs(saida[-1][2] - m) < 1e-9 and abs(saida[-1][1] - s0) < 1e-9:
            saida[-1][1] = s1
        else:
            saida.append([s0, s1, m])
    return [(tuple(O + s0 * d), tuple(O + s1 * d), m) for s0, s1, m in saida]


def nas_barras(geo, elemento, ocorrencia: int, barras, todas: list[CargaDePiso], diag: list) -> list:
    """As `CargaBarra` da viga ou da barra `elemento` no pórtico ou na grelha. O que cai no trecho rígido, dentro do pilar, vai para o resto do
    mesmo pedaço da viga: a soma fica."""
    from estructo.analitico import contrato as ct
    minhas = [c for c in todas if c.id == elemento.id and c.ocorrencia == ocorrencia]
    if not minhas:
        return []
    if not barras:
        diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{elemento.nome}: sem barra no modelo; o piso {minhas[0].macro} em cima dela fica fora do balanço", elemento.id))
        return []
    saida = []
    origem = (ct.OrigemAnalitica(elemento.id, elemento.revisao, "carga", None, ocorrencia, 1, "cargas_lancadas"),)
    retas = [(b.id, *(np.array(p) for p in geo.trecho(b.id)[:2]), geo.trecho(b.id)[2]) for b in barras]
    for k, c in enumerate(minhas):
        pedacos = []
        eixo = np.subtract(c.b, c.a) / c.comprimento
        for ident, p, q, comp in retas:
            if comp < 1e-6:
                continue
            d = (q - p)[:2] / comp
            s = sorted(float((np.array(x) - p[:2]) @ d) for x in (c.a, c.b))
            s0, s1 = max(0.0, s[0]), min(comp, s[1])
            if s1 - s0 > 1e-4 and abs(d[0] * eixo[1] - d[1] * eixo[0]) < 0.1:          # só o trecho da viga que corre com a carga
                longe = abs(float(d[0] * (c.a[1] - p[1]) - d[1] * (c.a[0] - p[0])))
                pedacos.append((longe, ident, s0, s1, comp))
        # a viga que dobra em U tem outro trecho paralelo: vale o que está embaixo do piso
        perto = min((x[0] for x in pedacos), default=0.0)
        pedacos = [x[1:] for x in pedacos if x[0] <= perto + 0.05]
        if not pedacos:                                      # o pedaço todo no trecho rígido: na ponta da barra mais próxima
            ident, p, q, comp = min((x for x in retas if x[3] > 1e-6), key=lambda x: min(math.dist(m[:2], n) for m in x[1:3] for n in (c.a, c.b)))
            curto = min(0.05, comp)
            no_comeco = min(math.dist(p[:2], n) for n in (c.a, c.b)) <= min(math.dist(q[:2], n) for n in (c.a, c.b))
            pedacos = [(ident, 0.0, curto, comp) if no_comeco else (ident, comp - curto, comp, comp)]
        ajuste = c.comprimento / sum(s1 - s0 for _i, s0, s1, _c in pedacos)
        for caso, valor in zip(CASOS, (c.permanente, c.variavel)):
            for ident, s0, s1, comp in pedacos if valor else ():
                inteira = s0 < 1e-6 and comp - s1 < 1e-6
                saida.append(ct.CargaBarra(ct.id_curto("C", caso, ident, elemento.id, ocorrencia, "piso", k), caso, ident, (0.0, 0.0, -valor * ajuste), origem,
                                           None if inteira else (round(s0, 9), round(s1, 9))))
    return saida
