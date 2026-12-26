"""Macros da estrutura metálica (MET.20d, pedido do Eng. Rodrigo de 25/12/2026): tesoura de cobertura, terças, contraventamento da
cobertura e vertical, pilar treliçado. Sem Qt.

Como o elemento estrutural do Advance Steel: a macro cria as barras e fica no edifício com os pontos e os parâmetros que as geraram.
Mudar um parâmetro refaz as barras dela no lugar, com os mesmos ids; soltar a macro deixa só as barras. As terças e o contraventamento da
cobertura guardam em que barras se apoiam e se refazem quando a tesoura delas muda. As linhas de corrente, o fechamento e as mãos-francesas
(MET.20e, geometria em `macros_secundarias`) se refazem quando muda de lugar uma barra em que encostam.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import trelicas_cobertura as tr
from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR = ("Tesoura", "Terças", "Contraventamento da cobertura", "Contraventamento vertical",
                                               "Pilar treliçado")
CORRENTES, FECHAMENTO, MAOS, ABERTURA = "Linhas de corrente", "Fechamento", "Mãos-francesas", "Porta ou janela"
COBRIR, REVESTIR, AREA = "Telhas da cobertura", "Telhas e painéis da parede", "Steel deck e painéis"          # AS.9a
ABRIR = "Abertura na cobertura"           # AS.9d
VAZAR = "Abertura no piso"                # AS.9s: no steel deck e nos painéis; pode não ter barra nenhuma
SEM_BARRAS = (COBRIR, REVESTIR, AREA)                   # as chapas saem de `fechamentos`, do modelo de agora
TIPOS = (TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR, CORRENTES, FECHAMENTO, MAOS, ABERTURA, ABRIR, *SEM_BARRAS, VAZAR)
PREFIXOS = {TESOURA: "TS", TERCAS: "TR", COBERTURA: "CC", VERTICAL: "CV", PILAR: "PT", CORRENTES: "LC", FECHAMENTO: "FE", MAOS: "MF", ABERTURA: "AB", ABRIR: "AC",
            COBRIR: "TL", REVESTIR: "TP", AREA: "PN", VAZAR: "AP"}
POR_BARRAS = (TERCAS, COBERTURA, CORRENTES, MAOS, COBRIR, REVESTIR)         # apoiam-se em barras escolhidas, não em pontos
POR_CANTOS = (VERTICAL, FECHAMENTO, ABERTURA, ABRIR, AREA, VAZAR)           # os quatro cantos do painel
ENCOSTAM = (CORRENTES, FECHAMENTO, MAOS, ABERTURA, ABRIR)      # refazem-se por último, quando muda de lugar uma barra em que encostam
APOIAM = ("Viga de cobertura", "Banzo", "Barra")          # funções das barras que recebem terça
MAXIMO_DE_BARRAS = 5000
PERTO = 0.02                                  # m: o mesmo ponto
PERTO_DA_BASE = 0.05       # m: o pé do pilar treliçado a até isto do nível mais baixo é base
VAO_DA_CUMEEIRA = 1.0        # m: duas terças de cumeeira a menos disto fecham-se pela cumeeira, sem chapa entre elas
PERTO_DA_CUMEEIRA, MINIMA_ENTRE_TERCAS = 0.05, 0.20                                 # m
SOB_A_CALHA = 0.02           # m: folga da escora ao plano de baixo das terças
MINIMA = 0.05                                 # m: altura em que os dois banzos já se encontraram

DUAS_AGUAS, UMA_AGUA, PARALELOS, ARCO = "Duas águas", "Uma água", "Banzos paralelos", "Arco"
CONTORNOS = {DUAS_AGUAS: tr.DUAS_AGUAS, UMA_AGUA: tr.UMA_AGUA, PARALELOS: tr.PARALELOS, ARCO: tr.ARCO}
ALMAS = tuple(dict.fromkeys(alma for alma, _c in tr.TIPOS.values()))
ENGASTADO, SEM_MONTANTE = "Engastado embaixo", "Sem montante"
RETO, PARALELO = "Reto", "Paralelo ao superior"
BIAPOIADAS, CONTINUAS, COM_TRANSPASSE = "Biapoiadas", "Contínuas", "Contínuas com transpasse"
NOS, ESPACAMENTO = "Nos nós da treliça", "Por espaçamento"
DUAS, UMA = "Uma de cada lado", "Uma só, na linha dela"
PARA_A_CUMEEIRA, MESMO_LADO = "Para a cumeeira, simétricas", "Todas para o mesmo lado"             # AS.9n: as terças na cumeeira
X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO = "X só à tração", "X à tração e à compressão", "Diagonal simples", "V invertido"
TODOS, EXTREMOS, LISTA = "Todos", "Primeiro e último", "Escolher"
ZIGUE, MONTANTES, TRAVESSAS = "Zigue-zague", "Travessas e diagonais", "Só travessas"
NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA = "Junto à cumeeira", "Na cumeeira e no beiral", "Sem inclinadas"
DOIS_LADOS, UM_LADO = "Dos dois lados", "De um lado só"
FOLHA_EM_PE, FOLHA_NOS_LADOS, SEM_FOLHA = "Em cima e embaixo", "Nos lados", "Vão sem folha"
ATE_AS_VIZINHAS, INTEIRAS = "Entre as longarinas vizinhas", "Do pé ao alto da parede"
IGUAIS, OUTRAS = "Iguais às terças", "Escolher"
PELA_LARGURA, SEMPRE, NUNCA = "Pela largura do vão", "Sempre", "Sem requadro"        # AS.9s
LIVRE, PAREDE, GUARDA_CORPO_NA_BORDA = "Nada", "Parede", "Guarda-corpo"             # AS.9u5
BORDAS = ("borda_baixo", "borda_cima", "borda_esquerda", "borda_direita")
OUTRA_PAREDE = "Outra"
CENTRO, BANZO_1, BANZO_2 = "No centro", "No primeiro banzo", "No segundo banzo"

POR_FORA, POR_DENTRO = "Por fora", "Por dentro"
POR_FORA_DO_PILAR, NO_EIXO = "Por fora dos pilares", "No eixo dos pilares"
SEM_CALHA, RETANGULAR, INCLINADA = "Sem calha", "Retangular", "Lado de fora inclinado"
SO_NA_TERCA, NA_PAREDE = "Só na terça", "Na terça e na parede"        # AS.9q
MANTER, TROCAR = "Manter a da macro", "Trocar pelo peso do produto"
ATRAVESSA, HORIZONTAL_DA_VISTA, VERTICAL_DA_VISTA = "De apoio a apoio", "Na horizontal da vista", "Na vertical da vista"


class ConjuntoInvalido(ValueError):
    pass


@dataclass
class ConjuntoMetalico:
    nome: str = ""
    tipo: str = TESOURA
    pontos: list[Ponto3] = field(default_factory=list)
    u: Ponto3 = (1.0, 0.0, 0.0)               # horizontal da vista em que nasceu: a largura do pilar treliçado
    normal: Ponto3 = (0.0, 1.0, 0.0)          # para onde a macro se repete
    base: list[str] = field(default_factory=list)            # ids das barras em que as terças e o contraventamento da cobertura se apoiam
    parametros: dict = field(default_factory=dict)
    barras: dict[str, str] = field(default_factory=dict)     # chave da barra na macro → id
    revisao: int = 0
    id: str = field(default_factory=_novo_id)
    fora: str = ""           # AS.9e: na parede com a longarina por fora, "+" ou "-" de cada repetição: o lado de fora é o da `normal` ou o outro


# --- parâmetros -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Parametro:
    chave: str
    rotulo: str
    padrao: object
    grandeza: str = ""                        # dos números; "" nos inteiros e nos textos
    opcoes: tuple[str, ...] = ()
    grupo: str = "Geometria"
    minimo: float | None = None
    maximo: float | None = None
    casas: int = 2
    unidade: str = ""
    perfil: bool = False
    se: tuple[tuple[str | tuple[str, ...], tuple], ...] = ()                 # só vale com estes valores nos outros; de várias chaves, basta uma
    ajuda: str = ""
    automatico: bool = False                  # MET.28: vazio (None; zero nos inteiros) deixa a macro escolher

    @property
    def inteiro(self) -> bool:
        return isinstance(self.padrao, int) and not isinstance(self.padrao, bool)


def _medida(chave, rotulo, padrao, minimo=0.0, maximo=200.0, **k) -> Parametro:
    return Parametro(chave, rotulo, padrao, "comprimento", minimo=minimo, maximo=maximo, **k)


def _perfil(chave, rotulo, padrao, **k) -> Parametro:
    return Parametro(chave, rotulo, padrao, perfil=True, grupo="Perfis", **k)


_REPETIR = (Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=200, grupo="Repetir"),
            _medida("afastamento", "Afastamento", 5.0, -200.0, grupo="Repetir", ajuda="Entre uma e a seguinte, perpendicular à vista. Negativo vai para o fundo."))


def _produto(linhas, linha: str, produto: str, espessura: str) -> tuple[Parametro, ...]:
    return (Parametro("linha", "Tipo", linha, opcoes=linhas, grupo="Produto"),
            Parametro("produto", "Produto", produto, opcoes=(*pr.PRODUTOS, pr.PRODUTO_LIVRE), grupo="Produto"),
            Parametro("espessura", "Espessura", espessura, opcoes=tuple(dict.fromkeys((*(v.nome for p in pr.PRODUTOS.values() for v in p.variantes),
                                                                                    pr.ESPESSURA_LIVRE))), grupo="Produto"),
            _medida("livre_util", "Largura útil", 1.0, 0.10, 5.0, grupo="Produto", se=(("linha", (pr.OUTRO,)),)),
            _medida("livre_e", "Espessura total", 0.05, 0.001, 0.5, casas=3, grupo="Produto", se=(("linha", (pr.OUTRO,)),)),
            Parametro("livre_peso", "Peso", 0.10, "pressao", grupo="Produto", minimo=0.0, maximo=50.0, casas=3, se=(("linha", (pr.OUTRO,)),)),
            _medida("comprimento", "Comprimento até (0 = o do produto)", 0.0, maximo=30.0, grupo="Produto", ajuda="Limite de transporte ou de obra."),
            _medida("recobrimento", "Recobrimento na emenda", 0.15, maximo=1.0, grupo="Produto",
                    se=(("linha", tuple(x for x in pr.LINHAS if x not in pr.EM_PLACAS)),), ajuda="A emenda cai sobre um apoio."),
            Parametro("amarrar", "Juntas desencontradas", True, grupo="Produto", se=(("linha", pr.EM_PLACAS),),
                      ajuda="Uma coluna sim, outra não, começa com meia placa."))


_CARGA = Parametro("carga", "Peso da telha", MANTER, opcoes=(MANTER, TROCAR), grupo="Carga",
                   ajuda="As terças e as longarinas já levam uma carga por área. Trocar põe nela só o peso deste produto, sem forro nem instalações.")

PINOS = {'1/2"': 0.0127, '5/8"': 0.0159, '3/4"': 0.01905}        # AS.9g: m, dos pinos com cabeça
PELA_CONTA = "Pela conta"
SUPORTES = {nome: (b * 0.0254, t * 0.0254) for nome, b, t in (               # AS.9m: (largura, espessura) em m, barras chatas da mais leve à mais pesada
    ('1.1/4" × 3/16"', 1.25, 3 / 16), ('1.1/4" × 1/4"', 1.25, 1 / 4), ('1.1/2" × 1/4"', 1.5, 1 / 4), ('1.1/4" × 3/8"', 1.25, 3 / 8), ('1.1/2" × 3/8"', 1.5, 3 / 8),
    ('2" × 3/8"', 2.0, 3 / 8), ('2" × 1/2"', 2.0, 1 / 2), ('2.1/2" × 1/2"', 2.5, 1 / 2), ('3" × 1/2"', 3.0, 1 / 2), ('3" × 5/8"', 3.0, 5 / 8))}
TELAS = ("Automática", "Q61", "Q75", "Q92", "Q113", "Q138", "Q159", "Q196", "Q246", "Q283")        # AS.9j
_NO_DECK = (("linha", (pr.DECK,)),)
SEM_TRANSLUCIDA, COM_TRANSLUCIDA = "Não", "Em faixas do beiral ao alto"                 # AS.9d
_NA_TELHA = (("linha", (pr.TELHA,)),)
_COM_FAIXAS = (*_NA_TELHA, ("translucida", (COM_TRANSLUCIDA,)))
_COM_CALHA = (("calha", (RETANGULAR, INCLINADA)),)
_NO_RINCAO = (("rincao", (RETANGULAR,)),)
_COM_AGUA = ((("calha", "rincao"), (RETANGULAR, INCLINADA)),)           # AS.9o: vale para a do beiral e para a de entre as águas
_COM_PINOS = (*_NO_DECK, ("viga_mista", (True,)))


def _na_borda(altura: float, ajuda: str) -> tuple[Parametro, ...]:
    """AS.9u5 (D-4043): o que há em cada lado do vão. Os lados são os da vista em que ele foi marcado."""
    from estructo.cargas.alvenarias import ALVENARIAS
    grupo, com_parede, com_guarda = "Na borda do vão", ((BORDAS, (PAREDE,)),), ((BORDAS, (GUARDA_CORPO_NA_BORDA,)),)
    lados = zip(BORDAS, ("Embaixo", "Em cima", "À esquerda", "À direita"))
    return (*(Parametro(k, rotulo, LIVRE, opcoes=(LIVRE, PAREDE, GUARDA_CORPO_NA_BORDA), grupo=grupo,
                        ajuda="Como na vista em que o vão foi marcado. O peso vai à peça desse lado.") for k, rotulo in lados),
            Parametro("parede", "Parede", ALVENARIAS[0].descricao, opcoes=(*(a.descricao for a in ALVENARIAS), OUTRA_PAREDE), grupo=grupo, se=com_parede,
                      ajuda="Peso da NBR 6120:2019, com 2 cm de revestimento por face nas de bloco."),
            Parametro("parede_peso", "Peso da parede", 1.0, "pressao", grupo=grupo, minimo=0.0, maximo=50.0, casas=2, se=(*com_parede, ("parede", (OUTRA_PAREDE,))),
                      ajuda="Por área de parede."),
            _medida("parede_altura", "Altura da parede" + ("" if altura else " (0 = até o piso de cima)"), altura, 0.0, 20.0, grupo=grupo, se=com_parede, ajuda=ajuda),
            Parametro("guarda_peso", "Peso do guarda-corpo", 0.30, "forca_por_comprimento", grupo=grupo, minimo=0.0, maximo=50.0, se=com_guarda,
                      ajuda="Por metro de borda. De vidro ou de alvenaria pesa mais: confira."),
            Parametro("guarda_uso", "Carga de uso na borda", 2.0, "forca_por_comprimento", grupo=grupo, minimo=0.0, maximo=50.0, se=com_guarda,
                      ajuda="0,2 tf/m (2 kN/m) é a da NBR 6120:2019 para a borda de terraços com guarda-corpo."),
            _medida("guarda_altura", "Altura do corrimão", 1.10, 0.0, 3.0, grupo=grupo, se=com_guarda, ajuda="Do piso ou da mesa de cima da peça à força horizontal."),
            Parametro("guarda_horizontal", "Força horizontal no corrimão", 1.0, "forca_por_comprimento", grupo=grupo, minimo=0.0, maximo=50.0, se=com_guarda,
                      ajuda="NBR 6120:2019, Tabela 12: 0,1 tf/m (1 kN/m) em áreas privativas e escadas, 0,2 ou 0,3 onde há muita gente, 0,04 em passarela só de inspeção. Flete a peça de lado e a "
                            "torce. Zero não conta."),
            *((Parametro("piso_segura", "O piso segura a peça", False, grupo=grupo, se=com_guarda,
                         ajuda="Marque se a laje ou o painel estiver preso na peça da borda: a força do corrimão deixa de fleti-la de lado e de torcê-la."),) if not altura else ()))


PARAMETROS: dict[str, tuple[Parametro, ...]] = {
    TESOURA: (
        Parametro("contorno", "Telhado", DUAS_AGUAS, opcoes=tuple(CONTORNOS), ajuda="Uma água sobe do primeiro para o segundo ponto."),
        Parametro("inclinacao", "Inclinação", 0.10, "adimensional", minimo=0.0, maximo=2.0, casas=1, unidade="%",
                  se=(("contorno", (DUAS_AGUAS, UMA_AGUA)),)),
        _medida("flecha", "Flecha do arco", 1.50, 0.05, 50.0, se=(("contorno", (ARCO,)),), ajuda="Subida do banzo superior do apoio ao meio do vão."),
        _medida("altura", "Altura no apoio", 0.50, maximo=20.0, ajuda="Entre os eixos dos dois banzos. Zero junta os banzos no apoio."),
        Parametro("inferior", "Banzo inferior", RETO, opcoes=(RETO, PARALELO), se=(("contorno", (DUAS_AGUAS, ARCO)),)),
        Parametro("trelicado", "Treliçado", "Pratt", opcoes=ALMAS,
                  ajuda="Na Pratt a carga para baixo traciona as diagonais; na Howe, comprime. A escolha muda com o telhado."),
        _medida("painel", "Painel de até", 1.50, 0.2, 20.0, se=(("trelicado", tuple(a for a in ALMAS if a != "Polonceau")),),
                ajuda="Entre os nós do banzo superior."),
        Parametro("apoio", "Pontos marcados", "Banzo inferior", opcoes=("Banzo inferior", "Banzo superior")),
        _medida("beiral", "Beiral", 0.0, maximo=10.0),
        Parametro("montante_apoio", "Montante no apoio", ENGASTADO, opcoes=(ENGASTADO, "Articulado", SEM_MONTANTE),
                  ajuda="Engastado continua o pilar até o banzo superior e segura a tesoura contra o tombamento. Sem montante: quando o pilar já sobe "
                        "até lá."),
        _perfil("banzo_superior", "Banzo superior", "U 150 × 60 × 3,00"),
        _perfil("banzo_inferior", "Banzo inferior", "U 150 × 60 × 3,00"), _perfil("montante", "Montantes", 'L 2" × 3/16"'),
        _perfil("montante_do_apoio", "Montante no apoio", "W 150 × 22,5", se=(("montante_apoio", (ENGASTADO, "Articulado")),)),
        _perfil("diagonal", "Diagonais", 'L 2" × 1/4"'),
        Parametro("alma", "Alma dos banzos", "De pé", opcoes=("De pé", "Deitada"), grupo="Perfis"),
        Parametro("banzo_apoio", "Banzos no apoio", "Articulados", opcoes=("Articulados", "Engastados"), grupo="Perfis"), *_REPETIR),
    TERCAS: (
        Parametro("posicao", "Posição", NOS, opcoes=(NOS, ESPACAMENTO)),
        _medida("espacamento", "Espaçamento de até", 1.50, 0.2, 10.0, se=(("posicao", (ESPACAMENTO,)),), ajuda="Medido na inclinação."),
        Parametro("cumeeira", "Na cumeeira", DUAS, opcoes=(DUAS, UMA), ajuda="Com uma só, a telha das duas águas acaba no eixo dela e o parafuso fica sem borda."),
        _medida("da_cumeeira", "Afastadas da cumeeira", 0.15, 0.10, 0.45, se=(("cumeeira", (DUAS,)),), ajuda="De cada lado, na inclinação."),
        Parametro("calha", "Na calha entre águas", DUAS, opcoes=(DUAS, UMA), ajuda="No ponto baixo entre duas águas. Uma de cada lado abre lugar para a calha."),
        _medida("da_calha", "Afastadas da calha", 0.30, 0.15, 0.45, se=(("calha", (DUAS,)),), ajuda="De cada lado, na inclinação, do eixo da calha ao da terça."),
        Parametro("escora_calha", "Escora sob a calha", True, se=(("calha", (DUAS,)),),
                  ajuda="De pórtico a pórtico, no lugar da terça que saiu dali. Trava os pórticos e recebe o X da cobertura."),
        Parametro("aberta", "Lado aberto do perfil", PARA_A_CUMEEIRA, opcoes=(PARA_A_CUMEEIRA, MESMO_LADO),
                  ajuda="Nas duas águas retas. Em arco ou numa água só, todas ficam para o mesmo lado."),
        Parametro("apoio", "Apoio", BIAPOIADAS, opcoes=(BIAPOIADAS, CONTINUAS, COM_TRANSPASSE),
                  ajuda="Com transpasse: um perfil dobrado por vão, que passa do pórtico e se encaixa no do vão vizinho."),
        _medida("transpasse", "Transpasse de cada lado", 0.60, 0.10, 5.0, se=(("apoio", (COM_TRANSPASSE,)),),
                ajuda="Do pórtico à ponta do perfil. No mínimo 1,5 vez a altura da terça."),
        _medida("transpasse_extremo", "2º e penúltimo (0 = igual)", 0.0, 0.0, 5.0, se=(("apoio", (COM_TRANSPASSE,)),),
                ajuda="De cada lado, nos pórticos em que o momento costuma ser maior. Zero repete o dos outros."),
        _medida("balanco", "Balanço nas pontas", 0.0, maximo=10.0, ajuda="Além do primeiro e do último pórtico."),
        _perfil("perfil", "Terça", "Ue 200 × 75 × 25 × 2,65"),
        _perfil("perfil_escora", "Escora sob a calha", "TQ 80 × 3,00", se=(("calha", (DUAS,)), ("escora_calha", (True,)))),
        Parametro("permanente", "Telha e forro", 0.10, "pressao", grupo="Carga no telhado", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área inclinada, além do peso das terças."),
        Parametro("variavel", "Sobrecarga", 0.25, "pressao", grupo="Carga no telhado", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área em planta.")),
    COBERTURA: (
        Parametro("arranjo", "Arranjo", X_TRACAO, opcoes=(X_TRACAO, X_DUPLO, DIAGONAL)),
        Parametro("vaos", "Vãos", EXTREMOS, opcoes=(EXTREMOS, TODOS, LISTA)),
        Parametro("lista", "Quais vãos", "1", se=(("vaos", (LISTA,)),), ajuda="Os números separados por ponto e vírgula, contados do primeiro pórtico."),
        Parametro("paineis", "Painéis por água", 0, minimo=0, maximo=50, ajuda="Zero escolhe o que deixa o painel mais perto do quadrado."),
        Parametro("escoras", "Escoras entre os painéis", False, ajuda="Sem elas, as terças fazem esse papel."),
        _perfil("perfil", "Diagonais", 'L 2" × 3/16"'), _perfil("perfil_escora", "Escoras", "TQ 80 × 3,00", se=(("escoras", (True,)),))),
    VERTICAL: (
        Parametro("arranjo", "Arranjo", X_TRACAO, opcoes=(X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO)),
        Parametro("modulos", "Módulos na altura", 1, minimo=1, maximo=50),
        Parametro("travessas", "Travessas entre os módulos", True, ajuda="No V invertido entram sempre."),
        Parametro("topo", "Travessa no topo", False, ajuda="Ligue quando não há viga no alto do painel."),
        _perfil("perfil", "Diagonais", 'L 2.1/2" × 1/4"'), _perfil("perfil_travessa", "Travessas", "TQ 100 × 3,00"), *_REPETIR),
    PILAR: (
        _medida("largura", "Largura", 0.60, 0.10, 10.0, ajuda="Entre os eixos dos banzos, no plano da vista."),
        Parametro("banzos", "Banzos", "2", opcoes=("2", "4")),
        _medida("profundidade", "Profundidade", 0.40, 0.10, 10.0, se=(("banzos", ("4",)),)),
        Parametro("linha", "Linha marcada", CENTRO, opcoes=(CENTRO, BANZO_1, BANZO_2)),
        Parametro("trelicado", "Treliçado", ZIGUE, opcoes=(ZIGUE, MONTANTES, TRAVESSAS)),
        _medida("painel", "Painel de até", 0.60, 0.10, 10.0),
        Parametro("pe", "Base", "Engastada", opcoes=("Engastada", "Articulada"),
                  ajuda="De cada banzo. Articulada com 2 banzos, o pilar só fica de pé com apoio no topo fora do plano da vista."),
        _perfil("banzo", "Banzos", "W 150 × 22,5"), _perfil("travessa", "Travessas", 'L 2" × 3/16"', se=(("trelicado", (ZIGUE, MONTANTES)),)),
        _perfil("travessa_rigida", "Travessas", "U 100 × 40 × 3,00", se=(("trelicado", (TRAVESSAS,)),)),
        _perfil("diagonal", "Diagonais", 'L 2" × 3/16"', se=(("trelicado", (ZIGUE, MONTANTES)),)),
        Parametro("alma", "Alma dos banzos", "Perpendicular ao treliçado", opcoes=("Perpendicular ao treliçado", "No plano do treliçado"), grupo="Perfis"),
        *_REPETIR),
    CORRENTES: (
        Parametro("linhas", "Linhas por vão", 0, minimo=0, maximo=2, ajuda="Zero escolhe: uma até 6 m de vão, duas acima."),
        Parametro("inclinadas", "Correntes inclinadas", NA_CUMEEIRA, opcoes=(NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA),
                  ajuda="Levam a força da linha aos pórticos. Sem elas a linha não conta como travamento das terças, salvo se terminar numa viga."),
        _perfil("perfil", "Correntes retas", 'L 1.3/4" × 1/8"'), _perfil("perfil_inclinada", "Inclinadas", "TQ 50 × 2,00",
                                                                        se=(("inclinadas", (NA_CUMEEIRA, NAS_DUAS)),)),
        _perfil("perfil_escora", "Escoras", "TQ 50 × 2,00", se=(("inclinadas", (NA_CUMEEIRA, NAS_DUAS)),))),
    FECHAMENTO: (
        _medida("primeira", "Primeira longarina a", 1.20, maximo=50.0, ajuda="Do pé do painel. Suba-a quando houver mureta."),
        _medida("espacamento", "Espaçamento de até", 1.80, 0.2, 10.0),
        Parametro("encosto", "Longarinas", POR_FORA_DO_PILAR, opcoes=(POR_FORA_DO_PILAR, NO_EIXO),
                  ajuda="Por fora: encostam na face do pilar, e a telha segue. O peso da parede passa a chegar ao pilar fora do eixo dele, o que dá "
                        "momento no pilar."),
        Parametro("inverter", "Trocar o lado de fora", False, se=(("encosto", (POR_FORA_DO_PILAR,)),),
                  ajuda="O lado de fora é achado no lançamento, pelos pilares que ficam atrás da parede. Ligue se ela saiu para o lado errado."),
        Parametro("topo", "Longarina no alto do painel", False, ajuda="Ligue quando não há viga nem banzo no alto do painel."),
        _medida("vao_maximo", "Vão da longarina até", 6.0, 1.0, 30.0, ajuda="Vão maior entre pilares ganha montantes de fechamento."),
        Parametro("oitao", "Subir até a cobertura", True, ajuda="No oitão: montantes e longarinas seguem acima do painel até a viga de cobertura ou o "
                                                                "banzo superior."),
        Parametro("vaos", "Vãos", TODOS, opcoes=(TODOS, EXTREMOS, LISTA)),
        Parametro("lista", "Quais vãos", "1", se=(("vaos", (LISTA,)),), ajuda="Entre pilares, separados por ponto e vírgula, da esquerda para a direita."),
        Parametro("pe", "Pé do montante", "Articulado", opcoes=("Articulado", "Engastado")),
        Parametro("linhas", "Linhas de corrente por vão", 1, minimo=0, maximo=2, ajuda="Zero não põe. Seguram o peso da telha entre os apoios da longarina."),
        _perfil("perfil", "Longarinas", "Ue 200 × 75 × 25 × 2,65"), _perfil("perfil_montante", "Montantes", "W 200 × 35,9"),
        _perfil("perfil_corrente", "Correntes", 'L 1.1/2" × 1/8"', ajuda="As retas entre as longarinas."),
        _perfil("perfil_inclinada", "Inclinadas e escoras", "TQ 50 × 2,00", ajuda="No painel mais alto, até os apoios das longarinas."),
        Parametro("permanente", "Telha e isolamento", 0.06, "pressao", grupo="Carga na parede", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área de parede, além do peso das longarinas. O vento vem dos Dados do edifício."), *_REPETIR),
    MAOS: (
        Parametro("cada", "Uma a cada quantas terças", 2, minimo=1, maximo=50, ajuda="Contadas do beiral. A da cumeeira entra sempre."),
        Parametro("lados", "Lados", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO), ajuda="No primeiro e no último pórtico fica só o lado de dentro."),
        _medida("distancia", "Distância na terça", 0.0, maximo=3.0, ajuda="Do pórtico ao ponto em que ela prende na terça. Zero deixa a 45°."),
        _perfil("perfil", "Mãos-francesas", 'L 2" × 3/16"')),
    ABERTURA: (
        _medida("largura", "Largura (0 = a marcada)", 0.0, maximo=50.0, ajuda="Muda para os dois lados, a partir do centro."),
        _medida("altura", "Altura (0 = a marcada)", 0.0, maximo=50.0, ajuda="Muda para cima."),
        _medida("andar", "Mover para a direita", 0.0, -100.0, 100.0), _medida("subir", "Subir", 0.0, -100.0, 100.0),
        Parametro("folha", "Folha apoiada", FOLHA_EM_PE, opcoes=(FOLHA_EM_PE, FOLHA_NOS_LADOS, SEM_FOLHA), grupo="Vento",
                  ajuda="Por onde o vento na folha chega à parede. Janela e portão de correr: em cima e embaixo. Porta de enrolar: nos lados."),
        Parametro("aberta", "Pode estar aberta no vento forte", False, grupo="Vento", se=(("folha", (FOLHA_EM_PE, FOLHA_NOS_LADOS)),),
                  ajuda="Conta como abertura dominante na pressão interna. O vão sem folha conta sempre."),
        Parametro("ombreiras", "Ombreiras", ATE_AS_VIZINHAS, opcoes=(ATE_AS_VIZINHAS, INTEIRAS), grupo="Peças",
                  ajuda="Do pé ao alto da parede, elas também apoiam as longarinas, como montantes. Use nos portões largos."),
        _perfil("perfil", "Verga e peitoril", "Ue 200 × 75 × 25 × 2,65"), _perfil("perfil_ombreira", "Ombreiras", "Ue 200 × 75 × 25 × 2,65",
                                                                                              se=(("ombreiras", (ATE_AS_VIZINHAS,)),)),
        _perfil("perfil_inteira", "Ombreiras", "W 200 × 35,9", se=(("ombreiras", (INTEIRAS,)),)),
        Parametro("peso", "Peso da folha", 0.15, "pressao", grupo="Carga", minimo=0.0, maximo=50.0, casas=2, se=(("folha", (FOLHA_EM_PE, FOLHA_NOS_LADOS)),),
                  ajuda="Por área. Vai ao peitoril ou, sem ele, à verga."),
        Parametro("permanente", "Telha e isolamento", 0.06, "pressao", grupo="Carga", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="A telha entre a abertura e as longarinas vizinhas, na verga e no peitoril."), *_REPETIR),
    ABRIR: (
        _medida("largura", "Largura (0 = a marcada)", 0.0, maximo=50.0, ajuda="Ao longo das terças, entre os eixos das peças em volta do vão."),
        _medida("comprimento", "Comprimento (0 = o marcado)", 0.0, maximo=50.0, ajuda="Na inclinação da telha."),
        _medida("andar", "Mover ao longo das terças", 0.0, -200.0, 200.0), _medida("subir", "Mover para o alto", 0.0, -100.0, 100.0, ajuda="Na inclinação. Negativo desce."),
        _medida("gola", "Altura da gola", 0.20, 0.0, 1.0, ajuda="O arremate dobrado que sobe em volta do vão. Zero não põe."),
        _medida("aba", "Aba sobre a telha", 0.20, 0.05, 1.0),
        Parametro("aberta", "Pode estar aberta no vento forte", False, grupo="Vento", ajuda="Conta como abertura dominante na pressão interna."),
        Parametro("pecas", "Travessas e barrotes", IGUAIS, opcoes=(IGUAIS, OUTRAS), grupo="Perfis"),
        _perfil("perfil", "Travessas", "Ue 200 × 75 × 25 × 2,65", se=(("pecas", (OUTRAS,)),)),
        _perfil("perfil_barrote", "Barrotes", "Ue 200 × 75 × 25 × 2,65", se=(("pecas", (OUTRAS,)),)),
        Parametro("peso", "Peso do que fecha o vão", 0.15, "pressao", grupo="Carga", minimo=0.0, maximo=50.0, casas=2,
                  ajuda="Domo, claraboia, alçapão ou exaustor, por área, com a gola. A telha e a sobrecarga vêm da macro das terças."),
        *_na_borda(1.0, "Do pé ao alto, na vertical."),
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=200, grupo="Repetir"),
        _medida("afastamento", "Afastamento", 5.0, -200.0, grupo="Repetir", ajuda="Entre os centros, ao longo das terças. Negativo vai para o outro lado.")),
    COBRIR: (
        *_produto(pr.NA_COBERTURA, pr.TELHA, "Trapezoidal 40/980", "0,50 mm"),
        _medida("inferior", "Passar da terça do beiral", 0.10, -5.0, 5.0, se=(("calha", (SEM_CALHA,)),)), _medida("superior", "Passar da terça do alto", 0.10, -5.0, 5.0,
                                                                                ajuda="Só na água que termina livre. Na cumeeira a chapa vai até ela."),
        _medida("lateral", "Passar das pontas das terças", 0.10, -5.0, 5.0),
        Parametro("translucida", "Telha translúcida", SEM_TRANSLUCIDA, opcoes=(SEM_TRANSLUCIDA, COM_TRANSLUCIDA), grupo="Telha translúcida", se=_NA_TELHA,
                  ajuda="De poliéster com fibra de vidro, com a mesma onda da telha de aço."),
        Parametro("translucida_cada", "Uma a cada quantas telhas", 7, minimo=2, maximo=100, grupo="Telha translúcida", se=_COM_FAIXAS,
                  ajuda="Sete dá perto de 14 % da área; o usual é de 10 a 20 %. As telhas das duas pontas são sempre de aço."),
        Parametro("translucida_e", "Espessura da translúcida", "1,2 mm", opcoes=pr.DE_PRFV, grupo="Telha translúcida", se=_COM_FAIXAS),
        _medida("aba", "Aba da cumeeira", 0.30, maximo=1.0, grupo="Arremates", ajuda="De cada lado. Zero não põe."),
        _medida("rufo", "Aba dos rufos", 0.20, maximo=1.0, grupo="Arremates", ajuda="Nas laterais e no alto livre: sobre a telha e para baixo. Zero não põe."),
        Parametro("calha", "Calha no beiral", SEM_CALHA, opcoes=(SEM_CALHA, RETANGULAR, INCLINADA), grupo="Calha",
                  ajuda="Por fora da parede. A telha passa a entrar 8 cm nela."),
        _medida("calha_b", "Largura do fundo", 0.25, 0.10, 1.0, grupo="Calha", se=_COM_CALHA),
        _medida("calha_a", "Altura do lado de fora", 0.15, 0.05, 1.0, grupo="Calha", se=_COM_CALHA, ajuda="O lado da parede fica mais alto, para a água que transborda sair por fora."),
        Parametro("rincao", "Calha entre águas", SEM_CALHA, opcoes=(SEM_CALHA, RETANGULAR), grupo="Calha",
                  ajuda="No ponto baixo entre duas águas, com a telha das duas entrando 8 cm nela. Pede uma terça de cada lado: na macro das terças, Na calha entre águas."),
        _medida("rincao_b", "Largura do fundo entre águas", 0.40, 0.10, 1.0, grupo="Calha", se=_NO_RINCAO),
        _medida("rincao_a", "Altura entre águas", 0.15, 0.05, 1.0, grupo="Calha", se=_NO_RINCAO, ajuda="Cabe entre a telha e a viga em que as terças se apoiam."),
        Parametro("calha_i", "Caimento", 0.005, "adimensional", minimo=0.005, maximo=0.05, casas=1, unidade="%", grupo="Calha", se=_COM_AGUA),
        _medida("suportes", "Suportes a cada", 1.0, 0.2, 5.0, grupo="Calha", se=_COM_AGUA, ajuda="Barra chata presa na terça: de um lado só no beiral, nas duas entre águas."),
        Parametro("apoio", "Suporte preso", SO_NA_TERCA, opcoes=(SO_NA_TERCA, NA_PAREDE), grupo="Calha", se=_COM_CALHA,
                  ajuda="Na parede, a barra desce por trás da calha e escora na longarina do alto, o que quase tira a torção da terça. Pede uma longarina "
                        "até 60 cm abaixo da calha: no fechamento, ligue Longarina no alto do painel."),
        Parametro("suporte", "Barra do suporte", PELA_CONTA, opcoes=(PELA_CONTA, *SUPORTES), grupo="Calha", se=_COM_AGUA, ajuda="Pela conta, a mais leve que segura a calha cheia."),
        Parametro("pingadeira", "Pingadeira sob a telha", True, grupo="Calha", se=_COM_AGUA, ajuda="Leva para a calha a água que volta por baixo da telha."),
        _medida("condutor_d", "Diâmetro do condutor", 0.10, 0.07, 0.50, grupo="Calha", se=_COM_AGUA),
        _medida("condutor_cada", "Condutores a cada até", 15.0, 1.0, 100.0, grupo="Calha", se=_COM_AGUA, ajuda="Nos pilares: nos das pontas e nos mais perto da divisão igual entre eles."),
        Parametro("chuva", "Chuva de projeto (mm/h)", 150, minimo=10, maximo=1000, grupo="Calha", se=_COM_AGUA,
                  ajuda="A do local, de 5 minutos e período de retorno de 5 anos. Sem dados, a NBR 10844 aceita 150 até 100 m² em planta."),
        _CARGA),
    REVESTIR: (
        *_produto(pr.NA_PAREDE, pr.TELHA, "Trapezoidal 40/980", "0,43 mm"),
        Parametro("lado", "Lado", POR_FORA, opcoes=(POR_FORA, POR_DENTRO)),
        _medida("inferior", "Passar do pé (negativo sobe)", 0.0, -20.0, 5.0, ajuda="Use um valor negativo quando houver mureta."),
        _medida("superior", "Passar do alto", 0.10, -5.0, 5.0), _medida("lateral", "Passar dos cantos", 0.10, -5.0, 5.0),
        Parametro("beiral", "Subir até a terça do beiral", True, ajuda="Na parede lateral, fecha o vão entre o alto da parede e a telha da cobertura."),
        _medida("rufo", "Aba dos arremates", 0.15, maximo=1.0, grupo="Arremates", ajuda="Nos cantos e em volta das portas e janelas, por fora e para dentro. "
                                                                                       "Zero não põe."), _CARGA),
    AREA: (
        *_produto(pr.NA_AREA, pr.DECK, "MF-75", "0,80 mm"),
        Parametro("sentido", "Sentido das chapas", ATRAVESSA, opcoes=(ATRAVESSA, HORIZONTAL_DA_VISTA, VERTICAL_DA_VISTA),
                  ajuda="De apoio a apoio: atravessa as vigas e barras que mais correm na área."),
        _medida("afastar", "Afastar do plano", 0.0, -5.0, 5.0, ajuda="Para cima no piso; para quem olha, na vista de pé."),
        _medida("laje", "Altura total da laje", 0.15, 0.05, 1.0, se=(("linha", (pr.DECK,)),), ajuda="Do fundo da onda à face de cima do concreto."),
        Parametro("fck", "Concreto da laje (fck)", 25.0, "resistencia", minimo=20.0, maximo=90.0, casas=0, se=(("linha", (pr.DECK,)),)),
        Parametro("escoras", "Linhas de escora por vão", 0, minimo=0, maximo=3, se=(("linha", (pr.DECK,)),),
                  ajuda="Na concretagem, igualmente espaçadas em cada vão. Zero concreta sem escora."),
        Parametro("leva_carga", "Levar a carga às vigas", True, grupo="Carga no piso",
                  ajuda="Só na área horizontal. O peso da laje e das chapas entra sozinho nas vigas e barras em que elas se apoiam."),
        Parametro("revestimento", "Revestimento e forro", 1.0, "pressao", grupo="Carga no piso", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Além do peso da laje."),
        Parametro("sobrecarga", "Sobrecarga", 2.5, "pressao", grupo="Carga no piso", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="De utilização, pela NBR 6120:2019."),
        Parametro("viga_mista", "Vigas mistas com a laje", False, grupo="Viga mista", se=_NO_DECK,
                  ajuda="Pinos com cabeça nas vigas e barras que as nervuras atravessam. Calcula como mista só a peça articulada nas duas pontas."),
        Parametro("conector_d", "Pino", '3/4"', opcoes=tuple(PINOS), grupo="Viga mista", se=_COM_PINOS),
        _medida("conector_h", "Altura do pino soldado", 0.125, 0.05, 0.30, casas=3, grupo="Viga mista", se=_COM_PINOS,
                ajuda="Passa 4 cm ou mais da fôrma e fica 1 cm ou mais abaixo da face da laje."),
        Parametro("conector_linha", "Pinos por nervura", 1, minimo=1, maximo=3, grupo="Viga mista", se=_COM_PINOS),
        Parametro("conector_passo", "Uma nervura a cada", 1, minimo=1, maximo=4, grupo="Viga mista", se=_COM_PINOS,
                  ajuda="1 põe pinos em todas; 2, em uma sim, outra não."),
        Parametro("tela", "Tela soldada", "Automática", opcoes=TELAS, grupo="Armadura da laje", se=_NO_DECK,
                  ajuda="A automática é a menor que atende à retração (NBR 8800:2024, N.3.2.1.2)."),
        Parametro("barras_apoio", "Barras sobre os apoios", "Automática", opcoes=("Automática", "Nenhuma"), grupo="Armadura da laje", se=_NO_DECK,
                  ajuda="Completam a tela para controlar a fissura sobre as vigas (N.3.2.1.3)."), *_REPETIR),
    VAZAR: (
        _medida("largura", "Na horizontal da vista (0 = a marcada)", 0.0, maximo=50.0), _medida("comprimento", "Na vertical da vista (0 = a marcada)", 0.0, maximo=50.0),
        _medida("andar", "Mover na horizontal", 0.0, -200.0, 200.0), _medida("subir", "Mover na vertical da vista", 0.0, -200.0, 200.0),
        Parametro("requadro", "Requadro de aço", PELA_LARGURA, opcoes=(PELA_LARGURA, SEMPRE, NUNCA), grupo="Reforço",
                  ajuda="Pela largura de través às chapas: até 30 cm, nada; até 70 cm, armadura na laje; acima disso, barras de viga a viga em volta do vão. "
                        "O painel sem concreto pede requadro acima de 30 cm. A parede e o guarda-corpo na borda também pedem."),
        _perfil("perfil", "Requadro", "W 200 × 15,0", se=(("requadro", (PELA_LARGURA, SEMPRE)),)),
        *_na_borda(0.0, "Zero usa a distância entre os dois pisos do edifício, sem descontar a viga de cima."),
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=200, grupo="Repetir"),
        _medida("afastamento", "Afastamento", 3.0, -200.0, grupo="Repetir", ajuda="De um piso ao outro. Negativo desce.")),
}


def padroes(tipo: str) -> dict:
    return {p.chave: p.padrao for p in PARAMETROS[tipo]}


def opcoes(tipo: str, chave: str, valores: dict) -> tuple[str, ...]:
    """As opções do parâmetro com os outros valores de agora."""
    p = next(p for p in PARAMETROS[tipo] if p.chave == chave)
    if (tipo, chave) == (TESOURA, "trelicado"):
        return tuple(a for a, c in tr.TIPOS.values() if c == CONTORNOS.get(valores.get("contorno")))
    if tipo in SEM_BARRAS and chave == "produto":
        return pr.da_linha(valores.get("linha"))
    if tipo in SEM_BARRAS and chave == "espessura":
        return pr.espessuras(valores.get("produto"))
    return p.opcoes


def valendo(tipo: str, valores: dict) -> set[str]:
    """As chaves que contam com os valores de agora."""
    return {p.chave for p in PARAMETROS[tipo] if all(any(valores.get(x) in ok for x in (c if isinstance(c, tuple) else (c,))) for c, ok in p.se)}


def conferir(tipo: str, parametros: dict) -> dict:
    """Os parâmetros completos com os padrões; `ConjuntoInvalido` com o motivo."""
    from estructo.modelo.perfis_metalicos import FAMILIAS_DE_ACO, catalogo
    if tipo not in PARAMETROS:
        raise ConjuntoInvalido(f"macro desconhecida: {tipo}")
    v = {**padroes(tipo), **{k: x for k, x in parametros.items() if k in padroes(tipo)}}
    for p in PARAMETROS[tipo]:
        if p.chave not in valendo(tipo, v):
            continue
        x = v[p.chave]
        if p.opcoes and x not in opcoes(tipo, p.chave, v):
            raise ConjuntoInvalido(f"{p.rotulo}: {x} não existe aqui")
        if p.perfil and (x not in catalogo() or catalogo()[x].familia not in FAMILIAS_DE_ACO):
            raise ConjuntoInvalido(f"{p.rotulo}: perfil fora do catálogo")
        if p.grandeza or p.inteiro:
            if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or p.inteiro and x != int(x):
                raise ConjuntoInvalido(f"{p.rotulo}: valor inválido")
            if p.minimo is not None and x < p.minimo - 1e-9 or p.maximo is not None and x > p.maximo + 1e-9:
                raise ConjuntoInvalido(f"{p.rotulo}: fora dos limites")
    if v.get("quantidade", 1) > 1 and abs(v["afastamento"]) < MINIMA:
        raise ConjuntoInvalido("dê o afastamento da repetição")
    return v


# --- geometria ------------------------------------------------------------------------------------------------------
def _soma(p, *parcelas) -> Ponto3:
    """p + Σ k·v."""
    return tuple(c + sum(k * v[i] for k, v in parcelas) for i, c in enumerate(p))


def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unitario(v) -> Ponto3:
    n = math.sqrt(_escalar(v, v))
    if n < 1e-9:
        raise ConjuntoInvalido("os pontos coincidem")
    return tuple(c / n for c in v)


def _entre(a, b, t: float) -> Ponto3:
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _partes(comprimento: float, passo: float) -> int:
    return max(1, math.ceil(comprimento / passo - 1e-6))


class _Barras(dict):
    """Chave → `BarraMetalica` sem nome. A repetição entra na chave como «r|…»."""

    def por(self, chave: str, a, b, perfil: str, funcao: str, articulada: tuple[bool, bool] = (True, True), altura=None, **k) -> None:
        a, b = (tuple(round(c, 6) + 0.0 for c in p) for p in (a, b))
        if math.dist(a, b) < bm.COMPRIMENTO_MINIMO:
            return
        giro = bm.giro_para(a, b, altura) if altura is not None else 0.0
        if len(self) >= MAXIMO_DE_BARRAS:
            raise ConjuntoInvalido(f"a macro passa de {MAXIMO_DE_BARRAS} barras; aumente o painel ou o espaçamento")
        self[chave] = bm.BarraMetalica("", inicio=a, fim=b, perfil=perfil, funcao=funcao, angulo=giro, articulada_inicio=articulada[0],
                                       articulada_fim=articulada[1], **k)


def _repeticoes(v: dict, normal):
    n = _unitario(normal)
    for r in range(v["quantidade"]):
        yield (f"{r + 1}|" if v["quantidade"] > 1 else ""), tuple(r * v["afastamento"] * c for c in n)


def _trelica(v: dict, vao: float) -> tr.Trelica:
    """A treliça plana do N.7 com o painel mais perto do pedido."""
    contorno, h0 = CONTORNOS[v["contorno"]], v["altura"]
    simetrica = contorno in (tr.DUAS_AGUAS, tr.ARCO)
    sobe = v["flecha"] if contorno == tr.ARCO else v["inclinacao"] * vao / (2 if simetrica else 1) if contorno != tr.PARALELOS else 0.0
    medidas = {"vao": vao, "altura_inicial": h0, "altura_final": h0 + sobe, "lado_banzo": 0.1, "lado_alma": 0.05}
    if simetrica and v["inferior"] == PARALELO:
        if h0 < 0.10:
            raise ConjuntoInvalido("banzos paralelos pedem altura no apoio de 10 cm ou mais")
        medidas["altura_inferior"] = sobe
    n = max(2, 2 * _partes(vao / 2, v["painel"]))
    alma = v["trelicado"]
    if alma in tr.COM_MONTANTES:
        if not simetrica and alma != "K":
            n = max(2, _partes(vao, v["painel"]))
        medidas["montantes"] = n - 1 + (h0 > tr.TOL) + ((h0 if contorno != tr.UMA_AGUA else h0 + sobe) > tr.TOL)       # com altura, há um em cada ponta
    else:
        medidas["paineis"] = 2 * _partes(vao, v["painel"]) if alma == "Warren" else max(4, n)        # na Warren, cada diagonal conta um
    try:
        return tr.gerar(next(k for k, x in tr.TIPOS.items() if x == (alma, contorno)), medidas)
    except ValueError as erro:
        raise ConjuntoInvalido(str(erro)) from None


def _retos(pontos: list) -> list[tuple]:
    """Os trechos retos do banzo, sem os nós alinhados: cada um é uma barra contínua."""
    quebras = [pontos[0], *(b for a, b, c in zip(pontos, pontos[1:], pontos[2:])
                            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-6 * math.dist(a, b) * math.dist(b, c)), pontos[-1]]
    return list(zip(quebras, quebras[1:]))


def _tesoura(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b = c.pontos
    vao = math.hypot(b[0] - a[0], b[1] - a[1])
    if vao < 0.5:
        raise ConjuntoInvalido("os apoios da tesoura ficam a pelo menos 50 cm em planta")
    d = ((b[0] - a[0]) / vao, (b[1] - a[1]) / vao, 0.0)
    n = (-d[1], d[0], 0.0) if _escalar((-d[1], d[0], 0.0), c.normal) >= 0 else (d[1], -d[0], 0.0)
    if v["contorno"] in (DUAS_AGUAS, ARCO) and abs(a[2] - b[2]) > 0.01:
        raise ConjuntoInvalido("esta tesoura tem os dois apoios na mesma cota; com cotas diferentes use uma água ou banzos paralelos")
    t = _trelica(v, vao)
    desce, rampa = v["altura"] if v["apoio"] == "Banzo superior" else 0.0, (b[2] - a[2]) / vao
    preso, deitada = v["banzo_apoio"] == "Articulados", v["alma"] == "Deitada"
    saida = _Barras()
    for r, desvio in _repeticoes(v, n):
        def ponto(p):
            return _soma((a[0], a[1], a[2] - desce + p[1] + rampa * p[0]), (p[0], d), (1.0, desvio))
        for nome, nos, funcao, perfil in (("BS", t.superior, "Banzo", v["banzo_superior"]), ("BI", t.inferior, "Banzo inferior", v["banzo_inferior"])):
            pts = [t.nos[k] for k in nos]
            fora = v["beiral"] if nome == "BS" else 0.0
            if fora >= MINIMA:                               # segue a inclinação do primeiro e do último painel
                (x0, z0), (x1, z1), (x2, z2), (x3, z3) = pts[0], pts[1], pts[-2], pts[-1]
                pts = [(x0 - fora, z0 - fora * (z1 - z0) / (x1 - x0)), *pts[1:-1], (x3 + fora, z3 + fora * (z3 - z2) / (x3 - x2))]
            trechos, solta = _retos(pts), preso and fora < MINIMA
            for k, (p, q) in enumerate(trechos, 1):
                saida.por(f"{r}{nome}{k}", ponto(p), ponto(q), perfil, funcao, (solta and k == 1, solta and k == len(trechos)), n if deitada else None)
        montantes: dict = {}                                 # na K o montante é um só, com as diagonais no meio
        for papel, i, j in t.barras:
            if papel == "Montante":
                p, q = sorted((t.nos[i], t.nos[j]), key=lambda x: x[1])
                if abs(p[0] - q[0]) > tr.TOL:
                    montantes[(p, q)] = (p, q)
                elif v["montante_apoio"] != SEM_MONTANTE or tr.TOL < p[0] < vao - tr.TOL:
                    pe, alto = montantes.get(round(p[0], 6), (p, q))
                    montantes[round(p[0], 6)] = (min(pe, p, key=lambda x: x[1]), max(alto, q, key=lambda x: x[1]))
        for k, (p, q) in enumerate(sorted(montantes.values()), 1):
            no_apoio = p[0] <= tr.TOL or p[0] >= vao - tr.TOL
            saida.por(f"{r}M{k}", ponto(p), ponto(q), v["montante_do_apoio" if no_apoio else "montante"], "Montante",
                      (not (no_apoio and v["montante_apoio"] == ENGASTADO), True))
        for k, (p, q) in enumerate(sorted((t.nos[i], t.nos[j]) for papel, i, j in t.barras if papel == "Diagonal"), 1):
            saida.por(f"{r}D{k}", ponto(p), ponto(q), v["diagonal"], "Diagonal")
    return saida


def _pilar(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b = c.pontos
    if a[2] > b[2]:
        a, b = b, a
    if b[2] - a[2] < 0.5:
        raise ConjuntoInvalido("o pilar treliçado vai da base ao topo: marque pontos com pelo menos 50 cm de altura entre eles")
    t = _unitario([q - p for p, q in zip(a, b)])
    u = _unitario(_soma(c.u, (-_escalar(c.u, t), t)))
    n = tuple(x + 0.0 for x in bm._vetorial(t, u))  # noqa: SLF001
    n = n if _escalar(n, c.normal) >= 0 else tuple(-x for x in n)
    larg, quatro = v["largura"], v["banzos"] == "4"
    x0 = {CENTRO: -larg / 2, BANZO_1: 0.0, BANZO_2: -larg}[v["linha"]]
    fundo = v["profundidade"] if quatro else 0.0
    H = math.dist(a, b)
    paineis, rigida = _partes(H, v["painel"]), v["trelicado"] == TRAVESSAS
    dentro = v["alma"] != "No plano do treliçado"
    saida = _Barras()
    for r, desvio in _repeticoes(v, c.normal):
        def no(i, j, k):
            """Banzo i (0 ou 1) na largura, j na profundidade, nível k."""
            return _soma(a, (x0 + i * larg, u), (j * fundo - fundo / 2, n), (H * k / paineis, t), (1.0, desvio))
        for q, (i, j) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)) if quatro else ((0, 0), (1, 0)), 1):
            saida.por(f"{r}BZ{q}", no(i, j, 0), no(i, j, paineis), v["banzo"], "Banzo", (v["pe"] == "Articulada", False), n if dentro else u)
        faces = [((0, 0), (1, 0))] + ([((1, 0), (1, 1)), ((1, 1), (0, 1)), ((0, 1), (0, 0))] if quatro else [])
        for f, (p, q) in enumerate(faces):
            letra = "ABCD"[f] if quatro else ""
            for k in range(1, paineis + 1):
                if v["trelicado"] != ZIGUE or k == paineis:
                    saida.por(f"{r}T{letra}{k}", no(*p, k), no(*q, k), v["travessa_rigida" if rigida else "travessa"], "Montante", (not rigida, not rigida))
                if not rigida:
                    de, ate = (p, q) if k % 2 else (q, p)
                    saida.por(f"{r}D{letra}{k}", no(*de, k - 1), no(*ate, k), v["diagonal"], "Diagonal")
    return saida


@dataclass(frozen=True)
class PilarTrelicado:
    """Um pilar treliçado da macro com as barras que estão no edifício. Eixo 0: a largura (`u`); 1: a profundidade, só com 4 banzos."""
    id: str
    nome: str
    banzos: tuple                             # no canto 1, 2, 3, 4, em volta da seção
    alma: tuple                               # (barra, eixo da face, «Montante» ou «Diagonal»)
    h: tuple[float, ...]                      # m, entre os eixos dos banzos em cada eixo
    eixos: tuple[Ponto3, ...]
    t: Ponto3                                 # da base ao topo
    painel: float                             # m
    comprimento: float
    so_travessas: bool

    @property
    def ids(self) -> set[str]:
        return {b.id for b in self.banzos} | {b.id for b, *_ in self.alma}

    @property
    def pe(self) -> Ponto3:
        """O centro da seção na base."""
        return tuple(sum(b.inicio[k] for b in self.banzos) / len(self.banzos) for k in range(3))


def pilares_trelicados(edificio) -> tuple[list[PilarTrelicado], list[str]]:
    """Os pilares treliçados do edifício e os nomes dos que perderam banzo ou tiveram banzo mudado de lugar à mão."""
    saida, desfeitos = [], []
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == PILAR]
    por_id = {b.id: b for b in edificio.barras_metalicas} if macros else {}
    for c in macros:
        v = {**padroes(PILAR), **c.parametros}
        for r in range(v["quantidade"]):
            prefixo, nome = (f"{r + 1}|", f"{c.nome}.{r + 1}") if v["quantidade"] > 1 else ("", c.nome)
            minhas = {k[len(prefixo):]: por_id[i] for k, i in c.barras.items() if k.startswith(prefixo) and i in por_id}
            if not minhas:
                continue
            banzos = [minhas.get(f"BZ{k + 1}") for k in range(int(v["banzos"]))]
            if None in banzos or any(math.dist([q - p for p, q in zip(b.inicio, b.fim)], [q - p for p, q in zip(banzos[0].inicio, banzos[0].fim)])
                                     > PERTO for b in banzos):
                desfeitos.append(nome)
                continue
            pes = [b.inicio for b in banzos]
            lados = [tuple(q - p for p, q in zip(pes[0], pes[k])) for k in ((1, 3) if len(pes) == 4 else (1,))]
            alma, niveis = [], 1
            for chave, b in minhas.items():
                if chave[0] in "TD":
                    letra = chave[1] if chave[1] in "ABCD" else "A"
                    alma.append((b, "ABCD".index(letra) % 2, "Montante" if chave[0] == "T" else "Diagonal"))
                    niveis = max(niveis, int(chave.lstrip("TDABC")))
            saida.append(PilarTrelicado(f"{c.id}|{r + 1}", nome, tuple(banzos), tuple(alma), tuple(math.sqrt(_escalar(w, w)) for w in lados),
                                        tuple(_unitario(w) for w in lados), _unitario([q - p for p, q in zip(pes[0], banzos[0].fim)]),
                                        banzos[0].comprimento / niveis, banzos[0].comprimento, v["trelicado"] == TRAVESSAS))
    return saida, desfeitos


def banzos_de_pilar(edificio) -> set[str]:
    """Os ids dos banzos dos pilares treliçados: levam o vento e apoiam as vigas como o pilar de um perfil só."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == PILAR for k, i in c.barras.items() if k.rpartition("|")[2].startswith("BZ")}


