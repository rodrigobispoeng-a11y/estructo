"""Estilos de plotagem (pedidos do Eng. Rodrigo de 21/11/2026 23h40–23h41). Sem Qt.

No modo de plotagem (Ctrl+P) a planta sai num estilo com nome: planta de fôrmas, locação de pilares, locação de
estacas, corte, ou um estilo salvo pelo usuário. O estilo muda só o estado «fôrmas» do esquema de plotagem
(`esquema_plotagem`), parte a parte: se a parte aparece, o estilo da linha e a hachura de preenchimento (padrão e
cor, 0 = sem hachura; pedido de 22/11/2026 00h28). O estilo de cada planta vem da categoria
do pavimento (`Pavimento.tipo`) pela tabela do edifício; a planta pode trocar de estilo na hora.

Formato (no edifício, `Edificio.estilos_plotagem`, só o que difere do padrão do programa):
    {"estilos": {nome: {"Objeto.parte": {"visivel": bool, "estilo_linha": str, "hachura_padrao": str,
                                         "hachura_nivel": int}}},
     "por_categoria": {categoria do pavimento: nome do estilo}}

Hipóteses (D-455): o que cada estilo padrão mostra além do que o Eng. Rodrigo descreveu (locação de estacas: blocos e
sapatas pontilhados, sem a seção nem a dimensão do pilar); todas as categorias começam na planta de fôrmas.
"""
from __future__ import annotations

import copy

from estructo.desenho import esquema_plotagem as ep

FORMAS = "Planta de fôrmas"
CAMPOS = ("visivel", "estilo_linha", "hachura_padrao", "hachura_nivel")   # 22/11/2026 00h28: e a hachura

# estilos do programa (não se apagam nem se alteram; o usuário salva uma cópia com outro nome)
PADROES: dict[str, dict[str, dict]] = {
    FORMAS: {},
    # D-455: locação de pilares: os pilares e os eixos; lajes, vigas e cubetas sem textos, e sem cubetas
    "Locação de pilares": {
        "Laje.titulo": {"visivel": False}, "Laje.dimensao": {"visivel": False},
        "Laje.direcao": {"visivel": False}, "Laje.paineis": {"visivel": False}, "Viga.titulo": {"visivel": False}, "Viga.dimensao": {"visivel": False},
        "Cubeta.contorno": {"visivel": False}, "Cubeta.interno": {"visivel": False},
        "Cubeta.enchimento": {"visivel": False}, "Cubeta.enchimento_trelicada": {"visivel": False},
    },
    # 23h40: «não quero ver os blocos em linha cheia (quero linha pontilhada) e não quero ver a seção do pilar, nem a
    # dimensão deles»
    "Locação de estacas": {
        "Bloco.contorno": {"estilo_linha": "Pontilhada"}, "Bloco.preenchimento": {"visivel": False},
        "Pilar.contorno": {"visivel": False}, "Pilar.preenchimento": {"visivel": False},
        "Pilar.hachura_continua": {"visivel": False}, "Pilar.morre": {"visivel": False},
        "Pilar.dimensao": {"visivel": False},
    },
    # 10/12/2026 (Eng. Rodrigo, OBRA-7 002): a folha da planta de locação das estacas: as estacas em linha cheia, sem
    # as vigas e os títulos das lajes. Pedidos das 17h21–17h22 UTC (D-1603): «elimine os pilares na planta de locação
    # de estacas»; «mantenha o contorno do bloco em linha tracejada; mantenha a identificação do bloco, altura e cotas
    # de arrasamento» (título e o rótulo HF/CA do bloco, sem a hachura). O estilo «Locação de estacas» de 21/11/2026
    # continua como estava para a tela
    "Locação das estacas na folha": {
        "Pilar.contorno": {"visivel": False}, "Pilar.preenchimento": {"visivel": False},
        "Pilar.hachura_continua": {"visivel": False}, "Pilar.morre": {"visivel": False},
        "Pilar.centro": {"visivel": False}, "Pilar.titulo": {"visivel": False}, "Pilar.dimensao": {"visivel": False},
        "Bloco.contorno": {"estilo_linha": "Tracejada"}, "Bloco.preenchimento": {"visivel": False},
        "Bloco.estacas": {"estilo_linha": "Contínua"},
        "Viga.face": {"visivel": False}, "Viga.oculta": {"visivel": False}, "Viga.preenchimento": {"visivel": False},
        "Viga.eixo": {"visivel": False}, "Viga.no": {"visivel": False}, "Viga.apoio": {"visivel": False},
        "Viga.titulo": {"visivel": False}, "Viga.dimensao": {"visivel": False},
        "Viga.desnivel_negativo": {"visivel": False}, "Viga.desnivel_positivo": {"visivel": False},
        "Laje.titulo": {"visivel": False}, "Laje.dimensao": {"visivel": False}, "Laje.direcao": {"visivel": False}, "Laje.paineis": {"visivel": False},
        "Cubeta.contorno": {"visivel": False}, "Cubeta.interno": {"visivel": False},
        "Cubeta.enchimento": {"visivel": False}, "Cubeta.enchimento_trelicada": {"visivel": False},
    },
    # D-455: corte: a planta como nas fôrmas, sem cotas e sem eixos (o corte rebatido é o assunto)
    "Corte": {
        "Cota.linha": {"visivel": False}, "Cota.simbolo": {"visivel": False}, "Cota.texto": {"visivel": False},
        "Eixo.linha": {"visivel": False}, "Eixo.bolha": {"visivel": False}, "Eixo.texto": {"visivel": False},
    },
}


