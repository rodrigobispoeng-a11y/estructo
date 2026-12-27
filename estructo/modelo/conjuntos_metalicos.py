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
import re
from collections import Counter
from dataclasses import dataclass, field

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import trelicas_cobertura as tr
from estructo.modelo.elementos import _novo_id
from estructo.modelo.pecas_soldadas import GRADES

Ponto3 = tuple[float, float, float]
TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR = ("Tesoura", "Terças", "Contraventamento da cobertura", "Contraventamento vertical",
                                               "Pilar treliçado")
CORRENTES, FECHAMENTO, MAOS = "Linhas de corrente", "Fechamento", "Mãos-francesas"
ESCADA, GUARDA_CORPO = "Escada", "Guarda-corpo"             # AS.5, geometria em `macros_escada` e `macros_guarda_corpo`
MARINHEIRO = "Escada marinheiro"                            # AS.10, em `macros_marinheiro`
HELICOIDAL = "Escada helicoidal"                            # AS.10b, em `macros_helicoidal`
TIPOS = (TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR, CORRENTES, FECHAMENTO, MAOS, ESCADA, GUARDA_CORPO, MARINHEIRO, HELICOIDAL)
PREFIXOS = {TESOURA: "TS", TERCAS: "TR", COBERTURA: "CC", VERTICAL: "CV", PILAR: "PT", CORRENTES: "LC", FECHAMENTO: "FE", MAOS: "MF",
            ESCADA: "ES", GUARDA_CORPO: "GC", MARINHEIRO: "EM", HELICOIDAL: "EH"}
POR_BARRAS = (TERCAS, COBERTURA, CORRENTES, MAOS, GUARDA_CORPO)         # apoiam-se em barras escolhidas, não em pontos
POR_CANTOS = (VERTICAL, FECHAMENTO)           # os quatro cantos do painel
ENCOSTAM = (CORRENTES, FECHAMENTO, MAOS)      # refazem-se por último, quando muda de lugar uma barra em que encostam
APOIAM = ("Viga de cobertura", "Banzo", "Barra")          # funções das barras que recebem terça
MAXIMO_DE_BARRAS = 5000
PERTO = 0.02                                  # m: o mesmo ponto
PERTO_DA_BASE = 0.05       # m: o pé do pilar treliçado a até isto do nível mais baixo é base
MINIMA = 0.05                                 # m: altura em que os dois banzos já se encontraram