def fazem_de_pilar(edificio) -> set[str]:
    """As barras que levam o vento e apoiam as vigas como o pilar do pavimento: os banzos dos pilares treliçados (D-3145) e as barras com a
    função Pilar (D-3180)."""
    return banzos_de_pilar(edificio) | {b.id for b in edificio.barras_metalicas if b.funcao == bm.PILAR}


def pilares_da_fundacao(edificio) -> list:
    """Os pilares do edifício e, para a fundação, cada pilar treliçado que chega ao nível mais baixo como um pilar só (D-3146): a seção é o
    retângulo em volta dos banzos. Sem pilar treliçado, a própria lista do edifício."""
    feitos = pilares_trelicados(edificio)[0] if getattr(edificio, "conjuntos_metalicos", None) else []
    if not feitos:
        return edificio.pilares
    from estructo.aco.secoes import secao
    from estructo.modelo.elementos import LancePilar, Pilar
    inst, saida = edificio.instancias(), list(edificio.pilares)
    for q in feitos:
        topo = q.pe[2] + q.comprimento * q.t[2]
        if not inst or abs(q.pe[2] - inst[0].cota) > PERTO_DA_BASE or q.t[2] < 0.99:
            continue
        acima = [i for i in inst[1:] if i.cota <= topo + PERTO_DA_BASE] or inst[1:2]
        if not acima:
            continue
        u = q.eixos[0]
        v = (-u[1], u[0], 0.0)
        cantos = []
        for b in q.banzos:
            s, (_x, larg, alt) = secao(b.perfil), bm.eixos_locais(b.inicio, b.fim, b.angulo)
            cantos += [_soma(b.inicio, (i * s.b / 2, larg), (j * s.h / 2, alt)) for i in (-1, 1) for j in (-1, 1)]
        nu, nv = ([_escalar([a - c for a, c in zip(p, q.pe)], w) for p in cantos] for w in (u, v))
        lado_b, lado_h, giro = max(nu) - min(nu), max(nv) - min(nv), math.atan2(u[1], u[0])
        if lado_b > lado_h:                                  # b é o lado menor, como no pilar de concreto: o L da sapata acompanha o maior
            lado_b, lado_h, giro = lado_h, lado_b, giro - math.pi / 2
        giro = math.pi / 2 - (math.pi / 2 - giro) % math.pi  # em (−90°, 90°]
        plantas = list(dict.fromkeys(i.pavimento_id for i in acima))
        saida.append(Pilar(nome=q.nome, id=q.id, x=q.pe[0], y=q.pe[1], angulo=round(giro, 12) + 0.0, insercao="Centro",
                           nasce_pavimento_id=inst[0].pavimento_id, morre_pavimento_id=plantas[-1],
                           lances=[LancePilar(i, b=round(lado_b, 6), h=round(lado_h, 6)) for i in plantas]))
    return saida


