"""Elementos físicos: pilares, vigas, lajes e aberturas (D.2K e H.1). Sem Qt e sem cálculo.

H.1 (contrato PhysicalElement, PLANEJAMENTO 8.1 e 8.2): todo elemento tem ID persistente e revisão
própria; as relações entre elementos são por ID, nunca pelo nome (renomear V12 não quebra nada):
viga apoiada em pilar ou viga, laje contornada por vigas, abertura hospedada numa laje.

Só o que o usuário define no painel Propriedades: seção por planta, onde o pilar nasce e morre,
como trabalha, vínculos, detalhamento e os dados de modelo da viga. Nenhum valor aqui é resultado
de engenharia; os critérios que dependem da norma ficam "conforme critérios" (None) até o motor.

Unidades internas do ADR-0001: m, rad, MPa, kN/m (mola de translação), kN·m/rad (mola de rotação).
O pilar pertence ao edifício e tem uma seção por planta (lance) entre a planta em que nasce e a
planta em que morre. A viga pertence à planta (pavimento), como no TQS.
"""
from __future__ import annotations

import copy
import math
import pickle
from dataclasses import dataclass, field, fields
from functools import lru_cache
from itertools import chain
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.modelo import flambagem
from estructo.modelo.formas_nervura import FormaNervura, validar_forma
from estructo.modelo.niveis import NivelVinculado


def _novo_id() -> str:
    from estructo.modelo.ids import novo_id
    return novo_id()


FORMAS_PILAR = ("Retangular", "Em L", "Em U", "Em T", "Circular", "Poligonal", "Perfil")
INSERCOES_PILAR = ("Centro", "Canto 1", "Canto 2", "Canto 3", "Canto 4")
# D-276 (decisão do Eng. Rodrigo, 14/11/2026): "Vinculado no solo" é o padrão e não exige fundação lançada; na última
# opção o apoio embaixo é reconhecido sozinho (sapata ou bloco que lista o pilar, pilar abaixo, muro ou cortina)
APOIOS_PILAR = ("Vinculado no solo", "Viga", "Laje", "Pilar, sapata, bloco, tubulão ou cortina")
APOIOS_PILAR_ANTIGOS = {"Fundação ou solo": APOIOS_PILAR[0], "Pilar, bloco, sapata ou tubulão": APOIOS_PILAR[3]}
BASE_DO_PILAR = "base"               # MET.43c: a chave de `Pilar.semirrigidas`
TRABALHO_PILAR = ("Compressão", "Tração e compressão", "Compatibilização", "Só tração (tirante)",
                  "Só compressão (escora)")
VINCULOS_PILAR = ("Conforme critérios", "Articulado contínuo", "Articulado independente", "Elástico contínuo",
                  "Elástico independente")
PILAR_PAREDE = ("Não", "Inércia à torção não calculada", "Inércia à torção aproximada", "Discretizado")
NAO_LINEARIDADE_PILAR = ("Pilar", "Parede não fissurada", "Parede fissurada")
AMBIENTES = ("Normal", "Solo")
ESCOPOS_SECAO = ("todas", "atual")    # todas as plantas com a mesma seção ou só a planta atual

ALINHAMENTOS_VIGA = ("Eixo", "Face inferior", "Face superior")
MESA_COLABORANTE = ("Padrão da norma", "Máxima", "Fixa")
TRABALHO_VIGA = ("Viga", "Tirante", "Escora")
TRANSICAO_VIGA = ("Pela geometria", "Sempre", "Nunca")
DETALHAR_VIGA = ("Sim", "Não", "Como viga de compatibilização")
# tipo do estribo escolhido no editor de armaduras (pedido do Eng. Rodrigo, 18/11/2026; D-413): «Automático» segue os
# critérios (fechado com torção, aberto onde pode se o critério estiver ligado)
TIPOS_ESTRIBO_VIGA = ("Automático", "Normal", "Fechado", "Aberto", "Em C")
# FR.3a (procedimento França 9074, D-1163): ação local na borda da viga, verificada à parte (`vigas.acao_local`)
ACOES_LOCAIS_VIGA = ("Nenhuma", "Balancim", "Gancho de fachada", "Impacto de veículo")
# protensão marcada no modelador, nas propriedades da viga (pedido do Eng. Rodrigo, 23/11/2026): só a viga marcada abre
# no editor de armaduras como protendida (aba «Protensão», elevação dos cabos)
PROTENSAO_VIGA = ("Não", "Viga protendida", "Viga faixa protendida")

ALVEOLAR = "Alveolar"                                    # PRE.8: painéis pré-moldados, só no edifício pré-moldado
LAJE_PI = "Painel π"                                      # PRE.23: painéis duplo T, também só no pré-moldado
LAJES_DE_PAINEIS = (ALVEOLAR, LAJE_PI)
TIPOS_LAJE = ("Maciça", "Nervurada", "Treliçada", ALVEOLAR, LAJE_PI)
# K.9b5 (D-116): modelo estrutural da escada. Lisa: laje inclinada com os degraus por cima; plissada: laje dobrada de
# espessura constante (espelhos e pisos); espinha de peixe: viga central inclinada e degraus em balanço dos dois lados;
# em balanço: viga lateral inclinada e degraus em balanço de um lado.
TIPOS_ESCADA_GIRO = ("Em L", "Em U", "Helicoidal")    # K.9d4 (D-2800): mudam de direção; geometria em `escadas_giro`
TIPOS_ESCADA = ("Lisa", "Plissada", "Espinha de peixe", "Balanço", *TIPOS_ESCADA_GIRO)
GIROS_ESCADA = ("Esquerda", "Direita")         # olhando do pé
# K.10b (pedido de 13/11/2026 12h02; contrato com a frente de Análise): apoios da escada
TIPOS_APOIO_ESCADA = ("Viga", "Pilar", "Laje", "Muro", "Bloco")   # K.10f: a escada também nasce num bloco


def tipo_de_apoio(tipo_do_elemento: str) -> str:
    """K.10f: nome do tipo de apoio da escada a partir do tipo do elemento (`comandos.localizar`)."""
    return {"BlocoEstacas": "Bloco"}.get(tipo_do_elemento, tipo_do_elemento)
EXTREMOS_APOIO_ESCADA = ("Início", "Fim", "Patamar")
LIGACOES_APOIO_ESCADA = ("Articulada", "Engastada")
LADOS_VIGA_ESCADA = ("Esquerdo", "Direito")
AJUSTES_PISO = ("Último", "Primeiro")          # K.10l: o piso que fica com a sobra da linha de subida
# Conforto do degrau pela fórmula de Blondel, 2e + p (decisão do Eng. Rodrigo em 12/11/2026 14h59), sobre o degrau
# acabado; faixa padrão a da NBR 9050 (rotas acessíveis, escadas), de 0,63 a 0,65 m, até a resposta sobre a faixa (D-116)
BLONDEL_MIN, BLONDEL_MAX = 0.63, 0.65   # m; padrões dos critérios escadas_blondel_* (K.10j); a verificação com o critério
# do projeto vai para a Central de avisos depois do processamento (P.13)
ESPESSURA_MINIMA_PLISSADA = 0.12   # m, decisão do Eng. Rodrigo em 12/11/2026 14h58 (D-116)     # lado da viga do balanço, olhando do pé para o topo
TIPOS_ELEMENTO = ("Pilar", "Viga", "Laje", "Abertura")
NATUREZAS_CARGA = ("Permanente", "Variável")


@dataclass
class CargaAplicada:
    """K.4a: carga lançada num elemento (PLANEJAMENTO 4.4, CAR-02 e CAR-03): por área na laje (kN/m²), linear na viga
    (kN/m), em unidade interna (ADR-0001). `origem` guarda de onde veio (biblioteca NBR 6120: arquivo, tabela,
    categoria, descrição, valor e unidade do arquivo, como `cargas.biblioteca.OrigemCarga`); mudar a biblioteca depois
    não muda a carga lançada. Sem origem = valor digitado."""
    natureza: str = NATUREZAS_CARGA[0]
    valor: float = 0.0
    descricao: str = ""
    origem: dict[str, Any] | None = None
    # fatia 1 da frente de cargas (22/11/2026, D-460): caso de carga do edifício (`CasoCarga.id`); vazio = o caso
    # padrão da natureza (Permanente ou Variável), como os arquivos anteriores
    caso: str = ""
    # fatia 2 (D-467): só na viga, o trecho carregado (início, fim) em metros ao longo do eixo a partir do primeiro
    # ponto; None = a viga inteira
    trecho: tuple[float, float] | None = None
    # fatia 3 (D-468): só na laje, o polígono carregado (m, coordenadas da planta, como o contorno); a carga por área
    # vale só dentro dele. None = a laje inteira
    regiao: list[tuple[float, float]] | None = None
    # T.10 (Eng. Rodrigo, 05/12/2026: «em vigas faixa, a largura é considerável então deve ser possível distribuir uma
    # carga por m² sobre ela, como se fosse uma laje»; D-1017): só na viga, `valor` em kN/m² sobre a largura em planta;
    # a carga linear é valor × b (`carga_linear_da_viga`)
    por_area: bool = False


def largura_de_carga_da_viga(viga) -> float:
    """m: a largura em planta que recebe a carga por área da viga (D-1017). Com seção por trecho (D-411), a maior das
    larguras, hipótese conservadora (a carga por área vale na viga inteira ou no trecho dela)."""
    larguras = [float(viga.b)] + [float(t["b"]) for t in (getattr(viga, "secoes_trecho", None) or [])
                                  if isinstance(t, dict) and "b" in t]
    return max(larguras)


def carga_linear_da_viga(carga, viga) -> float:
    """kN/m da carga lançada na viga: o valor (linear) ou valor × largura (carga por área, D-1017)."""
    if getattr(carga, "por_area", False):
        return float(carga.valor) * largura_de_carga_da_viga(viga)
    return float(carga.valor)


_ATOMOS = (float, int, str, bool, type(None))
_VAZIOS = frozenset((list, dict))
_ATOMOS_SET, _SO_TUPLA, _SO_REAL = frozenset(_ATOMOS), frozenset((tuple,)), frozenset((float,))


def _copia_funda(self, memo):
    """M3 (13/12/2026, modelador sem travar): o `copy.deepcopy` destes objetos pequenos e numerosos (os ~3 mil vazios
    de uma nervurada, as cargas lineares), sem o `__reduce_ex__` genérico: o mesmo resultado (objeto novo da mesma
    classe, o `memo` respeitado, cada campo copiado fundo), com os números, textos e tuplas de números passados como
    estão, como o `deepcopy` já faz com eles. O grip numa nervurada copiava a laje 4 vezes (histórico e ajuste)."""
    cls = type(self)
    novo = cls.__new__(cls)
    memo[id(self)] = novo
    estado = {}
    for chave, valor in self.__dict__.items():
        tipo = type(valor)
        if tipo in _ATOMOS or (tipo is tuple and all(type(x) in _ATOMOS for x in valor)):
            estado[chave] = valor
        elif tipo in _VAZIOS and not valor:                  # MT.2h
            estado[chave] = memo.setdefault(id(valor), tipo())
        elif chave in _CAMPOS_DE_DADOS:
            estado[chave] = copia_dos_dados(valor, memo)
        else:
            estado[chave] = copy.deepcopy(valor, memo)
    novo.__dict__.update(estado)
    return novo


# IU.F149 (20/12/2026, apagar viga ≤ 50 ms): os campos que guardam só dados lidos do TQS (dicionários e listas de
# números e textos, o desenho de cada viga e pilar); `copy.deepcopy` andava neles nó a nó em Python (0,15 a 0,35 ms por
# viga do LAZER da OBRA-7, copiada 4 a 6 vezes a cada Delete)
_CAMPOS_DE_DADOS = frozenset({"armadura_tqs", "desenho_tqs"})


def copia_dos_dados(valor, memo=None):
    """IU.F149: a cópia funda de um dicionário de dados pela ida e volta do `pickle` (em C), o mesmo que o `deepcopy`
    devolve para dados puros (mesmos tipos, valores e ordem; objetos repetidos lá dentro continuam um só), com o `memo`
    respeitado. O que o `pickle` não leva (e qualquer valor que não seja `dict`) cai no `deepcopy` de sempre."""
    if memo is None:
        memo = {}
    ja = memo.get(id(valor))
    if ja is not None:
        return ja
    if type(valor) is dict:
        try:
            novo = pickle.loads(pickle.dumps(valor, pickle.HIGHEST_PROTOCOL))
        except Exception:  # noqa: BLE001 (o que não vai pelo pickle vai pelo deepcopy, como antes)
            return copy.deepcopy(valor, memo)
        memo[id(valor)] = novo
        copy._keep_alive(valor, memo)
        return novo
    return copy.deepcopy(valor, memo)


def copia_do_campo(nome: str, valor):
    """IU.F149: `copy.deepcopy(valor)` de um campo de elemento, com os campos de dados do TQS pela `copia_dos_dados`."""
    if nome in _CAMPOS_DE_DADOS:
        return copia_dos_dados(valor)
    tipo = type(valor)
    if tipo in _ATOMOS_SET:
        return valor
    if tipo in _VAZIOS and not valor:                  # MT.2h: a maior parte das listas do elemento está vazia
        return tipo()
    if tipo is list and (_ATOMOS_SET.issuperset(map(type, valor)) or _so_pontos(valor)):          # MT.2i: ids, números e contornos
        return valor[:]
    return copy.deepcopy(valor)


def _copia_dos_vazios(vazios, memo):
    """IU.F107 (15/12/2026, comandos ≤ 50 ms): a lista dos vazios de uma nervurada (1.644 na maior laje da OBRA-7)
    copiada sem passar o `deepcopy` vazio a vazio: cada `VazioLaje` só de números e da tupla de números do centro ganha
    um objeto novo com os mesmos valores (o que o `deepcopy` faz com eles), o `memo` respeitado (o mesmo vazio duas
    vezes na lista continua um objeto só). Qualquer outro conteúdo cai no `deepcopy` de sempre. Apagar uma viga ao
    lado de duas nervuradas copiava cada nervura ~10 vezes (ajuste das lajes, histórico, aplicar) a ~2,4 ms cada."""
    if type(vazios) is not list:
        return copy.deepcopy(vazios, memo)
    global _copiar_vazios_rs
    if _copiar_vazios_rs is ...:
        _copiar_vazios_rs = _copiar_vazios_do_nucleo()
    if _copiar_vazios_rs is not None:    # IU.F150: o mesmo laço no núcleo compilado (nucleo/src/copias.rs)
        nova = _copiar_vazios_rs(vazios, VazioLaje, memo, copy.deepcopy)
        copy._keep_alive(vazios, memo)
        return nova
    nova: list = []
    memo[id(vazios)] = nova
    por = nova.append
    criar = object.__new__
    pegar = memo.get
    atomos = _ATOMOS_SET
    for v in vazios:
        ja = pegar(id(v))
        if ja is not None:
            por(ja)
            continue
        if type(v) is VazioLaje:
            d = v.__dict__
            try:
                c = d["centro"]
                simples = (len(d) == 3 and type(c) is tuple and len(c) == 2 and type(c[0]) in atomos
                           and type(c[1]) in atomos and type(d["medida_x"]) in atomos and type(d["medida_y"]) in atomos)
            except KeyError:
                simples = False
            if simples:
                n = criar(VazioLaje)
                n.__dict__.update(d)
                memo[id(v)] = n
                por(n)
                continue
        por(copy.deepcopy(v, memo))
    copy._keep_alive(vazios, memo)
    return nova


def _copiar_vazios_do_nucleo():
    """IU.F150 (20/12/2026): a `_copia_dos_vazios` no núcleo compilado (3,5× mais rápida; a nervura é copiada 3 vezes a
    cada Delete perto dela), ou None (sem a biblioteca, núcleo antigo ou `ESTRUCTO_NUCLEO=python`): o laço abaixo, que
    é a referência (`tests/test_copia_vazios_nucleo_iu_f150.py` compara os dois)."""
    from estructo.geometria import nucleo
    if VazioLaje.__new__ is not object.__new__:   # o núcleo cria o objeto pelo `tp_new` do `object`
        return None
    return getattr(nucleo.modulo(), "copiar_vazios", None)


_copiar_vazios_rs = ...           # na 1ª cópia (a classe `VazioLaje` vem depois)


def _copia_de_pontos(valor, memo):
    """MT.2b: o `deepcopy` de um contorno, ou de uma lista deles: listas novas com as mesmas tuplas de números, que o `deepcopy` também não copia.
    A nervura de uma laje de painéis tem centenas de pontos e é copiada várias vezes por comando. Qualquer outro conteúdo cai no `deepcopy`."""
    if type(valor) is not list:
        return copy.deepcopy(valor, memo)
    ja = memo.get(id(valor))
    if ja is not None:
        return ja
    if _so_pontos(valor):                                    # um contorno
        nova = memo[id(valor)] = list(valor)
        return nova
    nova = memo[id(valor)] = []
    criar = object.__new__
    for x in valor:
        if type(x) is PainelLaje and id(x) not in memo:      # MT.2i: o painel sem abertura, com o contorno só dele, numa passada
            d = x.__dict__
            c = d.get("contorno")
            if len(d) == 4 and type(c) is list and d.get("furos") == [] and id(c) not in memo and id(d["furos"]) not in memo and _so_pontos(c) \
                    and type(d.get("corte_0")) is float and type(d.get("corte_1")) is float:
                novo = memo[id(x)] = criar(PainelLaje)
                memo[id(c)], memo[id(d["furos"])] = outro = list(c), []
                novo.__dict__.update(d)
                novo.contorno, novo.furos = outro
                nova.append(novo)
                continue
        if type(x) is tuple and _ATOMOS_SET.issuperset(map(type, x)):
            nova.append(x)
        elif type(x) is PainelLaje:                          # MT.2h: sem a volta pelo `deepcopy`
            nova.append(memo.get(id(x)) or _copia_dos_paineis(x, memo))
        else:
            nova.append(_copia_de_pontos(x, memo))
    copy._keep_alive(valor, memo)
    return nova


def _so_pontos(lista) -> bool:
    return _SO_TUPLA.issuperset(map(type, lista)) and _ATOMOS_SET.issuperset(map(type, chain.from_iterable(lista)))


def _copia_rasa(self):
    """MT.2i: o `copy.copy` de um objeto comum, sem o `__reduce_ex__` genérico."""
    novo = object.__new__(type(self))
    novo.__dict__.update(self.__dict__)
    return novo


def _copia_dos_paineis(self, memo):
    """MT.2b: como `_copia_funda`, com os contornos pela `_copia_de_pontos`."""
    novo = object.__new__(type(self))
    memo[id(self)] = novo
    novo.__dict__.update({k: v if type(v) in _ATOMOS_SET else _copia_de_pontos(v, memo) for k, v in self.__dict__.items()})
    return novo


def _copia_da_nervura(self, memo):
    """IU.F107: como `_copia_funda`, com os vazios pela `_copia_dos_vazios`."""
    cls = type(self)
    novo = cls.__new__(cls)
    memo[id(self)] = novo
    estado = {}
    for chave, valor in self.__dict__.items():
        tipo = type(valor)
        if tipo in _ATOMOS or (tipo is tuple and all(type(x) in _ATOMOS for x in valor)):
            estado[chave] = valor
        elif tipo in _VAZIOS and not valor:                  # MT.2h
            estado[chave] = memo.setdefault(id(valor), tipo())
        elif chave == "vazios":
            estado[chave] = _copia_dos_vazios(valor, memo)
        elif tipo is FormaNervura and id(valor) not in memo and _ATOMOS_SET.issuperset(map(type, valor.__dict__.values())):      # MT.2i
            estado[chave] = memo[id(valor)] = _copia_rasa(valor)
        elif chave in ("paineis", "faixas_moldadas"):
            estado[chave] = _copia_de_pontos(valor, memo)
        else:
            estado[chave] = copy.deepcopy(valor, memo)
    novo.__dict__.update(estado)
    return novo


@dataclass
class CargaLinearLaje:
    """K.4d: carga linear sobre a laje, ao longo de uma polilinha em planta (parede sobre laje; PLANEJAMENTO 4.4,
    CAR-02, e MOD-14), em kN/m (unidade interna, ADR-0001). Mesmos campos da `CargaAplicada`, mais os `pontos` (m,
    coordenadas da planta, como o contorno da laje). Total = valor × comprimento da polilinha (equilíbrio)."""
    pontos: list[tuple[float, float]] = field(default_factory=list)
    natureza: str = NATUREZAS_CARGA[0]
    valor: float = 0.0
    descricao: str = ""
    origem: dict[str, Any] | None = None
    caso: str = ""             # D-460: como na `CargaAplicada`

    __deepcopy__ = _copia_funda


COMPONENTES_PONTUAL = ("FX", "FY", "FZ", "MX", "MY")   # D-462: forças em kN, momentos em kN·m


@dataclass
class CargaPontual:
    """Fatia 1 da frente de cargas (22/11/2026, D-461 e D-462): carga concentrada lançada num ponto da planta
    (PLANEJAMENTO 4.4, CAR-02, MOD-14: «concentrada»), como a do TQS: componentes FX, FY, FZ (kN) e MX, MY (kN·m) nos
    eixos globais da planta, cada uma com a parcela permanente e a variável (unidades internas, ADR-0001).
    Convenção (D-462): FX e FY no sentido de +x e +y; FZ positiva PARA BAIXO (gravidade, como o valor das outras
    cargas); MX e MY pela regra da mão direita em torno de +x e +y.
    É um elemento da planta com ID próprio: não guarda quem a recebe; quem recebe se acha pela posição no
    processamento (pilar, depois viga, depois laje: D-461). `pontos` tem um ponto só (m), para andar com
    Mover/Copiar/Girar/Espelhar como os outros elementos de pontos. Vale em todas as ocorrências do pavimento tipo.
    Cada parcela aponta para um caso do edifício (vazio = o padrão da natureza, D-460)."""
    nome: str = "C1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=lambda: [(0.0, 0.0)])
    permanente: list[float] = field(default_factory=lambda: [0.0] * 5)    # FX, FY, FZ, MX, MY
    variavel: list[float] = field(default_factory=lambda: [0.0] * 5)
    caso_permanente: str = ""
    caso_variavel: str = ""
    descricao: str = ""
    origem: dict[str, Any] | None = None
    revisao: int = 0

    @property
    def ponto(self) -> tuple[float, float]:
        return tuple(self.pontos[0]) if self.pontos else (0.0, 0.0)

    def parcela(self, natureza: str) -> list[float]:
        return list(self.permanente if natureza == NATUREZAS_CARGA[0] else self.variavel)

    def caso(self, natureza: str) -> str:
        return self.caso_permanente if natureza == NATUREZAS_CARGA[0] else self.caso_variavel


@dataclass
class AlinhamentoAlvenaria:
    """Parede indicada na verificação das flechas (pedido do Eng. Rodrigo, 28/11/2026: «Habilite a opção de indicar os
    alinhamentos de alvenaria»; D-724, item 5): um alinhamento em planta (m) sobre o qual a flecha relativa e a
    distorção se verificam contra a linha das paredes da Tabela 13.3 da NBR 6118:2023. Sem carga e sem rigidez: não
    entra na análise (a parede com peso se lança como carga linear, D-463, e já vira alinhamento sozinha)."""
    nome: str = "Parede 1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    descricao: str = ""
    revisao: int = 0


@dataclass
class CargaCobertura:
    """Frente de cargas (22/11/2026, pedido do Eng. Rodrigo; D-464): carga de cobertura (telhado) lançada como um
    retângulo em planta sobre a região que a cobertura ocupa (PLANEJAMENTO 4.4, MOD-15). O peso vem da composição do
    telhado (NBR 6120:2019, Tabela 6, peso na superfície HORIZONTAL, já com a estrutura de suporte), guardado em kN/m²
    na parcela permanente no lançamento (`composicao` = código em `estructo.cargas.cobertura.TELHADOS`; vazio =
    valor digitado); a parcela variável (sobrecarga da cobertura) é digitada. Unidades internas (ADR-0001).
    Quem recebe (D-464): sob o retângulo, a laje, a viga ou o pilar do ponto (regra da D-461); fora deles, a viga ou
    o pilar mais próximo, pela área de influência (charneiras a 45°). `pontos` = os 4 vértices do retângulo (m),
    para andar com Mover/Copiar/Girar/Espelhar como os outros elementos de pontos."""
    nome: str = "CB1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    composicao: str = ""
    permanente: float = 0.0          # kN/m² na projeção horizontal
    variavel: float = 0.0            # kN/m²
    caso_permanente: str = ""
    caso_variavel: str = ""
    descricao: str = ""
    origem: dict[str, Any] | None = None
    revisao: int = 0

    def parcela(self, natureza: str) -> float:
        return float(self.permanente if natureza == NATUREZAS_CARGA[0] else self.variavel)

    def caso(self, natureza: str) -> str:
        return self.caso_permanente if natureza == NATUREZAS_CARGA[0] else self.caso_variavel

    @property
    def area(self) -> float:
        """Área em planta (m², fórmula do laço de Gauss)."""
        p = list(self.pontos)
        return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1]
                       for i in range(len(p)))) / 2.0 if len(p) >= 3 else 0.0


@dataclass
class CargaReservatorio:
    """Frente de cargas (22/11/2026, pedido do Eng. Rodrigo; D-470): reservatório circular (caixa d'água) lançado pelo
    centro em planta. A carga é o peso da água (`estructo.cargas.reservatorios`: γw × capacidade), uniforme no círculo
    da base (`diametro`, m), na natureza e no caso escolhidos (padrão Permanente, hipótese conservadora da D-470).
    `modelo` = código do catálogo (vazio = dimensões digitadas). `pontos` = [centro] (m), para andar com
    Mover/Copiar/Girar/Espelhar. Quem recebe: como a cobertura (D-464): a laje, a viga ou o pilar sob cada parte do
    círculo; a parte fora deles vai ao apoio mais próximo. O centro tem de cair na projeção da estrutura (D-466)."""
    nome: str = "RS1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    modelo: str = ""
    capacidade: float = 1000.0         # L
    diametro: float = 1.16             # m, da base (apoio)
    altura: float = 0.0                # m, com tampa (só informação)
    natureza: str = NATUREZAS_CARGA[0]
    caso_id: str = ""                  # D-460: caso do edifício (vazio = padrão da natureza)
    descricao: str = ""
    revisao: int = 0

    @property
    def ponto(self) -> tuple[float, float]:
        return tuple(self.pontos[0]) if self.pontos else (0.0, 0.0)

    @property
    def peso(self) -> float:
        """kN, só a água (γw × V; D-470)."""
        from estructo.cargas.reservatorios import peso_agua
        return peso_agua(self.capacidade)

    def parcela(self, natureza: str) -> float:
        """kN da natureza (o total na natureza do reservatório, zero na outra)."""
        return self.peso if natureza == self.natureza else 0.0

    def caso(self, natureza: str) -> str:
        return self.caso_id if natureza == self.natureza else ""


def construir_carga_reservatorio(dados: dict[str, Any], construir) -> "CargaReservatorio":
    """D-470: os pontos do JSON viram tuplas."""
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _pontos_do_arquivo(bruto["pontos"])
    return construir(CargaReservatorio, bruto, "carga_reservatorio")


def validar_carga_reservatorio(c: Any, base: str) -> list:
    """D-470: centro válido; capacidade e diâmetro positivos; natureza conhecida; modelo do catálogo (ou vazio)."""
    from estructo.cargas.reservatorios import POR_CODIGO
    from estructo.modelo import ERRO, Problema
    if not isinstance(c, CargaReservatorio):
        return [Problema(ERRO, base, "Reservatório inválido.")]
    nome = c.nome or "reservatório"
    p: list = []
    if not (isinstance(c.pontos, list) and len(c.pontos) == 1 and _pontos_validos(c.pontos)):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: o reservatório precisa do centro (um ponto)."))
    if not (_finito(c.capacidade) and c.capacidade > 0):
        p.append(Problema(ERRO, f"{base}.capacidade", f"{nome}: capacidade inválida."))
    if not (_finito(c.diametro) and c.diametro > 0):
        p.append(Problema(ERRO, f"{base}.diametro", f"{nome}: diâmetro da base inválido."))
    if c.natureza not in NATUREZAS_CARGA:
        p.append(Problema(ERRO, f"{base}.natureza", f"{nome}: natureza de carga desconhecida ({c.natureza})."))
    if c.modelo and c.modelo not in POR_CODIGO:
        p.append(Problema(ERRO, f"{base}.modelo", f"{nome}: modelo de reservatório desconhecido ({c.modelo})."))
    return p


@dataclass
class CargaEmpuxo:
    """EMP.1 (D-2274, 13/12/2026; decisão do Eng. Rodrigo «Só o empuxo agora»): carga de empuxo lateral numa face, como
    a do Modelador do TQS («Cargas de empuxo sobre uma face», `SoilPressureLoad`, docs.tqs.com.br id 3732): uma linha
    em planta (dois pontos, m), guardada na planta do TOPO (o TQS cria o objeto na planta do topo), que atua da planta
    `pavimento_base_id` até esta. Pressões horizontais (kN/m²) na base e no topo, lineares entre elas: `g_*` a parte
    permanente e `q_*` a acidental. `caso`: número do caso de empuxo independente (TQS: Dados do edifício > Cargas >
    Adicionais > Empuxo, «cada caso combina separadamente»). Para o lado do aterro vale o do TQS: a carga empurra para
    a esquerda de quem anda do 1º ao 2º ponto (a conferir na sonda da EMP.2). Sem o muro: é a carga solta, como o TQS
    (o `Muro` integrado do Estructo continua como opção). A repartição aos pilares (até 1 m da linha, PARFOR.DAT) é da
    EMP.2, medida no TQS."""
    pontos: list = field(default_factory=list)
    pavimento_base_id: str = ""
    id: str = field(default_factory=_novo_id)
    g_base: float = 0.0
    g_topo: float = 0.0
    q_base: float = 0.0
    q_topo: float = 0.0
    caso: int = 1
    descricao: str = ""
    nome: str = "EMP"
    revisao: int = 0


def construir_carga_empuxo(dados: dict[str, Any], construir) -> "CargaEmpuxo":
    """EMP.1: os pontos do JSON viram tuplas."""
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _pontos_do_arquivo(bruto["pontos"])
    return construir(CargaEmpuxo, bruto, "carga_empuxo")


def validar_carga_empuxo(c: Any, base: str, cota_do_pavimento: dict, cota_propria: float) -> list:
    """EMP.1: dois pontos distintos; planta-base que existe e fica abaixo da planta da carga; pressões finitas e ≥ 0;
    caso inteiro ≥ 1. `cota_do_pavimento`: id → cota (m)."""
    from estructo.modelo import ERRO, Problema
    if not isinstance(c, CargaEmpuxo):
        return [Problema(ERRO, base, "Carga de empuxo inválida.")]
    nome = c.nome or "empuxo"
    p: list = []
    if not (_pontos_validos(c.pontos) and len(c.pontos) == 2
            and math.dist(c.pontos[0], c.pontos[1]) > 1e-6):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a carga de empuxo precisa de dois pontos distintos."))
    cota_base = cota_do_pavimento.get(c.pavimento_base_id)
    if cota_base is None:
        p.append(Problema(ERRO, f"{base}.pavimento_base_id", f"{nome}: a planta da base não existe."))
    elif not cota_base < cota_propria - 1e-9:
        p.append(Problema(ERRO, f"{base}.pavimento_base_id",
                          f"{nome}: a planta da base tem de ficar abaixo da planta da carga (o topo)."))
    for campo in ("g_base", "g_topo", "q_base", "q_topo"):
        v = getattr(c, campo)
        if not (_finito(v) and v >= 0):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: pressão de empuxo inválida ({campo})."))
    if not (isinstance(c.caso, int) and not isinstance(c.caso, bool) and c.caso >= 1):
        p.append(Problema(ERRO, f"{base}.caso", f"{nome}: o caso de empuxo é um número inteiro a partir de 1."))
    return p


PROTECOES_IMPACTO = ("Sem proteção", "Guia h ≤ 15 cm", "Guia 15 cm < h ≤ 50 cm", "Barreira h > 50 cm")


@dataclass
class ImpactoPilar:
    """Frente de cargas (22/11/2026, pedido do Eng. Rodrigo; D-465): impacto de veículo no pilar de estacionamento
    (NBR 6120:2019, Tabela 14), lançado no pilar numa planta (o piso por onde os veículos passam). Guarda a proteção, a
    distância do pilar à via (m) e a direção do tráfego (graus, anti-horário a partir de +x da planta); as forças saem de
    `estructo.cargas.impacto`. Ação excepcional (NBR 8681): fica fora das combinações até a fatia 4."""
    pilar_id: str = ""
    id: str = field(default_factory=_novo_id)
    protecao: str = PROTECOES_IMPACTO[0]
    distancia: float = 0.0
    angulo: float = 0.0
    descricao: str = ""
    nome: str = "IMP"           # rótulo (o comando dá «IMP P1»)
    revisao: int = 0


