"""P.6h3b: detalhes típicos e método executivo da cortina de estacas, «exatamente como no modelo» do escritório (pedido do
Eng. Rodrigo de 27/11/2026, com as pranchas 0018-SCO-PB-002/003 de cortina). Sem Qt.

O desenho é o do escritório, na biblioteca de detalhes típicos dele (`detalhes_tipicos.biblioteca_do_escritorio`), como
detalhe típico paramétrico (`desenho.tipico_parametrico`; cadastrado pelo `tools/tipico_de_dxf.py`): a ligação das vigas
com a contenção, o corte AA na etapa final de escavação, o corte genérico das estacas, o método executivo com a tabela
dos trechos, a sequência de escavação e o arrasamento. Aqui só os valores do projeto:

- TIPOLOGIA: «ESPAÇADAS» ou «JUSTAPOSTAS» (o título do método executivo e o item 2);
- ESTACAS: «E1 ATÉ En», n = as estacas de todos os trechos;
- ESCAVACAO e FICHA: as do trecho de maior escavação («solução para o trecho» do corte genérico);
- NIVEL_TOPO e COTA_PONTA: o topo da viga de coroamento e o pé mais fundo, em cota absoluta; NIVEL_TOPO_NOME, o nome
  do pavimento da cortina («NÍVEL TÉRREO» no modelo); NIVEL_TERRENO, o nível do terreno na obra («VAR» no modelo) =
  o topo (o solo contido chega ao topo da viga, como no corte típico);
- o item 5 (preenchimento do vão entre as estacas, com os croquis) só na espaçada (pedido do Eng. Rodrigo, 27/11/2026:
  «isso varia se é estaca espaçada, justaposta ou secante»): região condicional do modelo;
- NIVEL_1/NIVEL_2 (e os nomes): o do meio (subsolo 1 no modelo) é o pavimento intermediário acima do fundo, em
  branco sem pavimento; o de baixo, o fundo da escavação (pedido do Eng. Rodrigo, 27/11/2026); COTA_VIGAS_k: o nível menos a maior altura das vigas dele (a cota
  de escavação para executar a linha de vigas; no modelo, −3,06 − 0,80 = −3,86);
- TRAVAMENTO: «BALANÇO» (o escopo de hoje) ou «SUBSOLOS» (cortina travada pelas lajes, fatia futura). Na balanço saem
  os itens da sequência de escavação que falam do travamento pelos subsolos (6, 6.1, 8, 11 e 12, com os croquis) e o detalhe da ligação das vigas com
  a contenção, regiões condicionais do modelo (D-601 (a), Eng. Rodrigo, 27/11/2026: «sim, pode tirar»; a ligação, «sim»); N_FUNDACOES e N_CRITERIO renumeram os
  itens que ficam (execução das fundações e critério de projeto) em seguida aos de cima;
- tabela «trechos»: por trecho, a viga de coroamento (escavação = topo − h, execução = topo) e, por pavimento
  intermediário, a linha de vigas dele (escavação = nível − h das vigas, execução = nível).
"""
from __future__ import annotations

from estructo.aplicacoes import cortina_desenho as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import tipico_parametrico as tp

NOME_MODELO = "Cortina de estacas - detalhes típicos e método executivo"
CATEGORIA = "Contenções"
TIPOLOGIA = {"Justaposta": "JUSTAPOSTAS", "Espaçada": "ESPAÇADAS", "Secante": "SECANTES"}
FOLGA = 0.01                    # m, pavimento «entre» o topo e o pé
BALANCO, SUBSOLOS = "BALANÇO", "SUBSOLOS"


def _numeros(tipologia: str, travamento: str) -> tuple[str, str]:
    """(nº do item da execução das fundações, nº do item do critério de projeto). Travada pelos subsolos, os do modelo
    (10 e 13); em balanço, logo depois do último item que fica: o 5 (preenchimento do vão, só na espaçada) ou o 4."""
    if travamento == SUBSOLOS:
        return "10", "13"
    ultimo = 5 if tipologia == "ESPAÇADAS" else 4
    return str(ultimo + 1), str(ultimo + 2)


def _m(v: float) -> str:
    return f"{cd._cota_abs(v)}m"


def _niveis(edificio, topo: float, pe: float) -> list[tuple[str, float, float]]:
    """(nome, nível, cota de escavação da linha de vigas) dos pavimentos entre o topo e o pé, de cima para baixo."""
    saida = []
    for pav in sorted(edificio.pavimentos, key=lambda p: -p.cota):
        if pe + FOLGA < pav.cota < topo - FOLGA:
            h = max((float(getattr(v, "h", 0.0) or 0.0) for v in getattr(pav, "vigas", None) or []), default=0.0)
            saida.append((f"NÍVEL {pav.nome.upper()}", float(pav.cota), float(pav.cota) - h))
    return saida


