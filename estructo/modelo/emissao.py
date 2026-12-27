"""Folhas e lista de emissão (D.2O.2, pedidos DOC-02 e DOC-13 de 07/11/2026). Sem Qt e sem desenho.

Uma folha pertence a um pavimento do edifício (ou ao edifício todo, pavimento vazio) e entra na lista de
emissão com um status: em edição, aguardando emissão, emitida ou atualizar (emitida e depois alterada).
Emitir uma folha sobe a revisão: a primeira emissão é a revisão 0, como no carimbo usual (R00, R01…).
P.7g (DOC-20, DOC-21): a folha emitida que muda (modelador, detalhe de armadura ou disposição da folha, ver
`invalidacao`) passa a "Atualizar" (na tela, «atualizar detalhamento», com sinal vermelho) e guarda em `alteracoes` o
que mudou. Atualizar e confirmar gera a revisão seguinte com a descrição dos elementos alterados («Alterado
detalhamento das vigas V101, V110 e V115»), e a folha fica aguardando emissão; emitir grava a revisão pendente. O
histórico das revisões fica em `revisoes` e vai para a tabela de revisões do carimbo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

FORMATOS_FOLHA = ("A0", "A1", "A2", "A3", "A4")
# 07/12/2026 (pedido do Eng. Rodrigo): A0 estendido do escritório, 898 mm de altura e 1200/1400/1600 mm de comprimento,
# só para as plantas de fôrmas (e a de locação); fora da série A, não entra na troca automática de formato
FORMATOS_ESTENDIDOS = ("A0-EXT1", "A0-EXT2", "A0-EXT3")
CONTEUDOS_COM_ESTENDIDO = ("Formas", "Locação")


def formatos_do_conteudo(conteudo: str) -> tuple[str, ...]:
    """Os formatos que a folha do `conteudo` pode ter: a série A e, nas plantas de fôrmas, o A0 estendido."""
    return FORMATOS_ESTENDIDOS + FORMATOS_FOLHA if conteudo in CONTEUDOS_COM_ESTENDIDO else FORMATOS_FOLHA
EM_EDICAO, AGUARDANDO, EMITIDA, ATUALIZAR = "Em edição", "Aguardando emissão", "Emitida", "Atualizar"
STATUS_EMISSAO = (EM_EDICAO, AGUARDANDO, EMITIDA, ATUALIZAR)
# pedido do Eng. Rodrigo (25/11/2026): a fase do projeto em cada folha, escolhida na lista de emissão; enquanto não é
# «Liberado para obra», a folha sai com a tarja «PROJETO NÃO LIBERADO PARA EXECUÇÃO!» sobre o carimbo
FASES_FOLHA = ("Estudo preliminar", "Projeto básico", "Projeto executivo", "Liberado para obra")
LIBERADO_OBRA = FASES_FOLHA[3]
SIGLAS_FASE = dict(zip(FASES_FOLHA, ("EP", "PB", "PE", "LO")))   # no código da folha (decisão de 25/11/2026)
FASE_PADRAO = FASES_FOLHA[2]       # hipótese: a folha nova é do projeto executivo (troca-se na lista de emissão)
# Conteúdo da folha, só para nomear e ordenar até o G11A (padrão de nomenclatura do escritório no G11A)
CONTEUDOS_FOLHA = ("Formas", "Locação", "Cargas", "Armação de pilares", "Armação de vigas", "Armação de lajes",
                   "Armação de fundações", "Escadas e reservatórios", "Detalhes", "Memorial de cálculo", "Outro",
                   "Perspectivas",     # G.10 (26/11/2026): a folha «PERSPECTIVAS DA ESTRUTURA»
                   # 07/12/2026 (sequência das folhas do Eng. Rodrigo): as lajes protendidas em folha própria, logo
                   # depois das lajes do pavimento, e os cortes do edifício no fim do projeto
                   "Armação de lajes protendidas", "Cortes",
                   # OBRA-3 R02 (09/12/2026, folha 016 da entrega): as vigas protendidas em folha própria, logo depois
                   # das vigas do pavimento (passiva, elevação dos cabos e tabela de protensão)
                   "Armação de vigas protendidas",
                   # PRE.4 (24/12/2026): o desenho de fôrma de cada peça pré-moldada, do edifício inteiro
                   "Peças pré-moldadas",
                   # MET.22 (25/12/2026): a montagem e a fabricação da estrutura metálica, do edifício inteiro
                   "Estrutura metálica")
CONTEUDO_PROTENDIDAS = "Armação de lajes protendidas"
CONTEUDO_VIGAS_PROTENDIDAS = "Armação de vigas protendidas"
CONTEUDO_CORTES = "Cortes"
CONTEUDO_PECAS = "Peças pré-moldadas"
CONTEUDO_METALICA = "Estrutura metálica"
# P.9f: o memorial de cálculo é um item da lista de emissão como as folhas (status, revisão, «atualizar»); sai em PDF
CONTEUDO_MEMORIAL = "Memorial de cálculo"


# alteração pendente: [natureza, tipo, nome]; natureza = o que mudou na folha
DETALHAMENTO, FORMA, ANOTACAO, DISPOSICAO, DADOS = "detalhamento", "forma", "anotacao", "disposicao", "dados"
LIBERACAO = "liberacao"            # 25/11/2026: a folha passou para «Liberado para obra» (entra como revisão)
FRASE_LIBERACAO = "Liberado para obra"
ROTULO_ATUALIZAR = "Atualizar detalhamento"          # o status "Atualizar" na tela (DOC-20)
PRIMEIRA_EMISSAO = "Emissão inicial da prancha"      # pedido de 07/11/2026
# tipo (dos comandos ou do documento) → (plural, singular, artigo) para a descrição da revisão
CATEGORIAS = {
    "Viga": ("vigas", "viga", "a"), "Pilar": ("pilares", "pilar", "o"), "Laje": ("lajes", "laje", "a"),
    "Escada": ("escadas", "escada", "a"), "BlocoEstacas": ("blocos", "bloco", "o"), "Sapata": ("sapatas", "sapata", "a"),
    "Tubulao": ("tubulões", "tubulão", "o"),
    "VigaAlavanca": ("vigas alavanca", "viga alavanca", "a"), "Muro": ("muros", "muro", "o"),
    "Abertura": ("aberturas", "abertura", "a"), "FechamentoBordo": ("bordos", "bordo", "o"),
    "BarraMetalica": ("barras metálicas", "barra metálica", "a"), "NoMetalico": ("nós", "nó", "o"),
    "CargaDePlano": ("cargas em plano", "carga em plano", "a"),
    "LigacaoMetalica": ("ligações metálicas", "ligação metálica", "a"),
    "LigacaoDeProjeto": ("ligações dimensionadas", "ligação dimensionada", "a"),
    "ChapaMetalica": ("chapas metálicas", "chapa metálica", "a"), "ParafusosMetalicos": ("grupos de parafusos", "grupo de parafusos", "o"),
    "Consolo": ("consolos", "consolo", "o"), "FamiliaConsolo": ("famílias de consolo", "família de consolo", "a"),
    "FuroViga": ("furos de viga", "furo de viga", "o"),
    "CargaPontual": ("cargas pontuais", "carga pontual", "a"),
    "CargaCobertura": ("cargas de cobertura", "carga de cobertura", "a"),
    "AlinhamentoAlvenaria": ("alinhamentos de alvenaria", "alinhamento de alvenaria", "o"),
    "ImpactoPilar": ("impactos em pilar", "impacto em pilar", "o"),
    "CargaReservatorio": ("reservatórios", "reservatório", "o"),
    "CargaEmpuxo": ("cargas de empuxo", "carga de empuxo", "a"),
    "armadura_viga": ("vigas", "viga", "a"), "armadura_pilar": ("pilares", "pilar", "o"),
    "armadura_laje": ("lajes", "laje", "a"), "armadura_fundacao": ("fundações", "fundação", "a"),
    "armadura_muro": ("muros", "muro", "o"), "puncao": ("armaduras de punção", "armadura de punção", "a"),
    "sapata": ("sapatas", "sapata", "a"), "alavanca": ("vigas alavanca", "viga alavanca", "a"),
    "muro": ("muros", "muro", "o"), "armadura_escada": ("escadas", "escada", "a"),
    "armadura_piscina": ("piscinas", "piscina", "a"), "forma_piscina": ("fôrmas de piscina", "fôrma de piscina", "a"), "piscina": ("piscinas", "piscina", "a"),
    "detalhe_tipico": ("detalhes típicos", "detalhe típico", "o"), "planta_formas": ("plantas de fôrmas", "planta de fôrmas", "a"),
    "corte_edificio": ("cortes", "corte", "o"),
    "armadura_consolo": ("consolos", "consolo", "o"), "armadura_calice": ("cálices", "cálice", "o"),
    "forma_pre_moldado": ("peças pré-moldadas", "peça pré-moldada", "a"),
    "estrutura_metalica": ("desenhos da estrutura metálica", "desenho da estrutura metálica", "o"),
    "planta_cargas": ("reações na tabela geral de cargas", "reações na tabela geral de cargas", "a"),
}


@dataclass
class RevisaoFolha:
    numero: int = 0                # 0 = R00
    data: str = ""                 # dd/mm/aaaa
    descricao: str = ""
    emitida: bool = True           # False: gerada ao atualizar, ainda aguardando emissão
    # P.7p: os elementos que mudaram nesta revisão (detalhamento ou fôrma), para a nuvem de revisão na folha
    elementos: list = field(default_factory=list)

    @property
    def rotulo(self) -> str:
        return f"R{self.numero:02d}"


@dataclass
class Folha:
    titulo: str = ""
    conteudo: str = CONTEUDOS_FOLHA[0]
    formato: str = "A1"
    pavimento_id: str = ""         # vazio = folha do edifício (cortes, 3D, detalhes gerais)
    status: str = EM_EDICAO
    revisao: int = -1              # -1 = nunca emitida; a primeira emissão é a revisão 0
    data_emissao: str = ""         # dd/mm/aaaa da última emissão
    id: str = field(default_factory=_novo_id)
    revisoes: list = field(default_factory=list)     # RevisaoFolha, da primeira à última (P.7g)
    alteracoes: list = field(default_factory=list)   # [natureza, tipo, nome] desde a última revisão (P.7g)
    fase: str = FASE_PADRAO        # 25/11/2026: estudo preliminar, básico, executivo ou liberado para obra
    # 27/11/2026 (pedido do Eng. Rodrigo, 12h59 Cuiabá): (largura, altura) em mm da área reservada do corte
    # esquemático nesta folha, ajustada ao corte (até uma folha A4); () = a dos critérios de pranchas
    area_corte: tuple = ()
    # EO.2 (07/12/2026, OBRA-3): a planta de fôrmas que só cabe na escala da vista usando o pé da folha ocupa a faixa
    # reservada aos detalhes típicos (como na entrega real: planta na altura toda, detalhes típicos ao lado dela)
    planta_no_pe: bool = False
    # 10/12/2026 (Eng. Rodrigo, OBRA-7 002/003): obra em blocos sobre estacas sai com duas plantas de locação; a folha
    # da planta de locação das estacas tem "estacas" (`desenho.locacao_estacas`); "" = a planta de fôrmas do pavimento
    locacao: str = ""
    # SF.1 (Eng. Rodrigo, 19/12/2026: «modificações salvas, seja nas fôrmas ou armaduras, resultem em um status da
    # prancha como desatualizado»): o que mudou no modelo ou nos detalhes depois que os desenhos da folha foram montados
    # ou atualizados, [natureza, tipo, nome], em qualquer status da emissão. Vazio = em dia. Não é a revisão da emissão
    # (`alteracoes`, só na folha emitida): sai ao atualizar a folha (`marcar_em_dia`), não ao emitir uma revisão
    desatualizada: list = field(default_factory=list)
    # CB.1 (19/12/2026, pedido do Eng. Rodrigo): os campos do carimbo preenchidos ou mudados à mão nesta folha
    # (chave de `carimbo.CAMPOS_EDITAVEIS` → texto); o que não está aqui sai automático dos dados do projeto
    carimbo_manual: dict = field(default_factory=dict)

    @property
    def liberada(self) -> bool:
        return self.fase == LIBERADO_OBRA

    @property
    def rotulo_revisao(self) -> str:
        return "—" if self.revisao < 0 else f"R{self.revisao:02d}"


@dataclass
class VistaFolha:
    """P.7a (D-262): uma vista na folha, viva: aponta para um documento de desenho do edifício (`Edificio.documentos`)
    e diz em que escala e onde do papel ele aparece. O ponto `origem` do documento (m) cai em `posicao` (mm de papel,
    a partir do canto inferior esquerdo da folha); `recorte` (xmin, ymin, xmax, ymax em m do documento) limita o que
    aparece, vazio = o documento todo. Editar o documento muda a folha sem refazer a vista."""
    folha_id: str = ""
    documento_id: str = ""
    escala: int = 50                       # 1:N
    posicao: tuple[float, float] = (0.0, 0.0)     # mm de papel
    origem: tuple[float, float] = (0.0, 0.0)      # m, no documento
    recorte: tuple = ()                    # () ou (xmin, ymin, xmax, ymax) em m do documento
    nome: str = ""
    id: str = field(default_factory=_novo_id)
    revisao: int = 0                       # contagem do histórico (H.4), não a revisão da emissão


ESCALA_MINIMA, ESCALA_MAXIMA = 1, 10000


def validar_vista(v: VistaFolha) -> list[str]:
    nome = v.nome or "Vista"
    erros = []
    if not isinstance(v.escala, int) or isinstance(v.escala, bool) or not ESCALA_MINIMA <= v.escala <= ESCALA_MAXIMA:
        erros.append(f"{nome}: escala 1:{v.escala} fora de 1:{ESCALA_MINIMA} a 1:{ESCALA_MAXIMA}.")
    for campo in ("posicao", "origem"):
        par = getattr(v, campo)
        if not (isinstance(par, (tuple, list)) and len(par) == 2
                and all(isinstance(c, (int, float)) and not isinstance(c, bool) and c == c and abs(c) < 1e9
                        for c in par)):
            erros.append(f"{nome}: {campo} deve ser um par de números.")
    r = v.recorte
    if r and not (isinstance(r, (tuple, list)) and len(r) == 4 and all(isinstance(c, (int, float)) for c in r)
                  and r[0] < r[2] and r[1] < r[3]):
        erros.append(f"{nome}: recorte deve ser (xmin, ymin, xmax, ymax) com o mínimo menor que o máximo.")
    return erros


def validar_folha(f: Folha) -> list[str]:
    textos = ("titulo", "conteudo", "formato", "pavimento_id", "status", "data_emissao", "fase")
    errados = [c for c in textos if not isinstance(getattr(f, c), str)]
    if errados:
        return [f"Folha com campos que deveriam ser texto: {', '.join(errados)}."]
    erros = []
    nome = f.titulo or "Folha"
    if not f.titulo.strip():
        erros.append("Folha sem título.")
    for campo, lista in (("conteudo", CONTEUDOS_FOLHA), ("formato", formatos_do_conteudo(f.conteudo)),
                         ("status", STATUS_EMISSAO),
                         ("fase", FASES_FOLHA)):
        if getattr(f, campo) not in lista:
            erros.append(f"{nome}: {campo} desconhecido ({getattr(f, campo)}).")
    if not isinstance(f.revisao, int) or isinstance(f.revisao, bool) or f.revisao < -1:
        erros.append(f"{nome}: revisão deve ser inteiro ≥ 0 (ou −1 se nunca emitida).")
    elif f.status in (EMITIDA, ATUALIZAR) and f.revisao < 0:
        erros.append(f"{nome}: status {f.status} sem nenhuma emissão registrada.")
    if not isinstance(f.revisoes, list) or not all(isinstance(r, RevisaoFolha) for r in f.revisoes):
        erros.append(f"{nome}: histórico de revisões inválido.")
    elif f.revisoes and (any(b.numero != a.numero + 1 for a, b in zip(f.revisoes, f.revisoes[1:]))
                         or f.revisoes[-1].numero != f.revisao):
        # o histórico pode começar depois da R00 (folha emitida antes da P.7g, sem histórico gravado)
        erros.append(f"{nome}: histórico de revisões fora de ordem (uma revisão depois da outra, até a atual).")
    return erros


def _lista_nomes(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _chave_natural(nome: str):
    import re
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.casefold()) for t in re.split(r"(\d+)", nome) if t]


def descricao_das_alteracoes(alteracoes) -> str:
    """A descrição da revisão (DOC-21): por natureza e por tipo, na ordem em que apareceram, os nomes em ordem natural.
    «Alterado detalhamento das vigas V101, V110 e V115»; «Alterada a fôrma do pilar P3»; partes separadas por «; »."""
    grupos: dict[tuple[str, str], list[str]] = {}
    outras: list[str] = []
    for natureza, tipo, nome in alteracoes:
        if natureza == ANOTACAO:
            frase = "Alteradas as anotações da planta"
        elif natureza == DISPOSICAO:
            frase = "Alterada a disposição dos detalhes na folha"
        elif natureza == DADOS:
            frase = "Alterados os dados do edifício"
        elif natureza == LIBERACAO:
            frase = FRASE_LIBERACAO
        else:
            nomes = grupos.setdefault((natureza, tipo), [])
            if nome and nome not in nomes:
                nomes.append(nome)
            continue
        if frase not in outras:
            outras.append(frase)
    partes = []
    for (natureza, tipo), nomes in grupos.items():
        plural, singular, artigo = CATEGORIAS.get(tipo, ("elementos", "elemento", "o"))
        nomes = sorted(nomes, key=_chave_natural)
        inicio = "Alterado detalhamento" if natureza == DETALHAMENTO else "Alterada a fôrma"
        if not nomes:
            partes.append(f"{inicio} d{artigo}s {plural}")
        elif len(nomes) == 1:
            partes.append(f"{inicio} d{artigo} {singular} {nomes[0]}")
        else:
            partes.append(f"{inicio} d{artigo}s {plural} {_lista_nomes(nomes)}")
    return "; ".join(partes + outras)


def registrar_alteracao(f: Folha, natureza: str, tipo: str, nome: str) -> bool:
    """Folha emitida (ou já a atualizar) que mudou: passa a "Atualizar" e guarda o que mudou (sem repetir).
    As que nunca foram emitidas, ou aguardam a emissão de uma revisão, não guardam: a próxima emissão as leva."""
    if f.status not in (EMITIDA, ATUALIZAR):
        return False
    f.status = ATUALIZAR
    item = [natureza, tipo, nome]
    if item not in f.alteracoes:
        f.alteracoes.append(item)
    return True


def marcar_desatualizada(f: Folha, natureza: str, tipo: str, nome: str) -> bool:
    """SF.1: a folha (gerada, emitida ou não) cujo desenho ficou para trás guarda o que mudou, sem repetir. Devolve se
    a marca é nova (a folha estava em dia)."""
    nova = not f.desatualizada
    item = [natureza, tipo, nome]
    if item not in f.desatualizada:
        f.desatualizada.append(item)
    return nova


def marcar_em_dia(f: Folha) -> bool:
    """SF.1: os desenhos da folha foram refeitos do modelo de agora. Devolve se havia marca."""
    havia = bool(f.desatualizada)
    f.desatualizada = []
    return havia


ROTULO_DESATUALIZADA = "Desatualizada"     # SF.1: na lista de emissão, na árvore e na aba da folha


def descricao_desatualizada(f: Folha) -> str:
    """SF.1: «Alterada a fôrma das vigas V101 e V102» etc., na mesma frase da descrição das revisões."""
    return descricao_das_alteracoes(f.desatualizada) if f.desatualizada else ""


def trocar_fase(f: Folha, fase: str) -> bool:
    """A fase da folha (pedido do Eng. Rodrigo, 25/11/2026). Passar para «Liberado para obra» entra como revisão: a
    folha emitida passa a «Atualizar» com «Liberado para obra» na descrição (a que nunca saiu leva a liberação na
    primeira emissão). As outras trocas (estudo preliminar, básico, executivo) não geram revisão: só mudam a
    nomenclatura da prancha. Devolve se a troca pede revisão."""
    if fase not in FASES_FOLHA:
        raise ValueError(f"fase desconhecida: {fase}")
    revisao = fase == LIBERADO_OBRA and f.fase != LIBERADO_OBRA
    f.fase = fase
    if revisao:
        registrar_alteracao(f, LIBERACAO, "", "")
    return revisao


def elementos_alterados(alteracoes) -> list[str]:
    """P.7p: os nomes dos elementos com detalhamento ou fôrma alterados, sem repetir, em ordem natural."""
    nomes = []
    for natureza, _tipo, nome in alteracoes:
        if natureza in (DETALHAMENTO, FORMA) and nome and nome not in nomes:
            nomes.append(nome)
    return sorted(nomes, key=_chave_natural)


def _pendente(f: Folha) -> RevisaoFolha | None:
    return f.revisoes[-1] if f.revisoes and not f.revisoes[-1].emitida else None


def atualizar_detalhamento(f: Folha, data: str, descricao: str = "") -> RevisaoFolha:
    """Atualizar e confirmar (DOC-21): a revisão seguinte, com a descrição das alterações (ou a dada), aguardando a
    emissão. Só para a folha a atualizar."""
    if f.status != ATUALIZAR:
        raise ValueError(f"a folha {f.titulo} não está para atualizar")
    f.revisao += 1
    r = RevisaoFolha(f.revisao, data, descricao.strip() or descricao_das_alteracoes(f.alteracoes) or "Revisão", False,
                     elementos_alterados(f.alteracoes))
    f.revisoes.append(r)
    f.alteracoes = []
    f.status = AGUARDANDO
    return r


def emitir(f: Folha, data: str, descricao: str = "") -> None:
    """Registra a emissão: a revisão pendente (gerada ao atualizar), ou a revisão seguinte (R00 na primeira,
    «Emissão inicial da prancha»), com data e status Emitida. A folha a atualizar ganha a descrição das alterações."""
    r = _pendente(f)
    if r is None:
        f.revisao += 1
        texto = descricao.strip() or (PRIMEIRA_EMISSAO if f.revisao == 0
                                      else descricao_das_alteracoes(f.alteracoes) or "Revisão")
        r = RevisaoFolha(f.revisao, data, texto, elementos=elementos_alterados(f.alteracoes))
        f.revisoes.append(r)
    r.emitida, r.data = True, data
    f.alteracoes = []
    f.data_emissao = data
    f.status = EMITIDA


def e_memorial(f: Folha) -> bool:
    return f.conteudo == CONTEUDO_MEMORIAL


def marcar_alterada(f: Folha) -> None:
    """Folha emitida que mudou depois passa a "Atualizar"; as outras ficam como estão."""
    if f.status == EMITIDA:
        f.status = ATUALIZAR


def salvar_folha(f: Folha) -> bool:
    """P.7k (DOC-18): salvar a folha montada a deixa «aguardando emissão». Só a folha em edição muda: a emitida segue
    a revisão (P.7g) e a que já aguarda fica como está. Devolve se mudou."""
    if f.status != EM_EDICAO:
        return False
    f.status = AGUARDANDO
    return True


def contagem_por_status(folhas: list[Folha]) -> dict[str, int]:
    return {s: sum(f.status == s for f in folhas) for s in STATUS_EMISSAO}


def da_planta(folhas: list[Folha], pavimento_id: str) -> list[Folha]:
    return [f for f in folhas if f.pavimento_id == pavimento_id]


# EO.5 (07/12/2026): pilares com o assunto da entrega real, «Armadura dos pilares».
# P.7o: o título da folha no modelo do escritório (assunto das referências 005, 011 e 028); o pavimento vai na primeira
# linha do assunto do carimbo, então não entra no título
TITULOS_ESCRITORIO = {
    "Formas": "Planta de fôrmas", "Locação": "Planta de locação", "Cargas": "Cargas",
    "Armação de pilares": "Armadura dos pilares", "Armação de vigas": "Det. armadura das vigas",
    "Armação de lajes": "Det. armadura das lajes", "Armação de fundações": "Det. armadura das fundações",
    "Escadas e reservatórios": "Det. armadura das escadas", "Perspectivas": "Perspectivas da estrutura",
    "Armação de lajes protendidas": "Det. armadura das lajes protendidas", "Cortes": "Cortes do edifício",
    "Armação de vigas protendidas": "Det. armadura das vigas protendidas",
    CONTEUDO_PECAS: "Peças pré-moldadas", CONTEUDO_METALICA: "Estrutura metálica",
    "Locação das estacas": "Planta de locação das estacas",      # 10/12/2026: o título da folha das estacas
}


# --- sequência das folhas do projeto (pedido do Eng. Rodrigo, 07/12/2026 12h16–12h18 Cuiabá) -------------------------
# 1 perspectivas; 2 plantas de locação (estacas, pilares, sapatas); 3 fundações (sapatas, blocos, estacas, muros de
# arrimo, piscina e reservatórios enterrados); 4 armadura dos pilares; 5 cada pavimento de baixo para cima: planta de
# fôrmas, armadura das vigas, das lajes, das lajes protendidas e os detalhes da protensão; as peças pré-moldadas (PRE.4); 6 por fim, os cortes do
# edifício. O memorial (item da lista de emissão) fica depois de tudo.
GRUPOS_SEQUENCIA = {"Perspectivas": 0, "Locação": 1, "Armação de fundações": 2, "Armação de pilares": 3,
                    CONTEUDO_PECAS: 4.5, CONTEUDO_METALICA: 4.6, "Cortes": 5, CONTEUDO_MEMORIAL: 6}
ORDEM_NO_PAVIMENTO = {"Formas": 0, "Armação de vigas": 1, "Armação de vigas protendidas": 1.5, "Armação de lajes": 2,
                      "Armação de lajes protendidas": 3, "Escadas e reservatórios": 4, "Cargas": 5, "Detalhes": 6,
                      "Outro": 7}
TIPO_FUNDACAO = "Fundação"


ROTULOS_TIPO = {"Formas": "Planta de fôrmas", "Armação de pilares": "Armadura de pilares",
                "Armação de vigas": "Armadura de vigas", "Armação de lajes": "Armadura de lajes",
                "Armação de lajes protendidas": "Armadura de lajes protendidas",
                "Armação de vigas protendidas": "Armadura de vigas protendidas",
                "Armação de fundações": "Armadura de fundações", "Escadas e reservatórios": "Escadas e reservatórios",
                "Perspectivas": "Perspectivas", "Cortes": "Cortes do edifício"}


def rotulo_do_tipo(conteudo: str) -> str:
    """O tipo da folha como aparece na lista de emissão e na marca d'água da tela (07/12/2026)."""
    return ROTULOS_TIPO.get(conteudo, conteudo)


