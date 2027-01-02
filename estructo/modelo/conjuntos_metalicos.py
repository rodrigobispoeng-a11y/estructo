"""Macros da estrutura metálica (MET.20d, pedido do Eng. Rodrigo de 25/12/2026): tesoura de cobertura, terças, contraventamento da
cobertura e vertical, pilar treliçado. Sem Qt.

Como o elemento estrutural do Advance Steel: a macro cria as barras e fica no edifício com os pontos e os parâmetros que as geraram.
Mudar um parâmetro refaz as barras dela no lugar, com os mesmos ids; soltar a macro deixa só as barras. As terças e o contraventamento da
cobertura guardam em que barras se apoiam e se refazem quando a tesoura delas muda. As linhas de corrente, o fechamento e as mãos-francesas
(MET.20e, geometria em `macros_secundarias`) se refazem quando muda de lugar uma barra em que encostam.
"""
from __future__ import annotations

import copy
import functools
import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import NamedTuple

from estructo.aco.vibracao_piso import DIVISORIAS, SEM_USO, USOS
from estructo.geometria import poligonos as pg
from estructo.modelo import arcos
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import trelicas_cobertura as tr
from estructo.modelo.cargas_3d import da_barra_no_lugar
from estructo.modelo.elementos import _novo_id
from estructo.modelo.pecas_soldadas import GRADES, MADEIRAS, XADREZ

Ponto3 = tuple[float, float, float]
TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR = ("Tesoura", "Terças", "Contraventamento da cobertura", "Contraventamento vertical",
                                               "Pilar treliçado")
CORRENTES, FECHAMENTO, MAOS, ABERTURA = "Linhas de corrente", "Fechamento", "Mãos-francesas", "Porta ou janela"
COBRIR, REVESTIR, AREA = "Telhas da cobertura", "Telhas e painéis da parede", "Steel deck e painéis"          # AS.9a
ABRIR = "Abertura na cobertura"           # AS.9d
VAZAR = "Abertura no piso"                # AS.9s: no steel deck e nos painéis; pode não ter barra nenhuma
CALHAR, RUFAR = "Calha", "Rufo ou cumeeira"       # AS.9z4, em `arremates_da_agua`: nas bordas das águas escolhidas; quem monta as peças é a telha
DE_AGUA = (CALHAR, RUFAR)
SEM_BARRAS = (COBRIR, REVESTIR, AREA)                   # as chapas saem de `fechamentos`, do modelo de agora
ESCADA, GUARDA_CORPO = "Escada", "Guarda-corpo"             # AS.5, geometria em `macros_escada` e `macros_guarda_corpo`
PISO = "Piso metálico"                        # AS.6, geometria em `macros_piso`: chapas, parafusos e soldas; barra, só a nervura de cantoneira e o requadro
MARINHEIRO = "Escada marinheiro"                            # AS.10, em `macros_marinheiro`
HELICOIDAL = "Escada helicoidal"                            # AS.10b, em `macros_helicoidal`
ESCADA_LU = "Escada em L ou U"                              # AS.11, em `macros_escada_giro`
ESCADA_CENTRAL = "Escada de longarina central"               # AS.11d, em `macros_escada_central`
TIPOS = (TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR, CORRENTES, FECHAMENTO, MAOS, ABERTURA, ABRIR, *SEM_BARRAS, *DE_AGUA, VAZAR, ESCADA, GUARDA_CORPO, MARINHEIRO,
         HELICOIDAL, PISO, ESCADA_LU, ESCADA_CENTRAL)
PREFIXOS = {TESOURA: "TS", TERCAS: "TR", COBERTURA: "CC", VERTICAL: "CV", PILAR: "PT", CORRENTES: "LC", FECHAMENTO: "FE", MAOS: "MF", ABERTURA: "AB", ABRIR: "AC",
            COBRIR: "TL", REVESTIR: "TP", AREA: "PN", CALHAR: "CA", RUFAR: "RF", VAZAR: "AP", ESCADA: "ES", GUARDA_CORPO: "GC", MARINHEIRO: "EM", HELICOIDAL: "EH", PISO: "PM", ESCADA_LU: "EL", ESCADA_CENTRAL: "EV"}
POR_BARRAS = (TERCAS, COBERTURA, CORRENTES, MAOS, COBRIR, REVESTIR, *DE_AGUA, GUARDA_CORPO)         # apoiam-se em barras escolhidas, não em pontos
COM_EIXOS = (TERCAS, COBERTURA, MAOS, TESOURA, PILAR, VERTICAL)       # guardam os giros e espelhos da planta em `eixos`
POR_CANTOS = (VERTICAL, FECHAMENTO, ABERTURA, ABRIR, AREA, VAZAR, PISO)           # os quatro cantos do painel
DAO_CARGA = (TERCAS, ABRIR, FECHAMENTO, ABERTURA)              # as que põem nas barras a carga da telha
ENCOSTAM = (CORRENTES, FECHAMENTO, MAOS, ABERTURA, ABRIR)      # refazem-se por último, quando muda de lugar uma barra em que encostam
APOIAM = ("Viga de cobertura", "Banzo", "Barra")          # funções das barras que recebem terça
MAXIMO_DE_BARRAS = 5000
PERTO = 0.02                                  # m: o mesmo ponto
PERTO_DA_BASE = 0.05       # m: o pé do pilar treliçado a até isto do nível mais baixo é base
DE_PE = 0.99               # seno da inclinação: o que conta como peça de prumo
VAO_DA_CUMEEIRA = 1.0        # m: duas terças de cumeeira a menos disto fecham-se pela cumeeira, sem chapa entre elas
PERTO_DA_CUMEEIRA, MINIMA_ENTRE_TERCAS = 0.05, 0.20                                 # m
SOB_A_CALHA = 0.02           # m: folga da escora ao plano de baixo das terças
MINIMA = 0.05                                 # m: altura em que os dois banzos já se encontraram

DUAS_AGUAS, UMA_AGUA, PARALELOS, ARCO = "Duas águas", "Uma água", "Banzos paralelos", "Arco"
ARCO_CURVO = "Arco de banzo curvo"           # AS.4o: os nós são os do arco, com o banzo calandrado no lugar das barras retas entre eles
CONTORNOS = {DUAS_AGUAS: tr.DUAS_AGUAS, UMA_AGUA: tr.UMA_AGUA, PARALELOS: tr.PARALELOS, ARCO: tr.ARCO, ARCO_CURVO: tr.ARCO}
EM_ARCO = (ARCO, ARCO_CURVO)
_BANZO_RETO = (("contorno", tuple(c for c in CONTORNOS if c != ARCO_CURVO)),)
_BANZO_CURVO = (("contorno", (ARCO_CURVO,)),)
ALMAS = tuple(dict.fromkeys(alma for alma, _c in tr.TIPOS.values()))
AUTOMATICA = "Automática"
ENGASTADO, SEM_MONTANTE = "Engastado embaixo", "Sem montante"
RETO, PARALELO = "Reto", "Paralelo ao superior"
IGUAL = "Igual à dos outros"
BIAPOIADAS, CONTINUAS, COM_TRANSPASSE = "Biapoiadas", "Contínuas", "Contínuas com transpasse"
NOS, ESPACAMENTO = "Nos nós da treliça", "Por espaçamento"
DUAS, UMA = "Uma de cada lado", "Uma só, na linha dela"
PARA_A_CUMEEIRA, MESMO_LADO = "Para a cumeeira, simétricas", "Todas para o mesmo lado"             # AS.9n: as terças na cumeeira
X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO = "X só à tração", "X à tração e à compressão", "Diagonal simples", "V invertido"
TODOS, EXTREMOS, LISTA = "Todos", "Primeiro e último", "Escolher"
DUAS_EM_U, UMA_CANTONEIRA = "Duas, em U por dentro dos banzos", "Uma"
DUAS_DE_COSTAS = "Duas de costas, com chapas de nó"                                # MET.37e
DUAS_NAS_ABAS = "Duas, em U, com chapas de nó nas abas do banzo"                   # MET.37f
COMO_A_ABA = "Como a aba do banzo"
CHAPAS_NAS_ABAS = (4.75, 6.3, 8.0, 9.5, 12.5, 16.0)                                # mm
ZIGUE, MONTANTES, TRAVESSAS = "Zigue-zague", "Travessas e diagonais", "Só travessas"
NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA = "Junto à cumeeira", "Na cumeeira e no beiral", "Sem inclinadas"
DOIS_LADOS, UM_LADO = "Dos dois lados", "De um lado só"
FOLHA_EM_PE, FOLHA_NOS_LADOS, SEM_FOLHA = "Em cima e embaixo", "Nos lados", "Vão sem folha"
ATE_AS_VIZINHAS, INTEIRAS = "Entre as longarinas vizinhas", "Do pé ao alto da parede"
PELOS_PONTOS, PELO_PISO = "Pelos dois pontos", "Pelo piso do degrau"
ATE_O_PONTO, PELA_ALTURA = "Até o segundo ponto", "Uma altura dada"
AUTOMATICO, SEM_PATAMAR = "Automático", "Sem patamar"
NO_CENTRO, NA_ESQUERDA, NA_DIREITA = "No centro", "À esquerda da escada", "À direita da escada"
DE_CHAPA, DE_GRADE = "Chapa", "Grade"
DOBRADO, DE_MADEIRA = "Chapa dobrada com espelho", "Madeira"          # AS.11c
DOBRADO_EM_U, DOBRADO_EM_Z, BANDEJA = "Perfil U dobrado", "Chapa dobrada em Z", "Bandeja com concreto"                       # AS.11g
DE_UMA_CHAPA = (DOBRADO, DOBRADO_EM_U, DOBRADO_EM_Z, BANDEJA)
LISA, COM_RELEVO = "Lisa", "Xadrez"
DE_XADREZ, NA_HORIZONTAL, NA_VERTICAL = "Chapa xadrez", "Na horizontal da planta", "Na vertical da planta"
PECAS_IGUAIS, MEDIDA_E_SOBRA = "Peças iguais", "Medida cheia e sobra"
SEMPRE, SEM_REQUADRO = "Sempre", "Sem requadro"
SEM_NERVURA, BARRA_CHATA, CANTONEIRA = "Sem nervura", "Barra chata", "Cantoneira"
# AS.6b: as nervuras da chapa xadrez, da mais leve à mais pesada
CHATAS = tuple(f"{h} × {t} mm" for h, t in ((40, "4,75"), (50, "4,75"), (50, "6,3"), (60, "6,3"), (75, "6,3"), (75, "8"), (100, "8"), (100, "9,5")))
CANTONEIRAS = ('L 1.1/2" × 1/8"', 'L 1.3/4" × 1/8"', 'L 2" × 1/8"', 'L 2" × 3/16"', 'L 2.1/2" × 3/16"', 'L 2.1/2" × 1/4"', 'L 3" × 1/4"')
# AS.6c: os perfis do requadro da abertura, do mais leve ao mais pesado
REQUADROS = ("W 150 × 13,0", "W 200 × 15,0", "W 150 × 18,0", "W 200 × 19,3", "W 200 × 22,5", "W 200 × 26,6", "W 250 × 28,4", "W 310 × 32,7", "W 310 × 38,7")
PARAFUSADO, SOLDADO = "Parafusado", "Soldado"
COM_CANTONEIRAS = "Cantoneiras"
PRENDER = {DE_CHAPA: (PARAFUSADO, SOLDADO, COM_CANTONEIRAS), DE_GRADE: (PARAFUSADO, SOLDADO, COM_CANTONEIRAS), DOBRADO: (SOLDADO, COM_CANTONEIRAS),
           DE_MADEIRA: (COM_CANTONEIRAS,), DOBRADO_EM_U: (PARAFUSADO, SOLDADO, COM_CANTONEIRAS), DOBRADO_EM_Z: (PARAFUSADO, SOLDADO, COM_CANTONEIRAS),
           BANDEJA: (SOLDADO, COM_CANTONEIRAS)}            # o que cabe em cada degrau
UMIDADES = ("1, até 12%", "2, até 15%", "3, até 18%", "4, acima de 18%")            # NBR 7190-1, a umidade da madeira em cada classe
CHUMBADO, SEM_CHAPA = "Placa chumbada", "Sem placa"
TRAVESSAS_, BALAUSTRES, ABERTO = "Travessas", "Balaústres", "Aberto"
EM_CIMA, COM_PLACA, NA_ALMA = "Soldado em cima", "Placa parafusada", "Na alma do U"
BORDAS_E_ABERTURAS, SO_BORDAS, SO_ABERTURAS = "Bordas livres e aberturas", "Só bordas livres", "Só aberturas"        # AS.6d
NA_ESCADA, SEM_CORRIMAO = "Nas longarinas de escada", "Sem"
A_DIREITA, A_ESQUERDA, NA_FRENTE, ATRAS = "À direita da linha", "À esquerda da linha", "Na frente da vista", "Atrás da vista"
NA_PAREDE, NO_PERFIL, COM_GAIOLA, SEM_GAIOLA = "Na parede", "No perfil", "Com gaiola", "Sem gaiola"
CONCRETO, ALVENARIA = "Concreto", "Alvenaria"
IGUAIS, OUTRAS = "Iguais às terças", "Escolher"
IGUAL_AO_BANZO, OUTRO_PERFIL = "Igual ao banzo", "Escolher"                        # MET.37d
PELA_LARGURA = "Pela largura do vão"                                                # AS.9s
NADA_NA_BORDA, PAREDE, GUARDA_CORPO_NA_BORDA = "Nada", "Parede", "Guarda-corpo"             # AS.9u5
BORDAS = ("borda_baixo", "borda_cima", "borda_esquerda", "borda_direita")
OUTRA_PAREDE = "Outra"
CENTRO, BANZO_1, BANZO_2 = "No centro", "No primeiro banzo", "No segundo banzo"
ANTI_HORARIO, HORARIO = "No sentido anti-horário", "No sentido horário"
LIVRE, PRESO = "Livre", "Preso de lado no piso de cima"
EM_L, EM_U, VIRA_A_ESQUERDA, VIRA_A_DIREITA = "Em L", "Em U", "À esquerda", "À direita"
DOIS_LANCES, TRES_LANCES = "Dois", "Três"                    # AS.11e
EM_PILARETES, NO_EDIFICIO = "Pilaretes", "No edifício"

POR_FORA, POR_DENTRO = "Por fora", "Por dentro"
POR_FORA_DO_PILAR, NO_EIXO = "Por fora dos pilares", "No eixo dos pilares"
SEM_CALHA, RETANGULAR, INCLINADA = "Sem calha", "Retangular", "Lado de fora inclinado"
SO_NA_TERCA, NA_TERCA_E_NA_PAREDE = "Só na terça", "Na terça e na parede"        # AS.9q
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
    base: list[str] = field(default_factory=list)            # ids das peças em que a macro se apoia
    parametros: dict = field(default_factory=dict)
    barras: dict[str, str] = field(default_factory=dict)     # chave da barra na macro → id
    revisao: int = 0
    id: str = field(default_factory=_novo_id)
    fora: str = ""           # AS.9e: na parede com a longarina por fora, "+" ou "-" de cada repetição: o lado de fora é o da `normal` ou o outro
    # AS.5: como nas ligações (MET.28), o que a macro cria além das barras e o que ela muda nelas
    criadas: dict[str, str] = field(default_factory=dict)    # chave na macro → id da chapa, do grupo de parafusos ou da solda
    cortes: list = field(default_factory=list)               # [(barra, A, B, n)]
    recortes: list = field(default_factory=list)             # [(barra, A, B, v0, v1, raio)]: as mesas das pontas do requadro (AS.6c)
    bocas: list = field(default_factory=list)                # [(tubo, A, O, eixo, raio)]: as travessas da helicoidal nos montantes (AS.11n)
    rasgos: list = field(default_factory=list)               # sempre vazios, como os de baixo: o par de `LigacaoMetalica`
    vazios: list = field(default_factory=list)
    desvios: list = field(default_factory=list)              # [(barra, ponta 0 ou 1, vetor)]
    # AS.6e: quantos `pontos` tem cada abertura do piso, depois dos quatro cantos dele: 2 no círculo (o centro e um ponto da borda) e 3 ou mais no
    # polígono. Vazio quando todas são retângulos de quatro
    aberturas: list[int] = field(default_factory=list)
    eixos: tuple = ()                         # os eixos x e y da planta levados pelos giros e espelhos desde o lançamento; vazio: nenhum (D-4242)
    # só na macro copiada junto com os pórticos dela: as barras dos pórticos de cada original e, por último, as da cópia (D-4244)
    copias: list[list[str]] = field(default_factory=list)
    croqui: dict = field(default_factory=dict)               # MET.44b: a treliça desenhada barra a barra (`croqui_trelica`); vazio: a dos parâmetros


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
    curvo: bool = False                       # AS.4o: só perfis que se curvam e se verificam curvos
    automatico: bool = False                  # MET.28: vazio (None; zero nos inteiros) deixa a macro escolher
    so_dado: bool = False                     # MET.36d: só aparece no painel com valor; quem o dá é o desenho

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
ATE_A_MESA, NA_MARCA = "Até a ponta da mesa", "Na linha marcada"               # AS.2z7: a borda da laje de steel deck
_NO_DECK = (("linha", (pr.DECK,)),)
_COM_USO = (*_NO_DECK, ("vibracao", tuple(USOS)))
SEM_TRANSLUCIDA, COM_TRANSLUCIDA = "Não", "Em faixas do beiral ao alto"                 # AS.9d
_NA_TELHA = (("linha", (pr.TELHA,)),)
_COM_FAIXAS = (*_NA_TELHA, ("translucida", (COM_TRANSLUCIDA,)))
_FIXACAO = (                                                               # AS.9t
    Parametro("parafusos", "Por telha em cada apoio", pr.POR_TELHA, minimo=2, maximo=13, grupo="Parafusos", se=(("linha", (pr.TELHA, pr.TERMICA)),),
              ajuda="Um em cada onda baixa é o máximo. O último processamento diz se bastam para a sucção do vento."),
    Parametro("parafuso_tracao", "Tração do parafuso", 0.0, "forca", minimo=0.0, maximo=200.0, casas=3, grupo="Parafusos", se=(("linha", (pr.TELHA, pr.TERMICA)),),
              ajuda="A de ruptura, nominal, do catálogo do parafuso; a conta divide por 2. Zero: não informada, e o relatório avisa."),
    Parametro("telha_ensaio", "Telha no parafuso (ensaio)", 0.0, "forca", minimo=0.0, maximo=200.0, casas=3, grupo="Parafusos",
              se=((("linha", "translucida"), (pr.TERMICA, COM_TRANSLUCIDA)), ("linha", (pr.TELHA, pr.TERMICA))),
              ajuda="A de ruptura, nominal, do fabricante da telha termoacústica ou translúcida; a norma só dá a da chapa de aço. Zero: não informada."))
_FLEXAO = Parametro("telha_carga", "Carga do catálogo", 0.0, "pressao", minimo=0.0, maximo=50.0, casas=2, grupo="Telha entre os apoios",    # AS.9v
                    se=((("linha", "translucida", "produto"), (pr.TERMICA, COM_TRANSLUCIDA, *pr.PELO_CATALOGO)), ("linha", (pr.TELHA, pr.TERMICA))),
                    ajuda="A sobrecarga admissível que o fabricante da telha termoacústica, translúcida ou de onda larga dá para o maior vão entre os apoios. O balanço é conferido por ela, como um vão de três vezes ele. Zero: não informada.")
PONTAS_LIVRES, NO_PE, PE_E_ALTO = "Livres", "Presa no pé", "Presas no pé e no alto"
_COM_CALHA = (("calha", (RETANGULAR, INCLINADA)),)
_NO_RINCAO = (("rincao", (RETANGULAR,)),)
_COM_AGUA = ((("calha", "rincao"), (RETANGULAR, INCLINADA)),)           # AS.9o: vale para a do beiral e para a de entre as águas
_COM_PINOS = (*_NO_DECK, ("viga_mista", (True,)))


