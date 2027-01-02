"""Peças pré-moldadas do edifício (PRE.4, D-2786): o que a fábrica produz, com o comprimento real, as folgas, o volume e
o peso. Sem Qt.

Viga: uma peça por vão, cortada nas faces dos apoios menos a folga (NBR 9062:2017, 3.1). A viga que passa sobre o topo do
pilar ou de outra viga só é cortada no nó de definição (vértice do eixo) que cai no apoio, com uma folga entre as duas peças. A
que assenta na aba de um T ou L invertido vai até a alma dele (PRE.5c). Pilar: uma
peça do fundo do cálice ao topo, com todos os lances.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

from estructo.normas.materiais_6118 import PESO_ESPECIFICO_CONCRETO_ARMADO
from estructo.unidades import KN_POR_TF

VIGA, PILAR = "viga", "pilar"
TOL = 1e-4                          # m
GIRO_MINIMO = 0.05                  # graus; abaixo disso o eixo é reto
BALANCO_SOLTO = "PRE-07"            # impede o processamento, como no TQS (ADR-0022): sem a ligação, é mecanismo
LISTA_MAXIMA = 12                   # nomes por aviso
MESMO_NIVEL = 1e-3                  # m; diferença de cota que ainda é encaixe (D-2830)
JUNTO_DO_TOPO = 0.05                # m, do topo do pilar ao fundo da viga que assenta nele
PERTO = 2.0                         # m, do centro do pilar à viga que pode passar por ele
ANTES, DEPOIS = LADOS = ("antes", "depois")      # do apoio: a peça que chega e a que sai


@dataclass(frozen=True)
class TrechoPeca:
    """Trecho de seção constante, de `s0` a `s1` (m) a partir da ponta inicial (na viga) ou da base (no pilar). A seção
    ocupa de `u0` a `u1` na largura e de `v0` a `v1` na altura, medidos do canto da peça inteira."""
    s0: float
    s1: float
    u0: float
    u1: float
    v0: float
    v1: float
    area: float
    contorno: tuple = ()            # pilar e seção de catálogo: a seção em (u, v)
    secao: str = ""                 # viga: a forma de catálogo (PRE.4b); vazio = retangular

    @property
    def b(self) -> float:
        return self.u1 - self.u0

    @property
    def h(self) -> float:
        return self.v1 - self.v0

    @property
    def poligono(self) -> tuple:
        return self.contorno or ((self.u0, self.v0), (self.u1, self.v0), (self.u1, self.v1), (self.u0, self.v1))


@dataclass(frozen=True)
class Peca:
    elemento: str
    elemento_id: str
    pavimento_id: str               # viga: a planta; pilar: a planta em que nasce
    nome: str
    trechos: tuple[TrechoPeca, ...]
    folgas: tuple[float, float] = (0.0, 0.0)
    vao_livre: float | None = None  # viga entre faces; None = passa sobre os apoios (ou é pilar)
    balanco: bool = False
    embutimento: float = 0.0        # pilar: abaixo do nível em que nasce
    sem_embutimento: bool = False   # pilar que nasce no solo ou na fundação sem o comprimento embutido
    furos: tuple = ()               # viga: (centro s, largura, altura, topo, circular)
    quantidade: int = 1             # repetições do pavimento
    apoios: tuple[str, str] = ("", "")
    eixo_quebrado: bool = False     # pilar inclinado com um desvio por lance: o comprimento sai pelo eixo reto
    dentes: tuple = (None, None)    # viga: (comprimento, altura desde o topo) do dente em cada ponta
    dentes_de_fora: bool = False    # dente pedido que não cabe na peça e ficou de fora
    cota_base: float | None = None  # pilar em pé: nível da ponta de baixo
    com_capa: bool = False          # viga com concreto moldado no local por cima (fora do volume e do peso da peça)
    consolos: tuple = ()            # (s do topo ou do eixo, direção, afastamento, medidas da família), fundidos com a peça
    nomes_consolos: tuple = ()      # pilar: a família de cada um dos `consolos`, na ordem deles
    ids_consolos: tuple = ()        # pilar: o id de cada um deles (PRE.13f)
    alcas_fora: float = 0.0         # pilar: m, do meio da face a cada alça, a de baixo para +u e a de cima para −u, para livrar o furo (PRE.23g)
    pinos: tuple = ()               # pilar: (diâmetro, distância da face, altura acima do topo) ou None, por consolo (D-2972)
    furos_pino: tuple = ()          # viga: (s, u, diâmetro do pino) do furo em pé de cada pino de consolo (D-2976)
    bainhas: tuple = ()             # pilar: (s, eixo da seção que ela segue, posição no outro, diâmetro) de cada bainha da armadura da capa (D-2979)
    esperas: tuple = ()             # pilar: `lajes.diafragma_armadura.EsperaDoTopo`, as barras que saem do topo para dobrar na capa (PRE.23o)
    pino_fora: bool = False         # o pino de um consolo não cai dentro da viga, ou ela é inclinada
    dobras: tuple = ()              # viga que não é reta em planta: (s, giro em graus) de cada dobra do eixo
    no_eixo: tuple | None = None    # viga entre dois apoios: (início da peça, centro de cada apoio) no eixo lançado
    alca: float | None = None       # viga: a distância digitada das alças às pontas (PRE.11d)
    ordem: int = 0                  # viga: o número da peça ao longo do eixo, 1, 2..., como em `geometria.solidos_pecas`
    repeticoes: tuple = field(default=(), compare=False)        # viga: em que repetições do pavimento ela está, 1, 2...

    @property
    def comprimento(self) -> float:
        return self.trechos[-1].s1 if self.trechos else 0.0

    @property
    def volume(self) -> float:
        """m³, sem descontar os furos (a favor da segurança no içamento)."""
        return sum(t.area * (t.s1 - t.s0) for t in self.trechos) + sum(
            b * c * (h_ponta + h_misula / 2) for *_onde, b, c, h_ponta, h_misula in self.consolos)

    @property
    def peso(self) -> float:
        """kN, com 25 kN/m³ (NBR 6118, 8.2.2)."""
        return PESO_ESPECIFICO_CONCRETO_ARMADO * self.volume

    @property
    def forma(self) -> tuple:
        """Identidade da fôrma: peças com a mesma saem do mesmo desenho (medidas em mm)."""
        def mm(v):
            return round(round(v * 1000, 4))         # sem o erro da conta, que mudaria o lado do meio milímetro
        return (self.elemento, tuple((mm(t.s0), mm(t.s1), mm(t.u0), mm(t.u1), mm(t.v0), mm(t.v1),
                                      tuple((mm(x), mm(y)) for x, y in t.contorno)) for t in self.trechos),
                tuple(sorted((mm(s), mm(b), mm(h), mm(z), c) for s, b, h, z, c in self.furos)), mm(self.embutimento),
                tuple((mm(s), round(giro, 1)) for s, giro in self.dobras),
                tuple((mm(s), round(direcao, 3), *map(mm, resto)) for s, direcao, *resto in self.consolos),
                tuple(p and tuple(map(mm, p)) for p in self.pinos),
                *((tuple(tuple(map(mm, p)) for p in self.furos_pino),) if self.furos_pino else ()),
                *((tuple((mm(s), eixo, mm(x), mm(d)) for s, eixo, x, d in self.bainhas),) if self.bainhas else ()),
                *((tuple((x.eixo, x.sentido, mm(x.u), mm(x.v), x.phi, mm(x.comprimento), mm(x.embutida)) for x in self.esperas),) if self.esperas else ()),
                None if self.alca is None else mm(self.alca))


@dataclass
class GrupoPecas:
    """Peças de fôrma igual: um desenho, com a repetição."""
    peca: Peca
    pecas: list[Peca] = field(default_factory=list)

    @property
    def nome(self) -> str:
        return self.peca.nome

    @property
    def nomes(self) -> list[str]:
        return list(dict.fromkeys(p.nome for p in self.pecas))

    @property
    def quantidade(self) -> int:
        return sum(p.quantidade for p in self.pecas)

    @property
    def folgas(self) -> set[tuple[float, float]]:
        """Da ponta esquerda do desenho para a direita."""
        return {tuple(round(f, 4) for f in (p.folgas[::-1] if girada_em_relacao(p, self.peca) else p.folgas)) for p in self.pecas}

    @property
    def giradas(self) -> list[Peca]:
        """PRE.15d: as vigas que vão à obra com a ponta esquerda do desenho na ponta final delas."""
        return [p for p in self.pecas if girada_em_relacao(p, self.peca)]


def forma_girada(forma: tuple) -> tuple:
    """PRE.15d (D-4543): a `Peca.forma` da viga girada 180° em planta: a ponta final passa a ser a inicial, e o lado esquerdo, o direito. Em
    milímetros inteiros, para duas peças de mesma forma terem também a mesma forma girada."""
    elemento, trechos, furos, embutimento, dobras, consolos, pinos, *dos_pinos, alca = forma
    comp, larga = (trechos[-1][1], max(t[3] for t in trechos)) if trechos else (0, 0)
    return (elemento, tuple((comp - s1, comp - s0, larga - u1, larga - u0, v0, v1, tuple((larga - x, y) for x, y in reversed(contorno)))
                            for s0, s1, u0, u1, v0, v1, contorno in reversed(trechos)),
            tuple(sorted((comp - s, *resto) for s, *resto in furos)), embutimento,
            tuple((comp - s, 0.0 - giro) for s, giro in reversed(dobras)),
            tuple((comp - s, 0.0 - lado, *resto) for s, lado, *resto in reversed(consolos)), pinos,
            *(tuple((comp - s, larga - u, *resto) for s, u, *resto in reversed(furo)) for furo in dos_pinos), alca)


def de_fabrica(p: Peca) -> tuple[tuple, bool]:
    """PRE.15d: (identidade da fôrma, igual na peça e nela girada 180°; se a peça está no sentido contrário ao dessa identidade). A peça
    simétrica está sempre no sentido dela. O pilar não gira: a base é embaixo."""
    forma = p.forma
    if p.elemento != VIGA:
        return forma, False
    direta, contraria = _pelo_mesmo_vertice(forma), _pelo_mesmo_vertice(forma_girada(forma))
    return (contraria, True) if repr(contraria) < repr(direta) else (direta, False)


def simetrica(p: Peca) -> bool:
    """PRE.15d: girada 180°, a viga é ela mesma."""
    return _pelo_mesmo_vertice(p.forma) == _pelo_mesmo_vertice(forma_girada(p.forma))


def _pelo_mesmo_vertice(forma: tuple) -> tuple:
    """A forma com o contorno de cada trecho começando no menor vértice: o da peça girada começa noutro."""
    def desde_o_menor(contorno):
        k = contorno.index(min(contorno)) if contorno else 0
        return contorno[k:] + contorno[:k]
    return (forma[0], tuple((*medidas, desde_o_menor(contorno)) for *medidas, contorno in forma[1]), *forma[2:])


def girada_em_relacao(p: Peca, outra: Peca) -> bool:
    """Das peças de mesma fôrma: se `p` está girada 180° em relação a `outra`."""
    return p is not outra and de_fabrica(p)[1] != de_fabrica(outra)[1]


def _criterio(chave: str, edificio, criterios) -> float:
    from estructo.criterios import valor_efetivo
    return float(valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id).valor)


def pecas(edificio, criterios=()) -> list[Peca]:
    """As peças pré-moldadas: pilares e depois vigas, de baixo para cima; vazio no edifício moldado no local."""
    from estructo.modelo.pre_moldado import e_pre_moldado
    if not e_pre_moldado(edificio):
        return []
    folga = _criterio("pre_moldados_folga_viga", edificio, criterios)
    saida = [p for q in edificio.pilares if (p := _do_pilar(edificio, q, folga)) is not None]
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        saida += _das_vigas(edificio, pav, folga)
    return _nomes_por_forma(_nomes_por_pavimento(edificio, saida))


def _nomes_por_pavimento(edificio, lista: list[Peca]) -> list[Peca]:
    """A viga de mesmo nome em mais de um pavimento leva o pavimento no nome: na fábrica são peças diferentes."""
    onde: dict[str, set[str]] = {}
    for p in lista:
        onde.setdefault(p.nome, set()).add(p.pavimento_id)
    pavimentos = {p.id: p.nome for p in edificio.pavimentos}
    return [replace(p, nome=f"{p.nome} ({pavimentos[p.pavimento_id]})")
            if p.elemento == VIGA and len(onde[p.nome]) > 1 else p for p in lista]


def _nomes_por_forma(lista: list[Peca]) -> list[Peca]:
    """Duas fôrmas nunca com o mesmo nome (repetição com exceção, vigas de título igual): a segunda em diante leva uma
    letra. O nome identifica a peça na etiqueta e o desenho dela no «Gerar detalhamento»."""
    formas: dict[tuple[str, str], list[tuple]] = {}
    usados = {p.nome for p in lista}
    nomes: dict[tuple, str] = {}
    for p in lista:
        do_nome = formas.setdefault((p.elemento, p.nome), [])
        if p.forma in do_nome:
            continue
        do_nome.append(p.forma)
        nome, k = p.nome, len(do_nome)
        while len(do_nome) > 1 and nome in usados:
            nome = f"{p.nome} {chr(ord('A') + k - 1) if k <= 26 else k}"
            k += 1
        usados.add(nome)
        nomes[(p.elemento, p.nome, p.forma)] = nome
    return [replace(p, nome=nomes[(p.elemento, p.nome, p.forma)]) for p in lista]


# --- vigas ------------------------------------------------------------------------------------------
def _das_vigas(edificio, pav, folga: float) -> list[Peca]:
    """As peças das vigas da planta. A repetição com exceção (H.3) e a repetição em que termina um pilar são lidas à
    parte, com as medidas delas; o que sai igual se soma."""
    if not any(_pre_moldada(v) for v in pav.vigas):
        return []
    saida: dict[Peca, list[int]] = {}
    for vista, planta, terminam, indices in leituras(edificio, pav):
        for p in _da_planta(vista, planta, folga, terminam):
            saida.setdefault(p, []).extend(indices)
    return [replace(p, quantidade=len(onde), repeticoes=tuple(sorted(onde))) for p, onde in saida.items()]


def leituras(edificio, pav) -> list[tuple]:
    """(edifício, planta, ids dos pilares que terminam nela, repetições) de cada leitura diferente da planta."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import trechos_do_pilar
    terminais: dict[int, set[str]] = {}          # repetição → pilares que terminam nela
    for q in edificio.pilares:
        trechos = trechos_do_pilar(edificio, q)
        if trechos and trechos[-1].topo.pavimento_id == pav.id:
            terminais.setdefault(trechos[-1].topo.indice, set()).add(q.id)
    grupos_: dict[tuple, list[int]] = {}
    for i in edificio.instancias_de(pav.id):
        k = i.indice
        excecao = any(pt.chave(pav.id, k) in (x.excecoes or {}) for x in (*pav.vigas, *edificio.pilares))
        grupos_.setdefault((k if excecao else None, frozenset(terminais.get(k, ()))), []).append(k)
    saida = []
    for (k, terminam), indices in grupos_.items():
        vista = edificio if k is None else pt._edificio_da_ocorrencia(edificio, pav.id, k)
        saida.append((vista, next(p for p in vista.pavimentos if p.id == pav.id), terminam, indices))
    return saida