def retangulo_cobertura(a, b) -> list[tuple[float, float]]:
    """Os 4 vértices do retângulo de cantos opostos a e b, alinhado aos eixos da planta, no sentido anti-horário."""
    x0, x1 = sorted((float(a[0]), float(b[0])))
    y0, y1 = sorted((float(a[1]), float(b[1])))
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def sincronizar_perfil(barra) -> None:
    """MET.20b: b e h da viga ou do lance de aço são sempre os do perfil. Nome fora do catálogo: ficam (a validação acusa)."""
    if barra.perfil:
        from estructo.modelo.perfis_metalicos import catalogo
        p = catalogo().get(barra.perfil)
        if p is not None:
            barra.b, barra.h = p.b / 1000.0, p.h / 1000.0


@dataclass
class LancePilar:
    """Seção do pilar numa planta (lance entre esta planta e a de cima)."""
    pavimento_id: str
    b: float = 0.20        # m, dimensão na direção x local
    h: float = 0.40        # m, dimensão na direção y local
    # pilar poligonal (pedido de 09/11/2026 22h18, grip no vértice): vértices em m relativos ao ponto de inserção
    # (x; y), nos eixos globais; None = retângulo b × h pelo ângulo e pela inserção
    poligono: list[tuple[float, float]] | None = None
    # K.2e3 (decisão de 11/11/2026 22h25, D-83): pilar Em L e Em U pelas abas, (comprimento, espessura) em m. Em L:
    # [aba ao longo do x local, aba ao longo do y local]; Em U: [alma ao longo do x, aba da esquerda, aba da direita]
    # (as abas ao longo do y, com o comprimento total contando a alma). b e h viram a caixa envolvente.
    abas: list[tuple[float, float]] | None = None
    # pilar inclinado (Eng. Rodrigo, 27/11/2026; D-576): deslocamento (m) do ponto de inserção na base do lance e no
    # topo em relação ao x; y do pilar. Derivados de `Pilar.topo_dx`/`topo_dy` por `pilar_inclinado.atualizar` (chamado
    # por `sincronizar_lances`); 0 no pilar vertical
    dx: float = 0.0
    dy: float = 0.0
    dx_topo: float = 0.0
    dy_topo: float = 0.0
    # D-1553: faixas da torção laminar do TQS («LAMINAS» do LDF, um retângulo por faixa, m, referência qualquer: só a
    # forma entra no J). Importadas do TQS; sem elas, o pórtico divide as lâminas do Estructo (`pilares.torcao_laminar`)
    faixas_torcao: list[list[tuple[float, float]]] | None = None
    # MET.20b: nome do perfil de aço do lance (`modelo.perfis_metalicos`); "" = concreto. Com ele, b e h são a caixa do perfil
    # (mesa no x local e altura no y) e saem do catálogo; o polígono e as abas não valem
    perfil: str = ""
    flambagem: dict[str, float] = field(default_factory=dict)      # MET.35d: só o digitado, em metros (`modelo.flambagem`)

    def __post_init__(self) -> None:
        if self.poligono is not None:
            self.poligono = [(float(u), float(v)) for u, v in self.poligono]
        if self.abas is not None:
            self.abas = [(float(c), float(e)) for c, e in self.abas]
        if self.faixas_torcao is not None:
            self.faixas_torcao = [[(float(u), float(v)) for u, v in r] for r in self.faixas_torcao]
        sincronizar_perfil(self)


@dataclass
class Pilar:
    nome: str = "P1"
    id: str = field(default_factory=_novo_id)
    x: float = 0.0                     # m, posição em planta (ponto de inserção)
    y: float = 0.0
    angulo: float = 0.0                # rad
    forma: str = FORMAS_PILAR[0]
    canto_abas: str = "Canto 1"         # K.2e3: no pilar Em L, o canto da caixa em que as duas abas se encontram
    insercao: str = INSERCOES_PILAR[0]
    revestimento: float = 0.0          # m
    nasce_em: str = APOIOS_PILAR[0]
    nasce_pavimento_id: str = ""       # planta em cujo nível nasce (a de baixo do primeiro lance)
    morre_pavimento_id: str = ""       # planta em cujo nível morre (chega o último lance; D-590)
    lances: list[LancePilar] = field(default_factory=list)
    grupo_perfil: str = ""             # MET.21h: pilares de aço com as mesmas propriedades (`modelo.grupos_de_perfis`)
    cargas_3d: list = field(default_factory=list)              # MET.35: `cargas_3d.CargaNaBarra`, em metros desde a base
    trabalho: str = TRABALHO_PILAR[0]
    recebe_vento: bool = True
    inclinado: bool = False
    # pilar inclinado (Eng. Rodrigo, 27/11/2026; D-576): deslocamento (m) do ponto de inserção no topo do pilar (o nível
    # da planta em que ele morre, D-590) em relação ao da base (x; y, na planta em que nasce); vale com `inclinado`
    topo_dx: float = 0.0
    topo_dy: float = 0.0
    # derivado (`pilar_inclinado.atualizar`): (L/H, ux, uy), o esticamento da seção transversal no corte horizontal
    estiramento: tuple[float, float, float] | None = None
    # D-1843 (OBRA-3 P801, VI.10b4c): eixo do inclinado quebrado por lance, como o TQS (uma seção por planta, cada uma
    # no seu ponto): os `LancePilar.dx_topo`/`dy_topo` mandam e o eixo é a poligonal entre eles; False = a reta da base
    # ao topo (D-576)
    eixo_por_lance: bool = False
    verificar_interferencias: bool = True
    pilar_parede: str = PILAR_PAREDE[0]
    nao_linearidade: str = NAO_LINEARIDADE_PILAR[0]
    vinculo: str = VINCULOS_PILAR[0]
    mola_rotacao: float | None = None      # kN·m/rad, só nos vínculos elásticos
    mola_translacao: float | None = None   # kN/m
    folga_positiva: float = 0.0            # m (gap +)
    folga_negativa: float = 0.0            # m (gap −)
    # D-185 (TQS, Dados de pilares, aba Pórtico: "Articular o pilar: Base" e "Coeficientes de mola"; articulação
    # não conferida no .POR, hipótese): a base do
    # pórtico espacial. None = critérios do pórtico (P18); 0 = restrito, como no TQS
    base_articulada_portico: bool = False  # solta os giros em torno de X e de Y na base
    mola_base_horizontal: float | None = None   # kN/m, translação em X e em Y
    mola_base_torcao: float | None = None       # kN·m/rad, giro em torno de Z
    # S.11h (Eng. Rodrigo, 30/11/2026): giros em torno de X e de Y na base (o .POR do TQS do Mod-Padrão tem mola pequena
    # nos pilares das fachadas); None = critério do pórtico; 0 = restrito; a base articulada vale sobre a mola
    mola_base_rotacao: float | None = None      # kN·m/rad
    # MET.43c (D-4492): {"base": {"sj": kN·m/rad, "lateral_livre"}} da placa de base semirrígida do pilar metálico, na ponta da barra; a base articulada não a usa
    semirrigidas: dict[str, dict] = field(default_factory=dict)
    # IP.1 (fundação fictícia do TQS, 07/12/2026): translação em Z na base (kN/m); None = restrito, como antes. O TQS
    # grava a base do «pilar» FUNDACAO com APO 'EC' no .POR com as 6 molas («EEEEEE»), a de Z inclusive
    mola_base_vertical: float | None = None     # kN/m
    # IP.1 (D-1370): apoio elástico NA PLANTA, sem lance (o «pilar» FUNDACAO … FICTICIO com APO 'EC' do TQS numa planta
    # elevada: no .POR do TQS é só um nó das vigas da planta com as 6 molas da base, sem barra de pilar; na grelha, o
    # apoio elástico contínuo com as molas CML). Nasce e morre na mesma planta, com um lance só nela (a seção, 5 × 5 no
    # TQS), que não vira sólido, barra nem desenho; não se detalha
    apoio_na_planta: bool = False
    # BR.1 (Eng. Rodrigo, 09/12/2026, D-1400): estaca broca, a estaca escavada à mão, de pequeno diâmetro (2 a 2,5 m),
    # que só apoia viga baldrame. Fica no modelo como o TQS a lança (pilar circular que nasce no solo, sem fundação,
    # com a base rebaixada pelo `rebaixo_base`), para a grelha, o pórtico e a ponte não mudarem; não sai na folha de
    # pilares: é detalhada como estaca pelo FundaCalc (`fundacoes.estacas.broca`), na prancha de fundações
    estaca_broca: bool = False
    puncao_obrigatoria: bool = False
    detalhar: bool = True
    # PB.6 (D-1174): pilar fictício do TQS («FICTICIO» no LDF, `ColumnDetailing.isFictitious` da API V26), guardado
    # para a ponte não o perder; entra no modelo como os outros e, importado, vem com `detalhar` desligado
    ficticio: bool = False
    # «Igualar elementos similares» (Eng. Rodrigo, 21/11/2026): id do primeiro elemento do grupo igualado; "" = detalhe
    # próprio (padrão). Só o comando `modelo.igualacao` mexe
    igualado: str = ""
    # «Escolher alojamento» do editor de armaduras (Eng. Rodrigo, 23/11/2026): {lance: {"nx", "ny", "bitola",
    # "bitola_canto"}}, o arranjo retangular escolhido entre os que atendem (`pilares.alojamento`)
    alojamentos: dict[str, dict[str, Any]] = field(default_factory=dict)
    # «Adicionar grampo» do editor de armaduras (Eng. Rodrigo, 22/11/2026): {lance: {"todas": bool, "pares": [["x"|"y",
    # k]]}}; "todas": um grampo em cada barra que não é de canto; ("x", k): grampo em pé na k-ésima abscissa das barras
    # das faces paralelas a x (k de 1 a nx − 2), ("y", k): deitado na k-ésima ordenada (`pilares.armacao`)
    grampos_editor: dict[str, dict[str, Any]] = field(default_factory=dict)
    # ferramentas de seção do editor de armaduras (Eng. Rodrigo, 22/11/2026: «sim, faça isso»): {lance: [operação]},
    # refeitas no desenho a cada detalhamento (`pilares.editor_secao.reaplicar`); operação = {"tipo": "barras",
    # "pontos": [[u, v]], "centro": [u, v]} ou {"tipo": "estribo_circular", "centro": [u, v], "raio": r, "bitola": φ,
    # "aco": aço}, com (u, v) e r nos eixos da seção desenhada (`barras_secao` dx, dy; m)
    secao_editor: dict[str, list] = field(default_factory=dict)
    # T.5N3: posições lidas do desenho do pilar do TQS (`tqs.armadura_pilares.dados_do_pilar`); vazio = a armação do
    # Estructo. Com ela, o detalhe sai com os números de posição e os lances do TQS
    armadura_tqs: dict[str, Any] = field(default_factory=dict)
    # T.5/T.8 (05/12/2026): o elemento sem DWG nativo do TQS lido do DXF (`tqs.reserva_dxf`), entra na folha como
    # desenho, sem ferro inteligente; vazio = sem reserva. A sapata que confere vira `armadura_tqs` (promovida)
    desenho_tqs: dict[str, Any] = field(default_factory=dict)
    # PB.8c (ponte TQS sem perda): título próprio do pilar no TQS ('PB1' do P901), lido do LDF e devolvido na ida;
    # "" = o nome
    titulo_tqs: str = ""
    cobrimento: float | None = None        # m; None = o do edifício
    ambiente: str = AMBIENTES[0]
    fck: float | None = None               # MPa; None = o da planta ou do edifício
    # PRE.4 (24/12/2026): no edifício pré-moldado, a peça concretada na obra (como no TQS, ser pré-moldada é de cada
    # viga e pilar); só vale lá e, no padrão, fica fora da assinatura (`processamento.sem_desenho`)
    moldada_no_local: bool = False
    altura_fundacao: float | None = None   # m
    # PRE.14 (D-2973): o cálice do pilar pré-moldado; no padrão valem os critérios e os campos ficam fora da assinatura
    calice_interface: str = ""             # "", "Lisa", "Rugosa" ou "Com chaves" (`concreto.calice.INTERFACES`)
    calice_parede: float | None = None     # m, espessura do colarinho
    rebaixo_base: float = 0.0              # m
    desnivel_topo: float = 0.0             # m; positivo para baixo, como o DFS (pedido de 07/11/2026)
    simula_cortina: bool = False
    flambagem_x: float = 1.0               # coeficiente de comprimento de flambagem
    flambagem_y: float = 1.0
    pe_direito_duplo: bool = False
    # U.11a2: vínculos das extremidades verticais das lâminas (15.9.2, Figura 15.4) escolhidos pelo usuário:
    # {id da lâmina: [vínculo da extremidade 0, da 1]} com "livre", "apoiada" ou "engastada"; vazio = automáticos
    vinculos_laminas: dict[str, list[str]] = field(default_factory=dict)
    # m, deslocamento do título em relação à posição automática (grip, PLA-37); None = automática
    deslocamento_titulo: tuple[float, float] | None = None
    # m, deslocamento da dimensão (seção) em relação ao lugar automático junto do título; o título leva a dimensão
    # junto (pedido de 10/11/2026); None = automática
    deslocamento_dimensao: tuple[float, float] | None = None
    # m, deslocamento do título só na planta em que o pilar nasce (pedido de 21/11/2026 23h37: o Ctrl+P alinha o
    # título do pilar que nasce na sapata ou no bloco com o rótulo da fundação; o grip ajusta); None = o de cima
    deslocamento_titulo_nascimento: tuple[float, float] | None = None
    revisao: int = 0                       # revisão do elemento (H.1); avançada pelo histórico no H.4
    regiao: str = ""                   # PRE.9: id da região de montagem (`Edificio.pre_moldado.regioes`); "" = em todas as etapas
    # H.3: exceções por ocorrência do pavimento tipo: "pavimento_id#n" → {campo: valor}
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)

    def lance(self, pavimento_id: str) -> LancePilar | None:
        return next((lc for lc in self.lances if lc.pavimento_id == pavimento_id), None)


LIGACAO_PRE = PELA_CAPA, SOLIDARIZADA, SOLTA, NA_MONTAGEM = ("Conforme a capa", "Solidarizada", "Não solidarizada", "Solidarizada na montagem")


@dataclass
class Viga:
    nome: str = "V1"
    id: str = field(default_factory=_novo_id)
    # OBRA-3 R02 (cartão do Eng. Rodrigo, 09/12/2026): título próprio da viga no TQS ('VP101' da V901), lido do LDF; as
    # plantas e os detalhes mostram o título (`nome_exibido`), o nome (número do LDF) fica para a ponte; "" = o nome
    titulo_tqs: str = ""
    alinhamento: str = ALINHAMENTOS_VIGA[0]
    b: float = 0.14                    # m
    h: float = 0.40                    # m
    # MET.20b: nome do perfil de aço (`modelo.perfis_metalicos`), com a alma em pé; "" = viga de concreto. Com ele, b e h
    # são a mesa e a altura do perfil e saem do catálogo
    perfil: str = ""
    grupo_perfil: str = ""             # MET.21h: vigas de aço com as mesmas propriedades (`modelo.grupos_de_perfis`)
    contraflecha: float = 0.0          # AS.9l: m, em cada vão da viga de aço, de fábrica
    cargas_3d: list = field(default_factory=list)              # MET.35: `cargas_3d.CargaNaBarra`, em metros desde o 1º ponto
    flambagem: dict[str, float] = field(default_factory=dict)      # MET.35d: só o digitado, em metros, para cada vão (`modelo.flambagem`)
    # m, desnível do topo em relação ao nível do pavimento: positivo para baixo (a planta indica
    # −XX cm), negativo para cima (+XX cm), convenção do Eng. Rodrigo (07/11/2026)
    dfs: float = 0.0
    # viga inclinada (rampa, prefixo VR no TQS; pedido do Eng. Rodrigo, 18/11/2026, exemplo VR3): desnível do topo no
    # ponto FINAL, mesma convenção do `dfs` (positivo para baixo); None = viga horizontal (o `dfs` vale nas duas pontas)
    dfs_fim: float | None = None
    nivel_auxiliar: int = 0            # K.9a (D-112): número do nível auxiliar da planta (PAX do TQS); 0 = a planta
    excentricidade: float = 0.0        # m
    mesa: str = MESA_COLABORANTE[0]
    mesa_largura: float | None = None  # m, só com mesa "Fixa"
    engaste_inicio: bool = False
    engaste_fim: bool = False
    # D-2010 (VI.10d8h, OBRA-4): engaste parcial do TQS nas pontas («ARE ENG f» na ponta inicial, «ARD ENG f» na final,
    # no eixo do LDF): fator de fixidez f (0 = ponta contínua, sem mola). O pórtico põe a mola de giro
    # K = f/(1 − f)·3·E·I/L na ponta da barra (`contrato.BarraAnalitica.fixidez_i`); a grelha ainda não
    fixidez_inicio: float = 0.0
    fixidez_fim: float = 0.0
    # AT.1 (14/12/2026, «Articular um trecho» do Modelador do TQS, docs.tqs.com.br doc. 3778, D-2290): vinculação das
    # pontas dos trechos da viga, uma por ponta. Cada item é {"s": abscissa do apoio ao longo do eixo (m), "lado":
    # "inicio" (o trecho que começa no apoio, «ARE» do LDF) ou "fim" (o que termina nele, «ARD»), "flexao",
    # "flexao_lateral", "torcao", "translacao": fator de 0 (articulado) a 1 (engastado)}; vale no pórtico e na grelha
    # (`estructo.analitico.articulacao`). Vazio: pontas contínuas, como antes
    articulacoes: list[dict] = field(default_factory=list)
    sem_peso_proprio: bool = False
    cargas: list[CargaAplicada] = field(default_factory=list)       # K.4a: lineares, kN/m
    # PRE.4 (24/12/2026): no edifício pré-moldado, a peça concretada na obra (como no TQS, ser pré-moldada é de cada
    # viga e pilar); só vale lá e, no padrão, fica fora da assinatura (`processamento.sem_desenho`)
    moldada_no_local: bool = False
    # PRE.4b (D-2787): a seção da peça pré-moldada dentro da caixa b × h (`geometria.secoes_pecas`: I, T, L, calha), em m.
    # `peca_bs`/`peca_bi` None = b. Dente: comprimento a partir da ponta da peça e altura desde o topo (0 = sem
    # dente), no início e no fim de cada peça ou só nas pontas da viga. No padrão, ficam fora da assinatura
    secao_peca: str = "Retangular"
    peca_alma: float = 0.12
    peca_bs: float | None = None
    peca_hs: float = 0.10
    peca_ms: float = 0.05
    peca_bi: float | None = None
    peca_hi: float = 0.10
    peca_mi: float = 0.05
    peca_macico: float = 0.0
    peca_lado: str = "Direita"
    dente_inicio_c: float = 0.0
    dente_inicio_h: float = 0.0
    dente_fim_c: float = 0.0
    dente_fim_h: float = 0.0
    dente_so_nas_pontas: bool = False
    # PRE.4c (D-2789): concreto moldado no local sobre a peça, em m. `capa_h` e `capa_b`: espessura e largura da mesa;
    # `capa_alma_h`: da face de cima da peça ao topo da mesa; `capa_alma_b`: a largura abaixo da mesa. None: a altura
    # é a da mesa e as larguras, a da face de cima da peça. O topo da capa fica no nível da viga e a peça desce
    capa_h: float = 0.0
    capa_b: float | None = None
    capa_alma_h: float | None = None
    capa_alma_b: float | None = None
    # PRE.6a (ADR-0022): quando a ligação da peça com o apoio passa a transmitir momento (`modelo.ligacoes_pre_moldadas`)
    capa_ligacao: str = LIGACAO_PRE[0]
    # PRE.11d (D-2970): distância das alças de içamento às pontas de cada peça, em m; None = a dos critérios
    alca_ponta: float | None = None
    trabalho: str = TRABALHO_VIGA[0]
    divisor_torcao: float | None = None    # None = o dos critérios
    divisor_flexao: float | None = None
    viga_faixa: bool = False
    transicao: str = TRANSICAO_VIGA[0]
    apoia_pilar_pelas_faces: bool = True
    independe_laje_esquerda: bool = False
    independe_laje_direita: bool = False
    temperatura: bool = False
    retracao: bool = False
    trava_pilares: bool = False
    # legado (até 23/11/2026): «Protendida» sim/não; ao abrir, vira «Viga protendida» em `protensao` e volta a False
    protendida: bool = False
    protensao: str = PROTENSAO_VIGA[0]
    cobrimento: float | None = None        # m; None = o do edifício
    ambiente: str = AMBIENTES[0]
    detalhar: str = DETALHAR_VIGA[0]
    simula_cortina: bool = False
    adaptacao_plastica: bool = False
    # H.1: eixo em planta (m, polilinha) e apoios por ID (pilares ou vigas da mesma planta)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    apoios: list[str] = field(default_factory=list)
    # variação de seção por trecho do eixo (pedido do Eng. Rodrigo, 18/11/2026; como o «Alterar trecho» do TQS,
    # docs.tqs.com.br id 3778; D-411): {"trecho": i, "b": m, "h": m} vale no trecho i (pontos[i] → pontos[i+1]);
    # trecho sem entrada fica com b × h da viga (a seção predominante). O topo fica alinhado (dfs da viga), salvo a
    # chave opcional "dfs" (m, positivo para baixo, como `dfs`): o desnível do topo só nesse trecho (D-798, «DFS» por
    # trecho do LDF do TQS, V209 da OBRA-5); sem ela, o `dfs` da viga. "exc" (m, à esquerda) vale do mesmo jeito, no
    # lugar da `excentricidade` da viga (D-2927)
    secoes_trecho: list[dict[str, float]] = field(default_factory=list)
    tipo_estribo: str = TIPOS_ESTRIBO_VIGA[0]
    # FR.3a (procedimento França 9074, D-1163): balancim, gancho de fachada ou impacto de veículo na borda; a armadura
    # por metro soma-se a um ramo do estribo, que fica fechado. `acao_local_inversao` (m): altura da viga acima da
    # laje, braço do gancho
    acao_local: str = ACOES_LOCAIS_VIGA[0]
    acao_local_inversao: float = 0.0
    # «Juntar ferros» e «Agrupar» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): as edições refeitas
    # depois de cada cálculo (`vigas.juncao`); cada uma {"modo", "face", "a": [s0, s1, φ], "b": [s0, s1, φ]}
    edicoes_armadura: list[dict[str, Any]] = field(default_factory=list)
    # «Impor bitola» do editor (janela «Imposição de bitolas» do TQS V26, 28/11/2026): φ (mm) imposta por seção da
    # flexão, pelo rótulo dela («Vão 1», «Apoio P2»); a viga se reprocessa com ela. Vazio = a bitola do cálculo
    bitolas_impostas: dict[str, float] = field(default_factory=dict)
    # «Adicionar corte» do editor (23/11/2026): os cortes além dos automáticos, {"s": m na elevação do detalhe,
    # "nome": a letra sugerida na sequência ou o nome dado pelo engenheiro}
    cortes_extras: list[dict[str, Any]] = field(default_factory=list)
    # T.5N2 (pedido do Eng. Rodrigo, 23/11/2026): armadura importada do DWG nativo do TQS (`tqs.armadura_vigas`); com
    # ela, o processamento usa as posições do TQS no lugar da armação calculada; vazio = armação do Estructo
    armadura_tqs: dict[str, Any] = field(default_factory=dict)
    # T.5/T.8 (05/12/2026): o elemento sem DWG nativo do TQS lido do DXF (`tqs.reserva_dxf`), entra na folha como
    # desenho, sem ferro inteligente; vazio = sem reserva. A sapata que confere vira `armadura_tqs` (promovida)
    desenho_tqs: dict[str, Any] = field(default_factory=dict)
    # viga protendida (aba «Protensão» do editor, 23/11/2026): os ajustes do detalhe dos cabos (o dicionário do editor
    # de cabos do VigaCalc, `protensao_editor.ajustes_padrao`, só as chaves mudadas) e as edições da elevação do cabo
    # médio que valem no cálculo (`Tracado.edicoes`: ["ponto", x m, y cm] | ["trecho", x1, x2, y cm])
    protensao_ajustes: dict[str, Any] = field(default_factory=dict)
    cabo_edicoes: list[list[Any]] = field(default_factory=list)
    # OBRA-3 R02 (09/12/2026, D-1339): o cabo e a linha da tabela de protensão do TQS (`tqs.cabos_vigas`, dos
    # PRO####E/T.DXF da planta); vazio = o cabo calculado pelo Estructo
    protensao_tqs: dict[str, Any] = field(default_factory=dict)
    # «Gerar elevação e detalhamento dos cabos» (pedido do Eng. Rodrigo, 11/12/2026): False = os cabos ainda não foram
    # gerados; o detalhe da viga protendida sai só com a passiva e a tarja «CABOS NÃO GERADOS». O botão do editor e o
    # «Gerar detalhamento» (`protensao.gerar_cabos`) põem True
    cabos_gerados: bool = True
    # «Igualar elementos similares» (vigas desde 24/11/2026, item 9 da revisão de otimização): id da primeira viga do
    # grupo igualado; "" = detalhe próprio (padrão). Só o comando `modelo.igualacao` mexe
    igualado: str = ""
    # m, deslocamento do título na planta em relação à posição automática (grip, pedido de 09/11/2026); None = automática
    deslocamento_titulo: tuple[float, float] | None = None
    # m, deslocamento da dimensão (seção) em relação ao lugar automático junto do título; o título leva a dimensão
    # junto (pedido de 10/11/2026); None = automática
    deslocamento_dimensao: tuple[float, float] | None = None
    # J.15h (pedido de 11/11/2026 02h01): sentido invertido: título e dimensão girados 180° (lidos do outro lado)
    titulo_invertido: bool = False
    revisao: int = 0
    regiao: str = ""                   # PRE.9: id da região de montagem (`Edificio.pre_moldado.regioes`); "" = em todas as etapas
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3

    def __post_init__(self) -> None:
        if self.protendida:                          # arquivo antigo (sim/não): passa ao campo novo
            if self.protensao == PROTENSAO_VIGA[0]:
                self.protensao = PROTENSAO_VIGA[1]
            self.protendida = False
        sincronizar_perfil(self)


# PRE.4b: os campos da peça e o valor de fábrica de cada um
VIGA_PECA = {f.name: f.default for f in fields(Viga)
             if f.name == "secao_peca" or f.name.startswith(("peca_", "dente_", "capa_", "alca_"))}


def viga_protendida(viga) -> bool:
    """A viga foi marcada no modelador como «Viga protendida» ou «Viga faixa protendida» (23/11/2026)."""
    return getattr(viga, "protensao", PROTENSAO_VIGA[0]) in PROTENSAO_VIGA[1:] or bool(getattr(viga, "protendida", False))


def protendida_fora_da_emissao(viga, pavimento) -> bool:
    """D-1547 (decisão do Eng. Rodrigo, 10/12/2026, cartão da OBRA-2: «Tirar da emissão»): a viga protendida de uma
    planta importada do TQS (outras vigas da planta com o desenho de armadura do TQS) que não tem desenho nem cabos do
    TQS não entra nas folhas; a entrega real não a traz (OBRA-2 VPROT101/VPROT102). Vale também para a VP201 da
    OBRA-3. Projeto do Estructo (sem desenho do TQS na planta) não muda."""
    if (not viga_protendida(viga) or getattr(viga, "armadura_tqs", None)
            or getattr(viga, "protensao_tqs", None)):
        return False
    return any(getattr(v, "armadura_tqs", None) for v in getattr(pavimento, "vigas", []) if v is not viga)


def protendida_detalhada_como_armada(viga) -> bool:
    """D-1542 (OBRA-2, 10/12/2026, hipótese): a viga «PROTENDIDA» no TQS com o desenho de armadura do TQS
    (`armadura_tqs`) e sem cabos do TQS (`protensao_tqs`, sem PRO####E.DXF) foi detalhada pelo TQS como concreto
    armado: a entrega a põe na folha das vigas comuns, sem cabos (V123 da Cobertura, folha 020). O detalhe sai como
    o das vigas comuns, com a armadura do TQS; a marca de protendida do modelo fica (ponte sem perda). D-1766: a viga
    com RPU do TQS por cima tem cabos, mesmo que o PRO####E ainda não traga o dela (`armadura_tqs["cabos_por_rpu"]`,
    gravado na importação): continua no detalhe das protendidas, com o cabo calculado."""
    armadura = getattr(viga, "armadura_tqs", None)
    return (viga_protendida(viga) and bool(armadura) and not armadura.get("cabos_por_rpu")
            and not getattr(viga, "protensao_tqs", None))


def viga_protendida_no_detalhe(viga) -> bool:
    """A viga sai com o detalhe das protendidas (passiva do VigaCalc + cabos, folha «Vigas protendidas»)."""
    return viga_protendida(viga) and not protendida_detalhada_como_armada(viga)


def viga_faixa_protendida(viga) -> bool:
    return getattr(viga, "protensao", PROTENSAO_VIGA[0]) == PROTENSAO_VIGA[2]


@dataclass
class VazioLaje:
    """K.3d8a: um vazio da nervurada: centro (m, planta, o do pedaço que fica) e larguras médias nos eixos da fôrma (m;
    0 = a da fôrma, vazio inteiro). O vazio cortado (junto de viga, como o `VNERV` de 29 cm do TQS) tem largura menor:
    corte vertical, `formas_nervura.larguras_cortadas`."""
    centro: tuple[float, float] = (0.0, 0.0)
    medida_x: float = 0.0
    medida_y: float = 0.0

    __deepcopy__ = _copia_funda


@dataclass
class VigotasJustapostas:
    """P.14e (pedido do Eng. Rodrigo de 13/11/2026 13h01 Cuiabá): 2, 3 ou 4 vigotas lado a lado, no alinhamento de uma
    alvenaria paralela às vigotas. A linha (m, planta) dá o eixo do grupo; os blocos se redistribuem em volta dele."""
    inicio: tuple[float, float] = (0.0, 0.0)
    fim: tuple[float, float] = (0.0, 0.0)
    quantidade: int = 2

    __deepcopy__ = _copia_funda


QUANTIDADES_JUSTAPOSTAS = (2, 3, 4)


@dataclass
class SecaoPainel:
    """PRE.8: a seção do painel pré-moldado de laje, em m, com x a partir da borda esquerda e y a partir do fundo: o contorno e
    os alvéolos. Vai com a laje, para o projeto abrir sem a biblioteca de onde ela veio."""
    nome: str = ""
    fabricante: str = ""
    contorno: list[tuple[float, float]] = field(default_factory=list)
    alveolos: list[list[tuple[float, float]]] = field(default_factory=list)

    __deepcopy__ = _copia_dos_paineis

    @property
    def largura(self) -> float:
        return max((x for x, _y in self.contorno), default=0.0)

    @property
    def altura(self) -> float:
        return max((y for _x, y in self.contorno), default=0.0)

    @property
    def area(self) -> float:
        return pg.area(self.contorno) - sum(pg.area(a) for a in self.alveolos)


@dataclass
class ArmacaoPainel:
    """PRE.8b: uma armação da tabela do fabricante: a sobrecarga admissível em cada vão, `pontos` = [(vão em m, kN/m²)] em ordem de vão."""
    nome: str = ""
    preenchido: bool = False           # com alvéolos preenchidos de concreto nas pontas
    pontos: list[tuple[float, float]] = field(default_factory=list)

    @property
    def rotulo(self) -> str:
        return self.nome + (", alvéolos preenchidos" if self.preenchido else "")

    __deepcopy__ = _copia_dos_paineis


@dataclass
class TabelaPainel:
    """PRE.8b: a tabela vão × sobrecarga de um painel de fábrica com a capa. A sobrecarga não inclui o painel nem a capa. Vai com a laje,
    como a seção. As armações ficam na ordem da mais leve para a mais pesada."""
    fabricante: str = ""
    painel: str = ""
    altura: float = 0.0                # m
    capa: float = 0.0                  # m
    apoio_minimo: float = 0.0          # m; 0 = não informado
    fonte: str = ""
    armacoes: list[ArmacaoPainel] = field(default_factory=list)

    __deepcopy__ = _copia_dos_paineis


@dataclass
class PainelLaje:
    """PRE.8: um painel na planta (m): o contorno, já recortado nos pilares e nas aberturas, e a faixa da largura da seção que
    sobra dele, da borda esquerda (`corte_0`) à direita (`corte_1`)."""
    contorno: list[tuple[float, float]] = field(default_factory=list)
    furos: list[list[tuple[float, float]]] = field(default_factory=list)
    corte_0: float = 0.0
    corte_1: float = 0.0

    __deepcopy__ = _copia_dos_paineis


@dataclass
class AjustePainel:
    """PRE.8d: um ajuste feito à mão nos painéis da laje, refeito a cada distribuição. `tipo`:
    «Recorte»: `pontos` é o contorno a tirar;
    «Elemento»: tira o contorno do elemento `elemento_id` (pilar, viga, muro ou volume), com a `folga` em volta;
    «Ponta»: `pontos` = [um ponto do painel perto da ponta, o ponto até onde ela vai]."""
    tipo: str = "Recorte"
    pontos: list[tuple[float, float]] = field(default_factory=list)
    elemento_id: str = ""
    folga: float = 0.0                 # m