def chave_da_sequencia(folha: Folha, pavimentos) -> tuple:
    """A posição da folha na sequência padrão do projeto. `pavimentos`: os do edifício (cota e tipo). A planta de
    fôrmas do pavimento Fundação é a planta de locação (estacas, pilares, sapatas); a folha de pavimento que não
    existe mais vai para o fim dos pavimentos."""
    grupo = GRUPOS_SEQUENCIA.get(folha.conteudo)
    pav = next((p for p in pavimentos if p.id == folha.pavimento_id), None)
    if folha.conteudo == "Formas" and pav is not None and getattr(pav, "tipo", "") == TIPO_FUNDACAO:
        grupo = GRUPOS_SEQUENCIA["Locação"]
        if getattr(folha, "locacao", ""):
            # 10/12/2026 (OBRA-7 002 e 003): a locação das estacas antes da dos blocos e pilares
            return (grupo, 0.0, -1)
    if grupo is not None:
        return (grupo, 0.0, 0)
    cota = float(pav.cota) if pav is not None else float("inf")
    return (4, cota, ORDEM_NO_PAVIMENTO.get(folha.conteudo, len(ORDEM_NO_PAVIMENTO)))


def ordenar_pela_sequencia(folhas: list[Folha], pavimentos) -> list[Folha]:
    """As folhas na sequência padrão do projeto (`chave_da_sequencia`). Estável: as folhas de continuação («… 2») e as
    do mesmo grupo ficam na ordem em que estavam."""
    return sorted(folhas, key=lambda f: chave_da_sequencia(f, pavimentos))