def _pre_moldada(elemento) -> bool:
    return not getattr(elemento, "moldada_no_local", False)


def tem_secao_propria(viga) -> bool:
    """A peça que não é o prisma b × h: seção de catálogo, dente ou capa."""
    from estructo.geometria.secoes_pecas import RETANGULAR, altura_da_capa
    return _pre_moldada(viga) and (viga.secao_peca != RETANGULAR or viga.dente_inicio_c > 0.0 or viga.dente_fim_c > 0.0
                                   or altura_da_capa(viga) > 0.0)


def detalhe_nao_executivo(edificio, viga) -> bool:
    """A viga pré-moldada com seção de catálogo, dente ou capa, em alguma repetição: o detalhe por viga a desenha como
    o retângulo b × h (D-2787). A armadura importada não leva a tarja."""
    from estructo.geometria.secoes_pecas import RETANGULAR
    from estructo.modelo.pre_moldado import e_pre_moldado
    if not e_pre_moldado(edificio) or getattr(viga, "armadura_tqs", None):
        return False
    campos = ("moldada_no_local", "secao_peca", "dente_inicio_c", "dente_fim_c", "capa_h", "capa_alma_h")
    base = {c: getattr(viga, c) for c in campos}
    for excecao in ({}, *(viga.excecoes or {}).values()):
        v = {**base, **{c: x for c, x in excecao.items() if c in base}}
        if not v["moldada_no_local"] and (v["secao_peca"] != RETANGULAR or v["dente_inicio_c"] > 0.0
                                          or v["dente_fim_c"] > 0.0 or v["capa_h"] > 0.0 or v["capa_alma_h"]):
            return True
    return False


