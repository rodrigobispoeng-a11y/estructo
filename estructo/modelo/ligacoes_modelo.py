"""As macros de ligação da estrutura metálica (MET.28, pedido do Eng. Rodrigo de 25/12/2026): uma por ligação, como no Advance Steel, só com
as opções que o escritório usa. Sem Qt.

A macro guarda as peças que liga e os parâmetros, e cria chapas, parafusos ou chumbadores e soldas comuns do modelo (`pecas_soldadas`), com
os mesmos ids a cada vez que se refaz. O corte da ponta dos perfis, o recorte das mesas e o lugar da barra encostada na chapa de nó ficam
guardados nela, no espaço, e quem desenha ou fabrica o perfil os lê daqui (`do_perfil`). A geometria está em `geometria.ligacoes_metalicas`.

Nada disto entra no cálculo: o pórtico continua com as peças de eixo a eixo, e a resistência se confere na calculadora «Ligação metálica».
"""
from __future__ import annotations

import contextlib
import copy
import itertools
import math
import re
from dataclasses import dataclass, field, replace

from estructo.aco.materiais import CHUMBADORES as DOS_CHUMBADORES
from estructo.aco.materiais import PARAFUSOS as DOS_PARAFUSOS
from estructo.aco.materiais import NomesDosAcos, NomesDosMeios
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import Parametro
from estructo.modelo.elementos import _novo_id

BASE, TOPO, SIMPLES = "Placa de base", "Chapa de topo", "Chapa simples na alma"
TALAS, EMENDA_TOPO = "Emenda com talas", "Emenda com chapa de topo"
NO, ENRIJECEDORES, VIGA_SOLDADA, CANTONEIRAS = "Chapa de nó", "Enrijecedores", "Viga soldada", "Cantoneiras na alma"
CANTONEIRA = "Cantoneira nas almas"                         # AS.9u4: a do contorno dos vãos da cobertura
SUPORTE = "Suporte de terça"                                # MET.9m
SUPORTE_DA_LONGARINA = "Suporte de longarina"               # MET.9q: a mesma chapa, deitada na face do pilar
SUPORTES = (SUPORTE, SUPORTE_DA_LONGARINA)
JOELHO, CUMEEIRA = "Joelho de pórtico", "Cumeeira"            # AS.4h
MONTADA = "Montada à mão"                                    # AS.3b: chapas, parafusos e soldas soltos guardados como modelo
REFORCO = "Chapa de reforço da alma"                       # MET.25j
ENCONTRO = "Recorte no encontro"                            # MET.34: só corta o perfil, sem chapa nem solda
NA_PONTA = "Recorte na ponta"                               # MET.42: o corte livre da ponta, sem outra peça
ABERTURA = "Abertura na alma"                               # MET.42d
SO_CORTAM = (ENCONTRO, NA_PONTA, ABERTURA)
ASSENTO, SOBRE = "Viga em assento", "Viga sobre o apoio"      # MET.14k3
MESAS, CRUZAMENTO, EM_VOLTA = "Chapas nas mesas da viga", "Cruzamento em X", "Chapa em volta do pilar"          # MET.38b
TAMPA, DUAS = "Tampa de perfil", "Duas vigas no mesmo apoio"   # MET.38f
TRAVEJAMENTO = "Travejamento de perfis duplos"               # MET.14l2h
TIPOS = (BASE, TOPO, VIGA_SOLDADA, MESAS, SIMPLES, DUAS, CANTONEIRAS, CANTONEIRA, ASSENTO, SOBRE, JOELHO, CUMEEIRA, TALAS, EMENDA_TOPO, NO, CRUZAMENTO, EM_VOLTA, ENRIJECEDORES, REFORCO, SUPORTE, SUPORTE_DA_LONGARINA, ENCONTRO, NA_PONTA, ABERTURA, TAMPA, TRAVEJAMENTO, MONTADA)
PREFIXOS = {BASE: "PB", TOPO: "CT", SIMPLES: "CA", TALAS: "ET", EMENDA_TOPO: "EC", NO: "CN", ENRIJECEDORES: "EN", VIGA_SOLDADA: "SV", CANTONEIRAS: "CL", CANTONEIRA: "CD",
            JOELHO: "JO", CUMEEIRA: "CM", ASSENTO: "VA", SOBRE: "SB",
            SUPORTE: "ST", SUPORTE_DA_LONGARINA: "SL", ENCONTRO: "RE", NA_PONTA: "RP", ABERTURA: "AB", REFORCO: "RA", MONTADA: "LM",
            MESAS: "MV", CRUZAMENTO: "CX", EM_VOLTA: "CV", TAMPA: "TP", DUAS: "DV", TRAVEJAMENTO: "TV"}
DE_PONTA = (TOPO, SIMPLES, VIGA_SOLDADA, CANTONEIRAS, CANTONEIRA, ASSENTO, MESAS)                    # a ponta de uma viga ou barra num apoio
DE_EMENDA = (TALAS, EMENDA_TOPO)
DE_PORTICO = (JOELHO, CUMEEIRA)
CORTAM_O_PILAR = (BASE, *DE_EMENDA, *DE_PORTICO)          # mudam até onde vai a chapa de reforço da alma
DE_UMA_PECA = (BASE, ENRIJECEDORES, NA_PONTA, ABERTURA, TAMPA)
CAMPOS_DO_PERFIL = ("cortes", "recortes", "desvios", "rasgos", "bocas", "vazios")      # o que a ligação muda nos perfis
DO_ESPELHO = ("viradas", "trocadas", "invertidas")        # os campos com as peças que o espelho deixou com um eixo ao contrário
# as medidas que se contam num eixo da peça: as que mudam de valor quando ele se vira
NOS_EIXOS = ("lado", "posicao", "inclina_largura", "inclina_altura", "desvio", "desvio_x", "desvio_y", "do_topo", "passos", "sobra_cima", "sobra_baixo",
             "recorte_cima", "recorte_baixo")
INTEIRA = 2                                                 # nos desvios, no lugar da ponta: a barra toda (a terça que sobe para cima da viga)
DEPOIS_DAS_PONTAS = (EM_VOLTA, CRUZAMENTO)                    # leem onde as ligações das pontas deixaram a barra: refazem-se nesta ordem, depois delas

UM_LADO, OUTRO_LADO, DOIS_LADOS = "De um lado", "Do outro lado", "Dos dois lados"
MESAS_E_ALMA, SO_MESAS, SO_ALMA = "Mesas e alma", "Só mesas", "Só alma"
PARAFUSADA, SOLDADA = "Parafusada", "Soldada"
ENTRE_AS_COSTAS, CHAPA_POR_FORA, CANTONEIRA_DOBRADA = "Chapa entre as costas", "Chapa por fora", "Cantoneira dobrada"
EM_CIMA, EMBAIXO, NAS_DUAS_FACES = "Em cima", "Embaixo", "Nas duas faces"
NO_BANZO_DUPLO = "Soldada, com o banzo duplo parafusado"
JUSTA, RETANGULAR, ENVOLVE = "Acompanha as barras", "Retangular", "Cobre as barras"          # a última, como a da calculadora (MET.29h)
PELO_MEIO, PELO_CG = "Pelo meio do perfil", "Pelo centro de gravidade"
NENHUM = "Nenhum"
NO_MEIO, NAS_ABAS = "No meio, entre cantoneiras de costas", "No alinhamento das abas, uma por cantoneira"          # MET.37f
UMA_POR_PERFIL = "No meio, uma chapa em cada perfil"         # como era antes da MET.37e, na quebra do banzo e no apoio
PELAS_COSTAS, POR_DENTRO = "Pelas costas da alma", "Por dentro do perfil"
SEM_NERVURA, COM_NERVURA, NERVURA_CENTRAL = "Sem nervura", "Com nervura", "Nervura central"
NERVURAS = (COM_NERVURA, NERVURA_CENTRAL)
CHANFRO_DA_CENTRAL = 0.5                                    # do comprimento da nervura, a 45°, quando o usuário não diz outro (D-4070)
NO_EIXO = 0.005                                             # m: a ponta está no eixo da terça
EM_PE, DEITADA, NO_CANTO, NA_BISSETRIZ = "Em pé, na mesa do pilar", "Deitada, no topo do pilar", "Na diagonal do canto", "Na bissetriz das duas vigas"
A_PRUMO = "Em pé"
SEM_MISULA, MISULA_EMBAIXO, MISULA_EM_CIMA, MISULA_DOIS = MISULAS = "Sem mísula", "Embaixo da viga", "Em cima da viga", "Embaixo e em cima"
_COM_MISULA = (("misula", MISULAS[1:]),)
PONTA_RETA, PONTA_INCLINADA, PONTA_CONTINUA = "Reta, acima da viga", "Na inclinação da viga", "Continua para cima"
NO_INICIO, NO_FIM, NAS_DUAS_PONTAS = "No início da peça", "No fim da peça", "Nas duas pontas"
RETO, MEIA_ESQUADRIA = "Reto", "Meia esquadria"
CIRCULAR, QUADRADA = "Redonda", "Retangular"
NA_FACE, ANTES_DAS_MESAS = "Na face que encontra", "Antes das mesas"
NO_ANGULO, NO_ESQUADRO = "No ângulo da face", "No esquadro da peça"
NA_CANTONEIRA, NO_CONSOLE, NA_CHAPA = "Cantoneira", "Console de chapas, com nervura", "Chapa grossa"          # MET.14k3
TRAVA_PARAFUSADA, TRAVA_SOLDADA, SEM_TRAVA = "Cantoneira parafusada", "Cantoneira soldada nas pontas", "Sem trava"
CHAPA_NO_MEIO, UM_PARAFUSO = "Chapa no meio, uma barra interrompida", "Um parafuso, as duas barras contínuas"          # MET.38b
SEM_NERVURAS, NAS_MESAS, NA_ALMA, NAS_DUAS, TRAVESSAS = "Sem nervuras", "Nas mesas", "Na alma", "Nas mesas e na alma", "Travessas dos dois lados"          # MET.38d
SEM_BARRA, EM_CHAPA, EM_CRUZ = "Sem barra", "Uma chapa", "Em cruz"
REDONDA = "Redonda"                                         # MET.38f
LINGUA, SANDUICHE = "Chapa no rasgo do tubo, parafusada de um lado", "Chapa no rasgo do tubo e chapas dos dois lados"
AUTOMATICO, FRENTE, ATRAS = "Automático", "À frente da chapa", "Atrás da chapa"
CLASSES = NomesDosMeios(DOS_PARAFUSOS, ("ASTM A325", "ASTM A490", "ASTM A307"))
DO_CATALOGO = "Do catálogo"
CLASSES_DE_CHUMBADOR = NomesDosMeios(DOS_CHUMBADORES, ("ASTM A36", "ASTM A193 B7", "ASTM A572 Gr. 50", "ASTM A307", "SAE 1020", "CA-50", DO_CATALOGO))


COSSENO_DO_CORTE = 0.3           # entre a normal do corte e o eixo da peça: daí para menos o corte sai no esquadro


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
    desvios: list = field(default_factory=list)              # [(barra, ponta 0 ou 1 ou INTEIRA, vetor)]: para onde ela sai do eixo
    rasgos: list = field(default_factory=list)               # [(tubo, A, B, n, largura)]: um por parede, de A a B na face de fora; n, a normal da chapa; mm
    bocas: list = field(default_factory=list)                # [(tubo, A, O, eixo, raio)]: o corte em A segue o cilindro do outro tubo (MET.34b)
    vazios: list = field(default_factory=list)            # [(peça, A, B, v0, v1, raio)]: na alma, de A a B e de v0 a v1 (m, do centro), com o raio nos cantos (MET.42d)
    problema: str = ""                                       # por que não se refez depois de uma mudança do modelo
    revisao: int = 0
    id: str = field(default_factory=_novo_id)
    comuns: list[str] = field(default_factory=list)          # as chapas de outra ligação do nó que esta também usa (AS.3b, D-3546)
    mestre: str = ""                                         # a ligação que esta segue (MET.29e); o grupo se lê em `ligacoes_iguais`
    viradas: list[str] = field(default_factory=list)         # os perfis em U que o espelho pôs de cabeça para baixo: o «em cima» das medidas é o de antes (D-4241)
    trocadas: list[str] = field(default_factory=list)        # os que ele deixou com a largura ao contrário: «de um lado» da alma é o mesmo lado de antes (D-4245)
    invertidas: list[str] = field(default_factory=list)      # os que passaram a começar pela outra ponta: a posição se conta da ponta de antes (D-4245)

    @property
    def pontas(self) -> set[tuple[str, str]]:
        """{(viga, apoio)} das pontas que esta ligação ocupa: em cada uma só cabe uma."""
        return {(i, self.pecas[1]) for i in (self.pecas[0], *self.pecas[2:3])} if self.tipo == DUAS else {tuple(self.pecas[:2])} if self.tipo in DE_PONTA else set()


# --- parâmetros ---------------------------------------------------------------------------------------------------------
CHAPA, FURACAO, PARAFUSOS_, SOLDA, RECORTE, DA_CANTONEIRA = "Chapa", "Furos: quantidade e posição", "Parafusos", "Solda", "Recortes do perfil", "Cantoneira"
CORTE = "Corte do perfil"
VAZIO = "Abertura"
ALMA_RECORTADA = "Reforço da alma recortada"


