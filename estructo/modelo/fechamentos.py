"""Telhas e painéis de fechamento (AS.9a, D-3580 a D-3583): onde vão as chapas, como se cortam e quanto pesam. Sem Qt.

A macro guarda só o produto e as barras em que as chapas se apoiam (ou os cantos da área). As chapas saem daqui, do modelo de agora: mudou a terça, a
longarina ou a porta, elas mudam junto. Cada água do telhado ou parede é uma `Face`, a superfície desenvolvida em (t, s): t ao longo dos apoios,
s ao longo da chapa. O recorte é feito nesse plano, e `Face.no_espaco` leva os pontos ao edifício.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from estructo.analitico import aguas_pluviais as ap
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import aberturas_piso
from estructo.modelo import arremates_da_agua as ada
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import contorno_da_parede as cp
from estructo.modelo import encosto_longarinas as el
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import calha_central, calhas
from estructo.modelo.conjuntos_metalicos import PERTO, ConjuntoInvalido, _escalar, _soma, _unitario

ARREMATE = "Dobrada"
NA_LINHA = 0.05              # m
DO_BEIRAL = 0.60             # m: a terça até aqui da parede é a do beiral dela
MENOR_CHAPA = 0.30           # m
NO_CANTO = 0.01              # m: faixa em que se mede a altura do canto
SEM_AREA = 1e-3              # m²: resto menor que isto não é chapa
MAXIMO_DE_CHAPAS = 20000
DOBRA = math.radians(5.0)    # duas águas que se encontram com menos giro que isto são a mesma cobertura (arco)


@dataclass
class Face:
    """Uma água do telhado, uma parede ou um painel do piso."""
    nome: str
    pontos: list                              # o caminho das chapas em t = 0, já na face de fora dos apoios
    normais: list                             # em cada ponto, com o comprimento que mantém a espessura na dobra
    t: tuple                                  # a direção dos apoios
    regiao: object                            # polígono do shapely em (t, s)
    apoios: list[float] = field(default_factory=list)        # s de cada um
    arremates: dict[str, float] = field(default_factory=dict)
    inclinacao: float = 1.0                   # a menor; só do telhado
    pavimento_id: str = ""
    # para os arremates (AS.9c): no telhado, as bordas; na parede, os cantos (t, lado, eixo do canto, z0, z1) e os vãos (x0, x1, z0, z1, no pé)
    afastamento: float = 0.0
    bordas: list = field(default_factory=list)
    cantos: list = field(default_factory=list)
    vaos: list = field(default_factory=list)
    contornos: dict = field(default_factory=dict)            # AS.9z3: índice em `vaos` → o polígono do vão que não é retangular
    domos: list = field(default_factory=list)                # AS.9d: no telhado, o `VaoDaCobertura` de cada um dos `vaos`; na área, o `VaoDoPiso` (AS.9s)
    calha: object = None                      # AS.9m: a do beiral
    rincao: object = None                     # AS.9o: a de entre esta água e a vizinha; fica na primeira das duas
    obliquas: list[str] = field(default_factory=list)        # peças que cruzam a área sem ser paralelas a nenhum lado: não recebem carga
    no_vao: dict = field(default_factory=dict)               # AS.2z7: {vão da parede: as cotas das longarinas que passam nele, as da abertura também}
    donos: list = field(default_factory=list)                # AS.9f: os `Apoio` da área, para a carga e a verificação da laje
    paralelas: list = field(default_factory=list)            # AS.9k: as peças ao longo das chapas; nelas, `s` é a posição em t e `t0` e `t1` são em s
    travessas: list = field(default_factory=list)            # AS.9s: as do requadro dos vãos, em que as chapas também se apoiam
    barrotes: list = field(default_factory=list)             # as do requadro ao longo das chapas, como as `paralelas`
    tercas: frozenset = frozenset()                          # AS.9z4: no telhado, os ids das terças que são só desta água
    v_alto: dict = field(default_factory=dict)               # as abas do rufo ou da cumeeira lançados à mão nela
    de_baixo: tuple = ()                                     # os ids das calhas lançadas à mão na borda de baixo; mais de um: repetidas
    de_cima: tuple = ()
    falhas: dict = field(default_factory=dict)               # id da abertura → por que ela não vale nesta área

    def __post_init__(self) -> None:
        self._p, self._n = np.array(self.pontos, dtype=float), np.array(self.normais, dtype=float)
        self.s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(self._p, axis=0), axis=1))])

    def no_espaco(self, t, s, h):
        """Os pontos (t, s) a `h` da face de fora dos apoios. Fora das pontas, segue o primeiro e o último trecho."""
        t, s, h = (np.asarray(x, dtype=float) for x in (t, s, h))
        k = np.clip(np.searchsorted(self.s, s, side="right") - 1, 0, len(self.s) - 2)
        f = ((s - self.s[k]) / (self.s[k + 1] - self.s[k]))[..., None]
        p, n = self._p[k] + f * (self._p[k + 1] - self._p[k]), self._n[k] + np.clip(f, 0.0, 1.0) * (self._n[k + 1] - self._n[k])
        return p + t[..., None] * np.array(self.t) + h[..., None] * n


@dataclass(frozen=True)
class Apoio:
    """AS.9f: um trecho reto de viga ou de barra sob a área: onde ele está nela e onde isso cai no eixo da peça."""
    s: float
    t0: float                                 # t0 < t1, já dentro da área
    t1: float
    tipo: str                                 # «Viga» ou «Barra»
    id: str
    nome: str
    pavimento_id: str
    ocorrencia: int
    x0: float                                 # m, no eixo da peça, em t0
    sentido: float                            # +1 quando o eixo da peça corre com t

    def peca(self, edificio):
        """(a viga ou barra, o eixo dela em planta)."""
        if self.tipo == "Barra":
            b = next(b for b in edificio.barras_metalicas if b.id == self.id)
            return b, [b.inicio[:2], b.fim[:2]]
        from estructo.modelo import pavimento_tipo as pt
        viga = next(v for p in edificio.pavimentos if p.id == self.pavimento_id for v in p.vigas if v.id == self.id)
        return viga, pt.ler(viga, self.pavimento_id, self.ocorrencia).pontos

    def no_eixo(self, a: float, b: float) -> tuple[float, float]:
        """O trecho [a, b] em t, no eixo da peça."""
        x, y = (self.x0 + self.sentido * (t - self.t0) for t in (a, b))
        return min(x, y), max(x, y)


@dataclass(frozen=True)
class Chapa:
    face: int
    t0: float                                 # onde começa a largura útil dela
    fiada: int                                # 0 é a de baixo
    contorno: tuple
    furos: tuple
    largura: float                            # m, do que ficou
    comprimento: float
    area: float
    inteira: bool                             # sem corte na largura nem recorte
    translucida: bool = False                 # AS.9d


@dataclass
class Paginacao:
    produto: pr.Produto
    variante: pr.Variante
    faces: list[Face]
    chapas: list[Chapa]
    area: float                               # m² cobertos, com os sobrepostos contados uma vez
    apoio: float                              # m, a maior distância entre apoios
    avisos: list[str]
    concreto: float = 0.0                     # m³
    pecas: list = field(default_factory=list)                # os arremates
    prfv: pr.Variante | None = None           # AS.9d: a da telha translúcida

    def da_chapa(self, c: Chapa) -> pr.Variante:
        return self.prfv if c.translucida else self.variante

    def nome_da(self, c: Chapa) -> str:
        return f"{TRANSLUCIDA}, {self.produto.nome}, {self.prfv.nome}" if c.translucida else f"{self.produto.nome}, {self.variante.nome}"

    @property
    def faixa_de_luz(self) -> float:
        """A parte da área das chapas que é translúcida."""
        return sum(c.area for c in self.chapas if c.translucida) / sum(c.area for c in self.chapas)

    @property
    def massa(self) -> float:
        """kg, com os recobrimentos no comprimento."""
        return sum(c.area * self.da_chapa(c).peso for c in self.chapas)

    @property
    def peso(self) -> float:
        """kN/m²."""
        return self.variante.peso * pr.KN

    def arremates(self) -> dict[str, float]:
        saida: dict[str, float] = {}
        for f in self.faces:
            for nome, m in f.arremates.items():
                saida[nome] = saida.get(nome, 0.0) + m
        return saida


# --- as chapas na face ----------------------------------------------------------------------------------------------
def fiadas(s0: float, s1: float, apoios, maximo: float, recobrimento: float) -> list[tuple[float, float]]:
    """Os trechos de chapa de s0 a s1. A emenda cai no apoio mais distante que a chapa alcança, metade do recobrimento para cada lado."""
    saida, s = [], s0
    while s1 - s > maximo + 1e-6:
        alcance = s + maximo - recobrimento / 2
        corte = max((a for a in apoios if s + maximo / 3 < a <= alcance + 1e-6), default=alcance)
        saida.append((s, corte + recobrimento / 2))
        s = corte - recobrimento / 2
    return [*saida, (s, s1)]


def tem_luz(v: dict) -> bool:
    return v.get("translucida") == cj.COM_TRANSLUCIDA and v["linha"] == pr.TELHA


def colunas_de_luz(v: dict, colunas: int) -> set[int]:
    """AS.9d: as colunas translúcidas, uma a cada tantas e no meio da folga que sobra, nunca as das pontas, que levam o rufo e a sucção maior."""
    if not tem_luz(v) or colunas < 3:
        return set()
    cada = v["translucida_cada"]
    quantas = max(1, round(colunas / cada))
    while quantas > 1 and (quantas - 1) * cada > colunas - 3:
        quantas -= 1
    primeira = (colunas - 1 - (quantas - 1) * cada) // 2
    return {primeira + i * cada for i in range(quantas)}


def _cortar(k: int, face: Face, v: dict, produto: pr.Produto) -> list[Chapa]:
    from shapely.geometry import box
    from shapely.prepared import prep
    t0, s0, t1, s1 = face.regiao.bounds
    maximo = min(v["comprimento"] or produto.comprimento, produto.comprimento)
    if maximo < max(MENOR_CHAPA, 2 * v["recobrimento"] if not produto.em_placas else 0.0) - 1e-9:      # a chapa tem de andar além da emenda
        raise ConjuntoInvalido("o comprimento da chapa tem de passar de 30 cm e do dobro do recobrimento")
    if produto.em_placas:
        linhas = [[(s0 + (i - meia / 2) * maximo, s0 + (i + 1 - meia / 2) * maximo) for i in range(math.ceil((s1 - s0) / maximo - 1e-6) + meia)]
                  for meia in ((0, 1) if v["amarrar"] else (0,))]
    else:
        linhas = [fiadas(s0, s1, face.apoios, maximo, v["recobrimento"])]
    colunas = max(1, math.ceil((t1 - t0) / produto.util - 1e-6))
    if colunas * len(linhas[0]) > MAXIMO_DE_CHAPAS:
        raise ConjuntoInvalido(f"passa de {MAXIMO_DE_CHAPAS} chapas; divida a área")
    pronta, saida, luz = prep(face.regiao), [], colunas_de_luz(v, colunas)
    for j in range(colunas):
        a, b = t0 + j * produto.util, t0 + (j + 1) * produto.util
        for i, (p, q) in enumerate(linhas[j % len(linhas)]):
            quadro = box(a, p, b, q)
            partes = [quadro] if pronta.contains_properly(quadro) else face.regiao.intersection(quadro).normalize()
            for parte in partes if isinstance(partes, list) else getattr(partes, "geoms", [partes]):
                if parte.geom_type != "Polygon" or parte.area < SEM_AREA:
                    continue
                x0, y0, x1, y1 = parte.bounds
                cheia = parte.area > (x1 - x0) * (y1 - y0) - 1e-6
                inteira = cheia and x1 - x0 > produto.util - 1e-4 and (not produto.em_placas or y1 - y0 > maximo - 1e-4)
                saida.append(Chapa(k, a, i, tuple(parte.exterior.coords)[:-1], tuple(tuple(f.coords)[:-1] for f in parte.interiors),
                                   x1 - x0, y1 - y0, parte.area, inteira, j in luz))
    return saida


# --- as faces -------------------------------------------------------------------------------------------------------
def _face(nome: str, caminho, normais_dos_trechos, afastar: float, t, regiao, apoios, **k) -> Face:
    """Leva o caminho dos eixos à face de fora dos apoios; na dobra, pela esquadria."""
    normais = []
    for i in range(len(caminho)):
        a, b = normais_dos_trechos[max(0, i - 1)], normais_dos_trechos[min(i, len(caminho) - 2)]
        soma = _soma(a, (1.0, b))
        normais.append(tuple(2 * c / _escalar(soma, soma) for c in soma))
    pontos = [_soma(p, (afastar, n)) for p, n in zip(caminho, normais)]
    face = Face(nome, pontos, normais, t, regiao, list(apoios), afastamento=afastar, **k)
    return face


def _das_mesmas_macros(edificio, base, tipo: str, funcao: str) -> tuple[list, list]:
    """(as barras, as macros) de que `base` faz parte."""
    ids, macros = set(base), []
    for c in edificio.conjuntos_metalicos:
        if c.tipo == tipo and ids.intersection(c.barras.values()):
            macros.append(c)
            ids |= set(c.barras.values())
    return [b for b in edificio.barras_metalicas if b.id in ids and b.funcao == funcao], macros


def macros_de_apoio(edificio, conjunto) -> list:
    """As macros de terças ou de fechamento em que a telha se apoia."""
    onde = {cj.COBRIR: (cj.TERCAS, "Terça"), cj.REVESTIR: (cj.FECHAMENTO, bm.LONGARINA)}.get(conjunto.tipo)
    return _das_mesmas_macros(edificio, conjunto.base, *onde)[1] if onde else []


def macros_com_peso(edificio, conjunto) -> list:
    """As macros que levam o peso da telha às barras: as de apoio e as portas e janelas da parede, que o dão à verga e ao peitoril."""
    from estructo.modelo import aberturas_metalicas as ma
    macros = macros_de_apoio(edificio, conjunto)
    if conjunto.tipo != cj.REVESTIR:
        return macros
    return macros + [x for x in edificio.conjuntos_metalicos if x.tipo == cj.ABERTURA and any(ma.na_macro(m, vao) for vao in ma.vaos([x]) for m in macros)]


def _unir(intervalos) -> list[tuple[float, float]]:
    saida: list[list[float]] = []
    for a, b in sorted(intervalos):
        if saida and a <= saida[-1][1] + NA_LINHA:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return [tuple(x) for x in saida]


def _altura_do_perfil(b) -> float:
    from estructo.modelo.perfis_metalicos import catalogo
    return catalogo()[b.perfil].h / 1000 if b.perfil in catalogo() else 0.0


def _largura_do_perfil(b) -> float:
    from estructo.modelo.perfis_metalicos import catalogo
    return catalogo()[b.perfil].b / 1000 if b.perfil in catalogo() else 0.0


def calhas_do_telhado(edificio, conjunto) -> list[calhas.Calha]:
    """AS.9p: as calhas de uma telha de cobertura, sem paginar as chapas; AS.9o: as de entre as águas também."""
    v = cj.conferir(conjunto.tipo, conjunto.parametros)
    return [x for f in _aguas_do_telhado(edificio, conjunto, v) for x in (f.calha, f.rincao) if x] if com_calha(edificio, conjunto) else []


def aguas_de(edificio, conjunto) -> list[Face]:
    """AS.9z4: as águas de uma telha de cobertura, sem paginar as chapas."""
    return _aguas_do_telhado(edificio, conjunto, cj.conferir(conjunto.tipo, conjunto.parametros))


def com_calha(edificio, conjunto) -> bool:
    v = conjunto.parametros
    return ada.tem_calha(edificio, conjunto) or any(v.get(k, cj.SEM_CALHA) != cj.SEM_CALHA for k in ("calha", "rincao"))


def _aguas_do_telhado(edificio, c, v: dict) -> list[Face]:
    from shapely.geometry import box
    from shapely.ops import unary_union

    from estructo.modelo.macros_secundarias import _aguas, _horizontal, ate_a_calha, ate_o_encontro, na_cumeeira
    tercas, macros = _das_mesmas_macros(edificio, c.base, cj.TERCAS, "Terça")
    tercas = [b for b in tercas if _horizontal(b)]
    if not tercas:
        raise ConjuntoInvalido("escolha as terças")
    u = _unitario([q - p for p, q in zip(tercas[0].inicio, tercas[0].fim)])
    u = _unitario((u[0], u[1], 0.0))
    u = u if u > (0.0, 0.0, 0.0) else tuple(-x + 0.0 for x in u)
    w = (-u[1], u[0], 0.0)
    linhas: list[list] = []                                  # [s, z, trechos em t, meia altura]
    for b in tercas:
        p, q = ((_escalar(x, u), _escalar(x, w), x[2]) for x in (b.inicio, b.fim))
        if abs(p[1] - q[1]) > NA_LINHA:
            continue
        s, z = (p[1] + q[1]) / 2, (p[2] + q[2]) / 2
        linha = next((x for x in linhas if math.dist(x[:2], (s, z)) <= NA_LINHA), None)
        if linha is None:
            linhas.append(linha := [s, z, [], _altura_do_perfil(b) / 2, set()])
        linha[4].add(b.id)
        linha[2].append((min(p[0], q[0]), max(p[0], q[0])))
    linhas.sort()
    abertos = [x for x in ac.do_edificio(edificio) if any(m.id == x.tercas for m in macros)]
    for x in abertos:                                        # AS.9d: a terça cortada no vão conta inteira aqui; o vão sai da telha depois
        ts = sorted(_escalar(x.ponto(t, x.s0), u) for t in (x.a0, x.a1))
        for linha in linhas:
            _t, s, h = x.local(_soma((0.0, 0.0, linha[1]), (linha[0], w)))
            if x.s0 < s < x.s1 and abs(h) <= NA_LINHA and any(abs(p - q) <= NA_LINHA for par in linha[2] for p in par for q in ts):
                linha[2].append(tuple(ts))
    filas = [x[:2] for x in linhas]
    aguas = _aguas(filas) if len(filas) > 1 else []
    curtas = [a for a in aguas if na_cumeeira(filas, a)]
    aguas = [a for a in aguas if a not in curtas]
    if not aguas:
        raise ConjuntoInvalido("a telha precisa de duas terças da mesma água")
    de_cima: dict[int, list] = {}
    for a in aguas:
        for ponta, lado in ((a[0], 0), (a[-1], 1)):
            de_cima.setdefault(ponta, []).append((lado, _rumo(linhas, a, lado)))
    paredes, faces = el.do_edificio(edificio), []
    # AS.9z4: as terças só de cada água, e as calhas, os rufos e as cumeeiras lançados à mão nelas
    vezes = Counter(i for a in aguas for i in a)
    proprias = [frozenset(q for i in a if vezes[i] == 1 or all(vezes[j] > 1 for j in a) for q in linhas[i][4]) for a in aguas]
    das_aguas = [ada.das_tercas(edificio, ids) for ids in proprias]
    par_de = {ponta: tuple(curta) for curta in curtas for ponta in (curta[0], curta[-1])}

    def a_mao(tipo: str, ponta: int, lado: int) -> list:
        """As lançadas na borda de `ponta`, por qualquer das águas que se encontram nela."""
        pontas = par_de.get(ponta, (ponta,))
        achadas = {m.id: (m, x) for a, delas in zip(aguas, das_aguas) if a[lado] in pontas for m, x in delas if m.tipo == tipo}
        return list(achadas.values())
    v_baixos = {}                                            # os valores da calha de cada par do ponto baixo
    for curta in map(tuple, curtas):
        dela = a_mao(cj.CALHAR, curta[0], 0)
        if (dela or v["rincao"] != cj.SEM_CALHA) and ate_a_calha(filas, min(curta)) is not None:
            v_baixos[curta] = ada.entre_aguas(v, dela[0][1]) if dela else v
    dos_lados: dict[tuple, list] = {}                        # AS.9o: os dois lados de cada calha entre águas: (face, Beiral, distância, cota, largura da terça)
    for n, agua in enumerate(aguas, 1):
        caminho = [_soma((0.0, 0.0, linhas[i][1]), (linhas[i][0], w)) for i in agua]
        trechos = [_unitario([y - x for x, y in zip(p, q)]) for p, q in zip(caminho, caminho[1:])]
        normais = [m if m[2] >= 0 else tuple(-x for x in m) for m in (bm._vetorial(d, u) for d in trechos)]  # noqa: SLF001
        ss = [0.0]
        for p, q in zip(caminho, caminho[1:]):
            ss.append(ss[-1] + math.dist(p, q))
        no_par = [any(ponta in curta for curta in curtas) for ponta in (agua[0], agua[-1])]                  # a ponta divide a cumeeira ou a calha com a outra água
        livre = [not no_par[0] and not _encontra(de_cima, agua[0], 0), not no_par[1] and not _encontra(de_cima, agua[-1], 1)]
        passa = [v["inferior"] if livre[0] else 0.0, v["superior"] if livre[1] else 0.0]
        t_meio = sum(x for par in linhas[agua[0]][2] for x in par) / (2 * len(linhas[agua[0]][2]))
        for i in (0, 1):                                     # AS.9e: a telha passa da face das longarinas por fora do pilar
            if livre[i] and paredes:
                para_la = -1.0 if linhas[agua[0]][0] < linhas[agua[-1]][0] else 1.0
                d = el.saliencia(paredes, _soma((0.0, 0.0, 0.0), (t_meio, u), (linhas[agua[-i]][0], w)), tuple(para_la * (1 - 2 * i) * x for x in w))
                passa[i] += max(0.0, d or 0.0) / max(0.2, math.hypot(*trechos[-i][:2]))

        beiral, embaixo, em_cima = None, a_mao(cj.CALHAR, agua[0], 0), a_mao(cj.RUFAR, agua[-1], -1)
        v_beiral = ada.do_beiral(v, embaixo[0][1]) if embaixo else v
        if livre[0] and v_beiral["calha"] != cj.SEM_CALHA:   # AS.9m: a telha acaba dentro da calha
            beiral = _beiral(edificio, v_beiral, linhas[agua[0]], caminho, trechos[0], normais[0], u, tercas)
            cos = math.hypot(*trechos[0][:2])
            passa[0] = (beiral.fim_da_telha - beiral.afastamento * abs(trechos[0][2])) / max(0.2, cos)

        def lateral(t: float, s: float, sinal: float) -> float:
            d = el.saliencia(paredes, _soma((0.0, 0.0, 0.0), (t, u), (s, w)), tuple(sinal * x for x in u))
            return v["lateral"] + max(0.0, d or 0.0)
        lados = []
        for curta in curtas:                                 # a cumeeira ou a calha entre duas terças: metade para cada água
            for ponta, i in ((agua[0], 0), (agua[-1], 1)):
                if ponta in curta:
                    d, x = abs(linhas[curta[0]][0] - linhas[curta[-1]][0]), ate_o_encontro(filas, min(curta))
                    ate = d / 2 if x is None else x if ponta == min(curta) else d - x
                    passa[i] = ate / max(0.2, math.hypot(*trechos[-i][:2]))
                    if tuple(curta) in v_baixos and i == 0:    # AS.9o: a telha acaba dentro da calha
                        lado = _lado_da_calha(edificio, linhas[ponta], caminho, trechos[0], normais[0], u, tercas)
                        passa[0] = (calha_central.fim_da_telha(v_baixos[tuple(curta)], ate) - lado.afastamento * abs(trechos[0][2])) / max(0.2, math.hypot(*trechos[0][:2]))
                        lados.append((tuple(curta), lado, ate))
        caixas, larguras, bordas = [], [], []
        for k, (i, j) in enumerate(zip(agua, agua[1:])):
            comuns = [(max(a, x), min(b, y)) for a, b in _unir(linhas[i][2]) for x, y in _unir(linhas[j][2]) if min(b, y) - max(a, x) > NA_LINHA]
            meio = (linhas[i][0] + linhas[j][0]) / 2
            comuns = [(a - lateral(a, meio, -1.0), b + lateral(b, meio, 1.0)) for a, b in comuns]
            larguras.append(sum(b - a for a, b in comuns))
            de, ate = ss[k] - (passa[0] if k == 0 else 0.0), ss[k + 1] + (passa[1] if k + 2 == len(agua) else 0.0)
            caixas += [box(a, de, b, ate) for a, b in comuns]
            for t, sinal in ((x, s) for a, b in comuns for x, s in ((a, -1.0), (b, 1.0))):
                antes = next((x for x in bordas if x[2] == sinal and abs(x[1] - t) + abs(x[4] - de) < 1e-4), None)
                if antes is not None:                        # a mesma borda, no trecho de cima
                    antes[4] = ate
                else:
                    bordas.append([ar.LATERAIS, t, sinal, de, ate])
        regiao = unary_union(caixas)
        if regiao.is_empty:
            continue
        domos = [(q, x) for x in abertos if (q := _na_agua(x, caminho, trechos, normais, ss, u))]
        if domos:
            regiao = regiao.difference(unary_union([box(*q) for q, _x in domos]))
        arremates = {"Beiral" if livre[0] else "Calha": larguras[0], "Laterais": 2 * (ss[-1] + sum(passa))}
        alto = None
        if livre[1]:
            alto = ar.ALTO
            arremates["Fechamento no alto"] = larguras[-1]
        elif not _segue(de_cima, agua[-1], max((math.acos(min(1.0, _escalar(p, q))) for p, q in zip(trechos, trechos[1:])), default=0.0)):
            alto = ar.CUMEEIRA
            arremates["Cumeeira"] = larguras[-1] / 2         # a outra metade é da água vizinha
        if alto:
            tangente = abs(trechos[-1][2]) / max(1e-9, math.hypot(*trechos[-1][:2]))
            bordas += [[alto, a, b, ate, tangente] for a, b in comuns]
        if not livre[0]:
            arremates["Calha"] /= 2
        if domos:
            arremates[ar.CONTORNO] = sum(2 * (t1 - t0 + s1 - s0) for (t0, s0, t1, s1), _x in domos)
        pav, calha = bm.pavimento_da_cota(edificio, max(linhas[i][1] for i in agua)), None
        for b in (beiral, *(x[1] for x in lados)):
            if b is None:
                continue
            b.faixas = _unir((t, next(x[1] for x in sorted(bordas, key=lambda x: x[1] if x[0] == ar.LATERAIS else math.inf) if x[0] == ar.LATERAIS and x[2] > 0 and x[1] > t))
                             for tipo, t, *resto in bordas if tipo == ar.LATERAIS and resto[0] < 0 and abs(resto[1] + passa[0]) < 1e-6)
            b.projecao += passa[1] * math.hypot(*trechos[-1][:2])                    # da terça do alto ao fim da telha
            b.subida += passa[1] * abs(trechos[-1][2])
        if beiral is not None:
            calha = calhas.Calha(v_beiral, beiral)
        for curta, lado, ate in lados:
            dos_lados.setdefault(curta, []).append((len(faces), lado, ate, ate * lado.tangente, _largura_na_linha(linhas[agua[0]], caminho[0], tercas)))
        faces.append(_face(f"Água {n}", caminho, normais, linhas[agua[0]][3], u, regiao, ss, arremates=arremates, pavimento_id=pav, bordas=bordas, calha=calha,
                           vaos=[(t0, t1, s0, s1, False) for (t0, s0, t1, s1), _x in domos], domos=[x for _q, x in domos],
                           tercas=proprias[n - 1], v_alto=ada.do_alto(v, em_cima[0][1]) if em_cima else {}, de_cima=tuple(m.id for m, _x in em_cima) if alto else (),
                           de_baixo=tuple(m.id for m, _x in embaixo) if beiral is not None or any(agua[0] in curta for curta in v_baixos) else (),
                           inclinacao=min(abs(d[2]) / max(1e-9, math.hypot(d[0], d[1])) for d in trechos)))
    for curta, par in dos_lados.items():
        if len(par) == 2:
            (k, a, da, za, la), (_k, b, db, zb, lb) = par
            origem = _soma(a.origem, (da, a.fora))
            pilares = _pilares_na_linha(edificio, origem, u, a.fora)
            faces[k].rincao = calha_central.CalhaCentral(v_baixos[curta], a, b, (da, db), (za, zb), (la, lb), pilares)
            faces[k].rincao.vizinhas = _ao_longo_da_linha(edificio, faces[k].rincao.beiral)
            for f in (faces[k], faces[_k]):                  # a telha para na calha: não há mais o rincão contado em metros
                f.arremates.pop("Calha", None)
    return faces


def _na_agua(x, caminho, trechos, normais, ss, u) -> tuple[float, float, float, float] | None:
    """(t0, s0, t1, s1) do vão da cobertura nesta água, nas medidas dela; None quando ele está em outra."""
    meio = x.ponto((x.t0 + x.t1) / 2, (x.s0 + x.s1) / 2)
    for a, d, n, s, ate in zip(caminho, trechos, normais, ss, ss[1:]):
        if abs(_escalar([p - q for p, q in zip(meio, a)], n)) <= NA_LINHA and 0.0 <= _escalar([p - q for p, q in zip(meio, a)], d) <= ate - s:
            cantos = [x.ponto(x.t0, x.s0), x.ponto(x.t1, x.s1)]
            ts, dela = sorted(_escalar(p, u) for p in cantos), sorted(s + _escalar([i - j for i, j in zip(p, a)], d) for p in cantos)
            return ts[0], dela[0], ts[1], dela[1]
    return None


def _largura_na_linha(linha, eixo, tercas) -> float:
    """m: a maior largura das terças desta linha."""
    return max((_largura_do_perfil(b) for b in tercas if abs(b.inicio[2] - linha[1]) <= PERTO and _longe_da_linha(b, eixo) <= PERTO), default=0.0)


def _longe_da_linha(b, p) -> float:
    d = _unitario([y - x for x, y in zip(b.inicio, b.fim)])
    ate = [y - x for x, y in zip(b.inicio, p)]
    return math.hypot(*[a - _escalar(ate, d) * q for a, q in zip(ate, d)])


def _lado_da_calha(edificio, linha, caminho, trecho, normal, u, tercas) -> calhas.Beiral:
    """AS.9o: um dos lados da calha entre águas: a terça, a telha e a água que desce por ela."""
    fora = _unitario((-trecho[0], -trecho[1], 0.0))
    return calhas.Beiral(caminho[0], u, fora, abs(trecho[2]) / math.hypot(*trecho[:2]), linha[3], *_alma(caminho[0], fora, normal, tercas), 0.0, None, [],
                         math.dist(caminho[0][:2], caminho[-1][:2]), abs(caminho[-1][2] - caminho[0][2]), [], _piso(edificio))


def _pilares_na_linha(edificio, origem, u, fora) -> list[tuple[float, float]]:
    """[(t do eixo, meia medida ao longo de `u`)] dos pilares embaixo da linha."""
    saida = []
    for p in el.pilares_do(edificio):
        x = [_escalar((q[0] - origem[0], q[1] - origem[1], 0.0), fora) for q in p.cantos]
        if min(x) <= NA_LINHA and max(x) >= -NA_LINHA:
            ts = [_escalar((*q, 0.0), u) for q in p.cantos]
            saida.append(((min(ts) + max(ts)) / 2, (max(ts) - min(ts)) / 2))
    return sorted(saida)


def _ao_longo_da_linha(edificio, central) -> list[tuple[str, float, float, float, float]]:
    """AS.9o: [(nome, x do meio, meia largura, z de baixo, z de cima)] das barras, menos as terças, e das vigas que correm ao longo da calha, a partir da linha dela."""
    from estructo.modelo.perfis_metalicos import catalogo
    pecas = [(b.nome, *bm.eixo_montado(b), _largura_do_perfil(b) / 2, *(s * catalogo()[b.perfil].h / 2000 for s in (-1, 1)))
             for b in edificio.barras_metalicas if b.funcao != "Terça" and b.perfil in catalogo()]
    pecas += [(w.nome, (*p, i.cota - w.dfs), (*q, i.cota - w.dfs), w.b / 2, -w.h, 0.0) for i in edificio.instancias() for pav in edificio.pavimentos if pav.id == i.pavimento_id
              for w in pav.vigas for p, q in zip(w.pontos, w.pontos[1:])]
    saida = []
    for nome, p, q, meia, baixo, alto in pecas:
        if math.dist(p, q) < PERTO or abs(_escalar(_unitario([y - x for x, y in zip(p, q)]), central.t)) < 0.999:
            continue
        d = [x - y for x, y in zip(p, central.origem)]
        ts = sorted(_escalar([x - y for x, y in zip(k, central.origem)], central.t) for k in (p, q))
        if abs(_escalar(d, central.fora)) < 1.0 and any(min(ts[1], t1) - max(ts[0], t0) > NA_LINHA for t0, t1 in central.faixas):
            saida.append((nome, _escalar(d, central.fora), meia, d[2] + baixo, d[2] + alto))
    return saida


def _piso(edificio) -> float:
    """A cota do térreo; sem ele, a mais baixa."""
    terreos = [p.cota for p in edificio.pavimentos if p.tipo == "Térreo" or p.nome.casefold().replace("é", "e").endswith("terreo")]
    return min(terreos or [p.cota for p in edificio.pavimentos] or [0.0])


def _alma(origem, fora, normal, tercas) -> tuple[float, float]:
    """(da linha à face da alma da terça do beiral que olha para fora, meia altura dela), em m, no plano da telha: no U aberto para fora, é a face de dentro."""
    from estructo.modelo.perfis_metalicos import catalogo, contorno
    ao_longo = _unitario([f - _escalar(fora, normal) * n for f, n in zip(fora, normal)])
    faces, meia = [0.0], 0.0
    for b in tercas:
        a, fim = bm.eixo_montado(b)
        x, largura, _altura = bm.eixos_locais(a, fim, b.angulo)
        ate = [p - q for p, q in zip(origem, a)]
        do_eixo = [p - _escalar(ate, x) * q for p, q in zip(ate, x)]
        if b.perfil not in catalogo() or math.hypot(*do_eixo) > PERTO:
            continue
        p = catalogo()[b.perfil]
        secao, sentido = contorno(p), math.copysign(1.0, _escalar(largura, ao_longo))
        cortes = [q[0] + (r[0] - q[0]) * (1e-6 - q[1]) / (r[1] - q[1]) for q, r in zip(secao, [*secao[1:], secao[0]]) if (q[1] > 1e-6) != (r[1] > 1e-6)]
        faces, meia = [max(sentido * u for u in cortes) - _escalar(do_eixo, ao_longo)], p.h / 2000
    return faces[0], meia


def _beiral(edificio, v: dict, linha, caminho, trecho, normal, u, tercas) -> calhas.Beiral:
    """AS.9m: a linha da terça do beiral e o que há embaixo dela, para a calha."""
    fora = _unitario((-trecho[0], -trecho[1], 0.0))
    origem, meia = caminho[0], max((_largura_do_perfil(b) / 2 for b in tercas), default=0.0)

    def longe(p) -> float:
        return _escalar([x - y for x, y in zip(p, origem)], fora)
    parede, topo = 0.0, None
    for c in edificio.conjuntos_metalicos:                   # as telhas das paredes que correm ao longo do beiral, por fora
        if c.tipo != cj.REVESTIR:
            continue
        try:
            dela = cj.conferir(c.tipo, c.parametros)
            faces = _paredes(edificio, c, dela) if dela["lado"] == cj.POR_FORA else []
        except ConjuntoInvalido:
            continue
        alto = pr.do_painel(dela)[0].alto(pr.do_painel(dela)[1])
        for f in faces:
            if _escalar(f.normais[0], fora) > 0.99 and abs(x := longe(f.pontos[0])) <= DO_BEIRAL:
                z = float(f.no_espaco(f.regiao.bounds[0], f.regiao.bounds[3], 0.0)[2]) - origem[2]
                parede, topo = max(parede, x + alto), z if topo is None else max(topo, z)
    pilares = []
    for p in el.pilares_do(edificio):
        x = [longe((*q, 0.0)) for q in p.cantos]
        if min(abs(k) for k in (*x, longe((*p.eixo, 0.0)))) <= DO_BEIRAL:
            pilares.append(_escalar((*p.eixo, 0.0), u))
            parede = max([parede, *(k for k in x if k <= DO_BEIRAL)])
    na_parede, faces = _longarinas_do_beiral(edificio, linha, origem, u, fora)
    parede = max([parede, *faces])      # AS.9q: a longarina por fora do pilar, também sem a telha da parede
    parede = max(parede, meia * abs(normal[2]) + linha[3] * math.hypot(*normal[:2]) + 2 * calhas.MAIOR_ESPESSURA)
    beiral = calhas.Beiral(origem, u, fora, abs(trecho[2]) / math.hypot(*trecho[:2]), linha[3], *_alma(origem, fora, normal, tercas), parede, topo, [],
                         math.dist(caminho[0][:2], caminho[-1][:2]), abs(caminho[-1][2] - caminho[0][2]), pilares, _piso(edificio),
                         na_parede)
    calhas.escolher_barra(v, beiral)
    return beiral


def _longarinas_do_beiral(edificio, linha, origem, u, fora) -> tuple[list[tuple[float, float]], list[float]]:
    """AS.9q: ([(z do eixo, x da face de fora)] das longarinas que correm o beiral todo, a partir do eixo da terça, da mais alta à mais baixa; x da face de cada uma embaixo
    dele, mesmo que não o corra todo)."""
    niveis: list[list] = []                                  # [z, face, trechos em t]
    for b, eixo, meia in longarinas_da_parede(edificio, u, fora):
        x = _escalar([p - q for p, q in zip(eixo[0], origem)], fora) + meia
        if abs(x) > DO_BEIRAL:
            continue
        z = eixo[0][2] - origem[2]
        nivel = next((n for n in niveis if abs(n[0] - z) < 0.01 and abs(n[1] - x) < 0.01), None)
        if nivel is None:
            niveis.append(nivel := [z, x, []])
        nivel[2].append(tuple(sorted(_escalar(p, u) for p in eixo)))
    sem = calhas.FALTA_NAS_PONTAS
    inteiras = [(z, x) for z, x, ts in sorted(niveis, reverse=True) if all(any(c - sem <= a and b <= d + sem for c, d in _unir(ts)) for a, b in _unir(linha[2]))]
    return inteiras, [x for _z, x, ts in niveis if any(c < b and a < d for c, d in ts for a, b in linha[2])]


def longarinas_da_parede(edificio, u, fora) -> list[tuple]:
    """[(barra, eixo do perfil, meia largura dela para `fora`)] das longarinas deitadas ao longo de `u`."""
    saida = []
    for b in edificio.barras_metalicas:
        if b.funcao != "Longarina" or abs(b.fim[2] - b.inicio[2]) > NA_LINHA:
            continue
        x, _largura, _altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)
        if abs(_escalar(x, u)) < 0.999:
            continue
        direita, cima, quartos = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
        saida.append((b, bm.eixo_montado(b), sum(m * abs(_escalar(e, fora)) for m, e in zip(bm.meias_medidas(b.perfil, quartos), (direita, cima)))))
    return saida


def _rumo(linhas, agua, lado: int) -> float:
    """O ângulo da água na ponta de baixo (0) ou de cima (1), da ponta para dentro dela."""
    a, b = (agua[0], agua[1]) if lado == 0 else (agua[-1], agua[-2])
    return math.atan2(linhas[b][1] - linhas[a][1], linhas[b][0] - linhas[a][0])


def _encontra(pontas, i: int, lado: int) -> bool:
    return sum(1 for x, _a in pontas[i] if x == lado) > 1


def _segue(pontas, i: int, dobra: float) -> bool:
    """Se as duas águas que se encontram em `i` formam uma curva só: a quina entre elas não passa muito da maior `dobra` dentro da própria água."""
    if len(pontas[i]) != 2:
        return False
    a, b = (x for _l, x in pontas[i])
    return abs(abs((a - b + math.pi) % (2 * math.pi) - math.pi) - math.pi) < max(DOBRA, 1.5 * dobra)


def _paredes(edificio, c, v: dict) -> list[Face]:
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    from estructo.modelo.aberturas_metalicas import na_parede, vaos
    longarinas, macros = _das_mesmas_macros(edificio, c.base, cj.FECHAMENTO, bm.LONGARINA)
    if not macros:
        raise ConjuntoInvalido("escolha as longarinas de um fechamento")
    por_id, abertos = {b.id: b for b in longarinas}, vaos(edificio.conjuntos_metalicos)
    centro = [sum(getattr(p, k) for p in edificio.pilares) / len(edificio.pilares) for k in "xy"] if edificio.pilares else None
    planos, por_dentro = el.do_edificio(edificio), v["lado"] == cj.POR_DENTRO
    faces = []
    for m in macros:
        a, b, _topo_b, topo_a = m.pontos[:4]
        contorno = cp.do_fechamento(m)                       # AS.9z2: o contorno é o da parede, sem o oitão nem o beiral
        vm = {**cj.padroes(cj.FECHAMENTO), **m.parametros}
        u, largura, topo = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), math.dist(a[:2], b[:2]), topo_a[2]
        for r, desvio in cj._repeticoes(vm, m.normal):  # noqa: SLF001
            pe, n = _soma(a, (1.0, desvio)), (-u[1], u[0], 0.0)
            plano = next((p for p in planos if p.macro == m.id and p.r == r), None)
            if plano is not None:                            # AS.9e: o lado de fora é o da longarina
                n = tuple(-x + 0.0 for x in plano.fora) if por_dentro else plano.fora
            else:
                meio = _soma(pe, (largura / 2, u))
                fora = _escalar(n, (meio[0] - centro[0], meio[1] - centro[1], 0.0)) if centro else 1.0
                n = tuple(-x + 0.0 for x in n) if (fora >= 0) == por_dentro else n
            minhas = [por_id[i] for k, i in m.barras.items() if k.startswith(r) and i in por_id]
            if not minhas:
                continue
            trechos = _unir(sorted((_escalar([p - q for p, q in zip(x, pe)], u) for x in (b.inicio, b.fim))) for b in minhas)
            # a face das longarinas, medida da linha para o lado da telha
            afastamento = max(_escalar(bm.deslocamento(b), n) + _altura_do_perfil(b) / 2 for b in minhas if abs(b.inicio[2] - b.fim[2]) <= PERTO)
            sobras = []
            for k, x in enumerate((0.0, largura)):           # AS.9e: no canto, até a face das longarinas da outra parede
                d = el.saliencia(planos, _soma(pe, (x, u)), tuple((2 * k - 1) * q for q in u), por_dentro)
                sobras.append(v["lateral"] + (plano.pontas[k] if plano and not por_dentro else 0.0) if d is None else d)
            esq, dir_ = sobras
            alto = [box(-esq, pe[2] - v["inferior"], largura + dir_, topo + v["superior"])] if contorno is None else \
                [contorno.regiao(v["inferior"], v["superior"], esq, dir_)]
            for b in edificio.barras_metalicas if vm["oitao"] and contorno is None else ():
                if b.funcao not in ("Viga de cobertura", "Banzo"):
                    continue
                p, q = sorted(((_escalar(w, u), x[2], _escalar(w, n)) for x in (b.inicio, b.fim) for w in ([i - j for i, j in zip(x, pe)],)))
                if max(abs(p[2]), abs(q[2])) <= NA_LINHA and q[0] - p[0] > NA_LINHA and max(p[1], q[1]) >= topo - NA_LINHA:
                    # no canto, a telha que passa da viga acompanha a inclinação dela
                    cai = (q[1] - p[1]) / (q[0] - p[0])
                    if p[0] <= NA_LINHA and esq > v["lateral"]:
                        p = (-esq, p[1] - cai * (esq + p[0]))
                    if q[0] >= largura - NA_LINHA and dir_ > v["lateral"]:
                        q = (largura + dir_, q[1] + cai * (largura + dir_ - q[0]))
                    alto.append(Polygon([(p[0], topo - PERTO), (q[0], topo - PERTO), (q[0], max(topo, q[1]) + v["superior"]),
                                         (p[0], max(topo, p[1]) + v["superior"])]).buffer(0))
            for b in edificio.barras_metalicas if v["beiral"] and contorno is None else ():
                if b.funcao != "Terça":
                    continue
                p, q = sorted(((_escalar(w, u), x[2], _escalar(w, n)) for x in (b.inicio, b.fim) for w in ([i - j for i, j in zip(x, pe)],)))
                if max(abs(p[2]), abs(q[2])) <= DO_BEIRAL and abs(p[1] - q[1]) <= NA_LINHA < q[0] - p[0] and p[1] > topo + v["superior"]:
                    x0, x1 = (x - esq if x <= NA_LINHA else x + dir_ if x >= largura - NA_LINHA else x for x in (p[0], q[0]))
                    alto.append(box(x0, topo - PERTO, x1, p[1]))
            faixas = unary_union([box(x0 - (esq if x0 <= NA_LINHA else 0.0), -1e4, x1 + (dir_ if x1 >= largura - NA_LINHA else 0.0), 1e4)
                                  for x0, x1 in trechos])
            cheia = unary_union(alto) if contorno is not None and vm["vaos"] == cj.TODOS else unary_union(alto).intersection(faixas)
            buracos = [(x, vao) for vao in abertos if (x := na_parede(vao, pe, u, largura))]
            if fx.do_isofachada(pr.do_painel(v)[0]):
                buracos = [(x, vao) if vao.contorno else _ate_a_face(edificio, pe, u, n, afastamento, x, vao) for x, vao in buracos]
            regiao = cheia.difference(unary_union([vao.na_parede(pe, u) for _x, vao in buracos])) if buracos else cheia
            regiao = regiao.simplify(1e-4)
            x0, pe_da_telha, x1, alto_da_telha = regiao.bounds
            contornos = {}                                    # AS.9z3: o vão poligonal, pela ordem dele em `vaos_na_telha`
            vaos_na_telha = []                                # (x0, x1, z0, z1, se o vão chega ao pé da telha)
            for x, vao in buracos:
                z0, z1 = max(vao.z0, pe_da_telha), min(vao.z1, alto_da_telha)
                if z1 - z0 > NA_LINHA:
                    if vao.contorno:
                        inteiro = vao.na_parede(pe, u).intersection(box(-1e4, pe_da_telha, 1e4, alto_da_telha))
                        contornos[len(vaos_na_telha)] = max(getattr(inteiro, "geoms", [inteiro]), key=lambda q: q.area)
                    vaos_na_telha.append((*x, z0, z1, vao.z0 <= max(pe[2], pe_da_telha) + NA_LINHA))
            arremates = {"Pé da parede": x1 - x0 - sum(ar.no_pe(contornos.get(k), x) for k, x in enumerate(vaos_na_telha)), "Cantos": 0.0}
            cantos = []
            for x, y, sinal in ((x0, -esq, -1.0), (x1, largura + dir_, 1.0)):
                if abs(x - y) <= PERTO:
                    _a, z0, _b, z1 = regiao.intersection(box(x - NO_CANTO, -1e4, x + NO_CANTO, 1e4)).bounds
                    cantos.append((x, sinal, _soma(pe, (0.0 if sinal < 0 else largura, u))[:2], z0, z1))
            if vaos_na_telha:
                arremates["Contorno das aberturas"] = sum(ar.em_volta(contornos.get(k), x) for k, x in enumerate(vaos_na_telha))
            base = (pe[0], pe[1], 0.0)
            faces.append(_face(f"{m.nome}{'.' + r.rstrip('|') if r else ''}", [base, (*base[:2], 1.0)], [n], afastamento, u, regiao,
                               _sem_repetir(b.inicio[2] for b in minhas), arremates=arremates, pavimento_id=bm.pavimento_da_cota(edificio, topo), cantos=cantos,
                               vaos=vaos_na_telha, contornos=contornos, no_vao={k: _no_vao(edificio, pe, u, n, x) for k, x in enumerate(vaos_na_telha)}))
    if not faces:
        raise ConjuntoInvalido("escolha as longarinas de um fechamento")
    return faces


def _no_vao(edificio, pe, u, n, vao) -> list[float]:
    """As cotas das longarinas da parede que passam por mais da metade da largura do vão (x0, x1, …), embaixo, em cima ou na borda dele."""
    saida = []
    for b in edificio.barras_metalicas:
        if b.funcao == bm.LONGARINA and abs(b.inicio[2] - b.fim[2]) <= NA_LINHA:
            p, q = ([i - j for i, j in zip(w, pe)] for w in (b.inicio, b.fim))
            x0, x1 = sorted((_escalar(p, u), _escalar(q, u)))
            if max(abs(_escalar(w, n)) for w in (p, q)) <= NA_LINHA and min(x1, vao[1]) - max(x0, vao[0]) > (vao[1] - vao[0]) / 2:
                saida.append(b.inicio[2])
    return sorted(saida)


def _ate_a_face(edificio, pe, u, n, afastamento: float, x: tuple, vao) -> tuple:
    """AS.2z7: o vão do Isofachada, que vai até a face das barras em volta dele, e não ao eixo delas, para o painel cobrir a mesa inteira, como nas figuras do
    manual: ((x0, x1), vão). A barra que não encosta no painel não muda o lado dela."""
    from dataclasses import replace
    (x0, x1), z0, z1 = x, vao.z0, vao.z1
    lados = {"x0": 0.0, "x1": 0.0, "z0": 0.0, "z1": 0.0}
    for b in (b for b in edificio.barras_metalicas if b.funcao in (bm.LONGARINA, bm.OMBREIRA, bm.MONTANTE)):
        p, q = ([i - j for i, j in zip(w, pe)] for w in (b.inicio, b.fim))
        if max(abs(_escalar(w, n)) for w in (p, q)) > NA_LINHA or abs(_escalar(bm.deslocamento(b), n) + _altura_do_perfil(b) / 2 - afastamento) > NA_LINHA / 2:
            continue
        xs, zs, meia = sorted((_escalar(p, u), _escalar(q, u))), sorted((b.inicio[2], b.fim[2])), _largura_do_perfil(b) / 2
        if zs[1] - zs[0] <= NA_LINHA and min(xs[1], x1) - max(xs[0], x0) > (x1 - x0) / 2:
            lados |= {k: meia for k, z in (("z0", z0), ("z1", z1)) if abs(zs[0] - z) <= NA_LINHA}
        elif xs[1] - xs[0] <= NA_LINHA and min(zs[1], z1) - max(zs[0], z0) > (z1 - z0) / 2:
            lados |= {k: meia for k, t in (("x0", x0), ("x1", x1)) if abs(xs[0] - t) <= NA_LINHA}
    a, b, c, d = lados["x0"], lados["x1"], lados["z0"], lados["z1"]
    if min(x1 - x0 - a - b, z1 - z0 - c - d) < NA_LINHA:
        return x, vao
    da_esquerda = a if _escalar(vao.u, u) > 0 else b
    return (x0 + a, x1 - b), replace(vao, p=_soma(vao.p, (da_esquerda, vao.u), (c, (0.0, 0.0, 1.0))), largura=vao.largura - a - b, altura=vao.altura - c - d)


def _sem_repetir(valores) -> list[float]:
    from estructo.modelo.macros_secundarias import _sem_repetir as sem
    return sem(valores)


def areas(edificio, c, v: dict) -> list[Face]:
    from shapely.geometry import box
    if len(c.pontos) != 4:
        raise ConjuntoInvalido("faltam pontos")
    a, b, _c, d = c.pontos
    if min(math.dist(a, b), math.dist(a, d)) < 0.3:
        raise ConjuntoInvalido("marque dois cantos opostos da área")
    aberturas = [x for x in edificio.conjuntos_metalicos if x.tipo == cj.VAZAR]
    u, w = _unitario([q - p for p, q in zip(a, b)]), _unitario([q - p for p, q in zip(a, d)])
    lados, n = (math.dist(a, b), math.dist(a, d)), bm._vetorial(u, w)  # noqa: SLF001
    n = n if n[2] > 1e-6 or abs(n[2]) <= 1e-6 and _escalar(n, c.normal) >= 0 else tuple(-x + 0.0 for x in n)
    faces = []
    marcados = lados
    for r, desvio in cj._repeticoes(v, n):  # noqa: SLF001
        o, lados = _soma(a, (1.0, desvio)), marcados
        if v["linha"] == pr.DECK and v["borda"] == cj.ATE_A_MESA and abs(n[2]) > 1 - 1e-3:
            antes, depois = _ate_a_mesa(edificio, c, o, u, w, n, lados)
            o, lados = _soma(o, (-antes[0], u), (-antes[1], w)), tuple(x + y + z for x, y, z in zip(antes, lados, depois))
        nos_eixos = _apoios_da_area(edificio, o, u, w, n, lados)
        total = [sum(x.t1 - x.t0 for x in xs) for xs in nos_eixos]
        # as chapas atravessam os apoios que mais correm na área; sem apoio, o lado menor
        em_u = {cj.HORIZONTAL_DA_VISTA: True, cj.VERTICAL_DA_VISTA: False}.get(v["sentido"], total[0] > total[1] if any(total) else lados[0] < lados[1])
        s, t, ls, lt, apoios, paralelas = (u, w, *lados, *nos_eixos) if em_u else (w, u, *lados[::-1], *nos_eixos[::-1])
        regiao, achados = box(0.0, 0.0, lt, ls), None
        if aberturas and abs(n[2]) > 1 - 1e-3:               # AS.9s
            tortas = lambda t0, s0, t1, s1, o=o, em_u=em_u: _obliquas(edificio, o, u, w, n, lados, (s0, t0, s1, t1) if em_u else (t0, s0, t1, s1))  # noqa: E731
            achados = aberturas_piso.na_face(aberturas, v["linha"] == pr.DECK, o, t, s, n, (lt, ls), apoios, paralelas, tortas)
            for x in achados.vaos:
                resta = regiao.difference(box(x.t0, x.s0, x.t1, x.s1))
                if resta.is_empty or resta.geom_type != "Polygon" or max(abs(p - q) for p, q in zip(resta.bounds, regiao.bounds)) > 1e-6:
                    achados.falhas[x.id] = f"{x.nome} {'toma a área inteira' if resta.is_empty else 'divide a área em duas ou tira um lado inteiro dela'}: mude os cantos da área"
                    continue
                regiao = resta
            achados.vaos = [x for x in achados.vaos if x.id not in achados.falhas]
        faces.append(_face(f"Área {r.rstrip('|') or 1}", [o, _soma(o, (ls, s))], [n], v["afastar"], t, regiao,
                           _sem_repetir(x.s for x in apoios), arremates={"Perímetro": 2 * (ls + lt)}, donos=apoios, paralelas=paralelas, obliquas=_obliquas(edificio, o, u, w, n, lados),
                           pavimento_id=bm.pavimento_da_cota(edificio, max(o[2], _soma(o, (ls, s))[2]))))
        if achados is not None:
            _abrir_a_area(faces[-1], achados, edificio)
    return faces


def _ate_a_mesa(edificio, c, o, u, w, n, lados) -> tuple[list[float], list[float]]:
    """AS.2z7: m que cada lado da laje anda até a ponta de fora da mesa da viga de aço debaixo dele: (no começo, no fim), em u e em w. O lado fica onde foi
    marcado se outra laje encosta nele, se já passa da mesa ou se as vigas não o acompanham inteiro. Cada lado anda o que pede a viga de mesa mais estreita dele."""
    from shapely.geometry import LineString, Polygon

    from estructo.modelo import perfis_metalicos as pf
    outras = []                                              # as lajes da mesma cota, com as repetidas
    for x in edificio.conjuntos_metalicos:
        if x.tipo == cj.AREA and x.id != c.id and len(x.pontos) == 4:
            vx = {**cj.padroes(cj.AREA), **x.parametros}
            if any(abs(x.pontos[0][2] + desvio[2] - o[2]) <= NA_LINHA for _r, desvio in cj._repeticoes(vx, (0.0, 0.0, 1.0))):  # noqa: SLF001
                outras.append(Polygon([p[:2] for p in x.pontos]))
    embaixo = []                                             # (ponta, ponta em (u, w), meia mesa)
    for p, q, folga, _tipo, peca, *_ in _pecas_sob_a_area(edificio):
        w0, w1 = ([x - y for x, y in zip(z, o)] for z in (p, q))
        if peca.perfil and max(abs(_escalar(w0, n)), abs(_escalar(w1, n))) <= folga:
            embaixo.append((*((_escalar(x, u), _escalar(x, w)) for x in (w0, w1)), pf.perfil(peca.perfil).b / 2000))
    saida: tuple[list, list] = ([0.0, 0.0], [0.0, 0.0])
    for k in (0, 1):
        outro = 1 - k
        for ponta, onde, fora in ((0, 0.0, -1.0), (1, lados[k], 1.0)):
            nela = [(min(p[outro], q[outro]), max(p[outro], q[outro]), fora * (p[k] - onde) + meia) for p, q, meia in embaixo
                    if abs(p[k] - q[k]) <= NA_LINHA and abs(p[k] - onde) < meia]
            coberto, ate = 0.0, 0.0
            for t0, t1, _anda in sorted(nela):
                coberto += max(0.0, min(t1, lados[outro]) - max(t0, ate))
                ate = max(ate, t1)
            if coberto < 0.9 * lados[outro]:
                continue
            anda = min(x[2] for x in nela)
            cantos = [_soma(o, ((onde + fora * (anda / 2 + 0.01)), (u, w)[k]), (t, (u, w)[outro]))[:2] for t in (0.05 * lados[outro], 0.95 * lados[outro])]
            if not any(x.distance(LineString(cantos)) < anda / 2 + 0.01 for x in outras):
                saida[ponta][k] = max(0.0, anda)
    return saida


def _abrir_a_area(face: Face, achados, edificio) -> None:
    """AS.9s: os vãos e as barras do requadro deles na face."""
    face.domos, face.falhas = achados.vaos, achados.falhas
    face.vaos = [(x.t0, x.t1, x.s0, x.s1) for x in achados.vaos]
    for x in achados.vaos:
        travessas, barrotes = aberturas_piso.da_face(face, x, edificio.barras_metalicas)
        face.travessas += travessas
        face.barrotes += barrotes
    if achados.vaos:                                         # o contorno que cai na borda da área já está no perímetro dela
        face.arremates[ar.CONTORNO] = face.regiao.length - face.arremates["Perímetro"]
        if face.arremates[ar.CONTORNO] <= 1e-6:
            del face.arremates[ar.CONTORNO]


def _pecas_sob_a_area(edificio):
    """O topo de cada peça: (ponta, ponta, folga para o plano, tipo, elemento, pavimento, ocorrência, abscissa da primeira ponta no eixo da peça)."""
    from estructo.modelo import desnivel_do_nivel
    from estructo.modelo import pavimento_tipo as pt
    por_id = {p.id: p for p in edificio.pavimentos}
    for i in edificio.instancias():
        for viga in por_id[i.pavimento_id].vigas:
            r, x = pt.ler(viga, i.pavimento_id, i.indice), 0.0
            comprimento = sum(math.dist(p, q) for p, q in zip(r.pontos, r.pontos[1:]))
            topo = i.cota - desnivel_do_nivel(por_id[i.pavimento_id], r.nivel_auxiliar) - r.dfs
            cai = (r.dfs_fim - r.dfs) / comprimento if r.dfs_fim is not None and comprimento else 0.0        # a viga inclinada
            for p, q in zip(r.pontos, r.pontos[1:]):
                y = x + math.dist(p, q)
                yield (*p, topo - cai * x), (*q, topo - cai * y), NA_LINHA, "Viga", viga, i.pavimento_id, i.indice, x
                x = y
    for b in edificio.barras_metalicas:
        if b.funcao not in bm.NAO_CRUZAM:
            yield b.inicio, b.fim, _altura_do_perfil(b) / 2 + NA_LINHA, "Barra", b, "", 1, 0.0


def _apoios_da_area(edificio, o, u, w, n, lados) -> tuple[list[Apoio], list[Apoio]]:
    """Os apoios que as chapas ao longo de `u` atravessam e os que as chapas ao longo de `w` atravessam."""
    saida: tuple[list, list] = ([], [])
    for p, q, folga, tipo, peca, pav, ocorrencia, x in _pecas_sob_a_area(edificio):
        w0, w1 = ([a - b for a, b in zip(z, o)] for z in (p, q))
        if max(abs(_escalar(w0, n)), abs(_escalar(w1, n))) > folga:
            continue
        for k, (ao_longo, corre) in enumerate(((u, w), (w, u))):
            s0, s1 = _escalar(w0, ao_longo), _escalar(w1, ao_longo)
            t0, t1 = _escalar(w0, corre), _escalar(w1, corre)
            de, ate = max(min(t0, t1), 0.0), min(max(t0, t1), lados[1 - k])
            if abs(s0 - s1) <= NA_LINHA and ate - de > NA_LINHA and -NA_LINHA <= s0 <= lados[k] + NA_LINHA:
                sentido = 1.0 if t1 > t0 else -1.0
                saida[k].append(Apoio(s0, de, ate, tipo, peca.id, peca.nome, pav, ocorrencia, x + sentido * (de - t0), sentido))
    return saida


def _obliquas(edificio, o, u, w, n, lados, caixa=None) -> list[str]:
    """`caixa`: só as que cruzam este retângulo em (u, w)."""
    from shapely.geometry import LineString, box
    dentro, saida = box(*caixa) if caixa else box(NA_LINHA, NA_LINHA, lados[0] - NA_LINHA, lados[1] - NA_LINHA), []
    for p, q, folga, _tipo, peca, *_ in _pecas_sob_a_area(edificio):
        w0, w1 = ([a - b for a, b in zip(z, o)] for z in (p, q))
        a, b = ((_escalar(x, u), _escalar(x, w)) for x in (w0, w1))
        if max(abs(_escalar(w0, n)), abs(_escalar(w1, n))) <= folga and min(abs(a[0] - b[0]), abs(a[1] - b[1])) > NA_LINHA \
                and LineString([a, b]).intersection(dentro).length > NA_LINHA:
            saida.append(peca.nome)
    return list(dict.fromkeys(saida))


# --- a macro inteira ------------------------------------------------------------------------------------------------
def paginar(edificio, conjunto) -> Paginacao:
    """As chapas da macro no edifício de agora; `ConjuntoInvalido` com o motivo."""
    v = cj.conferir(conjunto.tipo, conjunto.parametros)
    produto, variante = pr.do_painel(v)
    faces = {cj.COBRIR: _aguas_do_telhado, cj.REVESTIR: _paredes, cj.AREA: areas}[conjunto.tipo](edificio, conjunto, v)
    chapas = [x for k, f in enumerate(faces) for x in _cortar(k, f, v, produto)]
    if not chapas:
        raise ConjuntoInvalido("nenhuma chapa com estes valores")
    apoio = max((b - a for f in faces for a, b in zip(f.apoios, f.apoios[1:])), default=0.0)
    area = sum(f.regiao.area for f in faces)
    p = Paginacao(produto, variante, faces, chapas, area, apoio, [], prfv=pr.translucida(produto, v["translucida_e"]) if tem_luz(v) else None)
    if produto.concreto:
        p.concreto = area * max(0.0, v["laje"] - produto.concreto)
    p.pecas = ar.montar(edificio, conjunto, v, produto, variante, faces)
    p.avisos = _avisos(edificio, conjunto, v, p)
    return p


def _curva(f: Face) -> bool:
    """Se a água muda de inclinação de um apoio para o outro, como no arco; na reta há um ponto por terça, todos alinhados."""
    quedas = [abs(b[2] - a[2]) / plano for a, b in zip(f.pontos, f.pontos[1:]) if (plano := math.dist(a[:2], b[:2])) > 1e-6]
    return bool(quedas) and max(quedas) - min(quedas) > 5e-3


def _avisos(edificio, conjunto, v: dict, p: Paginacao) -> list[str]:
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.unidades import formatar_numero as num
    saida = []
    if conjunto.tipo == cj.AREA and any(len(f.apoios) < 2 for f in p.faces):
        saida.append("Faltam vigas ou barras sob as chapas nesta área.")
    if conjunto.tipo == cj.AREA and v["leva_carga"] and any(0.1 < f.normais[0][2] and not csd.horizontal(f) for f in p.faces):
        saida.append("A área inclinada não leva carga às vigas.")
    if conjunto.tipo == cj.AREA and v["leva_carga"] and (outras := [n for f in p.faces if csd.horizontal(f) for n in csd.no_mesmo_lugar(edificio, conjunto, f)]):
        saida.append(f"Já há laje lançada aqui ({', '.join(dict.fromkeys(outras))}): a carga dela se soma à desta área.")
    if conjunto.tipo == cj.AREA and v["leva_carga"] and (tortas := list(dict.fromkeys(n for f in p.faces if csd.horizontal(f) for n in f.obliquas))):
        saida.append(f"{', '.join(tortas)}: oblíqua às chapas, não recebe a carga da área.")
    if p.variante.apoio and p.apoio > p.variante.apoio + 0.01:
        saida.append(f"Apoios a até {num(p.apoio, 2)} m; o fabricante limita este produto a {num(p.variante.apoio, 2)} m.")
    if conjunto.tipo == cj.COBRIR and (menor := min(f.inclinacao for f in p.faces)) < p.produto.inclinacao - 1e-3 and not any(_curva(f) for f in p.faces):
        saida.append(f"Inclinação de {num(100 * menor, 1)} %; o catálogo de telhas pede {num(100 * p.produto.inclinacao, 1).removesuffix(',0')} % ou mais.")
    if p.produto.linha == pr.FIBROCIMENTO and v.get("carga") == cj.TROCAR:
        saida.append("O peso é o da telha seca. Some à carga das terças a água que o fibrocimento absorve e volte para «Manter a da macro».")
    if conjunto.tipo == cj.COBRIR:
        saida += ac.sem_lugar(edificio)
        saida += ada.sem_lugar(edificio, conjunto).values()
    if conjunto.tipo == cj.AREA:                             # AS.9s
        saida += [a for f in p.faces for a in (*(f"{texto[0].upper()}{texto[1:]}." for texto in f.falhas.values()), *aberturas_piso.avisos_da_face(f, edificio.barras_metalicas))]
    if p.prfv:
        if p.faixa_de_luz > LUZ_MAXIMA + 5e-4:
            saida.append(f"A telha translúcida ocupa {num(100 * p.faixa_de_luz, 0)} % da cobertura; o fabricante indica de 10 a 20 %.")
        if any(x.fiada for x in p.chapas if x.translucida):
            pede = 0.14 if all(0.176 <= f.inclinacao <= 0.364 for f in p.faces) else 0.20                   # tan de 10° e de 20°
            if v["recobrimento"] < pede - 1e-6:
                saida.append(f"Recobrimento de {num(100 * v['recobrimento'], 0)} cm na emenda; a telha translúcida pede {num(100 * pede, 0)} cm nesta inclinação.")
    todas = [x for f in p.faces for x in (f.calha, f.rincao) if x]
    saida += dict.fromkeys(a for x in todas for a in x.avisos())
    if conjunto.tipo == cj.COBRIR and v["rincao"] != cj.SEM_CALHA and not any(f.rincao for f in p.faces):
        saida.append("Não há onde pôr a calha entre águas. Ela fica entre duas águas retas que se encontram na mesma altura, com uma terça de cada lado: "
                     "uma só macro de terças nas duas, com «Uma de cada lado» em «Na calha entre águas».")
    if (planta := sum(x.area for x in todas if x.v["chuva"] == ap.CHUVA_SEM_DADOS)) > ap.AREA_SEM_DADOS:
        saida.append(f"Chuva de 150 mm/h numa cobertura de {num(planta, 0)} m²: a NBR 10844 só a aceita sem dados do local até 100 m².")
    if p.produto.laje_minima and v["laje"] < p.produto.laje_minima - 1e-6:
        saida.append(f"A laje com {p.produto.nome} tem {num(100 * p.produto.laje_minima, 0)} cm ou mais.")
    if v.get("carga", cj.MANTER) == cj.MANTER:
        for m in macros_com_peso(edificio, conjunto):
            q = {**cj.padroes(m.tipo), **m.parametros}["permanente"]
            if p.peso > q + 5e-4:
                saida.append(f"O produto pesa {num(p.peso, 3)} kN/m² e {m.nome} tem {num(q, 3)} kN/m² de telha. Troque a carga ou o produto.")
    return saida


CONECTOR, TRANSLUCIDA = "Conector", "Telha translúcida"
LUZ_MAXIMA = 0.20                             # AS.9d: da área da cobertura, manual da Fortlev


# --- lista ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Item:
    marca: str
    macro: str
    produto: str
    quantidade: int
    largura: float                            # m
    comprimento: float
    corte: str                                # «Inteira», «Cortada na largura», «Recortada»
    area: float                               # m² das chapas do item
    massa: float                              # kg


def _cm(v: float) -> float:
    return round(v + 1e-6, 2) + 0.0


def corte_da(c: Chapa) -> str:
    return "Inteira" if c.inteira else "Cortada" if c.area > c.largura * c.comprimento - 1e-6 else "Recortada"


def forma(face: Face, c: Chapa, util: float) -> tuple:
    """Os contornos da chapa como se vê de fora, em m, a partir da borda da largura útil e do pé dela. Em duas paredes opostas o t corre no mesmo
    sentido, e a mesma forma em (t, s) dá uma chapa direita e outra esquerda."""
    s = np.subtract(face.pontos[1], face.pontos[0])
    direita = np.dot(np.cross(face.t, s), face.normais[0]) > 0
    pe = min(q[1] for q in c.contorno)
    return tuple(tuple((t - c.t0 if direita else util - (t - c.t0), s - pe) for t, s in anel) for anel in (c.contorno, *c.furos))


def _chave_da_forma(aneis) -> tuple:
    """A mesma para a mesma forma, qualquer que seja o ponto em que o contorno começa e o sentido dele."""
    return tuple(sorted(tuple(sorted((_cm(x), _cm(y)) for x, y in anel)) for anel in aneis))


def grupos(p: Paginacao) -> list[tuple[float, float, str, list[Chapa]]]:
    """[(comprimento, largura, corte, chapas iguais)], na ordem das marcas; iguais ao centímetro, com a medida da maior, em mm. As recortadas só se juntam
    com a mesma forma (AS.9b); as translúcidas vêm no fim (AS.9d)."""
    saida: dict[tuple, list[Chapa]] = {}
    for c in p.chapas:
        corte = corte_da(c)
        chave = _chave_da_forma(forma(p.faces[c.face], c, p.produto.util)) if corte == "Recortada" else ()
        saida.setdefault((c.translucida, -round(c.comprimento, 2), -round(c.largura, 2), corte, chave), []).append(c)
    return [(round(max(c.comprimento for c in xs), 3), round(max(c.largura for c in xs), 3), chave[3], xs) for chave, xs in sorted(saida.items(), key=lambda g: g[0])]


def grupos_de_arremates(p: Paginacao) -> list[tuple[float, float, list]]:
    """[(comprimento, desenvolvimento, arremates iguais)], na ordem das marcas; o contorno só se junta com o de vão igual."""
    saida: dict[tuple, list] = {}
    for x in p.pecas:                                        # o primeiro arredondamento tira o resto da conta, que separava peças iguais
        saida.setdefault((x.tipo, round(round(x.comprimento, 6), 2), round(round(x.desenvolvimento, 6), 2), (*x.vao, x.medida) if x.medida else x.vao), []).append(x)
    return [(round(max(x.comprimento for x in xs), 3), largura, xs) for (_tipo, _c, largura, _vao), xs in
            sorted(saida.items(), key=lambda g: (g[0][0], -g[0][1], g[0][3]))]


def marcas(nome: str, p: Paginacao) -> tuple[dict[Chapa, str], list[tuple]]:
    """({chapa: marca}, [(arremate, marca)], na ordem de `p.pecas`) da macro `nome`, as mesmas da lista."""
    dos = {id(x): f"{nome}-A{k}" for k, (_c, _l, xs) in enumerate(grupos_de_arremates(p), 1) for x in xs}
    return {c: f"{nome}-{k}" for k, (*_m, xs) in enumerate(grupos(p), 1) for c in xs}, [(x, dos[id(x)]) for x in p.pecas]


def lista(edificio) -> tuple[list[Item], dict[str, dict[str, float]], list[str]]:
    """(as chapas iguais juntas, os arremates de cada macro em metros, os avisos) de todos os fechamentos do edifício."""
    itens, arremates, avisos = [], {}, []
    for c in edificio.conjuntos_metalicos:
        if c.tipo not in cj.SEM_BARRAS:
            continue
        try:
            p = paginar(edificio, c)
        except ConjuntoInvalido as erro:
            avisos.append(f"{c.nome}: {erro}.")
            continue
        avisos += [f"{c.nome}: {a}" for a in p.avisos]
        arremates[c.nome] = p.arremates()
        for k, (comprimento, largura, corte, xs) in enumerate(grupos(p), 1):
            area = sum(x.area for x in xs)
            itens.append(Item(f"{c.nome}-{k}", c.nome, p.nome_da(xs[0]), len(xs), largura, comprimento, corte, area, area * p.da_chapa(xs[0]).peso))
        for k, (comprimento, largura, xs) in enumerate(grupos_de_arremates(p), 1):
            massa = sum(x.massa for x in xs)
            itens.append(Item(f"{c.nome}-A{k}", c.nome, xs[0].nome, len(xs), largura, comprimento, ARREMATE, sum(x.area for x in xs), massa))
    from estructo.modelo import vigas_mistas as mistas                       # AS.9g: os pinos das vigas mistas, no fim
    trechos, sem_pinos = mistas.trechos(edificio)
    por: dict[tuple, int] = {}
    for t in trechos:
        if t.linhas:
            por[t.macro, t.pino, t.d, t.hcs] = por.get((t.macro, t.pino, t.d, t.hcs), 0) + t.quantos
    itens += [Item(f"{macro}-C1", macro, pino, n, d, h, CONECTOR, 0.0, n * mistas.massa_do_pino(d, h)) for (macro, pino, d, h), n in por.items()]
    from estructo.aco import armadura_laje_mista as al                      # AS.9j
    avisos += dict.fromkeys(f"{x.macro.nome}: {x.tela_fraca}." for x in al.do_edificio(edificio) if x.tela_fraca)
    return itens, arremates, [*avisos, *dict.fromkeys(texto for _id, texto in sem_pinos)]


def descrever(edificio, conjunto) -> str:
    """Uma frase com o produto, as chapas, a área e a massa."""
    from estructo.unidades import formatar_numero as num
    try:
        p = paginar(edificio, conjunto)
    except ConjuntoInvalido as erro:
        return f"sem chapas: {erro}."
    return f"{p.produto.nome}, {p.variante.nome}: {len(p.chapas)} chapas, {num(p.area, 1)} m², {num(p.massa, 0)} kg." + (
        f" Translúcida em {num(100 * p.faixa_de_luz, 0)} % da área." if p.prfv else "")