def _da_planta(edificio, pav, folga: float, terminam: frozenset[str]) -> list[Peca]:
    """`terminam`: ids dos pilares que acabam nesta planta; nos outros a viga não passa por cima."""
    return [p for v, entrada, recebem, auxiliar in entradas_da_planta(edificio, pav, terminam)
            for p in _cortar(v, pav.id, entrada, recebem, folga, auxiliar, _consolos_da_viga(edificio, pav, v),
                             pinos_dos_consolos(edificio, pav))]


def pinos_dos_consolos(edificio, pav) -> tuple:
    """(edifício, planta, consolos com a família) para achar o pino em que cada ponta de viga entra; vazio sem consolo."""
    familias = {f.id: f for f in edificio.familias_consolo}
    consolos = tuple((c, f) for c in pav.consolos if (f := familias.get(c.familia_id)) is not None and f.pino > 0.0)
    return (edificio, pav, consolos) if consolos else ()


def _consolos_da_viga(edificio, pav, viga) -> list[tuple]:
    familias = {f.id: f for f in edificio.familias_consolo}
    return sorted((float(c.posicao), 1.0 if c.lado == "Esquerda" else -1.0, float(c.rebaixo) - float(viga.dfs), f.b, f.comprimento,
                   f.h_ponta, f.h_misula) for c in pav.consolos
                  if c.hospedeiro_id == viga.id and (f := familias.get(c.familia_id)) is not None)


def entradas_da_planta(edificio, pav, terminam: frozenset[str], somente=None) -> list[tuple]:
    """(viga, entrada, o que a recebe por baixo (`que_recebem`), desnível do nível auxiliar) das vigas pré-moldadas da
    planta; `somente`: só estes ids."""
    from estructo.geometria.solidos import _desnivel_auxiliar
    from estructo.vigas.entrada import ErroEntradaViga, _pilares_que_continuam, entrada_da_viga, figuras_ativas
    figuras = figuras_ativas(edificio, pav.id)
    continuam = _pilares_que_continuam(edificio, pav.id, figuras)
    pilares = que_recebem(edificio, pav, terminam)
    saida = []
    for v in pav.vigas:
        if not _pre_moldada(v) or (somente is not None and v.id not in somente):
            continue
        try:
            entrada = entrada_da_viga(edificio, pav.id, v.id, figuras, continuam)
        except (ErroEntradaViga, ZeroDivisionError):              # a consistência da planta já acusa a viga sem eixo ou sem seção
            continue
        saida.append((v, entrada, pilares, _desnivel_auxiliar(edificio, pav.id, v)))
    return saida


@dataclass(frozen=True)
class VigaDeApoio:
    """Uma viga da planta como apoio de outra (PRE.5c, D-2834)."""
    viga: object
    auxiliar: float                 # m, desnível do nível auxiliar dela

    @property
    def id(self) -> str:
        return self.viga.id


@dataclass(frozen=True)
class PontasEmLinha:
    """As pontas da viga que encontram a ponta de outra viga pré-moldada em linha: as duas dividem o topo do apoio."""
    pontas: frozenset[str]          # "inicio", "fim"
    id: str = ""


@dataclass(frozen=True)
class VigasNoPilar:
    """As vigas da planta que podem passar em cima de um pilar que termina nela."""
    nomes: tuple[str, ...]
    id: str = ""


@dataclass(frozen=True)
class Encontro:
    """O que a viga de apoio oferece no cruzamento. Níveis em m abaixo do nível da planta; as larguras, ao longo da viga
    apoiada e na ordem (antes, depois)."""
    topo: float                     # da peça, sem a capa
    recuos: tuple[float, float]     # da face dela até a face de cima (a alma, no T invertido)
    aba: float = 0.0                # topo da aba de baixo
    abas: tuple[float, float] = (0.0, 0.0)          # largura da aba de cada lado; 0 = não há


def que_recebem(edificio, pav, terminam) -> dict:
    """O que pode receber uma viga por baixo na planta: {nome: pilar que termina nela}, {(VIGA, nome): `VigaDeApoio`},
    {("em linha", id da viga): `PontasEmLinha`} e {("no pilar", nome): `VigasNoPilar`}."""
    from estructo.geometria.solidos import _desnivel_auxiliar
    from estructo.vigas.entrada import inclinacao_da_viga
    saida: dict = {p.nome: p for p in edificio.pilares if p.id in terminam}
    pontas: dict[tuple, list[tuple]] = {}
    caixas: list[tuple] = []
    for v in pav.vigas:
        if len(v.pontos) < 2:
            continue
        auxiliar = _desnivel_auxiliar(edificio, pav.id, v)
        saida.setdefault((VIGA, v.nome), VigaDeApoio(v, auxiliar))
        xs, ys = zip(*v.pontos)
        caixas.append((v.nome, min(xs), max(xs), min(ys), max(ys)))
        comprimento = sum(math.dist(a, b) for a, b in zip(v.pontos, v.pontos[1:]))
        if _pre_moldada(v) and not inclinacao_da_viga(v, comprimento):
            for onde, p, q, s in (("inicio", v.pontos[0], v.pontos[1], 0.0), ("fim", v.pontos[-1], v.pontos[-2], comprimento)):
                topo, _b, h = _medidas_em(v, auxiliar, s)
                pontas.setdefault((round(p[0], 3), round(p[1], 3)), []).append(
                    (v.id, onde, math.atan2(p[1] - q[1], p[0] - q[0]), topo, topo + h))
    em_linha: dict[str, set[str]] = {}
    for juntas in pontas.values():
        for viga_id, onde, giro, topo, fundo in juntas:
            # em sentidos opostos, a menos de 45°, e com alturas que se cruzam: sem parar, uma entraria na outra
            if any(outra != viga_id and math.cos(giro - g) < -0.7 and min(fundo, f) - max(topo, t) > TOL
                   for outra, _onde, g, t, f in juntas):
                em_linha.setdefault(viga_id, set()).add(onde)
    for q in [q for q in edificio.pilares if q.id in terminam]:
        perto = tuple(n for n, x0, x1, y0, y1 in caixas if x0 - PERTO <= q.x <= x1 + PERTO and y0 - PERTO <= q.y <= y1 + PERTO)
        saida["no pilar", q.nome] = VigasNoPilar(perto)
    saida |= {("em linha", i): PontasEmLinha(frozenset(p)) for i, p in em_linha.items()}
    return saida


def _medidas_em(viga, auxiliar: float, s: float) -> tuple[float, float, float]:
    """(topo da peça abaixo do nível da planta, b, h) da viga a `s` m do início do eixo."""
    from estructo.geometria.secoes_pecas import altura_da_capa
    from estructo.modelo.elementos import tem_desnivel_por_trecho, trecho_em, trechos_ao_longo
    b, h, dfs = trecho_em(trechos_ao_longo(viga), s)
    if viga.dfs_fim is not None and not tem_desnivel_por_trecho(viga):
        comprimento = sum(math.dist(p, q) for p, q in zip(viga.pontos, viga.pontos[1:]))
        dfs += (float(viga.dfs_fim) - dfs) * s / comprimento if comprimento > 0.0 else 0.0
    return auxiliar + dfs + (altura_da_capa(viga) if _pre_moldada(viga) else 0.0), b, h


