"""Comandos de domínio transacionais com diferença, desfazer e refazer (H.2). Sem Qt.

PLANEJAMENTO 8.4: comandos transacionais com validação e rollback; o `QUndoStack` é mecanismo da
borda e não substitui o domínio. Cada comando é um planejador: lê o edifício e devolve uma
`Diferenca` (criados, alterados com antes e depois, apagados), sem mexer em nada. Quem aplica é o
`Historico`, sempre pelo mesmo caminho genérico:

1. aplica a diferença;
2. valida o projeto; se surgiu erro que não existia antes, aplica a inversa (rollback) e recusa;
3. confirmado, empilha a diferença para desfazer e avança a revisão do projeto.

Desfazer aplica a inversa; refazer aplica de novo. Objetos criados ou apagados voltam como o
mesmo objeto (a interface que guarda a referência continua válida); alterados são atualizados
campo a campo no próprio objeto.
"""
from __future__ import annotations

import copy
import functools
import math
import time
from collections import Counter
from operator import attrgetter
from dataclasses import dataclass, field, fields, is_dataclass
from dataclasses import replace as dataclasses_replace
from typing import Any, Callable, Iterable

from estructo.modelo import elementos as el
from estructo.modelo import em_planta
from estructo.geometria import poligonos as pg
from estructo.modelo.volumetria import ObjetoVolumetria
from estructo.modelo.muros import Muro
from estructo.modelo.cortinas import CortinaEstacas
from estructo.modelo.sondagens import Sondagem
from estructo.modelo.piscinas import Parede, Piscina
from estructo.modelo import protensao_lajes as pl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cjm
from estructo.modelo import encosto_longarinas as el_enc
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoMetalico
from estructo.modelo import cargas_3d as c3
from estructo.modelo import flambagem
from estructo.modelo import nos_metalicos as nm
from estructo.modelo.vistas_desenho import VistaDesenho
from estructo.modelo.vistas_desenho import transformar as transformar_vista
from estructo.modelo.vistas_trabalho import VistaTrabalho
from estructo.modelo import consolos as cs
from estructo.modelo import pecas_detalhadas as pcd

# local de um elemento: (lista, pavimento_id); pilares ficam no edifício (pavimento_id = "")
# Tipo nos comandos = nome da classe ("FechamentoBordo"); no arquivo e na Figura da planta o bordo é "Bordo".
LISTAS = {"Pilar": "pilares", "Viga": "vigas", "Laje": "lajes", "Abertura": "aberturas", "FechamentoBordo": "bordos",
          "DesenhoPlanta": "desenhos",   # J.3h: textos e símbolos da planta
          "Eixo": "eixos",               # J.3i: eixos de locação (do edifício, como o pilar)
          "FuroViga": "furos_viga",      # J.3b: furos hospedados nas vigas
          "ObjetoVolumetria": "volumetria",   # N.1: sólidos de volumetria (sem caráter estrutural)
          "Escada": "escadas",           # K.9b: lances de escada
          "BlocoEstacas": "blocos",      # Q.2b: blocos sobre estacas
          "Sapata": "sapatas",           # P.6i1: sapatas
          "Tubulao": "tubuloes",         # SE.6b1: tubulões
          "VigaAlavanca": "vigas_alavanca",   # P.6i1: vigas alavanca das sapatas de divisa
          "Muro": "muros",               # P.6c1: muros de arrimo em L
          "CortinaEstacas": "cortinas",  # P.6h1: cortinas de estacas
          "BarraMetalica": "barras_metalicas",    # MET.20c: barras de aço em qualquer posição
          "NoMetalico": "nos_metalicos",          # MET.20g: nós com vínculo, carga ou ainda sem barra
          "CargaDePlano": "cargas_de_plano",      # MET.35: cargas por m² em planos da estrutura metálica
          "ConjuntoMetalico": "conjuntos_metalicos",   # MET.20d: macros de tesoura, terças, contraventamento e pilar treliçado
          "ChapaMetalica": "chapas_metalicas",       # MET.25: chapas, parafusos e as soldas que fazem os conjuntos de fábrica
          "ParafusosMetalicos": "parafusos_metalicos",
          "SoldaMetalica": "soldas_metalicas",
          "LigacaoMetalica": "ligacoes_metalicas",     # MET.28: macros de ligação
          "LigacaoDeProjeto": "ligacoes_projeto",      # MET.29: ligações dimensionadas, por grupo de nós
          "NumeracaoMetalica": "numeracao_metalica",   # AS.2: as marcas guardadas das peças de aço
          "OrganizacaoMetalica": "organizacao_metalica",      # AS.8: lote, fase e buscas salvas
          "DetalhamentoMetalico": "detalhamentos_metalicos",      # MET.22d: peças já detalhadas
          "CasoIgnorado": "casos_ignorados",      # AS.1: casos da conferência do modelo de aço aceitos pelo projetista
          "VistaTrabalho": "vistas_trabalho",     # MET.20c: planos criados para o lançamento
          "GrupoOrganizador": "grupos_3d",        # MET.22g: grupos com nome
          "VistaDesenho": "vistas_desenho",       # MET.22g: vistas criadas para a prancha
          "FamiliaConsolo": "familias_consolo",   # P.12e1c: medidas dos consolos do edifício
          "Consolo": "consolos",         # P.12e1c: consolos hospedados em pilares e vigas
          "Parede": "paredes",           # PS.3: paredes de concreto
          "Piscina": "piscinas",         # PS.3: piscinas (paredes + lajes de fundo)
          "Sondagem": "sondagens",       # P.17f: sondagens SPT
          "CargaPontual": "cargas_pontuais",   # D-461: cargas concentradas da planta
          "AlinhamentoAlvenaria": "alinhamentos_alvenaria",   # D-724: paredes indicadas nas flechas
          "CargaCobertura": "cargas_cobertura",   # D-464: retângulos de carga de cobertura
          "ImpactoPilar": "impactos_pilar",       # D-465: impacto de veículo no pilar
          "CargaReservatorio": "cargas_reservatorio",   # D-470: caixas d'água circulares
          "CargaEmpuxo": "cargas_empuxo",               # EMP.1 (D-2274): empuxo numa face, como o TQS
          "DocumentoDesenho": "documentos",   # P.7a (D-262): documentos do detalhamento no projeto
          "VistaFolha": "vistas_folha",       # P.7a: vistas dos documentos nas folhas
          "GrupoTitulosPlanta": "grupos_titulos",   # G.18: títulos replicados em todas as plantas
          "CotagemPlanta": "cotagens",              # G.17c: registro da cotagem automática por planta
          "PerfilCatalogado": "perfis_cabos",       # LP.3c2: catálogo de perfis de cabo das lajes protendidas
          "RegiaoProtensaoUniforme": "rpus",        # LP.1a: RPU das lajes protendidas (só no editor do pavimento)
          "RegiaoTransferenciaEsforcos": "rtes",    # LP.1a: RTE das lajes protendidas
          "CaboLaje": "cabos_laje",                 # LP.5: cabos em planta das lajes protendidas
          "LinhaCotagemCabos": "linhas_cotagem_cabos"}   # LP.6: linhas adicionais de cotagem dos cabos
DO_EDIFICIO = ("Pilar", "Eixo", "DocumentoDesenho", "VistaFolha", "GrupoTitulosPlanta", "CotagemPlanta",
               "PerfilCatalogado", "FamiliaConsolo", "BarraMetalica", "NoMetalico", "CargaDePlano", "ConjuntoMetalico",
               "ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica", "LigacaoMetalica", "LigacaoDeProjeto",
               "NumeracaoMetalica", "OrganizacaoMetalica", "DetalhamentoMetalico", "CasoIgnorado", "VistaTrabalho", "GrupoOrganizador", "VistaDesenho")   # tipos guardados no edifício, não no pavimento


class ComandoRecusado(ValueError):
    def __init__(self, mensagem: str, problemas: list | None = None) -> None:
        super().__init__(mensagem)
        self.problemas = problemas or []


@dataclass(frozen=True)
class Entrada:
    """Um elemento na diferença. Em criados e apagados, `objeto` é o próprio elemento e `indice`
    é a posição na lista; em alterados, `antes` e `depois` são cópias independentes."""
    id: str
    tipo: str
    pavimento_id: str
    indice: int = -1
    objeto: Any = field(default=None, compare=False, repr=False)
    antes: Any = field(default=None, compare=False, repr=False)
    depois: Any = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class Nivel:
    """O que a diferença muda de um pavimento; o que há nele muda pelas entradas."""
    id: str
    nome: str
    cota: float
    pe_direito: float
    tipo: str = "Tipo"
    repeticoes: int = 1


def niveis_de(edificio) -> tuple[Nivel, ...]:
    return tuple(Nivel(p.id, p.nome, p.cota, p.pe_direito, p.tipo, p.repeticoes) for p in edificio.pavimentos)


def _conferir_niveis(edificio, dif: "Diferenca") -> None:
    """O pavimento que a ação tira não pode ter peças que ela não conhece."""
    ficam, saem = {n.id for n in dif.niveis[1]}, {n.id for n in dif.niveis[0]}
    dela = {e.id for e in dif.apagados}
    for p in edificio.pavimentos:
        if p.id in saem - ficam and any(x.id not in dela for lista in _LISTAS_DA_PLANTA for x in getattr(p, lista)):
            raise ComandoRecusado(f"{p.nome} já tem outros elementos; apague-os primeiro")


def _por_niveis(edificio, dif: "Diferenca") -> None:
    """Leva as cotas e cria os pavimentos que chegam. A cota que mudou depois, em Dados do edifício, fica."""
    from estructo.modelo import Pavimento
    de, aqui = {n.id: n for n in dif.niveis[0]}, {p.id: p for p in edificio.pavimentos}
    for n in dif.niveis[1]:
        p = aqui.get(n.id)
        if p is None:
            aqui[n.id] = Pavimento(n.nome, n.cota, n.pe_direito, n.tipo, n.repeticoes, n.id)
        elif n.id in de and (p.cota, p.pe_direito) == (de[n.id].cota, de[n.id].pe_direito):
            p.cota, p.pe_direito = n.cota, n.pe_direito
        if p is not None and n.id in de:
            for campo in ("nome", "tipo"):               # o que o usuário trocou depois fica
                if getattr(p, campo) == getattr(de[n.id], campo):
                    setattr(p, campo, getattr(n, campo))
    ordem = {n.id for n in dif.niveis[1]}
    edificio.pavimentos[:] = [aqui[n.id] for n in dif.niveis[1]] + [p for p in edificio.pavimentos if p.id not in ordem]


@dataclass(frozen=True)
class Diferenca:
    descricao: str = ""
    edificio_id: str = ""
    criados: tuple[Entrada, ...] = ()
    alterados: tuple[Entrada, ...] = ()
    apagados: tuple[Entrada, ...] = ()
    # AS.2d: os pavimentos antes e depois, quando a mesma ação os muda (o IFC revisado); None = não mudam. Um Ctrl+Z desfaz os dois
    niveis: tuple[tuple[Nivel, ...], tuple[Nivel, ...]] | None = None
    avisos: tuple[str, ...] = ()              # AS.6j: o que quem deu o comando precisa saber e a tela mostra depois dele
    # T.7e: a origem das armaduras antes e depois (`aplicacoes.origem_armaduras`): {"elementos": {id: {campo: valor}},
    # "lajes": {id do pavimento: armadura_lajes_tqs}, "guardadas": Edificio.armaduras_guardadas}; None = não muda
    armaduras: tuple[dict, dict] | None = None

    @property
    def vazia(self) -> bool:
        return not (self.criados or self.alterados or self.apagados or self.niveis or self.armaduras)

    def ids(self) -> dict[str, list[str]]:
        return {"criados": [e.id for e in self.criados], "alterados": [e.id for e in self.alterados],
                "apagados": [e.id for e in self.apagados]}

    def campos_alterados(self, ident: str) -> list[str]:
        """Campos que mudaram num elemento alterado (para a invalidação do H.4b)."""
        entrada = next((e for e in self.alterados if e.id == ident), None)
        if entrada is None:
            return []
        return [f.name for f in fields(entrada.antes) if f.name != "revisao"     # contagem, não conteúdo (H.4)
                and getattr(entrada.antes, f.name) != getattr(entrada.depois, f.name)]

    @property
    def sem_mudanca(self) -> bool:
        """Só alterações em que nenhum campo muda (fora a `revisao`): o grip solto no mesmo ponto, mover de 0. Executar
        não muda nada e custaria validar e refazer as vistas (11/12/2026, modelador sem travar)."""
        if self.criados or self.apagados or self.niveis or self.armaduras or not self.alterados:
            return False
        return all(type(e.antes) is type(e.depois) and is_dataclass(e.antes) and all(
            getattr(e.antes, f.name) == getattr(e.depois, f.name) for f in fields(e.antes) if f.name != "revisao")
            for e in self.alterados)

    def inversa(self) -> "Diferenca":
        return Diferenca(f"Desfazer {self.descricao}".strip(), self.edificio_id, criados=self.apagados,
                         alterados=tuple(Entrada(e.id, e.tipo, e.pavimento_id, antes=e.depois, depois=e.antes)
                                         for e in self.alterados),
                         apagados=self.criados, niveis=self.niveis and self.niveis[::-1],
                         armaduras=self.armaduras and self.armaduras[::-1])


# --- localizar e aplicar -----------------------------------------------------------------------
def _lista(edificio, tipo: str, pavimento_id: str) -> list:
    if tipo in DO_EDIFICIO:
        return getattr(edificio, LISTAS[tipo])
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id or 'vazia'} não existe")
    return getattr(pav, LISTAS[tipo])


# IU.F106 (15/12/2026, metas de desempenho do modelador): o lugar onde cada id foi achado por último, conferido a cada
# uso (o item daquele lugar ainda tem o id). Os ids são únicos no edifício (uuid; conferido nas obras reais), então o
# lugar conferido é o mesmo que a busca inteira acharia; se não confere (índices mudaram), a busca inteira de sempre.
# Um apagar viga do OBRA-7 chamava ~45 buscas, cada uma passando pelos ~500 documentos antes das plantas (12 ms).
# {(id(edificio), ident): (edificio, tipo, índice do pavimento ou -1, índice na lista)}
_LUGARES: dict = {}
_MAXIMO_LUGARES = 100_000


def _no_lugar_guardado(edificio, ident: str):
    lugar = _LUGARES.get((id(edificio), ident))
    if lugar is None or lugar[0] is not edificio:
        return None
    _, tipo, k, i = lugar
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos, id_do_item
    if k < 0:
        lista = getattr(edificio, LISTAS[tipo])
        if i >= len(lista):
            return None
        if isinstance(lista, ListaDocumentos):          # sem montar: o item cru daquele lugar
            if id_do_item(list.__getitem__(lista, i)) != ident:
                return None
            return tipo, "", i, lista[i]
        x = lista[i]
        return (tipo, "", i, x) if x.id == ident else None
    pavimentos = edificio.pavimentos
    if k >= len(pavimentos):
        return None
    pav = pavimentos[k]
    lista = getattr(pav, LISTAS[tipo])
    if i >= len(lista):
        return None
    x = lista[i]
    return (tipo, pav.id, i, x) if x.id == ident else None


def _guardar_lugar(edificio, ident: str, tipo: str, k: int, i: int) -> None:
    if len(_LUGARES) >= _MAXIMO_LUGARES:
        _LUGARES.clear()
    _LUGARES[(id(edificio), ident)] = (edificio, tipo, k, i)


def localizar(edificio, ident: str) -> tuple[str, str, int, Any]:
    """(tipo, pavimento_id, índice, objeto) do elemento com o ID dado."""
    achado = _no_lugar_guardado(edificio, ident)
    if achado is not None:
        return achado
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos, id_do_item, itens_crus
    for tipo in DO_EDIFICIO:
        lista = getattr(edificio, LISTAS[tipo])
        if isinstance(lista, ListaDocumentos):          # M10 (D-1950): procura pelo id sem montar os documentos
            for i, x in enumerate(itens_crus(lista)):
                if id_do_item(x) == ident:
                    _guardar_lugar(edificio, ident, tipo, -1, i)
                    return tipo, "", i, lista[i]
            continue
        for i, x in enumerate(lista):
            if x.id == ident:
                _guardar_lugar(edificio, ident, tipo, -1, i)
                return tipo, "", i, x
    for k, pav in enumerate(edificio.pavimentos):
        for tipo, nome in LISTAS.items():
            if tipo in DO_EDIFICIO:
                continue
            for i, x in enumerate(getattr(pav, nome)):
                if x.id == ident:
                    _guardar_lugar(edificio, ident, tipo, k, i)
                    return tipo, pav.id, i, x
    raise ComandoRecusado(f"elemento {ident} não existe")


def _copiar_campos(destino: Any, origem: Any) -> None:
    copia = el.copia_do_campo            # IU.F149: os dados do TQS pelo pickle
    for nome in _nomes_dos_campos(type(origem)):
        setattr(destino, nome, copia(nome, getattr(origem, nome)))


@functools.cache
def _nomes_dos_campos(classe: type) -> tuple[str, ...]:
    """MT.2i: os nomes de `fields`, que monta a lista a cada pedido."""
    return tuple(f.name for f in fields(classe))


def _por_armaduras(edificio, estado: dict) -> None:
    """T.7e: põe no edifício a armadura importada dos elementos e das lajes e a que fica guardada."""
    for ident, campos in estado["elementos"].items():
        obj = localizar(edificio, ident)[3]
        for nome, valor in campos.items():
            setattr(obj, nome, el.copia_do_campo(nome, valor))
    lajes = estado["lajes"]
    for pav in edificio.pavimentos:
        if pav.id in lajes:
            pav.armadura_lajes_tqs = el.copia_do_campo("armadura_tqs", lajes[pav.id])
    edificio.armaduras_guardadas = dict(estado["guardadas"])


def aplicar(edificio, dif: Diferenca) -> None:
    """Aplica a diferença: apaga (do maior índice para o menor), altera e cria (do menor para o
    maior), para que os índices guardados valham na ida e na volta."""
    from estructo.desenho.folha import esquecer
    # E1 (11/12/2026): o que uma `folha.memoria()` aberta guardou não vale mais (GD.8: o que só depende dos elementos
    # e documentos continua valendo numa diferença só de vistas)
    esquecer({e.tipo for e in (*dif.apagados, *dif.alterados, *dif.criados)})
    if dif.niveis:
        _conferir_niveis(edificio, dif)
        _por_niveis(edificio, dif)
    if dif.armaduras:
        _por_armaduras(edificio, dif.armaduras[1])
    for e in sorted(dif.apagados, key=lambda x: (x.tipo, x.pavimento_id, x.indice), reverse=True):
        lista = _lista(edificio, e.tipo, e.pavimento_id)
        k = next(k for k, x in enumerate(lista) if x.id == e.id)
        del lista[k]
    for e in dif.alterados:
        _copiar_campos(localizar(edificio, e.id)[3], e.depois)
    for e in sorted(dif.criados, key=lambda x: (x.tipo, x.pavimento_id, x.indice)):
        lista = _lista(edificio, e.tipo, e.pavimento_id)
        lista.insert(e.indice if 0 <= e.indice <= len(lista) else len(lista), e.objeto)
    if dif.niveis:
        from estructo.modelo.niveis import sincronizar_niveis
        saem = {n.id for n in dif.niveis[0]} - {n.id for n in dif.niveis[1]}
        edificio.pavimentos[:] = [p for p in edificio.pavimentos if p.id not in saem]
        novas = {n.id: n.cota for n in dif.niveis[1]}
        for embaixo, p in zip(edificio.pavimentos, edificio.pavimentos[1:]):       # a cota que o usuário mudou depois ficou: o pé-direito vai com ela
            if novas.get(p.id) != p.cota or novas.get(embaixo.id) != embaixo.cota:
                p.pe_direito = round(p.cota - embaixo.cota, 3)
        sincronizar_niveis(edificio)                   # muros e escadas acompanham a cota do pavimento
    # P.6c7d e K.10a: o vínculo de nível é vivo; o que volta pelo desfazer (ou chega pelo refazer) é recalculado com as
    # cotas atuais dos pavimentos, que podem ter mudado depois da ação (Dados do edifício, fora deste histórico)
    from estructo.modelo.niveis import NIVEIS_DO_TIPO, sincronizar_elemento
    from estructo.modelo import pilar_inclinado
    for e in (*dif.alterados, *dif.criados):
        if e.tipo in NIVEIS_DO_TIPO:
            sincronizar_elemento(edificio, localizar(edificio, e.id)[3], e.pavimento_id)
        if e.tipo == "Pilar":                          # D-576: cortes do inclinado pelas pontas e níveis atuais
            pilar_inclinado.atualizar(edificio, localizar(edificio, e.id)[3])


def reverter(edificio, dif: Diferenca) -> None:
    aplicar(edificio, dif.inversa())


# --- planejadores ------------------------------------------------------------------------------
def criar(edificio, objeto: Any, pavimento_id: str = "") -> Diferenca:
    tipo = type(objeto).__name__
    if tipo not in LISTAS:
        raise ComandoRecusado(f"tipo de elemento desconhecido: {tipo}")
    if tipo in DO_EDIFICIO:
        pavimento_id = ""
    if tipo == "Pilar":
        el.sincronizar_lances(edificio, objeto)
    if tipo in ("Muro", "Escada", "CortinaEstacas") or tipo == "Laje" and objeto.rampa:    # P.6c7d e K.10: níveis
        _preparar_niveis_e_apoios(edificio, objeto, pavimento_id, [])                      # e apoios (P.6h1; VI.10e7)
    if tipo == "VistaFolha" and any(v.documento_id == objeto.documento_id for v in edificio.vistas_folha):
        # pedido do Eng. Rodrigo (04/12/2026 18h56 Cuiabá): o mesmo desenho duas vezes nas folhas duplicaria o detalhe
        raise ComandoRecusado(f"{objeto.nome or 'o desenho'} já está numa folha: o mesmo desenho não entra duas vezes")
    lista = _lista(edificio, tipo, pavimento_id)
    if tipo in ("CargaPontual", "CargaReservatorio"):   # D-466: só na projeção de pilar, viga ou laje (D-470)
        _conferir_posicao_da_carga(edificio, pavimento_id, objeto)
    return Diferenca(f"Criar {objeto.nome}", edificio.id, criados=(Entrada(objeto.id, tipo, pavimento_id, len(lista), objeto),))


def alterar(edificio, ident: str, **campos: Any) -> Diferenca:
    tipo, pav_id, _, obj = localizar(edificio, ident)
    conhecidos = {f.name for f in fields(obj)}
    estranhos = set(campos) - conhecidos
    proibidos = {"id", "revisao"} & set(campos)   # a revisão é do histórico (H.4), não do usuário
    if estranhos or proibidos:
        raise ComandoRecusado(f"campos que não se alteram: {sorted(estranhos | proibidos)}")
    depois = copy.deepcopy(obj)
    for nome, valor in campos.items():
        setattr(depois, nome, copy.deepcopy(valor))
    if tipo == "Viga" and depois.perfil:                # MET.20b: a seção da viga de aço é a do perfil
        if "perfil" not in campos and any(campos.get(k) not in (None, [], getattr(obj, k)) for k in ("b", "h", "secoes_trecho")):
            raise ComandoRecusado(f"{obj.nome}: a seção é a do perfil {depois.perfil}; troque o perfil")
        el.sincronizar_perfil(depois)
    if tipo == "BarraMetalica" and depois.semirrigidas and "semirrigidas" not in campos:      # MET.43: a ponta que passa a rótula perde a mola
        depois.semirrigidas = {k: m for k, m in depois.semirrigidas.items() if not getattr(depois, f"articulada_{k}")}
    if tipo == "Pilar" and depois.semirrigidas and "semirrigidas" not in campos and (
            depois.base_articulada_portico or depois.nasce_em != obj.nasce_em and depois.nasce_em in el.APOIOS_PILAR[1:3]):      # MET.43c: em viga ou laje não há placa de base
        depois.semirrigidas = {}
    if tipo == "BarraMetalica" and {"inicio", "fim"} & set(campos):       # MET.9i
        for ponta in (depois.inicio, depois.fim):
            if not (isinstance(ponta, (tuple, list)) and len(ponta) == 3
                    and all(isinstance(c, (int, float)) and math.isfinite(c) for c in ponta)):
                raise ComandoRecusado(f"{obj.nome}: a ponta da barra pede três números, x, y e z")
        if "transpasses" not in campos:
            depois.transpasses = bm.transpasses_na_nova_posicao(obj, depois.inicio, depois.fim)
    if tipo == "BarraMetalica" and "perfil" in campos and depois.funcao == obj.funcao == bm.REQUADRO and not {"inicio", "fim"} & set(campos):
        bm.manter_a_face_de_cima(depois, obj.perfil)    # AS.9s: a laje continua apoiada no requadro
    if tipo == "DesenhoPlanta" and "texto" in campos and "vinculo" not in campos:   # CD.4: palavras novas soltam a tag
        from estructo.desenho.tag_inteligente import vinculo_depois_de_editar
        depois.vinculo = vinculo_depois_de_editar(obj, depois.texto)
    if tipo == "DesenhoPlanta" and depois.tipo == "Nível" and depois.estilo != "planta" and len(depois.pontos) > 1:
        depois.pontos = depois.pontos[:1]               # nível em vista não tem chamada (pedido de 11/11/2026 09h16)
    if tipo == "Pilar" and {"nasce_pavimento_id", "morre_pavimento_id"} & set(campos):
        el.sincronizar_lances(edificio, depois)
    if tipo in ("CargaPontual", "CargaReservatorio") and "pontos" in campos:   # D-466, D-470
        _conferir_posicao_da_carga(edificio, pav_id, depois)
    if tipo in ("Muro", "Escada", "CortinaEstacas") or tipo == "Laje" and depois.rampa:    # P.6c7d, K.10 e VI.10e7
        _preparar_niveis_e_apoios(edificio, depois, pav_id, getattr(obj, "apoios", []))
    if tipo == "Laje" and campos.get("tipo") == "Maciça" and "nervura" not in campos and depois.nervura is not None:
        depois.nervura = None                           # pedido de 13/11/2026 14h45: maciça perde fôrma e blocos
    if tipo == "Laje" and "tipo" in campos and "nervura" not in campos and obj.tipo in el.LAJES_DE_PAINEIS and depois.tipo != obj.tipo:
        depois.nervura = None                           # PRE.8: a seção do painel só vale no tipo dela
    if tipo == "Sapata" and depois.vigas_rigidez:       # SE.3f2: a base que muda não pode deixar a viga de fora
        from estructo.modelo.sapatas import erro_das_vigas_de_rigidez
        erro = erro_das_vigas_de_rigidez(depois)
        if erro:
            raise ComandoRecusado(erro)
    alterados = [Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois)]
    if tipo == "FamiliaConsolo":                        # P.12e1c: as medidas mudam em todos os consolos dela
        alterados += [Entrada(c.id, "Consolo", pav.id, antes=copy.deepcopy(c), depois=copy.deepcopy(c))
                      for pav in edificio.pavimentos for c in pav.consolos if c.familia_id == ident]
    return Diferenca(f"Alterar {obj.nome}", edificio.id, alterados=tuple(alterados))


def _conferir_posicao_da_carga(edificio, pavimento_id: str, carga) -> None:
    """D-466 (pedido do Eng. Rodrigo, 22/11/2026): a carga pontual só se lança sobre pilar, viga ou laje; nunca sobre
    furo ou abertura, nem diretamente sobre sapata ou bloco. A cobertura é a exceção (D-464)."""
    from estructo.cargas.posicao import onde_cai
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not carga.pontos:
        return
    tipo, _id, motivo = onde_cai(edificio, pav, carga.pontos[0])
    if not tipo:
        raise ComandoRecusado(f"{carga.nome}: carga {motivo}")


def _preparar_niveis_e_apoios(edificio, obj: Any, pavimento_id: str, apoios_antes: list) -> None:
    """P.6c7d e K.10 (no objeto novo ou no `depois`, antes da diferença): os níveis em dicionário (MCP) viram
    `NivelVinculado` e os campos derivados saem sincronizados; na escada, os apoios em dicionário viram `ApoioEscada` e
    o apoio novo num elemento que não existe é recusado (o apoio antigo cujo elemento foi apagado fica, com aviso da
    validação, sem apagar em cascata)."""
    from estructo.modelo.niveis import NIVEIS_DO_TIPO, nivel_do_dicionario, sincronizar_elemento
    for campo, _derivado in NIVEIS_DO_TIPO[type(obj).__name__]:
        setattr(obj, campo, nivel_do_dicionario(getattr(obj, campo)))
    if isinstance(obj, el.Escada) and isinstance(obj.apoios, list):
        obj.apoios = [el.apoio_do_dicionario(a) for a in obj.apoios]
        antes = {getattr(a, "elemento_id", None) for a in apoios_antes or ()}
        for a in obj.apoios:
            ident = getattr(a, "elemento_id", None)
            if ident in antes:
                continue
            try:
                localizar(edificio, ident)
            except ComandoRecusado:
                raise ComandoRecusado(f"{obj.nome}: o elemento de apoio {ident or '(vazio)'} não existe") from None
    sincronizar_elemento(edificio, obj, pavimento_id)


