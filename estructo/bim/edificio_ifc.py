"""IFC.1 (pedido do Eng. Rodrigo, 01/01/2027: «montar um edifício inteiro no Estructo a partir de uma importação de um IFC»). Sem Qt.

`ler` abre o arquivo e diz o que há nele; `montar` cria o edifício com os elementos do Estructo: pavimentos, pilares, vigas, lajes, escadas,
rampas, muros de contenção (IFC.2) e fundações de concreto, moldado no local ou pré-moldado, e a estrutura metálica pela leitura de `leitura_aco_ifc`. O que não tem elemento
correspondente fica no relatório, com o motivo.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from estructo.bim.edificio_ifc_leitura import (
    ACO,
    CONCRETO,
    FORA,
    PILAR,
    VIGA,
    ArquivoLido,
    ErroEdificioIFC,
    ler,
)
from estructo.bim.edificio_ifc_montagem import Montagem, Relatorio
from estructo.modelo import Edificio
from estructo.modelo import pre_moldado as pm

METALICA = pm.METALICA
MUITO_LONGE = 1000.0          # m
__all__ = ["METALICA", "ErroEdificioIFC", "Resultado", "importar", "ler", "montar", "tipo_de_estrutura"]

PARAFUSOS_E_SOLDAS = ("IfcFastener", "IfcMechanicalFastener")
PARAFUSO = re.compile(r"\b(BOLT|NUT|WASHER|WELD|ANCHOR|PARAFUSO|PORCA|ARRUELA|SOLDA|CHUMBADOR)", re.IGNORECASE)


@dataclass
class Resultado:
    edificio: Edificio
    relatorio: Relatorio
    avisos: list[str] = field(default_factory=list)


def tipo_de_estrutura(lido: ArquivoLido) -> str:
    """O tipo do edifício: pré-moldado quando há peça pré-moldada; metálico quando os pilares e as vigas são de aço."""
    if any(p.pre for p in lido.pecas if p.sistema == CONCRETO and p.papel != FORA):
        return pm.PRE_MOLDADA
    portico = [p.sistema for p in lido.pecas if p.papel in (PILAR, VIGA)]
    return pm.METALICA if ACO in portico and CONCRETO not in portico or not lido.quantas(CONCRETO) else pm.MOLDADA_NO_LOCAL


def montar(lido: ArquivoLido, nome: str = "", tabela_de_cargas: dict | None = None, criterios=(), lida_do_aco=None) -> Resultado:
    """O edifício do arquivo. `tabela_de_cargas`: código → (permanente, variável) em kN/m². `criterios`: os do projeto; vazio = os
    valores do programa. `lida_do_aco`: o que `leitura_aco_ifc` já leu, para não ler de novo."""
    relatorio = Relatorio()
    for p in lido.pecas:
        if p.papel == FORA and (p.sistema == ACO or p.classe in PARAFUSOS_E_SOLDAS or lido.tem_aco and PARAFUSO.search(p.nome)):
            continue                                       # quem diz o que entrou é a leitura da estrutura metálica
        if p.papel == FORA:
            relatorio.deixar(p, p.motivo)
        else:
            relatorio.lidas[(p.papel, p.sistema)] += 1
    if lido.predios > 1:
        relatorio.avisos.append(f"o arquivo tem {lido.predios} edificações, lançadas juntas neste edifício; confira os pavimentos de mesmo nome")
    cotas: dict[str, set] = {}
    for n, z in lido.plantas:
        cotas.setdefault(n, set()).add(z)
    if repetidas := [n for n, zs in cotas.items() if n and max(zs) - min(zs) > 0.05]:
        relatorio.avisos.append(f"pavimentos de mesmo nome em cotas diferentes viraram um só, e as vigas e lajes ficaram na altura delas: {', '.join(repetidas)}")
    if incompletas := sorted({p.nome or p.classe for p in lido.pecas if p.incompleta and p.papel != FORA}):
        relatorio.avisos.append("peças com o desenho incompleto na leitura do arquivo, que podem ter perdido vãos ou pedaços; confira: " + ", ".join(incompletas))
    supostos = Counter(p.material_suposto for p in lido.pecas if p.material_suposto and p.papel != FORA)
    for material, n in supostos.items():
        relatorio.avisos.append(f"material {material}, em {n} peça(s), não reconhecido: tratado como concreto")
    cantos = [p.vertices[:, :2].mean(0) for p in lido.pecas if len(p.vertices) and p.papel != FORA]
    if cantos and max(np.ptp(cantos, axis=0)) > MUITO_LONGE:
        relatorio.avisos.append("há peças a mais de 1 km umas das outras; confira as coordenadas do arquivo")
    if any(lido.origem):
        x, y = (f"{v:.0f}" for v in lido.origem)
        relatorio.avisos.append(f"o arquivo usa coordenadas de topografia: a origem do edifício é o ponto x = {x} m, y = {y} m de lá")
    tipo = tipo_de_estrutura(lido)
    if not lido.quantas(CONCRETO) and not any(p.sistema == ACO for p in lido.pecas):
        raise ErroEdificioIFC("o arquivo não tem viga, pilar, laje nem fundação que o Estructo reconheça.")
    from estructo.bim import edificio_ifc_aco as aco
    if tipo == pm.METALICA:
        e, avisos = aco.edificio(lido, nome, relatorio, lida_do_aco)
        if lido.quantas(CONCRETO):                         # as lajes e as fundações da estrutura metálica
            m = Montagem(lido, e, relatorio)
            m.tabela_de_cargas, m.criterios = tabela_de_cargas or {}, list(criterios)
            _concretos(lido, e)
            m.preparar()
            m.niveis_existentes()
            m.pilares()                                    # as paredes do núcleo
            m.muros()
            m.vigas()
            m.lajes()
            m.escadas()
            m.fundacoes()
            m.apoio_dos_pilares()
            relatorio.fechar(m.concreto)
            _cargas_sem_parcelas(m, relatorio)
        relatorio.avisos += avisos
        return Resultado(e, relatorio, relatorio.avisos)
    e = Edificio(nome or "Edifício", tipo_estrutura=tipo)
    m = Montagem(lido, e, relatorio)
    m.tabela_de_cargas, m.criterios = tabela_de_cargas or {}, list(criterios)
    _concretos(lido, e)
    m.preparar()
    m.niveis()
    m.pilares()
    m.muros()
    m.vigas()
    if tipo == pm.PRE_MOLDADA:
        from estructo.bim import edificio_ifc_pre as pre
        pre.montar(m)
    else:
        m.lajes()
    m.escadas()
    m.fundacoes()
    m.apoio_dos_pilares()
    if tipo == pm.PRE_MOLDADA:
        pre.consolos(m)
        pre.calices(m)
    _eixos(lido, e)
    if any(p.sistema == ACO for p in lido.pecas):
        relatorio.avisos += aco.acrescentar(lido, e, relatorio, lida_do_aco)
    _cargas_sem_parcelas(m, relatorio)
    relatorio.fechar(m.concreto)
    return Resultado(e, relatorio, relatorio.avisos)


def _cargas_sem_parcelas(m: Montagem, relatorio: Relatorio) -> None:
    for codigo, lajes in m.sem_parcelas.items():
        relatorio.avisos.append(f"carga {codigo or 'sem código'} em {len(lajes)} laje(s): o arquivo traz a soma, lançada toda como permanente; "
                                "separe a parcela variável")


def importar(caminho: str, nome: str = "", **opcoes) -> Resultado:
    return montar(ler(caminho), nome, **opcoes)


def _concretos(lido: ArquivoLido, e: Edificio) -> None:
    """O fck mais comum de cada tipo de elemento, quando o arquivo traz."""
    for papeis, campo in ((("viga", "laje"), "fck"), (("pilar", "parede"), "fck_pilares"), (("fundação", "estaca"), "fck_fundacoes")):
        conta = Counter(p.fck for p in lido.pecas if p.fck and p.papel in papeis and not p.pre)
        if conta:
            setattr(e, campo, conta.most_common(1)[0][0])
    if e.tipo_estrutura == pm.PRE_MOLDADA:
        for papel in ("viga", "pilar", "laje"):
            conta = Counter(p.fck for p in lido.pecas if p.fck and p.papel == papel and p.pre)
            if conta:
                getattr(e.pre_moldado, papel).fck = conta.most_common(1)[0][0]


def _eixos(lido: ArquivoLido, e: Edificio) -> None:
    from estructo.modelo.elementos import Eixo
    e.eixos = [Eixo(n, pontos=[a, b]) for n, a, b in lido.eixos]