@dataclass
class NervuraLaje:
    """K.3d8a (D-99): geometria da laje nervurada, como no TQS: fôrma do catálogo (K.3d3a), capa, ângulo da fôrma
    (graus, do x da planta ao x da fôrma, anti-horário), peso do material de enchimento dentro dos vazios (kN/m³; 0 =
    cubeta, vazio sem material) e os vazios (`VazioLaje`, inteiros ou cortados). Onde não há vazio a laje é maciça
    (região junto de vigas e pilares). A espessura da laje é capa + altura da fôrma."""
    forma: FormaNervura = field(default_factory=FormaNervura)
    capa: float = 0.05
    angulo: float = 0.0
    peso_enchimento: float = 0.0
    vazios: list[VazioLaje] = field(default_factory=list)
    # K.3d8c: capitéis (regiões maciças junto dos pilares, o CAPITEL do TQS), polígonos em m; na grelha, as barras
    # dentro deles têm a flexão e a torção divididas pelos critérios do capitel
    capiteis: list[list[tuple[float, float]]] = field(default_factory=list)
    # P.14e: grupos de vigotas justapostas (treliçada) e os critérios da última distribuição (`CriteriosDistribuicao`
    # em dicionário), para os blocos se redistribuírem sozinhos quando um grupo entra, anda ou sai
    justapostas: list[VigotasJustapostas] = field(default_factory=list)
    distribuicao: dict = field(default_factory=dict)
    # PB.8d (ponte TQS sem perda, D-1255): o que o TQS guarda da treliçada e o Estructo não modela, lido do LDF e
    # devolvido na ida: {"trelicada": [catálogo, bloco] do ENCHTRE.DAT, "numeros": [linha TRELICADA]}; vazio = laje
    # do Estructo
    dados_tqs: dict = field(default_factory=dict)
    # PRE.8: laje alveolar. A `forma` é a T de mesma área da seção (a largura do painel é o intereixo) e o `angulo`, a direção
    # dos painéis; `faixas_moldadas` são os trechos entre as vigas sem painel, concretados no local com a capa
    painel: SecaoPainel | None = None
    paineis: list[PainelLaje] = field(default_factory=list)
    faixas_moldadas: list[list[tuple[float, float]]] = field(default_factory=list)
    # PRE.8b: a tabela do fabricante que verifica os painéis e o `rotulo` da armação escolhida nela
    tabela: TabelaPainel | None = None
    armacao: str = ""
    ajustes: list[AjustePainel] = field(default_factory=list)          # PRE.8d

    __deepcopy__ = _copia_da_nervura
    __copy__ = _copia_rasa


@dataclass
class EstacaRadier:
    """SE.5: estaca vertical, de seção circular, inserida na laje sobre base elástica (radier estaqueado). `x`, `y` em m na planta, como o
    contorno da laje. Zero em `comprimento`: o do critério `estacas_comprimento`; em `mola_vertical`: molas pela sondagem; em `carga_admissivel`:
    a da sondagem. Com a mola vertical informada, a horizontal também é a informada (0 = nenhuma)."""
    nome: str = "E1"
    id: str = field(default_factory=_novo_id)
    x: float = 0.0
    y: float = 0.0
    diametro: float = 0.40             # m
    comprimento: float = 0.0           # m, da cabeça à ponta
    embutimento: float = 0.05          # m, cabeça acima da face de baixo do radier
    engastada: bool = False            # cabeça engastada ou articulada no radier
    mola_vertical: float = 0.0         # kN/m, na cabeça
    mola_horizontal: float = 0.0       # kN/m, igual em x e em y
    carga_admissivel: float = 0.0      # kN, compressão
    sondagem: str = ""                 # SE.7b: como em `BlocoEstacas`

    __deepcopy__ = _copia_funda


@dataclass
class Laje:
    """Laje do pavimento (H.1): contorno poligonal em planta, furos (anéis internos), espessura e
    rebaixo. O rebaixo segue a convenção do DFS da viga: positivo para baixo do nível da planta."""
    nome: str = "L1"
    id: str = field(default_factory=_novo_id)
    tipo: str = TIPOS_LAJE[0]
    contorno: list[tuple[float, float]] = field(default_factory=list)       # m
    furos: list[list[tuple[float, float]]] = field(default_factory=list)    # m
    espessura: float = 0.10            # m
    rebaixo: float = 0.0               # m, positivo para baixo
    nivel_auxiliar: int = 0            # K.9a (D-112): número do nível auxiliar da planta (PAX do TQS); 0 = a planta
    cargas: list[CargaAplicada] = field(default_factory=list)       # K.4a: por área, kN/m² (além do peso próprio)
    cargas_lineares: list[CargaLinearLaje] = field(default_factory=list)   # K.4d: paredes sobre a laje, kN/m
    nervura: NervuraLaje | None = None      # K.3d8a: fôrma, capa e vazios da nervurada (None: sem geometria de nervura)
    vigas_contorno: list[str] = field(default_factory=list)                # IDs das vigas da planta
    # m, deslocamento do título em relação ao centroide (grip, PLA-37); None = automática
    deslocamento_titulo: tuple[float, float] | None = None
    # m, deslocamento da dimensão (seção) em relação ao lugar automático junto do título; o título leva a dimensão
    # junto (pedido de 10/11/2026); None = automática
    deslocamento_dimensao: tuple[float, float] | None = None
    # J.3c (pedido de 09/11/2026 22h21): laje sem contorno fechado (uma viga do contorno apagada): o contorno fica vazio
    # e só o título fica, neste ponto (m), em vermelho, até outra viga ou um fechamento de bordo fechar o painel
    ponto_titulo: tuple[float, float] | None = None
    # marcas de nível do topo (pedido de 10/11/2026): independentes do título; m, deslocamentos em relação ao
    # centroide, como o título. None = uma marca automática logo abaixo do título; [] = nenhuma marca
    marcas_nivel: list[tuple[float, float]] | None = None
    # fatia 4 de lajes (22/11/2026, pedido do Eng. Rodrigo): faixas de esforços editadas (explodir, juntar, cortar,
    # grips). Cada uma {"chave": "x"/"y" (positivos) ou lado (negativos), "t0", "t1" (transversal às barras),
    # "a0", "a1" (ao longo delas)}, m. Uma chave com faixas aqui substitui as automáticas dela.
    faixas_editadas: list[dict] = field(default_factory=list)
    # BE.1 (D-2090): laje sobre base elástica (radier, faixa sobre o solo; «BEL k, kx, ky» do TQS): mola vertical por nó
    # da malha da grelha, kN/m, como o TQS (sem área de influência); 0 = laje comum. kx, ky (kN/m) só guardados para a ida
    base_elastica: float = 0.0
    base_elastica_horizontal: list[float] = field(default_factory=lambda: [0.0, 0.0])
    # BE.4 (D-2092): mola do nó = kv × área de influência do nó na malha. Ordem: kv digitado (kN/m³), tensão
    # admissível digitada (kPa) → kv pela correlação do critério, NSPT da sondagem mais próxima (σadm de Teixeira) →
    # kv (fundacoes/kv_nspt.py). Qualquer um substitui o k por nó do BEL; 0/False = não usa.
    base_elastica_kv: float = 0.0
    base_elastica_tensao_admissivel: float = 0.0     # kPa; > 0: kv pela tensão (tabela do escritório ou Bowles)
    base_elastica_nspt: bool = False
    # VI.11e (D-2460): capitéis da laje MACIÇA lisa (regiões mais grossas em volta dos pilares, o «capitel» do Modelador
    # do TQS com a espessura própria), polígonos em m, e a espessura total neles (m; 0 = sem capitel). Na nervurada o
    # capitel é a região maciça da `NervuraLaje.capiteis`, com a espessura da laje
    capiteis_macica: list[list[tuple[float, float]]] = field(default_factory=list)
    espessura_capitel: float = 0.0
    # SE.5: estacas do radier estaqueado; as molas delas somam às do solo, e a laje precisa da base elástica
    estacas: list[EstacaRadier] = field(default_factory=list)
    # D-2910: rampa de escada sem vigas inclinadas nos lados: desnível de cada vértice do contorno em relação à planta (m,
    # positivo para baixo); [] = laje plana. O contorno e as cargas são em projeção
    rampa: list[float] = field(default_factory=list)
    rampa_apoiada: list[bool] = field(default_factory=lambda: [False, False])    # pé, topo: ponta apoiada em linha (Z)
    # VI.10e7 (D-2917): níveis vinculados do pé e do topo da rampa (`modelo.niveis`); None = o desnível digitado
    nivel_inicio: NivelVinculado | None = None
    nivel_fim: NivelVinculado | None = None
    # D-3170: lados com apoio articulado imposto («APO» no vértice da laje do LDF, «L1/L2 Vincular» no Modelador do TQS), cada
    # um pelos dois pontos dele em planta, m. As barras desta laje na grelha chegam a eles sem momento
    bordas_articuladas: list[list[tuple[float, float]]] = field(default_factory=list)
    # D-4284: lados livres impostos («LIV» no vértice da laje do LDF), como os de cima. A barra da laje que acaba num deles não liga à
    # viga que só encosta nele (a face da viga no lado, ou além)
    bordas_livres: list[list[tuple[float, float]]] = field(default_factory=list)
    patamar: bool = False              # D-4172: patamar de escada («PATAMAR» no LDF do TQS): não é laje em balanço, sem o γn
    revisao: int = 0
    regiao: str = ""                   # PRE.9: id da região de montagem (`Edificio.pre_moldado.regioes`); "" = em todas as etapas
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3

    __copy__ = _copia_rasa

    @property
    def sem_contorno(self) -> bool:
        return len(self.contorno) < 3 and self.ponto_titulo is not None


@dataclass
class ApoioEscada:
    """K.10b (pedido de 13/11/2026 12h02; contrato com a frente de Análise): um apoio da escada. `elemento_id` é o id
    do elemento de apoio; `tipo` "Viga", "Pilar", "Laje" ou "Muro" (tem de bater com o elemento); `extremo` "Início"
    (pé), "Fim" (topo) ou "Patamar"; `ligacao` "Articulada" (padrão) ou "Engastada". Como entram no modelo de análise
    (frente de Análise): viga e muro por elos rígidos, a articulada liberando a rotação em torno da aresta; laje como
    apoio linear na grelha; pilar pontual."""
    elemento_id: str = ""
    tipo: str = "Viga"
    extremo: str = "Início"
    ligacao: str = "Articulada"


@dataclass
class Escada:
    """K.9b (D-113, D-115): lance de escada como elemento próprio da planta. `pontos` é a linha de subida em planta, do pé
    ao topo do lance, no meio da largura (m). As cotas do pé e do topo são desníveis em relação à cota da planta,
    positivos para baixo (convenção do DFS da viga): o pé fica em cota − `desnivel_inicio` e o topo em
    cota − `desnivel_fim`. Os degraus vêm do espelho e do piso; a laje do lance tem `espessura` medida na perpendicular
    à rampa. Cargas por área em projeção horizontal (kN/m²). Até o K.3d a escada não entra no modelo de barras: o peso
    e as cargas vão aos apoios (D-114, K.9b2)."""
    nome: str = "E1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)       # m, do pé ao topo
    largura: float = 1.20              # m
    # K.10o (pedido de 13/11/2026 14h44, padrão 12 cm): lisa, do vértice pisada/espelho ao fundo, na perpendicular;
    # plissada, a da dobra; espinha de peixe e balanço, a do degrau (placa)
    espessura: float = 0.12            # m
    espelho: float = 0.175             # m
    piso: float = 0.28                 # m
    desnivel_inicio: float = 0.0       # m, do pé, positivo para baixo da cota da planta
    desnivel_fim: float = 0.0          # m, do topo, positivo para baixo da cota da planta
    cargas: list[CargaAplicada] = field(default_factory=list)       # kN/m² em projeção horizontal (além do PP)
    # K.9b4 (D-116): espelho e piso são os do degrau acabado; camadas (m) sobre os degraus, no piso de partida e no de
    # chegada. Os desníveis continuam estruturais; o primeiro e o último espelho de concreto saem das camadas.
    camada_degraus: float = 0.0
    camada_pe: float = 0.0
    camada_topo: float = 0.0
    # K.9b5 (D-116): tipo; na espinha de peixe e no balanço, a viga inclinada (b × h, h na perpendicular à rampa) e,
    # no balanço, o lado dela. `espessura` é a da laje (lisa), da dobra (plissada) ou da placa do degrau (as outras).
    tipo: str = "Lisa"
    viga_b: float = 0.20
    viga_h: float = 0.40
    lado_viga: str = "Esquerdo"
    # K.10g (pedidos de 13/11/2026 16h4x): degraus com espelho (bloco maciço e × p) ou sem (placa h solta sobre a viga);
    # None = o padrão do tipo (sem espelho na espinha de peixe e no balanço). No balanço, `posicao_degraus` (m, ≥ 0) é
    # quanto o topo da viga passa acima do topo de cada degrau no começo dele; a viga sobe para comportar os degraus.
    degraus_com_espelho: bool | None = None
    posicao_degraus: float = 0.0
    # K.10l (pedido de 13/11/2026 14h32): `piso` é o dos degraus normais (múltiplo de 5 cm no lançamento); a sobra da
    # linha de subida vai para o primeiro ou o último piso (`escadas.pisos`)
    ajuste_piso: str = "Último"
    # K.10m (pedido de 13/11/2026 14h40): ajuste manual da viga inclinada da espinha e do balanço, desnível do topo no
    # início (pé) e no fim (topo) em m, positivo para baixo (como o das vigas), linear entre as pontas
    viga_desnivel_inicio: float = 0.0
    viga_desnivel_fim: float = 0.0
    # K.10n (pedido de 13/11/2026 14h41–14h42): patamar no meio do lance. Altura (m, do piso acabado de partida, num
    # degrau: múltiplo do espelho; None = sem patamar), comprimento ao longo da linha e espessura da laje dele
    patamar_altura: float | None = None
    patamar_comprimento: float = 1.20
    patamar_espessura: float = 0.12
    # K.9d4 (D-2800): escadas em L, em U e helicoidal (`escadas_giro`). `pontos[1]` só dá a direção em que ela parte; o
    # lado para onde gira, os degraus do primeiro lance (0 = metade), o raio no eixo (helicoidal) e o vão entre os lances
    # (em U, com o patamar de `patamar_comprimento`), em m
    giro: str = "Esquerda"
    degraus_lance1: int = 0
    raio: float = 1.50
    vao_central: float = 0.20
    # K.10a (pedido de 13/11/2026 12h02): níveis onde a escada nasce (pé) e morre (topo), vinculados a um pavimento
    # (`estructo.modelo.niveis`); definidos, `desnivel_inicio` e `desnivel_fim` são derivados. None = os desníveis
    # continuam dados do usuário, como antes
    nivel_inicio: NivelVinculado | None = None
    nivel_fim: NivelVinculado | None = None
    # K.10b: elementos em que a escada se apoia (a entrada no modelo de análise é da frente de Análise)
    apoios: list[ApoioEscada] = field(default_factory=list)
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class BlocoEstacas:
    """Q.2b (ADR-0010, contrato do Q.2a): bloco de coroamento sobre estacas como elemento da planta (normalmente a
    Fundação). Sistema local do bloco: origem em `origem` (m, planta), eixo x local girado de `angulo` (rad,
    anti-horário), z para cima com z = 0 no FUNDO do bloco, como em `fundacoes.blocos.contrato`. `contorno` é o polígono
    do bloco em coordenadas locais (m). As estacas são as do contrato (`contrato.Estaca`, cabeça em x, y locais; α e β
    em graus, β a partir do x local), guardadas sem cópia de campos. O topo do bloco fica na cota da planta menos
    `desnivel_topo` (positivo para baixo, convenção do DFS). `pilares` são os ids dos pilares que nascem no bloco.
    fck, fyk e cobrimento None = os do edifício (fck das fundações, CA-50 e cobrimento em contato com o solo)."""
    nome: str = "B1"
    id: str = field(default_factory=_novo_id)
    origem: tuple[float, float] = (0.0, 0.0)          # m, planta
    angulo: float = 0.0                                # rad
    contorno: list[tuple[float, float]] = field(default_factory=list)   # m, local
    altura: float = 0.60                               # m
    desnivel_topo: float = 0.0                         # m, positivo para baixo da cota da planta
    embutimento: float = 0.0                           # m, cabeça das estacas acima do fundo do bloco (contrato)
    estacas: list = field(default_factory=list)        # contrato.Estaca, posições locais
    pilares: list[str] = field(default_factory=list)   # ids dos pilares que nascem no bloco
    # Q.2b3: escolhas do lançamento (para editar sem perdê-las; vazio/None = bloco antigo, inferidas das estacas)
    arranjo: str = ""                                  # nome do arranjo do catálogo (`fundacoes.blocos.arranjos`)
    espacamento_d: float | None = None                 # entre eixos, em diâmetros
    folga_borda: float | None = None                   # m, da face da estaca à face do contorno do arranjo
    altura_automatica: bool = False                    # altura pela D-211 e D-247 (refeita na edição)
    # Q.9j: forma do contorno do bloco livre (`arranjos.FORMAS_CONTORNO`); "" = a do catálogo
    forma_contorno: str = ""
    fck: float | None = None                           # MPa; None = fck das fundações do edifício
    fyk: float | None = None                           # MPa; None = 500 (CA-50)
    cobrimento: float | None = None                    # m; None = o do edifício (em contato com o solo)
    # Q.4d (D-700): altura de solo sobre o topo do bloco, m; None = o desnível do topo abaixo da planta (o terreno na
    # cota da planta da fundação)
    altura_solo: float | None = None
    # «Igualar elementos similares» (Eng. Rodrigo, 21/11/2026): id do primeiro elemento do grupo igualado; "" = detalhe
    # próprio (padrão). Só o comando `modelo.igualacao` mexe
    igualado: str = ""
    # T.5N3b: armação lida do desenho do bloco do TQS (`tqs.armadura_blocos`); vazio = a calculada pelo Estructo
    armadura_tqs: dict[str, Any] = field(default_factory=dict)
    # T.5/T.8 (05/12/2026): o elemento sem DWG nativo do TQS lido do DXF (`tqs.reserva_dxf`), entra na folha como
    # desenho, sem ferro inteligente; vazio = sem reserva. A sapata que confere vira `armadura_tqs` (promovida)
    desenho_tqs: dict[str, Any] = field(default_factory=dict)
    # PB.8c (ponte TQS sem perda): dados do `FoundationData` que o Estructo não modela, lidos do LDF e devolvidos na
    # ida como estavam: {"ficticio": [0|1, dx, dy] (pilar fictício e a seção dele, cm), "sy": cm (formato 1)}; vazio =
    # elemento do Estructo (a ida calcula)
    dados_tqs: dict[str, Any] = field(default_factory=dict)
    # Q.5e: edição da treliça do B3, na ordem ({"acao", "de", "para", "tipo"}, `blocos.edicao_trelica`); só os comandos
    # `editar_trelica_bloco` e `limpar_edicao_trelica` mexem; vazio = treliça automática
    edicao_trelica: list[dict[str, str]] = field(default_factory=list)
    # painel «Armadura longitudinal» do editor de blocos (TQS V26, 28/11/2026; D-723): {"inferior" | "superior":
    # {"bitola", "quantidade", "espacamento"}} impostos no corte A-A; vazio = a do dimensionamento
    armadura_editor: dict[str, Any] = field(default_factory=dict)
    # VI.10b3h3 (D-1858): mola vertical do bloco no pórtico, kN/m («ELA TZ» do TQS) quando ele tem dois ou mais pilares;
    # vai ao apoio único do bloco (D-1964); None = a mola da base do primeiro pilar. Com um pilar a mola fica no pilar
    # (`Pilar.mola_base_vertical`, D-1854)
    mola_vertical: float | None = None
    sondagem: str = ""                                 # SE.7b: id do furo, ou o critério de `interacao.perfis`; "" = o do edifício
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class Tubulao:
    """SE.6b1: tubulão de fuste e base circulares, na planta em que o pilar nasce. Origem no eixo do fuste (m, planta); topo na cota da planta
    menos `desnivel_topo` (positivo para baixo); `comprimento` do topo ao fundo da base; `altura_base` do início do alargamento ao fundo, com
    o `rodape`. fck, fyk e cobrimento None = os das fundações do edifício. Regras em `modelo.tubuloes`."""
    nome: str = "T1"
    id: str = field(default_factory=_novo_id)
    origem: tuple[float, float] = (0.0, 0.0)          # m, planta
    angulo: float = 0.0                                # rad
    fuste: float = 0.90                                # m, diâmetro
    base: float = 1.80                                 # m, diâmetro
    comprimento: float = 6.00                          # m
    altura_base: float = 1.00                          # m
    rodape: float = 0.20                               # m
    desnivel_topo: float = 0.0                         # m, positivo para baixo da cota da planta
    escavacao: str = "Manual"                          # `modelo.tubuloes.ESCAVACOES`
    pilares: list[str] = field(default_factory=list)   # ids dos pilares que nascem no tubulão
    tensao_admissivel: float | None = None             # kPa, na cota da base; None = pela sondagem
    fck: float | None = None                           # MPa
    fyk: float | None = None                           # MPa
    cobrimento: float | None = None                    # m
    sondagem: str = ""                                 # SE.7b: como em `BlocoEstacas`
    igualado: str = ""                                 # id do primeiro elemento do grupo igualado; "" = detalhe próprio
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


TIPOS_SAPATA = ("Isolada", "Associada", "Divisa", "Corrida")   # P.6i1: Divisa = a da viga alavanca; Corrida (27/11/2026)


@dataclass
class VigaRigidez:
    """SE.3f2: viga de rigidez da sapata reta, de borda a borda, em pé sobre o fundo dela. `posicao`: a do eixo, no sistema local da sapata (y na viga ao
    longo do x local, x na outra)."""
    nome: str = "VR1"
    direcao: str = "x"                                 # eixo local da sapata ao longo do qual a viga corre: "x" ou "y"
    posicao: float = 0.0                               # m
    b: float = 0.20                                    # m
    h: float = 0.80                                    # m, do fundo da sapata ao topo da viga


@dataclass
class Sapata:
    """P.6i1 (pedido de 13/11/2026 16h48; domínio combinado com a frente de Blocos): sapata como elemento da planta
    (normalmente a Fundação), no padrão do `BlocoEstacas`. Sistema local: origem em `origem` (m, planta), x local
    girado de `angulo` (rad, anti-horário). `contorno` é a base em coordenadas locais (m). Alturas como no SapataCalc:
    `altura` (h1) a total, no centro, e `altura_borda` (h0) na borda (h0 = h1: sapata reta; h0 < h1: chanfrada). O topo
    fica na cota da planta menos `desnivel_topo` (positivo para baixo, convenção do DFS). `pilares` são os ids dos
    pilares que nascem nela (um: isolada ou de divisa; dois ou mais: associada). fck, fyk e cobrimento None = os do
    edifício (fck das fundações, CA-50 e cobrimento em contato com o solo)."""
    nome: str = "S1"
    id: str = field(default_factory=_novo_id)
    tipo: str = TIPOS_SAPATA[0]
    origem: tuple[float, float] = (0.0, 0.0)          # m, planta
    angulo: float = 0.0                                # rad
    contorno: list[tuple[float, float]] = field(default_factory=list)   # m, local
    altura: float = 0.60                               # m, h1 (total)
    altura_borda: float = 0.25                         # m, h0 (na borda)
    desnivel_topo: float = 0.0                         # m, positivo para baixo da cota da planta
    # P.6i3a (D-277, hipótese): da face dos pilares à borda da plataforma do topo (h1) na chanfrada, como a `folga` do
    # SapataCalc, que não tem padrão; 5 cm
    folga: float = 0.05
    pilares: list[str] = field(default_factory=list)   # ids dos pilares que nascem na sapata
    # 16/12/2026 (Eng. Rodrigo, cartão «Mover e soltar do pilar»): a plataforma (u0, u1, v0, v1, local) que a sapata
    # tinha quando foi movida para longe do pilar e se soltou dele; a chanfrada sem pilar continua com essa forma.
    # None = a plataforma vem dos pilares (padrão)
    plataforma_solta: tuple[float, float, float, float] | None = None
    # MET.20s (D-3557): lado da divisa no sistema local (`sapatas.LADOS_DIVISA`) da sapata afastada da face do pilar metálico (de divisa ou associada),
    # para a placa de base caber; o afastamento é o do contorno. "" = a divisa na face do pilar (sempre, sob pilar de concreto)
    lado_divisa: str = ""
    fck: float | None = None                           # MPa; None = fck das fundações do edifício
    fyk: float | None = None                           # MPa; None = 500 (CA-50)
    cobrimento: float | None = None                    # m; None = o do edifício (em contato com o solo)
    # P.6i3d2: dados do solo, como no SapataCalc. σadm (kPa) nas combinações características (NBR 6122:2022, 7.6.2);
    # None = pressão não verificada. Df (m): do terreno ao fundo da base, para o peso do reaterro sobre a sapata; None =
    # reaterro desconhecido (a pressão no solo fica sem verificar, nunca vira zero)
    tensao_admissivel: float | None = None
    profundidade: float | None = None
    sondagem: str = ""                                 # SE.7b: como em `BlocoEstacas`
    # «Igualar elementos similares» (Eng. Rodrigo, 21/11/2026): id do primeiro elemento do grupo igualado; "" = detalhe
    # próprio (padrão). Só o comando `modelo.igualacao` mexe
    igualado: str = ""
    # sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026): a parede corre ao longo do y local, centrada
    # na origem; carga linear característica no topo da sapata (kN/m, entrada; a alvenaria não é barra do pórtico na
    # fundação, hipótese D-622) e largura da parede (m). Só no tipo «Corrida», que não tem pilares
    carga_linear: float | None = None
    largura_parede: float = 0.20
    # corrida contínua em L (Eng. Rodrigo, 27/11/2026: «em L»): o eixo da parede, 3 pontos locais com a quina em
    # ângulo reto; vazio = corrida reta ao longo do y local. Carga linear None sob parede = a das paredes do
    # pavimento de cima (`modelo.sapatas.carga_das_paredes_acima`, mesma data)
    eixo_parede: list[tuple[float, float]] = field(default_factory=list)
    vigas_rigidez: list[VigaRigidez] = field(default_factory=list)      # SE.3f2, só na sapata reta e retangular
    # T.5N3e: armação lida do desenho da sapata do TQS (`tqs.armadura_sapatas`); vazio = a calculada pelo Estructo
    armadura_tqs: dict[str, Any] = field(default_factory=dict)
    # T.5/T.8 (05/12/2026): o elemento sem DWG nativo do TQS lido do DXF (`tqs.reserva_dxf`), entra na folha como
    # desenho, sem ferro inteligente; vazio = sem reserva. A sapata que confere vira `armadura_tqs` (promovida)
    desenho_tqs: dict[str, Any] = field(default_factory=dict)
    # PB.8c (ponte TQS sem perda): dados do `FoundationData` que o Estructo não modela, lidos do LDF e devolvidos na
    # ida como estavam: {"ficticio": [0|1, dx, dy] (pilar fictício e a seção dele, cm), "sy": cm (formato 1)}; vazio =
    # elemento do Estructo (a ida calcula)
    dados_tqs: dict[str, Any] = field(default_factory=dict)
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class VigaAlavanca:
    """P.6i1: viga alavanca (viga de equilíbrio) da sapata de divisa. Liga a sapata de divisa (`sapata_divisa`, id de
    uma `Sapata`) ao elemento de equilíbrio (`equilibrio`, id de outra `Sapata` ou de um pilar), na planta das duas.
    Seção b × h; topo na cota da planta menos `desnivel_topo` (positivo para baixo)."""
    nome: str = "VA1"
    id: str = field(default_factory=_novo_id)
    sapata_divisa: str = ""
    equilibrio: str = ""
    b: float = 0.25                                    # m
    h: float = 0.60                                    # m
    desnivel_topo: float = 0.0                         # m
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class FechamentoBordo:
    """Fechamento de bordo (J.2f, PLA-27): linha que fecha o contorno da laje onde não há viga (borda livre).
    Entra no arranjo dos painéis como o eixo de uma viga, mas não é barra nem tem seção."""
    nome: str = "B1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)       # m
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class Eixo:
    """Eixo de locação do edifício (J.3i, pedido de 09/11/2026 22h42): reta de referência com o nome nas bolhas das
    pontas, em todas as plantas. É desenho: fica fora das assinaturas do modelo."""
    nome: str = "1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # m: início e fim
    revisao: int = 0
    # pedido de 11/11/2026 09h04: "Horizontal" e "Vertical" só andam na própria direção pelo grip; "Inclinado" é
    # livre; "" (arquivos antigos) = pelos pontos
    orientacao: str = ""
    # pedido de 11/11/2026 18h25: eixos criados juntos no mesmo alinhamento (uma direção da malha) têm o mesmo grupo;
    # mover um move o grupo inteiro. Vazio = eixo solto (eixo avulso ou arquivo antigo)
    grupo: str = ""
    # pedido de 21/11/2026: o eixo vale em todas as plantas do edifício; apagado numa planta, só some dela (IDs dos
    # pavimentos onde não aparece)
    ocultos: list[str] = field(default_factory=list)


def eixo_visivel(eixo, pavimento_id) -> bool:
    return not pavimento_id or pavimento_id not in (getattr(eixo, "ocultos", None) or ())


ORIENTACOES_EIXO = ("Horizontal", "Vertical", "Inclinado")
TOL_ORIENTACAO_EIXO = 1e-6     # m: diferença de coordenada que ainda conta como horizontal ou vertical


def orientacao_do_eixo(eixo) -> str:
    """A orientação que vale: a gravada, se os pontos ainda batem com ela (um eixo horizontal girado pelo Rodar vira
    inclinado); senão a dos pontos."""
    pontos = list(getattr(eixo, "pontos", []) or [])
    if len(pontos) != 2:
        return "Inclinado"
    (x0, y0), (x1, y1) = pontos
    pelos_pontos = ("Horizontal" if abs(y1 - y0) <= TOL_ORIENTACAO_EIXO else
                    "Vertical" if abs(x1 - x0) <= TOL_ORIENTACAO_EIXO else "Inclinado")
    gravada = getattr(eixo, "orientacao", "") or ""
    if gravada == "Inclinado" or gravada == pelos_pontos:
        return gravada
    return pelos_pontos


def construir_eixo(dados: dict[str, Any], construir) -> "Eixo":
    return construir(Eixo, _geometria_do_arquivo(dados), "eixo")


def validar_eixos(edificio, base: str) -> list:
    """J.3i: dois pontos diferentes e finitos; nome não vazio e único no edifício."""
    from estructo.modelo import ERRO, Problema
    p = []
    nomes = [x.nome for x in edificio.eixos]
    for j, x in enumerate(edificio.eixos):
        b = f"{base}.eixos[{j}]"
        if not isinstance(x.nome, str) or not x.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", f"{edificio.nome}: eixo sem nome."))
        elif nomes.count(x.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"{edificio.nome}: nome de eixo repetido ({x.nome})."))
        if (not isinstance(x.pontos, list) or len(x.pontos) != 2
                or not all(isinstance(q, tuple) and len(q) == 2 and all(_finito(c) for c in q) for q in x.pontos)):
            p.append(Problema(ERRO, f"{b}.pontos", f"Eixo {x.nome}: pontos inválidos."))
        elif math.dist(*x.pontos) <= 1e-9:
            p.append(Problema(ERRO, f"{b}.pontos", f"Eixo {x.nome}: precisa de dois pontos diferentes."))
        if getattr(x, "orientacao", "") not in ("", *ORIENTACOES_EIXO):
            p.append(Problema(ERRO, f"{b}.orientacao", f"Eixo {x.nome}: orientação desconhecida ({x.orientacao})."))
    return p


# J.3h (pedidos de 09/11/2026 22h39 a 22h52): anotações gráficas gravadas na planta. São desenho, não estrutura:
# ficam fora das assinaturas do modelo e do hash das revisões (processamento.FORA_DA_ASSINATURA).
# pedidos de 10/11/2026 04h59 a 05h01: título da planta com a escala, nuvem de revisão, texto com linha de chamada e
# tag com linha de chamada (dois pontos: a ponta da chamada e o lugar do texto ou da tag)
TIPOS_DESENHO = ("Texto", "Nível", "Inclinação", "Nota", "Título", "Nuvem", "Chamada", "Tag",
                 # cotas (pedidos de 11/11/2026): estructo.desenho.cotas
                 "Cota linear", "Cota alinhada", "Cota angular", "Cota de arco", "Cota de raio", "Cota de diâmetro",
                 "Hachura",      # pedido de 11/11/2026 19h27: polígono fechado ou retângulo, padrão, cor e transparência
                 "Solda", "Marca",   # MET.30 (25/12/2026): símbolo de solda e marca com moldura (estructo.desenho.simbolos_metalica)
                 "Detalhe")      # J.20 (pedido de 11/11/2026 20h22): detalhe típico inserido (estructo.desenho.detalhes_tipicos)