# J.1k (PLA-38): copiar e aplicar propriedades entre elementos do mesmo tipo. Ficam de fora a identidade, a posição
# e a geometria em planta, as ligações e o desenho; do pilar vai a seção (b × h) das plantas em comum.
FORA_DA_COPIA = {
    "*": {"id", "nome", "revisao", "excecoes", "igualado", "deslocamento_titulo", "deslocamento_dimensao",
          "deslocamento_texto", "deslocamento_titulo_nascimento",
          "angulo_texto", "grupo_perfil"},              # MET.21h: o pincel não põe nem tira ninguém do grupo
    # ângulo e inserção (ponto fixo) também são posição em planta: copiá-los moveria ou giraria o destino (revisão M1)
    "Pilar": {"x", "y", "angulo", "insercao", "nasce_pavimento_id", "morre_pavimento_id", "lances", "cargas_3d", "semirrigidas"},
    "Viga": {"pontos", "apoios", "alinhamento", "excentricidade", "cargas_3d"},          # MET.35: a carga tem posição na peça
    "Laje": {"contorno", "furos", "estacas", "vigas_contorno", "ponto_titulo", "marcas_nivel",
             "cargas_lineares", "rampa", "rampa_apoiada", "nivel_inicio", "nivel_fim",
             "bordas_articuladas", "bordas_livres"},             # K.4d: a parede tem lugar na planta, não passa para outra laje
    "Escada": {"pontos", "apoios"},                    # K.10b: os apoios são do lugar da escada
    # Q.2b: posição e pilares são do lugar, não passam adiante; Q.5e: a edição da treliça cita os pilares deste bloco
    "BlocoEstacas": {"origem", "angulo", "pilares", "edicao_trelica", "sondagem"},
    "Sapata": {"origem", "angulo", "pilares", "sondagem"},         # P.6i1: como o bloco
    "Tubulao": {"origem", "angulo", "pilares", "sondagem"},
    "VigaAlavanca": {"sapata_divisa", "equilibrio"},
    "BarraMetalica": {"inicio", "fim", "transpasses", "cargas_3d", "semirrigidas"},      # MET.9i: o transpasse é do apoio
    "CargaDePlano": {"pontos", "reparticao"},
    "ChapaMetalica": {"origem", "u", "v", "contorno", "furos", "dobras", "bordas", "oblongos", "escareados", "biseis", "aberturas", "aba"},
    "ParafusosMetalicos": {"lugares", "direcao", "oblongos", "pecas", "distribuicao"},
    "SoldaMetalica": {"principal", "secundarias"},
    "LigacaoMetalica": {"pecas", "criadas", "cortes", "recortes", "desvios", "mestre", "rasgos", "bocas", "vazios", *lgm.DO_ESPELHO},
    "LigacaoDeProjeto": {"lugares"},
    "NoMetalico": {"ponto"},
    "Consolo": {"hospedeiro_id", "direcao", "afastamento", "posicao", "lado"},   # P.12e1c: o lugar é do hospedeiro
    "Muro": {"pontos", "lado_aterro"},                  # P.6c1: o lugar e o lado do aterro são da planta
    "CortinaEstacas": {"pontos", "lado_contido"},       # P.6h1: como o muro
    "Parede": {"pontos"},                               # PS.3: o lugar da parede é da planta
    "Piscina": {"paredes", "lajes", "escadas", "enchimentos", "aberturas", "barras_adotadas"},   # PS.3: os elementos são do lugar
    "Sondagem": {"x", "y", "nspt", "camadas", "nivel_agua", "seco", "fonte", "cota_boca"},   # P.17f: o furo é do lugar
}


def campos_copiaveis(tipo: str, objeto: Any) -> list[str]:
    fora = FORA_DA_COPIA["*"] | FORA_DA_COPIA.get(tipo, set())
    return [f.name for f in fields(objeto) if f.name not in fora]


def aplicar_propriedades(edificio, origem_id: str, destinos: Iterable[str]) -> Diferenca:
    """Leva as propriedades da origem aos destinos do mesmo tipo (pincel do Revit/AutoCAD), numa ação só."""
    tipo, _, _, origem = localizar(edificio, origem_id)
    campos = campos_copiaveis(tipo, origem)
    entradas = []
    for ident in destinos:
        if ident == origem_id:
            continue
        t, pav_id, _, obj = localizar(edificio, ident)
        if t != tipo:
            raise ComandoRecusado(f"propriedades de {tipo.lower()} só vão para {tipo.lower()} ({obj.nome} é {t.lower()})")
        depois = copy.deepcopy(obj)
        for nome in campos:
            setattr(depois, nome, copy.deepcopy(getattr(origem, nome)))
        if tipo == "Laje" and "cargas" in campos:     # D-468: a carga em região tem lugar na planta, não passa adiante
            depois.cargas = [c for c in depois.cargas if not getattr(c, "regiao", None)] + \
                [copy.deepcopy(c) for c in obj.cargas if getattr(c, "regiao", None)]
        if tipo == "Pilar":                    # seção das plantas que os dois têm
            secoes = {lc.pavimento_id: (lc.b, lc.h, lc.poligono, lc.abas, lc.perfil, lc.flambagem) for lc in origem.lances}
            for lc in depois.lances:
                if lc.pavimento_id in secoes:          # o polígono (relativo a x;y) vai junto (D-42); as abas do L/U também
                    lc.b, lc.h, pol, abas, lc.perfil, digitado = secoes[lc.pavimento_id]
                    lc.poligono = list(pol) if pol else None
                    lc.abas = list(abas) if abas else None
                    lc.flambagem = dict(digitado)
        if depois != obj:
            entradas.append(Entrada(ident, t, pav_id, antes=copy.deepcopy(obj), depois=depois))
    return Diferenca(f"Aplicar propriedades de {origem.nome}", edificio.id, alterados=tuple(entradas))


def fixar_canto_pilar(edificio, pilar_id: str, canto: str, pavimento_id: str) -> Diferenca:
    """Ponto fixo do pilar (PLA-42): o canto vira o ponto de inserção e x;y passam a ser a posição dele, com a seção
    da planta dada; o pilar não sai do lugar e, a partir daí, mudar a seção ou o ângulo mantém esse canto parado.
    "Centro" tira o ponto fixo (volta ao centro, também sem mover)."""
    from estructo.geometria.solidos import _CANTOS
    tipo, pav_id, _, pilar = localizar(edificio, pilar_id)
    if tipo != "Pilar" or canto not in _CANTOS:
        raise ComandoRecusado("ponto fixo é de um canto do pilar")
    lance = pilar.lance(pavimento_id) or (pilar.lances[0] if pilar.lances else None)
    if lance is None:
        raise ComandoRecusado(f"{pilar.nome} sem seção nesta planta")
    if any(lc.poligono for lc in pilar.lances):     # D-42: o polígono é relativo a x;y; mudar x;y moveria a seção
        raise ComandoRecusado(f"{pilar.nome} é poligonal: o ponto fixo vale só para a seção retangular")
    (f0x, f0y), (f1x, f1y) = _CANTOS[pilar.insercao], _CANTOS[canto]
    h = lance.b if pilar.forma == "Circular" else lance.h         # K.2e1: o circular é o quadrado b × b (D-81)
    u, v = (f1x - f0x) * lance.b, (f1y - f0y) * h                # do ponto atual ao novo, nos eixos locais
    c, s_ = math.cos(pilar.angulo), math.sin(pilar.angulo)
    depois = copy.deepcopy(pilar)
    depois.x, depois.y, depois.insercao = pilar.x + u * c - v * s_, pilar.y + u * s_ + v * c, canto
    return Diferenca(f"Ponto fixo de {pilar.nome}", edificio.id,
                     alterados=(Entrada(pilar_id, tipo, pav_id, antes=copy.deepcopy(pilar), depois=depois),))


ALTURA_TEXTO_MINIMA_MM = 0.1     # mm de papel: abaixo disso o texto some (o grip de escala recusa)


def _grip_do_texto(obj, depois, indice: int, ponto, referencia) -> None:
    """J.15m (pedido de 11/11/2026 02h13, conferido no EAG V22): grips do texto. 0 = inferior esquerdo, o ponto de
    inserção (move o texto); 1 = inferior direito, gira o texto em volta da inserção (ângulo da inserção ao ponto);
    2 = superior direito, escala: o fator é a projeção do ponto novo na diagonal da caixa, ((p − i)·(c − i)) / |c − i|²,
    com `referencia` = o canto c antes do arrasto (a caixa do texto depende da fonte, que só a tela mede)."""
    ix, iy = map(float, obj.pontos[0])
    px, py = ponto
    if indice == 0:
        depois.pontos[0] = (px, py)
    elif indice == 1:
        if math.hypot(px - ix, py - iy) <= pg.TOL:
            raise ComandoRecusado("o ponto coincide com a inserção do texto")
        depois.angulo = math.atan2(py - iy, px - ix)
    elif indice == 2:
        if referencia is None:
            raise ComandoRecusado("falta o canto do texto para a escala")
        cx, cy = map(float, referencia)
        d2 = (cx - ix) ** 2 + (cy - iy) ** 2
        if d2 <= pg.TOL ** 2:
            raise ComandoRecusado("texto sem tamanho")
        escalar_altura_texto(depois, ((px - ix) * (cx - ix) + (py - iy) * (cy - iy)) / d2)
    else:
        raise ComandoRecusado("vértice inexistente")


def _grip_do_texto_do_furo(furo, depois, indice: int, ponto, referencia) -> None:
    """Pedido de 11/11/2026 18h27: grips do texto do furo. `referencia` = o ponto automático do texto (a planta o
    calcula: depende da escala). 0 = a inserção (move: deslocamento = ponto − automático); 1 = o fim da primeira
    linha, que gira o texto em volta da inserção (ângulo da inserção ao ponto)."""
    if referencia is None:
        raise ComandoRecusado("falta o ponto automático do texto do furo")
    ax, ay = map(float, referencia)
    px, py = ponto
    if indice == 0:
        depois.deslocamento_texto = (px - ax, py - ay)
        return
    if indice != 1:
        raise ComandoRecusado("vértice inexistente")
    dx, dy = furo.deslocamento_texto or (0.0, 0.0)
    ix, iy = ax + dx, ay + dy
    if math.hypot(px - ix, py - iy) <= pg.TOL:
        raise ComandoRecusado("o ponto coincide com a inserção do texto")
    depois.angulo_texto = math.atan2(py - iy, px - ix)


def escalar_altura_texto(texto, fator: float) -> None:
    altura = texto.altura_texto * fator
    if fator <= 0 or altura < ALTURA_TEXTO_MINIMA_MM:
        raise ComandoRecusado(f"o texto ficaria com altura menor que {ALTURA_TEXTO_MINIMA_MM} mm")
    texto.altura_texto = altura


def multiplicar_texto(edificio, ident: str, fator: float) -> Diferenca:
    """J.15m: valor digitado com o grip de escala do texto: multiplica a altura (2 → 2x, 0,5 → metade)."""
    tipo, pav_id, _i, obj = localizar(edificio, ident)
    if tipo != "DesenhoPlanta" or obj.tipo != "Texto":
        raise ComandoRecusado("só o texto tem escala pelo grip")
    depois = copy.deepcopy(obj)
    escalar_altura_texto(depois, float(fator))
    return Diferenca(f"Escalar texto {fator:g}x", edificio.id,
                     alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois),))


def mover_vertice(edificio, ident: str, indice: int, ponto, pavimento_id: str = "", referencia=None) -> Diferenca:
    """Grip no vértice (pedido do Eng. Rodrigo, 09/11/2026 22h18). Viga: o vértice `indice` do eixo (as pontas
    arrastam a extremidade). Pilar: o vértice da seção na planta dada; o pilar passa a poligonal (forma "Poligonal")
    nos lances com a mesma seção da planta (como o escopo padrão do painel); x; y (ponto de inserção) não muda.
    Recusa vértice que deixe trecho de viga sem comprimento ou polígono inválido."""
    from estructo.geometria.solidos import contorno_do_pilar
    tipo, pav_id, _, obj = localizar(edificio, ident)
    px, py = float(ponto[0]), float(ponto[1])
    depois = copy.deepcopy(obj)
    if tipo == "Viga":
        if not 0 <= indice < len(obj.pontos):
            raise ComandoRecusado("vértice inexistente")
        depois.pontos[indice] = (px, py)
        if any(math.dist(a, b) <= pg.TOL for a, b in zip(depois.pontos, depois.pontos[1:])):
            raise ComandoRecusado("o vértice coincide com o vizinho: trecho sem comprimento")
    elif tipo == "Pilar":
        lance = obj.lance(pavimento_id) or (obj.lances[0] if obj.lances else None)
        if lance is None:
            raise ComandoRecusado(f"{obj.nome} sem seção nesta planta")
        cantos = list(contorno_do_pilar(obj, lance))
        if not 0 <= indice < len(cantos):
            raise ComandoRecusado("vértice inexistente")
        cantos[indice] = (px, py)
        if pg.problemas_poligono(cantos) or abs(pg.area_assinada(cantos)) <= pg.TOL:
            raise ComandoRecusado("a seção ficaria com lados cruzados ou sem área")
        novo = [(x - obj.x, y - obj.y) for x, y in cantos]
        igual = (lance.b, lance.h, lance.poligono, lance.abas)
        for lc in depois.lances:
            if (lc.b, lc.h, lc.poligono, lc.abas) == igual:
                lc.poligono = list(novo)
                lc.abas = None                         # L/U que vira poligonal deixa de ter abas
        depois.forma = "Poligonal"
    elif tipo == "DesenhoPlanta" and obj.tipo == "Hachura":
        # 22/11/2026 21h01: os vértices da hachura são grips; os do meio dos lados (índice n + k) inserem um vértice
        # novo depois do vértice k
        n = len(obj.pontos)
        if 0 <= indice < n:
            depois.pontos[indice] = (px, py)
        elif n <= indice < 2 * n:
            depois.pontos.insert(indice - n + 1, (px, py))
        else:
            raise ComandoRecusado("vértice inexistente")
        if pg.problemas_poligono(depois.pontos) or abs(pg.area_assinada(depois.pontos)) <= pg.TOL:
            raise ComandoRecusado("a hachura ficaria com lados cruzados ou sem área")
    elif tipo == "DesenhoPlanta" and obj.tipo.startswith("Cota "):
        _mover_ponto_da_cota(edificio, pav_id, obj, depois, indice, (px, py))
        from estructo.desenho.cotas import MEDIDOS_COTA
        if indice >= MEDIDOS_COTA.get(obj.tipo, 0):     # pedido de 18h25: a linha da cadeia travada anda junto
            ddx, ddy = px - obj.pontos[indice][0], py - obj.pontos[indice][1]
            extras = []
            for d in elos_da_cadeia_travada(edificio, pav_id, obj):
                if d.id != ident:
                    novo = copy.deepcopy(d)
                    _transladar_linha_da_cota(novo, ddx, ddy)
                    extras.append(Entrada(d.id, tipo, pav_id, antes=copy.deepcopy(d), depois=novo))
            if extras:
                return Diferenca(f"Mover a linha da cadeia de {obj.nome}", edificio.id,
                                 alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois),
                                            *extras))
    elif tipo == "DesenhoPlanta" and obj.tipo == "Texto":
        _grip_do_texto(obj, depois, indice, (px, py), referencia)
    elif tipo == "FuroViga":
        _grip_do_texto_do_furo(obj, depois, indice, (px, py), referencia)
    elif tipo == "DesenhoPlanta" and obj.tipo == "Nível" and obj.estilo == "planta":
        # pedido de 11/11/2026 09h16: grip 0 no símbolo; grip 1 no texto, que arrastado cria a linha de chamada (o
        # texto volta para junto do símbolo quando o grip é largado sobre ele)
        if indice == 0:
            depois.pontos[0] = (px, py)
            if len(obj.pontos) > 1 and math.dist(obj.pontos[1], (px, py)) <= pg.TOL:
                depois.pontos = [(px, py)]                  # símbolo largado no texto: sem chamada
        elif indice == 1:
            perto = math.dist(obj.pontos[0], (px, py)) <= pg.TOL
            depois.pontos = [tuple(obj.pontos[0])] if perto else [tuple(obj.pontos[0]), (px, py)]
        else:
            raise ComandoRecusado("vértice inexistente")
    elif tipo == "Eixo" or (tipo == "DesenhoPlanta" and obj.tipo in el.DESENHOS_COM_GRIP):
        # pedidos de 10/11/2026: os dois pontos da seta de inclinação (04h59) e as pontas do eixo de locação (05h11)
        # são grips
        if not 0 <= indice < len(obj.pontos):
            raise ComandoRecusado("vértice inexistente")
        if tipo == "Eixo":                              # pedido de 11/11/2026 09h04: o grip anda só na direção do eixo
            px, py = ponto_do_grip_do_eixo(obj, indice, (px, py))
        depois.pontos[indice] = (px, py)
        if math.dist(depois.pontos[0], depois.pontos[-1]) <= pg.TOL:
            raise ComandoRecusado("o desenho ou o eixo ficaria sem comprimento")
        if tipo == "Eixo" and obj.grupo:
            extras = _pontas_do_grupo_de_eixos(edificio, obj, indice, (px, py))
            if extras:
                return Diferenca(f"Mover a ponta dos eixos de {obj.nome}", edificio.id,
                                 alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois),
                                            *extras))
    else:
        raise ComandoRecusado("só pilar, viga, eixo, cota, texto, texto do furo, nível, seta, nuvem, chamada e tag têm "
                              "vértices para arrastar")
    return Diferenca(f"Mover vértice de {obj.nome or obj.tipo}", edificio.id,
                     alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois),))


def _pontas_do_grupo_de_eixos(edificio, eixo, indice: int, novo) -> list:
    """Pedido do Eng. Rodrigo (21/11/2026): os eixos da mesma malha (mesmo grupo) estão vinculados; arrastar a ponta
    de um desloca a ponta do mesmo lado dos demais pelo mesmo vetor. Eixo inserido sozinho (sem grupo) anda sozinho.
    "Mesmo lado" = a ponta cuja projeção na direção do eixo arrastado tem o mesmo sinal, a partir do meio do eixo."""
    (ax, ay), (bx, by) = eixo.pontos
    ux, uy = bx - ax, by - ay
    mx, my = (ax + bx) / 2, (ay + by) / 2
    ox, oy = eixo.pontos[indice]
    dx, dy = novo[0] - ox, novo[1] - oy
    lado = (ox - mx) * ux + (oy - my) * uy
    extras = []
    for outro in edificio.eixos:
        if outro.id == eixo.id or outro.grupo != eixo.grupo or len(outro.pontos) != 2:
            continue
        (cx, cy), (ex, ey) = outro.pontos
        meio = ((cx + ex) / 2, (cy + ey) / 2)
        k = max((0, 1), key=lambda i: ((outro.pontos[i][0] - meio[0]) * ux + (outro.pontos[i][1] - meio[1]) * uy)
                * (1 if lado >= 0 else -1))
        qx, qy = outro.pontos[k]
        alvo = ponto_do_grip_do_eixo(outro, k, (qx + dx, qy + dy))
        if math.dist(alvo, (qx, qy)) <= pg.TOL:
            continue
        depois = copy.deepcopy(outro)
        depois.pontos[k] = alvo
        if math.dist(depois.pontos[0], depois.pontos[1]) <= pg.TOL:
            raise ComandoRecusado(f"o eixo {outro.nome} ficaria sem comprimento")
        extras.append(Entrada(outro.id, "Eixo", "", antes=copy.deepcopy(outro), depois=depois))
    return extras


def ocultar_eixos(edificio, pavimento_id: str, ids: Iterable[str]) -> Diferenca:
    """Pedido do Eng. Rodrigo (21/11/2026): o eixo vale em todas as plantas; apagado numa planta, some só dela (o
    pavimento entra em `ocultos`); some de todas: sai do edifício. As cotas dos eixos dessa planta são refeitas com
    os eixos que ficam (mesmas espécies e mesmas linhas), para a cadeia e a acumulada se ajustarem."""
    from estructo.desenho import cotas_eixos as ce
    from estructo.desenho.cotas import PREFIXO_COTA
    ids = set(ids)
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado("planta inexistente")
    todos = {p.id for p in edificio.pavimentos}
    alterados, apagados, criados = [], [], []
    ficam = []
    for k, x in enumerate(edificio.eixos):
        if x.id not in ids:
            if el.eixo_visivel(x, pavimento_id):
                ficam.append(x)
            continue
        depois = copy.deepcopy(x)
        depois.ocultos = sorted(set(depois.ocultos) | {pavimento_id})
        if set(depois.ocultos) >= todos:
            apagados.append(Entrada(x.id, "Eixo", "", k, x))
        else:
            alterados.append(Entrada(x.id, "Eixo", "", antes=copy.deepcopy(x), depois=depois))
    if not alterados and not apagados:
        raise ComandoRecusado("nenhum eixo nesta planta")
    antigas = [d for d in pav.desenhos if ce.e_cota_de_eixo(d)]
    if antigas:
        cadeia, acumulada, niveis = ce.configuracao_das_cotas(antigas)
        apagados += [Entrada(d.id, "DesenhoPlanta", pav.id, pav.desenhos.index(d), d) for d in antigas]
        usados = {d.nome for d in pav.desenhos if d not in antigas}
        n, base, cadeias = 1, len(pav.desenhos) - len(antigas), {}
        for c in ce.cotas_dos_eixos(ficam, cadeia=cadeia, acumulada=acumulada, niveis=niveis):
            while f"{PREFIXO_COTA}{n}" in usados:
                n += 1
            usados.add(f"{PREFIXO_COTA}{n}")
            extra = {"modo_cota": "acumulada"} if c.acumulada else {"cadeia": cadeias.setdefault(c.orientacao,
                                                                                                 el._novo_id())}
            d = el.DesenhoPlanta("Cota linear", f"{PREFIXO_COTA}{n}", pontos=list(c.pontos), estilo="planta",
                                 orientacao=c.orientacao, ancoras=list(c.ancoras), **extra)
            criados.append(Entrada(d.id, "DesenhoPlanta", pav.id, base, d))
            base += 1
    return Diferenca(f"Apagar {len(ids)} eixo(s) da planta {pav.nome}", edificio.id, criados=tuple(criados),
                     alterados=tuple(alterados), apagados=tuple(apagados))


def ponto_do_grip_do_eixo(eixo, indice: int, ponto) -> tuple[float, float]:
    """Pedido de 11/11/2026 09h04: no eixo horizontal a ponta só anda em x; no vertical, só em y; o inclinado é livre."""
    ori = el.orientacao_do_eixo(eixo)
    x0, y0 = eixo.pontos[indice]
    if ori == "Horizontal":
        return (float(ponto[0]), float(y0))
    if ori == "Vertical":
        return (float(x0), float(ponto[1]))
    return (float(ponto[0]), float(ponto[1]))


def _transladar(obj: Any, dx: float, dy: float) -> None:
    if isinstance(obj, pcd.DetalhamentoMetalico):       # MET.22d
        pcd.transladar(obj, dx, dy)
    elif isinstance(obj, bm.BarraMetalica):             # MET.20c
        bm.transladar(obj, dx, dy)
    elif isinstance(obj, nm.NoMetalico):                # MET.20g
        nm.transladar(obj, dx, dy)
    elif isinstance(obj, c3.CargaDePlano):              # MET.35
        c3.transladar(obj, dx, dy)
    elif isinstance(obj, ConjuntoMetalico):             # MET.20d
        cjm.transladar(obj, dx, dy)
    elif isinstance(obj, lgm.LigacaoMetalica):          # MET.28
        lgm.transladar(obj, dx, dy)
    elif isinstance(obj, ps.NOVOS):                     # MET.25
        ps.transladar(obj, dx, dy)
    elif isinstance(obj, VistaTrabalho):
        obj.origem = (obj.origem[0] + dx, obj.origem[1] + dy, obj.origem[2])
    elif isinstance(obj, VistaDesenho):                 # MET.22g
        transformar_vista(obj, lambda q: (q[0] + dx, q[1] + dy), lambda q: q)
    if isinstance(obj, (el.Pilar, Sondagem)):
        obj.x, obj.y = obj.x + dx, obj.y + dy
    elif isinstance(obj, el.Viga):
        obj.pontos = [(x + dx, y + dy) for x, y in obj.pontos]
    elif isinstance(obj, el.Laje):
        em_planta.transformar_laje(obj, lambda q: (q[0] + dx, q[1] + dy))
    elif isinstance(obj, Piscina):
        em_planta.transformar_piscina(obj, lambda q: (q[0] + dx, q[1] + dy))
    elif isinstance(obj, el.Abertura):
        obj.contorno = [(x + dx, y + dy) for x, y in obj.contorno]
    elif isinstance(obj, (el.FechamentoBordo, el.DesenhoPlanta, el.Eixo, el.Escada, Muro, CortinaEstacas, el.CargaPontual,
                          el.CargaCobertura, el.CargaReservatorio, el.CargaEmpuxo, Parede, el.AlinhamentoAlvenaria,
                          pl.CaboLaje, pl.LinhaCotagemCabos)):
        # 07/12/2026: parede de piscina e alinhamento de alvenaria também andam (Mover, Copiar)
        obj.pontos = [(x + dx, y + dy) for x, y in obj.pontos]
    elif isinstance(obj, (ObjetoVolumetria, el.BlocoEstacas, el.Sapata, el.Tubulao)):   # N.3, Q.2b, P.6i1: só a origem anda
        obj.origem = (obj.origem[0] + dx, obj.origem[1] + dy)
    elif isinstance(obj, pl.RegiaoProtensaoUniforme):    # LP.1a: Copiar RPU do editor de lajes protendidas
        obj.pontos = [(x + dx, y + dy) for x, y in obj.pontos]
        obj.hiperestatico_calculado = False
    elif isinstance(obj, pl.RegiaoTransferenciaEsforcos):
        obj.contorno = [(x + dx, y + dy) for x, y in obj.contorno]


def lajes_presas(edificio, ids: Iterable[str]) -> list[str]:
    """Lajes da seleção cujo contorno vem de vigas ou fechamentos de bordo que não estão na seleção (pedido de
    10/11/2026 00h00): a laje não existe sem eles, então não se move, gira nem espelha sozinha."""
    from estructo.modelo.contorno_lajes import apoios_da_laje
    sel = set(ids)
    presas = []
    for ident in dict.fromkeys(ids):
        if "#cubeta:" in ident or "#justaposta:" in ident or "#carga:" in ident:   # P.14: anda dentro do dono
            continue
        tipo, pav_id, _, obj = localizar(edificio, ident)
        if tipo != "Laje":
            continue
        if obj.rampa:                                    # D-2918: a rampa é dona do contorno dela
            continue
        # 07/12/2026: a laje sem a lista (importada ou lançada sem ela) fica presa às vigas e bordos que a apoiam
        pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
        apoios = apoios_da_laje(obj, pav.vigas if pav else (), pav.bordos if pav else ())
        if apoios and not set(apoios) <= sel:
            presas.append(ident)
    return presas


def painel_vazio(edificio, pav_id: str, ponto, ignorar: Iterable[str] = ()):
    """Pedido do Eng. Rodrigo (07/12/2026 14h00 Cuiabá): o painel fechado pelos eixos das vigas e bordos da planta que
    contém `ponto`, sem laje (área em comum) nem título de laje sem contorno, fora as lajes de `ignorar`. Devolve
    (contorno, ids das vigas e bordos do painel) ou None."""
    from estructo.geometria.encontros import area_em_comum
    from estructo.modelo.contorno_lajes import _no_painel
    from estructo.planta import paineis
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return None
    ignorar = set(ignorar)
    from estructo.modelo.contorno_lajes import eixos_dos_paineis, secoes_dos_pilares
    eixos = eixos_dos_paineis(pav.vigas, pav.bordos, secoes_dos_pilares(edificio, pav_id))   # FA.1: apoio na face
    painel = next((q for q in paineis(eixos) if pg.ponto_no_poligono(tuple(ponto), list(q)) == pg.DENTRO), None)
    if painel is None:
        return None
    painel = [tuple(q) for q in painel]
    for lj in pav.lajes:
        if lj.id in ignorar:
            continue
        if len(lj.contorno) >= 3 and area_em_comum(painel, lj.contorno) > 1e-6:
            return None
        if lj.sem_contorno and lj.ponto_titulo is not None and \
                pg.ponto_no_poligono(tuple(lj.ponto_titulo), painel) != pg.FORA:
            return None
    ids = [x.id for x in (*pav.vigas, *pav.bordos) if _no_painel(x.pontos, painel)]
    return painel, ids


def _assentar_no_painel(edificio, pav_id: str, laje, ponto, ignorar: Iterable[str] = ()) -> bool:
    """A laje (já transformada, cópia ou a própria) toma o contorno do painel vazio em que o título cai: contorno e
    vigas do painel, título automático; furos, paredes e regiões de carga que não cabem no painel saem. False se o
    título não cai num painel vazio."""
    achado = painel_vazio(edificio, pav_id, ponto, ignorar)
    if achado is None:
        return False
    laje.contorno, laje.vigas_contorno = list(achado[0]), list(achado[1])
    laje.ponto_titulo, laje.deslocamento_titulo, laje.marcas_nivel = None, None, None
    laje.faixas_editadas = []                            # eram do contorno antigo
    laje.bordas_articuladas, laje.bordas_livres = [], []
    laje.furos = [f for f in laje.furos if pg.contido_estritamente(f, laje.contorno)]
    laje.cargas_lineares = [c for c in laje.cargas_lineares if len(c.pontos) < 2
                            or el._linha_sobre_a_laje(c.pontos, laje.contorno, laje.furos)]
    laje.cargas = [c for c in laje.cargas if not getattr(c, "regiao", None) or not el._problema_da_regiao(laje, c.regiao)]
    laje.estacas = [e for e in laje.estacas if pg.ponto_no_poligono((e.x, e.y), laje.contorno) == pg.DENTRO]
    return True


