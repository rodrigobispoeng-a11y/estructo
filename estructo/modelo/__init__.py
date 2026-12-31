"""Modelo de domínio mínimo do Estructo (C.1). Sem Qt.

Unidades internas do ADR-0001: m, kN, kPa, MPa, rad. IDs persistentes (UUID) que nunca mudam
depois de criados. `Projeto.revisao` sobe a cada alteração registrada. A validação devolve uma
lista de problemas e não impede salvar: um projeto incompleto pode ser salvo, identificado como tal.
"""
from __future__ import annotations

import math
from collections import Counter
import re
from dataclasses import dataclass, field
from typing import Any

from estructo.geometria.secoes import SecaoInvalida, validar_parametros
from estructo.modelo.anotacoes import Anotacao, validar_anotacao
from estructo.modelo.documentos_sob_demanda import ids_dos_documentos
from estructo.modelo.modelos_ifc import ModeloIFC, validar_modelo_ifc
from estructo.modelo.barras_metalicas import BarraMetalica, validar_barra
from estructo.modelo.conjuntos_metalicos import ConjuntoMetalico, validar_conjuntos
from estructo.modelo.pecas_detalhadas import DetalhamentoMetalico, validar_detalhamentos
from estructo.modelo.pecas_soldadas import ChapaMetalica, ParafusosMetalicos, SoldaMetalica
from estructo.modelo.ligacoes_modelo import LigacaoMetalica, validar_ligacoes
from estructo.modelo.casos_ignorados import CasoIgnorado, validar_casos_ignorados
from estructo.modelo.ligacoes_projeto import LigacaoDeProjeto, validar_ligacoes_de_projeto
from estructo.modelo.marcas_fixas import NumeracaoMetalica, validar_numeracao
from estructo.modelo.lotes_aco import OrganizacaoMetalica, validar_organizacao
from estructo.modelo.pecas_soldadas import validar_todos as validar_pecas_soldadas
from estructo.modelo.nos_metalicos import NoMetalico, validar_no
from estructo.modelo.cargas_3d import CargaDePlano, validar_carga_de_plano
from estructo.modelo.caixas_corte import CaixaSalva, validar_caixas
from estructo.modelo.vistas_salvas import VistaSalva, validar_vistas
from estructo.modelo.vistas_desenho import VistaDesenho, validar_vistas_de_desenho
from estructo.modelo.vistas_trabalho import VistaTrabalho, validar_vistas_de_trabalho
from estructo.modelo.organizador import GrupoOrganizador, validar_grupos
from estructo.modelo.emissao import Folha, VistaFolha, validar_folha, validar_vista
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
from estructo.modelo.registro_processamento import RegistroProcessamento, validar_registro
from estructo.modelo.vento import Vento, validar_vento
from estructo.modelo.empuxo import Empuxo, validar_empuxo
from estructo.modelo.pre_moldado import TIPOS_ESTRUTURA, PreMoldado, ligar_funcionalidade  # noqa: F401
from estructo.modelo.volumetria import ObjetoVolumetria   # noqa: F401 (reexportado)
from estructo.modelo.elementos import Sapata, Tubulao, VigaAlavanca   # noqa: F401 (reexportados; P.6i1)
from estructo.modelo.elementos import AlinhamentoAlvenaria  # noqa: F401 (reexportado; D-724)
from estructo.modelo.elementos import Abertura, BlocoEstacas, CargaCobertura, CargaEmpuxo, CargaPontual, CargaReservatorio, ImpactoPilar, CotagemPlanta, DesenhoPlanta, Eixo, Escada, GrupoTitulosPlanta, FechamentoBordo, FuroViga, Laje, LancePilar, Pilar, Viga   # noqa: F401 (reexportados)
from estructo.modelo.muros import Muro   # noqa: F401 (reexportado; P.6c1)
from estructo.modelo.cortinas import CortinaEstacas   # noqa: F401 (reexportado; P.6h1)
from estructo.modelo.consolos import (Consolo, FamiliaConsolo,   # noqa: F401 (reexportados; P.12e1c)
                                      validar_consolo, validar_familias)
from estructo.modelo.piscinas import Parede, Piscina   # noqa: F401 (reexportado; PS.3)
from estructo.modelo.sondagens import Sondagem   # noqa: F401 (reexportado; P.17f)
from estructo.modelo.casos_carga import CasoCarga   # noqa: F401 (reexportado; D-460)
from estructo.modelo.titulos import PadraoTitulo, padroes_iniciais
from estructo.vistas import ModeloVista, modelos_iniciais, validar_modelos
from estructo.estilo3d import EstiloVisualizacao
from estructo.estilo_planta import EstiloPlanta
from estructo.criterios import POR_CHAVE as POR_CHAVE_CRITERIO
from estructo.funcionalidades import OBRIGATORIAS as FUNCIONALIDADES_OBRIGATORIAS
from estructo.funcionalidades import PADRAO_PROJETO_NOVO as PADRAO_FUNCIONALIDADES
from estructo.funcionalidades import POR_CHAVE as POR_CHAVE_FUNCIONALIDADE

ERRO, AVISO = "erro", "aviso"

# De baixo para cima. Tipos novos pedidos pelo Eng. Rodrigo em 08/11/2026.
TIPOS_PAVIMENTO = ("Fundação", "Subsolo", "Garagem", "Térreo", "Sobressolo", "Primeiro", "Mezanino", "Tipo", "Penthouse", "Ático",
                   "Barrilete", "Casa de Máquinas", "Reservatório", "Cobertura", "Outro")
FUNDACAO_PADRAO = (-1.0, 1.0)   # m: cota da Fundação criada com o edifício e a distância dela ao pavimento de cima
# Uso do edifício: lista fechada (pedido do Eng. Rodrigo, 07/11/2026). Alimenta a auditoria
# (estructo.auditoria): uso × cargas declaradas, vento etc. Classes de uso conforme NBR 6120.
USOS_EDIFICIO = ("Residencial", "Comercial (lojas)", "Escritórios", "Garagem e estacionamento", "Hoteleiro",
                 "Hospitalar", "Escolar", "Industrial", "Auditório ou templo", "Misto (residencial e comercial)",
                 # funções especiais (TIP-01, D.2O.4): também pedem um edifício, com etapa própria (G13)
                 "Muro de arrimo / contenções", "Somente protensão de vigas isoladas")
USO_MURO, USO_PROTENSAO_ISOLADA = USOS_EDIFICIO[-2:]
USOS_ESPECIAIS = (USO_MURO, USO_PROTENSAO_ISOLADA)
# Tipo de fundação do edifício: muda o corte esquemático e, depois, o detalhamento (G10A).
# Pedido de 09/11/2026: "Não definido" (padrão, sem desenho no corte) e "Radier" acrescentados.
FUNDACAO_NAO_DEFINIDA = "Não definido"
TIPOS_FUNDACAO = (FUNDACAO_NAO_DEFINIDA, "Blocos sobre estacas", "Sapatas", "Radier")
# Modelo estrutural de análise (nomes do TQS, PLANEJAMENTO 12): IV = pórtico de vigas e pilares com
# grelhas nos pavimentos; VI = vigas, pilares e lajes no pórtico espacial.
MODELOS_ESTRUTURAIS = ("IV", "VI")
DESCRICAO_MODELO = {
    "IV": "Modelo IV: vigas e pilares no pórtico espacial; lajes nas grelhas dos pavimentos",
    "VI": "Modelo VI: vigas, pilares e lajes no pórtico espacial",
}
# O que cada modelo significa (texto da janela Dados do edifício, pedido de 09/11/2026)
EXPLICACAO_MODELO = {
    "IV": ("O pórtico espacial tem só as vigas e os pilares e recebe as ações verticais e as horizontais "
           "(vento e desaprumo). As lajes de cada pavimento são analisadas à parte, como grelhas, e as "
           "reações delas chegam às vigas como carga. As lajes não contribuem para a rigidez lateral."),
    "VI": ("Vigas, pilares e lajes entram juntos no mesmo pórtico espacial; as lajes, discretizadas em "
           "barras, trabalham com o resto da estrutura nas ações verticais e horizontais e contribuem para "
           "a rigidez do conjunto. É mais completo e mais pesado; indicado quando as lajes participam do "
           "contraventamento (por exemplo, lajes lisas)."),
}
# Classes de concreto estrutural, NBR 8953 / NBR 6118 8.2.1 (C20 a C90). Sem C50–C55 intermediário.
CLASSES_FCK = (20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 55.0, 60.0, 70.0, 80.0, 90.0)
TIPOS_MATERIAL = ("concreto", "aço passivo", "aço ativo")
FORMAS_SECAO = ("retangular", "T", "L", "circular")
AGREGADOS = ("basalto ou diabásio", "granito ou gnaisse", "calcário", "arenito")   # NBR 6118:2014 8.2.8
# Perfil padrão: NBR 6118:2023 com a emenda de 2026 (decisão do Eng. Rodrigo, DUVIDAS D-10).
PERFIS_NORMA = ("NBR 6118:2023 + Emenda 2026", "NBR 6118:2014 (só validação)")
# Nomes antigos gravados em projetos provisórios → nome atual (D.0).
NOMES_ANTIGOS_NORMA = {"NBR 6118:2026": PERFIS_NORMA[0]}


def novo_id() -> str:
    from estructo.modelo.ids import novo_id as _novo
    return _novo()


@dataclass(frozen=True)
class Problema:
    severidade: str
    caminho: str      # ex.: "edificios[0].pavimentos[2].altura"
    mensagem: str
    chave: str = field(default="", compare=False)   # identidade estável (por ID) para o Historico; vazio: a mensagem


@dataclass
class Obra:
    nome: str = ""
    cliente: str = ""
    cidade: str = ""
    uf: str = ""
    endereco: str = ""
    autores: list[str] = field(default_factory=list)      # «Nome | CREA …» (o registro sai embaixo do nome no carimbo)
    # pedido de 21/11/2026: mais de um cliente, cada um «Nome | CPF/CNPJ»; `cliente` continua sendo o nome do primeiro
    # (documento antigo, só com `cliente`, abre com a lista de um nome)
    clientes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.clientes and self.cliente.strip():
            self.clientes = [self.cliente.strip()]

    def __setattr__(self, nome: str, valor) -> None:
        """`cliente` e `clientes` andam juntos: a lista manda no nome do primeiro; trocar o `cliente` troca o nome do
        primeiro da lista e mantém o CPF/CNPJ dele."""
        from estructo.modelo.obra import juntar, separar
        if nome == "clientes":
            valor = list(valor or [])
            if valor or "clientes" in self.__dict__:      # no __init__, lista vazia deixa o `cliente` do documento antigo
                object.__setattr__(self, "cliente", separar(valor[0])[0] if valor else "")
        elif nome == "cliente" and "clientes" in self.__dict__:
            lista = list(self.__dict__["clientes"])
            if lista:
                lista[0] = juntar(str(valor), separar(lista[0])[1])
            elif str(valor).strip():
                lista = [str(valor).strip()]
            if not str(valor).strip() and lista:
                lista = lista[1:]
            object.__setattr__(self, "clientes", lista)
            valor = separar(lista[0])[0] if lista else ""
        object.__setattr__(self, nome, valor)


@dataclass
class CortePlanta:
    """Corte rebatido desenhado na planta (J.1c, PLA-10): alinhamento a → b (m) e o título (letra). É desenho: fica
    fora das assinaturas do modelo (`processamento.CAMPOS_DE_DESENHO`)."""
    titulo: str = "A"
    a: tuple[float, float] = (0.0, 0.0)
    b: tuple[float, float] = (1.0, 0.0)
    tipo: str = "local"        # "local": viga e trecho de laje, sobre a planta; "completo": pavimento inteiro, abaixo
    #                            da planta; "edificio": só a linha e a letra (em Edificio.cortes, todas as plantas)
    profundidade: float = 0.0  # m, profundidade da vista além do plano de corte, para o lado esquerdo de a → b
    #                            (caixa de escopo dos cortes "completo" e "edificio"; o "local" usa 0)
    id: str = field(default_factory=novo_id)


@dataclass
class NivelAuxiliar:
    """K.9a (D-112): nível auxiliar da planta, como o PAX do TQS (patamar de escada e a viga que o apoia a meia
    altura). `desnivel` em m, positivo para baixo do nível da planta, na convenção do DFS da viga e do rebaixo da laje.
    Laje e viga apontam o nível pelo `numero` (`nivel_auxiliar`; 0 = no nível da planta)."""
    numero: int = 1
    desnivel: float = 1.0
    nome: str = ""
    id: str = field(default_factory=novo_id)


@dataclass
class Pavimento:
    nome: str = ""
    cota: float = 0.0          # m, cota estrutural do piso
    # m, pé-direito: distância ATÉ O PAVIMENTO DE BAIXO, como no TQS (pedido do Eng. Rodrigo, 26/11/2026: a planta de
    # fôrmas é uma vista inferior, então o pé-direito do térreo é a distância da fundação ao térreo e o da fundação,
    # que não tem pavimento abaixo, é zero). No pavimento que se repete é também a distância entre as repetições.
    # Antes de 26/11/2026 o campo era `altura`, até o pavimento de cima; `arquivo_provisorio` converte os arquivos antigos.
    pe_direito: float = 3.0
    tipo: str = "Tipo"
    repeticoes: int = 1        # ocorrências iguais (pavimento tipo)
    id: str = field(default_factory=novo_id)
    # fck diferenciado por planta (MPa); None = o do edifício
    fck: float | None = None           # vigas e lajes
    fck_pilares: float | None = None
    # pavimento com elementos protendidos (lajes protendidas; pedido do Eng. Rodrigo, 23/11/2026): vigas e lajes da
    # planta inteira recebem o fck dos protendidos do edifício (`Edificio.fck_protendidos`)
    protendido: bool = False
    # D-2079 (13/12/2026): fração REDUZIDA da carga variável deste pavimento nos pilares e fundações (0 a 1; 0,60 =
    # 60 % a menos), como o redutor por piso do TQS, informado pelo engenheiro (opcional; NBR 6120:2019, 6.12);
    # None = sem redução (`analitico.sobrecarga_reduzida`)
    redutor_sobrecarga: float | None = None
    # TR.2 (VI.12, D-2741): ações indiretas do piso, vazias por padrão (`analitico.temperatura`): (variação uniforme,
    # face de cima − face de baixo) em °C, positiva = aquecimento; o segundo caso é alternativo ao primeiro. A retração
    # é a temperatura equivalente em módulo (°C), sempre encurtamento
    temperatura: tuple[float, float] | None = None
    temperatura_2: tuple[float, float] | None = None
    retracao: float | None = None
    # EO.5 (07/12/2026, D-1350): a sigla do pavimento no código da folha (TER, SUP, HALL, COB, ATC), editável na lista de
    # pavimentos; vazia = a do nome (`sigla_do_pavimento`)
    sigla: str = ""
    vigas: list[Viga] = field(default_factory=list)   # vigas desta planta (D.2K)
    lajes: list[Laje] = field(default_factory=list)   # lajes desta planta (H.1)
    aberturas: list[Abertura] = field(default_factory=list)   # aberturas nas lajes desta planta (H.1)
    # D-1499 (10/12/2026, OBRA-7 Térreo): pontos dos painéis fechados por vigas e sem laje que são PISO SOBRE O SOLO;
    # o painel que contém um deles não leva o X de vazio na planta de fôrmas (o TQS desenha, o escritório apaga à mão)
    pisos_sobre_solo: list[tuple[float, float]] = field(default_factory=list)   # m
    # D-2391 (20/12/2026, Eng. Rodrigo): tipo de cada vazio (painel fechado por vigas e sem laje) dado por um ponto dentro
    # dele: (x, y, tipo), tipo em `planta.TIPOS_VAZIO` (Fosso do elevador, Shaft, Duto...). O nome sai no centro do
    # vazio, num quadro, e o X interrompe no quadro; o «Não é vazio» fica em `pisos_sobre_solo` (sem X na emissão)
    tipos_vazios: list[tuple[float, float, str]] = field(default_factory=list)   # m
    bordos: list[FechamentoBordo] = field(default_factory=list)   # fechamentos de bordo desta planta (J.2f)
    cortes: list[CortePlanta] = field(default_factory=list)   # cortes rebatidos desenhados nesta planta (J.1c)
    desenhos: list[DesenhoPlanta] = field(default_factory=list)   # textos, níveis, inclinações e notas (J.3h)
    furos_viga: list[FuroViga] = field(default_factory=list)   # furos hospedados nas vigas desta planta (J.3b)
    volumetria: list[ObjetoVolumetria] = field(default_factory=list)   # sólidos sem caráter estrutural (N.1)
    niveis_auxiliares: list[NivelAuxiliar] = field(default_factory=list)   # K.9a: níveis a meia altura (PAX, D-112)
    escadas: list[Escada] = field(default_factory=list)   # K.9b: lances de escada desta planta (D-113)
    blocos: list[BlocoEstacas] = field(default_factory=list)   # Q.2b: blocos sobre estacas desta planta (ADR-0010)
    muros: list[Muro] = field(default_factory=list)   # P.6c1: muros de arrimo em L desta planta (D-158)
    sapatas: list[Sapata] = field(default_factory=list)   # P.6i1: sapatas desta planta
    tubuloes: list[Tubulao] = field(default_factory=list)   # SE.6b1: tubulões desta planta
    vigas_alavanca: list[VigaAlavanca] = field(default_factory=list)   # P.6i1: vigas alavanca das sapatas de divisa
    cortinas: list[CortinaEstacas] = field(default_factory=list)   # P.6h1: cortinas de estacas desta planta
    consolos: list[Consolo] = field(default_factory=list)   # P.12e1c: consolos hospedados em pilares e vigas
    paredes: list[Parede] = field(default_factory=list)   # PS.3: paredes de concreto (piscinas, reservatórios)
    piscinas: list[Piscina] = field(default_factory=list)   # PS.3: piscinas (paredes + lajes de fundo)
    sondagens: list[Sondagem] = field(default_factory=list)   # P.17f: sondagens SPT lançadas nesta planta
    cargas_pontuais: list[CargaPontual] = field(default_factory=list)   # D-461: cargas concentradas desta planta
    cargas_cobertura: list[CargaCobertura] = field(default_factory=list)   # D-464: retângulos de cobertura
    impactos_pilar: list[ImpactoPilar] = field(default_factory=list)       # D-465: impacto de veículo no pilar
    cargas_reservatorio: list[CargaReservatorio] = field(default_factory=list)   # D-470: caixas d'água circulares
    cargas_empuxo: list[CargaEmpuxo] = field(default_factory=list)   # EMP.1 (D-2274): empuxo numa face, como o TQS
    # D-724: paredes indicadas na verificação das flechas (sem carga, só alinhamento)
    alinhamentos_alvenaria: list[AlinhamentoAlvenaria] = field(default_factory=list)
    # T.5N3c: armação das lajes lida dos desenhos ARP/ARN do TQS (`tqs.armadura_lajes.ler_planta`), {face: dados};
    # vazio = a armação das lajes do Estructo
    armadura_lajes_tqs: dict[str, Any] = field(default_factory=dict)
    # LP.1a: lajes protendidas, lançadas só no editor de lajes protendidas do pavimento (Eng. Rodrigo, 05/12/2026)
    rpus: list[Any] = field(default_factory=list)   # RegiaoProtensaoUniforme (`estructo.modelo.protensao_lajes`)
    rtes: list[Any] = field(default_factory=list)   # RegiaoTransferenciaEsforcos
    cabos_laje: list[Any] = field(default_factory=list)   # LP.5: CaboLaje, cabos em planta das RPUs
    linhas_cotagem_cabos: list[Any] = field(default_factory=list)   # LP.6: LinhaCotagemCabos («Linhas adicionais»)

    @property
    def altura(self):
        """O campo antigo (até o pavimento de cima) saiu em 26/11/2026: ler ou gravar falha alto, para nenhum código
        trocar a convenção em silêncio. Use `pe_direito` (até o de baixo) ou `Edificio.instancias()` (altura de cada
        ocorrência até a de cima)."""
        raise AttributeError("Pavimento.altura saiu (26/11/2026): use pe_direito, até o pavimento de baixo")

    @altura.setter
    def altura(self, _valor):
        raise AttributeError("Pavimento.altura saiu (26/11/2026): use pe_direito, até o pavimento de baixo")