DIAMETROS = ('3/8"', '1/2"', '5/8"', '3/4"', '7/8"', '1"', '1 1/4"', '1 1/2"', '1 3/4"', '2"')          # os de `aco.fabricacao.PARAFUSOS`
ACOS = NomesDosAcos(("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588", "NBR 6648 CG-26", "NBR 6648 CG-28", "NBR 5008 CGR 400"))          # para chapas
# as de abas iguais do catálogo, de 2" para cima, da menor à maior (MET.28d)
CANTONEIRAS_DO_CATALOGO = tuple(f'L {aba}" × {t}"' for aba, ts in (
    ("2", ("3/16", "1/4", "5/16", "3/8")), ("2.1/2", ("3/16", "1/4", "5/16", "3/8")), ("3", ("3/16", "1/4", "5/16", "3/8", "1/2")), ("3.1/2", ("1/4", "5/16", "3/8")),
    ("4", ("1/4", "5/16", "3/8", "7/16", "1/2")), ("5", ("1/4", "5/16", "3/8", "1/2", "5/8")), ("6", ("3/8", "1/2", "5/8", "3/4")), ("8", ("5/8", "3/4"))) for t in ts)


def _mm(chave, rotulo, padrao, minimo=0.0, maximo=5000.0, grupo=CHAPA, casas=1, **k) -> Parametro:
    """`padrao` None: a macro escolhe."""
    return Parametro(chave, rotulo, padrao, "comprimento_armadura", minimo=minimo, maximo=maximo, casas=casas, grupo=grupo, automatico=padrao is None, **k)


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
            _mm("perna", "Perna do filete", None, 3.0, 50.0, grupo=SOLDA, ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças; na chapa simples em tubo, a que resiste à chapa.",
                se=(*se, ("solda", (ps.FILETE,)))))


PROPRIAS = "pernas"                                          # MET.36d: as soldas com perna diferente das outras da ligação (D-3843)
PERNA_MENOR, PERNA_MAIOR = 3.0, 50.0                        # mm


def _com_as_proprias(ps_: tuple[Parametro, ...]) -> tuple[Parametro, ...]:
    """Com o parâmetro das pernas próprias logo depois da última perna do grupo da solda."""
    k = max(k for k, p in enumerate(ps_) if p.chave == "perna")
    novo = Parametro(PROPRIAS, "Pernas próprias", "", grupo=SOLDA, automatico=True, so_dado=True, se=ps_[k].se,
                     ajuda="As soldas mudadas sozinhas no desenho, em mm: P2/CH1 = 8 é a da chapa CH1 na segunda peça da ligação. Vazio: todas seguem a perna de cima.")
    return (*ps_[:k + 1], novo, *ps_[k + 1:])


def _inclina(chave, rotulo, ajuda) -> Parametro:
    return Parametro(chave, rotulo, 0.0, "angulo", minimo=-math.radians(60), maximo=math.radians(60), casas=1, grupo="Inclinação", ajuda=ajuda)


_RETO = (("forma", (RETO,)),)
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
_COM_PARAFUSOS = (("uniao", (PARAFUSADA,)),)

_RECORTES = (_mm("recorte_cima", "Altura em cima", None, 0.0, 2000.0, grupo=RECORTE, ajuda="Vazio: o que a mesa da viga de apoio pede. Zero: sem recorte."),
             _mm("recorte_baixo", "Altura embaixo", None, 0.0, 2000.0, grupo=RECORTE),
             _mm("recorte_comprimento", "Comprimento", None, 0.0, 2000.0, grupo=RECORTE, ajuda="Da face do apoio ao fim do recorte."),
             _mm("recorte_raio", "Raio do canto", None, 0.0, 200.0, grupo=RECORTE, ajuda="Do canto de dentro. Vazio: 20 mm ou o que couber até a mesa. Zero: canto vivo."))
_REFORCADA = (("reforcar", (True,)),)
_BARRA_SOLDADA, _BARRA_PARAFUSADA = (("prender", (SOLDADA, NO_BANZO_DUPLO)),), (("prender", (PARAFUSADA, NO_BANZO_DUPLO)),)        # chapa de nó
_REFORCO = (Parametro("reforcar", "Chapa em cada lado da alma", False, grupo=ALMA_RECORTADA, ajuda="Soldadas na chapa de topo e na alma, para a ponta sem as mesas resistir à torção."),
            _mm("t_reforco", "Espessura", 6.3, 3.0, 50.0, grupo=ALMA_RECORTADA, se=_REFORCADA),
            _mm("reforco_comprimento", "Além do recorte", 200.0, 50.0, 2000.0, grupo=ALMA_RECORTADA, se=_REFORCADA, ajuda="Do fim do recorte à ponta das chapas."),
            _mm("perna_reforco", "Perna do filete", 6.0, 3.0, 50.0, grupo=ALMA_RECORTADA, se=_REFORCADA))


def _misula(misulas: tuple[str, ...], com_misula: tuple, onde: str = "chapa") -> tuple[Parametro, ...]:
    """`onde`: em que a mísula se apoia, a chapa de ligação ou o pilar."""
    do = {"chapa": "na chapa", "pilar": "no pilar"}[onde], {"chapa": "Da chapa", "pilar": "Da face do pilar"}[onde], {"chapa": "à chapa", "pilar": "a ela"}[onde]
    return (
        Parametro("misula", "Posição", SEM_MISULA, opcoes=misulas, grupo="Mísula de chapas soldadas"),
        *(_mm(c, r, None, m, x, grupo="Mísula de chapas soldadas", se=com_misula, **k) for c, r, m, x, k in (
            ("misula_h", f"Altura {do[0]}", 50.0, 3000.0, {"ajuda": "Da mesa da viga à face de fora da mísula."}),
            ("misula_l", "Comprimento", 100.0, 10000.0, {"ajuda": f"{do[1]} à ponta da mísula, na perpendicular {do[2]}."}),
            ("misula_b", "Largura da mesa", 40.0, 1000.0, {}), ("misula_tf", "Espessura da mesa", 3.0, 100.0, {}), ("misula_tw", "Espessura da alma", 3.0, 100.0, {}))),
        Parametro("misula_bisel", "Ponta da mesa em bisel", False, grupo="Mísula de chapas soldadas", se=com_misula,
                  ajuda="A mesa encosta inteira na chapa ou no pilar, e o filete vale dos dois lados. Desligado, ela sai cortada no esquadro."))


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
        *_misula(misulas, com_misula),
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


