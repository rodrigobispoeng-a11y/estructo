"""As barras da laje de steel deck ao longo das vigas mistas, sobre os apoios com momento negativo (AS.9l5, D-4229): onde vão, quantas são e, nos perfis de
mesa larga, a resistência que dão: NBR 8800:2024, Anexo L, itens L.2.2.2, L.2.4, L.2.5 e L.5.2. Sem Qt.

O lugar sai só do modelo: os pilares em que a viga com pinos segue ou se prende rígida. Distâncias em m, bitolas em mm, áreas em cm², momentos em kN·m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import viga_mista as vm
from estructo.aco import viga_mista_continua as vmc
from estructo.aco.materiais import GAMA_A1, Aco, E
from estructo.aco.secoes import SecaoAco

BITOLAS, PASSOS = (8.0, 10.0, 12.5), (0.20, 0.175, 0.15, 0.125, 0.10)
ALCANCE = 0.25                                            # do vão, para cada lado do pilar
NO_PILAR = 0.10                                           # m: o eixo da viga a menos disto do contorno do pilar passa nele
APOIO = 0.30                                              # m: o nó do pórtico a menos disto do pilar é dele
JUNTAS = 0.10                                             # m: duas pontas a menos disto são do mesmo apoio
CURTA, LARGURA_MINIMA, SOLTA = 0.15, 0.20, 0.05          # m, m e o fator de fixidez da ponta articulada
MESA, ALMA, MESA_SOBRE_ALMA, SEM_DISTORCAO = 0.38, 3.76, 3.5, 0.40                    # L.2.4.1.1 a e b, L.2.5.3 e 4.11.6
VAO_VIZINHO, VAO_EXTREMO = 1.50, 1.15                                                # 4.11.7
# Tabela L.1, as pontas com o mesmo momento, a linha de menor Cdist; sem carga no trecho ou fora dela, o menor da Tabela L.2
PSI = (0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50)
CDIST, CDIST_MENOR = (1.92, 1.67, 1.53, 1.44, 1.38, 1.33, 1.30, 1.27, 1.24), 1.00


@dataclass(frozen=True)
class Ponta:
    """A ponta de um vão da viga num pilar, com momento."""
    id: str
    ocorrencia: int
    x: float                                  # do pilar, no eixo da peça
    vao: float
    outra: float                              # a abscissa do outro apoio do vão
    p: tuple                                  # no espaço
    para: tuple                               # do pilar para o vão


@dataclass(frozen=True)
class NaViga:
    """As barras sobre um pilar, ao longo da viga."""
    barra: object                             # `armadura_laje_mista.NoApoio`, na face que a desenha
    pontas: tuple[tuple[Ponta, float], ...]                # com o que a barra anda para o vão dela
    segue: bool                               # a laje e a viga continuam dos dois lados
    vaos_parecidos: bool                      # 4.11.7
    paralela: bool                            # há outra viga ao lado, ligada à mesma laje (L.2.5.3)
    topo: float                               # m, do eixo das barras ao topo da laje

    @property
    def area(self) -> float:
        """cm²."""
        return self.barra.quantos * math.pi / 4 * (self.barra.phi / 10) ** 2


# --- onde -----------------------------------------------------------------------------------------------------------
def _pilares(edificio, pavimento_id: str, ocorrencia: int, z: float) -> list:
    """Os contornos, em planta, dos pilares que chegam na planta."""
    from shapely.geometry import Point, Polygon

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.travamento_pilar import _contorno
    saida = [Polygon(c) for q in edificio.pilares if (c := _contorno(q, pavimento_id, ocorrencia))]
    return saida + [Point(*b.inicio[:2]).buffer(NO_PILAR) for b in edificio.barras_metalicas
                    if b.funcao == bm.PILAR and min(b.inicio[2], b.fim[2]) - 0.5 <= z <= max(b.inicio[2], b.fim[2]) + 0.5]


def _instancia(edificio, pavimento_id: str, z: float) -> tuple[str, int]:
    """(planta, ocorrência) da cota mais perto de `z`: a viga que é barra metálica não diz a dela."""
    todas = list(edificio.instancias())
    i = min([q for q in todas if q.pavimento_id == pavimento_id] or todas, key=lambda q: abs(q.cota - z), default=None)
    return (i.pavimento_id, i.indice) if i is not None else (pavimento_id, 1)


def _solta(peca, x: float, comprimento: float, inicio: bool) -> bool:
    """Se a ponta do vão que começa (`inicio`) ou acaba em `x` é articulada."""
    if hasattr(peca, "articulada_inicio"):
        return peca.articulada_inicio if inicio and x < JUNTAS else peca.articulada_fim if not inicio and x > comprimento - JUNTAS else False
    return any(float(a.get("flexao", 1.0)) < SOLTA and a.get("lado") == ("inicio" if inicio else "fim") and abs(float(a.get("s", 0.0)) - x) < 0.30 for a in peca.articulacoes)


def _pontas(peca, eixo, ident: str, ocorrencia: int, pilares, z: float) -> list[Ponta]:
    from shapely.geometry import LineString
    linha = LineString(eixo)
    onde = []
    for q in pilares:
        if linha.distance(q) < NO_PILAR:
            onde.append(round(float(linha.project(q.centroid)), 4))
    onde, saida = sorted(onde), []
    for a, b in zip(onde, onde[1:]):
        if b - a < 2 * JUNTAS:
            continue
        for x, outra, inicio in ((a, b, True), (b, a, False)):
            if _solta(peca, x, linha.length, inicio):
                continue
            p, q = (np.array(linha.interpolate(v).coords[0]) for v in (x, x + (0.05 if inicio else -0.05)))
            u = (q - p) / np.linalg.norm(q - p)
            saida.append(Ponta(ident, ocorrencia, x, b - a, outra, (float(p[0]), float(p[1]), z), (float(u[0]), float(u[1]))))
    return saida


def _apoios(pontas: list[Ponta]) -> list[tuple[Ponta, ...]]:
    """As pontas que se encontram num pilar, uma de cada lado."""
    livres, saida = list(pontas), []
    while livres:
        a = livres.pop(0)
        par = next((b for b in livres if math.dist(a.p, b.p) < 2 * JUNTAS and a.para[0] * b.para[0] + a.para[1] * b.para[1] < -0.98), None)
        if par is not None:
            livres.remove(par)
        saida.append((a,) if par is None else (a, par))
    return saida


def armadura(tc: float, fck: float, wk: float, as_tela: float) -> tuple[float, float]:
    """(bitola, espaçamento) com menos aço que, com a tela, dá a armadura da fissura (L.5.2)."""
    boas = []
    for phi in BITOLAS:
        falta = max(vmc.armadura_da_fissura(tc, fck, wk, phi) / 100 - as_tela, 0.0)
        boas += [(a, phi, s) for s in PASSOS if (a := math.pi / 4 * (phi / 10) ** 2 / s) >= falta - 1e-9]
    return min(boas)[1:] if boas else (BITOLAS[-1], PASSOS[-1])


def nas_areas(edificio, areas: list, plano: list, gama: float) -> None:
    """Põe em cada `armadura_laje_mista.DaArea` as barras ao longo das vigas mistas. As que já corriam no mesmo sentido, ali, dão lugar a elas."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    from estructo.aco import armadura_laje_mista as al
    from estructo.lajes.nervurada import TELAS_Q, area_tela
    from estructo.modelo import vigas_mistas as mistas
    da_face = {(x.macro.id, x.numero): k for k, x in enumerate(areas) if x.phi or x.valores["barras_apoio"] == al.AUTOMATICA}
    por_peca = {k: ts for k, ts in mistas.por_peca(edificio, gama).items() if any(t.mista and t.linhas for t in ts)}
    pontas, pilares, trechos = [], {}, {}
    for (ident, ocorrencia), ts in por_peca.items():
        ts = [t for t in ts if t.mista and (t.macro_id, t.face) in da_face]
        if not ts:
            continue
        a = ts[0].apoio
        peca, eixo = a.peca(edificio)
        face = areas[da_face[ts[0].macro_id, ts[0].face]].face
        z = float(face.no_espaco(0.0, 0.0, 0.0)[2])
        planta = (*((a.pavimento_id, ocorrencia) if a.pavimento_id else _instancia(edificio, face.pavimento_id, z)), round(z, 1))
        if planta not in pilares:
            pilares[planta] = _pilares(edificio, *planta[:2], z)
        trechos[ident, ocorrencia] = ts
        pontas += _pontas(peca, eixo, ident, ocorrencia, pilares[planta], z)
    apoios = _apoios([p for p in pontas if any(min(t.x1, max(p.x, p.outra)) - max(t.x0, min(p.x, p.outra)) > ALCANCE * p.vao and _perto(t, p) for t in trechos[p.id, p.ocorrencia])])
    internos = {(p.id, p.ocorrencia, round(p.x, 2)) for ps in apoios if len(ps) == 2 for p in ps}
    for ps in apoios:
        dela = [t for p in ps for t in trechos[p.id, p.ocorrencia] if _perto(t, p)]
        dono = min(dela, key=lambda t: da_face[t.macro_id, t.face])
        x = areas[da_face[dono.macro_id, dono.face]]
        face, a = x.face, dono.apoio
        p0 = next(p for p in ps if (p.id, p.ocorrencia) == (a.id, a.ocorrencia))
        ao_longo = round(a.t0 + a.sentido * (p0.x - a.x0), 4) + 0.0                              # a posição do pilar no eixo da viga, na face
        origem, u, n = _eixos(face, ao_longo, a.s, dono.ao_longo)
        # a largura efetiva: um quarto da soma dos vãos, ou metade do vão sem continuidade (L.2.2.2 b), e a laje que há
        oitavo = (sum(p.vao for p in ps) if len(ps) == 2 else 2 * ps[0].vao) / 4 / 8
        larguras, livres = [-x.cobrimento, -x.cobrimento], [True, True]          # sem laje de um lado, ela acaba no eixo da viga
        for t in dela:
            f = areas[da_face[t.macro_id, t.face]].face
            _o, _u, nt = _eixos(f, 0.0, 0.0, t.ao_longo)
            for k, (lado, acaba) in enumerate(zip(t.lados, t.bordas)):
                i = k if float(np.dot(nt, n)) > 0 else 1 - k
                if lado > 1e-6:
                    larguras[i], livres[i] = max(larguras[i], lado - (x.cobrimento if acaba else 0.0)), livres[i] and acaba
        larguras = [min(oitavo, w) for w in larguras]
        if sum(larguras) < LARGURA_MINIMA:
            continue
        # até onde há laje, para cada lado
        aqui = unary_union([q.buffer(al.JUNTA, join_style="mitre") for q, y in zip(plano, areas) if abs(float(y.face.no_espaco(0.0, 0.0, 0.0)[2]) - origem[2]) < 0.02])
        alcances, segue = [], len(ps) == 2
        for sinal in (-1.0, 1.0):
            p = next((p for p in ps if sinal * float(np.dot(p.para, u[:2])) > 0), ps[0])
            quer, para = al._para_cima(ALCANCE * p.vao), sinal * u[:2]                                                                        # noqa: SLF001
            inicio = origem[:2] + 0.01 * para                                    # a laje pode acabar no eixo do pilar
            reta = LineString([inicio, origem[:2] + (quer + x.cobrimento) * para]).intersection(aqui)
            tem = max((g.length + 0.01 for g in getattr(reta, "geoms", [reta]) if g.length and g.distance(LineString([inicio, inicio + 1e-4 * para])) < 1e-3), default=0.0)
            alcances.append(max(min(quer, math.floor((tem - x.cobrimento) * 100 + 1e-6) / 100), 0.0))
            segue = segue and alcances[-1] >= quer - 1e-6
        if max(alcances) < CURTA:
            continue
        larguras = _sem_os_vaos([y for y in areas if abs(float(y.face.no_espaco(0.0, 0.0, 0.0)[2]) - origem[2]) < 0.02], origem, u, n, alcances, larguras)
        if sum(larguras) < LARGURA_MINIMA:
            continue
        v = x.valores
        phi, passo = armadura(v["laje"] - x.produto.altura, v["fck"], al.WK.get(edificio.caa_projeto, 0.2), area_tela(x.tela))
        barra = al.NoApoio(a.nome, ao_longo, round(a.s - larguras[0], 4), round(a.s + larguras[1], 4), *alcances, 0, phi, passo, not dono.ao_longo)
        barra = _no_lugar(x, barra)
        vaos_parecidos = len(ps) == 2 and _parecidos(ps, internos)
        com_alcance = tuple((p, alcances[1] if float(np.dot(p.para, u[:2])) > 0 else alcances[0]) for p in ps)
        x.nas_vigas.append(NaViga(barra, com_alcance, segue, vaos_parecidos, not all(livres), x.cobrimento + (2 * TELAS_Q[x.tela][0] + phi / 2) / 1000))