def com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar: float):
    """A entrada com os apoios em viga no lugar do concreto: o corpo da viga de apoio, e não a linha lançada dela; e, em cima do
    pilar que termina, a viga que passa por ele por baixo desta no lugar do pilar, se esta pode assentar nela (D-2834)."""
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.elementos import excentricidade_do_trecho, ponto_na_viga
    from estructo.vigas.entrada import VIGA as APOIO_VIGA
    from estructo.vigas.entrada import ApoioViga, posicao_no_eixo
    if entrada.inclinacao:
        return entrada
    apoios = []
    for k, a in enumerate(entrada.apoios):
        nomes = [a.nome] if a.tipo == APOIO_VIGA else _por_baixo_no_pilar(viga, entrada, k, recebem, auxiliar)
        achado = ponto_na_viga(viga, min(max(a.centro, 0.0), entrada.comprimento)) if nomes else None
        for nome in nomes if achado is not None else ():
            dona = recebem.get((VIGA, nome))
            if dona is None or dona.id == viga.id:
                continue
            (px, py), (dx, dy) = achado
            s, giro = posicao_no_eixo(dona.viga.pontos, (px, py))
            (qx, qy), (tx, ty) = ponto_na_viga(dona.viga, s)
            seno = tx * dy - ty * dx                                # > 0: esta anda para a esquerda da viga de apoio
            if abs(seno) < 0.05:
                continue                                            # em linha com ela: não é apoio
            ate = ((qy - py) * tx - (qx - px) * ty) / seno          # do ponto ao eixo dela, ao longo desta
            if a.tipo != APOIO_VIGA and abs(ate) > a.largura / 2 + TOL:
                continue                                            # não passa em cima do pilar
            trecho, soma = 0, 0.0
            for i, (p, q) in enumerate(zip(dona.viga.pontos, dona.viga.pontos[1:])):
                if soma <= s + TOL:
                    trecho = i
                soma += math.dist(p, q)
            corpo = deslocamento_do_centroide(_medidas_em(dona.viga, dona.auxiliar, s)[1], dona.viga.alinhamento,
                                              excentricidade_do_trecho(dona.viga, trecho)) / seno
            if a.tipo == APOIO_VIGA:
                novo = replace(a, s0=a.s0 + corpo, s1=a.s1 + corpo) if corpo else a
            else:
                centro, meia = min(max(a.centro, 0.0), entrada.comprimento) + ate + corpo, float(dona.viga.b) / abs(seno) / 2
                novo = ApoioViga(nome, APOIO_VIGA, centro - meia, centro + meia)
                if not _assenta_nela(viga, entrada, k, novo, recebem, auxiliar):
                    continue
            # a ponta da viga continua ponta, mesmo com o corpo da outra afastado dela
            if _na_ponta(entrada, k, DEPOIS) and novo.s0 > 0.0:
                novo = replace(novo, s0=0.0)
            if _na_ponta(entrada, k, ANTES) and novo.s1 < entrada.comprimento:
                novo = replace(novo, s1=entrada.comprimento)
            a = novo
            break
        apoios.append(a)
    return replace(entrada, apoios=tuple(apoios)) if any(x is not y for x, y in zip(apoios, entrada.apoios)) else entrada


def _por_baixo_no_pilar(viga, entrada, k: int, recebem, auxiliar: float) -> list[str]:
    """As vigas que passam pelo pilar `k` e descem mais que esta, da mais perto dela para a mais baixa. A de fundo igual conta
    se tem aba e esta não: a aba fica no caminho até o pilar."""
    from estructo.geometria.secoes_pecas import L_INVERTIDO, T_INVERTIDO
    from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
    a = entrada.apoios[k]
    pilar, perto = recebem.get(a.nome), recebem.get(("no pilar", a.nome))
    if pilar is None or perto is None:
        return []
    s = min(max(a.centro, 0.0), entrada.comprimento)
    altura = entrada.secao(s)[1]
    lado = next((x for x in LADOS if _na_ponta(entrada, k, x)), "")
    fundo = auxiliar + _topo(viga, entrada, s) + (min(_dente_sobre(viga, lado, TOL) or altura, altura) if lado else altura)
    topo_do_pilar, ponto, achadas = float(pilar.desnivel_topo), ponto_na_viga(viga, s), []
    for nome in perto.nomes if ponto is not None else ():
        dona = recebem.get((VIGA, nome))
        if dona is None or dona.id == viga.id:
            continue
        topo, _b, h = _medidas_em(dona.viga, dona.auxiliar, posicao_na_viga(dona.viga, ponto[0]))
        com_aba = dona.viga.secao_peca in (T_INVERTIDO, L_INVERTIDO) and viga.secao_peca not in (T_INVERTIDO, L_INVERTIDO)
        if topo + h - fundo <= (-MESMO_NIVEL if com_aba else MESMO_NIVEL):
            continue
        # a outra só passa por cima do pilar se o fundo dela está no topo dele; mais baixa, chega nele de lado, em consolo
        if topo + h <= topo_do_pilar + JUNTO_DO_TOPO:
            achadas.append((topo + h, nome))
    return [nome for _n, nome in sorted(achadas)]


def _assenta_nela(viga, entrada, k: int, apoio, recebem, auxiliar: float) -> bool:
    """A viga de apoio tem aba do lado em que esta chega, ou o topo dela fica abaixo do meio da altura desta."""
    aqui = encontro(viga, entrada, apoio, recebem)
    if aqui is None:
        return False
    s = min(max(entrada.apoios[k].centro, 0.0), entrada.comprimento)
    if auxiliar + _topo(viga, entrada, s) + entrada.secao(s)[1] / 2 < aqui.topo:
        return True
    # na ponta há uma peça só: a que sai do apoio, no início, ou a que chega, no fim
    return any(aqui.abas[i] for i, lado in enumerate(LADOS) if not _na_ponta(entrada, k, DEPOIS if lado == ANTES else ANTES))


def encontro(viga, entrada, apoio, recebem) -> Encontro | None:
    """A viga de apoio no cruzamento com a apoiada; None no pilar e na viga inclinada (D-2830)."""
    from estructo.geometria import secoes_pecas as sp
    from estructo.modelo.elementos import ponto_na_viga
    from estructo.vigas.entrada import VIGA as APOIO_VIGA
    from estructo.vigas.entrada import posicao_no_eixo
    dona = recebem.get((VIGA, apoio.nome)) if apoio.tipo == APOIO_VIGA and not entrada.inclinacao else None
    achado = ponto_na_viga(viga, min(max(apoio.centro, 0.0), entrada.comprimento)) if dona is not None else None
    if achado is None:
        return None
    ponto, (dx, dy) = achado
    s, giro = posicao_no_eixo(dona.viga.pontos, ponto)
    topo, b, h = _medidas_em(dona.viga, dona.auxiliar, s)
    forma = ""
    if _pre_moldada(dona.viga):
        contorno, forma = _contorno(dona.viga, b, h, ponta=False)
    if forma not in (sp.T_INVERTIDO, sp.L_INVERTIDO):
        return Encontro(topo, (0.0, 0.0))
    alma = [u for u, v in contorno if v > h - TOL]
    direita, esquerda = min(alma), b - max(alma)
    seno = math.cos(giro) * dy - math.sin(giro) * dx
    k = 1.0 / max(abs(seno), 0.05)                          # as larguras da seção, medidas ao longo da apoiada
    # a que anda para a esquerda da viga de apoio chega pela direita dela
    larguras = (direita * k, esquerda * k) if seno > 0.0 else (esquerda * k, direita * k)
    larguras = tuple(x if x > TOL else 0.0 for x in larguras)
    return Encontro(topo, larguras, topo + h - float(dona.viga.peca_hi), larguras)


def _topo(viga, entrada, s: float) -> float:
    """m, topo da peça em `s` abaixo do nível da planta (convenção do `dfs`); a capa fica entre os dois (D-2789)."""
    from estructo.geometria.secoes_pecas import altura_da_capa
    capa = altura_da_capa(viga)
    if entrada.desniveis:
        return capa + entrada.desnivel(s) + min(d for _s, d in entrada.desniveis)
    if viga.dfs_fim is None or entrada.comprimento <= 0.0:
        return capa + float(viga.dfs)
    return capa + float(viga.dfs) + (float(viga.dfs_fim) - float(viga.dfs)) * s / entrada.comprimento