def desnivel_do_nivel(pavimento: Pavimento, numero: Any) -> float:
    """K.9a: desnível (m, positivo para baixo) do nível auxiliar `numero` da planta; 0 no nível da planta (numero 0)
    e também quando o nível não existe (a validação acusa)."""
    if not numero:
        return 0.0
    for n in pavimento.niveis_auxiliares:
        if n.numero == numero:
            return float(n.desnivel)
    return 0.0


@dataclass
class Corpo:
    """Parte do edifício separada por junta (ENT-02). Corpos não se unem por coincidência de nível."""
    nome: str = ""
    id: str = field(default_factory=novo_id)


@dataclass
class Junta:
    nome: str = ""
    corpo_a: str = ""          # id do corpo
    corpo_b: str = ""
    abertura: float = 0.02     # m
    id: str = field(default_factory=novo_id)


@dataclass(frozen=True)
class InstanciaPavimento:
    """Ocorrência real de um pavimento no edifício (um pavimento "Tipo" com 8 repetições gera 8)."""
    pavimento_id: str
    nome: str
    indice: int        # 1..repeticoes
    cota: float        # m
    altura: float      # m, até a ocorrência de cima (pelas cotas); na mais alta, o pé-direito dela (hipótese)
    pe_direito: float = 0.0   # m, até a ocorrência de baixo (0 na mais baixa)


@dataclass
class Edificio:
    nome: str = "Edifício"
    uso: str = ""                      # um de USOS_EDIFICIO; vazio = não informado
    pavimentos: list[Pavimento] = field(default_factory=list)   # de baixo para cima
    corpos: list[Corpo] = field(default_factory=list)
    juntas: list[Junta] = field(default_factory=list)
    id: str = field(default_factory=novo_id)
    fundacao: str = TIPOS_FUNDACAO[0]
    modelo_estrutural: str = "IV"
    norma: str = PERFIS_NORMA[0]       # edição da NBR 6118 deste edifício (copiada do projeto ao criar)
    # Materiais do edifício (MPa); cada planta pode diferenciar (Pavimento.fck, fck_pilares)
    fck: float = 30.0                  # vigas e lajes
    fck_pilares: float = 30.0
    fck_fundacoes: float = 30.0
    # fck dos elementos marcados como protendidos (vigas e vigas-faixa protendidas; pedido do Eng. Rodrigo, 23/11/2026):
    # só eles; padrão C35, a classe mínima do concreto protendido na CAA II (NBR 6118:2023, tabela 7.1)
    fck_protendidos: float = 35.0
    # pedido do Eng. Rodrigo (09/12/2026, OBRA-3 R02): classe própria das vigas protendidas (as marcadas no modelador),
    # separada da dos elementos protendidos (lajes protendidas e a planta marcada «Protendido»)
    fck_vigas_protendidas: float = 35.0
    # Durabilidade do edifício (NBR 6118 seções 6 e 7): copiada da região do projeto ao criar
    caa: str = "II"
    controle_rigoroso: bool = False
    # Tabela 6.1, notas a e b (D-432, 21/11/2026): uma classe mais branda no projeto (`caa_projeto`)
    caa_nota_a: bool = False
    caa_nota_b: bool = False
    cobrimentos_usuario: dict[str, float] = field(default_factory=dict)   # elemento → mm
    justificativa_cobrimento: str = ""
    pilares: list[Pilar] = field(default_factory=list)   # pilares do edifício, com seção por planta (D.2K)
    anotacoes: list[Anotacao] = field(default_factory=list)   # anotações e compatibilização (D.2O, ANO-01/04)
    folhas: list[Folha] = field(default_factory=list)    # folhas e lista de emissão (D.2O.2, DOC-02/13)
    # número da primeira folha da lista de emissão (pedido do Eng. Rodrigo, 17/12/2026: as pranchas da OBRA-15 a partir
    # da 037, continuando a entrega); as demais seguem em sequência
    primeira_folha: int = 1
    # IFC das outras disciplinas para a compatibilização (27/11/2026): caminho e estilo de cada um, mesma origem
    modelos_ifc: list[ModeloIFC] = field(default_factory=list)
    # Vistas salvas da vista 3D (28/11/2026, como as do Trimble Connect): câmera, corte, visibilidade e marcações
    vistas_salvas: list[VistaSalva] = field(default_factory=list)
    # Organizador da vista 3D (28/11/2026, como o do Trimble Connect): grupos manuais ou por regra, com cor e olho
    grupos_3d: list[GrupoOrganizador] = field(default_factory=list)
    caixas_corte: list[CaixaSalva] = field(default_factory=list)      # caixas de corte salvas da vista 3D
    # P.7a (D-262): documentos de desenho do detalhamento (estructo.desenho.documento.DocumentoDesenho) gravados no
    # projeto, e as vistas deles nas folhas (emissao.VistaFolha); documentação, fora da assinatura do modelo
    documentos: list = field(default_factory=list)
    vistas_folha: list = field(default_factory=list)
    vento: Vento = field(default_factory=Vento)          # V0, S1, S2 e S3 (D.2Q); forças no G05
    empuxo: Empuxo = field(default_factory=Empuxo)       # P.6c7: solo do aterro e sobrecarga (D-270, D-193)
    # D-460 (22/11/2026): casos de carga criados pelo usuário; os padrões Permanente e Variável não se gravam
    casos_carga: list[CasoCarga] = field(default_factory=list)
    processamento: RegistroProcessamento = field(default_factory=RegistroProcessamento)   # último global (D.2P)
    # D-590 (27/11/2026): o lance do pilar fica na planta de CIMA (onde chega), como no TQS; arquivo sem o campo é
    # anterior e abre convertido (`elementos.converter_lances_antigos`)
    lances_no_topo: bool = True
    # cortes do edifício (pedido de 09/11/2026): linha e letra em todas as plantas; a posição define o corte do
    # edifício inteiro na geração de desenhos. Desenho: fora das assinaturas (FORA_DA_ASSINATURA)
    cortes: list[CortePlanta] = field(default_factory=list)
    eixos: list[Eixo] = field(default_factory=list)      # J.3i: eixos de locação, em todas as plantas (desenho)
    # G.18 (05/12/2026): títulos de fôrma replicados em todas as plantas (as instâncias ficam nos desenhos de cada uma)
    grupos_titulos: list[GrupoTitulosPlanta] = field(default_factory=list)
    # G.17c (05/12/2026): registro da cotagem automática por planta (as cotas automáticas apagadas pelo usuário)
    cotagens: list[CotagemPlanta] = field(default_factory=list)
    # LP.3c2 (06/12/2026): catálogo de perfis de cabo das lajes protendidas (PerfilCatalogado), como o PERFIS.DAT do TQS
    perfis_cabos: list[Any] = field(default_factory=list)
    familias_consolo: list[FamiliaConsolo] = field(default_factory=list)   # P.12e1c: medidas dos consolos do edifício
    barras_metalicas: list[BarraMetalica] = field(default_factory=list)    # MET.20c: barras de aço em qualquer posição
    nos_metalicos: list[NoMetalico] = field(default_factory=list)          # MET.20g: nós com vínculo, carga ou ainda sem barra
    cargas_de_plano: list[CargaDePlano] = field(default_factory=list)      # MET.35: cargas por m² em planos da estrutura metálica
    conjuntos_metalicos: list[ConjuntoMetalico] = field(default_factory=list)      # MET.20d: macros que geraram barras (parâmetros)
    chapas_metalicas: list[ChapaMetalica] = field(default_factory=list)              # MET.25: chapas em qualquer posição
    parafusos_metalicos: list[ParafusosMetalicos] = field(default_factory=list)      # MET.25: grupos de parafusos
    soldas_metalicas: list[SoldaMetalica] = field(default_factory=list)              # MET.25: os conjuntos de fábrica saem delas
    ligacoes_metalicas: list[LigacaoMetalica] = field(default_factory=list)          # MET.28: as macros que criaram chapas, parafusos e soldas
    ligacoes_projeto: list[LigacaoDeProjeto] = field(default_factory=list)          # MET.29: as ligações dimensionadas, por grupo de nós
    numeracao_metalica: list[NumeracaoMetalica] = field(default_factory=list)       # AS.2: as marcas guardadas das peças de aço (zero ou uma)
    organizacao_metalica: list[OrganizacaoMetalica] = field(default_factory=list)     # AS.8: lote e fase das peças de aço e as buscas salvas (zero ou uma)
    detalhamentos_metalicos: list[DetalhamentoMetalico] = field(default_factory=list)   # MET.22d: peças já detalhadas, lidas de um IFC
    casos_ignorados: list[CasoIgnorado] = field(default_factory=list)               # AS.1: casos aceitos na conferência do modelo de aço
    vistas_trabalho: list[VistaTrabalho] = field(default_factory=list)     # MET.20c: planos criados para lançar (desenho)
    vistas_desenho: list[VistaDesenho] = field(default_factory=list)       # MET.22g: vistas criadas para a prancha (desenho)
    # J.14: esquema de plotagem do edifício, só o que muda em relação ao padrão do programa (estructo.desenho.
    # esquema_plotagem; o arquivo .LAYER completo sai por exportar e entra por importar)
    esquema_plotagem: dict = field(default_factory=dict)
    # 21/11/2026 23h40: estilos de plotagem do usuário e o estilo de cada categoria de pavimento
    # (estructo.desenho.estilos_plotagem), só o que difere do padrão do programa
    estilos_plotagem: dict = field(default_factory=dict)
    # J.14d: configuração do DWG (layer, cor, tipo de linha e espessura por parte), só o que muda em relação às
    # layers da fôrma (estructo.desenho.config_dwg)
    config_dwg: dict = field(default_factory=dict)
    # 13/12/2026: opções da planta de cargas (casos escolhidos, majorador, sistema...), só o que difere do padrão
    # (estructo.fundacoes.planta_cargas.OpcoesPlantaCargas, o PORLID2.DAT do TQS)
    planta_cargas: dict = field(default_factory=dict)
    # AS.9f: o que o usuário completou do catálogo de steel deck (estructo.modelo.catalogo_steel_deck), só o que difere do de fábrica
    catalogo_steel_deck: dict = field(default_factory=dict)
    # pedido de 11/11/2026 09h20: estilos de anotação (tag, chamada, nota, título da planta), só o que difere dos
    # "Padrão" do programa (estructo.desenho.estilos_anotacao); vão junto no template de edifício
    estilos_anotacao: dict = field(default_factory=dict)
    # 22/11/2026 21h05/21h07: hachuras do usuário (cor, escala, borda... sobre os padrões originais do CAD), como
    # dicionários de `estructo.desenho.biblioteca_hachuras.Predefinida`; vão junto no template de edifício
    hachuras: list = field(default_factory=list)
    # variantes (pedido de 21/11/2026): cópia para teste ou alteração pontual, ligada ao principal pelo id; só o
    # principal emite. Vazio = edifício principal (estructo.modelo.variantes)
    variante_de: str = ""
    variante: dict = field(default_factory=dict)      # {"descricao", "data", "autor"}
    # PRE.3 (24/12/2026): tipo de estrutura e os dados das peças pré-moldadas (só lidos no tipo «Concreto pré-moldado»)
    tipo_estrutura: str = TIPOS_ESTRUTURA[0]
    pre_moldado: PreMoldado = field(default_factory=PreMoldado)
    # TK.2b (D-3214): as peças deste edifício no modelo do Tekla (`estructo.tekla.vinculo`); fora das assinaturas
    ponte_tekla: dict = field(default_factory=dict)
    # T.7e (30/12/2026): a origem das armaduras do detalhamento e o que ficou guardado da outra, em texto JSON
    # (`aplicacoes.origem_armaduras`): {"origem": "tqs" ou "estructo", "tqs": texto, "estructo": texto}
    armaduras_guardadas: dict = field(default_factory=dict)

    @property
    def caa_projeto(self) -> str:
        """A CAA usada no cálculo: a do edifício com as notas a e b da tabela 6.1 (estructo.normas.durabilidade_6118)."""
        from estructo.normas.durabilidade_6118 import CLASSES_AGRESSIVIDADE, caa_de_projeto
        if self.caa not in CLASSES_AGRESSIVIDADE:
            return self.caa
        return caa_de_projeto(self.caa, self.caa_nota_a, self.caa_nota_b)

    def fck_do_pavimento(self, pavimento: "Pavimento", pilares: bool = False) -> float:
        if not pilares and getattr(pavimento, "protendido", False):
            return float(self.fck_protendidos)
        proprio = pavimento.fck_pilares if pilares else pavimento.fck
        return proprio if proprio is not None else (self.fck_pilares if pilares else self.fck)

    def fck_protendido(self, pavimento: "Pavimento") -> float:
        """fck de um elemento protendido (viga marcada no modelador), em qualquer planta: o dos protendidos do edifício.
        Na planta marcada «Protendido», vigas e lajes todas já recebem esse fck (`fck_do_pavimento`). D-530, decidida
        pelo Eng. Rodrigo em 23/11/2026; desde 09/12/2026 a classe própria das vigas protendidas
        (`fck_vigas_protendidas`)."""
        return float(self.fck_vigas_protendidas)

    def instancias(self) -> list[InstanciaPavimento]:
        """Pavimentos expandidos pelas repetições, de baixo para cima.

        A repetição k (1..n) de um pavimento com cota c e pé-direito h fica na cota c + (k-1)·h. A `altura` de cada
        ocorrência (o lance que sobe dela) vai até a ocorrência de cima, pelas cotas; a mais alta, sem ocorrência acima,
        fica com o pé-direito dela (hipótese; o pilar padrão morre na penúltima planta). `pe_direito` da ocorrência é a
        distância até a de baixo (convenção do TQS, 26/11/2026)."""
        cotas = []
        for pav in sorted(self.pavimentos, key=lambda p: p.cota):
            n = pav.repeticoes if isinstance(pav.repeticoes, int) and pav.repeticoes >= 1 else 1
            for k in range(1, n + 1):
                nome = pav.nome if n == 1 else f"{pav.nome} {k}"
                cotas.append((pav, nome, k, pav.cota + (k - 1) * pav.pe_direito))
        resultado = []
        for j, (pav, nome, k, z) in enumerate(cotas):
            acima = cotas[j + 1][3] - z if j + 1 < len(cotas) else pav.pe_direito
            abaixo = z - cotas[j - 1][3] if j > 0 else 0.0
            resultado.append(InstanciaPavimento(pav.id, nome, k, z, acima, abaixo))
        return resultado

    def instancias_de(self, pavimento_id: str) -> list[InstanciaPavimento]:
        """Quais ocorrências mudam quando o pavimento (o tipo) muda (ENT-03)."""
        return [i for i in self.instancias() if i.pavimento_id == pavimento_id]

    def encadear_cotas(self) -> None:
        """Recalcula as cotas de baixo para cima pelo pé-direito (até o pavimento de baixo, convenção do TQS):
        cota = cota da última repetição do de baixo + pé-direito. A cota do pavimento mais baixo fica como está."""
        ordenados = sorted(self.pavimentos, key=lambda p: p.cota)
        # o que se repete guarda a distância da primeira repetição até o de baixo (`cotas_encadeadas`)
        primeiros = [None] + [b.cota - (a.cota + a.pe_direito * (max(a.repeticoes, 1) - 1))
                              for a, b in zip(ordenados, ordenados[1:])]
        for k, (anterior, atual) in enumerate(zip(ordenados, ordenados[1:]), start=1):
            ultima = anterior.cota + anterior.pe_direito * (max(anterior.repeticoes, 1) - 1)
            primeiro = primeiros[k] if max(atual.repeticoes, 1) > 1 and primeiros[k] > 0 else atual.pe_direito
            atual.cota = round(ultima + primeiro, 9)
        from estructo.modelo import pilar_inclinado          # D-576: o corte do inclinado depende das cotas
        for p in getattr(self, "pilares", []):
            if getattr(p, "inclinado", False):
                pilar_inclinado.atualizar(self, p)