def contornos_dos_banzos(q: PilarTrelicado) -> list[list[tuple[float, float]]]:
    """O contorno de cada banzo na planta."""
    from estructo.modelo.perfis_metalicos import contorno, perfil
    saida = []
    for b in q.banzos:
        _x, larg, alt = bm.eixos_locais(b.inicio, b.fim, b.angulo)
        saida.append([_soma(b.inicio, (u, larg), (v, alt))[:2] for u, v in contorno(perfil(b.perfil))])
    return saida


def perfis_do_pilar(edificio, pilar, pavimento_id: str) -> list[list[tuple[float, float]]]:
    """Os contornos (planta, m) dos perfis do pilar metálico: os banzos do treliçado ou o do pilar de um perfil só. Vazio no de concreto."""
    from estructo.geometria.solidos import contorno_do_pilar
    if getattr(edificio, "conjuntos_metalicos", None):
        q = next((q for q in pilares_trelicados(edificio)[0] if q.id == pilar.id), None)
        if q is not None:
            return contornos_dos_banzos(q)
    lances = getattr(pilar, "lances", None) or []
    lance = next((lc for lc in lances if lc.pavimento_id == pavimento_id), lances[0] if lances else None)
    return [list(contorno_do_pilar(pilar, lance))] if lance is not None and getattr(lance, "perfil", "") else []