def _sem_os_vaos(areas, origem, u, n, alcances, larguras) -> list[float]:
    """As larguras até antes do vão da laje (AS.9s) que alguma das barras cruzaria, com o cobrimento."""
    larguras = list(larguras)
    for x in areas:
        for v in x.face.domos:
            cantos = np.array([x.face.no_espaco(t, s, 0.0) for t in (v.t0, v.t1) for s in (v.s0, v.s1)]) - origem
            ao_longo, de_lado = cantos @ u, cantos @ n
            if ao_longo.max() < -alcances[0] - x.cobrimento or ao_longo.min() > alcances[1] + x.cobrimento:
                continue
            for k, longe in enumerate((-de_lado, de_lado)):
                if longe.max() > 1e-6:
                    larguras[k] = min(larguras[k], max(float(longe.min()), 0.0) - x.cobrimento)
    return larguras


def _perto(t, p: Ponta) -> bool:
    return t.x0 - 0.30 <= p.x <= t.x1 + 0.30


def _eixos(face, ao_longo: float, atravessado: float, ao_longo_das_chapas: bool) -> tuple:
    """(o ponto, a direção da viga, a atravessada a ela) no espaço; numa viga ao longo das chapas a posição no eixo dela é o `s` da face."""
    def ponto(x, y):
        return np.asarray(face.no_espaco(*((y, x) if ao_longo_das_chapas else (x, y)), 0.0), float)
    o = ponto(ao_longo, atravessado)
    return o, ponto(ao_longo + 1.0, atravessado) - o, ponto(ao_longo, atravessado + 1.0) - o