# --- nomes e ordem dos pavimentos (pedido do Eng. Rodrigo, 09/11/2026) -------------------------
# Corte esquemático (pedido de 09/11/2026): mais largos que o tipo e os únicos reduzidos ao vão central.
# Sobressolo (pedido de 21/11/2026): o pavimento acima do terreno e do térreo, como as garagens elevadas; largo como o térreo
TIPOS_LARGOS = ("Subsolo", "Garagem", "Térreo", "Sobressolo")
TIPOS_REDUZIDOS = ("Ático", "Barrilete", "Reservatório")
# O ático é o último pavimento; acima dele só as peças técnicas do topo (hipótese: barrilete, casa de
# máquinas e reservatório ficam sobre o ático, e a cobertura fecha o edifício).
ACIMA_DO_ATICO = ("Ático", "Barrilete", "Casa de Máquinas", "Reservatório", "Cobertura")
_NOME_AUTOMATICO = re.compile(r"^(Pavimento \d+|(" + "|".join(re.escape(t) for t in TIPOS_PAVIMENTO) + r")( \d+)?)$")


def nome_automatico(nome: str) -> bool:
    """Nome dado pelo programa ("Pavimento 3", "Ático", "Subsolo 2"): acompanha tipo e posição.
    Nome digitado pelo usuário fica como está."""
    return bool(_NOME_AUTOMATICO.match(str(nome).strip())) or not str(nome).strip()


def numeros_dos_pavimentos(pavimentos: list[tuple[float, int]]) -> list[int]:
    """Número da primeira ocorrência de cada pavimento, em sequência crescente de baixo para cima
    (0 = o mais baixo), contando as repetições. Entrada e saída na mesma ordem: (cota, repetições)."""
    ordem = sorted(range(len(pavimentos)), key=lambda k: pavimentos[k][0])
    numeros, n = [0] * len(pavimentos), 0
    for k in ordem:
        numeros[k] = n
        n += max(int(pavimentos[k][1]), 1)
    return numeros


def nomes_automaticos(pavimentos: list[tuple[str, str, float, int]]) -> list[str]:
    """Nomes que refletem o tipo (pedido de 09/11/2026), para (nome, tipo, cota, repetições).

    Tipo "Tipo" e "Outro": "Pavimento N", com N o número da sequência crescente (0, 1, 2...); com
    repetições, o nome do tipo ("Tipo"), e cada ocorrência aparece no corte como "Pavimento N". Os demais
    tipos levam o nome do tipo ("Ático", "Térreo"); se o tipo aparece mais de uma vez, numerado de baixo
    para cima ("Subsolo 1", "Subsolo 2"). Só os nomes automáticos mudam; os digitados ficam."""
    numeros = numeros_dos_pavimentos([(c, r) for _n, _t, c, r in pavimentos])
    ordem = sorted(range(len(pavimentos)), key=lambda k: pavimentos[k][2])
    por_tipo: dict[str, list[int]] = {}
    for k in ordem:
        por_tipo.setdefault(pavimentos[k][1], []).append(k)
    resultado = []
    for k, (nome, tipo, _c, _r) in enumerate(pavimentos):
        if not nome_automatico(nome):
            resultado.append(nome)
        elif (tipo in ("Tipo", "Outro") and pavimentos[k][3] <= 1) or tipo not in TIPOS_PAVIMENTO:
            resultado.append(f"Pavimento {numeros[k]}")
        elif tipo in ("Tipo", "Outro"):           # tipo repetido: "Tipo" (as ocorrências levam o número)
            repetidos = [j for j in por_tipo[tipo] if pavimentos[j][3] > 1]
            resultado.append(tipo if len(repetidos) == 1 else f"{tipo} {repetidos.index(k) + 1}")
        elif len(por_tipo[tipo]) == 1:
            resultado.append(tipo)
        else:
            resultado.append(f"{tipo} {por_tipo[tipo].index(k) + 1}")
    return resultado


# Siglas de três letras dos pavimentos (pedido de 09/11/2026), pela tabela de localização do padrão de
# nomenclatura do escritório (07/11/2026): TER, MEZ, 01P…XXP, COB, BAR, ATC, CXA, 1SS/2SS. Tipos sem código
# na tabela (hipótese, editável quando a nomenclatura virar configuração): FUN, GAR, PRI→01P, PEN, CMQ.
SIGLAS_PAVIMENTO = {"Fundação": "FUN", "Garagem": "GAR", "Térreo": "TER", "Mezanino": "MEZ", "Penthouse": "PEN",
                    "Ático": "ATC", "Barrilete": "BAR", "Casa de Máquinas": "CMQ", "Reservatório": "CXA",
                    "Cobertura": "COB"}


# EO.5 (07/12/2026, D-1350; emissão real da OBRA-3: 009-SCO-PE-FORMAS-TERREO, siglas TER, SUP, HALL, COB, ATC): a sigla
# do pavimento no código da folha sai do NOME (sem a numeração do TQS, «01-TERREO» → TER), pelas palavras conhecidas;
# palavra desconhecida de até 4 letras fica inteira («HALL»), maior fica com as 3 primeiras; o número que sobra no nome
# vai colado («Tipo 2» → TIP2). Sem letra no nome, ou duas plantas com a mesma sigla, fica a do tipo (D-342).
SIGLAS_DO_NOME = {"TERREO": "TER", "SUPERIOR": "SUP", "COBERTURA": "COB", "ATICO": "ATC", "FUNDACAO": "FUN",
                  "FUNDACOES": "FUN", "SUBSOLO": "SS", "GARAGEM": "GAR", "MEZANINO": "MEZ", "PENTHOUSE": "PEN",
                  "BARRILETE": "BAR", "RESERVATORIO": "CXA", "TIPO": "TIP", "PILOTIS": "PIL", "LAZER": "LAZ"}
_NUMERACAO = re.compile(r"^\s*\d+\s*[-–_.]\s*")


def nome_curto(nome: str) -> str:
    """O nome do pavimento sem a numeração do TQS na frente («01-TERREO» → «TERREO»; «00-TOPO-FUND» → «TOPO-FUND»)."""
    texto = _NUMERACAO.sub("", str(nome or ""), count=1).strip()
    return texto or str(nome or "").strip()


def sigla_do_nome(nome: str) -> str:
    import unicodedata
    texto = unicodedata.normalize("NFKD", nome_curto(nome)).encode("ascii", "ignore").decode().upper()
    palavras = re.findall(r"[A-Z]+", texto)
    if not palavras:
        return ""
    primeira = next((p for p in palavras if p in SIGLAS_DO_NOME), palavras[0])
    sigla = SIGLAS_DO_NOME.get(primeira) or (primeira if len(primeira) <= 4 else primeira[:3])
    return sigla + "".join(re.findall(r"\d+", texto))


def siglas_dos_pavimentos(edificio) -> dict[str, str]:
    """{id do pavimento: sigla no código da folha}: a editada; senão a do nome; senão (ou repetida) a do tipo."""
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    instancias = edificio.instancias()
    do_tipo: dict[str, str] = {}
    for i, s in zip(instancias, siglas_das_ocorrencias([tipos.get(i.pavimento_id, "Tipo") for i in instancias])):
        do_tipo.setdefault(i.pavimento_id, s)
    do_nome = {p.id: sigla_do_nome(p.nome) for p in edificio.pavimentos}
    contagem: dict[str, int] = {}
    for s in do_nome.values():
        contagem[s] = contagem.get(s, 0) + 1
    saida = {}
    for p in edificio.pavimentos:
        propria = str(getattr(p, "sigla", "") or "").strip().upper()
        auto = do_nome[p.id] if do_nome[p.id] and contagem[do_nome[p.id]] == 1 else do_tipo.get(p.id, "")
        saida[p.id] = propria or auto
    return saida


# Iniciais do nome do nível nos detalhes (pedido do Eng. Rodrigo, 26/11/2026 23h16 Cuiabá: «FUN, TER, SUP, TIP, COB»):
# as três primeiras letras da primeira palavra do nome, em maiúsculas e sem acento, e o número da ocorrência colado
# («Tipo 3» → TIP3, «1º Subsolo» → SUB1), para dois níveis não ficarem com o mesmo rótulo. Critério
# `detalhamento_nome_nivel`.
def iniciais_do_nivel(nome: str) -> str:
    import unicodedata
    texto = str(nome or "").replace("º", "").replace("ª", "").replace("°", "")     # ordinais: «1º Subsolo»
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()
    palavras = re.findall(r"[A-Z]+", texto)
    numeros = re.findall(r"\d+", texto)
    if not palavras:
        return texto.strip()
    return palavras[0][:3] + "".join(numeros)


def siglas_das_ocorrencias(tipos: list[str]) -> list[str]:
    """Sigla de cada ocorrência, de baixo para cima (lista de tipos, uma entrada por ocorrência).

    Subsolos: 1SS é o logo abaixo do térreo, 2SS o seguinte para baixo. Tipo, Primeiro e Outro: NNP, o número
    do pavimento acima do térreo (01P, 02P...); sem térreo, conta a partir do primeiro acima da fundação."""
    n = len(tipos)
    terreo = next((k for k, t in enumerate(tipos) if t == "Térreo"), None)
    if terreo is None:
        terreo = next((k - 1 for k, t in enumerate(tipos) if t not in ("Fundação", "Subsolo")), -1)
    subsolos = [k for k, t in enumerate(tipos) if t == "Subsolo"]
    sobressolos = [k for k, t in enumerate(tipos) if t == "Sobressolo"]
    siglas, andar = [], 0
    for k, t in enumerate(tipos):
        if t == "Subsolo":
            siglas.append(f"{len(subsolos) - subsolos.index(k)}SS")
        elif t == "Sobressolo":              # hipótese D-431: 1SB logo acima do térreo, 2SB o seguinte para cima
            siglas.append(f"{sobressolos.index(k) + 1}SB")
        elif t in SIGLAS_PAVIMENTO:
            siglas.append(SIGLAS_PAVIMENTO[t])
        else:                                   # o mezanino e os de código próprio não contam como andar
            andar = andar + 1 if k > terreo else andar
            siglas.append(f"{andar:02d}P" if andar < 100 else f"{andar}P")
    return siglas[:n]


def problemas_ordem_pavimentos(edificio: "Edificio") -> list[tuple[int, str]]:
    """Posição dos tipos em relação ao térreo (pedido de 09/11/2026): o subsolo fica sempre entre a
    fundação e o térreo; o mezanino, sempre acima do térreo. Devolve (índice do pavimento, mensagem)."""
    terreos = [p.cota for p in edificio.pavimentos if p.tipo == "Térreo" and _finito(p.cota)]
    fundacoes = [p.cota for p in edificio.pavimentos if p.tipo == "Fundação" and _finito(p.cota)]
    # pedido de 21/11/2026: o subsolo fica abaixo do terreno, então nenhum pavimento acima do terreno (térreo,
    # sobressolo, tipo…) pode ficar abaixo dele, mesmo sem térreo no edifício
    acima_do_solo = [q.cota for q in edificio.pavimentos if q.tipo not in ("Fundação", "Subsolo") and _finito(q.cota)]
    problemas = []
    for k, p in enumerate(edificio.pavimentos):
        if not _finito(p.cota):
            continue
        if p.tipo == "Subsolo":
            if terreos and p.cota >= min(terreos) - 1e-9:
                problemas.append((k, f"{p.nome}: o subsolo fica entre a fundação e o térreo (abaixo do térreo)."))
            elif acima_do_solo and p.cota >= min(acima_do_solo) - 1e-9:
                problemas.append((k, f"{p.nome}: o subsolo fica abaixo do terreno, sob todos os pavimentos acima "
                                     "dele."))
            elif fundacoes and p.cota <= min(fundacoes) + 1e-9:
                problemas.append((k, f"{p.nome}: o subsolo fica entre a fundação e o térreo (acima da fundação)."))
        elif p.tipo == "Mezanino" and terreos and p.cota <= min(terreos) + 1e-9:
            problemas.append((k, f"{p.nome}: o mezanino fica sempre acima do térreo."))
        elif p.tipo == "Sobressolo" and terreos and p.cota <= min(terreos) + 1e-9:
            problemas.append((k, f"{p.nome}: o sobressolo fica sempre acima do térreo."))
        elif p.tipo == "Ático":
            acima = [q.nome for q in edificio.pavimentos if _finito(q.cota) and q.cota > p.cota + 1e-9
                     and q.tipo not in ACIMA_DO_ATICO]
            if acima:
                problemas.append((k, f"{p.nome}: o ático é o último pavimento; não pode ficar abaixo de "
                                     f"{', '.join(acima)}."))
    return problemas


def pes_direitos_de_alturas(cotas: list[float], alturas: list[float], repeticoes: list[int]) -> list[float]:
    """Pé-direito (até o pavimento de BAIXO, convenção do TQS, 26/11/2026) de pavimentos dados de baixo para cima com a
    `altura` antiga (até o de CIMA). O mais baixo fica com zero; o que se repete guarda a altura, que é a distância
    entre as repetições nas duas convenções; os demais, a distância da última repetição do de baixo até ele (pelas
    cotas; distância não positiva, dado inválido, fica com a altura e a validação acusa)."""
    saida = []
    for k, (z, h, r) in enumerate(zip(cotas, alturas, repeticoes)):
        if max(r, 1) > 1:
            saida.append(float(h))
        elif k == 0:
            saida.append(0.0)
        else:
            ultima = cotas[k - 1] + alturas[k - 1] * (max(repeticoes[k - 1], 1) - 1)
            gap = round(z - ultima, 9)
            saida.append(gap if gap > 0 else float(h))
    return saida