def com_o_trelicado_inteiro(edificio, ids) -> list[str]:
    """`ids` com as outras barras do pilar treliçado de cada banzo escolhido na planta."""
    mais = [i for q in pilares_trelicados(edificio)[0] if q.banzos[0].id in ids for i in sorted(q.ids)]
    return list(dict.fromkeys([*ids, *mais]))


def trocar_id(ident: str, mapa: dict[str, str], padrao: str = "") -> str:
    """O id na fundação depois de copiar: o do pilar pelo mapa e o do pilar treliçado pelo id da macro dele."""
    macro, barra, repeticao = ident.rpartition("|")
    return mapa.get(ident) or (f"{mapa[macro]}|{repeticao}" if barra and macro in mapa else padrao)


def fundacoes_sem(edificio, ids: set[str]) -> list[tuple]:
    """[(pavimento, tipo, a fundação, a cópia sem os pilares `ids`)] das que os têm: a base fica, sem o pilar treliçado que saiu."""
    saida = []
    for pav in edificio.pavimentos if ids else ():
        for tipo, lista in (("BlocoEstacas", pav.blocos), ("Sapata", pav.sapatas), ("Tubulao", pav.tubuloes)):
            for f in lista:
                if ids.intersection(f.pilares):
                    depois = copy.deepcopy(f)
                    depois.pilares = [i for i in f.pilares if i not in ids]
                    saida.append((pav.id, tipo, f, depois))
    return saida


