"""IFC.1: a estrutura metálica do arquivo, lida por `leitura_aco_ifc`, sozinha ou junto com a de concreto. Sem Qt."""
from __future__ import annotations

import tempfile
from itertools import pairwise
from pathlib import Path

from estructo.bim import leitura_aco_ifc as la
from estructo.bim.edificio_ifc_leitura import ACO, CONCRETO, ArquivoLido

MESMO_NIVEL = 1e-6


def ler(lido: ArquivoLido):
    """A estrutura metálica do arquivo. Com concreto junto, lê uma cópia em que só o aço tem forma, para a viga de concreto não virar peça."""
    if not any(p.sistema == CONCRETO for p in lido.pecas):
        return la.ler_sem_marcas(lido.caminho)
    import ifcopenshell
    f = ifcopenshell.open(lido.caminho)
    for p in lido.pecas:
        if p.sistema == CONCRETO:
            f.by_guid(p.guid).Representation = None
    with tempfile.TemporaryDirectory(prefix="estructo-ifc-") as pasta:
        caminho = str(Path(pasta) / "aco.ifc")
        f.write(caminho)
        return la.ler_sem_marcas(caminho)


def _contar(e, relatorio) -> None:
    relatorio.criados[("Pilar", ACO)] += len(e.pilares)
    relatorio.criados[("Viga", ACO)] += sum(len(p.vigas) for p in e.pavimentos)
    relatorio.criados[("Barra", ACO)] += len(e.barras_metalicas)
    relatorio.criados[("Peça detalhada", ACO)] += sum(len(p.lugares) for d in e.detalhamentos_metalicos for p in d.pecas if p.marca)


def edificio(lido: ArquivoLido, nome: str, relatorio, lida=None):
    e, avisos = la.montar(la.dar_marcas(lida or ler(lido)), nome)
    _contar(e, relatorio)
    return e, avisos


def acrescentar(lido: ArquivoLido, e, relatorio, lida=None) -> list[str]:
    """Os pilares, as vigas e as barras de aço, no edifício que já tem a parte de concreto. Os pavimentos dele ficam na cota em que estão."""
    from estructo.modelo import elementos as el
    try:
        lida = lida or ler(lido)
    except la.ErroIFCMetalico as erro:
        for p in lido.pecas:
            if p.sistema == ACO:
                relatorio.deixar(p, f"a leitura da estrutura metálica não aceitou o arquivo: {erro}")
        return []
    de_aco, avisos = la.montar(la.dar_marcas(lida), e.nome, niveis=e.pavimentos)
    _contar(de_aco, relatorio)
    eram = {p.id: p for p in e.pavimentos}
    nomes = {p.nome for p in e.pilares}
    for p in de_aco.pavimentos:
        if p.id not in eram:
            continue
        desceu = eram[p.id].cota - p.cota                                # a cota que a leitura acertou pelo topo das vigas de aço volta à do concreto
        if abs(desceu) > MESMO_NIVEL:
            for v in p.vigas:
                v.dfs = round(v.dfs + desceu, 4) + 0.0
                if v.dfs_fim is not None:
                    v.dfs_fim = round(v.dfs_fim + desceu, 4) + 0.0
        de_concreto = {v.nome for v in eram[p.id].vigas}
        for v in p.vigas:
            v.nome = _livre(v.nome, de_concreto)
        eram[p.id].vigas += p.vigas
    novos = [p for p in de_aco.pavimentos if p.id not in eram]
    e.pavimentos = sorted([*eram.values(), *novos], key=lambda p: p.cota)
    for embaixo, p in pairwise(e.pavimentos):
        p.pe_direito = round(p.cota - embaixo.cota, 4)
    from estructo.modelo import problemas_ordem_pavimentos
    for k, _motivo in problemas_ordem_pavimentos(e):
        e.pavimentos[k].tipo = "Outro"
    for p in de_aco.pilares:
        p.nome = _livre(p.nome, nomes)
    e.pilares += de_aco.pilares
    for p in e.pilares:
        el.sincronizar_lances(e, p)
    e.barras_metalicas += de_aco.barras_metalicas
    e.detalhamentos_metalicos += de_aco.detalhamentos_metalicos
    return avisos


def _livre(nome: str, usados: set) -> str:
    """O nome da peça de aço quando o concreto já usa o mesmo: com M (de metálica) no fim."""
    novo, n = nome, 1
    while novo in usados:
        novo, n = f"{nome}M{n if n > 1 else ''}", n + 1
    usados.add(novo)
    return novo