def converter_altura_antiga(pavimentos: list) -> list:
    """Pavimentos gravados antes de 26/11/2026 (campo `altura`, até o pavimento de CIMA) → `pe_direito`, até o de
    BAIXO (`pes_direitos_de_alturas`). Dicionários já no formato novo ficam como estão; com cota, altura ou
    repetições inválidas, a altura passa como está e a validação acusa."""
    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    def rep(p):
        r = p.get("repeticoes", 1)
        return r if isinstance(r, int) and not isinstance(r, bool) and r >= 1 else 1
    antigos = [p for p in pavimentos if isinstance(p, dict) and "altura" in p and "pe_direito" not in p]
    if not antigos:
        return pavimentos
    validos = sorted((p for p in antigos if num(p.get("cota")) and num(p.get("altura"))), key=lambda p: p["cota"])
    pes = pes_direitos_de_alturas([p["cota"] for p in validos], [p["altura"] for p in validos],
                                  [rep(p) for p in validos])
    novo = {id(p): pd for p, pd in zip(validos, pes)}
    saida = []
    for p in pavimentos:
        if isinstance(p, dict) and "altura" in p and "pe_direito" not in p:
            q = {k: v for k, v in p.items() if k != "altura"}
            q["pe_direito"] = novo.get(id(p), p["altura"])
            saida.append(q)
        else:
            saida.append(p)
    return saida


def cotas_encadeadas(pes_direitos: list[float], repeticoes: list[int], indice_ancora: int,
                     cota_ancora: float, primeiros: list[float | None] | None = None) -> list[float]:
    """Cotas dos pavimentos, de baixo para cima, definidas pelo pé-direito (pedido de 08/11/2026).

    Pé-direito = distância até o pavimento de baixo, como no TQS (26/11/2026); o do mais baixo não entra (a fundação
    tem zero). O pavimento i fica a pé-direito_i acima da última repetição do i−1:
    cota_i = cota_(i−1) + pé-direito_(i−1) × (repetições_(i−1) − 1) + pé-direito_i.
    O pavimento que se repete pode ter a primeira repetição a uma distância diferente do pé-direito dele (o tipo com
    pé-direito 2,88 m sobre o térreo a 3,00 m, como os pisos do TQS): `primeiros[i]`, quando dado, é essa distância.
    O pavimento `indice_ancora` fica na `cota_ancora` e todo o edifício se desloca junto: mudar uma cota
    move o Z global sem mudar nenhum pé-direito."""
    n = len(pes_direitos)
    if len(repeticoes) != n or not 0 <= indice_ancora < n or (primeiros is not None and len(primeiros) != n):
        raise ValueError("listas de tamanhos diferentes ou âncora fora da lista")
    relativas = [0.0]
    for k in range(1, n):
        ultima = relativas[-1] + pes_direitos[k - 1] * (max(repeticoes[k - 1], 1) - 1)
        primeiro = primeiros[k] if primeiros is not None and repeticoes[k] > 1 else None
        relativas.append(ultima + (primeiro if primeiro is not None and primeiro > 0 else pes_direitos[k]))
    deslocamento = cota_ancora - relativas[indice_ancora]
    return [round(z + deslocamento, 9) for z in relativas]


@dataclass
class Material:
    nome: str = ""
    tipo: str = "concreto"
    resistencia: float = 0.0          # MPa: fck (concreto) ou fyk/fptk (aço)
    modulo: float | None = None       # MPa; None = calculado pela norma (C.4)
    peso_especifico: float = 25.0     # kN/m³
    agregado: str = "granito ou gnaisse"   # concreto: define αE (NBR 6118:2014 8.2.8)
    origens: dict[str, str] = field(default_factory=dict)  # campo → "NBR 6118:2014 item ..." ou "usuário"
    id: str = field(default_factory=novo_id)


@dataclass
class Secao:
    nome: str = ""
    forma: str = "retangular"
    parametros: dict[str, float] = field(default_factory=dict)   # m (b, h, bf, hf, d...)
    overrides: dict[str, float] = field(default_factory=dict)    # propriedade → valor do usuário (m², m⁴)
    id: str = field(default_factory=novo_id)


@dataclass
class Criterio:
    """Sobrescrita de um critério do catálogo (`estructo.criterios`, PLANEJAMENTO 7.2).

    `alvo` é o id do edifício, do pavimento ou do elemento; vazio no escopo escritório."""
    chave: str = ""
    valor: object = 0.0          # float no tipo número; str, bool ou tupla nos demais (P.8a)
    escopo: str = "escritório"
    alvo: str = ""
    autor: str = ""
    data: str = ""               # dd/mm/aaaa da alteração
    id: str = field(default_factory=novo_id)


@dataclass
class RegiaoDurabilidade:
    """Região com a mesma classe de agressividade (ENT-09). Cobrimento vem da norma; o usuário
    pode substituir por elemento, com justificativa obrigatória."""
    nome: str = "Superestrutura"
    caa: str = "II"
    controle_rigoroso: bool = False
    cobrimentos_usuario: dict[str, float] = field(default_factory=dict)   # elemento → mm
    justificativa: str = ""
    id: str = field(default_factory=novo_id)


@dataclass
class Incendio:
    """Situação de incêndio (ENT-10); a verificação é a de `estructo.incendio` (INC.3)."""
    trrf: int = 0                  # min; 0 = não informado
    origem_trrf: str = ""          # ex.: "NBR 14432, tabela A.1, grupo A-2, altura 23 m"
    metodo: str = "Verificar (NBR 15200)"

    def __post_init__(self) -> None:
        if self.metodo == "Tabular (NBR 15200) — verificação ainda não implementada":     # projetos até 23/12/2026
            self.metodo = "Verificar (NBR 15200)"


@dataclass
class Projeto:
    obra: Obra = field(default_factory=Obra)
    perfil_unidades: str = "TQS"
    # D.2G: unidade e casas decimais por grandeza (vazio = as do perfil e as de cada campo)
    unidades: dict[str, str] = field(default_factory=dict)
    casas_decimais: dict[str, int] = field(default_factory=dict)
    norma: str = PERFIS_NORMA[0]
    norte: float = 0.0                       # rad, ângulo do norte em relação ao eixo Y do projeto
    origem_x: float = 0.0                    # m: o 0,0 interno no sistema compartilhado (arquitetura/obra), J.19c
    origem_y: float = 0.0
    rotacao_origem: float = 0.0              # rad, anti-horário: X interno no sistema compartilhado (J.19c)
    cota_referencia: float = 0.0             # m, cota altimétrica do nível 0,00 do projeto
    referencial_altimetrico: str = ""        # ex.: "RN da prefeitura" (texto livre)
    edificios: list[Edificio] = field(default_factory=list)
    materiais: list[Material] = field(default_factory=list)
    secoes: list[Secao] = field(default_factory=list)
    criterios: list[Criterio] = field(default_factory=list)
    regioes: list[RegiaoDurabilidade] = field(default_factory=lambda: [RegiaoDurabilidade()])
    incendio: Incendio = field(default_factory=Incendio)
    # D.2B.6: opcionais ligadas (concreto armado é implícito); estructo.funcionalidades
    funcionalidades: list[str] = field(default_factory=lambda: list(PADRAO_FUNCIONALIDADES))
    # títulos dos elementos: prefixo, sufixo e nota por tipo (07/11/2026)
    padroes_titulo: list[PadraoTitulo] = field(default_factory=padroes_iniciais)
    # modelos de vista (D.2M): modelagem, fôrmas e verificação, editáveis por projeto
    modelos_vista: list[ModeloVista] = field(default_factory=modelos_iniciais)
    # critérios da distribuição de pranchas (D.2O.3, DOC-05); o algoritmo vem no G11A
    criterios_pranchas: CriteriosPranchas = field(default_factory=CriteriosPranchas)
    # estilo de visualização do 3D (I.6c/I.6d, VIS-06 e VIS-07): cor e transparência por tipo, seção cortada
    estilo_3d: EstiloVisualizacao = field(default_factory=EstiloVisualizacao)
    # estilos do desenho da planta (10/11/2026, Central de estilos do modelador): por ora os eixos de locação
    estilo_planta: EstiloPlanta = field(default_factory=EstiloPlanta)
    revisao: int = 0
    id: str = field(default_factory=novo_id)
    # M.2 (ADR-0008, 6; D-160): registro dos pedidos da IA pelo MCP, só acrescentado; cada linha é um dicionário JSON
    # (data, cliente, nível, ferramenta, parâmetros, resultado, ids, revisão), para a trilha de auditoria (7.5)
    registro_ia: list[dict] = field(default_factory=list)
    # N.4e (D-105): objetos paramétricos guardados no projeto (viajam no arquivo dele): {"categoria", "definicao"}, na
    # forma de `biblioteca_parametrica.dados_dos_itens`; muda por `SubstituirObjetosDoProjeto` (tela)
    objetos_parametricos: list[dict] = field(default_factory=list)
    # BP.1: as definições dos perfis e aços próprios que o projeto usa (`aco.biblioteca.sincronizar`), para abrir igual em outra máquina
    perfis_proprios: list[dict] = field(default_factory=list)
    acos_proprios: list[dict] = field(default_factory=list)
    meios_proprios: list[dict] = field(default_factory=list)              # BP.4: parafusos, eletrodos e chumbadores
    produtos_proprios: list[dict] = field(default_factory=list)           # BP.4b: telhas, painéis e steel deck

    def __getstate__(self) -> dict:
        """O projeto que vai a um processo de trabalho leva os próprios que usa."""
        from estructo.aco import biblioteca
        biblioteca.sincronizar(self)
        return self.__dict__.copy()

    def __setstate__(self, estado: dict) -> None:
        self.__dict__.update(estado)
        if any(estado.get(c) for c in ("perfis_proprios", "acos_proprios", "meios_proprios", "produtos_proprios")):
            from estructo.aco import biblioteca
            biblioteca.completar(self)

    def registrar_alteracao(self) -> int:
        self.revisao += 1
        return self.revisao

    def incompleto(self, memo_documentos: dict | None = None) -> bool:
        """`memo_documentos`: o de `validar` (IU.F8, 05/12/2026: a tela passa o seu ao salvar)."""
        return any(p.severidade == ERRO for p in validar(self, memo_documentos=memo_documentos))

    def todos_os_ids(self) -> list[str]:
        ids = [self.id]
        for e in self.edificios:
            ids.append(e.id)
            ids.extend(p.id for p in e.pavimentos)
            ids.extend(pl.id for pl in e.pilares if isinstance(pl.id, str))
            ids.extend(x.id for x in e.eixos if isinstance(x.id, str))
            ids.extend(x.id for x in e.grupos_titulos if isinstance(x.id, str))
            ids.extend(x.id for x in e.cotagens if isinstance(x.id, str))
            ids.extend(x.id for x in (*e.perfis_cabos, *e.familias_consolo, *e.barras_metalicas,
                                      *e.nos_metalicos, *e.cargas_de_plano, *e.conjuntos_metalicos, *e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas, *e.ligacoes_metalicas, *e.ligacoes_projeto,
                                      *e.numeracao_metalica, *e.organizacao_metalica, *e.casos_ignorados,
                                      *e.detalhamentos_metalicos, *e.vistas_trabalho, *e.vistas_desenho, *e.grupos_3d) if isinstance(x.id, str))
            for p in e.pavimentos:   # ID que não é texto é acusado em validar_relacoes
                ids.extend(x.id for x in (*p.vigas, *p.lajes, *p.aberturas, *p.bordos, *p.desenhos, *p.furos_viga,
                                         *p.volumetria, *p.escadas, *p.blocos, *p.muros, *p.sapatas, *p.tubuloes,
                                         *p.vigas_alavanca, *p.cortinas, *p.consolos, *p.sondagens, *p.cargas_pontuais,
                                         *p.cargas_cobertura, *p.impactos_pilar, *p.cargas_reservatorio, *p.cargas_empuxo,
                                         *p.alinhamentos_alvenaria, *p.rpus, *p.rtes, *p.cabos_laje,
                                         *p.linhas_cotagem_cabos)
                           if isinstance(x.id, str))
        for lista in (self.materiais, self.secoes, self.criterios, self.regioes):
            ids.extend(x.id for x in lista)
        return ids


class _Contagem:
    """I4 (11/12/2026, desempenho): `count` de uma lista de nomes por dicionário (a lista inteira era percorrida para
    cada elemento: 0,1 s por validação no OBRA-7). Mesmo resultado de `list.count` (igualdade, com a identidade
    antes); com algum nome que não serve de chave (arquivo editado à mão), volta à lista."""
    __slots__ = ("_contagem", "_lista")

    def __init__(self, itens) -> None:
        self._lista = list(itens)
        try:
            self._contagem = Counter(self._lista)
        except TypeError:
            self._contagem = None

    def count(self, item) -> int:
        if self._contagem is None:
            return self._lista.count(item)
        return self._contagem[item]


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def proxima_letra_corte(usados) -> str:
    """J.1c: a próxima letra livre (A, B, …, Z, AA, …) entre os títulos `usados`."""
    k = 0
    while True:
        letra, n = "", k
        while True:
            letra = chr(ord("A") + n % 26) + letra
            n = n // 26 - 1
            if n < 0:
                break
        if letra not in usados:
            return letra
        k += 1


def nomear_cortes_sem_titulo(edificio) -> int:
    """13/12/2026 (Eng. Rodrigo: «ao importar uma obra do TQS, aparece um erro dizendo que o corte não tem nome
    definido no pavimento», que bloqueava o processamento): os cortes rebatidos lidos da prancha do TQS
    (`tqs.cortes_rebatidos_dxf`, 10/12/2026) entravam com título vazio. O corte rebatido («local») não desenha o
    título, então recebe R1, R2, … (fora da sequência de letras, que fica para os cortes do edifício da emissão,
    `cortes_edificio.cortes_automaticos`, e o corte da prancha continua A-A); os demais, a próxima letra livre, como o
    comando Corte da tela. A planta não muda. Devolve quantos foram nomeados."""
    usados = {c.titulo for c in edificio.cortes} | {c.titulo for p in edificio.pavimentos for c in p.cortes}
    n = 0
    for dono in [edificio, *edificio.pavimentos]:
        for c in dono.cortes:
            if isinstance(c.titulo, str) and not c.titulo.strip():
                if c.tipo == "local":
                    k = 1
                    while f"R{k}" in usados:
                        k += 1
                    c.titulo = f"R{k}"
                else:
                    c.titulo = proxima_letra_corte(usados)
                usados.add(c.titulo)
                n += 1
    return n


def _problemas_de_cortes(cortes, base: str, onde: str, tipos, outros_titulos=frozenset()) -> list["Problema"]:
    """Cortes da planta (J.1c) ou do edifício: título preenchido e único (também diante dos cortes do edifício),
    tipo conhecido, pontas finitas e distintas."""
    p: list[Problema] = []
    titulos: set[str] = set()
    for j, corte in enumerate(cortes):
        bc = f"{base}.cortes[{j}]"
        pontos_ok = all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(c) for c in q)
                        for q in (corte.a, corte.b))
        if not corte.titulo.strip():
            p.append(Problema(ERRO, f"{bc}.titulo", f"{onde}: corte sem título."))
        elif corte.titulo in titulos or corte.titulo in outros_titulos:
            p.append(Problema(ERRO, f"{bc}.titulo", f"{onde}: corte {corte.titulo} repetido."))
        titulos.add(corte.titulo)
        if corte.tipo not in tipos:
            p.append(Problema(ERRO, f"{bc}.tipo", f"{onde}: corte {corte.titulo} de tipo desconhecido."))
        if not _finito(corte.profundidade) or corte.profundidade < 0:
            p.append(Problema(ERRO, f"{bc}.profundidade", f"{onde}: corte {corte.titulo} com profundidade inválida."))
        if not pontos_ok:
            p.append(Problema(ERRO, bc, f"{onde}: corte {corte.titulo} com coordenadas inválidas."))
        elif math.dist(corte.a, corte.b) <= 1e-6:
            p.append(Problema(ERRO, bc, f"{onde}: corte {corte.titulo} com as duas pontas no mesmo ponto."))
    return p


def _problemas_dos_niveis_auxiliares(pav: Pavimento, b: str) -> list[Problema]:
    """K.9a: número inteiro ≥ 1 e único na planta; desnível finito e diferente de zero (zero é a própria planta)."""
    p: list[Problema] = []
    vistos: set[int] = set()
    for j, n in enumerate(pav.niveis_auxiliares):
        bn = f"{b}.niveis_auxiliares[{j}]"
        if not isinstance(n, NivelAuxiliar):
            p.append(Problema(ERRO, bn, f"{pav.nome}: nível auxiliar inválido."))
            continue
        if not isinstance(n.numero, int) or isinstance(n.numero, bool) or not 1 <= n.numero <= 9:
            p.append(Problema(ERRO, f"{bn}.numero", f"{pav.nome}: número do nível auxiliar deve ser inteiro de 1 a 9."))
        elif n.numero in vistos:
            p.append(Problema(ERRO, f"{bn}.numero", f"{pav.nome}: nível auxiliar {n.numero} repetido."))
        else:
            vistos.add(n.numero)
        if not _finito(n.desnivel) or abs(n.desnivel) <= 1e-9:
            p.append(Problema(ERRO, f"{bn}.desnivel",
                              f"{pav.nome}: desnível do nível auxiliar {n.numero} deve ser diferente de zero."))
    return p


