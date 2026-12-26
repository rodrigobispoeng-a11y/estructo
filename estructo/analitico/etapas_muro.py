"""S.7g: etapas construtivas do muro integrado (D-193 item 5, P.6c7b), cada uma no seu modelo. Sem Qt.

O pórtico global calcula a obra pronta (a última etapa de `muros.etapas_efetivas`, S.7c). Cada etapa anterior vai para
um modelo próprio, só com o muro (`modelo_da_etapa`), com o aterro, a sobrecarga, o NA e a situação daquela etapa:

- etapa sem travamento (`EtapaMuro.travado_pela_laje` False), ou muro cuja ocorrência não tem laje travando o topo no
  pórtico global: o fuste em balanço sobre a base em molas (ou engastada, pelo critério), o empuxo ativo (S.7c);
- etapa travada pela laje, com laje de fato no topo no pórtico global: os nós do topo que o pórtico global trava
  (`portico.topos_travados`, nó a nó) presos nas duas direções horizontais (a laje rígida no plano dela, como o
  diafragma); o resto do topo, livre; o empuxo pelo critério do repouso (D-198).

Hipótese D-361 (a confirmar; as ressalvas estão na dúvida): nas etapas anteriores à obra pronta, o modelo tem só
este muro, com o peso próprio e o aterro dele; as cargas das peças que se apoiam nele (vigas, pilares, lajes), o peso
da laje já executada e o vento ficam fora. O dimensionamento e a estabilidade usam a envoltória
da obra pronta e das etapas (`esforcos_muro.envoltoria`): a malha de cada modelo tem as fileiras de todas as etapas
(`portico`, cortes de todas as etapas), então as faixas do fuste e da base casam entre os modelos.
"""
from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico import esforcos_muro as esm
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import muros as mu

MOTIVO_TOPO = "topo_travado_etapa"


@dataclass(frozen=True)
class ModeloEtapa:
    """O modelo próprio de uma etapa anterior à obra pronta, carregado (`cargas.carregar_portico`)."""
    muro_id: str
    indice: int                        # posição da etapa em `Muro.etapas`
    nome: str
    situacao: str                      # "Permanente" | "Transitória" (NBR 8681, a combinação das ações)
    travadas: tuple[int, ...]          # ocorrências com o topo travado pela laje nesta etapa
    snap: ct.AnalysisSnapshot


def topos_travados(snap: ct.AnalysisSnapshot, muro_id: str) -> dict[int, set[tuple[float, float]]]:
    """{ocorrência: posições (x, y) dos nós do topo do fuste escravos de diafragma} no pórtico `snap`: onde a laje
    trava o topo (`portico.topos_travados` trava nó a nó; o resto do topo fica livre). Ocorrência sem nó travado fica
    de fora."""
    escravos = {n for d in snap.diafragmas for n in d.escravos}
    nos = {n.id: n for n in snap.nos}
    por_oc: dict[int, list] = {}
    for c in snap.cascas:
        o = c.origem[0] if c.origem else None
        if o and o.elemento_id == muro_id and c.trabalho == "muro_fuste":
            por_oc.setdefault(o.ocorrencia, []).append(c)
    saida = {}
    for oc, cs in por_oc.items():
        z_topo = max(nos[n].z for c in cs for n in c.nos)
        presos = {(round(nos[n].x, 6), round(nos[n].y, 6)) for c in cs for n in c.nos
                  if abs(nos[n].z - z_topo) < 1e-6 and n in escravos}
        if presos:
            saida[oc] = presos
    return saida


def etapas_anteriores(m: mu.Muro) -> list[int]:
    """Índices das etapas do muro integrado anteriores à obra pronta (a última etapa fica no pórtico global)."""
    if not getattr(m, "integrado", False) or len(m.etapas) < 2:
        return []
    return list(range(len(m.etapas) - 1))


def _so_o_muro(edificio, muro_id: str):
    """Cópia do edifício só com o muro `muro_id` (mesmos pavimentos, cotas, empuxo, materiais e ids)."""
    ed = copy.deepcopy(edificio)
    alvo = None
    for p in ed.pavimentos:
        for f in dataclasses.fields(p):
            v = getattr(p, f.name)
            if isinstance(v, list):
                if f.name == "muros":
                    achado = [m for m in v if m.id == muro_id]
                    if achado:
                        alvo = achado[0]
                    setattr(p, f.name, achado)
                else:
                    setattr(p, f.name, [])
    for nome in ("pilares", "juntas", "anotacoes", "modelos_ifc", "vistas_salvas", "grupos_3d", "caixas_corte", "vistas_desenho", "folhas", "documentos", "vistas_folha"):
        if isinstance(getattr(ed, nome, None), list):
            setattr(ed, nome, [])
    if alvo is None:
        raise ValueError(f"muro {muro_id} não está no edifício")
    return ed, alvo


