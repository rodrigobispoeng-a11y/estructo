"""U.15p (30/11/2026, D-1040): o resultado do último processamento guardado ao lado do projeto, para o memorial de
cálculo não depender da sessão que processou.

Recomendação adotada (o formato do projeto não muda): um arquivo «<projeto>.resultados» na mesma pasta do «.estr»,
JSON comprimido com gzip, com as memórias passo a passo que o processamento já escreveu (`memoria.Memoria`, por
`para_dict`) e, de cada edifício, as assinaturas do modelo (`processamento.assinaturas`: dados do edifício, critérios
e cada planta). Ao reabrir, as memórias só valem se as assinaturas de hoje forem as gravadas; qualquer mudança no
edifício descarta as dele (hipótese conservadora, D-1040: não se sabe, só pela assinatura, quais elementos o
processamento de novo mudaria). Não guarda os objetos do processamento: o arquivo é o que o memorial escreve, sem
cálculo; para o resto (relatórios, Central, detalhes), processar de novo.

Sem Qt.
"""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path

from estructo import memoria as me

EXTENSAO = ".resultados"
FORMATO = 1
# os grupos com memória passo a passo (`aplicacoes.memorias.memorias_do_grupo`)
GRUPOS = ("pilares", "vigas", "lajes", "sapatas", "blocos", "radier", "muros", "cortinas")


def caminho_dos_resultados(caminho_projeto) -> Path:
    return Path(caminho_projeto).with_suffix(EXTENSAO)


def memorias_para_gravar(projeto, edificio, processamentos) -> list:
    """As memórias de todos os grupos do processamento do edifício, uma vez cada (sapatas e blocos saem da mesma
    chamada; a viga alavanca fica com as sapatas)."""
    from estructo.aplicacoes import memorias as mm
    vistos, saida = set(), []
    procs = {k: v for k, v in (processamentos or {}).items() if k != "salvos"}
    for chave in GRUPOS:
        for m in mm.memorias_do_grupo(edificio, procs, chave, projeto):
            if (m.categoria, m.elemento_id, m.elemento) not in vistos:
                vistos.add((m.categoria, m.elemento_id, m.elemento))
                saida.append(m)
    return saida


def _escrever(caminho: Path, dados: dict) -> None:
    """Grava por um arquivo temporário e troca (a falha no meio não deixa o arquivo pela metade)."""
    tmp = caminho.with_suffix(caminho.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    os.replace(tmp, caminho)


def gravar(caminho_projeto, projeto, por_edificio: dict, data: str = "") -> Path | None:
    """Grava as memórias dos edifícios de `por_edificio` ({edificio_id: processamentos, como a janela guarda}) ao lado
    do projeto; os outros edifícios do arquivo ficam como estavam. Devolve o caminho, ou None sem memória nenhuma."""
    from estructo import processamento as pr
    from estructo import versao
    caminho = caminho_dos_resultados(caminho_projeto)
    dados = abrir(caminho_projeto) or {"formato": FORMATO, "edificios": {}}
    dados["formato"] = FORMATO
    dados["programa"] = f"Estructo {versao.atual().numero}"
    mudou = False
    for ed in projeto.edificios:
        if ed.id not in por_edificio:
            continue
        ms = memorias_para_gravar(projeto, ed, por_edificio[ed.id])
        if not ms:
            continue
        dados["edificios"][ed.id] = {"nome": ed.nome, "data": data,
                                     "assinaturas": pr.assinaturas_da_analise(ed, projeto.criterios),
                                     "memorias": [m.para_dict() for m in ms]}
        mudou = True
    if not mudou:
        return None
    _escrever(caminho, dados)
    return caminho


def abrir(caminho_projeto) -> dict:
    """O conteúdo do arquivo de resultados do projeto; {} sem arquivo, com arquivo ilegível ou de outro formato."""
    caminho = caminho_dos_resultados(caminho_projeto)
    try:
        with gzip.open(caminho, "rt", encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, EOFError, ValueError):
        return {}
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO or not isinstance(dados.get("edificios"), dict):
        return {}
    return dados


def memorias_validas(dados: dict, projeto, edificio) -> tuple[list, str | None]:
    """(memórias do edifício no arquivo, aviso). Só valem com as assinaturas do modelo de hoje iguais às gravadas;
    senão, nenhuma, com o aviso (D-1040)."""
    from estructo import processamento as pr
    reg = ((dados or {}).get("edificios") or {}).get(edificio.id)
    if not reg:
        return [], None
    if reg.get("assinaturas") != pr.assinaturas_da_analise(edificio, projeto.criterios):   # RR.12: sem os cabos
        quando = f" de {reg['data']}" if reg.get("data") else ""
        return [], (f"Resultados guardados com o projeto não usados: o modelo mudou depois do processamento{quando}; "
                    "processe de novo.")
    try:
        return [me.Memoria.de_dict(m) for m in reg.get("memorias") or []], None
    except (me.MemoriaInvalida, TypeError, KeyError) as erro:
        return [], f"Resultados guardados com o projeto ilegíveis ({erro}); processe de novo."