def _problemas_das_referencias_de_nivel(pav: Pavimento, b: str) -> list[Problema]:
    """K.9a: laje e viga (e as exceções por ocorrência delas) só apontam nível auxiliar que existe na planta."""
    p: list[Problema] = []
    existentes = {n.numero for n in pav.niveis_auxiliares if isinstance(n, NivelAuxiliar)}
    for lista, nome_lista in ((pav.vigas, "vigas"), (pav.lajes, "lajes")):
        for j, obj in enumerate(lista):
            valores = [getattr(obj, "nivel_auxiliar", 0)]
            excecoes = getattr(obj, "excecoes", None)
            if isinstance(excecoes, dict):
                valores += [c["nivel_auxiliar"] for c in excecoes.values()
                            if isinstance(c, dict) and "nivel_auxiliar" in c]
            for v in valores:
                if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                    p.append(Problema(ERRO, f"{b}.{nome_lista}[{j}].nivel_auxiliar",
                                      f"{obj.nome}: nível auxiliar deve ser inteiro ≥ 0 (0 = nível da planta)."))
                elif v and v not in existentes:
                    p.append(Problema(ERRO, f"{b}.{nome_lista}[{j}].nivel_auxiliar",
                                      f"{obj.nome}: o nível auxiliar {v} não existe em {pav.nome}."))
    return p




def problemas_dos_criterios_pranchas(projeto: Projeto) -> list[Problema]:
    """Os problemas dos critérios de pranchas (caminho «criterios_pranchas.campo»), na ordem de `validar` (JA.3)."""
    return [Problema(ERRO, f"criterios_pranchas.{campo}", f"Critérios de pranchas: {m}")
            for campo, m in validar_criterios_pranchas(projeto.criterios_pranchas)]

def problemas_dos_criterios(projeto: Projeto) -> list[Problema]:
    """Os problemas das sobrescritas de critério do projeto (caminho «criterios[i]»), na ordem de `validar`. JA.3
    (15/12/2026): a Central de critérios pede só estes a cada edição (antes, `validar` do projeto inteiro: ~0,1–0,2 s
    na OBRA-7 a cada tecla); só leem os critérios e os ids de edifícios e pavimentos."""
    p: list[Problema] = []
    ids_edificios = {e.id for e in projeto.edificios}
    ids_pavimentos = {p_.id for e in projeto.edificios for p_ in e.pavimentos}
    vistos_crit = set()
    for i, c in enumerate(projeto.criterios):
        b = f"criterios[{i}]"
        d = POR_CHAVE_CRITERIO.get(c.chave)
        if d is None:
            p.append(Problema(ERRO, f"{b}.chave", f"Critério desconhecido: {c.chave}."))
            continue
        if c.escopo not in d.escopos:
            p.append(Problema(ERRO, f"{b}.escopo", f"{d.rotulo}: escopo {c.escopo} não permitido "
                                                  f"(permitidos: {', '.join(d.escopos)})."))
        if not d.valido(c.valor):
            from estructo.criterios import mensagem_invalida
            p.append(Problema(ERRO, f"{b}.valor", mensagem_invalida(d)))
        if c.escopo == "edifício" and c.alvo not in ids_edificios:
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: edifício não encontrado."))
        elif c.escopo == "pavimento" and c.alvo not in ids_pavimentos:
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: pavimento não encontrado."))
        elif c.escopo == "elemento" and not c.alvo.strip():
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: informe o elemento."))
        chave_unica = (c.chave, c.escopo, c.alvo if c.escopo != "escritório" else "")
        if chave_unica in vistos_crit:
            p.append(Problema(ERRO, f"{b}.chave", f"{d.rotulo}: sobrescrita repetida no mesmo escopo e alvo."))
        vistos_crit.add(chave_unica)
    return p

def validar(projeto: Projeto, documentos: bool = True, memo_documentos: dict | None = None,
            marcas_documentos: list | None = None) -> list[Problema]:
    """Problemas do projeto. ERRO deixa o projeto incompleto; AVISO só informa.

    `documentos=False` pula a conferência interna de cada documento de desenho (`desenho.documento.validar`), que só
    depende do próprio documento. O `Historico` usa assim na recusa de um comando que não mexe em documento: os erros
    dos documentos são os mesmos antes e depois e não mudam a recusa (revisão de 23/11/2026, item 2 da fila de
    otimização: 97 % do tempo de cada comando no edifício-modelo ia nessa conferência).

    `memo_documentos` (IU.F3, 04/12/2026): o resultado da conferência de cada documento guardado entre chamadas
    ({id: (documento, mensagens)}); quem passa o dicionário o esvazia quando algum documento pode ter mudado (a janela
    principal, pela `Historico.geracao_documentos`). O resultado é o mesmo, na mesma ordem, sem refazer a conferência
    dos documentos a cada edição do modelo (2/3 do tempo de mover um pilar no edifício do Eng. Rodrigo).

    `marcas_documentos` (I4, 11/12/2026): com `documentos=False`, recebe para cada edifício (edifício, posição na lista,
    caminho base) onde os problemas dos documentos entrariam; `com_documentos` os põe lá depois, na mesma ordem desta função."""
    from estructo.modelo import consistencia_planta as cp
    memo = cp.memo_atual()
    with cp.memorizado({} if memo is None else memo):   # J.7: a mesma consistência é pedida mais de uma vez aqui
        return _validar(projeto, documentos, memo_documentos, marcas_documentos)


def com_documentos(problemas: list[Problema], marcas: list, memo_documentos: dict | None = None) -> list[Problema]:
    """I4 (11/12/2026): a lista de `validar(projeto, False, marcas_documentos=marcas)` com os problemas dos documentos
    no lugar e na ordem em que `validar(projeto, True, memo_documentos)` os poria: a mesma lista, sem refazer o resto.
    `marcas`: (edifício, posição na lista, caminho base do edifício), uma por edifício."""
    saida: list[Problema] = []
    inicio = 0
    for e, posicao, base in marcas:
        saida.extend(problemas[inicio:posicao])
        inicio = posicao
        saida.extend(_problemas_dos_documentos(e, base, memo_documentos))
    saida.extend(problemas[inicio:])
    return saida


def _problemas_dos_documentos(e, base: str, memo_documentos: dict | None) -> list[Problema]:
    # M10 (D-1950, 13/12/2026): o documento ainda não montado não se confere (a montagem confere quando ele é pedido)
    from estructo.modelo.documentos_sob_demanda import itens_crus, montado
    return [Problema(ERRO, f"{base}.documentos[{k}]", f"{e.nome}: documento {getattr(d, 'nome', '')}: {m}")
            for k, d in enumerate(itens_crus(e.documentos)) if montado(d)
            for m in _mensagens_do_documento(d, memo_documentos)]


def conferir_documentos(projeto: Projeto, memo: dict) -> dict:
    """M11 (13/12/2026, bloqueio ao abrir a obra): a conferência de cada documento de desenho feita de uma vez, no
    `memo` que `validar`/`com_documentos` usam (`memo_documentos`). Sem Qt: roda na linha que lê o arquivo, enquanto a
    janela de andamento está na tela; a lista de ocorrências depois só acha pronto (OBRA-7: 509 documentos, 0,5 a
    0,9 s que a tela fazia logo depois de abrir o modelador). Mesma função, mesmo resultado. M10 (D-1950): só os
    documentos já montados; os pendentes se conferem ao se montar (`documento.de_dict`)."""
    from estructo.modelo.documentos_sob_demanda import itens_crus, montado
    for e in projeto.edificios:
        for d in itens_crus(e.documentos):                 # M10: só os montados (D-1950)
            if montado(d):
                _mensagens_do_documento(d, memo)
    return memo


def _mensagens_do_documento(d, memo: dict | None) -> list[str]:
    from estructo.desenho.documento import validar as validar_documento
    if memo is None:
        return validar_documento(d)
    guardado = memo.get(id(d))
    if guardado is None or guardado[0] is not d:
        guardado = memo[id(d)] = (d, validar_documento(d))
    return guardado[1]


# MS.3 (11/12/2026, modelador sem travar): a conferência de cada viga, laje, abertura e desenho só depende dele e do
# caminho; fica guardada pela assinatura do objeto (`assinaturas`, pelo valor) e um comando refaz só a dos que mudaram.
# Lugar: (função, caminho). As conferências de uma planta que leem a geometria dela e os pilares (onde cai cada carga
# pontual, posição das RPUs) ficam pelo valor do que leem (`consistencia_planta.chave_da_planta` e os próprios itens).
def _memo_pelo_valor():
    from estructo.modelo.assinaturas import MemoPeloValor
    return MemoPeloValor()


_MEMO_ELEMENTOS = _memo_pelo_valor()
_MEMO_PLANTAS = _memo_pelo_valor()


def _pelo_valor(funcao, objeto, caminho: str) -> list:
    from estructo.modelo.assinaturas import assinatura
    lugar = (funcao, caminho)
    marca = assinatura(objeto)
    achou, problemas = _MEMO_ELEMENTOS.achar(lugar, marca)
    if not achou:
        problemas = funcao(objeto, caminho)
        _MEMO_ELEMENTOS.guardar(lugar, marca, problemas)
    return problemas


def _pela_planta(nome: str, e, pav, caminho: str, itens: list, funcao) -> list:
    from estructo.modelo import consistencia_planta as cp
    from estructo.modelo.assinaturas import assinaturas
    chave = (cp.chave_da_planta(e, pav), caminho, pav.nome, assinaturas(itens))
    achou, problemas = _MEMO_PLANTAS.achar((nome, pav.id), chave)
    if not achou:
        problemas = funcao(e, pav, caminho)
        _MEMO_PLANTAS.guardar((nome, pav.id), chave, problemas)
    return problemas


def _bloco_pelo_valor(bloco, caminho: str, e, pav) -> list:
    """MS.5b (12/12/2026, modelador sem travar): `blocos.validar_bloco` lê o bloco, o id e o nome da planta e os pilares
    ligados a ele (achados pelo id, o último de cada id, como lá); fica guardada por esses valores (os 64 blocos do OBRA-7
    eram conferidos a cada comando, com um dicionário dos 143 pilares por bloco)."""
    from dataclasses import is_dataclass

    from estructo.modelo.assinaturas import assinatura
    from estructo.modelo.blocos import validar_bloco
    pilares = getattr(bloco, "pilares", None)
    if not is_dataclass(bloco) or not isinstance(pilares, list) or not all(isinstance(i, str) for i in pilares):
        return validar_bloco(bloco, caminho, e, pav)
    memo = consistencia_memo_rodada()
    por_id = memo.get(("pilares_por_id", id(e))) if memo is not None else None
    if por_id is None or por_id[0] is not e:
        por_id = (e, {x.id: x for x in e.pilares})
        if memo is not None:
            memo[("pilares_por_id", id(e))] = por_id
    ligados = tuple((i, assinatura(por_id[1][i]) if i in por_id[1] else None) for i in pilares)
    lugar = ("validar_bloco", caminho)
    chave = (assinatura(bloco), pav.id, pav.nome, ligados)
    achou, problemas = _MEMO_ELEMENTOS.achar(lugar, chave)
    if not achou:
        problemas = validar_bloco(bloco, caminho, e, pav)
        _MEMO_ELEMENTOS.guardar(lugar, chave, problemas)
    return problemas


def consistencia_memo_rodada() -> dict | None:
    """O memo de `consistencia_planta.memorizado` em vigor (uma validação, com o modelo parado), ou None."""
    from estructo.modelo import consistencia_planta as cp
    return cp.memo_atual()


def _problemas_das_rpus(e, pav, caminho: str) -> list[Problema]:
    from estructo.modelo.protensao_lajes import posicao_das_rpus
    indice = {r.id: j for j, r in enumerate(pav.rpus)}
    return [Problema(ERRO, f"{caminho}.rpus[{indice.get(ident, 0)}]", f"{pav.nome}: {texto}.",
                     chave=f"LP-RPU:{ident}:{texto.split(':')[0]}") for ident, texto in posicao_das_rpus(pav, e)]


def _problemas_das_cargas_pontuais(e, pav, caminho: str) -> list[Problema]:
    """D-466: carga pontual fora da projeção de pilar, viga ou laje (aviso), pela mesma conta de `onde_cai`.
    MS.5b (12/12/2026, modelador sem travar): as partes de `onde_cai` que só leem a planta (vazios antes dos pilares;
    vigas, fundações e lajes depois) ficam guardadas pelo valor da planta e das cargas (`_cargas_sem_pilares`), e os
    pilares saem dos contornos guardados por pilar (`contornos_pelo_valor`): mover um pilar refaz só o contorno dele."""
    from dataclasses import is_dataclass

    from estructo.cargas.posicao import contornos_pelo_valor, no_pilar
    from estructo.modelo.elementos import validar_carga_pontual
    p: list[Problema] = []
    partes = _cargas_sem_pilares(e, pav)
    pilares = None
    for j, carga in enumerate(pav.cargas_pontuais):     # D-461: nome repetido pode (é só o rótulo)
        bc = f"{caminho}.cargas_pontuais[{j}]"
        p.extend(_pelo_valor(validar_carga_pontual, carga, bc) if is_dataclass(carga)
                 else validar_carga_pontual(carga, bc))
        parte = partes[j]
        if parte is None:
            continue
        ponto, antes, depois = parte
        # D-466: lançar fora é recusado no comando; depois de mover a carga ou a estrutura, fica o aviso
        try:
            if isinstance(ponto, Exception):
                raise ponto
            if isinstance(antes, Exception):
                raise antes
            if antes is not None:
                recebe, motivo = antes[0], antes[2]
            else:
                if pilares is None:
                    pilares = contornos_pelo_valor(e, pav)
                if no_pilar(ponto, pilares):
                    recebe, motivo = "Pilar", ""
                else:
                    if isinstance(depois, Exception):
                        raise depois
                    recebe, motivo = depois[0], depois[2]
        except (TypeError, ValueError, IndexError):
            recebe, motivo = "Laje", ""
        if not recebe:
            p.append(Problema(AVISO, f"{bc}.pontos", f"{carga.nome}: carga {motivo}."))
    return p


_MEMO_CARGAS = None


def _cargas_sem_pilares(e, pav) -> list:
    """Por carga pontual da planta: None se ela não tem um ponto só; senão (ponto em float, resultado de
    `posicao.sobre_vazio` ou None, resultado de `posicao.fora_dos_pilares` ou None quando não é preciso), com a falha
    (TypeError, ValueError, IndexError) guardada no lugar do valor. Guardado pelo valor das cargas e do que essas partes
    leem (aberturas, lajes, vigas, sapatas e blocos)."""
    global _MEMO_CARGAS
    from estructo.cargas.posicao import ContornosDosPilares, fora_dos_pilares, sobre_vazio
    from estructo.modelo.assinaturas import MemoPeloValor, assinaturas
    if _MEMO_CARGAS is None:
        _MEMO_CARGAS = MemoPeloValor()
    chave = (assinaturas(pav.cargas_pontuais), assinaturas(getattr(pav, "aberturas", ())), assinaturas(pav.lajes),
             assinaturas(pav.vigas), assinaturas(getattr(pav, "sapatas", ())), assinaturas(getattr(pav, "blocos", ())),
             assinaturas(getattr(pav, "tubuloes", ())))
    achou, saida = _MEMO_CARGAS.achar(pav.id, chave)
    if achou:
        return saida
    vazios = ContornosDosPilares(e, pav)       # só os vazios dela (a mesma lista de antes, uma vez para todas)
    saida = []
    for carga in pav.cargas_pontuais:
        if not (isinstance(getattr(carga, "pontos", None), list) and len(carga.pontos) == 1):
            saida.append(None)
            continue
        try:
            q = carga.pontos[0]
            ponto = (float(q[0]), float(q[1]))
        except (TypeError, ValueError, IndexError) as erro:
            saida.append((erro, None, None))
            continue
        try:
            antes = sobre_vazio(pav, ponto, vazios)
        except (TypeError, ValueError, IndexError) as erro:
            antes = erro
        depois = None
        if antes is None:
            try:
                depois = fora_dos_pilares(pav, ponto)
            except (TypeError, ValueError, IndexError) as erro:
                depois = erro
        saida.append((ponto, antes, depois))
    _MEMO_CARGAS.guardar(pav.id, chave, saida)
    return saida


def _validar(projeto: Projeto, documentos: bool = True, memo_documentos: dict | None = None,
             marcas_documentos: list | None = None) -> list[Problema]:
    passos = _validar_em_passos(projeto, documentos, memo_documentos, marcas_documentos)
    while True:
        try:
            next(passos)
        except StopIteration as fim:
            return fim.value


