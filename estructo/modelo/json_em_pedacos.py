"""Item 8 do 3º ranking de desempenho (13/12/2026): `json.dumps` em pedaços, para as linhas de fundo. Sem Qt.

O codificador do `json` em C (desde o Python 3.13 também com recuo) escreve o texto inteiro numa chamada só e segura
o interpretador (GIL) o tempo todo: na cópia de recuperação da OBRA-7, o esqueleto do projeto (15 MB de texto) parava
a tela ~0,25 s mesmo com a conta noutra linha, e um documento grande de desenho, outro tanto. Aqui um contêiner grande
é escrito em pedaços de até `NOS_POR_PEDACO` valores (um filho grande desce; filhos pequenos seguidos vão juntos, numa
lista), cada pedaço pelo mesmo codificador em C, colados com os mesmos separadores e o mesmo recuo; entre um pedaço e
outro a linha de fundo cede a vez (`estructo.prioridade.ceder`).

O texto é o mesmo de `json.dumps(valor, ensure_ascii=False, allow_nan=False, indent=..., sort_keys=...,
separators=...)`, byte a byte. Dicionário com chave que não é texto vai inteiro pelo codificador (as regras de
conversão das chaves ficam com ele).
"""
from __future__ import annotations

import json

NOS_POR_PEDACO = 20000     # valores por chamada do codificador em C (~3–4 ms na nuvem)
_CONTEINERES = (dict, list, tuple)


def dumps(valor, indent: int | None = None, sort_keys: bool = False, separators: tuple | None = None,
          ceder=None) -> str:
    """`json.dumps(valor, ensure_ascii=False, allow_nan=False, ...)` escrito em pedaços (ver o módulo). `ceder`: chamado
    entre os pedaços (a linha de fundo dá a vez à tela)."""
    if separators is None:
        separators = (",", ": ") if indent is not None else (", ", ": ")
    opcoes = {"ensure_ascii": False, "allow_nan": False, "indent": indent, "sort_keys": sort_keys,
              "separators": separators}
    partes: list[str] = []
    _escrever(valor, 0, opcoes, partes, ceder)
    return "".join(partes)


def _nos(valor, limite: int) -> int:
    """Quantos valores há em `valor` (contando os de dentro), parando logo depois de passar de `limite`."""
    n = 0
    pilha = [valor]
    while pilha:
        v = pilha.pop()
        n += 1
        if n > limite:
            return n
        if isinstance(v, dict):
            pilha.extend(v.values())
        elif isinstance(v, (list, tuple)):
            pilha.extend(v)
    return n


def _reindentar(texto: str, nivel: int, opcoes: dict) -> str:
    indent = opcoes["indent"]
    if indent and nivel and "\n" in texto:
        return texto.replace("\n", "\n" + " " * (indent * nivel))
    return texto


def _escrever(valor, nivel: int, opcoes: dict, partes: list, ceder) -> None:
    eh_dict = isinstance(valor, dict)
    if (not isinstance(valor, _CONTEINERES) or not valor or _nos(valor, NOS_POR_PEDACO) <= NOS_POR_PEDACO
            or (eh_dict and not all(type(k) is str for k in valor))):
        partes.append(_reindentar(json.dumps(valor, **opcoes), nivel, opcoes))
        return
    indent = opcoes["indent"]
    sep_item, sep_chave = opcoes["separators"]
    abre, fecha = ("{", "}") if eh_dict else ("[", "]")
    if indent is not None:
        dentro = "\n" + " " * (indent * (nivel + 1))
        entre, comeco, fim = sep_item + dentro, abre + dentro, "\n" + " " * (indent * nivel) + fecha
    else:
        entre, comeco, fim = sep_item, abre, fecha
    partes.append(comeco)
    if eh_dict:
        itens = sorted(valor.items()) if opcoes["sort_keys"] else valor.items()
        for k, (chave, filho) in enumerate(itens):
            if k:
                partes.append(entre)
            partes.append(json.dumps(chave, ensure_ascii=False) + sep_chave)
            _escrever(filho, nivel + 1, opcoes, partes, ceder)
            if ceder is not None:
                ceder()
        partes.append(fim)
        return
    lote: list = []
    nos = 0
    primeiro = True

    def separar() -> None:
        nonlocal primeiro
        if not primeiro:
            partes.append(entre)
        primeiro = False

    def despejar() -> None:
        nonlocal lote, nos
        if not lote:
            return
        separar()
        texto = json.dumps(lote, **opcoes)       # "[\n" + recuo + itens + "\n]" com recuo, ou "[itens]"
        if indent is not None:
            miolo = texto[2 + indent:-2]
            partes.append(_reindentar(miolo, nivel, opcoes))
        else:
            partes.append(texto[1:-1])
        lote, nos = [], 0
        if ceder is not None:
            ceder()

    for filho in valor:
        n = _nos(filho, NOS_POR_PEDACO)
        if n > NOS_POR_PEDACO:
            despejar()
            separar()
            _escrever(filho, nivel + 1, opcoes, partes, ceder)
            if ceder is not None:
                ceder()
            continue
        if nos + n > NOS_POR_PEDACO:
            despejar()
        lote.append(filho)
        nos += n
    despejar()
    partes.append(fim)
