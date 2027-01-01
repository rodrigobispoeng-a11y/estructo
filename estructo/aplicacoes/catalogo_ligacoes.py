"""A biblioteca de ligações por categoria, como o cofre de ligações do Advance Steel (MET.38, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

Cada modelo é uma macro de `modelo.ligacoes_modelo` com os valores que a figura mostra e os cliques na ordem em que se pedem. O perfil do passo se confere na
hora: a peça errada não entra, e a linha de comando diz por quê.
MET.38d (27/12/2026): mais modelos do Advance Steel e do Tekla. MET.38f: tampas, tubos parafusados, duas vigas no mesmo apoio e joelho com diagonal.

As escadas (AS.11b) são macros de `modelo.conjuntos_metalicos` e pedem pontos no lugar das peças, na planta ou numa vista de lado. O guarda-corpo (AS.11b3), da
mesma família, pede as peças em que se apoia.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from estructo.aplicacoes.ligar_pecas import _postura
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

PILAR, VIGA, PECA, PONTO = "pilar", "viga", "perfil", "ponto"     # o que o passo aceita
ENGASTADAS, PORTICO, CHAPAS, CANTONEIRAS, APOIOS = "Viga engastada no pilar", "Joelhos e cumeeiras", "Chapas na ponta da viga", "Cantoneiras", "Assentos e apoios"
EMENDAS, BASES, NOS, REFORCOS, ESCADAS = "Emendas", "Placas de base", "Contraventamentos e treliças", "Enrijecedores e tampas", "Escadas"
CATEGORIAS = {                                                    # na ordem da tela → o ícone
    BASES: "ligacao_base", ENGASTADAS: "ligacao_soldada", PORTICO: "ligacao_joelho", CHAPAS: "ligacao_simples", CANTONEIRAS: "ligacao_cantoneiras",
    APOIOS: "ligacao_assento", EMENDAS: "ligacao_talas", NOS: "ligacao_no", REFORCOS: "ligacao_enrijecedores", ESCADAS: "macro_escada"}


@dataclass(frozen=True)
class Passo:
    texto: str                                                    # «Clique no pilar»
    aceita: str = PECA
    na_planta: str = ""                                           # dos pontos: o que se marca na planta, onde a altura vem do painel

    def na(self, planta: bool) -> str:
        return self.na_planta if planta and self.na_planta else self.texto


@dataclass(frozen=True)
class Modelo:
    id: str
    codigo: str                                                   # único e para sempre: o número não passa a outra ligação, nem quando uma sai da lista
    categoria: str
    nome: str
    tipo: str                                                     # a macro
    passos: tuple[Passo, ...]
    valores: dict = field(default_factory=dict)
    mais: str = ""                                                # o que ainda se pode clicar depois dos passos; vazio: o último clique já cria
    palavras: str = ""

    @property
    def titulo(self) -> str:
        return f"{self.codigo} {self.nome}"

    @property
    def do_usuario(self) -> bool:                                 # um padrão de `aplicacoes.padroes_de_ligacao`
        return self.id.startswith(DO_USUARIO)

    @property
    def da_estrutura(self) -> bool:                               # as escadas e o guarda-corpo, que se criam como as outras macros da estrutura
        return self.tipo in cj.TIPOS

    @property
    def por_pontos(self) -> bool:                                 # as escadas
        return self.da_estrutura and self.tipo not in cj.POR_BARRAS

    def parametros(self) -> dict:
        return {**fonte(self.tipo).padroes(self.tipo), **self.valores}


def fonte(tipo: str):
    """O módulo da macro, que tem `TIPOS`, `padroes` e `conferir`."""
    return cj if tipo in cj.TIPOS else lm


DO_USUARIO = "u:"
_P, _V = Passo("Clique no pilar", PILAR), Passo("Clique na viga que chega", VIGA)
_NO_PILAR, _NA_VIGA = (_P, _V), (Passo("Clique na viga de apoio", VIGA), _V)
_NO_JOELHO, _NA_CUMEEIRA = (_P, Passo("Clique na viga inclinada", VIGA)), (Passo("Clique numa das vigas", VIGA), Passo("Clique na outra viga", VIGA))
_DA_EMENDA = (Passo("Clique na peça a emendar"),)
_OU_A_OUTRA = "Clique na peça alinhada com ela, se forem duas"
_DO_X = (Passo("Clique na barra que passa inteira"), Passo("Clique na barra que a cruza"))
_DO_CANTO = (_P, Passo("Clique na primeira viga", VIGA), Passo("Clique na viga em esquadro com ela", VIGA), Passo("Clique na barra horizontal entre as duas", VIGA))
_DO_NO, _OUTRAS = (Passo("Clique no pilar, na viga ou no banzo que recebe a chapa"), Passo("Clique na barra que chega")), "Clique nas outras barras do nó"
_NA_PECA = (Passo("Clique no perfil, no ponto em que ele vai"),)
_NA_PONTA, _NAS_PONTAS = (Passo("Clique no perfil, perto da ponta que recebe a tampa"),), (Passo("Clique no perfil que recebe as tampas"),)
_DOS_DUPLOS, _OU_O_PARALELO = (Passo("Clique na barra de perfil duplo ou no primeiro dos dois perfis"),), "Clique no perfil paralelo a ele, se forem dois"
_DO_DUPLO = (Passo("Clique na barra de dois perfis pelas costas"),)
_DOIS_PERFIS = (Passo("Clique no primeiro perfil"), Passo("Clique no perfil paralelo a ele"))
_DUAS_NO_PILAR = (_P, Passo("Clique na viga de um lado do pilar", VIGA), Passo("Clique na viga do outro lado", VIGA))
_DUAS_NA_VIGA = (Passo("Clique na viga de apoio", VIGA), Passo("Clique na viga de um lado dela", VIGA), Passo("Clique na viga do outro lado", VIGA))
_DA_ESCADA = (Passo("Clique no pé da escada", PONTO), Passo("Clique no topo, na face de cima da viga em que ela chega", PONTO, "Clique no ponto em que ela chega em cima"))
_COM_GIRO = (Passo("Clique no pé da escada", PONTO), Passo("Clique no rumo do primeiro lance, na cota do piso de cima", PONTO, "Clique no rumo do primeiro lance"))
_DO_MARINHEIRO = (Passo("Clique no pé, na face da parede ou do perfil", PONTO, "Clique na face da parede ou do perfil"),
                  Passo("Clique no topo, na mesma face", PONTO, "Clique do lado de quem sobe"))
_DA_HELICOIDAL = (Passo("Clique no pé do poste", PONTO, "Clique no centro do poste"), Passo("Clique no topo do poste", PONTO, "Clique no ponto em que ela começa"))
_DO_GUARDA_CORPO, _E_SEGUE = (Passo("Clique na longarina da escada, na viga ou no piso metálico"),), "Clique noutra para ele seguir por ela, ou de novo para tirá-la"


MODELOS = (
    Modelo("base-gancho", "101", BASES, "Placa de base com chumbadores em gancho", lm.BASE, (_P,), {"chumbador": ps.GANCHO}),
    Modelo("base-reto", "102", BASES, "Placa de base com chumbadores retos e porca", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA}),
    Modelo("base-quimico", "103", BASES, "Placa de base com chumbador químico", lm.BASE, (_P,), {"chumbador": ps.QUIMICO}, palavras="adesivo resina"),
    Modelo("base-parabolt", "104", BASES, "Placa de base com parabolt", lm.BASE, (_P,), {"chumbador": ps.PARABOLT}, palavras="expansão mecânico"),
    Modelo("base-seis", "105", BASES, "Placa de base com seis chumbadores", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "no_comprimento": 3}),
    Modelo("base-graute", "106", BASES, "Placa de base com furos de graute", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "furos_graute": "2"}),
    Modelo("base-dois", "107", BASES, "Placa de base com dois chumbadores", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "no_comprimento": 1}, palavras="rotulada base plate"),
    Modelo("base-oito", "108", BASES, "Placa de base com oito chumbadores", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "na_largura": 3, "no_comprimento": 3}, palavras="base plate"),
    Modelo("base-deslocada", "109", BASES, "Placa de base fora do eixo do pilar", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "desvio_y": 80.0},
           palavras="assimétrica divisa asymmetric"),
    Modelo("base-nervuras-mesas", "110", BASES, "Placa de base com nervuras nas mesas", lm.BASE, (_P,),
           {"chumbador": ps.COM_PLACA, "nervuras": lm.NAS_MESAS}, palavras="stiffened base plate enrijecida"),
    Modelo("base-nervuras", "111", BASES, "Placa de base com nervuras nas mesas e na alma", lm.BASE, (_P,),
           {"chumbador": ps.COM_PLACA, "nervuras": lm.NAS_DUAS}, palavras="stiffened base plate enrijecida"),
    Modelo("base-travessas", "112", BASES, "Placa de base com travessas", lm.BASE, (_P,),
           {"chumbador": ps.COM_PLACA, "nervuras": lm.TRAVESSAS}, palavras="traverse enrijecida engastada"),
    Modelo("base-cisalhamento", "113", BASES, "Placa de base com barra de cisalhamento", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "barra": lm.EM_CHAPA},
           palavras="shear key shear lug força horizontal"),
    Modelo("base-cisalhamento-cruz", "114", BASES, "Placa de base com barra de cisalhamento em cruz", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "barra": lm.EM_CRUZ},
           palavras="shear key shear lug força horizontal"),

    Modelo("topo-pilar", "201", ENGASTADAS, "Chapa de topo com enrijecedores", lm.TOPO, _NO_PILAR, palavras="end plate rígida"),
    Modelo("topo-pilar-estendida", "202", ENGASTADAS, "Chapa de topo estendida em cima e embaixo", lm.TOPO, _NO_PILAR, {"sobra_cima": 90.0, "sobra_baixo": 90.0},
           palavras="end plate rígida"),
    Modelo("topo-pilar-cima", "203", ENGASTADAS, "Chapa de topo estendida em cima", lm.TOPO, _NO_PILAR, {"sobra_cima": 90.0}, palavras="end plate rígida"),
    Modelo("topo-pilar-simples", "204", ENGASTADAS, "Chapa de topo sem enrijecedores", lm.TOPO, _NO_PILAR, {"enrijecer": False}, palavras="end plate"),
    Modelo("soldada", "205", ENGASTADAS, "Viga soldada no pilar", lm.VIGA_SOLDADA, _NO_PILAR, palavras="rígida solda de obra"),
    Modelo("chapas-de-mesa", "206", ENGASTADAS, "Chapas parafusadas nas mesas da viga", lm.MESAS, _NO_PILAR, {"prender": lm.PARAFUSADA}, palavras="moment flange plate rígida"),
    Modelo("topo-pilar-baixo", "207", ENGASTADAS, "Chapa de topo estendida embaixo", lm.TOPO, _NO_PILAR, {"sobra_baixo": 90.0}, palavras="end plate rígida"),
    Modelo("topo-pilar-quatro", "208", ENGASTADAS, "Chapa de topo com quatro colunas de parafusos", lm.TOPO, _NO_PILAR, {"colunas": "4", "sobra_cima": 90.0, "sobra_baixo": 90.0},
           palavras="end plate rígida"),
    Modelo("topo-pilar-alma", "209", ENGASTADAS, "Chapa de topo na alma do pilar, com chapas atrás", lm.TOPO, _NO_PILAR, {"atras": True}, palavras="end plate rígida"),
    Modelo("topo-pilar-penetracao", "210", ENGASTADAS, "Chapa de topo com solda de penetração total", lm.TOPO, _NO_PILAR,
           {"solda": ps.TOTAL, "sobra_cima": 90.0, "sobra_baixo": 90.0}, palavras="end plate rígida chanfro"),
    Modelo("soldada-alma", "211", ENGASTADAS, "Viga soldada na alma do pilar, com chapas atrás", lm.VIGA_SOLDADA, _NO_PILAR, {"atras": True}, palavras="rígida solda de obra"),
    Modelo("chapas-de-mesa-soldadas", "212", ENGASTADAS, "Chapas soldadas nas mesas da viga", lm.MESAS, _NO_PILAR, {"prender": lm.SOLDADA}, palavras="moment flange plate rígida solda de obra"),

    Modelo("joelho", "301", PORTICO, "Joelho com a chapa em pé", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE}),
    Modelo("joelho-misula", "302", PORTICO, "Joelho com mísula", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "misula": lm.MISULA_EMBAIXO}, palavras="haunch"),
    Modelo("joelho-deitada", "303", PORTICO, "Joelho com a chapa no topo do pilar", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.DEITADA}),
    Modelo("joelho-diagonal", "304", PORTICO, "Joelho com a chapa na diagonal", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.NO_CANTO}),
    Modelo("joelho-soldado", "305", PORTICO, "Joelho soldado", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "uniao": lm.SOLDADA}),
    Modelo("cumeeira", "306", PORTICO, "Cumeeira", lm.CUMEEIRA, _NA_CUMEEIRA, palavras="apex"),
    Modelo("cumeeira-misula", "307", PORTICO, "Cumeeira com mísula", lm.CUMEEIRA, _NA_CUMEEIRA, {"misula": lm.MISULA_EMBAIXO}, palavras="apex haunch"),
    Modelo("cumeeira-soldada", "308", PORTICO, "Cumeeira soldada", lm.CUMEEIRA, _NA_CUMEEIRA, {"uniao": lm.SOLDADA}, palavras="apex"),
    Modelo("joelho-misula-cima", "309", PORTICO, "Joelho com mísula em cima da viga", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "misula": lm.MISULA_EM_CIMA}, palavras="haunch"),
    Modelo("joelho-misula-dupla", "310", PORTICO, "Joelho com mísula em cima e embaixo", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "misula": lm.MISULA_DOIS},
           palavras="haunch duas"),
    Modelo("joelho-deitada-misula", "311", PORTICO, "Joelho com a chapa no topo do pilar e mísula", lm.JOELHO, _NO_JOELHO,
           {"posicao_chapa": lm.DEITADA, "misula": lm.MISULA_EMBAIXO}, palavras="haunch"),
    Modelo("joelho-nervura", "312", PORTICO, "Joelho com nervura na chapa", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "nervura": True}, palavras="stiffened end plate"),
    Modelo("cumeeira-nervura", "313", PORTICO, "Cumeeira com nervura na chapa", lm.CUMEEIRA, _NA_CUMEEIRA, {"nervura": True}, palavras="apex stiffened"),
    Modelo("cumeeira-misula-dupla", "314", PORTICO, "Cumeeira com mísula em cima e embaixo", lm.CUMEEIRA, _NA_CUMEEIRA, {"misula": lm.MISULA_DOIS, "borda": 80.0}, palavras="apex haunch duas"),
    Modelo("joelho-reforco-diagonal", "315", PORTICO, "Joelho com diagonal na alma do pilar", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "diagonal": True},
           palavras="diagonal stiffener enrijecedor bisel painel"),

    Modelo("simples-pilar", "401", CHAPAS, "Chapa simples no pilar", lm.SIMPLES, _NO_PILAR, palavras="shear plate aleta"),
    Modelo("simples-pilar-dupla", "402", CHAPAS, "Chapa dos dois lados da alma", lm.SIMPLES, _NO_PILAR, {"lado": lm.DOIS_LADOS}, palavras="shear plate dupla"),
    Modelo("simples-pilar-colunas", "403", CHAPAS, "Chapa simples com duas colunas de parafusos", lm.SIMPLES, _NO_PILAR, {"colunas": 2}, palavras="shear plate"),
    Modelo("simples-viga", "404", CHAPAS, "Chapa simples em outra viga", lm.SIMPLES, _NA_VIGA, palavras="shear plate viga em viga recorte"),
    Modelo("topo-viga", "405", CHAPAS, "Chapa de topo em outra viga", lm.TOPO, _NA_VIGA, palavras="end plate viga em viga recorte"),
    Modelo("simples-pilar-travas", "406", CHAPAS, "Chapa simples na alma do pilar, com travas", lm.SIMPLES, _NO_PILAR, {"travas": True}, palavras="shear plate full depth estendida"),
    Modelo("simples-pilar-dentro", "407", CHAPAS, "Chapa simples com a viga entre as mesas do pilar", lm.SIMPLES, _NO_PILAR, {"dentro": True}, palavras="shear plate alma"),
    Modelo("simples-viga-mesas", "408", CHAPAS, "Chapa de mesa a mesa em outra viga", lm.SIMPLES, _NA_VIGA, {"de_mesa_a_mesa": True},
           palavras="shear plate full depth viga em viga sem recorte"),
    Modelo("simples-viga-atras", "409", CHAPAS, "Chapa de mesa a mesa com enrijecedor atrás", lm.SIMPLES, _NA_VIGA, {"de_mesa_a_mesa": True, "atras": True},
           palavras="shear plate full depth viga em viga sem recorte stiffener"),
    Modelo("simples-viga-dupla", "410", CHAPAS, "Chapa dos dois lados da alma em outra viga", lm.SIMPLES, _NA_VIGA, {"lado": lm.DOIS_LADOS}, palavras="shear plate dupla recorte"),
    Modelo("simples-viga-colunas", "411", CHAPAS, "Duas colunas de parafusos em outra viga", lm.SIMPLES, _NA_VIGA, {"colunas": 2}, palavras="shear plate recorte"),
    Modelo("duas-vigas-pilar", "412", CHAPAS, "Duas vigas, uma de cada lado do pilar", lm.DUAS, _DUAS_NO_PILAR, palavras="two sided shear plate double"),
    Modelo("duas-vigas-viga", "413", CHAPAS, "Duas vigas, uma de cada lado de outra viga", lm.DUAS, _DUAS_NA_VIGA, palavras="two sided shear plate double recorte"),
    Modelo("duas-vigas-atravessa", "414", CHAPAS, "Duas vigas numa chapa que atravessa o tubo", lm.DUAS, _DUAS_NO_PILAR, {"atravessa": True},
           palavras="through plate two sided shear plate pilar tubular rasgo"),

    Modelo("cantoneiras-pilar", "501", CANTONEIRAS, "Duas cantoneiras parafusadas", lm.CANTONEIRAS, _NO_PILAR, palavras="clip angle"),
    Modelo("cantoneira-uma", "502", CANTONEIRAS, "Uma cantoneira parafusada", lm.CANTONEIRAS, _NO_PILAR, {"lado": lm.UM_LADO}, palavras="clip angle"),
    Modelo("cantoneiras-soldadas-viga", "503", CANTONEIRAS, "Cantoneiras soldadas na viga", lm.CANTONEIRAS, _NO_PILAR, {"na_viga": lm.SOLDADA}, palavras="clip angle"),
    Modelo("cantoneiras-soldadas-apoio", "504", CANTONEIRAS, "Cantoneiras soldadas no pilar", lm.CANTONEIRAS, _NO_PILAR, {"no_apoio": lm.SOLDADA}, palavras="clip angle"),
    Modelo("cantoneiras-viga", "505", CANTONEIRAS, "Cantoneiras em outra viga", lm.CANTONEIRAS, _NA_VIGA, palavras="clip angle viga em viga recorte"),
    Modelo("cantoneiras-soldadas", "506", CANTONEIRAS, "Cantoneiras soldadas na viga e no pilar", lm.CANTONEIRAS, _NO_PILAR, {"na_viga": lm.SOLDADA, "no_apoio": lm.SOLDADA},
           palavras="clip angle"),
    Modelo("cantoneira-uma-soldada", "507", CANTONEIRAS, "Uma cantoneira soldada no pilar", lm.CANTONEIRAS, _NO_PILAR, {"lado": lm.UM_LADO, "no_apoio": lm.SOLDADA}, palavras="clip angle"),
    Modelo("cantoneira-uma-viga", "508", CANTONEIRAS, "Uma cantoneira em outra viga", lm.CANTONEIRAS, _NA_VIGA, {"lado": lm.UM_LADO}, palavras="clip angle viga em viga recorte"),
    Modelo("cantoneiras-soldadas-outra-viga", "509", CANTONEIRAS, "Cantoneiras soldadas na viga que chega em outra", lm.CANTONEIRAS, _NA_VIGA, {"na_viga": lm.SOLDADA},
           palavras="clip angle viga em viga recorte"),

    Modelo("assento-cantoneira", "601", APOIOS, "Assento de cantoneira parafusada", lm.ASSENTO, _NO_PILAR, palavras="seated"),
    Modelo("assento-cantoneira-soldada", "602", APOIOS, "Assento de cantoneira soldada", lm.ASSENTO, _NO_PILAR, {"prender": lm.SOLDADA}, palavras="seated"),
    Modelo("assento-console", "603", APOIOS, "Console de chapas com nervura", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE}, palavras="seated consolo"),
    Modelo("assento-console-duas", "604", APOIOS, "Console com duas nervuras", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE, "nervuras": "2"}, palavras="seated consolo"),
    Modelo("assento-chapa", "605", APOIOS, "Assento de chapa grossa", lm.ASSENTO, _NO_PILAR, {"como": lm.NA_CHAPA}, palavras="seated"),
    Modelo("sobre-pilar", "606", APOIOS, "Viga por cima do pilar", lm.SOBRE, (_P, Passo("Clique na viga que passa por cima", VIGA)), palavras="cap plate tampa"),
    Modelo("sobre-viga", "607", APOIOS, "Viga por cima de outra viga", lm.SOBRE, (Passo("Clique na viga de baixo", VIGA), Passo("Clique na viga que passa por cima", VIGA))),
    Modelo("assento-console-i", "608", APOIOS, "Console em perfil I", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE, "mesa_baixo": True}, palavras="seated consolo bracket corbel"),
    Modelo("assento-console-alma", "609", APOIOS, "Console entre as mesas do pilar", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE, "nas_mesas": True}, palavras="seated consolo alma"),
    Modelo("assento-sem-trava", "610", APOIOS, "Assento de cantoneira sem trava em cima", lm.ASSENTO, _NO_PILAR, {"trava": lm.SEM_TRAVA}, palavras="seated"),
    Modelo("sobre-pilar-enrijecida", "611", APOIOS, "Viga por cima do pilar, com enrijecedores nela", lm.SOBRE, (_P, Passo("Clique na viga que passa por cima", VIGA)),
           {"enrijecer_viga": True}, palavras="cap plate tampa stiffener"),
    Modelo("sobre-viga-enrijecida", "612", APOIOS, "Viga por cima de outra, com enrijecedores nas duas", lm.SOBRE,
           (Passo("Clique na viga de baixo", VIGA), Passo("Clique na viga que passa por cima", VIGA)), {"enrijecer_viga": True}, palavras="stiffener"),

    Modelo("talas", "701", EMENDAS, "Talas nas mesas e na alma", lm.TALAS, _DA_EMENDA, mais=_OU_A_OUTRA, palavras="splice"),
    Modelo("talas-internas", "702", EMENDAS, "Talas por fora e por dentro das mesas", lm.TALAS, _DA_EMENDA, {"internas": True}, _OU_A_OUTRA, palavras="splice"),
    Modelo("talas-alma", "703", EMENDAS, "Talas só na alma", lm.TALAS, _DA_EMENDA, {"talas": lm.SO_ALMA}, _OU_A_OUTRA, palavras="splice"),
    Modelo("talas-mesas", "704", EMENDAS, "Talas só nas mesas", lm.TALAS, _DA_EMENDA, {"talas": lm.SO_MESAS}, _OU_A_OUTRA, palavras="splice"),
    Modelo("emenda-topo", "705", EMENDAS, "Duas chapas de topo", lm.EMENDA_TOPO, _DA_EMENDA, mais=_OU_A_OUTRA, palavras="splice end plate flange"),
    Modelo("emenda-topo-estendida", "706", EMENDAS, "Duas chapas de topo estendidas", lm.EMENDA_TOPO, _DA_EMENDA, {"sobra_cima": 90.0, "sobra_baixo": 90.0}, _OU_A_OUTRA,
           palavras="splice end plate flange"),
    Modelo("talas-colunas", "707", EMENDAS, "Talas com duas colunas de parafusos na alma", lm.TALAS, _DA_EMENDA, {"colunas": 2, "na_mesa": 3}, _OU_A_OUTRA, palavras="splice"),
    Modelo("emenda-topo-baixo", "708", EMENDAS, "Duas chapas de topo estendidas embaixo", lm.EMENDA_TOPO, _DA_EMENDA, {"sobra_baixo": 90.0}, _OU_A_OUTRA,
           palavras="splice end plate flange"),
    Modelo("emenda-topo-quatro", "709", EMENDAS, "Duas chapas de topo com quatro colunas de parafusos", lm.EMENDA_TOPO, _DA_EMENDA, {"colunas": "4", "sobra_cima": 90.0, "sobra_baixo": 90.0},
           _OU_A_OUTRA, palavras="splice end plate flange"),
    Modelo("emenda-topo-penetracao", "710", EMENDAS, "Duas chapas de topo com solda de penetração total", lm.EMENDA_TOPO, _DA_EMENDA,
           {"solda": ps.TOTAL, "sobra_cima": 90.0, "sobra_baixo": 90.0}, _OU_A_OUTRA, palavras="splice end plate flange chanfro"),

    Modelo("no-parafusado", "801", NOS, "Chapa de nó parafusada", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA}, _OUTRAS, palavras="gusset"),
    Modelo("no-soldado", "802", NOS, "Chapa de nó soldada", lm.NO, _DO_NO, {"prender": lm.SOLDADA}, _OUTRAS, palavras="gusset"),
    Modelo("no-retangular", "803", NOS, "Chapa de nó retangular", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA, "forma": lm.RETANGULAR}, _OUTRAS, palavras="gusset"),
    Modelo("cruzamento", "804", NOS, "Cruzamento em X com chapa no meio", lm.CRUZAMENTO, _DO_X, {"como": lm.CHAPA_NO_MEIO}, palavras="gusset brace xis"),
    Modelo("contorno", "805", NOS, "Chapa em volta do pilar, na horizontal", lm.EM_VOLTA, _DO_CANTO, palavras="gusset wraparound contorno canto"),
    Modelo("no-envolve", "806", NOS, "Chapa de nó que cobre as barras", lm.NO, _DO_NO, {"prender": lm.SOLDADA, "forma": lm.ENVOLVE}, _OUTRAS, palavras="gusset"),
    Modelo("no-uma", "807", NOS, "Chapa de nó de uma diagonal", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA, "quantidade": 3}, _OUTRAS, palavras="gusset bracing"),
    Modelo("no-soldado-retangular", "808", NOS, "Chapa de nó retangular soldada", lm.NO, _DO_NO, {"prender": lm.SOLDADA, "forma": lm.RETANGULAR}, _OUTRAS, palavras="gusset"),
    Modelo("cruzamento-parafuso", "809", NOS, "Cruzamento em X com um parafuso", lm.CRUZAMENTO, _DO_X, {"como": lm.UM_PARAFUSO}, palavras="brace xis"),
    Modelo("no-tubo-rasgada", "810", NOS, "Tubos com chapa na ponta rasgada", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA, "tubo": lm.LINGUA}, _OUTRAS,
           palavras="gusset hss slotted tube knife plate tubular"),
    Modelo("no-tubo-sanduiche", "811", NOS, "Tubos com chapas sanduíche", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA, "tubo": lm.SANDUICHE}, _OUTRAS,
           palavras="gusset hss tube sandwich plate tubular"),
    Modelo("no-banzo-u", "812", NOS, "Chapa de nó na treliça de banzos em U", lm.NO, (Passo("Clique no banzo em U"), Passo("Clique num montante ou numa diagonal do nó")),
           {"prender": lm.SOLDADA, "medidas": 5.0}, "Clique nos outros montantes e diagonais do nó", palavras="gusset tesoura montante diagonal cantoneiras de costas truss"),
    Modelo("no-banzo-u-abas", "813", NOS, "Chapas de nó nas abas do banzo em U", lm.NO, (Passo("Clique no banzo em U"), Passo("Clique num montante ou numa diagonal do nó")),
           {"prender": lm.SOLDADA, "no_banzo": lm.NAS_ABAS, "espessura": 4.75, "medidas": 5.0}, "Clique nos outros montantes e diagonais do nó",
           palavras="gusset tesoura montante diagonal cantoneiras afastadas em U duas chapas truss"),

    Modelo("enrijecedores", "901", REFORCOS, "Enrijecedores dos dois lados da alma", lm.ENRIJECEDORES, _NA_PECA, palavras="stiffener nervura"),
    Modelo("enrijecedor-um", "902", REFORCOS, "Enrijecedor de um lado da alma", lm.ENRIJECEDORES, _NA_PECA, {"lado": lm.UM_LADO}, palavras="stiffener nervura"),
    Modelo("enrijecedores-tres", "903", REFORCOS, "Três pares de enrijecedores, a cada 300 mm", lm.ENRIJECEDORES, _NA_PECA, {"quantidade": 3, "passo": 300.0}, palavras="stiffener repetidos"),
    Modelo("enrijecedores-curtos", "904", REFORCOS, "Enrijecedores que param antes da mesa de baixo", lm.ENRIJECEDORES, _NA_PECA, {"altura": 200.0}, palavras="stiffener nervura parcial"),
    Modelo("enrijecedores-penetracao", "905", REFORCOS, "Enrijecedores com solda de penetração total", lm.ENRIJECEDORES, _NA_PECA, {"solda": ps.TOTAL}, palavras="stiffener nervura chanfro"),
    Modelo("tampa", "906", REFORCOS, "Tampa de perfil soldada", lm.TAMPA, _NA_PONTA, palavras="cap plate end cap tubo fechamento"),
    Modelo("tampa-respiro", "907", REFORCOS, "Tampa de tubo com furo de respiro", lm.TAMPA, _NA_PONTA, {"respiro": "1"}, palavras="cap plate vent hole galvanização tubular"),
    Modelo("tampa-duas", "908", REFORCOS, "Tampas nas duas pontas do perfil", lm.TAMPA, _NAS_PONTAS, {"ponta": lm.NAS_DUAS_PONTAS}, palavras="cap plate end cap tubo fechamento"),
    Modelo("travejamento-costas", "909", REFORCOS, "Chapas soldadas entre as costas do perfil duplo", lm.TRAVEJAMENTO, _DO_DUPLO, {"peca": lm.ENTRE_AS_COSTAS},
           palavras="travejamento espaçadora presilha batten stitch plate dupla cantoneira 2L"),
    Modelo("travejamento-costas-parafusada", "910", REFORCOS, "Chapas parafusadas entre as costas do perfil duplo", lm.TRAVEJAMENTO, _DO_DUPLO,
           {"peca": lm.ENTRE_AS_COSTAS, "prender": lm.PARAFUSADA}, palavras="travejamento espaçadora presilha batten stitch plate dupla cantoneira 2L"),
    Modelo("travejamento-dobrada", "911", REFORCOS, "Cantoneiras dobradas por fora do perfil duplo", lm.TRAVEJAMENTO, _DOS_DUPLOS, {"peca": lm.CANTONEIRA_DOBRADA},
           _OU_O_PARALELO, palavras="travejamento presilha batten bent angle dupla cantoneira 2L"),
    Modelo("travejamento-em-u", "912", REFORCOS, "Chapas por fora das duas cantoneiras em U", lm.TRAVEJAMENTO, _DOS_DUPLOS, {"peca": lm.CHAPA_POR_FORA}, _OU_O_PARALELO,
           palavras="travejamento presilha travessa batten dupla cantoneira 2L"),
    Modelo("travejamento-dois-perfis", "913", REFORCOS, "Travessas entre dois perfis paralelos", lm.TRAVEJAMENTO, _DOIS_PERFIS, {"peca": lm.CHAPA_POR_FORA, "face": lm.NAS_DUAS_FACES},
           palavras="travejamento quadro travessa batten duplo U"),

    Modelo("escada-reta", "1001", ESCADAS, "Escada reta com degraus de chapa", cj.ESCADA, _DA_ESCADA, {"degrau": cj.DE_CHAPA, "prender": cj.PARAFUSADO}, palavras="straight stair lance"),
    Modelo("escada-reta-grade", "1002", ESCADAS, "Escada reta com degraus de grade", cj.ESCADA, _DA_ESCADA, {"degrau": cj.DE_GRADE}, palavras="straight stair grating lance"),
    Modelo("escada-reta-soldada", "1003", ESCADAS, "Escada reta com degraus soldados", cj.ESCADA, _DA_ESCADA, {"prender": cj.SOLDADO}, palavras="straight stair welded lance"),
    Modelo("escada-reta-patamar", "1004", ESCADAS, "Escada reta com patamar no meio", cj.ESCADA, _DA_ESCADA, {"patamares": "1"}, palavras="straight stair landing descanso"),
    Modelo("escada-em-l", "1005", ESCADAS, "Escada em L com patamar", cj.ESCADA_LU, _COM_GIRO, {"forma": cj.EM_L, "lances": cj.DOIS_LANCES}, palavras="quarter landing stair patamar lance vira"),
    Modelo("escada-em-u", "1006", ESCADAS, "Escada em U com patamar", cj.ESCADA_LU, _COM_GIRO, {"forma": cj.EM_U, "lances": cj.DOIS_LANCES}, palavras="half landing stair patamar lance volta"),
    Modelo("marinheiro-parede", "1007", ESCADAS, "Escada marinheiro na parede, com gaiola", cj.MARINHEIRO, _DO_MARINHEIRO, {"fixacao": cj.NA_PAREDE, "gaiola": cj.COM_GAIOLA},
           palavras="cage ladder vertical"),
    Modelo("marinheiro-parede-aberta", "1008", ESCADAS, "Escada marinheiro na parede, sem gaiola", cj.MARINHEIRO, _DO_MARINHEIRO, {"fixacao": cj.NA_PAREDE, "gaiola": cj.SEM_GAIOLA},
           palavras="ladder vertical"),
    Modelo("marinheiro-perfil", "1009", ESCADAS, "Escada marinheiro no perfil, com gaiola", cj.MARINHEIRO, _DO_MARINHEIRO, {"fixacao": cj.NO_PERFIL, "gaiola": cj.COM_GAIOLA},
           palavras="cage ladder vertical pilar viga longarina"),
    Modelo("marinheiro-perfil-aberta", "1010", ESCADAS, "Escada marinheiro no perfil, sem gaiola", cj.MARINHEIRO, _DO_MARINHEIRO, {"fixacao": cj.NO_PERFIL, "gaiola": cj.SEM_GAIOLA},
           palavras="ladder vertical pilar viga longarina"),
    Modelo("helicoidal", "1011", ESCADAS, "Escada helicoidal anti-horária", cj.HELICOIDAL, _DA_HELICOIDAL, {"sentido": cj.ANTI_HORARIO}, palavras="spiral stair caracol"),
    Modelo("helicoidal-horaria", "1012", ESCADAS, "Escada helicoidal horária", cj.HELICOIDAL, _DA_HELICOIDAL, {"sentido": cj.HORARIO}, palavras="spiral stair caracol"),
    Modelo("escada-central", "1013", ESCADAS, "Escada de longarina central com degraus de chapa", cj.ESCADA_CENTRAL, _DA_ESCADA, {"degrau": cj.DE_CHAPA},
           palavras="center stringer stair mono viga lance"),
    Modelo("escada-central-madeira", "1014", ESCADAS, "Escada de longarina central com degraus de madeira", cj.ESCADA_CENTRAL, _DA_ESCADA, {"degrau": cj.DE_MADEIRA},
           palavras="center stringer stair mono viga lance wood prancha"),
    Modelo("escada-tres-lances-l", "1015", ESCADAS, "Escada de três lances, em L nos dois patamares", cj.ESCADA_LU, _COM_GIRO, {"lances": cj.TRES_LANCES, "forma": cj.EM_L, "forma2": cj.EM_L},
           palavras="three flight stair landing vira"),
    Modelo("escada-tres-lances-u", "1016", ESCADAS, "Escada de três lances, em U nos dois patamares", cj.ESCADA_LU, _COM_GIRO, {"lances": cj.TRES_LANCES, "forma": cj.EM_U, "forma2": cj.EM_U, "giro2": cj.VIRA_A_DIREITA},
           palavras="three flight stair landing volta"),
    Modelo("guarda-corpo", "1017", ESCADAS, "Guarda-corpo com travessas", cj.GUARDA_CORPO, _DO_GUARDA_CORPO, {"fechar": cj.TRAVESSAS_}, _E_SEGUE,
           palavras="handrail railing corrimão piso viga longarina"),
    Modelo("guarda-corpo-balaustres", "1018", ESCADAS, "Guarda-corpo com balaústres", cj.GUARDA_CORPO, _DO_GUARDA_CORPO, {"fechar": cj.BALAUSTRES}, _E_SEGUE,
           palavras="handrail railing baluster corrimão piso viga longarina"),
)
POR_ID = {m.id: m for m in MODELOS}


def da_figura(modelo: Modelo) -> dict:
    """Os valores que distinguem o modelo dos outros da mesma macro: voltam sempre aos da figura. Os demais ficam como se usaram por último. O padrão do
    usuário traz todos os dele."""
    if modelo.do_usuario:
        return dict(modelo.valores)
    chaves = {c for m in MODELOS if m.tipo == modelo.tipo for c in m.valores}
    return {c: v for c, v in modelo.parametros().items() if c in chaves}


def _limpo(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if not unicodedata.combining(c))


def procurar(texto: str, modelos=MODELOS) -> list[Modelo]:
    """Os que têm todas as palavras no código, no nome, na categoria, na macro ou nos nomes em inglês. Primeiro o do código, depois os que as têm no nome."""
    inteiro, palavras = _limpo(texto).strip(), _limpo(texto).split()

    def vez(m: Modelo) -> int:
        codigo = _limpo(m.codigo)
        return 0 if codigo == inteiro else 1 if codigo.startswith(inteiro) else 2 if all(p in _limpo(m.nome) for p in palavras) else 3
    return sorted((m for m in modelos if all(p in _limpo(f"{m.titulo} {m.categoria} {m.tipo} {m.palavras}") for p in palavras)), key=vez)


def mais_parecido(tipo: str, parametros: dict, em_pe: bool | None = None) -> Modelo:
    """O modelo de que uma ligação já pronta mais se aproxima. `em_pe`: se um pilar está entre as peças dela."""
    da_macro = [m for m in MODELOS if m.tipo == tipo]
    no_apoio = [m for m in da_macro if em_pe is None or m.passos[0].aceita == (PILAR if em_pe else VIGA)]
    return max(no_apoio or da_macro, key=lambda m: sum(parametros.get(c) == v for c, v in da_figura(m).items()))


def recusa(edificio, passo: Passo, ident: str) -> str:
    """Por que a peça clicada não serve ao passo; vazio quando serve."""
    if passo.aceita == PECA:
        return ""
    tipo, o = ps.pecas(edificio)[ident]
    em_pe = _postura(tipo, o) == "P"
    if em_pe == (passo.aceita == PILAR):
        return ""
    return f"{o.nome} é {'um pilar' if em_pe else 'uma viga' if tipo == ps.VIGA else 'uma barra deitada ou inclinada'}"


def ordem(modelo: Modelo) -> str:
    """Os cliques todos, na ordem: «1. Clique no pilar. 2. Clique na viga que chega.»."""
    if modelo.por_pontos:
        de_lado, planta = (" ".join(f"{k}. {p.na(v)}." for k, p in enumerate(modelo.passos, 1)) for v in (False, True))
        return f"Numa vista de lado: {de_lado}\nNa planta: {planta} A altura é a do painel."
    partes = [f"{k}. {p.texto}." for k, p in enumerate(modelo.passos, 1)]
    if modelo.mais:
        partes.append(f"{modelo.mais}. Enter cria.")
    return " ".join(partes)