def mover_titulo_da_laje(edificio, ident: str, deslocamento) -> Diferenca:
    """Grip do título da laje (pedido do Eng. Rodrigo, 07/12/2026 14h00 Cuiabá): o título largado num painel vazio
    entre vigas e bordos leva a laje para ele (contorno das vigas do painel, título automático). Largado na própria
    laje ou fora de um painel vazio, só o deslocamento do título muda (como antes)."""
    tipo, pav_id, _, obj = localizar(edificio, ident)
    if tipo == "Laje" and deslocamento is not None and len(obj.contorno) >= 3 and not obj.rampa:       # D-2918
        c = pg.centroide(obj.contorno)
        ponto = (c[0] + float(deslocamento[0]), c[1] + float(deslocamento[1]))
        if pg.ponto_no_poligono(ponto, obj.contorno) == pg.FORA:
            novo = copy.deepcopy(obj)
            if _assentar_no_painel(edificio, pav_id, novo, ponto, ignorar=[ident]):
                return Diferenca(f"Levar {obj.nome} ao painel do título", edificio.id,
                                 alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=novo),))
    return alterar(edificio, ident, deslocamento_titulo=deslocamento)


def _titulo_da_laje(laje):
    from estructo.modelo.contorno_lajes import posicao_do_titulo
    return posicao_do_titulo(laje)


def _presas_no_painel(edificio, ids: list[str], transformar) -> dict[str, Any]:
    """As lajes presas da seleção cujo título, levado por `transformar`, cai num painel vazio (a própria laje não
    conta como ocupante): {id: laje assentada no painel novo}."""
    saida = {}
    for ident in lajes_presas(edificio, ids):
        _, pav_id, _, obj = localizar(edificio, ident)
        novo = copy.deepcopy(obj)
        ponto = transformar(_titulo_da_laje(obj))
        if len(obj.contorno) >= 3 and pg.ponto_no_poligono(tuple(ponto), obj.contorno) != pg.FORA:
            continue                                # o título ficou na própria laje: continua presa
        if _assentar_no_painel(edificio, pav_id, novo, ponto, ignorar=[ident]):
            saida[ident] = novo
    return saida


def _soltas(edificio, ids: Iterable[str], acao: str, assentadas: Iterable[str] = ()) -> list[str]:
    """A seleção sem as lajes presas ao contorno; se só restam elas, recusa com o motivo. `assentadas`: lajes presas
    que o comando leva a um painel vazio (contam como resto)."""
    ids = list(dict.fromkeys(ids))
    presas = set(lajes_presas(edificio, ids)) - set(assentadas)
    resto = [i for i in ids if i not in presas]
    if presas and not resto:
        nomes = ", ".join(localizar(edificio, i)[3].nome for i in ids if i in presas)
        raise ComandoRecusado(f"{nomes}: o contorno vem das vigas e dos bordos; para {acao} a laje, "
                              f"{acao} as vigas junto, ou leve o título a um painel vazio entre vigas")
    return resto


def elos_da_cadeia_travada(edificio, pav_id: str, cota) -> list:
    """Pedido de 11/11/2026 18h25: os elos da cota contínua (`cadeia`) quando o cadeado da cadeia está travado
    (algum elo amarrado a vértice); senão []. Inclui a própria cota."""
    from estructo.desenho.cotas import TIPOS_COTA
    if not isinstance(cota, el.DesenhoPlanta) or cota.tipo not in TIPOS_COTA or not cota.cadeia:
        return []
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    elos = [d for d in (pav.desenhos if pav else ()) if d.cadeia == cota.cadeia and d.tipo in TIPOS_COTA]
    return elos if any(any(d.ancoras) for d in elos) else []


# Pedido de 11/11/2026 19h20: no modo fôrmas (Ctrl+P), a edição de anotação é livre; só a modelagem fica restrita.
TIPOS_ANOTACAO = frozenset({"DesenhoPlanta", "Eixo",          # textos, cotas, linhas, símbolos, legendas; eixos de locação
                            "DocumentoDesenho", "VistaFolha",   # P.7c: documentos e folhas são documentação
                            "ConjuntoMetalico",                 # MET.20d: os parâmetros da macro; as barras são estrutura
                            "ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica", "LigacaoMetalica", "LigacaoDeProjeto",      # MET.25, 28 e 29: detalhe de fabricação, fora do cálculo
                            "NumeracaoMetalica", "OrganizacaoMetalica",         # AS.2 e AS.8
                            "CasoIgnorado",                     # AS.1: aceite da conferência, não é estrutura
                            "VistaTrabalho",                    # MET.20c: plano de lançamento, não é estrutura
                            "GrupoOrganizador", "VistaDesenho",         # MET.22g: grupos e vistas da prancha
                            "GrupoTitulosPlanta", "CotagemPlanta"})   # G.18 e G.17c: registros das anotações
CAMPOS_ANOTACAO = frozenset({"deslocamento_titulo", "deslocamento_dimensao", "titulo_invertido", "ponto_titulo",
                             "deslocamento_titulo_nascimento",        # 21/11/2026 23h37
                             "deslocamento_texto", "angulo_texto",    # títulos dos elementos e texto do furo
                             "marcas_nivel"})                         # marcas de nível da laje


def so_anotacao(diferenca: Diferenca) -> bool:
    """A diferença só mexe em anotação: cria, apaga ou altera desenhos e eixos, ou só a posição/ângulo dos títulos dos
    elementos estruturais (a geometria e as propriedades de cálculo não mudam)."""
    import dataclasses
    for e in (*diferenca.criados, *diferenca.apagados):
        if e.tipo not in TIPOS_ANOTACAO:
            return False
    for e in diferenca.alterados:
        if e.tipo in TIPOS_ANOTACAO:
            continue
        if not dataclasses.is_dataclass(e.antes):
            return False
        mudou = {f.name for f in dataclasses.fields(e.antes) if getattr(e.antes, f.name) != getattr(e.depois, f.name)}
        if not mudou <= CAMPOS_ANOTACAO:
            return False
        if "ponto_titulo" in mudou and len(getattr(e.antes, "contorno", ()) or ()) < 3:
            return False                                # laje sem contorno: o ponto é o que a faz existir (C-08)
    return True


def grupo_de_mover(edificio, ids: Iterable[str]) -> tuple[list[str], set[str]]:
    """Pedido de 11/11/2026 18h25: o que o Mover leva além da seleção. Eixo de locação: os eixos do mesmo grupo
    (criados juntos no mesmo alinhamento). Cota de cadeia travada: os elos da cadeia, que andam só na posição da
    linha (os pontos medidos ficam presos aos vértices). Exceção: o elo escolhido junto com os elementos a que a
    cadeia está amarrada anda inteiro (mover a planta toda leva a cota inteira). Devolve (ids, ids das cotas que
    andam só na linha)."""
    escolhidos = list(dict.fromkeys(ids))
    saida = list(escolhidos)
    so_linha: set[str] = set()
    cadeias: list[list] = []
    for ident in list(saida):
        try:
            tipo, pav_id, _, obj = localizar(edificio, ident)
        except ComandoRecusado:
            continue
        if tipo == "Eixo" and obj.grupo:
            saida += [x.id for x in edificio.eixos if x.grupo == obj.grupo and x.id not in saida]
        elif tipo == "DesenhoPlanta":
            elos = elos_da_cadeia_travada(edificio, pav_id, obj)
            if elos:
                cadeias.append(elos)
            saida += [d.id for d in elos if d.id not in saida]
    saida += cjm.inteiros(edificio, saida)          # MET.20d: a macro inteira leva os parâmetros junto
    saida += ps.acompanham(edificio, saida)         # MET.25: as chapas soldadas vão com a peça
    saida += nm.das_barras(edificio, saida)         # MET.20g: o nó vai com as barras dele
    saida += c3.planos_das_pecas(edificio, saida)   # MET.35: a carga em plano vai com as peças que a recebem
    saida += lgm.inteiras(edificio, saida)          # MET.28: a ligação vai com as peças que liga
    movidos = set(saida)
    for elos in cadeias:
        amarrados = {a.split("|", 1)[0] for d in elos for a in d.ancoras if a}
        leva_inteiro = bool(amarrados & movidos)
        so_linha |= {d.id for d in elos if not (leva_inteiro and d.id in escolhidos)}
    return saida, so_linha


def _transladar_linha_da_cota(cota, dx: float, dy: float) -> None:
    """Só a posição da linha (pontos depois dos medidos) anda: o elo continua medindo os mesmos pontos."""
    from estructo.desenho.cotas import MEDIDOS_COTA
    k = MEDIDOS_COTA.get(cota.tipo, 0)
    cota.pontos = [tuple(q) for q in cota.pontos[:k]] + [(x + dx, y + dy) for x, y in cota.pontos[k:]]


def _com_as_paredes(comando):
    """MET.20h: depois do comando, a parede do fechamento metálico se abre ou se fecha onde uma porta ou janela entrou ou saiu."""
    @functools.wraps(comando)
    def feito(edificio, *args, **kwargs) -> Diferenca:
        return cjm.ajustar_paredes(edificio, comando(edificio, *args, **kwargs))
    return feito


@_com_as_paredes
def mover(edificio, ids: Iterable[str], dx: float, dy: float) -> Diferenca:
    from estructo.modelo import cargas_internas as ci
    from estructo.modelo import enchimentos as en
    internas, ids = ci.separar(ids)                # 23/11/2026: paredes e regiões de carga andam dentro da laje
    cubetas, ids = en.separar(ids)                 # P.14: cubetas da nervurada (vazios da laje) andam na laje
    alterados = []
    todos, so_linha = grupo_de_mover(edificio, ids) if ids else ([], set())
    assentadas = _presas_no_painel(edificio, todos, lambda p: (p[0] + dx, p[1] + dy)) if todos else {}
    for ident in _soltas(edificio, todos, "mover", assentadas):
        tipo, pav_id, _, obj = localizar(edificio, ident)
        depois = copy.deepcopy(obj)
        if ident in assentadas:                     # 07/12/2026: o título num painel vazio leva a laje para ele
            depois = assentadas[ident]
        elif ident in so_linha:
            _transladar_linha_da_cota(depois, dx, dy)
        elif isinstance(depois, cs.Consolo):
            if depois.hospedeiro_id not in todos:
                cs.correr_na_face(edificio, pav_id, depois, dx, dy)
        else:
            _transladar(depois, dx, dy)
            _excecoes_junto(depois, lambda o: _transladar(o, dx, dy))
        alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    alterados += en.entradas_mover(edificio, cubetas, dx, dy, fora=[e.id for e in alterados])
    alterados += ci.entradas_mover(edificio, internas, dx, dy, fora=[e.id for e in alterados])
    alterados = _soltar_sapatas_dos_pilares(edificio, alterados)
    return Diferenca(f"Mover {len(alterados)} elemento(s)", edificio.id, alterados=tuple(alterados))


def _soltar_sapatas_dos_pilares(edificio, alterados: list) -> list:
    """16/12/2026 (Eng. Rodrigo: «mover uma sapata ainda causa um bug na geometria da sapata»; no cartão do mesmo dia,
    «Mover e soltar do pilar»): a sapata movida sem o pilar que nasce nela (ou o pilar movido sem a sapata) pode ficar
    excêntrica enquanto a base cobre a seção dele; se o pilar sai da base, a sapata se solta dele (sai de `pilares`) e
    guarda a plataforma que tinha (`plataforma_solta`), para continuar chanfrada com a mesma forma. A Central avisa a
    sapata sem pilar (`sapatas.validar_sapata`). A sapata de obra antiga que já não cobria fica como estava."""
    from estructo.modelo import sapatas as sp
    pilares = {e.id: e.depois for e in alterados if isinstance(e.depois, el.Pilar)}
    sapatas = {e.id: k for k, e in enumerate(alterados) if isinstance(e.depois, el.Sapata)}
    extras = []
    if pilares:
        for pav in edificio.pavimentos:
            for s in getattr(pav, "sapatas", []):
                if s.id not in sapatas and any(i in pilares for i in s.pilares):
                    extras.append(Entrada(s.id, "Sapata", pav.id, antes=copy.deepcopy(s), depois=copy.deepcopy(s)))
    saida = list(alterados)
    for entrada in [saida[k] for k in sapatas.values()] + extras:
        antes, depois = entrada.antes, entrada.depois
        if not depois.pilares and getattr(depois, "plataforma_solta", None) is not None:
            _reatar_sapata(edificio, entrada.pavimento_id, depois, pilares)
            continue
        ja_fora = set(sp.nao_cobre_os_pilares(edificio, entrada.pavimento_id, antes))
        fora = {i for i in sp.nao_cobre_os_pilares(edificio, entrada.pavimento_id, depois, pilares) if i not in ja_fora}
        if not fora:
            continue
        plat = sp.plataforma(edificio, entrada.pavimento_id, antes)
        depois.pilares = [i for i in depois.pilares if i not in fora]
        if not depois.pilares and plat is not None:
            depois.plataforma_solta = tuple(float(c) for c in plat)
        if entrada in extras:
            saida.append(entrada)
    return saida


def _reatar_sapata(edificio, pav_id: str, sapata, pilares_movidos: dict) -> None:
    """16/12/2026: a sapata solta (sem pilar, com `plataforma_solta`) levada de volta para debaixo de um pilar que nasce
    na planta e não tem outra fundação volta a ser dele (isolada ou de divisa: um pilar só)."""
    from estructo.modelo import sapatas as sp
    if sapata.tipo not in ("Isolada", "Divisa"):
        return
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return
    for pilar in edificio.pilares:
        pilar = pilares_movidos.get(pilar.id, pilar)
        if pilar.nasce_pavimento_id != pav_id or sp.fundacao_do_pilar(pav, pilar.id) is not None:
            continue
        teste = copy.copy(sapata)
        teste.pilares = [pilar.id]
        if not sp.nao_cobre_os_pilares(edificio, pav_id, teste, pilares_movidos):
            sapata.pilares = [pilar.id]
            sapata.plataforma_solta = None
            return


def lancar_pilar_inclinado(edificio, pilar, inicial_id: str, final_id: str, base, topo) -> Diferenca:
    """Pilar inclinado (Eng. Rodrigo, 27/11/2026): a base no ponto `base` da planta inicial e o topo no ponto `topo` da
    planta final; o pilar nasce na inicial e morre na final (D-590: o último lance chega ao nível dela e fica guardado
    nela). Parâmetros serializáveis (PLANEJAMENTO 10.1): IDs das plantas e pontos (m)."""
    from estructo.modelo import pilar_inclinado as pi
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    ids = [p.id for p in ordem]
    if inicial_id not in ids or final_id not in ids:
        raise ComandoRecusado("pavimento inicial ou final inexistente")
    i, j = ids.index(inicial_id), ids.index(final_id)
    if j <= i:
        raise ComandoRecusado("o pavimento final tem que ficar acima do inicial")
    novo = copy.deepcopy(pilar)
    novo.inclinado = True
    novo.x, novo.y = float(base[0]), float(base[1])
    novo.topo_dx, novo.topo_dy = float(topo[0]) - novo.x, float(topo[1]) - novo.y
    novo.nasce_pavimento_id, novo.morre_pavimento_id = inicial_id, final_id    # D-590: morre na planta final
    novo.nasce_em = _apoio_da_base_inclinada(edificio, ordem, i, novo.x, novo.y, novo.nasce_em)
    el.sincronizar_lances(edificio, novo)
    if not pi.eh_inclinado(novo):
        novo.inclinado = False                       # pontas no mesmo lugar: pilar vertical comum
    return criar(edificio, novo)


def _apoio_da_base_inclinada(edificio, ordem, i: int, x: float, y: float, padrao: str) -> str:
    """«Nasce em» do pilar inclinado pelo ponto da base (D-576): sobre outro pilar (que chega da planta de baixo ou
    continua) → «Pilar, sapata, bloco, tubulão ou cortina» (pedido de 27/11/2026: nasce em outro pilar); sobre viga →
    «Viga»; na planta mais baixa ou de fundação, o padrão."""
    from estructo.modelo.consistencia_planta import _secoes
    pav = ordem[i]
    if i == 0 or pav.tipo == "Fundação":
        return padrao
    secoes = list(_secoes(edificio, ordem[i - 1]).values()) + list(_secoes(edificio, pav).values())
    if any(pg.ponto_no_poligono((x, y), list(sec)) != pg.FORA for sec in secoes):
        return el.APOIOS_PILAR[3]
    if any(pg.distancia_ponto_segmento((x, y), tuple(a), tuple(b)) <= v.b / 2 + 1e-6
           for v in pav.vigas for a, b in zip(v.pontos, v.pontos[1:])):
        return el.APOIOS_PILAR[1]
    return padrao


def mover_ponta_pilar(edificio, ident: str, ponta: str, dx: float, dy: float) -> Diferenca:
    """Ajuste de uma ponta do pilar inclinado, independente da outra (Eng. Rodrigo, 27/11/2026): `ponta` "base" (na
    planta em que nasce) ou "topo" (na planta final); o pilar se refaz pela nova posição."""
    from estructo.modelo import pilar_inclinado as pi
    tipo, pav_id, _, obj = localizar(edificio, ident)
    if tipo != "Pilar":
        raise ComandoRecusado("só o pilar tem pontas")
    depois = copy.deepcopy(obj)
    if not depois.inclinado:
        depois.inclinado, depois.topo_dx, depois.topo_dy = True, 0.0, 0.0
    try:
        pi.mover_ponta(depois, ponta, float(dx), float(dy))
    except ValueError as erro:
        raise ComandoRecusado(str(erro)) from None
    pi.atualizar(edificio, depois)
    return Diferenca(f"Ajustar a ponta de {obj.nome}", edificio.id,
                     alterados=(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois),))


def _na_caixa(p, caixa) -> bool:
    x0, y0, x1, y1 = caixa
    return x0 - pg.TOL <= p[0] <= x1 + pg.TOL and y0 - pg.TOL <= p[1] <= y1 + pg.TOL


def _cruza_caixa(poligono, caixa) -> bool:
    """O polígono toca a caixa: um vértice dentro dela, um canto dela dentro do polígono ou dois lados se tocando."""
    x0, y0, x1, y1 = caixa
    cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if any(_na_caixa(p, caixa) for p in poligono) or any(pg.ponto_no_poligono(c, poligono) != pg.FORA for c in cantos):
        return True
    lados = list(zip(poligono, list(poligono[1:]) + [poligono[0]]))
    return any(pg.segmentos_se_tocam(a, b, c, d) for a, b in lados for c, d in zip(cantos, cantos[1:] + cantos[:1]))


def estender(edificio, ids: Iterable[str], caixa, dx: float, dy: float, pavimento_id: str = "") -> Diferenca:
    """Estender (stretch, pedido de 10/11/2026 00h00): `ids` é a seleção feita pela caixa de cruzamento `caixa`
    (xmin, ymin, xmax, ymax, m) na planta `pavimento_id`. O pilar cuja seção (nesta planta) cruza a caixa anda
    inteiro, e as pontas de viga e de bordo da planta dentro da seção dele andam junto, mesmo fora da seleção (o
    apoio não se solta). Nas vigas, lajes
    (contorno e furos), aberturas, bordos, eixos e desenhos andam os vértices dentro da caixa (todos dentro: o elemento
    anda inteiro). Elemento da seleção que não cruza a caixa fica. Recusa trecho sem comprimento ou polígono inválido."""
    from estructo.geometria.solidos import contorno_do_pilar
    x0, x1 = sorted((float(caixa[0]), float(caixa[2])))
    y0, y1 = sorted((float(caixa[1]), float(caixa[3])))
    caixa = (x0, y0, x1, y1)
    ids = list(dict.fromkeys(ids))
    secoes = []                                         # seções (antes) dos pilares que andam
    for ident in ids:
        tipo, _, _, obj = localizar(edificio, ident)
        if isinstance(obj, el.Pilar):
            lance = obj.lance(pavimento_id) or (obj.lances[0] if obj.lances else None)
            secao = list(contorno_do_pilar(obj, lance)) if lance is not None else [(obj.x, obj.y)]
            if (_cruza_caixa(secao, caixa) if len(secao) >= 3 else _na_caixa(secao[0], caixa)):
                secoes.append(secao)

    def no_pilar(p) -> bool:
        return any(pg.ponto_no_poligono(p, s) != pg.FORA if len(s) >= 3 else math.dist(p, s[0]) <= pg.TOL
                   for s in secoes)

    def esticar(pontos, com_pilares: bool = False):
        return [(x + dx, y + dy) if _na_caixa((x, y), caixa) or (com_pilares and no_pilar((x, y))) else (x, y)
                for x, y in pontos]

    if secoes:                                          # revisão: viga ou bordo apoiado num pilar que anda, mesmo
        pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)   # fora da seleção, vai junto
        for x in (*(pav.vigas if pav else ()), *(pav.bordos if pav else ())):
            if x.id not in ids and any(no_pilar(q) for q in x.pontos):
                ids.append(x.id)
    alterados = []
    for ident in ids:
        tipo, pav_id, _, obj = localizar(edificio, ident)
        depois = copy.deepcopy(obj)
        if isinstance(obj, el.Pilar):
            lance = obj.lance(pavimento_id) or (obj.lances[0] if obj.lances else None)
            secao = list(contorno_do_pilar(obj, lance)) if lance is not None else [(obj.x, obj.y)]
            if secao in secoes:
                _transladar(depois, dx, dy)
        elif isinstance(obj, (el.Viga, el.FechamentoBordo, el.Eixo, el.DesenhoPlanta, el.Escada, Muro, CortinaEstacas,
                              el.CargaPontual)):
            depois.pontos = esticar(obj.pontos, isinstance(obj, (el.Viga, el.FechamentoBordo, Muro, CortinaEstacas)))
            if isinstance(obj, (el.Viga, el.FechamentoBordo, Muro, CortinaEstacas)) and any(
                    math.dist(a, b) <= pg.TOL for a, b in zip(depois.pontos, depois.pontos[1:])):
                raise ComandoRecusado(f"{obj.nome}: um trecho ficaria sem comprimento")
        elif isinstance(obj, (el.Laje, el.Abertura)):
            if not obj.contorno and getattr(obj, "ponto_titulo", None) is not None:   # J.3c: laje só com o título
                depois.ponto_titulo = tuple(esticar([obj.ponto_titulo])[0])
            else:
                depois.contorno = esticar(obj.contorno, isinstance(obj, el.Laje))   # o canto no pilar movido vai junto
                aneis = [depois.contorno]
                if isinstance(obj, el.Laje):
                    depois.furos = [esticar(f) for f in obj.furos]
                    depois.bordas_articuladas = [esticar(b, True) for b in obj.bordas_articuladas]     # como o contorno (D-4284)
                    depois.bordas_livres = [esticar(b, True) for b in obj.bordas_livres]
                    aneis += depois.furos
                    for carga in depois.cargas_lineares:     # K.4d: os pontos da parede dentro da caixa andam junto
                        carga.pontos = esticar(carga.pontos)
                    for carga in depois.cargas:              # D-468: os vértices da região dentro da caixa também
                        if getattr(carga, "regiao", None):
                            carga.regiao = esticar(carga.regiao)
                    for e in depois.estacas:                 # SE.5
                        [(e.x, e.y)] = esticar([(e.x, e.y)])
                if any(pg.problemas_poligono(a) or abs(pg.area_assinada(a)) <= pg.TOL for a in aneis if len(a) >= 3):
                    raise ComandoRecusado(f"{obj.nome}: o contorno ficaria com lados cruzados ou sem área")
                if isinstance(obj, el.Laje) and len(depois.contorno) >= 3:   # K.4d (D-111): parede fora da laje é erro
                    for k, carga in enumerate(depois.cargas_lineares):
                        if len(carga.pontos) >= 2 and not el._linha_sobre_a_laje(carga.pontos, depois.contorno,
                                                                                  depois.furos):
                            raise ComandoRecusado(f"{obj.nome}: a carga linear {k + 1} ficaria fora da laje")
                    for k, carga in enumerate(depois.cargas):
                        if getattr(carga, "regiao", None) and el._problema_da_regiao(depois, carga.regiao):
                            raise ComandoRecusado(f"{obj.nome}: a região da carga {k + 1} ficaria fora da laje")
        else:
            continue
        if depois != obj:
            alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    alterados, soltas = _sem_lajes_soltas(edificio, alterados)
    if soltas and not alterados:
        raise ComandoRecusado(f"{', '.join(soltas)}: {MOTIVO_LAJE_PRESA}")
    return Diferenca(f"Estender {len(alterados)} elemento(s)", edificio.id, alterados=tuple(alterados))


MOTIVO_LAJE_PRESA = ("o formato da laje só muda movendo as vigas, os pilares e os fechamentos de bordo; "
                     "estique-os junto")


def _sem_lajes_soltas(edificio, alterados: list) -> tuple[list, list[str]]:
    """Regra do Eng. Rodrigo (07/12/2026): a laje que o Estender soltaria do apoio (um lado apoiado em viga ou bordo
    deixa de estar, com as vigas e os bordos como ficam) fica como estava; as outras entradas seguem. Devolve
    (entradas, nomes das lajes que ficaram)."""
    from estructo.modelo.contorno_lajes import _faixas_laterais, lados_soltos
    novos = {e.id: e.depois for e in alterados}
    saida, soltas = [], []
    for e in alterados:
        if not isinstance(e.antes, el.Laje) or len(e.antes.contorno) < 3 or e.antes.contorno == e.depois.contorno \
                or e.antes.rampa:                       # D-2918: a rampa se estica sozinha
            saida.append(e)
            continue
        pav = next((p for p in edificio.pavimentos if p.id == e.pavimento_id), None)
        vigas = list(pav.vigas) if pav else []
        bordos = list(pav.bordos) if pav else []
        faixas_antes = _faixas_laterais(vigas, bordos)
        faixas_depois = _faixas_laterais([novos.get(v.id, v) for v in vigas], [novos.get(b.id, b) for b in bordos])
        if lados_soltos(e.antes.contorno, e.depois.contorno, faixas_antes, faixas_depois):
            soltas.append(e.antes.nome)
        else:
            saida.append(e)
    return saida, soltas


def apoios_da_copia(apoios, mapa: dict[str, str], manter: Iterable[str] = ()) -> list:
    """K.10c: apoios da cópia de uma escada. O apoio copiado junto passa à cópia dele (id novo); o de `manter` (na
    cópia de planta, o pilar que chega à planta de cima) continua; os outros saem: a cópia está em outro lugar e não se
    apoia no elemento que ficou (a consistência acusa a escada sem apoio, C-09 e C-10)."""
    manter = set(manter)
    saida = []
    for a in apoios or ():
        i = getattr(a, "elemento_id", None)
        if i in mapa:
            saida.append(dataclasses_replace(a, elemento_id=mapa[i]))
        elif i in manter:
            saida.append(dataclasses_replace(a))
    return saida


def _com_consolos(edificio, ids) -> list[str]:
    """P.12e1c: o consolo é copiado com o pilar ou a viga dele."""
    ids = list(ids)
    ids = [*ids, *ps.acompanham(edificio, ids)]                       # MET.25: com as chapas soldadas e as soldas entre as copiadas
    ids += lgm.inteiras(edificio, ids)                                # MET.28
    return list(dict.fromkeys([*ids, *(c.id for _p, c in cs.hospedados(edificio, ids)), *cjm.inteiros(edificio, ids),
                               *ps.soldas_entre(edificio, ids)]))