def modelo_da_etapa(projeto, edificio, m: mu.Muro, indice: int,
                    travadas_global: dict[int, set[tuple[float, float]]]) -> ModeloEtapa:
    """O modelo próprio da etapa `indice` do muro integrado `m` (ver o cabeçalho). `travadas_global`: os nós do topo
    travados pela laje no pórtico global, por ocorrência (`topos_travados`); só eles ficam presos na etapa travada."""
    efetivas = mu.etapas_efetivas(edificio, m)
    etapa = efetivas[indice]
    ed, alvo = _so_o_muro(edificio, m.id)
    # as etapas resolvidas, com a etapa calculada por último (o S.7c carrega a última); o NA "sem água" vira uma cota
    # bem abaixo do fundo, para não herdar o da etapa anterior na nova ordem
    sem_agua = min(i.cota for i in edificio.instancias()) - float(m.dfs) - float(m.altura) - 1000.0
    ordem = [e for k, e in enumerate(efetivas) if k != indice] + [etapa]
    alvo.etapas = [dataclasses.replace(e, nivel_agua=sem_agua if e.nivel_agua is None else e.nivel_agua)
                   for e in ordem]
    snap = portico.gerar(projeto, ed)
    travadas = tuple(sorted(travadas_global)) if etapa.travado_pela_laje else ()
    if travadas:
        snap = _prender_topo(snap, alvo, {oc: travadas_global[oc] for oc in travadas})
    snap = cargas.carregar_portico(projeto, ed, snap)
    return ModeloEtapa(m.id, indice, etapa.nome, etapa.situacao, travadas, snap)


def _prender_topo(snap: ct.AnalysisSnapshot, m: mu.Muro,
                  presos: dict[int, set[tuple[float, float]]]) -> ct.AnalysisSnapshot:
    """Os nós do topo do fuste nas posições `presos` (por ocorrência, as travadas no pórtico global) presos em X e Y:
    a laje rígida no plano dela, só onde ela trava o topo no pórtico global."""
    nos = {n.id: n for n in snap.nos}
    por_oc: dict[int, list] = {}
    for c in snap.cascas:
        o = c.origem[0]
        if o.elemento_id == m.id and c.trabalho == "muro_fuste" and o.ocorrencia in presos:
            por_oc.setdefault(o.ocorrencia, []).append(c)
    novos = []
    for oc, cs in sorted(por_oc.items()):
        z_topo = max(nos[n].z for c in cs for n in c.nos)
        for no in sorted({n for c in cs for n in c.nos if abs(nos[n].z - z_topo) < 1e-6}):
            if (round(nos[no].x, 6), round(nos[no].y, 6)) not in presos[oc]:
                continue
            origem = (ct.OrigemAnalitica(m.id, m.revisao, "apoio", None, oc, 1, MOTIVO_TOPO),)
            novos.append(ct.Vinculo(ct.id_curto("V", MOTIVO_TOPO, no), no, (True, True, False, False, False, False),
                                    (), "kN/m", False, origem))
    return ct.com_hash(dataclasses.replace(snap, vinculos=snap.vinculos + tuple(novos)))


def modelos_das_etapas(projeto, edificio, snap_global: ct.AnalysisSnapshot) -> list[ModeloEtapa]:
    """Os modelos de todas as etapas anteriores à obra pronta dos muros integrados do edifício."""
    saida = []
    for p in edificio.pavimentos:
        for m in getattr(p, "muros", ()) or ():
            ks = etapas_anteriores(m)
            if not ks:
                continue
            travadas = topos_travados(snap_global, m.id)
            saida.extend(modelo_da_etapa(projeto, edificio, m, k, travadas) for k in ks)
    return saida


def esforcos_da_etapa(modelo: ModeloEtapa, m: mu.Muro, casos=None) -> dict[str, list[esm.EsforcoMuro]]:
    """{caso: esforços por metro do muro (`esforcos_muro.esforcos_do_muro`)} no modelo da etapa; `casos` None: os
    casos com carga no modelo."""
    snap = modelo.snap
    if casos is None:
        com_carga = ({c.caso for c in snap.cargas} | {g.caso for g in snap.cargas_de_superficie}
                     | {c.caso for c in snap.cargas_nodais})
        casos = [c.id for c in snap.casos if c.id in com_carga]
    return {caso: esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, caso).cascas, m) for caso in casos}


__all__ = [
    "MOTIVO_TOPO",
    "ModeloEtapa",
    "esforcos_da_etapa",
    "etapas_anteriores",
    "modelo_da_etapa",
    "modelos_das_etapas",
    "topos_travados",
]