def alguma_emitida(folhas: list[Folha]) -> bool:
    return any(f.revisao >= 0 for f in folhas)


def lista_com_novas(folhas: list[Folha], novas: list[Folha], pavimentos) -> list[Folha]:
    """A lista de emissão depois de pôr as `novas` (Gerar detalhamento, 07/12/2026): enquanto nenhuma folha foi emitida,
    a lista inteira segue a sequência padrão (a numeração «n/N» ainda pode mudar); com folha emitida, a numeração dela
    não muda: as novas vão no fim, na sequência entre elas (o «Ordenar pela sequência» da lista de emissão reordena
    tudo, a pedido)."""
    if alguma_emitida(folhas):
        return list(folhas) + ordenar_pela_sequencia(list(novas), pavimentos)
    return ordenar_pela_sequencia(list(folhas) + list(novas), pavimentos)


def nome_padrao(conteudo: str, escritorio: bool = False, criterios=None) -> str:
    """O modelo do nome das folhas novas do conteúdo (pedido de 25/11/2026, «Nomenclatura das folhas»): o dos
    critérios de pranchas quando preenchido; senão o do escritório (P.7o) ou «{conteudo} — {planta}»."""
    proprio = (getattr(criterios, "nomes_folhas", None) or {}).get(conteudo, "")
    if proprio.strip():
        return proprio.strip()
    return TITULOS_ESCRITORIO.get(conteudo, conteudo) if escritorio else "{conteudo} — {planta}"