def _sobre_o_topo(viga, k: int, recebem, entrada, auxiliar: float, fora=frozenset()) -> bool:
    """A viga passa sobre o apoio `k`, o pilar que termina na planta ou outra viga: o topo dele fica no fundo dela ou abaixo.
    `fora`: as pontas (apoio, lado) em que o dente não cabe na peça e não conta."""
    from estructo.vigas.entrada import PILAR as APOIO_PILAR
    apoio = entrada.apoios[k]
    if apoio.tipo == APOIO_PILAR:
        pilar = recebem.get(apoio.nome)
        topo = pilar.desnivel_topo if pilar is not None else None
    else:
        aqui = encontro(viga, entrada, apoio, recebem)
        topo = aqui.topo if aqui is not None else None
    if topo is None:
        return False
    s = min(max(apoio.centro, 0.0), entrada.comprimento)
    altura = entrada.secao(s)[1]
    na_ponta = next((lado for lado in LADOS if _na_ponta(entrada, k, lado)), "")
    dente = _dente_sobre(viga, na_ponta, apoio.largura + 2 * TOL) if na_ponta and (k, na_ponta) not in fora else 0.0
    return topo + TOL >= auxiliar + _topo(viga, entrada, s) + (min(dente, altura) if dente else altura)


def _na_ponta(entrada, k: int, lado: str) -> bool:
    """A peça desse lado do apoio `k` é a da ponta da viga: não há outra do outro lado."""
    a = entrada.apoios[k]
    return (k == 0 and a.s0 <= TOL) if lado == DEPOIS else (k == len(entrada.apoios) - 1 and a.s1 >= entrada.comprimento - TOL)


def _dente_sobre(viga, lado: str, minimo: float) -> float:
    """m, altura do dente da peça que sai do apoio (o do início) ou que chega a ele (o do fim); 0 sem dente ou com ele mais curto
    que `minimo`, a largura em que ela assenta (PRE.5a)."""
    onde = "inicio" if lado == DEPOIS else "fim"
    return float(getattr(viga, f"dente_{onde}_h")) if float(getattr(viga, f"dente_{onde}_c")) > max(minimo - TOL, 0.0) else 0.0


def _na_lateral(viga, entrada, k: int, lado: str, recebem, folga: float, auxiliar: float, fora) -> _Ponta:
    """A ponta da peça que chega ao apoio ou sai dele de lado: na face dele ou, com o fundo (ou o dente) na altura da aba
    ou acima, na alma (PRE.5c)."""
    a, i = entrada.apoios[k], LADOS.index(lado)
    face, para_dentro = (a.s0, 1.0) if lado == ANTES else (a.s1, -1.0)
    aqui = encontro(viga, entrada, a, recebem)
    if aqui is None or not aqui.abas[i]:
        return _Ponta(face, folga, a, True, k)
    alma = face + para_dentro * aqui.abas[i]
    s = min(max(alma - para_dentro * (folga + TOL), 0.0), entrada.comprimento)
    altura = entrada.secao(s)[1]
    tem = (k, lado) not in fora and (_na_ponta(entrada, k, lado) or not viga.dente_so_nas_pontas)
    # a folga da ponta também afasta o corpo da viga da borda da aba
    dente = _dente_sobre(viga, lado, aqui.abas[i]) if tem else 0.0
    if aqui.aba + TOL >= auxiliar + _topo(viga, entrada, s) + (min(dente, altura) if dente else altura):
        return _Ponta(alma, folga, a, True, k, na_aba=True)
    return _Ponta(face, folga, a, True, k)


def _vertices(entrada) -> list[float]:
    """Abscissas dos vértices internos do eixo, na mesma medida dos apoios (inclinada: verdadeira grandeza)."""
    k = 1.0 / math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0
    s, saida = 0.0, []
    for a, b in zip(entrada.eixo, entrada.eixo[1:]):
        s += math.dist(a, b) * k
        saida.append(s)
    return saida[:-1]


def _dobras(entrada) -> list[tuple[float, float]]:
    """(abscissa, giro em graus, positivo à esquerda) dos vértices em que o eixo muda de direção em planta."""
    e = entrada.eixo
    direcoes = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(e, e[1:])]
    giros = [math.degrees(math.remainder(d - c, math.tau)) for c, d in zip(direcoes, direcoes[1:])]
    saida, giro = [], 0.0
    for s, g in zip(_vertices(entrada), giros):
        giro += g                              # a curva de muitos pontos gira pouco em cada um
        if abs(giro) > GIRO_MINIMO:
            saida.append((s, giro))
            giro = 0.0
    return saida


@dataclass(frozen=True)
class _Ponta:
    """Ponta de uma peça antes da folga: na face do apoio, sobre ele ou livre (`apoio` None)."""
    s: float
    folga: float = 0.0
    apoio: object = None
    na_face: bool = False
    k: int = -1                     # do apoio, na ordem da entrada
    na_aba: bool = False            # sobre a aba do apoio, na face da alma dele


def _corte(no: float, de: float, ate: float, folga: float) -> float:
    """O corte entre duas peças no mesmo topo: no nó lançado ou, com ele fora da face de cima do apoio, no meio dela."""
    return no if de + folga <= no <= ate - folga else (de + ate) / 2


def _pontas(viga, entrada, recebem, folga: float, auxiliar: float, fora=frozenset()) -> list[tuple[_Ponta, _Ponta]]:
    """As pontas de cada peça ao longo do eixo, na ordem."""
    inicio, fim = _Ponta(-entrada.pontas[0]), _Ponta(entrada.comprimento + entrada.pontas[1])
    vertices, saida, acabou = _vertices(entrada), [], False
    linha = recebem.get(("em linha", viga.id))
    em_linha = linha.pontas if linha is not None and not entrada.inclinacao else frozenset()
    for k, a in enumerate(entrada.apoios):
        primeiro, ultimo = _na_ponta(entrada, k, DEPOIS), _na_ponta(entrada, k, ANTES)
        aqui = encontro(viga, entrada, a, recebem)
        r0, r1 = aqui.recuos if aqui is not None else (0.0, 0.0)
        if not _sobre_o_topo(viga, k, recebem, entrada, auxiliar, fora):
            if not primeiro:
                saida.append((inicio, _na_lateral(viga, entrada, k, ANTES, recebem, folga, auxiliar, fora)))
            if ultimo:
                acabou = True
                continue
            sai = _na_lateral(viga, entrada, k, DEPOIS, recebem, folga, auxiliar, fora)
            inicio = sai if primeiro else max(inicio, sai, key=lambda x: x.s)       # um apoio dentro do outro: vale o de fora
        elif primeiro:                          # ponta sobre o apoio: até a face externa, ou até a viga que vem em linha
            inicio = _Ponta(_corte(0.0, a.s0 + r0, a.s1 - r1, folga), folga / 2, a, k=k) if "inicio" in em_linha else _Ponta(a.s0 + r0, 0.0, a, k=k)
        elif ultimo:
            fim = _Ponta(_corte(entrada.comprimento, a.s0 + r0, a.s1 - r1, folga), folga / 2, a, k=k) if "fim" in em_linha else _Ponta(a.s1 - r1, 0.0, a, k=k)
        elif (no := next((s for s in vertices if a.s0 - TOL <= s <= a.s1 + TOL), None)) is not None:
            no = _corte(no, a.s0 + r0, a.s1 - r1, folga)
            saida.append((inicio, _Ponta(no, folga / 2, a, k=k)))
            inicio = _Ponta(no, folga / 2, a, k=k)
    return [(p, q) for p, q in [*saida, *([] if acabou else [(inicio, fim)])] if q.s - q.folga - p.s - p.folga > TOL]


def vaos_da_viga(viga, entrada, recebem, folga: float, auxiliar: float) -> list[tuple]:
    """(ponta inicial, final, início e fim da peça no eixo, dentes, dente que ficou de fora) de cada peça da viga."""
    fora: frozenset = frozenset()
    while True:
        pontas = _pontas(viga, entrada, recebem, folga, auxiliar, fora)
        saida = []
        for i, (p, q) in enumerate(pontas, 1):
            x0, x1 = p.s + p.folga, q.s - q.folga
            saida.append((p, q, x0, x1, *_dentes(viga, entrada, (p, q), x0, x1, i == 1, i == len(pontas))))
        # PRE.5a: o dente que não cabe na peça não assenta no apoio, e a peça volta a parar na face
        sem = {(x.k, lado) for p, q, _x0, _x1, dentes, nao_coube in saida if nao_coube
               for x, lado, d in ((p, DEPOIS, dentes[0]), (q, ANTES, dentes[1])) if d is None and x.apoio is not None}
        if sem <= fora:
            return saida
        fora |= sem