def _no_apoio(rotulo: str, ligado: bool, ajuda: str = "") -> tuple[Parametro, ...]:
    return (Parametro("enrijecer", rotulo, ligado, grupo=_DO_APOIO, ajuda=ajuda), _mm("t_enrijecedor", "Espessura", None, 3.0, 100.0, grupo=_DO_APOIO, se=(("enrijecer", (True,)),)),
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


_POR_FORA = (("peca", (AUTOMATICO, CHAPA_POR_FORA, CANTONEIRA_DOBRADA)),)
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
        Parametro("ponta", "Onde", NO_FIM, opcoes=(NO_INICIO, NO_FIM, NAS_DUAS_PONTAS), grupo=CHAPA, ajuda="No pilar, o início é o pé e o fim é o topo."),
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
        _mm("perna", "Perna da chapa da alma e dos enrijecedores", None, 3.0, 50.0, grupo=SOLDA), *_no_apoio("Na altura das chapas das mesas", True, "No pilar de tubo não há.")),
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
    JOELHO: _do_portico((EM_PE, DEITADA, NO_CANTO), MISULAS, _NO_TOPO_DO_PILAR),
    CUMEEIRA: _do_portico((NA_BISSETRIZ, A_PRUMO), MISULAS, ()),
    BASE: (
        _chapa(25.0), _mm("largura", "Largura", None, 50.0, ajuda="No sentido da largura do perfil (das mesas)."),
        _mm("comprimento", "Comprimento", None, 50.0, ajuda="No sentido da altura do perfil (da alma)."), _ACO, _CHANFRO,
        _mm("desvio_x", "Deslocar na largura", 0.0, -2000.0, 2000.0, ajuda="Do centro do pilar ao centro da chapa."),
        _mm("desvio_y", "Deslocar no comprimento", 0.0, -2000.0, 2000.0),
        Parametro("chumbador", "Tipo", ps.GANCHO, opcoes=ps.CHUMBADORES, grupo="Chumbadores"),
        Parametro("diametro", "Diâmetro", '1"', opcoes=DIAMETROS, grupo="Chumbadores"),
        Parametro("classe", "Aço", AUTOMATICO, opcoes=NomesDosMeios(DOS_CHUMBADORES, (AUTOMATICO, *CLASSES_DE_CHUMBADOR.de_fabrica)), grupo="Chumbadores",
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
        *(_mm(c, r, None, m, x, grupo="Nervuras", se=_COM_NERVURA) for c, r, m, x in (("h_nervura", "Altura", 50.0, 1500.0), ("t_nervura", "Espessura", 3.0, 100.0), ("perna_reforco", "Perna do filete delas", 3.0, 50.0))),
        Parametro("barra", "Barra de cisalhamento", SEM_BARRA, opcoes=(SEM_BARRA, EM_CHAPA, EM_CRUZ), grupo="Barra de cisalhamento",
                  ajuda="Embaixo da placa, entra no concreto e leva a força horizontal."),
        *(_mm(c, r, None, m, x, grupo="Barra de cisalhamento", se=(("barra", (EM_CHAPA, EM_CRUZ)),), **k) for c, r, m, x, k in (
            ("b_barra", "Largura", 30.0, 1500.0, {}), ("h_barra", "Altura", 30.0, 1000.0, {"ajuda": "Da face de baixo da placa ao fundo da barra, com o graute."}),
            ("t_barra", "Espessura", 5.0, 100.0, {}))),
        *_solda(ps.CONTORNO)),
    TOPO: (
        Parametro("uniao", "No apoio", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=CHAPA, ajuda="Soldada: a chapa vai no apoio com filete em volta, sem parafusos."),
        _chapa(16.0), _mm("largura", "Largura", None, 30.0), *_SOBRAS, _ACO, _CHANFRO, *(replace(p, se=(*p.se, *_COM_PARAFUSOS)) for p in (*_NO_TOPO, *_parafusos())),
        *_solda(ps.CONTORNO), _mm("perna_apoio", "Perna do filete no apoio", None, 3.0, 50.0, grupo=SOLDA, se=(("uniao", (SOLDADA,)),),
                                  ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças."),
        Parametro("onde", "Solda no apoio", ps.OBRA, opcoes=(ps.OBRA, ps.FABRICA), grupo=SOLDA, se=(("uniao", (SOLDADA,)),)), *_NO_PILAR,
        *(replace(p, se=(*p.se, *_COM_PARAFUSOS)) for p in (*_RECORTES, *_REFORCO))),
    VIGA_SOLDADA: (                                                         # MET.29
        *_solda(ps.CONTORNO), Parametro("onde", "Onde se solda", ps.OBRA, opcoes=(ps.OBRA, ps.FABRICA), grupo=SOLDA),
        *_misula(MISULAS, _COM_MISULA, "pilar"),                            # MET.25n: na mesa ou na alma do pilar
        _mm("perna_misula", "Perna dos filetes dela", None, 3.0, 50.0, grupo="Mísula de chapas soldadas", se=_COM_MISULA,
            ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças."),
        *_NO_PILAR, Parametro("aco", "Aço das chapas", "ASTM A36", opcoes=ACOS, grupo="Enrijecedores")),
    SIMPLES: (
        _chapa(9.5), _mm("largura", "Largura", None, 30.0, ajuda="Da face do apoio à ponta da chapa."), _mm("altura", "Altura", None, 30.0),
        Parametro("lado", "Posição na alma", UM_LADO, opcoes=(UM_LADO, OUTRO_LADO, DOIS_LADOS), grupo=CHAPA),
        _mm("do_topo", "Do topo do perfil à chapa", None, 0.0, ajuda="Vazio: no meio da altura do perfil."),
        _mm("folga", "Folga entre o perfil e o apoio", 10.0, 0.0, 200.0),
        Parametro("dentro", "A viga entra entre as mesas do pilar", False, grupo=CHAPA, ajuda="Na alma do pilar. Desmarcado, a viga para antes das mesas."),
        Parametro("inclinada", "Chapa inclinada com a viga", False, grupo=CHAPA, ajuda="Na viga inclinada: as bordas de cima e de baixo acompanham "
                  "a viga, o lado soldado fica a prumo e as linhas de furos, na horizontal. Sem marcar, a chapa toda fica a prumo."), _ACO, _CHANFRO,
        _conta("linhas", "Linhas", 0), _conta("colunas", "Colunas", 1, 6), _passos("passos", "Entre as linhas"),
        _mm("passo_colunas", "Entre as colunas", None, 20.0, grupo=FURACAO), _mm("borda", "À borda, na altura", None, 5.0, grupo=FURACAO),
        _mm("borda_h", "À borda, no comprimento", None, 5.0, grupo=FURACAO, ajuda="Da ponta do perfil ao furo e do furo à ponta da chapa."),
        Parametro("de_mesa_a_mesa", "De uma mesa à outra do apoio", False, grupo="Reforços no apoio",
                  ajuda="Em outra viga: a chapa enche a viga de apoio, e a que chega para antes das mesas, sem recorte."),
        Parametro("atras", "Enrijecedor atrás da alma", False, grupo="Reforços no apoio", ajuda="Em outra viga: do lado oposto da alma, de mesa a mesa."),
        Parametro("travas", "Travas entre as mesas do pilar", False, grupo="Reforços no apoio", ajuda="Na alma do pilar: uma chapa deitada em cima e outra embaixo da chapa."),
        _mm("t_reforco", "Espessura deles", None, 3.0, 100.0, grupo="Reforços no apoio", ajuda="Do enrijecedor e das travas."),
        _mm("perna_reforco", "Perna do filete deles", None, 3.0, 50.0, grupo="Reforços no apoio"),
        *_parafusos(), *_solda(ps.DOIS_LADOS),
        *_RECORTES),
    CANTONEIRAS: (                                                          # MET.28d
        Parametro("perfil", "Perfil", AUTOMATICO, opcoes=(AUTOMATICO, *CANTONEIRAS_DO_CATALOGO), grupo=DA_CANTONEIRA, ajuda="Automático: a menor em que os furos cabem."),
        _mm("altura", "Comprimento", None, 30.0, grupo=DA_CANTONEIRA),
        Parametro("lado", "Posição na alma", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO, OUTRO_LADO), grupo=DA_CANTONEIRA),
        _mm("do_topo", "Do topo do perfil à cantoneira", None, 0.0, grupo=DA_CANTONEIRA, ajuda="Vazio: no meio da altura do perfil."),
        _mm("folga", "Folga entre o perfil e o apoio", 10.0, 0.0, 200.0, grupo=DA_CANTONEIRA),
        Parametro("aco", "Aço", "ASTM A36", opcoes=ACOS, grupo=DA_CANTONEIRA),
        Parametro("na_viga", "Aba na viga", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=DA_CANTONEIRA),
        Parametro("no_apoio", "Aba no apoio", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA), grupo=DA_CANTONEIRA,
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
        _chapa(9.5, casas=2), Parametro("forma", "Contorno", JUSTA, opcoes=(JUSTA, RETANGULAR, ENVOLVE), grupo=CHAPA, ajuda="A que cobre as barras vai até a borda delas e "
                                     "tem o comprimento soldado escolhido."),
        Parametro("no_banzo", "No banzo em U", NO_MEIO, opcoes=(NO_MEIO, NAS_ABAS, UMA_POR_PERFIL), grupo=CHAPA, se=(("prender", (SOLDADA,)), ("forma", (JUSTA,))),
                  ajuda="Só no banzo em U aberto para as barras. No alinhamento das abas são duas chapas, soldadas de topo na ponta das abas, com as cantoneiras afastadas por dentro delas. Para passar de uma para "
                        "a outra numa ligação pronta, apague-a e crie a nova."),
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
        Parametro("na_base", "Soldar na placa de base", True, grupo=CHAPA, se=(("forma", (JUSTA, RETANGULAR)),), ajuda="No pé do pilar com placa de base lançada, a chapa que desce até "
                  "a placa se solda também nela e contorna o chumbador que estiver no caminho. Sem a solda, a chapa para acima da placa."),
        Parametro("prender", "Barras na chapa", PARAFUSADA, opcoes=(PARAFUSADA, SOLDADA, NO_BANZO_DUPLO), grupo="Barras"),
        Parametro("eixo", "Eixo da barra", PELO_MEIO, opcoes=(PELO_MEIO, PELO_CG), grupo="Barras",
                  ajuda="O que fica sobre a linha lançada. Pelo centro de gravidade, a cantoneira não ganha momento no plano da chapa."),
        _por_barra("recuos", "Do nó a cada barra", "Barras", "Do começo da linha lançada ao começo da barra, em mm. Vazio: o que a folga pede."),
        _mm("cobre", "Barra sobre a chapa", None, 20.0, grupo="Barras", se=_BARRA_SOLDADA, ajuda="O comprimento em que a barra cobre a chapa."),
        Parametro("onde", "Solda das barras", ps.FABRICA, opcoes=(ps.FABRICA, ps.OBRA), grupo="Barras", se=_BARRA_SOLDADA),
        _conta("quantidade", "Parafusos por fila", 2, 12, se=(("prender", (PARAFUSADA,)),)),
        _por_barra("quantidades", "Por fila, em cada barra", FURACAO, "Vazio: a mesma quantidade em todas. Com tubos, só vale para o banzo que acaba no nó.", se=_BARRA_PARAFUSADA),
        _por_barra("gabaritos", "Linha dos furos", FURACAO, "Na cantoneira, da quina aos furos; no perfil U, entre as duas filas, e zero deixa uma só no meio; na chapa do tubo, "
                   "também. Vazio: no meio da face que encosta na chapa.", se=_BARRA_PARAFUSADA),
        _conta("n_banzo", "Por fila no banzo duplo", 0, 30, se=_BARRA_PARAFUSADA, ajuda="A chapa fica entre os dois perfis. Vazio: 1,5 vez os da barra que tem mais, ou 4 com as barras soldadas."),
        _mm("gabarito_banzo", "Linha dos furos do banzo", None, 0.0, 500.0, grupo=FURACAO, se=_BARRA_PARAFUSADA,
            ajuda="No banzo de duas cantoneiras, da quina aos furos; no de dois U, entre as duas filas, e zero deixa uma só no meio. Vazio: no meio das costas."),
        _mm("passo", "Entre furos", 60.0, 20.0, grupo=FURACAO, se=_BARRA_PARAFUSADA),
        _mm("borda", "Do furo à ponta da barra", None, 5.0, grupo=FURACAO, se=_BARRA_PARAFUSADA),
        *_NO_TUBO, *_parafusos(_BARRA_PARAFUSADA), *_solda(ps.DOIS_LADOS, "Lados da chapa soldados")),
    TRAVEJAMENTO: (                                                         # MET.14l2h
        Parametro("peca", "Peça", AUTOMATICO, opcoes=(AUTOMATICO, ENTRE_AS_COSTAS, CHAPA_POR_FORA, CANTONEIRA_DOBRADA), grupo=CHAPA,
                  ajuda="Automático: entre as costas nos perfis que se olham por elas, e por fora nos outros."),
        Parametro("prender", "Prender", SOLDADA, opcoes=(SOLDADA, PARAFUSADA), grupo=CHAPA),
        Parametro("face", "Face dos perfis", AUTOMATICO, opcoes=(AUTOMATICO, EM_CIMA, EMBAIXO, NAS_DUAS_FACES), grupo=CHAPA, se=_POR_FORA,
                  ajuda="Automático: as faces planas em que os dois perfis ficam rentes."),
        _mm("espessura", "Espessura", None, 3.0, 100.0, ajuda="Vazia: entre as costas, o afastamento dos dois perfis."),
        _mm("comprimento", "Ao longo da barra", None, 20.0, 2000.0), _mm("largura", "De través", None, 20.0, 3000.0, ajuda="Vazia: a que a solda ou os furos pedem."),
        _mm("aba", "Aba dobrada", 50.0, 20.0, 500.0, se=(("peca", (CANTONEIRA_DOBRADA,)),), ajuda="A que fica de pé, medida por fora."), _ACO,
        _conta("quantidade", "Quantidade", 0, 200, grupo="Repetir", ajuda="Ao longo da barra. Vazia: a menor que a norma aceita."),
        _mm("passo", "Espaçamento máximo", None, 50.0, 20000.0, grupo="Repetir", se=(("quantidade", (0, None)),), ajuda="De eixo a eixo. Vazio: pela esbeltez de cada perfil."),
        _mm("recuo", "Da ponta à primeira", None, 0.0, 20000.0, grupo="Repetir", ajuda="Da ponta da barra ao eixo da peça. Vazio: nos dois perfis lançados à parte, uma em cada ponta; no perfil duplo, um espaçamento."),
        *(replace(p, se=(("prender", (PARAFUSADA,)),)) for p in _DIAMETRO_E_CLASSE), _conta("filas", "Filas ao longo da barra", 0, se=(("prender", (PARAFUSADA,)),)),
        _mm("perna", "Perna do filete", None, 3.0, 50.0, grupo=SOLDA, ajuda="Vazio: a mínima da NBR 8800 pela espessura das peças.", se=(("prender", (SOLDADA,)),))),
    ENRIJECEDORES: (
        _chapa(9.5), Parametro("lado", "Posição na alma", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO, OUTRO_LADO), grupo=CHAPA),
        _mm("posicao", "Do início da peça", None, 0.0, 200000.0, ajuda="Vazio: no meio."), _mm("largura", "Largura", None, 10.0),
        _mm("altura", "Altura", None, 20.0, ajuda="Vazio: de mesa a mesa. Menor, encosta na mesa de cima."),
        _mm("chanfro", "Chanfro junto da alma", 20.0, 0.0, 200.0), _ACO,
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=50, grupo="Repetir"),
        _mm("passo", "Espaçamento", 500.0, 20.0, 20000.0, grupo="Repetir"), *_solda(ps.CONTORNO),
        _inclina("inclina_altura", "Na altura", "Zero: no esquadro da peça. O enrijecedor lançado pelo SCU traz a inclinação do plano dele."),
        _inclina("inclina_largura", "Na largura", "Zero: no esquadro da peça.")),
    ENCONTRO: (                                                             # MET.34
        Parametro("forma", "Corte", RETO, opcoes=(RETO, MEIA_ESQUADRIA), grupo=CORTE, ajuda="Meia esquadria corta as duas peças, de canto a canto."),
        Parametro("trocar", "Cortar a outra peça", False, grupo=CORTE, se=_RETO),
        Parametro("onde", "Parar", AUTOMATICO, opcoes=(AUTOMATICO, NA_FACE, ANTES_DAS_MESAS), grupo=CORTE, se=_RETO,
                  ajuda="Automático leva o perfil até a alma ou a mesa em que ele bate e para antes das mesas quando elas não deixam passar."),
        Parametro("angulo", "Ponta", NO_ANGULO, opcoes=(NO_ANGULO, NO_ESQUADRO), grupo=CORTE, se=_RETO),
        Parametro("boca", "Boca de lobo no tubo", True, grupo=CORTE, se=_RETO,
                  ajuda="A ponta do perfil acompanha a curva do tubo redondo em que ele chega. Desligada, a ponta sai plana."),
        _mm("folga", "Folga", 0.0, 0.0, 200.0, grupo=CORTE, ajuda="Entre o perfil cortado e a outra peça."),
        _mm("recorte_cima", "Altura em cima", None, 0.0, 2000.0, grupo=RECORTE, se=_RETO, ajuda="Vazio: o que a mesa da outra pede. Zero: sem recorte."),
        _mm("recorte_baixo", "Altura embaixo", None, 0.0, 2000.0, grupo=RECORTE, se=_RETO),
        _mm("recorte_comprimento", "Comprimento", None, 0.0, 2000.0, grupo=RECORTE, se=_RETO, ajuda="Da face da outra peça ao fim do recorte.")),
    NA_PONTA: (                                                             # MET.42
        Parametro("ponta", "Ponta", NO_INICIO, opcoes=(NO_INICIO, NO_FIM, NAS_DUAS_PONTAS), grupo=CORTE),
        _mm("recuo", "Encurtar", 0.0, -2000.0, 200000.0, grupo=CORTE, ajuda="De onde a ponta está hoje. Negativo estica a barra."),
        _inclina("inclina_altura", "Na altura", "Zero: no esquadro. Positiva deixa o lado de cima mais comprido, e negativa, o de baixo."),
        _inclina("inclina_largura", "Na largura", "Zero: no esquadro. Positiva deixa mais comprido o lado esquerdo de quem olha do início para o fim."),
        _mm("recorte_cima", "Altura em cima", 30.0, 0.0, 2000.0, grupo=RECORTE, ajuda="Zero: sem recorte."),
        _mm("recorte_comprimento", "Comprimento em cima", 100.0, 1.0, 5000.0, grupo=RECORTE, ajuda="Da ponta ao fim do recorte."),
        _mm("recorte_baixo", "Altura embaixo", 0.0, 0.0, 2000.0, grupo=RECORTE),
        _mm("recorte_comprimento_baixo", "Comprimento embaixo", None, 1.0, 5000.0, grupo=RECORTE, ajuda="Vazio: o mesmo de cima."),
        _mm("recorte_raio", "Raio do canto", None, 0.0, 200.0, grupo=RECORTE, ajuda="Vazio: 20 mm, ou o que couber entre a alma e a mesa.")),
    ABERTURA: (                                                             # MET.42d
        Parametro("forma", "Forma", CIRCULAR, opcoes=(CIRCULAR, QUADRADA), grupo=VAZIO),
        _mm("diametro", "Diâmetro", 100.0, 5.0, 3000.0, grupo=VAZIO, se=(("forma", (CIRCULAR,)),)),
        _mm("largura", "Comprimento", 200.0, 5.0, 10000.0, grupo=VAZIO, ajuda="Ao longo da peça.", se=(("forma", (QUADRADA,)),)),
        _mm("altura", "Altura", 100.0, 5.0, 3000.0, grupo=VAZIO, se=(("forma", (QUADRADA,)),)),
        _mm("raio", "Raio dos cantos", None, 0.0, 1500.0, grupo=VAZIO, ajuda="Vazio: duas vezes a espessura da alma, e pelo menos 16 mm.", se=(("forma", (QUADRADA,)),)),
        _mm("posicao", "Da ponta da peça", None, 0.0, 200000.0, grupo=VAZIO, ajuda="Ao centro da primeira. Vazio: no meio da peça."),
        Parametro("de", "Medir", NO_INICIO, opcoes=(NO_INICIO, NO_FIM), grupo=VAZIO, ajuda="De que ponta se conta a posição; as outras aberturas seguem para dentro."),
        _mm("excentricidade", "Acima do meio da alma", 0.0, -3000.0, 3000.0, grupo=VAZIO, ajuda="Do meio da altura ao centro da abertura. Negativo desce."),
        Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=50, grupo="Repetir"),
        _mm("passo", "Espaçamento", 500.0, 20.0, 20000.0, grupo="Repetir", ajuda="De centro a centro.")),
    SUPORTE: (                                                              # MET.9m: as medidas vazias são as do cálculo do suporte (MET.9j)
        _chapa(6.3), _mm("largura", "Largura", None, 30.0, ajuda="Ao longo da terça."), _mm("altura", "Altura", None, 50.0),
        _mm("folga", "Folga entre a viga e a terça", 10.0, 0.0, 300.0), _ACO,
        Parametro("nervura", "Nervura", SEM_NERVURA, opcoes=(SEM_NERVURA, NERVURA_CENTRAL, COM_NERVURA), grupo="Nervura",
                  ajuda="Central: um enrijecedor no meio da chapa, com chanfro e uma coluna de parafusos de cada lado. Com nervura: no meio da chapa que recebe duas "
                        "terças e, na de uma terça só, uma de cada lado. A terça de tubo fica entre duas chapas e não leva nervura."),
        _mm("t_nervura", "Espessura", 6.3, 1.0, 50.0, grupo="Nervura", se=(("nervura", NERVURAS),)),
        _mm("c_nervura", "Comprimento", 60.0, 20.0, 500.0, grupo="Nervura", ajuda="Ao longo da viga, da face da chapa para trás.",
            se=(("nervura", NERVURAS),)),
        _mm("chanfro_x", "Chanfro no alto, na horizontal", None, 0.0, 500.0, grupo="Nervura",
            ajuda="No canto de cima, do lado de fora. Vazio: metade do comprimento na nervura central e nenhum nas outras. Zero: sem chanfro.",
            se=(("nervura", NERVURAS),)),
        _mm("chanfro_y", "Chanfro no alto, na vertical", None, 0.0, 2000.0, grupo="Nervura", ajuda="Vazio: igual ao da horizontal.",
            se=(("nervura", NERVURAS),)),
        _mm("canto", "Chanfro no canto das soldas", 0.0, 0.0, 30.0, grupo="Nervura", ajuda="No pé, junto da chapa, para as soldas não se cruzarem.",
            se=(("nervura", NERVURAS),)),
        _conta("quantidade", "Por terça, na alma", 2, 6, ajuda="Com a nervura central e uma terça só, em cada coluna."), _mm("passo", "Entre furos", None, 20.0, grupo=FURACAO),
        _mm("gabarito", "Entre as duas colunas", None, 20.0, 500.0, grupo=FURACAO, se=(("nervura", (NERVURA_CENTRAL,)),),
            ajuda="Com a nervura central, na terça que passa sozinha pelo suporte."),
        _mm("borda", "Do furo à ponta da terça", 40.0, 10.0, 300.0, grupo=FURACAO),
        _conta("no_transpasse", "Em cada ponta do transpasse", 2, 6, ajuda="Na terça contínua, os que prendem um perfil ao outro."),
        Parametro("diametro", "Diâmetro", '1/2"', opcoes=DIAMETROS, grupo=PARAFUSOS_),
        Parametro("classe", "Tipo", "ASTM A307", opcoes=CLASSES, grupo=PARAFUSOS_), *_solda(ps.DOIS_LADOS)),
    REFORCO: (                                                              # MET.25j: as duas chapas, uma de cada lado da alma
        _mm("espessura", "Espessura", None, 3.0, 100.0, ajuda="De cada uma das duas chapas. Vazio: a comercial a partir da alma do pilar."), _ACO,
        _mm("alem_cima", "Além da viga, em cima", 150.0, 150.0, 3000.0, ajuda="Da mesa da viga à ponta da chapa; a NBR 8800 pede 150 mm. No topo do pilar, a chapa para nele."),
        _mm("alem_baixo", "Além da viga, embaixo", 150.0, 150.0, 3000.0, ajuda="Com mísula, some a altura dela."),
        _mm("afastamento", "Distância à alma", None, 5.0, 200.0, ajuda="Vazio: o raio do canto do pilar, para a chapa encostar nas mesas."),
        Parametro("solda", "Tipo", ps.FILETE, opcoes=(ps.FILETE, ps.TOTAL), grupo=SOLDA, ajuda="Nas duas mesas do pilar, pelo lado de fora da chapa."),
        _mm("perna", "Perna do filete", None, 3.0, 50.0, grupo=SOLDA, se=(("solda", (ps.FILETE,)),), ajuda="Vazio: a que transmite tudo o que a chapa resiste ao cortante.")),
    MONTADA: (                                               # AS.3b: o resto está no modelo, que não se digita
        Parametro("ponta", "Ponta", AUTOMATICO, opcoes=(AUTOMATICO, NO_INICIO, NO_FIM), grupo="Lugar na peça"),
        _mm("posicao", "Do início da peça", None, 0.0, 200000.0, grupo="Lugar na peça", ajuda="Vazio: no meio.")),
    CANTONEIRA: (                                                           # AS.9u4: as medidas vazias são as do cálculo (D-4040)
        _chapa(4.75, casas=2), _mm("altura", "Altura", None, 30.0), _mm("aba_peca", "Aba na peça", None, 20.0, ajuda="Da dobra à ponta, por fora."),
        _mm("aba_apoio", "Aba no apoio", None, 20.0, ajuda="Da dobra à ponta, por fora."),
        _mm("folga", "Folga entre a peça e o apoio", 10.0, 0.0, 100.0, ajuda="Da ponta da peça à alma do apoio ou, do lado aberto dele, às mesas."), _ACO,
        Parametro("lado", "Posição na peça", AUTOMATICO, opcoes=(AUTOMATICO, PELAS_COSTAS, POR_DENTRO), grupo=CHAPA,
                  ajuda="Automático: pelas costas da alma ou, perto da ponta do apoio, do lado que se afasta dela."),
        _mm("sobe", "Do meio da peça ao meio da cantoneira", None, -500.0, 500.0, ajuda="Vazio: no meio da altura em que as duas almas são planas."),
        _mm("entre", "Entre os dois furos", None, 20.0, grupo=FURACAO, ajuda="Dois parafusos em cada aba, um em cima do outro."),
        _mm("gramil", "Da dobra ao furo no apoio", 40.0, 15.0, 300.0, grupo=FURACAO),
        _mm("borda_peca", "Do furo à ponta da peça", 40.0, 10.0, 300.0, grupo=FURACAO),
        Parametro("diametro", "Diâmetro", '1/2"', opcoes=DIAMETROS, grupo=PARAFUSOS_),
        Parametro("classe", "Tipo", "ASTM A307", opcoes=CLASSES, grupo=PARAFUSOS_)),
}
# MET.38f: cada viga com a chapa simples dela, sem o enrijecedor atrás, que é o lugar da outra
PARAMETROS[DUAS] = (
    Parametro("atravessa", "Uma chapa só, que atravessa o tubo", False, grupo=CHAPA, ajuda="No pilar de tubo: a chapa passa por um rasgo em cada parede e recebe uma viga de cada lado."),
    *(p for p in PARAMETROS[SIMPLES] if p.chave not in ("atras", "de_mesa_a_mesa")))