def formatos_preferidos(conteudo: str, criterios=None) -> list[str]:
    """Os formatos das folhas novas do conteúdo, em ordem de preferência (pedido de 25/11/2026): os dos critérios de
    pranchas; senão só o formato da prancha (o do caderno, com o caderno ligado)."""
    lista = list((getattr(criterios, "formatos_folhas", None) or {}).get(conteudo, []))
    if lista:
        return lista
    if criterios is None:
        return ["A1"]
    return [criterios.formato_caderno if criterios.caderno else criterios.formato]


def titulo_sugerido(conteudo: str, nome_planta: str, folhas: list[Folha], escritorio: bool = False,
                    pavimento_id: str = "", criterios=None) -> str:
    """"Formas — Tipo", e com número quando já existe ("Formas — Tipo (2)"). No modelo do escritório (P.7o), o título
    da referência («Det. armadura das vigas»), numerado só quando o mesmo pavimento já tem uma folha com ele. O nome
    padrão do conteúdo nos critérios (pedido de 25/11/2026) substitui os dois; {planta} vazio leva o separador junto."""
    modelo = nome_padrao(conteudo, escritorio, criterios)
    base = modelo.format(conteudo=conteudo, planta=nome_planta or "")
    if not nome_planta:
        base = base.replace(" —  ", " ").strip(" —-")
    base = " ".join(base.split()) or conteudo
    if escritorio or "{planta}" not in modelo:
        folhas = [f for f in folhas if f.pavimento_id == pavimento_id]
    titulos = {f.titulo for f in folhas}
    if base not in titulos:
        return base
    n = 2
    while f"{base} ({n})" in titulos:
        n += 1
    return f"{base} ({n})"