def _parecidos(ps, internos) -> bool:
    """4.11.7: um vão até 50 % maior que o vizinho; o de extremidade, até 15 %."""
    a, b = ps
    return all(p.vao <= (VAO_VIZINHO if (p.id, p.ocorrencia, round(p.outra, 2)) in internos else VAO_EXTREMO) * q.vao + 1e-6 for p, q in ((a, b), (b, a)))


def _no_lugar(x, nova):
    """`nova`, com o aço e o comprimento da que já passava ali quando ela tem mais; a que passava perde esse trecho."""
    def quantos(y):
        return replace(y, quantos=math.floor((y.t1 - y.t0) / y.passo + 1e-6) + 1)
    ficam = []
    for y in x.apoios:
        if y.balanco or y.paralela != nova.paralela or abs(y.s - nova.s) > 0.30 or min(y.t1, nova.t1) - max(y.t0, nova.t0) <= 0:
            ficam.append(y)
            continue
        if y.phi ** 2 / y.passo > nova.phi ** 2 / nova.passo:
            nova = replace(nova, phi=y.phi, passo=y.passo)
        nova = replace(nova, antes=max(nova.antes, y.antes), depois=max(nova.depois, y.depois))
        ficam += [quantos(replace(y, t0=a, t1=b)) for a, b in ((y.t0, nova.t0), (nova.t1, y.t1)) if b - a > y.passo]
    x.apoios = ficam
    return quantos(nova)