ESTILOS_NIVEL = ("planta", "vista")
ESTILO_CHAMADA_FERRO = "ferro"          # Chamada: TAG do ferro (descrição com as linhas centradas)
# Chamada: tag inteligente (CD.2, 05/12/2026): as linhas alinhadas pelo lado do patamar (à esquerda com a chamada
# para a direita, à direita com ela para a esquerda) e quebra de linha pelo duplo clique, como a TAG do ferro
ESTILO_CHAMADA_TAG = "tag"
PONTOS_DO_DESENHO = {"Texto": 1, "Nível": 1, "Inclinação": 2, "Nota": 1, "Título": 1, "Nuvem": 2, "Chamada": 2,
                     "Tag": 2, "Cota linear": 3, "Cota alinhada": 3, "Cota angular": 4, "Cota de arco": 4,
                     "Cota de raio": 2, "Cota de diâmetro": 2, "Hachura": 3, "Detalhe": 1,
                     "Solda": 2, "Marca": 1}
PADROES_HACHURA = ("Sólida", "Diagonal", "Diagonal invertida", "Cruzada", "Cruzada diagonal", "Horizontal", "Vertical",
                   "Pontilhada", "Terra", "Solo",
                   # 22/11/2026 20h49 (pedido do Eng. Rodrigo): os padrões do CAD (estructo.desenho.padroes_hachura)
                   "Concreto", "Areia", "Madeira", "Brita", "Tijolo", "Aço", "Isolamento")   # Terra (Q.9g2): o EARTH do AutoCAD, solo no detalhe da estaca do
# FundaCalc; Solo (16/11/2026): o mesmo EARTH a 45° com o desenho maior, o aterro do muro
# Pedido de 11/11/2026 20h19: fontes de CAD (SHX) usuais nos desenhos de fôrmas. O nome fica gravado no desenho e vai
# para o estilo de texto na exportação (arquivo SHX); na tela, enquanto não houver o traçado das SHX, desenha-se com a
# família TrueType parecida (DUVIDAS D-75, hipótese).
# Pedido de 11/11/2026 21h23: só as SHX mais usadas em desenho técnico (as do AutoCAD e as ISO 3098, isocp/isoct); a
# TechnicBold é o arquivo techbold.shx da família Technic.
FONTES_CAD = {"Romans": ("romans.shx", "Romans", False), "Simplex": ("simplex.shx", "Romans", False),
              "Romand": ("romand.shx", "Arial", True), "Romanc": ("romanc.shx", "Times New Roman", False),
              "Romant": ("romant.shx", "Times New Roman", True), "Txt": ("txt.shx", "Arial", False),
              "Monotxt": ("monotxt.shx", "Courier New", False), "Isocp": ("isocp.shx", "OpenGost Type A TT", False),
              "Isoct": ("isoct.shx", "OpenGost Type A TT", False), "Complex": ("complex.shx", "Times New Roman", False),
              "Italic": ("italic.shx", "Times New Roman", False),
              "Romans_IV25": ("romans_iv25.shx", "Arial Narrow", False), "Technic": ("technic.shx", "Arial", False),
              "TechnicBold": ("techbold.shx", "Arial", True)}
# Pedido de 11/11/2026 21h22: as fontes GOST são o padrão dos desenhos. As OpenGost Type A e B (SIL OFL 1.1) vão com o
# programa (estructo_ui/tema/fontes); a GOST 2.304 e a GOST type A (sem licença de distribuição) valem quando estão na
# pasta de fontes do usuário ou instaladas no Windows; sem elas, o Qt usa a fonte vizinha (D-80).
# A padrão é a Type A: é a única das duas que traz os acentos do português (a Type B, a GOST 2.304 não têm Ç, Ã, Ô...;
# o Qt trocaria a fonte só nessas letras).
FONTES_GOST = ("OpenGost Type A TT", "OpenGost Type B TT", "GOST 2.304", "GOST type A")
# Pedido de 16/11/2026 (cartão «Tela, DXF e PDF»): todos os textos dos desenhos em Romans, como nos exemplos do
# escritório; na tela, a família «Romans» é desenhada com os traços da Roman Simplex de Hershey (`fonte_romans`).
FONTE_PADRAO = "Romans"
FONTE_PADRAO_COTA = "Romans"         # pedido de 11/11/2026 21h31: as cotas saem em Romans
FONTES_DESENHO = (*FONTES_GOST, "Arial", "Arial Narrow", "Calibri", "Courier New", "Times New Roman", "Verdana",
                  *FONTES_CAD)


def fonte_na_tela(nome: str) -> tuple[str, bool]:
    """Família TrueType que desenha a fonte na tela e se ela já é negrito (TechnicBold); as TrueType são elas mesmas."""
    if nome in FONTES_CAD:
        _arquivo, familia, negrito = FONTES_CAD[nome]
        return familia, negrito
    return nome or FONTE_PADRAO, False


ESTILOS_BORDA = ("Contínua", "Tracejada", "Pontilhada", "Traço-ponto", "Sem borda")
# DT.2c (07/12/2026): «Seta aberta» (as duas abas em V, a dos detalhes típicos do escritório) e «Sem ponta» (as
# chamadas dos pisos)
TERMINACOES_CHAMADA = ("Seta cheia", "Seta vazada", "Seta aberta", "Círculo", "Ponto", "Sem ponta")
FORMAS_TAG = ("Círculo", "Slot", "Retangular")
ALINHAMENTOS_CHAMADA = ("", "esquerda", "direita", "centro")   # DT.2c: linhas do texto da chamada
CHAMADA_MAX_PONTOS = 6                 # ponta, até quatro dobras e a quebra (DT.2c)
TAG_MAX_PONTOS = 24                    # MET.30c: as setas, as dobras e o texto da «Marca» e da «Solda»
DESENHOS_COM_GRIP = ("Inclinação", "Nuvem", "Chamada", "Tag")   # os dois pontos são grips (pedidos de 10/11/2026)


def pontos_aceitos(d) -> tuple[int, ...]:
    """Quantidades de pontos válidas do desenho. O nível em planta aceita um segundo ponto opcional, o começo do traço
    sob o texto, que puxa a linha de chamada (pedido de 11/11/2026 09h16)."""
    if d.tipo == "Nível" and getattr(d, "estilo", "planta") == "planta":
        return (1, 2)
    if d.tipo == "Hachura":                                  # polígono: três vértices ou mais
        return tuple(range(3, max(3, len(d.pontos)) + 1))
    if d.tipo == "Chamada":
        # DT.2c (07/12/2026, pedido do Eng. Rodrigo): a chamada aceita dobras entre a ponta e a quebra, para a linha
        # em L (patamar a 90°) ou inclinada como nos detalhes típicos do escritório: [ponta, *dobras, quebra]
        return tuple(range(2, CHAMADA_MAX_PONTOS + 1))
    if d.tipo in ("Solda", "Marca"):                         # MET.30: [ponta, *dobras, joelho]; a marca pode ficar sem linha
        return tuple(range(PONTOS_DO_DESENHO[d.tipo], TAG_MAX_PONTOS + 1))
    return (PONTOS_DO_DESENHO[d.tipo],)
ALTURA_TITULO_MM, ALTURA_ESCALA_MM = 8.0, 4.0     # Título da planta: 8 mm e 4 mm impressos (pedido de 04h59)


@dataclass
class DesenhoPlanta:
    """Texto, símbolo de nível (estilo de planta ou de vista), símbolo de inclinação (seta do primeiro ao segundo
    ponto, texto em cima e "i = x%" embaixo) ou caixa de nota (fundo colorido translúcido). Tamanhos em mm de papel:
    seguem a escala do desenho, como os títulos."""
    tipo: str = "Texto"
    nome: str = ""
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # m; Inclinação: início e fim da seta
    texto: str = ""              # Texto e Nota: conteúdo (pode ter várias linhas); Nível: vazio = cota da planta;
    #                              Inclinação: o texto de cima
    inclinacao: float = 0.0      # %, Inclinação: o texto de baixo "i = x%"
    estilo: str = "planta"       # Nível: ESTILOS_NIVEL
    altura_texto: float = 2.5    # mm de papel
    angulo: float = 0.0          # rad, Texto e Nota
    cor_fundo: str = "#FFF176"   # Nota: cor do fundo (#RRGGBB)
    opacidade: float = 0.45      # Nota: 0 transparente a 1 opaco
    largura: float = 50.0        # mm de papel, Nota: largura da caixa (o texto quebra nela)
    # pedido de 10/11/2026 04h59: margem entre o texto e a caixa da nota, estilo da letra e da borda
    margem: float = 1.5          # mm de papel, Nota e Tag: do texto até a borda
    fonte: str = FONTE_PADRAO    # FONTES_DESENHO (GOST de fábrica, pedido de 11/11/2026 21h22)
    negrito: bool = False
    italico: bool = False
    borda: str = "Contínua"      # ESTILOS_BORDA (Nota e Tag)
    espessura_borda: float = 0.25    # mm de papel
    terminacao: str = "Seta cheia"   # Chamada e Tag: ponta da linha de chamada (TERMINACOES_CHAMADA)
    forma_tag: str = "Círculo"       # Tag: FORMAS_TAG
    # cotas (11/11/2026): "" decide pela posição; "horizontal" ou "vertical" na cota linear. O texto da cota vazio é a
    # medida; "<>" dentro do texto é trocado pela medida (como nos CADs)
    orientacao: str = ""
    ancoras: list[str] = field(default_factory=list)   # cota paramétrica: "<id>|<vértice>" por ponto medido; "" = solto
    cadeia: str = ""   # J.15g1 (11/11/2026 00h04): elos da mesma cota contínua; o cadeado troca a cadeia inteira
    modo_cota: str = ""   # 21/11/2026: "acumulada" = estilo próprio da cota acumulada dos eixos (cotas.MODOS_COTA)
    # pedido de 11/11/2026 09h20: cor própria ("#RRGGBB"; vazia = a da layer) e o estilo de anotação de onde vieram os
    # valores (estructo.desenho.estilos_anotacao; vazio = solto)
    cor: str = ""
    estilo_anotacao: str = ""
    padrao_hachura: str = "Diagonal"    # Hachura: PADROES_HACHURA (cor em `cor`, transparência em `opacidade`)
    # 22/11/2026 21h01 (hachura personalizável): multiplica a escala do padrão do CAD e gira o padrão (graus)
    escala_hachura: float = 1.0
    angulo_hachura: float = 0.0
    # 22/11/2026 21h03: fundo sólido da hachura com cor e transparência próprias ("" = sem fundo), por baixo das linhas
    fundo_hachura: str = ""
    opacidade_fundo: float = 1.0
    # 22/11/2026 21h04: a borda da hachura (ESTILOS_BORDA, "Sem borda" tira a linha), espessura em mm de papel (0 = a
    # linha fina da tela) e cor ("" = a das linhas)
    borda_hachura: str = "Contínua"
    espessura_borda_hachura: float = 0.0
    cor_borda: str = ""
    # J.20: Detalhe, a cópia do detalhe típico (detalhes_tipicos.para_dict): geometria e anotações locais; o ponto é o
    # de inserção e `angulo` a rotação
    conteudo: dict = field(default_factory=dict)
    # CD.4 (05/12/2026): a tag viva, o elemento ou o ferro que a descrição acompanha quando o modelo muda
    # (`tag_inteligente.vinculo_elemento`/`vinculo_ferro`); "" = texto fixo. Editar as palavras solta o vínculo
    vinculo: str = ""
    # G.18 (05/12/2026): instância de um título replicado em todas as plantas (`GrupoTitulosPlanta.id`; "" = solto) e
    # se ela foi desvinculada do grupo (fica onde está e com o texto dela; mudar o grupo não a mexe)
    grupo_titulo: str = ""
    desvinculado: bool = False
    # G.17c (05/12/2026): cota feita pela cotagem automática (a chave estável dela; "" = cota do usuário) e se o
    # usuário a moveu ou editou (travada: «Cotar automaticamente» não a refaz)
    # DT.2c (07/12/2026): Chamada com o texto como nos detalhes típicos do escritório: alinhamento das linhas
    # ("" = pelo lado do patamar, "esquerda", "direita") e ligação do patamar com o texto ("" = meio do bloco,
    # "linha:k" = meio da linha k, "sob:k" = texto apoiado no patamar, que passa sob a linha k)
    alinhamento: str = ""
    ligacao: str = ""
    tamanho_seta: float = 0.0    # mm de papel, Chamada: comprimento da seta (0 = o padrão, 2,5 mm); DT.2c típicos 1,5
    cota_auto: str = ""
    cota_travada: bool = False
    # CA.1 (10/12/2026): o texto da cota linear deslocado ao longo da linha, em m do modelo a partir do meio (a cotagem
    # automática tira o número de cima do título da laje ou de outro número, como o TQS)
    deslocamento_texto: float = 0.0
    revisao: int = 0


@dataclass
class GrupoTitulosPlanta:
    """G.18 (pedido do Eng. Rodrigo, 05/12/2026): título de fôrma posto em TODAS as plantas do edifício, na mesma posição
    em planta (X, Y do modelo). Cada planta tem a sua instância (um `DesenhoPlanta` com `grupo_titulo` = este id); a
    instância apagada numa planta some só dela (o pavimento entra em `apagados` e a regeneração não a recria). O texto
    aceita campos resolvidos em cada planta ({pavimento}, {PAVIMENTO}, {nivel}, {escala}; `modelo.titulos_planta`).
    Os campos de estilo são os do `DesenhoPlanta` que serve de molde às instâncias novas (pavimento criado depois)."""
    nome: str = "Título"
    id: str = field(default_factory=_novo_id)
    tipo: str = "Título"                 # tipo do DesenhoPlanta das instâncias ("Título" ou "Texto")
    texto: str = ""
    pontos: list[tuple[float, float]] = field(default_factory=list)   # m: um ponto, a posição em planta
    altura_texto: float = 2.5
    fonte: str = FONTE_PADRAO
    negrito: bool = False
    italico: bool = False
    angulo: float = 0.0
    cor: str = ""
    estilo_anotacao: str = ""
    apagados: list[str] = field(default_factory=list)   # pavimentos onde a instância foi apagada
    automatico: bool = False             # G.16: o título automático do canto superior esquerdo
    revisao: int = 0


@dataclass
class CotagemPlanta:
    """G.17c (05/12/2026): registro da cotagem automática de uma planta: as cotas automáticas que o usuário apagou
    (chaves de `DesenhoPlanta.cota_auto`), que «Cotar automaticamente» não devolve."""
    nome: str = "Cotagem automática"
    id: str = field(default_factory=_novo_id)
    pavimento_id: str = ""
    apagadas: list[str] = field(default_factory=list)
    revisao: int = 0


def construir_grupo_titulos(dados: dict[str, Any], construir) -> "GrupoTitulosPlanta":
    return construir(GrupoTitulosPlanta, _geometria_do_arquivo(dados), "grupo_titulos")


@dataclass
class Abertura:
    """Abertura (shaft, passagem) hospedada numa laje da mesma planta (H.1). Diferente do furo,
    que é parte do contorno da laje, a abertura é um elemento com ID próprio."""
    nome: str = "A1"
    id: str = field(default_factory=_novo_id)
    laje_id: str = ""
    contorno: list[tuple[float, float]] = field(default_factory=list)       # m
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3
    # pedido do Eng. Rodrigo (13/11/2026 14h37, Cuiabá): o shaft tem faixa maciça e nervuras em volta e tira os
    # enchimentos; o furo em laje (passagem pequena) não interfere na distribuição
    tipo: str = "Shaft"
    # D-2934: contorno pelos nós da planta (o «buraco fictício» do TQS, laje dentro de laje: o poço do pilar-parede); interrompe a
    # grelha como os outros, mas as bordas dele não dividem as tiras da nervurada
    pelos_nos: bool = False


TIPOS_ABERTURA = ("Shaft", "Furo em laje")


FORMATOS_FURO = ("Retangular", "Circular")
REFERENCIAS_FURO = ("Topo", "Eixo", "Base")


@dataclass
class FuroViga:
    """Furo horizontal que atravessa a viga na direção da largura (J.3b, PLA-09, pedido de 09/11/2026 15h21), hospedado
    na viga pelo ID. A posição é medida ao longo do eixo da viga, a partir do primeiro ponto: o furo acompanha a viga
    quando ela se move, gira ou espelha. Medidas em m.

    `distancia` (o "H" do título) parte da referência (DUVIDAS D-49, hipótese até a conferência com o TQS): Topo, do
    topo da viga ao topo do furo; Base, do fundo da viga ao fundo do furo; Eixo, do meio da altura da viga ao centro
    do furo, positiva para cima."""
    nome: str = "F1"
    id: str = field(default_factory=_novo_id)
    viga_id: str = ""
    posicao: float = 0.0                 # m ao longo do eixo da viga, até o centro do furo
    formato: str = FORMATOS_FURO[0]
    largura: float = 0.20                # m, ao longo da viga; no circular, o diâmetro
    altura: float = 0.20                 # m; no circular vale o diâmetro (largura)
    referencia: str = REFERENCIAS_FURO[0]
    distancia: float = 0.25              # m
    # a planta põe o título embaixo do furo, sem chamada (pedido de 11/11/2026); os dois campos ficam no arquivo
    chamada: bool = True                 # linha de chamada do centro do furo até o título (não desenhada)
    deslocamento_titulo: tuple[float, float] = (0.30, 0.30)   # m, do centro do furo até o título (não usado)
    # pedido de 11/11/2026 18h27: grips do texto do furo. Deslocamento (m) do ponto automático (junto do vértice
    # inferior direito do furo, que a planta calcula) até a inserção do texto; None = no ponto automático. O ângulo
    # (rad) gira o texto em volta da inserção. É desenho: fica fora da assinatura do furo.
    deslocamento_texto: tuple[float, float] | None = None
    angulo_texto: float = 0.0
    # furo inserido no editor de armaduras da viga (pedido do Eng. Rodrigo, 22/11/2026): entra no cálculo da viga
    # sempre; aparece na planta do modelador só quando o engenheiro responde que sim ao inserir
    em_planta: bool = True
    revisao: int = 0

    def altura_efetiva(self) -> float:
        return self.largura if self.formato == "Circular" else self.altura

    def titulo(self) -> str:
        """"Furo 20×20 H25" (cm), "Furo Ø15 H25" no circular."""
        cm = lambda v: f"{v * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")   # noqa: E731
        medida = f"Ø{cm(self.largura)}" if self.formato == "Circular" else f"{cm(self.largura)}×{cm(self.altura)}"
        return f"Furo {medida} H{cm(self.distancia)}"

    def linhas_titulo(self) -> tuple[str, str, str]:
        """O título em três linhas, como vai na planta (pedido de 11/11/2026): "Furo", "20×20", "H25"."""
        return tuple(self.titulo().split(" "))  # type: ignore[return-value]

    def profundidade_topo(self, h: float) -> float:
        """Distância (m) do topo da viga de altura `h` ao topo do furo."""
        a = self.altura_efetiva()
        if self.referencia == "Topo":
            return self.distancia
        if self.referencia == "Base":
            return h - self.distancia - a
        return h / 2 - self.distancia - a / 2


def ponto_na_viga(viga: Viga, posicao: float) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """(ponto, direção unitária) a `posicao` m do primeiro ponto do eixo da viga; fora do eixo: None."""
    if posicao < -1e-9:
        return None
    resto = posicao
    for a, b in zip(viga.pontos, viga.pontos[1:]):
        comp = math.dist(a, b)
        if comp <= 1e-12:
            continue
        if resto <= comp + 1e-9:
            u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
            t = min(resto, comp)
            return (a[0] + u[0] * t, a[1] + u[1] * t), u
        resto -= comp
    return None


def posicao_na_viga(viga: Viga, ponto) -> float:
    """Posição (m ao longo do eixo) do ponto do eixo da viga mais perto de `ponto`."""
    melhor, acumulado, resposta = math.inf, 0.0, 0.0
    for a, b in zip(viga.pontos, viga.pontos[1:]):
        comp = math.dist(a, b)
        if comp > 1e-12:
            t = max(0.0, min(comp, ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1])) / comp))
            q = (a[0] + (b[0] - a[0]) * t / comp, a[1] + (b[1] - a[1]) * t / comp)
            d = math.dist(q, ponto)
            if d < melhor - 1e-12:
                melhor, resposta = d, acumulado + t
        acumulado += comp
    return resposta