def _na_borda(altura: float, ajuda: str) -> tuple[Parametro, ...]:
    """AS.9u5 (D-4043): o que há em cada lado do vão. Os lados são os da vista em que ele foi marcado."""
    from estructo.cargas.alvenarias import ALVENARIAS
    grupo, com_parede, com_guarda = "Na borda do vão", ((BORDAS, (PAREDE,)),), ((BORDAS, (GUARDA_CORPO_NA_BORDA,)),)
    lados = zip(BORDAS, ("Embaixo", "Em cima", "À esquerda", "À direita"))
    return (*(Parametro(k, rotulo, NADA_NA_BORDA, opcoes=(NADA_NA_BORDA, PAREDE, GUARDA_CORPO_NA_BORDA), grupo=grupo,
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
        Parametro("contorno", "Telhado", DUAS_AGUAS, opcoes=tuple(CONTORNOS), ajuda="Uma água sobe do primeiro para o segundo ponto. No arco o banzo é reto "
                  "entre os nós; no de banzo curvo, uma peça calandrada só."),
        Parametro("inclinacao", "Inclinação", 0.10, "adimensional", minimo=0.0, maximo=2.0, casas=1, unidade="%",
                  se=(("contorno", (DUAS_AGUAS, UMA_AGUA)),)),
        _medida("flecha", "Flecha do arco", 1.50, 0.05, 50.0, se=(("contorno", EM_ARCO),), ajuda="Subida do banzo superior do apoio ao meio do vão."),
        _medida("altura", "Altura no apoio", 0.50, maximo=20.0, ajuda="Entre os eixos dos dois banzos. Zero junta os banzos no apoio."),
        Parametro("inferior", "Banzo inferior", RETO, opcoes=(RETO, PARALELO), se=(("contorno", (DUAS_AGUAS, *EM_ARCO)),)),
        Parametro("trelicado", "Treliçado", "Pratt", opcoes=ALMAS,
                  ajuda="Na Pratt a carga para baixo traciona as diagonais; na Howe, comprime. A escolha muda com o telhado."),
        _medida("painel", "Painel de até", 1.50, 0.2, 20.0, se=(("trelicado", tuple(a for a in ALMAS if a != "Polonceau")),),
                ajuda="Entre os nós do banzo superior."),
        Parametro("apoio", "Pontos marcados", "Banzo inferior", opcoes=("Banzo inferior", "Banzo superior")),
        _medida("beiral", "Beiral", 0.0, maximo=10.0),
        Parametro("montante_apoio", "Montante no apoio", ENGASTADO, opcoes=(ENGASTADO, "Articulado", SEM_MONTANTE),
                  ajuda="Engastado continua o pilar até o banzo superior e segura a tesoura contra o tombamento. Sem montante: quando o pilar já sobe "
                        "até lá."),
        _perfil("banzo_superior", "Banzo superior", "U 150 × 60 × 3,00", se=_BANZO_RETO),
        _perfil("banzo_inferior", "Banzo inferior", "U 150 × 60 × 3,00", se=_BANZO_RETO),
        _perfil("superior_curvo", "Banzo superior", "TC 114,30 × 6,30", se=_BANZO_CURVO, curvo=True, ajuda="Perfil I ou tubo, os que o cálculo verifica curvos."),
        _perfil("inferior_do_curvo", "Banzo inferior", "TC 114,30 × 6,30", se=_BANZO_CURVO, curvo=True, ajuda="Perfil I ou tubo. Reto ou no mesmo arco do superior."),
        _perfil("montante", "Montantes", 'L 2" × 3/16"'),
        Parametro("perfil_apoio", "Perfil do montante no apoio", IGUAL_AO_BANZO, opcoes=(IGUAL_AO_BANZO, OUTRO_PERFIL), grupo="Perfis",
                  se=(*_BANZO_RETO, ("montante_apoio", (ENGASTADO, "Articulado"))),
                  ajuda="O do banzo superior. Em U deitado, abre para dentro da tesoura e o canto com cada banzo é chanfrado, na bissetriz dos dois."),
        _perfil("montante_do_apoio", "Montante no apoio", "W 150 × 22,5", se=(("montante_apoio", (ENGASTADO, "Articulado")), (("contorno", "perfil_apoio"), (ARCO_CURVO, OUTRO_PERFIL)))),
        _perfil("diagonal", "Diagonais", 'L 2" × 1/4"'),
        Parametro("alma", "Alma dos banzos", AUTOMATICA, opcoes=(AUTOMATICA, "De pé", "Deitada"), se=_BANZO_RETO, grupo="Perfis",
                  ajuda="Automática: o banzo em U fica deitado, com a alma para fora e as mesas para dentro da tesoura; os outros, de pé. No X e no K, todos de pé."),
        Parametro("cantoneiras", "Cantoneiras dos montantes e diagonais", DUAS_EM_U, opcoes=(DUAS_EM_U, DUAS_NAS_ABAS, DUAS_DE_COSTAS, UMA_CANTONEIRA), grupo="Perfis", se=(*_BANZO_RETO, ("alma", (AUTOMATICA, "Deitada"))),
                  ajuda="Em U, as duas encostam por dentro das mesas dos banzos em U deitados; com outro perfil ou com os banzos de larguras diferentes, fica uma. De costas, "
                        "cada nó recebe uma chapa (gusset), soldada no banzo e entre as duas cantoneiras. Com chapas nas abas, as duas ficam afastadas, em U, e cada nó recebe duas "
                        "chapas, uma no alinhamento de cada aba do banzo."),
        Parametro("chapa_de_no", "Chapas de nó, mm", "9,5", opcoes=tuple(f"{t:g}".replace(".", ",") for t in pf.CHAPAS_DA_DUPLA), grupo="Perfis",
                  se=(*_BANZO_RETO, ("alma", (AUTOMATICA, "Deitada")), ("cantoneiras", (DUAS_DE_COSTAS,))), ajuda="A espessura, igual ao afastamento entre as duas cantoneiras."),
        Parametro("chapa_nas_abas", "Chapas de nó, mm", COMO_A_ABA, opcoes=(COMO_A_ABA, *(f"{t:g}".replace(".", ",") for t in CHAPAS_NAS_ABAS)), grupo="Perfis",
                  se=(*_BANZO_RETO, ("alma", (AUTOMATICA, "Deitada")), ("cantoneiras", (DUAS_NAS_ABAS,))), ajuda="Como a aba: a primeira espessura de chapa que não é menor que a dela."),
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
        Parametro("chapa_extremo", "Chapa nos vãos extremos", IGUAL, opcoes=(IGUAL,), grupo="Perfis", se=(("apoio", (COM_TRANSPASSE,)),),
                  ajuda="O primeiro e o último vão com o mesmo perfil em chapa mais grossa: neles o momento costuma ser maior. Pede quatro pórticos ou mais."),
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
        _medida("afastar", "Afastar do pilar", 0.0, maximo=1.0, se=(("encosto", (POR_FORA_DO_PILAR,)),),
                ajuda="Da face do pilar à longarina. A telha segue. Zero encosta; o suporte da longarina, quando é maior, vale no lugar dela."),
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
        *_FIXACAO, _FLEXAO,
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
        Parametro("apoio", "Suporte preso", SO_NA_TERCA, opcoes=(SO_NA_TERCA, NA_TERCA_E_NA_PAREDE), grupo="Calha", se=_COM_CALHA,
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
        *_FIXACAO, _FLEXAO,
        Parametro("pontas", "Pontas da telha", PONTAS_LIVRES, opcoes=(PONTAS_LIVRES, NO_PE, PE_E_ALTO), grupo="Telha entre os apoios", se=_NA_TELHA,
                  ajuda="Fora das longarinas. Presa: parafusada numa cantoneira na mureta ou na viga, que não está no modelo. Livre: a telha passa em balanço."),
        _medida("rufo", "Aba dos arremates", 0.15, maximo=1.0, grupo="Arremates", ajuda="Nos cantos e em volta das portas e janelas, por fora e para dentro. "
                                                                                       "Zero não põe."), _CARGA),
    AREA: (
        *_produto(pr.NA_AREA, pr.DECK, "MF-75", "0,80 mm"),
        Parametro("sentido", "Sentido das chapas", ATRAVESSA, opcoes=(ATRAVESSA, HORIZONTAL_DA_VISTA, VERTICAL_DA_VISTA),
                  ajuda="De apoio a apoio: atravessa as vigas e barras que mais correm na área."),
        _medida("afastar", "Afastar do plano", 0.0, -5.0, 5.0, ajuda="Para cima no piso; para quem olha, na vista de pé."),
        Parametro("borda", "Borda sobre viga de aço", ATE_A_MESA, opcoes=(ATE_A_MESA, NA_MARCA), se=_NO_DECK,
                  ajuda="No lado livre marcado no eixo ou em cima da mesa da viga, a fôrma e a laje vão até a ponta de fora da mesa, onde fica a contenção do concreto."),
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
        Parametro("carga_concentrada", "Carga em qualquer ponto", 0.0, "forca", grupo="Carga concentrada", minimo=0.0, maximo=1000.0, casas=1, se=_NO_DECK,
                  ajuda="Uma por vez, na pior posição: verifica a laje e se soma às vigas de apoio e aos pilares de aço. Zero não verifica."),
        Parametro("contato_vao", "Contato, ao longo das nervuras", 0.10, "comprimento", grupo="Carga concentrada", minimo=0.02, maximo=2.0, casas=2, se=_NO_DECK),
        Parametro("contato_traves", "Contato, atravessando as nervuras", 0.10, "comprimento", grupo="Carga concentrada", minimo=0.02, maximo=2.0, casas=2, se=_NO_DECK),
        Parametro("contato_piso", "Espessura do piso sob a carga", 0.0, "comprimento", grupo="Carga concentrada", minimo=0.0, maximo=0.30, casas=2, se=_NO_DECK,
                  ajuda="Contrapiso e piso, que espalham a carga até a laje."),
        Parametro("carga_com_sobrecarga", "Junto com a sobrecarga", True, grupo="Carga concentrada", se=_NO_DECK,
                  ajuda="Desligue quando a carga age sozinha, sem a sobrecarga do piso no mesmo vão."),
        Parametro("vibracao", "Uso do piso", SEM_USO, opcoes=(SEM_USO, *USOS), grupo="Vibração do piso", se=_NO_DECK,
                  ajuda="Verifica o conforto de quem anda no piso (NBR 8800:2024, Anexo I). O uso dá o limite e parte do amortecimento."),
        Parametro("vibracao_forro", "Forro e instalações pendurados", False, grupo="Vibração do piso", se=_COM_USO, ajuda="Amortecem mais 1 %."),
        Parametro("vibracao_divisorias", "Divisórias até o teto", "Nenhuma", opcoes=tuple(DIVISORIAS), grupo="Vibração do piso", se=_COM_USO,
                  ajuda="Amortecem mais 2 % (poucas) ou 5 % (muitas)."),
        Parametro("vibracao_fachada", "Vigas de borda presas à fachada", False, grupo="Vibração do piso", se=_COM_USO,
                  ajuda="A fachada segura a viga em todo o comprimento, e ela não vibra."),
        Parametro("viga_mista", "Vigas mistas com a laje", False, grupo="Viga mista", se=_NO_DECK,
                  ajuda="Pinos com cabeça nas vigas e barras sob a laje. Com momento nas pontas, a laje conta só no trecho de momento positivo."),
        Parametro("vigas_escoradas", "Vigas escoradas até a cura", False, grupo="Viga mista", se=_COM_PINOS,
                  ajuda="As vigas com pinos ficam apoiadas em escoras até o concreto chegar a 75 % do fck, e o perfil não trabalha sozinho."),
        Parametro("conector_d", "Pino", '3/4"', opcoes=tuple(PINOS), grupo="Viga mista", se=_COM_PINOS),
        _medida("conector_h", "Altura do pino soldado", 0.125, 0.05, 0.30, casas=3, grupo="Viga mista", se=_COM_PINOS,
                ajuda="Passa 4 cm ou mais da fôrma e fica 1 cm ou mais abaixo da face da laje."),
        Parametro("conector_linha", "Pinos por nervura", 1, minimo=1, maximo=3, grupo="Viga mista", se=_COM_PINOS),
        Parametro("conector_passo", "Uma nervura a cada", 1, minimo=1, maximo=4, grupo="Viga mista", se=_COM_PINOS,
                  ajuda="1 põe pinos em todas; 2, em uma sim, outra não."),
        Parametro("conector_linha_ao_longo", "Pinos lado a lado, viga ao longo", 1, minimo=0, maximo=2, grupo="Viga mista", se=_COM_PINOS,
                  ajuda="Nas vigas e barras que correm ao longo das nervuras. Zero deixa essas vigas sem pinos."),
        _medida("conector_ao_longo", "Espaçamento, viga ao longo", 0.30, 0.05, 1.50, casas=3, grupo="Viga mista", se=_COM_PINOS,
                ajuda="Entre as linhas de pinos, ao longo da viga: de 4 diâmetros a 8 vezes a altura da laje (NBR 8800:2024, L.4.3)."),
        Parametro("tela", "Tela soldada", "Automática", opcoes=TELAS, grupo="Armadura da laje", se=_NO_DECK,
                  ajuda="A automática é a menor que atende à retração (NBR 8800:2024, N.3.2.1.2)."),
        Parametro("barras_apoio", "Barras sobre os apoios", "Automática", opcoes=("Automática", "Nenhuma"), grupo="Armadura da laje", se=_NO_DECK,
                  ajuda="Completam a tela para controlar a fissura sobre as vigas (N.3.2.1.3)."), *_REPETIR),
    VAZAR: (
        _medida("largura", "Na horizontal da vista (0 = a marcada)", 0.0, maximo=50.0), _medida("comprimento", "Na vertical da vista (0 = a marcada)", 0.0, maximo=50.0),
        _medida("andar", "Mover na horizontal", 0.0, -200.0, 200.0), _medida("subir", "Mover na vertical da vista", 0.0, -200.0, 200.0),
        Parametro("requadro", "Requadro de aço", PELA_LARGURA, opcoes=(PELA_LARGURA, SEMPRE, SEM_REQUADRO), grupo="Reforço",
                  ajuda="Pela largura de través às chapas: até 30 cm, nada; até 70 cm, armadura na laje; acima disso, barras de viga a viga em volta do vão. "
                        "O painel sem concreto pede requadro acima de 30 cm. A parede e o guarda-corpo na borda também pedem."),
        _perfil("perfil", "Requadro", "W 200 × 15,0", se=(("requadro", (PELA_LARGURA, SEMPRE)),)),
        *_na_borda(0.0, "Zero usa a distância entre os dois pisos do edifício, sem descontar a viga de cima."),
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=200, grupo="Repetir"),
        _medida("afastamento", "Afastamento", 3.0, -200.0, grupo="Repetir", ajuda="De um piso ao outro. Negativo desce.")),
    ESCADA: (
        Parametro("subida", "Sobe", ATE_O_PONTO, opcoes=(ATE_O_PONTO, PELA_ALTURA), ajuda="Na planta, os dois pontos têm a mesma cota: dê a altura."),
        _medida("altura", "Altura a vencer", 3.0, 0.30, 60.0, se=(("subida", (PELA_ALTURA,)),)),
        Parametro("medida", "Comprimento", PELOS_PONTOS, opcoes=(PELOS_PONTOS, PELO_PISO), ajuda="Pelo piso do degrau, o topo fica e o pé anda."),
        _medida("piso", "Piso do degrau", 0.28, 0.18, 0.40, casas=3, se=(("medida", (PELO_PISO,)),)),
        _medida("largura", "Largura livre", 1.0, 0.40, 5.0, ajuda="Entre as faces de dentro das longarinas."),
        Parametro("linha", "Linha marcada", NO_CENTRO, opcoes=(NO_CENTRO, NA_ESQUERDA, NA_DIREITA), ajuda="Para quem sobe."),
        Parametro("espelhos", "Espelhos", 0, minimo=0, maximo=200, ajuda="Zero escolhe os que deixam 2e + p mais perto de 63 cm."),
        Parametro("ultimo", "Último degrau no nível do piso", False, ajuda="Sem ele, o próprio piso de cima é o último degrau."),
        Parametro("patamares", "Patamares", AUTOMATICO, opcoes=(AUTOMATICO, SEM_PATAMAR, "1", "2", "3", "4")),
        _medida("lance_maximo", "Altura do lance até", 3.20, 0.50, 10.0, se=(("patamares", (AUTOMATICO,)),), ajuda="Acima disso entra um patamar."),
        _medida("patamar", "Comprimento do patamar", 1.20, 0.50, 10.0),
        Parametro("degrau", "Piso", DE_CHAPA, opcoes=(DE_CHAPA, DOBRADO_EM_U, DOBRADO_EM_Z, DOBRADO, BANDEJA, DE_GRADE, DE_MADEIRA), grupo="Degraus",
                  ajuda="Chapa: piso e duas chapas em pé, soldados. O U, o Z e a chapa com espelho são de uma chapa só; o espelho fecha a escada até o degrau de cima. A bandeja leva concreto dentro."),
        Parametro("relevo", "Superfície", LISA, opcoes=(LISA, COM_RELEVO), grupo="Degraus", se=(("degrau", (DE_CHAPA, DOBRADO_EM_U, DOBRADO_EM_Z, DOBRADO)),),
                  ajuda="A chapa xadrez, com o relevo para cima, no degrau e no patamar: 3, 4,75, 6,3, 8 ou 9,5 mm."),
        Parametro("espessura", "Espessura das chapas", 4.75, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Degraus",
                  ajuda="No degrau de madeira, só a do patamar."),
        Parametro("aba", "Aba de trás", 40.0, "comprimento_armadura", minimo=20.0, maximo=120.0, casas=0, grupo="Degraus", se=(("degrau", (DOBRADO_EM_Z,)),),
                  ajuda="A que sobe atrás do piso, a partir da face de cima dele."),
        Parametro("concreto", "Concreto", 40.0, "comprimento_armadura", minimo=30.0, maximo=100.0, casas=0, grupo="Degraus", se=(("degrau", (BANDEJA,)),),
                  ajuda="A espessura do enchimento, até o alto das abas da bandeja. Entra no peso, e não na resistência."),
        Parametro("grade", "Grade", "25 × 5 / 30 × 100", grupo="Degraus", se=(("degrau", (DE_GRADE,)),), opcoes=GRADES,
                  ajuda="Barra portante / passo das portantes × passo das barras de ligação, em mm."),
        Parametro("madeira", "Classe da madeira", "D40", opcoes=tuple(MADEIRAS), grupo="Degraus", se=(("degrau", (DE_MADEIRA,)),), ajuda="Folhosa, pela NBR 7190-1:2022."),
        Parametro("prancha", "Espessura da prancha", 60.0, "comprimento_armadura", minimo=25.0, maximo=120.0, casas=0, grupo="Degraus", se=(("degrau", (DE_MADEIRA,)),)),
        Parametro("umidade", "Classe de umidade", UMIDADES[1], opcoes=UMIDADES, grupo="Degraus", se=(("degrau", (DE_MADEIRA,)),),
                  ajuda="A umidade da madeira em uso. Em ambiente interno, 1 ou 2; ao tempo, 4."),
        Parametro("frente", "Altura da frente", 75.0, "comprimento_armadura", minimo=20.0, maximo=150.0, casas=0, grupo="Degraus", se=(("degrau", (DE_CHAPA, DE_GRADE, DOBRADO, DOBRADO_EM_U, DOBRADO_EM_Z)),),
                  ajuda="As duas chapas em pé que enrijecem o degrau. Sobe sozinha se o parafuso não couber por baixo do piso, e na grade é de 70 mm ou mais. Com cantoneiras, cobre a aba delas."),
        _medida("bocel", "Bocel", 0.015, 0.0, 0.05, casas=3, grupo="Degraus"),
        Parametro("prender", "Preso à longarina", PARAFUSADO, opcoes=(PARAFUSADO, SOLDADO, COM_CANTONEIRAS), grupo="Degraus",
                  ajuda="As cantoneiras apoiam o degrau por baixo, uma de cada lado, parafusadas nele e na longarina; na grade, soldadas nela."),
        Parametro("t_lateral", "Chapa lateral", 8.0, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Degraus",
                  se=(("prender", (PARAFUSADO,)),)),
        Parametro("diametro", "Parafusos", '1/2"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Degraus", se=(("prender", (PARAFUSADO, COM_CANTONEIRAS)),)),
        replace(_perfil("cantoneira", "Cantoneiras", 'L 2.1/2" × 3/8"'), grupo="Degraus", se=(("prender", (COM_CANTONEIRAS,)),),
                ajuda="De abas iguais, de 2\" a 4\". Com guarda-corpo na escada, a força no corrimão passa por elas e costuma pedir cantoneira, piso e alma da longarina mais grossos."),
        Parametro("travam", "Travam a longarina", True, grupo="Degraus", ajuda="Na verificação, a longarina flamba de lado entre degraus. Sem "
                  "isto, ela flamba no lance inteiro."),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Degraus"),
        _perfil("longarina", "Longarinas", 'U 12" × 30,80'), _perfil("travessa", "Travessas do patamar", "U 75 × 40 × 3,00"),
        _medida("vao_piso", "Travessas a cada até", 0.60, 0.20, 2.0, ajuda="No patamar.", grupo="Perfis"),
        Parametro("pe", "Pé", CHUMBADO, opcoes=(CHUMBADO, COM_CANTONEIRAS, SEM_CHAPA), grupo="Pé e topo",
                  ajuda="As cantoneiras pegam a alma da longarina dos dois lados, com parafusos, e se chumbam no piso."),
        Parametro("t_pe", "Placa do pé", 12.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Pé e topo", se=(("pe", (CHUMBADO,)),)),
        Parametro("graute", "Graute", 25.0, "comprimento_armadura", minimo=0.0, maximo=100.0, casas=0, grupo="Pé e topo", se=(("pe", (CHUMBADO,)),)),
        replace(_perfil("cantoneira_pe", "Cantoneiras do pé", 'L 3" × 3/8"'), grupo="Pé e topo", se=(("pe", (COM_CANTONEIRAS,)),), ajuda="De abas iguais, de 2\" a 4\"."),
        Parametro("chumbador", "Chumbadores", '1/2"', opcoes=('3/8"', '1/2"', '5/8"', '3/4"'), grupo="Pé e topo"),
        Parametro("t_topo", "Chapa do topo", 9.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Pé e topo",
                  ajuda="Na viga de aço, soldada na alma dela; na de concreto, chumbada na face."),
        Parametro("parafuso_topo", "Parafusos do topo", '5/8"', opcoes=('1/2"', '5/8"', '3/4"'), grupo="Pé e topo", ajuda="Também os das cantoneiras do pé."),
        Parametro("permanente", "Além do peso próprio", 0.0, "pressao", grupo="Carga nos degraus", minimo=0.0, maximo=50.0, casas=3),
        Parametro("variavel", "Sobrecarga", 3.0, "pressao", grupo="Carga nos degraus", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área em planta. NBR 6120: 3,0 kN/m² com acesso público e 2,5 sem.")),
    GUARDA_CORPO: (
        Parametro("onde", "No piso metálico", BORDAS_E_ABERTURAS, opcoes=(BORDAS_E_ABERTURAS, SO_BORDAS, SO_ABERTURAS), ajuda="Quando ele é lançado no piso. Fica "
                  "aberto onde a escada chega e onde há outro piso, laje ou pilar."),
        Parametro("na_central", "Na longarina central", DOIS_LADOS, opcoes=(DOIS_LADOS, NA_ESQUERDA, NA_DIREITA), ajuda="De quem sobe. Os montantes ficam por fora, presos nas pontas dos degraus."),
        _medida("altura", "Altura", 1.10, 0.50, 3.0, ajuda="Do piso, ou da borda dos degraus na vertical, ao topo do corrimão."),
        _medida("vao_poste", "Montantes a cada até", 1.20, 0.30, 3.0),
        _medida("vao_escada", "Na escada, a cada até", 0.80, 0.30, 3.0, ajuda="Na inclinação. A mesa da longarina em U costuma limitar o vão."),
        _medida("ponta", "Da ponta ao montante", 0.10, 0.03, 2.0),
        Parametro("fechar", "Fechamento", TRAVESSAS_, opcoes=(TRAVESSAS_, BALAUSTRES, ABERTO)),
        _medida("livre", "Vão livre até", 0.11, 0.05, 1.0, casas=3, se=(("fechar", (TRAVESSAS_, BALAUSTRES)),),
                ajuda="Entre as peças do fechamento. Aberto fica só o corrimão."),
        Parametro("rodape", "Altura do rodapé", 100.0, "comprimento_armadura", minimo=0.0, maximo=300.0, casas=0, ajuda="Zero não põe."),
        Parametro("t_rodape", "Chapa do rodapé", 4.75, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2),
        Parametro("lado", "Lado de quem usa", "À esquerda", opcoes=("À esquerda", "À direita"), se=(("fixacao", (COM_PLACA, EM_CIMA)),), ajuda="O do rodapé. De quem anda do começo ao fim da peça. Na escada "
                  "da macro, é sempre o de dentro; no piso, o do piso."),
        Parametro("corrimao_baixo", "Corrimão mais baixo", NA_ESCADA, opcoes=(NA_ESCADA, SEM_CORRIMAO), ajuda="O que se segura ao subir, por dentro do guarda-corpo."),
        _medida("altura_baixo", "Altura dele", 0.92, 0.60, 1.00, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="NBR 9050: 0,92 m; saída de emergência: de 0,80 a 0,92 m."),
        Parametro("corrimao_70", "Outro a 0,70 m", True, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="A segunda altura da NBR 9050 para escadas."),
        _medida("alem", "Passar do fim da escada", 0.30, 0.0, 1.0, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="Em nível, no pé e no topo. NBR 9050: 0,30 m."),
        _medida("desvio", "Afastar do eixo do apoio", 0.0, -2.0, 2.0, casas=3, se=(("fixacao", (COM_PLACA, EM_CIMA)),), ajuda="Positivo leva o montante para a esquerda. No piso ele fica no eixo da viga."),
        Parametro("piso_segura", "O piso segura a viga", False, ajuda="Laje, steel deck ou grade presa na viga de apoio, que não a deixa girar. Sem isto, a "
                  "viga leva sozinha a flexão de lado e a torção da força no corrimão."),
        _perfil("corrimao", "Corrimão", "TC 42,20 × 3,00"), _perfil("montante", "Montantes", "TQ 50 × 3,00"),
        _perfil("travessa", "Travessas", "TC 33,70 × 2,00"),
        Parametro("fixacao", "No aço", COM_PLACA, opcoes=(COM_PLACA, EM_CIMA, NA_ALMA), grupo="Fixação", ajuda="Na viga de concreto é sempre placa chumbada. Na alma: por fora da "
                  "viga U, com quatro parafusos nas costas dela; quem usa fica do lado das mesas."),
        Parametro("t_placa", "Espessura da placa", 12.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Fixação"),
        Parametro("perna", "Perna da solda do montante", 5.0, "comprimento_armadura", minimo=3.0, maximo=16.0, casas=1, grupo="Fixação"),
        Parametro("diametro", "Parafusos e chumbadores", '1/2"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Fixação"),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Fixação"),
        Parametro("horizontal", "Força no corrimão", 1.0, "forca_por_comprimento", grupo="Verificação", minimo=0.0, maximo=10.0,
                  ajuda="NBR 6120, Tabela 12: 1,0 kN/m em escadas; 2,0 e 3,0 em áreas de público; 0,4 em passarela de inspeção.")),
    PISO: (
        Parametro("piso", "Piso", DE_GRADE, opcoes=(DE_GRADE, DE_XADREZ)),
        Parametro("grade", "Grade", "30 × 5 / 30 × 100", se=(("piso", (DE_GRADE,)),), opcoes=GRADES,
                  ajuda="Barra portante / passo das portantes × passo das barras de ligação, em mm."),
        Parametro("chapa", "Chapa", "6,3 mm", se=(("piso", (DE_XADREZ,)),), opcoes=tuple(f"{t:g} mm".replace(".", ",") for t in XADREZ),
                  ajuda="A espessura é a da base. O peso é o de tabela, com o relevo."),
        Parametro("direcao", "O vão corre", AUTOMATICO, opcoes=(AUTOMATICO, NA_HORIZONTAL, NA_VERTICAL),
                  ajuda="A direção das barras portantes. No automático, a que dá o menor vão entre as vigas."),
        Parametro("divisao", "Divisão na largura", PECAS_IGUAIS, opcoes=(PECAS_IGUAIS, MEDIDA_E_SOBRA)),
        _medida("largura", "Largura da peça até", 1.0, 0.20, 3.0),
        _medida("comprimento", "Comprimento da peça até", 6.0, 0.30, 12.0, ajuda="No sentido do vão. A emenda fica sempre em cima de uma viga."),
        Parametro("folga", "Folga entre as peças", 5.0, "comprimento_armadura", minimo=0.0, maximo=30.0, casas=0),
        Parametro("folga_pilar", "Folga em volta dos pilares", 15.0, "comprimento_armadura", minimo=0.0, maximo=200.0, casas=0,
                  ajuda="Os pilares, as barras em pé e as chapas que atravessam o piso recortam as peças."),
        Parametro("nervura", "Nervuras embaixo", AUTOMATICO, se=(("piso", (DE_XADREZ,)),), opcoes=(AUTOMATICO, SEM_NERVURA, BARRA_CHATA, CANTONEIRA),
                  grupo="Nervuras", ajuda="Soldadas na chapa, de viga a viga. No automático, barra chata só quando a chapa sozinha não vence o vão."),
        Parametro("chata", "Barra chata", AUTOMATICO, se=(("piso", (DE_XADREZ,)), ("nervura", (AUTOMATICO, BARRA_CHATA))), opcoes=(AUTOMATICO, *CHATAS),
                  grupo="Nervuras", ajuda="Altura × espessura. No automático, a que dá o menor peso com o espaçamento."),
        Parametro("cantoneira", "Cantoneira", AUTOMATICO, se=(("piso", (DE_XADREZ,)), ("nervura", (CANTONEIRA,))), opcoes=(AUTOMATICO, *CANTONEIRAS),
                  grupo="Nervuras", ajuda="Com a ponta de uma aba soldada na chapa."),
        Parametro("passo_nervura", "Nervura a cada até", 0.0, "comprimento", se=(("piso", (DE_XADREZ,)), ("nervura", (AUTOMATICO, BARRA_CHATA, CANTONEIRA))),
                  minimo=0.0, maximo=2.0, grupo="Nervuras", ajuda="Zero: o maior espaçamento em que a chapa e a nervura atendem."),
        Parametro("rodape", "Rodapé nas aberturas", 100.0, "comprimento_armadura", minimo=0.0, maximo=300.0, casas=0, grupo="Aberturas",
                  ajuda="Altura da chapa em pé na borda da abertura, acima do piso. Zero não põe."),
        Parametro("t_rodape", "Chapa do rodapé", 4.75, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Aberturas"),
        Parametro("requadro", "Requadro", AUTOMATICO, opcoes=(AUTOMATICO, SEMPRE, SEM_REQUADRO), grupo="Aberturas",
                  ajuda="Barras embaixo do piso, de viga a viga, com travessas nas bordas cortadas. No automático, só onde o piso em balanço não passa."),
        Parametro("perfil_requadro", "Perfil do requadro", AUTOMATICO, se=(("requadro", (AUTOMATICO, SEMPRE)),), opcoes=(AUTOMATICO, *REQUADROS),
                  grupo="Aberturas", ajuda="No automático, o mais leve que atende com as cargas do piso. O relatório confere com o pórtico."),
        Parametro("t_requadro", "Chapa da ligação", 6.35, "comprimento_armadura", se=(("requadro", (AUTOMATICO, SEMPRE)),), minimo=4.75, maximo=25.0, casas=2,
                  grupo="Aberturas", ajuda="Uma chapa por ponta, soldada na alma do apoio e parafusada na alma da barra."),
        Parametro("parafuso_requadro", "Parafusos da ligação", '1/2"', se=(("requadro", (AUTOMATICO, SEMPRE)),), opcoes=('1/2"', '5/8"', '3/4"'), grupo="Aberturas"),
        Parametro("fixacao", "Preso às vigas", AUTOMATICO, opcoes=(AUTOMATICO, PARAFUSADO, SOLDADO), grupo="Fixação",
                  ajuda="No automático, a grade vai com grampo parafusado na mesa e a chapa, soldada na obra. Na viga de concreto é sempre chumbador."),
        _medida("passo_fixacao", "A cada até", 0.60, 0.10, 3.0, grupo="Fixação", ajuda="Em cada apoio de cada peça, nunca menos de duas."),
        Parametro("diametro", "Parafusos e chumbadores", '3/8"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Fixação"),
        Parametro("aco", "Aço do piso", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Fixação"),
        Parametro("permanente", "Além do peso próprio", 0.0, "pressao", grupo="Carga no piso", minimo=0.0, maximo=50.0, casas=3),
        Parametro("variavel", "Sobrecarga", 3.0, "pressao", grupo="Carga no piso", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="NBR 6120, Tabela 10: 1,0 kN/m² só para manutenção, 2,5 em passarela sem acesso público e 3,0 com acesso."),
        Parametro("concentrada", "Força concentrada", 1.0, "forca", grupo="Carga no piso", minimo=0.0, maximo=100.0,
                  ajuda="Num quadrado de 20 cm, sem somar com a sobrecarga. Só para verificar o piso.")),
    MARINHEIRO: (
        Parametro("subida", "Sobe", ATE_O_PONTO, opcoes=(ATE_O_PONTO, PELA_ALTURA), ajuda="Na planta, marque a face da parede e o lado de quem sobe, e dê a altura."),
        _medida("altura", "Altura a vencer", 6.0, 1.0, 10.0, se=(("subida", (PELA_ALTURA,)),), ajuda="NR-12: até 10 m num lance."),
        Parametro("lado", "Quem sobe fica", A_DIREITA, opcoes=(A_DIREITA, A_ESQUERDA, NA_FRENTE, ATRAS), se=(("subida", (ATE_O_PONTO,)),)),
        _medida("largura", "Largura livre", 0.45, 0.40, 0.60, ajuda="Entre os montantes. NR-12: de 0,40 a 0,60 m."),
        _medida("passo", "Degraus a cada até", 0.30, 0.25, 0.30, ajuda="O último fica no nível do piso de cima. NR-12: de 0,25 a 0,30 m."),
        _medida("afastamento", "Da face ao degrau", 0.20, 0.15, 0.60, ajuda="Livre atrás do degrau, para o pé. NR-12: 0,15 m ou mais; ISO 14122-4: 0,20 m."),
        _medida("passa", "Acima do piso", 1.10, 0.0, 1.20, ajuda="Quanto os montantes passam do piso de cima. NR-12: de 1,10 a 1,20 m."),
        Parametro("gaiola", "Gaiola", AUTOMATICO, opcoes=(AUTOMATICO, COM_GAIOLA, SEM_GAIOLA), grupo="Gaiola", ajuda="Automático: acima de 3,50 m de altura, como na NR-12."),
        _medida("inicio_gaiola", "Começa a", 2.0, 2.0, 3.0, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),), ajuda="Do piso de baixo."),
        _medida("diametro_gaiola", "Livre por dentro", 0.70, 0.65, 0.80, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),), ajuda="De lado a lado e do degrau ao fundo. NR-12: de 0,65 a 0,80 m."),
        _medida("vao_arcos", "Arcos a cada até", 1.20, 0.30, 1.50, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),), ajuda="NR-12: até 1,50 m."),
        _medida("vao_barras", "Verticais a cada até", 0.30, 0.10, 0.30, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),), ajuda="NR-12: até 0,30 m."),
        Parametro("h_arco", "Altura do arco", 50.0, "comprimento_armadura", minimo=25.0, maximo=100.0, casas=1, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),), ajuda="Barra chata curvada, em pé."),
        Parametro("t_arco", "Espessura do arco", 6.35, "comprimento_armadura", minimo=4.75, maximo=12.7, casas=2, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),)),
        Parametro("l_vertical", "Largura da vertical", 38.0, "comprimento_armadura", minimo=25.0, maximo=100.0, casas=1, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),)),
        Parametro("t_vertical", "Espessura da vertical", 6.35, "comprimento_armadura", minimo=4.75, maximo=12.7, casas=2, grupo="Gaiola", se=(("gaiola", (AUTOMATICO, COM_GAIOLA)),)),
        _perfil("montante", "Montantes", "TQ 60 × 3,75"), _perfil("degrau", "Degraus", "TC 33,70 × 3,00"),
        _perfil("braco", "Braços da fixação", "TQ 50 × 3,00"),
        Parametro("fixacao", "Fixada", NA_PAREDE, opcoes=(NA_PAREDE, NO_PERFIL), grupo="Fixação",
                  ajuda="No perfil: nas vigas e longarinas atrás dela e, onde faltam, no pilar, com uma travessa."),
        _medida("vao_fixacao", "Fixações a cada até", 2.0, 0.50, 3.0, grupo="Fixação"),
        Parametro("parede", "Parede de", CONCRETO, opcoes=(CONCRETO, ALVENARIA), grupo="Fixação", se=(("fixacao", (NA_PAREDE,)),),
                  ajuda="Na alvenaria os chumbadores ficam sem verificação: dependem do bloco e do produto."),
        Parametro("fck", "fck da parede", 25.0, "resistencia", minimo=20.0, maximo=90.0, casas=0, grupo="Fixação", se=(("fixacao", (NA_PAREDE,)), ("parede", (CONCRETO,)))),
        _medida("t_parede", "Espessura da parede", 0.20, 0.10, 2.0, grupo="Fixação", se=(("fixacao", (NA_PAREDE,)), ("parede", (CONCRETO,)))),
        Parametro("prender", "Presa ao perfil", PARAFUSADO, opcoes=(PARAFUSADO, SOLDADO), grupo="Fixação", se=(("fixacao", (NO_PERFIL,)),),
                  ajuda="Nos tubos e onde a placa não cabe, vai soldada."),
        _perfil("travessa", "Travessa no pilar", "U 100 × 50 × 3,00", se=(("fixacao", (NO_PERFIL,)),)),
        Parametro("pe", "Pé", CHUMBADO, opcoes=(CHUMBADO, SEM_CHAPA), grupo="Fixação"),
        _medida("folga_pe", "Folga até o piso", 0.05, 0.0, 0.30, grupo="Fixação", se=(("pe", (SEM_CHAPA,)),)),
        Parametro("t_placa", "Placas", 9.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Fixação"),
        Parametro("diametro", "Parafusos e chumbadores", '1/2"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Fixação"),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Fixação"),
        Parametro("pessoa", "Peso no degrau", 2.5, "forca", grupo="Verificação", minimo=1.5, maximo=10.0, casas=2,
                  ajuda="Uma pessoa com ferramentas, num degrau qualquer. NBR 6120: 2,5 kN no degrau isolado de escada.")),
    HELICOIDAL: (
        Parametro("subida", "Sobe", ATE_O_PONTO, opcoes=(ATE_O_PONTO, PELA_ALTURA), ajuda="Na planta, marque o centro e onde a escada começa, e dê a altura."),
        _medida("altura", "Altura a vencer", 3.0, 0.50, 10.0, se=(("subida", (PELA_ALTURA,)),)),
        Parametro("sentido", "Sobe girando", ANTI_HORARIO, opcoes=(ANTI_HORARIO, HORARIO), ajuda="Vista de cima."),
        Parametro("inicio", "Começa a", 0.0, "angulo", minimo=-2 * math.pi, maximo=2 * math.pi, casas=1, ajuda="Giro da borda do primeiro degrau: do segundo ponto, na planta, "
                  "ou da direita da vista."),
        _medida("diametro_total", "Diâmetro", 1.60, 1.10, 4.0, ajuda="De ponta a ponta dos degraus, sem o guarda-corpo."),
        _medida("espelho", "Espelhos até", 0.19, 0.15, 0.22, casas=3),
        Parametro("por_volta", "Degraus por volta", 13, minimo=8, maximo=30, ajuda="Menos degraus dão mais piso e menos altura livre por baixo."),
        Parametro("chegada", "Chegada", math.pi / 4, "angulo", minimo=math.pi / 9, maximo=math.pi, casas=1, ajuda="Ângulo do patamar no nível do piso de cima."),
        _perfil("poste", "Poste", "TC 141,30 × 6,30"),
        _medida("sobrepoe", "Um sobre o outro", 0.03, 0.0, 0.10, casas=3, grupo="Degraus", ajuda="Quanto a frente do degrau passa sobre o de baixo, na borda de fora."),
        Parametro("t_piso", "Chapa do piso", 6.35, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Degraus"),
        Parametro("h_nervura", "Altura das nervuras", 120.0, "comprimento_armadura", minimo=40.0, maximo=180.0, casas=0, grupo="Degraus",
                  ajuda="As chapas em pé que saem do poste e a da ponta do degrau."),
        Parametro("t_nervura", "Espessura delas", 9.5, "comprimento_armadura", minimo=4.75, maximo=25.0, casas=2, grupo="Degraus"),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Degraus"),
        Parametro("perna", "Solda no poste", 6.0, "comprimento_armadura", minimo=3.0, maximo=16.0, casas=1, grupo="Degraus",
                  ajuda="Perna do filete das nervuras e da placa do pé no poste."),
        Parametro("guarda", "Com guarda-corpo", True, grupo="Guarda-corpo"),
        _medida("altura_gc", "Altura", 1.10, 0.80, 1.50, grupo="Guarda-corpo", se=(("guarda", (True,)),), ajuda="Do piso do degrau ao topo do corrimão, no montante."),
        Parametro("fechar", "Fechamento", TRAVESSAS_, opcoes=(TRAVESSAS_, ABERTO), grupo="Guarda-corpo", se=(("guarda", (True,)),)),
        _medida("livre", "Vão livre até", 0.11, 0.05, 1.0, casas=3, grupo="Guarda-corpo", se=(("guarda", (True,)), ("fechar", (TRAVESSAS_,)))),
        Parametro("corrimao", "Corrimão", "TC 42,20 × 3,00", perfil=True, grupo="Guarda-corpo", se=(("guarda", (True,)),)),
        Parametro("montante", "Montantes", "TC 42,20 × 3,00", perfil=True, grupo="Guarda-corpo", se=(("guarda", (True,)),)),
        Parametro("travessa", "Travessas", "TC 33,70 × 2,00", perfil=True, grupo="Guarda-corpo", se=(("guarda", (True,)), ("fechar", (TRAVESSAS_,)))),
        Parametro("t_pe", "Placa do pé", 19.0, "comprimento_armadura", minimo=9.5, maximo=75.0, casas=2, grupo="Pé"),
        Parametro("graute", "Graute", 25.0, "comprimento_armadura", minimo=0.0, maximo=100.0, casas=0, grupo="Pé"),
        Parametro("chumbador", "Chumbadores", '3/4"', opcoes=('1/2"', '5/8"', '3/4"'), grupo="Pé"),
        Parametro("fck", "fck do piso", 25.0, "resistencia", minimo=20.0, maximo=90.0, casas=0, grupo="Pé"),
        Parametro("h_topo", "Altura da chapa da frente", 200.0, "comprimento_armadura", minimo=120.0, maximo=400.0, casas=0, grupo="Piso de cima", se=(("topo", (PRESO,)),),
                  ajuda="A chapa reta da chegada, de frente para a viga do piso de cima."),
        Parametro("t_topo", "Espessura dela", 12.5, "comprimento_armadura", minimo=8.0, maximo=31.5, casas=2, grupo="Piso de cima", se=(("topo", (PRESO,)),),
                  ajuda="Vale também para as chapas que a ligam na alma da viga de aço."),
        Parametro("h_chegada", "Altura das nervuras da chegada", 140.0, "comprimento_armadura", minimo=60.0, maximo=250.0, casas=0, grupo="Piso de cima", se=(("topo", (PRESO,)),),
                  ajuda="Com a chegada ligada na viga. Não passam da chapa da frente nem descem até o degrau de baixo."),
        Parametro("parafuso_topo", "Parafusos na viga de aço", '5/8"', opcoes=('1/2"', '5/8"', '3/4"', '7/8"'), grupo="Piso de cima", se=(("topo", (PRESO,)),)),
        Parametro("chumbador_topo", "Chumbadores no concreto", '1/2"', opcoes=('1/2"', '5/8"', '3/4"'), grupo="Piso de cima", se=(("topo", (PRESO,)),)),
        Parametro("topo", "Topo do poste", PRESO, opcoes=(PRESO, LIVRE), grupo="Verificação", ajuda="Preso: a chegada se fixa na viga do piso de cima que estiver de frente para ela e segura o poste. "
                  "Livre: o pé leva tudo."),
        Parametro("permanente", "Além do peso próprio", 0.0, "pressao", grupo="Verificação", minimo=0.0, maximo=50.0, casas=3),
        Parametro("variavel", "Sobrecarga", 3.0, "pressao", grupo="Verificação", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área em planta. NBR 6120: 3,0 kN/m² com acesso público e 2,5 sem."),
        Parametro("horizontal", "Força no corrimão", 1.0, "forca_por_comprimento", grupo="Verificação", minimo=0.0, maximo=10.0, casas=2,
                  se=(("guarda", (True,)),))),
}


def medidas_da_chata(nome: str) -> tuple[float, float]:
    """(altura, espessura) da barra chata, em mm."""
    h, t = nome.removesuffix(" mm").split(" × ")
    return float(h), float(t.replace(",", "."))


def _da_escada(*chaves: str) -> tuple[Parametro, ...]:
    """Os parâmetros da escada reta com estas chaves, na ordem dada."""
    por = {p.chave: p for p in PARAMETROS[ESCADA]}
    return tuple(por[k] for k in chaves)


PARAMETROS[ESCADA_LU] = (                                    # AS.11
    Parametro("forma", "Forma", EM_U, opcoes=(EM_L, EM_U), ajuda="Em L vira 90° no patamar; em U volta ao lado do primeiro lance."),
    Parametro("giro", "Vira", VIRA_A_ESQUERDA, opcoes=(VIRA_A_ESQUERDA, VIRA_A_DIREITA), ajuda="Para quem sobe."),
    Parametro("lances", "Lances", DOIS_LANCES, opcoes=(DOIS_LANCES, TRES_LANCES), ajuda="Com três, a escada tem dois patamares e vira duas vezes."),
    Parametro("forma2", "Segunda virada", EM_L, opcoes=(EM_L, EM_U), se=(("lances", (TRES_LANCES,)),), ajuda="Em L vira 90° no segundo patamar; em U volta ao lado do segundo lance."),
    Parametro("giro2", "Vira de novo", VIRA_A_ESQUERDA, opcoes=(VIRA_A_ESQUERDA, VIRA_A_DIREITA), se=(("lances", (TRES_LANCES,)),), ajuda="Para quem sobe."),
    *_da_escada("subida", "altura"),
    _medida("piso", "Piso do degrau", 0.28, 0.18, 0.40, casas=3),
    *_da_escada("largura", "linha"),
    _medida("entre", "Vão entre os lances", 0.10, 0.02, 5.0, ajuda="Na virada em U, entre as longarinas de um lance e do outro."),
    Parametro("espelhos", "Espelhos", 0, minimo=0, maximo=200, ajuda="Zero escolhe os que deixam 2e + p mais perto de 63 cm."),
    Parametro("primeiro", "Até o patamar", 0, minimo=0, maximo=198, ajuda="Espelhos do primeiro lance. Zero reparte por igual."),
    Parametro("segundo", "Até o segundo patamar", 0, minimo=0, maximo=198, se=(("lances", (TRES_LANCES,)),), ajuda="Espelhos do segundo lance. Zero reparte por igual."),
    _medida("patamar", "Comprimento do patamar", None, 0.50, 10.0, automatico=True, ajuda="No sentido do primeiro lance. Vazio: 1,20 m ou a largura do lance."),
    *_da_escada("degrau", "relevo", "espessura", "aba", "concreto", "grade", "madeira", "prancha", "umidade", "frente", "bocel", "prender", "t_lateral", "diametro", "cantoneira", "travam", "aco", "longarina"),
    Parametro("apoio", "Apoio do patamar", EM_PILARETES, opcoes=(EM_PILARETES, NO_EDIFICIO),
              ajuda="No edifício, as vigas do patamar seguem até o pilar ou a viga que houver de cada lado, a até 50 cm, e se ligam ali."),
    _perfil("viga", "Vigas do patamar", 'U 10" × 22,77', ajuda="Perfil U, de costas para o patamar."),
    _perfil("travessa", "Travessas do patamar", "U 75 × 40 × 3,00"),
    *_da_escada("vao_piso"),
    _perfil("pilarete", "Pilaretes", "TQ 100 × 4,75", ajuda="Tubo quadrado, engastado no pé. No patamar preso no edifício, só do lado sem apoio."),
    *_da_escada("pe"), *(replace(p, se=(("pe", (CHUMBADO, COM_CANTONEIRAS)),)) for p in _da_escada("t_pe", "graute")),         # os pilaretes são de placa
    *_da_escada("cantoneira_pe"), replace(*_da_escada("chumbador"), padrao='5/8"'), *_da_escada("t_topo", "parafuso_topo", "permanente", "variavel"))

def _da_telha(*chaves) -> tuple[Parametro, ...]:
    return tuple(replace(p, se=()) for k in chaves for p in PARAMETROS[COBRIR] if p.chave == k)


PARAMETROS[CALHAR] = (                                       # AS.9z4: os mesmos da telha, para as águas escolhidas
    replace(*_da_telha("calha"), rotulo="Formato", padrao=RETANGULAR, opcoes=(RETANGULAR, INCLINADA), ajuda="No beiral, por fora da parede. Entre duas águas é sempre retangular."),
    replace(*_da_telha("calha_b"), padrao=None, automatico=True, ajuda="Vazio: 25 cm no beiral e 40 cm entre duas águas."),
    replace(*_da_telha("calha_a"), ajuda="No beiral, a do lado de fora."), *_da_telha("calha_i", "suportes"),
    replace(*_da_telha("apoio"), ajuda="Só no beiral. Na parede, a barra escora na longarina do alto, até 60 cm abaixo da calha, e quase tira a torção da terça."),
    *_da_telha("suporte", "pingadeira", "condutor_d", "condutor_cada", "chuva"))
PARAMETROS[RUFAR] = (_medida("aba", "Aba", None, 0.05, 1.0, automatico=True, ajuda="De cada lado na cumeeira; no alto livre, sobre a telha e para baixo. Vazio: 30 cm na cumeeira e "
                                                                                  "20 cm no rufo."),)

PARAMETROS[ESCADA_CENTRAL] = (                               # AS.11d
    *_da_escada("subida", "altura", "medida", "piso"), replace(*_da_escada("largura"), rotulo="Largura do degrau", ajuda="De ponta a ponta."),
    *_da_escada("linha", "espelhos"), replace(*_da_escada("ultimo"), padrao=True, ajuda="Com ele a longarina chega na altura da viga. Sem ele, um espelho mais baixo."),
    replace(*_da_escada("degrau"), opcoes=(DE_CHAPA, DE_GRADE, DE_MADEIRA), ajuda="Em balanço para os dois lados da longarina."), replace(*_da_escada("relevo"), se=(("degrau", (DE_CHAPA,)),)),
    replace(*_da_escada("espessura"), padrao=6.3, se=(("degrau", (DE_CHAPA, DE_GRADE)),), ajuda="Do piso e das chapas em volta dele."),
    *_da_escada("grade", "madeira"), replace(*_da_escada("prancha"), padrao=70.0), *_da_escada("umidade"),
    replace(*_da_escada("frente"), padrao=100.0, maximo=200.0, rotulo="Altura do degrau", se=(("degrau", (DE_CHAPA, DE_GRADE)),), ajuda="Das chapas em volta do piso, que levam o balanço."),
    *_da_escada("bocel"),
    Parametro("t_suporte", "Chapas do suporte", 9.5, "comprimento_armadura", minimo=6.3, maximo=25.0, casas=2, grupo="Degraus", ajuda="As duas em pé, a deitada e a do assento do degrau."),
    replace(*_da_escada("diametro"), opcoes=('1/2"', '5/8"'), se=(), ajuda="Quatro em cada degrau, por baixo."), *_da_escada("aco"),
    replace(_perfil("longarina", "Longarina", "TQ 200 × 9,50"), ajuda="Tubo quadrado ou retangular."),
    replace(*_da_escada("t_pe"), padrao=19.0, se=()), replace(*_da_escada("graute"), padrao=20.0, se=()), replace(*_da_escada("chumbador"), padrao='3/4"', opcoes=('1/2"', '5/8"', '3/4"')),
    replace(*_da_escada("t_topo"), padrao=16.0), replace(*_da_escada("parafuso_topo"), ajuda="Na viga de aço, dos dois lados da longarina."), *_da_escada("permanente", "variavel"))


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
    if (tipo, chave) == (TERCAS, "chapa_extremo"):                                         # MET.9k
        return (IGUAL, *(_texto_da_chapa(t) for t, _n in bm.chapas_mais_grossas(valores.get("perfil"))))
    if tipo in (ESCADA, ESCADA_LU) and chave == "prender":
        return PRENDER.get(valores.get("degrau"), p.opcoes)
    return p.opcoes


def _texto_da_chapa(mm: float) -> str:
    return f"{mm:.2f} mm".replace(".", ",")


def valendo(tipo: str, valores: dict) -> set[str]:
    """As chaves que contam com os valores de agora."""
    return {p.chave for p in PARAMETROS[tipo] if all(any(valores.get(x) in ok for x in (c if isinstance(c, tuple) else (c,))) for c, ok in p.se)}


# MET.39: as peças das macros que podem ser de barra redonda; as escoras das correntes e as inclinadas do fechamento também são comprimidas
ESTICADAS = {(COBERTURA, "perfil"), (VERTICAL, "perfil"), (CORRENTES, "perfil"), (CORRENTES, "perfil_inclinada"), (FECHAMENTO, "perfil_corrente")}


def conferir(tipo: str, parametros: dict) -> dict:
    """Os parâmetros completos com os padrões; `ConjuntoInvalido` com o motivo."""
    from estructo.modelo.perfis_metalicos import FAMILIAS_DE_ACO, catalogo, flexivel, so_esticado
    if tipo not in PARAMETROS:
        raise ConjuntoInvalido(f"macro desconhecida: {tipo}")
    v = {**padroes(tipo), **{k: x for k, x in parametros.items() if k in padroes(tipo)}}
    if tipo == TESOURA and "montante_do_apoio" in parametros and "perfil_apoio" not in parametros:          # MET.37d: a de antes guarda o perfil que tem
        v["perfil_apoio"] = OUTRO_PERFIL
    for p in PARAMETROS[tipo]:
        if p.chave not in valendo(tipo, v):
            continue
        x = v[p.chave]
        if p.automatico and x is None:
            continue
        if p.opcoes and x not in opcoes(tipo, p.chave, v):
            raise ConjuntoInvalido(f"{p.rotulo}: {x} não existe aqui")
        if p.perfil and (x not in catalogo() or catalogo()[x].familia not in FAMILIAS_DE_ACO):
            raise ConjuntoInvalido(f"{p.rotulo}: perfil fora do catálogo")
        if p.perfil and flexivel(x) and (tipo, p.chave) not in ESTICADAS:
            raise ConjuntoInvalido(f"{p.rotulo}: {so_esticado(x)}; escolha outra série")
        if p.perfil and catalogo()[x].alturas:
            raise ConjuntoInvalido(f"{p.rotulo}: o perfil de altura variável se lança como barra, fora das macros")
        if p.curvo and catalogo()[x].forma not in ("I", "TR", "TC"):
            raise ConjuntoInvalido(f"{p.rotulo}: no banzo curvo use perfil I ou tubo (D-3736)")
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

    def __init__(self) -> None:
        super().__init__()
        self.feito = None                     # AS.5: chapas, parafusos, soldas e cortes (`ligacoes_metalicas.Feito`), com as chaves das barras
        self.resumo = ""                      # para o painel
        self.avisos: list[str] = []
        self.base: list[str] | None = None    # AS.6d: em que barras a macro acabou apoiada, quando é ela que as acha
        self.sem_lugar: set[str] = set()      # AS.6j: do piso, as peças com uma ponta sem lugar para o grampo ou o parafuso
        self.apoios: list[str] | None = None  # AS.10: os perfis que a macro achou sozinha, um por fixação; ficam em `ConjuntoMetalico.base`

    def por(self, chave: str, a, b, perfil: str, funcao: str, articulada: tuple[bool, bool] = (True, True), altura=None, **k) -> None:
        a, b = (tuple(round(float(c), 6) + 0.0 for c in p) for p in (a, b))
        if math.dist(a, b) < bm.COMPRIMENTO_MINIMO:
            return
        giro = bm.giro_para(a, b, altura) if altura is not None else 0.0
        if len(self) >= MAXIMO_DE_BARRAS:
            raise ConjuntoInvalido(f"a macro passa de {MAXIMO_DE_BARRAS} barras; aumente o painel ou o espaçamento")
        k = {"articulada_inicio": articulada[0], "articulada_fim": articulada[1], **k, **bm.do_tirante(perfil)}
        self[chave] = bm.BarraMetalica("", inicio=a, fim=b, perfil=perfil, funcao=funcao, angulo=giro, **k)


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


def _corda(vao: float, flecha: float, fora: float, z0: float) -> tuple:
    """(ponta, ponta, flecha) do banzo curvo que passa nos apoios, na cota `z0`, com a `flecha` no meio do vão, e segue no mesmo arco `fora` m em planta
    além deles, no beiral."""
    raio = arcos.raio_da_flecha(vao, flecha)
    if (meia := vao / 2 + fora) > raio + 1e-9:
        raise ConjuntoInvalido("o beiral passa da ponta do círculo do banzo: diminua o beiral ou a flecha do arco")
    total = raio - math.sqrt(max(0.0, raio * raio - meia * meia))
    return (-fora, z0 + flecha - total), (vao + fora, z0 + flecha - total), round(total, 9)


def _mesa_em_cima(perfil: str) -> bool:
    return perfil.startswith("2L") or (p := pf.catalogo().get(perfil)) is not None and p.forma == "T"


def _tesoura(c: ConjuntoMetalico, v: dict) -> _Barras:
    from estructo.modelo.perfis_metalicos import DE_COSTAS
    from estructo.modelo.perfis_metalicos import perfil as do_catalogo
    a, b = c.pontos
    vao = math.hypot(b[0] - a[0], b[1] - a[1])
    if vao < 0.5:
        raise ConjuntoInvalido("os apoios da tesoura ficam a pelo menos 50 cm em planta")
    d = ((b[0] - a[0]) / vao, (b[1] - a[1]) / vao, 0.0)
    n = (-d[1], d[0], 0.0) if _escalar((-d[1], d[0], 0.0), c.normal) >= 0 else (d[1], -d[0], 0.0)
    if not c.croqui and v["contorno"] in (DUAS_AGUAS, *EM_ARCO) and abs(a[2] - b[2]) > 0.01:
        raise ConjuntoInvalido("esta tesoura tem os dois apoios na mesma cota; com cotas diferentes use uma água ou banzos paralelos")
    t = None if c.croqui else _trelica(v, vao)
    desce, rampa = v["altura"] if v["apoio"] == "Banzo superior" else 0.0, (b[2] - a[2]) / vao
    curvo = v["contorno"] == ARCO_CURVO
    preso = v["banzo_apoio"] == "Articulados"
    saida = _Barras()
    em_pe = (-d[1], d[0], 0.0)                               # com a altura da seção para aí, a largura dela aponta para baixo
    alma = _da_alma(v)

    def altura_do_banzo(nome: str, perfil: str):
        return None if not _deitado(perfil, v) else n if do_catalogo(perfil).forma not in ("U", "Ue") else em_pe if nome == "BS" else (d[1], -d[0], 0.0)

    def virar(nome: str, chave: str, perfil: str) -> None:
        if nome == "BI" and not _deitado(perfil, v) and _mesa_em_cima(perfil):          # AS.4a: as costas da dupla, ou a alma do T, para dentro da tesoura, como no de cima
            saida[chave].angulo = math.pi

    def por_montante(chave: str, p, q, ponto) -> None:
        no_apoio = min(abs(p[0]), abs(p[0] - vao)) <= tr.TOL and abs(p[0] - q[0]) <= tr.TOL
        do_banzo = no_apoio and not curvo and v["perfil_apoio"] == IGUAL_AO_BANZO
        perfil = v["banzo_superior"] if do_banzo else v["montante_do_apoio"] if no_apoio else alma["montante"]
        para_dentro = 1.0 if p[0] < vao / 2 else -1.0
        aberto = do_banzo and do_catalogo(perfil).forma in ("U", "Ue") and _deitado(perfil, v)          # as mesas para dentro da tesoura, como as dos banzos
        saida.por(chave, ponto(p), ponto(q), perfil, "Montante",
                  (not (no_apoio and v["montante_apoio"] == ENGASTADO), True),
                  tuple(para_dentro * x for x in em_pe) if aberto else tuple(para_dentro * x for x in d)
                  if do_catalogo(perfil).forma in (*DE_COSTAS, "2LU") else None)          # as costas no plano da tesoura e os dois lados iguais
    if c.croqui:
        _do_croqui(c, v, saida, lambda p, desvio: _soma((a[0], a[1], a[2] + p[1]), (p[0], d), (1.0, desvio)), n, altura_do_banzo, virar, por_montante, alma)
        return saida
    for r, desvio in _repeticoes(v, n):
        def ponto(p):
            return _soma((a[0], a[1], a[2] - desce + p[1] + rampa * p[0]), (p[0], d), (1.0, desvio))
        for nome, nos, funcao, perfil in (("BS", t.superior, "Banzo", v["superior_curvo" if curvo else "banzo_superior"]),
                                        ("BI", t.inferior, "Banzo inferior", v["inferior_do_curvo" if curvo else "banzo_inferior"])):
            pts = [t.nos[k] for k in nos]
            fora = v["beiral"] if nome == "BS" else 0.0
            if curvo and (nome == "BS" or v["inferior"] == PARALELO):
                p, q, flecha = _corda(vao, v["flecha"], fora if fora >= MINIMA else 0.0, pts[0][1])
                solta = preso and fora < MINIMA
                saida.por(f"{r}{nome}1", ponto(p), ponto(q), perfil, funcao, (solta, solta), None, flecha=flecha, curva_para=bm.ACIMA)
                if texto := bm.erro_da_curva(saida[f"{r}{nome}1"]):
                    raise ConjuntoInvalido(f"{funcao.lower()}: {texto.rstrip('.')}")
                continue
            if fora >= MINIMA:                               # segue a inclinação do primeiro e do último painel
                (x0, z0), (x1, z1), (x2, z2), (x3, z3) = pts[0], pts[1], pts[-2], pts[-1]
                pts = [(x0 - fora, z0 - fora * (z1 - z0) / (x1 - x0)), *pts[1:-1], (x3 + fora, z3 + fora * (z3 - z2) / (x3 - x2))]
            trechos, solta = _retos(pts), preso and fora < MINIMA
            for k, (p, q) in enumerate(trechos, 1):
                saida.por(f"{r}{nome}{k}", ponto(p), ponto(q), perfil, funcao, (solta and k == 1, solta and k == len(trechos)),
                          altura_do_banzo(nome, perfil))
                virar(nome, f"{r}{nome}{k}", perfil)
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
            por_montante(f"{r}M{k}", p, q, ponto)
        for k, (p, q) in enumerate(sorted((t.nos[i], t.nos[j]) for papel, i, j in t.barras if papel == "Diagonal"), 1):
            saida.por(f"{r}D{k}", ponto(p), ponto(q), alma["diagonal"], "Diagonal")
    return saida


def _do_croqui(c, v: dict, saida: _Barras, ponto, n, altura_do_banzo, virar, por_montante, alma: dict) -> None:
    """MET.44b: as barras desenhadas uma a uma, com os perfis e a posição das da tesoura dos parâmetros."""
    from estructo.modelo import croqui_trelica as cq
    curvo, preso = v["contorno"] == ARCO_CURVO, v["banzo_apoio"] == "Articulados"
    for r, desvio in _repeticoes(v, n):
        def no_lugar(p):
            return ponto(p, desvio)

        def por(chave: str, b, p, q, acaba_em_p: bool, acaba_em_q: bool) -> None:
            nome = cq.familia(chave)
            if nome == "M":
                por_montante(r + chave, p, q, no_lugar)
            elif nome == "D":
                saida.por(r + chave, no_lugar(p), no_lugar(q), alma["diagonal"], "Diagonal")
            else:
                perfil = v[{"BS": "superior_curvo", "BI": "inferior_do_curvo"}[nome] if curvo else {"BS": "banzo_superior", "BI": "banzo_inferior"}[nome]]
                saida.por(r + chave, no_lugar(p), no_lugar(q), perfil, "Banzo" if nome == "BS" else "Banzo inferior", (preso and acaba_em_p, preso and acaba_em_q),
                          None if b.flecha else altura_do_banzo(nome, perfil), **({"flecha": b.flecha, "curva_para": bm.ACIMA} if b.flecha else {}))
                if r + chave not in saida:
                    return
                if b.flecha and (texto := bm.erro_da_curva(saida[r + chave])):
                    raise ConjuntoInvalido(f"banzo {chave}: {texto.rstrip('.')}")
                if not b.flecha:
                    virar(nome, r + chave, perfil)
        cq.tesoura(c, por)


def _deitado(perfil: str, v: dict) -> bool:
    """MET.37: o U se deita, a não ser que se peça de pé; no X e no K as barras que se encontram no meio se prendem em chapas, com ele de pé."""
    from estructo.modelo.perfis_metalicos import perfil as do_catalogo
    if v["contorno"] == ARCO_CURVO:                          # AS.4o: o perfil I ou tubo que se curva fica de pé
        return False
    if do_catalogo(perfil).forma in ("U", "Ue"):
        return v["alma"] != "De pé" and v["trelicado"] not in ("X", "K")
    return v["alma"] == "Deitada"


def _da_alma(v: dict) -> dict[str, str]:
    """MET.37: o perfil dos montantes e das diagonais da tesoura: as duas cantoneiras em U por dentro das mesas dos banzos, se couberem, ou o escolhido."""
    from estructo.modelo import perfis_metalicos as pf
    escolhidos = {k: v[k] for k in ("montante", "diagonal")}
    if v["cantoneiras"] == DUAS_DE_COSTAS and {"cantoneiras", "chapa_de_no"} <= valendo(TESOURA, v):
        return {k: _de_costas(p, v["chapa_de_no"]) if pf.perfil(p).forma == "L" else p for k, p in escolhidos.items()}
    banzos = [pf.perfil(v[k]) for k in ("banzo_superior", "banzo_inferior")]
    larguras = {pf.largura_interna(p) for p in banzos}
    if v["cantoneiras"] == DUAS_NAS_ABAS and "chapa_nas_abas" in valendo(TESOURA, v):          # MET.37f
        if not _deitado(v["banzo_superior"], v) or len(larguras) > 1 or not min(larguras) or any(pf.aba_inclinada(p) for p in banzos):
            raise ConjuntoInvalido("as chapas de nó no alinhamento das abas pedem os dois banzos em perfil U deitado, da mesma largura e com as abas de espessura constante")
        if not all(pf.perfil(p).forma == "L" and pf.em_u(p, min(larguras)) for p in escolhidos.values()):
            raise ConjuntoInvalido("as chapas de nó no alinhamento das abas pedem cantoneiras em que as duas caibam entre as abas dos banzos")
    if not _deitado(v["banzo_superior"], v) or v["cantoneiras"] not in (DUAS_EM_U, DUAS_NAS_ABAS) or len(larguras) > 1 or not (largura := larguras.pop()):
        return escolhidos
    pares = {k: pf.em_u(p, largura) if pf.perfil(p).forma == "L" else "" for k, p in escolhidos.items()}
    return pares if all(pares.values()) else escolhidos


def _de_costas(cantoneira: str, chapa: str) -> str:
    """O nome no catálogo das duas de costas, com a chapa de nó entre elas."""
    from estructo.modelo.perfis_metalicos import catalogo
    nome = f"2{cantoneira} ({chapa} mm)"
    if nome not in catalogo():
        raise ConjuntoInvalido(f"{cantoneira}: o catálogo não tem as duas de costas com a chapa de {chapa} mm; escolha outra cantoneira")
    return nome


def com_chapas_de_no(edificio) -> set[str]:
    """MET.37e: as barras das tesouras em que se pediu a chapa em cada nó."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == TESOURA and c.parametros.get("cantoneiras") == DUAS_DE_COSTAS
            and "chapa_de_no" in valendo(TESOURA, {**padroes(TESOURA), **c.parametros}) for i in c.barras.values()}


def com_chapas_nas_abas(edificio) -> dict[str, float]:
    """MET.37f: as barras das tesouras em que se pediram as chapas no alinhamento das abas dos banzos → a espessura delas, em mm."""
    from estructo.modelo import perfis_metalicos as pf
    saida = {}
    for c in edificio.conjuntos_metalicos:
        v = {**padroes(TESOURA), **c.parametros} if c.tipo == TESOURA and c.parametros.get("cantoneiras") == DUAS_NAS_ABAS else {}
        if v and "chapa_nas_abas" in valendo(TESOURA, v):
            aba = max(pf.perfil(v[k]).tf for k in ("banzo_superior", "banzo_inferior"))
            t = next((t for t in CHAPAS_NAS_ABAS if t > aba - 0.01), CHAPAS_NAS_ABAS[-1]) if v["chapa_nas_abas"] == COMO_A_ABA else float(v["chapa_nas_abas"].replace(",", "."))
            saida.update(dict.fromkeys(c.barras.values(), t))
    return saida


def eixos_do_pilar(c: ConjuntoMetalico) -> tuple[Ponto3, float, Ponto3, Ponto3, Ponto3]:
    """(base, comprimento, para cima, a largura, a profundidade) do pilar treliçado."""
    a, b = c.pontos
    if a[2] > b[2]:
        a, b = b, a
    if b[2] - a[2] < 0.5:
        raise ConjuntoInvalido("o pilar treliçado vai da base ao topo: marque pontos com pelo menos 50 cm de altura entre eles")
    t = _unitario([q - p for p, q in zip(a, b)])
    u = _unitario(_soma(c.u, (-_escalar(c.u, t), t)))
    n = tuple(x + 0.0 for x in bm._vetorial(t, u))  # noqa: SLF001
    return a, math.dist(a, b), t, u, n if _escalar(n, c.normal) >= 0 else tuple(-x for x in n)


def _pilar(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, H, t, u, n = eixos_do_pilar(c)
    if c.croqui:
        return _pilar_do_croqui(c, v, a, t, u, n)
    larg, quatro = v["largura"], v["banzos"] == "4"
    x0 = {CENTRO: -larg / 2, BANZO_1: 0.0, BANZO_2: -larg}[v["linha"]]
    fundo = v["profundidade"] if quatro else 0.0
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


def _pilar_do_croqui(c: ConjuntoMetalico, v: dict, a, t, u, n) -> _Barras:
    """MET.44c: as barras desenhadas na face da largura, com os perfis do painel; com 4 banzos, as outras faces saem dela."""
    from estructo.modelo import croqui_trelica as cq
    fundo, dentro, saida = v["profundidade"] if v["banzos"] == "4" else 0.0, v["alma"] != "No plano do treliçado", _Barras()
    barras: list[tuple] = []
    rigida = cq.pilar(c, bool(fundo), lambda *x: barras.append(x))
    for r, desvio in _repeticoes(v, c.normal):
        for chave, *pontas in barras:
            p, q = (_soma(a, (z, u), (f * fundo - fundo / 2, n), (x, t), (1.0, desvio)) for x, z, f in pontas)
            if chave.startswith("BZ"):
                saida.por(r + chave, p, q, v["banzo"], "Banzo", (v["pe"] == "Articulada" and pontas[0][0] <= cq.TOL, False), n if dentro else u)
            elif chave[0] == "T":
                saida.por(r + chave, p, q, v["travessa_rigida" if rigida else "travessa"], "Montante", (not rigida, not rigida))
            else:
                saida.por(r + chave, p, q, v["diagonal"], "Diagonal")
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
    # MET.44c: o do croqui
    niveis: tuple[float, ...] = ()            # m, da base ao topo, onde a alma chega; vazio, painéis iguais
    travessas_levam: bool = False             # o cortante passa de uma diagonal à outra por elas
    motivo: str = ""                          # por que fica fora do cálculo de barra composta
    acima: tuple = ()                         # os trechos dos banzos que não saem da base

    @property
    def ids(self) -> set[str]:
        return {b.id for b in (*self.banzos, *self.acima)} | {b.id for b, *_ in self.alma}

    def painel_em(self, s: float) -> int:
        """O índice do painel em que está a subida `s`."""
        return max(0, sum(x <= s for x in self.niveis[:-1]) - 1) if self.niveis else int(s / self.painel)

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
            if c.croqui:
                q = _trelicado_do_croqui(c, v, f"{c.id}|{r + 1}", nome, minhas, {k[len(prefixo):] for k in c.barras if k.startswith(prefixo)})
                if q is None:
                    desfeitos.append(nome)
                else:
                    saida.append(q)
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


def _trelicado_do_croqui(c: ConjuntoMetalico, v: dict, ident: str, nome: str, minhas: dict, eram: set[str]) -> PilarTrelicado | None:
    """O pilar desenhado no croqui; None se perdeu banzo ou teve banzo mudado de lugar à mão. Com banzos inclinados ou em trechos ele é um pilar para o vento, a planta e a
    fundação, e leva o `motivo` de não ter a conta do conjunto."""
    from estructo.modelo import croqui_trelica as cq
    a, H, t, _u, _n = eixos_do_pilar(c)
    if any(k.startswith("BZ") and k not in minhas for k in eram):
        return None
    cantos = [sorted((b for k, b in minhas.items() if k[:3] == f"BZ{i + 1}"), key=lambda b: _escalar(b.inicio, t)) for i in range(int(v["banzos"]))]
    if not all(cantos):
        return None
    niveis, levam, motivo = cq.composicao(cq.no_vao(cq.de_dados(c.croqui), *cq.medidas_dos_apoios(c)))
    banzos = tuple(x[0] for x in cantos)
    retas = [[q - p for p, q in zip(b.inicio, b.fim)] for b in banzos]
    if not motivo and any(math.dist(x, retas[0]) > PERTO for x in retas):
        return None
    pes = [b.inicio for b in banzos]
    lados = [tuple(q - p for p, q in zip(pes[0], pes[k])) for k in ((1, 3) if len(pes) == 4 else (1,))]
    alma = tuple((b, "ABCD".index(k[1]) % 2 if k[1] in "ABCD" else 0, "Montante" if k[0] == "T" else "Diagonal") for k, b in minhas.items() if k[0] in "TD")
    return PilarTrelicado(ident, nome, banzos, alma, tuple(math.sqrt(_escalar(w, w)) for w in lados), tuple(_unitario(w) for w in lados), t,
                          max((q - p for p, q in zip(niveis, niveis[1:])), default=H), H, all(papel == "Montante" for _b, _e, papel in alma),
                          niveis, levam, motivo, tuple(b for x in cantos for b in x[1:]))


def banzos_de_pilar(edificio) -> set[str]:
    """Os ids dos banzos dos pilares treliçados: levam o vento e apoiam as vigas como o pilar de um perfil só."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == PILAR for k, i in c.barras.items() if k.rpartition("|")[2].startswith("BZ")}


def fazem_de_pilar(edificio) -> set[str]:
    """As barras que levam o vento e apoiam as vigas como o pilar do pavimento: os banzos dos pilares treliçados (D-3145) e as barras com a
    função Pilar (D-3180)."""
    return banzos_de_pilar(edificio) | {b.id for b in edificio.barras_metalicas if b.funcao == bm.PILAR}


@dataclass(frozen=True)
class Prumo:
    """A barra «Pilar» (com as emendadas nela) ou o montante de fechamento que chega de pé ao nível mais baixo: um pilar para a fundação (D-3430)."""
    barras: tuple                             # da base ao topo
    pe: Ponto3
    topo: float                               # cota
    pilar: bool                               # False no montante, que não apoia viga nem laje

    @property
    def id(self) -> str:
        return self.barras[0].id

    @property
    def nome(self) -> str:
        return self.barras[0].nome

    def barra_em(self, cota: float):
        """A que passa pela cota; na emenda, a de baixo."""
        return next((b for b in self.barras if max(b.inicio[2], b.fim[2]) >= cota - PERTO_DA_BASE), self.barras[-1])


def _pe_e_topo(b) -> tuple[Ponto3, Ponto3]:
    return (b.inicio, b.fim) if b.inicio[2] <= b.fim[2] else (b.fim, b.inicio)


def prumos_da_fundacao(edificio) -> list[Prumo]:
    """Os prumos com o pé no nível mais baixo, fora do lugar de um pilar da planta: ali vale a fundação do pilar."""
    barras = [b for b in getattr(edificio, "barras_metalicas", None) or () if b.funcao in (bm.PILAR, bm.MONTANTE)]
    inst = edificio.instancias() if barras else []
    if not inst:
        return []
    base = min(i.cota for i in inst)
    linhas: dict[str, list] = {}
    raiz = bm.linhas_de_pilar(edificio)
    for b in barras:
        pe, topo = _pe_e_topo(b)
        if b.comprimento >= bm.COMPRIMENTO_MINIMO and topo[2] - pe[2] >= DE_PE * b.comprimento:
            linhas.setdefault(raiz.get(b.id, b.id), []).append(b)
    saida, ocupados = [], None
    for grupo in linhas.values():
        grupo.sort(key=lambda b: _pe_e_topo(b)[0][2])
        pe = _pe_e_topo(grupo[0])[0]
        if abs(pe[2] - base) > PERTO_DA_BASE:
            continue
        if ocupados is None:
            ocupados = _secoes_na_base(edificio, inst[0].pavimento_id)
        if any(pg.ponto_no_poligono(pe[:2], c) != pg.FORA for c in ocupados) or any(math.dist(pe, q.pe) <= PERTO for q in saida):
            continue
        saida.append(Prumo(tuple(grupo), pe, max(_pe_e_topo(b)[1][2] for b in grupo), grupo[0].funcao == bm.PILAR))
    return saida


def _secoes_na_base(edificio, pavimento_id: str) -> list:
    """Os contornos dos pilares da planta que nascem nela."""
    from estructo.geometria.solidos import contorno_do_pilar
    return [contorno_do_pilar(p, p.lances[0]) for p in edificio.pilares if p.nasce_pavimento_id == pavimento_id and p.lances]


def pilares_da_fundacao(edificio, so_os_que_apoiam: bool = False) -> list:
    """Os pilares do edifício e, para a fundação, cada pilar treliçado (D-3146) e cada prumo (D-3430) que chega ao nível mais baixo como um pilar
    só: a seção é o retângulo em volta dos perfis. `so_os_que_apoiam`: sem os montantes de fechamento. Sem nenhum, a própria lista do edifício."""
    feitos = pilares_trelicados(edificio)[0] if getattr(edificio, "conjuntos_metalicos", None) else []
    prumos = [q for q in prumos_da_fundacao(edificio) if q.pilar or not so_os_que_apoiam]
    if not feitos and not prumos:
        return edificio.pilares
    inst, saida = edificio.instancias(), list(edificio.pilares)
    pes = [(q.id, q.nome, q.pe, q.pe[2] + q.comprimento * q.t[2], q.banzos, q.eixos[0]) for q in feitos if q.t[2] >= DE_PE]
    pes += [(q.id, q.nome, q.pe, q.topo, q.barras[:1], None) for q in prumos]
    for ident, nome, pe, topo, barras, u in pes:
        if not inst or abs(pe[2] - inst[0].cota) > PERTO_DA_BASE:
            continue
        acima = [i for i in inst[1:] if i.cota <= topo + PERTO_DA_BASE] or inst[1:2]
        if acima:
            saida.append(_como_pilar(ident, nome, pe, barras, u, inst[0].pavimento_id, list(dict.fromkeys(i.pavimento_id for i in acima))))
    return saida


def _como_pilar(ident: str, nome: str, pe, barras, u, nasce: str, plantas: list[str]):
    """O `Pilar` com o retângulo em volta dos perfis de `barras`; `u`: a direção de um lado, None para a da seção da barra."""
    from estructo.aco.secoes import secao
    from estructo.modelo.elementos import LancePilar, Pilar
    if u is None:
        _x, larg, _alt = bm.eixos_locais(barras[0].inicio, barras[0].fim, barras[0].angulo)
        u = _unitario((larg[0], larg[1], 0.0))
    v = (-u[1], u[0], 0.0)
    cantos = []
    for b in barras:
        s, (_x, larg, alt) = secao(b.perfil), bm.eixos_locais(b.inicio, b.fim, b.angulo)
        cantos += [_soma(_pe_e_topo(b)[0], (i * s.b / 2, larg), (j * s.h / 2, alt)) for i in (-1, 1) for j in (-1, 1)]
    nu, nv = ([_escalar([a - c for a, c in zip(p, pe)], w) for p in cantos] for w in (u, v))
    lado_b, lado_h, giro = max(nu) - min(nu), max(nv) - min(nv), math.atan2(u[1], u[0])
    if lado_b > lado_h:                                  # b é o lado menor, como no pilar de concreto: o L da sapata acompanha o maior
        lado_b, lado_h, giro = lado_h, lado_b, giro - math.pi / 2
    giro = math.pi / 2 - (math.pi / 2 - giro) % math.pi  # em (−90°, 90°]
    return Pilar(nome=nome, id=ident, x=pe[0], y=pe[1], angulo=round(giro, 12) + 0.0, insercao="Centro", nasce_pavimento_id=nasce,
                 morre_pavimento_id=plantas[-1], lances=[LancePilar(i, b=round(lado_b, 6), h=round(lado_h, 6)) for i in plantas])


def _contornos_da_barra(b) -> list[list[tuple[float, float]]]:
    """O perfil na planta, no pé da barra; os dois, no de dupla cantoneira."""
    from estructo.modelo.perfis_metalicos import contornos, perfil
    _x, larg, alt = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    return [[_soma(_pe_e_topo(b)[0], (u, larg), (v, alt))[:2] for u, v in c.contorno] for c in contornos(perfil(b.perfil))]


def contornos_dos_banzos(q: PilarTrelicado) -> list[list[tuple[float, float]]]:
    """O contorno de cada banzo na planta; os dois, no de dupla cantoneira."""
    return [c for b in q.banzos for c in _contornos_da_barra(b)]


def contornos_do_prumo(q: Prumo, cota: float) -> list[list[tuple[float, float]]]:
    return _contornos_da_barra(q.barra_em(cota))


def perfis_do_pilar(edificio, pilar, pavimento_id: str) -> list[list[tuple[float, float]]]:
    """Os contornos (planta, m) dos perfis do pilar metálico: os banzos do treliçado, o do prumo ou o do pilar de um perfil só.
    Vazio no de concreto."""
    from estructo.geometria.solidos import contorno_do_pilar
    if getattr(edificio, "conjuntos_metalicos", None):
        q = next((q for q in pilares_trelicados(edificio)[0] if q.id == pilar.id), None)
        if q is not None:
            return contornos_dos_banzos(q)
    prumo = next((q for q in prumos_da_fundacao(edificio) if q.id == pilar.id), None)
    if prumo is not None:
        return contornos_do_prumo(prumo, prumo.pe[2])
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


def banzos_na_fundacao(edificio) -> dict[str, str]:
    """{banzo: o id do pilar treliçado dele}, dos que chegam ao nível mais baixo: na fundação, quem está na lista é o pilar inteiro (D-3146)."""
    feitos = pilares_trelicados(edificio)[0] if getattr(edificio, "conjuntos_metalicos", None) else []
    inst = edificio.instancias() if feitos else []
    base = min((i.cota for i in inst), default=0.0)
    return {b.id: q.id for q in feitos if inst and q.t[2] >= DE_PE and abs(q.pe[2] - base) <= PERTO_DA_BASE for b in q.banzos}


def banzos_por_pilar(edificio) -> dict[str, set[str]]:
    """{id do pilar metálico na fundação: ids das barras que chegam a ela}, dos pilares treliçados e dos prumos (D-3430)."""
    return {**{q.id: {b.id for b in q.banzos} for q in pilares_trelicados(edificio)[0]}, **{q.id: {q.id} for q in prumos_da_fundacao(edificio)}}


def _painel(saida: _Barras, chave: str, cantos, arranjo: str, perfil: str, par: bool = True, altura=None) -> None:
    """As diagonais do quadro (pé 1, pé 2, topo 2, topo 1). `altura`: para onde vai a altura da seção."""
    a, b, c, d = cantos
    k = {"so_tracao": arranjo == X_TRACAO}
    if arranjo == V_INVERTIDO:
        pares = ((a, _entre(d, c, 0.5)), (b, _entre(d, c, 0.5)))
    elif arranjo == DIAGONAL:
        pares = ((a, c),) if par else ((b, d),)
    else:
        pares = ((a, c), (b, d))
    for j, (p, q) in enumerate(pares, 1):
        saida.por(f"{chave}.{j}" if len(pares) > 1 else chave, p, q, perfil, "Contraventamento", altura=altura, **k)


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
    arcos: list = field(default_factory=list)  # AS.4f: de cada linha, o `arcos.Arco` da viga curva ou None
    barras: list[str] = field(default_factory=list)           # as que formam os pórticos, em todas as posições

    def comprimento(self, linha: int) -> float:
        return math.dist(*self.linhas[linha]) if self.arcos[linha] is None else self.arcos[linha].comprimento

    def no(self, linha: int, s: float, posicao: float) -> Ponto3:
        a, b = self.linhas[linha]
        p = _entre(a, b, s / math.dist(a, b)) if self.arcos[linha] is None else self.arcos[linha].em(s)
        return _soma(p, (posicao, self.n))

    def normal(self, linha: int, s: float) -> Ponto3:
        """A da água, para cima; no arco, a do ponto."""
        a = self.arcos[linha]
        return _normal_da_agua(self.linhas[linha] if a is None else ((0.0, 0.0, 0.0), a.girar(a.x, a.angulo(s))), self.n)

    def em_planta(self, linha: int, s0: float, s1: float) -> float:
        """m: a projeção horizontal do trecho."""
        p, q = self.no(linha, s0, 0.0), self.no(linha, s1, 0.0)
        return math.hypot(q[0] - p[0], q[1] - p[1])


def _separados(conjuntos, base) -> tuple[set[str], set[str], set[frozenset]]:
    """As barras dos pórticos do mesmo trecho de `base`, as dos outros trechos que uma cópia separou dele (D-4244) e o lugar das que as tesouras do
    trecho dão. A tesoura leva todas as barras dela, também as que ganhou depois da cópia."""
    tesouras = [set(c.barras.values()) for c in conjuntos if c.tipo == TESOURA]

    def inteiro(ids) -> set[str]:
        ids = set(ids)
        return ids.union(*(t for t in tesouras if t & ids))
    minhas, outras = inteiro(base), set()
    trechos = [inteiro(g) for c in conjuntos for g in c.copias]
    for g in trechos:
        if g & minhas:
            minhas |= g
    for g in trechos:
        outras |= g
    # no pórtico comum aos dois trechos fica uma barra só em cada lugar, e ela pode ser da tesoura do outro
    lugares = set()
    for c in conjuntos:
        if c.tipo == TESOURA and minhas.intersection(c.barras.values()):
            try:
                lugares.update(_lugar(b) for b in gerar(c).values())
            except ConjuntoInvalido:
                pass
    return minhas, outras - minhas, lugares


def _do_trecho(posicoes: dict[float, set[str]], minhas: set[str], outras: set[str]) -> list[float]:
    """As posições do meu trecho. A do pórtico que nenhum dos dois conhece, lançado depois da cópia, é do trecho mais perto."""
    meus = [p for p, ids in posicoes.items() if ids & minhas]
    deles = [p for p, ids in posicoes.items() if ids & outras and p not in meus]
    return [p for p in posicoes if p in meus or p not in deles
            and min(abs(p - q) for q in meus) <= min((abs(p - q) for q in deles), default=math.inf)]


def porticos(barras, base, pilares=(), eixos=(), conjuntos=()) -> Porticos:
    """`barras`: as do edifício; `base`: ids escolhidos; `pilares`: (x, y) em planta; `eixos`: os da macro, que dizem de que lado se conta;
    `conjuntos`: as macros do edifício, que separam a cópia do original."""
    barras = list(barras)
    base = set(base)
    escolhidas = [b for b in barras if b.id in base and math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) > 0.3 * b.comprimento]
    if not escolhidas:
        raise ConjuntoInvalido("escolha as vigas de cobertura ou os banzos superiores de um pórtico")
    if curva := next((b for b in escolhidas if b.flecha and abs(bm.arco(b).fora[2]) > 0.02), None):              # D-3507
        raise ConjuntoInvalido(f"{curva.nome} se curva para fora do plano do pórtico: sobre ela, lance as barras uma a uma")
    p0 = escolhidas[0]
    d = _unitario((p0.fim[0] - p0.inicio[0], p0.fim[1] - p0.inicio[1], 0.0))
    x, y = eixos or EIXOS
    como_era = d[0] * x[0] + d[1] * x[1], d[0] * y[0] + d[1] * y[1]                 # `d` antes dos giros e espelhos da macro
    if tuple(round(c, 4) for c in como_era) < (0.0, 0.0):       # o zero vem com o resto do giro e do arredondamento das barras refeitas
        d, como_era = tuple(-c for c in d), tuple(-c for c in como_era)
    n, o = (*(como_era[0] * q - como_era[1] * p for p, q in zip(x, y)), 0.0), p0.inicio

    def local(p):
        w = [x - y for x, y in zip(p, o)]
        return _escalar(w, d), p[2], _escalar(w, n)

    def lida(b):
        """((s, z) do pé, (s, z) do alto, posição, (s, z) do meio) da barra paralela ao pórtico, ou None."""
        p, q, meio = local(b.inicio), local(b.fim), local(bm.ponto_em(b, bm.desenvolvimento(b) / 2))
        if abs(p[2] - q[2]) > 0.05 or abs(p[0] - q[0]) < 0.05 or abs(p[2] - meio[2]) > 0.05:
            return None
        p, q = (p, q) if (round(p[1], 3), p[0]) <= (round(q[1], 3), q[0]) else (q, p)
        return p[:2], q[:2], (p[2] + q[2]) / 2, meio[:2]
    minhas = [(b, m) for b in escolhidas if (m := lida(b)) is not None and abs(m[2]) <= 0.05]
    minhas.sort(key=lambda x: min(x[1][0][0], x[1][1][0]))
    achadas: list[list[tuple[float, str]]] = [[] for _ in minhas]
    for b in barras:
        m = lida(b) if b.funcao in APOIAM or b.id in base else None
        for k, (_b, ref) in enumerate(minhas if m else ()):
            if all(math.dist(m[i], ref[i]) <= 0.05 for i in (0, 1, 3)):
                achadas[k].append((m[2], b.id))
    posicoes = sorted(p for p, _i in achadas[0] if all(any(abs(p - q) <= 0.05 for q, _i in outras) for outras in achadas[1:]))
    posicoes = [0.0 if abs(p) <= 0.05 else p for k, p in enumerate(posicoes) if k == 0 or p - posicoes[k - 1] > 0.05]
    em_cada = {p: {i for linha in achadas for q, i in linha if abs(p - q) <= 0.05} for p in posicoes}
    if any(c.copias for c in conjuntos):
        do_trecho, dos_outros, lugares = _separados(conjuntos, {b.id for b, _m in minhas})
        dos_porticos = set().union(*em_cada.values())
        posicoes = _do_trecho(em_cada, do_trecho | {b.id for b in barras if b.id in dos_porticos and _lugar(b) in lugares}, dos_outros)
    linhas = [tuple(_soma((o[0], o[1], z), (s, d)) for s, z in ref[:2]) for _b, ref in minhas]
    curvas = [_arco_da_linha(b, linha) for (b, _ref), linha in zip(minhas, linhas)]
    nos, apoios = [], []
    pontas = [p for b in barras if b.funcao not in (*bm.NAO_CRUZAM, "Terça") for p in (b.inicio, b.fim) if abs(_escalar([x - y for x, y in zip(p, o)], n)) <= PERTO]
    for (a, b), curva in zip(linhas, curvas):
        L, eixo = math.dist(a, b) if curva is None else curva.comprimento, _unitario([y - x for x, y in zip(a, b)])
        dentro = [0.0, L]
        for p in pontas:
            s = _escalar([x - y for x, y in zip(p, a)], eixo) if curva is None else curva.abscissa(p)
            if 0.0 < s < L and math.dist(p, _soma(a, (s, eixo)) if curva is None else curva.em(s)) <= PERTO and min(abs(s - t) for t in dentro) > 0.30:
                dentro.append(s)
        nos.append(sorted(dentro))
        plano, em_planta = _unitario((eixo[0], eixo[1], 0.0)), math.hypot(eixo[0], eixo[1])
        sob = []
        for x, y in pilares:
            w = (x - a[0], y - a[1], 0.0)
            s = _escalar(w, plano)
            if abs(_escalar(w, n)) <= 0.30 and -0.30 <= s <= math.dist(a, b) * em_planta + 0.30:
                sob.append(min(L, max(0.0, s / em_planta)) if curva is None else curva.no_prumo(_soma(a, (s, plano)), plano))
        apoios.append((min(sob) if sob and min(sob) < L / 3 else 0.0, max(sob) if sob and max(sob) > 2 * L / 3 else L))
    return Porticos(linhas, n, posicoes, nos, apoios, [b.id for b, _m in minhas], curvas, sorted({i for p in posicoes for i in em_cada[p]}))


def _arco_da_linha(b, linha):
    """O arco da barra curva no sentido da linha, do ponto baixo ao alto."""
    a = bm.arco(b)
    if a is None or math.dist(linha[0], b.inicio) <= math.dist(linha[1], b.inicio):
        return a
    return replace(a, x=tuple(-c for c in a.x), a0=-a.a1, a1=-a.a0)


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
        L = g.comprimento(k)
        s = g.nos[k] if v["posicao"] == NOS else [L * i / _partes(L, v["espacamento"]) for i in range(_partes(L, v["espacamento"]) + 1)]
        rampa = math.hypot(b[0] - a[0], b[1] - a[1]) / math.dist(a, b)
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
            antes, depois = (x - s[i - 1]) / 2 if i else recuo[0], (s[i + 1] - x) / 2 if i + 1 < len(s) else recuo[len(s) - 1]
            faixa = antes + depois
            planta = faixa * rampa if g.arcos[k] is None else g.em_planta(k, x - antes, x + depois)
            p, normal = g.no(k, x, 0.0), g.normal(k, x)
            mesma = next((t for t in tercas if math.dist(t["p"], p) <= 0.05), None)          # a da cumeeira serve às duas águas
            if mesma is None:
                tercas.append({"p": p, "normal": normal, "inclinada": faixa, "planta": planta, "virada": virada, "linha": k})
            else:
                mesma["normal"] = _unitario(_soma(mesma["normal"], (1.0, normal)))
                mesma["inclinada"] += faixa
                mesma["planta"] += planta
    return tercas, baixos


def _tercas(c: ConjuntoMetalico, v: dict, g: Porticos, aberturas=()) -> _Barras:
    from estructo.modelo import aberturas_cobertura as ac
    tercas, baixos = _filas_das_tercas(v, g)
    abertos = ac.vaos_da_macro(aberturas, c, v, g, tercas) if aberturas else []
    saida, x = _Barras(), g.posicoes
    continuas = v["apoio"] != BIAPOIADAS
    transpasses = _transpasses(v, x) if v["apoio"] == COM_TRANSPASSE else ()
    chapa = next((t for t, _n in bm.chapas_mais_grossas(v["perfil"]) if transpasses and _texto_da_chapa(t) == v["chapa_extremo"]), 0.0)
    if chapa and len(x) < 4:
        raise ConjuntoInvalido("a chapa mais grossa nos vãos extremos precisa de quatro pórticos ou mais")
    vaos = [(x[0], x[-1])] if continuas else list(zip(x, x[1:]))
    for k, t in enumerate(tercas, 1):
        permanente, variavel = v["permanente"] * t["inclinada"], v["variavel"] * t["planta"]
        for j, (p, q) in enumerate(vaos, 1):
            p, q = p - (v["balanco"] if j == 1 else 0.0), q + (v["balanco"] if j == len(vaos) else 0.0)
            for m, (de, ate, *_cortadas) in enumerate(ac.cortar(abertos, k - 1, p, q) if abertos else [(p, q, False, False)]):
                dela = _no_pedaco(transpasses, de - p, ate - p, abertos)
                pontas = [_soma(t["p"], (z, g.n)) for z in ((ate, de) if t["virada"] else (de, ate))]
                saida.por((f"{k}.{j}" if len(vaos) > 1 else str(k)) + _letra(m), *pontas, v["perfil"], "Terça", (True, True), t["normal"],
                          carga_permanente=round(permanente, 6), carga_variavel=round(variavel, 6),
                          transpasses=tuple((round(ate - de - s, 6), depois, antes) for s, antes, depois in reversed(dela)) if t["virada"] else dela,
                          chapa_extremo=chapa if ate - de > q - p - PERTO else 0.0)              # no pedaço, a chapa fina: a grossa é só dos vãos das pontas da linha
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


def _cobertura(c: ConjuntoMetalico, v: dict, g: Porticos, barras, vaos=()) -> _Barras:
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
                deitada = None if g.arcos[k] is None else g.normal(k, (s + t) / 2)           # AS.4r, D-4062: a aba no plano do painel
                _painel(saida, f"D{nome}", (g.no(k, s, p), g.no(k, s, q), g.no(k, t, q), g.no(k, t, p)), v["arranjo"], v["perfil"], i % 2 == 1, deitada)
            for i, s in enumerate(cortes if v["escoras"] else (), 1):
                a, b = g.no(k, s, p), g.no(k, s, q)
                if any(abs(x.local(a)[2]) <= PERTO_DA_CUMEEIRA and x.passa(a, b) for x in vaos):          # D-4049: a escora não atravessa o vão; `escoras_cortadas` avisa
                    continue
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
    return {"pilares": [*((p.x, p.y) for p in edificio.pilares), *prumos], "vigas": vigas, "secoes": el.pilares_do(edificio), "folgas": el.folgas_do(edificio), "base": min((i.cota for i in edificio.instancias()), default=0.0),
            "grupos": [set(c.barras.values()) for c in edificio.conjuntos_metalicos if c.tipo == TERCAS],
            "aberturas": [c for c in edificio.conjuntos_metalicos if c.tipo == ABERTURA],
            "paredes": [c for c in edificio.conjuntos_metalicos if c.tipo == FECHAMENTO],
            "abertos": [c for c in edificio.conjuntos_metalicos if c.tipo == ABRIR],
            "tercas": [c for c in edificio.conjuntos_metalicos if c.tipo == TERCAS], "edificio": edificio}


def gerar(conjunto: ConjuntoMetalico, barras=(), pilares=(), vigas=(), base: float = 0.0, grupos=(), aberturas=(),
          paredes=(), secoes=(), folgas=None, edificio=None, conjuntos=None, abertos=(), tercas=()) -> _Barras:
    """Chave → barra, sem nome. Do edifício: `barras`; (x, y) dos pilares; (ponta, ponta, cota do topo, altura) das vigas; cota do nível mais
    baixo; os ids das terças de cada macro delas; as macros de abertura e de fechamento; as seções dos pilares em planta; a folga do suporte de cada longarina;
    o próprio `edificio`, em que a escada e o guarda-corpo acham as vigas; as macros como ficam, quando já não são as dele; e as macros de abertura na cobertura e de terças."""
    v = conferir(conjunto.tipo, conjunto.parametros)
    if conjunto.tipo in SEM_BARRAS:
        return {}
    if conjunto.tipo in DE_AGUA:
        return _Barras()
    conjuntos = edificio.conjuntos_metalicos if conjuntos is None and edificio is not None else conjuntos or ()
    if conjunto.tipo == VAZAR:                                             # AS.9s: o vão pequeno não tem barra nenhuma
        from estructo.modelo import aberturas_piso as ap
        return ap.barras(conjunto, v, edificio)
    if abertos and conjunto.tipo in (CORRENTES, MAOS, COBERTURA):          # AS.9d: a travessa do vão não é uma linha de terça
        do_vao = {i for c in abertos for i in c.barras.values()}
        barras = [b for b in barras if b.id not in do_vao]
    if conjunto.tipo == ABRIR:
        from estructo.modelo import aberturas_cobertura as ac
        minhas = set(conjunto.barras.values())
        saida = ac.abertura(conjunto, v, [b for b in barras if b.id not in minhas], tercas, pilares, conjuntos)
    elif conjunto.tipo in ENCOSTAM:
        from estructo.modelo import aberturas_metalicas as ma
        from estructo.modelo import encosto_longarinas as el
        from estructo.modelo import macros_secundarias as ms
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        if conjunto.tipo in POR_CANTOS and len(conjunto.pontos) != 4 and not (conjunto.tipo in (FECHAMENTO, ABERTURA) and len(conjunto.pontos) >= 7):
            raise ConjuntoInvalido("faltam pontos")
        saida = (ma.abertura(conjunto, v, outras, paredes, pilares) if conjunto.tipo == ABERTURA else ms.correntes(conjunto, v, outras, grupos, _vaos_das(tercas, abertos, barras, pilares, conjuntos)) if conjunto.tipo == CORRENTES else ms.maos(conjunto, v, outras, pilares, conjuntos)
                 if conjunto.tipo == MAOS else ms.fechamento(conjunto, v, outras, pilares, vigas, base, ma.vaos(aberturas)))
        el.aplicar(conjunto, saida, paredes, barras, secoes, folgas)
    elif conjunto.tipo == GUARDA_CORPO:
        from estructo.modelo import macros_guarda_corpo as mg
        saida = mg.guarda_corpo(conjunto, v, barras, edificio, conjuntos)
    elif conjunto.tipo == PISO:
        from estructo.modelo import macros_piso as mp
        return mp.piso(conjunto, v, edificio)
    elif conjunto.tipo in POR_BARRAS:
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        g = porticos(outras, conjunto.base, pilares, conjunto.eixos, conjuntos)
        saida = _tercas(conjunto, v, g, abertos) if conjunto.tipo == TERCAS else _cobertura(conjunto, v, g, outras, _vaos_que_servem(tercas, abertos, barras, pilares, conjuntos) if v["escoras"] else ())
    else:
        if len(conjunto.pontos) != (4 if conjunto.tipo == VERTICAL else 2):
            raise ConjuntoInvalido("faltam pontos")
        if conjunto.tipo == ESCADA:
            from estructo.modelo import macros_escada as me
            return me.escada(conjunto, v, edificio)
        if conjunto.tipo == ESCADA_LU:
            from estructo.modelo import macros_escada_giro as eg
            return eg.escada_com_giro(conjunto, v, edificio)
        if conjunto.tipo == ESCADA_CENTRAL:
            from estructo.modelo import macros_escada_central as ec
            return ec.escada_central(conjunto, v, edificio)
        if conjunto.tipo == MARINHEIRO:
            from estructo.modelo import macros_marinheiro as mm
            if edificio is not None:                                              # as barras como ficam, e não as que o edifício ainda tem
                edificio = copy.copy(edificio)
                edificio.barras_metalicas = list(barras)
            return mm.escada_marinheiro(conjunto, v, edificio)
        if conjunto.tipo == HELICOIDAL:
            from estructo.modelo import macros_helicoidal as mh
            if edificio is not None:
                edificio = copy.copy(edificio)
                edificio.barras_metalicas = list(barras)
            return mh.escada_helicoidal(conjunto, v, edificio)
        saida = {TESOURA: _tesoura, PILAR: _pilar, VERTICAL: _vertical}[conjunto.tipo](_como_lancado(conjunto), v)
        _levar_pelos_eixos(conjunto, saida)
    if not saida:
        raise ConjuntoInvalido("nenhuma barra com estes parâmetros")
    return saida


def _vaos_das(tercas, abertos, barras, pilares, conjuntos=()) -> list:
    from estructo.modelo import aberturas_cobertura as ac
    return [x for t in tercas for x in ac.das_tercas(abertos, t, barras, pilares, conjuntos)] if abertos else []


def _vaos_que_servem(tercas, abertos, barras, pilares, conjuntos=()) -> list:
    """Como `_vaos_das`, sem as aberturas que já não cabem: quem as avisa é a verificação."""
    saida = []
    for t in tercas:
        for a in abertos:
            try:
                saida += _vaos_das([t], [a], barras, pilares, conjuntos)
            except ConjuntoInvalido:
                pass
    return saida


def _como_lancado(c: ConjuntoMetalico) -> ConjuntoMetalico:
    """A macro lançada por pontos antes dos giros e espelhos da planta. Ela conta o lado de cada seção pelo sentido dos pontos, que o espelho não
    inverte: faz-se como nasceu, e as barras é que giram e se espelham (D-4242)."""
    if not c.eixos:
        return c
    x, y = c.eixos

    def voltar(p):
        return (p[0] * x[0] + p[1] * x[1], p[0] * y[0] + p[1] * y[1], p[2])
    return replace(c, pontos=[voltar(p) for p in c.pontos], u=voltar(c.u), normal=voltar(c.normal), eixos=())


def _levar_pelos_eixos(c: ConjuntoMetalico, barras: dict) -> None:
    if c.eixos:
        x, y = c.eixos
        for b in barras.values():
            bm.transformar_em_planta(b, lambda p: tuple(p[0] * i + p[1] * j for i, j in zip(x, y)), espelho=x[0] * y[1] - x[1] * y[0] < 0.0)
            b.inicio, b.fim = (tuple(round(q, 6) + 0.0 for q in p) for p in (b.inicio, b.fim))


def painel_da_vista(vista, a, b) -> list[Ponto3]:
    """Os quatro cantos (pé 1, pé 2, topo 2, topo 1) do retângulo da vista com `a` e `b` em cantos opostos."""
    (xa, ya, _), (xb, yb, _) = vista.no_plano(a), vista.no_plano(b)
    x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
    return [vista.no_espaco(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


# --- as aberturas do piso (AS.6e) --------------------------------------------------------------------------------------
POLIGONAL, CIRCULAR = "Poligonal", "Circular"                  # e `RETANGULAR`, o da calha
FLECHA_DO_ARCO = 0.002                    # m, entre o círculo e os lados com que ele se desenha e se corta


class Abertura(NamedTuple):
    contorno: list[Ponto3]
    circulo: tuple[Ponto3, float] | None = None              # (centro, raio)


def quantos_por_abertura(c: ConjuntoMetalico) -> list[int]:
    return list(c.aberturas) or [4] * (max(0, len(c.pontos) - 4) // 4)


def com_aberturas(c: ConjuntoMetalico, pontos, quantos) -> ConjuntoMetalico:
    """A macro do piso com estas aberturas; `pontos` são os de todas elas, sem os quatro cantos."""
    return replace(c, pontos=[*c.pontos[:4], *pontos], aberturas=[] if all(n == 4 for n in quantos) else list(quantos))


def aberturas(c: ConjuntoMetalico) -> list[Abertura]:
    saida, k = [], 4
    for n in quantos_por_abertura(c):
        q = c.pontos[k:k + n]
        k += n
        saida.append(Abertura(circulo(*q), (q[0], math.dist(q[0][:2], q[1][:2]))) if n == 2 else Abertura(list(q)))
    return saida


def circulo(centro, borda) -> list[Ponto3]:
    """O polígono do círculo, a partir do ponto da borda, com a flecha dos lados até `FLECHA_DO_ARCO`."""
    dx, dy = borda[0] - centro[0], borda[1] - centro[1]
    r = max(math.hypot(dx, dy), FLECHA_DO_ARCO)
    n = 4 * max(6, math.ceil(math.pi / math.acos(1.0 - FLECHA_DO_ARCO / r) / 4 - 1e-9))
    return [(centro[0] + dx * math.cos(g) - dy * math.sin(g), centro[1] + dx * math.sin(g) + dy * math.cos(g), centro[2])
            for g in (2 * math.pi * i / n for i in range(n))]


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
    """A macro da barra; a do piso se acha por qualquer peça dele (AS.6)."""
    return next((c for c in edificio.conjuntos_metalicos if ident in _pecas_que_a_mostram(c)), None)


def _pecas_que_a_mostram(c: ConjuntoMetalico) -> set[str]:
    return {*c.barras.values(), *(c.criadas.values() if c.tipo == PISO else ())}


def proximo_nome(edificio, tipo: str) -> str:
    usados, k = {c.nome for c in edificio.conjuntos_metalicos}, 1
    while f"{PREFIXOS[tipo]}{k}" in usados:
        k += 1
    return f"{PREFIXOS[tipo]}{k}"


def inteiros(edificio, ids) -> list[str]:
    """Os ids das macros com todas as barras que ainda existem em `ids`: elas acompanham o que se faz com as barras. A telha acompanha as terças ou as
    longarinas em que se apoia. No piso valem também as chapas."""
    ids = set(ids)
    existem = {b.id for b in (*edificio.barras_metalicas, *edificio.chapas_metalicas)} if edificio.conjuntos_metalicos else set()
    saida = [c for c in edificio.conjuntos_metalicos if (vivas := existem.intersection(c.base if c.tipo in (*SEM_BARRAS, *DE_AGUA) else _pecas_que_a_mostram(c))) and vivas <= ids]
    pisos = {c.id for c in saida if c.tipo == PISO}
    saida += [c for c in edificio.conjuntos_metalicos if c.tipo == GUARDA_CORPO and pisos.intersection(c.base) and all(c is not x for x in saida)]      # AS.6d: o lançado no piso vai com ele
    ids_das_barras = [i for c in saida for i in c.barras.values() if i in existem and i not in ids]
    criadas = [i for c in saida for i in c.criadas.values() if i not in ids]                    # AS.5: as chapas vão com a macro
    if criadas:
        from estructo.modelo.pecas_soldadas import CAMPOS
        existem = {o.id for campo in CAMPOS for o in getattr(edificio, campo)}
    return [*(c.id for c in saida if c.id not in ids), *ids_das_barras, *(i for i in criadas if i in existem)]


def _nome_da_barra(conjunto: str, chave: str) -> str:
    r, _, resto = chave.rpartition("|")
    return f"{conjunto}{'.' + r if r else ''}-{resto}"


def _na_repeticao(c: ConjuntoMetalico, barras: dict[str, str]) -> dict[str, str]:
    """As `barras` de antes com as chaves da quantidade de agora: a única passa a ser a primeira de várias, e a primeira, a única. Assim ela guarda os
    ids, e as ligações, as folgas e os travamentos que apontam para eles."""
    if all(p.chave != "quantidade" for p in PARAMETROS[c.tipo]):
        return barras
    varias = c.parametros.get("quantidade", 1) > 1
    if varias == any("|" in k for k in barras):
        return barras
    return {f"1|{k}": i for k, i in barras.items()} if varias else {k[2:] if k.startswith("1|") else k: i for k, i in barras.items()}


def _lugar(b) -> frozenset:
    pontos = (b.inicio, b.fim) if not b.flecha else (b.inicio, bm.ponto_em(b, bm.desenvolvimento(b) / 2), b.fim)
    return frozenset(tuple(round(c, 2) + 0.0 for c in p) for p in pontos)


def em_retas(barras, minimo: float = 0.0) -> list:
    """AS.4f: as barras com cada perfil curvo trocado pelos trechos retos da linha dele, a até 1 mm do arco; `minimo` (m, em planta) deixa de fora
    os trechos quase a prumo."""
    saida = []
    for b in barras:
        if not b.flecha:
            saida.append(b)
            continue
        pontos = bm.linha(b)
        saida += [replace(b, inicio=p, fim=q, flecha=0.0) for p, q in zip(pontos, pontos[1:]) if math.dist(p[:2], q[:2]) >= minimo]
    return saida


def _encosta(minhas, outras) -> bool:
    """Se a ponta de uma de `minhas` está sobre uma de `outras`, ou a até meia altura do perfil dela (a mão-francesa na mesa)."""
    if not minhas or not outras:
        return False
    import numpy as np

    from estructo.modelo.perfis_metalicos import catalogo
    outras = em_retas(outras)
    p = np.array([q for b in minhas for q in (b.inicio, b.fim)])[:, None, :]
    a, u = np.array([b.inicio for b in outras]), np.array([np.subtract(b.fim, b.inicio) for b in outras])
    folga = np.array([PERTO + (catalogo()[b.perfil].h / 2000 if b.perfil in catalogo() else 0.0) for b in outras])
    t = np.clip(((p - a) * u).sum(axis=2) / (u * u).sum(axis=1), 0.0, 1.0)
    return bool((np.linalg.norm(p - a - t[..., None] * u, axis=2) <= folga).any())


def _a_mesma(tipo: str, chave: str) -> str:
    """A chave da mesma barra quando a macro passa de uma para várias repetições, ou a terça de um para vários vãos, e na volta: ela continua a
    mesma, com o que se apoia nela."""
    if tipo == TERCAS:
        return chave[:-2] if chave.endswith(".1") else f"{chave}.1"
    return chave[2:] if chave.startswith("1|") else f"1|{chave}"


def _porticos_de(c: ConjuntoMetalico, barras: dict) -> set:
    """O lugar das barras da macro que recebem terça e das terças: muda com o número e o afastamento das repetições, mesmo que a primeira, em que as
    outras macros se apoiam, fique como estava."""
    return {_lugar(barras[i]) for i in c.barras.values() if i in barras and barras[i].funcao in (*APOIAM, "Terça")}


def _lidos_dos_porticos(c: ConjuntoMetalico, barras: dict, conjuntos, sem=()) -> tuple | None:
    """O que a macro lê dos pórticos em que se apoia: onde eles estão e, quando ela se lança pelos nós, as abscissas em que outras barras chegam a
    eles. Muda com o painel e o treliçado da tesoura mesmo que os banzos, em que ela se apoia, fiquem como estavam."""
    if c.tipo not in (TERCAS, COBERTURA, MAOS):
        return None
    minhas = {*c.barras.values(), *sem}
    try:
        g = porticos([b for i, b in barras.items() if i not in minhas], c.base, (), c.eixos, conjuntos)
    except ConjuntoInvalido:
        return None
    pelos_nos = c.tipo == COBERTURA or c.tipo == TERCAS and c.parametros.get("posicao", NOS) == NOS
    return [round(p, 3) for p in g.posicoes], [[round(s, 3) for s in nos] for nos in g.nos] if pelos_nos else None


def marcar_copia(edificio, original: ConjuntoMetalico, copia: ConjuntoMetalico, mapa: dict[str, str]) -> None:
    """Separa os pórticos da cópia dos do original, para nenhuma das duas macros contar os da outra quando se refizer (D-4244). A macro copiada
    sem os pórticos em que se apoia continua nos do original."""
    if original.tipo not in (TERCAS, COBERTURA, MAOS) or not all(i in mapa for i in original.base):
        return
    minhas = set(original.barras.values())
    try:
        do_original = porticos([b for b in edificio.barras_metalicas if b.id not in minhas], original.base, (), original.eixos,
                               edificio.conjuntos_metalicos).barras
    except ConjuntoInvalido:
        return
    copia.copias = [*original.copias[:-1], do_original, [mapa[i] for i in do_original if i in mapa]]


def _virar_como(feitas: dict, pares: dict, minhas, antes: dict) -> None:
    """Põe a seção das barras refeitas para o lado em que o giro e o espelho da planta puseram as que já estavam no edifício (`minhas`): a macro as
    gera pelo sentido dos pontos dela (D-4242). O quanto cada uma foi virada se mede contra `antes`, as barras da macro como ela estava: o sentido
    que muda com os parâmetros é da macro, e não conta. `pares`: chave → a barra que a refeita continua, ou None."""
    antes = {_lugar(b): b for b in antes.values()}
    viradas = {v.id: _virada(v, a) for v in minhas if (a := antes.get(_lugar(v))) is not None}
    if not any(any(x) for x in viradas.values()):
        return
    grupos, com_lado = {}, set()
    for v in minhas:
        if v.id in viradas and _tem_lado(v):
            grupos.setdefault((bm.de_prumo(v), v.funcao, v.perfil), set()).add(viradas[v.id])
            if not bm.de_prumo(v):
                com_lado.add(viradas[v.id])
    for k, b in feitas.items():
        de, de_pe, lado = pares[k], bm.de_prumo(b), _tem_lado(b)
        achada = de is not None and de.id in viradas and bm.de_prumo(de) == de_pe and (_tem_lado(de) or not lado)
        # a chave do montante do apoio pode passar a um do meio quando o painel muda: de lugar e perfil trocados, valem antes as outras barras
        if achada and (_lugar(de) == _lugar(b) or de.perfil == b.perfil):
            virada = viradas[de.id]
        elif lado and len(valores := grupos.get((de_pe, b.funcao, b.perfil)) or (set() if de_pe else com_lado)) == 1:
            virada = next(iter(valores))
        else:
            virada = viradas[de.id] if achada else (False, 0)
        trocada, giro = virada
        if trocada:
            bm.inverter(b)
        if giro:
            b.angulo = _giro(b.angulo + (giro if de_pe else bm.giro_do_espelho(b.perfil)))


def _virada(v, a) -> tuple:
    """(se a barra `v` do edifício está com as pontas trocadas em relação à `a` da macro, o giro a mais da seção). Na deitada o giro é só se ela tem o do
    espelho (MET.34): o que foi dado à mão se perde ao refazer. Na de prumo é o ângulo, sem a meia volta que não muda a seção simétrica."""
    if bm.de_prumo(v):
        giro = _giro(v.angulo - a.angulo)
        return False, giro if _aberta(v) or abs(giro) < math.pi / 2 + 1e-6 else round(giro - math.copysign(math.pi, giro), 9) + 0.0
    trocada = bool(bm.ao_contrario(v, a))
    do_espelho = bm.giro_do_espelho(v.perfil)
    return trocada, do_espelho != 0.0 and abs(_giro(v.angulo - (-a.angulo if trocada else a.angulo) - do_espelho)) < 1e-6


def _tem_lado(b) -> bool:
    """Se a seção muda quando a barra troca as pontas; a de prumo, que também gira de um quarto de volta, muda com qualquer perfil."""
    return bm.de_prumo(b) or _aberta(b)


def _aberta(b) -> bool:
    from estructo.modelo.perfis_metalicos import catalogo
    return b.perfil in catalogo() and catalogo()[b.perfil].forma in ("U", "Ue", "L")


def _giro(angulo: float) -> float:
    return round(math.remainder(angulo, 2 * math.pi), 9) + 0.0


def no_piso(c: ConjuntoMetalico, conjuntos) -> bool:
    """O guarda-corpo lançado num piso metálico, e não em vigas escolhidas."""
    return any(x.tipo == PISO and x.id in c.base for x in conjuntos)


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
                achou = bool(ac.das_tercas([c], t, edificio.barras_metalicas, pilares, edificio.conjuntos_metalicos))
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
    if c.tipo in (TERCAS, COBERTURA):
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


def _no_meio(antiga, nova, em_planta: bool = False) -> bool:
    """Se o meio da barra antiga está na nova; `em_planta`: seja qual for a altura de cada uma."""
    n = 2 if em_planta else 3
    p, q, m = nova.inicio[:n], nova.fim[:n], tuple((a + b) / 2 for a, b in zip(antiga.inicio[:n], antiga.fim[:n]))
    return antiga.funcao == nova.funcao and math.dist(p, m) + math.dist(m, q) <= math.dist(p, q) + 1e-4


def _a_mao(c: ConjuntoMetalico, feitas: dict, velhas: dict, antigas: dict, da_macro: dict, pelo_nome: bool) -> dict[str, dict[str, float]]:
    """{chave: a carga posta à mão que a barra refeita herda}. Vem das que estavam no lugar; na cobertura, em planta, porque o pórtico pode ter mudado de altura. O pedaço de uma barra que
    o vão partiu fica com a dela. Sem nenhuma ali, vem da de mesmo nome, se ela não ficou no lugar de outra. `pelo_nome`: as mesmas terças nos mesmos vãos, cada uma com a sua."""
    em_planta = c.tipo in (TERCAS, ABRIR)
    eram = [antigas[i] for i in da_macro if i in antigas]
    dali = {}
    for k, b in feitas.items():
        velha = velhas[k] if velhas[k] is not None and velhas[k].id in da_macro else None
        dali[k] = [velha] if pelo_nome and velha is not None else \
            [x for x in eram if _no_meio(x, b, em_planta)] or [x for x in eram if _no_meio(b, x, em_planta)]
    achadas = {x.id for xs in dali.values() for x in xs}
    for k, xs in dali.items():
        if not xs and velhas[k] is not None and velhas[k].id in da_macro and velhas[k].id not in achadas:
            xs.append(velhas[k])
    return {k: {campo: max((getattr(x, campo) - da_macro[x.id][campo] for x in xs), key=abs, default=0.0) for campo in ("carga_permanente", "carga_variavel")}
            for k, xs in dali.items()}


def _tercas_de_antes(feitas: dict, minhas: dict, iguais, pelo_nome: bool) -> dict[str, tuple]:
    """D-4049: {chave: (a barra de antes, o perfil trocado à mão nela ou "")} das terças refeitas porque o pórtico mudou. `pelo_nome`: as mesmas linhas e os mesmos vãos; senão, a que
    estava no lugar em planta e, sem nenhuma, a de mesmo nome que não ficou no lugar de outra. `iguais`: [(barra, perfil de origem)]."""
    def em_planta(b):
        return replace(b, inicio=(*b.inicio[:2], 0.0), fim=(*b.fim[:2], 0.0))
    origem, por_id = {b.id: o for b, o in iguais}, {b.id: b for b, _o in iguais}
    planas, saida = [(em_planta(b), o) for b, o in iguais], {}
    for chave, b in feitas.items():
        saida[chave] = (None, "")
        if not pelo_nome or chave not in minhas:
            achada, trocado = _no_lugar(em_planta(b), planas)
            saida[chave] = (por_id[achada.id], trocado) if achada is not None else (None, "")
    achadas = {x.id for x, _t in saida.values() if x is not None}
    for chave in feitas:
        velha = minhas.get(chave) or minhas.get(_a_mesma(TERCAS, chave))
        if saida[chave][0] is None and velha is not None and (pelo_nome or velha.id not in achadas):
            saida[chave] = velha, velha.perfil if velha.perfil != origem.get(velha.id, velha.perfil) else ""
    return saida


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
            cm.aplicar(depois, lancar(depois, parede, manter_perfis=True, origem=edificio))
    except cm.ComandoRecusado:
        if not dif.apagados:
            raise
        return dif                                           # apagar nunca se recusa por causa da parede
    return cm.diferenca_entre(edificio, depois, dif.descricao)


def lancar(edificio, conjunto: ConjuntoMetalico, manter_perfis: bool = False, origem=None):
    """Como `lancar_so`, com o piso e o guarda-corpo que se encostam refeitos na mesma ação (AS.6d)."""
    from estructo.modelo import edicoes_no_piso as ep
    from estructo.modelo.guarda_corpo_no_piso import acompanhar
    recado = ep.Recado(edificio)
    nova = acompanhar(edificio, lancar_so(edificio, conjunto, manter_perfis, origem=origem, recado=recado), recado=recado)
    recado.sem_lugar.pop(conjunto.id, None)                  # os da própria macro o painel mostra
    return ep.com_os_avisos(edificio, nova, recado)


def lancar_so(edificio, conjunto: ConjuntoMetalico, manter_perfis: bool = False, como_estao: bool = False, origem=None,
              recado=None):
    """A diferença que cria a macro com as barras dela ou, se ela já está no edifício, que a refaz com os parâmetros dados. Barra igual a uma
    que já existe no lugar não entra de novo. As macros apoiadas nas barras que mudaram se refazem junto. O fechamento e a abertura refeitos por
    causa de outra peça (ou com `manter_perfis`) guardam o perfil trocado à mão no mesmo lugar. `como_estao`: os parâmetros não mudaram, e a barra que
    continua guarda o perfil que tem; a do requadro do piso, também a cota do eixo dele, que sobe e desce
    com o piso (D-3669 e D-4434). `origem`: o edifício de antes, quando `edificio` já traz a mudança
    (`_ajustar_coberturas`). `recado`: o `edicoes_no_piso.Recado` que recebe o que há a avisar."""
    if conjunto.tipo in SEM_BARRAS:
        return _lancar_chapas(edificio, copy.deepcopy(conjunto))
    if conjunto.tipo in DE_AGUA:
        from estructo.modelo import arremates_da_agua as ada
        return ada.lancar(edificio, copy.deepcopy(conjunto))
    novo = all(c.id != conjunto.id for c in edificio.conjuntos_metalicos)
    return _mudar(edificio, f"{'Criar' if novo else 'Alterar'} {conjunto.nome}", copy.deepcopy(conjunto), manter_perfis=manter_perfis, como_estao=como_estao,
                  origem=origem, recado=recado)


def com_as_barras(edificio, barras, descricao: str):
    """AS.4f: a diferença que troca estas barras, que nenhuma macro define, e refaz as macros apoiadas nelas."""
    from estructo.modelo import edicoes_no_piso as ep
    from estructo.modelo.guarda_corpo_no_piso import acompanhar
    recado = ep.Recado(edificio)
    return ep.com_os_avisos(edificio, acompanhar(edificio, _mudar(edificio, descricao, barras=barras, recado=recado), recado=recado), recado)


def _mudar(edificio, descricao: str, conjunto: ConjuntoMetalico | None = None, barras=(), manter_perfis: bool = False,
           como_estao: bool = False, origem=None, recado=None):
    from estructo.modelo import comandos as cm
    from estructo.modelo import edicoes_no_piso as ep
    from estructo.modelo import encosto_longarinas as el
    from estructo.modelo import ligacoes_modelo as lm
    antigas = {b.id: b for b in edificio.barras_metalicas}
    agora = {**antigas, **{b.id: b for b in barras}}      # id → barra depois do comando
    do_edificio = entorno(edificio)
    trocados: dict[str, ConjuntoMetalico] = {}
    listas = lm.pecas_do_edificio(edificio)
    contas, entradas = Counter({t: len(v) for t, v in listas.items()}), ([], [], [])

    @functools.cache
    def _de_antes(ident: str) -> dict:
        """As barras que a macro dá sem a mudança deste comando, para saber o quanto as do edifício foram giradas."""
        try:
            return gerar(next(c for c in edificio.conjuntos_metalicos if c.id == ident), antigas.values(), **entorno(edificio))
        except (StopIteration, ConjuntoInvalido):
            return {}

    def refazer(c: ConjuntoMetalico, manter: bool = False, sem: set[str] = frozenset()) -> None:
        """`sem`: as barras que ainda vão se refazer neste comando, depois desta macro."""
        do_edificio["aberturas"] = [x for x in {**{x.id: x for x in edificio.conjuntos_metalicos}, **({conjunto.id: conjunto} if conjunto is not None else {}), **trocados}.values()
                                    if x.tipo == ABERTURA]
        do_edificio["conjuntos"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos]
        do_edificio["grupos"] = [set(trocados.get(x.id, x).barras.values()) for x in edificio.conjuntos_metalicos if x.tipo == TERCAS]
        do_edificio["edificio"] = edificio
        if c.tipo == PISO and (conjunto is None or c.id != conjunto.id):           # o que se refaz por causa de outro lê as barras de depois da mudança
            do_edificio["edificio"] = copy.copy(edificio)
            do_edificio["edificio"].barras_metalicas = list(agora.values())
            # com os cortes de agora; as peças de antes ainda estão na lista e seguem sendo da macro
            do_edificio["edificio"].conjuntos_metalicos = [
                copy.replace(novo, criadas={**{f"{k} de antes": i for k, i in x.criadas.items()}, **novo.criadas}) if (novo := trocados.get(x.id)) else x
                for x in edificio.conjuntos_metalicos]
        do_edificio["paredes"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos if x.tipo == FECHAMENTO]
        com_este = {conjunto.id: conjunto} if conjunto is not None else {}
        do_edificio["tercas"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos if x.tipo == TERCAS]
        do_edificio["abertos"] = [x for x in {**{x.id: x for x in edificio.conjuntos_metalicos}, **com_este, **trocados}.values() if x.tipo == ABRIR]
        if c.tipo == VAZAR:                               # AS.9s: a área e as vigas do edifício, com as barras e as aberturas de agora
            do_edificio["edificio"] = copy.copy(edificio)
            do_edificio["edificio"].barras_metalicas = list(agora.values())
            do_edificio["edificio"].conjuntos_metalicos = list({**{x.id: x for x in edificio.conjuntos_metalicos}, **com_este, **trocados}.values())
        c.barras = _na_repeticao(c, c.barras)
        feitas = gerar(c, [b for i, b in agora.items() if i not in sem], **do_edificio)
        c.base = c.base if feitas.base is None else feitas.base
        meus = set(c.barras.values())
        nomes = {b.nome for i, b in agora.items() if i not in meus}
        # AS.6d: o guarda-corpo do piso cede o lugar ao da viga e se refaz em seguida (`acompanhar`)
        cedem = {i for x in edificio.conjuntos_metalicos if x.tipo == GUARDA_CORPO and no_piso(x, edificio.conjuntos_metalicos) for i in x.barras.values()} \
            if c.tipo == GUARDA_CORPO and not no_piso(c, edificio.conjuntos_metalicos) else set()
        ocupados = {_lugar(b) for i, b in agora.items() if i not in meus and i not in cedem and i not in sem}
        novas: dict[str, str] = {}
        c.fora = el.lados(c, agora.values(), do_edificio["secoes"]) if el.por_fora(c) else ""
        de_antes = next((x for x in edificio.conjuntos_metalicos if x.id == c.id), c)
        # MET.32: a posição dada às barras fica, a de cada lugar no lugar dela, mesmo se o espelho trocou a ordem das barras; a barra nova segue a das
        # que já estavam, se for uma só
        # AS.9e: na parede com a longarina por fora, quem dá a posição é a macro; de volta ao eixo, ela se desfaz
        da_macro = el.manda(c, do_edificio["paredes"]) or el.manda(de_antes, edificio.conjuntos_metalicos)
        # AS.9o: a escora sob a calha desce com a altura da terça e a dela, e não serve de exemplo para as terças
        posicoes = {bm.posicao_de(antigas[i])[:4] for i in meus if i in antigas and not da_macro and not _e_escora(c.tipo, antigas[i])}
        comum = dict(zip(bm.POSICAO, posicoes.pop())) if len(posicoes) == 1 else {}
        por_outra = conjunto is None or c.id != conjunto.id
        dadas = _de_antes(c.id) if c.tipo == ABRIR and any(i in antigas for i in c.barras.values()) else {}

        def origem_do_perfil(chave: str) -> str:                       # a travessa e o barrote iguais às terças só têm o perfil na barra que a macro dá
            return dadas[chave].perfil if c.tipo == ABRIR and chave in dadas else _perfil_de_origem(de_antes, chave)
        iguais = [(antigas[i], origem_do_perfil(k)) for k, i in de_antes.barras.items() if i in antigas] if manter or por_outra and c.tipo == TERCAS else ()
        # a carga posta à mão numa barra fica quando a macro se refaz por causa de outra peça: um vão (AS.9d) ou o pórtico que mudou (D-4049)
        da_macro_antes = _cargas_da_macro(edificio, origem or edificio, c) if (manter or por_outra) and c.tipo in DAO_CARGA else {}
        minhas = {k: antigas[i] for k, i in c.barras.items() if i in antigas}
        no_lugar, velhas = {_lugar(v): v for v in minhas.values()}, {}
        pelo_portico = not manter and por_outra and c.tipo == TERCAS
        pelo_nome = pelo_portico and {k.rstrip("abcdefghij") for k in minhas} == {k.rstrip("abcdefghij") for k in feitas}
        de_cada = _tercas_de_antes(feitas, minhas, iguais, pelo_nome) if pelo_portico else {}
        do_comando = conjunto is not None and c.id == conjunto.id
        como_estava = como_estao and do_comando or c.tipo == PISO and not do_comando       # os parâmetros não mudaram
        chapas = {k: i for k, i in de_antes.criadas.items() if c.tipo == PISO and como_estava}
        if chapas:
            por_id = {x.id: x for x in edificio.chapas_metalicas}
            chapas = {k: por_id[i] for k, i in chapas.items() if i in por_id}
        sobe_o_piso = ep.subida(chapas, feitas.feito.chapas) if chapas else 0.0
        cobertas, usadas = set(), set()
        for chave, b in feitas.items():
            if c.tipo == VAZAR:
                velhas[chave] = None
                if _lugar(b) in ocupados:
                    cobertas.add(chave)
                    continue
                velha, trocado = _no_requadro(b, [(antigas[i], _perfil_de_origem(de_antes, k), k == chave) for k, i in de_antes.barras.items()
                                                      if i in antigas and i not in usadas and (k == chave or k not in feitas)])
                velhas[chave] = velha
                if velha is not None:                     # AS.9s: a macro não dá carga; a que está na barra foi posta à mão
                    usadas.add(velha.id)
                    b.carga_permanente, b.carga_variavel = velha.carga_permanente, velha.carga_variavel
                if trocado and manter:
                    da_origem, b.perfil = b.perfil, trocado
                    bm.manter_a_face_de_cima(b, da_origem)
                continue
            velha, trocado = _no_lugar(b, iguais) if manter else (minhas.get(chave) or minhas.get(_a_mesma(c.tipo, chave)), "")
            velha, trocado = de_cada.get(chave, (velha, trocado))
            velhas[chave], b.perfil = velha, trocado or b.perfil
            if como_estava and velha is not None:
                if c.tipo == PISO and b.perfil != velha.perfil:                    # em planta ela segue a viga de apoio; a cota é a do perfil que fica
                    sobe = 0.0 if recado is not None and velha.id in recado.levadas else sobe_o_piso          # D-4434: a que o comando moveu já está onde fica
                    b.inicio, b.fim = ((*p[:2], round(q[2] + sobe, 6)) for p, q in ((b.inicio, velha.inicio), (b.fim, velha.fim)))
                b.perfil = velha.perfil
        if manter and por_outra and c.tipo == ABRIR:                    # D-4049: o pórtico mudou de altura e a peça do vão já não está no lugar; é a de mesmo nome
            achadas = {v.id for v in velhas.values() if v is not None}
            for chave, b in feitas.items():
                velha = minhas.get(chave)
                if velhas[chave] is None and velha is not None and velha.id not in achadas:
                    velhas[chave] = velha
                    if (origem_dela := origem_do_perfil(chave)) and velha.perfil != origem_dela:
                        b.perfil = velha.perfil
        a_mao = _a_mao(c, feitas, velhas, antigas, da_macro_antes, pelo_nome) if da_macro_antes else {}
        pares = {k: no_lugar.get(_lugar(b), velhas[k]) for k, b in feitas.items()}
        if minhas and not (c.tipo == PISO and ep.nada_virado(de_antes, c, minhas, feitas)):
            _virar_como(feitas, pares, minhas.values(), _de_antes(c.id))
        for chave, b in feitas.items():
            if chave in cobertas or c.tipo != VAZAR and _lugar(b) in ocupados:
                continue
            velha, de = velhas[chave], pares[chave]
            b.grupo_perfil = velha.grupo_perfil if velha is not None else ""        # MET.21h: refazer a macro não desfaz o grupo
            for campo, valor in a_mao.get(chave, {}).items():
                setattr(b, campo, round(getattr(b, campo) + valor, 6) + 0.0)
            b.contraflecha = velha.contraflecha if velha is not None else 0.0       # AS.9l: nem tira a contraflecha
            b.cargas_3d = da_barra_no_lugar(velha, b) if velha is not None else []           # MET.35: nem tira as cargas lançadas na barra
            b.sem_peso_proprio = velha is not None and velha.sem_peso_proprio       # D-3592
            b.flambagem = dict(velha.flambagem) if velha is not None else {}        # MET.35d: nem os comprimentos digitados
            if velha is not None:
                bm.herdar_as_molas(b, velha)                                        # MET.43
            # a longarina que a abertura parte em duas dá o id a um pedaço só
            b.id, b.revisao = (velha.id, velha.revisao) if velha is not None and velha.id not in novas.values() else (b.id, 0)
            for campo, valor in ({} if da_macro or _e_escora(c.tipo, b) else {k: getattr(de, k) for k in bm.POSICAO} if de is not None else comum).items():
                setattr(b, campo, valor)
            b.nome = _nome_da_barra(c.nome, chave)
            while b.nome in nomes:
                b.nome += "'"
            novas[chave] = b.id
        if not novas and c.tipo not in (PISO, VAZAR):
            raise ConjuntoInvalido("todas as barras desta macro já existem no lugar")
        el.aplicar(c, {k: feitas[k] for k in novas}, do_edificio["paredes"], agora.values(), do_edificio["secoes"], do_edificio["folgas"])     # com os perfis trocados à mão
        for i in meus - set(novas.values()):
            agora.pop(i, None)
        agora.update((feitas[k].id, feitas[k]) for k in novas)
        c.barras = novas
        if feitas.apoios is not None:
            c.base = feitas.apoios
        if chapas:
            ep.guardar_chapas(c.id, chapas, feitas.feito.chapas, recado)
        if recado is not None and c.tipo == PISO:
            recado.sem_lugar[c.id] = feitas.sem_lugar
        if feitas.feito is not None:                                            # AS.5: as peças que não são barra
            for x, y in zip(entradas, lm.diferenca_das_pecas(listas, contas, c, feitas.feito, novas)):
                x.extend(y)
        trocados[c.id] = c

    def _le_das_tercas(c: ConjuntoMetalico, barras: dict, conjuntos) -> tuple:
        return _apoios_do_x(porticos(barras.values(), c.base, do_edificio["pilares"], c.eixos, conjuntos), barras.values())

    def mudou_embaixo(c: ConjuntoMetalico, sem: set[str]) -> bool:
        """Se a macro em que `c` se apoia mudou de pórticos ou de nós, mesmo com as barras da base no lugar."""
        embaixo = [x for x in edificio.conjuntos_metalicos if c.tipo in POR_BARRAS and x.id in trocados and set(c.base).intersection(x.barras.values())]
        return any(_porticos_de(x, antigas) != _porticos_de(trocados[x.id], agora) for x in embaixo) or bool(embaixo) and (
            _lidos_dos_porticos(c, antigas, edificio.conjuntos_metalicos, sem)
            != _lidos_dos_porticos(c, agora, [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos], sem))
    try:
        if conjunto is not None:
            conjunto.parametros = conferir(conjunto.tipo, conjunto.parametros)
            if conjunto.tipo == ABERTURA:                 # primeiro a parede, que se abre para ela, e a de onde ela saiu
                for parede in _paredes_com(edificio, conjunto, *(c for c in edificio.conjuntos_metalicos if c.id == conjunto.id)):
                    refazer(copy.deepcopy(parede), True)
            if conjunto.tipo == ABRIR:                        # AS.9d: primeiro as terças em que ela cai, e as de onde ela saiu
                for tercas in _tercas_com(edificio, conjunto, *(c for c in edificio.conjuntos_metalicos if c.id == conjunto.id)):
                    refazer(copy.deepcopy(tercas), True)
            refazer(conjunto, manter_perfis)
        # a marinheiro por último: ela se fixa nas longarinas
        em_ordem = sorted(edificio.conjuntos_metalicos, key=lambda c: (c.tipo == MARINHEIRO, c.tipo in ENCOSTAM, c.tipo == ABERTURA, c.tipo != ABRIR))
        # o contraventamento lançado antes das terças se refaz antes delas, e as escoras dele guardam o lugar; depois delas, vê de novo a terça de cima
        ultima = max((k for k, c in enumerate(em_ordem) if c.tipo == TERCAS), default=-1)
        de_novo = [c for c in em_ordem[:ultima + 1] if c.tipo == COBERTURA and (conjunto is None or c.id != conjunto.id)]
        em_ordem, vistas = [*em_ordem[:ultima + 1], *de_novo, *em_ordem[ultima + 1:]], {}
        vao_mexido = conjunto is not None and (conjunto.tipo == ABRIR or conjunto.tipo == TERCAS and origem is not None)        # um vão entrou, andou ou saiu
        for k, outro in enumerate(em_ordem):
            pelo_vao = False
            if outro.id in vistas:
                if _le_das_tercas(outro, vistas[outro.id], edificio.conjuntos_metalicos) == _le_das_tercas(outro, agora, [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos]):
                    continue
                if (feito := trocados.pop(outro.id, None)) is not None:              # volta a como estava antes do comando
                    for i in feito.barras.values():
                        agora.pop(i, None)
                    agora.update({i: antigas[i] for i in outro.barras.values() if i in antigas})
            if outro.id in trocados or outro.tipo in (*SEM_BARRAS, *DE_AGUA) or \
                    outro.tipo == GUARDA_CORPO and no_piso(outro, edificio.conjuntos_metalicos):                               # AS.6d: segue o piso
                continue
            # as terças e o contraventamento que ainda vão se refazer: as barras de antes não contam como nó nem ocupam o lugar
            seguintes = [c for c in em_ordem[k + 1:] if c.tipo in (TERCAS, COBERTURA) and c is not outro and c.id not in vistas] if outro.tipo in (TERCAS, COBERTURA) else []
            delas = {i for c in seguintes for i in c.barras.values()}
            depois = {i for c in seguintes if mudou_embaixo(c, delas) for i in c.barras.values()}
            if outro.tipo == ABERTURA:
                mudou = any(p.id in trocados for p in _paredes_com(edificio, outro))
            elif outro.tipo == ABRIR:
                mudou = any(c.id in trocados for c in _tercas_com(edificio, outro))
            elif outro.tipo == VAZAR:                     # AS.9s: dois vãos próximos contam como um só e mudam o que o outro pede
                mudou = conjunto is not None and conjunto.tipo == VAZAR
            elif outro.tipo == GUARDA_CORPO and any(x.tipo == ESCADA_CENTRAL and set(outro.base).intersection(x.barras.values()) for x in trocados.values()):
                mudou = True                                 # AS.11f: os degraus mudam sem mexer na longarina
            elif outro.tipo in (*ENCOSTAM, PISO):            # do piso, o requadro que chega ao de outro (D-3742)
                minhas = {i for i in outro.barras.values() if outro.tipo != PISO or i in antigas and antigas[i].funcao == bm.REQUADRO}
                sairam = [b for i, b in antigas.items() if i not in minhas and (i not in agora or _lugar(agora[i]) != _lugar(b))]
                mudou = _encosta([antigas[i] for i in minhas if i in antigas], sairam) or \
                    conjunto is not None and conjunto.tipo == ABRIR and outro.tipo == CORRENTES and any(set(outro.base) & set(c.barras.values()) for c in trocados.values() if c.tipo == TERCAS)
            else:
                mudou = any(antigas.get(i) != agora.get(i) for i in outro.base)
                if not mudou and outro.tipo == COBERTURA and any(c.tipo == TERCAS for c in trocados.values()):
                    # o X acompanha a terça de cima quando ela sai da cumeeira ou volta para ela
                    mudou = _le_das_tercas(outro, antigas, edificio.conjuntos_metalicos) != _le_das_tercas(outro, agora, [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos])
                    pelo_vao = not mudou and bool(outro.parametros.get("escoras")) and vao_mexido
                    mudou = mudou or pelo_vao
            if mudou or mudou_embaixo(outro, depois):
                try:
                    refazer(copy.deepcopy(outro), pelo_vao or outro.tipo in (FECHAMENTO, ABERTURA, ABRIR, VAZAR), depois)
                except ConjuntoInvalido as erro:
                    raise ConjuntoInvalido(f"{outro.nome}: {erro}") from None
            if outro in de_novo:
                vistas[outro.id] = {i: b for i, b in agora.items() if i not in depois} if outro.id in trocados else antigas
        if any(c.tipo in DE_AGUA for c in edificio.conjuntos_metalicos):                                  # AS.9z4: a peça fica na água dela
            from estructo.modelo import arremates_da_agua as ada
            depois = copy.copy(edificio)
            depois.barras_metalicas = list(agora.values())
            depois.conjuntos_metalicos = [trocados.get(c.id, c) for c in edificio.conjuntos_metalicos]
            if feitas := ada.acompanhar(edificio, depois, {i for i, c in trocados.items() if c.tipo == TERCAS}):
                trocados.update((c.id, c) for c in feitas)
                depois.conjuntos_metalicos = [trocados.get(c.id, c) for c in edificio.conjuntos_metalicos]
            if recado is not None:
                ja = ada.sem_lugar(edificio)
                for i, texto in ada.sem_lugar(depois).items():
                    if i not in ja:
                        recado.dizer(texto)
        if do_edificio["aberturas"]:
            from estructo.modelo import aberturas_metalicas as ma
            ma.conferir_apoios([agora[i] for c in trocados.values() if c.tipo in (FECHAMENTO, ABERTURA) for i in c.barras.values()], agora.values(),
                               do_edificio)
    except ConjuntoInvalido as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    existentes = {c.id: c for c in edificio.conjuntos_metalicos}
    novo = conjunto is not None and conjunto.id not in existentes
    criados = [cm.Entrada(b.id, "BarraMetalica", "", len(antigas) + k, b)
               for k, b in enumerate(b for i, b in agora.items() if i not in antigas)]
    if novo:
        criados.append(cm.Entrada(conjunto.id, "ConjuntoMetalico", "", len(existentes), conjunto))
    alterados = [cm.Entrada(i, "BarraMetalica", "", antes=copy.deepcopy(antigas[i]), depois=b)
                 for i, b in agora.items() if i in antigas and b != antigas[i]]
    alterados += [cm.Entrada(i, "ConjuntoMetalico", "", antes=copy.deepcopy(existentes[i]), depois=c)
                  for i, c in trocados.items() if i in existentes and c != existentes[i]]
    sairam = {i for i in antigas if i not in agora}          # o que saiu deixa a fundação sem pilar
    if conjunto is not None and conjunto.tipo == PILAR and not novo:
        sairam |= {f"{conjunto.id}|{r + 1}" for r in range(conjunto.parametros["quantidade"], existentes[conjunto.id].parametros.get("quantidade", 1))}
    if sairam:
        alterados += [cm.Entrada(f.id, t, p, antes=copy.deepcopy(f), depois=d) for p, t, f, d in fundacoes_sem(edificio, sairam)]
    apagados = [cm.Entrada(b.id, "BarraMetalica", "", k, b) for k, b in enumerate(edificio.barras_metalicas) if b.id not in agora]
    return cm.Diferenca(descricao, edificio.id, criados=(*criados, *entradas[0]), alterados=(*alterados, *entradas[1]),
                        apagados=(*apagados, *entradas[2]))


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
    from estructo.modelo import ligacoes_modelo as lm
    lm.transladar(c, dx, dy)
    c.pontos = [(p[0] + dx, p[1] + dy, p[2]) for p in c.pontos]


EIXOS = ((1.0, 0.0), (0.0, 1.0))


def transformar_em_planta(c: ConjuntoMetalico, ponto, espelho: bool = False) -> None:
    from estructo.modelo import ligacoes_modelo as lm
    if espelho:
        _espelhar_parametros(c)
    lm.transformar_em_planta(c, ponto)
    o = ponto((0.0, 0.0))
    c.pontos = [(*ponto(p[:2]), p[2]) for p in c.pontos]
    if c.tipo in COM_EIXOS:
        c.eixos = tuple(tuple(round(q - w, 12) + 0.0 for q, w in zip(ponto(e), o)) for e in c.eixos or EIXOS)
        c.eixos = () if c.eixos == EIXOS else c.eixos
    for nome in ("u", "normal"):
        w = getattr(c, nome)
        q = ponto(w[:2])
        setattr(c, nome, (q[0] - o[0], q[1] - o[1], w[2]))


# as chaves das peças com o lado de quem sobe: «LE1» e «DG2D» na escada, «2.LE1» e «VD» na em L ou U, «ME» e «PLD2» na de marinheiro
_PECAS_DA_ESCADA, _LADO = r"C[BCPTV]|DG\d+|L|P[BPTV]?|S[BCDETV]|SL\d+", r"([ED])(\w*)"
_DE_UM_LADO = {ESCADA: re.compile(f"({_PECAS_DA_ESCADA}){_LADO}"), ESCADA_LU: re.compile(rf"((?:\d+\.)?(?:V|{_PECAS_DA_ESCADA})){_LADO}"),
               MARINHEIRO: re.compile(r"(B|CP|M|P[FLP]|S[BDGMP])([ED])(\d*)"), ESCADA_CENTRAL: re.compile(r"(DG\d+|CL\d+|CT|PT|SC)([ED])()")}


def _espelhar_parametros(c: ConjuntoMetalico) -> None:
    """D-4243: o que a macro conta pela esquerda, pela direita ou pelo giro troca de lado com o reflexo. Na escada, as peças trocam também de
    chave: a longarina «LE» é sempre a da esquerda de quem sobe, e o guarda-corpo tira dela o lado de dentro."""
    v = c.parametros
    if (de_um_lado := _DE_UM_LADO.get(c.tipo)) is not None:
        def trocadas(x: dict[str, str]) -> dict[str, str]:
            """Só troca a chave que tem a do outro lado: «PE1» é um grupo de parafusos da esquerda na reta, e o primeiro do apoio na em L."""
            outra = {k: f"{m[1]}{'D' if m[2] == 'E' else 'E'}{m[3]}" for k in x if (m := de_um_lado.fullmatch(k))}
            return {o if (o := outra.get(k, k)) in x else k: i for k, i in x.items()}
        c.barras, c.criadas = trocadas(c.barras), trocadas(c.criadas)
    if c.tipo in (ESCADA, ESCADA_LU, ESCADA_CENTRAL):
        v["linha"] = {NA_ESQUERDA: NA_DIREITA, NA_DIREITA: NA_ESQUERDA}.get(v.get("linha"), NO_CENTRO)
        for k in ("giro", "giro2") if c.tipo == ESCADA_LU else ():
            v[k] = VIRA_A_ESQUERDA if v.get(k, VIRA_A_ESQUERDA) == VIRA_A_DIREITA else VIRA_A_DIREITA
    elif c.tipo == HELICOIDAL:
        v["sentido"] = ANTI_HORARIO if v.get("sentido") == HORARIO else HORARIO
        v["inicio"] = -v.get("inicio", 0.0) + 0.0


def trocar_lado_do_guarda_corpo(c: ConjuntoMetalico, invertidos: list) -> None:
    """D-4243: o lado de quem usa e o desvio se contam pelo sentido da peça de apoio. `invertidos`: os apoios que o reflexo da planta deixou no
    sentido contrário, por não trocarem as pontas. A longarina da escada não conta para o lado, que o guarda-corpo tira da escada."""
    v = c.parametros
    if invertidos:
        v["desvio"] = -v.get("desvio", 0.0) + 0.0
    if any(b.funcao != bm.LONGARINA_DE_ESCADA for b in invertidos):
        v["lado"] = "À esquerda" if v.get("lado") == "À direita" else "À direita"


def trocar_lado_na_central(c: ConjuntoMetalico) -> None:
    """AS.11i: na longarina central o lado é o de quem sobe, e troca com o reflexo. Com os dois lados, a linha A é a da esquerda: as peças trocam de chave com as da B."""
    v = c.parametros
    lado = v.get("na_central", DOIS_LADOS)
    if lado != DOIS_LADOS:
        v["na_central"] = NA_DIREITA if lado == NA_ESQUERDA else NA_ESQUERDA
    else:
        def trocadas(x: dict[str, str]) -> dict[str, str]:
            return {{"A": "B", "B": "A"}.get(k[0], k[0]) + k[1:]: i for k, i in x.items()}
        c.barras, c.criadas = trocadas(c.barras), trocadas(c.criadas)


def das_centrais(objetos) -> set[str]:
    """As barras das escadas de longarina central que estão em `objetos`."""
    return {i for c in objetos if isinstance(c, ConjuntoMetalico) and c.tipo == ESCADA_CENTRAL for i in c.barras.values()}


def virar_guarda_corpos(objetos) -> None:
    """D-4243: no espelho a barra guarda o sentido dela, e o lado do guarda-corpo que a segue se inverte. A viga do pavimento se espelha com os pontos
    na ordem inversa, e com ela o lado fica. `objetos`: as peças que se espelharam."""
    barras = {b.id: b for b in objetos if isinstance(b, bm.BarraMetalica)}
    centrais = das_centrais(objetos)
    for c in objetos:
        if isinstance(c, ConjuntoMetalico) and c.tipo == GUARDA_CORPO:
            trocar_lado_do_guarda_corpo(c, [barras[i] for i in c.base if i in barras])
            if centrais.intersection(c.base):
                trocar_lado_na_central(c)


def trocar_ids(c: ConjuntoMetalico, mapa: dict[str, str]) -> None:
    """Na cópia: o apoio que não foi copiado junto continua sendo o mesmo."""
    c.base = [mapa.get(i, i) for i in c.base]
    c.barras = {k: mapa[i] for k, i in c.barras.items() if i in mapa}
    c.criadas = {k: mapa[i] for k, i in c.criadas.items() if i in mapa}
    for campo in ("cortes", "recortes", "desvios", "bocas"):
        setattr(c, campo, [(mapa[i], *resto) for i, *resto in getattr(c, campo) if i in mapa])


def com_o_texto_certo(tipo: str, parametros: dict) -> dict:
    """Os parâmetros gravados, no projeto ou nos padrões do usuário: em 28/12/2026 a escada marinheiro na parede saiu com o texto da calha (AS.10h)."""
    if tipo == MARINHEIRO and parametros.get("fixacao") == NA_TERCA_E_NA_PAREDE:
        return {**parametros, "fixacao": NA_PAREDE}
    return parametros


def construir_conjunto(dados: dict, construir) -> ConjuntoMetalico:
    from estructo.modelo.ligacoes_modelo import _em_tuplas
    dados = {**dados, **{k: [_em_tuplas(x) for x in dados[k]] for k in ("cortes", "recortes", "desvios", "bocas") if isinstance(dados.get(k), list)}}
    dados = {**dados, **{k: tuple(dados[k]) for k in ("u", "normal") if isinstance(dados.get(k), list)}}
    if isinstance(dados.get("pontos"), list):
        dados["pontos"] = [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]
    if dados.get("tipo") == FECHAMENTO and isinstance(dados.get("parametros"), dict):       # AS.9e: a parede de antes fica como estava
        dados["parametros"] = {"encosto": NO_EIXO, **dados["parametros"]}
    dados["eixos"] = tuple(tuple(p) for p in dados.get("eixos") or ())
    if dados.get("tipo") == TERCAS and isinstance(dados.get("parametros"), dict):          # AS.9n e AS.9o: antes havia uma só na cumeeira e na calha
        dados["parametros"] = {"cumeeira": UMA, "aberta": MESMO_LADO, "calha": UMA, **dados["parametros"]}
    if dados.get("tipo") == TESOURA and isinstance(dados.get("parametros"), dict):         # MET.37d: a de antes guarda o perfil que tem no apoio
        dados["parametros"] = {"perfil_apoio": OUTRO_PERFIL, **dados["parametros"]}
    if dados.get("tipo") == AREA and isinstance(dados.get("parametros"), dict):            # AS.9f: a área de antes não levava carga
        dados["parametros"] = {"leva_carga": False, **dados["parametros"]}
    if isinstance(dados.get("parametros"), dict):
        dados["parametros"] = com_o_texto_certo(dados.get("tipo"), dados["parametros"])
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
        elif c.aberturas and (not all(isinstance(n, int) and n >= 2 for n in c.aberturas) or 4 + sum(c.aberturas) != len(c.pontos)):
            erros.append(f"{nome}: aberturas inválidas.")
    return erros