@_com_as_paredes
def copiar(edificio, ids: Iterable[str], dx: float, dy: float,
           nomear: Callable[[Any, list[str]], str] | None = None, assentar: bool = True) -> Diferenca:
    """Cópias transladadas, com IDs novos. Relações entre elementos copiados juntos passam para as
    cópias; relações com elementos de fora ficam como estavam. `nomear(objeto, nomes_usados)` dá
    o nome da cópia (padrão: o nome com o sufixo "'" até ficar único). P.14b: cubetas escolhidas são copiadas dentro
    da laje delas (a da laje copiada junto já vai inteira com ela)."""
    from estructo.modelo import enchimentos as en
    cubetas, ids = en.separar(ids)
    ids = _com_consolos(edificio, ids)
    origem = [localizar(edificio, i) for i in ids]
    mapa = {obj.id: el._novo_id() for _, _, _, obj in origem}
    usados: dict[tuple[str, str], list[str]] = {}
    tamanhos: dict[tuple[str, str], int] = {}
    grupos_novos: dict[str, str] = {}
    criados = []
    # AS.3b: a solda numa chapa que fica, de outra ligação do nó, se refaz com a cópia
    das_macros = {i for x in getattr(edificio, "ligacoes_metalicas", ()) if x.id in mapa and x.tipo == lgm.MONTADA for i in x.criadas.values()}
    for tipo, pav_id, _, obj in origem:
        if isinstance(obj, ps.SoldaMetalica) and obj.id in das_macros and not mapa.keys() >= set(obj.ids):
            continue
        chave = (tipo, pav_id)
        if chave not in usados:
            lista = _lista(edificio, tipo, pav_id)
            usados[chave] = [x.nome for x in lista]
            tamanhos[chave] = len(lista)
        novo = copy.deepcopy(obj)
        novo.id = mapa[obj.id]
        novo.revisao = 0
        if isinstance(novo, (el.Eixo, ObjetoVolumetria)) and novo.grupo:   # as cópias de um grupo formam um grupo novo
            # (N.4c3: também o objeto paramétrico inserido)
            novo.grupo = grupos_novos.setdefault(novo.grupo, el._novo_id())
        if isinstance(novo, ObjetoVolumetria):
            _grupos_novos_nos_operandos(novo, grupos_novos)
        if isinstance(novo, el.DesenhoPlanta) and any(novo.ancoras):
            novo.pontos = _pontos_atuais_da_cota(edificio, pav_id, novo)
        _transladar(novo, dx, dy)
        _excecoes_junto(novo, lambda o: _transladar(o, dx, dy))
        if isinstance(novo, el.Viga):
            novo.apoios = [mapa.get(i, i) for i in novo.apoios]
        elif isinstance(novo, el.Escada):
            novo.apoios = apoios_da_copia(novo.apoios, mapa)         # K.10c
        elif isinstance(novo, el.Laje):
            novo.vigas_contorno = [mapa.get(i, i) for i in novo.vigas_contorno]
            el.ajustes_da_copia(novo, mapa)
        elif isinstance(novo, ps.SoldaMetalica):                     # MET.25
            novo.principal = mapa.get(novo.principal, novo.principal)
            novo.secundarias = [mapa[i] for i in novo.secundarias if i in mapa]
            novo.manda = mapa.get(novo.manda, "")
        elif isinstance(novo, ps.ParafusosMetalicos):                # AS.7c
            novo.trocar_ids(mapa)
        elif isinstance(novo, lgm.LigacaoMetalica):                  # MET.28
            lgm.trocar_ids(novo, mapa)
        elif isinstance(novo, lgp.LigacaoDeProjeto):                 # MET.29
            lgp.trocar_ids(novo, mapa)
        elif isinstance(novo, ConjuntoMetalico):                     # MET.20d
            cjm.trocar_ids(novo, mapa)
            cjm.marcar_copia(edificio, obj, novo, mapa)
        elif isinstance(novo, c3.CargaDePlano):                      # MET.35c
            c3.trocar_ids(novo, mapa)
        elif isinstance(novo, el.Abertura):
            novo.laje_id = mapa.get(novo.laje_id, novo.laje_id)
        elif isinstance(novo, el.FuroViga):
            novo.viga_id = mapa.get(novo.viga_id, novo.viga_id)
        elif isinstance(novo, el.ImpactoPilar):
            novo.pilar_id = mapa.get(novo.pilar_id, novo.pilar_id)
        elif isinstance(novo, Piscina):
            for campo in ("paredes", "lajes", "escadas", "enchimentos"):
                setattr(novo, campo, [mapa.get(i, i) for i in getattr(novo, campo)])
        elif isinstance(novo, pl.CaboLaje):
            novo.rpu_id = mapa.get(novo.rpu_id, novo.rpu_id)
        elif isinstance(novo, cs.Consolo):
            if novo.hospedeiro_id in mapa:
                novo.hospedeiro_id = mapa[novo.hospedeiro_id]
            else:
                cs.correr_na_face(edificio, pav_id, novo, dx, dy)
        elif isinstance(novo, pl.RegiaoTransferenciaEsforcos):
            # LP.1a: a RTE copiada com as RPUs dela divide os esforços entre as cópias; senão, entre as mesmas RPUs
            novo.divisao = {mapa.get(k, k): v for k, v in novo.divisao.items()}
        elif isinstance(novo, (el.BlocoEstacas, el.Sapata, el.Tubulao)):
            # Q.2b1 (revisão): um pilar só nasce num bloco; a cópia leva só os pilares copiados junto, com os ids novos
            # (P.6i1: a sapata também)
            novo.pilares = [j for i in novo.pilares if (j := cjm.trocar_id(i, mapa))]
        elif isinstance(novo, el.VigaAlavanca):          # P.6i1: liga as cópias das sapatas copiadas junto
            novo.sapata_divisa = mapa.get(novo.sapata_divisa, "")
            novo.equilibrio = mapa.get(novo.equilibrio, "")
        elif isinstance(novo, el.DesenhoPlanta) and any(novo.ancoras):
            # cota paramétrica (revisor J.12): amarrada a um elemento copiado junto, passa para a cópia dele; a um
            # que fica, solta-se no ponto em que ele está (a cópia não mede o original)
            novo.ancoras = [_ancora_copiada(a, mapa) for a in novo.ancoras]
        if nomear is not None:
            novo.nome = nomear(novo, usados[chave])
        else:
            while novo.nome in usados[chave]:
                novo.nome += "'"
        usados[chave].append(novo.nome)
        criados.append(Entrada(novo.id, tipo, pav_id, tamanhos[chave], novo))
        tamanhos[chave] += 1
    if assentar:
        _assentar_copias(edificio, ids, criados, lambda p: (p[0] + dx, p[1] + dy))
    alterados = en.entradas_transformar(edificio, cubetas, lambda p: (p[0] + dx, p[1] + dy), True, fora=ids)
    return Diferenca(f"Copiar {len(criados) + len(alterados)} elemento(s)", edificio.id, criados=tuple(criados),
                     alterados=tuple(alterados))


def _assentar_copias(edificio, ids: list[str], criados: list, transformar) -> None:
    """Pedido do Eng. Rodrigo (07/12/2026 14h00 Cuiabá): a cópia de uma laje presa às vigas (copiada sem elas) vai
    para o painel vazio em que o título dela cai, com o contorno das vigas dele; fora de um painel vazio, a cópia fica
    como a transformação a pôs (como antes; a consistência acusa a laje sem apoio ou sobreposta). A laje copiada com
    todas as vigas dela também fica como a transformação a pôs."""
    from estructo.modelo import enchimentos as en
    ids = list(en.separar(ids)[1])                  # as cópias saem na ordem da seleção sem as cubetas
    presas = set(lajes_presas(edificio, ids))
    if not presas or len(ids) != len(criados):
        return
    por_original = {i: e.objeto for i, e in zip(ids, criados)}
    ocupadas: dict[str, list] = {}
    for ident in sorted(presas, key=ids.index):
        _, pav_id, _, obj = localizar(edificio, ident)
        nova = por_original[ident]
        ponto = transformar(_titulo_da_laje(obj))
        if any(pg.ponto_no_poligono(tuple(ponto), q) != pg.FORA for q in ocupadas.get(pav_id, ())):
            continue                                # outra cópia deste comando já tomou o painel
        if _assentar_no_painel(edificio, pav_id, nova, ponto):
            ocupadas.setdefault(pav_id, []).append(list(nova.contorno))


def _pontos_atuais_da_cota(edificio, pav_id: str, cota) -> list:
    """Pontos da cota paramétrica onde os elementos estão agora (as âncoras resolvidas no modelo)."""
    from estructo.desenho.cotas import mapa_de_ancoras, pontos_da_cota
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return list(cota.pontos)
    return pontos_da_cota(cota, mapa_de_ancoras(edificio, pav))[0]


DETALHAR_ELEMENTOS = "Detalhar elementos"          # a diferença que põe os detalhes do cálculo no edifício


def _mover_ponto_da_cota(edificio, pav_id: str, cota, depois, indice: int, ponto) -> None:
    """J.15g2 (pedido de 11/11/2026 01h56): grip da cota. Os pontos medidos e a posição da linha se arrastam; na cota
    paramétrica (cadeado fechado) o ponto medido só cai num vértice de pilar ou viga, e a âncora passa a ele (o
    ponto solto recusa: solte a cota pelo cadeado antes). A posição da linha é livre."""
    from estructo.desenho.cotas import MEDIDOS_COTA, ancora_no_ponto, mapa_de_ancoras
    if not 0 <= indice < len(cota.pontos):
        raise ComandoRecusado("vértice inexistente")
    medidos = MEDIDOS_COTA.get(cota.tipo, 0)
    pontos = [tuple(q) for q in _pontos_atuais_da_cota(edificio, pav_id, cota)] if any(cota.ancoras) \
        else [tuple(q) for q in cota.pontos]
    pontos[indice] = ponto
    if indice < medidos and any(cota.ancoras):
        pav = next(p for p in edificio.pavimentos if p.id == pav_id)
        chave = ancora_no_ponto(mapa_de_ancoras(edificio, pav), ponto)
        if not chave:
            raise ComandoRecusado(f"{cota.nome} é paramétrica: o ponto medido precisa cair num vértice de pilar ou "
                                  "viga (clique no cadeado para soltá-la)")
        ancoras = list(cota.ancoras) + [""] * (medidos - len(cota.ancoras))
        ancoras[indice] = chave
        depois.ancoras = ancoras
    if medidos >= 2 and any(math.dist(a, b) <= pg.TOL for i, a in enumerate(pontos[:medidos])
                            for b in pontos[i + 1:medidos]):
        raise ComandoRecusado("os pontos medidos da cota ficariam no mesmo lugar")
    depois.pontos = pontos


def _soltar_cotas_das_vigas(edificio, pav_id: str, ids: Iterable[str]) -> list:
    """Revisor J.15i (B1): dividir ou unir muda os vértices da viga, e a chave "<id>|n<N>..." poderia continuar valendo
    num ponto diferente (a ponta do fim viraria o corte). As cotas amarradas às vigas mudadas ficam soltas onde estão
    agora (pontos resolvidos antes do comando), sem pular; o usuário amarra de novo pelo cadeado."""
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    if pav is None:
        return []
    prefixos = tuple(f"{i}|" for i in ids)
    alterados = []
    for d in pav.desenhos:
        ancoras = getattr(d, "ancoras", None) or []
        if any(a.startswith(prefixos) for a in ancoras if a):
            pontos = _pontos_atuais_da_cota(edificio, pav_id, d)
            alterados.extend(alterar(edificio, d.id, pontos=[tuple(q) for q in pontos], ancoras=[]).alterados)
    return alterados


_DENTES = ("dente_inicio_c", "dente_inicio_h", "dente_fim_c", "dente_fim_h")


def _dentes_no_meio(edificio, viga) -> bool:
    """A viga tem dente que se repete em mais de uma peça (vários vãos, sem «só nas pontas»)."""
    from estructo.modelo.pecas_pre_moldadas import VIGA, pecas
    if viga.dente_so_nas_pontas or not (viga.dente_inicio_c or viga.dente_fim_c):
        return False
    da_viga = [p for p in pecas(edificio) if p.elemento == VIGA and p.elemento_id == viga.id]
    return bool(da_viga) and sum(p.quantidade for p in da_viga) > len(edificio.instancias_de(da_viga[0].pavimento_id))


def _dentes_da_uniao(primeira, segunda, no_meio: bool) -> dict[str, Any]:
    """PRE.4b: os dentes da viga unida, com as duas já no mesmo sentido ((início, fim, só nas pontas) de cada uma). Iguais
    em todas as peças: ficam como estão. Sem dente no encontro nem no meio de uma delas (`no_meio`): os das pontas livres,
    só nelas. Outro caso não cabe numa viga só e é recusado: nenhum dente some sem aviso."""
    (ini_1, fim_1, so_1), (ini_2, fim_2, so_2) = primeira, segunda
    nada = (0.0, 0.0)
    if {ini_1, fim_1, ini_2, fim_2} == {nada}:
        return {}
    if (ini_1, fim_1, so_1) == (ini_2, fim_2, so_2):
        so = so_1
    elif fim_1 == nada and ini_2 == nada and not no_meio:
        so = True
    else:
        raise ComandoRecusado("as vigas têm dentes diferentes: iguale ou tire os dentes antes de unir")
    return {**dict(zip(_DENTES, (*ini_1, *fim_2))), "dente_so_nas_pontas": so}


def _sem_excecao_de_dente(viga) -> None:
    """PRE.4b: dividir e unir mudam as pontas da viga; o dente próprio de uma repetição não sabe em qual ficar."""
    for ocorrencia, campos in (viga.excecoes or {}).items():
        if {*_DENTES, "dente_so_nas_pontas"} & set(campos):
            raise ComandoRecusado(f"{viga.nome} tem exceção de dente na ocorrência {ocorrencia}: tire a exceção antes")


def _sem_excecao_de_eixo(viga) -> None:
    """Revisor J.15i (obs. 2): exceção por ocorrência (H.3) no eixo ou nos engastes não sabe em qual parte ficar; o
    comando recusa até o usuário tirar a exceção (hipótese conservadora)."""
    for ocorrencia, campos in (viga.excecoes or {}).items():
        if {"pontos", "engaste_inicio", "engaste_fim", "articulacoes", "fixidez_inicio", "fixidez_fim"} & set(campos):
            raise ComandoRecusado(f"{viga.nome} tem exceção de eixo, engaste ou articulação na ocorrência {ocorrencia}: "
                                  "tire a exceção antes")


def dividir_viga(edificio, ident: str, posicao: float, nome_novo: str) -> Diferenca:
    """J.15i (pedidos de 11/11/2026 02h03): corta a viga em duas a `posicao` m do primeiro ponto do eixo. A primeira
    parte fica com o ID e o título; a segunda nasce com `nome_novo` (o próximo título livre) e com as mesmas
    propriedades. O encontro entre as duas fica indefinido (asterisco) até o usuário dizer qual apoia em qual. Os furos
    depois do corte passam para a parte nova (posição a partir do corte); o engaste do fim vai com ela, e as articulações
    de trecho e os engastes parciais ficam no apoio em que estavam (PRE.6e). A seção de cada trecho, o desnível no corte e as cargas em trecho ficam como
    eram (PRE.6f). As escolhas de
    apoio (`apoios`) valem para as duas partes, e quem apoiava na viga inteira passa a apoiar também na parte nova."""
    tipo, pav_id, _i, viga = localizar(edificio, ident)
    if tipo != "Viga":
        raise ComandoRecusado(f"{viga.nome} não é uma viga")
    _sem_excecao_de_eixo(viga)
    _sem_excecao_de_dente(viga)
    from estructo.modelo import articulacao_trecho as at
    from estructo.modelo import trechos_viga as tv
    tv.sem_excecao_para_dividir(viga)
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    total = sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))
    if not pg.TOL < posicao < total - pg.TOL:
        raise ComandoRecusado("o corte precisa ficar entre as pontas da viga")
    antes, depois, acumulado = [pontos[0]], [], 0.0
    for k, (a, b) in enumerate(zip(pontos, pontos[1:])):
        comp = math.dist(a, b)
        if not depois and acumulado + comp >= posicao - pg.TOL:
            t = (posicao - acumulado) / comp if comp > 0 else 0.0
            corte = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if math.dist(corte, antes[-1]) > pg.TOL:
                antes.append(corte)
            depois = [corte] + ([b] if math.dist(corte, b) > pg.TOL else []) + pontos[k + 2:]
            break
        antes.append(b)
        acumulado += comp
    if len(antes) < 2 or len(depois) < 2:
        raise ComandoRecusado("o corte precisa ficar entre as pontas da viga")
    nova = copy.deepcopy(viga)
    nova.id, nova.nome, nova.pontos = el._novo_id(), nome_novo, depois
    nova.engaste_inicio, nova.deslocamento_titulo, nova.deslocamento_dimensao = False, None, None
    nova.revisao = 0
    das_primeira, nova.cargas_3d = c3.dividir(viga.cargas_3d, posicao, total)            # MET.35
    das_pontas, da_nova = at.ao_dividir(edificio, pav_id, viga, posicao)
    dos_trechos, da_nova_2 = tv.ao_dividir(viga, posicao, antes, depois)
    for campo, valor in {**da_nova, **da_nova_2}.items():
        setattr(nova, campo, valor)
    sem_dente = {}
    if viga.dente_so_nas_pontas:                         # PRE.4b: o corte não é ponta da viga original
        nova.dente_inicio_c = nova.dente_inicio_h = 0.0
        sem_dente = {"dente_fim_c": 0.0, "dente_fim_h": 0.0}
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    alterados = list(alterar(edificio, ident, pontos=antes, engaste_fim=False, cargas_3d=das_primeira, **das_pontas, **dos_trechos, **sem_dente).alterados)
    for furo in pav.furos_viga:
        if furo.viga_id == ident and furo.posicao > posicao:
            alterados.extend(alterar(edificio, furo.id, viga_id=nova.id, posicao=furo.posicao - posicao).alterados)
    for _p, c in cs.hospedados(edificio, (ident,)):
        if c.posicao > posicao:
            alterados.extend(alterar(edificio, c.id, hospedeiro_id=nova.id, posicao=c.posicao - posicao).alterados)
    for outra in pav.vigas:            # quem apoiava na viga inteira continua apoiado na parte que encontrar
        if outra.id != ident and ident in outra.apoios:
            alterados.extend(alterar(edificio, outra.id, apoios=[*outra.apoios, nova.id]).alterados)
    for laje in pav.lajes:             # revisor J.15i (obs. 1): a laje contornada pela viga inteira ganha a parte nova
        if ident in laje.vigas_contorno:
            alterados.extend(alterar(edificio, laje.id, vigas_contorno=[*laje.vigas_contorno, nova.id]).alterados)
    alterados.extend(c3.com_a_parte_nova(edificio, ident, nova.id))                      # MET.35c
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (ident,)))
    criado = Entrada(nova.id, "Viga", pav_id, len(pav.vigas), nova)
    return Diferenca(f"Dividir {viga.nome} em {viga.nome} e {nome_novo}", edificio.id, criados=(criado,),
                     alterados=tuple(alterados))


def _numero_do_titulo(nome: str) -> float:
    """Número do título (o último grupo de algarismos: V12 → 12, V1A → 1); sem número, infinito (sai primeiro)."""
    import re
    achados = re.findall(r"\d+", nome or "")
    return float(achados[-1]) if achados else math.inf


def _comprimento(pontos) -> float:
    return sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))


def unir_vigas(edificio, id_a: str, id_b: str) -> Diferenca:
    """J.15j (pedido de 11/11/2026 02h04): une duas vigas que se encontram pela ponta numa só e elimina a de maior
    numeração (empate: fica a primeira). O sentido da que fica é mantido. Se o encontro é reto (mesma direção) e
    a seção é a mesma, o vértice do meio sai. Os furos da eliminada passam para a que fica, com a posição medida no eixo unido; os engastes
    das pontas livres continuam e os do encontro saem; as articulações de trecho e os engastes parciais das duas ficam no
    apoio em que estavam (PRE.6e); as escolhas de apoio se somam (menos uma na outra); quem apoiava
    ou era contornado pela eliminada passa a apontar para a que fica. Cada trecho mantém a seção, o desnível, o lugar em
    planta e as cargas que tinha (PRE.6f); as outras propriedades são as da que fica. Cotas paramétricas amarradas às duas ficam soltas onde estavam (revisor J.15i)."""
    ta, pav_a, _i, a = localizar(edificio, id_a)
    tb, pav_b, _j, b = localizar(edificio, id_b)
    if ta != "Viga" or tb != "Viga" or id_a == id_b:
        raise ComandoRecusado("escolha duas vigas para unir")
    if pav_a != pav_b:
        raise ComandoRecusado("as vigas precisam estar na mesma planta")
    for v in (a, b):
        _sem_excecao_de_eixo(v)
        _sem_excecao_de_dente(v)
    if a.perfil != b.perfil:                             # MET.42c
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm perfis diferentes: iguale antes de unir")
    if any(getattr(a, c) != getattr(b, c) for c in ("capa_h", "capa_b", "capa_alma_h", "capa_alma_b")):
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm capas diferentes: iguale a capa antes de unir")
    if a.capa_ligacao != b.capa_ligacao:
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm ligações diferentes: iguale a ligação antes de unir")
    if a.regiao != b.regiao:
        raise ComandoRecusado(f"{a.nome} e {b.nome} são de regiões de montagem diferentes: iguale a região antes de unir")
    if a.alca_ponta != b.alca_ponta:
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm as alças em distâncias diferentes: iguale a distância antes de unir")
    from estructo.modelo import trechos_viga as tv
    tv.sem_excecao_para_unir(a, b)
    fica, sai = (b, a) if _numero_do_titulo(b.nome) < _numero_do_titulo(a.nome) else (a, b)
    pf = [tuple(map(float, q)) for q in fica.pontos]
    ps = [tuple(map(float, q)) for q in sai.pontos]
    if len(pf) < 2 or len(ps) < 2:
        raise ComandoRecusado("viga sem eixo")
    lf, ls = _comprimento(pf), _comprimento(ps)
    perto = lambda p, q: math.dist(p, q) <= pg.TOL      # noqa: E731
    # (depois?, sai invertida?): a eliminada entra depois do fim ou antes do início da que fica
    if perto(pf[-1], ps[0]):
        depois, invertida = True, False
    elif perto(pf[-1], ps[-1]):
        depois, invertida = True, True
    elif perto(pf[0], ps[-1]):
        depois, invertida = False, False
    elif perto(pf[0], ps[0]):
        depois, invertida = False, True
    else:
        raise ComandoRecusado(f"{fica.nome} e {sai.nome} precisam se encontrar pela ponta")
    if invertida:
        ps = ps[::-1]
    pontos = pf + ps[1:] if depois else ps[:-1] + pf
    k = len(pf) - 1 if depois else len(ps) - 1          # vértice do encontro
    u, v = pontos[k - 1], pontos[k + 1]
    w = pontos[k]
    cruz = (w[0] - u[0]) * (v[1] - w[1]) - (w[1] - u[1]) * (v[0] - w[0])
    escalar = (w[0] - u[0]) * (v[0] - w[0]) + (w[1] - u[1]) * (v[1] - w[1])
    dos_trechos, muda_a_secao = tv.ao_unir(fica, sai, depois, invertida)
    reto = abs(cruz) <= pg.TOL * max(math.dist(u, w), math.dist(w, v), 1.0) and escalar > 0 and not muda_a_secao
    if reto:
        del pontos[k]
    ponta_sai_ini = sai.engaste_fim if invertida else sai.engaste_inicio
    ponta_sai_fim = sai.engaste_inicio if invertida else sai.engaste_fim
    campos = {"pontos": pontos, **tv.fechar_uniao(dos_trechos, k if reto else None),
              "engaste_inicio": fica.engaste_inicio if depois else ponta_sai_ini,
              "engaste_fim": ponta_sai_fim if depois else fica.engaste_fim,
              "apoios": list(dict.fromkeys(i for i in (*fica.apoios, *sai.apoios) if i not in (fica.id, sai.id)))}
    from estructo.modelo import articulacao_trecho as at
    da_que_fica = (lf, fica.articulacoes, fica.fixidez_inicio, fica.fixidez_fim)
    da_que_sai = ((ls, at.ao_contrario(sai.articulacoes, ls), sai.fixidez_fim, sai.fixidez_inicio) if invertida else
                  (ls, sai.articulacoes, sai.fixidez_inicio, sai.fixidez_fim))
    campos |= at.ao_unir(edificio, pav_a, *((da_que_fica, da_que_sai) if depois else (da_que_sai, da_que_fica)), pontos,
                         (fica.id, sai.id))
    dentes = [((v.dente_inicio_c, v.dente_inicio_h), (v.dente_fim_c, v.dente_fim_h), v.dente_so_nas_pontas)
              for v in (fica, sai)]
    if invertida:
        dentes[1] = (dentes[1][1], dentes[1][0], dentes[1][2])
    campos |= _dentes_da_uniao(*(dentes if depois else dentes[::-1]),
                               no_meio=_dentes_no_meio(edificio, fica) or _dentes_no_meio(edificio, sai))
    cargas = (fica.cargas_3d, lf), (c3.invertidas(sai.cargas_3d, ls) if invertida else sai.cargas_3d, ls)              # MET.35
    campos["cargas_3d"] = c3.unir(*cargas[0], *cargas[1]) if depois else c3.unir(*cargas[1], *cargas[0])
    campos["flambagem"] = flambagem.juntos((fica.flambagem, sai.flambagem))              # MET.35d
    alterados = list(alterar(edificio, fica.id, **campos).alterados)
    pav = next(p for p in edificio.pavimentos if p.id == pav_a)
    for furo in pav.furos_viga:
        if furo.viga_id == fica.id and not depois:
            alterados.extend(alterar(edificio, furo.id, posicao=furo.posicao + ls).alterados)
        elif furo.viga_id == sai.id:
            s = ls - furo.posicao if invertida else furo.posicao
            alterados.extend(alterar(edificio, furo.id, viga_id=fica.id, posicao=(lf + s) if depois else s).alterados)
    for _p, c in cs.hospedados(edificio, (fica.id, sai.id)):
        if c.hospedeiro_id == sai.id:
            s = ls - c.posicao if invertida else c.posicao
            lado = {cs.ESQUERDA: cs.DIREITA, cs.DIREITA: cs.ESQUERDA}[c.lado] if invertida else c.lado
            alterados.extend(alterar(edificio, c.id, hospedeiro_id=fica.id, posicao=(lf + s) if depois else s,
                                     lado=lado).alterados)
        elif not depois:
            alterados.extend(alterar(edificio, c.id, posicao=c.posicao + ls).alterados)
    troca = lambda ids: list(dict.fromkeys(fica.id if i == sai.id else i for i in ids))    # noqa: E731
    for outra in pav.vigas:
        if outra.id in (fica.id, sai.id):
            continue
        # revisor J.15j (obs. 3): também nas exceções H.3 de apoios das ocorrências
        excecoes = {k: ({**c, "apoios": troca(c["apoios"])} if isinstance(c.get("apoios"), list) else c)
                    for k, c in (outra.excecoes or {}).items()}
        if sai.id in outra.apoios or excecoes != (outra.excecoes or {}):
            alterados.extend(alterar(edificio, outra.id, apoios=troca(outra.apoios), excecoes=excecoes).alterados)
    for laje in pav.lajes:
        if sai.id in laje.vigas_contorno:
            novos = list(dict.fromkeys(fica.id if i == sai.id else i for i in laje.vigas_contorno))
            alterados.extend(alterar(edificio, laje.id, vigas_contorno=novos).alterados)
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav_a, (fica.id, sai.id)))
    _t, _p, indice, _o = localizar(edificio, sai.id)
    apagado = Entrada(sai.id, "Viga", pav_a, indice, sai)
    return Diferenca(f"Unir {fica.nome} e {sai.nome} em {fica.nome}", edificio.id, alterados=tuple(alterados),
                     apagados=(apagado,))


def _lados_da_viga(viga, trecho: int) -> tuple[float, float]:
    """Deslocamentos das duas faces do trecho em relação ao eixo, pela normal à esquerda do sentido (mesma convenção de
    `geometria.solidos.faixa_viga`): (direita, esquerda). A largura e a excentricidade do trecho valem sobre as da viga."""
    from estructo.modelo.trechos_viga import secao_do_trecho
    secao = secao_do_trecho(viga, trecho)
    b, e = secao["b"], secao["exc"]
    if viga.alinhamento == "Face superior":
        return (-b + e, e)
    if viga.alinhamento == "Face inferior":
        return (e, b + e)
    return (-b / 2 + e, b / 2 + e)


ANGULO_PARALELO = math.radians(1.0)      # tolerância para "face paralela" no Ajustar face (hipótese, 1°)


def ajustar_face(edificio, ident: str, ponto_viga, aresta) -> Diferenca:
    """J.15k (pedido de 11/11/2026 02h07): leva a face da viga mais perto de `ponto_viga` (o clique na viga) para a reta
    da `aresta` (a face do outro elemento mais perto do segundo clique). A viga inteira anda na direção normal ao trecho
    clicado, sem mudar a largura, a excentricidade nem o comprimento; o resto da geometria acompanha. A face precisa ser
    paralela ao trecho (até 1°); senão, recusa. Cotas amarradas à viga ficam soltas onde estavam (como no J.15i)."""
    tipo, pav_id, _i, viga = localizar(edificio, ident)
    if tipo != "Viga":
        raise ComandoRecusado(f"{viga.nome} não é uma viga")
    _sem_excecao_de_eixo(viga)
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    trechos = [(k, a, b) for k, (a, b) in enumerate(zip(pontos, pontos[1:])) if math.dist(a, b) > pg.TOL]
    if not trechos:
        raise ComandoRecusado("viga sem eixo")
    px, py = map(float, ponto_viga)

    def dist_trecho(t):
        _k, (ax, ay), (bx, by) = t
        dx, dy = bx - ax, by - ay
        u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - ax - u * dx, py - ay - u * dy)
    indice, (ax, ay), (bx, by) = min(trechos, key=dist_trecho)
    comp = math.hypot(bx - ax, by - ay)
    d = ((bx - ax) / comp, (by - ay) / comp)
    n = (-d[1], d[0])
    (qx, qy), (rx, ry) = (tuple(map(float, q)) for q in aresta)
    ca = math.hypot(rx - qx, ry - qy)
    if ca <= pg.TOL:
        raise ComandoRecusado("face sem comprimento")
    if abs(d[0] * (ry - qy) - d[1] * (rx - qx)) / ca > math.sin(ANGULO_PARALELO):
        raise ComandoRecusado("a face escolhida não é paralela à viga")
    t_clique = (px - ax) * n[0] + (py - ay) * n[1]
    face = min(_lados_da_viga(viga, indice), key=lambda s_: abs(s_ - t_clique))
    t_alvo = (qx - ax) * n[0] + (qy - ay) * n[1]
    delta = t_alvo - face
    if abs(delta) <= pg.TOL:
        raise ComandoRecusado("a face já está alinhada")
    novos = [(x + n[0] * delta, y + n[1] * delta) for x, y in pontos]
    alterados = list(alterar(edificio, ident, pontos=novos).alterados)
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (ident,)))
    return Diferenca(f"Ajustar face de {viga.nome} ({delta * 100:+.1f} cm)", edificio.id, alterados=tuple(alterados))


