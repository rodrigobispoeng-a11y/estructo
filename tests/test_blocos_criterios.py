"""Critérios dos blocos no catálogo (regra geral de 13/11/2026): padrões iguais às constantes dos módulos, sobrescrita
por escopo e efeito na envoltória."""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import complementares as cp
from estructo.fundacoes.blocos import envoltoria as ev
from estructo.fundacoes.blocos import geotecnia as gt
from estructo.fundacoes.blocos.cargas import CARACTERISTICA, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.modelo import Criterio


def test_padroes_iguais_as_constantes_do_codigo():
    p = parametros()
    assert p.espacamento_min_d == gt.ESPACAMENTO_MIN_D and p.folga_borda == gt.FOLGA_BORDA
    assert p.eficiencia_grupo is True and p.fator_horizontal == 1.0
    assert p.tg_min == bt.TG_MIN and p.beta == 0.85
    assert p.fracao_distribuicao == cp.FRACAO_DISTRIBUICAO
    assert (p.consumo_cimento, p.wk_pele, p.phi_pele) == (cp.CONSUMO_CIMENTO, cp.WK_PELE, cp.PHI_PELE)
    assert p.phi_d_linha == 25.0 and p.phi_tirante == 20.0
    assert all("Fundações" in cr.POR_CHAVE[k].elementos for k in cr.da_categoria("Fundações") if k.startswith("blocos_"))
    assert len([k for k in cr.da_categoria("Fundações") if k.startswith("blocos_")]) == 12


def test_sobrescrita_do_elemento_vence_a_do_escritorio():
    s = [Criterio("blocos_espacamento_min_d", 2.5), Criterio("blocos_espacamento_min_d", 3.5, "elemento", "B1"),
         Criterio("blocos_eficiencia_grupo", 0.0, "edifício", "T")]
    assert parametros(s).espacamento_min_d == 2.5
    assert parametros(s, elemento="B1").espacamento_min_d == 3.5
    assert parametros(s, edificio="T").eficiencia_grupo is False


def _bloco():
    # 4 estacas D = 0,4 m a 1,2 m = 3·D; eixo a 0,35 m da borda = D/2 + 0,15
    est = tuple(Estaca(f"E{i}", x, y, 0.4, adm_compressao=400.0)
                for i, (x, y) in enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]))
    return Bloco("B1", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 1.0, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))


def _envoltoria(sobrescritas):
    car = Carregamento("C1", {"P1": Esforcos(N=1200)}, com_peso_proprio=False)
    comb = [Combinacao("C1", CARACTERISTICA, (), car, False)]
    return ev.calcular(_bloco(), comb, criterios=parametros(sobrescritas, elemento="B1"))


def test_criterios_mudam_os_avisos_e_o_grupo():
    padrao = _envoltoria([])
    assert not any("D-242" in a for a in padrao.avisos)
    # η de Converse-Labarre com 4 estacas a 3·D (4 pares adjacentes): 1 − 4·arctg(1/3)/(90·4) = 0,79517
    assert padrao.grupo_taxa == pytest.approx(1200 / (0.795167 * 1600), rel=1e-5)
    mais = _envoltoria([Criterio("blocos_espacamento_min_d", 3.5), Criterio("blocos_folga_borda", 0.20)])
    assert any("abaixo de 3.5·D" in a for a in mais.avisos)
    assert sum("D/2 + 0.20" in a for a in mais.avisos) == 4
    sem = _envoltoria([Criterio("blocos_eficiencia_grupo", 0.0, "elemento", "B1")])
    assert sem.grupo_taxa is None
