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
    assert p.tg_min == bt.TG_MIN and p.beta == 0.85 and p.tg_altura == bt.TG_MIN   # D-247: alvo provisório = limite da 22.3.1
    assert p.fracao_distribuicao == cp.FRACAO_DISTRIBUICAO
    assert (p.consumo_cimento, p.wk_pele, p.phi_pele) == (cp.CONSUMO_CIMENTO, cp.WK_PELE, cp.PHI_PELE)
    assert p.phi_d_linha == 25.0 and p.phi_tirante == 20.0
    assert all("Fundações" in cr.POR_CHAVE[k].elementos for k in cr.da_categoria("Fundações") if k.startswith("blocos_"))
    assert len([k for k in cr.da_categoria("Fundações") if k.startswith("blocos_")]) == 40   # + 1 (D-3861: blocos_mbt_cinco_estacas) + 2 (D-3786 e D-3787: blocos_mbt_varios_pilares e blocos_mbt_triangular) + 1 (D-3122: blocos_mbt_pilar_excentrico) + 1 (D-2590: blocos_bielas_rasas) + 1 (D-2446: blocos_largura_no_superior) + 2 (D-2444: blocos_tirante_7_24, blocos_ceb_mult) + 3 (D-2365: blocos_tirante_principal, blocos_coef_altura_util, blocos_quadrado_tolerancia) + 1 (D-2079: blocos_gama_n_no_estaca) + 1 (D-2074: blocos_no_pilar) + 1 (D-706: blocos_braco_bielas) + 1 (D-705: blocos_mult_malha) + 1 (D-704: blocos_gama_n) + 1 (Q.5j2: blocos_taxa_pilar_fusco) + 1 (Q.5j1: blocos_secao_pilar_b1) + 2 (D-653) + 1 (Q.7a: blocos_flexivel) + 1 (Q.4d: blocos_gama_solo)
    assert (p.metodo_reacoes, p.estacas_sem_tracao, p.solucao_trelica, p.tirantes) == (
        "Rígido 6 GL (R2)", False, "elástica", "contorno")


def test_sobrescrita_do_elemento_vence_a_do_escritorio():
    s = [Criterio("blocos_espacamento_min_d", 2.5), Criterio("blocos_espacamento_min_d", 3.5, "elemento", "B1"),
         Criterio("blocos_eficiencia_grupo", False, "edifício", "T"),
         Criterio("blocos_metodo_reacoes", "Nokkentved (R1)", "elemento", "B1")]
    assert parametros(s).espacamento_min_d == 2.5
    assert parametros(s, elemento="B1").espacamento_min_d == 3.5
    assert parametros(s, edificio="T").eficiencia_grupo is False
    from estructo.fundacoes.blocos import reacoes as rc
    assert parametros(s).reacoes() is rc.rigido_6gl
    assert parametros(s, elemento="B1").reacoes() is rc.nokkentved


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
    sem = _envoltoria([Criterio("blocos_eficiencia_grupo", False, "elemento", "B1")])
    assert sem.grupo_taxa is None


def test_estacas_sem_tracao_pelo_criterio():
    # 2 estacas a ±0,6 m, N = 100 kN e My = 120 kN·m: com tração, R = 50 ∓ 100 → E0 = −50 e E1 = 150 (Schiel, à mão);
    # sem tração, E0 sai e o momento não fecha só com E1: tombamento recusado
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    est = (Estaca("E0", -0.6, 0, 0.4), Estaca("E1", 0.6, 0, 0.4))
    b = Bloco("B1", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est, (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    car = Carregamento("C1", {"P1": Esforcos(N=100, My=120)}, com_peso_proprio=False)
    r = parametros().reacoes()(b, car)
    assert [r.reacao(e).normal for e in ("E0", "E1")] == pytest.approx([-50.0, 150.0])
    with pytest.raises(ForaDoDominio):
        parametros([Criterio("blocos_estacas_sem_tracao", True)]).reacoes()(b, car)


def test_criterios_chegam_a_trelica_e_aos_complementares():
    # Q.2c2. d' = max(cobrimento, embutimento) + φ/2 com φ = 32 mm (critério em mm); z = β·d com β = 1 (Blévot)
    b = _bloco()
    s = [Criterio("blocos_beta_bielas", 1.0), Criterio("blocos_phi_d_linha", 32.0),
         Criterio("blocos_fracao_distribuicao", 0.30)]
    p = parametros(s, elemento="B1")
    dl = max(b.cobrimento, b.embutimento) + 0.016
    assert p.d_linha(b) == pytest.approx(dl)
    car = Carregamento("C1", {"P1": Esforcos(N=1200)}, com_peso_proprio=False)
    from estructo.fundacoes.blocos.reacoes import rigido_6gl
    m = bt.montar(b, car, rigido_6gl(b, car), **p.trelica(b))
    assert m.d_linha == pytest.approx(dl) and m.braco == pytest.approx(1.0 * (b.altura - dl))
    # tirantes "todas" com 4 estacas: as 6 ligações entre estacas (4 lados + 2 diagonais) contra as 4 do contorno
    n_tir = lambda mod: sum(1 for x in mod.barras if x.tipo == "tirante" and {mod.nos[x.i].tipo, mod.nos[x.j].tipo}
                            == {"estaca"})
    todas = bt.montar(b, car, rigido_6gl(b, car), **parametros([Criterio("blocos_tirantes", "todas")]).trelica(b))
    assert (n_tir(m), n_tir(todas)) == (4, 6)
    res = bt.resolver(m, b)
    c = cp.calcular(res, b, carga=car, **p.complementares())
    assert c.suspensao_exigida and any("distribuição acima de 25 %" in a for a in c.avisos)


def test_visualizador_le_os_criterios():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.fundacoes.blocos import cargas as cg
    from estructo_ui.blocos.visualizador import VisualizadorBloco
    b = _bloco()
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)})]
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU,), com_peso_proprio=False)
    s = [Criterio("blocos_metodo_reacoes", "Nokkentved (R1)", "elemento", "B1"), Criterio("blocos_beta_bielas", 1.0),
         Criterio("blocos_solucao_trelica", "mínimo aço"), Criterio("blocos_phi_tirante", 25.0)]
    v = VisualizadorBloco(b, combs, criterios=parametros(s, elemento="B1"))
    app.processEvents()
    assert v.metodo.currentText().startswith("R1") and v.solucao.currentData() == "mínimo aço"
    assert v.resultado.solucao == "mínimo aço"
    assert v.resultado.modelo.braco == pytest.approx(b.altura - v.resultado.modelo.d_linha)
    assert v.verificacao.ancoragens and all(a.phi_mm == 25.0 for a in v.verificacao.ancoragens
                                            if a.barra.startswith("tirante"))
    v.metodo.setCurrentIndex(2)                              # R2 só compressão: o critério do seletor
    assert v.criterios_atuais().estacas_sem_tracao and v.envoltoria is not None