def _intersecao_de_retas(a, b, c, d):
    """Interseção das retas ab e cd (ou None se paralelas)."""
    r = (b[0] - a[0], b[1] - a[1])
    q = (d[0] - c[0], d[1] - c[1])
    den = r[0] * q[1] - r[1] * q[0]
    if abs(den) <= 1e-12 * max(1.0, math.hypot(*r) * math.hypot(*q)):
        return None
    t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / den
    return (a[0] + r[0] * t, a[1] + r[1] * t)


def _ponta_que_anda(pontos, k: int, alvo) -> bool:
    """A ponta k (0 ou −1) pode ir até `alvo` sem o trecho final virar ao contrário ou sumir."""
    fim, antes = (pontos[0], pontos[1]) if k == 0 else (pontos[-1], pontos[-2])
    return ((alvo[0] - antes[0]) * (fim[0] - antes[0]) + (alvo[1] - antes[1]) * (fim[1] - antes[1])) > pg.TOL


def viga_x_viga(edificio, id1: str, ponto1, id2: str, ponto2, distancia_maxima: float = 0.50) -> Diferenca:
    """J.15o (pedido de 11/11/2026 02h20; referência: TQS V22, Modelador, comando "Viga x viga"). A ponta da viga 1 mais
    perto de `ponto1` vai até o cruzamento do trecho final dela com o trecho da viga 2 mais perto de `ponto2` (retas
    dos eixos), estendendo ou cortando, com nó coincidente (canto em L, como o fillet de raio zero). Só as coordenadas
    das pontas mudam: alinhamento e excentricidade ficam. A viga 2 também tem a ponta levada ao cruzamento quando a
    ponta mais perto dele está a até `distancia_maxima`; senão o cruzamento precisa cair no trecho dela (encontro em
    T) e ela fica como está. A ponta da viga 1 só anda até `distancia_maxima` (critério de fôrmas, 50 cm no TQS)."""
    t1, pav1, _a, v1 = localizar(edificio, id1)
    t2, pav2, _b, v2 = localizar(edificio, id2)
    if t1 != "Viga" or t2 != "Viga" or id1 == id2:
        raise ComandoRecusado("escolha duas vigas diferentes")
    if pav1 != pav2:
        raise ComandoRecusado("as vigas precisam estar na mesma planta")
    _sem_excecao_de_eixo(v1)
    _sem_excecao_de_eixo(v2)
    p1 = [tuple(map(float, q)) for q in v1.pontos]
    p2 = [tuple(map(float, q)) for q in v2.pontos]
    if len(p1) < 2 or len(p2) < 2:
        raise ComandoRecusado("viga sem eixo")
    k1 = 0 if math.dist(p1[0], ponto1) <= math.dist(p1[-1], ponto1) else -1
    a1, b1 = (p1[1], p1[0]) if k1 == 0 else (p1[-2], p1[-1])
    trechos2 = list(zip(p2, p2[1:]))
    j = min(range(len(trechos2)), key=lambda i: pg.distancia_ponto_segmento(ponto2, *trechos2[i]))
    a2, b2 = trechos2[j]
    cruz = _intersecao_de_retas(a1, b1, a2, b2)
    if cruz is None:
        raise ComandoRecusado("as vigas são paralelas: não há cruzamento")
    cruz = (round(cruz[0], 9) + 0.0, round(cruz[1], 9) + 0.0)   # sem ruído de ponto flutuante (nm)
    dmax = float(distancia_maxima) + pg.TOL
    if math.dist(p1[k1], cruz) > dmax:
        raise ComandoRecusado(f"a ponta de {v1.nome} está a mais de {distancia_maxima * 100:.0f} cm do cruzamento")
    if not _ponta_que_anda(p1, k1, cruz):
        raise ComandoRecusado(f"{v1.nome} ficaria sem o trecho final")
    novos1 = list(p1)
    novos1[k1] = cruz
    alterados = list(alterar(edificio, id1, pontos=novos1).alterados)
    pontas2 = [k for k, i in ((0, 0), (-1, len(trechos2) - 1)) if i == j]
    k2 = min(pontas2, key=lambda k: math.dist(p2[k], cruz)) if pontas2 else None
    if k2 is not None and math.dist(p2[k2], cruz) <= dmax:
        if not _ponta_que_anda(p2, k2, cruz):
            raise ComandoRecusado(f"{v2.nome} ficaria sem o trecho final")
        if math.dist(p2[k2], cruz) > pg.TOL:
            novos2 = list(p2)
            novos2[k2] = cruz
            alterados.extend(alterar(edificio, id2, pontos=novos2).alterados)
    elif pg.distancia_ponto_segmento(cruz, a2, b2) > pg.TOL:
        raise ComandoRecusado(f"o cruzamento fica fora de {v2.nome} e longe da ponta dela")
    if all(math.dist(e.antes.pontos[i], e.depois.pontos[i]) <= pg.TOL
           for e in alterados for i in range(len(e.antes.pontos))):
        raise ComandoRecusado("as pontas já estão no cruzamento")
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav1, tuple(e.id for e in alterados)))
    return Diferenca(f"Viga × viga: {v1.nome} e {v2.nome}", edificio.id, alterados=tuple(alterados))


def inverter_vigas(edificio, ids: Iterable[str]) -> Diferenca:
    """J.15h (pedido de 11/11/2026 02h01): inverter o sentido da viga gira o título e a dimensão 180° (lidos do outro
    lado); de novo, volta. Só o desenho muda: o eixo, as cargas, os furos e os engastes ficam como estão."""
    alterados = []
    nomes = []
    for ident in ids:
        tipo, _pav, _i, obj = localizar(edificio, ident)
        if tipo != "Viga":
            continue
        # revisor J.15h (obs. 5): o título movido à mão voltaria do outro lado com o mesmo deslocamento; volta ao automático
        alterados.extend(alterar(edificio, ident, titulo_invertido=not obj.titulo_invertido, deslocamento_titulo=None,
                                 deslocamento_dimensao=None).alterados)
        nomes.append(obj.nome)
    if not alterados:
        raise ComandoRecusado("escolha uma ou mais vigas para inverter o sentido")
    return Diferenca(f"Inverter o sentido de {', '.join(nomes)}", edificio.id, alterados=tuple(alterados))


def alternar_cota_parametrica(edificio, ident: str) -> Diferenca:
    """J.15g1 (pedido de 11/11/2026 01h56): clique no cadeado da cota. Fechado → aberto: as âncoras saem e a cota fica
    onde está (pontos resolvidos agora). Aberto → fechado: os pontos medidos que estão num vértice de pilar ou viga se
    amarram a ele; sem nenhum, recusa (a cota paramétrica precisa estar vinculada a um vértice). Elos da mesma cota
    contínua (`cadeia`) trocam juntos (Eng. Rodrigo, 11/11/2026 00h04): o estado da clicada decide; ao amarrar, os elos
    sem vértice ficam comuns, e só recusa se nenhum elo tiver vértice."""
    from estructo.desenho.cotas import MEDIDOS_COTA, TIPOS_COTA, ancora_no_ponto, mapa_de_ancoras
    tipo, pav_id, _i, cota = localizar(edificio, ident)
    if tipo != "DesenhoPlanta" or cota.tipo not in TIPOS_COTA:
        raise ComandoRecusado(f"{cota.nome} não é uma cota")
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    elos = [d for d in pav.desenhos if cota.cadeia and d.cadeia == cota.cadeia and d.tipo in TIPOS_COTA] or [cota]
    nomes = cota.nome if len(elos) == 1 else f"a cadeia de {cota.nome} ({len(elos)} cotas)"
    difs = []
    if any(cota.ancoras):
        for d in elos:
            if any(d.ancoras):
                pontos = [tuple(q) for q in _pontos_atuais_da_cota(edificio, pav_id, d)]
                difs.append(alterar(edificio, d.id, ancoras=[], pontos=pontos))
        return Diferenca(f"Soltar {nomes} (cota comum)", edificio.id,
                         alterados=tuple(e for dif in difs for e in dif.alterados))
    mapa = mapa_de_ancoras(edificio, pav)
    for d in elos:
        if any(d.ancoras):
            continue
        ancoras = [ancora_no_ponto(mapa, tuple(q)) for q in d.pontos[:MEDIDOS_COTA[d.tipo]]]
        if any(ancoras):
            difs.append(alterar(edificio, d.id, ancoras=ancoras))
    if not difs:
        raise ComandoRecusado(f"{cota.nome}: nenhum ponto medido está num vértice de pilar ou viga")
    return Diferenca(f"Amarrar {nomes} (cota paramétrica)", edificio.id,
                     alterados=tuple(e for dif in difs for e in dif.alterados))


def _ancora_copiada(ancora: str, mapa: dict) -> str:
    if not ancora:
        return ""
    ident, resto = ancora.split("|", 1)
    return f"{mapa[ident]}|{resto}" if ident in mapa else ""


def _reancorar(edificio, ids: Iterable[str], dif: Diferenca, transformar: Callable) -> Diferenca:
    """Cotas paramétricas depois de girar ou espelhar (revisor J.12): a transformação muda a numeração dos vértices
    (o espelho inverte o sentido do contorno e o eixo da viga), então a âncora é refeita pela geometria. O ponto onde
    o vértice estava vai pela transformação e a cota amarra no vértice que está lá depois; sem vértice lá, solta-se
    nesse ponto. Vale para as cotas da diferença e para as que ficaram mas medem um elemento transformado."""
    from estructo.desenho.cotas import ancora_no_ponto, mapa_de_ancoras
    origem = list(dict.fromkeys(ids))
    if dif.criados and len(dif.criados) == len(origem):      # cópias (copiar mantém a ordem da seleção)
        de_volta = {e.id: o for e, o in zip(dif.criados, origem)}
    else:
        de_volta = {e.id: e.id for e in dif.alterados}
    transformados = set(de_volta)
    if not any(isinstance(getattr(e, "objeto", None) or getattr(e, "depois", None), (el.Viga, el.Pilar))
               for e in (*dif.criados, *dif.alterados)):
        return dif                                          # sem elemento estrutural, nenhuma âncora muda de vértice
    clone = copy.deepcopy(edificio)
    aplicar(clone, dif)
    mapas_antes = {p.id: mapa_de_ancoras(edificio, p) for p in edificio.pavimentos}
    mapas_depois = {p.id: mapa_de_ancoras(clone, p) for p in clone.pavimentos}
    na_dif = {e.id: e for e in dif.alterados}
    criados = {e.id: e.objeto for e in dif.criados}
    extras = []
    for pav in clone.pavimentos:
        for cota in pav.desenhos:
            if not any(cota.ancoras):
                continue
            alvo = criados.get(cota.id) or (na_dif[cota.id].depois if cota.id in na_dif else None)
            novas, pontos, mudou = list(cota.ancoras), list(cota.pontos), False
            for i, chave in enumerate(cota.ancoras):
                ident = chave.split("|", 1)[0] if chave else ""
                if ident not in transformados:
                    continue
                antiga = f"{de_volta[ident]}|{chave.split('|', 1)[1]}"
                antes = mapas_antes.get(pav.id, {}).get(antiga)
                if antes is None:
                    continue
                destino = transformar(antes)
                depois_mapa = {k: q for k, q in mapas_depois.get(pav.id, {}).items() if k.startswith(ident + "|")}
                novas[i] = ancora_no_ponto(depois_mapa, destino)
                pontos[i] = destino
                mudou = True
            if not mudou:
                continue
            if alvo is not None:
                alvo.ancoras, alvo.pontos = novas, pontos
            else:                                           # a cota ficou; o elemento que ela mede foi transformado
                tipo, pav_id, _, original = localizar(edificio, cota.id)
                depois = copy.deepcopy(original)
                depois.ancoras, depois.pontos = novas, pontos
                extras.append(Entrada(cota.id, tipo, pav_id, antes=copy.deepcopy(original), depois=depois))
    if not extras:
        return dif
    return dataclasses_replace(dif, alterados=dif.alterados + tuple(extras))


def _orientacao_girada(orientacao: str, graus: float) -> str:
    """Cota linear depois de girar (revisor J.12): a 90° ou 270° troca horizontal e vertical; a 0° ou 180° fica;
    em outro ângulo volta a ser decidida pela posição (nunca some por medir zero)."""
    if not orientacao:
        return ""
    resto = graus % 180.0
    if min(resto, 180.0 - resto) < 1e-6:
        return orientacao
    if abs(resto - 90.0) < 1e-6:
        return "vertical" if orientacao == "horizontal" else "horizontal"
    return ""


_CANTO_ESPELHADO = {"Centro": "Centro", "Canto 1": "Canto 4", "Canto 4": "Canto 1", "Canto 2": "Canto 3",
                    "Canto 3": "Canto 2"}


_CANTO_U_GIRADO = {"Centro": "Centro", "Canto 1": "Canto 3", "Canto 3": "Canto 1", "Canto 2": "Canto 4",
                   "Canto 4": "Canto 2"}


def _refletor(a, b):
    """Reflexão pela reta a→b (Ref = R(2θ)·diag(1, −1)): devolve (ponto, vetor, θ)."""
    ax, ay = float(a[0]), float(a[1])
    th = math.atan2(b[1] - ay, b[0] - ax)
    c2, s2 = math.cos(2 * th), math.sin(2 * th)
    c2, s2 = (round(c2) if abs(c2 - round(c2)) < 1e-12 else c2), (round(s2) if abs(s2 - round(s2)) < 1e-12 else s2)

    def vetor(v):
        return (c2 * v[0] + s2 * v[1], s2 * v[0] - c2 * v[1])

    def ponto(p):
        u = vetor((p[0] - ax, p[1] - ay))
        return (ax + u[0] + 0.0, ay + u[1] + 0.0)      # + 0.0 tira o −0,0
    return ponto, vetor, th


def _espelhar_objeto(obj: Any, a, b) -> None:
    """Espelha o elemento pela reta a→b no lugar. Pilar: o ponto de inserção refletido, ângulo 2θ − α e o canto fixo
    trocado (u, v) → (u, −v) no sistema local (Ref·R(α) = R(2θ − α)·diag(1, −1)); polígono refletido como vetores.
    Viga: os pontos refletidos em ordem inversa, para o lado esquerdo (alinhamento pela face, excentricidade) seguir
    o espelho. Laje, abertura e bordo: os pontos refletidos. Deslocamento do título: vetor refletido."""
    ponto, vetor, th = _refletor(a, b)
    eixos = c3.eixos_da_peca(obj)                       # MET.35: antes de mudar
    if isinstance(obj, bm.BarraMetalica):               # MET.20c
        bm.transformar_em_planta(obj, ponto, espelho=True)
    elif isinstance(obj, nm.NoMetalico):                # MET.20g
        nm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, c3.CargaDePlano):              # MET.35
        c3.transformar_em_planta(obj, ponto)
    elif isinstance(obj, ConjuntoMetalico):             # MET.20d
        cjm.transformar_em_planta(obj, ponto, espelho=True)
    elif isinstance(obj, lgm.LigacaoMetalica):          # MET.28
        lgm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, ps.NOVOS):                     # MET.25
        ps.transformar_em_planta(obj, ponto)
    elif isinstance(obj, Sondagem):                     # P.17f: só o ponto
        obj.x, obj.y = ponto((obj.x, obj.y))
    elif isinstance(obj, el.Pilar):
        obj.x, obj.y = ponto((obj.x, obj.y))
        obj.topo_dx, obj.topo_dy = vetor((obj.topo_dx, obj.topo_dy))          # D-576: o topo do inclinado
        obj.angulo = (2 * th - obj.angulo) % (2 * math.pi)
        obj.insercao = _CANTO_ESPELHADO.get(obj.insercao, obj.insercao)
        for lc in obj.lances:
            if lc.poligono:
                lc.poligono = [vetor(v) for v in lc.poligono]
        if obj.forma == "Em L" and any(lc.abas for lc in obj.lances):
            # K.2e3: o L espelhado em v (u, v) → (u, −v) tem as abas no canto refletido do mesmo jeito que a inserção
            obj.canto_abas = _CANTO_ESPELHADO.get(obj.canto_abas, obj.canto_abas)
        elif obj.forma == "Em T" and any(lc.abas for lc in obj.lances):
            # pilar em T: espelhado em v a mesa iria para baixo; girado de π é o mesmo T (simétrico em u), mesa em cima
            obj.angulo = (obj.angulo + math.pi) % (2 * math.pi)
            obj.insercao = _CANTO_U_GIRADO.get(obj.insercao, obj.insercao)
        elif obj.forma == "Em U" and any(lc.abas for lc in obj.lances):
            # K.2e3: a alma do U fica no v local mínimo; espelhado em v ela iria para cima. Com o eixo local girado de π
            # (q → −q) o mesmo contorno é o U espelhado em u: alma embaixo e as abas da esquerda e da direita trocadas.
            # Na caixa, o canto (fx, fy) do sistema espelhado vira (−fx, −fy) no girado: Canto 1 ↔ 3, Canto 2 ↔ 4.
            obj.angulo = (obj.angulo + math.pi) % (2 * math.pi)
            obj.insercao = _CANTO_U_GIRADO.get(obj.insercao, obj.insercao)
            for lc in obj.lances:
                if lc.abas and len(lc.abas) == 3:
                    lc.abas = [lc.abas[0], lc.abas[2], lc.abas[1]]
    elif isinstance(obj, el.Viga):
        obj.pontos = [ponto(p) for p in reversed(obj.pontos)]
        # a ordem inversa troca as pontas: o engaste segue a ponta física (revisor M1); também nas exceções (H.3)
        obj.engaste_inicio, obj.engaste_fim = obj.engaste_fim, obj.engaste_inicio
        # PRE.4b: o dente segue a ponta física; a aba do L continua do mesmo lado (espelhar e inverter se anulam)
        for medida in ("c", "h"):
            ini, fim = f"dente_inicio_{medida}", f"dente_fim_{medida}"
            v0, v1 = getattr(obj, ini), getattr(obj, fim)
            setattr(obj, ini, v1)
            setattr(obj, fim, v0)
            for exc in obj.excecoes.values():
                if isinstance(exc, dict) and {ini, fim} & set(exc):
                    exc[ini], exc[fim] = exc.get(fim, v1), exc.get(ini, v0)
        from estructo.modelo.trechos_viga import ao_espelhar
        ao_espelhar(obj)
        # AT.1 (D-2290) e PRE.6e: a articulação e o engaste parcial seguem o apoio físico
        from estructo.modelo.articulacao_trecho import ao_contrario
        total = pg.comprimento(obj.pontos)
        obj.articulacoes = ao_contrario(obj.articulacoes, total)
        obj.fixidez_inicio, obj.fixidez_fim = obj.fixidez_fim, obj.fixidez_inicio
        for exc in obj.excecoes.values():
            if not isinstance(exc, dict):
                continue
            for ini, fim in (("engaste_inicio", "engaste_fim"), ("fixidez_inicio", "fixidez_fim")):
                trocados = {b: exc.pop(a) for a, b in ((ini, fim), (fim, ini)) if exc.get(a) is not None}
                exc.update(trocados)
            if exc.get("articulacoes"):
                exc["articulacoes"] = ao_contrario(exc["articulacoes"], pg.comprimento(exc["pontos"]) if exc.get("pontos") else total)
    elif isinstance(obj, el.Laje):
        em_planta.transformar_laje(obj, ponto, vetor, espelhada=True)
    elif isinstance(obj, Piscina):
        em_planta.transformar_piscina(obj, ponto, vetor)
    elif isinstance(obj, el.ImpactoPilar):               # a direção do tráfego
        obj.angulo = (math.degrees(2 * th) - obj.angulo) % 360.0
    elif isinstance(obj, (el.Abertura,)):
        obj.contorno = [ponto(p) for p in obj.contorno]
    elif isinstance(obj, (el.FechamentoBordo, el.Eixo, el.Escada, el.CargaPontual, el.CargaCobertura,
                          el.CargaReservatorio, el.CargaEmpuxo, Parede, el.AlinhamentoAlvenaria, pl.CaboLaje, pl.LinhaCotagemCabos)):     # K.9b1, D-470, 07/12/2026
        obj.pontos = [ponto(p) for p in obj.pontos]
        if isinstance(obj, el.Escada) and obj.lado_viga in el.LADOS_VIGA_ESCADA:
            # K.10c: com pé → topo mantido, o espelho troca a esquerda e a direita (a viga do balanço vai junto)
            obj.lado_viga = "Direito" if obj.lado_viga == "Esquerdo" else "Esquerdo"
        if isinstance(obj, el.Escada) and obj.giro in el.GIROS_ESCADA:            # K.9d4
            obj.giro = "Direita" if obj.giro == "Esquerda" else "Esquerda"
    elif isinstance(obj, Muro):        # P.6c1: o espelho troca esquerda e direita; o aterro vai junto com a linha
        obj.pontos = [ponto(p) for p in obj.pontos]
        obj.lado_aterro = "Direito" if obj.lado_aterro == "Esquerdo" else "Esquerdo"
    elif isinstance(obj, pl.RegiaoProtensaoUniforme):
        # LP.1a (Espelhar RPU): a linha refletida mantém o sentido (início e fim, logo a ancoragem); o espelho troca a
        # esquerda e a direita, então a faixa e as bordas laterais trocam de lado para cobrir a região refletida
        obj.pontos = [ponto(p) for p in obj.pontos]
        troca = {"Esquerda": "Direita", "Direita": "Esquerda"}
        obj.alinhamento = troca.get(obj.alinhamento, obj.alinhamento)
        obj.borda_esquerda, obj.borda_direita = obj.borda_direita, obj.borda_esquerda
        obj.hiperestatico_calculado = False
    elif isinstance(obj, pl.RegiaoTransferenciaEsforcos):
        obj.contorno = [ponto(p) for p in obj.contorno]
        obj.angulo_projecao = -obj.angulo_projecao + 0.0      # medido da perpendicular à RPU
    elif isinstance(obj, CortinaEstacas):   # P.6h1: como o muro
        obj.pontos = [ponto(p) for p in obj.pontos]
        obj.lado_contido = "Direito" if obj.lado_contido == "Esquerdo" else "Esquerdo"
    elif isinstance(obj, el.Sapata):
        # P.6i1: como o bloco, Ref·R(α) = R(2θ − α)·diag(1, −1): contorno local v → −v, em ordem inversa
        obj.origem = ponto(obj.origem)
        obj.angulo = (2 * th - obj.angulo) % (2 * math.pi)
        obj.contorno = [(u, -v) for u, v in reversed(obj.contorno)]
        obj.lado_divisa = {"Abaixo": "Acima", "Acima": "Abaixo"}.get(obj.lado_divisa, obj.lado_divisa)      # MET.20s
        for viga in obj.vigas_rigidez:
            if viga.direcao == "x":
                viga.posicao = -viga.posicao
    elif isinstance(obj, el.Tubulao):
        obj.origem = ponto(obj.origem)
        obj.angulo = (2 * th - obj.angulo) % (2 * math.pi)
    elif isinstance(obj, el.BlocoEstacas):
        # Q.2b: Ref·R(α) = R(2θ − α)·diag(1, −1): a origem refletida, o ângulo 2θ − α e o local espelhado em v
        # (contorno e cabeças das estacas v → −v, na ordem inversa para o contorno seguir anti-horário; azimute β → −β)
        import dataclasses
        obj.origem = ponto(obj.origem)
        obj.angulo = (2 * th - obj.angulo) % (2 * math.pi)
        obj.contorno = [(u, -v) for u, v in reversed(obj.contorno)]
        obj.estacas = [dataclasses.replace(e, y=-e.y, azimute=(-e.azimute) % 360.0) for e in obj.estacas]
    elif isinstance(obj, ObjetoVolumetria):
        # N.3: Ref·R(α) = R(2θ − α)·diag(1, −1). Caixa, cilindro e cone são simétricos em y local (o diag some);
        # a extrusão leva o diag no contorno local; a revolução troca o arco [0, Θ] por [−Θ, 0], que é o mesmo arco
        # começando em 2θ − α − Θ (sem diag)
        obj.origem = ponto(obj.origem)
        if obj.tipo == "Revolução":
            obj.angulo = (2 * th - obj.angulo - obj.angulo_revolucao) % (2 * math.pi)
        else:
            obj.angulo = (2 * th - obj.angulo) % (2 * math.pi)
        if obj.tipo == "Extrusão":
            obj.contorno = [(x + 0.0, -y + 0.0) for x, y in obj.contorno]
        if obj.tipo == "Varredura":                      # N.2c: o caminho leva o diag; a esquerda vira direita (u → −u)
            if obj.em_pe:                                # MET.33b: em pé, o y local é o −v da seção; o caminho fica
                obj.secao = [(u, -v + 0.0) for u, v in obj.secao]
            else:
                obj.caminho = [(x + 0.0, -y + 0.0) for x, y in obj.caminho]
                obj.secao = [(-u + 0.0, v) for u, v in obj.secao]
        for op in obj.operandos:                         # N.5: o diag(1, −1) nos operandos é o espelho pelo x local
            _espelhar_objeto(op, (0.0, 0.0), (1.0, 0.0))
    elif isinstance(obj, el.DesenhoPlanta):              # J.3h: o texto continua legível (não espelha as letras)
        obj.pontos = [ponto(p) for p in obj.pontos]
        if obj.tipo == "Cota linear":                    # a reflexão leva a direção 0° para 2θ
            obj.orientacao = _orientacao_girada(obj.orientacao, math.degrees(2 * th))
        if obj.tipo in ("Texto", "Nota", "Detalhe"):     # a direção do texto é refletida: 2θ − α, virada 180° se
            a_ = (2 * th - obj.angulo) % (2 * math.pi)  # ficaria de cabeça para baixo; a âncora fica (D-46)
            if math.pi / 2 + 1e-9 < a_ < 3 * math.pi / 2 - 1e-9:
                a_ = (a_ - math.pi) % (2 * math.pi)
            obj.angulo = 0.0 if min(a_, 2 * math.pi - a_) < 1e-12 else a_
    for campo in ("deslocamento_titulo", "deslocamento_dimensao", "deslocamento_titulo_nascimento"):    # vetores
        d = getattr(obj, campo, None)
        if d is not None:
            setattr(obj, campo, vetor(d))
    if getattr(obj, "marcas_nivel", None):               # marcas de nível: deslocamentos do centroide, como o título
        obj.marcas_nivel = [vetor(m) for m in obj.marcas_nivel]
    c3.girar_com_a_peca(obj, eixos, vetor, espelho=True)


def _com_as_cantoneiras(comando):
    """AS.9u4: por último, porque a macro das terças lança as barras de novo no fim do espelho."""
    @functools.wraps(comando)
    def feito(edificio, *args, **kwargs) -> Diferenca:
        return lgm.refazer_no_espelho(edificio, comando(edificio, *args, **kwargs))
    return feito


