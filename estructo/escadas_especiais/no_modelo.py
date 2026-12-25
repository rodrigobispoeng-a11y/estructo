"""K.9d4 (D-2801): as escadas em L, em U e helicoidal do modelo do edifício no motor em cascas, e as reações delas nos
apoios. Sem Qt.

A escada continua fora do modelo de barras (D-114). As reações saem da análise isolada dela (`analise`), com os apoios
indeslocáveis, para o peso próprio e para 1 kN/m² em planta; cada caso do edifício é a carga dele vezes uma das duas.
Elas não dependem do módulo de elasticidade (material único), por isso o fck não entra na conta guardada.
"""
from __future__ import annotations

from dataclasses import astuple, dataclass
from functools import lru_cache

from estructo.escadas_especiais import analise as an
from estructo.modelo import escadas as es
from estructo.modelo import escadas_giro as eg

TAMANHO = 0.20              # m: as reações mudam menos de 1 % entre as malhas de 15 e de 30 cm
PONTAS = {"pe": "pé", "topo": "topo", "patamar": "patamar"}


@dataclass(frozen=True)
class Reacao:
    """O que a escada aplica no apoio, em eixos globais, por kN de carga vertical total dela: força (kN/kN) e momento no
    meio da linha da ponta (m)."""
    forca: tuple[float, float, float]
    momento: tuple[float, float, float]


def do_modelo(r, revestimento: float = 0.0, acidental: float = 1.0, fck: float = 25.0) -> an.EscadaEspecial:
    """A escada do modelo (`elementos.Escada`, já lida na ocorrência) como dados do motor. O pé e o topo são engastados
    onde há um apoio com ligação «Engastada»; a helicoidal, sempre. O apoio no extremo «Patamar» segura a borda de fora."""
    n1, n2 = eg.numero_de_degraus(r)
    heli = r.tipo == "Helicoidal"

    def ligacao(extremo):
        engastada = any(a.extremo == extremo and a.ligacao == "Engastada" for a in r.apoios or ())
        return "Engastado" if heli or engastada else "Apoiado"
    return an.EscadaEspecial(
        r.tipo, float(r.largura), float(r.espessura), float(r.piso), float(r.espelho), n1, degraus_2=n2,
        patamar=float(r.patamar_comprimento) if r.tipo == "Em U" else 0.0,
        vao_central=float(r.vao_central) if r.tipo == "Em U" else 0.0, raio=float(r.raio) if heli else 0.0,
        revestimento=revestimento, acidental=acidental, fck=fck, apoio_pe=ligacao("Início"), apoio_topo=ligacao("Fim"),
        patamar_apoiado=eg.apoio_no_patamar(r))


def cargas_por_area(r, inclinada: bool = False) -> tuple[float, float]:
    """(revestimento, acidental) em kN/m² em planta: as cargas permanentes e as outras lançadas na escada. Com `inclinada`
    (D-1676) elas valem na área inclinada dos lances, e o total, como no edifício, se espalha na área em planta."""
    k = es.area_inclinada(r) / es.area_projetada(r) if inclinada else 1.0
    g = k * sum(float(c.valor) for c in r.cargas or () if c.natureza == "Permanente")
    return g, k * sum(float(c.valor) for c in r.cargas or ()) - g


@lru_cache(maxsize=256)
def _unitarias(dados: tuple) -> dict[str, dict[str, tuple]]:
    """{caso: {ponta: (força, momento) nos eixos da escada, por kN de carga}}; a ação no apoio é a reação trocada."""
    e = an.EscadaEspecial(*dados)
    _malha, casos = an.analisar(e, tamanho=an.tamanho_da_malha(e, TAMANHO))
    return {caso: {PONTAS[nome]: (tuple(-float(v) / c.carga for v in f), tuple(-float(v) / c.carga for v in m))
                   for nome, (f, m) in c.reacoes.items()} for caso, c in casos.items()}


def reacoes(r) -> dict[str, dict[str, Reacao]]:
    """{«PP» | «carga»: {ponta: Reacao}} da escada `r`: o peso próprio e a carga por área em planta."""
    por_caso = _unitarias(astuple(do_modelo(r)))
    return {nome: {ponta: Reacao(eg.vetor_para_planta(r, f), eg.momento_para_planta(r, m))
                   for ponta, (f, m) in por_caso[caso].items()} for nome, caso in (("PP", "G"), ("carga", "Q"))}


def reacao_do_caso(unitarias: dict, caso: str, ponta: str) -> Reacao | None:
    return unitarias["PP" if caso == "PP" else "carga"].get(ponta)


@lru_cache(maxsize=64)
def _por_trecho(dados: tuple) -> dict[str, dict[str, tuple]]:
    """{ponta: {trecho: (força, momento) nos eixos da escada, por kN de carga em planta nele}} dos lances e do patamar solto."""
    e = an.EscadaEspecial(*dados)
    m = an.gerar_malha(e, an.tamanho_da_malha(e, TAMANHO))
    _m, casos = an.analisar(e, m, casos=tuple(an.partes_da_acidental(e, m)))
    return {ponta: {caso.removeprefix("Q "): tuple(tuple(-float(v) / c.carga for v in x) for x in c.reacoes[ponta])
                    for caso, c in casos.items()} for ponta in ("pe", "topo")}


def reacoes_do_conjunto(c) -> dict[str, Reacao]:
    """{trecho: Reacao} na ponta do `NoConjunto` (D-3006), por kN de carga vertical no trecho. O peso próprio de cada peça é uniforme em
    planta, como a carga por área: um caso por peça serve aos dois. No giro para a direita o motor é espelhado em y, e o momento, que é
    um pseudovetor, troca o sinal de x e de z."""
    (ux, uy), s = c.sentido, -1.0 if c.direita else 1.0
    saida = {}
    for trecho, (f, m) in _por_trecho(astuple(c.escada))[c.ponta].items():
        fy, mx = s * f[1], s * m[0]
        saida[trecho] = Reacao((ux * f[0] - uy * fy, uy * f[0] + ux * fy, f[2]), (ux * mx - uy * m[1], uy * mx + ux * m[1], s * m[2]))
    return saida