FOLGA_DO_PINO = 0.01                 # m, o furo da viga é pelo menos isto maior que o pino (D-2976)
CONCRETO_NO_FURO = 0.025             # m, do furo do pino às faces da viga (D-2976)


def diametro_do_furo(pino: float, criterio: float) -> float:
    return max(criterio, pino + FOLGA_DO_PINO)


def _concreto_ao_lado(poligono, u: float) -> float:
    """A menor distância na horizontal da linha em pé em `u` à face da seção, em toda a altura dela; 0 onde falta concreto na linha."""
    from estructo.geometria.arestas_peca import _cortes
    deitado = [(v, x) for x, v in poligono]
    niveis = sorted({v for v, _x in deitado})
    livre = math.inf
    for a, b in zip(niveis, niveis[1:]):
        if b - a < TOL:
            continue
        for v in (a + 1e-6, b - 1e-6):                     # entre dois vértices a face é reta: os extremos bastam
            faces = _cortes(deitado, v)
            livre = min(livre, max((min(u - x0, x1 - u) for x0, x1 in zip(faces[::2], faces[1::2])), default=0.0))
    return max(livre, 0.0)


def _furo_junto_da_face(peca, criterio: float) -> bool:
    for s, u, pino in peca.furos_pino:
        t = next(t for t in peca.trechos if t.s0 - TOL <= s <= t.s1 + TOL)
        livre = min(s, peca.comprimento - s, _concreto_ao_lado(t.poligono, u)) - diametro_do_furo(pino, criterio) / 2
        if livre < CONCRETO_NO_FURO - TOL:
            return True
    return False


def _pino_na_ponta(pinos, entrada, ponta, sentido: float, folga: float) -> tuple[float, float, float] | None:
    """(s, afastamento do eixo lançado para a esquerda, diâmetro) do pino do consolo em que a ponta assenta (D-2976)."""
    from estructo.modelo import apoios_pre_moldados as ap
    from estructo.modelo import consolos as cs
    from estructo.vigas.entrada import posicao_no_eixo
    if not pinos or ponta.apoio is None or not ponta.na_face or ponta.na_aba:
        return None
    vista, planta, consolos = pinos
    apoio = next((x.id for x in (*vista.pilares, *planta.vigas) if x.nome == ponta.apoio.nome), "")
    faces = ap.face_do_apoio(SimpleNamespace(pontos=list(entrada.eixo)), entrada, ponta.apoio, DEPOIS if sentido > 0 else ANTES)
    achado = ap.consolo_na_face(vista, planta, consolos, apoio, faces[0], folga) if faces and apoio else None
    if achado is None:
        return None
    c, familia = achado
    phi, distancia, _altura = familia.do_pino(folga, float(c.rebaixo))
    x, y = cs.lugar(vista, planta, c).ponto(distancia)
    s, giro = posicao_no_eixo(entrada.eixo, (x, y))
    (px, py), (ux, uy) = _no_eixo_lancado(entrada.eixo, s), (math.cos(giro), math.sin(giro))
    return s, (y - py) * ux - (x - px) * uy, phi


def _no_eixo_lancado(eixo, s: float) -> tuple[float, float]:
    for a, b in zip(eixo, eixo[1:]):
        comp = math.dist(a, b)
        if s <= comp + TOL and comp > 0.0:
            return a[0] + (b[0] - a[0]) * s / comp, a[1] + (b[1] - a[1]) * s / comp
        s -= comp
    return tuple(eixo[-1])


def _furos_do_pino(pinos, entrada, p, q, trechos, folga: float) -> tuple[tuple, bool]:
    """(furos em pé na peça, se algum pino ficou fora dela); `trechos`: com o u a partir do eixo lançado."""
    achados = [x for ponta, sentido in ((p, 1.0), (q, -1.0)) if (x := _pino_na_ponta(pinos, entrada, ponta, sentido, folga))]
    if not achados:
        return (), False
    x0, borda = p.s + p.folga, min(t.u0 for t in trechos)
    furos = []
    for s, u, phi in achados:
        t = next((t for t in trechos if t.s0 - TOL <= s - x0 <= t.s1 + TOL), None)
        if t is not None and not entrada.inclinacao and t.u0 + phi / 2 <= u <= t.u1 - phi / 2:
            furos.append((s - x0, u - borda, phi))
    return tuple(furos), len(furos) < len(achados)


def _cortar(viga, pavimento_id: str, entrada, recebem, folga: float, auxiliar: float, consolos=(), pinos=()) -> list[Peca]:
    from estructo.geometria.secoes_pecas import altura_da_capa
    from estructo.modelo.elementos import NA_MONTAGEM, nome_exibido
    entrada = com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
    pontas = vaos_da_viga(viga, entrada, recebem, folga, auxiliar)
    nome, dobras = nome_exibido(viga), _dobras(entrada)
    saida = []
    for i, (p, q, x0, x1, dentes, de_fora) in enumerate(pontas, 1):
        trechos = trechos_no_eixo(viga, entrada, x0, x1, dentes)
        furos_pino, pino_fora = _furos_do_pino(pinos, entrada, p, q, trechos, folga)
        saida.append(Peca(
            VIGA, viga.id, pavimento_id, nome if len(pontas) == 1 else f"{nome}-{i}",
            _no_canto(trechos), furos_pino=furos_pino, pino_fora=pino_fora, dentes=dentes, dentes_de_fora=de_fora,
            com_capa=altura_da_capa(viga) > 0.0,
            folgas=(p.folga, q.folga), vao_livre=q.s - p.s if p.na_face and q.na_face else None,
            balanco=viga.capa_ligacao != NA_MONTAGEM and _em_balanco(entrada, p, q),
            furos=tuple((f.s - x0, f.largura, f.altura, f.topo, f.circular) for f in entrada.furos if x0 < f.s < x1),
            apoios=tuple(entrada.rotulo(x.apoio.nome) if x.apoio else "" for x in (p, q)),
            consolos=tuple((s - x0, *resto) for s, *resto in consolos if x0 <= s <= x1),
            dobras=tuple((s - x0, giro) for s, giro in dobras if x0 + TOL < s < x1 - TOL),
            no_eixo=(x0, p.apoio.centro, q.apoio.centro) if p.na_face and q.na_face else None, alca=viga.alca_ponta, ordem=i))
    return saida


def _em_balanco(entrada, p: _Ponta, q: _Ponta) -> bool:
    """Peça com ponta livre que não se apoia em dois lugares: sozinha, ela não para em pé."""
    if p.apoio is not None and q.apoio is not None:
        return False
    return sum(1 for a in entrada.apoios if a.s1 >= p.s - TOL and a.s0 <= q.s + TOL) < 2


def _dentes(viga, entrada, pontas, x0: float, x1: float, primeira: bool, ultima: bool) -> tuple[tuple, bool]:
    """O dente de cada ponta da peça e se algum pedido não coube. A ponta livre (balanço) não tem dente."""
    saida, de_fora = [], False
    for onde, ponta, da_viga, s in (("inicio", pontas[0], primeira, x0), ("fim", pontas[1], ultima, x1)):
        c, h = float(getattr(viga, f"dente_{onde}_c")), float(getattr(viga, f"dente_{onde}_h"))
        vale = c > 0.0 and h > 0.0 and ponta.apoio is not None and (da_viga or not viga.dente_so_nas_pontas)
        de, ate = (s, min(s + c, x1)) if onde == "inicio" else (max(s - c, x0), s)
        alturas = [entrada.secao(x)[1] for x in (de + TOL, *(x for x, *_ in entrada.secoes if de < x < ate - TOL))]
        cabe = h < min(alturas) - TOL                      # também nos trechos mais baixos que o dente atravessa
        de_fora = de_fora or (vale and not cabe)
        saida.append((c, h) if vale and cabe else None)
    if sum(d[0] for d in saida if d) >= x1 - x0 - TOL:
        return (None, None), True
    return tuple(saida), de_fora