def por_ponta(edificio, gama: float = 25.0) -> dict[tuple[str, int], list[tuple[Ponta, float, NaViga]]]:
    """{(id da peça, ocorrência): [(a ponta, o que a barra anda para o vão, as barras)]}."""
    from estructo.aco import armadura_laje_mista as al
    saida: dict = {}
    for x in al.do_edificio(edificio, gama):
        for b in x.nas_vigas:
            for p, alcance in b.pontas:
                saida.setdefault((p.id, p.ocorrencia), []).append((p, alcance, b))
    return saida


def assinatura(edificio) -> list:
    return sorted([ident, oc, *(round(v, 4) for v in (p.x, p.vao, p.outra, alcance, b.area, b.barra.phi, b.topo)), b.segue, b.vaos_parecidos, b.paralela]
                  for (ident, oc), bs in por_ponta(edificio).items() for p, alcance, b in bs)


# --- a resistência --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Negativo:
    """L.2.4.1: o perfil e as barras com a laje tracionada."""
    mrd: float                                # kN·m
    forca: float                              # kN, Tds
    alma: float                               # m, a parte comprimida dela


def resistencia(s: SecaoAco, aco: Aco, area: float, acima: float) -> Negativo:
    """`area`: cm² de barras; `acima`: m do eixo delas à face de cima do perfil. O raio de concordância conta na área, como em `viga_mista.plastica`."""
    fyd, forca = aco.fy / GAMA_A1 * 1000, area * 1e-4 * vm.FSD * 1000
    comprimida, mesa = (s.area + forca / fyd) / 2, s.b * s.tf
    na_alma = min((comprimida - mesa) / s.tw, s.h - 2 * s.tf)
    de_cima = max(comprimida - mesa - na_alma * s.tw, 0.0)                       # a linha neutra dentro da mesa de cima
    centro = (mesa * s.tf / 2 + na_alma * s.tw * (s.tf + na_alma / 2) + de_cima * (s.h - s.tf + de_cima / s.b / 2)) / comprimida       # da face de baixo
    tracionada = s.area - comprimida
    if tracionada <= 0:
        raise ValueError("as barras têm mais força que o perfil")
    centro_t = (s.area * s.h / 2 - comprimida * centro) / tracionada
    return Negativo(forca * (s.h + acima - centro) + tracionada * fyd * (centro_t - centro), forca, na_alma)