def _validar_em_passos(projeto: Projeto, documentos: bool = True, memo_documentos: dict | None = None,
                       marcas_documentos: list | None = None):
    """M5 (12/12/2026, Eng. Rodrigo: comandos do modelador abaixo de 100 ms, conferência «como o TQS, em segundo
    plano»): a validação de `validar` em passos pequenos. Gerador: cada `yield` é um ponto em que a tela pode atender
    outros eventos (um elemento, uma parte da planta, uma regra do edifício); o resultado, devolvido no fim
    (`StopIteration.value`), é a mesma lista, na mesma ordem, porque o código é o mesmo (`_validar` só esgota o gerador).
    Quem esgota aos poucos garante que o modelo não muda entre os passos (`Historico.validar_em_passos`) e envolve cada
    passo no mesmo `consistencia_planta.memorizado`."""
    p: list[Problema] = []
    if not projeto.obra.nome.strip():
        p.append(Problema(ERRO, "obra.nome", "Nome da obra não informado."))
    if not projeto.obra.autores:
        p.append(Problema(AVISO, "obra.autores", "Nenhum autor informado."))
    from estructo.modelo.obra import SIGLAS_UF, problema_documento, separar
    if projeto.obra.uf and projeto.obra.uf not in SIGLAS_UF:
        p.append(Problema(AVISO, "obra.uf", f"Estado «{projeto.obra.uf}» não é uma UF do Brasil."))
    for k, cli in enumerate(projeto.obra.clientes):
        nome, doc = separar(cli)
        if (m := problema_documento(doc)):
            p.append(Problema(AVISO, f"obra.clientes[{k}]", f"Cliente {nome or k + 1}: {m}."))
    p.extend(problemas_dos_criterios_pranchas(projeto))
    if not isinstance(projeto.estilo_3d, EstiloVisualizacao):
        p.append(Problema(ERRO, "estilo_3d", "Estilo de visualização 3D inválido."))
    else:
        p.extend(Problema(ERRO, "estilo_3d", m) for m in projeto.estilo_3d.validar())
    if not isinstance(projeto.estilo_planta, EstiloPlanta):
        p.append(Problema(ERRO, "estilo_planta", "Estilo da planta inválido."))
    else:
        p.extend(Problema(ERRO, "estilo_planta", f"Estilos da planta: {m}") for m in projeto.estilo_planta.validar())
    if projeto.norma not in PERFIS_NORMA:
        p.append(Problema(ERRO, "norma", f"Norma desconhecida: {projeto.norma}."))
    for nome in ("norte", "origem_x", "origem_y", "rotacao_origem", "cota_referencia"):
        if not _finito(getattr(projeto, nome)):
            p.append(Problema(ERRO, nome, "Valor numérico inválido."))
    tipos_titulo = [t.tipo for t in projeto.padroes_titulo]
    for i, padrao in enumerate(projeto.padroes_titulo):
        for erro in padrao.validar():
            p.append(Problema(ERRO, f"padroes_titulo[{i}]", erro))
        if tipos_titulo.count(padrao.tipo) > 1 and tipos_titulo.index(padrao.tipo) == i:
            p.append(Problema(ERRO, f"padroes_titulo[{i}]", f"Padrão de títulos de {padrao.tipo} repetido."))
    for erro in validar_modelos(projeto.modelos_vista):
        p.append(Problema(ERRO, "modelos_vista", erro))
    from estructo.unidades import GRANDEZAS, MAX_CASAS
    for nome, unidade in projeto.unidades.items():
        if nome not in GRANDEZAS or unidade not in GRANDEZAS[nome].fatores:
            p.append(Problema(ERRO, f"unidades.{nome}", f"Unidade {unidade!r} não serve para {nome}."))
    for nome, casas in projeto.casas_decimais.items():
        if nome not in GRANDEZAS or not isinstance(casas, int) or isinstance(casas, bool) or not 0 <= casas <= MAX_CASAS:
            p.append(Problema(ERRO, f"casas_decimais.{nome}", f"Casas decimais de {nome}: inteiro de 0 a {MAX_CASAS}."))
    if not projeto.edificios:
        p.append(Problema(ERRO, "edificios", "Nenhum edifício cadastrado."))
    yield
    for i, e in enumerate(projeto.edificios):
        base = f"edificios[{i}]"
        if not e.nome.strip():
            p.append(Problema(ERRO, f"{base}.nome", "Edifício sem nome."))
        elif [x.nome for x in projeto.edificios].count(e.nome) > 1:
            p.append(Problema(ERRO, f"{base}.nome", f"Nome de edifício repetido: {e.nome}."))
        if e.uso and e.uso not in USOS_EDIFICIO:
            p.append(Problema(ERRO, f"{base}.uso", f"{e.nome}: uso fora da lista ({e.uso})."))
        if e.variante_de:
            from estructo.modelo.variantes import problema_variante
            if (m := problema_variante(projeto, e)):
                p.append(Problema(ERRO, f"{base}.variante_de", f"{e.nome}: {m}"))
        if e.fundacao not in TIPOS_FUNDACAO:
            p.append(Problema(ERRO, f"{base}.fundacao", f"{e.nome}: tipo de fundação desconhecido ({e.fundacao})."))
        if e.modelo_estrutural not in MODELOS_ESTRUTURAIS:
            p.append(Problema(ERRO, f"{base}.modelo_estrutural",
                              f"{e.nome}: modelo estrutural desconhecido ({e.modelo_estrutural})."))
        from estructo.normas.durabilidade_6118 import CLASSES_AGRESSIVIDADE as _CAAS, classe_minima as _cmin
        from estructo.normas.materiais_6118 import fck_em_faixa_indefinida as _faixa
        if e.norma not in PERFIS_NORMA:
            p.append(Problema(ERRO, f"{base}.norma", f"{e.nome}: norma desconhecida ({e.norma})."))
        if e.caa not in _CAAS:
            p.append(Problema(ERRO, f"{base}.caa", f"{e.nome}: classe de agressividade desconhecida ({e.caa})."))
        fcks = [("fck", "vigas e lajes", e.fck), ("fck_pilares", "pilares", e.fck_pilares),
                ("fck_fundacoes", "fundações", e.fck_fundacoes),
                ("fck_protendidos", "elementos protendidos", e.fck_protendidos),
                ("fck_vigas_protendidas", "vigas protendidas", e.fck_vigas_protendidas)]
        fcks += [(f"pavimentos[{k}].fck", f"vigas e lajes de {pv.nome}", pv.fck) for k, pv in enumerate(e.pavimentos)
                 if pv.fck is not None]
        fcks += [(f"pavimentos[{k}].fck_pilares", f"pilares de {pv.nome}", pv.fck_pilares)
                 for k, pv in enumerate(e.pavimentos) if pv.fck_pilares is not None]
        for campo, onde, valor in fcks:
            if not _finito(valor) or not 20.0 <= valor <= 90.0 or _faixa(valor, e.norma):
                # NBR 6118 8.2.1 (C20 a C90) e DUVIDAS D-03 (perfil 2014: sem expressão entre C50 e C55)
                p.append(Problema(ERRO, f"{base}.{campo}", f"{e.nome}: fck de {onde} fora das classes C20 a C90."))
            elif e.caa in _CAAS and valor < _cmin(e.caa_projeto):
                p.append(Problema(AVISO, f"{base}.{campo}",
                                  f"{e.nome}: fck de {onde} abaixo de C{_cmin(e.caa):g}, mínimo da CAA {e.caa} "
                                  "(NBR 6118 tabela 7.1)."))
        from estructo.normas.durabilidade_6118 import ELEMENTOS_EDIFICIO as _ELEM
        for elemento, valor in e.cobrimentos_usuario.items():
            if elemento not in _ELEM:
                p.append(Problema(ERRO, f"{base}.cobrimentos_usuario", f"{e.nome}: elemento desconhecido ({elemento})."))
            elif not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{base}.cobrimentos_usuario.{elemento}",
                                  f"{e.nome}: cobrimento de {elemento} deve ser maior que zero."))
        if e.cobrimentos_usuario and not e.justificativa_cobrimento.strip():
            p.append(Problema(ERRO, f"{base}.justificativa_cobrimento",
                              f"{e.nome}: cobrimento do usuário exige justificativa."))
        if not e.pavimentos:
            p.append(Problema(ERRO, f"{base}.pavimentos", f"{e.nome or 'Edifício'} sem pavimentos."))
        p += _problemas_de_cortes(e.cortes, base, e.nome or "Edifício", ("edificio",))
        nomes: set[str] = set()
        cotas: list[float] = []
        ids_corpos = {c.id for c in e.corpos}
        nomes_corpos = [c.nome for c in e.corpos]
        for k, corpo in enumerate(e.corpos):
            if not corpo.nome.strip():
                p.append(Problema(ERRO, f"{base}.corpos[{k}].nome", "Corpo sem nome."))
            elif nomes_corpos.count(corpo.nome) > 1:
                p.append(Problema(ERRO, f"{base}.corpos[{k}].nome", f"Nome de corpo repetido: {corpo.nome}."))
        for k, junta in enumerate(e.juntas):
            b = f"{base}.juntas[{k}]"
            if junta.corpo_a not in ids_corpos or junta.corpo_b not in ids_corpos:
                p.append(Problema(ERRO, b, f"Junta {junta.nome or k + 1}: corpos não encontrados."))
            elif junta.corpo_a == junta.corpo_b:
                p.append(Problema(ERRO, b, f"Junta {junta.nome or k + 1}: liga o corpo a ele mesmo."))
            if not _finito(junta.abertura) or junta.abertura <= 0:
                p.append(Problema(ERRO, f"{b}.abertura", f"Junta {junta.nome or k + 1}: abertura deve ser maior que zero."))
        for k, pav in enumerate(e.pavimentos):
            b = f"{base}.pavimentos[{k}]"
            if not pav.nome.strip():
                p.append(Problema(ERRO, f"{b}.nome", "Pavimento sem nome."))
            elif pav.nome in nomes:
                p.append(Problema(ERRO, f"{b}.nome", f"Nome de pavimento repetido: {pav.nome}."))
            nomes.add(pav.nome)
            # pé-direito até o pavimento de baixo (26/11/2026): zero só no mais baixo, que não tem pavimento abaixo
            mais_baixo = all(not _finito(q.cota) or q.cota >= pav.cota for q in e.pavimentos) if _finito(pav.cota) else False
            if not _finito(pav.pe_direito) or pav.pe_direito < 0 or (pav.pe_direito <= 0 and not mais_baixo):
                p.append(Problema(ERRO, f"{b}.pe_direito", f"{pav.nome}: pé-direito deve ser maior que zero "
                                                           "(só o pavimento mais baixo tem zero)."))
            elif pav.pe_direito <= 0 and isinstance(pav.repeticoes, int) and pav.repeticoes > 1:
                p.append(Problema(ERRO, f"{b}.pe_direito", f"{pav.nome}: pavimento que se repete precisa de "
                                                           "pé-direito maior que zero."))
            p += _problemas_de_cortes(pav.cortes, b, pav.nome, ("local", "completo"),
                                      {c.titulo for c in e.cortes})
            if not _finito(pav.cota):
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota inválida."))
            elif any(abs(pav.cota - c) < 1e-6 for c in cotas):
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota repetida no mesmo edifício."))
            else:
                cotas.append(pav.cota)
            if pav.tipo not in TIPOS_PAVIMENTO:
                p.append(Problema(ERRO, f"{b}.tipo", f"{pav.nome}: tipo desconhecido ({pav.tipo})."))
            if not isinstance(pav.repeticoes, int) or isinstance(pav.repeticoes, bool) or pav.repeticoes < 1:
                p.append(Problema(ERRO, f"{b}.repeticoes", f"{pav.nome}: repetições deve ser inteiro ≥ 1."))
            p += _problemas_dos_niveis_auxiliares(pav, b)
        for k, mensagem in problemas_ordem_pavimentos(e):
            p.append(Problema(ERRO, f"{base}.pavimentos[{k}].tipo", mensagem))
        from estructo.modelo.elementos import validar_desenho
        from estructo.modelo.elementos import validar_abertura, validar_laje, validar_pilar, validar_relacoes, validar_viga
        from estructo.modelo.pavimento_tipo import validar_excecoes
        nomes_pilares = _Contagem([pl.nome for pl in e.pilares])
        for k, pilar in enumerate(e.pilares):
            p.extend(validar_pilar(e, pilar, f"{base}.pilares[{k}]"))
            if pilar.nome and nomes_pilares.count(pilar.nome) > 1:
                p.append(Problema(ERRO, f"{base}.pilares[{k}].nome", f"{e.nome}: nome de pilar repetido ({pilar.nome})."))
            yield
        nomes_barras = _Contagem([b.nome for b in e.barras_metalicas])          # MET.20c
        for k, barra in enumerate(e.barras_metalicas):
            p.extend(validar_barra(barra, f"{base}.barras_metalicas[{k}]"))
            if barra.nome and nomes_barras.count(barra.nome) > 1:
                p.append(Problema(ERRO, f"{base}.barras_metalicas[{k}].nome", f"{e.nome}: nome de barra repetido ({barra.nome})."))
        nomes_nos = _Contagem([n.nome for n in e.nos_metalicos])                # MET.20g
        for k, no in enumerate(e.nos_metalicos):
            p.extend(validar_no(no, f"{base}.nos_metalicos[{k}]"))
            if no.nome and nomes_nos.count(no.nome) > 1:
                p.append(Problema(ERRO, f"{base}.nos_metalicos[{k}].nome", f"{e.nome}: nome de nó repetido ({no.nome})."))
        for k, carga in enumerate(e.cargas_de_plano):                           # MET.35
            p.extend(validar_carga_de_plano(carga, f"{base}.cargas_de_plano[{k}]"))
        p.extend(Problema(ERRO, f"{base}.conjuntos_metalicos", f"{e.nome}: {m}") for m in validar_conjuntos(e.conjuntos_metalicos))
        p.extend(validar_pecas_soldadas(e, base))                              # MET.25
        p.extend(Problema(ERRO, f"{base}.ligacoes_metalicas", f"{e.nome}: {m}") for m in validar_ligacoes(e.ligacoes_metalicas))      # MET.28
        p.extend(Problema(ERRO, f"{base}.ligacoes_projeto", f"{e.nome}: {m}") for m in validar_ligacoes_de_projeto(e.ligacoes_projeto))      # MET.29
        p.extend(Problema(ERRO, f"{base}.numeracao_metalica", f"{e.nome}: {m}") for m in validar_numeracao(e.numeracao_metalica))      # AS.2
        p.extend(Problema(ERRO, f"{base}.organizacao_metalica", f"{e.nome}: {m}") for m in validar_organizacao(e.organizacao_metalica))      # AS.8
        p.extend(Problema(ERRO, f"{base}.detalhamentos_metalicos", f"{e.nome}: {m}") for m in validar_detalhamentos(e.detalhamentos_metalicos))
        p.extend(Problema(ERRO, f"{base}.casos_ignorados", f"{e.nome}: {m}") for m in validar_casos_ignorados(e.casos_ignorados))      # AS.1
        p.extend(Problema(ERRO, f"{base}.vistas_trabalho", f"{e.nome}: {m}") for m in validar_vistas_de_trabalho(e.vistas_trabalho))
        p.extend(Problema(ERRO, f"{base}.vistas_desenho", f"{e.nome}: {m}") for m in validar_vistas_de_desenho(e.vistas_desenho))
        ids_pavimentos = {pv.id for pv in e.pavimentos}
        from estructo.desenho.esquema_plotagem import validar_sobreposicao
        from estructo.desenho.estilos_plotagem import validar as validar_estilos
        p.extend(Problema(ERRO, f"{base}.estilos_plotagem", f"{e.nome}: estilos de plotagem: {m}")
                 for m in validar_estilos(getattr(e, "estilos_plotagem", {})))
        p.extend(Problema(ERRO, f"{base}.esquema_plotagem", f"{e.nome}: esquema de plotagem: {m}")
                 for m in validar_sobreposicao(e.esquema_plotagem))
        from estructo.desenho.config_dwg import validar_sobreposicao as validar_dwg
        p.extend(Problema(ERRO, f"{base}.config_dwg", f"{e.nome}: configuração do DWG: {m}")
                 for m in validar_dwg(getattr(e, "config_dwg", {})))
        from estructo.desenho.estilos_anotacao import validar as validar_estilos_anotacao
        p.extend(Problema(ERRO, f"{base}.estilos_anotacao", f"{e.nome}: estilos de anotação: {m}")
                 for m in validar_estilos_anotacao(getattr(e, "estilos_anotacao", {})))
        if isinstance(e.vento, Vento):
            p.extend(Problema(ERRO, f"{base}.vento.{campo}", f"{e.nome}: {m}") for campo, m in validar_vento(e.vento))
        else:
            p.append(Problema(ERRO, f"{base}.vento", f"{e.nome}: dados de vento inválidos."))
        from estructo.modelo.empuxo import gama_sat_do_criterio
        p.extend(Problema(ERRO, caminho, f"{e.nome}: {m}")                 # P.6c7; γsat vazio = critério (P.6c7c)
                 for caminho, m in validar_empuxo(getattr(e, "empuxo", None), f"{base}.empuxo",
                                                  gama_sat_do_criterio(projeto, e)))
        from estructo.modelo import pre_moldado as pm                      # PRE.3
        p.extend(Problema(ERRO, f"{base}.{campo}", f"{e.nome}: {m}") for campo, m in pm.validar(e))
        p.extend(Problema(AVISO, f"{base}.{campo}", f"{e.nome}: {m}")
                 for _c, campo, m in pm.alertas(e, projeto.criterios))
        registro = e.processamento
        mensagens = (validar_registro(registro) if isinstance(registro, RegistroProcessamento)
                     else ["registro de processamento inválido."])
        p.extend(Problema(ERRO, f"{base}.processamento", f"{e.nome}: {m}") for m in mensagens)
        for k, anotacao in enumerate(e.anotacoes):
            ba = f"{base}.anotacoes[{k}]"
            p.extend(Problema(ERRO, ba, f"{e.nome}: {m}") for m in validar_anotacao(anotacao))
            if isinstance(anotacao.pavimento_id, str) and anotacao.pavimento_id and anotacao.pavimento_id not in ids_pavimentos:
                p.append(Problema(AVISO, f"{ba}.pavimento_id",
                                  f"{e.nome}: anotação {anotacao.titulo} cita uma planta que não existe mais."))
        for k, modelo in enumerate(getattr(e, "modelos_ifc", [])):
            p.extend(Problema(ERRO, f"{base}.modelos_ifc[{k}]", f"{e.nome}: {m}") for m in validar_modelo_ifc(modelo))
        p.extend(Problema(ERRO, f"{base}.vistas_salvas", f"{e.nome}: {m}")
                 for m in validar_vistas(getattr(e, "vistas_salvas", [])))
        p.extend(Problema(ERRO, f"{base}.grupos_3d", f"{e.nome}: {m}")
                 for m in validar_grupos(getattr(e, "grupos_3d", [])))
        p.extend(Problema(ERRO, f"{base}.caixas_corte", f"{e.nome}: {m}")
                 for m in validar_caixas(getattr(e, "caixas_corte", [])))
        for k, folha in enumerate(e.folhas):
            bf = f"{base}.folhas[{k}]"
            p.extend(Problema(ERRO, bf, f"{e.nome}: {m}") for m in validar_folha(folha))
            if isinstance(folha.pavimento_id, str) and folha.pavimento_id and folha.pavimento_id not in ids_pavimentos:
                p.append(Problema(AVISO, f"{bf}.pavimento_id",
                                  f"{e.nome}: a folha {folha.titulo} é de uma planta que não existe mais."))
        ids_folhas = {f.id for f in e.folhas}
        ids_documentos = ids_dos_documentos(e.documentos)     # M10: sem montar os pendentes
        if documentos:                                    # P.7a: documentos do projeto (D-262)
            p.extend(_problemas_dos_documentos(e, base, memo_documentos))
        elif marcas_documentos is not None:              # I4: onde entrariam (`com_documentos`)
            marcas_documentos.append((e, len(p), base))
        yield
        for k, v in enumerate(e.vistas_folha):
            bv = f"{base}.vistas_folha[{k}]"
            p.extend(Problema(ERRO, bv, f"{e.nome}: {m}") for m in validar_vista(v))
            if v.folha_id not in ids_folhas:
                p.append(Problema(ERRO, f"{bv}.folha_id", f"{e.nome}: {v.nome or 'vista'} numa folha que não existe.",
                                  chave=f"vista-sem-folha:{v.id}"))
            if v.documento_id not in ids_documentos:
                p.append(Problema(ERRO, f"{bv}.documento_id",
                                  f"{e.nome}: {v.nome or 'vista'} de um documento que não existe.",
                                  chave=f"vista-sem-documento:{v.id}"))
        yield
        for k, pav in enumerate(e.pavimentos):
            nomes_vigas = _Contagem([v.nome for v in pav.vigas])
            for j, viga in enumerate(pav.vigas):
                bv = f"{base}.pavimentos[{k}].vigas[{j}]"
                p.extend(_pelo_valor(validar_viga, viga, bv))
                if viga.nome and nomes_vigas.count(viga.nome) > 1:
                    p.append(Problema(ERRO, f"{bv}.nome", f"{pav.nome}: nome de viga repetido ({viga.nome})."))
                yield
            p += _problemas_das_referencias_de_nivel(pav, f"{base}.pavimentos[{k}]")
            nomes_lajes = _Contagem([lj.nome for lj in pav.lajes])
            for j, laje in enumerate(pav.lajes):
                bl = f"{base}.pavimentos[{k}].lajes[{j}]"
                p.extend(_pelo_valor(validar_laje, laje, bl))
                if laje.rampa and (laje.nivel_inicio is not None or laje.nivel_fim is not None):       # VI.10e7
                    from estructo.modelo.niveis import validar_niveis
                    p.extend(validar_niveis(e, laje, pav.id, bl))
                if laje.nome and nomes_lajes.count(laje.nome) > 1:
                    p.append(Problema(ERRO, f"{bl}.nome", f"{pav.nome}: nome de laje repetido ({laje.nome})."))
                yield
            nomes_aberturas = _Contagem([a.nome for a in pav.aberturas])
            for j, abertura in enumerate(pav.aberturas):
                ba = f"{base}.pavimentos[{k}].aberturas[{j}]"
                p.extend(_pelo_valor(validar_abertura, abertura, ba))
                if abertura.nome and nomes_aberturas.count(abertura.nome) > 1:
                    p.append(Problema(ERRO, f"{ba}.nome", f"{pav.nome}: nome de abertura repetido ({abertura.nome})."))
            yield
            from estructo.modelo.elementos import validar_escada
            from estructo.modelo.escadas import validar_apoios_escada
            from estructo.modelo.niveis import validar_niveis
            nomes_escadas = _Contagem([x.nome for x in pav.escadas])
            for j, escada in enumerate(pav.escadas):            # K.9b1
                be = f"{base}.pavimentos[{k}].escadas[{j}]"
                p.extend(validar_escada(escada, be))
                p.extend(validar_niveis(e, escada, pav.id, be))            # K.10a: níveis vinculados
                p.extend(validar_apoios_escada(e, escada, be))             # K.10b: apoios
                if escada.nome and nomes_escadas.count(escada.nome) > 1:
                    p.append(Problema(ERRO, f"{be}.nome", f"{pav.nome}: nome de escada repetido ({escada.nome})."))
            from estructo.modelo.blocos import validar_bloco
            nomes_blocos = _Contagem([x.nome for x in pav.blocos])
            pilares_em_blocos: list[str] = []
            for j, bloco in enumerate(pav.blocos):               # Q.2b
                bb = f"{base}.pavimentos[{k}].blocos[{j}]"
                p.extend(_bloco_pelo_valor(bloco, bb, e, pav))
                if bloco.nome and nomes_blocos.count(bloco.nome) > 1:
                    p.append(Problema(ERRO, f"{bb}.nome", f"{pav.nome}: nome de bloco repetido ({bloco.nome})."))
                if isinstance(bloco.pilares, list):
                    repetidos = [i for i in dict.fromkeys(bloco.pilares) if i in pilares_em_blocos]
                    if repetidos:
                        p.append(Problema(ERRO, f"{bb}.pilares", f"{bloco.nome}: pilar já ligado a outra fundação."))
                    pilares_em_blocos += [i for i in dict.fromkeys(bloco.pilares) if isinstance(i, str)]
            yield
            # P.6i1 (combinado com Blocos): sapatas e vigas alavanca; um pilar nasce numa fundação só (blocos e sapatas)
            from estructo.modelo.sapatas import validar_sapata, validar_viga_alavanca
            nomes_sapatas = _Contagem([x.nome for x in pav.sapatas])
            for j, sapata in enumerate(pav.sapatas):
                bs = f"{base}.pavimentos[{k}].sapatas[{j}]"
                p.extend(validar_sapata(sapata, bs, e, pav))
                if sapata.nome and nomes_sapatas.count(sapata.nome) > 1:
                    p.append(Problema(ERRO, f"{bs}.nome", f"{pav.nome}: nome de sapata repetido ({sapata.nome})."))
                if isinstance(sapata.pilares, list):
                    if [i for i in dict.fromkeys(sapata.pilares) if i in pilares_em_blocos]:
                        p.append(Problema(ERRO, f"{bs}.pilares", f"{sapata.nome}: pilar já ligado a outra fundação."))
                    pilares_em_blocos += [i for i in dict.fromkeys(sapata.pilares) if isinstance(i, str)]
            from estructo.modelo.tubuloes import validar_tubulao
            nomes_tubuloes = _Contagem([x.nome for x in pav.tubuloes])
            for j, tubulao in enumerate(pav.tubuloes):           # SE.6b1
                bt = f"{base}.pavimentos[{k}].tubuloes[{j}]"
                p.extend(validar_tubulao(tubulao, bt, e, pav))
                if tubulao.nome and nomes_tubuloes.count(tubulao.nome) > 1:
                    p.append(Problema(ERRO, f"{bt}.nome", f"{pav.nome}: nome de tubulão repetido ({tubulao.nome})."))
                if isinstance(tubulao.pilares, list):
                    if any(i in pilares_em_blocos for i in tubulao.pilares):
                        p.append(Problema(ERRO, f"{bt}.pilares", f"{tubulao.nome}: pilar já ligado a outra fundação."))
                    pilares_em_blocos += [i for i in dict.fromkeys(tubulao.pilares) if isinstance(i, str)]
            nomes_va = _Contagem([x.nome for x in pav.vigas_alavanca])
            for j, va in enumerate(pav.vigas_alavanca):
                bv = f"{base}.pavimentos[{k}].vigas_alavanca[{j}]"
                p.extend(validar_viga_alavanca(va, bv, e, pav))
                if va.nome and nomes_va.count(va.nome) > 1:
                    p.append(Problema(ERRO, f"{bv}.nome", f"{pav.nome}: nome de viga alavanca repetido ({va.nome})."))
            from estructo.modelo.muros import aviso_sobrecarga_do_muro, validar_empuxo_do_muro, validar_muro
            nomes_muros = _Contagem([x.nome for x in pav.muros])
            for j, muro in enumerate(pav.muros):                 # P.6c1
                bm = f"{base}.pavimentos[{k}].muros[{j}]"
                p.extend(validar_muro(muro, bm))
                p.extend(validar_empuxo_do_muro(e, muro, bm, projeto))   # P.6c7: a sobreposição com o do edifício
                p.extend(aviso_sobrecarga_do_muro(e, muro, bm, projeto))  # D-450: q abaixo do mínimo
                p.extend(validar_niveis(e, muro, pav.id, bm))            # P.6c7d: níveis vinculados
                if muro.nome and nomes_muros.count(muro.nome) > 1:
                    p.append(Problema(ERRO, f"{bm}.nome", f"{pav.nome}: nome de muro repetido ({muro.nome})."))
            from estructo.modelo.cortinas import validar_cortina
            nomes_cortinas = _Contagem([x.nome for x in pav.cortinas])
            for j, cortina in enumerate(pav.cortinas):           # P.6h1
                bc = f"{base}.pavimentos[{k}].cortinas[{j}]"
                p.extend(validar_cortina(cortina, bc))
                p.extend(validar_empuxo_do_muro(e, cortina, bc, projeto))   # a mesma regra do muro
                p.extend(validar_niveis(e, cortina, pav.id, bc))
                if cortina.nome and nomes_cortinas.count(cortina.nome) > 1:
                    p.append(Problema(ERRO, f"{bc}.nome", f"{pav.nome}: nome de cortina repetido ({cortina.nome})."))
            from estructo.modelo.piscinas import validar_parede, validar_piscina
            nomes_par = _Contagem([x.nome for x in pav.paredes])
            for j, par in enumerate(pav.paredes):                # PS.3
                bp = f"{base}.pavimentos[{k}].paredes[{j}]"
                p.extend(validar_parede(par, bp))
                if par.nome and nomes_par.count(par.nome) > 1:
                    p.append(Problema(ERRO, f"{bp}.nome", f"{pav.nome}: nome de parede repetido ({par.nome})."))
            for j, pis in enumerate(pav.piscinas):               # PS.3
                p.extend(validar_piscina(pis, pav, f"{base}.pavimentos[{k}].piscinas[{j}]"))
            from estructo.modelo.sondagens import validar_sondagem
            nomes_sond = _Contagem([x.nome for x in pav.sondagens])
            for j, sond in enumerate(pav.sondagens):             # P.17f
                bs_ = f"{base}.pavimentos[{k}].sondagens[{j}]"
                p.extend(validar_sondagem(sond, bs_))
                if sond.nome and nomes_sond.count(sond.nome) > 1:
                    p.append(Problema(ERRO, f"{bs_}.nome", f"{pav.nome}: nome de sondagem repetido ({sond.nome})."))
            yield
            from estructo.modelo.elementos import validar_furo_viga
            vigas_da_planta = {v.id: v for v in pav.vigas}
            nomes_furos = _Contagem([f.nome for f in pav.furos_viga])
            for j, furo in enumerate(pav.furos_viga):           # J.3b
                bf = f"{base}.pavimentos[{k}].furos_viga[{j}]"
                p.extend(validar_furo_viga(furo, vigas_da_planta.get(furo.viga_id), bf))
                if furo.nome and nomes_furos.count(furo.nome) > 1:
                    p.append(Problema(ERRO, f"{bf}.nome", f"{pav.nome}: nome de furo repetido ({furo.nome})."))
            nomes_consolos = _Contagem([c.nome for c in pav.consolos])
            for j, consolo in enumerate(pav.consolos):          # P.12e1c
                bc = f"{base}.pavimentos[{k}].consolos[{j}]"
                p.extend(validar_consolo(e, pav, consolo, bc))
                if consolo.nome and nomes_consolos.count(consolo.nome) > 1:
                    p.append(Problema(ERRO, f"{bc}.nome", f"{pav.nome}: nome de consolo repetido ({consolo.nome})."))
            from estructo.modelo.elementos import (validar_carga_cobertura,
                                                   validar_impacto_pilar)
            for j, imp in enumerate(pav.impactos_pilar):        # D-465
                p.extend(validar_impacto_pilar(imp, f"{base}.pavimentos[{k}].impactos_pilar[{j}]",
                                               {pl.id for pl in e.pilares}))
            for j, carga in enumerate(pav.cargas_cobertura):    # D-464
                p.extend(validar_carga_cobertura(carga, f"{base}.pavimentos[{k}].cargas_cobertura[{j}]"))
            from estructo.modelo.elementos import validar_carga_reservatorio
            for j, carga in enumerate(pav.cargas_reservatorio):  # D-470
                p.extend(validar_carga_reservatorio(carga, f"{base}.pavimentos[{k}].cargas_reservatorio[{j}]"))
            from estructo.modelo.elementos import validar_carga_empuxo
            cotas_pav = {q.id: q.cota for q in e.pavimentos if _finito(q.cota)}
            for j, carga in enumerate(pav.cargas_empuxo):        # EMP.1 (D-2274)
                p.extend(validar_carga_empuxo(carga, f"{base}.pavimentos[{k}].cargas_empuxo[{j}]", cotas_pav,
                                              pav.cota))
            from estructo.modelo.protensao_lajes import validar_cabo, validar_linha_cotagem, validar_rpu, validar_rte
            for j, linha in enumerate(pav.linhas_cotagem_cabos):  # LP.6
                p.extend(validar_linha_cotagem(linha, f"{base}.pavimentos[{k}].linhas_cotagem_cabos[{j}]"))
            for j, cabo in enumerate(pav.cabos_laje):           # LP.5
                p.extend(validar_cabo(cabo, f"{base}.pavimentos[{k}].cabos_laje[{j}]"))
            for j, rpu in enumerate(pav.rpus):                  # LP.1a
                p.extend(validar_rpu(rpu, f"{base}.pavimentos[{k}].rpus[{j}]"))
            yield
            if pav.rpus:                                         # LP.10b: erro grave (Eng. Rodrigo, 07/12/2026)
                p.extend(_pela_planta("rpus", e, pav, f"{base}.pavimentos[{k}]", pav.rpus, _problemas_das_rpus))
            for j, rte in enumerate(pav.rtes):
                p.extend(validar_rte(rte, f"{base}.pavimentos[{k}].rtes[{j}]"))
            yield
            if pav.cargas_pontuais:
                p.extend(_pela_planta("cargas_pontuais", e, pav, f"{base}.pavimentos[{k}]", pav.cargas_pontuais,
                                      _problemas_das_cargas_pontuais))
            yield
            for j, desenho in enumerate(pav.desenhos):          # J.3h: nome repetido pode (é desenho)
                p.extend(_pelo_valor(validar_desenho, desenho, f"{base}.pavimentos[{k}].desenhos[{j}]"))
                yield
            from estructo.modelo.volumetria import validar_volumetria
            nomes_vol = _Contagem([o.nome for o in pav.volumetria])
            for j, obj in enumerate(pav.volumetria):            # N.1: fora da consistência estrutural
                bo = f"{base}.pavimentos[{k}].volumetria[{j}]"
                p.extend(validar_volumetria(obj, bo))
                if obj.nome and nomes_vol.count(obj.nome) > 1:
                    p.append(Problema(ERRO, f"{bo}.nome", f"{pav.nome}: nome de objeto de volumetria repetido ({obj.nome})."))
            yield
        p.extend(validar_relacoes(e, base))
        p.extend(validar_familias(e, base))                     # P.12e1c
        from estructo.modelo.sondagens import validar_escolhas
        p.extend(validar_escolhas(e, base))                     # SE.7b
        yield
        from estructo.modelo.casos_carga import validar_casos
        p.extend(validar_casos(e, base))                        # D-460
        yield
        from estructo.modelo.elementos import validar_eixos
        p.extend(validar_eixos(e, base))
        from estructo.modelo.titulos_planta import validar_grupos as validar_grupos_titulos
        p.extend(validar_grupos_titulos(e, base))               # G.18
        p.extend(validar_excecoes(e, base))
        yield
        ordenados = sorted((x for x in e.pavimentos if _finito(x.cota) and _finito(x.pe_direito)
                            and isinstance(x.repeticoes, int)), key=lambda x: x.cota)
        for baixo, cima in zip(ordenados, ordenados[1:]):
            # pé-direito até o de baixo (26/11/2026): o de cima fica a pé-direito dele acima da última repetição do de baixo
            ultima = baixo.cota + baixo.pe_direito * (max(baixo.repeticoes, 1) - 1)
            esperado = ultima + cima.pe_direito
            if ultima > cima.cota - 1e-6:
                p.append(Problema(ERRO, base, f"{baixo.nome} invade {cima.nome}: a última repetição fica na cota "
                                              f"{ultima:.3f} m, não abaixo de {cima.cota:.3f} m."))
            elif abs(esperado - cima.cota) > 1e-6 and max(cima.repeticoes, 1) == 1:
                p.append(Problema(AVISO, base, f"{cima.nome}: pé-direito {cima.pe_direito:.3f} m não confere com a "
                                               f"distância até {baixo.nome} ({cima.cota - ultima:.3f} m)."))
    from estructo.normas.materiais_6118 import fck_em_faixa_indefinida as _faixa_mat
    for i, m in enumerate(projeto.materiais):
        b = f"materiais[{i}]"
        if not m.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Material sem nome."))
        if m.tipo not in TIPOS_MATERIAL:
            p.append(Problema(ERRO, f"{b}.tipo", f"{m.nome}: tipo desconhecido ({m.tipo})."))
        if not _finito(m.resistencia) or m.resistencia <= 0:
            p.append(Problema(ERRO, f"{b}.resistencia", f"{m.nome}: resistência deve ser maior que zero."))
        elif m.tipo == "concreto" and not 20.0 <= m.resistencia <= 90.0:
            # NBR 6118:2014 8.2.1: classes C20 a C90
            p.append(Problema(ERRO, f"{b}.resistencia", f"{m.nome}: fck fora das classes C20 a C90 (NBR 6118 8.2.1)."))
        elif m.tipo == "concreto" and any(_faixa_mat(m.resistencia, nm) for nm in
                                          {projeto.norma, *(e.norma for e in projeto.edificios)}):
            # perfil 2014 (do projeto ou de algum edifício): 8.2.5 e 8.2.8 sem expressão entre C50 e C55 (D-03)
            p.append(Problema(ERRO, f"{b}.resistencia",
                              f"{m.nome}: fck entre 50 e 55 MPa não tem expressão definida na NBR 6118:2014 "
                              "(8.2.5, 8.2.8); use C50 ou C55 (DUVIDAS D-03)."))
        if m.tipo == "concreto" and m.agregado not in AGREGADOS:
            p.append(Problema(ERRO, f"{b}.agregado", f"{m.nome}: agregado desconhecido ({m.agregado})."))
        if m.nome and [x.nome for x in projeto.materiais].count(m.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de material repetido: {m.nome}."))
        if m.modulo is not None and (not _finito(m.modulo) or m.modulo <= 0):
            p.append(Problema(ERRO, f"{b}.modulo", f"{m.nome}: módulo deve ser maior que zero."))
        if not _finito(m.peso_especifico) or m.peso_especifico <= 0:
            p.append(Problema(ERRO, f"{b}.peso_especifico", f"{m.nome}: peso específico deve ser maior que zero."))
    for i, s in enumerate(projeto.secoes):
        b = f"secoes[{i}]"
        if not s.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Seção sem nome."))
        elif [x.nome for x in projeto.secoes].count(s.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de seção repetido: {s.nome}."))
        try:
            validar_parametros(s.forma, s.parametros)
        except SecaoInvalida as erro:
            sufixo = f".{erro.parametro}" if erro.parametro else ""
            p.append(Problema(ERRO, f"{b}.parametros{sufixo}", f"{s.nome}: {erro}."))
        for chave, valor in s.overrides.items():
            if not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{b}.overrides.{chave}", f"{s.nome}: valor substituto de {chave} deve ser maior que zero."))
    yield
    from estructo.normas.durabilidade_6118 import CLASSES_AGRESSIVIDADE, ELEMENTOS, classe_minima
    p.extend(problemas_dos_criterios(projeto))
    if not isinstance(projeto.funcionalidades, list):
        p.append(Problema(ERRO, "funcionalidades", "Funcionalidades devem ser uma lista."))
    else:
        for i, f in enumerate(projeto.funcionalidades):
            if not isinstance(f, str) or f not in POR_CHAVE_FUNCIONALIDADE:
                p.append(Problema(ERRO, f"funcionalidades[{i}]", f"Funcionalidade desconhecida: {f}."))
            elif f in FUNCIONALIDADES_OBRIGATORIAS:
                p.append(Problema(ERRO, f"funcionalidades[{i}]", f"{f} é sempre ligada; não vai na lista."))
        if len(set(map(str, projeto.funcionalidades))) != len(projeto.funcionalidades):
            p.append(Problema(ERRO, "funcionalidades", "Funcionalidade repetida."))
    if not projeto.regioes:
        p.append(Problema(ERRO, "regioes", "Nenhuma região de agressividade ambiental cadastrada."))
    nomes_regioes = [r.nome for r in projeto.regioes]
    for i, r in enumerate(projeto.regioes):
        b = f"regioes[{i}]"
        if not r.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Região sem nome."))
        elif nomes_regioes.count(r.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de região repetido: {r.nome}."))
        if r.caa not in CLASSES_AGRESSIVIDADE:
            p.append(Problema(ERRO, f"{b}.caa", f"{r.nome}: classe de agressividade desconhecida ({r.caa})."))
        for elemento, valor in r.cobrimentos_usuario.items():
            if elemento not in ELEMENTOS:  # regiões do projeto
                p.append(Problema(ERRO, f"{b}.cobrimentos_usuario", f"{r.nome}: elemento desconhecido ({elemento})."))
            elif not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{b}.cobrimentos_usuario", f"{r.nome}: cobrimento de {elemento} deve ser maior que zero."))
        if r.cobrimentos_usuario and not r.justificativa.strip():
            p.append(Problema(ERRO, f"{b}.justificativa", f"{r.nome}: cobrimento alterado sem justificativa."))
    caas = [r.caa for r in projeto.regioes if r.caa in CLASSES_AGRESSIVIDADE]
    if caas:
        pior = max(caas, key=CLASSES_AGRESSIVIDADE.index)
        minimo = classe_minima(pior)
        for i, m in enumerate(projeto.materiais):
            if m.tipo == "concreto" and _finito(m.resistencia) and m.resistencia < minimo:
                p.append(Problema(AVISO, f"materiais[{i}].resistencia",
                                  f"{m.nome}: abaixo de C{minimo:g}, mínimo da CAA {pior} "
                                  f"(NBR 6118 tabela 7.1); confira onde este concreto é usado."))
    incendio_ligado = isinstance(projeto.funcionalidades, list) and "incendio" in projeto.funcionalidades
    if projeto.incendio.trrf == 0:
        if incendio_ligado:   # funcionalidade desligada: não cobra o TRRF (D.2B.6)
            p.append(Problema(AVISO, "incendio.trrf", "TRRF não informado (NBR 14432)."))
    elif (not isinstance(projeto.incendio.trrf, int) or isinstance(projeto.incendio.trrf, bool)
          or projeto.incendio.trrf < 0):
        p.append(Problema(ERRO, "incendio.trrf", "TRRF deve ser um número inteiro de minutos."))
    elif incendio_ligado and not projeto.incendio.origem_trrf.strip():
        p.append(Problema(AVISO, "incendio.origem_trrf", "Informe de onde vem o TRRF (NBR 14432, grupo, altura)."))
    yield
    ids = projeto.todos_os_ids()
    repetidos = {i for i, n in Counter(ids).items() if n > 1}    # I4: contagem única (era O(n²) com list.count)
    for i in sorted(repetidos):
        p.append(Problema(ERRO, "id", f"ID repetido: {i}."))
    return p


# --- criação e cópia de edifícios (pedido do Eng. Rodrigo, 07/11/2026) --------------------------
def criterios_iniciais_do_edificio(projeto: Projeto, edificio: Edificio, data: str = "") -> list[Criterio]:
    """Conjunto de critérios próprio do edifício: uma sobrescrita de escopo "edifício" para cada
    critério do catálogo que aceita esse escopo e que o edifício ainda não tem, com o valor vigente
    no escritório (ou o padrão da norma). Depois disso o edifício não muda quando o escritório muda,
    como os critérios por edifício do TQS."""
    from estructo.criterios import CATALOGO, valor_efetivo
    ja_tem = {c.chave for c in projeto.criterios if c.escopo == "edifício" and c.alvo == edificio.id}
    escritorio = [c for c in projeto.criterios if c.escopo == "escritório"]
    novos = []
    for d in CATALOGO:
        if "edifício" not in d.escopos or d.chave in ja_tem:
            continue
        v = valor_efetivo(d.chave, escritorio, projeto.norma)
        origem = "escritório" if v.escopo == "escritório" else "padrão"
        novos.append(Criterio(d.chave, v.valor, "edifício", edificio.id, f"cópia do {origem}", data))
    return novos


def edificio_padrao(projeto: Projeto, nome: str = "Edifício") -> Edificio:
    """Edifício em branco com os padrões do projeto: norma, durabilidade da região principal e o
    primeiro concreto cadastrado. Ponto de partida da janela Dados do edifício."""
    e = Edificio(nome)
    e.norma = projeto.norma if projeto.norma in PERFIS_NORMA else PERFIS_NORMA[0]
    if projeto.regioes:
        e.caa, e.controle_rigoroso = projeto.regioes[0].caa, projeto.regioes[0].controle_rigoroso
    concretos = [m for m in projeto.materiais if m.tipo == "concreto" and _finito(m.resistencia)]
    if concretos:
        e.fck = e.fck_pilares = e.fck_fundacoes = float(concretos[0].resistencia)
    garantir_fundacao(e)
    return e


def garantir_fundacao(edificio: Edificio) -> Pavimento | None:
    """Todo edifício tem o pavimento Fundação (pedido de 08/11/2026). Sem ele, cria um logo abaixo
    do pavimento mais baixo (ou na cota padrão, se não há pavimento). Devolve o pavimento criado."""
    if any(p.tipo == "Fundação" for p in edificio.pavimentos):
        return None
    cota, altura = FUNDACAO_PADRAO
    cotas = [p.cota for p in edificio.pavimentos if _finito(p.cota)]
    if cotas:
        cota = min(cotas) - altura
    nomes = {p.nome for p in edificio.pavimentos}
    nome, n = "Fundação", 2
    while nome in nomes:
        nome, n = f"Fundação {n}", n + 1
    pav = Pavimento(nome, cota, 0.0, "Fundação")      # pé-direito zero: não há pavimento abaixo (26/11/2026)
    # o mais baixo de antes passa a ter a fundação abaixo: o pé-direito dele é a distância até ela (o que se repete
    # guarda o dele, que é também a distância entre as repetições)
    for q in edificio.pavimentos:
        if _finito(q.cota) and cotas and q.cota == min(cotas) and (q.repeticoes or 1) <= 1:
            q.pe_direito = altura
    from estructo.modelo.titulos_planta import instancias_faltantes
    pav.desenhos.extend(instancias_faltantes(edificio, pav))     # G.18: a planta nova recebe os títulos replicados
    edificio.pavimentos.insert(0, pav)
    return pav


def problemas_fundacao(edificio: Edificio) -> list[str]:
    """Pendências do pavimento Fundação: tem que existir, ser um só e ser o mais baixo."""
    fundacoes = [p for p in edificio.pavimentos if p.tipo == "Fundação"]
    if not fundacoes:
        return ["O edifício precisa de um pavimento Fundação."]
    if len(fundacoes) > 1:
        return ["Só pode haver um pavimento Fundação."]
    f = fundacoes[0]
    if _finito(f.cota) and any(_finito(p.cota) and p.cota < f.cota for p in edificio.pavimentos):
        return ["O pavimento Fundação deve ser o mais baixo do edifício."]
    return []


def adicionar_edificio(projeto: Projeto, edificio: Edificio, data: str = "") -> Edificio:
    """Acrescenta o edifício ao projeto e cria o conjunto de critérios dele (cópia do padrão)."""
    projeto.edificios.append(edificio)
    ligar_funcionalidade(projeto, edificio)            # PRE.3
    projeto.criterios.extend(criterios_iniciais_do_edificio(projeto, edificio, data))
    return edificio


def _religar_guardadas(origem: Edificio, novo: Edificio, mapa: dict[str, str]) -> None:
    """T.7e: as armaduras guardadas da cópia apontam para os elementos dela (os ids novos, na mesma ordem dos do original)."""
    if not origem.armaduras_guardadas:
        return
    import re
    ids = dict(mapa)
    ids.update((a.id, b.id) for a, b in zip(origem.pilares, novo.pilares))
    for p, q in zip(origem.pavimentos, novo.pavimentos):
        for campo in ("vigas", "blocos", "sapatas", "lajes"):
            ids.update((a.id, b.id) for a, b in zip(getattr(p, campo), getattr(q, campo)))
    novo.armaduras_guardadas = {k: re.sub(r'"([^"\\\\]{1,64})"', lambda m: f'"{ids.get(m[1], m[1])}"', v)
                                for k, v in origem.armaduras_guardadas.items()}


def duplicar_edificio(projeto: Projeto, origem: Edificio, nome: str) -> Edificio:
    """Cópia do edifício com ids novos e uma cópia independente dos critérios dele (edifício e
    pavimentos): os dois podem seguir com critérios diferentes."""
    import copy as _copy
    novo = _copy.deepcopy(origem)
    novo.nome, novo.id = nome, novo_id()
    novo.ponte_tekla = {}                                    # TK.2b: as peças no Tekla são do original
    mapa = {origem.id: novo.id}
    for pav in novo.pavimentos:
        antigo, pav.id = pav.id, novo_id()
        mapa[antigo] = pav.id
    corpos = {}
    for corpo in novo.corpos:
        antigo, corpo.id = corpo.id, novo_id()
        corpos[antigo] = corpo.id
    for junta in novo.juntas:
        junta.id = novo_id()
        junta.corpo_a, junta.corpo_b = corpos.get(junta.corpo_a, ""), corpos.get(junta.corpo_b, "")
    from estructo.modelo.elementos import religar_elementos
    religar_elementos(novo, mapa)
    _religar_guardadas(origem, novo, mapa)
    projeto.edificios.append(novo)
    for c in [c for c in projeto.criterios if c.escopo in ("edifício", "pavimento") and c.alvo in mapa]:
        copia = _copy.deepcopy(c)
        copia.id, copia.alvo = novo_id(), mapa[c.alvo]
        projeto.criterios.append(copia)
    projeto.criterios.extend(criterios_iniciais_do_edificio(projeto, novo))
    return novo


def completar_criterios_dos_edificios(projeto: Projeto) -> int:
    """Projetos anteriores a 07/11/2026: dá a cada edifício o conjunto próprio que faltar.
    Devolve quantas sobrescritas foram criadas."""
    total = 0
    for e in projeto.edificios:
        novos = criterios_iniciais_do_edificio(projeto, e)
        projeto.criterios.extend(novos)
        total += len(novos)
    return total


def uso_da_lista(texto: str) -> str:
    """Uso gravado como texto livre (antes da lista fechada) → item da lista, ou vazio."""
    if texto in USOS_EDIFICIO:
        return texto
    t = texto.strip().casefold()
    for uso in USOS_EDIFICIO:
        if t and uso.casefold().startswith(t[:6]):
            return uso
    return ""
