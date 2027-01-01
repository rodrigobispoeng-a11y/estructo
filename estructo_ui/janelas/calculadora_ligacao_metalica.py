"""MET.13: calculadora de ligação metálica (Calculadora › Aço › Ligação metálica, `calculadora.ligacao_metalica`).

A ligação fica em 3D no centro. À direita, em «Modelagem», a árvore de barras, esforços e operações e as propriedades do item escolhido; em
«Verificação», o resumo e as tabelas de chapas, parafusos e soldas com a conta aberta da linha escolhida. Clicar numa peça do 3D escolhe o item
ou a linha dela. A geometria se redesenha enquanto se edita; a análise por elementos finitos (`aco.ligacao_mef`) roda no Calcular, fora da
linha da interface. A tela só monta a entrada e converte unidades.
"""
from __future__ import annotations

import math
import time
import weakref
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aco import ancoragem as anc
from estructo.aco import ligacao_assento as ass
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_canto
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo.aco import ligacao_viga_inclinada as vi
from estructo.aco import ligacao_viga_u_e_tubo as ut
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.materiais import acos
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import nos_na_base as nb
from estructo.modelo import perfis_metalicos as pf
from estructo_ui import tema
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas import calculadora_ligacao_contravento as cx
from estructo_ui.janelas import calculadora_ligacao_livres as cl
from estructo_ui.janelas import calculadora_ligacao_assento as ca
from estructo_ui.janelas import calculadora_ligacao_emendas as ce
from estructo_ui.janelas import calculadora_ligacao_mesas as cm
from estructo_ui.janelas import calculadora_ligacao_reforcos as cr
from estructo_ui.janelas import calculadora_ligacao_topo_viga as ct
from estructo_ui.janelas import cargas_ligacao as cg
from estructo_ui.janelas import vista_ligacao as vl
from estructo_ui.janelas.calculadora_perfil_metalico import _pct, _preencher, _tabela
from estructo_ui.janelas.diagrama_momento_rotacao import DiagramaMomentoRotacao
from estructo_ui.janelas.editar_carga_ligacao import EditorDeCargas
from estructo_ui.janelas.esquema_3d import _estilo_dos_botoes
from estructo_ui.tema.qt import pintar

RASGAMENTO, CONTATO = "Rasgamento em bloco", "Contato entre as pontas"
# D-3053, aberta; vale também no memorial
NOTA_RASGAMENTO = ("Rasgamento (D-3054): entra a resultante de cada grupo de parafusos, sem o momento dele, o que é contra a segurança em grupo que gira; "
                   "força inclinada soma as duas direções em quadratura.")
NOTA_ATRITO = "Atrito (D-3054): deslizamento em serviço, com 70 % das forças de cálculo e furo-padrão."
NOTA_SOLDAS = ("Soldas (D-3053): a força de cada borda divide-se entre os cordões dela, e a média de 50 a 60 mm mais carregada é a conferida. O momento da chapa em "
               "torno do cordão não entra na conta: em chapa que gira na solda, deixe folga ou use penetração total.")
NOTA_DE_BORDA = ("Cantoneira soldada (D-3422): no apoio só conta o filete na ponta da aba, e a aba gira nele; na viga, os três lados. Não contorne a aba do apoio em cima "
                 "nem embaixo: ela deixa de dobrar, e a viga deixa de girar.")

NOTA_BASE = ("Base (D-3056): a norma dá o arrancamento do chumbador como verificado pelas disposições e pela armadura mínima do bloco da Tabela 18; o bloco e a "
             "armadura dele são dimensionados à parte, pela NBR 6118. A argamassa tem de ter o dobro do fck do bloco.")
NOTA_ANCORAGEM = ("Chumbadores (D-3058): aço e concreto conferidos pela EN 1992-4, como no CYPE Connect; no caso comparado, a força no chumbador mais tracionado saiu "
                  "2 % maior que a dele. A armadura do bloco não entra na conta, e o bloco é dimensionado à parte, "
                  "pela NBR 6118. A argamassa tem de ter o dobro do fck do bloco.")
NOTAS_DA_ANCORAGEM = {
    anc.GANCHO: "No gancho em J, o arrancamento conta só a aderência do trecho reto, sem a dobra. O furo da placa tem folga: as arruelas têm furo-padrão e são soldadas na placa.",
    anc.PARABOLT: "Os valores do parabolt partem de uma avaliação técnica europeia (ETA 24/0932): troque o arrancamento pelo do produto que vai à obra e confira o aço dele.",
    anc.QUIMICO: "A aderência da resina parte dos mínimos do ACI 318-19, para quando não há dado do produto: troque pela do catálogo da resina escolhida."}
NOTA_CRUZ = " Em cruz, cada placa se confere com o cortante perpendicular a ela, sem contar com a outra."
NOTAS_DO_CORTANTE = {bp.ATRITO: "O atrito conta só a compressão que o equilíbrio pede; quando a tração se equilibra só nos chumbadores, use arruelas soldadas ou placa de cisalhamento (6.7.2.3).",
                     bp.ARRUELAS: "As arruelas têm furo-padrão, e a solda delas na placa tem de resistir ao Fv,Rd do chumbador (6.7.2.5).",
                     bp.CHAVE: "A placa de cisalhamento tem solda de penetração total na placa de base, e a armadura do bloco tem de segurar o concreto na frente dela (6.7.2.4)."}
NOTA_TRELICA = ("Treliça (D-3057): cada barra tem força só no eixo dela, e as de duas peças são unidas por chapas espaçadoras. A flambagem da chapa de nó supõe as barras presas para fora do "
                "plano: sem esse travamento, a chapa com barra comprimida flamba antes do fator dado. A flambagem das barras não é conferida aqui.")
NOTA_CANTO = ("Canto da treliça (D-4063): a chapa de nó, soldada no banzo e no apoio, trabalha junto com a chapa de topo e leva parte da força do banzo. Os esforços de cada caso têm de "
              "ser da mesma combinação. O banzo curvo entra reto, na direção da tangente junto do apoio.")
NOTA_DAS_BARRAS = "Ângulo com a perpendicular à face do pilar ou banzo, positivo para cima."
DUAS_OU_UMA = " Duas peças ficam uma de cada lado da chapa; uma só, na frente dela."
DO_TUBO = " O tubo é rasgado e soldado, e vai em todas as barras do nó; com ele, só se parafusa barra de duas peças."
NOTA_UMA_PECA = ("Barra de uma peça só (D-3235): a força corre no centro de gravidade dela, ao lado da chapa. A análise supõe que a barra não gira para fora do plano logo além "
                 "da chapa; a excentricidade no resto do comprimento é conferida no dimensionamento da barra.")
NOTA_TUBO = ("Tubo rasgado (D-3520): a parede junto da solda, a seção rasgada com o Ct da norma e o rasgamento da chapa são conferidos pela NBR 8800; a malha dá as tensões, os "
             "cordões e a flambagem. O tubo redondo entra na malha com 12 faces planas de mesma área, e o retangular, com os cantos vivos.")
NOTA_APOIO_EM_TUBO = ("Banzo ou pilar em tubo (D-3522): a flexão da parede sob a chapa segue a NBR 16239, e a solda nela não conta o ganho com o ângulo da força. A conta usa {uso} de "
                      "compressão no tubo junto do nó. Chapa do outro lado do tubo no mesmo ponto não entra.")
NOTA_U = ("Viga em perfil U (D-3521): a chapa fica nas costas dela e a força corre no centro de gravidade do perfil, fora da alma. {torcao}")
NOTA_U_LIVRE = ("Sem travamento, essa excentricidade torce a ponta da viga, e a chapa e os parafusos resistem sozinhos. Se a laje, a telha ou as terças impedem a torção, marque "
                "«Travada contra a torção».")
SEM_FIM = -5001.0                                             # mm: no campo do topo do pilar, o que diz que ele continua além da ligação
NOTA_U_TRAVADA = "A viga foi dada como travada: a torção vai para a laje, a telha ou as terças, que têm de estar presas nela e não são conferidas aqui."
_NOTA_VIGA_EM_TUBO = "Viga em tubo (D-4370): cada parede tem um filete só, por fora, porque por dentro não há acesso. Na malha, {}."
NOTA_U_LIVRE_DE_TOPO = ("Sem travamento, a ligação resiste sozinha à torção que isso dá. Se a laje, a telha ou as terças impedem a torção, marque "
                        "«Travada contra a torção».")
NOTA_CHAPA_NA_ALMA_DO_U = "A chapa de topo e os furos dela se centram na alma do U, como no modelo 3D."
NOTAS_DE_TOPO = {
    "U": "Viga em perfil U (D-4370): os esforços entram no centro de gravidade do perfil, fora do centro de torção.",
    "TR": _NOTA_VIGA_EM_TUBO.format("os cantos são vivos"), "TC": _NOTA_VIGA_EM_TUBO.format("o tubo tem 12 faces planas de mesma área")}
NOTA_RECORTE = ("Viga em viga (D-3234): o cortante chega na face da alma da viga de apoio, que fica presa nas duas pontas do trecho. A torção e a flexão que ela leva no vão, e a "
                "flambagem lateral da viga recortada, são conferidas no dimensionamento das barras. Com raio zero, arredonde os cantos do recorte na fabricação.")
NOTA_REFORCO = ("Reforço da alma (D-4048): a alma não se solda na chapa de topo, e a força passa toda pelas chapas de reforço, soldadas nela só por um lado cada uma. "
                "Quando a torção governa, alongá-las para dentro da viga ajuda mais que engrossá-las.")
NOTA_INCLINADA = ("Viga inclinada (D-4371): os esforços são nos eixos dela, com N ao longo da viga e Vz no esquadro, onde o eixo cruza a face da alma da viga de apoio. As alturas do recorte se "
                  "medem no esquadro da viga, e o comprimento, na horizontal, da alma do apoio à quina mais próxima.")
NOTA_INCLINADA_NO_PILAR = ("Viga inclinada em pilar (D-4376): os esforços são nos eixos dela, com N ao longo da viga e Vz no esquadro, onde o eixo cruza a face do pilar. As sobras da chapa e as "
                           "alturas dos parafusos se medem a prumo, e os enrijecedores ficam onde as mesas da viga encontram o pilar.")
NOTA_DOIS_LADOS = ("Vigas dos dois lados (D-3236): os esforços das duas têm de ser da mesma combinação, cada uma nos eixos dela. Momentos de sinais contrários somam no painel da "
                   "alma do pilar; confira também o caso em que só um lado está carregado.")
NOTA_PORTICO = ("Pórtico (D-3350): os esforços são os da viga na chapa de ligação, nos eixos inclinados dela. A flambagem lateral da viga, com o travamento da mesa de baixo "
                "junto da mísula, é conferida no dimensionamento das barras.")
NOTA_VARIAVEL = ("Altura variável (D-3690): os esforços entram no meio da altura, na direção da mesa de fora, que é a da barra lançada. A mesa de dentro, inclinada, leva "
                 "parte do cortante, e a análise já conta isso.")
NOTA_NA_BASE = ("Altura variável (D-3960): a placa e os esforços ficam no meio da altura do pé. My positivo puxa os chumbadores do lado da mesa que se inclina. O pórtico já "
                "calcula o pilar pelo eixo do perfil, a não ser com a excentricidade das barras desligada nos critérios. Os esforços digitados entram no meio do pé.")
NOTA_FORA_DO_PORTICO = ("Altura variável (D-3694): os esforços entram no meio da altura que a viga tem na ligação, nos eixos da mesa reta. A mesa inclinada leva parte do cortante, e a "
                        "análise já conta isso.")
NOTA_DA_JANELA = "A mesa de fora do pórtico fica reta, e a de dentro acompanha a altura."
NOTA_DA_MESA_RETA = "Qual das mesas fica reta se escolhe depois, em «Mesa reta»."
SEGUE, CONSTANTE, ESPELHO, OUTRA_ABERTURA = "segue", "constante", "espelho", "outra"
RETA_NA_BASE = {lt.CIMA: "A de fora", lt.NENHUMA: lt.RETAS[lt.NENHUMA]}
OUTRO_LADO = {SEGUE: "A mesma peça, que segue", CONSTANTE: "Altura constante", ESPELHO: "Como a deste lado", OUTRA_ABERTURA: "Outra variação"}
NOTA_PENETRACAO = "Solda em ângulo (D-3350): {pecas} se encontram fora de 60° a 120°. A garganta da conta tem de ser efetiva: na obra, penetração parcial no lugar do filete."
NOTA_BANZO = "Banzo (D-3233): a força do próprio banzo não entra na conta. Confira a seção líquida dele, com estes furos, no dimensionamento da barra."
NOTA_BANZO_ACABA = ("Banzo que acaba no nó (D-4460): a chapa passa a força dele de uma metade à outra. A primeira metade fica presa na ponta e leva o que equilibra as outras barras, "
                    "com a carga das terças apoiadas no nó. Confira a seção líquida das duas, com estes furos, no dimensionamento da barra.")
NOTA_BANZO_T = ("Banzo T (D-3576): a chapa de nó continua a alma, no mesmo plano, com solda de topo de penetração total, que resiste como o metal da chapa. A força do "
                "próprio banzo não entra na conta: confira a barra no dimensionamento.")
NOTA_MINIMA = ("Força mínima: {barras} abaixo dos {minima} que a NBR 8800 (6.1.5.2) pede de cálculo na ligação. Acrescente um caso com essa força na mesma direção e sentido. "
               "Ficam de fora as terças, as travessas de fechamento, os tirantes de barra redonda e o travejamento de barras compostas.")

NOTA_NO_DO_PE = ("Contraventamento (D-3558): a chapa de nó é a do detalhe metálico, soldada no pilar e na placa de base, e a força da barra entra por ela: {forcas}. Os esforços dos "
                 "casos são a reação inteira da base, com essa força já somada.")
NOTA_RIGIDEZ = ("Rigidez (D-3230): secante no momento de cada caso, sem o cortante e já descontadas as barras. A classe usa a rigidez inicial, e a rígida "
                "exige também a do momento do caso. Para o pórtico, a norma pede a de 2/3 do momento resistente; o limite "
                "de rígida só vale em estrutura em que as vigas travam os pilares (6.1.2.2).")
NOTA_CANTONEIRA = "Rigidez não medida: na cantoneira o momento gira a barra nos dois planos, e o giro da ligação não se separa do dela (D-3555)."
NOTA_NAO_MEDIDA = "Rigidez não medida: outro esforço do caso, ou a viga do outro lado, gira a ligação ao contrário do momento, ou a mísula deixa a barra mais rígida do que sozinha. Para medir, acrescente um caso só com momento."
NOTA_FLAMBAGEM = ("Flambagem (D-3231): o menor fator crítico está abaixo de {folga}, e a deformação das chapas não conta esse efeito. Confira se a peça que flamba precisa de "
                  "enrijecedor.")

GEOMETRIA, USO, DEFORMACAO, VON_MISES, DESLOCAMENTO, PRESSAO, FLAMBAGEM = (
    "geometria", "uso", "deformacao", "von_mises", "deslocamento", "pressao", "flambagem")
VISTAS = (("Verificação geral", USO, "Cada peça na cor do aproveitamento dela"),
          ("Deformação", DEFORMACAO, "Deformação equivalente das chapas, de zero ao limite"),
          ("Tensão equivalente", VON_MISES, "Tensão de von Mises, a maior das duas faces"),
          ("Deslocamento", DESLOCAMENTO, "Módulo do deslocamento"),
          ("Flambagem", FLAMBAGEM, "Forma em que as chapas flambam, ampliada; escolha o modo ao lado"),
          ("Pressão no concreto", PRESSAO, "Pressão da placa de base no bloco, vista sem o pilar e a placa"))
MODELAGEM, VERIFICACAO = 0, 1
SUBIDA, PARADA, OSCILACAO = 4.0, 1.2, 2.0                 # s da animação: de zero à carga toda, no fim dela e um ciclo do modo de flambagem
QUADROS, LARGURA_GIF = 40, 900
ABA_RIGIDEZ, ABA_FLAMBAGEM, ABA_AJUSTE = "Rigidez", "Flambagem", "Ajuste"
NOTA_BLOCO = "O bloco de concreto cresceu com a base: leve estas medidas ao projeto da fundação."
VIGA, PILAR, ESFORCOS_ITEM, CHAPA, ENRIJECEDORES, PARAFUSOS, SOLDAS, ANALISE, CHUMBADORES, CORTANTE, BLOCO, BARRAS, RECORTE, OUTRA_VIGA, PORTICO, MISULA = (
    "viga", "pilar", "esforcos", "chapa", "enrijecedores", "parafusos", "soldas", "analise", "chumbadores", "cortante", "bloco", "barras", "recorte", "outra_viga", "portico", "misula")
PLANOS = {rl.XZ: "alma", rl.XY: "mesas"}
COM_PILAR = lt.COM_PILAR
ABA_DO_GRUPO = {vl.PERFIS: vl.CHAPAS, vl.CHAVE: vl.CONCRETO}
NENHUMA, REAL, AMPLIADA = "nenhuma", "real", "ampliada"
ESFORCOS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
RAIZ2 = math.sqrt(2)
PILAR_EMENDADO = "I", "TR"                                  # as formas dos dois pilares da emenda
VIGA_DE_PARTIDA = "W 310 × 38,7"
CANTONEIRA_DE_PARTIDA = 'L 3" × 5/16"'
BANZOS = {"I": ("Perfil I, chapa soldada nele", "W 250 × 73,0"), "L": ("Duas cantoneiras, chapa parafusada", 'L 3" × 5/16"'),
          "U": ("Dois perfis U, chapa parafusada", 'U 6" × 12,20'), "TR": ("Tubo quadrado ou retangular, chapa soldada nele", "TQ 100 × 4,75"),
          "T": ("Perfil T, chapa soldada na alma", ""),
          "TC": ("Tubo redondo, chapa soldada nele", "TC 114,30 × 6,30")}               # forma: (rótulo, perfil de partida)
FACES_DO_TUBO = {lt.MESA: "Face da largura do tubo", lt.ALMA: "Face da altura do tubo"}
COM_REDONDA = (cx.CANTO, cx.NA_BASE, lt.CONTORNO)             # as tabelas de diagonais que aceitam a barra redonda
DO_CANTO = (1.0, 1.25, 1.5)                                 # de onde se olha a chapa em volta do pilar
IGUAL_A_VIGA = "O mesmo da barra dela"
PERFIL_DE_APOIO = "W 410 × 60,0"                            # viga em viga, de partida
PECAS = {"2 L": "Duas cantoneiras, uma de cada lado da chapa", "1 L": "Uma cantoneira só, na frente da chapa",
         "2 U": "Dois perfis U, um de cada lado da chapa", "1 U": "Um perfil U só, na frente da chapa",
         "1 TC": "Um tubo redondo, rasgado e soldado na chapa", "1 TR": "Um tubo quadrado ou retangular, rasgado e soldado na chapa, com a altura no plano dela",
         "1 TR deitado": "Um tubo retangular, rasgado e soldado na chapa, com a altura perpendicular a ela"}
A_METADE = Qt.ItemDataRole.UserRole + 7                      # na célula do nome: a barra é a outra metade do banzo
ANGULO_DA_CUMEEIRA = "78,6"                                  # da outra metade do banzo, com as duas águas a 10 %
PERFIL_DA_BARRA = {"L": 'L 2.1/2" × 1/4"', "U": 'U 4" × 8,04', "TC": "TC 73,00 × 3,75", "TR": "TQ 70 × 3,00", "Ø": 'Ø 3/4"'}
UMA_REDONDA = {cx.UMA_REDONDA: "Uma barra redonda, soldada numa chapa de ponta e com esticador; só trabalha à tração"}
DIAGONAIS = (("D1", 'L 2.1/2" × 1/4"', "45", "2", "2 L"), ("D2", 'L 2.1/2" × 1/4"', "-45", "2", "2 L"))      # barra, perfil, ângulo e parafusos de partida


def _numeros(texto: str, campo: str) -> list[float]:
    try:
        v = [un.ler_numero(t) for t in texto.replace("/", ";").split(";") if t.strip()]
    except ValueError:
        raise lm.LigacaoInvalida(f"{campo}: «{texto}» não é uma lista de números separados por ponto e vírgula") from None
    if not v:
        raise lm.LigacaoInvalida(f"{campo}: informe ao menos um valor")
    return v


def _ou_padrao(campo, nome: str, padrao: float, escondido: bool) -> list[float]:
    """Os números do campo; o que não se lê num campo escondido, que a ligação não usa, não segura o resto."""
    try:
        return _numeros(campo.text(), nome)
    except lm.LigacaoInvalida:
        if not escondido:
            raise
        return [padrao]


def _lista(v) -> str:
    return "; ".join(un.formatar_numero(x, 0 if abs(x - round(x)) < 1e-6 else 1).replace(".", "") for x in v)                # sem o ponto de milhar, que `ler_numero` recusa


def _escolher(w: QComboBox, dado) -> None:
    """O item de `dado`, sem o sinal."""
    w.blockSignals(True)
    w.setCurrentIndex(max(w.findData(dado), 0))
    w.blockSignals(False)


def _nome_do_eletrodo(p: lt.Parametros) -> str:
    return p.eletrodo or next((n for n, fw in lig.ELETRODOS.items() if fw == p.fw), "")