MODELO = "modelo"                                            # em `parametros` da montada à mão; ver `geometria.ligacao_montada`


def na_parede(texto: str) -> str:
    """O texto do suporte da terça dito para o da longarina, que se apoia no pilar ou no montante."""
    for de, para in (("terça", "longarina"), ("duas vigas", "dois pilares"), ("da viga", "do pilar"), ("na viga", "no pilar"), ("a viga", "o pilar"),
                     ("numa viga", "num pilar")):
        texto = texto.replace(de, para)
    return texto


for _tipo in (BASE, TOPO, VIGA_SOLDADA, SIMPLES, CANTONEIRAS, ASSENTO, SOBRE, JOELHO, CUMEEIRA, EMENDA_TOPO, NO, ENRIJECEDORES):
    PARAMETROS[_tipo] = _com_as_proprias(PARAMETROS[_tipo])
PARAMETROS[SUPORTE_DA_LONGARINA] = tuple(replace(p, rotulo=na_parede(p.rotulo), ajuda=na_parede(p.ajuda)) for p in PARAMETROS[SUPORTE] if p.chave != "no_transpasse")


def chanfros_da_nervura(parametros: dict) -> tuple[float, float, float]:
    """mm: os do alto, na horizontal e na vertical, e o do canto das soldas do suporte de terça ou de longarina."""
    v = {**padroes(SUPORTE), **parametros}
    a, b = v["chanfro_x"], v["chanfro_y"]
    if a is None:
        a = CHANFRO_DA_CENTRAL * v["c_nervura"] if v["nervura"] == NERVURA_CENTRAL else 0.0
    return a, a if b is None else b, v["canto"] or 0.0


def chanfro_automatico(parametros: dict) -> bool:
    """Se o chanfro do alto acompanha o comprimento da nervura central."""
    return parametros.get("nervura") == NERVURA_CENTRAL and parametros.get("chanfro_x") is None and parametros.get("chanfro_y") is None


def padroes(tipo: str) -> dict:
    return {**{p.chave: p.padrao for p in PARAMETROS[tipo]}, **({MODELO: {}} if tipo == MONTADA else {})}


def completos(x: LigacaoMetalica) -> dict:
    """Os parâmetros dela. O que ela não guarda, por ser de antes de o parâmetro existir, vale o padrão."""
    return {**padroes(x.tipo), **x.parametros}


def opcoes(tipo: str, chave: str, _valores: dict) -> tuple[str, ...]:
    return next(p.opcoes for p in PARAMETROS[tipo] if p.chave == chave)


def valendo(tipo: str, valores: dict) -> set[str]:
    if tipo == MONTADA:                                      # só na de uma peça há o que dizer do lugar
        lugar = (valores.get(MODELO) or {}).get("lugar")
        return {"ponta"} if lugar == "ponta" else {"posicao"} if lugar == "meio" else set()
    return {p.chave for p in PARAMETROS[tipo] if all(valores.get(c) in ok for c, ok in p.se) and (not p.so_dado or valores.get(p.chave))}


def pernas_proprias(valores: dict) -> dict[tuple[str, str], float]:
    """(principal, outra) → mm, das soldas com perna própria. As peças da ligação são P1, P2…, na ordem dela, e as chapas, as chaves da macro."""
    saida = {}
    for t in filter(None, (t.strip() for t in str(valores.get(PROPRIAS) or "").split(";"))):
        par, _i, valor = t.partition("=")
        a, _b, b = (c.strip() for c in par.partition("/"))
        try:
            mm = float(valor.strip().replace(",", "."))
        except ValueError:
            mm = math.nan
        if not a or not b or not math.isfinite(mm):
            raise LigacaoInvalida(f"Pernas próprias: não entendi «{t}»: use P2/CH1 = 8")
        if not PERNA_MENOR <= mm <= PERNA_MAIOR:
            raise LigacaoInvalida(f"a perna do filete vai de {PERNA_MENOR:.0f} a {PERNA_MAIOR:.0f} mm")
        saida[a, b] = mm
    return saida


def texto_das_proprias(pernas: dict[tuple[str, str], float]) -> str:
    return "; ".join(f"{a}/{b} = {mm:g}".replace(".", ",") for (a, b), mm in sorted(pernas.items()))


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
    if tipo == MONTADA and not isinstance(v[MODELO], dict):
        raise LigacaoInvalida("o modelo guardado não se lê")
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
    if PROPRIAS in valem:
        pernas_proprias(v)
    return v


# --- o que ela muda nos perfis ------------------------------------------------------------------------------------------
@dataclass
class NoPerfil:
    cortes: list = field(default_factory=list)               # [(A, B, n)]
    recortes: list = field(default_factory=list)             # [(A, B, v0, v1, raio)]
    desvios: dict = field(default_factory=dict)              # ponta ou INTEIRA → vetor
    subidas: dict = field(default_factory=dict)              # ponta → o que ela sobe com a terça em que se prende (MET.9m)
    rasgos: list = field(default_factory=list)               # [(A, B, n, largura em mm)] do tubo (MET.22b10)
    bocas: list = field(default_factory=list)                # [(A, O, eixo, raio)]
    vazios: list = field(default_factory=list)            # [(A, B, v0, v1, raio)]

    def boca_em(self, ponto, folga: float = 0.005):
        """(O, eixo, raio) da boca de lobo cortada neste ponto do eixo (m), ou None."""
        return next((resto for a, *resto in self.bocas if math.dist(a, ponto) < folga), None)

    def normal_em(self, ponto, direcao, folga: float = 0.005):
        """A normal, no sentido de `direcao`, do corte inclinado que acaba neste ponto do eixo (m); None no esquadro ou sem corte."""
        for a, _b, n in self.cortes:
            if math.dist(a, ponto) < folga:
                cos = sum(x * y for x, y in zip(n, direcao))
                if COSSENO_DO_CORTE < abs(cos) < 0.99999:
                    return tuple(math.copysign(1.0, cos) * x for x in n)
        return None

    def desvio(self, ponta: int) -> tuple[float, float, float]:
        """Quanto a ponta da barra sai do eixo: o que sobe a barra toda, o que é só dela e o da terça em que se prende."""
        nada = (0.0, 0.0, 0.0)
        return tuple(sum(q) for q in zip(self.desvios.get(INTEIRA, nada), self.desvios.get(ponta, nada), self.subidas.get(ponta, nada)))