@_com_as_cantoneiras
@_com_as_paredes
def espelhar(edificio, ids: Iterable[str], a, b, apagar_originais: bool = False,
             nomear: Callable[[Any, list[str]], str] | None = None) -> Diferenca:
    """Espelhar a seleção pela reta de a a b (pedido de 09/11/2026 22h34). Sem apagar os originais: cópias
    espelhadas (como `copiar`, com IDs e títulos novos); apagando: os próprios elementos vão para o outro lado."""
    if math.dist(a, b) <= 1e-9:
        raise ComandoRecusado("o eixo de simetria precisa de dois pontos diferentes")
    refletir = _refletor(a, b)[0]
    from estructo.modelo import enchimentos as en
    cubetas, ids = en.separar(ids)                 # P.14b: cubetas espelhadas dentro da laje delas
    das_cubetas = tuple(en.entradas_transformar(edificio, cubetas, lambda p: en._refletir(p, a, b),
                                                not apagar_originais, fora=ids))
    if not ids:
        return Diferenca(f"Espelhar {len(das_cubetas)} elemento(s)", edificio.id, alterados=das_cubetas)
    if not apagar_originais:
        # o consolo escolhido sem o dono não tem para onde ir e fica de fora da cópia
        donos = set(ids)
        ids = [i for i in _com_consolos(edificio, ids) if not isinstance(o := localizar(edificio, i)[3], cs.Consolo)
               or o.hospedeiro_id in donos]
        if not ids:
            raise ComandoRecusado("o consolo se espelha junto com o pilar ou a viga dele")
        dif = copiar.__wrapped__(edificio, ids, 0.0, 0.0, nomear, assentar=False)
        for e in dif.criados:
            _espelhar_objeto(e.objeto, a, b)
            _excecoes_junto(e.objeto, lambda o: _espelhar_objeto(o, a, b))
        lgm.virar_recortes([e.objeto for e in dif.criados])                      # MET.34
        cjm.virar_guarda_corpos([e.objeto for e in dif.criados])
        vigas = {e.id: e.objeto for e in dif.criados if e.tipo == "Viga"}
        for e in dif.criados:
            if e.tipo == "FuroViga" and e.objeto.viga_id in vigas:         # como `_furos_espelhados`
                e.objeto.posicao = pg.comprimento(vigas[e.objeto.viga_id].pontos) - e.objeto.posicao
        _consolos_espelhados(edificio, ids, dif, _refletor(a, b)[2])
        _assentar_copias(edificio, list(ids), list(dif.criados), refletir)
        dif = _reancorar(edificio, ids, Diferenca(f"Espelhar {len(dif.criados)} elemento(s)", edificio.id,
                                                  criados=dif.criados), refletir)
        return dataclasses_replace(dif, alterados=dif.alterados + das_cubetas) if das_cubetas else dif
    alterados = []
    ids = list(dict.fromkeys([*ids, *cjm.inteiros(edificio, ids), *nm.das_barras(edificio, ids), *c3.planos_das_pecas(edificio, ids), *ps.acompanham(edificio, ids)]))   # MET.20d, 20g e 25
    ids = list(dict.fromkeys([*ids, *lgm.inteiras(edificio, ids)]))              # MET.28
    assentadas = _presas_no_painel(edificio, list(ids), refletir)
    soltas = _soltas(edificio, ids, "espelhar", assentadas)
    for ident in soltas:
        tipo, pav_id, _, obj = localizar(edificio, ident)
        depois = copy.deepcopy(obj)
        if isinstance(depois, el.DesenhoPlanta) and any(depois.ancoras):
            depois.pontos = _pontos_atuais_da_cota(edificio, pav_id, depois)
        if ident in assentadas:                     # 07/12/2026: o título num painel vazio leva a laje para ele
            depois = assentadas[ident]
        else:
            _espelhar_objeto(depois, a, b)
            _excecoes_junto(depois, lambda o: _espelhar_objeto(o, a, b))
        alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    lgm.virar_recortes([e.depois for e in alterados])                            # MET.34
    cjm.virar_guarda_corpos([e.depois for e in alterados])
    alterados = _guarda_corpos_da_central(edificio, _furos_espelhados(edificio, alterados))
    donos = {e.id: e for e in alterados}
    for pav_id, c in cs.hospedados(edificio, donos):     # P.12e1c: o consolo segue o lado do pilar ou da viga
        depois = copy.deepcopy(c)
        cs.espelhar_junto(depois, donos[c.hospedeiro_id].antes, donos[c.hospedeiro_id].depois, _refletor(a, b)[2])
        alterados = [e for e in alterados if e.id != c.id]
        alterados.append(Entrada(c.id, "Consolo", pav_id, antes=copy.deepcopy(c), depois=depois))
    alterados += [e for e in das_cubetas if e.id not in {x.id for x in alterados}]
    return _reancorar(edificio, soltas, Diferenca(f"Espelhar {len(alterados)} elemento(s)", edificio.id,
                                                  alterados=tuple(alterados)), refletir)


def _guarda_corpos_da_central(edificio, alterados: list) -> list:
    """AS.11i: o lado do guarda-corpo segue a escada de longarina central. Fora da seleção, as peças dele ficam onde estão, e o lado já é o da escada espelhada."""
    centrais, ja = cjm.das_centrais([e.depois for e in alterados]), {e.id for e in alterados}
    for c in edificio.conjuntos_metalicos if centrais else ():
        if c.tipo == cjm.GUARDA_CORPO and c.id not in ja and centrais.intersection(c.base):
            tipo, pav_id, _, obj = localizar(edificio, c.id)
            depois = copy.deepcopy(obj)
            cjm.trocar_lado_na_central(depois)
            alterados.append(Entrada(c.id, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    return alterados


def _furos_espelhados(edificio, alterados: list) -> list:
    """O furo é medido do primeiro ponto da viga, e a viga espelhada guarda os pontos na ordem inversa: a medida passa a ser da outra ponta."""
    vigas = {e.id: e.depois for e in alterados if e.tipo == "Viga"}
    saida = {e.id: e for e in alterados}
    for pav in edificio.pavimentos:
        for furo in pav.furos_viga:
            if furo.viga_id in vigas:
                entrada = saida.setdefault(furo.id, Entrada(furo.id, "FuroViga", pav.id, antes=copy.deepcopy(furo), depois=copy.deepcopy(furo)))
                entrada.depois.posicao = pg.comprimento(vigas[furo.viga_id].pontos) - furo.posicao
    return list(saida.values())


def _consolos_espelhados(edificio, ids, dif: Diferenca, giro) -> None:
    """P.12e1c: os consolos copiados com o pilar ou a viga passam para o lado refletido."""
    copias = {e.id: (localizar(edificio, i)[3], e.objeto) for i, e in zip(ids, dif.criados)}
    for e in dif.criados:
        if e.tipo == "Consolo":
            cs.espelhar_junto(e.objeto, *copias[e.objeto.hospedeiro_id], giro)


def _girar_objeto(obj: Any, centro, angulo: float, girar_secao: bool = True) -> None:
    """Gira o elemento de `angulo` (rad, anti-horário) em volta do centro: p' = c + R(φ)(p − c). Pilar: o ponto de
    inserção gira e, com `girar_secao`, o ângulo soma φ e o polígono gira como vetor (sem, a seção fica como estava,
    só transladada: "Girar elementos" desligado na matriz polar)."""
    cx, cy = float(centro[0]), float(centro[1])
    c, s_ = math.cos(angulo), math.sin(angulo)

    def vetor(v):
        return (c * v[0] - s_ * v[1], s_ * v[0] + c * v[1])

    def ponto(p):
        u = vetor((p[0] - cx, p[1] - cy))
        return (cx + u[0], cy + u[1])
    eixos = c3.eixos_da_peca(obj) if girar_secao else None                 # MET.35: antes de mudar
    if isinstance(obj, pcd.DetalhamentoMetalico):       # MET.22d
        pcd.girar(obj, centro, angulo)
    elif isinstance(obj, bm.BarraMetalica):             # MET.20c
        bm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, nm.NoMetalico):                # MET.20g
        nm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, c3.CargaDePlano):              # MET.35
        c3.transformar_em_planta(obj, ponto)
    elif isinstance(obj, ConjuntoMetalico):             # MET.20d
        cjm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, lgm.LigacaoMetalica):          # MET.28
        lgm.transformar_em_planta(obj, ponto)
    elif isinstance(obj, ps.NOVOS):                     # MET.25
        ps.transformar_em_planta(obj, ponto)
    elif isinstance(obj, VistaTrabalho):
        obj.origem = (*ponto(obj.origem[:2]), obj.origem[2])
        obj.u, obj.v = (*vetor(obj.u[:2]), obj.u[2]), (*vetor(obj.v[:2]), obj.v[2])
    elif isinstance(obj, VistaDesenho):                 # MET.22g
        transformar_vista(obj, ponto, vetor)
    elif isinstance(obj, Sondagem):                     # P.17f: só o ponto
        obj.x, obj.y = ponto((obj.x, obj.y))
    elif isinstance(obj, el.Pilar):
        obj.x, obj.y = ponto((obj.x, obj.y))
        obj.topo_dx, obj.topo_dy = vetor((obj.topo_dx, obj.topo_dy))          # D-576: o topo do inclinado
        if girar_secao:
            obj.angulo = (obj.angulo + angulo) % (2 * math.pi)
            for lc in obj.lances:
                if lc.poligono:
                    lc.poligono = [vetor(v) for v in lc.poligono]
    elif isinstance(obj, el.Viga):
        obj.pontos = [ponto(p) for p in obj.pontos]
    elif isinstance(obj, el.Laje):
        em_planta.transformar_laje(obj, ponto, vetor)
    elif isinstance(obj, Piscina):
        em_planta.transformar_piscina(obj, ponto, vetor)
    elif isinstance(obj, el.ImpactoPilar):               # a direção do tráfego
        obj.angulo = (obj.angulo + math.degrees(angulo)) % 360.0
    elif isinstance(obj, el.Abertura):
        obj.contorno = [ponto(p) for p in obj.contorno]
    elif isinstance(obj, (el.FechamentoBordo, el.Eixo, el.Escada, Muro, CortinaEstacas, el.CargaPontual,
                          el.CargaCobertura, el.CargaReservatorio, el.CargaEmpuxo, Parede,
                          el.AlinhamentoAlvenaria, pl.CaboLaje, pl.LinhaCotagemCabos)):     # K.9b1, P.6c1, P.6h1, D-461, D-464, D-470, 07/12/2026
        obj.pontos = [ponto(p) for p in obj.pontos]
    elif isinstance(obj, pl.RegiaoProtensaoUniforme):
        obj.pontos = [ponto(p) for p in obj.pontos]
        obj.hiperestatico_calculado = False
    elif isinstance(obj, pl.RegiaoTransferenciaEsforcos):
        obj.contorno = [ponto(p) for p in obj.contorno]
    elif isinstance(obj, (ObjetoVolumetria, el.BlocoEstacas, el.Sapata, el.Tubulao)):   # N.3, Q.2b, P.6i1: a origem gira
        obj.origem = ponto(obj.origem)
        if girar_secao:
            obj.angulo = (obj.angulo + angulo) % (2 * math.pi)
    elif isinstance(obj, el.DesenhoPlanta):              # J.3h: texto e nota giram junto
        obj.pontos = [ponto(p) for p in obj.pontos]
        if obj.tipo == "Cota linear":
            obj.orientacao = _orientacao_girada(obj.orientacao, math.degrees(angulo))
        if girar_secao and obj.tipo in ("Texto", "Nota", "Detalhe"):     # J.20: o detalhe gira inteiro
            obj.angulo = (obj.angulo + angulo) % (2 * math.pi)
    for campo in ("deslocamento_titulo", "deslocamento_dimensao", "deslocamento_titulo_nascimento"):
        d = getattr(obj, campo, None)
        if d is not None and girar_secao:
            setattr(obj, campo, vetor(d))
    if getattr(obj, "marcas_nivel", None) and girar_secao:
        obj.marcas_nivel = [vetor(m) for m in obj.marcas_nivel]
    c3.girar_com_a_peca(obj, eixos, vetor)


# --- P.2c: redefinir os detalhes típicos já inseridos ---------------------------------------------------------------
def detalhes_inseridos(edificio, detalhe_id: str) -> list[tuple[str, el.DesenhoPlanta]]:
    """(pavimento_id, desenho) de cada "Detalhe" inserido a partir do detalhe da biblioteca com esse id, na ordem dos
    pavimentos e dos desenhos."""
    saida = []
    for pav in edificio.pavimentos:
        for d in pav.desenhos:
            if d.tipo == "Detalhe" and isinstance(d.conteudo, dict) and d.conteudo.get("id") == detalhe_id:
                saida.append((pav.id, d))
    return saida


def _conteudo_normalizado(conteudo) -> dict | None:
    """O conteúdo como `para_dict` o escreve: depois de salvar e abrir o projeto, os pontos voltam como listas (revisão
    da P.2c); lido pelo `de_dict` e escrito de novo, os dois lados se comparam igual."""
    from estructo.desenho import detalhes_tipicos as dt
    try:
        return dt.para_dict(dt.de_dict(conteudo) if isinstance(conteudo, dict) else conteudo)
    except (dt.ArquivoInvalido, TypeError, ValueError):
        return None


def diferenca_do_inserido(desenho: el.DesenhoPlanta, detalhe) -> bool:
    """True quando o conteúdo ou o texto do inserido não são os do detalhe (a prévia mostra só esses como "muda"). O
    nome do inserido (DT1, DT2… da inserção) é dele e não entra na comparação."""
    return _conteudo_normalizado(desenho.conteudo) != _conteudo_normalizado(detalhe) or desenho.texto != detalhe.nome


def redefinir_detalhes(edificio, detalhe, ids: Iterable[str] | None = None) -> Diferenca:
    """P.2c (opcional para o usuário, com prévia): o conteúdo novo do detalhe e o texto (nome do detalhe) entram nos
    inseridos (todos ou os `ids`); nome do inserido, ponto de inserção, ângulo e o resto ficam. Um Ctrl+Z volta
    todos."""
    from estructo.desenho import detalhes_tipicos as dt
    pedidos = None if ids is None else set(ids)
    alvos = [(p, d) for p, d in detalhes_inseridos(edificio, detalhe.id) if pedidos is None or d.id in pedidos]
    if not alvos:
        raise ComandoRecusado(f"nenhum {detalhe.nome} inserido para redefinir")
    conteudo = dt.para_dict(detalhe)
    alterados = []
    for pav_id, d in alvos:
        if not diferenca_do_inserido(d, detalhe):
            continue
        depois = copy.deepcopy(d)
        depois.conteudo = copy.deepcopy(conteudo)
        depois.texto = detalhe.nome                     # o nome do inserido (DTn) fica
        alterados.append(Entrada(d.id, "DesenhoPlanta", pav_id, antes=copy.deepcopy(d), depois=depois))
    if not alterados:
        raise ComandoRecusado(f"nada muda: os inseridos já têm o conteúdo de {detalhe.nome}")
    return Diferenca(f"Redefinir {len(alterados)} {detalhe.nome}", edificio.id, alterados=tuple(alterados))


def _juntar(descricao: str, edificio, difs: Iterable[Diferenca]) -> Diferenca:
    """Várias cópias numa diferença só (um Ctrl+Z). Os índices de inserção seguem o tamanho das listas."""
    criados, tamanhos = [], {}
    for dif in difs:
        for e in dif.criados:
            chave = (e.tipo, e.pavimento_id)
            if chave not in tamanhos:
                tamanhos[chave] = e.indice
            criados.append(dataclasses_replace(e, indice=tamanhos[chave]))
            tamanhos[chave] += 1
    return Diferenca(descricao, edificio.id, criados=tuple(criados))


@_com_as_paredes
def matriz(edificio, ids: Iterable[str], dx: float, nx: int, dy: float, ny: int,
           nomear: Callable[[Any, list[str]], str] | None = None) -> Diferenca:
    """Converter elementos › Copiar/Matriz (pedido de 09/11/2026 22h45): cópias em (i·dx; j·dy), i = 0..nx,
    j = 0..ny, menos (0; 0). Distância 0 numa direção: nenhuma cópia nela (o número de cópias é ignorado)."""
    nx = int(nx) if abs(dx) > 1e-12 else 0
    ny = int(ny) if abs(dy) > 1e-12 else 0
    if nx < 0 or ny < 0:
        raise ComandoRecusado("o número de cópias não pode ser negativo")
    if nx == 0 and ny == 0:
        raise ComandoRecusado("nenhuma cópia: informe uma distância diferente de zero e o número de cópias")
    ids = list(dict.fromkeys(ids))
    difs, nomes = [], _NomesAcumulados(edificio, nomear)
    for j in range(ny + 1):
        for i in range(nx + 1):
            if i == 0 and j == 0:
                continue
            difs.append(copiar.__wrapped__(edificio, ids, i * dx, j * dy, nomes.nomear))
            nomes.registrar(difs[-1])
    return _juntar(f"Matriz de {len(ids)} elemento(s): {len(difs)} cópia(s)", edificio, difs)


@_com_as_paredes
def matriz_polar(edificio, ids: Iterable[str], centro, n_itens: int, angulo_entre: float,
                 girar_elementos: bool = True, nomear: Callable[[Any, list[str]], str] | None = None) -> Diferenca:
    """Converter elementos › Matriz polar: n_itens no total (o original conta), cada cópia k girada k·Δθ em volta
    do centro (Δθ em rad, anti-horário)."""
    if int(n_itens) < 2:
        raise ComandoRecusado("a matriz polar precisa de 2 itens ou mais")
    ids = list(dict.fromkeys(ids))
    difs, nomes = [], _NomesAcumulados(edificio, nomear)
    for k in range(1, int(n_itens)):
        dif = copiar.__wrapped__(edificio, ids, 0.0, 0.0, nomes.nomear)
        for e in dif.criados:
            _girar_objeto(e.objeto, centro, k * angulo_entre, girar_elementos)
            _excecoes_junto(e.objeto, lambda o: _girar_objeto(o, centro, k * angulo_entre, girar_elementos))
        difs.append(dif)
        nomes.registrar(dif)
    return _juntar(f"Matriz polar de {len(ids)} elemento(s): {len(difs)} cópia(s)", edificio, difs)


@_com_as_paredes
def girar(edificio, ids: Iterable[str], centro, angulo: float, apagar_originais: bool = True,
          nomear: Callable[[Any, list[str]], str] | None = None) -> Diferenca:
    """Converter elementos › Girar: os elementos giram em volta do centro (ou, sem apagar os originais, as cópias)."""
    cx, cy, c_, s_ = float(centro[0]), float(centro[1]), math.cos(angulo), math.sin(angulo)

    def rodar(p):
        return (cx + c_ * (p[0] - cx) - s_ * (p[1] - cy), cy + s_ * (p[0] - cx) + c_ * (p[1] - cy))
    if not apagar_originais:
        ids = _com_consolos(edificio, ids)
        dif = copiar.__wrapped__(edificio, ids, 0.0, 0.0, nomear, assentar=False)
        for e in dif.criados:
            _girar_objeto(e.objeto, centro, angulo)
            _excecoes_junto(e.objeto, lambda o: _girar_objeto(o, centro, angulo))
        _assentar_copias(edificio, list(ids), list(dif.criados), rodar)
        return _reancorar(edificio, ids, Diferenca(f"Girar {len(dif.criados)} elemento(s)", edificio.id,
                                                   criados=dif.criados), rodar)
    alterados = []
    ids = [*(ids := list(ids)), *cjm.inteiros(edificio, ids), *nm.das_barras(edificio, ids), *c3.planos_das_pecas(edificio, ids), *ps.acompanham(edificio, ids)]   # MET.20d, 20g e 25
    ids = list(dict.fromkeys([*ids, *lgm.inteiras(edificio, ids)]))              # MET.28
    assentadas = _presas_no_painel(edificio, list(dict.fromkeys(ids)), rodar)
    soltas = _soltas(edificio, ids, "girar", assentadas)
    for ident in soltas:
        tipo, pav_id, _, obj = localizar(edificio, ident)
        depois = copy.deepcopy(obj)
        if isinstance(depois, el.DesenhoPlanta) and any(depois.ancoras):
            depois.pontos = _pontos_atuais_da_cota(edificio, pav_id, depois)
        if ident in assentadas:                     # 07/12/2026: o título num painel vazio leva a laje para ele
            depois = assentadas[ident]
        else:
            _girar_objeto(depois, centro, angulo)
            _excecoes_junto(depois, lambda o: _girar_objeto(o, centro, angulo))
        alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    return _reancorar(edificio, soltas, Diferenca(f"Girar {len(alterados)} elemento(s)", edificio.id,
                                                  alterados=tuple(alterados)), rodar)


# J.13 Escalar (pedido de 11/11/2026 00h33): só textos, desenhos e anotações; os elementos estruturais não escalam
# (a seção e o vão são dados de projeto, mudam pelas propriedades). Fator mínimo para não colapsar o desenho num ponto.
FATOR_ESCALA_MINIMO = 1e-3
_COTAS_ESCALA = ("Cota linear", "Cota alinhada", "Cota angular", "Cota de arco", "Cota de raio", "Cota de diâmetro")


CAMPOS_GEOMETRIA = ("x", "y", "angulo", "pontos", "contorno", "furos", "ponto_titulo", "cargas_lineares", "estacas", "capiteis_macica",
                    "bordas_articuladas", "bordas_livres", "faixas_editadas")


def _por_geometria(obj, geo: dict) -> None:
    """Põe em `obj` a geometria de uma exceção; a lida do arquivo traz as estacas do radier em dicionários."""
    for n, v in geo.items():
        v = copy.deepcopy(v)
        if n == "estacas" and isinstance(obj, el.Laje):
            v = [el.EstacaRadier(**e) if isinstance(e, dict) else e for e in v]
        setattr(obj, n, v)


def _transformar_excecoes(antes, depois, centro, angulo: float, dx: float, dy: float) -> None:
    """As exceções por ocorrência que guardam geometria (ex.: os pontos da viga numa repetição) andam junto."""
    if not getattr(antes, "excecoes", None):
        return
    novas = {}
    for k, campos in antes.excecoes.items():
        geo = {n: v for n, v in campos.items() if n in CAMPOS_GEOMETRIA}
        if not geo:
            novas[k] = copy.deepcopy(campos)
            continue
        tmp = copy.deepcopy(antes)
        _por_geometria(tmp, geo)
        if angulo:
            _girar_objeto(tmp, centro, angulo)
        _transladar(tmp, dx, dy)
        novas[k] = {**copy.deepcopy(campos), **{n: copy.deepcopy(getattr(tmp, n)) for n in geo}}
    depois.excecoes = novas


def _excecoes_junto(obj, transformar: Callable[[Any], None]) -> None:
    """K.4d (pendência da revisão): as exceções por ocorrência que guardam geometria (pontos da viga, contorno da laje,
    paredes sobre a laje) sofrem a mesma transformação do elemento em mover, copiar, girar e espelhar. `obj` ainda
    tem as exceções de antes; `transformar` age num objeto inteiro no lugar."""
    if not getattr(obj, "excecoes", None) or not isinstance(obj.excecoes, dict):
        return
    novas = {}
    for k, campos in obj.excecoes.items():
        geo = ({n: v for n, v in campos.items() if n in (*CAMPOS_GEOMETRIA, "giro", "lado_viga")}      # K.9d4: o lado também
               if isinstance(campos, dict) else {})
        if not geo:
            novas[k] = campos
            continue
        tmp = copy.deepcopy(obj)
        tmp.excecoes = {}
        _por_geometria(tmp, geo)
        transformar(tmp)
        novas[k] = {**campos, **{n: copy.deepcopy(getattr(tmp, n)) for n in geo}}
    obj.excecoes = novas


def transformar_edificio(edificio, dx: float, dy: float, angulo: float = 0.0, centro=(0.0, 0.0)) -> Diferenca:
    """J.19d (complemento da Transformação global, pedido de 11/11/2026 20h52): o modelo inteiro (pilares, eixos e todos
    os elementos e anotações de todas as plantas) gira de `angulo` (rad, anti-horário) em volta do centro e depois anda
    (dx; dy): p' = c + R(φ)(p − c) + d. Uma ação só no desfazer. Os cortes desenhados não são elementos do modelo: a
    tela os leva junto."""
    for v in (dx, dy, angulo, *centro):
        if not math.isfinite(float(v)):
            raise ComandoRecusado("valor inválido")
    if abs(dx) < pg.TOL and abs(dy) < pg.TOL and abs(angulo) < 1e-12:
        raise ComandoRecusado("deslocamento e rotação nulos: nada a transformar")
    ids = [p.id for p in edificio.pilares] + [x.id for x in edificio.eixos]
    ids += [b.id for b in (*edificio.barras_metalicas, *edificio.nos_metalicos, *edificio.cargas_de_plano, *edificio.conjuntos_metalicos, *edificio.ligacoes_metalicas, *edificio.chapas_metalicas,
                             *edificio.parafusos_metalicos, *edificio.detalhamentos_metalicos, *edificio.vistas_trabalho, *edificio.vistas_desenho)]     # MET.20c
    ids += [o.id for pav in edificio.pavimentos for t, lista in LISTAS.items() if t not in DO_EDIFICIO
            for o in getattr(pav, lista)]
    if not ids:
        raise ComandoRecusado("o edifício não tem elementos")
    if abs(angulo) >= 1e-12:
        entradas = list(girar(edificio, ids, centro, angulo).alterados)
    else:
        entradas = []
        for ident in ids:
            tipo, pav_id, _, obj = localizar(edificio, ident)
            entradas.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=copy.deepcopy(obj)))
    for e in entradas:
        _transladar(e.depois, dx, dy)
        _transformar_excecoes(e.antes, e.depois, centro, angulo, dx, dy)
    novos = {e.id: e.depois for e in entradas}

    def levar(obj) -> None:
        _girar_objeto(obj, centro, angulo)
        _transladar(obj, dx, dy)
    for e in entradas:
        if isinstance(e.depois, pcd.DetalhamentoMetalico):
            pcd.reassinar(edificio, e.antes, e.depois, novos, levar)
    return Diferenca(f"Transformar o edifício ({len(entradas)} elemento(s))", edificio.id, alterados=tuple(entradas))


def _escalar_desenho(edificio, pav_id: str, obj: el.DesenhoPlanta, centro, fator: float) -> None:
    """p' = c + f·(p − c) (homotetia de centro c e razão f). Texto, nota, título, tag e símbolos: a altura do texto, a
    largura e a margem (mm de papel) multiplicam por f, como o Scale dos CADs. Cota: a geometria escala e o valor medido
    acompanha; o texto e os símbolos ficam no estilo de cota. Cota paramétrica: o ponto amarrado fica no elemento (que
    não escala) e só a posição da linha de cota escala, como a cota associativa dos CADs."""
    cx, cy = float(centro[0]), float(centro[1])

    def ponto(p):
        return (cx + fator * (p[0] - cx), cy + fator * (p[1] - cy))
    if obj.tipo in _COTAS_ESCALA and any(obj.ancoras):
        atuais = _pontos_atuais_da_cota(edificio, pav_id, obj)
        obj.pontos = [atuais[i] if i < len(obj.ancoras) and obj.ancoras[i] else ponto(p)
                      for i, p in enumerate(atuais)]
        return
    obj.pontos = [ponto(p) for p in obj.pontos]
    if obj.tipo not in _COTAS_ESCALA:
        obj.altura_texto *= fator
        obj.largura *= fator
        obj.margem *= fator


def _grupos_novos_nos_operandos(obj: ObjetoVolumetria, grupos_novos: dict[str, str]) -> None:
    """N.5: os sólidos guardados num composto copiado também mudam de grupo, para não voltarem no grupo original."""
    for op in obj.operandos:
        if op.grupo:
            op.grupo = grupos_novos.setdefault(op.grupo, el._novo_id())
        _grupos_novos_nos_operandos(op, grupos_novos)


def _escalar_volumetria(obj: ObjetoVolumetria, centro, fator: float) -> None:
    """N.3: homotetia de razão `fator` em volta do ponto base, em planta e na altura; a base fica na mesma cota
    (`cota_base` não muda, hipótese D-101; na revolução, o z do perfil escala em volta do seu ponto mais baixo).
    O ângulo e o ângulo de revolução não mudam. Perfil de catálogo escalado deixa de ser do catálogo (N.8)."""
    if "Massa (kg)" in obj.atributos:
        obj.atributos = {k: v for k, v in obj.atributos.items() if k not in ("Perfil", "Massa (kg)")}
    cx, cy = float(centro[0]), float(centro[1])
    obj.origem = (cx + fator * (obj.origem[0] - cx), cy + fator * (obj.origem[1] - cy))
    for campo in ("largura", "profundidade", "altura", "raio", "raio_topo"):
        setattr(obj, campo, getattr(obj, campo) * fator)
    obj.contorno = [(x * fator, y * fator) for x, y in obj.contorno]
    z0 = min((z for _, z in obj.perfil), default=0.0)
    obj.perfil = [(r * fator, z0 + (z - z0) * fator) for r, z in obj.perfil]
    if obj.em_pe:                                                             # MET.33b: em pé, quem sobe é o caminho
        from estructo.geometria.volumetria import cotas
        sobe = (1.0 - fator) * (cotas(obj)[0] - obj.cota_base)
        obj.caminho = [(x * fator, z * fator + sobe) for x, z in obj.caminho]
        obj.secao = [(u * fator, v * fator) for u, v in obj.secao]
    else:
        obj.caminho = [(x * fator, y * fator) for x, y in obj.caminho]        # N.2c: a varredura, como a revolução,
        v0 = min((v for _, v in obj.secao), default=0.0)                      # escala o v em volta do mais baixo
        obj.secao = [(u * fator, v0 + (v - v0) * fator) for u, v in obj.secao]
    if obj.operandos:                     # N.5: dentro do composto a homotetia é em volta da origem local, também no z,
        from estructo.geometria.volumetria import cotas        # e o conjunto desce ou sobe para o fundo dele não sair
        obj.cota_base += (1.0 - fator) * (cotas(obj)[0] - obj.cota_base)       # do lugar (D-101)
        for op in obj.operandos:
            # o fundo f do operando (z local) não sai do lugar ao escalar: cota′ + f = fator·(cota + f)
            op.cota_base = fator * op.cota_base + (fator - 1.0) * (cotas(op)[0] - op.cota_base)
            _escalar_volumetria(op, (0.0, 0.0), fator)


def escalar(edificio, ids: Iterable[str], centro, fator: float) -> Diferenca:
    """Escalar objeto (J.13): textos, desenhos e anotações da seleção mudam de tamanho em volta do ponto base, pelo
    fator. Pilares, vigas, lajes, aberturas, bordos e eixos ficam (não escalam); seleção só com eles é recusada.
    Objetos de volumetria (N.3) escalam por inteiro, em planta e na altura; os do mesmo grupo sobem ou descem juntos, em
    volta do ponto mais baixo do grupo (N.7), para o objeto paramétrico não se desmontar."""
    if not (isinstance(fator, (int, float)) and math.isfinite(fator) and fator >= FATOR_ESCALA_MINIMO):
        raise ComandoRecusado(f"o fator de escala deve ser positivo (pelo menos {FATOR_ESCALA_MINIMO:g})")
    from estructo.geometria.volumetria import cotas as cotas_volumetria
    ids, fundos = list(dict.fromkeys(ids)), {}
    for ident in ids:
        _t, pav_id, _, obj = localizar(edificio, ident)
        if isinstance(obj, ObjetoVolumetria) and obj.grupo:
            chave = (pav_id, obj.grupo)
            fundos[chave] = min(fundos.get(chave, math.inf), cotas_volumetria(obj)[0])
    alterados = []
    for ident in ids:
        tipo, pav_id, _, obj = localizar(edificio, ident)
        if isinstance(obj, ObjetoVolumetria):            # N.3: o sólido de volumetria escala (não é estrutural)
            depois = copy.deepcopy(obj)
            if obj.grupo:
                fundo = cotas_volumetria(obj)[0]
                depois.cota_base += (float(fator) - 1.0) * (fundo - fundos[pav_id, obj.grupo])
            _escalar_volumetria(depois, centro, float(fator))
            alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
            continue
        if not isinstance(obj, el.DesenhoPlanta):
            continue
        depois = copy.deepcopy(obj)
        _escalar_desenho(edificio, pav_id, depois, centro, float(fator))
        alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    if not alterados:
        raise ComandoRecusado("escalar vale só para textos, desenhos e anotações; os elementos estruturais mudam de "
                              "tamanho pelas propriedades")
    return Diferenca(f"Escalar {len(alterados)} elemento(s)", edificio.id, alterados=tuple(alterados))


