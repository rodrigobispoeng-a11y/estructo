"""A biblioteca de ligações por categoria, como o cofre de ligações do Advance Steel (MET.38, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

Cada modelo é uma macro de `modelo.ligacoes_modelo` com os valores que a figura mostra e os cliques na ordem em que se pedem. O perfil do passo se confere na
hora: a peça errada não entra, e a linha de comando diz por quê. Os três que ainda não têm macro no 3D abrem a calculadora.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from estructo.aplicacoes.ligar_pecas import _postura
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

PILAR, VIGA, PECA = "pilar", "viga", "perfil"                    # o que o passo aceita
ENGASTADAS, PORTICO, CHAPAS, CANTONEIRAS, APOIOS = "Viga engastada no pilar", "Joelhos e cumeeiras", "Chapas na ponta da viga", "Cantoneiras", "Assentos e apoios"
EMENDAS, BASES, NOS, REFORCOS = "Emendas", "Placas de base", "Contraventamentos e treliças", "Enrijecedores"
CATEGORIAS = {                                                    # na ordem da tela → o ícone
    BASES: "ligacao_base", ENGASTADAS: "ligacao_soldada", PORTICO: "ligacao_joelho", CHAPAS: "ligacao_simples", CANTONEIRAS: "ligacao_cantoneiras",
    APOIOS: "ligacao_assento", EMENDAS: "ligacao_talas", NOS: "ligacao_no", REFORCOS: "ligacao_enrijecedores"}


@dataclass(frozen=True)
class Passo:
    texto: str                                                    # «Clique no pilar»
    aceita: str = PECA


@dataclass(frozen=True)
class Modelo:
    id: str
    categoria: str
    nome: str
    tipo: str                                                     # a macro; vazio nos que só a calculadora tem
    passos: tuple[Passo, ...]
    valores: dict = field(default_factory=dict)
    mais: str = ""                                                # o que ainda se pode clicar depois dos passos; vazio: o último clique já cria
    calculadora: str = ""                                         # o tipo dela em `aco.ligacao_tipos.TIPOS`
    palavras: str = ""

    def parametros(self) -> dict:
        return {**lm.padroes(self.tipo), **self.valores}


_P, _V = Passo("Clique no pilar", PILAR), Passo("Clique na viga que chega", VIGA)
_NO_PILAR, _NA_VIGA = (_P, _V), (Passo("Clique na viga de apoio", VIGA), _V)
_NO_JOELHO, _NA_CUMEEIRA = (_P, Passo("Clique na viga inclinada", VIGA)), (Passo("Clique numa das vigas", VIGA), Passo("Clique na outra viga", VIGA))
_DA_EMENDA = (Passo("Clique na peça a emendar"),)
_OU_A_OUTRA = "Clique na peça alinhada com ela, se forem duas"
_DO_NO, _OUTRAS = (Passo("Clique no pilar, na viga ou no banzo que recebe a chapa"), Passo("Clique na barra que chega")), "Clique nas outras barras do nó"
_NA_PECA = (Passo("Clique no perfil, no ponto em que ele vai"),)


MODELOS = (
    Modelo("base-gancho", BASES, "Placa de base com chumbadores em gancho", lm.BASE, (_P,), {"chumbador": ps.GANCHO}),
    Modelo("base-reto", BASES, "Placa de base com chumbadores retos e porca", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA}),
    Modelo("base-quimico", BASES, "Placa de base com chumbador químico", lm.BASE, (_P,), {"chumbador": ps.QUIMICO}, palavras="adesivo resina"),
    Modelo("base-parabolt", BASES, "Placa de base com parabolt", lm.BASE, (_P,), {"chumbador": ps.PARABOLT}, palavras="expansão mecânico"),
    Modelo("base-seis", BASES, "Placa de base com seis chumbadores", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "no_comprimento": 3}),
    Modelo("base-graute", BASES, "Placa de base com furos de graute", lm.BASE, (_P,), {"chumbador": ps.COM_PLACA, "furos_graute": "2"}),

    Modelo("topo-pilar", ENGASTADAS, "Chapa de topo com enrijecedores", lm.TOPO, _NO_PILAR, palavras="end plate rígida"),
    Modelo("topo-pilar-estendida", ENGASTADAS, "Chapa de topo estendida em cima e embaixo", lm.TOPO, _NO_PILAR, {"sobra_cima": 90.0, "sobra_baixo": 90.0},
           palavras="end plate rígida"),
    Modelo("topo-pilar-cima", ENGASTADAS, "Chapa de topo estendida em cima", lm.TOPO, _NO_PILAR, {"sobra_cima": 90.0}, palavras="end plate rígida"),
    Modelo("topo-pilar-simples", ENGASTADAS, "Chapa de topo sem enrijecedores", lm.TOPO, _NO_PILAR, {"enrijecer": False}, palavras="end plate"),
    Modelo("soldada", ENGASTADAS, "Viga soldada no pilar", lm.VIGA_SOLDADA, _NO_PILAR, palavras="rígida solda de obra"),
    Modelo("chapas-de-mesa", ENGASTADAS, "Chapas nas mesas da viga", "", (), calculadora="chapas_de_mesa", palavras="moment flange plate rígida"),

    Modelo("joelho", PORTICO, "Joelho com a chapa em pé", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE}),
    Modelo("joelho-misula", PORTICO, "Joelho com mísula", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "misula": lm.MISULA_EMBAIXO}, palavras="haunch"),
    Modelo("joelho-deitada", PORTICO, "Joelho com a chapa no topo do pilar", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.DEITADA}),
    Modelo("joelho-diagonal", PORTICO, "Joelho com a chapa na diagonal", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.NO_CANTO}),
    Modelo("joelho-soldado", PORTICO, "Joelho soldado", lm.JOELHO, _NO_JOELHO, {"posicao_chapa": lm.EM_PE, "uniao": lm.SOLDADA}),
    Modelo("cumeeira", PORTICO, "Cumeeira", lm.CUMEEIRA, _NA_CUMEEIRA, palavras="apex"),
    Modelo("cumeeira-misula", PORTICO, "Cumeeira com mísula", lm.CUMEEIRA, _NA_CUMEEIRA, {"misula": lm.MISULA_EMBAIXO}, palavras="apex haunch"),
    Modelo("cumeeira-soldada", PORTICO, "Cumeeira soldada", lm.CUMEEIRA, _NA_CUMEEIRA, {"uniao": lm.SOLDADA}, palavras="apex"),

    Modelo("simples-pilar", CHAPAS, "Chapa simples no pilar", lm.SIMPLES, _NO_PILAR, palavras="shear plate aleta"),
    Modelo("simples-pilar-dupla", CHAPAS, "Chapa dos dois lados da alma", lm.SIMPLES, _NO_PILAR, {"lado": lm.DOIS_LADOS}, palavras="shear plate dupla"),
    Modelo("simples-pilar-colunas", CHAPAS, "Chapa simples com duas colunas de parafusos", lm.SIMPLES, _NO_PILAR, {"colunas": 2}, palavras="shear plate"),
    Modelo("simples-viga", CHAPAS, "Chapa simples em outra viga", lm.SIMPLES, _NA_VIGA, palavras="shear plate viga em viga recorte"),
    Modelo("topo-viga", CHAPAS, "Chapa de topo em outra viga", lm.TOPO, _NA_VIGA, palavras="end plate viga em viga recorte"),

    Modelo("cantoneiras-pilar", CANTONEIRAS, "Duas cantoneiras parafusadas", lm.CANTONEIRAS, _NO_PILAR, palavras="clip angle"),
    Modelo("cantoneira-uma", CANTONEIRAS, "Uma cantoneira parafusada", lm.CANTONEIRAS, _NO_PILAR, {"lado": lm.UM_LADO}, palavras="clip angle"),
    Modelo("cantoneiras-soldadas-viga", CANTONEIRAS, "Cantoneiras soldadas na viga", lm.CANTONEIRAS, _NO_PILAR, {"na_viga": lm.SOLDADA}, palavras="clip angle"),
    Modelo("cantoneiras-soldadas-apoio", CANTONEIRAS, "Cantoneiras soldadas no pilar", lm.CANTONEIRAS, _NO_PILAR, {"no_apoio": lm.SOLDADA}, palavras="clip angle"),
    Modelo("cantoneiras-viga", CANTONEIRAS, "Cantoneiras em outra viga", lm.CANTONEIRAS, _NA_VIGA, palavras="clip angle viga em viga recorte"),

    Modelo("assento-cantoneira", APOIOS, "Assento de cantoneira parafusada", lm.ASSENTO, _NO_PILAR, palavras="seated"),
    Modelo("assento-cantoneira-soldada", APOIOS, "Assento de cantoneira soldada", lm.ASSENTO, _NO_PILAR, {"prender": lm.SOLDADA}, palavras="seated"),
    Modelo("assento-console", APOIOS, "Console de chapas com nervura", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE}, palavras="seated consolo"),
    Modelo("assento-console-duas", APOIOS, "Console com duas nervuras", lm.ASSENTO, _NO_PILAR, {"como": lm.NO_CONSOLE, "nervuras": "2"}, palavras="seated consolo"),
    Modelo("assento-chapa", APOIOS, "Assento de chapa grossa", lm.ASSENTO, _NO_PILAR, {"como": lm.NA_CHAPA}, palavras="seated"),
    Modelo("sobre-pilar", APOIOS, "Viga por cima do pilar", lm.SOBRE, (_P, Passo("Clique na viga que passa por cima", VIGA)), palavras="cap plate tampa"),
    Modelo("sobre-viga", APOIOS, "Viga por cima de outra viga", lm.SOBRE, (Passo("Clique na viga de baixo", VIGA), Passo("Clique na viga que passa por cima", VIGA))),

    Modelo("talas", EMENDAS, "Talas nas mesas e na alma", lm.TALAS, _DA_EMENDA, mais=_OU_A_OUTRA, palavras="splice"),
    Modelo("talas-internas", EMENDAS, "Talas por fora e por dentro das mesas", lm.TALAS, _DA_EMENDA, {"internas": True}, _OU_A_OUTRA, palavras="splice"),
    Modelo("talas-alma", EMENDAS, "Talas só na alma", lm.TALAS, _DA_EMENDA, {"talas": lm.SO_ALMA}, _OU_A_OUTRA, palavras="splice"),
    Modelo("talas-mesas", EMENDAS, "Talas só nas mesas", lm.TALAS, _DA_EMENDA, {"talas": lm.SO_MESAS}, _OU_A_OUTRA, palavras="splice"),
    Modelo("emenda-topo", EMENDAS, "Duas chapas de topo", lm.EMENDA_TOPO, _DA_EMENDA, mais=_OU_A_OUTRA, palavras="splice end plate flange"),
    Modelo("emenda-topo-estendida", EMENDAS, "Duas chapas de topo estendidas", lm.EMENDA_TOPO, _DA_EMENDA, {"sobra_cima": 90.0, "sobra_baixo": 90.0}, _OU_A_OUTRA,
           palavras="splice end plate flange"),

    Modelo("no-parafusado", NOS, "Chapa de nó parafusada", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA}, _OUTRAS, palavras="gusset"),
    Modelo("no-soldado", NOS, "Chapa de nó soldada", lm.NO, _DO_NO, {"prender": lm.SOLDADA}, _OUTRAS, palavras="gusset"),
    Modelo("no-retangular", NOS, "Chapa de nó retangular", lm.NO, _DO_NO, {"prender": lm.PARAFUSADA, "forma": lm.RETANGULAR}, _OUTRAS, palavras="gusset"),
    Modelo("cruzamento", NOS, "Cruzamento em X", "", (), calculadora="cruzamento", palavras="gusset"),
    Modelo("contorno", NOS, "Chapa em volta do pilar, na horizontal", "", (), calculadora="contorno", palavras="gusset"),

    Modelo("enrijecedores", REFORCOS, "Enrijecedores dos dois lados da alma", lm.ENRIJECEDORES, _NA_PECA, palavras="stiffener nervura"),
    Modelo("enrijecedor-um", REFORCOS, "Enrijecedor de um lado da alma", lm.ENRIJECEDORES, _NA_PECA, {"lado": lm.UM_LADO}, palavras="stiffener nervura"),
    Modelo("enrijecedores-tres", REFORCOS, "Três pares de enrijecedores, a cada 300 mm", lm.ENRIJECEDORES, _NA_PECA, {"quantidade": 3, "passo": 300.0}, palavras="stiffener repetidos"),
)
POR_ID = {m.id: m for m in MODELOS}


def da_figura(modelo: Modelo) -> dict:
    """Os valores que distinguem o modelo dos outros da mesma macro: voltam sempre aos da figura. Os demais ficam como se usaram por último."""
    chaves = {c for m in MODELOS if m.tipo == modelo.tipo for c in m.valores}
    return {c: v for c, v in modelo.parametros().items() if c in chaves}


def _limpo(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if not unicodedata.combining(c))


def procurar(texto: str) -> list[Modelo]:
    """Os que têm todas as palavras no nome, na categoria, na macro ou nos nomes em inglês; primeiro os que as têm no nome."""
    palavras = _limpo(texto).split()
    achados = [m for m in MODELOS if all(p in _limpo(f"{m.nome} {m.categoria} {m.tipo} {m.palavras}") for p in palavras)]
    return sorted(achados, key=lambda m: not all(p in _limpo(m.nome) for p in palavras))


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
    partes = [f"{k}. {p.texto}." for k, p in enumerate(modelo.passos, 1)]
    if modelo.mais:
        partes.append(f"{modelo.mais}. Enter cria.")
    return " ".join(partes)