def _contorno(viga, largura: float, altura: float, ponta: bool) -> tuple[tuple, str]:
    """A seção na caixa largura × altura e a forma dela. O trecho com largura própria (ou em que as mesas não cabem) é
    retangular, o que dá o maior peso (D-2787)."""
    from estructo.geometria import secoes_pecas as sp
    sec = sp.da_viga(viga)
    if sec.forma != sp.RETANGULAR and abs(largura - float(viga.b)) < TOL:
        try:
            return sp.contorno(sec, largura, altura, ponta), sec.forma
        except sp.SecaoInvalida:
            pass
    return sp.contorno(sp.SecaoPeca(), largura, altura), ""


def trechos_no_eixo(viga, entrada, x0: float, x1: float, dentes=(None, None)) -> list[TrechoPeca]:
    """Os trechos de seção (e de desnível do topo) constante entre x0 e x1, medidos da ponta da peça; a seção, em u a
    partir do eixo lançado (à esquerda) e em v a partir do nível da planta (na rampa, do topo da peça)."""
    from estructo.geometria import secoes_pecas as sp
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.elementos import excentricidade_do_trecho
    vertices = _vertices(entrada)
    dente_0, dente_1 = (d or (0.0, 0.0) for d in dentes)
    macico = float(viga.peca_macico) if viga.secao_peca == sp.I else 0.0
    posicoes = (*(s for s, *_ in (*entrada.secoes, *entrada.desniveis)), *vertices, x0 + dente_0[0], x1 - dente_1[0],
                x0 + macico, x1 - macico)
    cortes = [x0]
    for s in (*sorted(s for s in posicoes if x0 + TOL < s < x1 - TOL), x1):
        if s - cortes[-1] > TOL:
            cortes.append(s)
    saida: list[TrechoPeca] = []
    for a, b in zip(cortes, cortes[1:]):
        meio = (a + b) / 2
        largura, altura = entrada.secao(meio)
        topo = 0.0 if entrada.inclinacao else -_topo(viga, entrada, meio)     # a rampa é moldada deitada, topo reto
        eixo = deslocamento_do_centroide(largura, viga.alinhamento,
                                         excentricidade_do_trecho(viga, sum(1 for s in vertices if s < meio)))
        dente = dente_0[1] if meio < x0 + dente_0[0] else dente_1[1] if meio > x1 - dente_1[0] else 0.0
        contorno, secao = _contorno(viga, largura, altura, bool(dente) or min(meio - x0, x1 - meio) < macico)
        if dente:
            contorno = sp.acima_de(contorno, altura - dente)
        us, vs = zip(*((u + eixo - largura / 2, v + topo - altura) for u, v in contorno))
        t = TrechoPeca(a - x0, b - x0, min(us), max(us), min(vs), max(vs), sp.area(contorno),
                       tuple(zip(us, vs)) if secao else (), secao)
        if saida and _mesma_secao(saida[-1], t):
            saida[-1] = replace(saida[-1], s1=t.s1)                           # vértice sem mudança de seção
        else:
            saida.append(t)
    return saida


def _mesma_secao(a: TrechoPeca, b: TrechoPeca) -> bool:
    p, q = a.poligono, b.poligono
    return len(p) == len(q) and all(math.dist(x, y) < TOL for x, y in zip(p, q))


def _no_canto(trechos) -> tuple[TrechoPeca, ...]:
    u, v = min(t.u0 for t in trechos), min(t.v0 for t in trechos)
    return tuple(replace(t, u0=t.u0 - u, u1=t.u1 - u, v0=t.v0 - v, v1=t.v1 - v,
                         contorno=tuple((x - u, y - v) for x, y in t.contorno)) for t in trechos)


# --- pilares ----------------------------------------------------------------------------------------
def _do_pilar(edificio, pilar, folga: float) -> Peca | None:
    from estructo.geometria.solidos import solidos_do_consolo
    from estructo.modelo import topo_na_capa
    from estructo.modelo.elementos import APOIOS_PILAR, nome_exibido
    if not _pre_moldada(pilar) or pilar.estaca_broca or pilar.apoio_na_planta or pilar.ficticio:
        return None
    prismas = sorted(topo_na_capa.solidos(edificio, pilar), key=lambda p: p.z0)
    if not prismas:
        return None
    k = pilar.estiramento[0] if pilar.inclinado and pilar.estiramento else 1.0     # comprimento ao longo do eixo
    z0, trechos = prismas[0].z0, []
    for p in prismas:
        contorno = _na_forma(pilar, p, inclinado=k != 1.0)
        us, vs = zip(*contorno)
        trechos.append(TrechoPeca((p.z0 - z0) * k, (p.z1 - z0) * k, min(us), max(us), min(vs), max(vs),
                                  p.volume / ((p.z1 - p.z0) * k), contorno))
    nivel = min((p.cota for p in edificio.pavimentos if p.id == pilar.nasce_pavimento_id), default=z0)
    embutimento = min(max(nivel - z0, 0.0), float(pilar.altura_fundacao or 0.0)) * k     # o rebaixo da base não é cálice
    na_fundacao = pilar.nasce_em in (APOIOS_PILAR[0], APOIOS_PILAR[3])
    familias, consolos = {f.id: f for f in edificio.familias_consolo}, []
    for pav in edificio.pavimentos:
        for c in pav.consolos:
            f = familias.get(c.familia_id) if c.hospedeiro_id == pilar.id else None
            if f is not None:
                consolos += [(((s.z1 - z0) * k, float(c.direcao), float(c.afastamento), f.b, f.comprimento, f.h_ponta,
                               f.h_misula), f.nome, f.do_pino(folga, float(c.rebaixo)), c.id) for s in solidos_do_consolo(edificio, c, pav.id)]
    consolos.sort(key=lambda x: x[:2])
    return Peca(PILAR, pilar.id, pilar.nasce_pavimento_id, nome_exibido(pilar), _no_canto(trechos), embutimento=embutimento,
                consolos=tuple(x for x, *_resto in consolos), nomes_consolos=tuple(nome for _x, nome, *_resto in consolos),
                pinos=tuple(pino for _x, _nome, pino, _id in consolos), ids_consolos=tuple(x[-1] for x in consolos),
                cota_base=None if k != 1.0 else z0, sem_embutimento=na_fundacao and embutimento <= TOL,
                eixo_quebrado=k != 1.0 and bool(getattr(pilar, "eixo_por_lance", False)))


def _na_forma(pilar, prisma, inclinado: bool) -> tuple:
    """O contorno da seção na posição de fôrma, sem o giro da planta. No inclinado o corte horizontal é esticado e anda
    com o eixo: vale a seção transversal do lance, com as medidas da repetição."""
    from estructo.geometria.solidos import _contorno_vertical
    from estructo.modelo import pavimento_tipo as pt
    contorno = prisma.contorno
    if inclinado:
        p = pt.ler(pilar, prisma.pavimento_id, prisma.ocorrencia)
        contorno = _contorno_vertical(p, p.lance(prisma.pavimento_id))
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    return tuple(((x - pilar.x) * c + (y - pilar.y) * s, -(x - pilar.x) * s + (y - pilar.y) * c) for x, y in contorno)


FURO_DA_ALCA = 0.20             # afastamento mínimo entre o furo de levantamento e a alça, m (D-2820)


def pontos_do_pilar(edificio, comprimento: float, criterios=()) -> tuple[float, float]:
    """(distância das alças às pontas, distância do furo de levantamento ao topo), m, pelos critérios (D-2820). O furo fica
    sempre na metade de cima e, na peça curta, abaixo da alça, a `FURO_DA_ALCA` dela. As duas de 5 em 5 cm."""
    def v(chave):
        return _criterio("pre_moldados_" + chave, edificio, criterios)
    furo = min(max(v("furo_pilar") * comprimento, v("furo_pilar_min")), v("furo_pilar_max"))
    alca = round(v("alca_pilar") * comprimento / 0.05) * 0.05
    furo = round(min(furo, 0.45 * comprimento) / 0.05) * 0.05
    if abs(furo - alca) < FURO_DA_ALCA - 1e-9:
        furo = alca + FURO_DA_ALCA
    return round(alca, 3), round(furo, 3)


ALCA_IGUALA, ALCA_MAXIMA = (math.sqrt(2.0) - 1.0) / 2.0, 0.40      # frações do comprimento; a máxima é a do critério