def banzos_por_pilar(edificio) -> dict[str, set[str]]:
    """{id do pilar treliçado na fundação: ids dos banzos dele}."""
    return {q.id: {b.id for b in q.banzos} for q in pilares_trelicados(edificio)[0]}


def _painel(saida: _Barras, chave: str, cantos, arranjo: str, perfil: str, par: bool = True) -> None:
    """As diagonais do quadro (pé 1, pé 2, topo 2, topo 1)."""
    a, b, c, d = cantos
    k = {"so_tracao": arranjo == X_TRACAO}
    if arranjo == V_INVERTIDO:
        pares = ((a, _entre(d, c, 0.5)), (b, _entre(d, c, 0.5)))
    elif arranjo == DIAGONAL:
        pares = ((a, c),) if par else ((b, d),)
    else:
        pares = ((a, c), (b, d))
    for j, (p, q) in enumerate(pares, 1):
        saida.por(f"{chave}.{j}" if len(pares) > 1 else chave, p, q, perfil, "Contraventamento", **k)


def _vertical(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b, topo_b, topo_a = c.pontos
    if min(math.dist(a, b), math.dist(a, topo_a), math.dist(b, topo_b)) < 0.3:
        raise ConjuntoInvalido("marque dois cantos opostos do painel")
    saida, m = _Barras(), v["modulos"]
    entre = v["travessas"] or v["arranjo"] == V_INVERTIDO
    for r, desvio in _repeticoes(v, c.normal):
        p, q, w, z = (_soma(x, (1.0, desvio)) for x in (a, b, topo_b, topo_a))
        nivel = [(_entre(p, z, k / m), _entre(q, w, k / m)) for k in range(m + 1)]
        for k in range(m):
            _painel(saida, f"{r}D{k + 1}", (*nivel[k], nivel[k + 1][1], nivel[k + 1][0]), v["arranjo"], v["perfil"], k % 2 == 0)
        for k in range(1, m + 1):
            if entre if k < m else v["topo"]:
                # as diagonais do V chegam ao meio dela: contínua ali, rotulada nas pontas
                saida.por(f"{r}T{k}", *nivel[k], v["perfil_travessa"], "Barra")
    return saida


# --- as que se apoiam em barras -------------------------------------------------------------------------------------
@dataclass
class Porticos:
    """As barras escolhidas de um pórtico e onde ele se repete, paralelo, no edifício."""
    linhas: list[tuple[Ponto3, Ponto3]]       # do ponto baixo ao alto, no pórtico de referência
    n: Ponto3                                 # horizontal, perpendicular aos pórticos
    posicoes: list[float]                     # m ao longo de `n`, em ordem; 0 é o de referência
    nos: list[list[float]]                    # de cada linha, as abscissas em que chegam outras barras, com as pontas
    apoios: list[tuple[float, float]]         # de cada linha, o trecho entre os pilares (sem o beiral)
    ids: list[str]

    def no(self, linha: int, s: float, posicao: float) -> Ponto3:
        a, b = self.linhas[linha]
        return _soma(_entre(a, b, s / math.dist(a, b)), (posicao, self.n))


def porticos(barras, base, pilares=()) -> Porticos:
    """`barras`: as do edifício; `base`: ids escolhidos; `pilares`: (x, y) em planta."""
    barras = list(barras)
    base = set(base)
    escolhidas = [b for b in barras if b.id in base and math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) > 0.3 * b.comprimento]
    if not escolhidas:
        raise ConjuntoInvalido("escolha as vigas de cobertura ou os banzos superiores de um pórtico")
    p0 = escolhidas[0]
    d = _unitario((p0.fim[0] - p0.inicio[0], p0.fim[1] - p0.inicio[1], 0.0))
    d = d if d > (0.0, 0.0, 0.0) else tuple(-c for c in d)
    n, o = (-d[1], d[0], 0.0), p0.inicio

    def local(p):
        w = [x - y for x, y in zip(p, o)]
        return _escalar(w, d), p[2], _escalar(w, n)

    def lida(b):
        """((s, z) do pé, (s, z) do alto, posição) da barra paralela ao pórtico, ou None."""
        p, q = local(b.inicio), local(b.fim)
        if abs(p[2] - q[2]) > 0.05 or abs(p[0] - q[0]) < 0.05:
            return None
        p, q = (p, q) if (round(p[1], 3), p[0]) <= (round(q[1], 3), q[0]) else (q, p)
        return p[:2], q[:2], (p[2] + q[2]) / 2
    minhas = [(b, m) for b in escolhidas if (m := lida(b)) is not None and abs(m[2]) <= 0.05]
    minhas.sort(key=lambda x: min(x[1][0][0], x[1][1][0]))
    achadas: list[list[float]] = [[] for _ in minhas]
    for b in barras:
        m = lida(b) if b.funcao in APOIAM or b.id in base else None
        for k, (_b, ref) in enumerate(minhas if m else ()):
            if math.dist(m[0], ref[0]) <= 0.05 and math.dist(m[1], ref[1]) <= 0.05:
                achadas[k].append(m[2])
    posicoes = sorted(p for p in achadas[0] if all(any(abs(p - q) <= 0.05 for q in outras) for outras in achadas[1:]))
    posicoes = [0.0 if abs(p) <= 0.05 else p for k, p in enumerate(posicoes) if k == 0 or p - posicoes[k - 1] > 0.05]
    linhas = [tuple(_soma((o[0], o[1], z), (s, d)) for s, z in ref[:2]) for _b, ref in minhas]
    nos, apoios = [], []
    pontas = [p for b in barras if b.funcao not in (*bm.NAO_CRUZAM, "Terça") for p in (b.inicio, b.fim) if abs(_escalar([x - y for x, y in zip(p, o)], n)) <= PERTO]
    for a, b in linhas:
        L, eixo = math.dist(a, b), _unitario([y - x for x, y in zip(a, b)])
        dentro = [0.0, L]
        for p in pontas:
            s = _escalar([x - y for x, y in zip(p, a)], eixo)
            if 0.0 < s < L and math.dist(p, _soma(a, (s, eixo))) <= PERTO and min(abs(s - t) for t in dentro) > 0.30:
                dentro.append(s)
        nos.append(sorted(dentro))
        plano, em_planta = _unitario((eixo[0], eixo[1], 0.0)), math.hypot(eixo[0], eixo[1])
        sob = []
        for x, y in pilares:
            w = (x - a[0], y - a[1], 0.0)
            s = _escalar(w, plano)
            if abs(_escalar(w, n)) <= 0.30 and -0.30 <= s <= L * em_planta + 0.30:
                sob.append(min(L, max(0.0, s / em_planta)))
        apoios.append((min(sob) if sob and min(sob) < L / 3 else 0.0, max(sob) if sob and max(sob) > 2 * L / 3 else L))
    return Porticos(linhas, n, posicoes, nos, apoios, [b.id for b, _m in minhas])


def _normal_da_agua(linha, n) -> Ponto3:
    v = bm._vetorial([y - x for x, y in zip(*linha)], n)  # noqa: SLF001
    v = _unitario(v)
    return v if v[2] >= 0 else tuple(-c for c in v)


def _cumeeiras(linhas) -> list[Ponto3]:
    """Os pontos em que duas águas retas se encontram no alto. No arco, em que os trechos continuam uns nos outros, não há."""
    altos, emendas = [], []
    for k, (a, b) in enumerate(linhas):
        for m, (c, d) in enumerate(linhas[k + 1:], k + 1):
            for p, x in ((a, b), (b, a)):
                for q, y in ((c, d), (d, c)):
                    if math.dist(p, q) <= PERTO_DA_CUMEEIRA:
                        (altos if min(p[2] - x[2], q[2] - y[2]) > PERTO else emendas if (p[2] - x[2]) * (q[2] - y[2]) <= 0 else []).append((p, {k, m}))
    do_arco = set().union(*(trechos for _p, trechos in emendas))
    return [p for p, trechos in altos if not trechos & do_arco]


def _calhas(linhas) -> list[Ponto3]:
    """AS.9o: os pontos em que duas águas retas se encontram embaixo."""
    def virado(p) -> Ponto3:
        return p[0], p[1], -p[2]
    return [virado(p) for p in _cumeeiras([(virado(b), virado(a)) for a, b in linhas])]


def _e_escora(tipo: str, barra) -> bool:
    """As barras cuja altura é dada pela macro: a escora sob a calha e, AS.9d e AS.9s, as peças em volta do vão da cobertura e do piso."""
    return tipo in (ABRIR, VAZAR) or tipo == TERCAS and barra.funcao != "Terça"


def _escoras_da_calha(saida: _Barras, v: dict, g: Porticos, baixos) -> None:
    """AS.9o (D-3902): a terça da linha dos pilares era também a escora dos pórticos ali; no lugar dela, uma barra embaixo da calha."""
    from estructo.modelo.perfis_metalicos import catalogo
    meias = [catalogo()[v[c]].h / 2000 for c in ("perfil", "perfil_escora")]
    feitos: list[Ponto3] = []
    for q in baixos:
        if any(math.dist(q, p) <= PERTO_DA_CUMEEIRA for p in feitos):
            continue
        feitos.append(q)
        for j, (x0, x1) in enumerate(zip(g.posicoes, g.posicoes[1:]), 1):
            a, b = (_soma(q, (x, g.n)) for x in (x0, x1))
            saida.por(f"E{len(feitos)}.{j}", a, b, v["perfil_escora"], "Barra", desloc_altura=-round(sum(meias) + SOB_A_CALHA, 6))


def _filas_das_tercas(v: dict, g: Porticos) -> tuple[list[dict], list[Ponto3]]:
    """(as linhas de terça inteiras, no pórtico de referência, com a faixa de telha de cada uma; os pontos baixos entre duas águas)."""
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("as terças precisam de dois pórticos paralelos com as mesmas barras")
    tercas: list[dict] = []
    cumeeiras, baixos = _cumeeiras(g.linhas), _calhas(g.linhas) if v["calha"] == DUAS else []
    for k, (a, b) in enumerate(g.linhas):
        L = math.dist(a, b)
        s = g.nos[k] if v["posicao"] == NOS else [L * i / _partes(L, v["espacamento"]) for i in range(_partes(L, v["espacamento"]) + 1)]
        rampa = math.hypot(b[0] - a[0], b[1] - a[1]) / L
        alto = next((q for q in cumeeiras if min(math.dist(a, q), math.dist(b, q)) <= PERTO_DA_CUMEEIRA), None)
        # o perfil lançado ao longo de `g.n` abre para a esquerda dela; na água em que a cumeeira está à direita, ele é lançado ao contrário
        virada = v["aberta"] == PARA_A_CUMEEIRA and alto is not None and \
            _escalar(bm._vetorial(g.n, (0.0, 0.0, 1.0)), [2 * q - x - y for q, x, y in zip(alto, a, b)]) > 0  # noqa: SLF001
        recuo = {0: 0.0, len(s) - 1: 0.0}
        for i, ponta in ((0, a), (len(s) - 1, b)):
            for pontos, afasta in ((cumeeiras if v["cumeeira"] == DUAS else (), v["da_cumeeira"]), (baixos, v["da_calha"])):
                if any(math.dist(ponta, q) <= PERTO_DA_CUMEEIRA for q in pontos):
                    recuo[i] = afasta
                    s[i] += recuo[i] if i == 0 else -recuo[i]
        if any(y - x < MINIMA_ENTRE_TERCAS for x, y in zip(s, s[1:])):
            raise ConjuntoInvalido("as duas terças da cumeeira ou da calha não cabem antes da vizinha: diminua o afastamento ou ponha uma só")
        for i, x in enumerate(s):
            faixa = ((x - s[i - 1]) / 2 if i else recuo[0]) + ((s[i + 1] - x) / 2 if i + 1 < len(s) else recuo[len(s) - 1])
            p, normal = g.no(k, x, 0.0), _normal_da_agua((a, b), g.n)
            mesma = next((t for t in tercas if math.dist(t["p"], p) <= 0.05), None)          # a da cumeeira serve às duas águas
            if mesma is None:
                tercas.append({"p": p, "normal": normal, "inclinada": faixa, "planta": faixa * rampa, "virada": virada, "linha": k})
            else:
                mesma["normal"] = _unitario(_soma(mesma["normal"], (1.0, normal)))
                mesma["inclinada"] += faixa
                mesma["planta"] += faixa * rampa
    return tercas, baixos