def dos_perfis(edificio) -> dict[str, NoPerfil]:
    """id → os cortes, recortes e desvios de todas as ligações."""
    saida: dict[str, NoPerfil] = {}
    for x in (*getattr(edificio, "ligacoes_metalicas", ()), *getattr(edificio, "conjuntos_metalicos", ())):          # AS.5: a escada também corta
        for i, a, b, n in x.cortes:
            saida.setdefault(i, NoPerfil()).cortes.append((a, b, n))
        for i, a, b, v0, v1, *raio in x.recortes:             # sem raio no projeto gravado antes da MET.29g
            saida.setdefault(i, NoPerfil()).recortes.append((a, b, v0, v1, *(raio or (0.0,))))
        for i, ponta, d in x.desvios:
            saida.setdefault(i, NoPerfil()).desvios[ponta] = d
        for i, *boca in _bocas_que_servem(edificio, x):
            saida.setdefault(i, NoPerfil()).bocas.append(tuple(boca))
        for i, *rasgo in x.rasgos:
            saida.setdefault(i, NoPerfil()).rasgos.append(tuple(rasgo))
        for i, *abertura in x.vazios:
            saida.setdefault(i, NoPerfil()).vazios.append(tuple(abertura))
    _levar_as_presas(edificio, saida)
    return saida


def _bocas_que_servem(edificio, x) -> list:
    """As bocas de lobo de `x`. As da escada são as do lançamento: a do tubo com o perfil trocado que não cabe mais no outro sai, e a ponta fica plana
    (AS.11n). As da ligação se refazem com ela."""
    if not x.bocas or not any(x is c for c in getattr(edificio, "conjuntos_metalicos", ())):
        return x.bocas
    from estructo.geometria import boca_de_lobo as bl
    from estructo.modelo.perfis_metalicos import catalogo
    barras, cat = {b.id: b for b in edificio.barras_metalicas}, catalogo()
    return [q for q in x.bocas if (b := barras.get(q[0])) is not None and bl.serve(cat.get(b.perfil), b.inicio, b.fim, q[2:], b.desloc_lateral)]


def _levar_as_presas(edificio, saida: dict[str, NoPerfil]) -> None:
    """MET.9m: a ponta da corrente ou da mão-francesa presa numa terça que subiu sobe com ela."""
    subiram = {i: x.desvios[INTEIRA] for i, x in saida.items() if INTEIRA in x.desvios}
    if not subiram:
        return
    import numpy as np

    from estructo.modelo import barras_metalicas as bm
    tercas = [b for b in edificio.barras_metalicas if b.id in subiram]
    if not tercas:
        return
    a, b = (np.array([getattr(t, c) for t in tercas], float) for c in ("inicio", "fim"))
    d = b - a
    quadrado = np.maximum((d ** 2).sum(1), 1e-12)
    for x in edificio.barras_metalicas:
        if x.funcao not in (bm.CORRENTE, bm.MAO):
            continue
        for ponta, p in enumerate((x.inicio, x.fim)):
            t = np.clip(((np.array(p, float) - a) * d).sum(1) / quadrado, 0.0, 1.0)
            longe = np.linalg.norm(a + t[:, None] * d - p, axis=1)
            k = int(longe.argmin())
            if longe[k] < NO_EIXO:
                x_ = saida.setdefault(x.id, NoPerfil())
                x_.subidas[ponta] = tuple(u + v for u, v in zip(x_.subidas.get(ponta, (0.0, 0.0, 0.0)), subiram[tercas[k].id]))


def sem_os_rasgos(edificio, x: LigacaoMetalica) -> list[str]:
    """Os tubos que esta ligação solda na chapa de nó sem dizer o rasgo deles: a de um arquivo de antes da MET.22b10, que ainda não se refez."""
    from estructo.modelo.perfis_metalicos import catalogo
    if x.tipo != NO or not x.criadas or x.parametros.get("prender") not in (SOLDADA, NO_BANZO_DUPLO):
        return []
    cortadas, com = {i for i, *_c in x.cortes}, {i for i, *_r in x.rasgos}
    return [b.id for b in edificio.barras_metalicas if b.id in cortadas - com and b.perfil in catalogo() and catalogo()[b.perfil].forma in ("TR", "TC")]


# --- consultas ----------------------------------------------------------------------------------------------------------
def lugares_do_travejamento(edificio) -> dict[str, tuple[str, int]]:
    """{id da chapa: (o travejamento, qual delas ao longo da barra)}; as das duas faces, no mesmo lugar."""
    saida = {}
    for x in edificio.ligacoes_metalicas:
        for chave, i in x.criadas.items() if x.tipo == TRAVEJAMENTO else ():
            if m := re.match(r"TV(\d+)[AB]?(.*)$", chave):
                saida[i] = (x.id + m[2], int(m[1]))
    return saida


def da_peca(edificio, ident: str) -> LigacaoMetalica | None:
    """A ligação que criou a chapa, o grupo de parafusos ou a solda."""
    return next((x for x in edificio.ligacoes_metalicas if ident in x.criadas.values()), None)


def das_pecas(edificio, ids) -> list[LigacaoMetalica]:
    ids = set(ids)
    return [x for x in edificio.ligacoes_metalicas if ids.intersection(x.pecas)]


def proximos_nomes(edificio, tipo: str, fora=()):
    """Os nomes livres do tipo, um atrás do outro."""
    usados = {x.nome for x in edificio.ligacoes_metalicas} | set(fora)
    return (nome for k in itertools.count(1) if (nome := f"{PREFIXOS[tipo]}{k}") not in usados)


def proximo_nome(edificio, tipo: str, fora=()) -> str:
    return next(proximos_nomes(edificio, tipo, fora))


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


def lancar(edificio, ligacoes, descricao: str = "", puladas: list | None = None, ficam=()):
    """A diferença que cria as ligações ou, das que já estão no edifício, que as refaz com os parâmetros dados. Com `puladas`, a que não cabe fica
    de fora e o motivo entra na lista; sem ela, a primeira que não cabe recusa tudo. As escravas da mestre que muda se refazem junto (MET.29e); a que não
    cabe com o detalhe novo fica sem chapas e com o motivo em `problema`. `ficam`: os ids das escravas que não se refazem."""
    from estructo.geometria.ligacoes_metalicas import gerar, muitas
    from estructo.modelo import comandos as cm
    from estructo.modelo.ligacoes_iguais import a_refazer
    ligacoes = [copy.deepcopy(x) for x in ([ligacoes] if isinstance(ligacoes, LigacaoMetalica) else ligacoes)]
    if not ligacoes:
        raise cm.ComandoRecusado("nenhuma ligação a criar")
    from estructo.geometria.no_do_banzo_u import com_elas, de_costas
    try:
        viradas = de_costas(edificio, ligacoes)
    except LigacaoInvalida as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    if viradas:                                                         # MET.37e: as duas cantoneiras em U passam a de costas, na mesma ação
        dif = lancar(com_elas(edificio, viradas), ligacoes, descricao, puladas, ficam)
        usadas = {i for e in dif.criados if e.tipo == "LigacaoMetalica" for i in e.objeto.pecas}
        return replace(dif, alterados=(*dif.alterados, *(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(b), depois=n) for b, n in viradas if b.id in usadas)),
                       avisos=(*dif.avisos, "As cantoneiras do nó passaram de U para de costas, com a chapa entre elas."))
    ligacoes.sort(key=lambda x: (_vez(x), x.tipo != BASE))              # a chapa de nó do mesmo pilar se solda na placa (MET.20v)
    existentes = {x.id: x for x in edificio.ligacoes_metalicas}
    try:
        for x in ligacoes:
            x.parametros = conferir(x.tipo, x.parametros)
        na_parede_ = any(x.tipo == SUPORTE_DA_LONGARINA for x in ligacoes)      # os prismas são os da parede no lugar novo
        with muitas(edificio, 0 if na_parede_ else len(ligacoes)):
            fora: list[Pulada] = []
            soltas: dict[str, str] = {}                 # as escravas que ficam sem chapas, com o motivo
            while True:
                pares, novas_fora, sem = [], [], {q.id for q in fora}
                vivas = [x for x in ligacoes if x.id not in sem]
                escravas = [x for x in a_refazer(edificio, vivas) if x.id not in ficam]
                cantos = _nos_do_canto(edificio, [*vivas, *escravas])
                quantas = len(vivas) + len(escravas) + len(cantos)
                aqui = _por_lugar(_encostado(_acumulador(edificio, [*vivas, *escravas, *cantos], soltas)), quantas)
                with muitas(aqui, quantas, de_novo=any(x.tipo == SUPORTE_DA_LONGARINA for x in (*vivas, *escravas))):
                    for x in vivas:
                        try:
                            pares.append((x, gerar(aqui, x)))
                        except LigacaoInvalida as erro:
                            novas_fora.append(Pulada(str(erro), x.id))
                            if puladas is None:
                                break
                            continue
                        _acumular(aqui, *pares[-1])
                    joelhos = {x.id for x in vivas if x.tipo == JOELHO}
                    de_novo = any(q.id in existentes or q.id in joelhos for q in novas_fora) or bool(novas_fora) and puladas is None
                    if not de_novo:
                        for x in (*escravas, *cantos):
                            pares.append((replace(x, problema=soltas[x.id]), None) if x.id in soltas else _refeita(aqui, x))
                # a escrava do outro lado do pilar que não cabe não impede a mudança da mestre
                falhas = {q.id: str(q) for q in novas_fora} | {x.id: x.problema for x, feito in pares if feito is None}
                saem = _escravas_que_saem(edificio, [*vivas, *escravas], falhas, {x.id for x in escravas}, soltas)
                if saem:
                    soltas |= saem
                    continue
                if not novas_fora:
                    derruba = _que_derrubam(edificio, aqui, [x for x, feito in pares if feito is not None])
                    if not derruba:
                        break
                    das_escravas = {i: motivo for i, motivo in derruba.items() if i in {x.id for x in escravas}}
                    if das_escravas:
                        soltas |= das_escravas
                        continue
                    if puladas is None:
                        x = next(x for x in vivas if x.id in derruba)
                        raise LigacaoInvalida(derruba[x.id])
                    fora += [Pulada(motivo, i) for i, motivo in derruba.items()]
                    soltas = {}
                    continue
                saem = _nao_cabem(edificio, [*vivas, *escravas], {q.id: str(q) for q in novas_fora}, {*sem, *soltas})
                if puladas is None:
                    x = next(x for x in vivas if x.id == novas_fora[0].id)
                    raise LigacaoInvalida(saem[x.id])
                fora += [Pulada(saem[q.id], q.id) for q in novas_fora if q.id in saem]
                # a que já existia fica como está, e as outras têm de contar com as peças dela; o joelho do outro lado, sem as da que saiu
                soltas = {}
            if puladas is not None:
                puladas += fora
        if not pares:
            raise LigacaoInvalida(puladas[0])
    except LigacaoInvalida as erro:
        nome = f"{x.nome}: " if len(ligacoes) > 1 and puladas is None else ""
        raise cm.ComandoRecusado(nome + str(erro)) from None
    dif = _diferenca(edificio, pares)
    ligacoes = [x for x, _f in pares]
    novas = [x.nome for x in ligacoes if x.id not in existentes]
    dadas = [x.nome for x in ligacoes[:len(ligacoes) - len(escravas) - len(cantos)]]
    texto = descricao or (f"Criar {_nomes(novas)}" if novas else f"Alterar {_nomes(dadas)}")
    if escravas and not descricao:
        texto += f" e {len(escravas)} {'escrava' if len(escravas) == 1 else 'escravas'}"
    return cm.Diferenca(texto, edificio.id, criados=dif[0], alterados=dif[1], apagados=dif[2])


def _nos_do_canto(edificio, ligacoes) -> list[LigacaoMetalica]:
    """AS.4r: as chapas de nó que já estão no canto do banzo curvo com o apoio em que `ligacoes` põe ou muda a ponta dele."""
    pontas = {tuple(x.pecas[:2]) for x in ligacoes if x.tipo in DE_PONTA}
    curvas = {b.id for b in edificio.barras_metalicas if b.flecha} & {v for v, _a in pontas}
    fora = {x.id for x in ligacoes}
    return [copy.deepcopy(x) for x in edificio.ligacoes_metalicas if curvas and x.tipo == NO and x.id not in fora and any((v, x.pecas[0]) in pontas for v in curvas.intersection(x.pecas))]


def _do_outro_lado(edificios, alvo) -> set[str]:
    """Os ids dos joelhos que dividem o painel do pilar com um de `alvo`, num dos `edificios` (o de antes e o de depois: o que deixou de estar em frente
    também muda), e os que o dividem com esses (AS.4k)."""
    achados: set[str] = set()
    dados = {x.id for x in alvo if x.tipo == JOELHO}
    for edificio in edificios if dados else ():
        joelhos = [y for y in edificio.ligacoes_metalicas if y.tipo == JOELHO]
        ver, vistos = [y for y in joelhos if y.id in dados], set(dados)
        while ver:
            x = ver.pop()
            perto = [y for y in joelhos if y.id not in vistos and set(x.pecas[:2]).intersection(y.pecas[:2])]
            if not perto:
                continue
            from estructo.geometria.ligacoes_portico import opostos
            novos = opostos(edificio, x, perto)
            ver += novos
            vistos |= {y.id for y in novos}
        achados |= vistos - dados
    return achados


def _porque(edificio, alvo, x: LigacaoMetalica, falha: str, sem=()) -> tuple[bool, str]:
    """(se é por causa do joelho do outro lado do pilar, o motivo) da ligação que falhou na conta de `alvo`. `sem`: as que já saíram dela."""
    from estructo.geometria.ligacoes_metalicas import gerar
    from estructo.geometria.ligacoes_portico import opostos
    vizinhos = []
    if x.tipo == JOELHO:
        vizinhos = opostos(edificio, x, [y for y in _acumulador(edificio, alvo).ligacoes_metalicas if y.id not in sem and not y.problema])
    if not vizinhos:
        return False, falha
    try:
        gerar(_acumulador(edificio, alvo, {y.id: "fora desta conta" for y in vizinhos}), copy.deepcopy(x))
    except LigacaoInvalida as erro:
        return False, str(erro)
    return True, f"{falha} (junto de {_nomes([y.nome for y in vizinhos])}, do outro lado do pilar)"