DUAS_AGUAS, UMA_AGUA, PARALELOS, ARCO = "Duas águas", "Uma água", "Banzos paralelos", "Arco"
CONTORNOS = {DUAS_AGUAS: tr.DUAS_AGUAS, UMA_AGUA: tr.UMA_AGUA, PARALELOS: tr.PARALELOS, ARCO: tr.ARCO}
ALMAS = tuple(dict.fromkeys(alma for alma, _c in tr.TIPOS.values()))
ENGASTADO, SEM_MONTANTE = "Engastado embaixo", "Sem montante"
RETO, PARALELO = "Reto", "Paralelo ao superior"
NOS, ESPACAMENTO = "Nos nós da treliça", "Por espaçamento"
X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO = "X só à tração", "X à tração e à compressão", "Diagonal simples", "V invertido"
TODOS, EXTREMOS, LISTA = "Todos", "Primeiro e último", "Escolher"
ZIGUE, MONTANTES, TRAVESSAS = "Zigue-zague", "Travessas e diagonais", "Só travessas"
NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA = "Junto à cumeeira", "Na cumeeira e no beiral", "Sem inclinadas"
DOIS_LADOS, UM_LADO = "Dos dois lados", "De um lado só"
PELOS_PONTOS, PELO_PISO = "Pelos dois pontos", "Pelo piso do degrau"
ATE_O_PONTO, PELA_ALTURA = "Até o segundo ponto", "Uma altura dada"
AUTOMATICO, SEM_PATAMAR = "Automático", "Sem patamar"
NO_CENTRO, NA_ESQUERDA, NA_DIREITA = "No centro", "À esquerda da escada", "À direita da escada"
DE_CHAPA, DE_GRADE = "Chapa", "Grade"
PARAFUSADO, SOLDADO = "Parafusado", "Soldado"
CHUMBADO, SEM_CHAPA = "Placa chumbada", "Sem placa"
TRAVESSAS_, BALAUSTRES, ABERTO = "Travessas", "Balaústres", "Aberto"
EM_CIMA, COM_PLACA = "Soldado em cima", "Placa parafusada"
NA_ESCADA, SEM_CORRIMAO = "Nas longarinas de escada", "Sem"
A_DIREITA, A_ESQUERDA, NA_FRENTE, ATRAS = "À direita da linha", "À esquerda da linha", "Na frente da vista", "Atrás da vista"
NA_PAREDE, NO_PERFIL, COM_GAIOLA, SEM_GAIOLA = "Na parede", "No perfil", "Com gaiola", "Sem gaiola"
CONCRETO, ALVENARIA = "Concreto", "Alvenaria"
CENTRO, BANZO_1, BANZO_2 = "No centro", "No primeiro banzo", "No segundo banzo"
ANTI_HORARIO, HORARIO = "No sentido anti-horário", "No sentido horário"
LIVRE, PRESO = "Livre", "Preso de lado no piso de cima"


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
    eixos: tuple = ()                         # os eixos x e y da planta levados pelos giros e espelhos desde o lançamento; vazio: nenhum (D-4242)
    revisao: int = 0
    id: str = field(default_factory=_novo_id)
    # AS.5: como nas ligações (MET.28), o que a macro cria além das barras e o que ela muda nelas
    criadas: dict[str, str] = field(default_factory=dict)    # chave na macro → id da chapa, do grupo de parafusos ou da solda
    cortes: list = field(default_factory=list)               # [(barra, A, B, n)]
    recortes: list = field(default_factory=list)             # sempre vazia: o par de `LigacaoMetalica`
    desvios: list = field(default_factory=list)              # [(barra, ponta 0 ou 1, vetor)]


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
    se: tuple[tuple[str, tuple], ...] = ()    # só vale com estes valores nos outros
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
        Parametro("apoio", "Apoio", "Biapoiadas", opcoes=("Biapoiadas", "Contínuas")),
        _medida("balanco", "Balanço nas pontas", 0.0, maximo=10.0, ajuda="Além do primeiro e do último pórtico."),
        _perfil("perfil", "Terça", "Ue 200 × 75 × 25 × 2,65"),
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
        Parametro("degrau", "Piso", DE_CHAPA, opcoes=(DE_CHAPA, DE_GRADE), grupo="Degraus"),
        Parametro("espessura", "Espessura das chapas", 4.75, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Degraus"),
        Parametro("grade", "Grade", "25 × 5 / 30 × 100", grupo="Degraus", se=(("degrau", (DE_GRADE,)),), opcoes=GRADES,
                  ajuda="Barra portante / passo das portantes × passo das barras de ligação, em mm."),
        Parametro("frente", "Altura da frente", 75.0, "comprimento_armadura", minimo=20.0, maximo=150.0, casas=0, grupo="Degraus",
                  ajuda="As duas chapas em pé que enrijecem o degrau. Sobe sozinha se o parafuso não couber por baixo do piso, e na grade é de 70 mm ou mais."),
        _medida("bocel", "Bocel", 0.015, 0.0, 0.05, casas=3, grupo="Degraus"),
        Parametro("prender", "Preso à longarina", PARAFUSADO, opcoes=(PARAFUSADO, SOLDADO), grupo="Degraus"),
        Parametro("t_lateral", "Chapa lateral", 8.0, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2, grupo="Degraus",
                  se=(("prender", (PARAFUSADO,)),)),
        Parametro("diametro", "Parafusos", '1/2"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Degraus", se=(("prender", (PARAFUSADO,)),)),
        Parametro("travam", "Travam a longarina", True, grupo="Degraus", ajuda="Na verificação, a longarina flamba de lado entre degraus. Sem "
                  "isto, ela flamba no lance inteiro."),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Degraus"),
        _perfil("longarina", "Longarinas", 'U 12" × 30,80'), _perfil("travessa", "Travessas do patamar", "U 75 × 40 × 3,00"),
        _medida("vao_piso", "Travessas a cada até", 0.60, 0.20, 2.0, ajuda="No patamar.", grupo="Perfis"),
        Parametro("pe", "Pé", CHUMBADO, opcoes=(CHUMBADO, SEM_CHAPA), grupo="Pé e topo"),
        Parametro("t_pe", "Placa do pé", 12.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Pé e topo", se=(("pe", (CHUMBADO,)),)),
        Parametro("graute", "Graute", 25.0, "comprimento_armadura", minimo=0.0, maximo=100.0, casas=0, grupo="Pé e topo", se=(("pe", (CHUMBADO,)),)),
        Parametro("chumbador", "Chumbadores", '1/2"', opcoes=('3/8"', '1/2"', '5/8"', '3/4"'), grupo="Pé e topo"),
        Parametro("t_topo", "Chapa do topo", 9.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Pé e topo",
                  ajuda="Na viga de aço, soldada na alma dela; na de concreto, chumbada na face."),
        Parametro("parafuso_topo", "Parafusos do topo", '5/8"', opcoes=('1/2"', '5/8"', '3/4"'), grupo="Pé e topo"),
        Parametro("permanente", "Além do peso próprio", 0.0, "pressao", grupo="Carga nos degraus", minimo=0.0, maximo=50.0, casas=3),
        Parametro("variavel", "Sobrecarga", 3.0, "pressao", grupo="Carga nos degraus", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área em planta. NBR 6120: 3,0 kN/m² com acesso público e 2,5 sem.")),
    GUARDA_CORPO: (
        _medida("altura", "Altura", 1.10, 0.50, 3.0, ajuda="Do piso, ou da borda dos degraus na vertical, ao topo do corrimão."),
        _medida("vao_poste", "Montantes a cada até", 1.20, 0.30, 3.0),
        _medida("vao_escada", "Na escada, a cada até", 0.80, 0.30, 3.0, ajuda="Na inclinação. A mesa da longarina em U costuma limitar o vão."),
        _medida("ponta", "Da ponta ao montante", 0.10, 0.03, 2.0),
        Parametro("fechar", "Fechamento", TRAVESSAS_, opcoes=(TRAVESSAS_, BALAUSTRES, ABERTO)),
        _medida("livre", "Vão livre até", 0.11, 0.05, 1.0, casas=3, se=(("fechar", (TRAVESSAS_, BALAUSTRES)),),
                ajuda="Entre as peças do fechamento. Aberto fica só o corrimão."),
        Parametro("rodape", "Altura do rodapé", 100.0, "comprimento_armadura", minimo=0.0, maximo=300.0, casas=0, ajuda="Zero não põe."),
        Parametro("t_rodape", "Chapa do rodapé", 4.75, "comprimento_armadura", minimo=3.0, maximo=25.0, casas=2),
        Parametro("lado", "Lado de quem usa", "À esquerda", opcoes=("À esquerda", "À direita"), ajuda="O do rodapé. De quem anda do começo ao fim da peça. Na escada "
                  "da macro, é sempre o de dentro."),
        Parametro("corrimao_baixo", "Corrimão mais baixo", NA_ESCADA, opcoes=(NA_ESCADA, SEM_CORRIMAO), ajuda="O que se segura ao subir, por dentro do guarda-corpo."),
        _medida("altura_baixo", "Altura dele", 0.92, 0.60, 1.00, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="NBR 9050: 0,92 m; saída de emergência: de 0,80 a 0,92 m."),
        Parametro("corrimao_70", "Outro a 0,70 m", True, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="A segunda altura da NBR 9050 para escadas."),
        _medida("alem", "Passar do fim da escada", 0.30, 0.0, 1.0, se=(("corrimao_baixo", (NA_ESCADA,)),), ajuda="Em nível, no pé e no topo. NBR 9050: 0,30 m."),
        _medida("desvio", "Afastar do eixo do apoio", 0.0, -2.0, 2.0, casas=3, ajuda="Positivo leva o montante para a esquerda."),
        Parametro("piso_segura", "O piso segura a viga", False, ajuda="Laje, steel deck ou grade presa na viga de apoio, que não a deixa girar. Sem isto, a "
                  "viga leva sozinha a flexão de lado e a torção da força no corrimão."),
        _perfil("corrimao", "Corrimão", "TC 42,20 × 3,00"), _perfil("montante", "Montantes", "TQ 50 × 3,00"),
        _perfil("travessa", "Travessas", "TC 33,70 × 2,00"),
        Parametro("fixacao", "No aço", COM_PLACA, opcoes=(COM_PLACA, EM_CIMA), grupo="Fixação", ajuda="Na viga de concreto é sempre placa chumbada."),
        Parametro("t_placa", "Espessura da placa", 12.5, "comprimento_armadura", minimo=4.75, maximo=50.0, casas=2, grupo="Fixação"),
        Parametro("perna", "Perna da solda do montante", 5.0, "comprimento_armadura", minimo=3.0, maximo=16.0, casas=1, grupo="Fixação"),
        Parametro("diametro", "Parafusos e chumbadores", '1/2"', opcoes=('3/8"', '1/2"', '5/8"'), grupo="Fixação"),
        Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588"), grupo="Fixação"),
        Parametro("horizontal", "Força no corrimão", 1.0, "forca_por_comprimento", grupo="Verificação", minimo=0.0, maximo=10.0,
                  ajuda="NBR 6120, Tabela 12: 1,0 kN/m em escadas; 2,0 e 3,0 em áreas de público; 0,4 em passarela de inspeção.")),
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


def padroes(tipo: str) -> dict:
    return {p.chave: p.padrao for p in PARAMETROS[tipo]}


def opcoes(tipo: str, chave: str, valores: dict) -> tuple[str, ...]:
    """As opções do parâmetro com os outros valores de agora."""
    p = next(p for p in PARAMETROS[tipo] if p.chave == chave)
    if (tipo, chave) == (TESOURA, "trelicado"):
        return tuple(a for a, c in tr.TIPOS.values() if c == CONTORNOS.get(valores.get("contorno")))
    return p.opcoes


def valendo(tipo: str, valores: dict) -> set[str]:
    """As chaves que contam com os valores de agora."""
    return {p.chave for p in PARAMETROS[tipo] if all(valores.get(c) in ok for c, ok in p.se)}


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
        if p.perfil and catalogo()[x].alturas:
            raise ConjuntoInvalido(f"{p.rotulo}: o perfil de altura variável se lança como barra, fora das macros")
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
        self.apoios: list[str] | None = None  # AS.10: os perfis que a macro achou sozinha, um por fixação; ficam em `ConjuntoMetalico.base`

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
                if nome == "BI" and not deitada and perfil.startswith("2L"):          # AS.4a: as costas para dentro da tesoura, como no de cima
                    saida[f"{r}{nome}{k}"].angulo = math.pi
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
    """O contorno de cada banzo na planta; os dois, no de dupla cantoneira."""
    from estructo.modelo.perfis_metalicos import contornos, perfil
    saida = []
    for b in q.banzos:
        _x, larg, alt = bm.eixos_locais(b.inicio, b.fim, b.angulo)
        saida += [[_soma(b.inicio, (u, larg), (v, alt))[:2] for u, v in c.contorno] for c in contornos(perfil(b.perfil))]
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


def porticos(barras, base, pilares=(), eixos=()) -> Porticos:
    """`barras`: as do edifício; `base`: ids escolhidos; `pilares`: (x, y) em planta; `eixos`: os da macro, que dizem de que lado se conta."""
    barras = list(barras)
    base = set(base)
    escolhidas = [b for b in barras if b.id in base and math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) > 0.3 * b.comprimento]
    if not escolhidas:
        raise ConjuntoInvalido("escolha as vigas de cobertura ou os banzos superiores de um pórtico")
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


def _tercas(c: ConjuntoMetalico, v: dict, g: Porticos) -> _Barras:
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("as terças precisam de dois pórticos paralelos com as mesmas barras")
    tercas: list[dict] = []
    for k, (a, b) in enumerate(g.linhas):
        L = math.dist(a, b)
        s = g.nos[k] if v["posicao"] == NOS else [L * i / _partes(L, v["espacamento"]) for i in range(_partes(L, v["espacamento"]) + 1)]
        rampa = math.hypot(b[0] - a[0], b[1] - a[1]) / L
        for i, x in enumerate(s):
            faixa = ((x - s[i - 1]) / 2 if i else 0.0) + ((s[i + 1] - x) / 2 if i + 1 < len(s) else 0.0)
            p, normal = g.no(k, x, 0.0), _normal_da_agua((a, b), g.n)
            mesma = next((t for t in tercas if math.dist(t["p"], p) <= 0.05), None)          # a da cumeeira serve às duas águas
            if mesma is None:
                tercas.append({"p": p, "normal": normal, "inclinada": faixa, "planta": faixa * rampa})
            else:
                mesma["normal"] = _unitario(_soma(mesma["normal"], (1.0, normal)))
                mesma["inclinada"] += faixa
                mesma["planta"] += faixa * rampa
    saida, x = _Barras(), g.posicoes
    vaos = [(x[0], x[-1])] if v["apoio"] == "Contínuas" else list(zip(x, x[1:]))
    for k, t in enumerate(tercas, 1):
        for j, (p, q) in enumerate(vaos, 1):
            p, q = p - (v["balanco"] if j == 1 else 0.0), q + (v["balanco"] if j == len(vaos) else 0.0)
            solta = v["apoio"] != "Contínuas"
            saida.por(f"{k}.{j}" if len(vaos) > 1 else str(k), _soma(t["p"], (p, g.n)), _soma(t["p"], (q, g.n)), v["perfil"], "Terça",
                      (solta, solta), t["normal"], carga_permanente=round(v["permanente"] * t["inclinada"], 6),
                      carga_variavel=round(v["variavel"] * t["planta"], 6))
    return saida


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


def _cobertura(c: ConjuntoMetalico, v: dict, g: Porticos) -> _Barras:
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("o contraventamento precisa de dois pórticos paralelos com as mesmas barras")
    saida = _Barras()
    for vao in _vaos_escolhidos(v, len(g.posicoes) - 1):
        p, q = g.posicoes[vao], g.posicoes[vao + 1]
        for k in range(len(g.linhas)):
            s0, s1 = g.apoios[k]
            nos = sorted({s0, s1, *(s for s in g.nos[k] if s0 + 0.3 < s < s1 - 0.3)})
            n = v["paineis"] or max(1, round((s1 - s0) / (q - p)))
            cortes = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
            if len(nos) > n:                              # nos nós da treliça, para a força não entrar no meio do banzo
                cortes = sorted({min(nos, key=lambda s, x=x: abs(s - x)) for x in cortes})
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
    return {"pilares": [*((p.x, p.y) for p in edificio.pilares), *prumos], "vigas": vigas, "base": min((i.cota for i in edificio.instancias()), default=0.0),
            "grupos": [set(c.barras.values()) for c in edificio.conjuntos_metalicos if c.tipo == TERCAS], "edificio": edificio}


def gerar(conjunto: ConjuntoMetalico, barras=(), pilares=(), vigas=(), base: float = 0.0, grupos=(), edificio=None,
          conjuntos=None) -> _Barras:
    """Chave → barra, sem nome. Do edifício: `barras`; (x, y) dos pilares; (ponta, ponta, cota do topo, altura) das vigas; cota do nível mais
    baixo; os ids das terças de cada macro delas; o próprio `edificio`, em que a escada e o guarda-corpo acham as vigas; e as macros como ficam,
    quando já não são as dele."""
    v = conferir(conjunto.tipo, conjunto.parametros)
    if conjunto.tipo in ENCOSTAM:
        from estructo.modelo import macros_secundarias as ms
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        if conjunto.tipo == FECHAMENTO and len(conjunto.pontos) != 4:
            raise ConjuntoInvalido("faltam pontos")
        saida = (ms.correntes(conjunto, v, outras, grupos) if conjunto.tipo == CORRENTES else ms.maos(conjunto, v, outras, pilares)
                 if conjunto.tipo == MAOS else ms.fechamento(conjunto, v, outras, pilares, vigas, base))
    elif conjunto.tipo == GUARDA_CORPO:
        from estructo.modelo import macros_guarda_corpo as mg
        saida = mg.guarda_corpo(conjunto, v, barras, edificio, edificio.conjuntos_metalicos if conjuntos is None and edificio is not None else conjuntos or ())
    elif conjunto.tipo in POR_BARRAS:
        minhas = set(conjunto.barras.values())
        g = porticos([b for b in barras if b.id not in minhas], conjunto.base, pilares, conjunto.eixos)
        saida = {TERCAS: _tercas, COBERTURA: _cobertura}[conjunto.tipo](conjunto, v, g)
    else:
        if len(conjunto.pontos) != (4 if conjunto.tipo == VERTICAL else 2):
            raise ConjuntoInvalido("faltam pontos")
        if conjunto.tipo == ESCADA:
            from estructo.modelo import macros_escada as me
            return me.escada(conjunto, v, edificio)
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
        saida = {TESOURA: _tesoura, PILAR: _pilar, VERTICAL: _vertical}[conjunto.tipo](conjunto, v)
    if not saida:
        raise ConjuntoInvalido("nenhuma barra com estes parâmetros")
    return saida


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
    """Os ids das macros com todas as barras que ainda existem em `ids`: elas acompanham o que se faz com as barras."""
    ids = set(ids)
    existem = {b.id for b in edificio.barras_metalicas} if edificio.conjuntos_metalicos else set()
    saida = [c for c in edificio.conjuntos_metalicos if (vivas := existem.intersection(c.barras.values())) and vivas <= ids]
    criadas = [i for c in saida for i in c.criadas.values() if i not in ids]                    # AS.5: as chapas vão com a macro
    if criadas:
        from estructo.modelo.pecas_soldadas import CAMPOS
        existem = {o.id for campo in CAMPOS for o in getattr(edificio, campo)}
    return [*(c.id for c in saida if c.id not in ids), *(i for i in criadas if i in existem)]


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


def _virar_como(feitas: dict, pares: dict, minhas, antes: dict) -> None:
    """Põe a seção das barras refeitas para o lado em que o giro e o espelho da planta puseram as que já estavam no edifício (`minhas`): a macro as
    gera pelo sentido dos pontos dela (D-4242). O quanto cada uma foi virada se mede contra `antes`, as barras da macro como ela estava: o sentido
    que muda com os parâmetros é da macro, e não conta. `pares`: chave → a barra que a refeita continua, ou None."""
    antes = {_lugar(b): b for b in antes.values()}
    viradas = {}                                             # id → se a deitada inverteu, ou quanto a de prumo girou
    for v in minhas:
        if (a := antes.get(_lugar(v))) is not None:
            viradas[v.id] = _giro(v.angulo - a.angulo) if bm.de_prumo(v) else bool(bm.ao_contrario(v, a))
    if not any(viradas.values()):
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
            virada = viradas[de.id] if achada else 0
        if de_pe:
            b.angulo = _giro(b.angulo + virada)
        elif virada:
            bm.inverter(b)


def _tem_lado(b) -> bool:
    """Se a seção muda quando a barra troca as pontas; a de prumo, que também gira de um quarto de volta, muda com qualquer perfil."""
    from estructo.modelo.perfis_metalicos import catalogo
    return bm.de_prumo(b) or (b.perfil in catalogo() and catalogo()[b.perfil].forma in ("U", "Ue", "L"))


def _giro(angulo: float) -> float:
    return round(math.remainder(angulo, 2 * math.pi), 9) + 0.0


def lancar(edificio, conjunto: ConjuntoMetalico):
    """A diferença que cria a macro com as barras dela ou, se ela já está no edifício, que a refaz com os parâmetros dados. Barra igual a uma
    que já existe no lugar não entra de novo. As macros apoiadas nas barras que mudaram se refazem junto."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lm
    conjunto = copy.deepcopy(conjunto)
    antigas = {b.id: b for b in edificio.barras_metalicas}
    agora = dict(antigas)                                 # id → barra depois do comando
    do_edificio = entorno(edificio)
    trocados: dict[str, ConjuntoMetalico] = {}
    listas = lm.pecas_do_edificio(edificio)
    contas, entradas = Counter({t: len(v) for t, v in listas.items()}), ([], [], [])

    def _de_antes(ident: str) -> dict:
        """As barras que a macro dá sem a mudança deste comando, para saber o quanto as do edifício foram giradas."""
        try:
            return gerar(next(c for c in edificio.conjuntos_metalicos if c.id == ident), antigas.values(), **entorno(edificio))
        except (StopIteration, ConjuntoInvalido):
            return {}

    def refazer(c: ConjuntoMetalico) -> None:
        do_edificio["conjuntos"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos]
        do_edificio["grupos"] = [set(trocados.get(x.id, x).barras.values()) for x in edificio.conjuntos_metalicos if x.tipo == TERCAS]
        feitas = gerar(c, agora.values(), **do_edificio)
        meus = set(c.barras.values())
        nomes = {b.nome for i, b in agora.items() if i not in meus}
        ocupados = {_lugar(b) for i, b in agora.items() if i not in meus}
        novas: dict[str, str] = {}
        # MET.32: a posição dada às barras fica, a de cada lugar no lugar dela, mesmo se o espelho trocou a ordem das barras (D-4241); a barra
        # nova segue a das que já estavam, se for uma só
        minhas = {k: antigas[i] for k, i in c.barras.items() if i in antigas}
        no_lugar = {_lugar(v): v for v in minhas.values()}
        velhas = {k: minhas.get(k) or minhas.get(_a_mesma(c.tipo, k)) for k in feitas}
        pares = {k: no_lugar.get(_lugar(b), velhas[k]) for k, b in feitas.items()}
        _virar_como(feitas, pares, minhas.values(), _de_antes(c.id) if minhas else {})
        comuns = {bm.posicao_de(v)[:4] for v in minhas.values()}
        comum = dict(zip(bm.POSICAO, comuns.pop())) if len(comuns) == 1 else {}
        for chave, b in feitas.items():
            if _lugar(b) in ocupados:
                continue
            velha, de = velhas[chave], pares[chave]
            b.id, b.revisao = (velha.id, velha.revisao) if velha is not None else (b.id, 0)
            for campo, valor in ({k: getattr(de, k) for k in bm.POSICAO} if de is not None else comum).items():
                setattr(b, campo, valor)
            b.grupo_perfil = velha.grupo_perfil if velha is not None else ""        # MET.21h: refazer a macro não desfaz o grupo
            b.nome = _nome_da_barra(c.nome, chave)
            while b.nome in nomes:
                b.nome += "'"
            novas[chave] = b.id
        if not novas:
            raise ConjuntoInvalido("todas as barras desta macro já existem no lugar")
        for i in meus - set(novas.values()):
            agora.pop(i, None)
        agora.update((feitas[k].id, feitas[k]) for k in novas)
        c.barras = novas
        if feitas.apoios is not None:
            c.base = feitas.apoios
        if feitas.feito is not None:                                            # AS.5: as peças que não são barra
            for x, y in zip(entradas, lm.diferenca_das_pecas(listas, contas, c, feitas.feito, novas)):
                x.extend(y)
        trocados[c.id] = c
    try:
        conjunto.parametros = conferir(conjunto.tipo, conjunto.parametros)
        refazer(conjunto)
        for outro in sorted(edificio.conjuntos_metalicos, key=lambda c: (c.tipo == MARINHEIRO, c.tipo in ENCOSTAM)):   # ela se fixa nas longarinas
            if outro.id == conjunto.id:
                continue
            if outro.tipo in ENCOSTAM:
                minhas = set(outro.barras.values())
                sairam = [b for i, b in antigas.items() if i not in minhas and (i not in agora or _lugar(agora[i]) != _lugar(b))]
                mudou = _encosta([antigas[i] for i in minhas if i in antigas], sairam)
            else:
                mudou = any(antigas.get(i) != agora.get(i) for i in outro.base)
            if mudou or outro.tipo in (TERCAS, COBERTURA, CORRENTES, MAOS) and any(
                    _porticos_de(x, antigas) != _porticos_de(trocados[x.id], agora) for x in edificio.conjuntos_metalicos
                    if x.id in trocados and x.id != outro.id and set(outro.base).intersection(x.barras.values())):
                try:
                    refazer(copy.deepcopy(outro))
                except ConjuntoInvalido as erro:
                    raise ConjuntoInvalido(f"{outro.nome}: {erro}") from None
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
    return cm.Diferenca(f"{'Criar' if novo else 'Alterar'} {conjunto.nome}", edificio.id, criados=(*criados, *entradas[0]),
                        alterados=(*alterados, *entradas[1]), apagados=(*apagados, *entradas[2]))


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
    if c.tipo in POR_BARRAS:
        c.eixos = tuple(tuple(round(q - w, 12) + 0.0 for q, w in zip(ponto(e), o)) for e in c.eixos or EIXOS)
        c.eixos = () if c.eixos == EIXOS else c.eixos
    for nome in ("u", "normal"):
        w = getattr(c, nome)
        q = ponto(w[:2])
        setattr(c, nome, (q[0] - o[0], q[1] - o[1], w[2]))


# as chaves das peças com o lado de quem sobe, como «LE1» e «DG2D» na escada e «ME» e «PLD2» na de marinheiro
_DE_UM_LADO = {ESCADA: re.compile(r"(CB|CC|CT|DG\d+|L|P[BT]?|S[BCDET]|SL\d+)([ED])(\d*)"),
               MARINHEIRO: re.compile(r"(B|CP|M|P[FLP]|S[BDGMP])([ED])(\d*)")}


def _espelhar_parametros(c: ConjuntoMetalico) -> None:
    """D-4243: o que a macro conta pela esquerda, pela direita ou pelo giro troca de lado com o reflexo. Na escada, as peças trocam também de
    chave: a longarina «LE» é sempre a da esquerda de quem sobe, e o guarda-corpo tira dela o lado de dentro."""
    v = c.parametros
    if (de_um_lado := _DE_UM_LADO.get(c.tipo)) is not None:
        def do_outro_lado(chave: str) -> str:
            m = de_um_lado.fullmatch(chave)
            return f"{m[1]}{'D' if m[2] == 'E' else 'E'}{m[3]}" if m else chave
        c.barras, c.criadas = ({do_outro_lado(k): i for k, i in x.items()} for x in (c.barras, c.criadas))
    if c.tipo == ESCADA:
        v["linha"] = {NA_ESQUERDA: NA_DIREITA, NA_DIREITA: NA_ESQUERDA}.get(v.get("linha"), NO_CENTRO)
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


def trocar_ids(c: ConjuntoMetalico, mapa: dict[str, str]) -> None:
    """Na cópia: o apoio que não foi copiado junto continua sendo o mesmo."""
    c.base = [mapa.get(i, i) for i in c.base]
    c.barras = {k: mapa[i] for k, i in c.barras.items() if i in mapa}
    c.criadas = {k: mapa[i] for k, i in c.criadas.items() if i in mapa}
    for campo in ("cortes", "desvios"):
        setattr(c, campo, [(mapa[i], *resto) for i, *resto in getattr(c, campo) if i in mapa])


def construir_conjunto(dados: dict, construir) -> ConjuntoMetalico:
    from estructo.modelo.ligacoes_modelo import _em_tuplas
    dados = {**dados, **{k: [_em_tuplas(x) for x in dados[k]] for k in ("cortes", "recortes", "desvios") if isinstance(dados.get(k), list)}}
    dados = {**dados, **{k: tuple(dados[k]) for k in ("u", "normal") if isinstance(dados.get(k), list)}}
    if isinstance(dados.get("pontos"), list):
        dados["pontos"] = [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]
    dados["eixos"] = tuple(tuple(p) for p in dados.get("eixos") or ())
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
