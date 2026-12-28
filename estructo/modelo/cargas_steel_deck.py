"""Carga do steel deck e dos painéis de piso nas vigas e barras em que se apoiam (AS.9f, D-3675). Sem Qt.

As cargas saem do modelo de agora e não ficam gravadas nas vigas: mudou a área, a laje ou a viga, elas mudam junto. Só a área horizontal leva
carga. Nas pontas dos apoios a largura se divide em faixas, e em cada faixa a laje é uma sequência de vãos simplesmente apoiados (NBR 8800:2024,
N.3.2.1.2), com o balanço das bordas equilibrado pelo primeiro vão. A soma das reações é a carga por área vezes a área, em qualquer arranjo.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

LASCA = 0.30                 # m: faixa sem apoio mais estreita que isto vai com a vizinha (a chapa e a borda passam do fim da viga)
GAMA = 25.0                  # kN/m³, concreto armado (NBR 6118:2023, 8.2.2)
HORIZONTAL = 1e-3


@dataclass(frozen=True)
class Faixa:
    """Um trecho da largura com os mesmos apoios em toda ela."""
    t0: float
    t1: float
    apoios: tuple[fc.Apoio, ...]              # em ordem de s, um por linha
    largura: float                            # m de laje que ela carrega: a sua e a das lascas vizinhas
    s0: float                                 # onde a laje começa e acaba: na borda da área ou na de um vão com requadro (AS.9s)
    s1: float

    @property
    def comprimento(self) -> float:
        return self.s1 - self.s0

    @property
    def posicoes(self) -> list[float]:
        """Dos apoios, a partir de `s0`."""
        return [min(max(a.s, self.s0), self.s1) - self.s0 for a in self.apoios]


@dataclass(frozen=True)
class PorArea:
    """kN/m² da laje pronta."""
    concreto: float
    chapa: float
    revestimento: float
    sobrecarga: float

    @property
    def permanente(self) -> float:
        return self.concreto + self.chapa + self.revestimento


@dataclass(frozen=True)
class CargaDeApoio:
    """O que a área põe numa viga ou barra: kN/m entre x0 e x1 do eixo dela."""
    macro: str
    apoio: fc.Apoio
    x0: float
    x1: float
    permanente: float
    variavel: float
    de_que: str = "laje e revestimento"


def por_area(v: dict, gama: float = GAMA) -> PorArea:
    produto, variante = pr.do_painel(v)
    concreto = gama * max(0.0, v["laje"] - produto.concreto) if produto.linha == pr.DECK else 0.0
    return PorArea(concreto, variante.peso * pr.KN, v["revestimento"], v["sobrecarga"])


def horizontal(face: fc.Face) -> bool:
    n = face.normais[0]
    return abs(n[2]) > (1 - HORIZONTAL) * sum(x * x for x in n) ** 0.5


def _um_por_linha(apoios) -> tuple[fc.Apoio, ...]:
    """Duas peças na mesma linha: vale a viga, que é a do pavimento."""
    saida: list[fc.Apoio] = []
    for a in sorted(apoios, key=lambda a: (a.s, a.tipo != "Viga", a.nome)):
        if saida and a.s - saida[-1].s <= fc.NA_LINHA:
            if saida[-1].tipo != "Viga" and a.tipo == "Viga":
                saida[-1] = a
            continue
        saida.append(a)
    return tuple(saida)


def faixas(face: fc.Face) -> list[Faixa]:
    lt, abertos = face.regiao.bounds[2], [x for x in face.domos if x.abre]
    cortes = [0.0]
    for t in sorted({*(t for a in face.donos for t in (a.t0, a.t1)), *(t for x in abertos for t in (x.t0, x.t1))}):
        if cortes[-1] + fc.NA_LINHA < t < lt - fc.NA_LINHA:
            cortes.append(t)
    cortes.append(lt)
    saida: list[Faixa] = []
    for a, b in zip(cortes, cortes[1:]):
        aqui = [x for x in (*face.donos, *face.travessas) if x.t0 < (a + b) / 2 < x.t1]
        for s0, s1 in _entre_os_vaos([x for x in abertos if x.t0 < (a + b) / 2 < x.t1], float(face.s[-1])):
            apoios = _um_por_linha(x for x in aqui if s0 - fc.NA_LINHA <= x.s <= s1 + fc.NA_LINHA)
            antes = next((k for k, f in enumerate(saida) if f.t1 == a and (f.apoios, f.s0, f.s1) == (apoios, s0, s1)), None)
            if antes is not None:
                saida[antes] = replace(saida[antes], t1=b, largura=saida[antes].largura + b - a)
            else:
                saida.append(Faixa(a, b, apoios, b - a, s0, s1))
    for k, f in enumerate(saida):                            # as lascas
        if len(f.apoios) < 2 and f.t1 - f.t0 < LASCA:
            vizinhas = [j for j, x in enumerate(saida) if len(x.apoios) > 1 and (x.t1 == f.t0 or x.t0 == f.t1) and x.s0 < f.s1 and f.s0 < x.s1]
            for j in vizinhas:
                saida[j] = replace(saida[j], largura=saida[j].largura + (f.t1 - f.t0) / len(vizinhas))
            if vizinhas:
                saida[k] = replace(f, largura=0.0)
    return [f for f in saida if f.largura > 0.0]


def _entre_os_vaos(vaos, comprimento: float) -> list[tuple[float, float]]:
    """Os trechos de laje ao longo das chapas, sem os vãos."""
    saida, s = [], 0.0
    for x in sorted(vaos, key=lambda x: x.s0):
        if x.s0 - s > 1e-6:
            saida.append((s, x.s0))
        s = max(s, x.s1)
    return [*saida, (s, comprimento)] if comprimento - s > 1e-6 else saida


def reacoes(posicoes, comprimento: float) -> list[float]:
    """m de laje que cada apoio recebe de uma faixa de 1 m com carga uniforme em [0, comprimento]: vãos simplesmente apoiados, e o balanço
    de cada ponta em equilíbrio com o vão vizinho."""
    if len(posicoes) == 1:                                   # AS.9s: a ponta que sobra entre a viga e o vão
        return [comprimento]
    r = [0.0] * len(posicoes)
    for i, (a, b) in enumerate(zip(posicoes, posicoes[1:])):
        r[i] += (b - a) / 2
        r[i + 1] += (b - a) / 2
    for i, vizinho, c in ((0, 1, posicoes[0]), (-1, -2, comprimento - posicoes[-1])):
        alivio = c * c / (2 * abs(posicoes[vizinho] - posicoes[i]))
        r[i] += c + alivio
        r[vizinho] -= alivio
    return r


def horizontais(edificio, falhas: list | None = None):
    """(macro, parâmetros, faces na horizontal) de cada área; em `falhas`, as que não se montam."""
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.AREA:
            continue
        try:
            v = cj.conferir(c.tipo, c.parametros)
            faces = [f for f in fc.areas(edificio, c, v) if horizontal(f)]
        except cj.ConjuntoInvalido as erro:
            if falhas is not None:
                falhas.append((c.id, f"{c.nome}: {erro}; a carga dela não entra na análise"))
            continue
        if faces:
            yield c, v, faces


def no_mesmo_lugar(edificio, conjunto, face: fc.Face) -> list[str]:
    """As lajes e as outras áreas no mesmo nível que a área pega: a carga delas se soma à dela."""
    from shapely.geometry import Polygon

    from estructo.modelo import pavimento_tipo as pt

    def planta(f) -> Polygon:
        x0, y0, x1, y1 = f.regiao.bounds
        return Polygon([tuple(f.no_espaco(t, s, 0.0))[:2] for t, s in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])

    def cota(f) -> float:
        return f.pontos[0][2] - f.afastamento
    area, por_id, z = planta(face), {p.id: p for p in edificio.pavimentos}, cota(face)
    outras = [c.nome for c, v, faces in horizontais(edificio) if v["leva_carga"] and c.id != conjunto.id
              for f in faces if abs(cota(f) - z) < 0.30 and planta(f).intersection(area).area > 0.05]
    return outras + [r.nome for i in edificio.instancias() if abs(i.cota - z) < 0.30 for laje in por_id[i.pavimento_id].lajes
            for r in [pt.ler(laje, i.pavimento_id, i.indice)] if len(r.contorno) > 2 and Polygon(r.contorno).buffer(0).intersection(area).area > 0.05]


def do_edificio(edificio, gama: float = GAMA) -> tuple[list[CargaDeApoio], list[tuple[str, str]]]:
    """(as cargas, [(id da macro, o que não chegou a apoio nenhum)]). Com elas, as das terças junto dos vãos da cobertura (AS.9d)."""
    from estructo.unidades import formatar_numero as num
    cargas, falhas, todas = [], [], []
    for c, v, faces in horizontais(edificio, falhas):
        todas += faces
        if not v["leva_carga"]:
            continue
        q = por_area(v, gama)
        for face in faces:
            falhas += [(c.id, f"{c.nome}: {nome} é oblíqua às chapas e não recebe a carga da área") for nome in face.obliquas]
            for f in faixas(face):
                junto_do_vao = f.apoios and (f.s0 > 1e-6 or f.s1 < float(face.s[-1]) - 1e-6)                     # AS.9s: sobrou um apoio só entre o vão e a borda
                if junto_do_vao and len(f.apoios) < 2 and f.comprimento > LASCA + 1e-6:
                    falhas.append((c.id, f"{c.nome}: {num(f.largura * f.comprimento, 1)} m² ao lado do vão ficam em balanço num apoio só ({f.apoios[0].nome}), que recebe a carga "
                                         "inteira; a laje ali não tem com que se equilibrar"))
                if len(f.apoios) < 2 and not junto_do_vao:
                    falhas.append((c.id, f"{c.nome}: {num(f.largura * f.comprimento, 1)} m² sem duas vigas ou barras de apoio; a carga dessa parte "
                                         "não entra na análise"))
                    continue
                for a, m in zip(f.apoios, reacoes(f.posicoes, f.comprimento)):
                    de, ate = max(f.t0, a.t0), min(f.t1, a.t1)               # a faixa pode passar alguns centímetros da ponta da peça
                    fator = f.largura / (ate - de)
                    cargas.append(CargaDeApoio(c.nome, a, *a.no_eixo(de, ate), q.permanente * m * fator, q.sobrecarga * m * fator))
    return cargas + _das_bordas(edificio, todas, falhas) + ac.cargas_nas_tercas(edificio, falhas), falhas


def _das_bordas(edificio, faces, falhas: list) -> list[CargaDeApoio]:
    """AS.9u5 (D-4043): a parede e o guarda-corpo em volta dos vãos do piso. O vão que duas áreas no mesmo lugar recortam conta uma vez só, na que tem o requadro."""
    from estructo.modelo import aberturas_piso as ap
    por_vao: dict = {}
    for face in faces:
        for x in face.domos:
            if bv.tem(x.v):
                por_vao.setdefault((x.id, x.nome), []).append((not x.abre, *bv.no_piso(edificio, face, x)))
    saida = []
    for (dele, _nome), achadas in por_vao.items():
        _sem_requadro, cargas, faltam = min(achadas, key=lambda q: (len(q[2]), q[0]))
        saida += cargas
        falhas += [(dele, texto) for texto in faltam]
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.VAZAR and bv.tem(c.parametros) and len(c.pontos) == 4:
            nomes = [n for _r, n, _p in ap.cantos(c) if (c.id, n) not in por_vao]
            falhas += [(c.id, f"{', '.join(nomes)} não vale mais.{bv.fora_da_conta(c.parametros, nomes)}")] if nomes else []
    return saida


def nas_vigas(edificio, pavimento_id: str, ocorrencia: int, gama: float = GAMA) -> list[CargaDeApoio]:
    return [c for c in do_edificio(edificio, gama)[0] if c.apoio.tipo == "Viga" and (c.apoio.pavimento_id, c.apoio.ocorrencia) == (pavimento_id, ocorrencia)]


def nas_barras(edificio, gama: float = GAMA) -> list[CargaDeApoio]:
    return [c for c in do_edificio(edificio, gama)[0] if c.apoio.tipo == "Barra"]


def assinatura(edificio, pavimento_id: str | None = None) -> list:
    """Os números das cargas, para as assinaturas do processamento: as das vigas do pavimento ou, sem ele, as das barras."""
    from estructo.analitico.carga_concentrada_piso import assinatura as das_concentradas
    return das_concentradas(edificio, pavimento_id) + sorted([c.apoio.id, c.apoio.ocorrencia, *(round(x, 6) for x in (c.x0, c.x1, c.permanente, c.variavel))]
                  for c in do_edificio(edificio)[0] if c.apoio.pavimento_id == (pavimento_id or ""))
