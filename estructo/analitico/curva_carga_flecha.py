"""Curva carga × flecha da grelha não linear (frente «Flechas por grelha não linear», 28/11/2026, L.6k). Sem Qt; m.

Para o painel «linear × não linear» do botão «Flechas» (tela da thread TQS × Estructo): a quase permanente do
pavimento aplicada em etapas (os incrementos do TQS, D-2605, ou `els_grelha.resolver_incremental`, D-821) com o aço
real das vigas e das lajes (L.6g/L.6j, D-825/D-827), e o deslocamento de um nó em cada etapa, ao lado da reta linear (Ecs·Ic) da mesma carga.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import snapshot as ss

ETAPAS_MINIMAS = 10          # pontos da curva (no método da D-821; `grelha_nl_etapas` pode pedir mais)


@dataclass(frozen=True)
class PontoCurva:
    fracao: float            # da combinação quase permanente
    flecha: float            # m, para baixo positiva, não linear
    flecha_linear: float     # m, a mesma carga com Ecs·Ic


@dataclass(frozen=True)
class CurvaCargaFlecha:
    combinacao: str
    no: str
    pontos: tuple[PontoCurva, ...]       # começa em (0, 0, 0)

    @property
    def fracao_fissuracao(self) -> float | None:
        """A primeira etapa em que a não linear se afasta da linear mais de 1 % (início da fissuração visível)."""
        for p in self.pontos[1:]:
            if p.flecha > 1.01 * p.flecha_linear:
                return p.fracao
        return None


def curva_carga_flecha(proc, projeto, edificio, no_id: str | None = None, ocorrencia: int = 1,
                       etapas: int | None = None) -> CurvaCargaFlecha:
    """A curva no nó `no_id` (sem ele, o nó da maior flecha no fim). `proc`: `vigas.processamento
    .ProcessamentoGrelha` com as vigas processadas (as dimensionadas entram com o aço real; as outras e as lajes sem
    detalhamento, com a taxa mínima)."""
    from estructo import criterios as cr
    from estructo.vigas import processamento as vp
    from estructo.vigas import servico as sv
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.lajes import hiperestatico as hp   # LP.4c: flecha com as forças de alívio
    proc = ccp.na_flecha(projeto, edificio, proc, vp._dados_das_vigas(proc), ocorrencia)              # D-4226
    qp = hp.qp_de_flecha(proc.combinacoes, projeto, edificio)
    if qp is None:
        raise ValueError("sem combinação quase permanente")
    variantes = hp.variantes_de_flecha(proc.combinacoes)                  # TR.2 (D-2742)
    if len(variantes) > 1:
        curvas = []
        for v in variantes:
            p = copy.copy(proc)
            p.combinacoes = v
            curvas.append(curva_carga_flecha(p, projeto, edificio, no_id, ocorrencia, etapas))
        return max(curvas, key=lambda c: c.pontos[-1].flecha)
    arm = vp.armaduras_das_lajes(proc, projeto, edificio, ocorrencia)
    for viga_id, armacao, dimensionamento, _ent in vp._dados_das_vigas(proc):
        arm.update(sv.armaduras_da_grelha(proc.snapshot, viga_id, armacao, dimensionamento, ocorrencia=ocorrencia))
    pedidas = etapas is not None
    if etapas is None:
        etapas = max(ETAPAS_MINIMAS, int(round(float(cr.valor_efetivo(
            "grelha_nl_etapas", projeto.criterios, edificio.norma, edificio=edificio.id).valor))))
    if eg.como_o_tqs(projeto, edificio):              # D-2605: os incrementos do critério são os pontos da curva
        inc = eg.incrementos_do_criterio(projeto, edificio)
        if pedidas:
            inc = replace(inc, total=etapas, imediata=0, permanentes=0)
        nl = eg.resolver_incrementos_tqs(proc.snapshot, qp, projeto, edificio, arm, inc)[-1]
    else:
        nl = eg.resolver_incremental(proc.snapshot, qp, projeto, edificio, arm, etapas=etapas)
    lin = ss.resolver_snapshot(eg._caso_da_combinacao(proc.snapshot, qp), qp.nome)
    no = no_id or nl.etapas[-1].no
    if no not in lin.deslocamentos:
        raise ValueError(f"nó {no} fora da grelha")
    w_lin = -lin.deslocamentos[no][2]
    pontos = [PontoCurva(0.0, 0.0, 0.0)] + [PontoCurva(e.fracao, e.w[no], e.fracao * w_lin) for e in nl.etapas]
    return CurvaCargaFlecha(qp.nome, no, tuple(pontos))


__all__ = ["PontoCurva", "CurvaCargaFlecha", "curva_carga_flecha"]