def _nao_cabem(edificio, alvo, falhas: dict[str, str], sem=()) -> dict[str, str]:
    """Das que falharam, as que saem, com o motivo. O joelho que cabe sozinho não sai por um defeito do que está do outro lado do pilar; quando o conflito é
    entre os dois, sai o que já estava de fora, senão o último."""
    motivos = {x.id: _porque(edificio, alvo, x, falhas[x.id], sem) for x in alvo if x.id in falhas}
    saem = {i: motivo for i, (juntas, motivo) in motivos.items() if not juntas}
    ja = [x.id for x in edificio.ligacoes_metalicas if x.problema and x.id in motivos]
    return saem or {i: motivos[i][1] for i in (ja or list(motivos))[-1:]}


def _escravas_que_saem(edificio, alvo, falhas: dict[str, str], escravas: set[str], sem) -> dict[str, str]:
    """A escrava em joelho que não cabe, ou que impede o da mestre do outro lado do pilar, com o motivo: a conta se repete sem ela."""
    from estructo.geometria.ligacoes_portico import opostos
    dela = [x for x in alvo if x.tipo == JOELHO and x.id in escravas and x.id not in sem]
    saem = {}
    for x in alvo if dela else ():
        if x.id not in falhas or x.id in sem or x.tipo != JOELHO:
            continue
        for y in [x] if x.id in escravas else opostos(edificio, x, dela):
            if y is not x or opostos(edificio, x, alvo):
                saem[y.id] = _porque(edificio, alvo, y, falhas[x.id], sem)[1]
    return saem


def _que_derrubam(edificio, aqui, novas) -> dict[str, str]:
    """Dos joelhos do comando, já em `aqui`, os que fariam o do outro lado do pilar, que está bom, deixar de caber: a peça de um pode bater nos parafusos do outro."""
    dados = {x.id for x in novas}
    bons = [y for y in edificio.ligacoes_metalicas if y.tipo == JOELHO and not y.problema and y.id not in dados]
    if not bons:
        return {}
    from estructo.geometria.ligacoes_portico import opostos
    motivos = {}
    for x in novas:
        for y in opostos(aqui, x, bons) if x.tipo == JOELHO else ():
            sem_ela = {**{z.id: z.problema for z in aqui.ligacoes_metalicas if z.problema}, x.id: "fora desta conta"}
            y1, feito = _refeita(_acumulador(aqui, [y]), copy.deepcopy(y))
            if feito is None and _refeita(_acumulador(aqui, [y], sem_ela), copy.deepcopy(y))[1] is not None:
                motivos[x.id] = f"{y.nome}, do outro lado do pilar, deixaria de caber: {y1.problema}"
    return motivos


def _acumulador(edificio, refeitas=(), fora=None):
    """Cópia para gerar uma ligação depois da outra, sem as peças antigas das que se refazem: o parafuso que vai sair não dispensa o da ligação vizinha.
    As refeitas já contam para a altura a que cada terça sobe (MET.9m). `fora`: as que não entram, com o motivo."""
    novo, saem = copy.copy(edificio), {i for x in refeitas for i in x.criadas.values()}
    novo._por_lugar = None                                    # o de `edificio`, se é outra cópia destas, não vale para esta
    novo.saem = {campo: [o for o in getattr(edificio, campo) if o.id in saem] for campo in ps.CAMPOS}      # a montada à mão olha de que lado estava (AS.3b)
    for campo in ps.CAMPOS:
        setattr(novo, campo, [o for o in getattr(edificio, campo) if o.id not in saem])
    # os joelhos dos dois lados do pilar montam-se juntos: cada um lê os parâmetros do outro (AS.4k)
    agora, fora = {x.id: replace(_com_o_feito(x), problema="") for x in refeitas}, fora or {}
    novo.ligacoes_metalicas = [replace(x, problema=fora[x.id]) if x.id in fora else x
                               for x in [agora.pop(x.id, x) for x in edificio.ligacoes_metalicas] + list(agora.values())]
    return novo


def _com_o_feito(x: LigacaoMetalica, feito=None) -> LigacaoMetalica:
    """Cópia da ligação com as peças e os cortes que ela acaba de gerar; sem `feito`, a que ainda vai se refazer: os de antes já não valem."""
    novo = copy.copy(x)
    novo.criadas = {k: o.id for k, o in feito.objetos().items()} if feito is not None else {}
    for campo in CAMPOS_DO_PERFIL:
        setattr(novo, campo, list(getattr(feito, campo)) if feito is not None else [])
    return novo


def _encostado(depois):
    """O edifício com a parede onde o histórico vai deixá-la, a folga dos suportes para fora do pilar (MET.9q): a chapa nasce para esse lugar."""
    if any(x.tipo == SUPORTE_DA_LONGARINA for x in depois.ligacoes_metalicas):
        from estructo.modelo import encosto_longarinas as el
        novas = el.prever(depois)
        depois.barras_metalicas = [novas.get(b.id, b) for b in depois.barras_metalicas]
    return depois


def _acumular(edificio, x: LigacaoMetalica, feito) -> None:
    """A ligação seguinte da mesma ação enxerga o que esta pôs: a viga do outro lado da alma usa os mesmos parafusos e enrijecedores."""
    minhas = set(x.criadas.values())
    for chave, o in feito.objetos().items():
        o.id = x.criadas.get(chave, o.id)                    # a ligação vizinha que se solda nela a acha pelo id que fica
    nomes = {chave: o.id for chave, o in feito.objetos().items()}
    for s in feito.soldas.values():                              # nas do edifício a peça é o id
        s.principal, *s.secundarias = [nomes.get(i, i) for i in (s.principal, *s.secundarias)]
    for g in feito.parafusos.values():
        g.trocar_ids(nomes)
    for campo, novos in zip(ps.CAMPOS, (feito.chapas, feito.parafusos, feito.soldas)):
        setattr(edificio, campo, [o for o in getattr(edificio, campo) if o.id not in minhas] + list(novos.values()))
    feita, lista = replace(_com_o_feito(x, feito), problema=""), edificio.ligacoes_metalicas
    edificio.ligacoes_metalicas = [feita if y.id == x.id else y for y in lista] if any(y.id == x.id for y in lista) else [*lista, feita]
    if (por_lugar := getattr(edificio, "_por_lugar", None)) is not None:
        por_lugar.tirar(minhas)
        por_lugar.por((*feito.parafusos.values(), *feito.chapas.values()))


def _por_lugar(edificio, quantas: int):
    """MT.1: com muitas ligações, cada uma só olha os parafusos e as chapas em volta dela."""
    from estructo.geometria.ligacoes_metalicas import MUITAS, PorLugar
    if quantas > MUITAS:
        edificio._por_lugar = PorLugar(edificio)
    return edificio


def _nomes(nomes) -> str:
    return ", ".join(nomes) if len(nomes) <= 3 else f"{len(nomes)} ligações"


def pecas_do_edificio(edificio) -> dict[str, list]:
    return {t: getattr(edificio, c) for t, c in _LISTA_DO_TIPO.items()}


def diferenca_das_pecas(listas: dict, contas: dict, x, feito, barras: dict[str, str] | None = None, antigas: dict | None = None,
                         ids: dict[str, str] | None = None) -> tuple[list, list, list]:
    """(criados, alterados, apagados) das chapas, dos parafusos e das soldas para `x` ficar com o que se gerou (None: sem peça nenhuma), com os
    mesmos ids de antes. `barras`: chave → id das barras que a própria macro cria (AS.5); o que se refere a uma que não foi criada cai.
    `ids`: o id que cada peça gerada passou a ter; a solda pode pegar a chapa que a ligação ao lado pôs (AS.3b)."""
    from estructo.modelo import comandos as cm
    antigas = {o.id: (t, k, o) for t, lista in listas.items() for k, o in enumerate(lista)} if antigas is None else antigas
    criados, alterados, apagados = [], [], []
    novas: dict[str, str] = {}
    ids = {} if ids is None else ids
    objetos = list(feito.objetos().items()) if feito is not None else []
    for chave, o in objetos:
        velha = antigas.get(x.criadas.get(chave, ""))
        if velha is not None and velha[0] == type(o).__name__:
            ids[o.id] = velha[2].id
            o.id, o.revisao = velha[2].id, velha[2].revisao
        novas[chave] = o.id
    onde, faltam = {**ids, **(barras or {}), **novas}, set()
    for chave, o in objetos:
        t = type(o).__name__
        o.nome = f"{x.nome}.{chave}"
        if isinstance(o, ps.SoldaMetalica):
            if barras is not None:
                conhecidas = {*onde, *x.base, *getattr(feito, "de_fora", ())}
                o.secundarias = [i for i in o.secundarias if i in conhecidas]
                if o.principal not in conhecidas or not o.secundarias:
                    faltam.add(chave)
                    continue
            o.principal, o.secundarias = onde.get(o.principal, o.principal), [onde.get(i, i) for i in o.secundarias]
        if isinstance(o, ps.ParafusosMetalicos):
            o.trocar_ids(onde)
        velha = antigas.get(o.id)
        if velha is not None and isinstance(o, ps.SoldaMetalica):
            o.manda = velha[2].manda                              # AS.2: refazer a ligação não desfaz a escolha
        if velha is not None and isinstance(o, ps.ParafusosMetalicos):
            o.oblongos = [q for q in velha[2].oblongos if q[1] > o.largura_do_furo]          # AS.7c: nem o furo oblongo
        if velha is None:
            criados.append(cm.Entrada(o.id, t, "", contas[t], o))
            contas[t] += 1
        elif velha[2] != o:
            alterados.append(cm.Entrada(o.id, t, "", antes=copy.deepcopy(velha[2]), depois=o))
    novas = {k: i for k, i in novas.items() if k not in faltam}
    for i in x.criadas.values():
        if i not in novas.values() and i in antigas:
            t, k, o = antigas[i]
            apagados.append(cm.Entrada(i, t, "", k, o))
    x.criadas = novas
    for campo in CAMPOS_DO_PERFIL:
        lista = getattr(feito, campo) if feito is not None else []
        setattr(x, campo, list(lista) if barras is None else [(barras[i], *resto) for i, *resto in lista if i in barras])
    return criados, alterados, apagados


def _diferenca(edificio, pares) -> tuple[tuple, tuple, tuple]:
    """(criados, alterados, apagados) para as ligações ficarem com o que se gerou (None: ela fica sem peça nenhuma)."""
    from estructo.modelo import comandos as cm
    listas = pecas_do_edificio(edificio)
    antigas = {o.id: (t, k, o) for t, lista in listas.items() for k, o in enumerate(lista)}
    existentes = {x.id: (k, x) for k, x in enumerate(edificio.ligacoes_metalicas)}
    contas = {t: len(lista) for t, lista in listas.items()}
    n = len(existentes)
    criados, alterados, apagados = [], [], []
    ids: dict[str, str] = {}                                         # a solda pode pegar a chapa que a ligação ao lado pôs (AS.3b)
    for x, feito in pares:
        for lista, mais in zip((criados, alterados, apagados), diferenca_das_pecas(listas, contas, x, feito, antigas=antigas, ids=ids)):
            lista += mais
        x.comuns = [ids.get(i, i) for i in feito.comuns] if feito is not None else []
        if feito is not None:
            x.problema = ""
        if x.id not in existentes:
            criados.append(cm.Entrada(x.id, "LigacaoMetalica", "", n, x))
            n += 1
        elif existentes[x.id][1] != x:
            alterados.append(cm.Entrada(x.id, "LigacaoMetalica", "", antes=copy.deepcopy(existentes[x.id][1]), depois=x))
    return tuple(criados), tuple(alterados), tuple(apagados)


def _vez(x: LigacaoMetalica) -> int:
    """A ordem de refazer: quem lê a barra vem depois de quem a põe no lugar, e a chapa de nó, que se recorta em volta da chapa de topo do banzo curvo (AS.4r),
    depois das pontas. O recorte da ponta conta de onde as outras a deixam, e a abertura vê tudo (MET.42)."""
    ordem = (NO, *DEPOIS_DAS_PONTAS, NA_PONTA, ABERTURA)
    return 1 + ordem.index(x.tipo) if x.tipo in ordem else 0


def ajustar_ligacoes(edificio, dif):
    """A diferença com as ligações das peças mudadas refeitas, na mesma ação (um Ctrl+Z desfaz tudo), e com o piso metálico cujo parafuso fica no lugar
    delas (AS.6h)."""
    from estructo.modelo.embaixo_do_piso import acompanhar_ligacoes
    nova = acompanhar_ligacoes(edificio, _com_as_ligacoes(edificio, dif))
    if not dif.avisos or nova is dif:
        return nova
    return replace(nova, avisos=tuple(dict.fromkeys((*dif.avisos, *nova.avisos))))      # quem ajusta monta a diferença de novo


def no_suporte(x) -> tuple[str, list[str]]:
    """(quem recebe, a terça ou as duas) do suporte de chapa ou da viga sobre o apoio, que é a macro da terça de perfil I (MET.9y); vazio nas outras."""
    if x.tipo in SUPORTES:
        return x.pecas[0], x.pecas[1:]
    return (x.pecas[1], [x.pecas[0], *x.pecas[2:]]) if x.tipo == SOBRE and len(x.pecas) > 1 else ("", [])


def _com_as_ligacoes(edificio, dif):
    if not getattr(edificio, "ligacoes_metalicas", None):
        return dif
    return _com_os_avisos_do_no(edificio, _com_as_aberturas(edificio, _com_as_refeitas(edificio, dif)))