def _nome_do_topo(edificio, cota_planta: float) -> str:
    """«NÍVEL <pavimento>» do pavimento da cortina (no modelo, «NÍVEL TÉRREO»)."""
    pav = min(edificio.pavimentos, key=lambda p: abs(p.cota - cota_planta), default=None)
    return f"NÍVEL {pav.nome.upper()}" if pav is not None else "NÍVEL DO TOPO"


def valores(edificio, cortina, resultado, cota_planta: float) -> tuple[dict, dict]:
    """(campos, tabelas) do modelo para a cortina dimensionada."""
    segs = resultado.projeto_app["segments"]
    n = len(resultado.trechos)
    dados = [cd.dados_do_trecho(cortina, t, s, cota_planta) for t, s in zip(resultado.trechos, segs)]
    topo = max(d["topo"] for d in dados)
    pe = min(d["pe"] for d in dados)
    rege = max(dados, key=lambda d: d["H"])
    niveis = _niveis(edificio, topo, pe)
    # Pedido do Eng. Rodrigo (27/11/2026): o nível de BAIXO dos cortes (o 2º, «subsolo 02» no modelo) é o fundo da
    # escavação; o do meio, o pavimento intermediário acima dele (em branco sem pavimento, cortina em balanço; D-601)
    fundo = rege["fundo"]
    acima = [nv for nv in niveis if nv[1] > fundo + FOLGA]
    no_fundo = [nv for nv in niveis if abs(nv[1] - fundo) <= FOLGA]
    n2 = no_fundo[0] if no_fundo else ("FUNDO DA\nESCAVAÇÃO", fundo, fundo)   # em duas linhas (Eng. Rodrigo, 27/11)
    n1 = acima[-1] if acima else ("", None, None)
    total = sum(d["n_estacas"] for d in dados)
    tipologia = TIPOLOGIA.get(cortina.tipologia, cortina.tipologia.upper())
    travamento = BALANCO                          # P.6h: só a cortina em balanço (a travada é fatia futura)
    n_fund, n_crit = _numeros(tipologia, travamento)
    campos = {
        "TIPOLOGIA": tipologia, "TRAVAMENTO": travamento, "N_FUNDACOES": n_fund, "N_CRITERIO": n_crit,
        "ESTACAS": f"E1 ATÉ E{total}",
        "ESCAVACAO": f"{rege['H']:.2f}m".replace(".", ","),
        "FICHA": f"{rege['ficha']:.2f} m".replace(".", ","),
        "NIVEL_TOPO": _m(topo), "COTA_PONTA": _m(pe), "NIVEL_TERRENO": _m(topo),
        "NIVEL_TOPO_NOME": _nome_do_topo(edificio, cota_planta),
        "NIVEL_1_NOME": n1[0], "NIVEL_1": _m(n1[1]) if n1[1] is not None else "",
        "COTA_VIGAS_1": _m(n1[2]) if n1[2] is not None else "",
        "NIVEL_2_NOME": n2[0], "NIVEL_2": _m(n2[1]) if n2[1] is not None else "",
        "COTA_VIGAS_2": _m(n2[2]) if n2[2] is not None else "",
    }
    linhas, inicio = [], 1
    for k, d in enumerate(dados):
        faixa = f"E{inicio} À E{inicio + d['n_estacas'] - 1}"
        inicio += d["n_estacas"]
        nome = cd.nome_trecho(cortina, k, n)
        linhas.append([nome, faixa, cd._cota_abs(d["arrasamento"]), f"{cd._cota_abs(d['topo'])} m"])
        for _nome, nivel, escav in niveis:
            if d["pe"] < nivel < d["topo"]:
                linhas.append([nome, faixa, cd._cota_abs(escav), f"{cd._cota_abs(nivel)} m"])
    return campos, {"trechos": linhas}


def documento(edificio, cortina, resultado, cota_planta: float, biblioteca=None):
    """O documento dos detalhes típicos da cortina, ou None quando o modelo não está na biblioteca do escritório."""
    modelo = dt.procurar(biblioteca if biblioteca is not None else dt.biblioteca_do_escritorio(), NOME_MODELO,
                         CATEGORIA)
    if modelo is None:
        return None
    campos, tabelas = valores(edificio, cortina, resultado, cota_planta)
    doc = tp.preencher(modelo, campos, tabelas, nome=f"{cortina.nome} DETALHES TÍPICOS")
    doc.aplicacao = {"tipo": "cortina", "parte": "tipicos", "modelo": modelo.id, "campos": campos,
                     "tabelas": tabelas, "objetos": [o.id for o in doc.objetos]}
    return doc


AVISO_SEM_MODELO = (f"os detalhes típicos e o método executivo não foram gerados: o modelo «{NOME_MODELO}» não está "
                    f"na biblioteca de detalhes típicos do escritório (categoria {CATEGORIA})")

__all__ = ["documento", "valores", "NOME_MODELO", "CATEGORIA", "AVISO_SEM_MODELO"]