def validar_furo_viga(furo: FuroViga, viga: Viga | None, base: str) -> list:
    """Dados do furo e a posição dele dentro da viga (no comprimento e na altura). A verificação normativa do furo
    (NBR 6118:2023, 13.2.5) entra com o dimensionamento de vigas (DUVIDAS D-49)."""
    from estructo.modelo import ERRO, Problema
    nome = furo.nome or "Furo"
    p: list = []
    if not isinstance(furo.nome, str) or not furo.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Furo em viga sem nome."))
    if furo.formato not in FORMATOS_FURO:
        p.append(Problema(ERRO, f"{base}.formato", f"{nome}: formato desconhecido ({furo.formato})."))
    if furo.referencia not in REFERENCIAS_FURO:
        p.append(Problema(ERRO, f"{base}.referencia", f"{nome}: referência desconhecida ({furo.referencia})."))
    medidas_ok = True
    for campo in ("largura", "altura"):
        if not _positivo(getattr(furo, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser positiva."))
            medidas_ok = False
    for campo in ("posicao", "distancia"):
        if not _finito(getattr(furo, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser número."))
            medidas_ok = False
    if not (isinstance(furo.deslocamento_titulo, tuple) and len(furo.deslocamento_titulo) == 2
            and all(_finito(c) for c in furo.deslocamento_titulo)):
        p.append(Problema(ERRO, f"{base}.deslocamento_titulo", f"{nome}: posição do título inválida."))
    if not isinstance(furo.chamada, bool):
        p.append(Problema(ERRO, f"{base}.chamada", f"{nome}: linha de chamada deve ser sim ou não."))
    if not isinstance(furo.em_planta, bool):
        p.append(Problema(ERRO, f"{base}.em_planta", f"{nome}: «na planta» deve ser sim ou não."))
    if viga is None:
        p.append(Problema(ERRO, f"{base}.viga_id", f"{nome}: a viga do furo não existe nesta planta.",
                          f"furo-sem-viga:{furo.id}"))
        return p
    if not medidas_ok or furo.formato not in FORMATOS_FURO or furo.referencia not in REFERENCIAS_FURO:
        return p
    comp = pg.comprimento(viga.pontos) if len(viga.pontos) >= 2 else 0.0
    meia = furo.largura / 2
    if furo.posicao - meia < -1e-6 or furo.posicao + meia > comp + 1e-6:
        p.append(Problema(ERRO, f"{base}.posicao", f"{nome}: o furo sai do comprimento da {viga.nome}.",
                          f"furo-fora-comprimento:{furo.id}"))
    h = trecho_em(trechos_ao_longo(viga), furo.posicao)[1] if _positivo(viga.h) else 0.0   # D-411: a do trecho do furo
    if h > 0.0:
        topo = furo.profundidade_topo(h)
        if topo < -1e-6 or topo + furo.altura_efetiva() > h + 1e-6:
            p.append(Problema(ERRO, f"{base}.distancia", f"{nome}: o furo sai da altura da {viga.nome} "
                              f"(h = {h * 100:.0f} cm).", f"furo-fora-altura:{furo.id}"))
    return p


# --- nasce / morre e seções por planta --------------------------------------------------------
def plantas_do_pilar(edificio, pilar: Pilar) -> list:
    """Plantas (pavimentos) com lance do pilar, de baixo para cima.

    Convenção do TQS (pedido do Eng. Rodrigo, 26/11/2026; D-590): o lance «da planta X» é o que fica ABAIXO dela, do
    nível de baixo até X (a planta de fôrmas é uma vista inferior). O pilar nasce no nível da planta `nasce` e morre
    (chega) no da planta `morre`: as plantas com lance são as de cima da que nasce até a que morre, mais a própria que
    nasce quando ela se repete (os lances entre as repetições dela)."""
    if getattr(pilar, "apoio_na_planta", False):
        return []                     # IP.1 (D-1370): apoio na planta, sem lance (nem entre as repetições dela)
    ordenadas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    ids = [p.id for p in ordenadas]
    if pilar.nasce_pavimento_id not in ids or pilar.morre_pavimento_id not in ids:
        return []
    i, j = ids.index(pilar.nasce_pavimento_id), ids.index(pilar.morre_pavimento_id)
    if i > j or (i == j and _repeticoes(ordenadas[i]) < 2):
        return []
    return ordenadas[i if _repeticoes(ordenadas[i]) > 1 else i + 1:j + 1]


def _repeticoes(pav) -> int:
    r = getattr(pav, "repeticoes", 1)
    return r if isinstance(r, int) and not isinstance(r, bool) and r >= 1 else 1


@dataclass(frozen=True)
class TrechoPilar:
    """Um lance físico do pilar: da ocorrência `base` até a `topo` (D-590). O lance é guardado na planta do topo
    (`topo.pavimento_id`) e a exceção do pavimento tipo vale na ocorrência do topo (`topo.indice`)."""
    base: Any        # InstanciaPavimento de baixo
    topo: Any        # InstanciaPavimento de cima (a dona do lance)

    @property
    def z0(self) -> float:
        return self.base.cota

    @property
    def z1(self) -> float:
        return self.topo.cota


def trechos_do_pilar(edificio, pilar: Pilar) -> list[TrechoPilar]:
    """Lances físicos do pilar, de baixo para cima: um por ocorrência acima da primeira ocorrência da planta em que
    nasce até a última da planta em que morre (`Edificio.instancias`).

    M.2d3: dentro de `consistencia_planta.memorizado` (a validação e os marcadores de um comando, com o modelo parado)
    o resultado fica guardado por pilar; a consistência pede os lances do mesmo pilar centenas de vezes."""
    from estructo.modelo import consistencia_planta as cp
    memo = cp.memo_atual()
    if memo is not None:
        chave = ("trechos_do_pilar", id(edificio), id(pilar), pilar.nasce_pavimento_id, pilar.morre_pavimento_id)
        par = memo.get(chave)
        if par is not None and par[0] is edificio and par[1] is pilar:
            return list(par[2])
    saida = _trechos_do_pilar(edificio, pilar)
    if memo is not None:
        memo[chave] = (edificio, pilar, saida)
        return list(saida)
    return saida


def _trechos_do_pilar(edificio, pilar: Pilar, inst: list | None = None) -> list[TrechoPilar]:
    if not plantas_do_pilar(edificio, pilar):
        return []
    inst = edificio.instancias() if inst is None else inst
    k0 = next(k for k, i in enumerate(inst) if i.pavimento_id == pilar.nasce_pavimento_id)
    k1 = max(k for k, i in enumerate(inst) if i.pavimento_id == pilar.morre_pavimento_id)
    return [TrechoPilar(inst[k - 1], inst[k]) for k in range(k0 + 1, k1 + 1)]


def lances_no_nivel(edificio, pilar: Pilar, pavimento_id: str, indice: int = 1) -> tuple:
    """(o que chega, o que sobe) no nível da ocorrência `indice` da planta: cada um é o `TrechoPilar` ou None (D-590).
    O que chega é o lance «da planta» (guardado nela); o que sobe é o da planta de cima (ou o da própria, entre as
    repetições dela)."""
    chega = sobe = None
    for t in trechos_do_pilar(edificio, pilar):
        if (t.topo.pavimento_id, t.topo.indice) == (pavimento_id, indice):
            chega = t
        if (t.base.pavimento_id, t.base.indice) == (pavimento_id, indice):
            sobe = t
    return chega, sobe


def lances_no_nivel_de_todos(edificio, pavimento_id: str, preferir: str = "sobe") -> list:
    """IU.F143 (20/12/2026, apagar viga ≤ 50 ms): `lance_no_nivel` de cada pilar do edifício (na ordem deles), com as
    ocorrências dos pavimentos montadas uma vez (o ajuste das lajes pedia `Edificio.instancias` uma vez por pilar:
    ~5 ms no LAZER da OBRA-7). Mesmo resultado, pilar a pilar.

    IU.F152 (20/12/2026): sem montar os lances de cada pilar. Pelos índices das ocorrências (`_trechos_do_pilar`), os
    lances do pilar são os pares (k − 1, k) com k de k0 + 1 a k1 (k0 = 1ª ocorrência da planta em que nasce, k1 = última
    da em que morre); o que chega ao nível é o de k = kn (kn = a ocorrência 1 da planta) e o que sobe, o de k = kn + 1.
    As plantas do pilar (`plantas_do_pilar`) com a ordem dos pavimentos feita uma vez. ~1 ms → ~0,2 no LAZER."""
    inst = edificio.instancias()
    ordenadas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    pos = {}
    for k, p in enumerate(ordenadas):
        pos.setdefault(p.id, k)                         # `ids.index`: a primeira
    primeira, ultima = {}, {}
    for k, i in enumerate(inst):
        primeira.setdefault(i.pavimento_id, k)
        ultima[i.pavimento_id] = k
    kn = None
    for k, i in enumerate(inst):
        if (i.pavimento_id, i.indice) == (pavimento_id, 1):
            kn = k                                      # o laço de antes ficava com o último que bate
    saida = []
    for pilar in edificio.pilares:
        if kn is None or getattr(pilar, "apoio_na_planta", False):
            saida.append(None)
            continue
        i, j = pos.get(pilar.nasce_pavimento_id), pos.get(pilar.morre_pavimento_id)
        if i is None or j is None or i > j or (i == j and _repeticoes(ordenadas[i]) < 2):
            saida.append(None)                          # `plantas_do_pilar` vazia
            continue
        k0, k1 = primeira[pilar.nasce_pavimento_id], ultima[pilar.morre_pavimento_id]
        chega = inst[kn] if k0 + 1 <= kn <= k1 else None                    # topo do lance (kn − 1, kn)
        sobe = inst[kn + 1] if k0 + 1 <= kn + 1 <= k1 else None             # topo do lance (kn, kn + 1)
        t = (sobe or chega) if preferir == "sobe" else (chega or sobe)
        saida.append(None if t is None else pilar.lance(t.pavimento_id))
    return saida


def lance_no_nivel(edificio, pilar: Pilar, pavimento_id: str, preferir: str = "sobe"):
    """O lance do pilar no nível da planta (ocorrência 1): o que sobe dele ou, sem ele, o que chega (`preferir` =
    "sobe"), ou o contrário ("chega"). None se o pilar não toca o nível (D-590)."""
    chega, sobe = lances_no_nivel(edificio, pilar, pavimento_id)
    t = (sobe or chega) if preferir == "sobe" else (chega or sobe)
    return None if t is None else pilar.lance(t.topo.pavimento_id)


def planta_vizinha(edificio, pavimento_id: str, passo: int) -> str:
    """Id da planta logo acima (`passo` = +1) ou logo abaixo (−1) de `pavimento_id`, pela cota; "" se não há."""
    ids = [p.id for p in sorted(edificio.pavimentos, key=lambda p: p.cota)]
    if pavimento_id not in ids:
        return ""
    k = ids.index(pavimento_id) + passo
    return ids[k] if 0 <= k < len(ids) else ""


def sincronizar_lances(edificio, pilar: Pilar) -> None:
    """Um lance por planta entre nasce e morre. Planta nova copia a seção da planta vizinha de
    baixo (ou a primeira); lance fora do intervalo sai."""
    plantas = plantas_do_pilar(edificio, pilar)
    if not plantas:
        return          # nasce/morre inválido: as seções ficam como estão (a validação acusa)
    existentes = {lc.pavimento_id: lc for lc in pilar.lances}
    novos: list[LancePilar] = []
    anterior = pilar.lances[0] if pilar.lances else LancePilar("")
    for p in plantas:
        lc = existentes.get(p.id) or LancePilar(p.id, anterior.b, anterior.h,
                                                 list(anterior.poligono) if anterior.poligono else None,
                                                 list(anterior.abas) if anterior.abas else None, perfil=anterior.perfil,
                                                 flambagem=dict(anterior.flambagem))
        novos.append(lc)
        anterior = lc
    pilar.lances = novos
    from estructo.modelo import pilar_inclinado
    pilar_inclinado.atualizar(edificio, pilar)


CANTOS_ABAS = ("Canto 1", "Canto 2", "Canto 3", "Canto 4")
FORMAS_COM_ABAS = {"Em L": 2, "Em U": 3, "Em T": 2}     # T: (mesa em x, alma em y; 20/11/2026)


def abas_padrao(forma: str, b: float, h: float) -> list[tuple[float, float]]:
    """Abas iniciais ao escolher Em L, Em U ou Em T a partir de b × h (espessura de 20 cm, menor que a outra aba). T:
    a mesa (b, espessura) em cima e a alma (h = altura total, espessura) centrada embaixo."""
    if forma == "Em T":
        return [(b, min(0.20, h / 2)), (h, min(0.20, b / 3))]
    if forma == "Em L":
        return [(b, min(0.20, h / 2)), (h, min(0.20, b / 2))]
    return [(b, min(0.20, h / 2)), (h, min(0.20, b / 3)), (h, min(0.20, b / 3))]


def definir_abas(pilar: Pilar, lance: LancePilar, abas) -> None:
    """K.2e3: grava as abas do lance (None tira) e põe em b × h a caixa envolvente; a seção deixa de ser poligonal."""
    if abas is None:
        lance.abas = None
        return
    lance.abas = [(float(c), float(e)) for c, e in abas]
    lance.poligono = None
    lance.b = lance.abas[0][0]
    lance.h = lance.abas[1][0] if pilar.forma in ("Em L", "Em T") or len(lance.abas) < 3 else max(lance.abas[1][0],
                                                                                         lance.abas[2][0])


FORMAS_DO_LANCAMENTO = ("Retangular", "Em L", "Em U", "Em T", "Circular")   # escolhidas já ao lançar (20/11/2026)


def definir_forma(pilar: Pilar, forma: str) -> None:
    """Forma do pilar a partir da caixa b × h de cada lance (lançamento, 20/11/2026): Em L, Em U e Em T recebem as abas
    de `abas_padrao` (mesa/alma com 20 cm, editáveis nas Propriedades); as outras formas ficam sem abas."""
    if forma not in FORMAS_PILAR:
        raise ValueError(f"forma de pilar desconhecida: {forma}")
    pilar.forma = forma
    for lc in pilar.lances:
        if forma in FORMAS_COM_ABAS:
            if not lc.abas or len(lc.abas) != FORMAS_COM_ABAS[forma]:
                definir_abas(pilar, lc, abas_padrao(forma, lc.b, lc.h))
        else:
            definir_abas(pilar, lc, None)


def problemas_abas(forma: str, abas) -> list[str]:
    """Abas que não formam a seção (D-83): quantidade, valores positivos e espessuras que cabem."""
    n = FORMAS_COM_ABAS.get(forma)
    if n is None or abas is None:
        return []
    if len(abas) != n:
        return [f"{forma} precisa de {n} abas"]
    if not all(_finito(v) and v > 0 for par in abas for v in par):
        return ["comprimento e espessura das abas devem ser maiores que zero"]
    (c0, e0), (c1, e1) = abas[0], abas[1]
    if forma in ("Em L", "Em T"):      # T: a mesa mais fina que a altura e a alma mais fina que a mesa
        if e0 >= c1 or e1 >= c0:
            return ["a espessura de uma aba deve ser menor que o comprimento da outra"]
        return []
    c2, e2 = abas[2]
    if e0 >= min(c1, c2):
        return ["a espessura da alma deve ser menor que o comprimento das abas"]
    if e1 + e2 >= c0:
        return ["a espessura das duas abas deve caber no comprimento da alma"]
    return []


def alterar_secao(pilar: Pilar, pavimento_id: str, b: float | None = None, h: float | None = None,
                  escopo: str = "atual", perfil: str | None = None) -> list[str]:
    """Muda a seção do pilar na planta dada (`perfil`: o de aço, "" volta ao concreto com o b × h que está). Com escopo "todas", muda também as outras plantas
    que tinham a mesma seção da planta dada (como no TQS). Devolve as plantas alteradas."""
    if escopo not in ESCOPOS_SECAO:
        raise ValueError(f"escopo desconhecido: {escopo}")
    atual = pilar.lance(pavimento_id)
    if atual is None and pilar.nasce_pavimento_id == pavimento_id and pilar.lances:
        atual = pilar.lances[0]               # D-590: na planta em que nasce, o lance que sobe dela
    if atual is None:
        raise KeyError(f"{pilar.nome} não passa pela planta {pavimento_id}")
    alvos = [atual] if escopo == "atual" else [lc for lc in pilar.lances
                                               if (lc.b, lc.h, lc.poligono, lc.abas, lc.perfil)
                                               == (atual.b, atual.h, atual.poligono, atual.abas, atual.perfil)]
    for lc in alvos:
        if perfil is not None:                 # MET.20b
            lc.perfil = perfil
            if perfil:
                lc.poligono = lc.abas = lc.faixas_torcao = None
                sincronizar_perfil(lc)
        if lc.perfil:
            continue
        if lc.abas is not None and pilar.forma in FORMAS_COM_ABAS:
            # K.2e3: no L e no U, b e h são os comprimentos das abas (o do x e o do y)
            abas = list(lc.abas)
            if b is not None:
                abas[0] = (b, abas[0][1])
            if h is not None:
                abas[1:] = [(h, e) for _c, e in abas[1:]]
            definir_abas(pilar, lc, abas)
            continue
        if b is not None:
            lc.b = b
        if h is not None:
            lc.h = h
        if b is not None or h is not None:     # D-42: b × h digitados voltam a seção a retangular
            lc.poligono = None
    if pilar.forma == "Poligonal" and not any(lc.poligono for lc in pilar.lances):
        pilar.forma = FORMAS_PILAR[0]
    return [lc.pavimento_id for lc in alvos]


def _chave_da_peca(chave: str, ids: dict[str, str], pavimentos: dict[str, str]) -> str:
    """A chave «id» ou «id@pavimento#n» do organizador com os ids novos."""
    ident, arroba, resto = chave.partition("@")
    pav, cerquilha, n = resto.partition("#")
    return ids.get(ident, ident) + arroba + pavimentos.get(pav, pav) + cerquilha + n


def religar_elementos(edificio, mapa_pavimentos: dict[str, str]) -> None:
    """Depois de copiar um edifício com ids de pavimento novos: ids novos para todos os elementos e
    as referências (plantas dos pilares, apoios das vigas, vigas do contorno, laje da abertura)
    trocadas pelos mapas antigo → novo. Referência a ID que não existe fica vazia (a validação acusa)."""
    mapa: dict[str, str] = {}
    for pilar in edificio.pilares:
        antigo, pilar.id = pilar.id, _novo_id()
        mapa[antigo] = pilar.id
        pilar.nasce_pavimento_id = mapa_pavimentos.get(pilar.nasce_pavimento_id, "")
        pilar.morre_pavimento_id = mapa_pavimentos.get(pilar.morre_pavimento_id, "")
        for lc in pilar.lances:
            lc.pavimento_id = mapa_pavimentos.get(lc.pavimento_id, "")
    for eixo in edificio.eixos:                      # J.3i
        eixo.id = _novo_id()
        eixo.ocultos = [mapa_pavimentos[p] for p in getattr(eixo, "ocultos", ()) if p in mapa_pavimentos]
    familias = {}
    for f in getattr(edificio, "familias_consolo", ()):  # P.12e1c
        antigo, f.id = f.id, _novo_id()
        familias[antigo] = f.id
    barras = {}
    for b in getattr(edificio, "barras_metalicas", ()):  # MET.20c
        antigo, b.id = b.id, _novo_id()
        mapa[antigo] = barras[antigo] = b.id             # a fundação sob a barra «Pilar» aponta para ela (D-3430)
    for x in (*getattr(edificio, "nos_metalicos", ()), *getattr(edificio, "cargas_de_plano", ())):     # MET.20g e MET.35
        x.id = _novo_id()
    for x in getattr(edificio, "vistas_trabalho", ()):
        x.id = _novo_id()
    novo_do_grupo = {}
    for g in getattr(edificio, "grupos_3d", ()):
        antigo, g.id = g.id, _novo_id()
        novo_do_grupo[antigo] = g.id
    from estructo.modelo.conjuntos_metalicos import trocar_id
    for c in getattr(edificio, "conjuntos_metalicos", ()):              # MET.20d
        antigo, c.id = c.id, _novo_id()
        mapa[antigo] = c.id
    grupos = {}
    for g in getattr(edificio, "grupos_titulos", ()):   # G.18: o grupo novo e as instâncias apontando para ele
        antigo, g.id = g.id, _novo_id()
        grupos[antigo] = g.id
        g.apagados = [mapa_pavimentos[p] for p in g.apagados if p in mapa_pavimentos]
    for pav in edificio.pavimentos:
        for d in pav.desenhos:
            if getattr(d, "grupo_titulo", ""):
                d.grupo_titulo = grupos.get(d.grupo_titulo, "")
    for c in getattr(edificio, "cotagens", ()):        # G.17c: o registro da cotagem vai com a planta nova
        c.id = _novo_id()
        c.pavimento_id = mapa_pavimentos.get(c.pavimento_id, "")
    for pav in edificio.pavimentos:
        for elemento in (*pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos, *pav.desenhos,
                         *getattr(pav, "furos_viga", ()), *getattr(pav, "volumetria", ()), *getattr(pav, "escadas", ()),
                         *getattr(pav, "blocos", ()), *getattr(pav, "sapatas", ()), *getattr(pav, "tubuloes", ()),
                         *getattr(pav, "vigas_alavanca", ()), *getattr(pav, "muros", ()),   # muros: 21/11/2026
                         *getattr(pav, "cortinas", ()), *getattr(pav, "sondagens", ()),
                         *getattr(pav, "consolos", ())):
            antigo, elemento.id = elemento.id, _novo_id()
            mapa[antigo] = elemento.id
    pecas = {**mapa, **barras}                                            # MET.25
    for c in (*getattr(edificio, "chapas_metalicas", ()), *getattr(edificio, "parafusos_metalicos", ())):
        antigo, c.id = c.id, _novo_id()
        pecas[antigo] = c.id
    for g in getattr(edificio, "grupos_3d", ()):                          # MET.22g
        g.chaves = [_chave_da_peca(c, pecas, mapa_pavimentos) for c in g.chaves]
        g.pavimentos = [mapa_pavimentos.get(p, p) for p in g.pavimentos]
    for v in getattr(edificio, "vistas_desenho", ()):
        v.id, v.grupo_id = _novo_id(), novo_do_grupo.get(v.grupo_id, "")
        v.elementos = [pecas.get(i, i) for i in v.elementos]
    for p in getattr(edificio, "parafusos_metalicos", ()):                # AS.7c
        p.trocar_ids(pecas)
    for s in getattr(edificio, "soldas_metalicas", ()):
        antigo, s.id = s.id, _novo_id()
        pecas[antigo] = s.id
        s.principal = pecas.get(s.principal, s.principal)
        s.secundarias = [pecas.get(i, i) for i in s.secundarias]
        s.manda = pecas.get(s.manda, s.manda)
    from estructo.modelo.conjuntos_metalicos import trocar_ids as trocar_na_macro
    for c in getattr(edificio, "conjuntos_metalicos", ()):
        c.base = [i for i in c.base if i in pecas]
        trocar_na_macro(c, pecas)
        c.copias = [[pecas[i] for i in g if i in pecas] for g in c.copias]
    from estructo.modelo.ligacoes_modelo import trocar_ids               # MET.28
    for x in getattr(edificio, "ligacoes_metalicas", ()):
        antigo, x.id = x.id, _novo_id()
        pecas[antigo] = x.id
    for x in getattr(edificio, "ligacoes_metalicas", ()):                # a mestre pode vir depois da escrava
        trocar_ids(x, pecas)
    from estructo.modelo.ligacoes_projeto import trocar_ids as trocar_lugares           # MET.29
    for x in getattr(edificio, "ligacoes_projeto", ()):
        x.id = _novo_id()
        trocar_lugares(x, pecas)
    for x in getattr(edificio, "casos_ignorados", ()):                   # AS.1
        x.id, x.pecas = _novo_id(), [pecas.get(i, i) for i in x.pecas]
    from estructo.modelo.marcas_fixas import trocar_ids as trocar_pecas                  # AS.2
    for x in getattr(edificio, "numeracao_metalica", ()):
        x.id = _novo_id()
        trocar_pecas(x, pecas)
    from estructo.modelo.lotes_aco import trocar_ids as trocar_nos_lotes                 # AS.8
    for x in getattr(edificio, "organizacao_metalica", ()):
        x.id = _novo_id()
        trocar_nos_lotes(x, pecas)
    novos = {**mapa, **barras}
    for d in getattr(edificio, "detalhamentos_metalicos", ()):          # MET.22d
        d.id = _novo_id()
        d.assinaturas = {novos[i]: a for i, a in d.assinaturas.items() if i in novos}
        d.peso_do_usuario = [novos[i] for i in d.peso_do_usuario if i in novos]
        if d.peso_das_chapas:
            d.peso_das_chapas = {novos[i]: a for i, a in d.peso_das_chapas.items() if i in novos}
        for lugar in (x for p in d.pecas for x in p.lugares):
            lugar.elemento_id, *lugar.outros = [novos[i] for i in lugar.elementos if i in novos] or [""]
            lugar.outros = tuple(lugar.outros)
    def _chave(chave: str) -> str:
        pav_id, _, n = chave.partition("#")
        return f"{mapa_pavimentos.get(pav_id, '')}#{n}"
    for elemento in (*edificio.pilares, *(x for pv in edificio.pavimentos
                                          for x in (*pv.vigas, *pv.lajes, *pv.aberturas, *pv.bordos,
                                                    *getattr(pv, "escadas", ()), *getattr(pv, "blocos", ()),
                                                    *getattr(pv, "sapatas", ()), *getattr(pv, "tubuloes", ()),
                                                    *getattr(pv, "vigas_alavanca", ())))):
        if isinstance(elemento.excecoes, dict):      # H.3: a chave leva o id da planta
            elemento.excecoes = {_chave(k): v for k, v in elemento.excecoes.items()}
    for pav in edificio.pavimentos:
        for viga in pav.vigas:
            viga.apoios = [mapa.get(i, "") for i in viga.apoios]
        for laje in pav.lajes:
            laje.vigas_contorno = [mapa.get(i, "") for i in laje.vigas_contorno]
            ajustes_da_copia(laje, mapa)
        for abertura in pav.aberturas:
            abertura.laje_id = mapa.get(abertura.laje_id, "")
        for furo in getattr(pav, "furos_viga", ()):  # J.3b
            furo.viga_id = mapa.get(furo.viga_id, "")
        for consolo in getattr(pav, "consolos", ()):  # P.12e1c
            consolo.hospedeiro_id = mapa.get(consolo.hospedeiro_id, "")
            consolo.familia_id = familias.get(consolo.familia_id, "")
        for bloco in getattr(pav, "blocos", ()):     # Q.2b
            bloco.pilares = [trocar_id(i, mapa) for i in bloco.pilares]
        for sapata in getattr(pav, "sapatas", ()):   # P.6i1
            sapata.pilares = [trocar_id(i, mapa) for i in sapata.pilares]
        for tubulao in getattr(pav, "tubuloes", ()):
            tubulao.pilares = [trocar_id(i, mapa) for i in tubulao.pilares]
        for va in getattr(pav, "vigas_alavanca", ()):
            va.sapata_divisa, va.equilibrio = mapa.get(va.sapata_divisa, ""), mapa.get(va.equilibrio, "")


# --- leitura de arquivo ------------------------------------------------------------------------
def converter_lances_antigos(pavimentos: list, pilares: list) -> list:
    """Pilares gravados antes de 27/11/2026 (D-590): o lance ficava na planta de BAIXO (do nível dela ao de cima) e o
    `morre` era a planta do último lance. Agora o lance fica na planta de CIMA (onde chega) e o `morre` é o nível em
    que o pilar chega. Converte os dicionários: `morre` sobe uma planta, cada planta com lance recebe a seção do lance
    que chegava a ela, e as exceções do pavimento tipo (`<planta>#<n>`) passam para a ocorrência de cima. O último
    lance de um pilar que morria na planta mais alta não tem onde ficar e sai (a validação acusa se não sobrar
    lance). Dicionário com dado inválido passa como está (a validação acusa)."""
    def rep(p):
        r = p.get("repeticoes", 1)
        return r if isinstance(r, int) and not isinstance(r, bool) and r >= 1 else 1
    validos = [p for p in pavimentos if isinstance(p, dict) and isinstance(p.get("id"), str)
               and isinstance(p.get("cota"), (int, float)) and not isinstance(p.get("cota"), bool)]
    ordem = [p["id"] for p in sorted(validos, key=lambda p: p["cota"])]
    reps = {p["id"]: rep(p) for p in validos}
    ocorrencias = [(pid, k) for pid in ordem for k in range(1, reps[pid] + 1)]

    def de_cima(pid):
        k = ordem.index(pid) + 1
        return ordem[k] if k < len(ordem) else ""

    saida = []
    for d in pilares:
        if not isinstance(d, dict) or d.get("nasce_pavimento_id") not in ordem or d.get("morre_pavimento_id") not in ordem:
            saida.append(d)
            continue
        d = dict(d)
        nasce, morre_antigo = d["nasce_pavimento_id"], d["morre_pavimento_id"]
        morre = de_cima(morre_antigo) or morre_antigo
        d["morre_pavimento_id"] = morre
        antigos = {lc.get("pavimento_id"): lc for lc in d.get("lances", []) if isinstance(lc, dict)}
        i, j = ordem.index(nasce), ordem.index(morre)
        novas = ordem[i if reps[nasce] > 1 else i + 1:j + 1] if i <= j else []
        lances = []
        for pid in novas:
            k = ordem.index(pid)
            origem = antigos.get(ordem[k - 1]) if k > 0 and ordem[k - 1] in antigos and pid != nasce else antigos.get(pid)
            origem = origem or (next(iter(antigos.values())) if antigos else None)
            if origem is not None:
                lances.append({**origem, "pavimento_id": pid})
        d["lances"] = lances
        excecoes = d.get("excecoes")
        if isinstance(excecoes, dict):
            novas_exc = {}
            for chave, valor in excecoes.items():
                pid, sep, n = chave.partition("#") if isinstance(chave, str) else ("", "", "")
                if sep and n.isdigit() and (pid, int(n)) in ocorrencias:
                    m = ocorrencias.index((pid, int(n))) + 1
                    if m < len(ocorrencias):
                        novas_exc[f"{ocorrencias[m][0]}#{ocorrencias[m][1]}"] = valor
                    continue
                novas_exc[chave] = valor
            d["excecoes"] = novas_exc
        # o que o editor de armaduras guarda por lance ("<planta>" ou "<planta>#<n>") passa para a chave nova
        contagem = {pid: (reps[pid] - 1 if pid == nasce else reps[pid]) for pid in novas}
        for campo in ("alojamentos", "grampos_editor", "secao_editor"):
            valor = d.get(campo)
            if not isinstance(valor, dict):
                continue
            remapeado = {}
            for chave, conteudo in valor.items():
                pid, sep, n = chave.partition("#") if isinstance(chave, str) else ("", "", "")
                k = int(n) if sep and n.isdigit() else 1 if not sep else 0
                if (pid, k) in ocorrencias and ocorrencias.index((pid, k)) + 1 < len(ocorrencias):
                    pid2, k2 = ocorrencias[ocorrencias.index((pid, k)) + 1]
                    remapeado[pid2 if contagem.get(pid2, 1) == 1 else f"{pid2}#{k2}"] = conteudo
            d[campo] = remapeado
        saida.append(d)
    return saida


def converter_pilar_antigo(edificio, pilar: Pilar) -> Pilar:
    """O mesmo que `converter_lances_antigos`, no objeto (pilar montado na convenção anterior a 27/11/2026, D-590):
    altera o pilar no lugar e o devolve. Serve aos modelos montados em código antes da mudança."""
    import copy
    pavs = [{"id": p.id, "cota": p.cota, "repeticoes": p.repeticoes} for p in edificio.pavimentos]
    d = {"nasce_pavimento_id": pilar.nasce_pavimento_id, "morre_pavimento_id": pilar.morre_pavimento_id,
         "lances": [{"pavimento_id": lc.pavimento_id, "_objeto": lc} for lc in pilar.lances],
         "excecoes": dict(pilar.excecoes)}
    for campo in ("alojamentos", "grampos_editor", "secao_editor"):
        if isinstance(getattr(pilar, campo, None), dict):
            d[campo] = dict(getattr(pilar, campo))
    (n,) = converter_lances_antigos(pavs, [d])
    pilar.morre_pavimento_id = n["morre_pavimento_id"]
    lances = []
    for lc in n["lances"]:
        novo = copy.deepcopy(lc["_objeto"])
        novo.pavimento_id = lc["pavimento_id"]
        lances.append(novo)
    pilar.lances = lances
    pilar.excecoes = n["excecoes"]
    for campo in ("alojamentos", "grampos_editor", "secao_editor"):
        if campo in n:
            setattr(pilar, campo, n[campo])
    return pilar


def construir_pilar(dados: dict[str, Any], construir) -> Pilar:
    """`construir(classe, dados, caminho)` é o construtor estrito do formato (campos conhecidos)."""
    bruto = dict(dados)
    bruto["lances"] = [construir(LancePilar, lc, f"lances[{k}]") for k, lc in enumerate(bruto.get("lances", []))]
    if bruto.get("nasce_em") in APOIOS_PILAR_ANTIGOS:          # D-276: arquivo de antes dos nomes novos
        bruto["nasce_em"] = APOIOS_PILAR_ANTIGOS[bruto["nasce_em"]]
    for campo in ("deslocamento_titulo", "deslocamento_dimensao", "deslocamento_titulo_nascimento"):
        if isinstance(bruto.get(campo), list) and len(bruto[campo]) == 2:
            bruto[campo] = tuple(bruto[campo])
    if isinstance(bruto.get("estiramento"), list) and len(bruto["estiramento"]) == 3:     # D-576
        bruto["estiramento"] = tuple(bruto["estiramento"])
    from estructo.modelo.cargas_3d import com_cargas
    return construir(Pilar, com_cargas(bruto, construir), "pilar")


def _pontos_do_arquivo(valor: Any) -> Any:
    """Pares do JSON (listas) viram tuplas; o que não for lista de pares fica para a validação."""
    try:
        return pg.normalizar(valor)
    except (TypeError, ValueError, IndexError):
        return valor


def _geometria_do_arquivo(bruto: dict[str, Any]) -> dict[str, Any]:
    """Pares do JSON viram tuplas em `pontos`, `contorno` e `furos`, no elemento e nas exceções (H.3)."""
    if not isinstance(bruto, dict):
        return bruto
    bruto = dict(bruto)
    for campo in ("pontos", "contorno"):
        if campo in bruto:
            bruto[campo] = _pontos_do_arquivo(bruto[campo])
    if isinstance(bruto.get("furos"), list):
        bruto["furos"] = [_pontos_do_arquivo(f) for f in bruto["furos"]]
    for campo in ("deslocamento_titulo", "deslocamento_dimensao"):
        if isinstance(bruto.get(campo), list) and len(bruto[campo]) == 2:
            bruto[campo] = tuple(bruto[campo])
    if isinstance(bruto.get("excecoes"), dict):
        bruto["excecoes"] = {k: _geometria_do_arquivo(v) for k, v in bruto["excecoes"].items()}
    return bruto


def _cargas_do_arquivo(bruto: Any, construir) -> Any:
    if isinstance(bruto, dict) and isinstance(bruto.get("cargas"), list):
        bruto["cargas"] = [construir(CargaAplicada, _carga_do_arquivo(c), f"cargas[{i}]") if isinstance(c, dict)
                           else c for i, c in enumerate(bruto["cargas"])]
    return bruto


def _carga_do_arquivo(c: dict) -> dict:
    """JSON → campos da `CargaAplicada`: o trecho (D-467) em tupla e a região (D-468) em lista de tuplas."""
    c = dict(c)
    if isinstance(c.get("trecho"), list):
        c["trecho"] = tuple(c["trecho"])
    if isinstance(c.get("regiao"), list):
        c["regiao"] = [tuple(q) if isinstance(q, list) else q for q in c["regiao"]]
    return c


def _cargas_lineares_do_arquivo(bruto: Any, construir) -> Any:
    """K.4d: `cargas_lineares` do JSON viram `CargaLinearLaje`, com os pontos em tuplas (no elemento e nas exceções)."""
    if not isinstance(bruto, dict):
        return bruto
    if isinstance(bruto.get("cargas_lineares"), list):
        lista = []
        for i, c in enumerate(bruto["cargas_lineares"]):
            if isinstance(c, dict):
                c = dict(c)
                if "pontos" in c:
                    c["pontos"] = _pontos_do_arquivo(c["pontos"])
                c = construir(CargaLinearLaje, c, f"cargas_lineares[{i}]")
            lista.append(c)
        bruto["cargas_lineares"] = lista
    if isinstance(bruto.get("excecoes"), dict):
        bruto["excecoes"] = {k: _cargas_lineares_do_arquivo(dict(v), construir) if isinstance(v, dict) else v
                             for k, v in bruto["excecoes"].items()}
    return bruto


def _estacas_do_arquivo(bruto: Any, construir) -> Any:
    if isinstance(bruto, dict) and isinstance(bruto.get("estacas"), list):
        bruto["estacas"] = [construir(EstacaRadier, e, f"estacas[{i}]") if isinstance(e, dict) else e for i, e in enumerate(bruto["estacas"])]
    return bruto


def construir_carga_pontual(dados: dict[str, Any], construir) -> CargaPontual:
    """D-461: os pontos do JSON viram tuplas; o resto é estrito como os outros elementos."""
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _pontos_do_arquivo(bruto["pontos"])
    return construir(CargaPontual, bruto, "carga_pontual")


def validar_carga_pontual(c: Any, base: str) -> list:
    """D-461/D-462: um ponto finito; parcelas com 5 números finitos; origem dicionário. FZ negativa (para cima) e
    carga toda nula são avisos. Se o ponto cai sobre pilar, viga ou laje é do processamento (aviso na Central, não
    erro: mover a laje não pode ser recusado por causa de uma carga)."""
    from estructo.modelo import AVISO, ERRO, Problema
    if not isinstance(c, CargaPontual):
        return [Problema(ERRO, base, "Carga pontual inválida.")]
    nome = c.nome or "carga pontual"
    p: list = []
    if not (isinstance(c.pontos, list) and len(c.pontos) == 1 and _pontos_validos(c.pontos)):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a carga pontual precisa de um ponto só, com coordenadas "
                                                  "válidas."))
    boas = True
    for campo in ("permanente", "variavel"):
        v = getattr(c, campo)
        if not (isinstance(v, (list, tuple)) and len(v) == len(COMPONENTES_PONTUAL) and all(_finito(x) for x in v)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: componentes da carga inválidas (FX, FY, FZ, MX, MY)."))
            boas = False
    if boas:
        if all(x == 0 for x in (*c.permanente, *c.variavel)):
            p.append(Problema(AVISO, f"{base}.permanente", f"{nome}: carga pontual nula."))
        elif c.permanente[2] < 0 or c.variavel[2] < 0:
            p.append(Problema(AVISO, f"{base}.permanente", f"{nome}: FZ negativa (para cima)."))
    if c.origem is not None and not isinstance(c.origem, dict):
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem da carga inválida."))
    return p


def construir_carga_cobertura(dados: dict[str, Any], construir) -> CargaCobertura:
    """D-464: os pontos do JSON viram tuplas."""
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _pontos_do_arquivo(bruto["pontos"])
    return construir(CargaCobertura, bruto, "carga_cobertura")


def validar_carga_cobertura(c: Any, base: str) -> list:
    """D-464: 4 vértices válidos com área; parcelas finitas; composição conhecida (ou vazia). Carga nula ou negativa
    é aviso."""
    from estructo.cargas.cobertura import TELHADOS_POR_CODIGO
    from estructo.modelo import AVISO, ERRO, Problema
    if not isinstance(c, CargaCobertura):
        return [Problema(ERRO, base, "Carga de cobertura inválida.")]
    nome = c.nome or "cobertura"
    p: list = []
    if not (isinstance(c.pontos, list) and len(c.pontos) == 4 and _pontos_validos(c.pontos) and c.area > 1e-9):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a cobertura precisa de um retângulo com área (4 vértices)."))
    if not (_finito(c.permanente) and _finito(c.variavel)):
        p.append(Problema(ERRO, f"{base}.permanente", f"{nome}: valor da carga de cobertura inválido."))
    elif c.permanente == 0 and c.variavel == 0:
        p.append(Problema(AVISO, f"{base}.permanente", f"{nome}: carga de cobertura nula."))
    elif c.permanente < 0 or c.variavel < 0:
        p.append(Problema(AVISO, f"{base}.permanente", f"{nome}: carga de cobertura negativa (para cima)."))
    if c.composicao and c.composicao not in TELHADOS_POR_CODIGO:
        p.append(Problema(ERRO, f"{base}.composicao", f"{nome}: composição de telhado desconhecida ({c.composicao})."))
    if c.origem is not None and not isinstance(c.origem, dict):
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem da carga inválida."))
    return p


def validar_impacto_pilar(c: Any, base: str, pilares_ids) -> list:
    """D-465: pilar que existe, proteção da Tabela 14, distância finita ≥ 0, ângulo finito."""
    from estructo.modelo import ERRO, Problema
    if not isinstance(c, ImpactoPilar):
        return [Problema(ERRO, base, "Impacto em pilar inválido.")]
    p: list = []
    if c.pilar_id not in pilares_ids:
        p.append(Problema(ERRO, f"{base}.pilar_id", "Impacto em pilar: o pilar não existe."))
    if c.protecao not in PROTECOES_IMPACTO:
        p.append(Problema(ERRO, f"{base}.protecao", f"Impacto em pilar: proteção desconhecida ({c.protecao})."))
    if not (_finito(c.distancia) and c.distancia >= 0):
        p.append(Problema(ERRO, f"{base}.distancia", "Impacto em pilar: distância à via inválida."))
    if not _finito(c.angulo):
        p.append(Problema(ERRO, f"{base}.angulo", "Impacto em pilar: direção do tráfego inválida."))
    return p


def construir_viga(dados: dict[str, Any], construir) -> Viga:
    from estructo.modelo.cargas_3d import com_cargas
    return construir(Viga, com_cargas(_cargas_do_arquivo(_geometria_do_arquivo(dados), construir), construir), "viga")


def construir_laje(dados: dict[str, Any], construir) -> Laje:
    bruto = _geometria_do_arquivo(dados)
    for campo in ("ponto_titulo", "deslocamento_titulo", "deslocamento_dimensao"):
        if isinstance(bruto, dict) and isinstance(bruto.get(campo), list) and len(bruto[campo]) == 2:
            bruto[campo] = tuple(bruto[campo])
    if isinstance(bruto, dict) and isinstance(bruto.get("marcas_nivel"), list):
        bruto["marcas_nivel"] = _pontos_do_arquivo(bruto["marcas_nivel"])
    if isinstance(bruto, dict) and isinstance(bruto.get("nervura"), dict):        # K.3d8a
        bruto["nervura"] = nervura_do_dicionario(bruto["nervura"], construir)
    if isinstance(bruto, dict) and (bruto.get("nivel_inicio") or bruto.get("nivel_fim")):       # VI.10e7
        from estructo.modelo.niveis import nivel_do_dicionario
        for campo in ("nivel_inicio", "nivel_fim"):
            bruto[campo] = nivel_do_dicionario(bruto.get(campo), construir, campo)
    bruto = _estacas_do_arquivo(_cargas_lineares_do_arquivo(_cargas_do_arquivo(bruto, construir), construir), construir)
    return construir(Laje, bruto, "laje")


def construir_furo_viga(dados: dict[str, Any], construir) -> FuroViga:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and isinstance(bruto.get("deslocamento_titulo"), list) and len(bruto["deslocamento_titulo"]) == 2:
        bruto["deslocamento_titulo"] = tuple(bruto["deslocamento_titulo"])
    if isinstance(bruto, dict) and isinstance(bruto.get("deslocamento_texto"), list) and len(bruto["deslocamento_texto"]) == 2:
        bruto["deslocamento_texto"] = tuple(bruto["deslocamento_texto"])
    return construir(FuroViga, bruto, "furo_viga")


def construir_abertura(dados: dict[str, Any], construir) -> Abertura:
    return construir(Abertura, _geometria_do_arquivo(dados), "abertura")


def construir_escada(dados: dict[str, Any], construir) -> Escada:
    """K.10: os níveis viram `NivelVinculado` e os apoios `ApoioEscada` (construtor estrito); arquivo anterior sem os
    campos abre como antes (sem vínculo e sem apoios)."""
    from estructo.modelo.niveis import nivel_do_dicionario
    bruto = _cargas_do_arquivo(_geometria_do_arquivo(dados), construir)
    if isinstance(bruto, dict):
        for campo in ("nivel_inicio", "nivel_fim"):
            if isinstance(bruto.get(campo), dict):
                bruto[campo] = nivel_do_dicionario(bruto[campo], construir, campo)
        if isinstance(bruto.get("apoios"), list):
            bruto["apoios"] = [construir(ApoioEscada, x, f"apoios[{i}]") if isinstance(x, dict) else x
                               for i, x in enumerate(bruto["apoios"])]
    return construir(Escada, bruto, "escada")


def apoio_do_dicionario(dados: Any) -> Any:
    """K.10b: dicionário (parâmetro do MCP) vira `ApoioEscada`; com campo desconhecido fica como está (a validação
    acusa)."""
    from dataclasses import fields as campos
    if isinstance(dados, dict) and set(dados) <= {f.name for f in campos(ApoioEscada)}:
        return ApoioEscada(**dados)
    return dados


def construir_bloco(dados: dict[str, Any], construir) -> BlocoEstacas:
    """Q.2b: as estacas do JSON viram `contrato.Estaca` (construtor estrito) e os pares viram tuplas."""
    from estructo.fundacoes.blocos.contrato import Estaca
    bruto = _geometria_do_arquivo(dados)
    if isinstance(bruto, dict):
        if isinstance(bruto.get("origem"), list) and len(bruto["origem"]) == 2:
            bruto["origem"] = tuple(bruto["origem"])
        if isinstance(bruto.get("estacas"), list):
            bruto["estacas"] = [construir(Estaca, x, f"estacas[{i}]") if isinstance(x, dict) else x
                                for i, x in enumerate(bruto["estacas"])]
    return construir(BlocoEstacas, bruto, "bloco")


def construir_sapata(dados: dict[str, Any], construir) -> Sapata:
    """P.6i1: os pares do JSON viram tuplas (origem e contorno)."""
    bruto = _geometria_do_arquivo(dados)
    if isinstance(bruto, dict) and isinstance(bruto.get("origem"), list) and len(bruto["origem"]) == 2:
        bruto["origem"] = tuple(bruto["origem"])
    excecoes = bruto.get("excecoes") if isinstance(bruto, dict) else None
    if isinstance(excecoes, dict):
        bruto["excecoes"] = {k: _vigas_de_rigidez_do_arquivo(dict(v), construir) if isinstance(v, dict) else v for k, v in excecoes.items()}
    return construir(Sapata, _vigas_de_rigidez_do_arquivo(bruto, construir), "sapata")


def _vigas_de_rigidez_do_arquivo(bruto: Any, construir) -> Any:
    if isinstance(bruto, dict) and isinstance(bruto.get("vigas_rigidez"), list):
        bruto["vigas_rigidez"] = [construir(VigaRigidez, v, f"vigas_rigidez[{i}]") if isinstance(v, dict) else v
                                  for i, v in enumerate(bruto["vigas_rigidez"])]
    return bruto


def construir_tubulao(dados: dict[str, Any], construir) -> Tubulao:
    bruto = _geometria_do_arquivo(dados)
    if isinstance(bruto, dict) and isinstance(bruto.get("origem"), list) and len(bruto["origem"]) == 2:
        bruto["origem"] = tuple(bruto["origem"])
    return construir(Tubulao, bruto, "tubulao")


def construir_viga_alavanca(dados: dict[str, Any], construir) -> VigaAlavanca:
    return construir(VigaAlavanca, dados, "viga alavanca")


def construir_bordo(dados: dict[str, Any], construir) -> FechamentoBordo:
    return construir(FechamentoBordo, _geometria_do_arquivo(dados), "bordo")


def construir_desenho(dados: dict[str, Any], construir) -> DesenhoPlanta:
    return construir(DesenhoPlanta, _geometria_do_arquivo(dados), "desenho")


def validar_desenho(d: DesenhoPlanta, base: str) -> list:
    """J.3h: tipo conhecido, número de pontos do tipo, números finitos, cor #RRGGBB e opacidade de 0 a 1."""
    from estructo.modelo import ERRO, Problema
    rotulo = d.nome or d.tipo
    if d.tipo not in TIPOS_DESENHO:
        return [Problema(ERRO, f"{base}.tipo", f"{rotulo}: tipo de desenho desconhecido ({d.tipo}).")]
    p = []
    if (not isinstance(d.pontos, list) or len(d.pontos) not in pontos_aceitos(d)
            or not all(isinstance(q, tuple) and len(q) == 2 and all(_finito(c) for c in q) for q in d.pontos)):
        p.append(Problema(ERRO, f"{base}.pontos", f"{rotulo}: pontos inválidos."))
    elif d.tipo == "Inclinação" and math.dist(*d.pontos) <= 1e-9:
        p.append(Problema(ERRO, f"{base}.pontos", f"{rotulo}: a seta precisa de dois pontos diferentes."))
    elif d.tipo in ("Nuvem", "Chamada", "Tag") and math.dist(d.pontos[0], d.pontos[-1]) <= 1e-9:
        p.append(Problema(ERRO, f"{base}.pontos", f"{rotulo}: os dois pontos precisam ser diferentes."))
    elif d.tipo == "Hachura" and abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(
            d.pontos, d.pontos[1:] + d.pontos[:1]))) <= 1e-12:
        p.append(Problema(ERRO, f"{base}.pontos", f"{rotulo}: a hachura precisa de área (polígono sem tamanho)."))
    if d.tipo == "Hachura" and d.padrao_hachura not in PADROES_HACHURA:
        p.append(Problema(ERRO, f"{base}.padrao_hachura", f"{rotulo}: padrão de hachura desconhecido."))
    if d.tipo == "Hachura" and getattr(d, "borda_hachura", "Contínua") not in ESTILOS_BORDA:
        p.append(Problema(ERRO, f"{base}.borda_hachura", f"{rotulo}: estilo de borda desconhecido."))
    if d.tipo == "Hachura" and not _positivo(getattr(d, "escala_hachura", 1.0)):
        p.append(Problema(ERRO, f"{base}.escala_hachura", f"{rotulo}: a escala da hachura precisa ser positiva."))
    if not isinstance(d.texto, str):
        p.append(Problema(ERRO, f"{base}.texto", f"{rotulo}: texto inválido."))
    for campo in ("altura_texto", "largura"):
        if not _positivo(getattr(d, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{rotulo}: {campo} deve ser positivo."))
    for campo in ("inclinacao", "angulo"):
        if not _finito(getattr(d, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{rotulo}: {campo} deve ser número."))
    # a TAG do ferro (23/11/2026) é uma Chamada de estilo «ferro» (linhas do texto centradas)
    if d.estilo not in ESTILOS_NIVEL and not (d.tipo == "Chamada" and d.estilo in (ESTILO_CHAMADA_FERRO,
                                                                                 ESTILO_CHAMADA_TAG)):
        p.append(Problema(ERRO, f"{base}.estilo", f"{rotulo}: estilo desconhecido ({d.estilo})."))
    if not (_finito(getattr(d, "tamanho_seta", 0.0)) and 0.0 <= d.tamanho_seta <= 20.0):
        p.append(Problema(ERRO, f"{base}.tamanho_seta", f"{rotulo}: tamanho da seta fora de 0 a 20 mm."))
    if getattr(d, "alinhamento", "") not in ALINHAMENTOS_CHAMADA:
        p.append(Problema(ERRO, f"{base}.alinhamento", f"{rotulo}: alinhamento desconhecido ({d.alinhamento})."))
    lig = str(getattr(d, "ligacao", "") or "")
    modo, _, k = lig.partition(":")
    if lig and not (modo in ("linha", "sob") and k.isdigit() and int(k) >= 1):
        p.append(Problema(ERRO, f"{base}.ligacao", f"{rotulo}: ligação do texto desconhecida ({lig})."))
    if not (isinstance(d.cor_fundo, str) and len(d.cor_fundo) == 7 and d.cor_fundo[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in d.cor_fundo[1:])):
        p.append(Problema(ERRO, f"{base}.cor_fundo", f"{rotulo}: cor do fundo deve ser #RRGGBB."))
    if not (_finito(d.opacidade) and 0.0 <= d.opacidade <= 1.0):
        p.append(Problema(ERRO, f"{base}.opacidade", f"{rotulo}: opacidade deve ficar entre 0 e 1."))
    if not (_finito(d.margem) and d.margem >= 0.0):
        p.append(Problema(ERRO, f"{base}.margem", f"{rotulo}: margem não pode ser negativa."))
    if not _positivo(d.espessura_borda):
        p.append(Problema(ERRO, f"{base}.espessura_borda", f"{rotulo}: espessura da borda deve ser positiva."))
    for campo, opcoes in (("fonte", FONTES_DESENHO), ("borda", ESTILOS_BORDA), ("terminacao", TERMINACOES_CHAMADA),
                          ("forma_tag", FORMAS_TAG)):
        if getattr(d, campo) not in opcoes:
            p.append(Problema(ERRO, f"{base}.{campo}", f"{rotulo}: {campo} desconhecido ({getattr(d, campo)})."))
    for campo in ("negrito", "italico"):
        if not isinstance(getattr(d, campo), bool):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{rotulo}: {campo} deve ser sim ou não."))
    if d.orientacao not in ("", "horizontal", "vertical"):
        p.append(Problema(ERRO, f"{base}.orientacao", f"{rotulo}: orientação desconhecida ({d.orientacao})."))
    if not (isinstance(d.cor, str) and (d.cor == "" or (len(d.cor) == 7 and d.cor[0] == "#"
                                                        and all(c in "0123456789abcdefABCDEF" for c in d.cor[1:])))):
        p.append(Problema(ERRO, f"{base}.cor", f"{rotulo}: cor deve ser #RRGGBB ou vazia (cor da layer)."))
    if not isinstance(d.estilo_anotacao, str):
        p.append(Problema(ERRO, f"{base}.estilo_anotacao", f"{rotulo}: estilo de anotação inválido."))
    if not (isinstance(d.ancoras, list) and all(isinstance(a, str) for a in d.ancoras)
            and len(d.ancoras) <= len(d.pontos if isinstance(d.pontos, list) else [])):
        p.append(Problema(ERRO, f"{base}.ancoras", f"{rotulo}: âncoras inválidas."))
    if d.tipo == "Detalhe":                              # J.20: o conteúdo é um detalhe típico válido
        from estructo.desenho import detalhes_tipicos as dt
        try:
            dt.de_dict(d.conteudo, "conteudo")
        except (dt.ArquivoInvalido, TypeError) as erro:
            p.append(Problema(ERRO, f"{base}.conteudo", f"{rotulo}: detalhe inválido ({erro})."))
    elif d.tipo in ("Solda", "Marca"):
        from estructo.desenho import simbolos_metalica as sm
        p += [Problema(ERRO, f"{base}.conteudo", f"{rotulo}: {e}.") for e in sm.erros(d)]
    elif d.conteudo:
        p.append(Problema(ERRO, f"{base}.conteudo", f"{rotulo}: só o detalhe típico tem conteúdo."))
    return p


# --- validação ---------------------------------------------------------------------------------
def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def _fora_da_lista(valor: str, lista: tuple[str, ...]) -> bool:
    return valor not in lista


def validar_pilar(edificio, pilar: Pilar, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = pilar.nome or "Pilar"
    if not pilar.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Pilar sem nome."))
    p.extend(problemas_do_titulo(pilar, base, nome))
    for campo, lista in (("forma", FORMAS_PILAR), ("insercao", INSERCOES_PILAR), ("nasce_em", APOIOS_PILAR),
                         ("trabalho", TRABALHO_PILAR), ("vinculo", VINCULOS_PILAR), ("pilar_parede", PILAR_PAREDE),
                         ("nao_linearidade", NAO_LINEARIDADE_PILAR), ("ambiente", AMBIENTES)):
        if _fora_da_lista(getattr(pilar, campo), lista):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: opção desconhecida ({getattr(pilar, campo)})."))
    for campo in ("x", "y", "angulo", "revestimento", "folga_positiva", "folga_negativa", "rebaixo_base",
                  "desnivel_topo"):
        if not _finito(getattr(pilar, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: valor numérico inválido."))
    for lam_id, vs in (getattr(pilar, "vinculos_laminas", None) or {}).items():
        from estructo.pilares.pilar_parede import VINCULOS
        if not (isinstance(vs, (list, tuple)) and len(vs) == 2 and all(v in VINCULOS for v in vs)):
            p.append(Problema(ERRO, f"{base}.vinculos_laminas", f"{nome}: vínculos da lâmina {lam_id} inválidos "
                                                                  "(livre, apoiada ou engastada nas duas extremidades)."))
    if _finito(pilar.revestimento) and pilar.revestimento < 0:
        p.append(Problema(ERRO, f"{base}.revestimento", f"{nome}: revestimento não pode ser negativo."))
    for campo in ("folga_positiva", "folga_negativa"):
        if _finito(getattr(pilar, campo)) and getattr(pilar, campo) < 0:
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: folga não pode ser negativa."))
    for campo in ("mola_base_horizontal", "mola_base_torcao", "mola_base_rotacao", "mola_base_vertical"):
        v = getattr(pilar, campo, None)
        if v is not None and (not _finito(v) or v < 0):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: mola da base do pórtico inválida (0 = restrito)."))
    from estructo.modelo.barras_metalicas import molas_invalidas
    if molas_invalidas(pilar.semirrigidas, (BASE_DO_PILAR,)):
        p.append(Problema(ERRO, f"{base}.semirrigidas", f"{nome}: mola da ligação da base inválida."))
    plantas = plantas_do_pilar(edificio, pilar)
    ids_pav = {pv.id for pv in edificio.pavimentos}
    if pilar.nasce_pavimento_id not in ids_pav:
        p.append(Problema(ERRO, f"{base}.nasce_pavimento_id", f"{nome}: planta em que nasce não definida."))
    if pilar.morre_pavimento_id not in ids_pav:
        p.append(Problema(ERRO, f"{base}.morre_pavimento_id", f"{nome}: planta em que morre não definida."))
    if getattr(pilar, "apoio_na_planta", False):
        # IP.1 (D-1370): apoio elástico na planta, sem lance: nasce e morre nela, um lance só nela (a seção)
        if pilar.nasce_pavimento_id != pilar.morre_pavimento_id:
            p.append(Problema(ERRO, f"{base}.morre_pavimento_id", f"{nome}: apoio na planta nasce e morre na mesma planta."))
        if [lc.pavimento_id for lc in pilar.lances] != [pilar.nasce_pavimento_id]:
            p.append(Problema(ERRO, f"{base}.lances", f"{nome}: apoio na planta tem uma seção, a da própria planta."))
        # VI.10d9c (D-1674): ou o vínculo dos critérios (viga apoiada direto na fundação do TQS, sem pilar)
        if not (pilar.vinculo.startswith("Elástico") or pilar.vinculo == "Conforme critérios"):
            p.append(Problema(ERRO, f"{base}.vinculo", f"{nome}: apoio na planta pede vínculo elástico ou o dos "
                                                         "critérios."))
    elif pilar.nasce_pavimento_id in ids_pav and pilar.morre_pavimento_id in ids_pav and not plantas:
        p.append(Problema(ERRO, f"{base}.morre_pavimento_id", f"{nome}: morre no nível em que nasce ou abaixo dele."))
    if pilar.forma in FORMAS_COM_ABAS and pilar.canto_abas not in CANTOS_ABAS:
        p.append(Problema(ERRO, f"{base}.canto_abas", f"{nome}: canto das abas desconhecido ({pilar.canto_abas})."))
    for k, lc in enumerate(pilar.lances):
        p.extend(Problema(ERRO, f"{base}.lances[{k}].abas", f"{nome}: {m}.")
                 for m in problemas_abas(pilar.forma, lc.abas))
        if lc.poligono is not None:               # pilar poligonal: polígono simples com área
            erros = pg.problemas_poligono(lc.poligono) if len(lc.poligono) >= 3 else ["menos de 3 vértices"]
            if not erros and abs(pg.area_assinada(lc.poligono)) <= pg.TOL:
                erros = ["sem área"]
            p.extend(Problema(ERRO, f"{base}.lances[{k}].poligono", f"{nome}: seção poligonal com {m}.")
                     for m in erros)
    ids_lances = [lc.pavimento_id for lc in pilar.lances]
    if plantas and not getattr(pilar, "apoio_na_planta", False) and ids_lances != [pv.id for pv in plantas]:
        p.append(Problema(ERRO, f"{base}.lances", f"{nome}: seções por planta não batem com nasce/morre."))
    for k, lc in enumerate(pilar.lances):
        p.extend(problemas_do_perfil(lc, f"{base}.lances[{k}]", nome))
        if not (_positivo(lc.b) and _positivo(lc.h)):
            p.append(Problema(ERRO, f"{base}.lances[{k}]", f"{nome}: dimensões da seção devem ser maiores que zero."))
    if pilar.vinculo.startswith("Elástico"):
        for campo in ("mola_rotacao", "mola_translacao"):
            valor = getattr(pilar, campo)
            if valor is None or not _finito(valor) or valor < 0:
                p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: vínculo elástico pede mola maior ou igual a zero."))
    if pilar.cobrimento is not None and not _positivo(pilar.cobrimento):
        p.append(Problema(ERRO, f"{base}.cobrimento", f"{nome}: cobrimento deve ser maior que zero."))
    from estructo.normas.materiais_6118 import fck_em_faixa_indefinida
    if pilar.fck is not None and (not _finito(pilar.fck) or not 20.0 <= pilar.fck <= 90.0
                                  or fck_em_faixa_indefinida(pilar.fck, edificio.norma)):
        # NBR 6118 8.2.1 (C20 a C90) e DUVIDAS D-03 (perfil 2014), como no fck do edifício
        p.append(Problema(ERRO, f"{base}.fck", f"{nome}: fck fora das classes C20 a C90."))
    if pilar.altura_fundacao is not None and not _positivo(pilar.altura_fundacao):
        p.append(Problema(ERRO, f"{base}.altura_fundacao", f"{nome}: altura da fundação deve ser maior que zero."))
    from estructo.concreto.calice import INTERFACES
    if pilar.calice_interface and pilar.calice_interface not in INTERFACES:
        p.append(Problema(ERRO, f"{base}.calice_interface", f"{nome}: interface do cálice desconhecida."))
    if pilar.calice_parede is not None and not _positivo(pilar.calice_parede):
        p.append(Problema(ERRO, f"{base}.calice_parede", f"{nome}: a parede do cálice deve ser maior que zero."))
    for campo in ("flambagem_x", "flambagem_y"):
        if not _positivo(getattr(pilar, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: coeficiente de flambagem deve ser maior que zero."))
    if pilar.cargas_3d:                                   # MET.35
        from estructo.modelo import cargas_3d
        p.extend(cargas_3d.problemas_da_peca(pilar, base, "pilar"))
    for k, lance in enumerate(pilar.lances):              # MET.35d
        if lance.flambagem and (defeito := flambagem.defeito(lance.flambagem)):
            p.append(Problema(ERRO, f"{base}.lances[{k}].flambagem", f"{nome}: {defeito}"))
    if not pilar.detalhar:
        p.append(Problema(AVISO, f"{base}.detalhar", f"{nome}: marcado para não detalhar."))
    return p


def validar_viga(viga: Viga, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = viga.nome or "Viga"
    if not viga.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Viga sem nome."))
    for campo, lista in (("alinhamento", ALINHAMENTOS_VIGA), ("mesa", MESA_COLABORANTE), ("trabalho", TRABALHO_VIGA),
                         ("transicao", TRANSICAO_VIGA), ("ambiente", AMBIENTES), ("detalhar", DETALHAR_VIGA),
                         ("tipo_estribo", TIPOS_ESTRIBO_VIGA), ("protensao", PROTENSAO_VIGA),
                         ("acao_local", ACOES_LOCAIS_VIGA)):
        if _fora_da_lista(getattr(viga, campo), lista):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: opção desconhecida ({getattr(viga, campo)})."))
    for rot, phi in (viga.bitolas_impostas or {}).items():
        if not (isinstance(rot, str) and isinstance(phi, (int, float)) and not isinstance(phi, bool) and phi > 0):
            p.append(Problema(ERRO, f"{base}.bitolas_impostas", f"{nome}: bitola imposta inválida ({rot}: {phi})."))
    for k, e in enumerate(viga.edicoes_armadura or []):
        estribo = isinstance(e, dict) and e.get("modo") in ("faixa_estribo", "dividir_estribo", "editar_estribo",
                                                                 "mover_fronteira_estribo", "armadura_lateral")
        duplicar = (isinstance(e, dict) and e.get("modo") in ("duplicar", "apagar") and e.get("face")   # 23 e 24/11
                    and isinstance(e.get("a"), (list, tuple)) and len(e["a"]) == 3)
        duplicar = duplicar or (isinstance(e, dict) and e.get("modo") == "inserir" and e.get("face")     # 24/11/2026
                                and all(isinstance(e.get(c), (int, float)) and not isinstance(e.get(c), bool)
                                        for c in ("s0", "s1", "phi", "qtd")))
        duplicar = duplicar or (isinstance(e, dict) and e.get("modo") == "editar" and e.get("face")      # 24/11 tarde
                                and isinstance(e.get("a"), (list, tuple)) and len(e["a"]) == 3
                                and all(isinstance(e.get(c), (int, float)) and not isinstance(e.get(c), bool)
                                        for c in ("s0", "s1", "phi", "qtd")))
        if not estribo and not duplicar and not (
                isinstance(e, dict) and e.get("modo") in ("juntar", "agrupar") and e.get("face")
                and all(isinstance(e.get(c), (list, tuple)) and len(e[c]) == 3 for c in ("a", "b"))):
            p.append(Problema(ERRO, f"{base}.edicoes_armadura[{k}]", f"{nome}: edição de ferros inválida."))
    if not (_positivo(viga.b) and _positivo(viga.h)):
        p.append(Problema(ERRO, f"{base}.secao", f"{nome}: largura e altura devem ser maiores que zero."))
    inv = getattr(viga, "acao_local_inversao", 0.0)                                    # FR.3a (D-1163)
    if not (isinstance(inv, (int, float)) and not isinstance(inv, bool) and math.isfinite(inv) and 0.0 <= inv <= 5.0):
        p.append(Problema(ERRO, f"{base}.acao_local_inversao", f"{nome}: inversão do gancho inválida ({inv})."))
    if not isinstance(viga.protensao_ajustes or {}, dict):
        p.append(Problema(ERRO, f"{base}.protensao_ajustes", f"{nome}: ajustes dos cabos inválidos."))
    for k, e in enumerate(viga.cabo_edicoes or []):
        if not (isinstance(e, (list, tuple)) and e and e[0] in ("ponto", "trecho", "simetria")
                and len(e) == {"ponto": 3, "trecho": 4, "simetria": 3}[e[0]]):
            p.append(Problema(ERRO, f"{base}.cabo_edicoes[{k}]", f"{nome}: edição do cabo inválida."))
    p.extend(problemas_das_cargas(viga, base, nome))
    p.extend(problemas_das_secoes_trecho(viga, base, nome))
    p.extend(problemas_da_peca(viga, base, nome))
    p.extend(problemas_do_perfil(viga, base, nome))
    if viga.perfil and viga.secoes_trecho:
        p.append(Problema(ERRO, f"{base}.secoes_trecho", f"{nome}: viga de aço com seção por trecho; divida a viga."))
    if viga.perfil and viga_protendida(viga):
        p.append(Problema(ERRO, f"{base}.protensao", f"{nome}: viga de aço marcada como protendida."))
    for campo in ("dfs", "excentricidade"):
        if not _finito(getattr(viga, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: valor numérico inválido."))
    if viga.mesa == "Fixa" and not (viga.mesa_largura is not None and _positivo(viga.mesa_largura)):
        p.append(Problema(ERRO, f"{base}.mesa_largura", f"{nome}: mesa colaborante fixa pede a largura."))
    for campo in ("divisor_torcao", "divisor_flexao"):
        valor = getattr(viga, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: divisor de inércia deve ser maior que zero."))
    if viga.cobrimento is not None and not _positivo(viga.cobrimento):
        p.append(Problema(ERRO, f"{base}.cobrimento", f"{nome}: cobrimento deve ser maior que zero."))
    p.extend(validar_geometria_viga(viga, base))
    if viga.cargas_3d:                                    # MET.35
        from estructo.modelo import cargas_3d
        p.extend(cargas_3d.problemas_da_peca(viga, base, "viga"))
    if viga.flambagem and (defeito := flambagem.defeito(viga.flambagem)):               # MET.35d
        p.append(Problema(ERRO, f"{base}.flambagem", f"{nome}: {defeito}"))
    if viga.trabalho != "Viga" and viga_protendida(viga):
        p.append(Problema(AVISO, f"{base}.protendida", f"{nome}: protendida e trabalhando como {viga.trabalho.lower()}."))
    return p


def problemas_do_perfil(barra, base: str, nome: str) -> list:
    """MET.20b: o perfil da viga ou do lance existe no catálogo."""
    from estructo.modelo import ERRO, Problema
    from estructo.modelo.perfis_metalicos import catalogo
    if not barra.perfil:
        return []
    if isinstance(barra, Viga):
        from estructo.modelo.barras_metalicas import erro_na_contraflecha
        if texto := erro_na_contraflecha(barra.contraflecha, sum(math.dist(p, q) for p, q in zip(barra.pontos, barra.pontos[1:]))):
            return [Problema(ERRO, f"{base}.contraflecha", f"{nome}: {texto}")]
    if barra.perfil in catalogo():
        from estructo.modelo.barras_de_aco import so_de_barra
        recusa = so_de_barra(barra.perfil)
        return [Problema(ERRO, f"{base}.perfil", f"{nome}: {recusa}.")] if recusa else []
    return [Problema(ERRO, f"{base}.perfil", f"{nome}: perfil fora do catálogo ({barra.perfil}).")]


def problemas_da_peca(viga: Viga, base: str, nome: str) -> list:
    """PRE.4b: as medidas da seção pré-moldada e do dente cabem na viga."""
    from estructo.geometria import secoes_pecas as sp
    from estructo.modelo import ERRO, Problema
    p: list = []
    medidas = [f for f in VIGA_PECA if f.startswith("dente_") and f != "dente_so_nas_pontas"]
    if viga.secao_peca != sp.RETANGULAR:
        medidas += [f for f in VIGA_PECA if f.startswith("peca_") and f != "peca_lado" and getattr(viga, f) is not None]
    medidas += [f for f in VIGA_PECA if f.startswith("capa_") and f != "capa_ligacao" and getattr(viga, f) is not None]
    ruins = [f for f in medidas if not _finito(getattr(viga, f)) or getattr(viga, f) < 0.0]
    if ruins:
        return [Problema(ERRO, f"{base}.{f}", f"{nome}: medida da peça pré-moldada inválida.") for f in ruins]
    if viga.alca_ponta is not None and not _positivo(viga.alca_ponta):
        p.append(Problema(ERRO, f"{base}.alca_ponta", f"{nome}: a distância da alça à ponta deve ser maior que zero."))
    if _positivo(viga.b) and _positivo(viga.h):
        try:
            sp.validar(sp.da_viga(viga), float(viga.b), float(viga.h))
        except sp.SecaoInvalida as erro:
            p.append(Problema(ERRO, f"{base}.secao_peca", f"{nome}, seção {viga.secao_peca}: {erro}."))
    if viga.capa_ligacao not in LIGACAO_PRE:
        p.append(Problema(ERRO, f"{base}.capa_ligacao", f"{nome}: ligação da viga pré-moldada desconhecida ({viga.capa_ligacao})."))
    if viga.capa_alma_h and viga.capa_alma_h < viga.capa_h:
        p.append(Problema(ERRO, f"{base}.capa_alma_h", f"{nome}: a altura total da capa é menor que a espessura da mesa."))
    for ponta, onde in (("inicio", "no início"), ("fim", "no fim")):
        c, h = getattr(viga, f"dente_{ponta}_c"), getattr(viga, f"dente_{ponta}_h")
        if (c > 0.0) != (h > 0.0):
            p.append(Problema(ERRO, f"{base}.dente_{ponta}_c", f"{nome}: o dente {onde} pede o comprimento e a altura."))
        elif _positivo(viga.h) and h >= viga.h:
            p.append(Problema(ERRO, f"{base}.dente_{ponta}_h", f"{nome}: o dente {onde} deve ser mais baixo que a viga."))
    return p


def problemas_das_secoes_trecho(viga: Viga, base: str, nome: str) -> list:
    """D-411: cada entrada com trecho existente (inteiro, 0..pontos−2), sem repetir, e b, h maiores que zero."""
    from estructo.modelo import ERRO, Problema
    p: list = []
    vistos: set[int] = set()
    n = max(len(viga.pontos) - 1, 0)
    for i, t in enumerate(getattr(viga, "secoes_trecho", []) or []):
        cam = f"{base}.secoes_trecho[{i}]"
        if not isinstance(t, dict) or not isinstance(t.get("trecho"), int) or isinstance(t.get("trecho"), bool):
            p.append(Problema(ERRO, cam, f"{nome}: seção de trecho inválida."))
            continue
        k = t["trecho"]
        if not (0 <= k < n) and viga.pontos:
            p.append(Problema(ERRO, cam, f"{nome}: trecho {k + 1} não existe no eixo."))
        if k in vistos:
            p.append(Problema(ERRO, cam, f"{nome}: trecho {k + 1} com duas seções."))
        vistos.add(k)
        if not (_positivo(t.get("b")) and _positivo(t.get("h"))):
            p.append(Problema(ERRO, cam, f"{nome}: trecho {k + 1} com largura ou altura inválida."))
        if "dfs" in t and not _finito(t.get("dfs")):
            p.append(Problema(ERRO, cam, f"{nome}: trecho {k + 1} com desnível do topo inválido."))
        if "exc" in t and not _finito(t.get("exc")):
            p.append(Problema(ERRO, cam, f"{nome}: trecho {k + 1} com excentricidade inválida."))
    if getattr(viga, "dfs_fim", None) is not None and tem_desnivel_por_trecho(viga):
        p.append(Problema(ERRO, f"{base}.secoes_trecho", f"{nome}: viga inclinada (DFS no fim) com desnível por "
                          "trecho; use um dos dois (D-798)."))
    return p


def _dfs_dos_trechos(viga) -> dict[int, float]:
    """D-798: {trecho: desnível do topo (m, positivo para baixo)} dos trechos com "dfs" próprio."""
    saida = {}
    for t in getattr(viga, "secoes_trecho", None) or []:
        if isinstance(t, dict) and "trecho" in t and "dfs" in t and _finito(t["dfs"]):
            saida[t["trecho"]] = float(t["dfs"])
    return saida


def excentricidade_do_trecho(viga, i: int) -> float:
    """T.10f e D-2927: deslocamento lateral (m, positivo à esquerda do sentido, como `Viga.excentricidade`) do trecho i,
    medido do eixo desenhado: o "exc" da entrada do trecho em `secoes_trecho` (o «EXC» do trecho no TQS, V36 da OBRA-2),
    ou a excentricidade da viga. O do trecho vale no lugar do da viga, não soma, como b, h e "dfs"."""
    for t in getattr(viga, "secoes_trecho", None) or []:
        if isinstance(t, dict) and t.get("trecho") == i and "exc" in t and _finito(t["exc"]):
            return float(t["exc"])
    return float(getattr(viga, "excentricidade", 0.0) or 0.0)


def dfs_do_trecho(viga, i: int) -> float:
    """D-798: desnível do topo (m, positivo para baixo) no trecho i do eixo (pontos[i] → pontos[i+1]): o "dfs" da
    entrada do trecho em `secoes_trecho`, ou o `dfs` da viga."""
    return _dfs_dos_trechos(viga).get(i, float(viga.dfs))


def tem_desnivel_por_trecho(viga) -> bool:
    """D-798: algum trecho com desnível do topo diferente do da viga."""
    return any(abs(d - float(viga.dfs)) > 1e-9 for d in _dfs_dos_trechos(viga).values())


def ajustes_da_copia(laje, mapa: dict[str, str]) -> None:
    """PRE.8d: o recorte num elemento copiado junto com a laje passa a acompanhar a cópia dele."""
    for n in (laje.nervura, *(v.get("nervura") for v in (laje.excecoes or {}).values() if isinstance(v, dict))):
        for a in getattr(n, "ajustes", None) or ():
            a.elemento_id = mapa.get(a.elemento_id, a.elemento_id)


def trechos_ao_longo(viga) -> list[tuple[float, float, float, float]]:
    """D-411 e D-798: [(s de início, b, h, dfs), ...] ao longo do eixo (m), um por mudança de seção ou de desnível do
    topo; o primeiro começa em s = 0. Sem `secoes_trecho`, [(0, b, h, dfs)]."""
    import math
    por_trecho = {t["trecho"]: (float(t["b"]), float(t["h"])) for t in getattr(viga, "secoes_trecho", []) or []
                  if isinstance(t, dict) and "trecho" in t}
    dfs = _dfs_dos_trechos(viga)
    saida: list[tuple[float, float, float, float]] = []
    s = 0.0
    pontos = list(getattr(viga, "pontos", []) or [])
    for i in range(max(len(pontos) - 1, 1)):
        b, h = por_trecho.get(i, (float(viga.b), float(viga.h)))
        d = dfs.get(i, float(viga.dfs))
        if not saida or any(abs(x - y) > 1e-9 for x, y in zip(saida[-1][1:], (b, h, d))):
            saida.append((s, b, h, d))
        if i + 1 < len(pontos):
            s += math.dist(pontos[i], pontos[i + 1])
    return saida


def trecho_em(trechos: list[tuple[float, float, float, float]], s: float) -> tuple[float, float, float]:
    """(b, h, dfs) na abscissa s pela lista de `trechos_ao_longo` (na mudança vale o trecho que começa ali)."""
    b, h, d = trechos[0][1:]
    for s0, bb, hh, dd in trechos:
        if s >= s0 - 1e-9:
            b, h, d = bb, hh, dd
    return b, h, d


def inercia_do_trecho(viga, s: float) -> dict | None:
    """D-2040: a inércia própria («INE» do TQS, D-1622) do trecho geométrico da viga que contém a abscissa s (m, ao
    longo do eixo, como `trechos_ao_longo`): o dict de `secoes_trecho[i]["inercia"]` (divisores e mesa, em cm como no
    TQS), ou None quando o trecho usa a inércia da viga inteira."""
    import math
    por_trecho = {t["trecho"]: t.get("inercia") for t in getattr(viga, "secoes_trecho", []) or []
                  if isinstance(t, dict) and "trecho" in t}
    if not any(por_trecho.values()):
        return None
    pontos = list(getattr(viga, "pontos", []) or [])
    s0 = 0.0
    for i in range(max(len(pontos) - 1, 1)):
        s1 = s0 + (math.dist(pontos[i], pontos[i + 1]) if i + 1 < len(pontos) else math.inf)
        if s < s1 - 1e-9 or i == len(pontos) - 2:
            ine = por_trecho.get(i)
            return dict(ine) if isinstance(ine, dict) else None
        s0 = s1
    return None


def secoes_ao_longo(viga) -> list[tuple[float, float, float]]:
    """D-411: [(s de início, b, h), ...] ao longo do eixo da viga (m), em ordem, um por mudança de seção; o primeiro
    começa em s = 0. Sem `secoes_trecho`, [(0, b, h)]."""
    import math
    por_trecho = {t["trecho"]: (float(t["b"]), float(t["h"])) for t in getattr(viga, "secoes_trecho", []) or []
                  if isinstance(t, dict) and "trecho" in t}
    saida: list[tuple[float, float, float]] = []
    s = 0.0
    pontos = list(getattr(viga, "pontos", []) or [])
    for i in range(max(len(pontos) - 1, 1)):
        b, h = por_trecho.get(i, (float(viga.b), float(viga.h)))
        if not saida or (abs(saida[-1][1] - b) > 1e-9 or abs(saida[-1][2] - h) > 1e-9):
            saida.append((s, b, h))
        if i + 1 < len(pontos):
            s += math.dist(pontos[i], pontos[i + 1])
    return saida


def recebe_no_x(a, b) -> str | None:
    """Id da viga que recebe a outra num cruzamento em X sem apoio escolhido (D-991, decisão do Eng. Rodrigo em
    29/11/2026, a mesma regra que a ponte aplica no TQS): a mais alta recebe; com a mesma altura, a de maior b·h³ (maior
    rigidez à flexão, I = b·h³/12); iguais, None (encontro indefinido, com aviso). A escolha do usuário (`Viga.apoios`,
    J.2c) e o encontro em T valem antes desta regra; quem chama cuida disso."""
    ha, hb = float(a.h), float(b.h)
    if abs(ha - hb) > 1e-9:
        return a.id if ha > hb else b.id
    ia, ib = float(a.b) * ha ** 3, float(b.b) * hb ** 3
    if abs(ia - ib) > 1e-12:
        return a.id if ia > ib else b.id
    return None


def secao_em(secoes: list[tuple[float, float, float]], s: float) -> tuple[float, float]:
    """(b, h) na abscissa s pela lista de `secoes_ao_longo` (na mudança vale a seção que começa ali)."""
    b, h = secoes[0][1], secoes[0][2]
    for s0, bb, hh in secoes:
        if s >= s0 - 1e-9:
            b, h = bb, hh
    return b, h


# --- H.1: geometria de viga, laje e abertura -----------------------------------------------------
def _pontos_validos(pontos: Any) -> bool:
    return isinstance(pontos, list) and all(
        isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(c) for c in q) for q in pontos)


def problemas_do_titulo(elemento, base: str, nome: str) -> list:
    """Deslocamento do título (grip, PLA-37): par de números finitos ou None."""
    from estructo.modelo import ERRO, Problema
    d = getattr(elemento, "deslocamento_titulo", None)
    if d is not None and not (isinstance(d, (tuple, list)) and len(d) == 2 and all(_finito(c) for c in d)):
        return [Problema(ERRO, f"{base}.deslocamento_titulo", f"{nome}: deslocamento do título inválido.")]
    d = getattr(elemento, "deslocamento_dimensao", None)
    if d is not None and not (isinstance(d, (tuple, list)) and len(d) == 2 and all(_finito(c) for c in d)):
        return [Problema(ERRO, f"{base}.deslocamento_dimensao", f"{nome}: deslocamento da dimensão inválido.")]
    d = getattr(elemento, "deslocamento_titulo_nascimento", None)
    if d is not None and not (isinstance(d, (tuple, list)) and len(d) == 2 and all(_finito(c) for c in d)):
        return [Problema(ERRO, f"{base}.deslocamento_titulo_nascimento", f"{nome}: deslocamento do título inválido.")]
    m = getattr(elemento, "marcas_nivel", None)
    if m is not None and not _pontos_validos(m):
        return [Problema(ERRO, f"{base}.marcas_nivel", f"{nome}: marcas de nível inválidas.")]
    return []


def validar_geometria_viga(viga: Viga, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    nome = viga.nome or "Viga"
    if not _pontos_validos(viga.pontos):
        return [Problema(ERRO, f"{base}.pontos", f"{nome}: eixo com coordenadas inválidas.")]
    d = viga.deslocamento_titulo
    if d is not None and not (isinstance(d, (tuple, list)) and len(d) == 2 and all(_finito(c) for c in d)):
        return [Problema(ERRO, f"{base}.deslocamento_titulo", f"{nome}: deslocamento do título inválido.")]
    d = viga.deslocamento_dimensao
    if d is not None and not (isinstance(d, (tuple, list)) and len(d) == 2 and all(_finito(c) for c in d)):
        return [Problema(ERRO, f"{base}.deslocamento_dimensao", f"{nome}: deslocamento da dimensão inválido.")]
    if not viga.pontos:      # vigas criadas pelo painel antes do lançamento gráfico (G05A)
        return [Problema(AVISO, f"{base}.pontos", f"{nome}: sem eixo em planta (lançamento gráfico pendente).")]
    return [Problema(ERRO, f"{base}.pontos", f"{nome}: {m}.") for m in pg.problemas_polilinha(viga.pontos)]


def problemas_das_cargas(obj: Any, base: str, nome: str) -> list:
    """K.4a: natureza conhecida e valor finito. Valor negativo é aceito (sucção, alívio), com aviso."""
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    for i, c in enumerate(getattr(obj, "cargas", []) or []):
        if not isinstance(c, CargaAplicada):
            p.append(Problema(ERRO, f"{base}.cargas[{i}]", f"{nome}: carga inválida."))
            continue
        if _fora_da_lista(c.natureza, NATUREZAS_CARGA):
            p.append(Problema(ERRO, f"{base}.cargas[{i}].natureza", f"{nome}: natureza de carga desconhecida "
                                                                      f"({c.natureza})."))
        if not _finito(c.valor):
            p.append(Problema(ERRO, f"{base}.cargas[{i}].valor", f"{nome}: valor de carga inválido."))
        elif c.valor < 0:
            p.append(Problema(AVISO, f"{base}.cargas[{i}].valor", f"{nome}: carga negativa (para cima)."))
        if c.origem is not None and not isinstance(c.origem, dict):
            p.append(Problema(ERRO, f"{base}.cargas[{i}].origem", f"{nome}: origem da carga inválida."))
        t = getattr(c, "trecho", None)
        if t is not None:                        # D-467: trecho só na viga, dentro do eixo, com comprimento
            comp = None
            if isinstance(getattr(obj, "pontos", None), list) and len(obj.pontos) >= 2 and _pontos_validos(obj.pontos):
                comp = sum(math.dist(a, b) for a, b in zip(obj.pontos, obj.pontos[1:]))
            if not (comp is not None and isinstance(t, (tuple, list)) and len(t) == 2 and all(_finito(x) for x in t)
                    and -1e-9 <= t[0] < t[1] <= comp + 1e-9):
                p.append(Problema(ERRO, f"{base}.cargas[{i}].trecho", f"{nome}: trecho da carga inválido (só na viga, "
                                                                     "início < fim, dentro do eixo)."))
        reg = getattr(c, "regiao", None)
        if reg is not None:                      # D-468: região só na laje, polígono simples dentro dela, sem furo
            motivo = _problema_da_regiao(obj, reg)
            if motivo:
                p.append(Problema(ERRO, f"{base}.cargas[{i}].regiao", f"{nome}: região da carga {motivo}."))
    return p


def _problema_da_regiao(obj: Any, reg: Any) -> str:
    """D-468: '' se a região da carga por área é válida na laje; senão, o motivo. Conservador (como D-111): a região
    fica dentro do contorno (ou na borda) e não entra em furo, porque a parte de fora não teria onde apoiar."""
    contorno = getattr(obj, "contorno", None)
    if not isinstance(obj, Laje):
        return "só vale na laje"
    if not isinstance(reg, list) or len(reg) < 3 or not _pontos_validos(reg):
        return "com coordenadas inválidas (3 pontos ou mais)"
    if pg.problemas_poligono(reg) or abs(pg.area_assinada(reg)) <= pg.TOL:
        return "com lados cruzados ou sem área"
    if not (_pontos_validos(contorno) and len(contorno) >= 3):
        return ""                         # laje sem contorno: a validação do contorno já acusa
    furos = [f for f in obj.furos if _pontos_validos(f) and len(f) >= 3]
    if not _linha_sobre_a_laje([*reg, reg[0]], contorno, furos) or \
            any(pg.ponto_no_poligono(q, reg) == pg.DENTRO for f in furos for q in f):
        return "sai da laje ou passa por um furo"
    return ""


def problemas_das_cargas_lineares(laje: Any, base: str, nome: str) -> list:
    """K.4d: natureza, valor e origem como na `CargaAplicada`; polilinha válida (2 pontos ou mais, sem trecho nulo,
    sem se cruzar) e inteira sobre a laje: dentro do contorno ou na borda dele e fora dos furos. Hipótese conservadora
    (D-111): parede que sai da laje é erro, porque a parte de fora não teria onde apoiar no modelo da laje."""
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    lista = getattr(laje, "cargas_lineares", []) or []
    if not isinstance(lista, list):
        return [Problema(ERRO, f"{base}.cargas_lineares", f"{nome}: cargas lineares inválidas.")]
    if not lista:
        return p
    contorno = laje.contorno if _pontos_validos(laje.contorno) and len(laje.contorno) >= 3 else None
    furos = caixas = None                 # I4: os furos válidos e as caixas deles, uma vez por laje
    for i, c in enumerate(lista):
        bc = f"{base}.cargas_lineares[{i}]"
        if not isinstance(c, CargaLinearLaje):
            p.append(Problema(ERRO, bc, f"{nome}: carga linear inválida."))
            continue
        if _fora_da_lista(c.natureza, NATUREZAS_CARGA):
            p.append(Problema(ERRO, f"{bc}.natureza", f"{nome}: natureza de carga desconhecida ({c.natureza})."))
        if not _finito(c.valor):
            p.append(Problema(ERRO, f"{bc}.valor", f"{nome}: valor de carga linear inválido."))
        elif c.valor < 0:
            p.append(Problema(AVISO, f"{bc}.valor", f"{nome}: carga linear negativa (para cima)."))
        if c.origem is not None and not isinstance(c.origem, dict):
            p.append(Problema(ERRO, f"{bc}.origem", f"{nome}: origem da carga linear inválida."))
        if not _pontos_validos(c.pontos):
            p.append(Problema(ERRO, f"{bc}.pontos", f"{nome}: carga linear {i + 1} com coordenadas inválidas."))
            continue
        erros = pg.problemas_polilinha(c.pontos)
        if erros:
            p.extend(Problema(ERRO, f"{bc}.pontos", f"{nome}: carga linear {i + 1}: {m}.") for m in erros)
            continue
        if contorno is None:
            continue                      # laje sem contorno: a validação do contorno já acusa
        if furos is None:
            furos = [f for f in laje.furos if _pontos_validos(f) and len(f) >= 3]
            caixas = [pg.caixa_do_poligono(f) for f in furos]
        if not _linha_sobre_a_laje(c.pontos, contorno, furos, caixas=caixas):
            p.append(Problema(ERRO, f"{bc}.pontos", f"{nome}: carga linear {i + 1} sai da laje ou passa por um furo."))
    return p


def _linha_sobre_a_laje(pontos, contorno, furos, divisoes: int = 32, caixas=None) -> bool:
    """Cada trecho, amostrado em `divisoes` partes iguais (pontas incluídas), fica dentro do contorno ou na borda e
    fora do interior dos furos. I4 (11/12/2026): o furo cuja `pg.caixa_do_poligono` não tem o ponto fica de fora sem a
    conta (ela daria FORA), o que pesa na laje com mil cubetas; `caixas` (uma por furo) poupa refazê-las."""
    # M3 (13/12/2026): a resposta depende só dos valores (pontos, contorno, furos): guardada por eles, o «antes» do
    # comando seguinte (a mesma laje) não refaz a conta; e o contorno é preparado uma vez para todos os pontos
    try:
        chave = (tuple(map(tuple, pontos)), tuple(map(tuple, contorno)), tuple(tuple(map(tuple, f)) for f in furos),
                 divisoes)
        guardada = _LINHAS_SOBRE_A_LAJE.get(chave)
    except TypeError:
        chave = guardada = None
    if guardada is not None:
        return guardada
    furos = list(zip(furos, caixas if caixas is not None else [pg.caixa_do_poligono(f) for f in furos]))
    preparado = pg.preparar_poligono(contorno) if contorno else None
    resposta = True
    for (xa, ya), (xb, yb) in zip(pontos, pontos[1:]):
        for k in range(divisoes + 1):
            t = k / divisoes
            q = (xa + t * (xb - xa), ya + t * (yb - ya))
            if preparado is None or pg.ponto_no_poligono_preparado(q, preparado) == pg.FORA:
                resposta = False
                break
            if any(pg.ponto_no_poligono(q, f) == pg.DENTRO for f, cx in furos if not pg.fora_da_caixa(q, cx)):
                resposta = False
                break
        if not resposta:
            break
    if chave is not None:
        if len(_LINHAS_SOBRE_A_LAJE) >= 8192:
            _LINHAS_SOBRE_A_LAJE.clear()
        _LINHAS_SOBRE_A_LAJE[chave] = resposta
    return resposta


_LINHAS_SOBRE_A_LAJE: dict = {}


def _so_reais(contorno) -> bool:
    return type(contorno) is list and _SO_TUPLA.issuperset(map(type, contorno)) and _SO_REAL.issuperset(map(type, chain.from_iterable(contorno)))


def _contorno_valido(contorno) -> bool:
    """MT.2g: guardado pelo valor dos pontos. Um pavimento tem centenas de painéis, e o comando confere os de antes e os de depois."""
    if _so_reais(contorno):
        return _sem_problemas(tuple(contorno))
    return _pontos_validos(contorno) and not pg.problemas_poligono(contorno)


@lru_cache(maxsize=1 << 14)
def _sem_problemas(pontos: tuple) -> bool:
    return _pontos_validos(list(pontos)) and not pg.problemas_poligono(pontos)


def problemas_da_nervura(laje: Laje, base: str, nome: str) -> list:
    """K.3d8a: fôrma válida, capa positiva, espessura = capa + altura da fôrma, vazios com coordenadas válidas e só em
    laje nervurada ou treliçada."""
    from estructo.modelo import ERRO, Problema
    n = laje.nervura
    if n is None:
        comando = "Laje π" if laje.tipo == LAJE_PI else "Laje alveolar"
        return [Problema(ERRO, f"{base}.nervura", f"{nome}: laje sem a seção do painel. Use «{comando}».")] \
            if laje.tipo in LAJES_DE_PAINEIS else []
    caminho = f"{base}.nervura"
    if not isinstance(n, NervuraLaje) or not isinstance(n.forma, FormaNervura):
        return [Problema(ERRO, caminho, f"{nome}: nervura inválida.")]
    p = []
    if laje.tipo == "Maciça":
        p.append(Problema(ERRO, caminho, f"{nome}: laje maciça com fôrma de nervura."))
    p.extend(Problema(ERRO, f"{caminho}.forma", f"{nome}: {m}.") for m in validar_forma(n.forma))
    if not (_positivo(n.capa) or n.capa == 0 and laje.tipo in LAJES_DE_PAINEIS):          # a de painéis pode ser sem capa (D-4109)
        p.append(Problema(ERRO, f"{caminho}.capa", f"{nome}: a capa deve ter espessura maior que zero."))
    elif _finito(laje.espessura) and _positivo(n.forma.altura) and abs(n.capa + n.forma.altura - laje.espessura) > 1e-6:
        p.append(Problema(ERRO, f"{base}.espessura", f"{nome}: espessura ({laje.espessura * 100:g} cm) diferente de capa "
                          f"+ altura da fôrma ({(n.capa + n.forma.altura) * 100:g} cm)."))
    if not (_finito(n.angulo) and _finito(n.peso_enchimento) and n.peso_enchimento >= 0):
        p.append(Problema(ERRO, caminho, f"{nome}: ângulo ou peso do enchimento inválido."))
    if not isinstance(n.capiteis, list) or any(not _pontos_validos(c) or pg.problemas_poligono(c) for c in n.capiteis):
        p.append(Problema(ERRO, f"{caminho}.capiteis", f"{nome}: capitel com polígono inválido."))
    if not isinstance(n.justapostas, list) or not all(
            isinstance(j, VigotasJustapostas) and _pontos_validos([j.inicio, j.fim]) and j.inicio != j.fim
            and j.quantidade in QUANTIDADES_JUSTAPOSTAS for j in n.justapostas):
        p.append(Problema(ERRO, f"{caminho}.justapostas", f"{nome}: vigotas justapostas inválidas (linha ou "
                          f"quantidade fora de {', '.join(map(str, QUANTIDADES_JUSTAPOSTAS))})."))
    if not isinstance(n.distribuicao, dict):
        p.append(Problema(ERRO, f"{caminho}.distribuicao", f"{nome}: critérios da distribuição inválidos."))
    if (laje.tipo in LAJES_DE_PAINEIS) != (n.painel is not None):
        p.append(Problema(ERRO, f"{caminho}.painel", f"{nome}: laje de painéis sem a seção do painel." if n.painel is None
                          else f"{nome}: laje {str(laje.tipo).lower()} com seção de painel pré-moldado."))
    elif n.painel is not None:
        from estructo.modelo.alveolares import APOIOS, problemas_da_secao, tipo_da_secao
        da_secao = problemas_da_secao(n.painel)
        if not da_secao and laje.tipo != tipo_da_secao(n.painel):
            p.append(Problema(ERRO, f"{caminho}.painel", f"{nome}: a seção do painel não é a de {laje.tipo}."))
        if isinstance(n.distribuicao, dict) and n.distribuicao.get("ate", APOIOS[0]) not in APOIOS:
            p.append(Problema(ERRO, f"{caminho}.distribuicao", f"{nome}: apoio do painel na viga desconhecido."))
        p.extend(Problema(ERRO, f"{caminho}.painel", f"{nome}: {m}.") for m in da_secao)
        if not isinstance(n.paineis, list) or not all(isinstance(q, PainelLaje) and _contorno_valido(q.contorno) for q in n.paineis):
            p.append(Problema(ERRO, f"{caminho}.paineis", f"{nome}: painel com contorno inválido."))
        from estructo.modelo.ajustes_alveolares import problemas_do_ajuste
        if not isinstance(n.ajustes, list) or any(problemas_do_ajuste(a) for a in n.ajustes):
            p.append(Problema(ERRO, f"{caminho}.ajustes", f"{nome}: ajuste de painel inválido."))
        if n.tabela is not None:
            from estructo.modelo.tabelas_alveolares import problemas_da_tabela
            p.extend(Problema(ERRO, f"{caminho}.tabela", f"{nome}: {m}.") for m in problemas_da_tabela(n.tabela))
    if not isinstance(n.vazios, list) or not all(_vazio_valido(v, n.forma) for v in n.vazios):
        p.append(Problema(ERRO, f"{caminho}.vazios", f"{nome}: vazios inválidos (centro ou largura fora da fôrma)."))
    return p


def _vazio_valido(v: Any, forma: FormaNervura) -> bool:
    if not isinstance(v, VazioLaje) or not _pontos_validos([v.centro]):
        return False
    if forma.tipo != "bidirecional":                 # P.14: bloco da treliçada recortado no comprimento (EPS)
        if not _finito(v.medida_x) or v.medida_x < 0 or v.medida_x > forma.comprimento + 1e-9:
            return False
        medidas = ((v.medida_y, forma.vazio_inferior_x, forma.vazio_superior_x),)
    else:
        medidas = ((v.medida_x, forma.vazio_inferior_y, forma.vazio_superior_y),     # extensão em x: vazio_*_y
                   (v.medida_y, forma.vazio_inferior_x, forma.vazio_superior_x))     # (D-99)
    for m, inf, sup in medidas:
        # cortado: as larguras que ficam (inf/2 + d, sup/2 + d) precisam ser positivas, m > |inf − sup|/4
        if not _finito(m) or m < 0 or m > (inf + sup) / 2 + 1e-9 or (m > 0 and m <= abs(inf - sup) / 4):
            return False
    return True


def nervura_do_dicionario(dados: dict, construir=None) -> Any:
    """K.3d8a: `NervuraLaje` do JSON (no elemento e na exceção H.3 por ocorrência): fôrma e vazios em tuplas. Campo
    desconhecido: `construir` acusa (arquivo); sem ele fica o dicionário, que a validação acusa."""
    n = dict(dados)
    if isinstance(n.get("forma"), dict):
        if construir is not None:
            n["forma"] = construir(FormaNervura, n["forma"], "laje.nervura.forma")
        elif set(n["forma"]) <= set(FormaNervura.__dataclass_fields__):
            n["forma"] = FormaNervura(**n["forma"])
    if isinstance(n.get("capiteis"), list):
        n["capiteis"] = [_pontos_do_arquivo(c) for c in n["capiteis"]]
    if isinstance(n.get("justapostas"), list):
        lista = []
        for i, j in enumerate(n["justapostas"]):
            if isinstance(j, dict):
                j = dict(j)
                for chave in ("inicio", "fim"):
                    if isinstance(j.get(chave), list) and len(j[chave]) == 2:
                        j[chave] = tuple(j[chave])
                if construir is not None:
                    j = construir(VigotasJustapostas, j, f"laje.nervura.justapostas[{i}]")
                elif set(j) <= set(VigotasJustapostas.__dataclass_fields__):
                    j = VigotasJustapostas(**j)
            lista.append(j)
        n["justapostas"] = lista
    if isinstance(n.get("vazios"), list):
        lista = []
        for i, v in enumerate(n["vazios"]):
            if isinstance(v, dict):
                v = dict(v)
                if isinstance(v.get("centro"), list) and len(v["centro"]) == 2:
                    v["centro"] = tuple(v["centro"])
                if construir is not None:
                    v = construir(VazioLaje, v, f"laje.nervura.vazios[{i}]")
                elif set(v) <= set(VazioLaje.__dataclass_fields__):
                    v = VazioLaje(**v)
            lista.append(v)
        n["vazios"] = lista
    if isinstance(n.get("painel"), dict):                    # PRE.8
        n["painel"] = _do_painel(SecaoPainel, n["painel"], ("contorno",), ("alveolos",), construir, "laje.nervura.painel")
    if isinstance(n.get("paineis"), list):
        n["paineis"] = [_do_painel(PainelLaje, q, ("contorno",), ("furos",), construir, f"laje.nervura.paineis[{i}]")
                        for i, q in enumerate(n["paineis"])]
    if isinstance(n.get("ajustes"), list):                   # PRE.8d
        n["ajustes"] = [_do_painel(AjustePainel, a, ("pontos",), (), construir, f"laje.nervura.ajustes[{i}]")
                        for i, a in enumerate(n["ajustes"])]
    if isinstance(n.get("tabela"), dict):                    # PRE.8b
        t = dict(n["tabela"])
        if isinstance(t.get("armacoes"), list):
            t["armacoes"] = [_do_painel(ArmacaoPainel, a, ("pontos",), (), construir, f"laje.nervura.tabela.armacoes[{i}]")
                             for i, a in enumerate(t["armacoes"])]
        n["tabela"] = _do_painel(TabelaPainel, t, (), (), construir, "laje.nervura.tabela")
    if isinstance(n.get("faixas_moldadas"), list):
        n["faixas_moldadas"] = [_pontos_do_arquivo(c) for c in n["faixas_moldadas"]]
    if construir is not None:
        return construir(NervuraLaje, n, "laje.nervura")
    if set(n) <= set(NervuraLaje.__dataclass_fields__):
        return NervuraLaje(**n)
    return dados


def _do_painel(classe, dados: Any, poligonos, listas, construir, caminho: str) -> Any:
    """PRE.8: `SecaoPainel` ou `PainelLaje` do JSON, com os pontos em tuplas."""
    if not isinstance(dados, dict):
        return dados
    d = dict(dados)
    for campo in poligonos:
        if isinstance(d.get(campo), list):
            d[campo] = _pontos_do_arquivo(d[campo])
    for campo in listas:
        if isinstance(d.get(campo), list):
            d[campo] = [_pontos_do_arquivo(c) for c in d[campo]]
    if construir is not None:
        return construir(classe, d, caminho)
    return classe(**d) if set(d) <= set(classe.__dataclass_fields__) else d


def validar_laje(laje: Laje, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = laje.nome or "Laje"
    if not laje.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Laje sem nome."))
    p.extend(problemas_do_titulo(laje, base, nome))
    if _fora_da_lista(laje.tipo, TIPOS_LAJE):
        p.append(Problema(ERRO, f"{base}.tipo", f"{nome}: tipo desconhecido ({laje.tipo})."))
    if not _positivo(laje.espessura):
        p.append(Problema(ERRO, f"{base}.espessura", f"{nome}: espessura deve ser maior que zero."))
    if not _finito(laje.rebaixo):
        p.append(Problema(ERRO, f"{base}.rebaixo", f"{nome}: valor numérico inválido."))
    p.extend(problemas_das_cargas(laje, base, nome))
    p.extend(problemas_das_cargas_lineares(laje, base, nome))
    p.extend(problemas_da_nervura(laje, base, nome))
    if laje.ponto_titulo is not None and not _pontos_validos([laje.ponto_titulo]):
        p.append(Problema(ERRO, f"{base}.ponto_titulo", f"{nome}: posição do título inválida."))
        return p
    if laje.sem_contorno:                       # J.3c: só o título; aviso (não bloqueia o comando que a abriu)
        p.append(Problema(AVISO, f"{base}.contorno", f"{nome}: sem contorno fechado; crie uma viga ou um "
                                                      "fechamento de bordo para fechar o painel."))
        return p
    if _so_reais(laje.contorno) and _sem_problemas(tuple(laje.contorno)):                  # MT.2i: o contorno já conferido
        erros = []
    elif not _pontos_validos(laje.contorno):
        p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: contorno com coordenadas inválidas."))
        return p
    else:
        erros = pg.problemas_poligono(laje.contorno)
    p.extend(Problema(ERRO, f"{base}.contorno", f"{nome}: {m}.") for m in erros)
    if not isinstance(laje.furos, list):
        p.append(Problema(ERRO, f"{base}.furos", f"{nome}: furos inválidos."))
        return p
    furos_ok: list = []
    for k, furo in enumerate(laje.furos):
        bf = f"{base}.furos[{k}]"
        if not _pontos_validos(furo):
            p.append(Problema(ERRO, bf, f"{nome}: furo {k + 1} com coordenadas inválidas."))
            continue
        erros_furo = pg.problemas_poligono(furo)
        p.extend(Problema(ERRO, bf, f"{nome}: furo {k + 1}: {m}.") for m in erros_furo)
        if erros_furo:
            continue
        if not erros and not pg.contido_estritamente(furo, laje.contorno):
            p.append(Problema(ERRO, bf, f"{nome}: furo {k + 1} sai do contorno ou encosta nele "
                                        "(recorte o contorno em vez de usar um furo)."))
        if any(pg.se_sobrepoem(furo, outro) for outro in furos_ok):
            p.append(Problema(ERRO, bf, f"{nome}: furo {k + 1} se sobrepõe a outro furo."))
        furos_ok.append(furo)
    p.extend(problemas_das_estacas(laje, base, nome, erros))
    if laje.rampa and len(laje.rampa) != len(laje.contorno):                         # D-2910
        p.append(Problema(AVISO, f"{base}.rampa", f"{nome}: a rampa tem {len(laje.rampa)} desníveis para {len(laje.contorno)} "
                                                  "vértices do contorno; entra na análise como laje plana, solta dos patamares."))
    elif laje.rampa and not erros:                                                   # VI.10e7
        from estructo.analitico.rampas import pontas
        if not pontas([tuple(q[:2]) for q in laje.contorno], laje.rampa):
            p.append(Problema(AVISO, f"{base}.rampa", f"{nome}: os desníveis da rampa não formam um plano com o pé de um lado e o "
                                                      "topo do outro; entra na análise como laje plana, solta dos patamares."))
    return p


def problemas_das_estacas(laje: Laje, base: str, nome: str, contorno_ruim=()) -> list:
    """SE.5: dados e posição das estacas do radier. A estaca inteira cai no concreto, sem encostar em outra."""
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    if not isinstance(laje.estacas, list) or any(not isinstance(e, EstacaRadier) for e in laje.estacas):
        return [Problema(ERRO, f"{base}.estacas", f"{nome}: estacas inválidas.")]
    boas = []
    for k, e in enumerate(laje.estacas):
        be = f"{base}.estacas[{k}]"
        quem = f"{nome}, estaca {e.nome or k + 1}"
        if not _finito(e.x) or not _finito(e.y) or not _positivo(e.diametro):
            p.append(Problema(ERRO, be, f"{quem}: posição ou diâmetro inválido."))
            continue
        if any(not _finito(v) or v < 0 for v in (e.comprimento, e.embutimento, e.mola_vertical, e.mola_horizontal, e.carga_admissivel)):
            p.append(Problema(ERRO, be, f"{quem}: comprimento, embutimento, molas e carga admissível não podem ser negativos."))
        if _positivo(laje.espessura) and _finito(e.embutimento) and e.embutimento >= laje.espessura:
            p.append(Problema(ERRO, f"{be}.embutimento", f"{quem}: embutimento maior que a espessura do radier."))
        r, q = e.diametro / 2.0, (e.x, e.y)
        lados = [(a, b) for c in ([laje.contorno] if not contorno_ruim else []) for a, b in zip(c, c[1:] + c[:1])]
        if lados and (pg.ponto_no_poligono(q, laje.contorno) != pg.DENTRO or min(pg.distancia_ponto_segmento(q, a, b) for a, b in lados) < r - pg.TOL):
            p.append(Problema(ERRO, be, f"{quem}: a estaca sai do contorno do radier."))
        for f in laje.furos:
            if _pontos_validos(f) and len(f) > 2 and (pg.ponto_no_poligono(q, f) != pg.FORA
                                                      or min(pg.distancia_ponto_segmento(q, a, b) for a, b in zip(f, f[1:] + f[:1])) < r - pg.TOL):
                p.append(Problema(ERRO, be, f"{quem}: a estaca cai num furo do radier."))
                break
        if any(math.dist(q, (o.x, o.y)) < r + o.diametro / 2.0 - pg.TOL for o in boas):
            p.append(Problema(ERRO, be, f"{quem}: sobreposta a outra estaca."))
        boas.append(e)
    from estructo.fundacoes.kv_nspt import no_solo
    if laje.estacas and not no_solo(laje):
        p.append(Problema(AVISO, f"{base}.estacas", f"{nome}: as estacas só entram no cálculo com a laje sobre base elástica; informe a mola do solo."))
    return p


def validar_abertura(abertura: Abertura, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    nome = abertura.nome or "Abertura"
    p: list = []
    if not abertura.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Abertura sem nome."))
    if not _pontos_validos(abertura.contorno):
        p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: contorno com coordenadas inválidas."))
    else:
        p.extend(Problema(ERRO, f"{base}.contorno", f"{nome}: {m}.") for m in pg.problemas_poligono(abertura.contorno))
    if getattr(abertura, "tipo", "Shaft") not in TIPOS_ABERTURA:
        p.append(Problema(ERRO, f"{base}.tipo", f"{nome}: tipo de abertura inválido (use {', '.join(TIPOS_ABERTURA)})."))
    return p


# --- H.1: relações por ID ---------------------------------------------------------------------
def extensao_vertical(edificio, pilar: Pilar) -> tuple[float, float] | None:
    """Cotas (m) da base e do topo do pilar: do nível da planta em que nasce ao da última repetição da planta em que
    morre (D-590)."""
    trechos = trechos_do_pilar(edificio, pilar)
    if not trechos:
        return None
    return trechos[0].z0, trechos[-1].z1


def pilar_alcanca(edificio, pilar: Pilar, pavimento) -> bool:
    """O pilar existe fisicamente na cota da planta (pode apoiar uma viga dela).

    Hipótese conservadora (DUVIDAS D-20): na planta em que nasce, o pilar só apoia viga se não
    nascer em viga ou laje; pilar que nasce em viga (transição) carrega a viga, não a apoia."""
    faixa = extensao_vertical(edificio, pilar)
    if faixa is None or not faixa[0] - pg.TOL <= pavimento.cota <= faixa[1] + pg.TOL:
        return False
    na_base = abs(pavimento.cota - faixa[0]) <= pg.TOL
    return not (na_base and pilar.nasce_em in ("Viga", "Laje")) or pendura_a_viga(pilar)


def pendura_a_viga(pilar: Pilar) -> bool:
    """D-3853: o pilar que trabalha à tração (TRACAO ou TIRANTE do LDF do TQS) e nasce em viga: a viga de baixo se
    apoia nele, e a de cima, em que ele morre, o recebe (D-1624/D-1847)."""
    return pilar.nasce_em == "Viga" and pilar.trabalho in (TRABALHO_PILAR[1], TRABALHO_PILAR[3])


def so_compatibiliza(pavimento, pilar: Pilar) -> bool:
    """D-3133/D-3852: o pilar de compatibilização não apoia a planta em que morre, a não ser que uma viga dela o tenha
    como apoio escolhido (`Viga.apoios`), como no TQS: no LDF da OBRA-3 remontada a V312 e a V315 listam «34P108» e a
    grelha apoia nele; na OBRA-13 a V207 o recebe («16RP901») e a grelha não apoia. Quem chama confere que ele morre ali."""
    return pilar.trabalho == TRABALHO_PILAR[2] and not any(pilar.id in (v.apoios or ()) for v in pavimento.vigas)


def validar_relacoes(edificio, base: str) -> list:
    """IDs presentes e relações apontando para elementos existentes, do tipo certo e da
    planta certa (H.1)."""
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    # ID repetido é acusado no projeto inteiro (Projeto.todos_os_ids); aqui, só o ID vazio
    pares = [(pl.id, f"{base}.pilares[{k}]") for k, pl in enumerate(edificio.pilares)]
    for k, pav in enumerate(edificio.pavimentos):
        for nome_lista in ("vigas", "lajes", "aberturas", "bordos", "desenhos", "furos_viga", "volumetria", "escadas",
                           "blocos", "sapatas", "tubuloes", "vigas_alavanca", "consolos"):
            pares += [(x.id, f"{base}.pavimentos[{k}].{nome_lista}[{j}]") for j, x in enumerate(getattr(pav, nome_lista))]
    for ident, caminho in pares:
        if not isinstance(ident, str) or not ident:
            p.append(Problema(ERRO, f"{caminho}.id", f"{edificio.nome}: elemento sem ID."))
    # revisão: inteiro ≥ 0 (H.1)
    elementos = [(x, f"{base}.pilares[{k}]") for k, x in enumerate(edificio.pilares)]
    for k, pav in enumerate(edificio.pavimentos):
        for nome_lista in ("vigas", "lajes", "aberturas", "bordos", "desenhos", "furos_viga", "volumetria", "escadas",
                           "blocos", "sapatas", "tubuloes", "vigas_alavanca", "consolos"):
            elementos += [(x, f"{base}.pavimentos[{k}].{nome_lista}[{j}]") for j, x in enumerate(getattr(pav, nome_lista))]
    for x, caminho in elementos:
        if not isinstance(x.revisao, int) or isinstance(x.revisao, bool) or x.revisao < 0:
            p.append(Problema(ERRO, f"{caminho}.revisao", f"{x.nome}: revisão deve ser inteiro ≥ 0."))
    # referências malformadas (arquivo editado à mão): acusar em vez de quebrar
    def _lista_de_ids(valor) -> bool:
        return isinstance(valor, list) and all(isinstance(i, str) for i in valor)
    malformado = False
    for k, pav in enumerate(edificio.pavimentos):
        bp = f"{base}.pavimentos[{k}]"
        for j, viga in enumerate(pav.vigas):
            if not _lista_de_ids(viga.apoios):
                p.append(Problema(ERRO, f"{bp}.vigas[{j}].apoios", f"{viga.nome}: apoios inválidos."))
                malformado = True
        for j, laje in enumerate(pav.lajes):
            if not _lista_de_ids(laje.vigas_contorno):
                p.append(Problema(ERRO, f"{bp}.lajes[{j}].vigas_contorno", f"{laje.nome}: vigas do contorno inválidas."))
                malformado = True
        for j, abertura in enumerate(pav.aberturas):
            if not isinstance(abertura.laje_id, str):
                p.append(Problema(ERRO, f"{bp}.aberturas[{j}].laje_id", f"{abertura.nome}: laje inválida."))
                malformado = True
    if malformado or any(not isinstance(i, str) for i, _ in pares):
        return p
    pilares = {pl.id: pl for pl in edificio.pilares}
    # I4 (11/12/2026): `problemas_poligono` uma vez por polígono nesta conferência (o contorno da laje era refeito para
    # cada abertura dela); a chave é o objeto da lista, guardado junto para o endereço não ser reaproveitado
    memo_poligonos: dict[int, tuple] = {}

    def problemas_de(poligono):
        par = memo_poligonos.get(id(poligono))
        if par is None or par[0] is not poligono:
            par = memo_poligonos[id(poligono)] = (poligono, pg.problemas_poligono(poligono))
        return par[1]
    memo_validos: dict[int, tuple] = {}

    def validos(pontos) -> bool:
        """MS.3 (11/12/2026): `_pontos_validos` uma vez por lista nesta conferência (o contorno da laje, com milhares
        de pontos na nervurada, era conferido de novo para cada abertura dela); guardada junto, como em `problemas_de`."""
        par = memo_validos.get(id(pontos))
        if par is None or par[0] is not pontos:
            par = memo_validos[id(pontos)] = (pontos, _pontos_validos(pontos))
        return par[1]
    for k, pav in enumerate(edificio.pavimentos):
        bp = f"{base}.pavimentos[{k}]"
        vigas = {v.id: v for v in pav.vigas}
        bordos = {b.id for b in pav.bordos}      # J.2f: o fechamento de bordo também é lado do contorno da laje
        lajes = {lj.id: lj for lj in pav.lajes}
        for j, viga in enumerate(pav.vigas):
            bv = f"{bp}.vigas[{j}].apoios"
            if len(set(viga.apoios)) != len(viga.apoios):
                p.append(Problema(ERRO, bv, f"{viga.nome}: apoio repetido."))
            for ident in viga.apoios:
                if ident == viga.id:
                    p.append(Problema(ERRO, bv, f"{viga.nome}: a viga não pode apoiar em si mesma."))
                elif ident in vigas:
                    if viga.id in vigas[ident].apoios:   # J.2c: apoio mútuo, cada viga recortaria a outra
                        p.append(Problema(AVISO, bv, f"{viga.nome}: apoio mútuo com {vigas[ident].nome}; escolha "
                                                     f"qual viga apoia em qual."))
                    continue
                elif ident in pilares:
                    if not pilar_alcanca(edificio, pilares[ident], pav):
                        p.append(Problema(ERRO, bv, f"{viga.nome}: o pilar {pilares[ident].nome} não chega à "
                                                    f"planta {pav.nome}."))
                else:
                    p.append(Problema(ERRO, bv, f"{viga.nome}: apoio inexistente nesta planta ({ident or 'vazio'})."))
        for j, laje in enumerate(pav.lajes):
            bl = f"{bp}.lajes[{j}].vigas_contorno"
            if len(set(laje.vigas_contorno)) != len(laje.vigas_contorno):
                p.append(Problema(ERRO, bl, f"{laje.nome}: viga do contorno repetida."))
            for ident in laje.vigas_contorno:
                if ident not in vigas and ident not in bordos:
                    p.append(Problema(ERRO, bl, f"{laje.nome}: viga do contorno inexistente nesta planta "
                                                f"({ident or 'vazio'})."))
        if pav.aberturas:
            p += _relacoes_das_aberturas(edificio, pav, bp, lajes, validos, problemas_de)
    p += _consistencia_geometrica(edificio, base)
    return p


# MS.3 (11/12/2026, modelador sem travar): as aberturas de cada planta (dentro da laje, sem furo nem outra abertura por
# cima; par a par) guardadas pelo valor do que a conferência lê (as lajes e as aberturas da planta, `assinaturas`) e
# pelo caminho (os dois últimos valores de cada planta, `MemoPeloValor`).
_MEMO_ABERTURAS = None


def _relacoes_das_aberturas(edificio, pav, bp: str, lajes: dict, validos, problemas_de) -> list:
    global _MEMO_ABERTURAS
    from estructo.modelo.assinaturas import MemoPeloValor, assinaturas
    if _MEMO_ABERTURAS is None:
        _MEMO_ABERTURAS = MemoPeloValor()
    chave = (assinaturas(pav.lajes), assinaturas(pav.aberturas), bp)
    achou, guardado = _MEMO_ABERTURAS.achar(pav.id, chave)
    if achou:
        return guardado
    from estructo.modelo import ERRO, Problema
    p: list = []
    for j, abertura in enumerate(pav.aberturas):
        ba = f"{bp}.aberturas[{j}].laje_id"
        laje = lajes.get(abertura.laje_id)
        if laje is None:
            p.append(Problema(ERRO, ba, f"{abertura.nome}: laje inexistente nesta planta "
                                        f"({abertura.laje_id or 'vazio'})."))
        elif (validos(abertura.contorno) and validos(laje.contorno)
              and not problemas_de(abertura.contorno) and not problemas_de(laje.contorno)):
            if not pg.contido_estritamente(abertura.contorno, laje.contorno):
                p.append(Problema(ERRO, ba, f"{abertura.nome}: sai do contorno da laje {laje.nome} ou encosta nele."))
            elif any(validos(f) and not problemas_de(f) and pg.se_sobrepoem(abertura.contorno, f)
                     for f in laje.furos):
                p.append(Problema(ERRO, ba, f"{abertura.nome}: se sobrepõe a um furo da laje {laje.nome}."))
            else:
                for outra in pav.aberturas[:j]:
                    if (outra.laje_id == laje.id and validos(outra.contorno)
                            and not problemas_de(outra.contorno)
                            and pg.se_sobrepoem(abertura.contorno, outra.contorno)):
                        p.append(Problema(ERRO, ba, f"{abertura.nome}: se sobrepõe à abertura {outra.nome}."))
                        break
    _MEMO_ABERTURAS.guardar(pav.id, chave, p)
    return p


def _consistencia_geometrica(edificio, base: str) -> list:
    """Regras C-01 a C-06 da planta (pedidos de 10/11/2026 00h05 e 00h07; J.6; `consistencia_planta`). C-01 a C-05
    são erros: impedem o processamento; o comando que cria C-01 a C-03 é recusado (C-04 e C-05 ficam lançados,
    `comandos.ERROS_QUE_NAO_RECUSAM`). C-06 é aviso. A C-07 (laje aberta) já é aviso da laje."""
    from estructo.modelo import AVISO, ERRO, Problema
    from estructo.modelo import consistencia_planta as cp
    indices = {pav.id: k for k, pav in enumerate(edificio.pavimentos)}
    grupo = {"C-01": "pilares", "C-02": "vigas", "C-03": "lajes", "C-04": "vigas", "C-05": "pilares", "C-06": "vigas", "C-08": "lajes",
             "C-09": "escadas", "C-10": "escadas", "C-11": "escadas",   # K.10f: apoios da escada por tipo
             "C-12": "pilares"}   # VI.4: pilar nascendo em laje fora do modelo VI
    p: list = []
    for m in cp.ocorrencias(edificio):
        if m.codigo not in grupo:
            continue
        p.append(Problema(ERRO if m.severidade == cp.ERRO_C else AVISO,
                          f"{base}.pavimentos[{indices[m.pavimento_id]}].consistencia.{grupo[m.codigo]}",
                          m.mensagem, chave=m.chave))
    return p


# --- H.1: contrato PhysicalElement (PLANEJAMENTO 8.2) -------------------------------------------
@dataclass(frozen=True)
class ElementoFisico:
    """Vista uniforme de um elemento físico: ID, revisão, tipo, plantas, geometria, material,
    seção e relações (papel, ID). `objeto` é o dado editável de origem."""
    id: str
    revisao: int
    tipo: str                                        # um de TIPOS_ELEMENTO
    nome: str
    pavimento_ids: tuple[str, ...]                   # pilar: todas as plantas; demais: a sua
    geometria: tuple                                 # pilar: ((x, y),); viga: eixo; abertura: contorno;
    #                                                 laje: (contorno, (furo, ...), rebaixo)
    material: tuple[float | None, ...]               # fck (MPa) efetivo por planta; abertura: (None,)
    secao: tuple                                     # pilar: ((b, h, polígono, abas), ...) por planta; viga: (b, h); laje: (espessura,)
    relacoes: tuple[tuple[str, str], ...]            # (papel, id)
    objeto: Any = field(compare=False, repr=False, default=None)


def elementos_fisicos(edificio, aponta_para: str | None = None) -> list[ElementoFisico]:
    """Os elementos físicos do edifício, na ordem de sempre. IU.F110 (15/12/2026, comandos ≤ 50 ms): com
    `aponta_para`, só os que têm uma relação (fora «nasce_em» e «morre_em») com esse id, na mesma ordem, sem montar os
    outros (`dependentes` montava o edifício inteiro, duas vezes por viga apagada: ~4 ms no OBRA-7)."""
    saida: list[ElementoFisico] = []

    def fica(relacoes) -> bool:
        return aponta_para is None or any(alvo == aponta_para for papel, alvo in relacoes
                                          if papel not in ("nasce_em", "morre_em"))
    from estructo.modelo.pre_moldado import fck_final_da_peca
    por_id = {pv.id: pv for pv in edificio.pavimentos}
    for pilar in edificio.pilares if aponta_para is None else ():     # o pilar só tem «nasce_em» e «morre_em»
        plantas = tuple(lc.pavimento_id for lc in pilar.lances)
        fck = fck_final_da_peca(edificio, pilar, "Pilar") or pilar.fck
        fcks = tuple(fck if fck is not None
                     else (edificio.fck_do_pavimento(por_id[i], pilares=True) if i in por_id else None)
                     for i in plantas)
        relacoes = (("nasce_em", pilar.nasce_pavimento_id), ("morre_em", pilar.morre_pavimento_id))
        saida.append(ElementoFisico(pilar.id, pilar.revisao, "Pilar", pilar.nome, plantas, ((pilar.x, pilar.y),),
                                    fcks, tuple((lc.b, lc.h, tuple(lc.poligono or ()), tuple(lc.abas or ())) for lc in pilar.lances),
                                    relacoes, pilar))
    if aponta_para is None:                             # MET.20c
        from estructo.modelo.barras_metalicas import pavimento_da_barra, posicao_de
        saida += [ElementoFisico(b.id, b.revisao, "BarraMetalica", b.nome, (pavimento_da_barra(edificio, b),), (b.inicio, b.fim),
                                 (None,), (b.perfil, b.angulo, *posicao_de(b)), (), b) for b in getattr(edificio, "barras_metalicas", ())]
        from estructo.modelo.pecas_soldadas import pavimento_de          # MET.25
        saida += [ElementoFisico(c.id, c.revisao, "ChapaMetalica", c.nome, (pavimento_de(edificio, c),), tuple(c.ponto(x, y) for x, y in c.contorno),
                                 (None,), (c.espessura,), (), c) for c in getattr(edificio, "chapas_metalicas", ())]
        saida += [ElementoFisico(p.id, p.revisao, "ParafusosMetalicos", p.nome, (pavimento_de(edificio, p),), tuple(p.lugares),
                                 (None,), (p.diametro,), (), p) for p in getattr(edificio, "parafusos_metalicos", ())]
    for pav in edificio.pavimentos:
        fck_guardado: list = []

        def fck_pav(pav=pav, guardado=fck_guardado):
            if not guardado:
                guardado.append(edificio.fck_do_pavimento(pav))
            return guardado[0]
        for viga in pav.vigas:
            relacoes = tuple(("apoio", i) for i in viga.apoios)
            if fica(relacoes):
                saida.append(ElementoFisico(viga.id, viga.revisao, "Viga", viga.nome, (pav.id,), tuple(viga.pontos),
                                            (fck_final_da_peca(edificio, viga, "Viga") or fck_pav(),), (viga.b, viga.h), relacoes, viga))
        for laje in pav.lajes:
            relacoes = tuple(("viga_contorno", i) for i in laje.vigas_contorno)
            if not fica(relacoes):
                continue
            geometria = (tuple(laje.contorno), tuple(tuple(f) for f in laje.furos), laje.rebaixo)
            saida.append(ElementoFisico(laje.id, laje.revisao, "Laje", laje.nome, (pav.id,), geometria,
                                        (fck_pav(),), (laje.espessura,), relacoes, laje))
        for abertura in pav.aberturas:
            relacoes = (("laje", abertura.laje_id),)
            if fica(relacoes):
                saida.append(ElementoFisico(abertura.id, abertura.revisao, "Abertura", abertura.nome, (pav.id,),
                                            tuple(abertura.contorno), (None,), (), relacoes, abertura))
        for furo in pav.furos_viga:                   # J.3b: hospedado na viga
            relacoes = (("viga", furo.viga_id),)
            if fica(relacoes):
                saida.append(ElementoFisico(furo.id, furo.revisao, "FuroViga", furo.nome, (pav.id,),
                                            (furo.posicao, furo.formato, furo.largura, furo.altura, furo.referencia,
                                             furo.distancia), (None,), (), relacoes, furo))
        for consolo in getattr(pav, "consolos", ()):  # P.12e1c: hospedado no pilar ou na viga
            relacoes = (("hospedeiro", consolo.hospedeiro_id), ("familia", consolo.familia_id))
            if fica(relacoes):
                saida.append(ElementoFisico(consolo.id, consolo.revisao, "Consolo", consolo.nome, (pav.id,),
                                            (consolo.rebaixo, consolo.direcao, consolo.afastamento, consolo.posicao,
                                             consolo.lado), (None,), (), relacoes, consolo))
        for bordo in pav.bordos if aponta_para is None else ():    # J.2f: sem seção nem material; só a linha
            saida.append(ElementoFisico(bordo.id, bordo.revisao, "FechamentoBordo", bordo.nome, (pav.id,),
                                        tuple(bordo.pontos), (None,), (), (), bordo))
        for bloco in getattr(pav, "blocos", ()):       # Q.2b: o bloco aponta os pilares que nascem nele
            pilares_b = bloco.pilares if isinstance(bloco.pilares, list) else []
            relacoes = tuple(("pilar", i) for i in pilares_b)
            if not fica(relacoes):
                continue
            fck_b = bloco.fck if bloco.fck is not None else edificio.fck_fundacoes
            saida.append(ElementoFisico(bloco.id, bloco.revisao, "BlocoEstacas", bloco.nome, (pav.id,),
                                        (bloco.origem, bloco.angulo, tuple(
                                            tuple(q) if isinstance(q, (list, tuple)) else q
                                            for q in (bloco.contorno if isinstance(bloco.contorno, list) else ()))),
                                        (fck_b,), (bloco.altura,), relacoes, bloco))
        for sapata in getattr(pav, "sapatas", ()):     # P.6i1: como o bloco
            pilares_s = sapata.pilares if isinstance(sapata.pilares, list) else []
            relacoes = tuple(("pilar", i) for i in pilares_s)
            if not fica(relacoes):
                continue
            fck_s = sapata.fck if sapata.fck is not None else edificio.fck_fundacoes
            saida.append(ElementoFisico(sapata.id, sapata.revisao, "Sapata", sapata.nome, (pav.id,),
                                        (sapata.origem, sapata.angulo, tuple(
                                            tuple(q) if isinstance(q, (list, tuple)) else q
                                            for q in (sapata.contorno if isinstance(sapata.contorno, list) else ()))),
                                        (fck_s,), (sapata.altura, sapata.altura_borda), relacoes, sapata))
        for tubulao in getattr(pav, "tubuloes", ()):
            relacoes = tuple(("pilar", i) for i in (tubulao.pilares if isinstance(tubulao.pilares, list) else []))
            if not fica(relacoes):
                continue
            fck_t = tubulao.fck if tubulao.fck is not None else edificio.fck_fundacoes
            saida.append(ElementoFisico(tubulao.id, tubulao.revisao, "Tubulao", tubulao.nome, (pav.id,), (tubulao.origem, tubulao.angulo),
                                        (fck_t,), (tubulao.fuste, tubulao.base, tubulao.comprimento, tubulao.altura_base, tubulao.rodape),
                                        relacoes, tubulao))
        for va in getattr(pav, "vigas_alavanca", ()):
            relacoes = (("sapata", va.sapata_divisa), ("equilibrio", va.equilibrio))
            if fica(relacoes):
                saida.append(ElementoFisico(va.id, va.revisao, "VigaAlavanca", va.nome, (pav.id,), (),
                                            (edificio.fck_fundacoes,), (va.b, va.h), relacoes, va))
    return saida


def indice_por_id(edificio) -> dict[str, ElementoFisico]:
    return {e.id: e for e in elementos_fisicos(edificio)}


def dependentes(edificio, ident: str) -> list[ElementoFisico]:
    """Elementos que apontam para `ident` (vigas apoiadas, lajes contornadas por vigas ou bordos, aberturas hospedadas).
    O H.2 usa para recusar ou propagar a remoção."""
    return elementos_fisicos(edificio, aponta_para=ident)


def validar_escada(e: Escada, base: str) -> list:
    """K.9b1 (D-115): linha de subida com dois pontos distintos; largura, espessura, espelho e piso finitos e positivos;
    o topo acima do pé; os espelhos fecham o desnível (n = desnível / espelho inteiro, a 5 mm); o comprimento da linha
    diferente de (n − 1) pisos é só aviso (o último espelho sobe para o piso de chegada)."""
    from estructo.modelo import AVISO, ERRO, Problema
    from estructo.modelo import escadas
    p: list = []
    nome = e.nome or "Escada"
    pts = e.pontos if isinstance(e.pontos, list) else []
    if len(pts) != 2 or not all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(c) for c in q)
                                for q in pts) or math.dist(pts[0], pts[1]) <= 1e-6:
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a linha de subida precisa de dois pontos distintos."))
    for campo, rotulo in (("largura", "largura"), ("espessura", "espessura"), ("espelho", "espelho"), ("piso", "piso")):
        if not _positivo(getattr(e, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser número positivo."))
    if not (_finito(e.desnivel_inicio) and _finito(e.desnivel_fim)):
        p.append(Problema(ERRO, f"{base}.desnivel_inicio", f"{nome}: desníveis do pé e do topo inválidos."))
    elif e.desnivel_inicio - e.desnivel_fim <= 1e-6:
        p.append(Problema(ERRO, f"{base}.desnivel_fim", f"{nome}: o topo tem de ficar acima do pé (desnível do pé "
                                                         "maior que o do topo)."))
    elif getattr(e, "tipo", "Lisa") not in TIPOS_ESCADA:
        p.append(Problema(ERRO, f"{base}.tipo", f"{nome}: tipo de escada desconhecido ({e.tipo})."))
    elif e.tipo in TIPOS_ESCADA_GIRO:                      # K.9d4
        from estructo.modelo import escadas_giro
        if not p:
            p.extend(Problema(ERRO, f"{base}.{campo}", f"{nome}: {texto}.") for campo, texto in escadas_giro.problemas(e))
    elif e.tipo in ("Espinha de peixe", "Balanço") and not (_positivo(e.viga_b) and _positivo(e.viga_h)):
        p.append(Problema(ERRO, f"{base}.viga_b", f"{nome}: a viga da escada precisa de b e h positivos."))
    elif e.tipo == "Plissada" and _positivo(e.espessura) and e.espessura < ESPESSURA_MINIMA_PLISSADA - 1e-9:
        p.append(Problema(ERRO, f"{base}.espessura", f"{nome}: a escada plissada precisa de pelo menos "
                                                      f"{ESPESSURA_MINIMA_PLISSADA * 100:g} cm de espessura."))
    elif e.tipo == "Balanço" and e.lado_viga not in LADOS_VIGA_ESCADA:
        p.append(Problema(ERRO, f"{base}.lado_viga", f"{nome}: lado da viga deve ser Esquerdo ou Direito."))
    elif getattr(e, "degraus_com_espelho", None) not in (None, True, False):
        p.append(Problema(ERRO, f"{base}.degraus_com_espelho", f"{nome}: degraus com espelho deve ser sim, não ou o "
                                                                "padrão do tipo."))
    elif not all(_finito(getattr(e, c, 0.0)) for c in ("viga_desnivel_inicio", "viga_desnivel_fim")):
        campo = "viga_desnivel_inicio" if not _finito(getattr(e, "viga_desnivel_inicio", 0.0)) else "viga_desnivel_fim"
        p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: os desníveis da viga devem ser números."))
    elif (e.tipo == "Espinha de peixe" and (getattr(e, "viga_desnivel_inicio", 0.0) or getattr(e, "viga_desnivel_fim", 0.0))
          and (escadas.com_espelho(e) or min(escadas.desniveis_da_viga(e)) < -1e-9)):
        # K.10m (revisão; D-274): na espinha a viga leva os degraus. Sem espelho, o desnível para baixo alonga a
        # ligação (trapézio); para cima a viga entraria nas placas. Com espelho (maciços) os degraus ficariam soltos
        p.append(Problema(ERRO, f"{base}.viga_desnivel_inicio", f"{nome}: na espinha de peixe o desnível da viga só "
                                                                 "vale para baixo e com degraus sem espelho (a ligação "
                                                                 "acompanha a viga)."))
    elif getattr(e, "patamar_altura", None) is not None and not (
            _positivo(e.patamar_altura) and _positivo(getattr(e, "patamar_comprimento", 0.0))
            and _positivo(getattr(e, "patamar_espessura", 0.0))):
        p.append(Problema(ERRO, f"{base}.patamar_altura", f"{nome}: altura, comprimento e espessura do patamar devem ser "
                                                           "números positivos."))
    elif getattr(e, "ajuste_piso", "Último") not in escadas.AJUSTES_PISO:
        p.append(Problema(ERRO, f"{base}.ajuste_piso", f"{nome}: o piso de ajuste deve ser o primeiro ou o último."))
    elif not (_finito(getattr(e, "posicao_degraus", 0.0)) and getattr(e, "posicao_degraus", 0.0) >= 0):
        p.append(Problema(ERRO, f"{base}.posicao_degraus", f"{nome}: a posição dos degraus em relação à viga deve ser "
                                                            "um número de 0 para cima."))
    elif not all(_finito(getattr(e, c, 0.0)) and getattr(e, c, 0.0) >= 0
                 for c in ("camada_degraus", "camada_pe", "camada_topo")):
        p.append(Problema(ERRO, f"{base}.camada_degraus", f"{nome}: as camadas devem ser números de 0 para cima."))
    elif _positivo(e.espelho):
        n = escadas.numero_de_espelhos(e)
        subida = escadas.subida_acabada(e)
        if n < 1 or abs(n * e.espelho - subida) > escadas.TOL_DESNIVEL:
            def v(x, casas):
                return f"{x:.{casas}f}".replace(".", ",")
            p.append(Problema(ERRO, f"{base}.espelho", f"{nome}: espelhos de {v(e.espelho * 100, 1)} cm não fecham o "
                                                        f"desnível acabado de {v(subida, 3)} m "
                                                        f"({v(subida / e.espelho, 2)} espelhos)."))
        elif getattr(e, "patamar_altura", None) is not None and (
                abs(round(e.patamar_altura / e.espelho) * e.espelho - e.patamar_altura) > escadas.TOL_DESNIVEL
                or escadas.indice_do_patamar(e) is None):
            def v2(x):
                return f"{x:.3f}".replace(".", ",")
            p.append(Problema(ERRO, f"{base}.patamar_altura", f"{nome}: o patamar a {v2(e.patamar_altura)} m não fica no "
                                                               f"topo de um degrau do lance (múltiplo do espelho, de "
                                                               f"{v2(e.espelho)} a {v2((n - 1) * e.espelho)} m)."))
        elif escadas.indice_do_patamar(e) is not None and e.patamar_comprimento < float(e.piso) - 1e-9:
            # revisão do K.10n: patamar mais curto que o piso não é patamar (e a laje sob ele afinaria)
            p.append(Problema(ERRO, f"{base}.patamar_comprimento", f"{nome}: o patamar precisa ser pelo menos do "
                                                                    "tamanho do piso."))
        elif (escadas.indice_do_patamar(e) is not None
              and escadas.comprimento(e) - e.patamar_comprimento < (n - 2) * 0.05):
            p.append(Problema(ERRO, f"{base}.patamar_comprimento", f"{nome}: a linha de subida não comporta o patamar e "
                                                                    f"os {n - 2} pisos."))
        elif n >= 2 and min(escadas.espelhos_de_concreto(e)) <= 1e-6:
            p.append(Problema(ERRO, f"{base}.camada_degraus", f"{nome}: com essas camadas o primeiro ou o último espelho "
                                                               "de concreto fica sem altura."))
        elif (not p and _positivo(e.piso) and n > 2 and abs(escadas.comprimento(e) - (n - 1) * e.piso) > escadas.TOL_PISO
              and escadas.ajuste_do_piso(e) is None):
            # K.10l: a sobra vai para o piso de ajuste; só avisa quando a linha não comporta os n − 2 pisos normais
            def vv(x, casas):
                return f"{x:.{casas}f}".replace(".", ",")
            p.append(Problema(AVISO, f"{base}.pontos", f"{nome}: linha de subida de {vv(escadas.comprimento(e), 3)} m não "
                                                        f"comporta {n - 2} pisos de {vv(e.piso * 100, 1)} cm e o de "
                                                        "ajuste; os pisos ficam divididos igualmente."))
    if (not any(x.severidade == ERRO for x in p) and e.tipo == "Balanço" and _positivo(e.espelho)
            and _positivo(e.piso) and escadas.altura_minima_da_viga(e) > float(e.viga_h) + 1e-9):
        def cm(v):
            return f"{v * 100:.1f}".replace(".", ",")
        p.append(Problema(AVISO, f"{base}.viga_h", f"{nome}: a viga de h = {cm(float(e.viga_h))} cm não comporta os "
                                                    f"degraus; altura aumentada para {cm(escadas.altura_da_viga(e))} cm."))
    if (not any(x.severidade == ERRO for x in p) and e.tipo == "Balanço"
            and max(escadas.desniveis_da_viga(e)) > float(getattr(e, "posicao_degraus", 0.0) or 0.0) + 1e-9):
        # D-274: o desnível para baixo maior que a posição dos degraus põe o topo da viga abaixo do topo deles
        p.append(Problema(AVISO, f"{base}.viga_desnivel_inicio", f"{nome}: com o desnível, o topo da viga fica abaixo "
                                                                  "do topo dos degraus em parte do lance."))
    if not any(x.severidade == ERRO for x in p) and _positivo(e.espelho) and _positivo(e.piso):
        blondel = 2 * e.espelho + e.piso
        if not BLONDEL_MIN - 1e-6 <= blondel <= BLONDEL_MAX + 1e-6:
            p.append(Problema(AVISO, f"{base}.piso", f"{nome}: conforto (Blondel) 2e + p = {blondel * 100:.1f} cm, fora "
                                                      f"de {BLONDEL_MIN * 100:g} a {BLONDEL_MAX * 100:g} cm."))
    p.extend(problemas_das_cargas(e, base, nome))
    return p


def nome_exibido(elemento) -> str:
    """O nome que as plantas e os detalhes mostram (cartão do Eng. Rodrigo, 09/12/2026, OBRA-3 R02): o título próprio
    do TQS quando há ('VP101' da V901, 'PB4' do P904), como as pranchas do escritório; senão o nome. O nome (número do
    LDF) continua sendo a chave da ponte com o TQS."""
    return (getattr(elemento, "titulo_tqs", "") or "").strip() or elemento.nome


def nomes_exibidos(edificio, pavimento=None) -> dict[str, str]:
    """{nome: título do TQS} dos pilares e vigas do edifício que têm título próprio (`nome_exibido`). Com `pavimento`,
    só as vigas dele: o número do LDF se repete entre plantas (V901 é a VP101 no Superior e a VP201 na Cobertura da
    OBRA-3; sem o pavimento a última ganhava e a VP101 saía como VP201 no detalhe, 09/12/2026)."""
    saida = {p.nome: nome_exibido(p) for p in getattr(edificio, "pilares", ()) or ()}
    pavs = [pavimento] if pavimento is not None else getattr(edificio, "pavimentos", ()) or ()
    for pav in pavs:
        saida.update({v.nome: nome_exibido(v) for v in getattr(pav, "vigas", ()) or ()})
    return {k: v for k, v in saida.items() if k != v}


# IU.F149: os elementos com os dados do TQS (`_CAMPOS_DE_DADOS`) copiados como os outros objetos do M3 (`_copia_funda`),
# com esses campos pela `copia_dos_dados`
# MT.2g: a laje e a fôrma dela também (a laje de painéis é copiada quatro vezes por comando)
for _classe in (Pilar, Viga, BlocoEstacas, Sapata, Laje, FormaNervura):
    assert "__deepcopy__" not in vars(_classe)
    _classe.__deepcopy__ = _copia_funda
del _classe