def acrescimo(s: SecaoAco, area: float, acima: float) -> float:
    """Quanto o momento do apoio pode passar do que o pórtico mostra só com a inércia do perfil (D-4229): as barras enrijecem a viga junto do pilar e puxam
    momento para ele. Reta acima do que deram pórticos inteiros, com o perfil e as barras em 15 % do vão e a laje no resto."""
    barras = area * 1e-4
    inercia = s.ix + s.area * barras / (s.area + barras) * (s.h / 2 + acima) ** 2
    return min(max(1.0, 1.0 + 0.2 * (inercia / s.ix - 1.1)), 1.25)


def esbeltez_da_distorcao(s: SecaoAco, fy: float, cdist: float) -> float:
    """λdist, L.2.5.7."""
    h0 = s.h - s.tf
    return 2.0 * math.sqrt(1 + s.tw * h0 / (4 * s.b * s.tf)) * ((fy / (E * cdist)) ** 2 * (h0 / s.tw) ** 3 * s.tf / s.b) ** 0.25


def cdist(x, m, vao: float, distribuida: bool, mais: float = 1.0) -> float:
    """O Cdist do diagrama `m` do vão, positivo com a laje comprimida; `mais`: o que o momento do apoio cresce com as barras."""
    livre = vmc._isostatico(x, m, vao)                                                                                                             # noqa: SLF001
    psi = -mais * min(float(m[0]), float(m[-1])) / livre if livre > 1e-6 else math.inf
    return float(np.interp(psi, PSI, CDIST)) if distribuida and psi <= PSI[-1] else CDIST_MENOR


