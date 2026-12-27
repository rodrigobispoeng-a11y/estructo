"""As macros de ligação da estrutura metálica (MET.28, pedido do Eng. Rodrigo de 25/12/2026): uma por ligação, como no Advance Steel, só com
as opções que o escritório usa. Sem Qt.

A macro guarda as peças que liga e os parâmetros, e cria chapas, parafusos ou chumbadores e soldas comuns do modelo (`pecas_soldadas`), com
os mesmos ids a cada vez que se refaz. O corte da ponta dos perfis, o recorte das mesas e o lugar da barra encostada na chapa de nó ficam
guardados nela, no espaço, e quem desenha ou fabrica o perfil os lê daqui (`do_perfil`). A geometria está em `geometria.ligacoes_metalicas`.

Nada disto entra no cálculo: o pórtico continua com as peças de eixo a eixo, e a resistência se confere na calculadora «Ligação metálica».
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.aco.materiais import NomesDosAcos
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import Parametro
from estructo.modelo.elementos import _novo_id

BASE, TOPO, SIMPLES = "Placa de base", "Chapa de topo", "Chapa simples na alma"
TALAS, EMENDA_TOPO = "Emenda com talas", "Emenda com chapa de topo"
NO, ENRIJECEDORES, VIGA_SOLDADA, CANTONEIRAS = "Chapa de nó", "Enrijecedores", "Viga soldada", "Cantoneiras na alma"
JOELHO, CUMEEIRA = "Joelho de pórtico", "Cumeeira"            # AS.4h
ASSENTO, SOBRE = "Viga em assento", "Viga sobre o apoio"      # MET.14k3
MESAS, CRUZAMENTO, EM_VOLTA = "Chapas nas mesas da viga", "Cruzamento em X", "Chapa em volta do pilar"          # MET.38b
TAMPA, DUAS = "Tampa de perfil", "Duas vigas no mesmo apoio"   # MET.38f
TIPOS = (BASE, TOPO, VIGA_SOLDADA, MESAS, SIMPLES, DUAS, CANTONEIRAS, ASSENTO, SOBRE, JOELHO, CUMEEIRA, TALAS, EMENDA_TOPO, NO, CRUZAMENTO, EM_VOLTA, ENRIJECEDORES, TAMPA)
PREFIXOS = {BASE: "PB", TOPO: "CT", SIMPLES: "CA", TALAS: "ET", EMENDA_TOPO: "EC", NO: "CN", ENRIJECEDORES: "EN", VIGA_SOLDADA: "SV", CANTONEIRAS: "CL",
            JOELHO: "JO", CUMEEIRA: "CM", ASSENTO: "VA", SOBRE: "SB", MESAS: "MV", CRUZAMENTO: "CX", EM_VOLTA: "CV", TAMPA: "TP", DUAS: "DV"}
DE_PONTA = (TOPO, SIMPLES, VIGA_SOLDADA, CANTONEIRAS, ASSENTO, MESAS)                    # a ponta de uma viga ou barra num apoio
DE_EMENDA = (TALAS, EMENDA_TOPO)
DE_PORTICO = (JOELHO, CUMEEIRA)
DE_UMA_PECA = (BASE, ENRIJECEDORES, TAMPA)
DEPOIS_DAS_PONTAS = (EM_VOLTA, CRUZAMENTO)                    # leem onde as ligações das pontas deixaram a barra: refazem-se nesta ordem, depois delas

UM_LADO, OUTRO_LADO, DOIS_LADOS = "De um lado", "Do outro lado", "Dos dois lados"
MESAS_E_ALMA, SO_MESAS, SO_ALMA = "Mesas e alma", "Só mesas", "Só alma"
PARAFUSADA, SOLDADA = "Parafusada", "Soldada"
JUSTA, RETANGULAR, ENVOLVE = "Acompanha as barras", "Retangular", "Cobre as barras"          # a última, como a da calculadora (MET.29h)
PELO_MEIO, PELO_CG = "Pelo meio do perfil", "Pelo centro de gravidade"
NENHUM = "Nenhum"
EM_PE, DEITADA, NO_CANTO, NA_BISSETRIZ = "Em pé, na mesa do pilar", "Deitada, no topo do pilar", "Na diagonal do canto", "Na bissetriz das duas vigas"
A_PRUMO = "Em pé"
SEM_MISULA, MISULA_EMBAIXO, MISULA_EM_CIMA, MISULA_DOIS = "Sem mísula", "Embaixo da viga", "Em cima da viga", "Embaixo e em cima"
PONTA_RETA, PONTA_INCLINADA, PONTA_CONTINUA = "Reta, acima da viga", "Na inclinação da viga", "Continua para cima"
NA_CANTONEIRA, NO_CONSOLE, NA_CHAPA = "Cantoneira", "Console de chapas, com nervura", "Chapa grossa"          # MET.14k3
TRAVA_PARAFUSADA, TRAVA_SOLDADA, SEM_TRAVA = "Cantoneira parafusada", "Cantoneira soldada nas pontas", "Sem trava"
CHAPA_NO_MEIO, UM_PARAFUSO = "Chapa no meio, uma barra interrompida", "Um parafuso, as duas barras contínuas"          # MET.38b
SEM_NERVURAS, NAS_MESAS, NA_ALMA, NAS_DUAS, TRAVESSAS = "Sem nervuras", "Nas mesas", "Na alma", "Nas mesas e na alma", "Travessas dos dois lados"          # MET.38d
SEM_BARRA, EM_CHAPA, EM_CRUZ = "Sem barra", "Uma chapa", "Em cruz"
NO_COMECO, NO_FIM, NAS_DUAS_PONTAS, REDONDA = "No começo da peça", "No fim da peça", "Nas duas pontas", "Redonda"          # MET.38f
LINGUA, SANDUICHE = "Chapa no rasgo do tubo, parafusada de um lado", "Chapa no rasgo do tubo e chapas dos dois lados"
AUTOMATICO, FRENTE, ATRAS = "Automático", "À frente da chapa", "Atrás da chapa"
CLASSES = ("ASTM A325", "ASTM A490", "ASTM A307")
DO_CATALOGO = "Do catálogo"
CLASSES_DE_CHUMBADOR = ("ASTM A36", "ASTM A193 B7", "ASTM A572 Gr. 50", "ASTM A307", "SAE 1020", "CA-50", DO_CATALOGO)


class LigacaoInvalida(ValueError):
    pass


class Pulada(str):
    """Por que uma ligação ficou de fora de `lancar`, com o id dela."""
    id: str

    def __new__(cls, motivo: str, ident: str) -> Pulada:
        novo = super().__new__(cls, motivo)
        novo.id = ident
        return novo


@dataclass
class LigacaoMetalica:
    nome: str = ""
    tipo: str = BASE
    pecas: list[str] = field(default_factory=list)           # a que se liga na frente: viga e apoio, pilar, barras e o perfil que as recebe
    parametros: dict = field(default_factory=dict)
    criadas: dict[str, str] = field(default_factory=dict)    # chave na macro → id da chapa, do grupo de parafusos ou da solda
    cortes: list = field(default_factory=list)               # [(peça, A, B, n)]: o perfil não existe de A a B; n, a normal do corte em A
    recortes: list = field(default_factory=list)             # [(peça, A, B, v0, v1, raio)]: de A a B, sem a seção entre v0 e v1 (m, do centro); raio em B
    desvios: list = field(default_factory=list)              # [(barra, ponta 0 ou 1, vetor)]: a barra encostada na face da chapa
    rasgos: list = field(default_factory=list)               # [(tubo, A, B, n, largura)]: um por parede, de A a B na face de fora; n, a normal da chapa; mm
    problema: str = ""                                       # por que não se refez depois de uma mudança do modelo
    revisao: int = 0
    id: str = field(default_factory=_novo_id)
    mestre: str = ""                                         # a ligação que esta segue (MET.29e); o grupo se lê em `ligacoes_iguais`

    @property
    def pontas(self) -> set[tuple[str, str]]:
        """{(viga, apoio)} das pontas que esta ligação ocupa: em cada uma só cabe uma."""
        return {(i, self.pecas[1]) for i in (self.pecas[0], *self.pecas[2:3])} if self.tipo == DUAS else {tuple(self.pecas[:2])} if self.tipo in DE_PONTA else set()


# --- parâmetros ---------------------------------------------------------------------------------------------------------
CHAPA, FURACAO, PARAFUSOS_, SOLDA, RECORTE, CANTONEIRA = "Chapa", "Furos: quantidade e posição", "Parafusos", "Solda", "Recortes do perfil", "Cantoneira"


DIAMETROS = ('3/8"', '1/2"', '5/8"', '3/4"', '7/8"', '1"', '1 1/4"', '1 1/2"', '1 3/4"', '2"')          # os de `aco.fabricacao.PARAFUSOS`
ACOS = NomesDosAcos(("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588", "NBR 6648 CG-26", "NBR 6648 CG-28", "NBR 5008 CGR 400"))          # para chapas
# as de abas iguais do catálogo, de 2" para cima, da menor à maior (MET.28d)
CANTONEIRAS_DO_CATALOGO = tuple(f'L {aba}" × {t}"' for aba, ts in (
    ("2", ("3/16", "1/4", "5/16", "3/8")), ("2.1/2", ("3/16", "1/4", "5/16", "3/8")), ("3", ("3/16", "1/4", "5/16", "3/8", "1/2")), ("3.1/2", ("1/4", "5/16", "3/8")),
    ("4", ("1/4", "5/16", "3/8", "7/16", "1/2")), ("5", ("1/4", "5/16", "3/8", "1/2", "5/8")), ("6", ("3/8", "1/2", "5/8", "3/4")), ("8", ("5/8", "3/4"))) for t in ts)


def _mm(chave, rotulo, padrao, minimo=0.0, maximo=5000.0, grupo=CHAPA, **k) -> Parametro:
    """`padrao` None: a macro escolhe."""
    return Parametro(chave, rotulo, padrao, "comprimento_armadura", minimo=minimo, maximo=maximo, casas=1, grupo=grupo, automatico=padrao is None, **k)


def _conta(chave, rotulo, padrao, maximo=20, grupo=FURACAO, **k) -> Parametro:
    """`padrao` zero: a macro escolhe."""
    return Parametro(chave, rotulo, padrao, minimo=0 if padrao == 0 else 1, maximo=maximo, grupo=grupo, automatico=padrao == 0, **k)


def _passos(chave, rotulo, **k) -> Parametro:
    return Parametro(chave, rotulo, "", grupo=FURACAO, automatico=True,
                     ajuda="Um valor para todos ou um para cada vão, em mm: 75 ou 80; 200; 80 ou 3*75.", **k)


def _por_barra(chave, rotulo, grupo, ajuda, **k) -> Parametro:
    return Parametro(chave, rotulo, "", grupo=grupo, automatico=True, ajuda=ajuda + " Um valor para todas ou um para cada barra, na ordem delas: 30 ou 30; 35.", **k)


def _chapa(t: float, chave="espessura", rotulo="Espessura", **k) -> Parametro:
    return _mm(chave, rotulo, t, 1.0, 300.0, **k)


def _parafusos(se=()) -> tuple[Parametro, ...]:
    return (Parametro("diametro", "Diâmetro", '3/4"', opcoes=DIAMETROS, grupo=PARAFUSOS_, se=se),
            Parametro("classe", "Tipo", CLASSES[0], opcoes=CLASSES, grupo=PARAFUSOS_, se=se))


def _solda(lados: str, rotulo="Lados soldados", se=()) -> tuple[Parametro, ...]:
    return (Parametro("solda", "Tipo de solda", ps.FILETE, opcoes=(ps.FILETE, ps.TOTAL), grupo=SOLDA, se=se),
            Parametro("lados", rotulo, lados, opcoes=ps.LADOS, grupo=SOLDA, se=se),
            _mm("perna", "Perna do filete", None, 3.0, 50.0, grupo=SOLDA, ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças.",
                se=(*se, ("solda", (ps.FILETE,)))))


_ACO = Parametro("aco", "Aço da chapa", "ASTM A36", opcoes=ACOS, grupo=CHAPA)
_CHANFRO = _mm("chanfro", "Chanfro dos cantos", 0.0, 0.0, 500.0)
_SOBRAS = (_mm("sobra_cima", "Sobra em cima", None, -2000.0, 1000.0, ajuda="Do topo do perfil à borda da chapa. Com lugar, a macro põe uma linha de "
               "parafusos para fora do perfil. Negativa: a chapa acaba antes do topo."),
           _mm("sobra_baixo", "Sobra embaixo", None, -2000.0, 1000.0, ajuda="Do fundo do perfil à borda da chapa. Negativa: a chapa acaba antes do fundo."))
_NO_PILAR = (Parametro("enrijecer", "Enrijecedores no pilar", True, grupo="Enrijecedores", ajuda="Na altura das mesas da viga que chega à mesa do pilar."),
             Parametro("atras", "Também atrás da alma", False, grupo="Enrijecedores", se=(("enrijecer", (True,)),),
                       ajuda="Na viga que chega à alma do pilar: uma chapa na altura de cada mesa dela, do outro lado da alma."),
             _mm("t_enrijecedor", "Espessura", None, 1.0, 100.0, grupo="Enrijecedores", se=(("enrijecer", (True,)),)),
             _mm("chanfro_enrijecedor", "Chanfro", 20.0, 0.0, 200.0, grupo="Enrijecedores", se=(("enrijecer", (True,)),), ajuda="Dos cantos junto da alma do pilar; livra o raio do perfil."),
             _mm("perna_enrijecedor", "Perna do filete", None, 3.0, 50.0, grupo="Enrijecedores", se=(("enrijecer", (True,)),),
                 ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças."))
_NO_TOPO = (_conta("linhas", "Linhas", 0), Parametro("colunas", "Colunas", "2", opcoes=("2", "4"), grupo=FURACAO),
            _mm("borda", "Da borda de cima ao furo", None, 5.0, grupo=FURACAO), _passos("passos", "Entre as linhas"),
            _mm("gabarito", "Entre as colunas do meio", None, 20.0, grupo=FURACAO, ajuda="Uma de cada lado da alma."),
            _mm("passo_colunas", "Entre as outras colunas", None, 20.0, grupo=FURACAO, se=(("colunas", ("4",)),)))

_RECORTES = (_mm("recorte_cima", "Altura em cima", None, 0.0, 2000.0, grupo=RECORTE, ajuda="Vazio: o que a mesa da viga de apoio pede. Zero: sem recorte."),
             _mm("recorte_baixo", "Altura embaixo", None, 0.0, 2000.0, grupo=RECORTE),
             _mm("recorte_comprimento", "Comprimento", None, 0.0, 2000.0, grupo=RECORTE, ajuda="Da face do apoio ao fim do recorte."),
             _mm("recorte_raio", "Raio do canto", None, 0.0, 200.0, grupo=RECORTE, ajuda="Do canto de dentro. Vazio: 20 mm ou o que couber até a mesa. Zero: canto vivo."))


def _do_portico(chapas: tuple[str, ...], misulas: tuple[str, ...], do_pilar: tuple[Parametro, ...]) -> tuple[Parametro, ...]:
    """O que o joelho e a cumeeira têm em comum (AS.4h)."""
    aparafusada, com_misula = (("uniao", (PARAFUSADA,)),), (("misula", tuple(m for m in misulas if m != SEM_MISULA)),)
    return (
        Parametro("posicao_chapa", "Posição", chapas[0], opcoes=chapas, grupo=CHAPA),
        Parametro("uniao", "União", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=CHAPA),
        _mm("espessura", "Espessura", None, 1.0, 300.0), _mm("sobra_cima", "Sobra em cima", None, 0.0, 1000.0, se=aparafusada),
        _mm("sobra_baixo", "Sobra embaixo", None, 0.0, 1000.0, se=aparafusada), _mm("sobra_lado", "Sobra de cada lado", 10.0, 0.0, 500.0), _ACO,
        Parametro("nervura", "Nervura na sobra da chapa", False, grupo=CHAPA, se=aparafusada, ajuda="Um triângulo no plano da alma, além da mesa da viga."),
        _mm("t_nervura", "Espessura da nervura", None, 3.0, 100.0, se=(*aparafusada, ("nervura", (True,)))),
        Parametro("misula", "Posição", SEM_MISULA, opcoes=misulas, grupo="Mísula de chapas soldadas"),
        *(_mm(c, r, None, m, x, grupo="Mísula de chapas soldadas", se=com_misula, **k) for c, r, m, x, k in (
            ("misula_h", "Altura na chapa", 50.0, 3000.0, {"ajuda": "Da mesa da viga à face de fora da mísula."}),
            ("misula_l", "Comprimento", 100.0, 10000.0, {"ajuda": "Da chapa à ponta da mísula, na perpendicular à chapa."}),
            ("misula_b", "Largura da mesa", 40.0, 1000.0, {}), ("misula_tf", "Espessura da mesa", 3.0, 100.0, {}), ("misula_tw", "Espessura da alma", 3.0, 100.0, {}))),
        Parametro("enrijecer_viga", "Enrijecedores na ponta da mísula", False, grupo="Mísula de chapas soldadas", se=com_misula),
        _mm("t_enrijecer_viga", "Espessura deles", None, 3.0, 100.0, grupo="Mísula de chapas soldadas", se=(*com_misula, ("enrijecer_viga", (True,)))),
        *do_pilar,
        _conta("linhas", "Linhas", 0, se=aparafusada), _mm("borda", "Da borda de cima ao furo", None, 5.0, grupo=FURACAO, se=aparafusada),
        _passos("passos", "Entre as linhas", se=aparafusada), _mm("gabarito", "Entre as duas colunas", None, 20.0, grupo=FURACAO, se=aparafusada),
        Parametro("diametro", "Diâmetro", AUTOMATICO, opcoes=(AUTOMATICO, *DIAMETROS), grupo=PARAFUSOS_, se=aparafusada),
        Parametro("classe", "Tipo", CLASSES[0], opcoes=CLASSES, grupo=PARAFUSOS_, se=aparafusada),
        _mm("perna_mesa", "Perna nas mesas", None, 3.0, 50.0, grupo=SOLDA), _mm("perna", "Perna na alma e nas chapas", None, 3.0, 50.0, grupo=SOLDA))


_COM_PILAR = (("posicao_chapa", (EM_PE, DEITADA)),)
_NO_TOPO_DO_PILAR = (
    Parametro("fim", "Acaba", AUTOMATICO, opcoes=(AUTOMATICO, PONTA_RETA, PONTA_INCLINADA, PONTA_CONTINUA), grupo="Ponta do pilar", se=_COM_PILAR,
              ajuda="Com a chapa deitada, é a ponta da viga que passa por cima do pilar. Automático: reta, ou contínua quando a peça segue bem além do nó."),
    _mm("sobra_pilar", "Passa da chapa", None, 0.0, 1000.0, grupo="Ponta do pilar", se=_COM_PILAR),
    Parametro("tampa", "Chapa de fechamento", True, grupo="Ponta do pilar", se=_COM_PILAR),
    _mm("t_tampa", "Espessura", None, 3.0, 100.0, grupo="Ponta do pilar", se=(*_COM_PILAR, ("tampa", (True,)))),
    Parametro("enrijecer", "Na altura das mesas da viga", True, grupo="Enrijecedores", se=_COM_PILAR),
    _mm("t_enrijecedor", "Espessura", None, 3.0, 100.0, grupo="Enrijecedores", se=(*_COM_PILAR, ("enrijecer", (True,)))),
    Parametro("diagonal", "Diagonal no painel da alma", False, grupo="Enrijecedores", se=(*_COM_PILAR, ("enrijecer", (True,)))),
    _mm("t_diagonal", "Espessura da diagonal", None, 3.0, 100.0, grupo="Enrijecedores", se=(*_COM_PILAR, ("enrijecer", (True,)), ("diagonal", (True,)))))

_CANT, _CONSOLE, _NAO_CANT = (("como", (NA_CANTONEIRA,)),), (("como", (NO_CONSOLE,)),), (("como", (NO_CONSOLE, NA_CHAPA)),)
_NO_ANGULO = (*_CANT, ("prender", (PARAFUSADA,)))
_COM_TRAVA, _TRAVA_FURADA = (("trava", (TRAVA_PARAFUSADA, TRAVA_SOLDADA)),), (("trava", (TRAVA_PARAFUSADA,)),)
_DO_APOIO = "Enrijecedores no apoio"


def _na_viga_apoiada(onde: str) -> tuple[Parametro, ...]:
    grupo = "Enrijecedores na viga"
    return (Parametro("enrijecer_viga", "Entre as mesas da viga", False, grupo=grupo, ajuda="Dos dois lados da alma, em cima do apoio."),
            _mm("t_enrijecer_viga", "Espessura", None, 3.0, 100.0, grupo=grupo, se=(("enrijecer_viga", (True,)),)),
            _mm("x_enrijecer_viga", onde, None, 0.0, 2000.0, grupo=grupo, se=(("enrijecer_viga", (True,)),)))


def _no_apoio(rotulo: str, ligado: bool) -> tuple[Parametro, ...]:
    return (Parametro("enrijecer", rotulo, ligado, grupo=_DO_APOIO), _mm("t_enrijecedor", "Espessura", None, 3.0, 100.0, grupo=_DO_APOIO, se=(("enrijecer", (True,)),)),
            _mm("chanfro_enrijecedor", "Chanfro junto da alma", None, 0.0, 200.0, grupo=_DO_APOIO, ajuda="Vale para todos os enrijecedores e livra o raio dos perfis."))


def _parafusos_do_apoio(borda: tuple[Parametro, ...], ajuda: str) -> tuple[Parametro, ...]:
    """MET.14k3: os que prendem a viga ao que está embaixo dela."""
    return (_conta("linhas", "Filas", 0, 6, ajuda=ajuda), *borda, _passos("passos", "Entre as filas"), _mm("gabarito", "Entre as duas colunas", None, 20.0, grupo=FURACAO),
            Parametro("diametro", "Diâmetro", AUTOMATICO, opcoes=(AUTOMATICO, *DIAMETROS), grupo=PARAFUSOS_), Parametro("classe", "Tipo", CLASSES[0], opcoes=CLASSES, grupo=PARAFUSOS_))


_COM_NERVURA = (("nervuras", (NAS_MESAS, NA_ALMA, NAS_DUAS, TRAVESSAS)),)
_DIAMETRO_E_CLASSE = (Parametro("diametro", "Diâmetro", AUTOMATICO, opcoes=(AUTOMATICO, *DIAMETROS), grupo=PARAFUSOS_),
                      Parametro("classe", "Tipo", CLASSES[0], opcoes=CLASSES, grupo=PARAFUSOS_))
_NAS_MESAS, _NA_ALMA = "Chapas das mesas", "Chapa da alma"
_FURADAS, _COM_CORDAO, _COM_CHAPA = (("prender", (PARAFUSADA,)),), (("prender", (SOLDADA,)),), (("como", (CHAPA_NO_MEIO,)),)
_AJUDA_DO_GABARITO = "Na cantoneira, da quina à linha dos furos. No U, entre as duas filas; zero: uma só, no meio."


def _na_chapa_da_barra(se=()) -> tuple[Parametro, ...]:
    """MET.38b: as distâncias dos parafusos da barra na chapa de nó."""
    return (_mm("passo", "Entre furos", None, 20.0, grupo=FURACAO, se=se), _mm("borda", "Do furo à ponta da barra e à borda da chapa", None, 5.0, grupo=FURACAO, se=se))


_PARAFUSADAS, _EM_SANDUICHE = (("prender", (PARAFUSADA,)),), (("prender", (PARAFUSADA,)), ("tubo", (SANDUICHE,)))
_NO_TUBO = (                                                                # MET.38f
    Parametro("tubo", "Tubo parafusado", LINGUA, opcoes=(LINGUA, SANDUICHE), grupo="Tubos", se=_PARAFUSADAS,
              ajuda="A chapa entra no rasgo da ponta do tubo e se solda nele na fábrica. Com chapas dos dois lados, ela fica no plano da chapa de nó."),
    _mm("t_tubo", "Espessura da chapa do tubo", None, 3.0, 100.0, grupo="Tubos", se=(*_PARAFUSADAS, ("tubo", (LINGUA,))), ajuda="Vazia: a da chapa de nó."),
    _mm("entra", "Chapa dentro do tubo", None, 20.0, grupo="Tubos", se=_PARAFUSADAS, ajuda="O comprimento do rasgo, em que ela se solda no tubo."),
    _mm("t_sanduiche", "Espessura das chapas de fora", None, 3.0, 100.0, grupo="Tubos", se=_EM_SANDUICHE),
    _mm("folga_tubo", "Folga entre as chapas e até o tubo", 10.0, 0.0, 200.0, grupo="Tubos", se=_PARAFUSADAS))


PARAMETROS: dict[str, tuple[Parametro, ...]] = {
    TAMPA: (
        Parametro("ponta", "Onde", NO_FIM, opcoes=(NO_COMECO, NO_FIM, NAS_DUAS_PONTAS), grupo=CHAPA, ajuda="No pilar, o começo é o pé e o fim é o topo."),
        _mm("espessura", "Espessura", None, 3.0, 100.0), _ACO,
        Parametro("forma", "Contorno", AUTOMATICO, opcoes=(AUTOMATICO, RETANGULAR, REDONDA), grupo=CHAPA, ajuda="Automático: redonda no tubo redondo, retangular nos outros."),
        _mm("sobra", "Sobra em volta do perfil", None, -50.0, 500.0, ajuda="Vazia: a que o cordão de solda pede. Zero: rente ao perfil. Negativa: a chapa fica menor, com o cordão em cima da parede."),
        Parametro("encurtar", "Dentro do comprimento da peça", True, grupo=CHAPA, ajuda="O perfil se corta na espessura da tampa. Desmarcado, ela fica além da ponta."),
        Parametro("respiro", "Furos de respiro", NENHUM, opcoes=(NENHUM, "1", "2"), grupo="Furo de respiro", ajuda="No tubo que vai à galvanização: por eles saem o ar e o zinco."),
        _mm("d_respiro", "Diâmetro", 16.0, 6.0, 100.0, grupo="Furo de respiro", se=(("respiro", ("1", "2")),)), *_solda(ps.CONTORNO)),
    MESAS: (
        Parametro("prender", "Chapas na viga", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=_NAS_MESAS, ajuda="No pilar elas são sempre soldadas. A solda na viga é de obra."),
        _mm("t_mesa", "Espessura", None, 3.0, 100.0, grupo=_NAS_MESAS), _mm("largura_cima", "Largura da de cima", None, 30.0, 1000.0, grupo=_NAS_MESAS),
        _mm("largura_baixo", "Largura da de baixo", None, 30.0, 1000.0, grupo=_NAS_MESAS),
        _mm("comprimento", "Comprimento", None, 50.0, 2000.0, grupo=_NAS_MESAS, se=_COM_CORDAO, ajuda="Da face do pilar à ponta da chapa. Na parafusada, sai dos furos."),
        _mm("folga", "Folga entre a viga e o pilar", None, 0.0, 200.0, grupo=_NAS_MESAS), replace(_ACO, grupo=_NAS_MESAS, rotulo="Aço de todas as chapas"),
        _mm("espessura", "Espessura", None, 3.0, 100.0, grupo=_NA_ALMA), _mm("largura", "Largura", None, 30.0, 1000.0, grupo=_NA_ALMA, ajuda="Da face do pilar à ponta da chapa."),
        _mm("altura", "Altura", None, 30.0, grupo=_NA_ALMA),
        _conta("na_mesa", "Filas em cada mesa", 0, 10, se=_FURADAS), _mm("borda_mesa", "Da face do pilar à primeira fila", None, 5.0, grupo=FURACAO, se=_FURADAS),
        _passos("passos_mesa", "Entre as filas da mesa", se=_FURADAS), _mm("gabarito", "Entre as colunas da mesa", None, 20.0, grupo=FURACAO, se=_FURADAS),
        _conta("linhas", "Linhas na alma", 0), _mm("borda", "Da face do pilar aos furos da alma", None, 5.0, grupo=FURACAO), _passos("passos", "Entre as linhas da alma"),
        *_DIAMETRO_E_CLASSE,
        _mm("perna_mesa", "Perna das chapas das mesas no pilar", None, 3.0, 50.0, grupo=SOLDA),
        _mm("perna_viga", "Perna das chapas das mesas na viga", None, 3.0, 50.0, grupo=SOLDA, se=_COM_CORDAO),
        _mm("perna", "Perna da chapa da alma e dos enrijecedores", None, 3.0, 50.0, grupo=SOLDA), *_no_apoio("Na altura das chapas das mesas", True)),
    CRUZAMENTO: (
        Parametro("como", "Ligação", CHAPA_NO_MEIO, opcoes=(CHAPA_NO_MEIO, UM_PARAFUSO), grupo=CHAPA, ajuda="A primeira barra passa inteira. Com um parafuso só, as duas ficam costas com costas."),
        _mm("espessura", "Espessura", None, 3.0, 100.0, se=_COM_CHAPA, ajuda="Vazia: a que couber entre as barras, quando as chapas das pontas já as prendem."), _ACO,
        _mm("folga", "Folga entre as barras", None, 0.0, 200.0, se=_COM_CHAPA),
        _conta("na_primeira", "Por fila, na que passa", 2, 10, se=_COM_CHAPA), _conta("na_segunda", "Por fila, de cada lado da outra", 2, 10, se=_COM_CHAPA), *_na_chapa_da_barra(_COM_CHAPA),
        _mm("gabarito_primeira", "Linha dos furos na que passa", None, 0.0, 500.0, grupo=FURACAO, ajuda=_AJUDA_DO_GABARITO),
        _mm("gabarito_segunda", "Linha dos furos na outra", None, 0.0, 500.0, grupo=FURACAO, ajuda=_AJUDA_DO_GABARITO), *_DIAMETRO_E_CLASSE),
    EM_VOLTA: (
        _mm("espessura", "Espessura", None, 3.0, 100.0), _ACO,
        _mm("altura", "Do eixo da primeira viga à chapa", None, -1000.0, 1000.0, ajuda="Para cima. Vazio: na altura da barra ou, se ali ela bater numa mesa, no meio da altura comum às duas vigas."),
        _mm("solda_primeira", "Comprimento soldado na primeira viga", None, 30.0, 2000.0), _mm("solda_segunda", "Comprimento soldado na segunda viga", None, 30.0, 2000.0),
        _mm("recorte", "Folga entre a chapa e o pilar", 15.0, 5.0, 200.0), _mm("folga", "Folga entre a barra e as vigas", None, 0.0, 200.0),
        _conta("quantidade", "Por fila", 2, 10), *_na_chapa_da_barra(), _mm("gabarito", "Linha dos furos", None, 0.0, 500.0, grupo=FURACAO, ajuda=_AJUDA_DO_GABARITO), *_DIAMETRO_E_CLASSE,
        _mm("perna", "Perna do filete", None, 3.0, 50.0, grupo=SOLDA, ajuda="Dos dois lados da chapa: na primeira viga, de fábrica; na segunda, de obra.")),
    ASSENTO: (
        Parametro("como", "Tipo", NA_CANTONEIRA, opcoes=(NA_CANTONEIRA, NO_CONSOLE, NA_CHAPA), grupo="Assento", ajuda="A peça em que a viga se apoia, por baixo dela."),
        Parametro("prender", "Cantoneira no pilar", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo="Assento", se=_CANT),
        _mm("espessura", "Espessura", None, 3.0, 100.0, grupo="Assento"),
        _mm("projecao", "Projeção", None, 40.0, 1000.0, grupo="Assento", ajuda="Da face do pilar à ponta do assento. Na cantoneira, a aba."),
        _mm("largura", "Largura", None, 40.0, 1000.0, grupo="Assento", ajuda="Ao longo da face do pilar."),
        Parametro("nas_mesas", "De uma mesa à outra do pilar", False, grupo="Assento", se=_NAO_CANT, ajuda="Na alma do pilar: a chapa se solda nas mesas dele também."),
        _mm("altura", "Altura da nervura", None, 40.0, 1500.0, grupo="Assento", se=_CONSOLE),
        Parametro("nervuras", "Nervuras", "1", opcoes=("1", "2"), grupo="Assento", se=_CONSOLE), _mm("t_nervura", "Espessura da nervura", None, 3.0, 100.0, grupo="Assento", se=_CONSOLE),
        _mm("entre_nervuras", "Entre as nervuras", None, 20.0, 1000.0, grupo="Assento", se=(*_CONSOLE, ("nervuras", ("2",)))),
        _mm("ponta", "Altura na ponta", None, 5.0, 500.0, grupo="Assento", se=(*_CONSOLE, ("mesa_baixo", (False,)))),
        Parametro("mesa_baixo", "Mesa de baixo no console", False, grupo="Assento", se=_CONSOLE, ajuda="Fecha o console por baixo e faz dele um perfil I."),
        _mm("t_mesa_baixo", "Espessura dela", None, 3.0, 100.0, grupo="Assento", se=(*_CONSOLE, ("mesa_baixo", (True,)))),
        _mm("folga", "Folga entre a viga e o pilar", None, 0.0, 200.0, grupo="Assento"), replace(_ACO, grupo="Assento", rotulo="Aço"),
        Parametro("trava", "Tipo", TRAVA_PARAFUSADA, opcoes=(TRAVA_PARAFUSADA, TRAVA_SOLDADA, SEM_TRAVA), grupo="Trava na mesa de cima",
                  ajuda="Segura a viga contra o tombamento. Não acompanha a viga inclinada."),
        *(_mm(c, r, None, m, x, grupo="Trava na mesa de cima", se=se) for c, r, m, x, se in (
            ("trava_aba", "Aba", 30.0, 300.0, _COM_TRAVA), ("trava_t", "Espessura", 3.0, 30.0, _COM_TRAVA), ("trava_largura", "Comprimento", 40.0, 1000.0, _COM_TRAVA),
            ("trava_furo", "Da quina aos furos", 15.0, 250.0, _TRAVA_FURADA), ("trava_gabarito", "Entre as colunas", 20.0, 1000.0, _TRAVA_FURADA))),
        *_parafusos_do_apoio((_mm("borda", "Da face do pilar à primeira fila", None, 5.0, grupo=FURACAO),), "Da viga no assento."),
        _conta("linhas_no_pilar", "Filas no pilar", 0, 4, se=_NO_ANGULO), _mm("furo_no_pilar", "Da viga à primeira fila no pilar", None, 5.0, grupo=FURACAO, se=_NO_ANGULO, ajuda="Da face de baixo da viga, para baixo."),
        _passos("passos_no_pilar", "Entre as filas no pilar", se=_NO_ANGULO), _mm("gabarito_no_pilar", "Entre as colunas no pilar", None, 20.0, grupo=FURACAO, se=_NO_ANGULO),
        _mm("perna_mesa", "Perna no pilar", None, 3.0, 50.0, grupo=SOLDA), _mm("perna", "Perna nas nervuras e na trava", None, 3.0, 50.0, grupo=SOLDA),
        *_na_viga_apoiada("Da face do pilar"), *_no_apoio("Na altura do assento", False)),
    SOBRE: (
        _mm("espessura", "Espessura", None, 3.0, 300.0, ajuda="Da tampa do pilar. Em cima de outra viga, o calço tem o vão que houver entre as duas."),
        _mm("comprimento", "Comprimento", None, 40.0, 2000.0, ajuda="Ao longo da viga."), _mm("largura", "Largura", None, 40.0, 2000.0), _ACO,
        _mm("sobra", "Do eixo do apoio à ponta", None, 20.0, 2000.0, grupo="Viga", ajuda="Só na viga que acaba em cima do apoio."),
        _mm("entre_vigas", "Entre as pontas das duas vigas", None, 0.0, 200.0, grupo="Viga", ajuda="Só quando duas vigas se encontram em cima do apoio."),
        *_parafusos_do_apoio((), "Ao longo da viga, com o meio delas no eixo do apoio."),
        _mm("perna_mesa", "Perna nas mesas do pilar", None, 3.0, 50.0, grupo=SOLDA), _mm("perna", "Perna nas almas e nos enrijecedores", None, 3.0, 50.0, grupo=SOLDA),
        *_na_viga_apoiada("Do eixo do apoio"), *_no_apoio("Na viga de apoio", True)),
    JOELHO: _do_portico((EM_PE, DEITADA, NO_CANTO), (SEM_MISULA, MISULA_EMBAIXO, MISULA_EM_CIMA, MISULA_DOIS), _NO_TOPO_DO_PILAR),
    CUMEEIRA: _do_portico((NA_BISSETRIZ, A_PRUMO), (SEM_MISULA, MISULA_EMBAIXO, MISULA_EM_CIMA, MISULA_DOIS), ()),
    BASE: (
        _chapa(25.0), _mm("largura", "Largura", None, 50.0, ajuda="No sentido da largura do perfil (das mesas)."),
        _mm("comprimento", "Comprimento", None, 50.0, ajuda="No sentido da altura do perfil (da alma)."), _ACO, _CHANFRO,
        _mm("desvio_x", "Deslocar na largura", 0.0, -2000.0, 2000.0, ajuda="Do centro do pilar ao centro da chapa."),
        _mm("desvio_y", "Deslocar no comprimento", 0.0, -2000.0, 2000.0),
        Parametro("chumbador", "Tipo", ps.GANCHO, opcoes=ps.CHUMBADORES, grupo="Chumbadores"),
        Parametro("diametro", "Diâmetro", '1"', opcoes=DIAMETROS, grupo="Chumbadores"),
        Parametro("classe", "Aço", AUTOMATICO, opcoes=(AUTOMATICO, *CLASSES_DE_CHUMBADOR), grupo="Chumbadores",
                  ajuda="Automático: ASTM A193 B7 no químico, o do catálogo no parabolt e ASTM A36 nos outros."),
        _mm("embutimento", "Embutimento", None, 40.0, 3000.0, grupo="Chumbadores", ajuda="Da face do concreto ao fundo do chumbador."),
        _conta("na_largura", "Na largura", 2, 10), _conta("no_comprimento", "No comprimento", 2, 10, ajuda="Os do meio ficam só no contorno."),
        _mm("borda", "Do furo à borda", None, 5.0, grupo=FURACAO),
        _mm("passo_x", "Entre furos na largura", None, 20.0, grupo=FURACAO, ajuda="Com a largura vazia, a chapa acompanha."),
        _mm("passo_y", "Entre furos no comprimento", None, 20.0, grupo=FURACAO),
        _mm("furo", "Diâmetro do furo na chapa", None, 5.0, 200.0, grupo=FURACAO),
        _mm("graute", "Espessura do graute", 50.0, 0.0, 500.0, grupo="Graute"),
        Parametro("furos_graute", "Furos de graute", NENHUM, opcoes=(NENHUM, "1", "2", "4"), grupo="Graute"),
        _mm("diametro_graute", "Diâmetro do furo", 50.0, 10.0, 300.0, grupo="Graute", se=(("furos_graute", ("1", "2", "4")),)),
        Parametro("nervuras", "Nervuras", SEM_NERVURAS, opcoes=(SEM_NERVURAS, NAS_MESAS, NA_ALMA, NAS_DUAS, TRAVESSAS), grupo="Nervuras",
                  ajuda="Chapas em pé da placa ao perfil. Travessas: duas chapas encostadas nas pontas das mesas, ao longo da placa."),
        *(_mm(c, r, None, m, x, grupo="Nervuras", se=_COM_NERVURA) for c, r, m, x in (("h_nervura", "Altura", 50.0, 1500.0), ("t_nervura", "Espessura", 3.0, 100.0))),
        Parametro("barra", "Barra de cisalhamento", SEM_BARRA, opcoes=(SEM_BARRA, EM_CHAPA, EM_CRUZ), grupo="Barra de cisalhamento",
                  ajuda="Embaixo da placa, entra no concreto e leva a força horizontal."),
        *(_mm(c, r, None, m, x, grupo="Barra de cisalhamento", se=(("barra", (EM_CHAPA, EM_CRUZ)),), **k) for c, r, m, x, k in (
            ("b_barra", "Largura", 30.0, 1500.0, {}), ("h_barra", "Altura", 30.0, 1000.0, {"ajuda": "Da face de baixo da placa ao fundo da barra, com o graute."}),
            ("t_barra", "Espessura", 5.0, 100.0, {}))),
        *_solda(ps.CONTORNO)),
    TOPO: (
        _chapa(16.0), _mm("largura", "Largura", None, 30.0), *_SOBRAS, _ACO, _CHANFRO, *_NO_TOPO, *_parafusos(), *_solda(ps.CONTORNO), *_NO_PILAR,
        *_RECORTES),
    VIGA_SOLDADA: (                                                         # MET.29
        *_solda(ps.CONTORNO), Parametro("onde", "Onde se solda", ps.OBRA, opcoes=(ps.OBRA, ps.FABRICA), grupo=SOLDA), *_NO_PILAR,
        Parametro("aco", "Aço dos enrijecedores", "ASTM A36", opcoes=ACOS, grupo="Enrijecedores", se=(("enrijecer", (True,)),))),
    SIMPLES: (
        _chapa(9.5), _mm("largura", "Largura", None, 30.0, ajuda="Da face do apoio à ponta da chapa."), _mm("altura", "Altura", None, 30.0),
        Parametro("lado", "Posição na alma", UM_LADO, opcoes=(UM_LADO, OUTRO_LADO, DOIS_LADOS), grupo=CHAPA),
        _mm("do_topo", "Do topo do perfil à chapa", None, 0.0, ajuda="Vazio: no meio da altura do perfil."),
        _mm("folga", "Folga entre o perfil e o apoio", 10.0, 0.0, 200.0),
        Parametro("dentro", "A viga entra entre as mesas do pilar", False, grupo=CHAPA, ajuda="Na alma do pilar. Desmarcado, a viga para antes das mesas."),
        Parametro("inclinada", "Chapa inclinada com a viga", False, grupo=CHAPA, ajuda="Na viga inclinada: as bordas de cima e de baixo e as linhas de furos "
                  "acompanham a viga, e o lado soldado fica a prumo. Sem marcar, a chapa toda fica a prumo."), _ACO, _CHANFRO,
        _conta("linhas", "Linhas", 0), _conta("colunas", "Colunas", 1, 6), _passos("passos", "Entre as linhas"),
        _mm("passo_colunas", "Entre as colunas", None, 20.0, grupo=FURACAO), _mm("borda", "À borda, na altura", None, 5.0, grupo=FURACAO),
        _mm("borda_h", "À borda, no comprimento", None, 5.0, grupo=FURACAO, ajuda="Da ponta do perfil ao furo e do furo à ponta da chapa."),
        Parametro("de_mesa_a_mesa", "De uma mesa à outra do apoio", False, grupo="Reforços no apoio",
                  ajuda="Em outra viga: a chapa enche a viga de apoio, e a que chega para antes das mesas, sem recorte."),
        Parametro("atras", "Enrijecedor atrás da alma", False, grupo="Reforços no apoio", ajuda="Em outra viga: do lado oposto da alma, de mesa a mesa."),
        Parametro("travas", "Travas entre as mesas do pilar", False, grupo="Reforços no apoio", ajuda="Na alma do pilar: uma chapa deitada em cima e outra embaixo da chapa."),
        _mm("t_reforco", "Espessura deles", None, 3.0, 100.0, grupo="Reforços no apoio", ajuda="Do enrijecedor e das travas."),
        *_parafusos(), *_solda(ps.DOIS_LADOS),
        *_RECORTES),
    CANTONEIRAS: (                                                          # MET.28d
        Parametro("perfil", "Perfil", AUTOMATICO, opcoes=(AUTOMATICO, *CANTONEIRAS_DO_CATALOGO), grupo=CANTONEIRA, ajuda="Automático: a menor em que os furos cabem."),
        _mm("altura", "Comprimento", None, 30.0, grupo=CANTONEIRA),
        Parametro("lado", "Posição na alma", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO, OUTRO_LADO), grupo=CANTONEIRA),
        _mm("do_topo", "Do topo do perfil à cantoneira", None, 0.0, grupo=CANTONEIRA, ajuda="Vazio: no meio da altura do perfil."),
        _mm("folga", "Folga entre o perfil e o apoio", 10.0, 0.0, 200.0, grupo=CANTONEIRA),
        Parametro("aco", "Aço", "ASTM A36", opcoes=ACOS, grupo=CANTONEIRA),
        Parametro("na_viga", "Aba na viga", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=CANTONEIRA),
        Parametro("no_apoio", "Aba no apoio", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=CANTONEIRA,
                  ajuda="Com as duas abas soldadas, a do apoio é solda de obra."),
        _conta("linhas", "Linhas", 0), _passos("passos", "Entre as linhas"), _mm("borda", "Do furo à ponta da cantoneira", None, 5.0, grupo=FURACAO),
        _mm("furo_na_viga", "Do apoio ao furo na viga", None, 20.0, grupo=FURACAO, se=(("na_viga", (PARAFUSADA,)),)),
        _mm("entre_colunas", "Entre as colunas no apoio", None, 40.0, grupo=FURACAO, se=(("no_apoio", (PARAFUSADA,)),), ajuda="Uma de cada lado da alma da viga."),
        *_parafusos(), *_solda(ps.CONTORNO),
        Parametro("lados_no_apoio", "Lados soldados no apoio", ps.CONTORNO, opcoes=ps.LADOS, grupo=SOLDA, se=(("no_apoio", (SOLDADA,)),),
                  ajuda="Um lado: só a ponta da aba, como na calculadora."),
        *_RECORTES),
    TALAS: (
        Parametro("talas", "Talas", MESAS_E_ALMA, opcoes=(MESAS_E_ALMA, SO_MESAS, SO_ALMA), grupo=CHAPA),
        _mm("folga", "Folga entre os perfis", 10.0, 0.0, 200.0), _ACO,
        _mm("posicao", "Do início à emenda", None, 0.0, 200000.0, ajuda="Numa peça só; vazio: no meio. Entre duas peças vale o encontro delas."),
        _chapa(12.5, "t_mesa", "Espessura nas mesas", se=(("talas", (MESAS_E_ALMA, SO_MESAS)),)),
        _mm("largura", "Largura nas mesas", None, 30.0, se=(("talas", (MESAS_E_ALMA, SO_MESAS)),)),
        Parametro("internas", "Talas por dentro das mesas", False, grupo=CHAPA, se=(("talas", (MESAS_E_ALMA, SO_MESAS)),)),
        _chapa(9.5, "t_alma", "Espessura na alma", se=(("talas", (MESAS_E_ALMA, SO_ALMA)),)),
        _mm("altura", "Altura na alma", None, 30.0, se=(("talas", (MESAS_E_ALMA, SO_ALMA)),)),
        _conta("na_mesa", "Por mesa, ao longo", 2, ajuda="De cada lado da emenda, em cada uma das duas colunas.", se=(("talas", (MESAS_E_ALMA, SO_MESAS)),)),
        _mm("gabarito", "Entre as colunas da mesa", None, 20.0, grupo=FURACAO, se=(("talas", (MESAS_E_ALMA, SO_MESAS)),)),
        _conta("linhas", "Linhas na alma", 0, se=(("talas", (MESAS_E_ALMA, SO_ALMA)),)),
        _conta("colunas", "Colunas na alma", 1, 6, ajuda="De cada lado da emenda.", se=(("talas", (MESAS_E_ALMA, SO_ALMA)),)),
        _mm("passo", "Entre furos", 75.0, 20.0, grupo=FURACAO), _mm("borda", "Do furo à borda", None, 5.0, grupo=FURACAO), *_parafusos()),
    EMENDA_TOPO: (
        _chapa(16.0, ajuda="De cada uma das duas chapas."), _mm("largura", "Largura", None, 30.0), *_SOBRAS, _ACO, _CHANFRO,
        _mm("posicao", "Do início à emenda", None, 0.0, 200000.0, ajuda="Numa peça só; vazio: no meio. Entre duas peças vale o encontro delas."),
        *_NO_TOPO, *_parafusos(), *_solda(ps.CONTORNO)),
    NO: (
        _chapa(9.5), Parametro("forma", "Contorno", JUSTA, opcoes=(JUSTA, RETANGULAR, ENVOLVE), grupo=CHAPA, ajuda="A que cobre as barras vai até a borda delas e "
                                     "tem o comprimento soldado escolhido."),
        _mm("largura", "Largura", None, 30.0, se=(("forma", (RETANGULAR,)),), ajuda="Ao longo do perfil que recebe a chapa."),
        _mm("altura", "Altura", None, 30.0, se=(("forma", (RETANGULAR,)),), ajuda="Para fora dele."),
        _mm("pe", "Comprimento soldado", None, 30.0, se=(("forma", (ENVOLVE,)),), ajuda="No perfil que recebe a chapa."),
        _mm("medidas", "Medidas em múltiplos de", None, 1.0, 25.0, se=(("forma", (JUSTA, ENVOLVE)),), ajuda="Os cantos da chapa vão para fora até a medida redonda. Vazio: exatas."),
        Parametro("cantos", "Cantos da chapa", "", grupo=CHAPA, automatico=True, se=(("forma", (ENVOLVE,)),),
                  ajuda="Os da ligação calculada, em mm a partir do nó. Vazio, ou quando não cobrem as barras: os que as medidas redondas pedem."),
        _mm("margem", "Da barra à borda da chapa", 15.0, 0.0, 500.0, se=(("forma", (JUSTA, RETANGULAR)),)), _mm("folga", "Folga entre as peças", 15.0, 0.0, 200.0),
        Parametro("lado", "Posição das barras", AUTOMATICO, opcoes=(AUTOMATICO, FRENTE, ATRAS), grupo=CHAPA,
                  ajuda="Automático encosta a aba ou a alma da barra na face da chapa. O tubo fica no eixo dela, rasgado."),
        _mm("desvio", "Deslocar a chapa", 0.0, -2000.0, 2000.0, ajuda="Perpendicular a ela, a partir do eixo do perfil que a recebe."), _ACO,
        Parametro("prender", "Barras na chapa", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo="Barras"),
        Parametro("eixo", "Eixo da barra", PELO_MEIO, opcoes=(PELO_MEIO, PELO_CG), grupo="Barras",
                  ajuda="O que fica sobre a linha lançada. Pelo centro de gravidade, a cantoneira não ganha momento no plano da chapa."),
        _por_barra("recuos", "Do nó a cada barra", "Barras", "Do começo da linha lançada ao começo da barra, em mm. Vazio: o que a folga pede."),
        _mm("cobre", "Barra sobre a chapa", None, 20.0, grupo="Barras", se=(("prender", (SOLDADA,)),), ajuda="O comprimento em que a barra cobre a chapa."),
        Parametro("onde", "Solda das barras", ps.FABRICA, opcoes=(ps.FABRICA, ps.OBRA), grupo="Barras", se=(("prender", (SOLDADA,)),)),
        _conta("quantidade", "Parafusos por fila", 2, 12, se=(("prender", (PARAFUSADA,)),)),
        _por_barra("quantidades", "Por fila, em cada barra", FURACAO, "Vazio: a mesma quantidade em todas.", se=(("prender", (PARAFUSADA,)),)),
        _por_barra("gabaritos", "Linha dos furos", FURACAO, "Na cantoneira, da quina aos furos; no perfil U, entre as duas filas, e zero deixa uma só no meio; na chapa do tubo, "
                   "também. Vazio: no meio da face que encosta na chapa.", se=(("prender", (PARAFUSADA,)),)),
        _conta("n_banzo", "Por fila no banzo duplo", 0, 30, se=(("prender", (PARAFUSADA,)),), ajuda="A chapa fica entre os dois perfis. Vazio: 1,5 vez os da barra que tem mais."),
        _mm("gabarito_banzo", "Linha dos furos do banzo", None, 0.0, 500.0, grupo=FURACAO, se=(("prender", (PARAFUSADA,)),),
            ajuda="No banzo de duas cantoneiras, da quina aos furos; no de dois U, entre as duas filas, e zero deixa uma só no meio. Vazio: no meio das costas."),
        _mm("passo", "Entre furos", 60.0, 20.0, grupo=FURACAO, se=(("prender", (PARAFUSADA,)),)),
        _mm("borda", "Do furo à ponta da barra", None, 5.0, grupo=FURACAO, se=(("prender", (PARAFUSADA,)),)),
        *_NO_TUBO, *_parafusos((("prender", (PARAFUSADA,)),)), *_solda(ps.DOIS_LADOS, "Lados da chapa soldados")),
    ENRIJECEDORES: (
        _chapa(9.5), Parametro("lado", "Posição na alma", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO, OUTRO_LADO), grupo=CHAPA),
        _mm("posicao", "Do início da peça", None, 0.0, 200000.0, ajuda="Vazio: no meio."), _mm("largura", "Largura", None, 10.0),
        _mm("altura", "Altura", None, 20.0, ajuda="Vazio: de mesa a mesa. Menor, encosta na mesa de cima."),
        _mm("chanfro", "Chanfro junto da alma", 20.0, 0.0, 200.0), _ACO,
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=50, grupo="Repetir"),
        _mm("passo", "Espaçamento", 500.0, 20.0, 20000.0, grupo="Repetir"), *_solda(ps.CONTORNO)),
}
# MET.38f: cada viga com a chapa simples dela, sem o enrijecedor atrás, que é o lugar da outra
PARAMETROS[DUAS] = (
    Parametro("atravessa", "Uma chapa só, que atravessa o tubo", False, grupo=CHAPA, ajuda="No pilar de tubo: a chapa passa por um rasgo em cada parede e recebe uma viga de cada lado."),
    *(p for p in PARAMETROS[SIMPLES] if p.chave not in ("atras", "de_mesa_a_mesa")))


def padroes(tipo: str) -> dict:
    return {p.chave: p.padrao for p in PARAMETROS[tipo]}


def completos(x: LigacaoMetalica) -> dict:
    """Os parâmetros dela. O que ela não guarda, por ser de antes de o parâmetro existir, vale o padrão."""
    return {**padroes(x.tipo), **x.parametros}


def opcoes(tipo: str, chave: str, _valores: dict) -> tuple[str, ...]:
    return next(p.opcoes for p in PARAMETROS[tipo] if p.chave == chave)


def valendo(tipo: str, valores: dict) -> set[str]:
    return {p.chave for p in PARAMETROS[tipo] if all(valores.get(c) in ok for c, ok in p.se)}


def passos(texto: str, vaos: int) -> list[float]:
    """Os espaçamentos entre `vaos + 1` furos: «75», «80; 200; 80» ou «3*75»."""
    saida = []
    try:
        for t in str(texto).replace("x", "*").replace("X", "*").split(";" if ";" in str(texto) else None):
            n, _s, v = t.strip().rpartition("*")
            saida += [float(v.replace(",", "."))] * (int(n) if n else 1)
    except ValueError:
        raise LigacaoInvalida(f"não entendi os espaçamentos «{texto}»: use 75 ou 80; 200; 80 ou 3*75") from None
    if any(not math.isfinite(x) or x <= 0 for x in saida) or len(saida) > 100:
        raise LigacaoInvalida("os espaçamentos são positivos")
    if len(saida) == 1:
        return saida * vaos
    if len(saida) != vaos:
        raise LigacaoInvalida(f"{vaos + 1} linhas pedem {vaos} espaçamentos; foram dados {len(saida)}")
    return saida


def por_barra(texto: str, barras: int, rotulo: str, minimo: float = 0.0) -> list[float] | None:
    """Um valor de cada barra: «30», para todas, ou «30; 35»; None com o campo vazio."""
    if texto in (None, ""):
        return None
    try:
        v = [float(t.strip().replace(",", ".")) for t in str(texto).split(";")]
    except ValueError:
        raise LigacaoInvalida(f"{rotulo}: não entendi «{texto}»: use 30 ou 30; 35") from None
    v = v * barras if len(v) == 1 else v
    if len(v) != barras:
        raise LigacaoInvalida(f"{rotulo}: são {barras} barras, e há {len(v)} valores")
    if any(not math.isfinite(x) or not minimo <= x <= 5000.0 for x in v):
        raise LigacaoInvalida(f"{rotulo}: fora dos limites")
    return v


def conferir(tipo: str, parametros: dict) -> dict:
    """Os parâmetros completos com os padrões; `LigacaoInvalida` com o motivo."""
    if tipo not in PARAMETROS:
        raise LigacaoInvalida(f"ligação desconhecida: {tipo}")
    v = {**padroes(tipo), **{k: x for k, x in parametros.items() if k in padroes(tipo)}}
    valem = valendo(tipo, v)
    for p in PARAMETROS[tipo]:
        x = v[p.chave]
        if p.chave not in valem or p.automatico and x in (None, "", 0):
            continue
        if p.opcoes and x not in p.opcoes:
            raise LigacaoInvalida(f"{p.rotulo}: {x} não existe aqui")
        if p.grandeza or p.inteiro:
            if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or p.inteiro and x != int(x):
                raise LigacaoInvalida(f"{p.rotulo}: valor inválido")
            if p.minimo is not None and x < p.minimo - 1e-9 or p.maximo is not None and x > p.maximo + 1e-9:
                raise LigacaoInvalida(f"{p.rotulo}: fora dos limites")
    return v


# --- o que ela muda nos perfis ------------------------------------------------------------------------------------------
@dataclass
class NoPerfil:
    cortes: list = field(default_factory=list)               # [(A, B, n)]
    recortes: list = field(default_factory=list)             # [(A, B, v0, v1, raio)]
    desvios: dict = field(default_factory=dict)              # ponta → vetor
    rasgos: list = field(default_factory=list)               # [(A, B, n, largura em mm)] do tubo (MET.22b10)


def dos_perfis(edificio) -> dict[str, NoPerfil]:
    """id → os cortes, recortes e desvios de todas as ligações."""
    saida: dict[str, NoPerfil] = {}
    for x in getattr(edificio, "ligacoes_metalicas", ()):
        for i, a, b, n in x.cortes:
            saida.setdefault(i, NoPerfil()).cortes.append((a, b, n))
        for i, a, b, v0, v1, *raio in x.recortes:             # sem raio no projeto gravado antes da MET.29g
            saida.setdefault(i, NoPerfil()).recortes.append((a, b, v0, v1, *(raio or (0.0,))))
        for i, ponta, d in x.desvios:
            saida.setdefault(i, NoPerfil()).desvios[ponta] = d
        for i, *rasgo in x.rasgos:
            saida.setdefault(i, NoPerfil()).rasgos.append(tuple(rasgo))
    return saida


def sem_os_rasgos(edificio, x: LigacaoMetalica) -> list[str]:
    """Os tubos que esta ligação solda na chapa de nó sem dizer o rasgo deles: a de um arquivo de antes da MET.22b10, que ainda não se refez."""
    from estructo.modelo.perfis_metalicos import catalogo
    if x.tipo != NO or not x.criadas or x.parametros.get("prender") != SOLDADA:
        return []
    cortadas, com = {i for i, *_c in x.cortes}, {i for i, *_r in x.rasgos}
    return [b.id for b in edificio.barras_metalicas if b.id in cortadas - com and b.perfil in catalogo() and catalogo()[b.perfil].forma in ("TR", "TC")]


# --- consultas ----------------------------------------------------------------------------------------------------------
def da_peca(edificio, ident: str) -> LigacaoMetalica | None:
    """A ligação que criou a chapa, o grupo de parafusos ou a solda."""
    return next((x for x in edificio.ligacoes_metalicas if ident in x.criadas.values()), None)


def das_pecas(edificio, ids) -> list[LigacaoMetalica]:
    ids = set(ids)
    return [x for x in edificio.ligacoes_metalicas if ids.intersection(x.pecas)]


def proximo_nome(edificio, tipo: str, fora=()) -> str:
    usados, k = {x.nome for x in edificio.ligacoes_metalicas} | set(fora), 1
    while f"{PREFIXOS[tipo]}{k}" in usados:
        k += 1
    return f"{PREFIXOS[tipo]}{k}"


def inteiras(edificio, ids) -> list[str]:
    """As ligações com todas as peças que ligam entre as escolhidas, e o que elas criaram: vão junto na cópia, no giro e na translação."""
    ids, saida = set(ids), []
    for x in edificio.ligacoes_metalicas:
        if x.pecas and ids.issuperset(x.pecas):
            saida += [i for i in (x.id, *x.criadas.values()) if i not in ids]
    if saida:
        existem = {o.id for c in ps.CAMPOS for o in getattr(edificio, c)} | {x.id for x in edificio.ligacoes_metalicas}
        saida = [i for i in saida if i in existem]
    return saida


def sem_as_pecas(edificio, ids) -> list[str]:
    """O que sai quando estas peças são apagadas: a ligação que perde uma peça, uma chapa ou os parafusos,
    com tudo o que ela criou. Meia ligação deixaria o perfil cortado sem motivo."""
    ids, saida = set(ids), []
    existem = {o.id for c in ps.CAMPOS for o in getattr(edificio, c)} if edificio.ligacoes_metalicas else set()
    soldas = {s.id for s in edificio.soldas_metalicas}
    for x in edificio.ligacoes_metalicas:
        minhas = [i for i in x.criadas.values() if i in existem]
        if ids.intersection(x.pecas) or x.id in ids or ids.intersection(minhas) - soldas:
            saida += [i for i in (x.id, *minhas) if i not in ids]
    return saida


# --- comandos -----------------------------------------------------------------------------------------------------------
_LISTA_DO_TIPO = {"ChapaMetalica": "chapas_metalicas", "ParafusosMetalicos": "parafusos_metalicos", "SoldaMetalica": "soldas_metalicas"}


def lancar(edificio, ligacoes, descricao: str = "", puladas: list | None = None):
    """A diferença que cria as ligações ou, das que já estão no edifício, que as refaz com os parâmetros dados. Com `puladas`, a que não cabe fica
    de fora e o motivo entra na lista; sem ela, a primeira que não cabe recusa tudo. As escravas da mestre que muda se refazem junto (MET.29e); a que não
    cabe com o detalhe novo fica sem chapas e com o motivo em `problema`."""
    from estructo.geometria.ligacoes_metalicas import gerar, muitas
    from estructo.modelo import comandos as cm
    from estructo.modelo.ligacoes_iguais import a_refazer
    ligacoes = [copy.deepcopy(x) for x in ([ligacoes] if isinstance(ligacoes, LigacaoMetalica) else ligacoes)]
    if not ligacoes:
        raise cm.ComandoRecusado("nenhuma ligação a criar")
    existentes = {x.id: x for x in edificio.ligacoes_metalicas}
    try:
        for x in ligacoes:
            x.parametros = conferir(x.tipo, x.parametros)
        with muitas(edificio, len(ligacoes)):
            fora: list[Pulada] = []
            while True:
                pares, novas_fora, sem = [], [], {q.id for q in fora}
                vivas = [x for x in ligacoes if x.id not in sem]
                escravas = a_refazer(edificio, vivas)
                aqui = _acumulador(edificio, [*vivas, *escravas])
                for x in ligacoes:
                    if x.id in sem:
                        continue
                    try:
                        pares.append((x, gerar(aqui, x)))
                    except LigacaoInvalida as erro:
                        if puladas is None:
                            raise
                        novas_fora.append(Pulada(str(erro), x.id))
                        continue
                    _acumular(aqui, *pares[-1])
                fora += novas_fora
                if not any(q.id in existentes for q in novas_fora):
                    break                            # senão, a que já existia fica como está, e as outras têm de contar com as peças dela
            if puladas is not None:
                puladas += fora
        if not pares:
            raise LigacaoInvalida(puladas[0])
        with muitas(edificio, len(escravas)):
            for x in escravas:
                pares.append(_refeita(aqui, x))
    except LigacaoInvalida as erro:
        nome = f"{x.nome}: " if len(ligacoes) > 1 and puladas is None else ""
        raise cm.ComandoRecusado(nome + str(erro)) from None
    dif = _diferenca(edificio, pares)
    ligacoes = [x for x, _f in pares]
    novas = [x.nome for x in ligacoes if x.id not in existentes]
    dadas = [x.nome for x in ligacoes[:len(ligacoes) - len(escravas)]]
    texto = descricao or (f"Criar {_nomes(novas)}" if novas else f"Alterar {_nomes(dadas)}")
    if escravas and not descricao:
        texto += f" e {len(escravas)} {'escrava' if len(escravas) == 1 else 'escravas'}"
    return cm.Diferenca(texto, edificio.id, criados=dif[0], alterados=dif[1], apagados=dif[2])


def _acumulador(edificio, refeitas=()):
    """Cópia para gerar uma ligação depois da outra, sem as peças antigas das que se refazem: o parafuso que vai sair não dispensa o da ligação vizinha."""
    novo, saem = copy.copy(edificio), {i for x in refeitas for i in x.criadas.values()}
    for campo in ps.CAMPOS:
        setattr(novo, campo, [o for o in getattr(edificio, campo) if o.id not in saem])
    ids = {x.id for x in refeitas}
    novo.ligacoes_metalicas = [_com_o_feito(x) if x.id in ids else x for x in edificio.ligacoes_metalicas]
    return novo


def _com_o_feito(x: LigacaoMetalica, feito=None) -> LigacaoMetalica:
    """Cópia da ligação com as peças e os cortes que ela acaba de gerar; sem `feito`, a que ainda vai se refazer: os de antes já não valem."""
    novo = copy.copy(x)
    novo.criadas = {k: o.id for k, o in feito.objetos().items()} if feito is not None else {}
    novo.cortes, novo.recortes, novo.desvios = (list(feito.cortes), list(feito.recortes), list(feito.desvios)) if feito is not None else ([], [], [])
    return novo


def _acumular(edificio, x: LigacaoMetalica, feito) -> None:
    """A ligação seguinte da mesma ação enxerga o que esta pôs: a viga do outro lado da alma usa os mesmos parafusos e enrijecedores."""
    minhas = set(x.criadas.values())
    for campo, novos in zip(ps.CAMPOS, (feito.chapas, feito.parafusos, feito.soldas)):
        setattr(edificio, campo, [o for o in getattr(edificio, campo) if o.id not in minhas] + list(novos.values()))
    feita, lista = _com_o_feito(x, feito), edificio.ligacoes_metalicas
    edificio.ligacoes_metalicas = [feita if y.id == x.id else y for y in lista] if any(y.id == x.id for y in lista) else [*lista, feita]


def _nomes(nomes) -> str:
    return ", ".join(nomes) if len(nomes) <= 3 else f"{len(nomes)} ligações"


def _diferenca(edificio, pares) -> tuple[tuple, tuple, tuple]:
    """(criados, alterados, apagados) para as ligações ficarem com o que se gerou (None: ela fica sem peça nenhuma)."""
    from estructo.modelo import comandos as cm
    listas = {t: getattr(edificio, c) for t, c in _LISTA_DO_TIPO.items()}
    antigas = {o.id: (t, k, o) for t, lista in listas.items() for k, o in enumerate(lista)}
    existentes = {x.id: (k, x) for k, x in enumerate(edificio.ligacoes_metalicas)}
    contas = {t: len(lista) for t, lista in listas.items()}
    n = len(existentes)
    criados, alterados, apagados = [], [], []
    for x, feito in pares:
        novas: dict[str, str] = {}
        objetos = list(feito.objetos().items()) if feito is not None else []
        for chave, o in objetos:
            velha = antigas.get(x.criadas.get(chave, ""))
            if velha is not None and velha[0] == type(o).__name__:
                o.id, o.revisao = velha[2].id, velha[2].revisao
            novas[chave] = o.id
        for chave, o in objetos:
            t = type(o).__name__
            o.nome = f"{x.nome}.{chave}"
            if isinstance(o, ps.SoldaMetalica):
                o.principal, o.secundarias = novas.get(o.principal, o.principal), [novas.get(i, i) for i in o.secundarias]
            velha = antigas.get(o.id)
            if velha is not None and isinstance(o, ps.SoldaMetalica):
                o.manda = velha[2].manda                              # AS.2: refazer a ligação não desfaz a escolha
            if velha is None:
                criados.append(cm.Entrada(o.id, t, "", contas[t], o))
                contas[t] += 1
            elif velha[2] != o:
                alterados.append(cm.Entrada(o.id, t, "", antes=copy.deepcopy(velha[2]), depois=o))
        for i in x.criadas.values():
            if i not in novas.values() and i in antigas:
                t, k, o = antigas[i]
                apagados.append(cm.Entrada(i, t, "", k, o))
        x.criadas = novas
        x.cortes, x.recortes, x.desvios, x.rasgos = map(list, (feito.cortes, feito.recortes, feito.desvios, feito.rasgos) if feito is not None else ([],) * 4)
        if feito is not None:
            x.problema = ""
        if x.id not in existentes:
            criados.append(cm.Entrada(x.id, "LigacaoMetalica", "", n, x))
            n += 1
        elif existentes[x.id][1] != x:
            alterados.append(cm.Entrada(x.id, "LigacaoMetalica", "", antes=copy.deepcopy(existentes[x.id][1]), depois=x))
    return tuple(criados), tuple(alterados), tuple(apagados)


def _vez(x: LigacaoMetalica) -> int:
    """A ordem de refazer: quem lê a barra vem depois de quem a põe no lugar."""
    return 1 + DEPOIS_DAS_PONTAS.index(x.tipo) if x.tipo in DEPOIS_DAS_PONTAS else 0


def ajustar_ligacoes(edificio, dif):
    """A diferença com as ligações das peças mudadas refeitas, na mesma ação (um Ctrl+Z desfaz tudo)."""
    if not getattr(edificio, "ligacoes_metalicas", None):
        return dif
    from estructo.modelo import comandos as cm
    do_comando = {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados)}
    mudaram = {e.id for e in dif.alterados}
    # a que sai ou muda podia dividir parafusos ou enrijecedores com a do outro lado do mesmo pilar
    mudaram |= {i for e in (*dif.apagados, *dif.alterados) if e.tipo == "LigacaoMetalica" for i in (e.objeto or e.antes).pecas}
    podem = [x for x in edificio.ligacoes_metalicas if x.id not in do_comando and not any(e.id in x.pecas for e in dif.apagados)]
    # e a que se refaz também: a do outro lado, sozinha, ficaria sem os parafusos comuns
    mudaram |= {x.pecas[1] for x in podem if x.tipo in (*DE_PONTA, DUAS) and mudaram.intersection(x.pecas)}
    alvo = [x for x in podem if mudaram.intersection(x.pecas)]
    # a que nasce ou se refaz na ponta da barra muda o plano em que ela corre, e a chapa em volta do pilar e o cruzamento a acompanham
    novas = [e.objeto for e in dif.criados if e.tipo == "LigacaoMetalica"]
    alvo += [x for x in podem if x not in alvo and x.tipo in DEPOIS_DAS_PONTAS
             and any(_vez(y) <= _vez(x) and set(y.pecas).intersection(x.pecas if x.tipo == CRUZAMENTO else x.pecas[-1:]) for y in (*alvo, *novas))]
    if not alvo:
        return dif
    depois = _depois(edificio, dif)
    ids = {x.id for x in alvo}
    alvo = [x for x in depois.ligacoes_metalicas if x.id in ids]
    extra = _refeitas(depois, alvo)
    if not any(extra):
        return dif
    return cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, *extra))


def refazer(edificio, ids, descricao: str = "Refazer ligações"):
    """A diferença que refaz as ligações destas peças com o edifício como está; None quando nada muda. É para quem altera a peça sem passar por
    `ajustar_ligacoes`."""
    from estructo.modelo import comandos as cm
    alvo = [copy.deepcopy(x) for x in das_pecas(edificio, ids)]
    extra = _refeitas(edificio, alvo) if alvo else ((), (), ())
    return cm.Diferenca(descricao, edificio.id, *extra) if any(extra) else None


def _refeitas(edificio, alvo) -> tuple[tuple, tuple, tuple]:
    from estructo.geometria.ligacoes_metalicas import muitas
    alvo = sorted(alvo, key=_vez)
    pares, edificio_ = [], _acumulador(edificio, alvo)
    with muitas(edificio, len(alvo)):
        for x in alvo:
            pares.append(_refeita(edificio_, copy.deepcopy(x)))
    return _diferenca(edificio, pares)


def _refeita(edificio_, x: LigacaoMetalica) -> tuple:
    """(x, o que ela gera); None e o motivo em `problema` quando não cabe."""
    from estructo.geometria.ligacoes_metalicas import gerar
    try:
        feito = gerar(edificio_, x)
        _acumular(edificio_, x, feito)
    except LigacaoInvalida as erro:
        feito, x.problema = None, str(erro)
    return x, feito


def mexidas(edificio, ids) -> set[str]:
    """Das ligações `ids`, as que já não têm no modelo as peças que elas geram: alguém trocou, tirou ou moveu uma chapa, um parafuso ou uma solda."""
    alvo = [x for x in edificio.ligacoes_metalicas if x.id in ids]
    if not alvo:
        return set()
    criados, alterados, apagados = _refeitas(edificio, alvo)
    mudaram = {e.id for e in (*alterados, *apagados)}
    return {x.id for x in alvo if x.id in mudaram or mudaram.intersection(x.criadas.values())}


def _depois(edificio, dif):
    """O edifício com a diferença aplicada, sem copiar o que não muda."""
    novo = copy.copy(edificio)
    fora = {e.id for e in dif.apagados}
    troca = {e.id: e.depois for e in dif.alterados}
    por_campo: dict[tuple[str, str], list] = {}
    from estructo.modelo.comandos import LISTAS
    for e in dif.criados:
        por_campo.setdefault((e.pavimento_id, LISTAS.get(e.tipo, "")), []).append(e.objeto)

    def lista(xs, chave):
        return [troca.get(o.id, o) for o in xs if o.id not in fora] + por_campo.get(chave, [])
    for campo in ("pilares", "barras_metalicas", "ligacoes_metalicas", *ps.CAMPOS):
        setattr(novo, campo, lista(getattr(edificio, campo), ("", campo)))
    novo.pavimentos = []
    for pav in edificio.pavimentos:
        p = copy.copy(pav)
        p.vigas = lista(pav.vigas, (pav.id, "vigas"))
        novo.pavimentos.append(p)
    return novo


def _somar(edificio, dif, criados, alterados, apagados) -> tuple[tuple, tuple, tuple]:
    """As entradas do comando com as das ligações por cima: o mesmo objeto sai uma vez só, de como estava antes do comando a como fica depois."""
    from estructo.modelo import comandos as cm
    novas = {e.id: e for e in alterados}
    saem = {e.id for e in apagados}
    c = []
    for e in dif.criados:
        if e.id in saem:
            continue
        c.append(cm.Entrada(e.id, e.tipo, e.pavimento_id, e.indice, novas.pop(e.id).depois) if e.id in novas else e)
    a, sairam = [], []
    for e in dif.alterados:
        if e.id in saem:
            sairam.append((e.id, e.antes))
        elif e.id in novas:
            depois = novas.pop(e.id).depois
            if depois != e.antes:
                a.append(cm.Entrada(e.id, e.tipo, e.pavimento_id, antes=e.antes, depois=depois))
        else:
            a.append(e)
    antes = dict(sairam)
    nascidos = {e.id for e in dif.criados}
    lugar = {o.id: k for c in ("ligacoes_metalicas", *ps.CAMPOS) for k, o in enumerate(getattr(edificio, c))}       # o de antes do comando
    ap = [cm.Entrada(e.id, e.tipo, e.pavimento_id, lugar.get(e.id, e.indice), antes.get(e.id, e.objeto)) for e in apagados if e.id not in nascidos]
    return (*c, *criados), (*a, *novas.values()), (*dif.apagados, *ap)


# --- mover, girar, espelhar e arquivo -----------------------------------------------------------------------------------
def _nos_pontos(x: LigacaoMetalica, ponto, vetor) -> None:
    x.cortes = [(i, ponto(a), ponto(b), vetor(n)) for i, a, b, n in x.cortes]
    x.recortes = [(i, ponto(a), ponto(b), *resto) for i, a, b, *resto in x.recortes]
    x.desvios = [(i, k, vetor(d)) for i, k, d in x.desvios]
    x.rasgos = [(i, ponto(a), ponto(b), vetor(n), largura) for i, a, b, n, largura in x.rasgos]


def transladar(x: LigacaoMetalica, dx: float, dy: float, dz: float = 0.0) -> None:
    _nos_pontos(x, lambda p: (p[0] + dx, p[1] + dy, p[2] + dz), lambda v: v)


def transformar_em_planta(x: LigacaoMetalica, ponto) -> None:
    o = ponto((0.0, 0.0))

    def vetor(v):
        q = ponto((v[0], v[1]))
        return q[0] - o[0], q[1] - o[1], v[2]
    _nos_pontos(x, lambda p: (*ponto(p[:2]), p[2]), vetor)


def trocar_ids(x: LigacaoMetalica, mapa: dict[str, str]) -> None:
    x.pecas = [mapa.get(i, i) for i in x.pecas]
    x.criadas = {k: mapa[i] for k, i in x.criadas.items() if i in mapa}
    x.mestre = mapa.get(x.mestre, x.mestre)                  # a cópia da escrava sem a mestre continua a segui-la
    for campo in ("cortes", "recortes", "desvios", "rasgos"):
        setattr(x, campo, [(mapa.get(i, i), *resto) for i, *resto in getattr(x, campo)])


def _em_tuplas(v):
    return tuple(_em_tuplas(x) for x in v) if isinstance(v, (list, tuple)) else v


def construir_ligacao(dados: dict, construir) -> LigacaoMetalica:
    dados = {**dados, **{k: [_em_tuplas(x) for x in dados[k]] for k in ("cortes", "recortes", "desvios", "rasgos") if isinstance(dados.get(k), list)}}
    return construir(LigacaoMetalica, dados, "ligação")


def validar_ligacoes(ligacoes) -> list[str]:
    erros, vistos = [], set()
    for x in ligacoes:
        nome = x.nome if isinstance(x.nome, str) and x.nome.strip() else "Ligação sem nome"
        if nome in vistos:
            erros.append(f"duas ligações com o nome {nome}.")
        vistos.add(nome)
        if x.tipo not in TIPOS:
            erros.append(f"{nome}: tipo de ligação desconhecido.")
        if not all(ps._numeros(p, 3) for _i, a, b, n in x.cortes for p in (a, b, n)):  # noqa: SLF001
            erros.append(f"{nome}: corte inválido.")
    return erros