class EstilosInvalidos(ValueError):
    def __init__(self, erros):
        self.erros = list(erros)
        super().__init__("; ".join(self.erros))


def chave(objeto: str, parte: str) -> str:
    return f"{objeto}.{parte}"


def _validar_estilo(nome: str, estilo, erros: list) -> None:
    if not isinstance(estilo, dict):
        erros.append(f"estilo {nome!r}: esperado objeto")
        return
    for k, valores in estilo.items():
        objeto, _, parte = str(k).partition(".")
        if parte not in ep.PARTES.get(objeto, {}):
            erros.append(f"estilo {nome!r}: parte desconhecida {k!r}")
            continue
        if not isinstance(valores, dict) or set(valores) - set(CAMPOS):
            erros.append(f"estilo {nome!r}, {k}: campos aceitos {CAMPOS}")
            continue
        if "visivel" in valores and not isinstance(valores["visivel"], bool):
            erros.append(f"estilo {nome!r}, {k}: visivel deve ser verdadeiro ou falso")
        if "estilo_linha" in valores and valores["estilo_linha"] not in ep.TIPOS_LINHA:
            erros.append(f"estilo {nome!r}, {k}: estilo de linha desconhecido {valores['estilo_linha']!r}")
        if "hachura_padrao" in valores and valores["hachura_padrao"] not in ep.PADROES_HACHURA:
            erros.append(f"estilo {nome!r}, {k}: hachura desconhecida {valores['hachura_padrao']!r}")
        n = valores.get("hachura_nivel", 0)
        if "hachura_nivel" in valores and not (isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 255):
            erros.append(f"estilo {nome!r}, {k}: cor da hachura de 0 (sem) a 255 ({n!r})")


def validar(dados) -> list[str]:
    if dados in (None, {}):
        return []
    if not isinstance(dados, dict) or set(dados) - {"estilos", "por_categoria"}:
        return ["estilos de plotagem: esperado {estilos, por_categoria}"]
    erros: list[str] = []
    estilos = dados.get("estilos", {})
    if not isinstance(estilos, dict):
        return ["estilos de plotagem: «estilos» deve ser objeto"]
    for nome, estilo in estilos.items():
        if not isinstance(nome, str) or not nome.strip():
            erros.append("estilo sem nome")
        elif nome in PADROES:
            erros.append(f"estilo {nome!r}: nome de um estilo do programa")
        _validar_estilo(nome, estilo, erros)
    por = dados.get("por_categoria", {})
    if not isinstance(por, dict):
        return erros + ["estilos de plotagem: «por_categoria» deve ser objeto"]
    nomes = set(PADROES) | set(estilos)
    for categoria, nome in por.items():
        if nome not in nomes:
            erros.append(f"categoria {categoria!r}: estilo inexistente {nome!r}")
    return erros