def alca_da_viga(edificio, peca: Peca, criterios=()) -> tuple[float, str]:
    """(distância das alças às pontas em m, de onde ela veio), PRE.11d e D-2970: a digitada na viga; a que iguala o momento na alça e o do
    meio, q·a²/2 = q·L²/8 − q·L·a/2, de centímetro em centímetro; ou a fração dos critérios."""
    if peca.alca is not None:
        return min(peca.alca, ALCA_MAXIMA * peca.comprimento), "digitada"
    if _criterio("pre_moldados_alca_viga_iguala", edificio, criterios) >= 0.5:
        return round(ALCA_IGUALA * peca.comprimento, 2), "iguala os momentos"
    return _criterio("pre_moldados_alca_viga", edificio, criterios) * peca.comprimento, "fração dos critérios"


# --- grupos e avisos --------------------------------------------------------------------------------
def grupos(lista) -> list[GrupoPecas]:
    """As peças de fôrma igual juntas, na ordem da primeira; a viga girada 180° é a mesma peça (PRE.15d)."""
    por_forma: dict[tuple, GrupoPecas] = {}
    for p in lista:
        por_forma.setdefault(de_fabrica(p)[0], GrupoPecas(p)).pecas.append(p)
    return list(por_forma.values())


def fora_dos_dentes(p: Peca) -> list[TrechoPeca]:
    """Os trechos sem os dos dentes: a seção da peça é a do corpo dela."""
    fim = p.comprimento - (p.dentes[1][0] if p.dentes[1] else 0.0)
    inicio = p.dentes[0][0] if p.dentes[0] else 0.0
    return [t for t in p.trechos if t.s0 >= inicio - TOL and t.s1 <= fim + TOL]


PREFIXOS = {PILAR: "P", VIGA: "V"}


def marcas(lista_de_grupos) -> list[str]:
    """«FP1», «FV1»: o nome do grupo de fôrma, contado em cada tipo de peça na ordem dos grupos; é o título da prancha de fôrma."""
    quantos, saida = Counter(), []
    for g in lista_de_grupos:
        letra = PREFIXOS[g.peca.elemento]
        quantos[letra] += 1
        saida.append(f"F{letra}{quantos[letra]}")
    return saida


def letra(k: int) -> str:
    """A letra da peça de ordem `k`, a partir de 0, no grupo: a, b, …, z, aa, ab, …"""
    texto = ""
    k += 1
    while k:
        k, resto = divmod(k - 1, 26)
        texto = chr(ord("a") + resto) + texto
    return texto


def nomes_na_montagem(grupo: GrupoPecas, marca: str) -> list[tuple[Peca, str, str]]:
    """PRE.15c: [(peça, nome da primeira repetição dela, nome da última)], «FV1-a»: cada peça do grupo tem uma letra só dela, como no TQS,
    para se achar na obra (D-4541)."""
    saida, ja = [], 0
    for p in grupo.pecas:
        saida.append((p, f"{marca}-{letra(ja)}", f"{marca}-{letra(ja + p.quantidade - 1)}"))
        ja += p.quantidade
    return saida


def _numero(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _nomes(itens: list[str]) -> str:
    unicos = [f"{n} ({k}×)" if k > 1 else n for n, k in Counter(itens).items()]
    resto = len(unicos) - LISTA_MAXIMA
    return ", ".join(unicos[:LISTA_MAXIMA]) + (f" e mais {resto}" if resto > 0 else "")


def avisos(edificio, criterios=(), lista=None) -> list[tuple[str, str]]:
    """(código, mensagem) do que a fábrica, o transporte ou a montagem não aceitam (D-2786)."""
    lista = pecas(edificio, criterios) if lista is None else lista
    if not lista:
        return []
    cmax = _criterio("pre_moldados_comprimento_maximo", edificio, criterios)
    pmax = _criterio("pre_moldados_peso_maximo", edificio, criterios)
    longas = [f"{p.nome} ({_numero(p.comprimento)} m)" for p in lista if p.comprimento > cmax + TOL]
    pesadas = [f"{p.nome} ({_numero(p.peso / KN_POR_TF)} tf)" for p in lista if p.peso > pmax + 1e-6]
    balancos = [p.nome for p in lista if p.balanco]
    soltos = [p.nome for p in lista if p.sem_embutimento]
    dobradas = [p.nome for p in lista if p.dobras]
    saida = []
    if longas:
        saida.append(("PRE-05", f"peças mais compridas que o máximo de {_numero(cmax)} m: {_nomes(longas)}."))
    if pesadas:
        saida.append(("PRE-06", f"peças mais pesadas que o máximo de {_numero(pmax / KN_POR_TF)} tf: "
                                f"{_nomes(pesadas)}."))
    if balancos:
        saida.append((BALANCO_SOLTO, "peças em balanço, cortadas na face do apoio, sem ligação que as segure na montagem: "
                                f"{_nomes(balancos)}. Passe a viga sobre o pilar ou marque-a como «Solidarizada na montagem» ou moldada no local."))
    if soltos:
        saida.append(("PRE-08", "pilares sem o comprimento embutido no cálice (campo «Altura da fundação»); a peça sai "
                                f"mais curta que a real: {_nomes(soltos)}."))
    if dobradas:
        saida.append(("PRE-09", "peças que não são retas em planta; a fôrma sai desenvolvida, com o comprimento pelo eixo: "
                                f"{_nomes(dobradas)}. Divida a viga na dobra ou marque-a como moldada no local."))
    sem_calculo = [p.nome for p in lista if p.com_capa]
    if sem_calculo:
        saida.append(("PRE-11", "peças com capa: a armadura da peça conta com o saque, o içamento, a montagem e a ligação com a capa. Com "
                                "engaste na ligação, a armadura negativa da capa sai em desenho próprio. As flechas por fase saem na memória da viga, depois do detalhamento: "
                                f"{_nomes(sem_calculo)}."))
    de_fora = [p.nome for p in lista if p.dentes_de_fora]
    if de_fora:
        saida.append(("PRE-12", "o dente da ponta não cabe na peça e ficou fora do desenho e do peso: "
                                f"{_nomes(de_fora)}. Reduza o comprimento ou a altura do dente."))
    alcas = [p.nome for p in lista if p.alca is not None and p.alca > ALCA_MAXIMA * p.comprimento + TOL]
    if alcas:
        saida.append(("PRE-20", f"a distância digitada da alça à ponta passa de {ALCA_MAXIMA * 100:.0f} % do comprimento; as alças ficaram nesse limite: "
                                f"{_nomes(alcas)}."))
    com_consolo = list(dict.fromkeys(p.nome for p in lista if p.consolos and p.elemento == VIGA))
    if com_consolo:
        saida.append(("PRE-15", "o consolo na lateral da viga conta no peso dela, mas não sai no desenho de fôrma: "
                                f"{_nomes(com_consolo)}."))
    soltos_da_peca = [p.nome for p in lista if p.elemento == PILAR and any(
        s > p.comprimento + TOL or s - h_ponta - h_misula < -TOL for s, *_onde, h_ponta, h_misula in p.consolos)]
    if soltos_da_peca:
        saida.append(("PRE-16", "o consolo passa do topo ou da base do pilar; reveja a distância dele ao nível: "
                                f"{_nomes(soltos_da_peca)}."))
    sem_furo = list(dict.fromkeys(p.nome for p in lista if p.pino_fora))
    if sem_furo:
        saida.append(("PRE-21", "o pino do consolo não cai dentro da viga, ou ela é inclinada, e o furo não sai na fôrma: "
                                f"{_nomes(sem_furo)}."))
    furo = _criterio("pre_moldados_furo_pino", edificio, criterios)
    na_face = list(dict.fromkeys(p.nome for p in lista if _furo_junto_da_face(p, furo)))
    if na_face:
        saida.append(("PRE-22", f"o furo do pino do consolo fica a menos de {_numero(CONCRETO_NO_FURO * 100, 1)} cm da ponta ou da lateral da viga: "
                                f"{_nomes(na_face)}."))
    quebrados = [p.nome for p in lista if p.eixo_quebrado]
    if quebrados:
        saida.append(("PRE-10", "pilares inclinados que mudam de direção entre os lances; o comprimento e o peso saem pelo "
                                f"eixo reto da base ao topo, menores que os reais: {_nomes(quebrados)}."))
    return saida