def ancoragem(phi: float, fck: float) -> float:
    """m: o comprimento básico da barra nervurada em boa aderência, CA-50 (NBR 6118:2023, 9.3.2.1 e 9.4.2.4)."""
    return max(phi / 4000 * vm.FSD / (2.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4), 25 * phi / 1000)


def porque_nao(s: SecaoAco, aco: Aco, b: NaViga) -> str:
    """Por que as barras não contam na resistência, pelo que não depende da carga; vazio quando podem contar."""
    if not b.segue:
        return "a viga e a laje não continuam para os dois lados do pilar"
    if not b.vaos_parecidos:
        return "os vãos dos dois lados são diferentes demais (4.11.7)"
    if not b.paralela:
        return "não há outra viga ligada à mesma laje ao lado (L.2.5.3)"
    if s.b / 2 / s.tf > MESA * math.sqrt(E / aco.fy) or s.tf / s.tw > MESA_SOBRE_ALMA:
        return "a mesa do perfil é fina para a largura dela, ou a alma é fina para a mesa (L.2.4.1.1 e L.2.5.3)"
    if esbeltez_da_distorcao(s, aco.fy, CDIST[0]) > SEM_DISTORCAO:
        return "a mesa de baixo flamba de lado com a alma, com λdist acima de 0,4 (4.11.6)"
    return ""


def forca_dos_pinos(laje: vm.Laje, linhas, x, momentos, vao: float, ponta: int, alcance: float, phi: float) -> np.ndarray:
    """kN que os pinos passam às barras além de cada estação, por combinação: os que ficam entre ela e o momento nulo, sem contar os que passam de onde a barra
    ainda se ancora (L.2.4.2)."""
    x, linhas = np.asarray(x, float), np.asarray(linhas, float)
    do_pilar, dos_pinos = (x, linhas) if ponta == 0 else (vao - x, vao - linhas)
    saida, cada, fim = np.zeros_like(momentos), vm.por_linha(laje), alcance - ancoragem(phi, laje.fck)
    for c, m in enumerate(momentos):
        positivas = do_pilar[m >= 0]
        ate = min(float(positivas.min()) if len(positivas) else vao / 2, fim) + 1e-9
        uteis = dos_pinos[dos_pinos <= ate]
        saida[c] = cada * np.sum(uteis[None, :] >= do_pilar[:, None] - 1e-9, axis=1) if m[ponta] < 0 else 0.0
    return saida


def no_apoio(s: SecaoAco, aco: Aco, laje: vm.Laje, x, momentos, vao: float, ponta: int, b: NaViga, distribuida: bool, pinos, do_outro) -> tuple[np.ndarray, Negativo | None]:
    """O momento negativo resistente com as barras, por combinação e estação, na `ponta` 0 ou −1 do vão; zero onde elas não contam. `momentos`: positivos com a
    laje comprimida; `pinos`: `forca_dos_pinos` deste vão; `do_outro`: kN dos pinos do vão do outro lado do pilar, por combinação. Uma combinação só conta com elas
    com λdist de até 0,4 e com pinos, dos dois lados, para a força toda delas."""
    saida, x = np.zeros_like(momentos), np.asarray(x, float)
    acima = laje.altura - b.topo
    if b.area * 1e-4 * vm.FSD >= s.area * aco.fy / GAMA_A1:
        return saida, None
    r, mais = resistencia(s, aco, b.area, acima), acrescimo(s, b.area, acima)
    if 2 * r.alma / s.tw > ALMA * math.sqrt(E / aco.fy):
        return saida, None
    serviu = False
    for c, m in enumerate(momentos):
        if pinos[c, ponta] >= r.forca and do_outro[c] >= r.forca and esbeltez_da_distorcao(s, aco.fy, cdist(x, m, vao, distribuida, mais)) <= SEM_DISTORCAO:
            saida[c, pinos[c] >= r.forca] = r.mrd
            serviu = True
    return saida, r if serviu else None