class _NomesAcumulados:
    """Títulos usados entre as cópias de uma matriz (cada `copiar` só vê as listas do edifício)."""

    def __init__(self, edificio, nomear) -> None:
        self.edificio, self._nomear, self.extras = edificio, nomear, {}

    def nomear(self, obj, usados):
        tipo = type(obj).__name__
        usados.extend(n for n in self.extras.get(tipo, []) if n not in usados)
        if self._nomear is not None:
            return self._nomear(obj, usados)
        nome = obj.nome
        while nome in usados:
            nome += "'"
        return nome

    def registrar(self, dif) -> None:
        for e in dif.criados:
            self.extras.setdefault(type(e.objeto).__name__, []).append(e.objeto.nome)


@_com_as_paredes
def apagar(edificio, ids: Iterable[str], propagar: bool = False) -> Diferenca:
    """Apaga os elementos. Se outro elemento depende de um apagado (viga apoiada, laje contornada,
    abertura hospedada), recusa, a não ser com `propagar`: aí as referências saem dos dependentes
    (alterados) e as aberturas de uma laje apagada são apagadas junto."""
    from estructo.modelo import cargas_internas as ci
    from estructo.modelo import enchimentos as en
    internas, ids = ci.separar(ids)                # 23/11/2026: a carga sai do dono; o dono fica
    cubetas, alvo = en.separar(ids)                # P.14: a cubeta sai da laje; a laje fica
    if propagar:
        for ident in list(alvo):
            for dep in el.dependentes(edificio, ident):
                if dep.tipo in ("Abertura", "FuroViga", "VigaAlavanca", "Consolo") and dep.id not in alvo:   # hospedados saem junto
                    alvo.append(dep.id)
    alvo = [*alvo, *cjm.inteiros(edificio, alvo), *nm.das_barras(edificio, alvo), *c3.planos_das_pecas(edificio, alvo)]          # MET.20d e 20g: sem barra nenhuma, a macro e o nó saem junto
    alvo = list(dict.fromkeys([*alvo, *lgm.sem_as_pecas(edificio, alvo)]))        # MET.28: a ligação sai com a peça que liga
    soltas, sem_par = ps.sem_as_pecas(edificio, alvo)      # MET.25: a peça sai das soldas; a solda sem par sai junto
    alvo += [s.id for _k, s in sem_par]
    conjunto = set(alvo)
    apagados = [Entrada(i, t, p, k, o) for i, (t, p, k, o) in ((i, localizar(edificio, i)) for i in alvo)]
    dependentes = {d.id: d for i in alvo for d in el.dependentes(edificio, i) if d.id not in conjunto}
    if dependentes and not propagar:
        nomes = ", ".join(sorted(d.nome for d in dependentes.values()))
        raise ComandoRecusado(f"outros elementos dependem dos apagados: {nomes}")
    alterados = [e for _k, s, ficam in soltas for e in alterar(edificio, s.id, secundarias=ficam).alterados]
    for dep in dependentes.values():
        tipo, pav_id, _, obj = localizar(edificio, dep.id)
        depois = copy.deepcopy(obj)
        if isinstance(depois, el.Viga):
            depois.apoios = [i for i in depois.apoios if i not in conjunto]
        elif isinstance(depois, el.Laje):
            depois.vigas_contorno = [i for i in depois.vigas_contorno if i not in conjunto]
            depois = en.sem_cubetas(depois, cubetas)   # P.14: cubetas da mesma laje no mesmo Delete
        elif isinstance(depois, (el.BlocoEstacas, el.Sapata, el.Tubulao)):   # Q.2b, P.6i1: o pilar apagado sai da fundação
            depois.pilares = [i for i in depois.pilares if i not in conjunto]
        alterados.append(Entrada(dep.id, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))
    trelicados = {q for q, banzos in cjm.banzos_por_pilar(edificio).items() if banzos & conjunto}       # MET.20f2: a fundação fica sem ele
    por_id = {a.id: a for a in alterados}
    for pav_id, tipo, f, depois in cjm.fundacoes_sem(edificio, trelicados):
        if f.id in por_id:
            por_id[f.id].depois.pilares = [i for i in por_id[f.id].depois.pilares if i not in trelicados]
        elif f.id not in conjunto:
            alterados.append(Entrada(f.id, tipo, pav_id, antes=copy.deepcopy(f), depois=depois))
    # revisão PS.3b, B9: a parede, a laje, a escada ou o enchimento apagado sai da piscina que o agrupa (a piscina
    # fica, com o que sobrou; a validação acusa se ela ficar sem parede ou sem fundo)
    for pav in edificio.pavimentos:
        for pis in getattr(pav, "piscinas", None) or []:
            listas = ("paredes", "lajes", "escadas", "enchimentos")
            if pis.id in conjunto or not any(set(getattr(pis, n)) & conjunto for n in listas):
                continue
            depois = copy.deepcopy(pis)
            for n in listas:
                setattr(depois, n, [i for i in getattr(pis, n) if i not in conjunto])
            alterados.append(Entrada(pis.id, "Piscina", pav.id, antes=copy.deepcopy(pis), depois=depois))
    alterados += en.entradas_apagar(edificio, cubetas, fora=list(conjunto) + [e.id for e in alterados])
    alterados += ci.entradas_apagar(edificio, internas, fora=list(conjunto) + [e.id for e in alterados])
    n = len(apagados) + len(cubetas) + len(internas)
    dif = Diferenca(f"Apagar {n} elemento(s)", edificio.id, alterados=tuple(alterados), apagados=tuple(apagados))
    if any(e.tipo == "ConjuntoMetalico" for e in apagados):                       # AS.6d: o piso fecha os recortes do guarda-corpo que saiu
        from estructo.modelo.guarda_corpo_no_piso import acompanhar
        return acompanhar(edificio, dif, tolera=True)
    return dif


# --- histórico transacional --------------------------------------------------------------------
# Erros graves que NÃO recusam o comando (continuam erros: aparecem na consistência e impedem o processamento).
# C-04 viga solta: o Eng. Rodrigo (10/11/2026 05h05) liberou de novo lançar a viga sem apoio, porque a recusa limitava a
# modelagem; ela fica como erro grave na consistência da planta.
# C-05 pilar sem apoio (J.6): mesmo critério; o "Nasce em" muda antes de a viga de transição existir.
# C-08 título da laje sobre abertura ou furo (J.15p): o lançamento da laje recusa na tela; uma abertura desenhada
# sobre o título, ou o título levado para o shaft, fica lançado com o título vermelho (erro: o processamento não roda).
# LP.10b: RPU fora da laje ou sobreposta (erro grave, impede o processamento) fica lançada para o grip/mover corrigir
ERROS_QUE_NAO_RECUSAM = ("C-04:", "C-05:", "C-08:", "C-09:", "C-10:", "C-11:", "C-12:", "LP-RPU:")   # K.10f: escadas


def _erros(projeto, documentos: bool = True) -> Counter:
    """Erros contados pela chave estável (IDs, quando o problema tem; senão a mensagem). O caminho tem índices, que
    mudam ao apagar; a mensagem com o nome mudaria ao renomear (revisão de 10/11/2026, m1). `documentos`: ver
    `mexe_em_documento`."""
    from estructo.modelo import validar
    marcas: list = []
    problemas = validar(projeto, documentos, marcas_documentos=marcas)
    return _contar_erros(problemas, marcas)


def _contar_erros(problemas: list, marcas: list) -> Counter:
    """A contagem de `_erros` a partir da lista de `validar` (e das marcas dos documentos)."""
    from estructo.modelo import ERRO
    erros = [p for p in problemas if p.severidade == ERRO and not p.chave.startswith(ERROS_QUE_NAO_RECUSAM)]
    contagem = Counter(p.chave or p.mensagem for p in erros)
    contagem.mensagens = {p.chave or p.mensagem: p.mensagem for p in erros}   # para o texto da recusa
    contagem.problemas, contagem.marcas = problemas, marcas    # I4: a lista inteira, para a tela (`Historico.problemas`)
    return contagem


def _validar_elemento(edificio, tipo: str, obj, base: str) -> list:
    """Os problemas do próprio elemento (sem as relações com os outros), pela conferência que `modelo.validar` faz dele;
    [] para os tipos sem conferência própria (ficam para a validação do projeto inteiro)."""
    from estructo.modelo import elementos as el
    if tipo == "Pilar":
        return el.validar_pilar(edificio, obj, base)
    funcao = {"Viga": el.validar_viga, "Laje": el.validar_laje, "Abertura": el.validar_abertura,
              "BarraMetalica": bm.validar_barra, "NoMetalico": nm.validar_no, "CargaDePlano": c3.validar_carga_de_plano,
              "ChapaMetalica": ps.validar, "ParafusosMetalicos": ps.validar, "SoldaMetalica": ps.validar,
              "DesenhoPlanta": el.validar_desenho, "CargaPontual": el.validar_carga_pontual}.get(tipo)
    if funcao is None or (tipo == "CargaPontual" and not hasattr(type(obj), "__dataclass_fields__")):
        return []
    return funcao(obj, base)


def _erros_dos_elementos(edificio, dif: "Diferenca") -> tuple[Counter, Counter]:
    """MS.5d (12/12/2026, «como o TQS»): os erros dos elementos que o comando cria ou altera, antes (as cópias da
    diferença) e depois (o modelo), contados como em `_erros`, mais o nome repetido de cada um na lista dele. É a
    recusa do comando com `Historico.conferir_depois`: o que depende dos outros elementos (consistência da planta,
    apoios, relações) aparece na validação que a tela faz logo depois e bloqueia o processamento."""
    from estructo.modelo import ERRO

    def contar(pares) -> Counter:
        erros = []
        for e, obj in pares:
            base = f"{e.tipo}:{e.id}"
            erros += [p for p in _validar_elemento(edificio, e.tipo, obj, base)
                      if p.severidade == ERRO and not p.chave.startswith(ERROS_QUE_NAO_RECUSAM)]
            mensagem = _nome_repetido(edificio, e, obj)
            if mensagem:
                erros.append(mensagem)
        contagem = Counter((p.chave or p.mensagem) if not isinstance(p, str) else p for p in erros)
        contagem.mensagens = {((p.chave or p.mensagem) if not isinstance(p, str) else p):
                              (p.mensagem if not isinstance(p, str) else p) for p in erros}
        return contagem
    depois = contar([(e, e.objeto) for e in dif.criados]
                    + [(e, localizar(edificio, e.id)[3]) for e in dif.alterados])
    if not depois:                       # MT.2h: sem erro nenhum agora, os de antes não recusam nada
        return Counter(), depois
    return contar((e, e.antes) for e in dif.alterados), depois


def _nome_repetido(edificio, e: "Entrada", obj) -> str | None:
    """A mensagem do nome repetido do elemento na lista dele (pilares do edifício; vigas, lajes e aberturas da planta),
    como `modelo.validar` acusa; None sem repetição ou para os outros tipos."""
    nome = getattr(obj, "nome", None)
    if not nome:
        return None
    if e.tipo == "Pilar":
        lista, rotulo = edificio.pilares, "pilar"
    elif e.tipo == "BarraMetalica":
        lista, rotulo = edificio.barras_metalicas, "barra"
    elif e.tipo in ("ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica"):      # MET.25
        lista, rotulo = getattr(edificio, LISTAS[e.tipo]), {"ChapaMetalica": "chapa", "SoldaMetalica": "solda"}.get(e.tipo, "grupo de parafusos")
    elif e.tipo == "NoMetalico":
        lista, rotulo = edificio.nos_metalicos, "nó"
    elif e.tipo == "CargaDePlano":
        lista, rotulo = edificio.cargas_de_plano, "carga em plano"
    else:
        campo = {"Viga": "vigas", "Laje": "lajes", "Abertura": "aberturas"}.get(e.tipo)
        pav = next((p for p in edificio.pavimentos if p.id == e.pavimento_id), None)
        if campo is None or pav is None:
            return None
        lista, rotulo = getattr(pav, campo), e.tipo.lower()
    if sum(1 for x in lista if x.nome == nome) > 1:
        return f"nome de {rotulo} repetido ({nome})."
    return None


# I4 (11/12/2026, desempenho): validação mais lenta que isto vale guardar para o comando seguinte (o retrato do modelo
# custa de 20 a 80 ms; no projeto pequeno, validar de novo sai mais barato que conferir o retrato)
VALIDACAO_QUE_VALE_GUARDAR_S = 0.03


def _retrato(projeto, documentos: bool = True) -> list:
    """I4 (11/12/2026): o estado do projeto, para saber se ele mudou desde a última validação, sem copiar nada: os
    valores de cada campo do projeto, dos edifícios, dos pavimentos e de cada objeto guardado nas listas deles (os
    próprios objetos, com referência, para o endereço não ser reaproveitado), e uma cópia rasa de cada lista que é valor
    de campo (pega o `append` na lista de um elemento). O campo `revisao` fica fora: `marcar_revisao` o troca a cada
    comando e a validação dele só confere que é inteiro ≥ 0, o que `marcar_revisao` sempre grava.
    Dois retratos iguais (`==`, que compara primeiro a identidade, em C) = mesmo modelo para a validação, desde que nada
    tenha mudado por dentro de um objeto de terceiro nível sem passar pelo `Historico` nem pelo
    `Projeto.registrar_alteracao` (regra do projeto: toda alteração do modelo passa pelos comandos de domínio).
    `documentos=False`: sem os objetos de dentro de cada documento de desenho (82 mil no OBRA-7), para a validação
    sem a conferência interna dos documentos, que não os lê."""
    from estructo.desenho.documento import DocumentoDesenho
    from estructo.modelo.assinaturas import assinatura
    saida: list = []
    rasos = () if documentos else (DocumentoDesenho,)
    ponha = saida.append

    # MS.5b (12/12/2026, modelador sem travar): o retrato de cada objeto é a assinatura dele (`assinaturas.assinatura`:
    # a classe, os valores dos campos e a cópia rasa de cada lista e dicionário, o mesmo que o retrato guardava); dentro
    # de `consistencia_planta.memorizado` a validação que vem depois reaproveita as assinaturas, sem refazê-las
    def campos(obj, fundo: int) -> None:
        marca = assinatura(obj)
        ponha(marca)
        if fundo and not isinstance(obj, rasos):
            for v in marca[1]:
                if type(v) is list:
                    for item in v:
                        if hasattr(type(item), "__dataclass_fields__"):
                            campos(item, fundo - 1)
    campos(projeto, 3)        # projeto → edifícios → pavimentos e listas do edifício → elementos
    return saida


def _retrato_em_passos(projeto, documentos: bool = True):
    """M5 (12/12/2026, conferência adiada em fatias): o mesmo `_retrato`, em passos. Gerador: um `yield` depois de cada
    objeto do 2º nível (pavimento, pilar, documento... e tudo o que fica abaixo dele) e a lista no fim
    (`StopIteration.value`), igual à de `_retrato` com o modelo parado (mesma descida, na mesma ordem)."""
    from estructo.desenho.documento import DocumentoDesenho
    from estructo.modelo.assinaturas import assinatura
    saida: list = []
    rasos = () if documentos else (DocumentoDesenho,)
    ponha = saida.append

    def campos(obj, fundo: int) -> None:          # o mesmo de `_retrato`
        marca = assinatura(obj)
        ponha(marca)
        if fundo and not isinstance(obj, rasos):
            for v in marca[1]:
                if type(v) is list:
                    for item in v:
                        if hasattr(type(item), "__dataclass_fields__"):
                            campos(item, fundo - 1)

    def filhos(marca) -> list:
        return [item for v in marca[1] if type(v) is list for item in v
                if hasattr(type(item), "__dataclass_fields__")]

    marca = assinatura(projeto)                   # campos(projeto, 3), aberto nos dois primeiros níveis
    ponha(marca)
    if not isinstance(projeto, rasos):
        for item in filhos(marca):
            marca2 = assinatura(item)
            ponha(marca2)
            if isinstance(item, rasos):
                continue
            for neto in filhos(marca2):
                campos(neto, 1)
                yield
    return saida


def mexe_em_documento(dif: Diferenca) -> bool:
    """Revisão de 23/11/2026 (item 2 da fila de otimização): a diferença cria, altera ou apaga documento de desenho?
    Se não, a conferência interna dos documentos (que só depende de cada documento) dá o mesmo antes e depois e fica
    fora da recusa do comando; as relações entre vistas e documentos continuam conferidas sempre."""
    return any(e.tipo == "DocumentoDesenho" for e in (*dif.criados, *dif.alterados, *dif.apagados))


def _estado(edificio, ident: str):
    """J.22: o estado de um elemento para conferir se uma ação ainda vale fora de ordem: None se não existe; senão uma
    cópia dos campos sem a revisão (contagem, não conteúdo)."""
    try:
        obj = localizar(edificio, ident)[3]
    except ComandoRecusado:
        return None
    copia = el.copia_do_campo            # IU.F149: os dados do TQS pelo pickle
    return {f.name: copia(f.name, getattr(obj, f.name)) for f in fields(obj) if f.name != "revisao"}


def _estado_de_agora(edificio, entrada: "Entrada"):
    """MT.2h: o `_estado` do elemento logo depois do comando. No alterado, o valor que é igual ao da diferença sai dela, que ninguém muda; o
    outro (uma cota recalculada, por exemplo) sai copiado do modelo."""
    depois = getattr(entrada, "depois", None)
    if depois is None:
        return _estado(edificio, entrada.id)
    try:
        obj = localizar(edificio, entrada.id)[3]
    except ComandoRecusado:
        return None
    if type(obj) is not type(depois):
        return _estado(edificio, entrada.id)
    copia, estado = el.copia_do_campo, {}
    for nome in _nomes_dos_campos(type(obj)):
        if nome != "revisao":
            valor, guardado = getattr(obj, nome), getattr(depois, nome)
            estado[nome] = guardado if valor is not guardado and valor == guardado else copia(nome, valor)
    return estado


def _estado_sem_copia(edificio, ident: str):
    """IU.F149: o `_estado` de antes do comando, com os próprios valores dos campos, sem cópia. Vale pela mesma regra do
    `_instantaneo` (o rollback): `aplicar` troca os valores com setattr e nunca muda um valor por dentro; o elemento
    alterado recebe cópias novas em todos os campos e o apagado sai das listas, então os valores lidos aqui ficam como
    estavam. Era metade das cópias do J.22 (a nervurada inteira e os dados do TQS de cada viga, a cada Delete)."""
    try:
        obj = localizar(edificio, ident)[3]
    except ComandoRecusado:
        return None
    return {nome: getattr(obj, nome) for nome in _nomes_dos_campos(type(obj)) if nome != "revisao"}


def _ids_da(dif: Diferenca) -> list[str]:
    return [e.id for e in (*dif.criados, *dif.alterados, *dif.apagados)]


