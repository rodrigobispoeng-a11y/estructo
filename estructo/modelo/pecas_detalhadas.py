"""Peças de aço já detalhadas (MET.22d, pedido do Eng. Rodrigo de 25/12/2026): a geometria exata de cada peça de uma estrutura metálica, com
as chapas, os furos, os parafusos, os chumbadores e os blocos, lida de um modelo de fabricação. Sem Qt.

O pilar e a viga continuam sendo os do modelo; aqui fica o que a fábrica solda neles e onde cada conjunto está. As peças iguais têm uma
geometria só, nos eixos dela, e um lugar no edifício para cada uma. Tudo em mm, menos o que diz outra coisa.
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

PERFIL, CHAPA, CHUMBADOR, PORCA, CONCRETO, GROUT = "Perfil", "Chapa", "Chumbador", "Porca", "Concreto", "Grout"
TIPOS = (PERFIL, CHAPA, CHUMBADOR, PORCA, CONCRETO, GROUT)
DE_ACO = (PERFIL, CHAPA, CHUMBADOR, PORCA)
PILAR, VIGA, ESCADA, AVULSA = "Pilar", "Viga", "Escada", "Avulsa"
ELEMENTOS = (PILAR, VIGA, ESCADA, AVULSA)
BARRA = "barra"                                       # o começo da assinatura da barra de aço

Ponto3 = tuple[float, float, float]


class DetalheInvalido(ValueError):
    pass


@dataclass
class ParteDetalhada:
    """Um corpo da peça: o contorno de cada face, nos eixos da peça. O furo redondo sai das faces e entra em `furos`; o
    vazio de outra forma (a boca do tubo, o furo oblongo) fica nas faces, com o contorno dele em `vazios`."""
    tipo: str = CHAPA
    nome: str = ""                                    # o perfil do catálogo, ou as medidas da chapa
    marca: str = ""
    aco: str = ""
    faces: list = field(default_factory=list)         # [[(s, u, v), ...], ...]
    furos: list = field(default_factory=list)         # [(s, u, v, direção s, u, v, ø, e a distância de cada face furada ao ponto), ...]
    eixo: list = field(default_factory=list)          # do chumbador: os pontos do eixo da barra
    espessura: float = 0.0                            # da chapa, ou o ø do chumbador
    vazios: list = field(default_factory=list)        # [(índice da face, [(s, u, v), ...]), ...]
    rasgos: list = field(default_factory=list)        # do tubo, fora das faces: [(A, B, normal da chapa, largura)], um por parede (MET.22b10)


@dataclass
class LugarDaPeca:
    """Onde uma das peças iguais está: a origem (mm) e as direções de s e u no edifício, e o elemento do modelo que ela é."""
    origem: Ponto3 = (0.0, 0.0, 0.0)
    es: Ponto3 = (1.0, 0.0, 0.0)
    eu: Ponto3 = (0.0, 1.0, 0.0)
    elemento_id: str = ""
    outros: tuple = ()                                # AS.2i: as outras barras da mesma peça, na curva que virou uma por trecho

    @property
    def elementos(self) -> tuple[str, ...]:
        """Os ids do que a peça é no modelo; vazio na que não é nada dele."""
        return (self.elemento_id, *self.outros) if self.elemento_id else ()

    @property
    def R(self):
        """Os eixos s, u e v nas colunas."""
        import numpy as np
        return np.column_stack([self.es, self.eu, self.ev])

    @property
    def ev(self) -> Ponto3:
        a, b = self.es, self.eu
        return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


@dataclass
class PecaDetalhada:
    marca: str = ""
    elemento: str = VIGA
    partes: list[ParteDetalhada] = field(default_factory=list)            # a primeira é o perfil principal
    lugares: list[LugarDaPeca] = field(default_factory=list)
    # AS.2w: [(índice da parte soldada, da que a segura, perna em mm, 1 ou 2 lados, quantos cordões iguais, comprimento de cada um em mm, se é filete)]
    soldas: list = field(default_factory=list)
    nome: str = ""                                    # AS.2w: o que o arquivo diz que a peça é («Terça»), para as listas


@dataclass
class ParafusoDetalhado:
    """Parafusos do mesmo diâmetro e comprimento: a face de baixo da cabeça e a direção da ponta de cada um, no edifício."""
    diametro: str = '3/4"'
    comprimento: str = '2"'
    classe: str = "ASTM A325"
    lugares: list = field(default_factory=list)       # [(x, y, z, dx, dy, dz, lx, ly, lz), ...]: l é o lado de `faces`, quando há
    faces: list = field(default_factory=list)         # o corpo, em mm: z da face de baixo da cabeça para a ponta e x ao longo de l
    escareado: tuple = ()                             # AS.7b: (ø da cabeça na face, altura do cone), em mm, da cabeça embutida na chapa
    era: str = ""                                     # AS.2w: o comprimento que o arquivo traz, no que passava demais da porca e foi corrigido


@dataclass
class DetalhamentoMetalico:
    nome: str = "Estrutura metálica"
    prefixo: str = ""                                 # o que as marcas têm em comum e a prancha põe só na legenda
    pecas: list[PecaDetalhada] = field(default_factory=list)
    parafusos: list[ParafusoDetalhado] = field(default_factory=list)
    assinaturas: dict[str, str] = field(default_factory=dict)             # id do elemento → como ele estava no modelo ao detalhar
    aposentadas: list[str] = field(default_factory=list)                  # AS.2d: marcas de revisões anteriores do arquivo, que não se dão a outra peça
    subiu: float = 0.0                                  # m: a cota do zero do arquivo no edifício (AS.2d)
    # AS.2p: id da barra → [(tipo, valor, início, fim)] do peso das chapas que a leitura do arquivo pôs nela; None: lido antes de ela pôr
    peso_das_chapas: dict[str, list] | None = None
    peso_do_usuario: list[str] = field(default_factory=list)              # as barras em que ele foi mudado no programa: a revisão do arquivo não mexe
    leitura_do_peso: int = 0                           # AS.2t e AS.2u: a regra com que ele foi lido (`peso_das_chapas.DE_UM_PERFIL` e `SOLTA_DIVIDIDA`)
    revisao: int = 0
    codigos: dict[str, dict[str, str]] = field(default_factory=dict)      # AS.2w: marca do arquivo → código pela função (`aco.marcas_por_funcao`)
    id: str = field(default_factory=_novo_id)


def construir_detalhamento(dados: dict, construir) -> DetalhamentoMetalico:
    dados = dict(dados)
    dados["pecas"] = [construir(PecaDetalhada, {**p, "partes": [construir(ParteDetalhada, x, "peca") for x in p.get("partes", ())],
                                                "lugares": [construir(LugarDaPeca, {k: tuple(v) if isinstance(v, list) else v for k, v in x.items()}, "peca")
                                                            for x in p.get("lugares", ())]}, "peca") for p in dados.get("pecas", ())]
    dados["parafusos"] = [construir(ParafusoDetalhado, p, "parafuso") for p in dados.get("parafusos", ())]
    dados = {c: v for c, v in dados.items() if c != "sentido_das_barras"}          # gravado só pela AS.2p; o sentido sai das assinaturas (AS.2q)
    return construir(DetalhamentoMetalico, dados, "detalhamento")


def validar_detalhamentos(lista) -> list[str]:
    saida = []
    for d in lista:
        for p in d.pecas:
            nome = f"{d.nome}, peça {p.marca or '(sem marca)'}"
            if p.elemento not in ELEMENTOS:
                saida.append(f"{nome}: tipo de elemento desconhecido ({p.elemento}).")
            if not p.partes or any(x.tipo not in TIPOS for x in p.partes):
                saida.append(f"{nome}: sem partes ou com parte de tipo desconhecido.")
            if any(not _unitario(v) for x in p.lugares for v in (x.es, x.eu)) or \
                    any(abs(sum(a * b for a, b in zip(x.es, x.eu))) > 1e-3 for x in p.lugares):
                saida.append(f"{nome}: lugar com eixos inválidos.")
    return saida


def _unitario(v) -> bool:
    return len(v) == 3 and all(isinstance(c, (int, float)) and math.isfinite(c) for c in v) and abs(math.hypot(*v) - 1.0) < 1e-3


# --- o detalhe vale enquanto o elemento é o mesmo -----------------------------------------------------------------------
def assinatura(edificio, elemento) -> str:
    """O que muda a peça: o perfil e o lugar. Mudou no modelo, o detalhe daquele elemento deixa de valer."""
    if hasattr(elemento, "inicio"):                      # AS.2i: a barra de aço, que é do edifício
        from estructo.modelo.barras_metalicas import posicao_de
        dados = (BARRA, elemento.perfil, *(tuple(round(c, 3) + 0.0 for c in p) for p in (elemento.inicio, elemento.fim)), round(elemento.angulo, 4) + 0.0,
                 tuple(round(c, 3) + 0.0 if isinstance(c, float) else c for c in posicao_de(elemento)))
    elif hasattr(elemento, "lances"):
        cotas = {p.id: round(p.cota, 3) for p in edificio.pavimentos}
        dados = (round(elemento.x, 3), round(elemento.y, 3), round(elemento.angulo, 4), elemento.insercao, cotas.get(elemento.nasce_pavimento_id),
                 [(cotas.get(x.pavimento_id), x.perfil) for x in elemento.lances])
    else:
        cota = next((p.cota for p in edificio.pavimentos if any(v.id == elemento.id for v in p.vigas)), 0.0)
        dados = (elemento.perfil, [tuple(round(c, 3) for c in p) for p in elemento.pontos], round(cota - elemento.dfs, 3), elemento.alinhamento)
        if elemento.dfs_fim is not None:                 # só na inclinada: a assinatura guardada das horizontais é a de sempre
            dados = (*dados, round(cota - elemento.dfs_fim, 3))
    return repr(dados)


def elementos(edificio) -> dict:
    """{id: elemento} do que pode ser uma peça detalhada: os pilares, as vigas e as barras."""
    return {x.id: x for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas), *edificio.barras_metalicas)}


def transladar(d: DetalhamentoMetalico, dx: float, dy: float) -> None:
    """O detalhamento inteiro anda (dx; dy), em m. As assinaturas quem refaz é `reassinar`."""
    for p in d.pecas:
        for x in p.lugares:
            x.origem = (x.origem[0] + 1000 * dx, x.origem[1] + 1000 * dy, x.origem[2])
    for q in d.parafusos:
        q.lugares = [(x[0] + 1000 * dx, x[1] + 1000 * dy, *x[2:]) for x in q.lugares]


def girar(d: DetalhamentoMetalico, centro, angulo: float) -> None:
    """O detalhamento inteiro gira de `angulo` (rad) em volta do centro (m), em planta."""
    c, s, cx, cy = math.cos(angulo), math.sin(angulo), 1000 * centro[0], 1000 * centro[1]

    def dire(v):
        return c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]

    def ponto(p):
        x, y, z = dire((p[0] - cx, p[1] - cy, p[2]))
        return x + cx, y + cy, z
    for p in d.pecas:
        for x in p.lugares:
            x.origem, x.es, x.eu = ponto(x.origem), dire(x.es), dire(x.eu)
    for q in d.parafusos:
        q.lugares = [(*ponto(x[:3]), *(v for k in range(3, len(x), 3) for v in dire(x[k:k + 3]))) for x in q.lugares]


def reassinar(edificio, antes: DetalhamentoMetalico, depois: DetalhamentoMetalico, novos: dict, levar) -> None:
    """Os elementos andaram junto com o detalhe (`novos`: {id: elemento já no lugar novo}): o que valia continua valendo. A do elemento mudado ou apagado
    no programa anda com o edifício (`levar`: função que move um elemento), para a revisão do arquivo ainda ver que só o programa mudou (AS.2r)."""
    fora = vencidos(edificio, antes)
    aqui = elementos(edificio)
    depois.assinaturas = {i: assinatura(edificio, novos[i]) if i in novos and i not in fora else _levada(a, levar, aqui.get(i)) for i, a in antes.assinaturas.items()}


def _levada(texto: str, levar, atual=None) -> str:
    """A assinatura do elemento como ele era, no lugar novo. O que a barra `atual` ainda tem igual vai sem o arredondamento da assinatura: a barra
    0,3 mm fora de prumo viraria de prumo, e o giro dela no edifício é outro."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import elementos as el
    x = ast.literal_eval(texto)
    if x[0] == BARRA:
        campos = dict(zip(bm.POSICAO, x[5])) if len(x[5]) >= len(bm.POSICAO) else {}
        campos |= dict(zip(bm.CURVA, x[5][len(campos):]))
        inicio, fim, angulo = x[2:5]
        if hasattr(atual, "inicio"):
            if all(round(c, 3) == v for y, z in ((atual.inicio, inicio), (atual.fim, fim)) for c, v in zip(y[:2], z)):     # as duas pontas ou nenhuma: o prumo é delas
                inicio, fim = (*atual.inicio[:2], inicio[2]), (*atual.fim[:2], fim[2])
            if round(atual.angulo, 4) == angulo:
                angulo = atual.angulo
        b = bm.BarraMetalica(perfil=x[1], inicio=inicio, fim=fim, angulo=angulo, **campos)
        levar(b)
        return assinatura(None, b)
    if isinstance(x[0], str):
        v = el.Viga(pontos=list(x[1]))
        levar(v)
        return repr((x[0], [tuple(round(c, 3) for c in p) for p in v.pontos], *x[2:]))
    p = el.Pilar(x=x[0], y=x[1], angulo=x[2])
    levar(p)
    return repr((round(p.x, 3), round(p.y, 3), round(p.angulo, 4), *x[3:]))


def vencidos(edificio, detalhamento) -> set[str]:
    """Ids dos elementos que mudaram ou saíram do modelo depois do detalhe."""
    atuais = elementos(edificio)
    return {i for i, a in detalhamento.assinaturas.items() if i not in atuais or assinatura(edificio, atuais[i]) != a}