PERTO_DA_ABERTURA = 1.0                      # m em volta do eixo dela: passa da meia altura de qualquer alma


def _com_as_aberturas(edificio, dif):
    """MET.42d: a abertura na alma se confere de novo quando um corte, uma chapa ou um parafuso entra, muda ou sai perto dela; a que já não cabe fica com o
    motivo e sai do perfil, e volta quando couber."""
    from estructo.modelo import comandos as cm
    fora = {e.id for e in dif.apagados}
    alvo = [x for x in edificio.ligacoes_metalicas if x.tipo == ABERTURA and x.id not in fora and fora.isdisjoint(x.pecas)]
    pecas, caixas = set(), []
    for e in (*dif.criados, *dif.alterados, *dif.apagados) if alvo else ():
        for o in (e.objeto, e.antes, e.depois):
            if e.tipo == "LigacaoMetalica" and o is not None and o.tipo != ABERTURA:
                pecas.update(o.pecas)
            if e.tipo == "ConjuntoMetalico" and o is not None:                  # o requadro do piso (AS.6c)
                pecas.update(i for i, *_r in (*o.cortes, *o.recortes))
            pontos = [] if o is None else [o.ponto(*p, 0.0) for p in o.contorno] if e.tipo == "ChapaMetalica" else o.lugares if e.tipo == "ParafusosMetalicos" else []
            if pontos:
                caixas.append([(min(c) - PERTO_DA_ABERTURA, max(c) + PERTO_DA_ABERTURA) for c in zip(*pontos)])

    def perto(x) -> bool:
        return any(all(min(p, q) < hi and max(p, q) > lo for p, q, (lo, hi) in zip(a, b, c)) for _i, a, b, *_r in x.vazios for c in caixas)
    ids = {x.id for x in alvo if pecas.intersection(x.pecas) or perto(x) or x.problema and (pecas or caixas)}
    if not ids:
        return dif
    depois = _depois(edificio, dif)
    extra = _refeitas(depois, [x for x in depois.ligacoes_metalicas if x.id in ids])
    return cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, *extra)) if any(extra) else dif


def _com_as_refeitas(edificio, dif):
    from estructo.modelo import comandos as cm
    dif = _sem_as_da_macro(edificio, dif)
    do_comando = {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados)}
    mudaram = {e.id for e in dif.alterados}
    # a que sai ou muda podia dividir parafusos ou enrijecedores com a do outro lado do mesmo pilar
    mudaram |= {i for e in (*dif.apagados, *dif.alterados) if e.tipo == "LigacaoMetalica" for i in (e.objeto or e.antes).pecas}
    apagadas = {e.id for e in dif.apagados}
    # MET.25j: a chapa de reforço encurta os enrijecedores do pilar, e a ligação que corta o pilar muda até onde ela vai
    novas = [e.objeto for e in dif.criados if e.tipo == "LigacaoMetalica"]
    com_reforco = {x.pecas[0] for x in (*edificio.ligacoes_metalicas, *novas) if x.tipo == REFORCO and x.pecas}
    mudaram |= {i for x in novas if x.tipo in (REFORCO, *CORTAM_O_PILAR) for i in x.pecas if i in com_reforco}
    podem = [x for x in edificio.ligacoes_metalicas if x.id not in do_comando and not apagadas.intersection(x.pecas)]
    # AS.3b: a que usa a chapa de outra ligação do nó passa a criar a sua quando uma das duas sai do lugar sem a outra; a chapa só mudada fica como está
    sairam = {e.id for e in dif.apagados} | {e.id for e in dif.alterados if e.tipo == "ChapaMetalica"
                                             and any(getattr(e.antes, c) != getattr(e.depois, c) for c in ("origem", "u", "v"))}
    juntas = {x.id for x in podem if not sairam.isdisjoint(x.comuns)}
    juntas |= {e.id for e in dif.criados if e.tipo == "LigacaoMetalica" and not do_comando.issuperset(e.objeto.comuns)}
    juntas |= {e.id for e in dif.alterados if e.tipo == "LigacaoMetalica" and not do_comando.issuperset(e.depois.comuns)
               and not {q.id for q in dif.alterados}.isdisjoint(e.depois.pecas)}
    com_base = {e.objeto.pecas[0] for e in dif.criados if e.tipo == "LigacaoMetalica" and e.objeto.tipo == BASE and e.objeto.pecas}
    chapas_mudadas = {e.id for e in dif.alterados if e.tipo == "ChapaMetalica"}
    com_base |= {x.pecas[0] for x in edificio.ligacoes_metalicas if x.tipo == BASE and x.pecas and x.criadas.get("CH") in chapas_mudadas}
    juntas |= {x.id for x in podem if x.tipo == NO and x.pecas and x.pecas[0] in com_base}             # MET.20v: solda-se na placa que nasceu ou mudou
    com_no = {i for e in (*dif.criados, *dif.apagados, *dif.alterados) if e.tipo == "LigacaoMetalica" for x in (e.objeto, e.antes, e.depois) if x is not None and x.tipo == NO
              for i in x.pecas}
    juntas |= {x.id for x in novas if deu_lugar(x)}         # copiada sem a chapa de nó, ela volta a ser inteira
    juntas |= {x.id for x in (*edificio.ligacoes_metalicas, *novas) if com_no and _com_reforcos(x) and x.pecas[0] in com_no and x.id not in apagadas}
    # e a que se refaz também: a do outro lado, sozinha, ficaria sem os parafusos comuns
    mudaram |= {x.pecas[0 if x.tipo == MONTADA else 1] for x in podem if (x.tipo in (*DE_PONTA, DUAS) or x.tipo == MONTADA and len(x.pecas) > 1)
                and mudaram.intersection(x.pecas)}
    # a terça sobe inteira pelo suporte que mais pede: quando um deles nasce, sai ou muda, os outros dela se refazem (MET.9m)
    dela = [e.objeto or e.depois for e in (*dif.criados, *dif.apagados, *dif.alterados) if e.tipo == "LigacaoMetalica"]
    dela += [x for x in edificio.ligacoes_metalicas if mudaram.intersection(x.pecas)]
    em_i = {b.id for b in edificio.barras_metalicas if b.funcao == "Terça"} if any(x.tipo == SOBRE for x in dela) else set()
    tercas = {i for x in dela for i in no_suporte(x)[1] if x.tipo in SUPORTES or i in em_i}
    alvo = [x for x in podem if mudaram.intersection(x.pecas) or tercas.intersection(no_suporte(x)[1])]
    # a chapa de reforço que já estava muda com o corte desta, que então nasce de novo na face dela
    do_reforco = [*novas, *(e.depois for e in dif.alterados if e.tipo == "LigacaoMetalica" and e.depois.parametros != e.antes.parametros)]
    alvo += [x for x in do_reforco if x.tipo in CORTAM_O_PILAR and com_reforco.intersection(x.pecas)]
    # a que nasce ou se refaz na ponta da barra muda o plano em que ela corre, e a chapa em volta do pilar e o cruzamento a acompanham
    alvo += [x for x in podem if x not in alvo and x.tipo in DEPOIS_DAS_PONTAS
             and any(_vez(y) <= _vez(x) and set(y.pecas).intersection(x.pecas if x.tipo == CRUZAMENTO else x.pecas[-1:]) for y in (*alvo, *novas))]
    # MET.42: o recorte da ponta se mede de onde as outras ligações da peça a deixam
    cortadas = {i for x in (*novas, *alvo) if x.tipo != NA_PONTA for i in x.pecas}
    alvo += [x for x in podem if x.tipo == NA_PONTA and x not in alvo and cortadas.intersection(x.pecas)]
    # copiado ou espelhado com a terça: no espelho a alma dela não troca de lado, e a chapa vai para as costas de novo
    pecas = {e.id for e in (*dif.criados, *dif.alterados) if e.tipo != "LigacaoMetalica"}
    levados = {x.id for e in (*dif.criados, *dif.alterados) if e.tipo == "LigacaoMetalica" and (x := e.objeto or e.depois).tipo in SUPORTES
               and pecas.intersection(x.pecas)}
    from estructo.modelo import encosto_longarinas as el
    na_parede_ = [x for x in edificio.ligacoes_metalicas if x.tipo == SUPORTE_DA_LONGARINA] if el.mexe(edificio, dif) else []
    # o joelho criado, mudado ou refeito muda os enrijecedores e a ponta do pilar do que está do outro lado, e só dele
    dados = [q for e in (*dif.criados, *dif.alterados) if e.tipo == "LigacaoMetalica" and (q := e.objeto or e.depois).tipo == JOELHO]
    if not alvo and not levados and not na_parede_ and not juntas and not dados:
        return dif
    antes = _depois(edificio, dif)
    depois = _encostado(copy.copy(antes))
    # a parede anda inteira: refazem-se também os suportes das longarinas que o comando não tocou
    andaram = {b.id for b, c in zip(depois.barras_metalicas, antes.barras_metalicas) if b is not c}
    alvo += [x for x in na_parede_ if x.id not in do_comando and not apagadas.intersection(x.pecas) and andaram.intersection(x.pecas)]
    ids = {x.id for x in alvo} | levados | juntas | (_do_outro_lado((edificio, depois), [*alvo, *dados]) & {x.id for x in podem})
    ids = _com_as_bases(depois, ids)
    if not ids:
        return dif
    extra = _refeitas(depois, [x for x in depois.ligacoes_metalicas if x.id in ids])
    if dados and any(e.tipo == "LigacaoMetalica" and e.depois.tipo == JOELHO and e.depois.problema and not e.antes.problema for e in extra[1]):
        # o do outro lado não coube com o do comando: os dois entram na mesma escolha, e o que já estava bom tem a vez
        bons = {x.id for x in edificio.ligacoes_metalicas if not x.problema}
        extra = _refeitas(depois, [x for x in depois.ligacoes_metalicas if x.id in ids | {x.id for x in dados}], {x.id for x in dados} - bons)
    if not any(extra):
        return dif
    return cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, *extra))


def refazer_no_espelho(edificio, dif):
    """AS.9u4: o perfil U espelhado continua aberto para o mesmo lado da linha dele, e a cantoneira nas almas se refaz por ele.
    A aba na peça, a altura e a distância entre os furos voltam a ser as automáticas, porque o apoio passa a mostrar o outro lado."""
    alvo = {e.id for e in (*dif.criados, *dif.alterados) if getattr(e.objeto or e.depois, "tipo", "") == CANTONEIRA}
    if not alvo:
        return dif
    from estructo.modelo import comandos as cm
    depois = _depois(edificio, dif)
    quais = [copy.deepcopy(x) for x in depois.ligacoes_metalicas if x.id in alvo]
    for x in quais:
        x.parametros.update(aba_peca=None, altura=None, entre=None)
    extra = _refeitas(depois, quais)
    return cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, *extra)) if any(extra) else dif


def _sem_as_da_macro(edificio, dif):
    """A barra que a macro refeita não tem mais leva a ligação dela, como em `comandos.apagar`: a chapa não fica solta no ar."""
    from estructo.modelo import comandos as cm
    da_macro = {i for e in dif.alterados if e.tipo == "ConjuntoMetalico" for i in e.antes.barras.values()}
    sairam = da_macro.intersection(e.id for e in dif.apagados)
    ja = {e.id for e in dif.apagados}
    ids = [i for i in sem_as_pecas(edificio, sairam) if i not in ja] if sairam else []
    if not ids:
        return dif
    fora = cm.apagar(_depois(edificio, dif), ids)
    return cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, fora.criados, fora.alterados, fora.apagados))


def refazer(edificio, ids, descricao: str = "Refazer ligações"):
    """A diferença que refaz as ligações destas peças com o edifício como está; None quando nada muda. É para quem altera a peça sem passar por
    `ajustar_ligacoes`."""
    from estructo.modelo import comandos as cm
    alvo = das_pecas(edificio, ids)
    ids = _com_as_bases(edificio, {x.id for x in alvo} | _do_outro_lado((edificio,), alvo))
    alvo = [copy.deepcopy(x) for x in edificio.ligacoes_metalicas if x.id in ids]
    extra = _refeitas(edificio, alvo) if alvo else ((), (), ())
    return cm.Diferenca(descricao, edificio.id, *extra) if any(extra) else None


def _refeitas(edificio, alvo, por_ultimo=()) -> tuple[tuple, tuple, tuple]:
    from estructo.geometria.ligacoes_metalicas import muitas
    with muitas(edificio, len(alvo)):
        # o enrijecedor das outras nasce na face da chapa de reforço, e a chapa de nó se solda na placa de base
        alvo = sorted(alvo, key=lambda x: (x.tipo != REFORCO, x.tipo != BASE, _vez(x)))
        pares = _contas_das_ligacoes(edificio, alvo, alvo, {})
        fora: dict[str, str] = {}
        vistas: set[str] = set()
        for x, feito in pares:
            if feito is None and x.tipo == JOELHO and x.id not in vistas:
                ids = {x.id} | _do_outro_lado((edificio,), [x])
                vistas |= ids
                if len(grupo := [y for y in alvo if y.id in ids]) > 1:
                    fora |= _quem_sai(edificio, alvo, grupo, por_ultimo)
        if fora:
            pares = _contas_das_ligacoes(edificio, alvo, alvo, fora)
        for x, feito in pares:
            if feito is None and x.tipo == JOELHO and x.id not in fora:
                x.problema = _porque(edificio, alvo, x, x.problema)[1]           # o do outro lado pode não estar em `alvo`
    return _diferenca(edificio, pares)