class Historico:
    """Executa diferenças com validação e rollback e guarda as pilhas de desfazer e refazer.
    Um histórico por projeto; o edifício de cada diferença é achado pelo ID na hora de aplicar
    (a janela do edifício pode trocar o objeto inteiro sem quebrar o desfazer).

    J.22 (pedido de 11/11/2026 22h31): cada ação guarda uma chave (o pavimento em que foi feita) e desfazer/refazer
    podem pedir a última ação de uma chave, mesmo que outras chaves tenham ações depois dela. Fora de ordem, a ação só
    volta se os elementos dela estão exatamente como ela os deixou (ninguém mexeu neles depois) e se voltar não cria
    erro novo na validação (ex.: pilar que uma viga de outro pavimento usa como apoio); senão, recusa com o motivo
    (hipótese conservadora, D-85). Sem chave, tudo como antes: a última ação, em ordem."""

    def __init__(self, projeto) -> None:
        self.projeto = projeto
        self.desfazer_pilha: list[Diferenca] = []
        self.refazer_pilha: list[Diferenca] = []
        self.chaves_desfazer: list = []        # J.22: chave de cada ação, paralela às pilhas
        self.chaves_refazer: list = []
        self._estados: dict[int, tuple[dict, dict]] = {}   # id(dif) → (estado antes, estado depois) por elemento
        self.invalidacoes: list = []          # H.4b: uma por comando confirmado, desfeito ou refeito
        self._simulando = False
        # MS.5d (12/12/2026, Eng. Rodrigo: «como o TQS, em segundo plano»): com True, o comando do usuário confere só os
        # elementos que ele cria ou altera (`_erros_dos_elementos`) e aparece na hora; a validação do projeto inteiro
        # (consistência das plantas, relações) fica para a tela fazer logo depois (`validar_agora`), e o erro grave
        # dela bloqueia o processamento, não a edição. O comando da IA (origem ≠ "usuario") continua com a recusa
        # completa. O modelador liga; o domínio e os testes ficam como antes
        self.conferir_depois = False
        self._mudancas = 0                    # J.22: toda mudança do modelo (executar, desfazer, refazer)
        # IU.F3 (04/12/2026): conta as mudanças que mexem em documento de desenho (executar, desfazer, refazer); a
        # janela guarda a conferência dos documentos enquanto este número não muda
        self.geracao_documentos = 0
        self._desfeito_em: dict[int, int] = {}   # id(dif) → `_mudancas` quando foi desfeita
        self._origens: dict[int, str] = {}       # M.2 (ADR-0008, 6): id(dif) → "usuario" ou "IA: <cliente>"
        # I4 (11/12/2026): os erros do "depois" do último comando servem de "antes" do seguinte, se o modelo não mudou
        # (`_erros_guardados`): (documentos, erros, retrato, revisão do projeto, `_mudancas`)
        self._validacao: tuple | None = None
        # MS.5 (11/12/2026, modelador sem travar): id(dif) → (validação do estado antes, do estado depois) das últimas
        # ações, para o desfazer e o refazer em ordem acharem a lista pronta (conferida pelo retrato)
        self._validacoes_da_acao: dict[int, tuple] = {}

    def origem(self, dif: Diferenca) -> str:
        """M.2: quem pediu a ação ("usuario" quando não foi informado)."""
        return self._origens.get(id(dif), "usuario")

    def _edificio(self, dif: Diferenca):
        e = next((x for x in self.projeto.edificios if x.id == dif.edificio_id), None)
        if e is None:
            raise ComandoRecusado(f"edifício {dif.edificio_id or 'vazio'} não existe")
        return e

    @staticmethod
    def _redistribuir_enchimentos(edificio, dif: Diferenca) -> Diferenca:
        """Pedido do Eng. Rodrigo (13/11/2026 14h36): abertura criada, movida ou apagada (ou furo da laje mudado) faz a
        laje com enchimentos distribuídos se redistribuir sozinha, com os critérios guardados nela. A redistribuição
        entra na mesma diferença (um Ctrl+Z desfaz tudo)."""
        from estructo.modelo import enchimentos as en
        lajes = en.lajes_afetadas_por_aberturas(dif)
        if not lajes:
            return dif
        extras = []
        alterados = list(dif.alterados)
        for laje_id in lajes:
            try:
                _tipo, pav_id, _k, laje = localizar(edificio, laje_id)
            except (KeyError, LookupError, ComandoRecusado):
                continue
            n = getattr(laje, "nervura", None)
            if n is None or not n.distribuicao or not n.vazios and not n.justapostas:
                continue
            depois = copy.deepcopy(laje)
            try:
                en.redistribuir(edificio, pav_id, depois)
            except (ValueError, ComandoRecusado):
                continue
            if depois.nervura.vazios == laje.nervura.vazios:
                continue
            i = next((k for k, e in enumerate(alterados) if e.id == laje_id), None)
            if i is not None:
                alterados[i] = Entrada(laje_id, "Laje", pav_id, antes=alterados[i].antes, depois=depois)
            else:
                alterados.append(Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
            extras.append((laje, depois))
        if not extras:
            return dif
        for laje, depois in extras:                     # o edifício já está com a diferença aplicada
            laje.nervura = copy.deepcopy(depois.nervura)
        return Diferenca(dif.descricao, dif.edificio_id, criados=dif.criados, alterados=tuple(alterados),
                         apagados=dif.apagados)

    def _tags_vivas(self, edificio, dif: Diferenca) -> Diferenca:
        """CD.4 (05/12/2026): as tags vivas do elemento ou do ferro que a diferença mudou recebem a descrição nova, na
        mesma diferença (`tag_inteligente.atualizar_tags_vivas`). Falha aqui não derruba o comando: a tag fica como
        estava."""
        from estructo.desenho import tag_inteligente as ti
        try:
            nova = ti.atualizar_tags_vivas(edificio, dif)
        except Exception:  # noqa: BLE001 (a tag viva é conveniência: o comando do engenheiro vale do mesmo jeito)
            return dif
        if nova is not dif and mexe_em_documento(nova) and not mexe_em_documento(dif):
            self.geracao_documentos += 1
        return nova

    def executar(self, dif: Diferenca, chave=None, origem: str = "usuario") -> Diferenca:
        """Atômico: qualquer falha (recusa da validação, diferença obsoleta, dado que quebra a
        validação) devolve o edifício exatamente como estava, com os mesmos objetos, e sobe como
        `ComandoRecusado`. Limitação conhecida: a recusa compara a contagem das mensagens de erro;
        um comando que corrige um erro e cria outro com o mesmo texto passa."""
        if dif.vazia:
            return dif
        edificio = self._edificio(dif)
        for e in (*dif.alterados, *dif.apagados):      # diferença obsoleta: recusa antes de mexer
            localizar(edificio, e.id)
        instantaneo = _instantaneo(edificio, dif)
        estado_antes, niveis = {i: _estado_sem_copia(edificio, i) for i in _ids_da(dif)}, (dif.niveis, dif.armaduras)
        docs = mexe_em_documento(dif)
        if docs:
            self.geracao_documentos += 1
        local = self.conferir_depois and origem == "usuario"
        guardados = None if local else self._erros_guardados(docs)
        guardado, self._validacao = self._validacao, None
        try:
            if not local:
                antes = guardados if guardados is not None else _erros(self.projeto, docs)
            aplicar(edificio, dif)
            from estructo.desenho.cotagem_automatica import completar_diferenca as completar_cotas
            from estructo.modelo.titulos_planta import completar_diferenca
            completa = completar_diferenca(edificio, dif)   # G.18: o grupo acompanha a instância (mesma diferença)
            completa = completar_cotas(edificio, completa)  # G.17c: cota automática editada trava; apagada fica lembrada
            completa = el_enc.completar_diferenca(edificio, completa)            # AS.9e: a longarina segue a face do pilar
            for e in completa.alterados:                    # J.22: o estado de antes do que a propagação mexeu
                if e.id not in estado_antes:
                    # IU.F149: o «antes» da diferença é só lido (`aplicar` copia dele): os próprios valores
                    estado_antes[e.id] = {f.name: getattr(e.antes, f.name) for f in fields(e.antes)
                                          if f.name != "revisao"}
            dif = completa
            t0 = time.perf_counter()
            from estructo.modelo import consistencia_planta as cp
            memo_consistencia: dict = {}
            retrato = None
            if local:
                antes, depois = _erros_dos_elementos(edificio, dif)
            else:
                with cp.memorizado(memo_consistencia):   # a tela reaproveita nos marcadores (`consistencia_do_ultimo`)
                    if guardados is not None:
                        # MS.5b: a validação de antes valeu guardar (lenta): o retrato do «depois» sai antes dela, na
                        # mesma rodada, e a validação acha as assinaturas prontas (o modelo não muda entre os dois)
                        retrato = _retrato(self.projeto, docs)
                    depois = _erros(self.projeto, docs)
            if not local and retrato is None and time.perf_counter() - t0 > VALIDACAO_QUE_VALE_GUARDAR_S:
                retrato = _retrato(self.projeto, docs)
            novos = sorted(depois.mensagens[k] for k in (depois - antes).elements())
        except Exception as erro:  # noqa: BLE001 (rollback de qualquer falha)
            _restaurar(edificio, instantaneo)
            self._validacao = guardado     # I4: o modelo voltou; o retrato confere na próxima vez
            if isinstance(erro, ComandoRecusado):
                raise
            raise ComandoRecusado(f"comando inválido ({type(erro).__name__}: {erro})") from erro
        if novos:
            _restaurar(edificio, instantaneo)
            self._validacao = guardado
            raise ComandoRecusado("; ".join(novos), novos)
        completa = dif
        dif = self._redistribuir_enchimentos(edificio, dif)
        from estructo.modelo.alveolares import redistribuir_na_diferenca          # PRE.8: painéis das alveolares
        try:
            dif = redistribuir_na_diferenca(edificio, dif)
        except Exception as erro:  # noqa: BLE001 (rollback de qualquer falha)
            _restaurar(edificio, instantaneo)
            self._validacao = guardado
            raise ComandoRecusado(f"não foi possível redistribuir os painéis alveolares ({type(erro).__name__}: {erro})") from erro
        dif = self._tags_vivas(edificio, dif)
        if dif.niveis != niveis[0] or dif.armaduras is not niveis[1]:      # quem completou a diferença a montou de novo
            dif = dataclasses_replace(dif, niveis=niveis[0], armaduras=niveis[1])
        if dif is not completa:          # I4: mexeram no modelo depois da validação: o "depois" não vale guardar
            retrato = None
        self.desfazer_pilha.append(dif)
        self.chaves_desfazer.append(chave)
        self._mudancas += 1
        if chave is None:
            for d in self.refazer_pilha:
                self._estados.pop(id(d), None)
                self._origens.pop(id(d), None)
            self.refazer_pilha.clear()
            self.chaves_refazer.clear()
        else:                                           # J.22: a ação nova descarta o refazer da mesma chave
            manter = [k for k, c in enumerate(self.chaves_refazer) if c != chave]
            for k, d in enumerate(self.refazer_pilha):
                if k not in manter:
                    self._estados.pop(id(d), None)
                    self._origens.pop(id(d), None)
            self.refazer_pilha = [self.refazer_pilha[k] for k in manter]
            self.chaves_refazer = [self.chaves_refazer[k] for k in manter]
        from estructo.modelo.revisoes import marcar_revisao
        marcar_revisao(edificio, dif, self.projeto.registrar_alteracao())   # H.4
        self._estados[id(dif)] = (estado_antes, {e.id: _estado_de_agora(edificio, e) for e in (*dif.criados, *dif.alterados, *dif.apagados)})
        self._origens[id(dif)] = origem
        if retrato is not None:
            self._validacao = (docs, depois, retrato, self.projeto.revisao, self._mudancas)
        if not self._simulando:
            self._guardar_validacoes(dif, guardado if guardados is not None else None,
                                     self._validacao if retrato is not None else None)
        # 11/12/2026 (modelador sem travar): a consistência da planta feita na validação do «depois» vale para os
        # marcadores da tela enquanto nada mais mudar (a tela confere `_mudancas`); antes ela era feita duas vezes
        self.consistencia_do_ultimo = (self._mudancas, memo_consistencia) if dif is completa and not local else None
        self._invalidar(dif)
        return dif

    VALIDACOES_DE_ACOES_GUARDADAS = 4

    def _guardar_validacoes(self, dif: Diferenca, antes: tuple | None, depois: tuple | None) -> None:
        guardadas = self._validacoes_da_acao
        guardadas.pop(id(dif), None)
        if antes is None and depois is None:
            return
        guardadas[id(dif)] = (antes, depois, dif)          # a própria diferença: o id não é reaproveitado
        while len(guardadas) > self.VALIDACOES_DE_ACOES_GUARDADAS:
            del guardadas[next(iter(guardadas))]

    def _validacao_da_acao(self, dif: Diferenca, desfazendo: bool) -> None:
        """MS.5: depois de desfazer (refazer) em ordem, a validação do estado antes (depois) da ação, guardada no
        `executar`, vale de novo se o retrato do projeto é o mesmo: a tela e o próximo comando não validam de novo."""
        par = self._validacoes_da_acao.get(id(dif))
        alvo = None if par is None or par[2] is not dif else (par[0] if desfazendo else par[1])
        if alvo is None:
            return
        docs, erros, retrato = alvo[0], alvo[1], alvo[2]
        if _retrato(self.projeto, docs) == retrato:
            self._validacao = (docs, erros, retrato, self.projeto.revisao, self._mudancas)

    def memo_consistencia(self) -> dict:
        """A consistência guardada pelo último `executar`, se o modelo não mudou depois; senão um memo vazio."""
        guardado = getattr(self, "consistencia_do_ultimo", None)
        if guardado is None or guardado[0] != self._mudancas:
            return {}
        return guardado[1]

    def problemas(self, memo_documentos: dict | None = None) -> list | None:
        """I4 (11/12/2026): a lista completa de `validar(projeto, True, memo_documentos)` do estado atual, tirada da
        validação do último comando, se ela ainda vale (mesmas condições de `_erros_guardados`); senão None e quem
        chama valida. Os problemas dos documentos entram no mesmo lugar (`modelo.com_documentos`). Para a tela não
        validar o projeto de novo logo depois de cada comando."""
        guardado = self._validacao
        if guardado is None:
            return None
        docs, erros, retrato, revisao, mudancas = guardado
        # M6 (12/12/2026): logo depois do `validar_agora`, na mesma chamada da tela, o retrato acabou de ser tirado e
        # nada rodou no meio: vale sem tirar outro (uma vez só; 20 ms no OBRA-7 a cada conferência adiada)
        recem, self._recem_validada = self._recem_validada, None
        if revisao != self.projeto.revisao or mudancas != self._mudancas or (
                recem is not guardado and _retrato(self.projeto, docs) != retrato):
            return None
        if docs:
            return list(erros.problemas)
        from estructo.modelo import com_documentos
        return com_documentos(erros.problemas, erros.marcas, memo_documentos)

    def validar_agora(self, logo_a_seguir: bool = False) -> None:
        """Valida o estado atual (sem a conferência interna dos documentos, como os comandos comuns) e guarda, como o
        `executar` guarda o «depois»: a tela pega a lista pelo `problemas` e o próximo comando usa como «antes». Depois
        de desfazer ou refazer (que não validam), a tela validava e o comando seguinte validava o mesmo estado de novo
        (11/12/2026, modelador sem travar). `logo_a_seguir`: quem chama pede o `problemas` em seguida, sem nada no meio
        (o primeiro `problemas` depois daqui não confere o retrato de novo)."""
        depois = _erros(self.projeto, False)
        self._validacao = (False, depois, _retrato(self.projeto, False), self.projeto.revisao, self._mudancas)
        self._recem_validada = self._validacao if logo_a_seguir else None

    # M6: a validação que `validar_agora(logo_a_seguir=True)` acabou de guardar, para o `problemas` chamado em seguida
    _recem_validada = None

    def validar_em_passos(self):
        """M5 (12/12/2026, Eng. Rodrigo: comandos do modelador abaixo de 100 ms, conferência «como o TQS, em segundo
        plano»): o `validar_agora(logo_a_seguir=True)` em passos pequenos, para a tela fazer entre os eventos (no OBRA-7
        era um bloco de 60 a 90 ms logo depois de cada comando). Gerador: o retrato do projeto e depois a validação,
        cada um em passos (`_retrato_em_passos`, `modelo._validar_em_passos`); no fim guarda o mesmo que o
        `validar_agora` guardaria e devolve True (`StopIteration.value`).
        Quem esgota aos poucos envolve cada passo no mesmo `consistencia_planta.memorizado` e larga o gerador se o
        modelo mudou entre dois passos (`mudou_desde`): uma conferência pela metade nunca é guardada. Se o modelo mudou
        sem passar pelo histórico nem pelo `registrar_alteracao` (o que a regra do projeto proíbe), o retrato tirado no
        começo não confere mais e o resultado é refeito na próxima vez que for pedido (hipótese conservadora: o
        retrato vem antes da validação, então nada que a validação leu fica fora dele)."""
        from estructo.modelo import _validar_em_passos
        marca = self.marca_do_modelo()
        retrato = yield from _retrato_em_passos(self.projeto, False)
        marcas: list = []
        problemas = yield from _validar_em_passos(self.projeto, False, None, marcas)
        if self.mudou_desde(marca):
            return False
        self._validacao = (False, _contar_erros(problemas, marcas), retrato, self.projeto.revisao, self._mudancas)
        self._recem_validada = self._validacao       # M6: o `problemas` seguinte não confere o retrato de novo
        return True

    def marca_do_modelo(self) -> tuple:
        """M5: o que muda a cada alteração do modelo pelo histórico ou pelo `Projeto.registrar_alteracao`."""
        return self._mudancas, self.projeto.revisao

    def mudou_desde(self, marca: tuple) -> bool:
        return marca != self.marca_do_modelo()

    def _erros_guardados(self, documentos: bool) -> Counter | None:
        """I4 (11/12/2026, item I4 do ranking de desempenho): os erros guardados do último comando, se ainda valem:
        mesma conferência dos documentos, nenhuma mudança pelo histórico nem pelo `registrar_alteracao` e o mesmo
        `_retrato` do projeto. O resultado do comando é o mesmo de validar de novo (metade do tempo de cada comando
        no OBRA-7). Senão None (valida de novo)."""
        guardado = self._validacao
        if guardado is None:
            return None
        docs, erros, retrato, revisao, mudancas = guardado
        if docs != documentos or revisao != self.projeto.revisao or mudancas != self._mudancas:
            return None
        return erros if _retrato(self.projeto, docs) == retrato else None

    def _invalidar(self, dif: Diferenca) -> None:
        if self._simulando:
            return
        from estructo.modelo.invalidacao import invalidar
        self.invalidacoes.append(invalidar(self.projeto, dif))

    @property
    def pode_desfazer(self) -> bool:
        return bool(self.desfazer_pilha)

    @property
    def pode_refazer(self) -> bool:
        return bool(self.refazer_pilha)

    @staticmethod
    def _indice(chaves: list, chave) -> int:
        if chave is None:
            return len(chaves) - 1
        return next((k for k in range(len(chaves) - 1, -1, -1) if chaves[k] == chave), -1)

    def _mover(self, origem: list, chaves_origem: list, destino: list, chaves_destino: list, chave,
               desfazendo: bool) -> Diferenca:
        """Tira a última ação da chave de uma pilha, aplica (ou reverte) e põe na outra, com as conferências do J.22."""
        k = self._indice(chaves_origem, chave)
        if k < 0:
            raise ComandoRecusado("nada para desfazer" if desfazendo else "nada para refazer")
        dif = origem[k]
        edificio = self._edificio(dif)      # antes do pop: falha não perde a diferença
        # Desfazer: o topo da pilha é sempre a última ação aplicada. Refazer: o topo só é "em ordem" se o modelo não
        # mudou (executar, desfazer ou refazer, em qualquer pavimento) desde que ele foi desfeito (revisão do J.22)
        fora_de_ordem = k != len(origem) - 1 or (
            not desfazendo and self._mudancas != self._desfeito_em.get(id(dif), -1))
        if fora_de_ordem:
            antes_dif, depois_dif = self._estados.get(id(dif), ({}, {}))
            esperado = depois_dif if desfazendo else antes_dif
            if any(_estado(edificio, i) != v for i, v in esperado.items()):
                raise ComandoRecusado(f"“{dif.descricao}” mexe em elementos alterados depois em outro pavimento; "
                                      "desfaça lá primeiro")
            instantaneo = _instantaneo(edificio)
            docs = mexe_em_documento(dif)
            erros_antes = _erros(self.projeto, docs)
            try:
                reverter(edificio, dif) if desfazendo else aplicar(edificio, dif)
                erros_depois = _erros(self.projeto, docs)
            except Exception as erro:  # noqa: BLE001 (rollback de qualquer falha)
                _restaurar(edificio, instantaneo)
                raise ComandoRecusado(f"“{dif.descricao}” não volta ({type(erro).__name__}: {erro})") from erro
            novos = sorted(erros_depois.mensagens[x] for x in (erros_depois - erros_antes).elements())
            if novos:
                _restaurar(edificio, instantaneo)
                raise ComandoRecusado(f"“{dif.descricao}” não volta sem erro: " + "; ".join(novos), novos)
        else:
            reverter(edificio, dif) if desfazendo else aplicar(edificio, dif)
        del origem[k]
        self._mudancas += 1                 # refazer em ordem só se nada mudou desde que a ação foi desfeita
        if mexe_em_documento(dif):
            self.geracao_documentos += 1
        if desfazendo:
            self._desfeito_em[id(dif)] = self._mudancas
        c = chaves_origem.pop(k)
        destino.append(dif)
        chaves_destino.append(c)
        if not self._simulando:
            self.projeto.registrar_alteracao()
            if desfazendo and dif.descricao == DETALHAR_ELEMENTOS:      # SF.7: os detalhes de antes voltaram
                from estructo.processamento import esquecer_detalhamento
                esquecer_detalhamento(edificio.processamento)
            if not fora_de_ordem:
                self._validacao_da_acao(dif, desfazendo)
        self._invalidar(dif)
        return dif.inversa() if desfazendo else dif

    def desfazer(self, chave=None) -> Diferenca:
        return self._mover(self.desfazer_pilha, self.chaves_desfazer, self.refazer_pilha, self.chaves_refazer,
                           chave, True)

    def refazer(self, chave=None) -> Diferenca:
        return self._mover(self.refazer_pilha, self.chaves_refazer, self.desfazer_pilha, self.chaves_desfazer,
                           chave, False)

    def motivo_para_nao_mover(self, chave, quantos: int = 1, desfazendo: bool = True) -> str:
        """J.22: por que desfazer (ou refazer) as `quantos` últimas ações da chave seria recusado ("" se pode), sem
        mudar nada: simula e volta o modelo e as pilhas como estavam."""
        pilhas = (list(self.desfazer_pilha), list(self.chaves_desfazer), list(self.refazer_pilha),
                  list(self.chaves_refazer))
        desfeito_em, mudancas = dict(self._desfeito_em), self._mudancas
        instantaneos = [(e, _instantaneo(e)) for e in self.projeto.edificios]
        self._simulando = True
        try:
            for _ in range(quantos):
                self.desfazer(chave) if desfazendo else self.refazer(chave)
            return ""
        except ComandoRecusado as recusa:
            return str(recusa)
        finally:
            self._simulando = False
            for e, inst in instantaneos:
                _restaurar(e, inst)
            self.desfazer_pilha, self.chaves_desfazer, self.refazer_pilha, self.chaves_refazer = pilhas
            self._desfeito_em, self._mudancas = desfeito_em, mudancas


def diferenca_entre(antes, depois, descricao: str) -> Diferenca:
    """M.2c3 (pedido composto): a diferença que leva o edifício `antes` ao `depois` (uma cópia profunda dele, mexida
    por vários planejadores em sequência). Elemento pelo ID: só no depois = criado (na posição final); só no antes =
    apagado (na posição original); nos dois com campos diferentes = alterado. As plantas são as mesmas nos dois.
    Só as listas de `LISTAS` entram (o mesmo alcance da `Diferenca`): um planejador que mexesse noutro campo do
    edifício ou da planta perderia a mudança aqui."""
    pares = [(t, "", getattr(antes, LISTAS[t]), getattr(depois, LISTAS[t])) for t in DO_EDIFICIO]
    plantas = {p.id: p for p in depois.pavimentos}
    if set(plantas) != {p.id for p in antes.pavimentos}:
        raise ComandoRecusado("as plantas do edifício mudaram no meio do pedido")
    for pav in antes.pavimentos:
        pares += [(t, pav.id, getattr(pav, lista), getattr(plantas[pav.id], lista))
                  for t, lista in LISTAS.items() if t not in DO_EDIFICIO]
    criados, alterados, apagados = [], [], []
    for tipo, pav_id, lista_antes, lista_depois in pares:
        de_antes = {x.id: (k, x) for k, x in enumerate(lista_antes)}
        de_depois = {x.id: (k, x) for k, x in enumerate(lista_depois)}
        for ident, (k, x) in de_antes.items():
            if ident not in de_depois:
                apagados.append(Entrada(ident, tipo, pav_id, k, objeto=x))
            elif x != de_depois[ident][1]:
                alterados.append(Entrada(ident, tipo, pav_id, antes=copy.deepcopy(x),
                                         depois=copy.deepcopy(de_depois[ident][1])))
        criados += [Entrada(ident, tipo, pav_id, k, objeto=copy.deepcopy(x))
                    for ident, (k, x) in de_depois.items() if ident not in de_antes]
    return Diferenca(descricao, antes.id, criados=tuple(criados), alterados=tuple(alterados),
                     apagados=tuple(apagados))


def diferenca_dos_grupos(edificio, grupos) -> Diferenca:
    """MET.22g: a diferença que leva os grupos do edifício à lista `grupos` (a do organizador da vista 3D)."""
    antes, depois = {g.id: (k, g) for k, g in enumerate(edificio.grupos_3d)}, {g.id: (k, g) for k, g in enumerate(grupos)}
    tipo = "GrupoOrganizador"
    return Diferenca("Alterar grupos do organizador", edificio.id,
                     criados=tuple(Entrada(i, tipo, "", k, objeto=copy.deepcopy(g)) for i, (k, g) in depois.items() if i not in antes),
                     alterados=tuple(Entrada(i, tipo, "", antes=copy.deepcopy(antes[i][1]), depois=copy.deepcopy(g))
                                     for i, (_k, g) in depois.items() if i in antes and g != antes[i][1]),
                     apagados=tuple(Entrada(i, tipo, "", k, objeto=copy.deepcopy(g)) for i, (k, g) in antes.items() if i not in depois))


_LISTAS_DA_PLANTA = tuple(lista for t, lista in LISTAS.items() if t not in DO_EDIFICIO)


def _containers(edificio) -> list[list]:
    listas = [getattr(edificio, LISTAS[t]) for t in DO_EDIFICIO]      # pilares, eixos, documentos e vistas (P.7a)
    # RS.4 (23/12/2026): todas as listas de `LISTAS`; a enumeração à mão deixava de fora paredes, piscinas, alinhamentos e
    # os tipos da laje protendida, e o comando recusado os deixava no modelo
    for pav in edificio.pavimentos:
        listas += [getattr(pav, lista) for lista in _LISTAS_DA_PLANTA]
    return listas


# M4 (12/12/2026, Eng. Rodrigo: comando abaixo de 100 ms): tipos cuja diferença o `executar` completa mexendo em
# OUTROS objetos por setattr dentro do bloco com rollback (`titulos_planta.completar_diferenca`: o grupo e as outras
# instâncias do título; `cotagem_automatica.completar_diferenca`: a cota automática travada). Com eles, o instantâneo
# guarda os campos de todos os objetos, como antes
_TIPOS_QUE_COMPLETAM = frozenset({"DesenhoPlanta", "GrupoTitulosPlanta"})


def _instantaneo(edificio, dif: "Diferenca | None" = None):
    """Listas (os mesmos objetos, na ordem) e os valores de cada campo, para o rollback. Sem cópia:
    `aplicar` troca valores com setattr e nunca muda um valor por dentro, então os originais
    ficam intactos e voltam como os mesmos objetos.
    M4 (12/12/2026): com `dif` sem os `_TIPOS_QUE_COMPLETAM`, só os campos dos objetos que a diferença altera ou apaga
    (os únicos em que `aplicar` faz setattr; os criados entram nas listas, que voltam inteiras): ler os 4,8 mil objetos
    do OBRA-7 custava 4,5 ms por comando."""
    # item 7 do 3º ranking (13/12/2026): a cópia da lista pelos itens crus (`list.copy` da classe base), sem montar os
    # documentos de desenho guardados sob demanda (M10): o 1º comando depois de abrir a obra montava os 509 documentos
    # do OBRA-7. O documento ainda não montado não muda (o comando monta antes o que altera) e volta como estava
    listas = [(lista, list.copy(lista)) for lista in _containers(edificio)]
    leitores = _LEITORES_TODOS
    if dif is not None and not dif.niveis and not dif.armaduras and not any(e.tipo in _TIPOS_QUE_COMPLETAM for e in (*dif.criados, *dif.alterados,
                                                                            *dif.apagados)):
        objs = {id(b): b for b in el_enc.do_fechamento(edificio, dif)}
        for e in (*dif.alterados, *dif.apagados):
            try:
                obj = localizar(edificio, e.id)[3]
            except ComandoRecusado:
                continue
            objs[id(obj)] = obj
        campos = [(obj, (leitores.get(type(obj)) or _leitor_todos(type(obj)))(obj)) for obj in objs.values()]
        return listas, campos
    from estructo.modelo.documentos_sob_demanda import Pendente
    campos = [(obj, (leitores.get(type(obj)) or _leitor_todos(type(obj)))(obj))
              for _, objs in listas for obj in objs if type(obj) is not Pendente]
    # AS.2d: a diferença que muda os pavimentos (ou qualquer uma, ao simular): a lista deles e as cotas
    listas.append((edificio.pavimentos, list(edificio.pavimentos)))
    campos += [(p, (("cota", "pe_direito", "armadura_lajes_tqs"), (p.cota, p.pe_direito, p.armadura_lajes_tqs))) for p in edificio.pavimentos]
    campos.append((edificio, (("armaduras_guardadas",), (edificio.armaduras_guardadas,))))        # T.7e
    return listas, campos


# MS.5b (12/12/2026, modelador sem travar): os nomes de todos os campos da classe e um leitor deles numa tupla (em C,
# `attrgetter`); `fields()` por objeto era 2/3 do instantâneo (30 ms por comando no OBRA-7)
_LEITORES_TODOS: dict[type, Callable[[Any], tuple]] = {}


def _leitor_todos(classe: type) -> Callable[[Any], tuple]:
    nomes = tuple(f.name for f in fields(classe))
    if len(nomes) > 1:
        ler = attrgetter(*nomes)
        leitor = lambda obj: (nomes, ler(obj))              # noqa: E731
    elif nomes:
        um = attrgetter(nomes[0])
        leitor = lambda obj: (nomes, (um(obj),))            # noqa: E731
    else:
        leitor = lambda obj: (nomes, ())                    # noqa: E731
    _LEITORES_TODOS[classe] = leitor
    return leitor


def _restaurar(edificio, instantaneo) -> None:
    listas, campos = instantaneo
    for lista, objs in listas:
        lista[:] = objs
    for obj, (nomes, valores) in campos:
        for nome, valor in zip(nomes, valores):
            setattr(obj, nome, valor)


# --- Copiar planta (pedido de 11/11/2026 19h14) -------------------------------------------------------------------------
# Grupos que a janela oferece → tipos do modelo.
# pedido de 11/11/2026 20h52: o Copiar planta não vale para pilares (o pilar continua pelo nasce/morre do editor)
GRUPOS_COPIAR_PLANTA = {"Vigas": ("Viga",), "Lajes": ("Laje",),
                        "Aberturas e shafts": ("Abertura",), "Bordos": ("FechamentoBordo",),
                        "Furos em vigas": ("FuroViga",), "Consolos": ("Consolo",), "Escadas": ("Escada",),      # K.9b3
                        "Textos, cotas e desenhos": ("DesenhoPlanta",),
                        "Cargas pontuais": ("CargaPontual",),       # D-461
                        "Cargas de cobertura": ("CargaCobertura",),   # D-464
                        "Reservatórios": ("CargaReservatorio",)}      # D-470


def pavimento_acima(edificio, pavimento_id: str):
    """A planta imediatamente acima (pela cota), ou None."""
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    ids = [p.id for p in ordem]
    if pavimento_id not in ids:
        raise ComandoRecusado(f"planta {pavimento_id or 'vazia'} não existe")
    i = ids.index(pavimento_id)
    return ordem[i + 1] if i + 1 < len(ordem) else None


def copiar_planta(edificio, pavimento_id: str, grupos: Iterable[str], destino_id: str | None = None,
                  so: Iterable[str] | None = None) -> Diferenca:
    """Copia os elementos dos grupos escolhidos da planta `pavimento_id` para a planta `destino_id` (sem ela, a
    imediatamente acima), nas mesmas coordenadas (pedido de 11/11/2026 19h14). Relações entre copiados passam às cópias (apoios das vigas,
    contorno das lajes, laje da abertura, viga do furo, âncoras das cotas); os pilares não entram (são do edifício e
    continuam pelo nasce/morre, pedido de 11/11/2026 20h52). Furo cuja viga não vai junto fica de fora. O nome repetido na planta de cima ganha "'".
    `so`: copia só os elementos com estes ids (IU.TM2)."""
    escolhidos = None if so is None else set(so)
    grupos = [g for g in grupos if g in GRUPOS_COPIAR_PLANTA]
    if not grupos:
        raise ComandoRecusado("escolha o que copiar")
    origem = next(p for p in edificio.pavimentos if p.id == pavimento_id) if any(
        p.id == pavimento_id for p in edificio.pavimentos) else None
    if origem is None:
        raise ComandoRecusado(f"planta {pavimento_id or 'vazia'} não existe")
    if destino_id is None:
        destino = pavimento_acima(edificio, pavimento_id)
        if destino is None:
            raise ComandoRecusado(f"{origem.nome} é a última planta: não há planta acima para receber a cópia")
    else:
        # 23/11/2026 (Eng. Rodrigo): o pavimento de destino é escolhido na janela (o de cima continua o padrão)
        destino = next((p for p in edificio.pavimentos if p.id == destino_id), None)
        if destino is None:
            raise ComandoRecusado(f"planta de destino {destino_id or 'vazia'} não existe")
        if destino.id == origem.id:
            raise ComandoRecusado("o destino da cópia tem de ser outra planta")
    tipos = {t for g in grupos for t in GRUPOS_COPIAR_PLANTA[g]}
    criados = []
    ordem = [t for t in ("Viga", "Laje", "Abertura", "FechamentoBordo", "FuroViga", "Consolo", "Escada", "DesenhoPlanta",
                         "CargaPontual", "CargaCobertura", "CargaReservatorio") if t in tipos]
    objetos = [(t, o) for t in ordem for o in getattr(origem, LISTAS[t]) if escolhidos is None or o.id in escolhidos]
    mapa = {o.id: el._novo_id() for _t, o in objetos}
    usados = {t: [x.nome for x in getattr(destino, LISTAS[t])] for t in ordem}
    tamanhos = {t: len(getattr(destino, LISTAS[t])) for t in ordem}
    # pilares que existem na planta de cima depois da cópia (a cota amarrada a eles continua amarrada)
    # (o que sobe da planta de cima e o que morre nela; a âncora tem de existir lá)
    from estructo.desenho.cotas import mapa_de_ancoras
    pilares_no_destino = {p.id for p in edificio.pilares
                          if any(t is not None for t in el.lances_no_nivel(edificio, p, destino.id))}
    no_destino = set(mapa_de_ancoras(edificio, destino)) if any(
        d.ancoras for t, d in objetos if t == "DesenhoPlanta") else set()
    for tipo, obj in objetos:
        if tipo == "FuroViga" and obj.viga_id not in mapa:
            continue
        if tipo == "Consolo" and obj.hospedeiro_id not in mapa and obj.hospedeiro_id not in pilares_no_destino:
            continue
        novo = copy.deepcopy(obj)
        novo.id = mapa[obj.id]
        if hasattr(novo, "revisao"):
            novo.revisao = 0
        if hasattr(novo, "excecoes"):
            # revisão do J.18 (D-74): as exceções de repetição são da planta de origem; a cópia leva a definição base
            novo.excecoes = {}
        if isinstance(novo, el.DesenhoPlanta) and any(novo.ancoras):
            novo.pontos = [tuple(q) for q in _pontos_atuais_da_cota(edificio, origem.id, novo)]
        if isinstance(novo, el.Viga):
            novo.apoios = [mapa.get(i, i) for i in novo.apoios]
        elif isinstance(novo, el.Escada):
            # K.10c: o apoio copiado junto passa à cópia; o pilar que chega à planta de cima continua; o resto sai
            novo.apoios = apoios_da_copia(novo.apoios, mapa, pilares_no_destino)
        elif isinstance(novo, el.Laje):
            novo.vigas_contorno = [mapa.get(i, i) for i in novo.vigas_contorno]
            el.ajustes_da_copia(novo, mapa)
            if novo.rampa:                             # VI.10e7: fica o nível da própria planta que o destino também tem
                numeros = {None, *(a.numero for a in destino.niveis_auxiliares)}
                for campo in ("nivel_inicio", "nivel_fim"):
                    nivel = getattr(novo, campo)
                    if nivel is not None and (nivel.pavimento is not None or nivel.auxiliar not in numeros):
                        setattr(novo, campo, None)
        elif isinstance(novo, el.Abertura):
            novo.laje_id = mapa.get(novo.laje_id, "")
        elif isinstance(novo, el.FuroViga):
            novo.viga_id = mapa[obj.viga_id]
        elif isinstance(novo, cs.Consolo):
            novo.hospedeiro_id = mapa.get(obj.hospedeiro_id, obj.hospedeiro_id)
        elif isinstance(novo, el.DesenhoPlanta) and any(novo.ancoras):
            # amarrada a pilar que chega à planta de cima: continua; a elemento copiado junto: passa à cópia; ao que
            # fica (ou ao pilar que não sobe): solta-se no ponto em que ele está
            pilares = {p.id for p in edificio.pilares}
            novo.ancoras = [a if a and a.split("|", 1)[0] in pilares and a in no_destino
                            else _ancora_copiada(a, mapa) for a in novo.ancoras]
        if getattr(novo, "nome", ""):
            while novo.nome in usados[tipo]:
                novo.nome += "'"
            usados[tipo].append(novo.nome)
        criados.append(Entrada(novo.id, tipo, destino.id, tamanhos[tipo], novo))
        tamanhos[tipo] += 1
    if not criados:
        raise ComandoRecusado(f"nada a copiar de {origem.nome} para {destino.nome}")
    return Diferenca(f"Copiar planta {origem.nome} → {destino.nome} ({len(criados)} elemento(s))",
                     edificio.id, criados=tuple(criados))