class CalculadoraLigacaoMetalica(QWidget):
    vai_calcular = Signal()
    calculada = Signal(object)                                # o resultado
    redesenhada = Signal()                                    # a entrada mudou e a prévia já é dela

    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de ligação metálica")
        self.resize(1680, 1000)
        aplicar_estilo(self, so_folha=True)
        self.resultado: lm.Resultado | None = None
        self._malha = None
        eu = weakref.ref(self)
        self.destroyed.connect(lambda *_: eu() is not None and eu()._soltar_dados())
        self.item = VIGA
        self._itens = {}
        self._notas: list[tuple[str, str]] = []
        self._casos_por_barra = ""                            # o tipo em que cada coluna é a normal de uma barra, ou nada
        self._das_barras = lt.TRELICA                         # de quem são as barras da tabela, e as que ficam guardadas para quando o tipo voltar
        self._barras_de = {lt.TRELICA: DIAGONAIS, **cx.DE_PARTIDA}
        self._abertas: dict[str, lt.Diagonal] = {}            # MET.29h: as barras da treliça como vieram do projeto, com o que a tabela não mostra
        self._perfil_da_forma = {f: perfil for f, (_, perfil) in BANZOS.items()} | {lt.VIGA: PERFIL_DE_APOIO}
        self._forma_do_apoio, self._lista_de_vigas, self._formas_da_viga, self._viga_de = "I", "I", (), {}                 # MET.14l: a cantoneira e o pilar de cima ocupam o campo da viga
        self.casos_de_exemplo = True                          # até o usuário mexer nos esforços
        self.pode_fechar = lambda: True                       # MET.29: a ligação do projeto pergunta pelo que não foi guardado
        self.u_f, self.u_m = (un.unidade_de_apresentacao(g) for g in ("forca", "momento"))
        self._preenchendo = self._enquadrar = True
        self._de_lado = self._do_canto = False
        self._previa_atrasada = False                         # a entrada não se lê, e o 3D é o de antes dela
        self._ultimo_portico = ""
        self.sobra_do_apoio = None                           # no nó de treliça do projeto: `lt.Parametros` → a sobra do apoio acima da chapa (D-4461)
        self.do_no = None                                    # no joelho e na cumeeira do projeto: posição da chapa → `ligacoes_portico.Medidas` do nó (AS.4i)
        self._la: lt.Parametros | None = None                 # com vigas dos dois lados, a que não está nos campos; os esforços dela, por linha da tabela
        self._casos_la: list[tuple[float, ...]] = []
        self._contra_la = None                                # o contraventamento do outro lado e as forças dele, enquanto o tipo não o leva
        self._com_o_outro, self._do_outro_lado = False, {}  # MET.14k: na viga por cima do apoio, os textos do outro lado enquanto ela não segue
        self._no_outro = False                                # se os campos são os da viga do outro lado
        self.casos_da_oposta = None                           # na ligação do projeto, quem sabe os esforços da outra viga: casos → (casos, os dela)
        self.mesmo_detalhe = False                            # MET.29b: na ligação do projeto só os esforços mudam de um lado para o outro
        self._trocando = False                                # durante a troca de lado os campos mudam sem a ligação mudar

        self.livres = cl.LivresDaLigacao(self._entrada_mudou, self.acrescentar_livre, self.tirar_livre)
        self.chapas_de_mesa = cm.MesasDaLigacao(_numeros, _lista)
        self.assento = ca.AssentoDaLigacao()
        self.reforcos = cr.ReforcosDaLigacao(_lista)
        self.na_viga = ct.TopoNaViga()
        self.assento.perfis_da_outra(_nomes_dos_perfis("I"))
        self.emenda = ce.EmendaDaLigacao()
        self._rotulos_trocados: list[tuple] = []            # (rótulo, texto, campo, dica) de antes da emenda que os troca
        entrada = self._montar_entrada()
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(480)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolagem = rolagem
        self.divisor = QSplitter()
        self.divisor.addWidget(self._montar_vista())
        self.divisor.addWidget(self._montar_painel(rolagem))
        self.divisor.setStretchFactor(0, 1)
        self.divisor.setSizes([930, 730])

        self.cabecalho = cabecalho = CabecalhoFerramenta("Calculadora de ligação metálica")
        self.sugerir_bt = QPushButton("Sugerir medidas")
        self.sugerir_bt.setObjectName("botaoSugerirLigacao")
        self.sugerir_bt.setMinimumHeight(40)
        self.sugerir_bt.setToolTip("Volta chapas, furos e soldas às medidas usuais para os perfis escolhidos. Não dimensiona: confira no Calcular")
        self.sugerir_bt.clicked.connect(lambda *_: self.sugerir(False))
        cabecalho.adicionar_acao(self.sugerir_bt)
        self.ajustar_bt = QPushButton("Ajustar até passar")
        self.ajustar_bt.setObjectName("botaoAjustarLigacao")
        self.ajustar_bt.setMinimumHeight(40)
        self.ajustar_bt.setToolTip("Calcula e engrossa só o que reprova: solda, chapa e parafuso, uma medida comercial por vez, até a ligação atender. "
                                   "Os perfis não mudam. Se não achar, o detalhe fica como está e o motivo aparece")
        self.ajustar_bt.clicked.connect(lambda *_: self.ajustar())
        cabecalho.adicionar_acao(self.ajustar_bt)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de ligação metálica", nome=lambda: self.nome.text().strip(),
                                     documentos=self.documentos_do_detalhe, memorial=self._lados_do_memorial).no_cabecalho(cabecalho)
        self.exportador.botao_dxf.setToolTip("Exporta em DXF (R2018) a elevação, o corte, as chapas com os furos cotados e a lista de materiais")
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        self.faixa = FaixaInfo("Cálculo isolado · não vinculado ao modelo · chapas por elementos finitos com aço elastoplástico (NBR 8800:2024)",
                               f"mm · {self.u_f} · {self.u_m}")
        cc.addWidget(self.faixa)
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.setInterval(300)
        self._espera.timeout.connect(self.atualizar_previa)
        self._preenchendo = False
        self._listar_apoios()
        self._listar_vigas()
        self.sugerir()
        self._ligar(entrada)
        self.atualizar_previa()
        self.vista.vista_inicial()
        if calcular_ao_abrir:
            self.calcular()

    # --- montagem ----------------------------------------------------------------------------------------------------
    def _perfis(self, atual: str, forma: str = "I") -> QComboBox:
        c = QComboBox()
        c.setMaxVisibleItems(18)
        c.addItems(_nomes_dos_perfis(forma))
        c.setCurrentText(atual)
        return c

    def _acos(self, atual: str = "ASTM A572 Gr. 50") -> QComboBox:
        c = QComboBox()
        for a in acos():
            c.addItem(f"{a.nome} (fy {a.fy:g})", a.nome)
        c.setCurrentIndex(c.findData(atual))
        return c

    def _montar_entrada(self) -> QWidget:
        self.nome = QLineEdit("L1")
        self.tipo = QComboBox()
        for chave, rotulo in lt.TIPOS.items():
            self.tipo.addItem(rotulo, chave)
        self.viga, self.pilar = self._perfis(VIGA_DE_PARTIDA, VIGA_I_OU_T), self._perfis("W 250 × 73,0")
        self.aco_viga, self.aco_pilar, self.aco_chapa = self._acos(), self._acos(), self._acos()
        self.variavel_viga, self.variavel_pilar = QPushButton("Altura variável…"), QPushButton("Altura variável…")
        self.ponta_viga, self.ponta_pilar = QComboBox(), QComboBox()
        self.comprimento_viga, self.comprimento_pilar = campo_numero(0.5, 60, 6, 2, "m"), campo_numero(0.5, 60, 6, 2, "m")
        for b, w, c, perfil in ((self.variavel_viga, self.ponta_viga, self.comprimento_viga, self.viga), (self.variavel_pilar, self.ponta_pilar, self.comprimento_pilar, self.pilar)):
            b.setToolTip("Perfil I soldado em que a altura muda de uma ponta à outra: informe as medidas dele")
            b.clicked.connect(lambda *_, q=perfil: self.escolher_variavel(q))
            w.setToolTip("Qual das duas alturas do perfil chega à ligação")
            c.setToolTip("De uma altura do perfil à outra: dá a inclinação da mesa que não é reta")
        self.reta_viga, self.outro_lado, self.reta_pilar = QComboBox(), QComboBox(), QComboBox()
        for w, itens in ((self.reta_viga, lt.RETAS), (self.outro_lado, OUTRO_LADO), (self.reta_pilar, RETA_NA_BASE)):
            for chave, rotulo in itens.items():
                w.addItem(rotulo, chave)
        self.reta_viga.setToolTip("A mesa que segue na linha da viga; a outra acompanha a altura")
        self.reta_pilar.setToolTip("A mesa que sobe a prumo no pilar; a outra acompanha a altura")
        self.outro_lado.setToolTip("Como a altura da viga do outro lado da emenda muda, saindo dela. As duas têm a mesma altura na emenda")
        self.abre_outro = campo_numero(-270, 270, 0, 1, "mm/m")
        self.abre_outro.setToolTip("Quanto a altura da outra viga cresce por metro, saindo da emenda; negativo se ela se estreita")
        self._lidas: dict = {}                               # as barras abertas de um arquivo ou do projeto, com as medidas que os campos arredondam
        self.banzo = QComboBox()
        for forma, (rotulo, _) in BANZOS.items():
            if forma != "T" or _nomes_dos_perfis("T"):                                    # o T só existe na biblioteca do escritório
                self.banzo.addItem(rotulo, forma)
        self.banzo.setToolTip("As duas cantoneiras ou os dois U ficam um de cada lado da chapa de nó; no perfil I e no tubo ela é soldada na face")
        self.uso_do_apoio = campo_numero(0, 100, 0, 0, "%")
        self.uso_do_apoio.setToolTip("Maior tensão de compressão no tubo junto do nó, de N com M, em relação a fy/γa1. Ela diminui a resistência da parede; tração não conta")

        self.apoio = QComboBox()
        self.dois_lados = QCheckBox("Vigas dos dois lados do apoio")
        self.dois_lados.setToolTip("Outra viga na outra mesa do pilar ou do outro lado da alma, com perfil, medidas e esforços próprios, na mesma conta")
        self.lado = QComboBox()
        self.lado.addItem("Viga deste lado", False)
        self.lado.addItem("Viga do outro lado", True)
        self.lado.setToolTip("De qual das vigas são os campos abaixo; a árvore e o clique no 3D também trocam")
        self.costas = QCheckBox("Costas das duas U do mesmo lado")
        self.costas.setToolTip("As duas vigas U na mesma linha, viradas para o mesmo lado, como uma viga contínua cortada no apoio. Desmarcado, uma é a outra girada 180° em planta")
        self.fim_do_pilar = campo_numero(SEM_FIM, 5000, SEM_FIM, 0, "mm")
        self.fim_do_pilar.setSpecialValueText("segue")
        self.fim_do_pilar.setToolTip("Do topo da viga, ou da chapa de nó no apoio da treliça, ao topo do pilar. «segue»: o pilar continua além da ligação. Os parafusos e as soldas só vão até onde há pilar, e o tubo e o T têm de passar da chapa de nó pelo menos a altura da seção (no redondo, 1,25 dela). Na treliça, a partir de duas alturas a conta não muda")
        self.travada = QCheckBox("Travada contra a torção")
        self.travada.setToolTip("Laje, telha ou terças presas na viga U impedem que ela torça. Desmarcado, a ligação resiste sozinha à excentricidade do perfil")
        self.rebaixo = campo_numero(-1000, 1000, 0, 0, "mm")
        self.rebaixo.setToolTip("Quanto o topo desta viga fica abaixo do topo da primeira; negativo quando fica acima. Muda os furos e os enrijecedores sugeridos")
        self.apoio.setToolTip("Onde a ligação encosta: na mesa do pilar, na alma dele, entre as mesas, ou na alma de outra viga")

        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.t_chapa, self.t_tala = mm(3, 100, 16), mm(3, 100, 12.5)
        self.sobra_sup, self.sobra_inf, self.sobra_lat = mm(-1000, 500, 10, 0), mm(-1000, 500, 10, 0), mm(0, 300, 10, 0)
        self.sobra_sup.setToolTip("Quanto a chapa passa da mesa de cima da viga; negativo do lado recortado, em que ela acaba antes do topo")
        self.sobra_inf.setToolTip("Quanto a chapa passa da mesa de baixo da viga; negativo do lado recortado, em que ela acaba antes do fundo")
        self.altura_chapa, self.largura_chapa = mm(40, 2000, 200, 0), mm(30, 500, 90, 0)
        self.folga = mm(0, 50, 10, 0)
        self.folga.setToolTip("Entre a ponta da viga e o que fica na frente dela: a face ou a borda das mesas do pilar, a alma da viga de apoio, ou a outra ponta na emenda")
        self.banzo_acaba = QCheckBox("O banzo acaba neste nó")
        self.banzo_acaba.setToolTip("Na cumeeira ou onde o banzo muda de inclinação: as duas metades dele param no nó, e a chapa passa a força inteira de uma à outra. "
                                    "A outra metade entra na lista de barras, com o maior ângulo")
        self.mesa_de_baixo = QCheckBox("Na mesa de baixo do perfil")
        self.mesa_de_baixo.setToolTip("O pilar tem mesas diferentes. Desmarcado, a viga chega à de cima, a primeira do cadastro")
        self.dentro = QCheckBox("A viga entra entre as mesas do pilar")
        self.dentro.setToolTip("Desmarcado, a viga para antes das mesas e a chapa vai até ela: a montagem é mais fácil, e os parafusos levam mais momento")
        self.solda_na_viga, self.solda_no_apoio = QCheckBox("Soldada na viga"), QCheckBox("Soldada no apoio")
        self.solda_na_viga.setToolTip("Filete na ponta e nas bordas de cima e de baixo da aba, no lugar dos parafusos da viga. Com duas vigas, vale para as duas")
        self.solda_no_apoio.setToolTip("Filete só na ponta da aba, no lugar dos parafusos do apoio: a aba fica livre para dobrar. Com duas vigas, vale para as duas")
        self.chapa_z = mm(-1000, 1000, 0, 0)
        self.chapa_z.setToolTip("Do meio da altura da viga ao meio da chapa ou da cantoneira, para cima positivo; os furos têm as alturas deles")
        self.desnivel = mm(-1000, 1000, 0, 0)
        self.desnivel.setToolTip("Do topo da viga ao topo da viga de apoio, positivo quando a de apoio fica mais alta. Muda o recorte sugerido")
        self.recorte_cima, self.recorte_baixo, self.recorte_comprimento = mm(0, 1000, 0, 0), mm(0, 1000, 0, 0), mm(0, 1000, 0, 0)
        for w in (self.recorte_cima, self.recorte_baixo):
            w.setSpecialValueText("sem recorte")
            w.setToolTip("Altura tirada da viga, com a mesa, para ela não bater na mesa da viga de apoio")
        self.recorte_comprimento.setToolTip("Da face da alma da viga de apoio ao fim do recorte")
        self.recorte_raio = mm(0, 100, 0, 0)
        self.recorte_raio.setSpecialValueText("canto vivo")
        self.recorte_raio.setToolTip("Do canto de dentro do recorte; no máximo a altura do recorte menos a espessura da mesa")
        self.reforco, self.reforco_comprimento = mm(0, 50, 0), mm(50, 1000, 200, 0)
        self.reforco.setSpecialValueText("sem reforço")
        self.reforco.setToolTip("Espessura das chapas soldadas na alma recortada, uma de cada lado, e na chapa de topo: é o que faz a ponta sem as mesas resistir à torção")
        self.reforco_comprimento.setToolTip("Do fim do recorte à ponta das chapas. É nesse trecho que a torção passa das mesas para elas")
        self.chanfro = mm(0, 100, lt.CHANFRO, 0)
        self.chanfro.setSpecialValueText("cantos vivos")
        self.chanfro.setToolTip("Dos cantos do enrijecedor junto da alma, igual nos dois lados do canto: livra o raio de concordância do perfil do pilar")
        self.enrijecedores = mm(0, 50, 9.5)
        self.enrijecedores.setSpecialValueText("sem enrijecedores")
        self.enrijecedores.setToolTip("Espessura das chapas soldadas entre as mesas do pilar, na altura das mesas da viga")

        self.diametro = QComboBox()
        for d in lig.DIAMETROS:
            self.diametro.addItem(self._bitola(d), d)
        self.classe = QComboBox()
        self.aperto = QComboBox()
        self.aperto.addItem("Normal, por contato", 0.0)
        for nome, mu in lig.ATRITO.items():
            self.aperto.addItem(f"Atrito · {nome[:1].lower() + nome[1:]} (μ = {un.formatar_numero(mu, 2)})", mu)
        self.aperto.setToolTip("Por atrito, o parafuso é apertado com a protensão da norma (A325, A490 ou o do escritório que a recebe) e a ligação não pode deslizar em serviço")
        self.alturas, self.colunas = QLineEdit(), QLineEdit()
        self._dica_das_alturas = "Altura de cada fila a partir do meio da viga, para cima positiva, separadas por ponto e vírgula"
        self.alturas.setToolTip(self._dica_das_alturas)
        self.alturas_apoio = QLineEdit()
        self.alturas_apoio.setPlaceholderText("iguais às da viga")
        self.alturas_apoio.setToolTip("Altura das filas na aba do pilar ou da viga de apoio, a partir do meio da viga. Em branco, as mesmas da aba na viga")
        self.gabarito = mm(20, 1000, 100, 0)
        self.gabarito.setToolTip("Distância entre as duas colunas de parafusos, uma de cada lado da alma")
        self.mesa_colunas, self.gabarito_mesa = QLineEdit(), mm(0, 1000, 90, 0)
        self.mesa_colunas.setToolTip("Distância de cada fila à ponta da viga, separadas por ponto e vírgula; repetem-se do outro lado")

        self.placa_x, self.placa_y = mm(40, 3000, 400, 0), mm(40, 3000, 300, 0)
        self.tipo_chumbador, self.d_chumbador, self.aco_chumbador = QComboBox(), QComboBox(), QComboBox()
        for chave, rotulo in anc.TIPOS.items():
            self.tipo_chumbador.addItem(rotulo, chave)
        self._listar_chumbadores(anc.NBR8800)
        self._produto = None                                                                # o chumbador do escritório que está nos campos
        self.fissurado = QCheckBox("Concreto fissurado")
        self.fissurado.setChecked(True)
        self.fissurado.setToolTip("Desmarque só se o concreto em volta dos chumbadores fica comprimido em serviço")
        self.fendilhamento = QCheckBox("Conferir o fendilhamento do bloco")
        self.fendilhamento.setChecked(True)
        self.fendilhamento.setToolTip("Dispensado pela EN 1992-4 (7.2.1.7) com concreto fissurado e armadura do bloco que limita as fissuras a 0,3 mm")
        self.tau_ucr, self.tau_cr = campo_numero(0.5, 40, 4.5, 1, "MPa"), campo_numero(0.5, 40, 1.4, 1, "MPa")
        self.nrk_p, self.gama_inst = campo_numero(0.1, 1000, 10, 1, "kN"), campo_numero(1.0, 1.4, 1.2, 1)
        for w in (self.tau_ucr, self.tau_cr):
            w.setToolTip("Aderência característica da resina com a haste, do catálogo do produto (τRk)")
        self.nrk_p.setToolTip("Valor característico do catálogo do produto (NRk,p), no concreto escolhido acima")
        self.gama_inst.setToolTip("Coeficiente do produto para a instalação (γinst): 1,0; 1,2 ou 1,4")
        self.chumbador_x, self.chumbador_y = QLineEdit(), QLineEdit()
        for w, onde in ((self.chumbador_x, "da alma"), (self.chumbador_y, "das mesas")):
            w.setToolTip(f"Distância de cada fila ao eixo do pilar na direção {onde}, com sinal, separadas por ponto e vírgula")
        self.embutimento = mm(40, 3000, 450, 0)
        self.embutimento.setToolTip("Da face do bloco à ponta do chumbador")
        self.cortante = QComboBox()
        for chave, rotulo in bp.CORTANTE.items():
            self.cortante.addItem(rotulo, chave)
        self.chave_altura, self.chave_largura, self.chave_t = mm(20, 1000, 120, 0), mm(50, 2000, 150, 0), mm(6, 100, 19)
        self.chave_altura.setToolTip("Da face de baixo da placa de base à ponta, com a argamassa")
        self.chave_cruz = QCheckBox("Em cruz, para o cortante nas duas direções")
        self.chave_cruz.setToolTip("Outra placa igual, na direção das mesas: cada uma leva o cortante perpendicular a ela")
        self.bloco_x, self.bloco_y, self.bloco_h = mm(100, 10000, 800, 0), mm(100, 10000, 800, 0), mm(100, 10000, 800, 0)
        self.bloco_dx, self.bloco_dy = mm(-5000, 5000, 0), mm(-5000, 5000, 0)
        for w, onde in ((self.bloco_dx, "da alma"), (self.bloco_dy, "das mesas")):
            w.setToolTip(f"Do centro da placa ao centro do bloco na direção {onde}, com sinal: diferente de zero com o pilar fora do centro do bloco")
        self.impede = lambda: ""                             # por que a ligação do projeto não se calcula como está nos campos (`ligacao_vinculada`)
        self.do_modelo: tuple[str, ...] = ()                  # as fundações lançadas de que o bloco vem (`ligacao_vinculada`)
        self.vizinhas: tuple = ()                             # as outras bases no mesmo concreto, também de lá
        self.nos: tuple = ()                                  # as chapas de nó dos contraventamentos no pé, também de lá
        self.fck, self.argamassa = campo_numero(20, 90, 25, 0, "MPa"), mm(10, 200, 40, 0)

        self._montar_campos_do_portico(mm)
        self.d_no = QComboBox()                              # AS.4s: no canto, os parafusos das barras têm o diâmetro deles
        for i in range(self.diametro.count()):
            self.d_no.addItem(self.diametro.itemText(i), self.diametro.itemData(i))
        self.d_no.setToolTip("Dos parafusos das barras, na chapa de nó; a classe e o aperto são os mesmos da chapa de topo")
        self.perna_mesa, self.perna_alma = mm(3, 40, 7), mm(3, 40, 5)
        self.eletrodo = QComboBox()
        self._listar_meios(eletrodo="E70")

        self.casos = QTableWidget(0, 1 + len(ESFORCOS))
        self.casos.setObjectName("tabelaCasosLigacao")
        self.casos.setHorizontalHeaderLabels(["Caso", *(f"{e}\n({self.u_f if e[0] in 'NV' else self.u_m})" for e in ESFORCOS)])
        self.casos.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.casos.verticalHeader().setVisible(False)
        self.casos.verticalHeader().setDefaultSectionSize(32)
        self.casos.setMinimumHeight(150)
        mais, menos = QPushButton("Acrescentar caso"), QPushButton("Tirar o caso")
        mais.clicked.connect(lambda *_: self.acrescentar_caso())
        menos.clicked.connect(lambda *_: self.tirar_caso())
        botoes = QWidget()
        lb = QHBoxLayout(botoes)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(mais)
        lb.addWidget(menos)
        lb.addStretch(1)
        nota = QLabel()
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.nota_esforcos = nota

        self.barras = QTableWidget(0, 5)
        self.barras.setObjectName("tabelaBarrasTrelica")
        self.barras.setHorizontalHeaderLabels(["Barra", "Perfil", "Ângulo\n(°)", "Parafusos\npor fila", "Peças"])
        self.barras.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.barras.horizontalHeader().moveSection(4, 1)                                    # «Peças» ao lado do nome; os índices das colunas não mudam
        for j, larg in ((2, 70), (3, 80), (4, 112)):                                        # sobra mais para o nome do perfil
            self.barras.horizontalHeader().setSectionResizeMode(j, QHeaderView.ResizeMode.Fixed)
            self.barras.setColumnWidth(j, larg)
        self.barras.verticalHeader().setVisible(False)
        self.barras.verticalHeader().setDefaultSectionSize(34)
        self.barras.setMinimumHeight(190)
        for d in DIAGONAIS:
            self._escrever_barra(*d)
        self.contra = cx.ContraventoDaLigacao(self.u_f, self.diametro, self.classe, self.aperto)
        for de, para in ((self._perfis(self.viga.currentText()), self.contra.segunda), (self._acos(), self.contra.aco_segunda)):
            for i in range(de.count()):
                para.addItem(de.itemText(i), de.itemData(i))
            para.setCurrentIndex(de.currentIndex())
        self.mais_barra, self.menos_barra = QPushButton("Acrescentar barra"), QPushButton("Tirar a barra")
        self.mais_barra.clicked.connect(lambda *_: self.acrescentar_barra())
        self.menos_barra.clicked.connect(lambda *_: self.tirar_barra())
        botoes_barra = QWidget()
        lb = QHBoxLayout(botoes_barra)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(self.mais_barra)
        lb.addWidget(self.menos_barra)
        lb.addStretch(1)
        self.aco_barras = self._acos("ASTM A36")
        self.nota_barras = nota_barras = QLabel(NOTA_DAS_BARRAS + DUAS_OU_UMA + DO_TUBO)
        nota_barras.setWordWrap(True)
        nota_barras.setObjectName("textoSecundario")
        self.entre_furos, self.ponta, self.no_x = mm(20, 500, 50, 0), mm(15, 300, 40, 0), mm(-1000, 1000, 125)
        self.ponta.setToolTip("Do último furo à ponta da cantoneira e à borda da chapa")
        self.passo_chapa = mm(0, 25, 0, 0)
        self.passo_chapa.setSpecialValueText("exatas")
        self.passo_chapa.setToolTip("Os cantos da chapa de nó, os rasgos e o começo das barras vão para a medida redonda, sempre para mais, e a conta usa a chapa já arredondada")
        self.no_x.setToolTip("Da face do pilar ou banzo ao ponto em que os eixos das barras se encontram, para dentro dele; «Sugerir medidas» põe esse ponto no eixo")
        self.cobre = mm(40, 2000, 100, 0)
        self.cobre.setToolTip("Quanto cada tubo entra na chapa, que é o comprimento dos quatro cordões dele")
        self.n_banzo = QSpinBox()
        self.n_banzo.setRange(2, 30)
        self.gabarito_banzo = mm(0, 400, 40, 0)
        self._escrever_caso("ELU 1", self._caso_de_exemplo())

        self.elemento = mm(15, 100, 35, 0)
        self.elemento.setToolTip("Lado dos elementos longe dos furos. Menor dá mais detalhe e demora mais")
        self.limite = campo_numero(0.5, 15.0, 5.0, 1, "%")
        self.limite.setToolTip("Maior deformação equivalente aceita nas chapas; 5 % é o usual")

        teto = math.floor(1000 * vi.limite()) / 10
        self.sobe_viga = campo_numero(-teto, teto, 0, 1, "%")
        self.sobe_viga.setToolTip("Da viga com a horizontal: positiva quando ela sobe saindo da ligação. Muda as medidas sugeridas")

        self.vao = campo_numero(0.5, 60, 5, 2, "m")
        self.vao.setToolTip("Vão da viga, ou altura do pilar na base, que classifica a ligação em rígida, semirrígida ou rotulada")

        self.secoes = {
            VIGA: secao_formulario("Viga", "I", (("Perfil", self.viga), (None, self.variavel_viga), ("Altura na ligação", self.ponta_viga), ("Comprimento", self.comprimento_viga), ("Inclinação da viga", self.sobe_viga),
                                                   ("Mesa reta", self.reta_viga), ("Outro lado da emenda", self.outro_lado), ("Variação da altura", self.abre_outro),
                                                   ("Aço", self.aco_viga), ("Rebaixo do topo", self.rebaixo), (None, self.travada), ("Inclinação", self.assento.inclinacao))),
            PILAR: secao_formulario("Pilar", "I", (("Ligação na", self.apoio), ("Seção", self.banzo), ("Perfil", self.pilar), (None, self.banzo_acaba), (None, self.variavel_pilar), (None, self.mesa_de_baixo), ("Altura na ligação", self.ponta_pilar),
                                                      ("Comprimento", self.comprimento_pilar), ("Mesa reta", self.reta_pilar), ("Aço", self.aco_pilar), ("Topo do pilar acima da viga", self.fim_do_pilar), ("Compressão no tubo", self.uso_do_apoio))),
            BARRAS: secao_formulario("Barras da treliça", "╱", ((None, self.barras), (None, botoes_barra), ("Aço", self.aco_barras), (None, nota_barras))),
            ESFORCOS_ITEM: secao_formulario("Esforços", "↧", ((None, self.casos), (None, botoes), (None, nota))),
            CHAPA: secao_formulario("Chapa", "▭", (
                ("Aço das chapas", self.aco_chapa), ("Espessura", self.t_chapa), ("Na direção da alma", self.placa_x), ("Na direção das mesas", self.placa_y), ("Sobra em cima", self.sobra_sup), ("Sobra embaixo", self.sobra_inf),
                ("Sobra dos lados", self.sobra_lat), ("Altura", self.altura_chapa), ("Largura", self.largura_chapa), (None, self.solda_na_viga), (None, self.solda_no_apoio),
                ("Meio da chapa", self.chapa_z), ("Nervura na sobra", self.nervura), ("Folga", self.folga), ("Tubo soldado na chapa", self.cobre), (None, self.dentro), ("Encontro dos eixos", self.no_x), ("Medidas múltiplas de", self.passo_chapa), ("Espessura das talas das mesas", self.t_tala))),
            RECORTE: secao_formulario("Recorte da viga", "⌐", (
                ("Altura em cima", self.recorte_cima), ("Altura embaixo", self.recorte_baixo), ("Comprimento", self.recorte_comprimento),
                ("Raio do canto", self.recorte_raio), ("Chapas na alma", self.reforco), ("Além do recorte", self.reforco_comprimento),
                ("Desnível dos topos", self.desnivel))),
            PORTICO: secao_formulario("Posição e pontas", "∧", (
                ("Inclinação da viga", self.inclinacao), ("Inclinação da outra viga", self.inclinacao_outra), ("Chapa de ligação", self.posicao_chapa), ("Ligação", self.junta),
                ("Ponta do pilar", self.fim_pilar), ("Sobra acima da chapa", self.sobra_pilar), ("Chapa de fechamento", self.tampa))),
            MISULA: secao_formulario("Mísula", "◺", (
                ("Tipo", self.misula), ("Posição", self.misula_lado), ("Perfil", self.misula_perfil), ("Altura junto da chapa", self.misula_h), ("Comprimento", self.misula_l),
                ("Largura da mesa", self.misula_b), ("Espessura da mesa", self.misula_tf), ("Espessura da alma", self.misula_tw), ("Enrijecedor da viga", self.enrijecedor_viga))),
            ENRIJECEDORES: secao_formulario("Enrijecedores do pilar", "▤", (("Espessura", self.enrijecedores), ("Diagonal do painel", self.diagonal), ("Chanfro dos cantos", self.chanfro))),
            **self.chapas_de_mesa.secoes, **self.reforcos.secoes, **self.assento.secoes, **self.na_viga.secoes, **self.emenda.secoes, **self.contra.secoes,
            PARAFUSOS: secao_formulario("Parafusos", "⬡", (
                ("Diâmetro", self.diametro), ("Classe", self.classe), ("Aperto", self.aperto), ("Alturas das filas (mm)", self.alturas), ("Filas no apoio (mm)", self.alturas_apoio),
                ("Entre colunas", self.gabarito), ("Colunas (mm)", self.colunas), ("Filas nas mesas (mm)", self.mesa_colunas),
                ("Entre colunas nas mesas", self.gabarito_mesa), ("Entre furos", self.entre_furos), ("Do furo à ponta", self.ponta),
                ("Diâmetro na chapa de nó", self.d_no), ("Por fila no banzo", self.n_banzo), ("Linha dos furos no banzo", self.gabarito_banzo))),
            SOLDAS: secao_formulario("Soldas de filete", "◣", (
                ("Perna nas mesas", self.perna_mesa), ("Perna nas almas e chapas", self.perna_alma), ("Eletrodo", self.eletrodo))),
            CHUMBADORES: secao_formulario("Chumbadores", "⚓", (
                ("Tipo", self.tipo_chumbador), ("Diâmetro", self.d_chumbador), ("Aço", self.aco_chumbador), ("Filas na direção da alma (mm)", self.chumbador_x), ("Filas na direção das mesas (mm)", self.chumbador_y),
                ("Embutimento no concreto", self.embutimento), ("", self.fissurado), ("", self.fendilhamento), ("Aderência sem fissura", self.tau_ucr),
                ("Aderência fissurado", self.tau_cr), ("Arrancamento", self.nrk_p), ("Segurança de instalação", self.gama_inst))),
            CORTANTE: secao_formulario("Cortante na base", "⇆", (
                ("Passa por", self.cortante), ("Altura da placa de cisalhamento", self.chave_altura), ("Largura", self.chave_largura),
                ("Espessura", self.chave_t), (None, self.chave_cruz))),
            BLOCO: secao_formulario("Bloco de concreto", "▣", (
                ("Na direção da alma", self.bloco_x), ("Na direção das mesas", self.bloco_y), ("Altura", self.bloco_h),
                ("Centro do bloco na direção da alma", self.bloco_dx), ("Centro do bloco na direção das mesas", self.bloco_dy), ("fck", self.fck),
                ("Argamassa sob a placa", self.argamassa))),
            ANALISE: secao_formulario("Análise", "⚙", (("Tamanho do elemento", self.elemento), ("Limite de deformação", self.limite), ("Vão da barra", self.vao))),
            **self.livres.secoes}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.erro.hide()
        self.nota_outra = QLabel()                            # no memorial, a viga que não está nos campos e o que é livre
        self.nota_outra.setWordWrap(True)
        self.nota_outra.hide()
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for s in self.secoes.values():
            col.addWidget(s)
        col.addWidget(self.nota_outra)
        col.addStretch(1)
        return entrada

    def _montar_campos_do_portico(self, mm) -> None:
        """Do joelho e da cumeeira (MET.14h)."""
        def lista(itens: dict[str, str]) -> QComboBox:
            c = QComboBox()
            for chave, rotulo in itens.items():
                c.addItem(rotulo, chave)
            return c

        self.inclinacao, self.inclinacao_outra = campo_numero(-170, 170, 10, 1, "%"), campo_numero(-170, 170, -10, 1, "%")
        self.inclinacao.setToolTip("Da viga com a horizontal: positiva quando ela sobe saindo da ligação")
        self.inclinacao_outra.setToolTip("Da viga do outro lado, saindo da ligação: positiva quando ela sobe")
        self.posicao_chapa = QComboBox()
        self.junta = lista({"parafusada": "Parafusada", "soldada": "Soldada"})
        self.junta.setToolTip("Soldada: a viga vai direto na mesa do pilar; na cumeeira, as duas vigas na mesma chapa")
        self.fim_pilar = QComboBox()
        self.sobra_pilar, self.tampa, self.diagonal = mm(0, 1000, 10, 0), mm(0, 50, 9.5), mm(0, 50, 0)
        self.sobra_pilar.setToolTip("Quanto a barra que recebe a chapa passa do topo dela")
        self.nervura, self.enrijecedor_viga = mm(0, 50, 0), mm(0, 50, 0)
        for w, vazio, dica in ((self.tampa, "sem chapa", "Espessura da chapa que fecha a ponta da barra"),
                               (self.diagonal, "sem diagonal", "Espessura dos enrijecedores inclinados no painel da alma, um de cada lado; apoiam-se no de baixo"),
                               (self.nervura, "sem nervura", "Espessura do triângulo entre a mesa da viga e a sobra da chapa; pede 40 mm de sobra"),
                               (self.enrijecedor_viga, "sem enrijecedor", "Espessura das chapas na alma da viga, onde a mísula acaba")):
            w.setSpecialValueText(vazio)
            w.setToolTip(dica)
        self.misula, self.misula_lado = lista(po.MISULAS), lista(po.LADOS_DA_MISULA)
        self.misula.setCurrentIndex(self.misula.findData(po.CORTADA))
        self.misula_perfil = QComboBox()
        self.misula_perfil.setMaxVisibleItems(18)
        self.misula_perfil.addItems([IGUAL_A_VIGA, *_nomes_dos_perfis("I")])
        self.misula_perfil.setToolTip("Perfil de onde a mísula é cortada: um T com a mesa dele e a altura que couber na alma")
        self.misula_h, self.misula_l = mm(30, 3000, 300, 0), mm(50, 10000, 900, 0)
        self.misula_h.setToolTip("Junto da chapa, da mesa da viga à face de fora da mísula")
        self.misula_l.setToolTip("Da chapa à ponta, na perpendicular a ela")
        self.misula_b, self.misula_tf, self.misula_tw = mm(30, 1000, 165, 0), mm(3, 60, 9.5), mm(3, 60, 8)

    def _listar_posicoes(self) -> None:
        """As posições da chapa e os fins da barra que o tipo aceita; os de agora ficam, quando servem."""
        t = self.tipo.currentData()
        cumeeira, novo = t == lt.CUMEEIRA, t in lt.DE_PORTICO and t != self._ultimo_portico
        dois = self._la is not None and not cumeeira        # com viga dos dois lados, a chapa fica em pé e o pilar não segue a mesa de uma delas
        self._trocar_itens(self.posicao_chapa, po.CHAPAS_DA_CUMEEIRA if cumeeira else {k: v for k, v in po.CHAPAS.items() if not dois or k == po.VERTICAL})
        if novo:                                            # o arranjo de partida de cada um: as águas do telhado descem a partir da cumeeira
            self._ultimo_portico = t
            for w, v in ((self.inclinacao, -10.0 if cumeeira else 10.0), (self.inclinacao_outra, -10.0)):
                w.blockSignals(True)
                w.setValue(v)
                w.blockSignals(False)
            self.posicao_chapa.blockSignals(True)
            self.posicao_chapa.setCurrentIndex(self.posicao_chapa.findData(po.DIAGONAL if cumeeira else po.VERTICAL))
            self.posicao_chapa.blockSignals(False)
        self._trocar_itens(self.fim_pilar, {k: v for k, v in po.FINS.items() if k == po.RETO or self.posicao_chapa.currentData() != po.HORIZONTAL and (
            k != po.INCLINADO or self.junta.currentData() == "parafusada" and not dois)})
        self._listar_misulas()

    def _listar_misulas(self) -> None:
        """Da barra de altura variável não se corta mísula: só a de chapas, ou nenhuma."""
        chega = self.pilar if self.posicao_chapa.currentData() == po.HORIZONTAL else self.viga
        self._trocar_itens(self.misula, {k: v for k, v in po.MISULAS.items() if k != po.CORTADA or not pf.medidas_do_variavel(chega.currentText())})

    @staticmethod
    def _trocar_itens(c: QComboBox, itens: dict[str, str]) -> None:
        if [c.itemData(i) for i in range(c.count())] == list(itens):
            return
        antes = c.currentData()
        c.blockSignals(True)
        c.clear()
        for chave, rotulo in itens.items():
            c.addItem(rotulo, chave)
        c.setCurrentIndex(max(c.findData(antes), 0))
        c.blockSignals(False)

    def _portico(self) -> po.Portico:
        """O joelho ou a cumeeira dos campos; a mísula só onde o arranjo a aceita. No canto da treliça, só a inclinação do banzo."""
        if self._e_canto():
            return po.Portico(angulo=self._angulo(self.inclinacao), misula=po.NENHUMA, tampa=0.0, sobra_pilar=0.0)
        joelho, chapa = self.tipo.currentData() == lt.JOELHO, self.posicao_chapa.currentData()
        perfil = self.misula_perfil.currentText()
        angulos = [self._angulo(w) for w in (self.inclinacao, self.inclinacao_outra)]
        if self.do_no is not None:                           # os campos têm uma casa só
            m = self.do_no(chapa)
            angulos = [m.angulo, m.angulo_outro]
        return po.Portico(
            angulo=angulos[0], angulo_outro=angulos[1], chapa=chapa,
            parafusada=self.junta.currentData() == "parafusada", misula=po.NENHUMA if joelho and chapa == po.DIAGONAL else self.misula.currentData(),
            misula_lado=po.EMBAIXO if chapa == po.HORIZONTAL else self.misula_lado.currentData(), misula_h=self.misula_h.value(), misula_l=self.misula_l.value(),
            misula_perfil=None if perfil == IGUAL_A_VIGA else secao(perfil), misula_b=self.misula_b.value(), misula_tf=self.misula_tf.value(), misula_tw=self.misula_tw.value(),
            enrijecedor_viga=self.enrijecedor_viga.value(), nervura=0.0 if self._solda_direta() else self.nervura.value(), fim=self.fim_pilar.currentData(), sobra_pilar=self.sobra_pilar.value(),
            tampa=self.tampa.value(), diagonal=self.diagonal.value() if joelho and chapa != po.DIAGONAL else 0.0)

    def _angulo(self, w: QDoubleSpinBox) -> float:
        """graus; enquanto ninguém mexe no campo, o que se abriu, e não o que ele mostra com uma casa."""
        lido, mostrado = self._lidas.get(w, (None, None))
        return lido if lido is not None and mostrado == w.value() else math.degrees(math.atan(w.value() / 100))

    def _e_portico(self) -> bool:
        return self.tipo.currentData() in lt.DE_PORTICO

    def _e_canto(self) -> bool:
        """AS.4s: o canto da treliça de banzo em perfil I (D-4063)."""
        return self.tipo.currentData() == lt.CANTO

    def _com_barras(self) -> bool:
        return self.tipo.currentData() in lt.COM_DIAGONAIS

    def _solda_direta(self) -> bool:
        """Joelho ou cumeeira sem parafusos."""
        return self._e_portico() and self.junta.currentData() == "soldada"

    def _escrever_portico(self, q: po.Portico) -> None:
        for w, v in ((self.misula_h, q.misula_h), (self.misula_l, q.misula_l), (self.misula_b, q.misula_b), (self.misula_tf, q.misula_tf), (self.misula_tw, q.misula_tw),
                     (self.tampa, q.tampa), (self.sobra_pilar, q.sobra_pilar), (self.diagonal, q.diagonal), (self.nervura, q.nervura), (self.enrijecedor_viga, q.enrijecedor_viga)):
            w.setValue(v)

    def _abrir_portico(self, p: lt.Parametros) -> None:
        """As escolhas do joelho ou da cumeeira guardados, sem sinal; as medidas vão em `_escrever_portico`."""
        q = p.portico
        escolhas = [(self.junta, "parafusada" if q.parafusada else "soldada"), (self.posicao_chapa, q.chapa), (self.fim_pilar, q.fim), (self.misula, q.misula), (self.misula_lado, q.misula_lado)]
        self._listar_posicoes()
        for w, dado in escolhas:
            w.blockSignals(True)
            w.setCurrentIndex(max(w.findData(dado), 0))
            w.blockSignals(False)
            if w is self.posicao_chapa:                     # os fins do pilar dependem dela e da junta
                self._listar_posicoes()
        self.misula_perfil.blockSignals(True)
        self.misula_perfil.setCurrentText(q.misula_perfil.nome if q.misula_perfil else IGUAL_A_VIGA)
        self.misula_perfil.blockSignals(False)
        for w, v in ((self.inclinacao, q.angulo), (self.inclinacao_outra, q.angulo_outro)):
            w.setValue(100 * math.tan(math.radians(v)))
            self._lidas[w] = v, w.value()

    @staticmethod
    def _bitola(d: float) -> str:
        pol = {44.5: '1 3/4"', 50.8: '2"', 12.7: '1/2"', 15.9: '5/8"', 19.05: '3/4"', 22.2: '7/8"', 25.4: '1"', 28.6: '1 1/8"', 31.8: '1 1/4"', 38.1: '1 1/2"'}
        return f"{pol[d]} ({un.formatar_numero(d, 1)} mm)" if d in pol else f"M{d:g}"

    def _montar_vista(self) -> QWidget:
        self.estado = FaixaEstado()
        self.vista = vl.VistaLigacao()
        self.vista.pecaClicada.connect(self.escolher)
        self.caso = QComboBox()
        self.caso.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.caso.setToolTip("Caso de esforços da deformada, das forças e das cores; a verificação geral mostra o pior de todos os casos")
        self.deformada = QComboBox()
        self.deformada.setToolTip("Ampliada: o maior deslocamento aparece com 1/12 do tamanho da ligação")
        for rotulo, chave in (("Sem deformada", NENHUMA), ("Deformada real", REAL), ("Deformada ampliada", AMPLIADA)):
            self.deformada.addItem(rotulo, chave)
        self.ver_malha, self.ver_forcas = QCheckBox("Malha"), QCheckBox("Forças nos parafusos")
        self.ver_forcas.setToolTip("Escreve a tração de cada parafuso ou chumbador ao lado dele")
        self.botoes_vista: dict[str, QPushButton] = {}
        grupo = QButtonGroup(self)
        cores = QHBoxLayout()
        cores.setSpacing(6)
        for rotulo, chave, dica in VISTAS:
            b = QPushButton(rotulo)
            b.setCheckable(True)
            b.setObjectName("botaoEsquema")
            b.setToolTip(dica)
            grupo.addButton(b)
            self.botoes_vista[chave] = b
            b.clicked.connect(lambda _=False, c=chave: self.ver(c))
            cores.addWidget(b)
        cores.addStretch(1)
        self.modo = QComboBox()
        self.modo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.modo.setToolTip("Modos de flambagem do caso, do menor fator para o maior")
        self.modo.hide()
        cores.addWidget(self.modo)
        cores.addWidget(self.caso)
        self.qual = USO
        self.botoes_vista[USO].setChecked(True)
        opcoes = QHBoxLayout()
        opcoes.setSpacing(12)
        for w in (self.deformada, self.ver_malha, self.ver_forcas):
            opcoes.addWidget(w)
        opcoes.addStretch(1)
        self.caso.currentIndexChanged.connect(lambda *_: self._listar_modos())
        for w in (self.caso, self.deformada, self.modo):
            w.currentIndexChanged.connect(lambda *_: self.redesenhar())
        for w in (self.ver_malha, self.ver_forcas):
            w.toggled.connect(lambda *_: self.redesenhar())
        self.animar_bt = QPushButton("▶ Animar")
        self.animar_bt.setObjectName("botaoEsquema")
        self.animar_bt.setCheckable(True)
        self.animar_bt.setToolTip("Mostra a ligação se deformando de zero até a carga que ela leva, com as cores da vista escolhida; na vista «Flambagem», o modo em movimento")
        self.carga = QSlider(Qt.Orientation.Horizontal)
        self.carga.setRange(0, 1000)
        self.carga.setValue(1000)
        self.carga.setToolTip("Arraste para ver a ligação com uma parcela da carga do caso")
        self.texto_carga = QLabel()
        self.texto_carga.setMinimumWidth(150)
        self.gravar_bt = QPushButton("Salvar animação…")
        self.gravar_bt.setObjectName("botaoEsquema")
        self.gravar_bt.setToolTip("Grava a animação num GIF, com a vista e a posição da câmera de agora")
        self.animar_bt.toggled.connect(self._animar)
        self.carga.valueChanged.connect(lambda *_: self.redesenhar())
        self.carga.sliderPressed.connect(lambda: self.animar_bt.setChecked(False))
        self.gravar_bt.clicked.connect(lambda *_: self.salvar_animacao())
        animacao = QHBoxLayout()
        animacao.setSpacing(12)
        for w in (self.animar_bt, self.carga, self.texto_carga, self.gravar_bt):
            animacao.addWidget(w, 1 if w is self.carga else 0)
        self._relogio = QTimer(self)
        self._relogio.setInterval(33)
        self._relogio.timeout.connect(self._quadro)
        self._inicio, self._onda = 0.0, 1.0
        self._pontas: tuple | None = None
        self.barra_resultados = QWidget()
        cb = QVBoxLayout(self.barra_resultados)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.setSpacing(6)
        cb.addLayout(cores)
        cb.addLayout(opcoes)
        cb.addLayout(animacao)
        pintar(self.barra_resultados, _estilo_dos_botoes)
        caixa = QWidget()
        cv = QVBoxLayout(caixa)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.addWidget(self.barra_resultados)
        cv.addWidget(self._barra_das_cargas())
        cv.addWidget(self.vista, 1)
        lado = QWidget()
        ld = QVBoxLayout(lado)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(self.erro)
        ld.addWidget(cartao(caixa), 1)
        return lado

    def _barra_das_cargas(self) -> QWidget:
        """Em cima do 3D, na modelagem e na verificação: ligar as cargas e a cor de cada tipo."""
        self.ver_cargas = QPushButton("Ocultar cargas")
        self.ver_cargas.setObjectName("botaoEsquema")
        self.ver_cargas.setCheckable(True)
        self.ver_cargas.setChecked(True)
        self.ver_cargas.setToolTip("Mostra no 3D os esforços do caso, no eixo de cada barra: normal, cortantes, fletores e torsor. "
                                   "Ficam na seção em que a barra foi cortada; o momento lá inclui o do cortante até a ligação, e o da tabela vai entre parênteses. "
                                   "A seta aponta para onde a barra leva a ligação. Clique na seta ou no valor para digitar outro")
        self.ver_cargas.toggled.connect(lambda sim: (self.ver_cargas.setText("Ocultar cargas" if sim else "Mostrar cargas"), self.redesenhar()))
        self.casos.currentCellChanged.connect(lambda i, _j, antes, _k: self.redesenhar() if i != antes and not self._preenchendo else None)
        self.texto_cargas = QLabel()
        self.texto_cargas.setTextFormat(Qt.TextFormat.RichText)
        w = QWidget()
        linha = QHBoxLayout(w)
        linha.setContentsMargins(0, 0, 0, 4)
        linha.setSpacing(12)
        self.ver_reacoes = QPushButton("Ocultar reações")
        self.ver_reacoes.setObjectName("botaoEsquema")
        self.ver_reacoes.setCheckable(True)
        self.ver_reacoes.setChecked(True)
        self.ver_reacoes.setToolTip("Depois de calcular, mostra o que o resto da barra presa aplica na ligação, no corte dela e nos eixos dela, com os sinais dos esforços "
                                    "(N positivo é tração). Na análise cada ponta presa é um engaste: no pilar, a parte que vai a cada ponta sai disso, e não do pórtico. "
                                    f"As menores que {_pct(cg.DESPREZIVEL)} da maior carga ou reação ficam de fora")
        self.ver_reacoes.toggled.connect(lambda sim: (self.ver_reacoes.setText("Ocultar reações" if sim else "Mostrar reações"), self.redesenhar()))
        linha.addWidget(self.ver_cargas)
        linha.addWidget(self.ver_reacoes)
        linha.addWidget(self.texto_cargas, 1)
        pintar(w, _estilo_dos_botoes)
        return w

    def _mostrar_cargas(self, c: lm.ResultadoCaso | None, e: lm.EtapaDaCarga | None, u: np.ndarray | None, escala: float, cabem: bool) -> None:
        """Na modelagem, as do caso da linha escolhida na tabela de esforços; na verificação, as do caso à vista, com a parcela da carga."""
        g, nos, quads, peca = self._malha
        parcela = 1.0 if e is None else e.fator
        caso = self.caso_a_vista()
        medida = float((nos.max(axis=0) - nos.min(axis=0)).max())
        if g.base is not None:                                                              # o bloco é maior que o pedaço de pilar
            medida = max(medida, (g.base.altura + g.base.argamassa) / 1000)
        com_reacao = e is not None and cabem and parcela > 0 and any(x.preso for x in g.extremos)
        self.ver_reacoes.setVisible(com_reacao)
        reacoes = [(x, lm.reacao(g, nos, quads, peca, x, e.reacoes)) for x in g.extremos if x.preso] if com_reacao and self.ver_reacoes.isChecked() else []
        lista = [x for x in cg.cargas(g, nos, caso, parcela, u, escala, medida, reacoes) if self.ver_cargas.isChecked() or x.tipo == cg.REACAO] if cabem else []
        partes = [t for t, sim in ((f"Cargas do caso {caso} na seção de corte", any(x.tipo != cg.REACAO for x in lista)), ("Reação nas barras presas, em marrom", bool(reacoes))) if sim]
        titulo = ". ".join(partes) + ("" if parcela > 0.9995 else f", {_pct(parcela)}")
        trelica = self.tipo.currentData() == lt.TRELICA
        self.vista.mostrar_cargas(lista, lambda x: (f"{x.esforco} {x.barra}" if trelica or self._e_canto() else x.esforco) + " = " + self._valor_da_carga(x), titulo)
        cores = " &nbsp; ".join(f'<span style="color:rgb({",".join(str(round(255 * v)) for v in cg.CORES[t])})">■</span> {t}'
                                for t in cg.TIPOS if any(x.tipo == t for x in lista))
        self.texto_cargas.setText(cores + (" &nbsp; Clique numa carga para mudar o valor" if any(x.tipo != cg.REACAO for x in lista) else ""))

    def caso_a_vista(self) -> str:
        """O nome do caso cujas cargas estão no 3D; pelo nome, porque a malha pode ser de antes da última mudança."""
        if self.resultado is not None and self.modos.currentIndex() == VERIFICACAO:
            return self.resultado.casos[max(self.caso.currentIndex(), 0)].caso
        i = max(self.casos.currentRow(), 0)
        return self._texto(self.casos, i, 0) or f"ELU {i + 1}"

    def _valor_da_carga(self, x: cg.Carga) -> str:
        grandeza, unidade = ("momento", self.u_m) if x.esforco[0] == "M" else ("forca", self.u_f)
        valor, dado = (un.formatar_numero(un.de_interna(v, grandeza, unidade), 2) for v in (x.valor, x.dado))
        return f"{valor} {unidade}" + ("" if valor == dado else f" ({dado} na ligação)")

    def _montar_painel(self, propriedades: QWidget) -> QWidget:
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreLigacao")
        self.arvore.setHeaderHidden(True)
        self.arvore.setFixedHeight(292)
        self.arvore.currentItemChanged.connect(lambda i, _a: self._item_escolhido(i))
        modelo = secao_formulario("Ligação", "⌗", (("Nome", self.nome), ("Modelo", self.tipo), ("", self.dois_lados), ("Lado nos campos", self.lado), ("", self.costas)))
        self.secao_ligacao = modelo
        pagina = QWidget()
        cp = QVBoxLayout(pagina)
        cp.setContentsMargins(0, 6, 0, 0)
        cp.setSpacing(8)
        cp.addWidget(modelo)
        cp.addWidget(self.arvore)
        cp.addWidget(self.livres.botoes)
        cp.addWidget(propriedades, 1)

        self.resumo = _tabela("tabelaResumoLigacao", ("Resumo", "Valor", "Limite", "Situação"))
        self.resumo.setFixedHeight(5 * 32 + 44)
        self.chapas = _tabela("tabelaChapasLigacao", ("Chapa", "t (mm)", "fyd (MPa)", "Tensão", "Deformação", "Rasgamento", "Caso", "Situação"))
        self.parafusos = _tabela("tabelaParafusosLigacao", ("Parafuso", "Tração", "Corte", "Ut", "Uv", "Ut+v", "Uc", "Caso", "Situação"))
        self.parafusos.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.parafusos.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)                       # caso de nome longo não encolhe o parafuso
        self.soldas = _tabela("tabelaSoldasLigacao", ("Cordão", "a (mm)", "Força", "Ângulo", "Uso", "Caso", "Situação"))
        self.chumbadores = _tabela("tabelaChumbadoresLigacao", ("Chumbador", "Tração", "Corte", "Ut", "Uv", "Caso", "Situação"))
        self.concreto = _tabela("tabelaConcretoLigacao", ("Peça", "Verificação", "Solicitante", "Resistente", "Uso", "Caso", "Situação"), larga=1)
        for j, dica in enumerate(("", "Força de tração", "Força cortante no plano mais carregado", "Aproveitamento na tração",
                                  "Aproveitamento no corte", "Tração e corte combinados", "Pressão de contato no furo")):
            self.parafusos.horizontalHeaderItem(j).setToolTip(dica)
        self.chapas.horizontalHeaderItem(5).setToolTip("Rasgamento em bloco na região dos furos. «Não solta»: nenhum bloco tem saída por borda livre")
        self.soldas.horizontalHeaderItem(2).setToolTip("No trecho de 50 mm mais carregado do cordão")
        self.soldas.horizontalHeaderItem(3).setToolTip("Entre a força e o eixo do cordão")
        self.abas = QTabWidget()
        self._tabelas = {vl.CHAPAS: self.chapas, vl.PARAFUSOS: self.parafusos, vl.SOLDAS: self.soldas, vl.CHUMBADORES: self.chumbadores,
                         vl.CONCRETO: self.concreto}
        for nome, t in self._tabelas.items():
            self.abas.addTab(t, nome)
            t.setToolTip("Clique numa linha para ver a peça no 3D e a conta dela embaixo")
            t.itemSelectionChanged.connect(lambda n=nome: self._linha_escolhida(n))
        self.rigidez = _tabela("tabelaRigidezLigacao", ("Barra, plano", "Momento", "Rotação\n(mrad)", "Sj", "Sj,ini", "Rotulada\naté", "Rígida\ndesde", "Classe", "Caso"))
        for j, dica in enumerate(("", "Momento na ligação", "Só da ligação, sem a das barras", "Rigidez secante no momento do caso", "Rigidez inicial, que dá a classe",
                                  "0,5·EI/L", "25·EI/L na viga; 30·EI/L na base do pilar")):
            self.rigidez.horizontalHeaderItem(j).setToolTip(dica)
        self.diagrama = DiagramaMomentoRotacao(self.u_m)
        self.rigidez.itemSelectionChanged.connect(self._diagrama_da_linha)
        pagina_rigidez = QWidget()
        lr = QVBoxLayout(pagina_rigidez)
        lr.setContentsMargins(0, 0, 0, 0)
        lr.addWidget(self.rigidez, 2)
        lr.addWidget(self.diagrama, 5)
        self.abas.addTab(pagina_rigidez, ABA_RIGIDEZ)
        self.pagina_rigidez = pagina_rigidez
        self.flambagem = _tabela("tabelaFlambagemLigacao", ("Peça que flamba", "Caso", "Modo", "Fator crítico", "Situação"))
        self.flambagem.setToolTip("Clique numa linha para ver a forma no 3D. Fator crítico: quantas vezes a carga do caso cabe antes de a chapa flambar")
        self.flambagem.itemSelectionChanged.connect(self._modo_da_linha)
        self.abas.addTab(self.flambagem, ABA_FLAMBAGEM)
        self.mudancas = _tabela("tabelaAjusteLigacao", ("Medida", "Antes", "Depois", "Por quê"), larga=3)
        self.mudancas.setToolTip("O que o «Ajustar até passar» mudou no detalhe")
        self.abas.addTab(self.mudancas, ABA_AJUSTE)
        self.abas.setTabVisible(self.abas.indexOf(self.mudancas), False)
        self.abas.currentChanged.connect(lambda *_: self._mostrar_notas())
        self.conta = _tabela("tabelaContaLigacao", ("Conta da linha escolhida", "Grandeza", "Valor", "Norma"))
        self.figura = FiguraDaLigacao(self.vista)
        self.nota = QLabel()
        self.nota.setObjectName("textoSecundario")
        self.nota.setWordWrap(True)
        self.nota.hide()
        verificacao = QWidget()
        lv = QVBoxLayout(verificacao)
        lv.setContentsMargins(0, 6, 0, 0)
        lv.setSpacing(8)
        lv.addWidget(self.resumo)
        lv.addWidget(self.nota)
        lv.addWidget(self.figura)
        lv.addWidget(self.abas, 5)
        lv.addWidget(self.conta, 4)
        self.pagina_verificacao = verificacao

        self.modos = QTabWidget()
        self.modos.setObjectName("modosLigacao")
        self.modos.addTab(pagina, "Modelagem")
        self.modos.addTab(verificacao, "Verificação")
        self.modos.setMinimumWidth(500)
        self.modos.currentChanged.connect(lambda *_: (self.animar_bt.setChecked(False), self.redesenhar()))
        return self.modos

    # --- árvore ------------------------------------------------------------------------------------------------------
    def _montar_arvore(self) -> None:
        """Barras, esforços e operações da ligação escolhida, como na sequência de fabricação."""
        t, atual = self.tipo.currentData(), self.item
        solda, q = self._solda_direta(), self._e_portico()
        das_mesas = self.chapas_de_mesa.itens(t, self._apoio(), self._dois())
        topo = None if solda and t == lt.JOELHO else "Chapa do canto" if solda else "Chapa de topo" if t == lt.JOELHO and self.posicao_chapa.currentData() != po.DIAGONAL else "Chapas de topo"
        com, cruza, volta = self._com_contravento(), t == lt.CRUZAMENTO, t == lt.CONTORNO
        so_o_aco = "Aço das chapas" if com and t in (lt.SOLDADA, lt.CONTORNO) else "Chapa do cruzamento" if cruza and self.contra.como.currentData() == cv.POR_CHAPA else None
        contra = self.contra.itens(t, self._pode_contraventar(), com)
        do_assento, com_assento = self.assento.itens(t, self._apoio()), t in (lt.ASSENTO, lt.SOBRE)
        ops = [(PORTICO, "Posição e pontas" if q else "Posição" if self._e_canto() else None), *(contra if cruza else []), *(x for x in do_assento if x[0] != ca.DA_VIGA), *self.emenda.itens(t),
               (CHAPA, self.assento.nome_da_chapa(t, self._apoio()) if com_assento else self.emenda.nome_da_chapa(t) if t in ce.TIPOS else topo if q else {lt.TOPO: "Chapa de topo", lt.EMENDA_TOPO: "Chapas de topo", lt.CHAPA_SIMPLES: "Chapa simples",
                        lt.EMENDA_TALAS: "Talas", lt.CANTONEIRAS: "Cantoneiras", lt.BASE: "Placa de base", lt.TRELICA: "Chapa de nó", lt.CHAPAS_DE_MESA: "Chapa simples", lt.CANTO: "Chapas"}.get(t, so_o_aco)),
               *[x for x in das_mesas if x[0] != cm.REFORCO], *self.reforcos.itens(t, self._apoio(), self._entra()), *self.na_viga.itens(t, self._apoio()),
               (MISULA, "Mísula" if q and not (t == lt.JOELHO and self.posicao_chapa.currentData() == po.DIAGONAL) else None),
               (RECORTE, "Desnível" if self.na_viga.frontal(t, self._apoio()) else "Recorte da viga" if self._apoio() == lt.VIGA else None),
               (PARAFUSOS, "Parafusos" if self._tem_parafusos() else None), (CHUMBADORES, "Chumbadores" if t == lt.BASE else None),
               (CORTANTE, "Cortante na base" if t == lt.BASE else None),
               (SOLDAS, "Eletrodo" if volta else "Soldas" if self._tem_soldas() else None),
               *(x for x in do_assento if x[0] == ca.DA_VIGA),
               (ENRIJECEDORES, ("Enrijecedores da viga de apoio" if self._apoio() == lt.NA_MESA_DA_VIGA else "Enrijecedores da viga" if self.posicao_chapa.currentData() == po.HORIZONTAL else "Enrijecedores do pilar") if t in COM_PILAR and not (q and self.posicao_chapa.currentData() == po.DIAGONAL) and t not in (*lt.SEM_VIGA, lt.CONTORNO, lt.EMENDA_PILAR) and self._apoio() not in (lt.VIGA, lt.NO_TOPO) and not (self._dois() and self._apoio() == lt.ALMA) else None),
               (BLOCO, "Bloco de concreto" if t == lt.BASE else None), *([] if cruza else contra), *[x for x in das_mesas if x[0] == cm.REFORCO], *((chave, rotulo) for chave, rotulo, _ in self.livres.itens())]
        vigas = [(VIGA, "Primeira viga" if volta else ce.NOMES[t][0] if t in ce.TIPOS else "Banzo" if self._e_canto() else "Viga" if t not in lt.SEM_VIGA else None), (cx.SEGUNDA, "Segunda viga" if volta else None)]
        if self._dois():
            vigas = [(OUTRA_VIGA if self._no_outro else VIGA, "Viga"), (VIGA if self._no_outro else OUTRA_VIGA, "Viga do outro lado")]
        do_lado = "" if not self._dois() else " do outro lado" if self._no_outro else " deste lado"
        ramos = (("Barras", [*vigas, (PILAR, "Pilar ou banzo" if t == lt.TRELICA else "Montante ou pilar" if t == lt.CANTO else "Viga de apoio" if self._em_viga() else ce.NOMES[t][1] if t in ce.TIPOS else "Pilar" if t in COM_PILAR else None),
                              (BARRAS, "Barras da treliça" if self._com_barras() else "Diagonais" if self._com_diagonais() else None)]), ("Esforços" + do_lado, [(ESFORCOS_ITEM, "Casos de cálculo")]),
                 ("Operações" + do_lado, ops), ("Análise", [(ANALISE, "Malha e limite")]))
        self.arvore.blockSignals(True)
        self.arvore.clear()
        self._itens: dict[str, QTreeWidgetItem] = {}
        for ramo, filhos in ramos:
            pai = QTreeWidgetItem([ramo])
            fonte = pai.font(0)
            fonte.setBold(True)
            pai.setFont(0, fonte)
            pai.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.arvore.addTopLevelItem(pai)
            for chave, rotulo in filhos:
                if rotulo:
                    self._itens[chave] = f = QTreeWidgetItem([rotulo])
                    f.setData(0, Qt.ItemDataRole.UserRole, chave)
                    pai.addChild(f)
            pai.setExpanded(True)
        self.arvore.blockSignals(False)
        self.escolher_item(atual if atual in self._itens else next(iter(self._itens)))

    def _detalhar_arvore(self) -> None:
        """O resumo de cada item ao lado do nome dele."""
        textos = {VIGA: self.viga.currentText(), OUTRA_VIGA: self._la.viga.secao.nome if self._la else "", PILAR: self.pilar.currentText(), ESFORCOS_ITEM: f"{self.casos.rowCount()}",
                  PARAFUSOS: f"{self.diametro.currentText()} {self.classe.currentText()}", CHAPA: self.aco_chapa.currentData() if self.tipo.currentData() == lt.CONTORNO else self.t_chapa.text(),
                  SOLDAS: self.eletrodo.currentText() if self.tipo.currentData() == lt.CONTORNO else f"perna {self.perna_alma.text()}", ENRIJECEDORES: self.enrijecedores.text(), ANALISE: self.elemento.text(),
                  PORTICO: f"{self.inclinacao.text()}", MISULA: "sem mísula" if self.misula.currentData() == po.NENHUMA else f"{self.misula_h.value():g} x {self.misula_l.text()}",
                  BARRAS: f"{self.barras.rowCount()}",
                  RECORTE: self.desnivel.text() if self.na_viga.frontal(self.tipo.currentData(), self._apoio()) else " + ".join(f"{w.text()} {onde}" for w, onde in ((self.recorte_cima, "em cima"), (self.recorte_baixo, "embaixo")) if w.value()) or "sem recorte",
                  CHUMBADORES: f"{self.d_chumbador.currentText()} {anc.CURTO[self.tipo_chumbador.currentData()]}", BLOCO: f"fck {self.fck.text()}",
                  CORTANTE: {bp.ATRITO: "atrito", bp.ARRUELAS: "chumbadores", bp.CHAVE: "placa de cisalhamento"}[self.cortante.currentData()], **self.chapas_de_mesa.resumos(), **self.reforcos.resumos(), **self.assento.resumos(), **self.na_viga.resumos(), **self.emenda.resumos(self.tipo.currentData()), **self.contra.resumos(self._com_contravento())}
        for chave, rotulo, resumo in self.livres.itens():
            textos[chave] = resumo
            self._itens[chave].setText(0, rotulo)
        for k, i in self._itens.items():
            i.setText(0, f"{i.text(0).split('  ·  ')[0]}  ·  {textos[k]}")

    def _item_escolhido(self, i) -> None:
        chave = i.data(0, Qt.ItemDataRole.UserRole) if i is not None else None
        if chave == OUTRA_VIGA:                               # a árvore não pode se refazer dentro do sinal dela
            QTimer.singleShot(0, lambda: self.trocar_lado(not self._no_outro) if self._dois() else None)
        elif chave:
            self.item = chave
            self.livres.mostrar(chave)
            for k, sec in self.secoes.items():
                sec.setVisible(k == chave.split(":")[0])

    def escolher_item(self, chave: str) -> None:
        self.arvore.setCurrentItem(self._itens[chave])
        self._item_escolhido(self._itens[chave])

    def acrescentar_livre(self, qual: str) -> None:
        """Um enrijecedor ou um corte onde ele cabe, escolhido na árvore para se acertarem as medidas."""
        try:
            chave = self.livres.novo(qual, self.dados())
        except lm.LigacaoInvalida as erro:
            self._avisar(f"⚠ {_frase(erro)}")
            return
        self._livres_mudaram(chave)

    def tirar_livre(self) -> None:
        self.livres.tirar(self.item)
        self._livres_mudaram("")

    def _livres_mudaram(self, chave: str) -> None:
        self.item = chave or VIGA
        self._montar_arvore()
        self._entrada_mudou()

    def _ligar(self, entrada: QWidget) -> None:
        dos_livres = {w for s in self.livres.secoes.values() for w in s.findChildren(QDoubleSpinBox)}                               # avisam por conta própria
        for w in entrada.findChildren(QDoubleSpinBox):
            if w in dos_livres or w in self.contra.da_ponta() or w in (self.assento.inclinacao, self.assento.inclinacao_outra, self.desnivel, self.rebaixo, self.sobe_viga, self.fim_do_pilar, self.inclinacao, self.inclinacao_outra, self.comprimento_viga, self.comprimento_pilar,
                                        self.abre_outro):   # as medidas sugeridas mudam com eles
                continue
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.aco_viga, self.aco_pilar, self.aco_chapa, self.diametro, self.d_no, self.classe, self.aperto, self.eletrodo, self.d_chumbador, self.aco_chumbador, self.cortante,
                  self.aco_barras):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.n_banzo.valueChanged.connect(self._entrada_mudou)
        self.dois_lados.toggled.connect(self._ligar_dois_lados)
        self.lado.currentIndexChanged.connect(lambda *_: self.trocar_lado(self.lado.currentData()))
        for w in (self.tipo, self.banzo):
            w.currentIndexChanged.connect(lambda *_: self._listar_apoios())
        for w in (self.tipo, self.banzo, self.apoio):
            w.currentIndexChanged.connect(lambda *_: self._listar_perfis())
        for w, outro in ((self.viga, self.pilar), (self.pilar, self.viga)):
            w.currentIndexChanged.connect(lambda *_, w=w, outro=outro: self._na_mesma_forma(w, outro))
        for w in (self.tipo, self.banzo, self.apoio, self.viga, self.pilar):
            w.currentIndexChanged.connect(lambda *_: self._listar_pontas())
            w.currentIndexChanged.connect(lambda *_: self.sugerir())
        for w in (self.posicao_chapa, self.junta):
            w.currentIndexChanged.connect(lambda *_: self._listar_posicoes())
        for w in (self.posicao_chapa, self.junta, self.fim_pilar, self.misula, self.misula_lado, self.misula_perfil):
            w.currentIndexChanged.connect(lambda *_: self.sugerir())
        for w in (self.ponta_viga, self.ponta_pilar, self.reta_viga, self.reta_pilar, self.outro_lado):
            w.currentIndexChanged.connect(lambda *_: self.sugerir())
        for w in (self.desnivel, self.rebaixo, self.sobe_viga, self.fim_do_pilar, self.inclinacao, self.inclinacao_outra, self.comprimento_viga, self.comprimento_pilar, self.abre_outro):
            w.valueChanged.connect(lambda *_: None if self._preenchendo else self.sugerir())
        self.banzo_acaba.toggled.connect(self._ligar_a_metade)
        self.mesa_de_baixo.toggled.connect(lambda *_: None if self._preenchendo else self.sugerir())
        self.dentro.toggled.connect(lambda *_: None if self._preenchendo else self.sugerir())
        for w in (self.recorte_cima, self.recorte_baixo, self.reforco):
            w.valueChanged.connect(lambda *_: None if self._preenchendo else self._mostrar_campos_do_tipo())
        for w in (self.solda_na_viga, self.solda_no_apoio):
            w.toggled.connect(self._mostrar_campos_do_tipo)
            w.toggled.connect(self._entrada_mudou)
        self.travada.toggled.connect(self._entrada_mudou)
        self.costas.toggled.connect(self._entrada_mudou)
        self.cortante.currentIndexChanged.connect(lambda *_: self._mostrar_chave())
        self.tipo_chumbador.currentIndexChanged.connect(lambda *_: self._trocar_chumbador())
        self.d_chumbador.currentIndexChanged.connect(lambda *_: self._parabolt_do_catalogo(True))
        self.fissurado.toggled.connect(lambda *_: self._parabolt_do_catalogo(False))
        self.aco_chumbador.currentIndexChanged.connect(lambda *_: self._trocar_aco_do_chumbador())
        self.fissurado.toggled.connect(lambda *_: self._mostrar_chumbador())
        for w in (self.fissurado, self.fendilhamento):
            w.toggled.connect(self._entrada_mudou)
        for w in (self.alturas, self.alturas_apoio, self.colunas, self.mesa_colunas, self.chumbador_x, self.chumbador_y):
            w.textChanged.connect(self._entrada_mudou)
        self.chapas_de_mesa.ligar(self._entrada_mudou, lambda: None if self._preenchendo else self.sugerir())
        self.reforcos.ligar(lambda: None if self._preenchendo else self.sugerir(), lambda: self.reforcos.mostrar_campos(self._apoio(), self._dois()))
        self.chave_cruz.toggled.connect(self._entrada_mudou)
        self.assento.ligar(lambda: None if self._preenchendo else self.sugerir())
        self.na_viga.ligar(self._entrada_mudou, lambda: None if self._preenchendo else self.sugerir())
        self.emenda.ligar(lambda: None if self._preenchendo else self.sugerir())
        self.contra.ligar(self._entrada_mudou, lambda: None if self._preenchendo else self.sugerir(), lambda: self.contra.na_ponta(self._entrada_mudou))
        self.casos.itemChanged.connect(self._casos_mudaram)
        self.editor_de_cargas = EditorDeCargas(self)
        self.barras.itemChanged.connect(self._barras_mudaram)

    # --- entrada -----------------------------------------------------------------------------------------------------
    def _banzo_parafusado(self) -> bool:
        return self.tipo.currentData() == lt.TRELICA and self.banzo.currentData() in ("L", "U")

    def _o_banzo_acaba(self) -> bool:
        return self._banzo_parafusado() and self.banzo_acaba.isChecked()

    def _linha_da_metade(self) -> int | None:
        """Na tabela, a outra metade do banzo que acaba no nó."""
        return self._a_marcada() if self._o_banzo_acaba() else None

    def _a_marcada(self) -> int | None:
        return next((i for i in range(self.barras.rowCount()) if self.barras.item(i, 0).data(A_METADE)), None)

    def _marcar_a_metade(self, i: int) -> None:
        self.barras.blockSignals(True)
        self.barras.item(i, 0).setData(A_METADE, True)
        self.barras.blockSignals(False)

    def metade_do_banzo(self) -> str:
        """O nome dela; vazio quando o banzo segue."""
        i = self._linha_da_metade()
        return "" if i is None else self._texto(self.barras, i, 0) or f"D{i + 1}"

    def _ligar_a_metade(self, sim: bool) -> None:
        if self._preenchendo:
            return
        if sim:
            usados = {self._texto(self.barras, i, 0) for i in range(self.barras.rowCount())}
            nome = next(n for n in (f"Banzo {k}" for k in range(2, 99)) if n not in usados)
            self._escrever_barra(nome, self.pilar.currentText(), ANGULO_DA_CUMEEIRA, "2", f"2 {self.banzo.currentData()}")
            self._marcar_a_metade(self.barras.rowCount() - 1)
        else:
            self._tirar_a_metade()
        self._barras_mudaram()
        self.casos.blockSignals(True)
        for i in range(self.casos.rowCount()):               # o cortante e o momento, que quase sempre são zero
            for k in range(self.casos.columnCount()):
                if self.casos.item(i, k) is None:
                    self.casos.setItem(i, k, QTableWidgetItem("0"))
        self.casos.blockSignals(False)

    def _tirar_a_metade(self) -> None:
        if (i := self._a_marcada()) is not None:
            self.barras.removeRow(i)
            self.casos.removeColumn(i + 1)

    def _acertar_a_metade(self) -> None:
        """A outra metade tem sempre o perfil do banzo. Com o banzo de uma peça só, ela sai da lista."""
        if self.banzo_acaba.isChecked() and self.tipo.currentData() == lt.TRELICA and not self._banzo_parafusado():
            self._tirar_a_metade()
            self.banzo_acaba.blockSignals(True)
            self.banzo_acaba.setChecked(False)
            self.banzo_acaba.blockSignals(False)
        if (i := self._linha_da_metade()) is None or self._texto(self.barras, i, 1) == self.pilar.currentText():
            return
        antes, self._preenchendo = self._preenchendo, True
        self.barras.cellWidget(i, 4).setCurrentText(f"2 {self.banzo.currentData()}")
        self.barras.cellWidget(i, 1).setCurrentText(self.pilar.currentText())
        self._preenchendo = antes

    def _banzo_t(self) -> bool:
        return self.tipo.currentData() == lt.TRELICA and self.banzo.currentData() == "T"

    def _apoio_em_tubo(self) -> str:
        """A forma do tubo que recebe a chapa de nó; vazio nos outros apoios."""
        return self.banzo.currentData() if self.tipo.currentData() == lt.TRELICA and self.banzo.currentData() in lt.TUBOS else ""

    def _faces_iguais(self) -> bool:
        """O tubo redondo ou quadrado: tanto faz a face em que a chapa chega."""
        s = pf.catalogo().get(self.pilar.currentText())
        return bool(self._apoio_em_tubo()) and s is not None and s.forma in lt.TUBOS and s.h == s.b

    def _pode_contraventar(self) -> bool:
        return self.tipo.currentData() in cv.COM_CONTRAVENTO and self._apoio() != lt.VIGA and not (self._dois() and self.mesmo_detalhe)

    def _com_contravento(self) -> bool:
        """Se a ligação dos campos tem uma chapa de nó com diagonais: a do canto ou a que contorna o pilar."""
        return self.tipo.currentData() == lt.CONTORNO or self._pode_contraventar() and self.contra.com.isChecked()

    def _algum_contravento(self) -> bool:
        """O mesmo, deste lado do pilar ou do outro."""
        return self._com_contravento() or self._dois() and self._la.contra is not None

    def _sem_carga_la(self) -> tuple[float, ...]:
        return (0.0,) * (6 + (len(self._la.diagonais) if self._la is not None else 0))

    def _com_diagonais(self) -> bool:
        """Se a tabela de barras vale: na treliça, no canto e no cruzamento."""
        return self.tipo.currentData() in (*lt.SO_BARRAS, lt.CANTO) or self._com_contravento()

    def _apoio(self) -> str:
        """Mesa do pilar, alma do pilar ou alma de outra viga; só conta nos tipos que podem escolher."""
        return self.apoio.currentData() if self.tipo.currentData() in lt.APOIOS_DO_TIPO and not (self._banzo_parafusado() or self._banzo_t() or self._faces_iguais()) else lt.MESA

    def _em_viga(self) -> bool:
        """Se o apoio é outra viga, na alma ou por cima dela."""
        return self._apoio() in (lt.VIGA, lt.NA_MESA_DA_VIGA)

    def _com_solda_no_assento(self) -> bool:
        return self.tipo.currentData() == lt.SOBRE and self._apoio() == lt.NO_TOPO or self.enrijecedores.value() > 0 or (
            self.assento.com_solda() if self.tipo.currentData() == lt.ASSENTO else self.assento.enrijecedor.value() > 0)

    def _listar_apoios(self) -> None:
        """Os apoios que o tipo aceita; o de agora fica, quando serve."""
        antes = self.apoio.currentData()
        self.apoio.blockSignals(True)
        self.apoio.clear()
        for chave in lt.APOIOS_DO_TIPO.get(self.tipo.currentData(), (lt.MESA,)):
            self.apoio.addItem((FACES_DO_TUBO if self._apoio_em_tubo() == "TR" else lt.APOIOS)[chave], chave)
        self.apoio.setCurrentIndex(max(self.apoio.findData(antes), 0))
        self.apoio.blockSignals(False)
        self._listar_posicoes()

    def _nota_do_u(self, travadas: list[bool]) -> str:
        """Da chapa de topo e da viga soldada. `travadas`: a viga dos campos e, se também é U, a outra."""
        como = [NOTA_U_TRAVADA if t else NOTA_U_LIVRE_DE_TOPO for t in travadas]
        if len(set(como)) > 1:
            deste, do_outro = como[::-1] if self._no_outro else como
            como = [f"{lado}: {nota[0].lower()}{nota[1:]}" for lado, nota in (("Viga deste lado", deste), ("Viga do outro lado", do_outro))]
        return " ".join([NOTAS_DE_TOPO["U"], *([NOTA_CHAPA_NA_ALMA_DO_U] if self.tipo.currentData() == lt.TOPO else []), *dict.fromkeys(como)])

    def _viga_em_u(self) -> bool:
        perfil = pf.catalogo().get(self.viga.currentText())     # o que saiu da biblioteca é recusado em `_barras`
        return self.tipo.currentData() in ut.TIPOS_DA_VIGA["U"] and perfil is not None and perfil.forma == "U"

    def _na_mesma_forma(self, perfil: QComboBox, outro: QComboBox) -> None:
        """Na emenda de pilar, os dois são perfis I ou os dois são tubos: o outro passa ao perfil que se acabou de escolher."""
        if self._preenchendo or self.tipo.currentData() != lt.EMENDA_PILAR or not perfil.currentText() or not outro.currentText():
            return
        if secao(perfil.currentText()).forma != secao(outro.currentText()).forma and outro.findText(perfil.currentText()) >= 0:
            outro.blockSignals(True)
            outro.setCurrentText(perfil.currentText())
            outro.blockSignals(False)

    def _listar_vigas(self) -> None:
        """A viga em perfil U e a em tubo só entram nos tipos que as aceitam, e a cantoneira, na emenda dela. O pilar de cima parte do perfil do de baixo; cada um volta ao
        que era."""
        t, antes = self.tipo.currentData(), self._lista_de_vigas
        formas = tuple(f for f, tipos in ut.TIPOS_DA_VIGA.items() if t in tipos)
        lista = {lt.EMENDA_L: "L", lt.EMENDA_PILAR: "pilar"}.get(t, "I")
        if (lista, formas) == (antes, self._formas_da_viga):
            return
        self._lista_de_vigas, self._formas_da_viga = lista, formas
        self._viga_de[antes] = self.viga.currentText()
        nomes = [n for f in ({"L": ("L",), "pilar": PILAR_EMENDADO}.get(lista) or (VIGA_I_OU_T, *formas)) for n in _nomes_dos_perfis(f)]
        do_pilar = self.pilar.currentText() if self._forma_do_apoio in ("I", PILAR_EMENDADO) else self._perfil_da_forma["I"]
        partida = {"L": CANTONEIRA_DE_PARTIDA, "pilar": do_pilar if do_pilar in nomes else BANZOS["I"][1]}.get(lista, VIGA_DE_PARTIDA)
        self.viga.blockSignals(True)
        self.viga.clear()
        self.viga.addItems(nomes)
        quer = self._viga_de.get(lista, partida)
        self.viga.setCurrentText(quer if self.viga.findText(quer) >= 0 else partida)
        self.viga.blockSignals(False)
        if self._la is not None and self._la.viga.secao.forma in set(ut.TIPOS_DA_VIGA) - set(formas):            # a do lado que não está nos campos
            self._la = replace(self._la, viga=replace(self._la.viga, secao=secao(VIGA_DE_PARTIDA)), travada=False)

    def _listar_perfis(self) -> None:
        """Os perfis do pilar ou da viga de apoio ou, no nó de treliça, os da seção escolhida para o banzo. Cada um guarda o perfil dele para quando voltar."""
        self._listar_vigas()
        forma = self.banzo.currentData() if self.tipo.currentData() == lt.TRELICA else "ILU" if self.tipo.currentData() == lt.BASE else PILAR_EMENDADO if self.tipo.currentData() == lt.EMENDA_PILAR else "I"
        chave = lt.VIGA if self._em_viga() else forma
        antiga, antes = self._forma_do_apoio, self.pilar.currentText()
        self._perfil_da_forma[antiga] = antes
        if self._forma_do_apoio == chave:
            return
        self._forma_do_apoio = chave
        self.pilar.blockSignals(True)
        self.pilar.clear()
        self.pilar.addItems(_nomes_dos_perfis(forma))
        nome = antes if {antiga, chave} <= {"I", "ILU", PILAR_EMENDADO} and self.pilar.findText(antes) >= 0 else self._perfil_da_forma.get(chave, self._perfil_da_forma["I"] if antiga == PILAR_EMENDADO else antes)
        if chave == PILAR_EMENDADO and secao(nome).forma != (de_cima := secao(self.viga.currentText()).forma):           # o de cima voltou ao que era na emenda: o de baixo também
            nome = self._perfil_da_forma.get(chave, "")
            nome = nome if nome and secao(nome).forma == de_cima else self.viga.currentText()
        self._por_perfil(self.pilar, nome)
        self.pilar.blockSignals(False)

    def _soldadas(self) -> dict[str, bool]:
        """As abas das cantoneiras que são soldadas, para `Parametros`."""
        cant = self.tipo.currentData() == lt.CANTONEIRAS
        return {"solda_na_viga": cant and self.solda_na_viga.isChecked(), "solda_no_apoio": cant and self.solda_no_apoio.isChecked()}

    def _tem_parafusos(self) -> bool:
        if (t := self.tipo.currentData()) in ce.TIPOS:
            return self.emenda.tem_parafusos(t)
        return t not in (lt.SOLDADA, lt.BASE, lt.CONTORNO) and not self._solda_direta() and (not self._com_tubos() or self._banzo_parafusado() or self._com_barra_parafusada() or self._e_canto()) and not all(self._soldadas().values())

    def _tem_soldas(self) -> bool:
        t = self.tipo.currentData()
        if t in (lt.ASSENTO, lt.SOBRE):
            return self._com_solda_no_assento()
        return self._com_contravento() or any(self._soldadas().values()) if t == lt.CANTONEIRAS else self.emenda.tem_soldas(t) if t in ce.TIPOS else t not in (lt.EMENDA_TALAS, lt.CRUZAMENTO) and (self._com_tubos() or not (self._banzo_parafusado() or self._banzo_t()))

    @staticmethod
    def _por_perfil(c: QComboBox, nome: str) -> None:
        """O de altura variável não está na lista do catálogo: entra nela quando se usa."""
        if nome and c.findText(nome) < 0:
            c.addItem(nome)
        c.setCurrentText(nome)

    def escolher_variavel(self, perfil: QComboBox) -> None:
        """AS.4e: abre as medidas do I de altura variável e o põe no campo `perfil`."""
        from estructo_ui.janelas.perfil_variavel import JanelaPerfilVariavel
        janela = JanelaPerfilVariavel(perfil.currentText(), self, NOTA_DA_JANELA if self._e_portico() or self.tipo.currentData() == lt.BASE else NOTA_DA_MESA_RETA)
        if janela.exec() and janela.nome():
            self._por_perfil(perfil, janela.nome())

    def _listar_pontas(self) -> None:
        """As duas alturas do perfil variável. A de partida é a maior no joelho e na cumeeira e a menor na base, como no galpão de pilar com pé estreito."""
        base = self.tipo.currentData() == lt.BASE
        for perfil, w in ((self.viga, self.ponta_viga), (self.pilar, self.ponta_pilar)):
            chave = (perfil.currentText(), base)
            if w.property("chave") == chave:
                continue
            w.setProperty("chave", chave)
            h = pf.medidas_do_variavel(chave[0])[:2]
            w.blockSignals(True)
            w.clear()
            for k, v in enumerate(h):
                w.addItem(f"{un.formatar_numero(v, 1 if v % 1 else 0)} mm", k)
            w.setCurrentIndex(h.index((min if base else max)(h)) if h else -1)
            w.blockSignals(False)
        self._listar_misulas()

    def _inclinavel(self) -> bool:
        """A viga dos campos pode chegar inclinada: perfil I de altura constante, com os tipos e apoios de `vi.ONDE`."""
        return self._apoio() in vi.ONDE.get(self.tipo.currentData(), ()) and self._modelo_na_viga() is None and secao(self.viga.currentText()).forma == "I" and not pf.medidas_do_variavel(self.viga.currentText())

    def _reforcavel(self, t: str) -> bool:
        """A chapa na alma é da ponta recortada com chapa de topo."""
        return t == lt.TOPO and self._apoio() == lt.VIGA and self._modelo_na_viga() is None and (self.recorte_cima.value() > 0 or self.recorte_baixo.value() > 0)

    def _mostrar_campos_do_tipo(self, *_args) -> None:
        self._devolver_rotulos()
        t, duplo, tubos = self.tipo.currentData(), self._banzo_parafusado(), self._com_tubos()
        cant, base, trelica, apoio = t == lt.CANTONEIRAS, t == lt.BASE, t == lt.TRELICA, self._apoio()
        no_canto = self._e_canto()
        com_barras = trelica or no_canto
        com, cruza, volta = self._com_contravento(), t == lt.CRUZAMENTO, t == lt.CONTORNO
        algum = self._algum_contravento()
        no_meio = cruza and self.contra.como.currentData() == cv.POR_CHAPA
        q, solda, chapa = self._e_portico(), self._solda_direta(), self.posicao_chapa.currentData()
        canto, m = t == lt.JOELHO and chapa == po.DIAGONAL, self.misula.currentData()
        reta = self.fim_pilar.currentData() == po.RETO
        de_mesa = t == lt.CHAPAS_DE_MESA
        var, na_mesa = self.ponta_viga.count() > 0, t in lt.APOIOS_DO_TIPO and apoio == lt.MESA
        topo, alma, talas = t in (lt.TOPO, lt.EMENDA_TOPO) or q or no_canto, t in (lt.CHAPA_SIMPLES, lt.EMENDA_TALAS) or cant or de_mesa, t == lt.EMENDA_TALAS
        assento, sobre = t == lt.ASSENTO, t == lt.SOBRE
        no_pilar = assento and self.assento.parafusos_no_pilar()
        com_chapa = not (assento or sobre) or self.assento.espessura_vale(t, apoio)
        emenda, do_pilar, de_topo = t in ce.TIPOS, self.emenda.com_talas(t), self.emenda.com_chapas(t)
        com_chapa = com_chapa and (not emenda or self.emenda.tem_chapa(t))
        nas_mesas = talas or do_pilar or t == lt.EMENDA_L or no_pilar or self.assento.com_chapas(t, apoio) or de_mesa and self.chapas_de_mesa.parafusos_na_mesa()
        na_viga, no_apoio = self._soldadas().values()
        form = self.secao_ligacao.layout_conteudo.itemAt(0).layout()
        form.setRowVisible(self.dois_lados, t in lt.COM_OUTRA and not (de_mesa and self.chapas_de_mesa.com_tampa.isChecked() and not self._dois()))
        form.setRowVisible(self.lado, self._dois())
        duas_u = self._dois() and self._viga_em_u() and (self.mesmo_detalhe or self._la.viga.secao.forma == "U")
        form.setRowVisible(self.costas, duas_u)
        if not duas_u and self.costas.isEnabled():              # na do projeto quem diz é o modelo
            self._marcar_costas(False)
        self.secoes[VIGA].rotulo.setText("Primeira viga" if volta else "Viga do outro lado" if self._no_outro else ce.NOMES[t][0] if emenda else "Banzo" if no_canto else "Viga")
        visiveis = {
            PORTICO: {self.posicao_chapa: q, self.junta: q, self.inclinacao_outra: t == lt.CUMEEIRA, self.fim_pilar: t == lt.JOELHO and not canto and chapa != po.HORIZONTAL, self.sobra_pilar: t == lt.JOELHO and not canto and reta,
                      self.tampa: t == lt.JOELHO and not canto and self.fim_pilar.currentData() != po.CONTINUA},
            MISULA: {self.misula_lado: m != po.NENHUMA and chapa != po.HORIZONTAL, self.misula_perfil: m == po.CORTADA, self.misula_h: m != po.NENHUMA, self.misula_l: m != po.NENHUMA,
                     self.misula_b: m == po.SOLDADA, self.misula_tf: m == po.SOLDADA, self.misula_tw: m == po.SOLDADA, self.enrijecedor_viga: m != po.NENHUMA},
            ENRIJECEDORES: {self.diagonal: t == lt.JOELHO},
            RECORTE: {**dict.fromkeys((self.recorte_cima, self.recorte_baixo, self.recorte_comprimento, self.recorte_raio), not self.na_viga.frontal(t, apoio)), self.reforco: self._reforcavel(t), self.reforco_comprimento: self._reforcavel(t) and self.reforco.value() > 0},
            VIGA: {self.assento.inclinacao: self.assento.inclina(t, apoio), self.sobe_viga: self._inclinavel(), self.rebaixo: self._no_outro and apoio != lt.VIGA and not self.mesmo_detalhe, self.travada: self._viga_em_u(), self.variavel_viga: t not in lt.SEM_ALTURA_VARIAVEL, self.ponta_viga: var, self.comprimento_viga: var,
                   self.reta_viga: var and not q, self.outro_lado: var and t in lt.EMENDAS, self.abre_outro: var and t in lt.EMENDAS and self.outro_lado.currentData() == OUTRA_ABERTURA},
            CHAPA: {self.t_chapa: com_chapa and not (do_pilar and not self.emenda.alma.isChecked()) and not (com and t in (lt.SOLDADA, lt.CONTORNO)), self.sobra_sup: topo, self.sobra_inf: topo, self.sobra_lat: topo, self.altura_chapa: alma or no_canto or (trelica and not duplo) or do_pilar and self.emenda.alma.isChecked(), self.no_x: trelica, self.passo_chapa: trelica,
                    self.largura_chapa: cant or de_mesa or t == lt.CHAPA_SIMPLES, self.folga: alma and not (de_mesa and self.chapas_de_mesa.como.currentData() == ms.DIRETAS) or com_barras or no_meio or assento or emenda and self.emenda.folga(t), self.cobre: tubos, self.t_tala: talas or no_canto or do_pilar and self.emenda.mesas.currentData() != ce.em.DENTRO,
                    self.placa_x: base or sobre and com_chapa or de_topo, self.placa_y: base or sobre and com_chapa or de_topo, self.nervura: q and not solda,
                    self.chapa_z: cant or de_mesa or t == lt.CHAPA_SIMPLES, self.dentro: t == lt.CHAPA_SIMPLES and apoio == lt.ALMA,
                    self.solda_na_viga: cant, self.solda_no_apoio: cant},
            PARAFUSOS: {self.alturas: not (trelica or cruza or assento or sobre or do_pilar and not self.emenda.alma.isChecked()), self.alturas_apoio: cant and not no_apoio, self.entre_furos: trelica or no_canto and not tubos or no_meio, self.ponta: trelica or no_canto and not tubos or no_meio, self.d_no: no_canto and not tubos, self.gabarito: topo or cant and not no_apoio or assento or sobre or de_topo, self.colunas: alma and not na_viga or assento or sobre or t == lt.EMENDA_L or do_pilar and self.emenda.alma.isChecked(), self.mesa_colunas: nas_mesas, self.gabarito_mesa: nas_mesas,
                        self.n_banzo: duplo, self.gabarito_banzo: duplo},
            PILAR: {self.variavel_pilar: t not in lt.SEM_ALTURA_VARIAVEL and not na_mesa, self.ponta_pilar: self.ponta_pilar.count() > 0, self.comprimento_pilar: self.ponta_pilar.count() > 0, self.reta_pilar: base and self.ponta_pilar.count() > 0, self.banzo: trelica, self.apoio: self.apoio.count() > 1 and not duplo and not self._banzo_t() and not self._faces_iguais(),
                    self.uso_do_apoio: bool(self._apoio_em_tubo()), self.banzo_acaba: duplo, self.mesa_de_baixo: self._pode_ser_a_de_baixo(), self.fim_do_pilar: self._pode_acabar()},
            SOLDAS: {self.perna_mesa: q or no_canto or de_mesa or t in (lt.TOPO, lt.SOLDADA, lt.EMENDA_TOPO, lt.BASE) or assento and not no_pilar or sobre and apoio == lt.NO_TOPO or de_topo, self.perna_alma: not volta and (not cant or na_viga or no_apoio)}}
        da_emenda = self.emenda.campos(t) if emenda else None
        if da_emenda is not None:
            for nome in (CHAPA, PARAFUSOS, SOLDAS):
                visiveis[nome] = {w: any(w is getattr(self, k) for k in da_emenda) for w in visiveis[nome]}
        for nome, campos in visiveis.items():
            form = self.secoes[nome].layout_conteudo.itemAt(0).layout()
            for w, sim in campos.items():
                form.setRowVisible(w, sim)
                rotulo = {self.largura_chapa: ("Largura", "Aba"), self.gabarito: ("Entre colunas", "Entre colunas na viga de apoio" if apoio == lt.VIGA else "Entre colunas no pilar"),
                          self.colunas: ("Colunas (mm)", "Colunas na viga (mm)")}.get(w)
                if rotulo:
                    form.labelForField(w).setText(rotulo[cant])
        self._rotular_o_assento(assento, sobre, base)
        self.secoes[CHAPA].rotulo.setText("Chapas" if no_canto else "Chapa")
        self.secoes[PORTICO].rotulo.setText("Posição" if no_canto else "Posição e pontas")
        self.secoes[PORTICO].layout_conteudo.itemAt(0).layout().labelForField(self.inclinacao).setText("Inclinação do banzo" if no_canto else "Inclinação da viga")
        self._rotular_a_emenda(t)
        self.secoes[CHAPA].layout_conteudo.itemAt(0).layout().labelForField(self.altura_chapa).setText("Comprimento soldado" if com_barras else "Altura")
        self.secoes[PILAR].layout_conteudo.itemAt(0).layout().labelForField(self.fim_do_pilar).setText("Topo acima da chapa de nó" if trelica else "Topo do pilar acima da viga")
        titulo = "Banzo" if duplo or self._banzo_t() else "Pilar ou banzo" if trelica else "Montante ou pilar" if no_canto else "Viga de apoio" if self._em_viga() else ce.NOMES[t][1] or "Pilar" if emenda else "Pilar"
        self.secoes[PILAR].rotulo.setText(titulo)
        self.secoes[PILAR].botao.setAccessibleName(titulo)
        u = self.banzo.currentData() == "U"
        self.secoes[PARAFUSOS].layout_conteudo.itemAt(0).layout().labelForField(self.gabarito_banzo).setText("Entre filas no banzo" if u else "Da quina aos furos no banzo")
        self.gabarito_banzo.setSpecialValueText("uma fila no meio" if u else "")
        self.gabarito_banzo.setToolTip("Distância entre as duas filas na alma do U; zero deixa uma só, no meio" if u else "Da quina da cantoneira do banzo à linha dos furos")
        for w, texto in ((self.fim_pilar, "Ponta do pilar"), (self.sobra_pilar, "Sobra acima da chapa" if chapa != po.HORIZONTAL else "Sobra da viga além da chapa")):
            self.secoes[PORTICO].layout_conteudo.itemAt(0).layout().labelForField(w).setText(texto)
        self.secoes[ENRIJECEDORES].rotulo.setText("Enrijecedores da viga" if t == lt.JOELHO and chapa == po.HORIZONTAL else "Enrijecedores da viga de apoio" if apoio == lt.NA_MESA_DA_VIGA else "Enrijecedores do pilar")
        form = self.secoes[SOLDAS].layout_conteudo.itemAt(0).layout()
        form.labelForField(self.perna_mesa).setText("Perna no pilar, nas mesas" if de_mesa else "Perna do assento no pilar" if assento else "Perna nas mesas")
        self.secoes[RECORTE].rotulo.setText("Desnível" if self.na_viga.frontal(t, apoio) else "Recorte da viga")
        form.labelForField(self.perna_alma).setText("Perna nas nervuras e enrijecedores" if assento else "Perna nas almas e chapas")
        self.mesa_colunas.setToolTip("Da face de baixo da viga a cada fila, para baixo, separadas por ponto e vírgula" if assento else f"Distância de cada fila à {'face do pilar' if de_mesa else 'ponta da viga'}, separadas por ponto e vírgula" + ("" if de_mesa else "; repetem-se do outro lado"))
        if self.assento.com_chapas(t, apoio):
            self.mesa_colunas.setToolTip("Do meio da viga, no eixo do pilar, a cada fila que une as duas chapas de topo, para cima; separadas por ponto e vírgula")
        if emenda:
            self.mesa_colunas.setToolTip("Da ponta da cantoneira a cada furo, separadas por ponto e vírgula; repetem-se do outro lado" if t == lt.EMENDA_L else
                                         "Da ponta do pilar a cada fila, separadas por ponto e vírgula; repetem-se no outro pilar")
        self.chapas_de_mesa.mostrar_campos()
        self.reforcos.mostrar_campos(apoio, self._dois())
        self.assento.mostrar_campos(apoio)
        self.na_viga.mostrar_campos(self._dois())
        self.emenda.mostrar_campos(t)
        self._por_rotulos(da_emenda or {})
        self.contra.mostrar_campos(t)
        nome = "Diagonal" if volta else "Diagonais" if com or cruza else "Barras da treliça"
        self.secoes[BARRAS].rotulo.setText(nome)
        self.secoes[BARRAS].botao.setAccessibleName(nome)
        self.nota_barras.setText(cx.NOTA_DAS_BARRAS.get(self._das_barras, NOTA_DAS_BARRAS) + ("" if self._das_barras == cv.POR_PARAFUSO else DUAS_OU_UMA) + (DO_TUBO if self._das_barras == lt.TRELICA else ""))
        for b, sim in ((self.mais_barra, self.barras.rowCount() < cx.MAXIMO.get(self._das_barras, 99)), (self.menos_barra, self.barras.rowCount() > 1)):
            b.setVisible(not (cruza or volta))
            b.setEnabled(sim)
        self._mostrar_chave()
        self._colunas_dos_casos()
        self._explicar_esforcos()
        self.botoes_vista[PRESSAO].setVisible(base)
        self.secoes[ANALISE].layout_conteudo.itemAt(0).layout().setRowVisible(self.vao, not (trelica or cruza or volta or sobre or emenda and not self.emenda.mede_rigidez(t)))
        self.abas.setTabVisible(self.abas.indexOf(self.pagina_rigidez), not (trelica or cruza or volta or sobre or emenda and not self.emenda.mede_rigidez(t)))
        self.ver_forcas.setText("Forças nos chumbadores" if base else "Forças nos parafusos")
        self.ver_forcas.setVisible((not tubos or no_canto or duplo or self._com_barra_parafusada()) and (not emenda or self.emenda.tem_parafusos(t)))
        for g, sim in ((vl.PARAFUSOS, algum or self._tem_parafusos()), (vl.SOLDAS, algum or self._tem_soldas()), (vl.CHUMBADORES, base), (vl.CONCRETO, base)):
            self.abas.setTabVisible(self.abas.indexOf(self._tabelas[g]), sim)
        if self.qual == PRESSAO and not base:
            self.ver(USO)
        self._montar_arvore()

    def _rotular_o_assento(self, assento: bool, sobre: bool, base: bool) -> None:
        """Os campos que o assento e a viga por cima do apoio dividem com os outros tipos."""
        parafusos, chapa = (self.secoes[k].layout_conteudo.itemAt(0).layout() for k in (PARAFUSOS, CHAPA))
        self.secoes[CHAPA].rotulo.setText(self.assento.nome_da_chapa(self.tipo.currentData(), self._apoio()) if assento or sobre else "Chapa")
        chapa.labelForField(self.placa_x).setText("Ao longo da viga" if sobre else "Na direção da alma")
        chapa.labelForField(self.placa_y).setText("Através da viga" if sobre else "Na direção das mesas")
        chapas = self.assento.com_chapas(self.tipo.currentData(), self._apoio())
        parafusos.labelForField(self.mesa_colunas).setText("Filas no pilar (mm)" if assento else "Alturas entre as chapas (mm)" if chapas else "Filas nas mesas (mm)")
        parafusos.labelForField(self.gabarito_mesa).setText("Entre colunas no pilar" if assento else "Entre colunas nas chapas" if chapas else "Entre colunas nas mesas")
        self.colunas.setToolTip("Da face do pilar a cada fila, separadas por ponto e vírgula" if assento else "Do eixo do apoio a cada fila, com sinal, separadas por ponto e vírgula" if sobre else "")
        if assento or sobre:
            parafusos.labelForField(self.colunas).setText("Filas na viga (mm)")
            parafusos.labelForField(self.gabarito).setText("Entre colunas na viga")

    def _rotular_a_emenda(self, t: str) -> None:
        """MET.14l: os campos que as emendas dividem com os outros tipos. Só mexe no que é delas: os outros já estão com o nome deles."""
        parafusos, chapa = (self.secoes[k].layout_conteudo.itemAt(0).layout() for k in (PARAFUSOS, CHAPA))
        na_alma, l = self.emenda.com_talas(t), t == lt.EMENDA_L
        chapa.labelForField(self.t_chapa).setText("Espessura da tala da alma" if na_alma else "Espessura")
        parafusos.labelForField(self.alturas).setText("Da quina aos furos (mm)" if l else "Furos ao longo da alma (mm)" if na_alma else "Alturas das filas (mm)")
        self.alturas.setToolTip("Na aba da altura" if l else "Do eixo do pilar a cada furo, com sinal, separadas por ponto e vírgula" if na_alma else self._dica_das_alturas)
        if t not in ce.TIPOS:
            return
        self.secoes[CHAPA].rotulo.setText(self.emenda.nome_da_chapa(t) or "Chapa")
        parafusos.labelForField(self.colunas).setText("Furos na aba da altura (mm)" if l else "Filas na alma (mm)")
        parafusos.labelForField(self.mesa_colunas).setText("Furos na aba da largura (mm)" if l else "Filas nas mesas (mm)")
        parafusos.labelForField(self.gabarito_mesa).setText("Da quina aos furos na largura" if l else "Entre colunas nas mesas")
        parafusos.labelForField(self.gabarito).setText("Entre colunas")
        self.colunas.setToolTip("Da ponta da cantoneira a cada furo, separadas por ponto e vírgula; repetem-se do outro lado" if l else "Da ponta do pilar a cada fila, separadas por ponto e vírgula; repetem-se no outro pilar")

    def _por_rotulos(self, campos: dict[str, tuple[str, str]]) -> None:
        """Os nomes que os campos têm só nesta emenda; `_devolver_rotulos` desfaz."""
        for nome, (texto, dica) in campos.items():
            w = getattr(self, nome)
            rotulo = next(l for k in (CHAPA, PARAFUSOS, SOLDAS) if (l := self.secoes[k].layout_conteudo.itemAt(0).layout().labelForField(w)) is not None)
            self._rotulos_trocados.append((rotulo, rotulo.text(), w, w.toolTip()))
            rotulo.setText(texto)
            if dica:
                w.setToolTip(dica)

    def _devolver_rotulos(self) -> None:
        while self._rotulos_trocados:
            rotulo, texto, w, dica = self._rotulos_trocados.pop()
            rotulo.setText(texto)
            w.setToolTip(dica)

    def _listar_meios(self, classe: str = "", eletrodo: str = "") -> None:
        """Os parafusos e eletrodos que existem agora. O escolhido que saiu da biblioteca fica na lista, para `dados` dizer qual é."""
        fw = lambda v: f" ({un.formatar_numero(v, 1 if v % 1 else 0)} MPa)"  # noqa: E731
        for w, nomes, atual in ((self.classe, {c.nome: c.nome for c in lig.classes()}, classe or self.classe.currentData()),
                                (self.eletrodo, {n: n + fw(v) for n, v in lig.eletrodos().items()}, eletrodo or self.eletrodo.currentData())):
            if atual:
                nomes.setdefault(atual, atual)
            w.blockSignals(True)
            w.clear()
            for nome, rotulo in nomes.items():
                w.addItem(rotulo, nome)
            w.setCurrentIndex(max(w.findData(atual), 0))
            w.blockSignals(False)
        if hasattr(self, "contra"):
            self.contra.listar_classes(self.classe)

    def changeEvent(self, evento) -> None:  # noqa: N802
        """Ao voltar para a janela, entra o que se criou na Central."""
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and hasattr(self, "arvore"):
            self._listar_meios()
            aco, d = self.aco_chumbador.currentData(), self.d_chumbador.currentData()
            tipo = self.tipo_chumbador.currentData()
            if aco is not None and tipo != anc.NBR8800 and [a.nome for a in anc.acos_do(tipo)] != [
                    self.aco_chumbador.itemText(k) for k in range(self.aco_chumbador.count())] and any(a.nome == aco.nome for a in anc.acos_do(tipo)):
                self._listar_chumbadores(tipo, aco.nome)
                self.d_chumbador.blockSignals(True)
                self.d_chumbador.setCurrentIndex(max(self.d_chumbador.findData(d), 0))
                self.d_chumbador.blockSignals(False)

    def _listar_chumbadores(self, tipo: str, aco: str = "") -> None:
        """Os diâmetros e os aços do tipo, com `aco` escolhido; no parabolt, os produtos e os diâmetros da tabela de cada um."""
        acos = anc.acos_do(tipo) if tipo != anc.NBR8800 else (bp.A36,)
        escolhido = next((a for a in acos if a.nome == aco), acos[0])
        for w, itens in ((self.d_chumbador, [(self._bitola(d), d) for d in (bp.TABELA_18 if tipo == anc.NBR8800 else anc.diametros(tipo, escolhido.nome))]),
                         (self.aco_chumbador, [(a.nome, a) for a in acos])):
            w.blockSignals(True)
            w.clear()
            for rotulo, v in itens:
                w.addItem(rotulo, v)
            if w is self.aco_chumbador:
                w.setCurrentIndex(acos.index(escolhido))
            w.blockSignals(False)

    def _trocar_aco_do_chumbador(self) -> None:
        """O do escritório traz o que se sabe do produto: a aderência da resina, a instalação e, no parabolt, a tabela."""
        aco, tipo, d = self.aco_chumbador.currentData(), self.tipo_chumbador.currentData(), self.d_chumbador.currentData()
        if self._preenchendo or aco is None or tipo == anc.NBR8800:
            return
        self._preenchendo = True
        if tipo == anc.PARABOLT:
            self._listar_chumbadores(tipo, aco.nome)
            self.d_chumbador.setCurrentIndex(min(range(self.d_chumbador.count()), key=lambda k: abs(self.d_chumbador.itemData(k) - d)))
            self._parabolt_do_catalogo(True)
        self._dados_do_produto(aco)
        self._preenchendo = False
        self._mostrar_chumbador()
        self._entrada_mudou()

    def _dados_do_produto(self, aco) -> None:
        """A aderência e a instalação do produto. Os números do produto que sai não ficam no que entra: voltam os de partida."""
        novo, saiu = anc.proprio(aco.nome), self._produto
        self._produto = novo
        for campos, dele, do_que_saiu, partida in (
                ((self.tau_ucr, self.tau_cr), novo and novo.tau, saiu and saiu.tau, anc.Ancoragem.tau),
                ((self.gama_inst,), novo and novo.gama_inst and (novo.gama_inst,), saiu and saiu.gama_inst and (saiu.gama_inst,), (1.2,))):
            if dele or do_que_saiu and tuple(w.value() for w in campos) == tuple(do_que_saiu):
                for w, v in zip(campos, dele or partida, strict=True):
                    w.setValue(v)

    def _escrever_chumbador(self, p: lt.Parametros) -> None:
        """Tipo, bitola, aço, embutimento e caminho do cortante de `p` nos campos."""
        a, tipo = p.ancoragem, self.tipo_chumbador.currentData()
        self._listar_chumbadores(tipo, a.aco.nome if a else "")
        self.d_chumbador.setCurrentIndex(self.d_chumbador.findData(p.furos.d))
        self.embutimento.setValue(p.embutimento)
        if not self.do_modelo:
            self.bloco_h.setValue(p.bloco_h)
        self.cortante.setItemText(self.cortante.findData(bp.ARRUELAS), "Chumbadores, sem folga no furo" if tipo in (anc.PARABOLT, anc.QUIMICO) else
                                  bp.CORTANTE[bp.ARRUELAS])
        if a:
            self.gama_inst.setValue(a.gama_inst)
        self._parabolt_do_catalogo(True)
        self._mostrar_chumbador()

    def _trocar_chumbador(self) -> None:
        if self._preenchendo:
            return
        p = lt.sugerir(lt.BASE, *self._barras())
        lt.ancorar(p, self.tipo_chumbador.currentData())
        self._preenchendo = True
        self._escrever_chumbador(p)
        self._dados_do_produto(self.aco_chumbador.currentData())
        self._preenchendo = False
        self._entrada_mudou()

    def _parabolt_do_catalogo(self, embutimento: bool) -> None:
        q = anc.parabolts(self.aco_chumbador.currentData().nome).get(self.d_chumbador.currentData()) if self.tipo_chumbador.currentData() == anc.PARABOLT else None
        if q:
            self.nrk_p.setValue(q.nrk_p[self.fissurado.isChecked()])
            if embutimento:
                self.embutimento.setValue(q.hef)

    def _mostrar_chumbador(self) -> None:
        form, t = self.secoes[CHUMBADORES].layout_conteudo.itemAt(0).layout(), self.tipo_chumbador.currentData()
        form.labelForField(self.aco_chumbador).setText("Produto" if t == anc.PARABOLT else "Aço")
        for w, sim in ((self.aco_chumbador, t != anc.PARABOLT or self.aco_chumbador.count() > 1), (self.fissurado, t != anc.NBR8800),
                       (self.fendilhamento, t != anc.NBR8800 and self.fissurado.isChecked()), (self.tau_ucr, t == anc.QUIMICO), (self.tau_cr, t == anc.QUIMICO),
                       (self.nrk_p, t == anc.PARABOLT), (self.gama_inst, t in (anc.PARABOLT, anc.QUIMICO))):
            form.setRowVisible(w, sim)

    def _mostrar_chave(self) -> None:
        form = self.secoes[CORTANTE].layout_conteudo.itemAt(0).layout()
        for w in (self.chave_altura, self.chave_largura, self.chave_t, self.chave_cruz):
            form.setRowVisible(w, self.cortante.currentData() == bp.CHAVE)

    def _barras(self) -> tuple[lt.Barra, lt.Barra]:
        for c in (self.pilar, *(() if self.tipo.currentData() == lt.TRELICA else (self.viga,))):
            if c.currentText() not in pf.catalogo():                                      # saiu da biblioteca com a janela aberta
                raise lm.LigacaoInvalida(f"o perfil «{c.currentText()}» não está mais na biblioteca: escolha outro")
        aco = lambda c: lm.Aco(c.currentData(), buscar_aco(c.currentData()).fy, buscar_aco(c.currentData()).fu)  # noqa: E731
        if self.tipo.currentData() == lt.CRUZAMENTO:
            return None, None
        if self.tipo.currentData() == lt.TRELICA:
            return None, lt.Barra("Banzo" if self._banzo_parafusado() or self._banzo_t() else "Pilar", secao(self.pilar.currentText()), aco(self.aco_pilar))
        if self.do_no is not None and self._e_portico():     # as barras do nó do projeto, com a altura e a inclinação que têm nele
            m = self.do_no(self.posicao_chapa.currentData())
            return replace(m.viga, nome="Viga", aco=aco(self.aco_viga)), m.pilar and replace(m.pilar, nome="Pilar", aco=aco(self.aco_pilar))

        def barra(nome, perfil, a, *campos):
            lida, como = self._lidas.get(perfil, (None, None))
            if lida is not None and como == self._campos_da_barra(perfil, *campos):          # ninguém mexeu: vale a medida inteira, e não a que o campo mostra
                return replace(lida, nome=nome, aco=aco(a))
            ponta, comp, *reta = campos
            return lt.barra_do_perfil(nome, perfil.currentText(), aco(a), ponta.currentData() or 0, comp.value(), 0.0, reta[0].currentData() if reta and not self._e_portico() else lt.CIMA)
        if (t := self.tipo.currentData()) in ce.TIPOS:
            cima, baixo = ce.NOMES[t]
            return barra(cima, self.viga, self.aco_viga, *self._da_viga), barra(baixo, self.pilar, self.aco_pilar, *self._do_pilar) if baixo else None
        return (replace(barra("Banzo" if self._e_canto() else "Viga", self.viga, self.aco_viga, *self._da_viga), sobe=self._sobe()), barra("Viga de apoio" if self._em_viga() else "Pilar", self.pilar, self.aco_pilar, *self._do_pilar))

    def _sobe(self) -> float:
        """m/m, da viga dos campos; a que se abriu vale inteira enquanto ninguém mexe no que a tela mostra."""
        if not self._inclinavel():
            return 0.0
        lido, mostrado = self._lidas.get(self.sobe_viga, (None, None))
        return lido if lido is not None and mostrado == self.sobe_viga.value() else self.sobe_viga.value() / 100

    @property
    def _da_viga(self) -> tuple:
        return self.ponta_viga, self.comprimento_viga, self.reta_viga

    @property
    def _do_pilar(self) -> tuple:
        return self.ponta_pilar, self.comprimento_pilar, *((self.reta_pilar,) if self.tipo.currentData() == lt.BASE else ())

    @staticmethod
    def _campos_da_barra(perfil, ponta, comp, *reta) -> tuple:
        return perfil.currentText(), ponta.currentData(), comp.value(), *(w.currentData() for w in reta)

    def _abrir_barra(self, b: lt.Barra | None, perfil, ponta, comp, *reta) -> None:
        """A altura, o comprimento e a mesa reta de `b` nos campos, sem sinal, com o perfil já escolhido. A altura da seção que o modelo tem na ligação pode não ser nenhuma
        das duas do nome."""
        self._lidas.pop(perfil, None)
        ponta.setProperty("chave", None)
        self._listar_pontas()
        if b is None or not b.comprimento:
            return
        for w, v in ((ponta, b.ponta), *((w, b.reta) for w in reta)):
            w.blockSignals(True)
            w.setCurrentIndex(w.findData(v))
            w.blockSignals(False)
        comp.blockSignals(True)
        comp.setValue(b.comprimento)
        comp.blockSignals(False)
        h = 1000 * b.secao.h
        if abs(h - pf.medidas_do_variavel(b.secao.nome)[b.ponta]) > 0.5:
            ponta.setItemText(ponta.currentIndex(), f"{un.formatar_numero(h, 0)} mm, no nó")
        self._lidas[perfil] = b, self._campos_da_barra(perfil, ponta, comp, *reta)

    def _cone_outro(self) -> float | None:
        """`Parametros.cone_outro` dos campos."""
        como = self.outro_lado.currentData()
        if self.tipo.currentData() not in lt.EMENDAS or not self.ponta_viga.count() or como == SEGUE:
            return None
        lido, mostrado = self._lidas.get(self.outro_lado, (None, None))
        if como == OUTRA_ABERTURA:
            return lido if lido is not None and mostrado == self.abre_outro.value() else self.abre_outro.value() / 1000
        return 0.0 if como == CONSTANTE else self._barras()[0].cone

    def _abrir_o_outro_lado(self, p: lt.Parametros) -> None:
        v = p.cone_outro
        for w in (self.outro_lado, self.abre_outro):
            w.blockSignals(True)
        self.outro_lado.setCurrentIndex(self.outro_lado.findData(SEGUE if v is None else CONSTANTE if v == 0 else OUTRA_ABERTURA))
        self.abre_outro.setValue(1000 * (v or 0.0))
        for w in (self.outro_lado, self.abre_outro):
            w.blockSignals(False)
        self._lidas[self.outro_lado] = v, self.abre_outro.value()

    def _pode_ser_a_de_baixo(self) -> bool:
        p = pf.catalogo().get(self.pilar.currentText())
        return p is not None and bool(p.mesas) and self._apoio() == lt.MESA and self.tipo.currentData() in (*lt.APOIOS_DO_TIPO, lt.JOELHO)

    def _na_de_baixo(self) -> bool:
        return self._pode_ser_a_de_baixo() and self.mesa_de_baixo.isChecked()

    def _a_outra_na_de_baixo(self) -> bool:
        """Com vigas nas duas mesas do pilar, a que não está nos campos fica com a que sobra."""
        return self._pode_ser_a_de_baixo() and not self.mesa_de_baixo.isChecked()

    def _entra(self) -> bool:
        return self.tipo.currentData() == lt.CHAPA_SIMPLES and self._apoio() == lt.ALMA and self.dentro.isChecked()

    # --- vigas dos dois lados ----------------------------------------------------------------------------------------
    def _dois(self) -> bool:
        return self._la is not None and self.tipo.currentData() in lt.COM_OUTRA

    @property
    def no_outro(self) -> bool:
        """Se a viga à vista é a do outro lado."""
        return self._dois() and self._no_outro

    def _ligar_dois_lados(self, sim: bool) -> None:
        """A viga nova começa igual à primeira, com os mesmos esforços; ao desligar, fica a primeira."""
        if self._preenchendo:
            return
        try:
            if sim:
                if self.tipo.currentData() == lt.JOELHO:
                    self._por_a_chapa_em_pe()
                p = lt.sugerir_outra(self._deste_lado())
                self._la, self._casos_la = p.outra, list(p.casos.values())
                if self.casos_da_oposta is not None:
                    self.escrever_casos_dos_lados(*self.casos_da_oposta(p.casos))
                self._listar_posicoes()
                self._escrever(replace(p, outra=None))
            else:
                if self._no_outro:
                    self.trocar_lado(False)
                    if self._no_outro:                      # um campo que não se lê segura a troca, e já está avisado
                        self._marcar_dois_lados(True)
                        return
                p = self._deste_lado()
                self._la, self._casos_la, self._contra_la = None, [], None
                self._preenchendo, antes = True, self._preenchendo
                self.lado.setCurrentIndex(0)
                self._preenchendo = antes
                self._listar_posicoes()
                self._escrever(p)
        except lm.LigacaoInvalida as erro:
            if sim:
                self._la, self._casos_la = None, []
            self._marcar_dois_lados(not sim)
            self._avisar(f"⚠ {_frase(erro)}")

    def _por_a_chapa_em_pe(self) -> None:
        """No joelho, as duas vigas só se juntam com a chapa em pé, e o pilar não acaba na inclinação de uma delas."""
        antes, self._preenchendo = self._preenchendo, True
        mudou = False
        for w, serve, fica in ((self.posicao_chapa, self.posicao_chapa.currentData() == po.VERTICAL, po.VERTICAL), (self.fim_pilar, self.fim_pilar.currentData() != po.INCLINADO, po.RETO)):
            if not serve:
                w.blockSignals(True)
                w.setCurrentIndex(w.findData(fica))
                w.blockSignals(False)
                mudou = True
        self._preenchendo = antes
        if mudou:
            self._listar_posicoes()
            self.sugerir()

    def _com_o_pilar_dos_campos(self, q: lt.Parametros) -> lt.Parametros:
        """No joelho, a ponta do pilar e a diagonal são da ligação toda: valem as dos campos, qualquer que seja a viga à vista."""
        if q.portico is None or self.tipo.currentData() != lt.JOELHO:
            return q
        d = self._portico()
        return replace(q, portico=replace(q.portico, fim=d.fim, sobra_pilar=d.sobra_pilar, tampa=d.tampa, diagonal=d.diagonal))

    def trocar_lado(self, outro: bool) -> None:
        """Põe nos campos a outra viga e guarda a que estava neles."""
        if self._preenchendo or not self._dois() or outro == self._no_outro:
            return
        try:
            p, casos = self._deste_lado(), self._casos()
        except lm.LigacaoInvalida as erro:                    # os campos não se leem: ficam à vista até serem corrigidos
            self._marcar_lado(self._no_outro)
            self._avisar(f"⚠ {_frase(erro)}")
            return
        q = p if self.mesmo_detalhe else replace(self._com_o_pilar_dos_campos(self._la), reforco_pilar=p.reforco_pilar, reforco_pilar_lados=p.reforco_pilar_lados, **self._soldadas())          # o do pilar é um só
        dela = dict(zip(casos, self._casos_la))
        exemplo, enquadrar = self.casos_de_exemplo, self._enquadrar
        antes = self.dados() if self.resultado is not None and not self._espera.isActive() else None
        self._la, self._casos_la, self._no_outro, self._trocando = p, list(casos.values()), outro, True
        try:
            self._marcar_lado(outro)
            self.mesa_de_baixo.blockSignals(True)
            self.mesa_de_baixo.setChecked(self._a_outra_na_de_baixo())
            self.mesa_de_baixo.blockSignals(False)
            self._abrir_viga(q)
            if not self.mesmo_detalhe:
                self._abrir_barras(q)
                self._colunas_dos_casos()
            self.escrever_casos(dela)
            self.casos_de_exemplo = exemplo
            self._escrever(q)
        finally:
            self._trocando = False
        if antes is not None and gd.guardar(self.dados()) == gd.guardar(antes):  # a mesma ligação, sem contar o que o tipo não usa: o resultado continua valendo
            self._detalhar_arvore()
        else:
            self._entrada_mudou()
        self._enquadrar = enquadrar
        self.escolher_item(self.item if self.item in self._itens else VIGA)

    def _marcar_dois_lados(self, sim: bool) -> None:
        self.dois_lados.blockSignals(True)
        self.dois_lados.setChecked(sim)
        self.dois_lados.blockSignals(False)

    def _marcar_costas(self, sim: bool) -> None:
        self.costas.blockSignals(True)
        self.costas.setChecked(sim)
        self.costas.blockSignals(False)

    def _marcar_lado(self, outro: bool) -> None:
        self.lado.blockSignals(True)
        self.lado.setCurrentIndex(self.lado.findData(outro))
        self.lado.blockSignals(False)

    def _abrir_viga(self, p: lt.Parametros) -> None:
        """Os campos que `_escrever` não põe: perfil, aços, aperto, eletrodo, desnível e se a viga entra no pilar. Sem sinal: trocá-los sugere outras medidas."""
        self.viga.blockSignals(True)
        if self.viga.findText(p.viga.secao.nome) < 0:
            self.viga.addItem(p.viga.secao.nome)
        self.viga.blockSignals(False)
        for w, i in ((self.viga, self.viga.findText(p.viga.secao.nome)), (self.aco_viga, self.aco_viga.findData(p.viga.aco.nome)),
                     (self.aco_chapa, self.aco_chapa.findData(p.aco_chapa.nome)), (self.aperto, self.aperto.findData(p.furos.atrito))):
            w.blockSignals(True)
            w.setCurrentIndex(max(i, 0))
            w.blockSignals(False)
        self._listar_meios(eletrodo=_nome_do_eletrodo(p))
        self._abrir_barra(p.viga, self.viga, *self._da_viga)
        self._abrir_o_outro_lado(p)
        if p.portico is not None and self._trocando:
            antes, self._preenchendo = self._preenchendo, True
            self._abrir_portico(p)
            self._preenchendo = antes
        for w, v in ((self.desnivel, p.desnivel if p.apoio == lt.VIGA else 0.0), (self.rebaixo, p.desnivel if p.apoio != lt.VIGA else 0.0),
                     (self.vao, p.vao or self.vao.value()), (self.sobe_viga, 100 * p.viga.sobe)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._lidas[self.sobe_viga] = p.viga.sobe, self.sobe_viga.value()
        self._lidas[self.rebaixo] = p.desnivel, self.rebaixo.value()
        for w, sim in ((self.dentro, p.dentro), (self.travada, p.travada), (self.solda_na_viga, p.solda_na_viga), (self.solda_no_apoio, p.solda_no_apoio)):
            w.blockSignals(True)
            w.setChecked(sim)
            w.blockSignals(False)

    def _pilar_com_viga(self) -> bool:
        t = self.tipo.currentData()
        return t in lt.COM_FIM_DO_PILAR and self._apoio() != lt.VIGA and not (t == lt.CHAPAS_DE_MESA and self.chapas_de_mesa.com_tampa.isChecked())

    def _pode_acabar(self) -> bool:
        """O pilar da viga, ou o montante que recebe a chapa de nó no apoio da treliça. O banzo de duas peças segue."""
        return self._pilar_com_viga() or self.tipo.currentData() == lt.TRELICA and self.banzo.currentData() not in ("L", "U")

    def _fim_do_pilar(self) -> float | None:
        """Do topo da viga deste lado, também com a do outro nos campos."""
        return self.fim_do_pilar.value() if self._pode_acabar() and self.fim_do_pilar.value() > SEM_FIM else None

    def _com_o_fim(self, p: lt.Parametros) -> lt.Parametros:
        fim = self._fim_do_pilar()
        return replace(p, fim_do_pilar=None if fim is None else fim + p.desnivel)

    def _ate_o_topo(self, p: lt.Parametros) -> lt.Parametros:
        """A sugerida para uma das vigas, com o fim do pilar contado do topo dela."""
        return lt.ate_o_topo(p, self._com_o_fim(p).fim_do_pilar)

    def _desnivel(self) -> float:
        if self._apoio() == lt.VIGA or not self._no_outro:
            return self.desnivel.value() if self._apoio() == lt.VIGA else 0.0
        lido, mostrado = self._lidas.get(self.rebaixo, (None, None))
        return lido if lido is not None and mostrado == self.rebaixo.value() else self.rebaixo.value()       # como em `_angulo`

    def _modelo_dos_reforcos(self):
        """As escolhas das nervuras e das chapas entre as mesas do apoio."""
        return self.reforcos.modelo(self.tipo.currentData(), self._dois())

    def _modelo_das_mesas(self):
        """As escolhas das chapas de mesa, para as medidas usuais saírem delas."""
        return self.chapas_de_mesa.modelo(self._dois()) if self.tipo.currentData() == lt.CHAPAS_DE_MESA else None

    def _modelo_na_viga(self):
        return self.na_viga.modelo(self.tipo.currentData(), self._apoio(), self._dois())

    def _sugeridas(self, manter: bool) -> lt.Parametros:
        """As medidas usuais da viga dos campos. Com duas, a outra fica como está quando `manter` e as duas ainda cabem; senão, ganha as usuais também."""
        t, apoio = self.tipo.currentData(), self._apoio()
        viga, pilar = self._barras()
        if self._e_portico():
            return self._sugerir_joelhos(manter, viga, pilar) if self._dois() else po.sugerir(t, viga, pilar, self._portico(), self._na_de_baixo())
        if self._e_canto():
            return ligacao_canto.sugerir(viga, pilar, self._diagonais(), self._portico().angulo)
        if t == lt.CONTORNO:
            return cv.sugerir(lt.Parametros(tipo=t, viga=viga, pilar=pilar, contra=self.contra.contra(t)), self._diagonais(), onde=self.contra.apoio.currentData())
        if t == lt.CRUZAMENTO:
            return cv.sugerir(lt.Parametros(tipo=t), self._diagonais(), self.contra.como.currentData())
        if self._dois() and (self._algum_contravento() or self._contra_la and self._pode_contraventar()):
            return self._sugeridas_com_as_diagonais(manter)
        if self._com_contravento():
            p = self._ate_o_topo(lt.sugerir(t, viga, pilar, apoio=apoio, dentro=self._entra()))
            return cv.sugerir(p, self._diagonais(), onde=self.contra.apoio.currentData() if t == lt.BASE else apoio)
        if t in (lt.ASSENTO, lt.SOBRE):
            return self._ate_o_topo(lt.sugerir(t, viga, pilar, apoio=apoio, assento=self.assento.modelo(apoio)))
        if t in ce.TIPOS:
            self.emenda.por_perfil(pilar)
            return lt.sugerir(t, viga, pilar, emenda=self.emenda.modelo(t))
        if not self._dois():
            return self._ate_o_topo(lt.sugerir(t, viga, pilar, diagonais=self._diagonais() if t == lt.TRELICA else None, apoio=apoio, desnivel=self._desnivel(), dentro=self._entra(),
                                             mesa_de_baixo=self._na_de_baixo(), cone_outro=self._cone_outro(), mesas=self._modelo_das_mesas(), reforcos=self._modelo_dos_reforcos(), na_viga=self._modelo_na_viga(), banzo_acaba=self._o_banzo_acaba()))
        return self._sugeridas_dos_dois(manter)

    def _sugeridas_com_as_diagonais(self, manter: bool) -> lt.Parametros:
        """As vigas dos dois lados como se não houvesse chapa de nó e, sobre elas, a de cada lado. A do outro fica como está enquanto a viga e o apoio dela ficam."""
        antes = self._la
        if antes.contra is None and self._contra_la and self._pode_contraventar():                # o tipo voltou a levá-lo
            contra, diagonais, forcas = self._contra_la
            self._casos_la = [(*v[:6], *(forcas[i] if i < len(forcas) else (0.0,) * len(diagonais))) for i, v in enumerate(self._casos_la)]
            antes = replace(antes, contra=contra, diagonais=diagonais)
        self._la = replace(antes, contra=None, diagonais=[])
        self._contra_la = None
        try:
            p = self._sugeridas_dos_dois(manter)
            if self._com_contravento():
                p = cv.sugerir(p, self._diagonais(), onde=self._apoio())
            if antes.contra is not None and self._pode_contraventar():
                fica = manter and (self._la.tipo, self._la.apoio, self._la.pilar, self._la.viga) == (antes.tipo, antes.apoio, antes.pilar, antes.viga)
                self._la = replace(self._la, contra=antes.contra, diagonais=antes.diagonais) if fica else cv.sugerir(self._la, antes.diagonais, onde=self._apoio())
            elif antes.contra is not None:                    # o tipo de agora não leva as diagonais
                self._contra_la = antes.contra, antes.diagonais, [v[6:] for v in self._casos_la]
                self._casos_la = [v[:6] for v in self._casos_la]
        except lm.LigacaoInvalida:
            self._la = antes
            raise
        return p

    def _sugeridas_dos_dois(self, manter: bool) -> lt.Parametros:
        t, apoio = self.tipo.currentData(), self._apoio()
        viga, pilar = self._barras()
        if self.mesmo_detalhe:
            self._la = lt.sugerir_igual_nas_duas(t, viga, pilar, apoio=apoio) if self._pode_ser_a_de_baixo() else \
                lt.sugerir(t, viga, pilar, apoio=apoio, desnivel=self._desnivel(), dentro=self._entra(), mesas=self._modelo_das_mesas(), reforcos=self._modelo_dos_reforcos(), na_viga=self._modelo_na_viga())
            self._la = self._ate_o_topo(self._la)
            self._la.enrijecedores = 0.0 if apoio == lt.ALMA else self._la.enrijecedores
            return self._la
        la, casos = replace(self._la, mesa_de_baixo=self._a_outra_na_de_baixo(), **self._soldadas()), dict.fromkeys(self._casos(), (0.0,) * 6)
        if la.apoio != apoio:
            la = replace(la, desnivel=0.0, dentro=la.dentro and apoio == lt.ALMA)
        if la.viga.sobe and apoio not in vi.ONDE.get(t, ()):
            la = replace(la, viga=replace(la.viga, sobe=0.0))
            self._preenchendo, antes = True, self._preenchendo          # a desta viga sai junto: na volta, as duas recomeçam niveladas
            self.sobe_viga.setValue(0.0)
            self._preenchendo = antes
        if manter and (la.tipo, la.apoio, la.pilar) == (t, apoio, pilar):                    # o que se digitou na outra fica, se ainda couber
            for tentar in (self._ao_lado_da_outra, self._pela_outra):
                try:
                    deste, la_nova = tentar(replace(la, casos=casos), viga)
                    p, outra = (la_nova, deste) if self._no_outro else (deste, la_nova)
                    g = lt.montar(replace(p, casos=casos, outra=replace(outra, casos=casos), fim_do_pilar=self._fim_do_pilar()))
                    for b in g.parafusos:
                        lm.pontas_do_parafuso(g, b)         # a porca não pode bater na outra ligação
                except lm.LigacaoInvalida:
                    continue
                if t == lt.CHAPAS_DE_MESA and deste.mesas.como != self._modelo_das_mesas().como or getattr(deste.na_viga, "como", None) != getattr(self._modelo_na_viga(), "como", None):       # copiar a outra desfaria o que se escolheu
                    continue
                self._la = la_nova
                return deste
        if self._no_outro:
            p = lt.sugerir_outra(replace(self._ate_o_topo(lt.sugerir(t, la.viga, pilar, apoio=apoio, desnivel=la.desnivel, dentro=la.dentro, mesa_de_baixo=la.mesa_de_baixo, mesas=self._modelo_das_mesas(), reforcos=self._modelo_dos_reforcos(), na_viga=self._modelo_na_viga())), casos=casos, **self._soldadas()), viga, self._desnivel())
            nova, deste = replace(p, outra=None), p.outra
        else:
            p = lt.sugerir_outra(replace(self._ate_o_topo(lt.sugerir(t, viga, pilar, apoio=apoio, desnivel=self._desnivel(), dentro=self._entra(), mesa_de_baixo=self._na_de_baixo(), mesas=self._modelo_das_mesas(), reforcos=self._modelo_dos_reforcos(), na_viga=self._modelo_na_viga())), casos=casos, **self._soldadas()), la.viga, la.desnivel)
            nova, deste = p.outra, replace(p, outra=None)
            # as medidas são novas; os materiais, o aperto e o travamento continuam os que se escolheram para ela
            self._la = replace(nova, travada=la.travada and nova.viga.secao.forma == "U", aco_chapa=la.aco_chapa, fw=la.fw, eletrodo=la.eletrodo, vao=la.vao,
                               furos=replace(nova.furos, atrito=la.furos.atrito),
                               furos_mesa=replace(nova.furos_mesa, atrito=la.furos_mesa.atrito))
        return deste

    def _sugerir_joelhos(self, manter: bool, viga: lt.Barra, pilar: lt.Barra) -> lt.Parametros:
        """O mesmo que `_sugeridas`, no joelho: a segunda viga se mede com o pilar como na primeira."""
        q, la, casos = self._portico(), replace(self._la, mesa_de_baixo=self._a_outra_na_de_baixo()), dict.fromkeys(self._casos(), (0.0,) * 6)
        if self.mesmo_detalhe:
            self._la = po.sugerir(lt.JOELHO, viga, pilar, q)
            return self._la
        fica = manter and (la.tipo, la.pilar) == (lt.JOELHO, pilar)
        dela = la.portico or replace(q)
        if self._no_outro:
            um = self._com_o_pilar_dos_campos(replace(la, portico=dela))
            um = replace(um, casos=casos) if fica else replace(po.sugerir(lt.JOELHO, la.viga, pilar, um.portico, la.mesa_de_baixo), casos=casos)
            p = po.sugerir_outra(um, viga, self._desnivel(), q.angulo, q)
            nova, deste = replace(p, outra=None), p.outra
        else:
            um = replace(po.sugerir(lt.JOELHO, viga, pilar, q, self._na_de_baixo()), casos=casos)
            p = replace(um, outra=replace(la, casos=casos, mesa_de_baixo=False))
            try:
                if not fica:
                    raise lm.LigacaoInvalida("outro tipo ou outro pilar")
                po.livrar_dos_enrijecedores(p, da_outra=False)
                g = lt.montar(p)
                for b in g.parafusos:
                    lm.pontas_do_parafuso(g, b)
            except lm.LigacaoInvalida:
                p = po.sugerir_outra(um, la.viga, la.desnivel if la.tipo == lt.JOELHO else 0.0, dela.angulo, dela)
            nova, deste = p.outra, replace(p, outra=None)
        self._la = replace(nova, aco_chapa=la.aco_chapa, fw=la.fw, eletrodo=la.eletrodo, vao=la.vao, furos=replace(nova.furos, atrito=la.furos.atrito))
        return deste

    def _ao_lado_da_outra(self, la: lt.Parametros, viga: lt.Barra) -> tuple[lt.Parametros, lt.Parametros]:
        """(as medidas usuais desta viga, a outra como está)"""
        deste = self._ate_o_topo(lt.sugerir(la.tipo, viga, la.pilar, apoio=la.apoio, desnivel=self._desnivel(), dentro=self._entra(), mesa_de_baixo=self._na_de_baixo(), mesas=self._modelo_das_mesas(), reforcos=self._modelo_dos_reforcos(), na_viga=self._modelo_na_viga()))
        deste.enrijecedores = 0.0 if la.apoio == lt.ALMA else deste.enrijecedores
        return deste, la

    def _pela_outra(self, la: lt.Parametros, viga: lt.Barra) -> tuple[lt.Parametros, lt.Parametros]:
        """Esta viga com os furos e os enrijecedores acertados pelos da outra, que só perde a fila que bateria nesta."""
        p = lt.sugerir_outra(self._com_o_fim(la), viga, self._desnivel())
        return p.outra, replace(p, outra=None)

    def sugerir(self, manter: bool = True) -> None:
        """As medidas usuais para o tipo e os perfis escolhidos, nos campos. `manter`: o que se digitou na viga do outro lado."""
        t = self.tipo.currentData()
        self._acertar_a_metade()
        if not self._viga_em_u():                                   # o travamento é escolhido para cada viga U
            self.travada.blockSignals(True)
            self.travada.setChecked(False)
            self.travada.blockSignals(False)
        if self._la is not None and t not in lt.COM_OUTRA:                              # o tipo novo não recebe a outra viga
            self._la, self._casos_la, self._contra_la, self._no_outro = None, [], None, False
            self._marcar_lado(False)
            self._marcar_dois_lados(False)
        self._trocar_barras()
        if t == lt.CANTO != self._casos_por_barra:
            self._so_embaixo_do_banzo()
        if not manter:
            self.contra.esquecer_pontas()
            self._listar_redondas()
        try:
            p = self._sugeridas(manter)
        except lm.LigacaoInvalida as erro:
            self._limpar()
            marcar_desatualizado(self.estado)              # a faixa e as cores do 3D eram do cálculo de antes
            self.redesenhar()
            if t in ce.TIPOS:                               # a escolha que não cabe fica à vista, para se trocar
                self._mostrar_campos_do_tipo()
            self._avisar(f"⚠ {_frase(erro)}")
            return
        self._preenchendo = self._enquadrar = True
        if (por_barra := t if t in (*lt.SO_BARRAS, lt.CANTO, *ce.TIPOS) else "") != self._casos_por_barra:             # as colunas mudam de sentido
            self._casos_por_barra, self.casos_de_exemplo = por_barra, True
        self._colunas_dos_casos()
        if self.casos_de_exemplo:
            self.casos.setRowCount(0)
            self._escrever_caso("ELU 1", self._caso_de_exemplo())
            if self._la is not None:
                self._casos_la = [(*v[:6], *(self._forca_de_exemplo(i, d.barra.secao.nome) for i, d in enumerate(self._la.diagonais))) for v in self._casos().values()]
        if t == lt.BASE:
            lt.ancorar(p, self.tipo_chumbador.currentData())
        if manter:
            p.reforco_pilar, p.reforco_pilar_lados = self.chapas_de_mesa.reforco.value(), self.chapas_de_mesa.lados.currentData()
        self._escrever(p)

    def _escrever(self, p: lt.Parametros) -> None:
        """As medidas de `p` nos campos; os perfis, os aços e os casos ficam como estão."""
        self._preenchendo = True
        for w, v in ((self.t_chapa, p.t_chapa), (self.t_tala, p.t_tala), (self.sobra_sup, p.sobra_sup), (self.sobra_inf, p.sobra_inf),
                     (self.sobra_lat, p.sobra_lat), (self.altura_chapa, p.altura_chapa), (self.largura_chapa, p.largura_chapa), (self.folga, p.folga),
                     (self.enrijecedores, p.enrijecedores), (self.chapa_z, p.chapa_z), (self.recorte_cima, p.recorte_cima),
                     (self.recorte_baixo, p.recorte_baixo), (self.recorte_comprimento, p.recorte_comprimento),
                     (self.recorte_raio, p.recorte_raio), (self.reforco, p.reforco), (self.reforco_comprimento, p.reforco_comprimento), (self.chanfro, p.chanfro), (self.perna_mesa, p.solda_mesa * RAIZ2), (self.perna_alma, p.solda_alma * RAIZ2)):
            w.setValue(v)
        self.chapas_de_mesa.escrever(p)
        self.reforcos.escrever(p)
        self.assento.escrever(p)
        self.na_viga.escrever(p)
        self.emenda.escrever(p)
        de_topo = p.tipo == lt.EMENDA_PILAR and p.emenda.como == ce.em.CHAPAS
        da_emenda = self.emenda.campos(p.tipo) or {} if p.emenda is not None else {}
        for w, nome in ((self.placa_x, "placa_x"), (self.placa_y, "placa_y"), (self.cobre, "cobre")):
            if nome in da_emenda or nome != "cobre" and (p.tipo == lt.SOBRE or de_topo):
                w.setValue(getattr(p, nome))
        self.contra.escrever(p)
        furos = p.furos
        if p.tipo == lt.CRUZAMENTO:
            furos = p.contra.furos
            for w, v in ((self.t_chapa, p.contra.t), (self.folga, p.contra.folga), (self.entre_furos, p.contra.entre_furos), (self.ponta, p.contra.ponta)):
                w.setValue(v)
        if p.portico is not None and p.tipo != lt.CANTO:
            self._escrever_portico(p.portico)
        if p.tipo == lt.BASE:
            for w, v in ((self.placa_x, p.placa_x), (self.placa_y, p.placa_y), (self.embutimento, p.embutimento), (self.bloco_x, p.bloco_x),
                         (self.bloco_y, p.bloco_y), (self.bloco_h, p.bloco_h), (self.bloco_dx, p.bloco_dx), (self.bloco_dy, p.bloco_dy), (self.fck, p.fck), (self.argamassa, p.argamassa),
                         (self.chave_altura, p.chave_altura), (self.chave_largura, p.chave_largura), (self.chave_t, p.chave_t)):
                w.setValue(v)
            self._escrever_chumbador(p)
            self.chumbador_x.setText(_lista(sorted({x for x, _ in p.furos.posicoes})))
            self.chumbador_y.setText(_lista(sorted({y for _, y in p.furos.posicoes})))
            furos = lt.Furacao(self.diametro.currentData(), self.classe.currentText())          # os campos de parafuso ficam como estavam
        if p.tipo == lt.TRELICA:
            for w, v in ((self.entre_furos, p.entre_furos), (self.ponta, p.ponta), (self.no_x, p.no_x), (self.passo_chapa, p.passo_chapa), (self.cobre, p.cobre), (self.n_banzo, p.n_banzo),
                         (self.gabarito_banzo, p.gabarito_banzo or 0.0)):
                w.setValue(v)
            if (k := lt.a_outra_metade(p)) is not None:
                self.barras.item(k, 3).setText(str(p.diagonais[k].n))
        if p.tipo == lt.CANTO:
            for w, v in ((self.entre_furos, p.entre_furos), (self.ponta, p.ponta), (self.cobre, p.cobre)):
                w.setValue(v)
            self.d_no.setCurrentIndex(max(self.d_no.findData(p.furos_mesa.d), 0))
        self.diametro.setCurrentIndex(max(self.diametro.findData(furos.d), 0))
        if furos.classe != self.classe.currentData():
            self._listar_meios(classe=furos.classe)
        pos = furos.posicoes
        if pos and (p.tipo in (lt.TOPO, lt.EMENDA_TOPO, lt.CANTO, *lt.DE_PORTICO) or de_topo):
            self.gabarito.setValue(2 * max(abs(y) for y, _ in pos))
        elif pos:
            self.colunas.setText(_lista(sorted({x for x, _ in pos})))
        if pos:
            self.alturas.setText(_lista(sorted({z for _, z in pos}, reverse=True)))
        if p.assento is not None:
            self.gabarito.setValue(2 * max(abs(y) for _, y in pos))
            if p.furos_mesa.posicoes:                       # na cantoneira de assento, (y, distância abaixo da viga)
                self.mesa_colunas.setText(_lista(sorted({z for _, z in p.furos_mesa.posicoes})))
                self.gabarito_mesa.setValue(2 * max(abs(y) for y, _ in p.furos_mesa.posicoes))
        elif p.tipo == lt.CANTONEIRAS:
            self.gabarito.setValue(2 * max(abs(y) for y, _ in p.furos_mesa.posicoes))
            no_apoio = {z for _, z in p.furos_mesa.posicoes}
            self.alturas_apoio.setText("" if no_apoio == {z for _, z in pos} else _lista(sorted(no_apoio, reverse=True)))
        elif p.furos_mesa.posicoes:
            self.mesa_colunas.setText(_lista(sorted({x for x, _ in p.furos_mesa.posicoes})))
            self.gabarito_mesa.setValue((1 if p.tipo == lt.EMENDA_L else 2) * max(abs(y) for _, y in p.furos_mesa.posicoes))              # na cantoneira conta da quina
        self._preenchendo = False
        self._mostrar_campos_do_tipo()
        self._entrada_mudou()
        self._enquadrar = True

    def abrir_dados(self, p: lt.Parametros, limite: float, vao: float, exemplo: bool = False) -> None:
        """Todos os campos com os de `p` (MET.29), sem perder as casas que a tela não mostra nos esforços; com vigas dos dois lados, ficam à vista os da
        primeira. `limite` em % e `vao` em m."""
        self._preenchendo = self._enquadrar = True
        self.vizinhas, self.nos = p.vizinhas, p.nos
        self.livres.abrir(p)
        self._contra_la = None
        self._la, self._casos_la, self._no_outro = p.outra, [p.outra.casos.get(c, (0.0,) * (6 + len(p.outra.diagonais))) for c in p.casos] if p.outra is not None else [], False
        self._marcar_dois_lados(p.outra is not None)
        self._marcar_lado(False)
        _escolher(self.tipo, p.tipo)
        if p.tipo == lt.TRELICA:
            _escolher(self.banzo, p.pilar.secao.forma)
        self._listar_apoios()
        _escolher(self.apoio, p.apoio)
        self._listar_perfis()
        self.mesa_de_baixo.setChecked(p.mesa_de_baixo)
        self.banzo_acaba.setChecked(p.banzo_acaba)
        self.fim_do_pilar.setValue(SEM_FIM if p.fim_do_pilar is None else p.fim_do_pilar)
        eletrodo = _nome_do_eletrodo(p)
        self._listar_meios(eletrodo=eletrodo)
        if p.tipo in lt.COM_DIAGONAIS:
            self._abrir_barras(p)
        pares = []
        for perfil, aco, b in ((self.viga, self.aco_viga, p.viga), (self.pilar, self.aco_pilar, p.pilar)):
            if b is not None:
                if perfil.findText(b.secao.nome) < 0:
                    perfil.addItem(b.secao.nome)
                pares += [(perfil, perfil.findText(b.secao.nome)), (aco, aco.findData(b.aco.nome))]
        tipo = p.ancoragem.tipo if p.ancoragem is not None else anc.NBR8800
        pares += [(self.aco_chapa, self.aco_chapa.findData(p.aco_chapa.nome)), (self.tipo_chumbador, self.tipo_chumbador.findData(tipo)),
                  (self.eletrodo, self.eletrodo.findData(eletrodo)), (self.aperto, self.aperto.findData((p.contra if p.tipo == lt.CRUZAMENTO else p).furos.atrito)),
                  (self.cortante, self.cortante.findData(p.cortante))]
        for w, i in pares:                                    # sem o sinal: trocar de tipo ou de perfil sugere outras medidas
            w.blockSignals(True)
            w.setCurrentIndex(max(i, 0))
            w.blockSignals(False)
        self.chave_cruz.setChecked(p.chave_cruz)
        self._abrir_barras(p)
        self._listar_pontas()
        self._abrir_barra(p.pilar, self.pilar, *self._do_pilar)
        if p.tipo == lt.CANTO:
            self.inclinacao.setValue(100 * math.tan(math.radians(p.portico.angulo)))
            self._lidas[self.inclinacao] = p.portico.angulo, self.inclinacao.value()
        elif p.portico is not None:
            self._abrir_portico(p)
        if p.viga is not None:
            self._abrir_viga(p)
        if a := p.ancoragem:
            self.fissurado.setChecked(a.fissurado)
            self.fendilhamento.setChecked(a.fendilhamento)
            self.tau_ucr.setValue(a.tau[0])
            self.tau_cr.setValue(a.tau[1])
        self._escrever(p)
        self._preenchendo = True
        self._colunas_dos_casos()
        if a:
            for i in range(self.aco_chumbador.count()):
                if self.aco_chumbador.itemData(i).nome == a.aco.nome:
                    self.aco_chumbador.setCurrentIndex(i)
            self._produto = anc.proprio(a.aco.nome)
            self.embutimento.setValue(p.embutimento)
            self.nrk_p.setValue(a.nrk_p)
            self.gama_inst.setValue(a.gama_inst)
        for w, v in ((self.elemento, p.elemento), *(((self.entre_furos, p.entre_furos), (self.ponta, p.ponta), (self.no_x, p.no_x), (self.passo_chapa, p.passo_chapa), (self.cobre, p.cobre),
                                                     (self.uso_do_apoio, p.uso_do_apoio)) if p.tipo != lt.CRUZAMENTO else ())):
            w.setValue(v)
        self.limite.setValue(limite)
        self.vao.setValue(vao)
        self._casos_por_barra, self.casos_de_exemplo = p.tipo if p.tipo in (*lt.SO_BARRAS, lt.CANTO, *ce.TIPOS) else "", exemplo
        self._colunas_dos_casos()
        self.escrever_casos(p.casos)
        self._marcar_costas(p.outra_espelhada)
        self._montar_arvore()
        self._preenchendo = False
        self._entrada_mudou()

    def escrever_casos(self, casos: dict) -> None:
        """Os casos, em kN e kN·m."""
        antes, self._preenchendo = self._preenchendo, True
        linha = self.casos.currentRow()
        self.casos.setRowCount(0)
        barras = self._barras_do_no()
        for nome, v in casos.items():
            v = (*v, *(b.forcas.get(nome, 0.0) for b in barras))                 # a força da diagonal anda na linha do caso dela
            self._escrever_caso(nome, [un.de_interna(x, "forca" if e[0] in "NV" else "momento", self.u_f if e[0] in "NV" else self.u_m)
                                       for e, x in zip(self._nomes_dos_esforcos(), v)], v)
        if 0 <= linha < self.casos.rowCount():                                              # o caso à vista no 3D continua o mesmo
            self.casos.setCurrentCell(linha, 0)
        self._preenchendo = antes

    def casos_dos_lados(self) -> tuple[dict, dict]:
        """(os da viga, os da do outro lado), em kN e kN·m; os da outra vazios quando não há."""
        casos = self._casos()
        dela = dict(zip(casos, self._casos_la)) if self._dois() else {}
        return (dela, casos) if self._no_outro else (casos, dela)

    def escrever_casos_dos_lados(self, casos: dict, da_outra: dict) -> None:
        """Só os esforços, sem mexer no detalhe. Com o mesmo detalhe dos dois lados, a outra viga entra ou sai da conta com `da_outra`."""
        if self.mesmo_detalhe and bool(da_outra) != self._dois():
            self._la, self._no_outro = self._deste_lado() if da_outra else None, False
            self._marcar_dois_lados(bool(da_outra))
            self._marcar_lado(False)
            self._mostrar_campos_do_tipo()
        if self._no_outro:
            casos, da_outra = da_outra, casos
        self.escrever_casos(casos)
        self._casos_la = [tuple(da_outra.get(c, self._sem_carga_la())) for c in casos] if da_outra else []

    def _caso_de_exemplo(self) -> list[float]:
        """Os esforços de partida e, com o contraventamento, a força das diagonais."""
        v = self._exemplo_da_viga()
        if self._com_contravento() and self.tipo.currentData() not in lt.SO_BARRAS:
            v += [un.de_interna(self._forca_de_exemplo(i, self._texto(self.barras, i, 1)), "forca", self.u_f) for i in range(self.barras.rowCount())]
        return v

    @staticmethod
    def _forca_de_exemplo(i: int, perfil: str) -> float:
        """kN na diagonal `i`. A redonda não tem compressão: 70 % do esticador usual."""
        return 5.0 * int(0.7 * cv.resistencia_do_esticador(1000 * cv.secao_redonda(perfil).h) / 5) or 3.0 if perfil.startswith("Ø") else 60.0 * (-1) ** i

    def _exemplo_da_viga(self) -> list[float]:
        """Esforços de partida: cortante de 60 kN e, fora da chapa simples, das cantoneiras e da viga em viga, 60 kN·m, ou 30 com a chapa de topo reforçada em outra viga; na base, compressão com flexão."""
        if self.tipo.currentData() == lt.BASE:
            return [un.de_interna(-300, "forca", self.u_f), 0.0, un.de_interna(-30, "forca", self.u_f), 0.0, un.de_interna(60, "momento", self.u_m), 0.0]
        if self._e_canto():                                   # o banzo comprimido e a diagonal que o equilibra
            return [un.de_interna(-60, "forca", self.u_f), 0.0, un.de_interna(-5, "forca", self.u_f), 0.0, un.de_interna(3, "momento", self.u_m), 0.0,
                    *(un.de_interna(40.0 * (-1) ** k, "forca", self.u_f) for k in range(self.barras.rowCount()))]
        if self.tipo.currentData() in lt.SO_BARRAS:
            return [un.de_interna(self._forca_de_exemplo(k, self._texto(self.barras, k, 1)), "forca", self.u_f) for k in range(self.barras.rowCount())] + [0.0] * (2 * self._o_banzo_acaba())
        if self.tipo.currentData() == lt.EMENDA_L:
            return [un.de_interna(80, "forca", self.u_f)]
        if self.emenda.qual(self.tipo.currentData()) == ce.MONTAGEM:                         # só o peso próprio e o vento da etapa
            return [un.de_interna(-50, "forca", self.u_f), 0.0, un.de_interna(4, "forca", self.u_f), 0.0, un.de_interna(6, "momento", self.u_m), 0.0]
        if self.tipo.currentData() == lt.EMENDA_PILAR:
            return [un.de_interna(-300, "forca", self.u_f), 0.0, un.de_interna(20, "forca", self.u_f), 0.0, un.de_interna(30, "momento", self.u_m), 0.0]
        if self._e_portico():                                 # carga para baixo: compressão, e tração em cima no joelho e embaixo na cumeeira
            v, m = (-60.0, 60.0) if self.tipo.currentData() == lt.JOELHO else (-20.0, -60.0)
            return [un.de_interna(-30, "forca", self.u_f), 0.0, un.de_interna(v, "forca", self.u_f), 0.0, un.de_interna(m, "momento", self.u_m), 0.0]
        apoiada = self.tipo.currentData() in (lt.ASSENTO, lt.SOBRE)                          # inclinada, a reação continua a prumo
        n = -60 * math.tan(math.radians(self.assento.modelo(self._apoio()).inclinacao)) if apoiada else 0.0
        if self.tipo.currentData() == lt.SOBRE and self.assento.segue.isChecked():            # viga contínua: o mesmo momento dos dois lados
            v, m = un.de_interna(-60, "forca", self.u_f), 0.0 if self.assento.com_duas() and not self.assento.com_chapas(lt.SOBRE, self._apoio()) else un.de_interna(30, "momento", self.u_m)
            la = -60 * math.tan(math.radians(self.assento.inclinacao_outra.value())) if self.assento.com_chapas(lt.SOBRE, self._apoio()) else -n
            return [un.de_interna(n, "forca", self.u_f), 0.0, v, 0.0, m, 0.0, un.de_interna(la, "forca", self.u_f), v, m]
        m = 0.0 if self.tipo.currentData() in (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.ASSENTO, lt.SOBRE) or self._apoio() == lt.VIGA else 60.0
        if q := self._modelo_na_viga():                       # com viga de um lado só, a alma do apoio dobra com pouco
            m = 10.0 if q.como == tv.COMPENSADA and not self._dois() else 30.0
        return [un.de_interna(n, "forca", self.u_f), 0.0, un.de_interna(-60, "forca", self.u_f), 0.0, un.de_interna(m, "momento", self.u_m), 0.0]

    def _escrever_caso(self, nome: str, valores, exatos=()) -> None:
        """`exatos`: os mesmos em kN e kN·m; valem enquanto ninguém mexe no que a tela mostra."""
        i = self.casos.rowCount()
        self.casos.insertRow(i)
        self.casos.setItem(i, 0, QTableWidgetItem(nome))
        for j, v in enumerate(valores):
            item = QTableWidgetItem(un.formatar_numero(v, 2))
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if exatos:
                item.setData(Qt.ItemDataRole.UserRole, (item.text(), float(exatos[j])))
            self.casos.setItem(i, j + 1, item)

    def previa_em_dia(self) -> bool:
        """O 3D é o da entrada de agora; refaz o que estiver esperando. False quando ela não se lê, e o motivo está avisado."""
        return not (self._espera.isActive() or self._previa_atrasada) or self.atualizar_previa()

    def escrever_esforco(self, linha: int, coluna: int, texto: str) -> None:
        """Como quem digita na tabela."""
        if self.casos.item(linha, coluna) is None:
            self.casos.setItem(linha, coluna, QTableWidgetItem(""))
        self.casos.item(linha, coluna).setText(texto)

    def acrescentar_caso(self) -> None:
        nomes, n = {self._texto(self.casos, i, 0) for i in range(self.casos.rowCount())}, self.casos.rowCount() + 1
        while f"ELU {n}" in nomes:                         # tirado um caso do meio, o número seguinte já existe
            n += 1
        self._escrever_caso(f"ELU {n}", [0.0] * (self.casos.columnCount() - 1))
        self._casos_la.append(self._sem_carga_la())
        self._casos_mudaram()

    def _nomes_dos_esforcos(self) -> list[str]:
        """Seis esforços na ponta da viga ou, na treliça e no cruzamento, a força normal de cada barra; com o contraventamento, os dois; na base, por fim, a dos
        contraventamentos do modelo presos nela."""
        das_barras = [f"N {self._texto(self.barras, i, 0) or i + 1}" for i in range(self.barras.rowCount())] if self._com_diagonais() else []
        if metade := self.metade_do_banzo():                 # o cortante e o momento da outra metade do banzo que acaba no nó
            das_barras += [f"V {metade}", f"M {metade}"]
        do_outro = ass.DO_OUTRO_LADO if self.tipo.currentData() == lt.SOBRE and self.assento.segue.isChecked() else ()
        return das_barras if self.tipo.currentData() in lt.SO_BARRAS else ["N"] if self.tipo.currentData() == lt.EMENDA_L else [*ESFORCOS, *do_outro, *das_barras, *(f"N {b.nome}" for b in self._barras_do_no())]

    def _barras_do_no(self) -> list[lt.BarraNaBase]:
        """As dos contraventamentos presos na placa de base."""
        return [b for n in self.nos for b in n.barras] if self.tipo.currentData() == lt.BASE else []

    def _nos_da_tela(self, linhas: dict[str, tuple[float, ...]]) -> tuple:
        """As chapas de nó com a força de cada barra da linha do caso."""
        n = len(self._barras_do_no())
        if not n:
            return ()
        forcas = {k: v[-n:] for k, v in linhas.items()}
        return nb.com_forcas(self.nos, forcas if any(map(any, forcas.values())) else {})

    def _explicar_esforcos(self) -> None:
        """A nota de sinais sob a tabela de casos."""
        t = self.tipo.currentData()
        com, q = self._com_contravento(), self._e_portico()
        trelica, base, cruza, volta, assento, sobre = (t == x for x in (lt.TRELICA, lt.BASE, lt.CRUZAMENTO, lt.CONTORNO, lt.ASSENTO, lt.SOBRE))
        self.nota_esforcos.setText(
            "Força de cálculo no eixo de cada barra, as duas peças juntas quando são duas: positiva é tração, negativa é compressão."
            + (f" V e M são os da barra «{self.metade_do_banzo()}» junto do nó: V positivo a empurra para o lado das costas do banzo, e M positivo a traciona nesse lado." if self._o_banzo_acaba() else "")
            if trelica or cruza or volta else
            "Valores de cálculo no pé do pilar. N positivo é tração, negativo é compressão; Vz corre na direção da alma e My positivo traciona os chumbadores "
            "do lado positivo dela; Mz positivo traciona os do lado positivo das mesas, e Vy positivo aponta para o lado negativo delas."
            + (f" N {' e N '.join(b.nome for b in self._barras_do_no())}: a força do contraventamento preso na placa no mesmo caso, tração positiva; já está somada nos outros esforços."
               if self._barras_do_no() else "") if base else
            "Valores de cálculo nos eixos da viga, onde ela encontra a chapa de ligação ou, com a chapa deitada, sobre a face de dentro do pilar. N positivo é tração; Vz negativo "
            "aponta para baixo; My positivo traciona a mesa de cima." if q else
            "Valores de cálculo. Os seis primeiros são do banzo, nos eixos dele e onde ele encontra a chapa de topo; depois vem a força no eixo de cada barra, da mesma "
            "combinação. N positivo é tração; Vz negativo aponta para baixo; My positivo traciona a mesa de cima." if self._e_canto() else
            "Valores de cálculo no ponto em que a viga descarrega no assento, onde o momento da viga biapoiada é nulo. N positivo é tração; Vz negativo aponta para baixo." if assento else
            "Valores de cálculo no eixo do apoio" + (", de um lado e, com o sinal ', do outro: a reação é a soma dos dois Vz" if self.assento.segue.isChecked() else "") +
            ". N positivo é tração; Vz negativo aponta para baixo; My positivo traciona a mesa de cima." if sobre else
            "Valores de cálculo no meio da emenda, no eixo do pilar de cima. N positivo é tração, negativo é compressão; Vz corre na direção da alma, para a mesa da direita quando positivo; "
            "My positivo traciona a mesa da direita, e Mz flete em torno da alma." if t == lt.EMENDA_PILAR else
            "Força de cálculo das duas cantoneiras juntas, no centro de gravidade do par: positiva é tração, negativa é compressão." if t == lt.EMENDA_L and self.emenda.qual(t) else
            "Força de cálculo no centro de gravidade da cantoneira: positiva é tração, negativa é compressão." if t == lt.EMENDA_L else
            "Valores de cálculo, na face em que a ligação encosta ou no meio da emenda. N positivo é tração; Vz negativo aponta para baixo; My positivo traciona a mesa de cima.")
        if com and not volta:
            self.nota_esforcos.setText(self.nota_esforcos.text() + " N de cada diagonal: positivo é tração, e a parte dele que vai à barra ligada já tem de estar nos esforços dela.")

    def _colunas_dos_casos(self) -> None:
        nomes = self._nomes_dos_esforcos()
        self.casos.blockSignals(True)
        do_outro, de = ass.DO_OUTRO_LADO[0] in nomes, 1 + len(ESFORCOS)
        colunas = range(de, de + len(ass.DO_OUTRO_LADO))
        if self._com_o_outro and not do_outro:              # os esforços do outro lado esperam a volta
            self._do_outro_lado = {self._texto(self.casos, i, 0): [self._texto(self.casos, i, j) for j in colunas] for i in range(self.casos.rowCount())}
        self.casos.setColumnCount(1 + len(nomes))
        if do_outro and not self._com_o_outro:
            for i in range(self.casos.rowCount()):
                for j, texto in zip(colunas, self._do_outro_lado.get(self._texto(self.casos, i, 0), ())):
                    item = QTableWidgetItem(texto)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.casos.setItem(i, j, item)
        self._com_o_outro = do_outro
        self.casos.setHorizontalHeaderLabels(["Caso", *(f"{e}\n({self.u_f if e[0] in 'NV' else self.u_m})" for e in nomes)])
        self.casos.blockSignals(False)

    # --- barras da treliça -------------------------------------------------------------------------------------------
    def travar_barras(self, dica: str) -> None:
        """MET.29h: na ligação do projeto, da tabela só se muda a quantidade de parafusos."""
        antes = self.barras.blockSignals(True)                # travar a célula conta como mudança, e a mudança sugere outras medidas
        for i in range(self.barras.rowCount()):
            for j in range(self.barras.columnCount()):
                if j != 3:
                    item = self.barras.item(i, j)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    item.setToolTip(dica)
                    if w := self.barras.cellWidget(i, j):
                        w.setEnabled(False)
                        w.setToolTip(dica)
        self.barras.blockSignals(antes)
        for w in (self.mais_barra, self.menos_barra):
            w.hide()
        for w in (self.aco_barras, self.banzo, self.no_x, self.banzo_acaba):
            w.setEnabled(False)
            w.setToolTip(dica)

    def _so_embaixo_do_banzo(self) -> None:
        """AS.4s: vindo de outro tipo, saem as barras que ficariam acima do banzo; se fosse sair a última, ela desce a 45°."""
        def acima(i: int) -> bool:
            try:
                return un.ler_numero(self._texto(self.barras, i, 2)) > self._portico().angulo
            except ValueError:                               # a tabela já avisa da célula sem número
                return False
        self.barras.blockSignals(True)
        for i in reversed(range(self.barras.rowCount())):
            if acima(i) and self.barras.rowCount() > 1:
                self.barras.removeRow(i)
            elif acima(i):
                self.barras.item(i, 2).setText("-45")
        for i in range(self.barras.rowCount()):              # D1, D2…, sem o buraco das que saíram
            if not self._abertas and self._texto(self.barras, i, 0) in ("D1", "D2"):                 # na ligação aberta, o nome acha o que a tabela não mostra
                self.barras.item(i, 0).setText(f"D{i + 1}")
        self.barras.blockSignals(False)

    def _com_tubos(self) -> bool:
        return self._com_barras() and any(_forma(self._texto(self.barras, i, 4)) in lt.TUBOS for i in range(self.barras.rowCount()))

    def _com_barra_parafusada(self) -> bool:
        return self.tipo.currentData() == lt.TRELICA and any(_forma(self._texto(self.barras, i, 4)) not in lt.TUBOS for i in range(self.barras.rowCount()))

    @staticmethod
    def _texto(t: QTableWidget, i: int, j: int) -> str:
        return t.item(i, j).text().strip() if t.item(i, j) else ""

    def _escrever_barra(self, nome: str, perfil: str, angulo: str, n: str, pecas: str = "2 L") -> None:
        i = self.barras.rowCount()
        self.barras.blockSignals(True)
        self.barras.insertRow(i)
        for j, v in enumerate((nome, perfil, angulo, n, pecas)):
            item = QTableWidgetItem(v)
            if j in (2, 3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.barras.setItem(i, j, item)
        self._sem_parafusos(i)
        c, q = QComboBox(), QComboBox()
        c.setMaxVisibleItems(18)
        c.addItems(_nomes_dos_perfis(_forma(pecas)))
        c.setCurrentText(perfil)
        c.currentTextChanged.connect(lambda t, item=self.barras.item(i, 1): item.setText(t))
        for k, (texto, dica) in enumerate(self._pecas_da_tabela().items()):
            q.addItem(texto)
            q.setItemData(k, dica, Qt.ItemDataRole.ToolTipRole)
        q.setCurrentText(pecas)
        q.setToolTip("Quantas peças a barra tem e a forma delas: cantoneira (L), perfil U" + (
            " ou barra redonda (Ø)" if self._das_barras in COM_REDONDA else ", tubo redondo (TC) ou retangular (TR)" if self._das_barras == lt.TRELICA else ""))
        q.currentTextChanged.connect(lambda t, item=self.barras.item(i, 4), perfis=c: self._trocar_pecas(t, item, perfis))
        self.barras.setCellWidget(i, 1, c)
        self.barras.setCellWidget(i, 4, q)
        self.barras.blockSignals(False)

    def _pecas_da_tabela(self) -> dict[str, str]:
        """O tubo só entra no nó de treliça, e a barra redonda, no contraventamento."""
        if self._das_barras == lt.TRELICA:
            return PECAS
        return {k: v for k, v in PECAS.items() if _forma(k) not in lt.TUBOS} | (UMA_REDONDA if self._das_barras in COM_REDONDA else {})

    def _sem_parafusos(self, i: int) -> None:
        """A célula dos parafusos da barra `i`: a do tubo, que é soldado, fica com um traço."""
        item, tubo = self.barras.item(i, 3), _forma(self._texto(self.barras, i, 4)) in lt.TUBOS
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable if tubo else item.flags() | Qt.ItemFlag.ItemIsEditable)
        if tubo or not item.text().strip("—"):
            item.setText("—" if tubo else "2")

    def _trocar_pecas(self, pecas: str, item: QTableWidgetItem, perfis: QComboBox) -> None:
        """De uma forma para outra, a lista de perfis muda. Tubo e barra parafusada não se misturam no nó: as outras acompanham."""
        if item.row() != self._linha_da_metade() and (tubo := _forma(pecas) in lt.TUBOS) != (_forma(item.text()) in lt.TUBOS) and not self._preenchendo:
            self._preenchendo = True
            for i in range(self.barras.rowCount()):
                if i not in (item.row(), self._linha_da_metade()) and (_forma(self._texto(self.barras, i, 4)) in lt.TUBOS) != tubo:
                    self.barras.cellWidget(i, 4).setCurrentText(pecas)
            self._preenchendo = False
        if _forma(pecas) != _forma(item.text()):
            perfis.blockSignals(True)
            perfis.clear()
            perfis.addItems(_nomes_dos_perfis(_forma(pecas)))
            perfis.setCurrentText(PERFIL_DA_BARRA[_forma(pecas)])
            perfis.blockSignals(False)
            self.barras.blockSignals(True)
            self.barras.item(item.row(), 1).setText(perfis.currentText())
            self.barras.blockSignals(False)
        self.barras.blockSignals(True)
        item.setText(pecas)
        self._sem_parafusos(item.row())
        self.barras.blockSignals(False)
        self._barras_mudaram(item)

    def _trocar_barras(self) -> None:
        """A tabela com as diagonais do tipo de agora; as do outro ficam guardadas."""
        t = self.tipo.currentData()
        de = self.contra.como.currentData() if t == lt.CRUZAMENTO else lt.TRELICA if self._com_barras() else t if t == lt.CONTORNO else "" if not self._com_contravento() else cx.NA_BASE if t == lt.BASE else cx.CANTO
        if de and de != self._das_barras:
            self._barras_de[self._das_barras] = [tuple(self._texto(self.barras, i, j) for j in range(5)) for i in range(self.barras.rowCount())]
            self._das_barras = de
            self._por_barras(self._barras_de[de])
        self._listar_redondas()

    def _por_barras(self, linhas) -> None:
        self.barras.setRowCount(0)
        for d in linhas:
            self._escrever_barra(*d)

    def _listar_redondas(self) -> None:
        self.contra.listar_redondas([(i, self._texto(self.barras, i, 0), perfil) for i in range(self.barras.rowCount()) if self._com_contravento()
                                     and (perfil := self._texto(self.barras, i, 1)).startswith("Ø")])

    def _abrir_barras(self, p: lt.Parametros) -> None:
        """As diagonais de `p` na tabela, com os campos delas."""
        self.contra.marcar(False)
        self.contra.escrever(p)
        self._trocar_barras()
        self._abertas = {d.barra.nome: d for d in p.diagonais} if p.tipo in lt.COM_DIAGONAIS else {}
        if p.diagonais:
            def pecas(d):
                return cx.UMA_REDONDA if d.redonda else f"{d.pecas} {d.barra.secao.forma}" + (" deitado" if d.vira and d.barra.secao.forma == "TR" else "")
            self._por_barras((d.barra.nome, d.barra.secao.nome, f"{d.angulo:g}".replace(".", ","), str(d.n), pecas(d)) for d in p.diagonais)
            if (k := lt.a_outra_metade(p)) is not None:
                self._marcar_a_metade(k)
            _escolher(self.aco_barras, p.diagonais[0].barra.aco.nome)

    def _barras_mudaram(self, item: QTableWidgetItem | None = None) -> None:
        if self._preenchendo:
            return
        self._colunas_dos_casos()
        if item is None or item.column() in (1, 4):                                           # perfil novo: diâmetro, furos e chapa de novo
            self._mostrar_campos_do_tipo()
            self.sugerir()
        else:
            self._enquadrar = True
            self._entrada_mudou()

    def acrescentar_barra(self) -> None:
        n, usados = self.barras.rowCount(), {self._texto(self.barras, i, 0) for i in range(self.barras.rowCount())}
        nome = next(f"D{k}" for k in range(1, n + 2) if f"D{k}" not in usados)
        angulo, furos = "0", "2"
        como = next((i for i in reversed(range(n)) if i != self._linha_da_metade()), n - 1)
        if self._com_contravento():                           # no outro canto, igual à que há
            furos, ang = self._texto(self.barras, n - 1, 3), self._texto(self.barras, n - 1, 2)
            if self.tipo.currentData() == lt.BASE:            # na base, do outro lado do pilar
                try:
                    angulo = un.formatar_numero(180 - un.ler_numero(ang), 0 if un.ler_numero(ang) % 1 == 0 else 2)
                except ValueError:
                    angulo = "130"
            else:
                angulo = ang.removeprefix("-") if ang.startswith("-") else f"-{ang}"
        self._escrever_barra(nome, self._texto(self.barras, como, 1), angulo, furos, self._texto(self.barras, como, 4))
        if self._o_banzo_acaba():                             # antes do cortante e do momento, que ficam no fim
            self.casos.insertColumn(n + 1)
        self._barras_mudaram()

    def tirar_barra(self) -> None:
        if self.barras.rowCount() > 1 + self._o_banzo_acaba() or self.barras.currentRow() == self._linha_da_metade():      # sobra sempre uma da alma
            i = self.barras.currentRow() if self.barras.currentRow() >= 0 else self.barras.rowCount() - 1
            if i == self._linha_da_metade():
                self.banzo_acaba.setChecked(False)            # é ele quem a tira
                return
            self.barras.removeRow(i)
            self.contra.tirar(i)
            self.casos.removeColumn(self.casos.columnCount() - self.barras.rowCount() - 1 - 2 * self._o_banzo_acaba() + i)
            self._barras_mudaram()

    def _aco_do_banzo(self) -> lm.Aco:
        a = buscar_aco(self.aco_pilar.currentData())
        return lm.Aco(a.nome, a.fy, a.fu)

    def _diagonais(self) -> list[lt.Diagonal]:
        a, r, metade = buscar_aco(self.aco_barras.currentData()), [], self._linha_da_metade()
        for i in range(self.barras.rowCount()):
            nome, perfil, ang, n, pecas = (self._texto(self.barras, i, j) for j in range(5))
            tubo, antes = _forma(pecas) in lt.TUBOS, self._abertas.get(nome or f"D{i + 1}") if self._com_barras() else None
            try:
                graus, quantos = un.ler_numero(ang), (antes.n if antes else 2) if tubo else un.ler_numero(n)
                if quantos != int(quantos):
                    raise ValueError
            except ValueError:
                raise lm.LigacaoInvalida(f"barra {nome or i + 1}: o ângulo tem de ser um número, e os parafusos, um número inteiro") from None
            d = lt.Diagonal(cv.barra(nome or f"D{i + 1}", perfil, lm.Aco(a.nome, a.fy, a.fu)), graus, int(quantos), pecas=int(pecas[0]),
                            redonda=self.contra.ponta_da(i, perfil) if perfil.startswith("Ø") else None)
            if antes:
                mesma = antes.barra.secao.nome == perfil and antes.pecas == d.pecas
                d.vira, d.atras, d.gabarito = antes.vira, antes.atras and d.pecas == 1, antes.gabarito if mesma else None
                if mesma and a.nome == next(iter(self._abertas.values())).barra.aco.nome:
                    d.barra.aco = antes.barra.aco             # a tela tem um aço só para todas
            if tubo or antes and antes.barra.secao.forma in lt.TUBOS:
                d.vira = "deitado" in pecas
            if i == metade:                                   # como a primeira: o aço, a linha dos furos e a quina
                d.barra.aco = self._aco_do_banzo()
                d.gabarito, d.vira = self.gabarito_banzo.value(), False
            r.append(d)
        if metade is not None and (k := max(range(len(r)), key=lambda i: r[i].angulo)) != metade:
            raise lm.LigacaoInvalida(f"a barra «{r[k].barra.nome}» fica entre as duas metades do banzo: o ângulo dela tem de ser menor que o de «{r[metade].barra.nome}»")
        return r

    def tirar_caso(self) -> None:
        if self.casos.rowCount() > 1:
            i = self.casos.currentRow() if self.casos.currentRow() >= 0 else self.casos.rowCount() - 1
            self.casos.removeRow(i)
            del self._casos_la[i:i + 1]
            self._casos_mudaram()

    def _casos(self) -> dict[str, tuple[float, ...]]:
        """Os esforços, sem as forças dos contraventamentos no pé."""
        n = len(self._barras_do_no())
        return {k: v[:len(v) - n] for k, v in self._linhas_dos_casos().items()}

    def _linhas_dos_casos(self) -> dict[str, tuple[float, ...]]:
        r = {}
        for i in range(self.casos.rowCount()):
            texto = [(self.casos.item(i, j).text().strip() if self.casos.item(i, j) else "") for j in range(self.casos.columnCount())]
            nome = texto[0] or f"ELU {i + 1}"
            if nome in r:
                raise lm.LigacaoInvalida(f"há dois casos com o nome «{nome}»")
            v = []
            nomes = [self.casos.horizontalHeaderItem(j).text().split("\n")[0] for j in range(1, self.casos.columnCount())]
            for j, (e, t) in enumerate(zip(nomes, texto[1:]), 1):
                exato = self.casos.item(i, j).data(Qt.ItemDataRole.UserRole) if self.casos.item(i, j) else None
                if exato and exato[0] == t:
                    v.append(exato[1])
                    continue
                g = "forca" if e[0] in "NV" else "momento"
                try:
                    v.append(un.para_interna(un.ler_numero(t) if t else 0.0, g, self.u_f if g == "forca" else self.u_m))
                except ValueError:
                    raise lm.LigacaoInvalida(f"{nome}, {e}: «{t}» não é um número") from None
            r[nome] = tuple(v)
        return r

    def dados(self) -> lt.Parametros:
        p = self._deste_lado()
        if self.sobra_do_apoio is not None and p.tipo == lt.TRELICA and p.fim_do_pilar is not None and not self._preenchendo:
            p = self._com_a_sobra(p)
        if not self._dois():
            return self.livres.em(p)
        if self.mesmo_detalhe:
            self._la = p
        la = replace(self._com_o_pilar_dos_campos(self._la), casos=dict(zip(p.casos, self._casos_la)), tipo=p.tipo, reforco_pilar=p.reforco_pilar, reforco_pilar_lados=p.reforco_pilar_lados, apoio=p.apoio, pilar=p.pilar, elemento=p.elemento, no_x=p.no_x,
                     mesa_de_baixo=self._a_outra_na_de_baixo(), **self._soldadas())
        p, outra = (la, p) if self._no_outro else (p, la)
        if p.apoio == lt.ALMA:                                # atrás da alma está a outra viga
            p, outra = replace(p, enrijecedores=0.0), replace(outra, enrijecedores=0.0)
        return self.livres.em(replace(p, outra=replace(outra, mesa_de_baixo=False, fim_do_pilar=None), fim_do_pilar=self._fim_do_pilar(), outra_espelhada=self.costas.isChecked()))            # a mesa dela sai da de `p`

    def _com_a_sobra(self, p: lt.Parametros) -> lt.Parametros:
        """No nó do projeto, a chapa que cresce deixa menos apoio acima dela. A que não se monta fica como está, e a prévia diz o motivo."""
        try:
            fim = self.sobra_do_apoio(p)
        except lm.LigacaoInvalida:
            return p
        if fim is None or fim == p.fim_do_pilar:
            return p
        self.fim_do_pilar.blockSignals(True)
        self.fim_do_pilar.setValue(max(fim, 0.0))
        self.fim_do_pilar.blockSignals(False)
        return replace(p, fim_do_pilar=fim)

    def _deste_lado(self) -> lt.Parametros:
        """A viga dos campos, com a ligação dela."""
        t = self.tipo.currentData()
        viga, pilar = self._barras()
        a = buscar_aco(self.aco_chapa.currentData())
        fur = lambda pos: lt.Furacao(self.diametro.currentData(), self.classe.currentText(), posicoes=pos, atrito=self.aperto.currentData())  # noqa: E731
        try:                                                                                # podem ter saído da biblioteca com a janela aberta
            lig.classe(self.classe.currentText())
            fw = lig.fw_do_eletrodo(self.eletrodo.currentData())
            aco = self.aco_chumbador.currentData()
            if self.tipo_chumbador.currentData() != anc.NBR8800:
                aco = anc.aco_do(self.tipo_chumbador.currentData(), aco.nome)
        except ValueError as erro:
            raise lm.LigacaoInvalida(f"{erro}. Escolha outro") from None
        furos, mesa, ancoragem = fur([]), fur([]), None
        if t == lt.BASE:
            xs, ys = _numeros(self.chumbador_x.text(), "Filas na direção da alma"), _numeros(self.chumbador_y.text(), "Filas na direção das mesas")
            d, tipo = self.d_chumbador.currentData(), self.tipo_chumbador.currentData()
            if tipo != anc.NBR8800:
                ancoragem = anc.Ancoragem(tipo, d, aco, self.embutimento.value(), self.fissurado.isChecked(), (self.tau_ucr.value(), self.tau_cr.value()),
                                          self.nrk_p.value(), self.gama_inst.value() if tipo != anc.GANCHO else 1.0,
                                          self.fendilhamento.isChecked())
            furos = lt.Furacao(d, aco.nome, posicoes=[(x, y) for x in sorted(xs) for y in sorted(ys)])
        elif t in lt.SO_BARRAS:
            furos = fur([])
        elif t in (lt.ASSENTO, lt.SOBRE):
            meio, no_pilar = self.gabarito.value() / 2, self.gabarito_mesa.value() / 2
            furos = fur([(x, k * meio) for x in sorted(_numeros(self.colunas.text(), "Filas na viga")) for k in (-1, 1)])
            if self.assento.com_chapas(t, self._apoio()):
                mesa = fur([(k * no_pilar, z) for z in sorted(_numeros(self.mesa_colunas.text(), "Filas entre as chapas de topo")) for k in (-1, 1)])
            if t == lt.ASSENTO and self.assento.parafusos_no_pilar():
                mesa = fur([(k * no_pilar, z) for z in sorted(_numeros(self.mesa_colunas.text(), "Filas no pilar")) for k in (-1, 1)])
        elif t in ce.TIPOS and not self.emenda.tem_parafusos(t):
            furos = fur([])
        elif t != lt.SOLDADA and not self._solda_direta():
            zs = sorted(_ou_padrao(self.alturas, "Furos ao longo da alma" if t == lt.EMENDA_PILAR else "Alturas das filas", 0.0, not self._tem_parafusos()))
            meio = self.gabarito.value() / 2
            ys = (-meio, meio) if t in (lt.TOPO, lt.EMENDA_TOPO, lt.CANTO, *lt.DE_PORTICO) or self.emenda.com_chapas(t) else _ou_padrao(self.colunas, "Colunas", self.folga.value() + 40.0, self._soldadas()["solda_na_viga"])
            furos = fur([(y, z) for z in zs for y in ys])
        if t == lt.CANTONEIRAS:
            no_apoio = sorted(_numeros(self.alturas_apoio.text(), "Filas no apoio")) if self.alturas_apoio.text().strip() and not self._soldadas()["solda_no_apoio"] else zs
            mesa = fur([(k * meio, z) for z in no_apoio for k in (-1, 1)])
        if t == lt.CANTO:
            mesa = replace(fur([]), d=self.d_no.currentData())
        if t == lt.EMENDA_L and self.emenda.nas_abas_livres():
            mesa = fur([(x, self.gabarito_mesa.value()) for x in _numeros(self.mesa_colunas.text(), "Furos na aba da largura")])
        if t == lt.EMENDA_TALAS or self.emenda.nas_mesas(t):
            meio = self.gabarito_mesa.value() / 2
            mesa = fur([(x, y) for x in _numeros(self.mesa_colunas.text(), "Filas nas mesas") for y in sorted({-meio, meio})])         # sem distância entre elas, uma coluna só, no meio
        elif t == lt.CHAPAS_DE_MESA and self.chapas_de_mesa.parafusos_na_mesa():
            meio = self.gabarito_mesa.value() / 2
            mesa = fur([(x, y) for x in _numeros(self.mesa_colunas.text(), "Filas nas mesas") for y in (-meio, meio)])
        apoio, na_alma = self._apoio(), t in (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.CHAPAS_DE_MESA)
        de_mesa = self.chapas_de_mesa
        na_viga = self.na_viga.na_viga(t, apoio, self._dois())
        recorte = lambda w: w.value() if apoio == lt.VIGA and not self.na_viga.frontal(t, apoio) else 0.0  # noqa: E731
        contra = self.contra.contra(t) if self._com_contravento() else None
        if t == lt.CRUZAMENTO:                                # os campos são os da chapa e dos parafusos da ligação
            contra = cv.Contravento(self.t_chapa.value(), furos=fur([]), entre_furos=self.entre_furos.value(), ponta=self.ponta.value(), folga=self.folga.value(), como=self.contra.como.currentData())
        return lt.Parametros(
            contra=contra, assento=self.assento.assento(apoio) if t in (lt.ASSENTO, lt.SOBRE) else None, emenda=self.emenda.modelo(t) if t in ce.TIPOS else None, mesas=de_mesa.mesas(self._dois(), fur) if t == lt.CHAPAS_DE_MESA else None, reforco_pilar_lados=de_mesa.lados.currentData(),
            reforco_pilar=de_mesa.reforco.value() if t in ms.COM_REFORCO and apoio == lt.MESA else 0.0,
            portico=self._portico() if self._e_portico() or self._e_canto() else None, apoio=apoio, dentro=self._entra(), mesa_de_baixo=self._na_de_baixo(), travada=self.travada.isChecked() and self._viga_em_u(), chapa_z=self.chapa_z.value() if na_alma else 0.0, desnivel=self._desnivel(),
            recorte_cima=recorte(self.recorte_cima), recorte_baixo=recorte(self.recorte_baixo), recorte_comprimento=recorte(self.recorte_comprimento),
            recorte_raio=recorte(self.recorte_raio), reforco=self.reforco.value() if self._reforcavel(t) else 0.0, reforco_comprimento=self.reforco_comprimento.value(), chanfro=(self.na_viga if na_viga else self).chanfro.value(), na_viga=na_viga, tipo=t, viga=viga, pilar=pilar, aco_chapa=lm.Aco(a.nome, a.fy, a.fu), t_chapa=self.t_chapa.value(), sobra_sup=self.sobra_sup.value(),
            sobra_inf=self.sobra_inf.value(), sobra_lat=self.sobra_lat.value(), altura_chapa=self.altura_chapa.value(),
            largura_chapa=self.largura_chapa.value(), t_tala=(de_mesa.espessura if t == lt.CHAPAS_DE_MESA else self.t_tala).value(), folga=self.folga.value(),
            solda_mesa=self.perna_mesa.value() / RAIZ2, solda_alma=self.perna_alma.value() / RAIZ2, fw=fw, eletrodo="" if self.eletrodo.currentData() in lig.ELETRODOS else self.eletrodo.currentData(), furos=furos,
            furos_mesa=mesa, enrijecedores=self.enrijecedores.value(),
            placa_x=self.placa_x.value(), placa_y=self.placa_y.value(), **self._soldadas(), embutimento=self.embutimento.value(), bloco_x=self.bloco_x.value(),
            bloco_y=self.bloco_y.value(), bloco_h=self.bloco_h.value(), bloco_dx=self.bloco_dx.value(), bloco_dy=self.bloco_dy.value(), fck=self.fck.value(), argamassa=self.argamassa.value(),
            fim_do_pilar=self._fim_do_pilar(), cortante=self.cortante.currentData(), ancoragem=ancoragem, cone_outro=self._cone_outro(), vizinhas=self.vizinhas if t == lt.BASE else (), nos=self._nos_da_tela(self._linhas_dos_casos()), chave_altura=self.chave_altura.value(), chave_largura=self.chave_largura.value(),
            chave_t=self.chave_t.value(), chave_cruz=self.chave_cruz.isChecked() and t == lt.BASE and self.cortante.currentData() == bp.CHAVE,
            reforcos=self.reforcos.reforcos(t, apoio, self._entra(), self._dois()), diagonais=self._diagonais() if self._com_diagonais() else [], entre_furos=self.entre_furos.value(),
            ponta=self.ponta.value(), no_x=self.no_x.value(), passo_chapa=self.passo_chapa.value() if t == lt.TRELICA else 0.0, cobre=self.cobre.value(), casos=self._casos(), elemento=self.elemento.value(), vao=self.vao.value(),
            uso_do_apoio=self.uso_do_apoio.value() if self._apoio_em_tubo() else 0.0,
            distancia=self.do_no(self.posicao_chapa.currentData()).distancia if self.do_no is not None and self._e_portico() else None,
            **({"n_banzo": self.n_banzo.value(), "gabarito_banzo": self.gabarito_banzo.value(), "banzo_acaba": self._o_banzo_acaba()} if self._banzo_parafusado() else {}))

    def ligacao(self) -> lm.Ligacao:
        g = lt.montar(self.dados())
        g.limite = self.limite.value() / 100
        return g

    def _casos_mudaram(self, *_args) -> None:
        if not self._preenchendo:
            self.casos_de_exemplo = False
            self._entrada_mudou()

    def _entrada_mudou(self, *_args) -> None:
        if self._preenchendo or self._trocando:
            return
        marcar_desatualizado(self.estado)
        self._detalhar_arvore()
        self._espera.start()

    def atualizar_previa(self) -> bool:
        """Redesenha a ligação com os dados de agora; o resultado antigo sai do 3D."""
        self._espera.stop()
        try:
            self.livres.listar(self.dados())
            g = self.ligacao()
            _, _, malha, peca = lm.malhar(g)
        except lm.LigacaoInvalida as erro:
            self._avisar(f"⚠ {_frase(erro)}")
            self._previa_atrasada = True
            self._limpar()
            self.redesenhar()
            self.redesenhada.emit()
            return False
        self._avisar("")
        if self.resultado is not None:
            self._limpar()
        self._malha, self._previa_atrasada = (g, malha.nos, malha.quads, peca), False
        self.redesenhar()
        if self._enquadrar:
            self._enquadrar = False
            if (canto := self.tipo.currentData() == lt.CONTORNO) != self._do_canto:         # a chapa deitada se vê de cima, entre as duas vigas
                self._do_canto, self._de_lado = canto, False
                self.vista.olhar_de(DO_CANTO if canto else None)
            if (alma := self._apoio() == lt.ALMA) != self._de_lado:                          # de frente, a mesa do pilar esconde a ligação na alma
                self._de_lado = alma
                self.vista.girar(22 if alma else -22)
            self.vista.enquadrar()
        self.redesenhada.emit()
        return True

    def documentos_do_detalhe(self) -> list:
        from estructo.aplicacoes import ligacao_metalica_desenho as de
        return [de.documento(self.resultado, self.nome.text().strip(), de.perfis_dos(self.dados()))] if self.resultado is not None else []

    # --- cálculo -----------------------------------------------------------------------------------------------------
    def calcular(self) -> bool:
        from estructo_ui.janelas import em_segundo_plano
        self._espera.stop()
        self.vai_calcular.emit()
        if motivo := self.impede():
            return self._falhou(motivo)
        try:
            g = self.ligacao()
            n = len(g.casos)
            r = em_segundo_plano.executar(
                lambda aviso: lm.calcular(g, avanco=lambda c, f: aviso(int(100 * (g.casos.index(c) + f)), 100 * n, f"{c}: {100 * f:.0f} % da carga")),
                "Analisando a ligação por elementos finitos…", self, titulo="Ligação metálica", com_aviso=True)
        except lm.LigacaoInvalida as erro:
            return self._falhou(_frase(erro))
        self._mostrar(r)
        self.calculada.emit(r)
        return True

    def ajustar(self) -> bool:
        """MET.29c: engrossa o que reprova até a ligação atender. Sem solução, os campos ficam como estavam."""
        from estructo_ui.janelas import em_segundo_plano
        pronto = self.resultado if not self._espera.isActive() else None
        self._espera.stop()
        self.vai_calcular.emit()
        if motivo := self.impede():
            return self._falhou(motivo)
        if self._espera.isActive():                           # o projeto trouxe esforços novos
            self._espera.stop()
            pronto = None

        def rodar(aviso):
            def avanco(n, caso, parte):
                if aviso.cancelar():
                    raise _Cancelado
                aviso(int(100 * (n - 1 + parte)), 100 * aj.RODADAS, f"Análise {n}, {caso}: {100 * parte:.0f} % da carga")
            return aj.ajustar(p, limite, vao, avanco, pronto, self.do_modelo)
        try:
            p, limite, vao = self.dados(), self.limite.value(), self.vao.value()
            a = em_segundo_plano.executar(rodar, "Ajustando a ligação por elementos finitos…", self, titulo="Ligação metálica", com_aviso=True, cancelavel=True)
        except _Cancelado:
            if pronto is None:
                self.atualizar_previa()
            self._avisar("Ajuste cancelado: o detalhe não mudou.")
            return False
        except lm.LigacaoInvalida as erro:
            return self._falhou(_frase(erro))
        if not a.ok:
            if pronto is None:
                self.atualizar_previa()
            self._avisar(f"⚠ Não achei ajuste que atenda, e o detalhe não mudou. {_frase(a.motivo)}")
            return False
        self._escrever_ajuste(a.parametros)
        self.vai_calcular.emit()                              # a entrada do resultado é a que está agora nos campos
        if self._espera.isActive():
            self._espera.stop()
            return self._falhou("os esforços do projeto mudaram durante o ajuste: calcule de novo")
        self._mostrar(a.resultado)
        if a.mudancas:
            _preencher(self.mudancas, [(m.o_que, m.antes, m.depois, m.motivo[:1].upper() + m.motivo[1:]) for m in a.mudancas])
            for i, m in enumerate(a.mudancas):
                self.mudancas.item(i, 3).setToolTip(m.motivo)
            if any(m.o_que.startswith(("Bloco", "Altura do bloco")) for m in a.mudancas):
                self._notas.append((ABA_AJUSTE, NOTA_BLOCO))
            self.abas.setTabVisible(self.abas.indexOf(self.mudancas), True)
            self.abas.setCurrentWidget(self.mudancas)
        self._mostrar_notas()
        self.calculada.emit(a.resultado)
        return True

    def _escrever_ajuste(self, p: lt.Parametros) -> None:
        if p.outra is not None:
            p, self._la = (p.outra, replace(p, outra=None)) if self._no_outro else (replace(p, outra=None), p.outra)
        self._escrever(p)
        self._preenchendo = True
        self.cortante.setCurrentIndex(self.cortante.findData(p.cortante))
        if p.tipo == lt.BASE:                                 # o parabolt trouxe os do catálogo
            self.embutimento.setValue(p.embutimento)
            if p.ancoragem:
                self.aco_chumbador.setCurrentIndex(next(i for i in range(self.aco_chumbador.count()) if self.aco_chumbador.itemData(i).nome == p.ancoragem.aco.nome))
                self.nrk_p.setValue(p.ancoragem.nrk_p)
        self._preenchendo = False
        self._mostrar_chave()
        self._espera.stop()                                   # a prévia apagaria o resultado que vem com o ajuste

    def _falhou(self, motivo: str) -> bool:
        self._avisar(f"⚠ {motivo}")
        self.estado.definir(FALHA, motivo)
        self._limpar()
        self.redesenhar()
        return False

    def _avisar(self, texto: str) -> None:
        self.erro.setText(texto)
        self.erro.setVisible(bool(texto))

    def _limpar(self) -> None:
        self.resultado = None
        self._notas = []
        self._mostrar_notas()
        self.animar_bt.setChecked(False)
        self.diagrama.mostrar(None)
        self.abas.setTabVisible(self.abas.indexOf(self.mudancas), False)
        for t in (self.resumo, *self._tabelas.values(), self.rigidez, self.flambagem, self.mudancas, self.conta):
            t.blockSignals(True)
            t.setRowCount(0)
            t.blockSignals(False)

    def _valor(self, v: float, unidade: str) -> str:
        if not math.isfinite(v):
            return "—"
        if unidade == "kN":
            return f"{un.formatar_numero(un.de_interna(v, 'forca', self.u_f), 2)} {self.u_f}"
        if unidade == "kN·m":
            return f"{un.formatar_numero(un.de_interna(v, 'momento', self.u_m), 2)} {self.u_m}"
        return f"{un.formatar_numero(v, 1 if unidade in ('mm', 'MPa', '°') else 2)} {unidade}".strip()

    def _mostrar(self, r: lm.Resultado) -> None:
        cabiam = self.vista.cabem()
        self._avisar("")
        self.resultado = r
        self.abas.setTabVisible(self.abas.indexOf(self.mudancas), False)
        self.animar_bt.setChecked(False)
        self.carga.blockSignals(True)
        self.carga.setValue(1000)
        self.carga.blockSignals(False)
        self._malha = (r.ligacao, r.nos, r.quads, r.peca_do_elemento)
        # de cada conferência, o caso em que ela mais pesa
        self._por_elemento: dict[tuple[str, str], list[lm.Verificacao]] = {}
        for v in r.verificacoes:
            lista = self._por_elemento.setdefault((v.grupo, v.elemento), [])
            igual = next((k for k, x in enumerate(lista) if x.conferencia.titulo == v.conferencia.titulo), None)
            if igual is None:
                lista.append(v)
            elif v.conferencia.aproveitamento > lista[igual].conferencia.aproveitamento:
                lista[igual] = v
        self.uso = {k: max(_peso(v.conferencia) for v in vs) for k, vs in self._por_elemento.items()}
        self._linhas = {t: sorted((k for k in self._por_elemento if ABA_DO_GRUPO.get(k[0], k[0]) == t), key=lambda k: -self.uso[k])
                        for t in self._tabelas}
        self._tabela_chapas(r)
        self._tabela_parafusos(r)
        self._tabela_soldas(r)
        self._tabelas_da_base()
        self._tabela_rigidez(r)
        self._tabela_flambagem(r)
        self._resumo(r)
        self.caso.blockSignals(True)
        self.caso.clear()
        self.caso.addItems([c.caso for c in r.casos])
        self.caso.blockSignals(False)
        self._listar_modos()
        maximos = r.maximos()
        pior = max(maximos.items(), key=lambda kv: kv[1].conferencia.aproveitamento)
        self.modos.setCurrentIndex(VERIFICACAO)
        self.escolher(pior[1].grupo, pior[1].elemento)
        self.redesenhar()
        if cabiam:                                            # quem tinha aproximado a vista fica onde estava
            QTimer.singleShot(0, self.vista, self.vista.caber)                              # depois que as barras de cima se arrumam
        a = pior[1].conferencia.aproveitamento
        reprovado = max((v for v in r.verificacoes if not v.conferencia.ok), key=lambda v: _peso(v.conferencia), default=None)
        if r.ok:
            texto = f"a ligação atende; {pior[0].lower()} governam com {_pct(a)}"
        elif (menor := min(r.casos, key=lambda c: c.fator)).fator < 1:
            texto = f"a ligação não atende: leva só {_pct(menor.fator)} da carga do caso {menor.caso} ({menor.parada})"
        else:
            texto = f"a ligação não atende: {reprovado.elemento}, {reprovado.conferencia.titulo[0].lower()}{reprovado.conferencia.titulo[1:]}"
        self.estado.definir(ATUALIZADO, texto + f" · {len(r.quads)} elementos", nao_atende=not r.ok)

    def _pior(self, k: tuple[str, str], titulo: str) -> lm.Verificacao:
        return next(v for v in self._por_elemento[k] if v.conferencia.titulo.startswith(titulo))

    def _situacao(self, k: tuple[str, str]) -> str:
        falhas = [v.conferencia for v in self._por_elemento[k] if not v.conferencia.ok]
        pior = max(falhas, key=_peso).titulo if falhas else ""
        return "✓" if not falhas else "✕ " + pior[:1].lower() + pior[1:]

    def _tabela_chapas(self, r: lm.Resultado) -> None:
        linhas, furadas = [], {n for b in r.ligacao.parafusos for n in b.pecas}
        for k in self._linhas[vl.CHAPAS]:
            v = next((v for v in self._por_elemento[k] if v.conferencia.titulo == "Deformação da chapa"), self._por_elemento[k][0])
            ras = next((_pct(x.conferencia.aproveitamento) + ("" if x.caso == v.caso else f" ({x.caso})") for x in self._por_elemento[k]
                        if x.conferencia.titulo in (RASGAMENTO, lm.RASGAMENTO)), "não solta" if k[1] in furadas else "")
            q = {p.simbolo: p.valor for p in v.conferencia.passos}
            if q and "fyd" not in q:                        # a barra que se confere pela norma, sem a malha: a tensão e a resistência da pior
                v = max(self._por_elemento[k], key=lambda x: x.conferencia.aproveitamento)
                linhas.append((k[1], self._valor(next(p.valor for p in v.conferencia.passos if p.simbolo == "t"), "mm")[:-3], self._valor(v.conferencia.rd, "MPa")[:-4], self._valor(v.conferencia.sd, "MPa"),
                               "", "", v.caso, self._situacao(k)))
                continue
            linhas.append((k[1], self._valor(q["t"], "mm")[:-3], self._valor(q["fyd"], "MPa")[:-4], self._valor(q["σvM"], "MPa"),
                           self._valor(v.conferencia.sd, "%"), ras, v.caso, self._situacao(k)) if q else
                          (k[1], "", "", "", "leva " + _pct(v.conferencia.rd / 100), "", v.caso, "✕"))
        self._encher(self.chapas, linhas)

    def _tabela_parafusos(self, r: lm.Resultado) -> None:
        linhas = []
        for k in self._linhas[vl.PARAFUSOS]:
            t, v, c, f = (self._pior(k, x) for x in ("Tração no", "Cisalhamento", "Tração e", "Pressão"))
            linhas.append((k[1], self._valor(t.conferencia.sd, "kN"), self._valor(v.conferencia.sd, "kN"),
                           *(_pct(x.conferencia.aproveitamento) for x in (t, v, c, f)),
                           max((t, v, c, f), key=lambda x: x.conferencia.aproveitamento).caso, self._situacao(k)))
        self._encher(self.parafusos, linhas)

    def _tabela_soldas(self, r: lm.Resultado) -> None:
        linhas = []
        garganta = {s.nome: s.garganta for s in r.ligacao.soldas} | {cv.solda_da_redonda(t.barra): t.ponta.solda for t in r.ligacao.tirantes}
        for k in self._linhas[vl.SOLDAS]:
            v = self._pior(k, "Solda d")
            q = {p.simbolo: p.valor for p in v.conferencia.passos}
            linhas.append((k[1], un.formatar_numero(garganta[k[1]], 1), self._valor(v.conferencia.sd, "kN"),
                           self._valor(q["θ"], "°"), _pct(v.conferencia.aproveitamento), v.caso, self._situacao(k)))
        self._encher(self.soldas, linhas)

    def _tabelas_da_base(self) -> None:
        linhas = []
        for k in self._linhas[vl.CHUMBADORES]:
            t = max((v for v in self._por_elemento[k] if v.conferencia.titulo in ("Tração no chumbador", "Arrancamento")), key=lambda v: v.conferencia.aproveitamento)
            c = next((v for v in self._por_elemento[k] if v.conferencia.titulo.startswith("Cortante")), None)
            linhas.append((k[1], self._valor(t.conferencia.sd, "kN"), self._valor(c.conferencia.sd, "kN") if c else "—", _pct(t.conferencia.aproveitamento),
                           _pct(c.conferencia.aproveitamento) if c else "—", (c if c and c.conferencia.aproveitamento > t.conferencia.aproveitamento else t).caso,
                           self._situacao(k)))
        self._encher(self.chumbadores, linhas)
        linhas = []
        for k in self._linhas[vl.CONCRETO]:
            v = max((v for v in self._por_elemento[k] if not v.conferencia.disposicao), key=lambda v: v.conferencia.aproveitamento)
            c = v.conferencia
            linhas.append((k[1], c.titulo, self._valor(c.sd, c.unidade), self._valor(c.rd, c.unidade), _pct(c.aproveitamento), v.caso, self._situacao(k)))
        self._encher(self.concreto, linhas)

    def _rigido(self, v: float) -> str:
        return un.formatar_numero(un.de_interna(v, "momento", self.u_m), 0) if math.isfinite(v) else "sem giro"

    def _tabela_rigidez(self, r: lm.Resultado) -> None:
        self._rigidezes = sorted(((q.sj_ini / q.rigida if q.medida else math.inf, k, c.caso, q) for k, c in enumerate(r.casos) for q in c.rigidez), key=lambda x: x[:2])
        t = self.rigidez
        t.blockSignals(True)
        _preencher(t, [(f"{q.barra}, {PLANOS[q.plano]}", self._momento(q.momento), un.formatar_numero(1000 * (max(q.giro, 0.0) if q.medida else q.giro), 2),
                        *(self._rigido(v) if q.medida else "—" for v in (q.sj, q.sj_ini)), self._rigido(q.rotulada), self._rigido(q.rigida), q.classe, caso) for _, _, caso, q in self._rigidezes])
        for j, nome in ((3, "Sj"), (4, "Sj,ini")):
            t.horizontalHeaderItem(j).setText(f"{nome}\n({self.u_m}/rad)")
        t.blockSignals(False)
        t.setFixedHeight(min(max(t.rowCount(), 1), 3) * 32 + 54)
        self.diagrama.mostrar(self._rigidezes[0][3] if self._rigidezes and self._rigidezes[0][3].medida else None)

    def _momento(self, v: float) -> str:
        return f"{un.formatar_numero(un.de_interna(v, 'momento', self.u_m), 2)} {self.u_m}"

    def _diagrama_da_linha(self) -> None:
        i = self.rigidez.currentRow()
        if self.resultado is not None and 0 <= i < len(self._rigidezes):
            q = self._rigidezes[i][3]
            self.diagrama.mostrar(q if q.medida else None)

    def _tabela_flambagem(self, r: lm.Resultado) -> None:
        self._modos = sorted(((m.fator, k, j, m) for k, c in enumerate(r.casos) for j, m in enumerate(c.flambagem)), key=lambda x: x[:3])
        self._encher(self.flambagem, [(m.peca, r.casos[k].caso, str(j + 1), un.formatar_numero(a, 1), "✕ flamba" if a < lm.FATOR_MINIMO else
                                       "✓" if a >= lm.FATOR_FOLGADO else "✓ com aviso") for a, k, j, m in self._modos])

    def _modo_da_linha(self) -> None:
        i = self.flambagem.currentRow()
        if self.resultado is not None and 0 <= i < len(self._modos):
            _, k, j, _ = self._modos[i]
            self.caso.setCurrentIndex(k)
            self.modo.setCurrentIndex(j)
            self.ver(FLAMBAGEM)

    def _listar_modos(self) -> None:
        """Os modos do caso escolhido, no seletor da vista «Flambagem»."""
        self.modo.blockSignals(True)
        self.modo.clear()
        if self.resultado is not None:
            self.modo.addItems([f"Modo {j + 1} · fator {un.formatar_numero(m.fator, 1)}" for j, m in
                                enumerate(self.resultado.casos[max(self.caso.currentIndex(), 0)].flambagem)])
        self.modo.blockSignals(False)

    def _encher(self, t: QTableWidget, linhas) -> None:
        t.blockSignals(True)
        _preencher(t, linhas)
        ruim = QColor(tema.tokens()["vermelho"])
        bom = QColor(tema.tokens()["verde_ok"])
        for i in range(t.rowCount()):
            nome = t.item(i, 0).text()
            t.item(i, 0).setText(nome[:1].upper() + nome[1:])
            t.item(i, 0).setToolTip(t.item(i, 0).text())
            item = t.item(i, t.columnCount() - 2)
            item.setToolTip(item.text())
            item = t.item(i, t.columnCount() - 1)
            item.setForeground(bom if item.text().startswith("✓") else ruim)
        t.blockSignals(False)

    def _maior_uso(self, ks) -> str:
        uso = max(self.uso[k] for k in ks)
        return f"{un.formatar_numero(100 * uso, 1)} %" if uso < 10 else "> 999 %"

    def _resumo(self, r: lm.Resultado) -> None:
        """Análise, chapas, parafusos e soldas: o valor que governa, o limite e se passa."""
        n, menor = un.formatar_numero, min(c.fator for c in r.casos)
        linhas = [("Análise", f"{n(100 * menor, 1)} %", "100 % da carga", "✓" if menor >= 1 else "✕")]
        eps = max((v.conferencia.sd for v in r.verificacoes if v.conferencia.titulo == "Deformação da chapa"), default=0.0)
        linhas.append(("Chapas", f"{n(eps, 2)} %", f"{n(100 * r.ligacao.limite, 1)} % de deformação", "✓" if eps <= 100 * r.ligacao.limite else "✕"))
        ras = max((v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == RASGAMENTO), default=0.0)
        if ras:
            linhas.append(("Rasgamento das chapas", f"{n(100 * ras, 1)} %", "100 %", "✓" if ras <= 1 else "✕"))
        if pontas := [v.conferencia for v in r.verificacoes if v.conferencia.titulo == CONTATO and v.conferencia.sd > 0]:                    # MET.14l
            linhas.append((CONTATO, f"{n(100 * max(c.aproveitamento for c in pontas), 1)} %", "100 %", "✓" if all(c.ok for c in pontas) else "✕"))
        if r.ligacao.tirantes:                                # a conta à parte das chapas: a barra, a rosca e o esticador
            das_barras = [v.conferencia for v in r.verificacoes if v.elemento in {t.peca for t in r.ligacao.tirantes} and v.conferencia.titulo != "Deformação da chapa"]
            linhas.append(("Barra redonda e esticador", f"{n(100 * max(c.aproveitamento for c in das_barras), 1)} %", "100 %", "✓" if all(c.ok for c in das_barras) else "✕"))
        if parede := [v.conferencia for v in r.verificacoes if v.conferencia.titulo in (pt.FLEXAO, pt.PUNCAO, pt.ESBELTEZ, pt.MAIS_GROSSO, pt.PROPORCAO, pt.CHAPA_GROSSA)]:
            uso = max(c.aproveitamento for c in parede if not c.disposicao)
            linhas.append(("Parede do banzo ou pilar em tubo", f"{n(100 * uso, 1)} %" if uso < 10 else "> 999 %", "100 %", "✓" if all(c.ok for c in parede) else "✕"))
        for g in (vl.PARAFUSOS, vl.SOLDAS, vl.CHUMBADORES, vl.CONCRETO):
            ks = self._linhas[g]
            if ks:
                falha = any(not v.conferencia.ok for k in ks for v in self._por_elemento[k])
                linhas.append((g if g != vl.CONCRETO else "Concreto e cortante", self._maior_uso(ks), "100 %", "✕" if falha else "✓"))
        if self._modos:
            a = self._modos[0][0]
            linhas.append(("Flambagem das chapas", f"{n(a, 1)} ×" if a < 1000 else "> 999 ×", f"{n(lm.FATOR_MINIMO, 0)} × a carga", "✓" if a >= lm.FATOR_MINIMO else "✕"))
        sem_fator = [c.caso for c in r.casos if not c.flambagem]
        if sem_fator and not self._modos:
            linhas.append(("Flambagem das chapas", "sem fator", f"{n(lm.FATOR_MINIMO, 0)} × a carga", "não calculada"))
        if self._rigidezes:
            q = self._rigidezes[0][3]
            linhas.append((f"Rigidez da ligação ({q.barra.lower()}, {PLANOS[q.plano]})", q.classe, f"rígida desde {self._rigido(q.rigida)} {self.u_m}/rad",
                           f"Sj {self._rigido(q.sj)}" if q.medida else "—"))
        self._encher(self.resumo, linhas)
        if self._rigidezes:
            self.resumo.item(len(linhas) - 1, 3).setForeground(QColor(tema.tokens()["texto"]))                  # informa, não aprova nem reprova
        self.resumo.setFixedHeight(max(5, len(linhas)) * 32 + 44)
        notas = []                                             # (aba em que aparece, texto); sem aba, em todas
        if menor < 1:
            notas.append(("", f"A análise parou em {_pct(menor)} da carga: os valores de chapas, parafusos e soldas são os dessa parcela, não os da carga toda."))
        if self._linhas[vl.SOLDAS]:
            notas.append((vl.SOLDAS, NOTA_SOLDAS))
            if any(s.de.startswith("Aba ") for s in r.ligacao.soldas):
                notas.append((vl.SOLDAS, NOTA_DE_BORDA))
        if ras:
            notas.append((vl.CHAPAS, NOTA_RASGAMENTO))
        if any(b.atrito > 0 for b in r.ligacao.parafusos):
            notas.append((vl.PARAFUSOS, NOTA_ATRITO))
        if self._modos and self._modos[0][0] < lm.FATOR_FOLGADO:
            notas.append(("", NOTA_FLAMBAGEM.format(folga=n(lm.FATOR_FOLGADO, 0))))
        if sem_fator:
            notas.append(("", f"Flambagem não calculada em {', '.join(sem_fator)}: não há chapa comprimida ou alguma peça fica solta sem o contato."))
        if any(not q.medida for *_, q in self._rigidezes):
            em_l = any(q.nome.endswith(lt.ABAS_NA_BASE[0]) for q in r.ligacao.pecas)
            notas.append(("", NOTA_CANTONEIRA if em_l else NOTA_NAO_MEDIDA))
        if self._rigidezes:
            notas.append((ABA_RIGIDEZ, NOTA_RIGIDEZ))
        if self._e_canto():
            notas.append(("", NOTA_CANTO))
        if self._com_barras():
            notas.append(("", NOTA_TRELICA))
        if self.tipo.currentData() == lt.CRUZAMENTO:
            notas.append(("", cx.NOTA_CRUZAMENTO))
        if self._algum_contravento():
            notas.append(("", cx.NOTA_CONTORNO if self.tipo.currentData() == lt.CONTORNO else cx.NOTA_CANTO))
        do_outro = self._la.diagonais if self._dois() else []
        vazias = [f"{d.barra.nome} ({'deste lado' if self._no_outro else 'do outro lado'})" for i, d in enumerate(do_outro) if not any(c[6 + i] for c in self._casos_la)]
        if self._com_diagonais():
            casos = list(self._casos().values())
            vazias += [d.barra.nome for d, *v in zip(self._diagonais(), *(c[-self.barras.rowCount():] for c in casos)) if not any(v)]
        if vazias:
            notas.insert(0, ("", cx.NOTA_SEM_FORCA.format(barras=" e ".join(vazias))))
        if self._com_diagonais() or do_outro:
            todas = [*(self._diagonais() if self._com_diagonais() else []), *do_outro]
            if self._com_tubos():
                notas.append(("", NOTA_TUBO))
            if any(d.pecas == 1 and not d.redonda and d.barra.secao.forma not in lt.TUBOS for d in todas):
                notas.append(("", NOTA_UMA_PECA))
            if any(d.redonda for d in todas):
                notas.append(("", cx.NOTA_REDONDA))
        if self._dois() and not self.mesmo_detalhe:              # na do projeto os esforços já vêm juntos do pórtico
            notas.append(("", NOTA_DOIS_LADOS))
        if self._viga_em_u() and self.tipo.currentData() == lt.CHAPA_SIMPLES:
            notas.append(("", NOTA_U.format(torcao=NOTA_U_TRAVADA if self.travada.isChecked() else NOTA_U_LIVRE)))
        if self.tipo.currentData() in (lt.TOPO, lt.SOLDADA):
            vigas = [(secao(self.viga.currentText()).forma, self.travada.isChecked()), *([(self._la.viga.secao.forma, self._la.travada)] if self._dois() else [])]
            for forma in dict.fromkeys(f for f, _ in vigas):
                if forma == "U":
                    notas.append(("", self._nota_do_u([t for f, t in vigas if f == "U"])))
                elif forma in NOTAS_DE_TOPO:
                    notas.append(("", NOTAS_DE_TOPO[forma]))
        if self._apoio() == lt.VIGA and not self.na_viga.frontal(self.tipo.currentData(), lt.VIGA):
            notas.append(("", NOTA_RECORTE))
            if any(p.nome.startswith(lt.CHAPA_DA_ALMA) for p in r.ligacao.pecas):
                notas.append(("", NOTA_REFORCO))
        if any(b.sobe for b in (self._barras()[0], *([self._la.viga] if self._dois() else [])) if b is not None):
            notas.append(("", NOTA_INCLINADA if self._apoio() == lt.VIGA else NOTA_INCLINADA_NO_PILAR))
        if self._apoio_em_tubo():
            notas.append(("", NOTA_APOIO_EM_TUBO.format(uso=f"{self.uso_do_apoio.value():.0f} %")))
        t = self.tipo.currentData()
        if not self._e_portico() and (self.ponta_viga.count() and t not in lt.SEM_VIGA or self.ponta_pilar.count() and t in COM_PILAR):
            notas.append(("", NOTA_NA_BASE if t == lt.BASE else NOTA_FORA_DO_PORTICO))
        if self._e_portico():
            notas.append(("", NOTA_PORTICO))
            if self.ponta_viga.count() or self.ponta_pilar.count():
                notas.append(("", NOTA_VARIAVEL))
        if self.livres:
            notas.append(("", cl.NOTA))
        if self._e_portico() or self.livres:
            if (n := len(po.soldas_fora_do_filete(r.ligacao))):
                notas.append(("", NOTA_PENETRACAO.format(pecas="as peças de um cordão" if n == 1 else f"as peças de {n} cordões")))
        notas += [("", x) for x in self.assento.notas(self.dados())] if self.tipo.currentData() in (lt.ASSENTO, lt.SOBRE) else []
        notas += [("", x) for x in self.na_viga.notas(self._deste_lado())]
        notas += [("", x) for x in self.emenda.notas(self.dados(), r)] if t in ce.TIPOS else []
        if self._banzo_parafusado():
            notas.append(("", NOTA_BANZO_ACABA if self._o_banzo_acaba() else NOTA_BANZO))
        if self._banzo_t():
            notas.append(("", NOTA_BANZO_T))
        if minimos := lm.abaixo_do_minimo(r.ligacao):
            notas.insert(0, ("", NOTA_MINIMA.format(barras=("; ".join(f"{b} com {self._valor(f, 'kN')}" for b, f in minimos)),
                                                          minima=self._valor(lm.FORCA_MINIMA, "kN") + (" (45 kN)" if self.u_f != "kN" else ""))))
        if barras := [b for n in self.nos for b in n.barras] if r.ligacao.inteiras else []:
            faixa = lambda v: self._valor(v[0], "kN") if len(v) == 1 else f"{self._valor(v[0], 'kN')} a {self._valor(v[-1], 'kN')}"  # noqa: E731
            notas.append(("", NOTA_NO_DO_PE.format(forcas="; ".join(f"{b.nome}, {faixa(sorted({b.forcas.get(c.caso, 0.0) for c in r.casos}))}" for b in barras))))
            if diz := rf.nota_do_no(self.dados(), r.ligacao):
                notas.append(("", diz))
        if r.ligacao.base:
            b = r.ligacao.base
            notas += [("", NOTA_ANCORAGEM), (vl.CHUMBADORES, NOTAS_DA_ANCORAGEM[b.ancoragem.tipo])] if b.ancoragem else [("", NOTA_BASE)]
            if b.ancoragem and b.ancoragem.fissurado and not b.ancoragem.fendilhamento:
                notas.append((vl.CONCRETO, "Fendilhamento não conferido: a armadura do bloco tem de resistir a ele e limitar as fissuras a 0,3 mm."))
            if not (b.ancoragem and b.cortante == bp.ARRUELAS):
                notas.append((vl.CONCRETO, NOTAS_DO_CORTANTE[b.cortante] + (NOTA_CRUZ if b.chave is not None and b.chave.cruz else "")))
        self._notas = notas
        self._mostrar_notas()

    def _mostrar_notas(self, todas: bool = False) -> None:
        """As hipóteses da aba aberta; no memorial, todas. A conta dá lugar ao diagrama e aos modos."""
        aba = self.abas.tabText(self.abas.currentIndex())
        textos = [t for onde, t in self._notas if t and (todas or onde in ("", aba))]
        self.nota.setText(" ".join(textos))
        self.nota.setVisible(bool(textos))
        self.conta.setVisible(todas or aba not in (ABA_RIGIDEZ, ABA_FLAMBAGEM, ABA_AJUSTE))

    def _linha_escolhida(self, tabela: str) -> None:
        i = self._tabelas[tabela].currentRow()
        if self.resultado is not None and 0 <= i < len(self._linhas[tabela]):
            k = self._linhas[tabela][i]
            self.vista.escolher(*k)
            self._conta(k)

    def escolher(self, grupo: str, nome: str) -> None:
        """Peça clicada no 3D: na modelagem, o item da árvore; na verificação, a linha e a conta dela."""
        self.vista.escolher(grupo, nome)
        if self.modos.currentIndex() == MODELAGEM:
            barra = next((p.barra for p in self._malha[0].pecas if p.nome == nome), "") if self._malha else ""
            no_canto = self._algum_contravento() and (grupo != vl.PARAFUSOS or any(x.startswith(lt.CHAPA_DE_NO) for x in self._pecas_do_parafuso(nome)))
            chave = (grupo not in (vl.PARAFUSOS, vl.SOLDAS) and ca.AssentoDaLigacao.da_peca(nome)) or self.contra.da_peca(nome, grupo == vl.PARAFUSOS, no_canto) or (
                     PARAFUSOS if grupo == vl.PARAFUSOS else SOLDAS if grupo == vl.SOLDAS else CHUMBADORES if grupo == vl.CHUMBADORES else
                     CORTANTE if grupo == vl.CHAVE else f"{cl.LIVRE}:{int(nome.split()[2]) - 1}" if nome.startswith(ll.NOME) else cx.SEGUNDA if barra == "Segunda viga" else VIGA if barra == "Banzo" and self._e_canto() else PILAR if barra in ("Pilar", "Banzo", "Viga de apoio", "Pilar de baixo") else
                     VIGA if barra.startswith(("Viga", "Pilar de cima")) or self.tipo.currentData() == lt.EMENDA_L and barra.startswith("Barra") else BARRAS if barra and (self._com_diagonais() or self._algum_contravento()) else ct.TopoNaViga.da_peca(nome) or cm.MesasDaLigacao.da_peca(nome) or cr.ReforcosDaLigacao.da_peca(nome) or ENRIJECEDORES if nome.startswith("Enrijecedor") else RECORTE if nome.startswith(lt.CHAPA_DA_ALMA) else CHAPA)
            if self._dois() and chave not in (PILAR, ENRIJECEDORES) and not chave.startswith(cl.LIVRE) and (nome.startswith("Outro lado: ") or lt.OUTRO in nome or self._parafuso_de_la(nome)) != self._no_outro:
                if grupo != vl.PARAFUSOS or not self._dos_dois(nome):
                    self.trocar_lado(not self._no_outro)
            if nome and chave in self._itens:
                self.escolher_item(chave)
            return
        if self.resultado is None or (grupo, nome) not in self._por_elemento:
            return
        aba = ABA_DO_GRUPO.get(grupo, grupo)
        t, i = self._tabelas[aba], self._linhas[aba].index((grupo, nome))
        self.abas.setCurrentWidget(t)
        t.blockSignals(True)
        t.selectRow(i)
        t.scrollToItem(t.item(i, 0))
        t.blockSignals(False)
        self._conta((grupo, nome))

    def _pecas_do_parafuso(self, nome: str) -> tuple[str, ...]:
        return next((b.pecas for b in self._malha[0].parafusos if b.nome == nome), ()) if self._malha else ()

    def _parafuso_de_la(self, nome: str) -> bool:
        return any(lt.OUTRO in p for p in self._pecas_do_parafuso(nome))

    def _dos_dois(self, nome: str) -> bool:
        """O parafuso que atravessa as chapas dos dois lados é de qualquer um deles."""
        p = self._pecas_do_parafuso(nome)
        return len(p) > 2 and lt.OUTRO in p[-1] and lt.OUTRO not in p[0]

    def _descrever_a_outra(self) -> str:
        """No memorial, a viga que não está nos campos, em texto."""
        p, n = self._la, un.formatar_numero
        t = [f"{'Viga deste lado' if self._no_outro else 'Viga do outro lado'}: {p.viga.secao.nome}, {p.viga.aco.nome}."]
        if q := p.portico:
            t.append(f"Inclinação de {n(100 * math.tan(math.radians(q.angulo)), 1)} %." + ("" if q.misula == po.NENHUMA else
                     f" Mísula de {n(q.misula_h, 0)} × {n(q.misula_l, 0)} mm, {po.LADOS_DA_MISULA[q.misula_lado].lower()}."))
        if p.viga.sobe:
            t.append(f"Inclinação de {n(100 * p.viga.sobe, 1)} %.")
        if p.tipo == lt.CANTONEIRAS and p.solda_na_viga:
            t.append(f"Cantoneiras de {n(p.t_chapa, 1)} mm, {p.aco_chapa.nome}, soldadas na viga.")
        elif p.tipo != lt.SOLDADA and (q is None or q.parafusada):
            dela = p.furos
            t.append(f"Chapas de {n(p.t_chapa, 1)} mm, {p.aco_chapa.nome}. {len(dela.posicoes)} parafusos {self._bitola(dela.d)} {dela.classe}"
                     f"{' na alma da viga' if p.tipo == lt.CANTONEIRAS else ''}, em alturas de {_lista(sorted({z for _, z in dela.posicoes}, reverse=True))} mm.")
        if p.tipo == lt.CANTONEIRAS:
            t.append("Soldadas no apoio, na ponta da aba." if p.solda_no_apoio else f"{len(p.furos_mesa.posicoes)} parafusos {self._bitola(p.furos_mesa.d)} no apoio.")
        if p.tipo != lt.CANTONEIRAS or p.solda_na_viga or p.solda_no_apoio:
            t.append(f"Soldas com perna de {n(p.solda_alma * RAIZ2, 1)} mm" + (f" na alma e {n(p.solda_mesa * RAIZ2, 1)} mm nas mesas." if p.tipo in (lt.TOPO, lt.SOLDADA, lt.CHAPAS_DE_MESA, lt.JOELHO) else "."))
        for texto in (self.chapas_de_mesa.descrever(p).strip(), self.reforcos.descrever(p), self.na_viga.descrever(p)):
            t += [texto] if texto else []
        if p.contra is not None:
            t.append(self.contra.descrever_o_outro(p))
        if p.vao:
            t.append(f"Vão de {n(p.vao, 2)} m.")
        if p.desnivel:
            t.append(f"Desnível do topo: {n(p.desnivel, 0)} mm.")
        for nome, v in zip(self._casos(), self._casos_la):
            t.append(f"{nome}: " + "; ".join(f"{e} = {n(un.de_interna(x, 'forca' if e[0] in 'NV' else 'momento', self.u_f if e[0] in 'NV' else self.u_m), 2)} "
                                             f"{self.u_f if e[0] in 'NV' else self.u_m}" for e, x in zip([*ESFORCOS, *(f"N {d.barra.nome}" for d in p.diagonais)], v) if x) + ".")
        return " ".join(t)

    def _lados_do_memorial(self) -> tuple[QWidget, QWidget]:
        """Todas as propriedades à vista e as contas que governam; a tela volta ao item escolhido logo depois."""
        for k, sec in self.secoes.items():
            sec.setVisible(k in self._itens)                  # os livres vão em texto: são vários para um formulário
        self.nota_outra.setText("\n".join(t for t in (self._descrever_a_outra() if self._dois() else "", self.contra.descrever(self._deste_lado()) if self._com_contravento() else "", self.livres.descrever()) if t))
        self.nota_outra.setVisible(bool(self.nota_outra.text()))
        self._contas_que_governam()
        self._mostrar_notas(todas=True)

        def voltar() -> None:
            self._item_escolhido(self.arvore.currentItem())
            self.nota_outra.hide()
            self._mostrar_notas()
        QTimer.singleShot(0, voltar)
        return self.modos.widget(MODELAGEM), self.pagina_verificacao

    def _contas_que_governam(self) -> None:
        """No memorial, a conta da verificação que governa em cada grupo e a do rasgamento."""
        contas = list(self.resultado.maximos().values())
        ras = [v for v in self.resultado.verificacoes if v.conferencia.titulo == RASGAMENTO]
        if ras and all(v.conferencia.titulo != RASGAMENTO for v in contas):
            contas.append(max(ras, key=lambda v: v.conferencia.aproveitamento))
        self._escrever_contas(contas)

    def _conta(self, k: tuple[str, str]) -> None:
        self._escrever_contas(sorted(self._por_elemento[k], key=lambda v: -_peso(v.conferencia)))

    def _escrever_contas(self, verificacoes: list[lm.Verificacao]) -> None:
        linhas, titulos = [], []
        for v in verificacoes:
            c = v.conferencia
            titulos.append(len(linhas))
            linhas.append((f"{v.elemento} · {c.titulo}" + (f" ({v.caso})" if v.caso else ""), "Solicitante" if c.maximo else "Medida",
                           self._valor(c.sd, c.unidade), c.item))
            linhas += [("", q.simbolo, self._valor(q.valor, q.unidade), q.item) for q in c.passos]
            linhas.append(("", "Resistente" if c.unidade == "kN" or (c.unidade == "MPa" and c.maximo) else "Limite", self._valor(c.rd, c.unidade), ""))
            linhas.append(("", "Aproveitamento" if c.maximo else "Limite ÷ medida", _pct(c.aproveitamento), "✓" if c.ok else "✕"))
        _preencher(self.conta, linhas)
        for i in titulos:
            fonte = self.conta.font()
            fonte.setBold(True)
            self.conta.item(i, 0).setFont(fonte)

    # --- 3D ----------------------------------------------------------------------------------------------------------
    def redesenhar(self) -> None:
        if self._malha is None:
            return
        g, nos, quads, peca = self._malha
        r = self.resultado if self.modos.currentIndex() == VERIFICACAO else None
        c = r.casos[max(self.caso.currentIndex(), 0)] if r is not None else None
        qual = self.qual
        self.barra_resultados.setVisible(r is not None)
        parte = self.carga.value() / 1000
        e = None if c is None else c.na_carga(parte * c.fator)
        escala = 0.0
        if c is not None and self.deformada.currentData() != NENHUMA:
            maior = max(float(np.linalg.norm(c.u[:, :3], axis=1).max()), 1e-9)
            escala = 1.0 if self.deformada.currentData() == REAL else max(1.0, float((nos.max(axis=0) - nos.min(axis=0)).max()) / 12 / maior)
        u, flamba = None if e is None else e.u, c is not None and qual == FLAMBAGEM and bool(c.flambagem)
        self.modo.setVisible(flamba)
        self.deformada.setEnabled(not flamba)
        self.carga.setEnabled(not flamba)
        self.texto_carga.setText("" if c is None or flamba else f"Carga: {_pct(e.fator)}" + (" (o máximo)" if c.fator < 1 and parte == 1 else ""))
        if flamba:
            u = self._onda * c.flambagem[max(self.modo.currentIndex(), 0)].forma
            escala = float((nos.max(axis=0) - nos.min(axis=0)).max()) / 12
        if self._pontas is None or self._pontas[0] is not g:
            self._pontas = g, {b.nome: lm.pontas_do_parafuso(g, b) for b in g.parafusos}
        lista = vl.corpos(g, nos, quads, peca, u, escala, self._pontas[1])
        uso = campo = maximo = None
        titulo = ""
        if c is not None and qual == USO:
            uso, grupo = dict(self.uso), self.uso.get((vl.CONCRETO, anc.ELEMENTO))
            if grupo is not None:                                                           # a ruptura do concreto aparece nos chumbadores que a provocam
                uso |= {(vl.CHUMBADORES, k): max(uso[vl.CHUMBADORES, k], grupo) for k, (ft, _) in c.base.chumbadores.items()
                        if ft > anc.NULA or g.base.cortante == bp.ARRUELAS}
        elif c is not None and qual == DESLOCAMENTO:                                        # a escala de cores é a da carga toda, em todas as parcelas
            v, maximo = 1000 * np.linalg.norm(e.u[:, :3], axis=1), 1000 * float(np.linalg.norm(c.u[:, :3], axis=1).max())
            campo, titulo = {p.nome: v for p in g.pecas}, "mm"
        elif flamba:
            campo, titulo, maximo = {p.nome: np.linalg.norm(u[:, :3], axis=1) for p in g.pecas}, "", 1.0
        elif c is not None and qual == PRESSAO and c.base is not None:
            pe = vl.corpo_da_pressao(g, nos, quads, peca)
            lista = [x for x in lista if x.grupo in (vl.CONCRETO, vl.CHUMBADORES, vl.CHAVE)] + [pe]
            campo, titulo, maximo = {pe.nome: e.pressao}, "MPa", max(float(c.base.pressao.max()), 1e-6)
        elif c is not None and qual != FLAMBAGEM:
            v, titulo = (e.von_mises, "MPa") if qual == VON_MISES else (100 * e.deformacao, "%")
            nas_pecas = lambda q: vl.valores_nos_nos(len(nos), quads, peca, q)  # noqa: E731
            maximo = 100 * g.limite if qual == DEFORMACAO else max(float(x.max()) for x in nas_pecas(c.von_mises).values())
            campo = {g.pecas[i].nome: x for i, x in nas_pecas(v).items()}
        self._mostrar_cargas(c, c.na_carga(1.0) if flamba else e, None if flamba else u, escala, c is None or qual != PRESSAO)
        self.vista.mostrar(lista, uso, campo, titulo, self.ver_malha.isChecked() and r is not None, maximo)
        com_forcas = c is not None and self.ver_forcas.isChecked()
        self.vista.escrever({k: f"{k}: " + self._valor(t, "kN") for k, t in e.tracoes.items()} if com_forcas else {})

    # --- animação ----------------------------------------------------------------------------------------------------
    def _animar(self, sim: bool) -> None:
        """De zero à carga que a ligação leva, em repetição; o modo de flambagem oscila."""
        self.animar_bt.setText("❚❚ Parar" if sim else "▶ Animar")
        if not sim:
            self._relogio.stop()
            self._onda = 1.0
            self.redesenhar()
            return
        if self.resultado is None:
            self.animar_bt.setChecked(False)
            return
        self._preparar_animacao()
        self._inicio = time.perf_counter()
        self._relogio.start()

    def _preparar_animacao(self) -> None:
        if self.qual == USO:                                                                # o aproveitamento é um só, o do fim
            self.ver(VON_MISES)
        if self.qual != FLAMBAGEM and self.deformada.currentData() == NENHUMA:
            self.deformada.setCurrentIndex(self.deformada.findData(AMPLIADA))

    def _quadro(self) -> None:
        self._no_instante(time.perf_counter() - self._inicio)

    def _no_instante(self, t: float) -> None:
        if self.qual == FLAMBAGEM:
            self._onda = math.sin(2 * math.pi * t / OSCILACAO)
            self.redesenhar()
        else:
            self._onda = 1.0
            v = round(1000 * min(t % (SUBIDA + PARADA) / SUBIDA, 1.0))
            if v != self.carga.value():
                self.carga.setValue(v)

    def salvar_animacao(self, caminho: str = "") -> str:
        """Grava um ciclo num GIF; devolve o caminho, ou vazio se a pessoa desistir."""
        from PIL import Image
        if self.resultado is None:
            return ""
        self.animar_bt.setChecked(False)
        if not caminho:
            nome = f"{self.nome.text().strip() or 'ligacao'}-animacao.gif"
            caminho = QFileDialog.getSaveFileName(self, "Salvar animação", nome, "Animação (*.gif)")[0]
        if not caminho:
            return ""
        caminho = caminho if caminho.lower().endswith(".gif") else caminho + ".gif"
        self._preparar_animacao()
        antes, ciclo = self.carga.value(), OSCILACAO if self.qual == FLAMBAGEM else SUBIDA
        n = QUADROS if ciclo == SUBIDA else QUADROS // 2
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            quadros = []
            for k in range(n + 1 if ciclo == SUBIDA else n):
                self._no_instante(ciclo * k / n * (1 - 1e-9))
                quadros.append(self._foto())
            paleta = _paleta(quadros[-1] if ciclo == SUBIDA else quadros[n // 4])
            quadros = [q.quantize(palette=paleta, dither=Image.Dither.NONE) for q in quadros]
            tempo = [round(1000 * ciclo / n)] * len(quadros)
            if ciclo == SUBIDA:
                tempo[-1] = round(1000 * PARADA)
            quadros[0].save(caminho, save_all=True, append_images=quadros[1:], duration=tempo, loop=0, optimize=False)
        except OSError as erro:
            self._avisar(f"⚠ Não foi possível salvar a animação: {erro}")
            return ""
        finally:
            QApplication.restoreOverrideCursor()
            self._onda = 1.0
            self.carga.setValue(antes)
            self.redesenhar()
        return caminho

    def _foto(self):
        """O 3D de agora com a parcela da carga escrita."""
        from PIL import Image
        q = self.vista.imagem().scaledToWidth(LARGURA_GIF, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGB888)
        p = QPainter(q)
        fonte = QFont(self.font())
        fonte.setPixelSize(20)
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(QColor(26, 33, 43))
        p.drawText(16, 32, self.texto_carga.text() or self.modo.currentText())
        p.end()
        a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine())[:, :3 * q.width()].reshape(q.height(), q.width(), 3)
        return Image.fromarray(a.copy())

    def ver(self, qual: str) -> None:
        self.qual = qual
        self.botoes_vista[qual].setChecked(True)
        self.redesenhar()

    def hideEvent(self, evento) -> None:                        # noqa: N802 (nome do Qt)
        self.animar_bt.setChecked(False)
        super().hideEvent(evento)

    def closeEvent(self, evento) -> None:                       # noqa: N802 (nome do Qt)
        if not self.pode_fechar():
            evento.ignore()
            return
        self._espera.stop()
        self.vista.encerrar()
        super().closeEvent(evento)

    def _soltar_dados(self) -> None:
        """A janela apagada pelo Qt ainda espera a coleta completa do Python, que pode demorar: a malha e o resultado não esperam."""
        self.resultado = self._malha = self._pontas = None
        self.vista.lista, self.vista._clicaveis = [], []  # noqa: SLF001


class _Cancelado(Exception):
    pass


class FiguraDaLigacao(QWidget):
    """O lugar da vista 3D no memorial; na tela não ocupa espaço."""

    def __init__(self, vista: vl.VistaLigacao) -> None:
        super().__init__()
        self.vista = vista
        self.setFixedHeight(0)

    def imagem_do_memorial(self, w: int, h: int):
        return self.vista.imagem_do_memorial(w, h)


def _paleta(quadro):
    """As 256 cores do quadro mais deformado, com as da escala à direita em peso igual ao do resto: a mesma cor vale o mesmo em todos os quadros."""
    from PIL import Image
    w, h = quadro.size
    soma = Image.new("RGB", (2 * w, h))
    soma.paste(quadro, (0, 0))
    soma.paste(quadro.crop((int(0.925 * w), 0, int(0.945 * w), h)).resize((w, h), Image.Resampling.NEAREST), (w, 0))
    return soma.quantize(256)


def _peso(c: lig.Conferencia) -> float:
    """O aproveitamento, sem as medidas mínimas que passam: 88 % da perna mínima não é aproveitamento."""
    return -1.0 if c.disposicao and c.ok else c.aproveitamento


VIGA_I_OU_T = "I ou T"


def _forma(pecas: str) -> str:
    """De «2 L» ou «1 TR deitado», a forma do perfil."""
    return pecas.split()[1] if " " in pecas else ""


def _nomes_dos_perfis(forma: str) -> list[str]:
    if forma == "Ø":
        return cv.nomes_das_redondas()
    """`forma`: uma só ou as que a placa de base aceita («ILU»)."""
    if forma in ("ILU", PILAR_EMENDADO):
        return [nome for f in forma for nome in _nomes_dos_perfis(f)]
    if forma in lt.TUBOS:
        return [p.nome for p in pf.catalogo().values() if p.forma == forma]
    familias = {"I": (i := (pf.W_HP, *pf.SOLDADO.values(), pf.I_MONO)), VIGA_I_OU_T: (*i, pf.T_LAMINADO, pf.T_SOLDADO), "T": (pf.T_LAMINADO, pf.T_SOLDADO), "L": (pf.CANTONEIRA,), "U": (pf.U_LAMINADO, pf.U_DOBRADO)}[forma]
    return [p.nome for p in pf.oferecidos(familias)]


def _frase(erro: Exception) -> str:
    t = str(erro)
    return t[:1].upper() + t[1:] + ("" if t.endswith(".") else ".")