def todos(dados) -> dict[str, dict[str, dict]]:
    """Os estilos do programa e os do usuário (do edifício), nessa ordem."""
    saida = copy.deepcopy(PADROES)
    if isinstance(dados, dict) and isinstance(dados.get("estilos"), dict):
        saida.update(copy.deepcopy(dados["estilos"]))
    return saida


def _do_usuario(dados) -> dict:
    return dados["estilos"] if isinstance(dados, dict) and isinstance(dados.get("estilos"), dict) else {}


def existe(dados, nome) -> bool:
    """`nome in todos(dados)`, sem copiar os estilos (E3, 11/12/2026)."""
    return nome in _do_usuario(dados) or nome in PADROES


def estilo(dados, nome) -> dict:
    """`todos(dados).get(nome, {})` só para LER (sem copiar: a planta pedia os estilos a cada parte desenhada, 29 mil
    cópias numa planta de fôrmas da OBRA-7). Quem for alterar o estilo usa `todos`. O do usuário vence o do programa
    de mesmo nome, como no `update` de `todos`."""
    usuario = _do_usuario(dados)
    if nome in usuario:
        return usuario[nome]
    return PADROES.get(nome, {})


def da_categoria(dados, categoria: str) -> str:
    """Nome do estilo da categoria do pavimento (a planta de fôrmas se a tabela não disser outro)."""
    por = dados.get("por_categoria", {}) if isinstance(dados, dict) else {}
    nome = por.get(categoria, FORMAS) if isinstance(por, dict) else FORMAS
    return nome if existe(dados, nome) else FORMAS


def aplicar(propriedades: ep.Propriedades, estilo: dict, objeto: str, parte: str) -> ep.Propriedades:
    """As propriedades da parte no estado fôrmas com o que o estilo muda nela."""
    mudancas = estilo.get(chave(objeto, parte)) if estilo else None
    if not mudancas:
        return propriedades
    return ep.Propriedades(**{**propriedades.__dict__, **{k: v for k, v in mudancas.items() if k in CAMPOS}})


def com_estilo_salvo(dados, nome: str, estilo: dict) -> dict:
    """Os dados do edifício com o estilo do usuário `nome` gravado (novo ou substituído)."""
    if nome in PADROES:
        raise EstilosInvalidos([f"{nome!r} é um estilo do programa: salve com outro nome"])
    novo = copy.deepcopy(dados) if isinstance(dados, dict) else {}
    novo.setdefault("estilos", {})[nome] = copy.deepcopy(estilo)
    erros = validar(novo)
    if erros:
        raise EstilosInvalidos(erros)
    return novo


def sem_estilo(dados, nome: str) -> dict:
    """Os dados sem o estilo do usuário `nome`; as categorias que o usavam voltam à planta de fôrmas."""
    novo = copy.deepcopy(dados) if isinstance(dados, dict) else {}
    novo.get("estilos", {}).pop(nome, None)
    por = novo.get("por_categoria", {})
    for categoria in [c for c, n in por.items() if n == nome]:
        del por[categoria]
    return novo


def com_categoria(dados, categoria: str, nome: str) -> dict:
    novo = copy.deepcopy(dados) if isinstance(dados, dict) else {}
    por = novo.setdefault("por_categoria", {})
    if nome == FORMAS:
        por.pop(categoria, None)
    else:
        por[categoria] = nome
    erros = validar(novo)
    if erros:
        raise EstilosInvalidos(erros)
    return novo