def _contas_das_ligacoes(edificio, alvo, quais, fora: dict[str, str]) -> list[tuple]:
    """[(ligação, o que ela gera)] de `quais`, que são de `alvo`, sem as que estão em `fora`: estas ficam com o motivo e sem peças."""
    pares, edificio_ = [], _por_lugar(_acumulador(edificio, alvo, fora), len(quais))
    if any(x.tipo == REFORCO for x in quais):                 # ela vai até o corte do pilar
        _com_os_cortes(edificio_, [x for x in alvo if x.tipo in CORTAM_O_PILAR and x.id not in fora])
    das_pontas = {i for x in quais if x.tipo == NA_PONTA for i in x.pecas}
    if das_pontas:
        _com_os_cortes(edificio_, [x for x in alvo if x.tipo != NA_PONTA and x.id not in fora and das_pontas.intersection(x.pecas)])
    for x in quais:
        pares.append((replace(copy.deepcopy(x), problema=fora[x.id]), None) if x.id in fora else _refeita(edificio_, copy.deepcopy(x)))
    from estructo.geometria.ligacoes_reforcos import dar_lugar_ao_no
    for x, feito in pares if any(x.tipo == NO for x in quais) else ():         # MET.20z: a chapa de nó, que lê a placa, nasceu depois dela
        if feito is not None:
            dar_lugar_ao_no(edificio_, x, feito)
    return pares


def _com_as_bases(edificio, ids) -> set[str]:
    """MET.20z: `ids` e as placas de base com nervuras dos pilares em que nasce, muda ou sai uma destas chapas de nó."""
    pilares = {i for x in edificio.ligacoes_metalicas if x.id in ids and x.tipo == NO for i in x.pecas}
    return {*ids, *(x.id for x in edificio.ligacoes_metalicas if pilares and _com_reforcos(x) and x.pecas[0] in pilares)}


def _com_reforcos(x: LigacaoMetalica) -> bool:
    return x.tipo == BASE and bool(x.pecas) and x.parametros.get("nervuras", SEM_NERVURAS) != SEM_NERVURAS


def solda_na_base(v: dict) -> bool:
    """Com os valores `v` da chapa de nó: se ela se solda na placa de base do pilar, quando desce até lá. A que cobre as barras tem só o comprimento soldado no pilar."""
    return v["na_base"] and v["forma"] in (JUSTA, RETANGULAR)


def deu_lugar(x: LigacaoMetalica) -> bool:
    """MET.20z: falta uma nervura, ou uma travessa está rasgada, por causa da chapa de nó."""
    inteiras = (4 if x.parametros.get("nervuras") == NAS_DUAS else 2) * sum(k[:2] == "CH" for k in x.criadas)
    return _com_reforcos(x) and (any(k[:2] == "SG" for k in x.criadas) or sum(k[:2] in ("NV", "TV") and "/" not in k for k in x.criadas) < inteiras)


def soldas_do_rasgo(edificio) -> set[str]:
    """As da travessa na chapa de nó. De um lado só, o cordão fica na face da travessa em que a borda do rasgo encosta (D-4502)."""
    return {i for x in edificio.ligacoes_metalicas if x.tipo == BASE for k, i in x.criadas.items() if k[:2] == "SG"}


def _com_os_avisos_do_no(edificio, dif):
    """MET.20z: o que muda na placa de base por causa da chapa de nó, que pode ser a única das duas que a tela mostra. Na cópia do pilar não se repete."""
    entradas = [e for e in (*dif.criados, *dif.alterados) if e.tipo == "LigacaoMetalica" and (e.objeto or e.depois).tipo in (NO, BASE)]
    pilares = {(e.objeto or e.depois).pecas[0] for e in entradas if (e.objeto or e.depois).pecas} - {e.id for e in dif.criados}
    if not pilares:
        return dif

    def avisos(onde) -> list[str]:
        from estructo.geometria.ligacoes_metalicas import gerar
        lista = []
        for x in onde.ligacoes_metalicas:
            if _com_reforcos(x) and x.pecas[0] in pilares and not x.problema:
                with contextlib.suppress(LigacaoInvalida):   # a que hoje não se gera mais: o aviso não impede de corrigi-la
                    lista += gerar(onde, copy.deepcopy(x)).do_no
        return lista
    novos = avisos(_depois(edificio, dif))
    ja = avisos(edificio) if novos else []
    novos = tuple(a for a in novos if a not in ja and a not in dif.avisos)
    return replace(dif, avisos=(*dif.avisos, *novos)) if novos else dif


def _quem_sai(edificio, alvo, grupo, por_ultimo=()) -> dict[str, str]:
    """Dos joelhos que disputam o mesmo trecho do pilar, os que saem, com o motivo. Os que estavam bons têm a vez; os que estavam sem peças, e depois os de
    `por_ultimo`, só voltam se não tirarem nenhum deles (D-3697)."""
    def falhas(fora) -> dict[str, str]:
        return {x.id: x.problema for x, feito in _contas_das_ligacoes(edificio, alvo, grupo, fora) if feito is None and x.id not in fora}

    def motivo(x, sem, ruins) -> str:
        return _porque(edificio, alvo, x, ruins.get(x.id) or next(iter(ruins.values()), x.problema or fora[x.id]), sem)[1]
    esperam = sorted((x for x in grupo if x.problema or x.id in por_ultimo), key=lambda x: x.id in por_ultimo)
    fora = {x.id: "fora desta conta" for x in esperam}
    while ruins := falhas(fora):
        fora |= _nao_cabem(edificio, alvo, ruins, fora)
    for x in [*(x for x in grupo if x.id in fora and x not in esperam), *esperam]:               # o que saiu por causa de outro que também saiu volta
        sem = {i: m for i, m in fora.items() if i != x.id}
        if not falhas(sem):
            fora = sem
    for x in grupo:                                      # o motivo diz com quem ela disputa no fim, e não quem saiu no caminho
        if x.id in fora:
            sem = {i: m for i, m in fora.items() if i != x.id}
            fora[x.id] = motivo(x, sem, falhas(sem))
    return fora


def _com_os_cortes(edificio_, alvo) -> None:
    """Põe no edifício os cortes que estas ligações vão fazer, antes de gerá-las de vez."""
    from estructo.geometria.ligacoes_metalicas import gerar
    novos = {}
    for x in alvo:
        try:
            feito = gerar(edificio_, copy.deepcopy(x))
            novos[x.id] = {"cortes": feito.cortes, "recortes": feito.recortes}
        except LigacaoInvalida:
            novos[x.id] = {"cortes": [], "recortes": []}
    edificio_.ligacoes_metalicas = [replace(x, **novos[x.id]) if x.id in novos else x for x in edificio_.ligacoes_metalicas]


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
    x.vazios = [(i, ponto(a), ponto(b), *resto) for i, a, b, *resto in x.vazios]
    x.desvios = [(i, k, vetor(d)) for i, k, d in x.desvios]
    x.bocas = [(i, ponto(a), ponto(o), vetor(d), r) for i, a, o, d, r in x.bocas]
    x.rasgos = [(i, ponto(a), ponto(b), vetor(n), largura) for i, a, b, n, largura in x.rasgos]


def transladar(x: LigacaoMetalica, dx: float, dy: float, dz: float = 0.0) -> None:
    _nos_pontos(x, lambda p: (p[0] + dx, p[1] + dy, p[2] + dz), lambda v: v)


def transformar_em_planta(x: LigacaoMetalica, ponto) -> None:
    o = ponto((0.0, 0.0))

    def vetor(v):
        q = ponto((v[0], v[1]))
        return q[0] - o[0], q[1] - o[1], v[2]
    _nos_pontos(x, lambda p: (*ponto(p[:2]), p[2]), vetor)


def _eixo_ao_contrario(o) -> str:
    """Qual eixo da peça o espelho deixa ao contrário do refletido, no nome do campo da ligação que o guarda (D-4245): a figura refletida tem os três
    trocados de mão, e a peça só chega ao lugar dela com um deles virado."""
    from estructo.modelo.barras_metalicas import BarraMetalica, giro_do_espelho
    if isinstance(o, BarraMetalica):                         # mantém as pontas: o U fica de cabeça para baixo, os outros trocam a largura
        return "viradas" if abs(giro_do_espelho(o.perfil) - math.pi) < 1e-9 else "trocadas"
    return {"Viga": "invertidas", "Pilar": "viradas"}.get(type(o).__name__, "")


def virar_recortes(objetos) -> None:
    """MET.34: no espelho, o U fica de cabeça para baixo na seção dele, e o recorte de cima passa a ser o de baixo nos eixos dela. A ligação guarda
    o que cada peça tem ao contrário, para se refazer no reflexo."""
    eixos = {o.id: eixo for o in objetos if (eixo := _eixo_ao_contrario(o))}
    viradas, pecas = {i for i, eixo in eixos.items() if eixo == "viradas"}, {o.id: o for o in objetos if o.id in eixos}
    for x in objetos if eixos else ():
        if hasattr(x, "recortes"):                                           # a ligação e a macro que corta a viga (AS.6c)
            x.recortes = [(i, a, b, -v1, -v0, *raio) if i in viradas else (i, a, b, v0, v1, *raio) for i, a, b, v0, v1, *raio in x.recortes]
            x.vazios = [(i, a, b, -v1, -v0, raio) if i in viradas else (i, a, b, v0, v1, raio) for i, a, b, v0, v1, raio in x.vazios]
        if isinstance(x, LigacaoMetalica):
            if x.tipo in (NA_PONTA, ABERTURA):               # MET.42: estes dizem as medidas nos eixos de agora
                if (o := pecas.get(x.pecas[0])) is not None:
                    x.parametros = _no_espelho({**padroes(x.tipo), **x.parametros}, o)
                continue
            for campo in DO_ESPELHO:
                setattr(x, campo, [i for i in x.pecas if (eixos.get(i) == campo) != (i in getattr(x, campo))])


def _no_espelho(v: dict, o) -> dict:
    """Os parâmetros do recorte na ponta e da abertura, ditos nos eixos da peça `o`, já espelhada."""
    from estructo.modelo.barras_metalicas import BarraMetalica, giro_do_espelho
    if not isinstance(o, BarraMetalica):                     # a viga do pavimento se espelha com os pontos na ordem contrária: só a ponta troca de nome
        qual = "ponta" if "ponta" in v else "de"
        return {**v, qual: {NO_INICIO: NO_FIM, NO_FIM: NO_INICIO}.get(v[qual], v[qual])}
    giro = giro_do_espelho(o.perfil)
    if "excentricidade" in v:                                # a abertura só tem lado na altura
        return {**v, "excentricidade": -v["excentricidade"] + 0.0} if giro > 3.0 else v
    a, b = v["inclina_altura"], v["inclina_largura"]
    if giro > 3.0:                                           # o U: os lados ficam, e em cima passa a ser embaixo
        de_baixo = v["recorte_comprimento_baixo"]
        v.update(inclina_altura=-a + 0.0, recorte_cima=v["recorte_baixo"], recorte_baixo=v["recorte_cima"], recorte_comprimento_baixo=v["recorte_comprimento"],
                 recorte_comprimento=v["recorte_comprimento"] if de_baixo is None else de_baixo)
    elif giro:                                               # a cantoneira de abas iguais: uma aba no lugar da outra
        v.update(inclina_altura=b, inclina_largura=a)
    else:
        v.update(inclina_largura=-b + 0.0)
    return v


def com_o_espelho_de(x: LigacaoMetalica, outra: LigacaoMetalica) -> None:
    """`x` conta o lado, a altura e a posição como `outra`: nas mesmas peças ou, na cópia, na que ocupa o lugar de cada uma (D-4245)."""
    mapa = {i: i for i in x.pecas} if set(x.pecas) == set(outra.pecas) else dict(zip(outra.pecas, x.pecas))
    for campo in DO_ESPELHO:
        setattr(x, campo, [mapa[i] for i in getattr(outra, campo) if i in mapa])


def sem_o_espelho(x: LigacaoMetalica) -> None:
    """As medidas de `x` passam a contar nos eixos que as peças têm agora."""
    x.viradas, x.trocadas, x.invertidas = [], [], []


def trocar_ids(x: LigacaoMetalica, mapa: dict[str, str]) -> None:
    for campo in ("pecas", *DO_ESPELHO):
        setattr(x, campo, [mapa.get(i, i) for i in getattr(x, campo)])
    x.criadas = {k: mapa[i] for k, i in x.criadas.items() if i in mapa}
    x.comuns = [mapa.get(i, i) for i in x.comuns]
    x.mestre = mapa.get(x.mestre, x.mestre)                  # a cópia da escrava sem a mestre continua a segui-la
    for campo in CAMPOS_DO_PERFIL:
        setattr(x, campo, [(mapa.get(i, i), *resto) for i, *resto in getattr(x, campo)])


def _em_tuplas(v):
    return tuple(_em_tuplas(x) for x in v) if isinstance(v, (list, tuple)) else v


def construir_ligacao(dados: dict, construir) -> LigacaoMetalica:
    dados = {**dados, **{k: [_em_tuplas(x) for x in dados[k]] for k in CAMPOS_DO_PERFIL if isinstance(dados.get(k), list)}}
    if dados.get("tipo") == NO and isinstance(dados.get("parametros"), dict):               # MET.37e: a de antes se refaz como estava
        dados["parametros"] = {"no_banzo": UMA_POR_PERFIL, **dados["parametros"]}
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
        if not all(ps._numeros(p, 3) for _i, a, o, d, _r in x.bocas for p in (a, o, d)) or any(not r > 0 for *_x, r in x.bocas):  # noqa: SLF001
            erros.append(f"{nome}: boca de lobo inválida.")
    return erros