def _tercas(c: ConjuntoMetalico, v: dict, g: Porticos, aberturas=()) -> _Barras:
    from estructo.modelo import aberturas_cobertura as ac
    tercas, baixos = _filas_das_tercas(v, g)
    abertos = ac.vaos_da_macro(aberturas, c, v, g, tercas) if aberturas else []
    saida, x = _Barras(), g.posicoes
    continuas = v["apoio"] != BIAPOIADAS
    transpasses = _transpasses(v, x) if v["apoio"] == COM_TRANSPASSE else ()
    vaos = [(x[0], x[-1])] if continuas else list(zip(x, x[1:]))
    for k, t in enumerate(tercas, 1):
        permanente, variavel = v["permanente"] * t["inclinada"], v["variavel"] * t["planta"]
        for j, (p, q) in enumerate(vaos, 1):
            p, q = p - (v["balanco"] if j == 1 else 0.0), q + (v["balanco"] if j == len(vaos) else 0.0)
            solta = v["apoio"] != CONTINUAS                                     # no transpasse as pontas da linha são presas só pela alma
            for m, (de, ate, *cortadas) in enumerate(ac.cortar(abertos, k - 1, p, q) if abertos else [(p, q, False, False)]):
                dela = _no_pedaco(transpasses, de - p, ate - p, abertos)
                pontas = [_soma(t["p"], (z, g.n)) for z in ((ate, de) if t["virada"] else (de, ate))]
                presas = tuple(solta or x for x in (cortadas[::-1] if t["virada"] else cortadas))
                saida.por((f"{k}.{j}" if len(vaos) > 1 else str(k)) + _letra(m), *pontas, v["perfil"], "Terça", presas, t["normal"],
                          carga_permanente=round(permanente, 6), carga_variavel=round(variavel, 6),
                          transpasses=tuple((round(ate - de - s, 6), depois, antes) for s, antes, depois in reversed(dela)) if t["virada"] else dela)
    if baixos and v["escora_calha"]:
        _escoras_da_calha(saida, v, g, baixos)
    return saida


def _letra(m: int) -> str:
    """O pedaço da terça cortada: nada no primeiro, depois b, c, d."""
    return "" if m == 0 else chr(97 + m) if m < 26 else f"b{m}"


def _no_pedaco(transpasses, de: float, ate: float, abertos) -> tuple:
    """AS.9d: os transpasses que caem no pedaço [de, até] da terça, medidos do começo dele. O vão não pode cortar um transpasse."""
    if not abertos or not transpasses:
        return tuple(transpasses)
    if any(s - antes < x - PERTO and x + PERTO < s + depois for s, antes, depois in transpasses for x in (de, ate)):
        raise ConjuntoInvalido("um vão da cobertura corta o transpasse da terça: afaste-o do pórtico")
    return tuple((round(s - de, 6), antes, depois) for s, antes, depois in transpasses if de < s < ate)


def _transpasses(v: dict, x: list[float]) -> tuple[tuple[float, float, float], ...]:
    """MET.9g: (abscissa na terça, para trás, para a frente) em cada pórtico interno."""
    from estructo.modelo import perfis_metalicos as pf
    if len(x) < 3:
        raise ConjuntoInvalido("as terças contínuas com transpasse precisam de três pórticos ou mais")
    if pf.perfil(v["perfil"]).familia not in (pf.U_DOBRADO, pf.UE_DOBRADO):
        raise ConjuntoInvalido("o transpasse é para terça de perfil U ou Ue dobrado")
    inicio, extremo = x[0] - v["balanco"], v["transpasse_extremo"] or v["transpasse"]
    lados = [extremo if k in (1, len(x) - 2) else v["transpasse"] for k in range(1, len(x) - 1)]
    altura = pf.perfil(v["perfil"]).h / 1000
    if min(lados) < 1.5 * altura - 1e-6:
        raise ConjuntoInvalido(f"o transpasse tem de ter pelo menos 1,5 vez a altura da terça ({1500 * altura:.0f} mm) de cada lado do pórtico")
    pontas = [0.0, *lados, 0.0]
    if any(b - a - s - t < 0.1 * (b - a) for a, b, s, t in zip(x, x[1:], pontas, pontas[1:])):
        raise ConjuntoInvalido("os transpasses não cabem no vão entre os pórticos")
    return tuple((round(p - inicio, 6), s, s) for p, s in zip(x[1:-1], lados))


def _vaos_escolhidos(v: dict, total: int) -> list[int]:
    if v["vaos"] == TODOS:
        return list(range(total))
    if v["vaos"] == EXTREMOS:
        return sorted({0, total - 1})
    try:
        lista = sorted({int(t) - 1 for t in str(v["lista"]).replace(",", ";").split(";") if t.strip()})
    except ValueError:
        raise ConjuntoInvalido("Quais vãos: escreva números, como 1;4") from None
    if not lista or lista[0] < 0 or lista[-1] >= total:
        raise ConjuntoInvalido(f"Quais vãos: de 1 a {total}")
    return lista


def _tercas_na_linha(g: Porticos, k: int, barras) -> list[float]:
    """As abscissas em que as terças cruzam a linha `k` do pórtico."""
    from estructo.modelo.macros_secundarias import _horizontal
    a, b = g.linhas[k]
    L, eixo, saida = math.dist(a, b), _unitario([y - x for x, y in zip(a, b)]), []
    for t in barras:
        if t.funcao == "Terça" and _horizontal(t):
            w = [x - y for x, y in zip(t.inicio, a)]
            w = [x - _escalar(w, g.n) * n for x, n in zip(w, g.n)]                          # no plano do pórtico
            s = _escalar(w, eixo)
            if -PERTO < s < L + PERTO and math.dist(w, [s * x for x in eixo]) <= PERTO_DA_CUMEEIRA and all(abs(s - x) > PERTO for x in saida):
                saida.append(s)
    return sorted(saida)


def _na_terca_de_cima(g: Porticos, barras) -> dict[tuple[int, float], float]:
    """AS.9n: (linha, ponta na cumeeira) → a terça desta água junto dela, quando não há nenhuma na ponta. É ela que faz de escora do X."""
    altos, saida = _cumeeiras(g.linhas), {}
    for k, (a, b) in enumerate(g.linhas):
        for ponta, p in ((0.0, a), (math.dist(a, b), b)):
            if any(math.dist(p, q) <= PERTO_DA_CUMEEIRA for q in altos):
                s = min(_tercas_na_linha(g, k, barras), key=lambda s, ponta=ponta: abs(s - ponta), default=None)
                if s is not None and PERTO_DA_CUMEEIRA < abs(s - ponta) < VAO_DA_CUMEEIRA / 2:
                    saida[k, ponta] = s
    return saida


def _apoios_do_x(g: Porticos, barras) -> tuple:
    """O que o X da cobertura lê das terças: nada quando há uma só na cumeeira."""
    de_cima = _na_terca_de_cima(g, barras)
    return de_cima, [[round(s, 4) for s in _tercas_na_linha(g, k, barras)] for k in range(len(g.linhas))] if de_cima else []


def _cobertura(c: ConjuntoMetalico, v: dict, g: Porticos, barras) -> _Barras:
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("o contraventamento precisa de dois pórticos paralelos com as mesmas barras")
    saida, de_cima = _Barras(), _na_terca_de_cima(g, barras)
    for vao in _vaos_escolhidos(v, len(g.posicoes) - 1):
        p, q = g.posicoes[vao], g.posicoes[vao + 1]
        for k in range(len(g.linhas)):
            # o pilar a poucos centímetros do eixo da cumeeira também é o da ponta
            s0, s1 = (next((x for (q, ponta), x in de_cima.items() if q == k and abs(ponta - s) < VAO_DA_CUMEEIRA / 2), s) for s in g.apoios[k])
            nos = sorted({s0, s1, *(s for s in g.nos[k] if s0 + 0.3 < s < s1 - 0.3)})
            recuado = (s0, s1) != tuple(g.apoios[k])
            if recuado and len(nos) == 2:       # sem nós, o X continua nas terças do meio quando a de cima sai da cumeeira
                nos = sorted({s0, s1, *(s for s in _tercas_na_linha(g, k, barras) if s0 + 0.3 < s < s1 - 0.3)})
            n = v["paineis"] or max(1, round((s1 - s0) / (q - p)))
            cortes = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
            if len(nos) > n:                              # nos nós da treliça, para a força não entrar no meio do banzo
                cortes = sorted({min(nos, key=lambda s, x=x: abs(s - x)) for x in cortes})
            elif recuado:                                 # mais painéis do que espaços: cada corte a mais divide o espaço em que os painéis estão maiores
                partes = [1] * (len(nos) - 1)
                for _ in range(n - len(partes)):
                    partes[max(range(len(partes)), key=lambda i: round((nos[i + 1] - nos[i]) / partes[i], 6))] += 1
                cortes = [*(a + (b - a) * j / m for a, b, m in zip(nos, nos[1:], partes) for j in range(m)), nos[-1]]
            for i, (s, t) in enumerate(zip(cortes, cortes[1:]), 1):
                nome = f"{vao + 1}{chr(65 + k)}{i}"
                _painel(saida, f"D{nome}", (g.no(k, s, p), g.no(k, s, q), g.no(k, t, q), g.no(k, t, p)), v["arranjo"], v["perfil"], i % 2 == 1)
            for i, s in enumerate(cortes if v["escoras"] else (), 1):
                a, b = g.no(k, s, p), g.no(k, s, q)
                if not any(math.dist(a, x.inicio) <= PERTO and math.dist(b, x.fim) <= PERTO for x in saida.values()):
                    saida.por(f"E{vao + 1}{chr(65 + k)}{i}", a, b, v["perfil_escora"], "Barra")
    return saida


def entorno(edificio) -> dict:
    """O que `gerar` lê do edifício além das barras."""
    vigas = [(p, q, i.cota, v.h) for i in edificio.instancias() for pav in edificio.pavimentos if pav.id == i.pavimento_id
             for v in pav.vigas for p, q in zip(v.pontos, v.pontos[1:])]
    prumos = dict.fromkeys((round(b.inicio[0], 3), round(b.inicio[1], 3)) for b in edificio.barras_metalicas      # as barras «Pilar» (D-3180)
                           if b.funcao == bm.PILAR and math.dist(b.inicio[:2], b.fim[:2]) <= PERTO)
    from estructo.modelo import encosto_longarinas as el
    return {"pilares": [*((p.x, p.y) for p in edificio.pilares), *prumos], "vigas": vigas, "secoes": el.pilares_do(edificio), "base": min((i.cota for i in edificio.instancias()), default=0.0),
            "grupos": [set(c.barras.values()) for c in edificio.conjuntos_metalicos if c.tipo == TERCAS],
            "aberturas": [c for c in edificio.conjuntos_metalicos if c.tipo == ABERTURA],
            "paredes": [c for c in edificio.conjuntos_metalicos if c.tipo == FECHAMENTO],
            "abertos": [c for c in edificio.conjuntos_metalicos if c.tipo == ABRIR],
            "tercas": [c for c in edificio.conjuntos_metalicos if c.tipo == TERCAS], "edificio": edificio}


def gerar(conjunto: ConjuntoMetalico, barras=(), pilares=(), vigas=(), base: float = 0.0, grupos=(), aberturas=(),
          paredes=(), secoes=(), abertos=(), tercas=(), edificio=None) -> dict[str, bm.BarraMetalica]:
    """Chave → barra, sem nome. Do edifício: `barras`; (x, y) dos pilares; (ponta, ponta, cota do topo, altura) das vigas; cota do nível mais
    baixo; os ids das terças de cada macro delas; as macros de abertura e de fechamento; as seções dos pilares em planta; e
    as macros de abertura na cobertura e de terças. `edificio`: o próprio, de que a abertura no piso lê as áreas e as vigas."""
    v = conferir(conjunto.tipo, conjunto.parametros)
    if conjunto.tipo in SEM_BARRAS:
        return {}
    if conjunto.tipo == VAZAR:                                             # AS.9s: o vão pequeno não tem barra nenhuma
        from estructo.modelo import aberturas_piso as ap
        return ap.barras(conjunto, v, edificio)
    if abertos and conjunto.tipo in (CORRENTES, MAOS, COBERTURA):          # AS.9d: a travessa do vão não é uma linha de terça
        do_vao = {i for c in abertos for i in c.barras.values()}
        barras = [b for b in barras if b.id not in do_vao]
    if conjunto.tipo == ABRIR:
        from estructo.modelo import aberturas_cobertura as ac
        minhas = set(conjunto.barras.values())
        saida = ac.abertura(conjunto, v, [b for b in barras if b.id not in minhas], tercas, pilares)
    elif conjunto.tipo in ENCOSTAM:
        from estructo.modelo import aberturas_metalicas as ma
        from estructo.modelo import encosto_longarinas as el
        from estructo.modelo import macros_secundarias as ms
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        if conjunto.tipo in POR_CANTOS and len(conjunto.pontos) != 4:
            raise ConjuntoInvalido("faltam pontos")
        saida = (ma.abertura(conjunto, v, outras, paredes, pilares) if conjunto.tipo == ABERTURA else ms.correntes(conjunto, v, outras, grupos, _vaos_das(tercas, abertos, barras, pilares)) if conjunto.tipo == CORRENTES else ms.maos(conjunto, v, outras, pilares)
                 if conjunto.tipo == MAOS else ms.fechamento(conjunto, v, outras, pilares, vigas, base, ma.vaos(aberturas)))
        el.aplicar(conjunto, saida, paredes, barras, secoes)
    elif conjunto.tipo in POR_BARRAS:
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        g = porticos(outras, conjunto.base, pilares)
        saida = _tercas(conjunto, v, g, abertos) if conjunto.tipo == TERCAS else _cobertura(conjunto, v, g, outras)
    else:
        if len(conjunto.pontos) != (4 if conjunto.tipo == VERTICAL else 2):
            raise ConjuntoInvalido("faltam pontos")
        saida = {TESOURA: _tesoura, PILAR: _pilar, VERTICAL: _vertical}[conjunto.tipo](conjunto, v)
    if not saida:
        raise ConjuntoInvalido("nenhuma barra com estes parâmetros")
    return saida


def _vaos_das(tercas, abertos, barras, pilares) -> list:
    from estructo.modelo import aberturas_cobertura as ac
    return [x for t in tercas for x in ac.das_tercas(abertos, t, barras, pilares)] if abertos else []


def painel_da_vista(vista, a, b) -> list[Ponto3]:
    """Os quatro cantos (pé 1, pé 2, topo 2, topo 1) do retângulo da vista com `a` e `b` em cantos opostos."""
    (xa, ya, _), (xb, yb, _) = vista.no_plano(a), vista.no_plano(b)
    x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
    return [vista.no_espaco(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


# --- no edifício ----------------------------------------------------------------------------------------------------
def porticos_paralelos(vista, pilares) -> tuple[int, float] | None:
    """(quantos, afastamento) dos alinhamentos de pilares iguais ao da vista e a passo constante, contando o dela; None quando a vista não está
    numa ponta deles. É só a sugestão do painel."""
    if abs(vista.normal[2]) > 1e-6:
        return None
    grupos: dict[float, set[float]] = {}
    for p in pilares:
        u, _z, d = vista.no_plano((p.x, p.y, vista.origem[2]))
        chave = next((k for k in grupos if abs(k - d) <= PERTO), d)
        grupos.setdefault(chave, set()).add(u)
    aqui = next((g for k, g in grupos.items() if abs(k) <= PERTO), ())
    if len(aqui) < 2:
        return None
    pontas = (min(aqui), max(aqui))
    iguais = sorted((k for k, g in grupos.items() if abs(k) > PERTO and all(any(abs(u - v) <= PERTO for v in g) for u in pontas)), key=abs)
    if not iguais or iguais[0] * iguais[-1] < 0 or any(k * iguais[0] < 0 for k in iguais):
        return None
    passo = iguais[0]
    quantos = 1
    while quantos <= len(iguais) and abs(iguais[quantos - 1] - passo * quantos) <= PERTO:
        quantos += 1
    return quantos, round(passo, 3)


def da_barra(edificio, ident: str) -> ConjuntoMetalico | None:
    return next((c for c in edificio.conjuntos_metalicos if ident in c.barras.values()), None)


def proximo_nome(edificio, tipo: str) -> str:
    usados, k = {c.nome for c in edificio.conjuntos_metalicos}, 1
    while f"{PREFIXOS[tipo]}{k}" in usados:
        k += 1
    return f"{PREFIXOS[tipo]}{k}"


def inteiros(edificio, ids) -> list[str]:
    """Os ids das macros com todas as barras que ainda existem em `ids`: elas acompanham o que se faz com as barras. A telha acompanha as terças ou as
    longarinas em que se apoia."""
    ids = set(ids)
    existem = {b.id for b in edificio.barras_metalicas} if edificio.conjuntos_metalicos else set()
    return [c.id for c in edificio.conjuntos_metalicos
            if c.id not in ids and (vivas := existem.intersection(c.base if c.tipo in SEM_BARRAS else c.barras.values())) and vivas <= ids]


def _nome_da_barra(conjunto: str, chave: str) -> str:
    r, _, resto = chave.rpartition("|")
    return f"{conjunto}{'.' + r if r else ''}-{resto}"


def _lugar(b) -> frozenset:
    return frozenset(tuple(round(c, 2) + 0.0 for c in p) for p in (b.inicio, b.fim))


def _encosta(minhas, outras) -> bool:
    """Se a ponta de uma de `minhas` está sobre uma de `outras`, ou a até meia altura do perfil dela (a mão-francesa na mesa)."""
    if not minhas or not outras:
        return False
    import numpy as np

    from estructo.modelo.perfis_metalicos import catalogo
    p = np.array([q for b in minhas for q in (b.inicio, b.fim)])[:, None, :]
    a, u = np.array([b.inicio for b in outras]), np.array([np.subtract(b.fim, b.inicio) for b in outras])
    folga = np.array([PERTO + (catalogo()[b.perfil].h / 2000 if b.perfil in catalogo() else 0.0) for b in outras])
    t = np.clip(((p - a) * u).sum(axis=2) / (u * u).sum(axis=1), 0.0, 1.0)
    return bool((np.linalg.norm(p - a - t[..., None] * u, axis=2) <= folga).any())


def _paredes_com(edificio, *aberturas) -> list[ConjuntoMetalico]:
    """As macros de fechamento em que caem as aberturas dadas."""
    from estructo.modelo import aberturas_metalicas as ma
    vaos = ma.vaos(aberturas)
    return [c for c in edificio.conjuntos_metalicos if c.tipo == FECHAMENTO and any(ma.na_macro(c, v) for v in vaos)]


def _tercas_com(edificio, *aberturas) -> list[ConjuntoMetalico]:
    """AS.9d: as macros de terças em que caem as aberturas de cobertura dadas."""
    from estructo.modelo import aberturas_cobertura as ac
    pilares, saida = entorno(edificio)["pilares"], []
    for t in edificio.conjuntos_metalicos:
        if t.tipo != TERCAS:
            continue
        for c in aberturas:
            try:
                achou = bool(ac.das_tercas([c], t, edificio.barras_metalicas, pilares))
            except ConjuntoInvalido as erro:                 # cai nela e não serve: quem refaz a macro diz por quê
                achou = c.nome in str(erro)
            if achou:
                saida.append(t)
                break
    return saida


def _perfil_de_origem(c: ConjuntoMetalico, chave: str) -> str:
    """O perfil que os parâmetros dão à barra do fechamento ou da abertura; "" na ombreira do pé ao alto, que segue sempre a abertura."""
    v, letra = {**padroes(c.tipo), **c.parametros}, chave.rpartition("|")[2][:1]
    if c.tipo == FECHAMENTO:
        return "" if letra == "O" else v[{"L": "perfil", "M": "perfil_montante", "C": "perfil_corrente"}.get(letra, "perfil_inclinada")]
    if c.tipo == ABRIR:
        return "" if v["pecas"] == IGUAIS else v["perfil_barrote" if letra == "B" else "perfil"]
    if c.tipo == TERCAS:
        return v["perfil_escora" if letra == "E" else "perfil"]
    if c.tipo == VAZAR:
        return v["perfil"]
    return v["perfil_ombreira" if letra == "O" else "perfil"]


def _no_lugar(nova, antigas) -> tuple:
    """(a barra que estava no lugar da `nova`, o perfil trocado à mão ali ou ""); `antigas`: [(barra, perfil de origem)]. (None, "") em lugar novo."""
    comp, meio = nova.comprimento, tuple((p + q) / 2 for p, q in zip(nova.inicio, nova.fim))
    eixo, em_cima = _unitario([q - p for p, q in zip(nova.inicio, nova.fim)]), []
    for b, origem in antigas:
        if b.funcao != nova.funcao:
            continue
        w = [[a - c for a, c in zip(p, nova.inicio)] for p in (b.inicio, b.fim)]
        s = sorted(_escalar(x, eixo) for x in w)
        if all(math.dist(x, [_escalar(x, eixo) * e for e in eixo]) <= PERTO for x in w) and min(s[1], comp) - max(s[0], 0.0) > PERTO:
            trocado = b.perfil if origem and b.perfil != origem else ""
            if s[0] - PERTO <= math.dist(meio, nova.inicio) <= s[1] + PERTO:
                return b, trocado
            em_cima.append((b, trocado))
    return (em_cima[0][0], em_cima[0][1] if all(p for _b, p in em_cima) else "") if em_cima else (None, "")


def _no_requadro(nova, antigas) -> tuple:
    """Como `_no_lugar`, para as barras do requadro do piso: em planta, porque o eixo desce com a altura do perfil; `antigas`: [(barra, perfil de origem, se tem o nome
    da `nova`)]. A de mesmo nome é a mesma peça do vão, onde quer que ele esteja; sem ela, a que estava no lugar."""
    if mesmas := [(b, b.perfil if origem and b.perfil != origem else "") for b, origem, mesma in antigas if mesma]:
        return mesmas[0]

    def em_planta(b):
        return replace(b, inicio=(*b.inicio[:2], 0.0), fim=(*b.fim[:2], 0.0))
    no_nivel = [(b, origem) for b, origem, _k in antigas if abs(b.inicio[2] - nova.inicio[2]) < 1.0]
    achada, trocado = _no_lugar(em_planta(nova), [(em_planta(b), origem) for b, origem in no_nivel])
    return (next(b for b, _o in no_nivel if b.id == achada.id), trocado) if achada is not None else (None, "")


def _cargas_da_macro(edificio, origem, c: ConjuntoMetalico) -> dict[str, dict[str, float]]:
    """{id da barra: as cargas que a macro lhe deu}, para achar as postas à mão. `origem`: o edifício de antes do comando, onde o vão ainda está no lugar velho. A macro que
    nasceu numa cópia só está em `edificio`; o vão copiado sem as terças dele já está noutro lugar e perde a carga posta à mão. Mudados os parâmetros, valem as cargas novas."""
    da_origem = next((x for x in origem.conjuntos_metalicos if x.id == c.id), None)
    if da_origem is None:
        daqui = next((x for x in edificio.conjuntos_metalicos if x.id == c.id), None)
        if daqui is None or c.tipo == ABRIR and {t.id for t in _tercas_com(edificio, c)} & {x.id for x in origem.conjuntos_metalicos}:
            return {}
        origem, da_origem = edificio, daqui
    if conferir(c.tipo, da_origem.parametros) != conferir(c.tipo, c.parametros):
        return {}
    c, antigas = da_origem, {b.id: b for b in origem.barras_metalicas}
    try:
        feitas = gerar(c, antigas.values(), **entorno(origem))
    except ConjuntoInvalido:
        return {}
    # o pedaço que já não existe tinha a carga da linha dele
    achadas = {i: feitas.get(chave) or feitas.get(chave.rstrip("bcdefghij")) for chave, i in c.barras.items() if i in antigas}
    return {i: {k: getattr(b, k) for k in ("carga_permanente", "carga_variavel")} for i, b in achadas.items() if b is not None}


def _no_meio(antiga, nova) -> bool:
    """Se o meio da barra antiga está na nova."""
    m = tuple((a + b) / 2 for a, b in zip(antiga.inicio, antiga.fim))
    return antiga.funcao == nova.funcao and math.dist(nova.inicio, m) + math.dist(m, nova.fim) <= nova.comprimento + 1e-4


def _aberturas_da_parede(edificio, fechamento) -> list[tuple]:
    """O que a parede vê de cada abertura, para saber se tem de se refazer."""
    from estructo.modelo import aberturas_metalicas as ma
    return sorted((v.nome, *ma.lugar(fechamento, v), v.inteira, v.v["perfil_inteira"] if v.inteira else "")
                  for v in ma.vaos(x for x in edificio.conjuntos_metalicos if x.tipo == ABERTURA) if ma.na_macro(fechamento, v))


def _vaos_das_tercas(edificio, tercas) -> list[tuple]:
    """O que a macro de terças vê de cada abertura da cobertura, para saber se tem de se refazer."""
    from estructo.modelo import aberturas_cobertura as ac
    return sorted((x.nome, *(round(y, 3) + 0.0 for y in (x.t0, x.t1, x.s0, x.s1))) for x in ac.do_edificio(edificio) if x.tercas == tercas.id)


def _ajustar_coberturas(edificio, dif):
    """AS.9d: o mesmo que `ajustar_paredes`, nas terças em que uma abertura da cobertura entrou ou saiu. Apagadas as terças, a abertura sai junto."""
    from estructo.modelo import comandos as cm
    mexidos = [x for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo == "ConjuntoMetalico" for x in (e.objeto, e.antes, e.depois) if x is not None]
    if not any(x.tipo in (ABRIR, TERCAS) for x in mexidos) or not any(x.tipo == ABRIR for x in (*edificio.conjuntos_metalicos, *mexidos)):
        return dif
    depois = copy.deepcopy(edificio)
    cm.aplicar(depois, dif)
    barras = {b.id for b in depois.barras_metalicas}
    antes = {x.id: x for x in edificio.conjuntos_metalicos}
    try:
        for x in [x for x in depois.conjuntos_metalicos if x.tipo == ABRIR and not _tercas_com(depois, x)]:
            tinha = _tercas_com(edificio, antes[x.id]) if x.id in antes else []
            if not tinha or any(t.id in {y.id for y in depois.conjuntos_metalicos} for t in tinha):
                raise cm.ComandoRecusado(f"{x.nome} ficaria fora das terças; leve as terças junto ou escolha outro lugar nelas")
            if not any(barras.intersection(t.barras.values()) for t in tinha):          # soltas da macro, as terças ficam como estão, com o vão
                cm.aplicar(depois, cm.apagar.__wrapped__(depois, [*(i for i in x.barras.values() if i in barras), x.id]))
        soltas = [x for i, x in antes.items() if x.tipo == ABRIR and all(y.id != i for y in depois.conjuntos_metalicos) and barras.intersection(x.barras.values())]
        ficam = {t.id for x in soltas for t in _tercas_com(edificio, x)}
        for ident in [x.id for x in depois.conjuntos_metalicos if x.tipo == TERCAS and x.id not in ficam]:
            tercas = next(x for x in depois.conjuntos_metalicos if x.id == ident)
            if (_vaos_das_tercas(edificio, antes[ident]) if ident in antes else []) != _vaos_das_tercas(depois, tercas):
                cm.aplicar(depois, lancar(depois, tercas, manter_perfis=True, origem=edificio))
    except cm.ComandoRecusado:
        if not dif.apagados:
            raise
        return dif                                           # apagar nunca se recusa por causa das terças
    return cm.diferenca_entre(edificio, depois, dif.descricao)


def _ajustar_pisos(edificio, dif):
    """AS.9s: movida, copiada ou apagada uma abertura do piso, os requadros se refazem de viga a viga no lugar novo."""
    from estructo.modelo import comandos as cm
    mexidos = [x for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo == "ConjuntoMetalico" for x in (e.objeto, e.antes, e.depois) if x is not None]
    if not any(x.tipo == VAZAR for x in mexidos):
        return dif
    depois = copy.deepcopy(edificio)
    cm.aplicar(depois, dif)
    vivas = {b.id for b in depois.barras_metalicas}
    existem = {x.id for x in depois.conjuntos_metalicos}
    if any(x.id not in existem and vivas.intersection(x.barras.values()) for x in mexidos):          # soltas da macro, as barras ficam como estão
        return dif
    for ident in [x.id for x in depois.conjuntos_metalicos if x.tipo == VAZAR]:
        try:
            cm.aplicar(depois, lancar(depois, next(x for x in depois.conjuntos_metalicos if x.id == ident), manter_perfis=True))
        except cm.ComandoRecusado:
            if any(x.id == ident for x in mexidos) and not dif.apagados:
                raise                                        # a que não mexeu e já não valia continua com o aviso dela
    return cm.diferenca_entre(edificio, depois, dif.descricao)


def ajustar_paredes(edificio, dif):
    """A diferença `dif` (apagar, mover, copiar, girar, espelhar) com as paredes e as terças refeitas onde uma abertura entrou ou saiu. Apagado o fechamento, as
    aberturas dele saem junto."""
    from estructo.modelo import comandos as cm
    dif = _ajustar_pisos(edificio, _ajustar_coberturas(edificio, dif))
    mexidos = [x for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo == "ConjuntoMetalico" for x in (e.objeto, e.antes, e.depois) if x is not None]
    if not any(x.tipo in (ABERTURA, FECHAMENTO) for x in mexidos) or \
            not any(x.tipo == ABERTURA for x in (*edificio.conjuntos_metalicos, *mexidos)):
        return dif
    depois = copy.deepcopy(edificio)
    cm.aplicar(depois, dif)
    ficaram, barras = {x.id for x in depois.conjuntos_metalicos}, {b.id for b in depois.barras_metalicas}

    def soltas(x) -> bool:
        """A macro saiu e as barras ficaram."""
        return x.id not in ficaram and bool(barras.intersection(x.barras.values()))
    try:
        for x in [x for x in depois.conjuntos_metalicos if x.tipo == ABERTURA and not _paredes_com(depois, x)]:
            velha = next((y for y in edificio.conjuntos_metalicos if y.id == x.id), None)
            tinha = _paredes_com(edificio, velha) if velha is not None else []
            if not tinha or any(p.id in ficaram for p in tinha):
                raise cm.ComandoRecusado(f"{x.nome} ficaria fora da parede do fechamento; leve a parede junto ou escolha outro lugar nela")
            if not any(soltas(p) for p in tinha):
                cm.aplicar(depois, cm.apagar.__wrapped__(depois, [*(i for i in x.barras.values() if i in barras), x.id]))
        abertas = [x for x in edificio.conjuntos_metalicos if x.tipo == ABERTURA and soltas(x)]
        antes = {x.id: x for x in edificio.conjuntos_metalicos if x.tipo == FECHAMENTO}
        for ident in [x.id for x in depois.conjuntos_metalicos if x.tipo == FECHAMENTO]:
            parede = next(x for x in depois.conjuntos_metalicos if x.id == ident)
            if ident in antes and _aberturas_da_parede(edificio, antes[ident]) == _aberturas_da_parede(depois, parede) or \
                    any(p.id == ident for x in abertas for p in _paredes_com(edificio, x)):
                continue
            cm.aplicar(depois, lancar(depois, parede, manter_perfis=True))
    except cm.ComandoRecusado:
        if not dif.apagados:
            raise
        return dif                                           # apagar nunca se recusa por causa da parede
    return cm.diferenca_entre(edificio, depois, dif.descricao)


def lancar(edificio, conjunto: ConjuntoMetalico, manter_perfis: bool = False, origem=None):
    """A diferença que cria a macro com as barras dela ou, se ela já está no edifício, que a refaz com os parâmetros dados. Barra igual a uma
    que já existe no lugar não entra de novo. As macros apoiadas nas barras que mudaram se refazem junto. O fechamento e a abertura refeitos por
    causa de outra peça (ou com `manter_perfis`) guardam o perfil trocado à mão no mesmo lugar. `origem`: o edifício de antes, quando `edificio` já traz a mudança (`_ajustar_coberturas`)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import encosto_longarinas as el
    conjunto = copy.deepcopy(conjunto)
    if conjunto.tipo in SEM_BARRAS:
        return _lancar_chapas(edificio, conjunto)
    antigas = {b.id: b for b in edificio.barras_metalicas}
    agora = dict(antigas)                                 # id → barra depois do comando
    do_edificio = entorno(edificio)
    trocados: dict[str, ConjuntoMetalico] = {}

    def refazer(c: ConjuntoMetalico, manter: bool = False) -> None:
        do_edificio["aberturas"] = [x for x in {**{x.id: x for x in edificio.conjuntos_metalicos}, conjunto.id: conjunto, **trocados}.values()
                                    if x.tipo == ABERTURA]
        do_edificio["grupos"] = [set(trocados.get(x.id, x).barras.values()) for x in edificio.conjuntos_metalicos if x.tipo == TERCAS]
        do_edificio["paredes"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos if x.tipo == FECHAMENTO]
        do_edificio["tercas"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos if x.tipo == TERCAS]
        do_edificio["abertos"] = [x for x in {**{x.id: x for x in edificio.conjuntos_metalicos}, conjunto.id: conjunto, **trocados}.values() if x.tipo == ABRIR]
        if c.tipo == VAZAR:                               # AS.9s: a área e as vigas do edifício, com as barras e as aberturas de agora
            do_edificio["edificio"] = copy.copy(edificio)
            do_edificio["edificio"].barras_metalicas = list(agora.values())
            do_edificio["edificio"].conjuntos_metalicos = list({**{x.id: x for x in edificio.conjuntos_metalicos}, conjunto.id: conjunto, **trocados}.values())
        feitas = gerar(c, agora.values(), **do_edificio)
        meus = set(c.barras.values())
        nomes = {b.nome for i, b in agora.items() if i not in meus}
        ocupados = {_lugar(b) for i, b in agora.items() if i not in meus}
        novas: dict[str, str] = {}
        c.fora = el.lados(c, agora.values(), do_edificio["secoes"]) if el.por_fora(c) else ""
        de_antes = next((x for x in edificio.conjuntos_metalicos if x.id == c.id), c)
        # MET.32: a posição dada às barras fica; a barra nova segue a das que já estavam, se for uma só
        # AS.9e: na parede com a longarina por fora, quem dá a posição é a macro; de volta ao eixo, ela se desfaz
        da_macro = el.manda(c, do_edificio["paredes"]) or el.manda(de_antes, edificio.conjuntos_metalicos)
        # AS.9o: a escora sob a calha desce com a altura da terça e a dela, e não serve de exemplo para as terças
        posicoes = {bm.posicao_de(antigas[i])[:4] for i in meus if i in antigas and not da_macro and not _e_escora(c.tipo, antigas[i])}
        comum = dict(zip(bm.POSICAO, posicoes.pop())) if len(posicoes) == 1 else {}
        iguais = [(antigas[i], _perfil_de_origem(de_antes, k)) for k, i in de_antes.barras.items() if i in antigas] if manter else ()
        # AS.9d: a carga posta à mão numa terça ou travessa fica, quando a macro se refaz por causa de um vão
        da_macro_antes = _cargas_da_macro(edificio, origem or edificio, c) if manter and c.tipo in (TERCAS, ABRIR) else {}
        for chave, b in feitas.items():
            if _lugar(b) in ocupados:
                continue
            if c.tipo == VAZAR:
                velha, trocado = _no_requadro(b, [(antigas[i], _perfil_de_origem(de_antes, k), k == chave) for k, i in de_antes.barras.items()
                                                      if i in antigas and i not in novas.values() and (k == chave or k not in feitas)])
                if velha is not None:                     # AS.9s: a macro não dá carga; a que está na barra foi posta à mão
                    b.carga_permanente, b.carga_variavel = velha.carga_permanente, velha.carga_variavel
                if trocado and manter:
                    da_origem, b.perfil = b.perfil, trocado
                    bm.manter_a_face_de_cima(b, da_origem)
            else:
                velha, trocado = _no_lugar(b, iguais) if manter else (antigas.get(c.barras.get(chave, "")), "")
                b.perfil = trocado or b.perfil
            b.grupo_perfil = velha.grupo_perfil if velha is not None else ""        # MET.21h: refazer a macro não desfaz o grupo
            if da_macro_antes:
                dali = [antigas[i] for i in da_macro_antes if i in antigas and _no_meio(antigas[i], b)] or [velha] * (velha is not None and velha.id in da_macro_antes)
                for campo in ("carga_permanente", "carga_variavel"):
                    a_mao = max((getattr(x, campo) - da_macro_antes[x.id][campo] for x in dali), key=abs, default=0.0)
                    setattr(b, campo, round(getattr(b, campo) + a_mao, 6) + 0.0)
            # a longarina que a abertura parte em duas dá o id a um pedaço só
            b.id, b.revisao = (velha.id, velha.revisao) if velha is not None and velha.id not in novas.values() else (b.id, 0)
            for campo, valor in ({} if da_macro or _e_escora(c.tipo, b) else {k: getattr(velha, k) for k in bm.POSICAO} if velha is not None else comum).items():
                setattr(b, campo, valor)
            b.nome = _nome_da_barra(c.nome, chave)
            while b.nome in nomes:
                b.nome += "'"
            novas[chave] = b.id
        if not novas and c.tipo != VAZAR:
            raise ConjuntoInvalido("todas as barras desta macro já existem no lugar")
        el.aplicar(c, {k: feitas[k] for k in novas}, do_edificio["paredes"], agora.values(), do_edificio["secoes"])     # com os perfis trocados à mão
        for i in meus - set(novas.values()):
            agora.pop(i, None)
        agora.update((feitas[k].id, feitas[k]) for k in novas)
        c.barras = novas
        trocados[c.id] = c
    try:
        conjunto.parametros = conferir(conjunto.tipo, conjunto.parametros)
        if conjunto.tipo == ABERTURA:                     # primeiro a parede, que se abre para ela, e a de onde ela saiu
            for parede in _paredes_com(edificio, conjunto, *(c for c in edificio.conjuntos_metalicos if c.id == conjunto.id)):
                refazer(copy.deepcopy(parede), True)
        if conjunto.tipo == ABRIR:                        # AS.9d: primeiro as terças em que ela cai, e as de onde ela saiu
            for tercas in _tercas_com(edificio, conjunto, *(c for c in edificio.conjuntos_metalicos if c.id == conjunto.id)):
                refazer(copy.deepcopy(tercas), True)
        refazer(conjunto, manter_perfis)
        for outro in sorted(edificio.conjuntos_metalicos, key=lambda c: (c.tipo in ENCOSTAM, c.tipo == ABERTURA, c.tipo == COBERTURA, c.tipo != ABRIR)):
            if outro.id in trocados or outro.tipo in SEM_BARRAS:
                continue
            if outro.tipo == ABERTURA:
                mudou = any(p.id in trocados for p in _paredes_com(edificio, outro))
            elif outro.tipo == ABRIR:
                mudou = any(c.id in trocados for c in _tercas_com(edificio, outro))
            elif outro.tipo == VAZAR:                     # AS.9s: dois vãos próximos contam como um só e mudam o que o outro pede
                mudou = conjunto.tipo == VAZAR
            elif outro.tipo in ENCOSTAM:
                minhas = set(outro.barras.values())
                sairam = [b for i, b in antigas.items() if i not in minhas and (i not in agora or _lugar(agora[i]) != _lugar(b))]
                mudou = _encosta([antigas[i] for i in minhas if i in antigas], sairam) or \
                    conjunto.tipo == ABRIR and outro.tipo == CORRENTES and any(set(outro.base) & set(c.barras.values()) for c in trocados.values() if c.tipo == TERCAS)
            else:
                mudou = any(antigas.get(i) != agora.get(i) for i in outro.base)
                if not mudou and outro.tipo == COBERTURA and any(c.tipo == TERCAS for c in trocados.values()):
                    # o X acompanha a terça de cima quando ela sai da cumeeira ou volta para ela
                    antes, depois = (_apoios_do_x(porticos(x.values(), outro.base, do_edificio["pilares"]), x.values()) for x in (antigas, agora))
                    mudou = antes != depois
            if mudou:
                refazer(copy.deepcopy(outro), outro.tipo in (FECHAMENTO, ABERTURA, ABRIR, VAZAR))
        if do_edificio["aberturas"]:
            from estructo.modelo import aberturas_metalicas as ma
            ma.conferir_apoios([agora[i] for c in trocados.values() if c.tipo in (FECHAMENTO, ABERTURA) for i in c.barras.values()], agora.values(),
                               do_edificio)
    except ConjuntoInvalido as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    existentes = {c.id: c for c in edificio.conjuntos_metalicos}
    novo = conjunto.id not in existentes
    criados = [cm.Entrada(b.id, "BarraMetalica", "", len(antigas) + k, b)
               for k, b in enumerate(b for i, b in agora.items() if i not in antigas)]
    if novo:
        criados.append(cm.Entrada(conjunto.id, "ConjuntoMetalico", "", len(existentes), conjunto))
    alterados = [cm.Entrada(i, "BarraMetalica", "", antes=copy.deepcopy(antigas[i]), depois=b)
                 for i, b in agora.items() if i in antigas and b != antigas[i]]
    alterados += [cm.Entrada(i, "ConjuntoMetalico", "", antes=copy.deepcopy(existentes[i]), depois=c)
                  for i, c in trocados.items() if i in existentes and c != existentes[i]]
    if conjunto.tipo == PILAR and not novo:                  # menos repetições: a fundação das que saíram fica sem pilar
        sairam = {f"{conjunto.id}|{r + 1}" for r in range(conjunto.parametros["quantidade"], existentes[conjunto.id].parametros.get("quantidade", 1))}
        alterados += [cm.Entrada(f.id, t, p, antes=copy.deepcopy(f), depois=d) for p, t, f, d in fundacoes_sem(edificio, sairam)]
    apagados = [cm.Entrada(b.id, "BarraMetalica", "", k, b) for k, b in enumerate(edificio.barras_metalicas) if b.id not in agora]
    return cm.Diferenca(f"{'Criar' if novo else 'Alterar'} {conjunto.nome}", edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                        apagados=tuple(apagados))


def _lancar_chapas(edificio, conjunto: ConjuntoMetalico):
    """AS.9a: a telha ou o painel não cria barras. Com «Trocar pelo peso do produto», as barras das terças, ou da parede e das aberturas dela,
    recebem só a carga nova: perfil, posição e o mais mudado à mão ficam."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import fechamentos as fc
    try:
        conjunto.parametros = conferir(conjunto.tipo, conjunto.parametros)
        peso = round(fc.paginar(edificio, conjunto).peso, 4)
    except ConjuntoInvalido as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    novo = all(c.id != conjunto.id for c in edificio.conjuntos_metalicos)
    depois = copy.deepcopy(edificio)
    if conjunto.parametros.get("carga") == TROCAR:
        trocar = [m for m in fc.macros_com_peso(edificio, conjunto) if {**padroes(m.tipo), **m.parametros}["permanente"] != peso]
        refeito = copy.deepcopy(edificio) if trocar else depois
        for m in trocar:
            m = copy.deepcopy(next(c for c in refeito.conjuntos_metalicos if c.id == m.id))
            m.parametros["permanente"] = peso
            cm.aplicar(refeito, lancar(refeito, m, manter_perfis=True))
        cargas = {b.id: b.carga_permanente for b in refeito.barras_metalicas}
        from estructo.modelo import aberturas_cobertura as ac
        com_vao = {x.id for x in ac.do_edificio(edificio) if any(x.tercas == m.id for m in trocar)}                  # AS.9d: a travessa também leva a telha
        minhas = {i for m in (*trocar, *(c for c in edificio.conjuntos_metalicos if c.id in com_vao)) for i in m.barras.values()}
        for b in depois.barras_metalicas:
            if b.id in minhas:
                b.carga_permanente = cargas.get(b.id, b.carga_permanente)
        for c in depois.conjuntos_metalicos:
            if any(c.id == m.id for m in trocar):
                c.parametros["permanente"] = peso
    lista = depois.conjuntos_metalicos
    if novo:
        lista.append(conjunto)
    else:
        lista[next(k for k, c in enumerate(lista) if c.id == conjunto.id)] = conjunto
    return cm.diferenca_entre(edificio, depois, f"{'Criar' if novo else 'Alterar'} {conjunto.nome}")


def transladar(c: ConjuntoMetalico, dx: float, dy: float) -> None:
    c.pontos = [(p[0] + dx, p[1] + dy, p[2]) for p in c.pontos]


def transformar_em_planta(c: ConjuntoMetalico, ponto) -> None:
    o = ponto((0.0, 0.0))
    c.pontos = [(*ponto(p[:2]), p[2]) for p in c.pontos]
    for nome in ("u", "normal"):
        w = getattr(c, nome)
        q = ponto(w[:2])
        setattr(c, nome, (q[0] - o[0], q[1] - o[1], w[2]))


def construir_conjunto(dados: dict, construir) -> ConjuntoMetalico:
    dados = {**dados, **{k: tuple(dados[k]) for k in ("u", "normal") if isinstance(dados.get(k), list)}}
    if isinstance(dados.get("pontos"), list):
        dados["pontos"] = [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]
    if dados.get("tipo") == FECHAMENTO and isinstance(dados.get("parametros"), dict):       # AS.9e: a parede de antes fica como estava
        dados["parametros"] = {"encosto": NO_EIXO, **dados["parametros"]}
    if dados.get("tipo") == TERCAS and isinstance(dados.get("parametros"), dict):          # AS.9n e AS.9o: antes havia uma só na cumeeira e na calha
        dados["parametros"] = {"cumeeira": UMA, "aberta": MESMO_LADO, "calha": UMA, **dados["parametros"]}
    if dados.get("tipo") == AREA and isinstance(dados.get("parametros"), dict):            # AS.9f: a área de antes não levava carga
        dados["parametros"] = {"leva_carga": False, **dados["parametros"]}
    return construir(ConjuntoMetalico, dados, "macro")


def validar_conjuntos(conjuntos) -> list[str]:
    erros, vistos = [], set()
    for c in conjuntos:
        nome = c.nome if isinstance(c.nome, str) and c.nome.strip() else "Macro sem nome"
        if nome in vistos:
            erros.append(f"duas macros com o nome {nome}.")
        vistos.add(nome)
        if c.tipo not in TIPOS:
            erros.append(f"{nome}: tipo de macro desconhecido.")
        elif not all(isinstance(p, tuple) and len(p) == 3 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in p)
                     for p in (*c.pontos, c.u, c.normal)):
            erros.append(f"{nome}: pontos inválidos.")
    return erros
