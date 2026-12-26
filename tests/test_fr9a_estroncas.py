"""FR.9a (procedimento França 9505, D-1244): sugestão de pré-dimensionamento da estronca nas lajes que travam a
cortina.

Oráculo à mão (tabela do 9505 e 1 tf = 9,80665 kN, gravidade padrão, 3ª CGPM):
- 35 tf/m = 35 × 9,80665 = 343,23275 kN/m; 40 tf/m = 392,266 kN/m;
- R = 300 kN/m = 30,59 tf/m ≤ 35 → estronca 50×25; R = 343,23275 kN/m (35,00 tf/m, no limite) → estronca;
- R = 360 kN/m = 36,71 tf/m, entre 35 e 40 → VH 25×25 + VL 25×25; R = 400 kN/m = 40,79 tf/m > 40 → fora da tabela;
- a reação do motor entra com o valor absoluto (a mesma laje escorando nos dois sentidos).
Integração: a cortina CE1 de `test_cortina_p6h7` (travada pelo Térreo, z = 0, e pelo Subsolo 01, z = 3,00 m): uma
sugestão por laje, com a reação Rk_m da fase final do motor (o mesmo número que vai ao pórtico) e a faixa da tabela.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas import estroncas as es
from tests.test_cortina_p6h7 import _caso

TF = 9.80665


def test_limites_padrao_em_kn():
    assert es.LIMITE_ESTRONCA_PADRAO == pytest.approx(343.23275, rel=1e-12)
    assert es.LIMITE_VH_PADRAO == pytest.approx(392.266, rel=1e-12)


@pytest.mark.parametrize("rk, faixa", [(300.0, es.ESTRONCA), (343.23275, es.ESTRONCA), (360.0, es.VH_VL),
                                       (392.266, es.VH_VL), (400.0, es.ACIMA), (-360.0, es.VH_VL), (0.0, es.ESTRONCA)])
def test_tabela_do_9505(rk, faixa):
    assert es.classificar(rk) == faixa


def test_textos_e_limites_editaveis():
    lim = es.Limites(estronca=20 * TF, vh=25 * TF, secao_estronca="60×30", secao_vh="30×30", secao_vl="20×30")
    assert es.classificar(22 * TF, lim) == es.VH_VL
    assert es.texto_da_faixa(es.ESTRONCA, lim) == "estronca 60×30 cm"
    assert es.texto_da_faixa(es.VH_VL, lim) == ("viga horizontal (VH) 30×30 cm + viga de ligação (VL) 20×30 cm")
    assert "caso a caso" in es.texto_da_faixa(es.ACIMA, lim)
    invertidos = es.Limites(estronca=40 * TF, vh=35 * TF)      # critérios incoerentes: a faixa da VH some
    assert es.classificar(38 * TF, invertidos) == es.ESTRONCA and es.classificar(41 * TF, invertidos) == es.ACIMA


def test_cortina_travada_uma_sugestao_por_laje():
    proj, ed, c = _caso()
    r = dc.dimensionar_cortina(ed, c, proj)
    sug = es.sugestoes(ed, c, r, proj)
    final = [f for f in r.trechos[0].analise["resumo"]["fases"] if f.get("final")][-1]
    reacoes = {float(x["cota"]): float(x["Rk_m"]) for x in final["reacoes"] if x.get("tipo") == "laje"}
    assert [(s.laje, s.z) for s in sug] == [("Térreo", 0.0), ("Subsolo 01", 3.0)]
    for s in sug:
        assert s.trecho == r.trechos[0].nome
        assert s.rk_m == reacoes[s.z]
        assert s.faixa == es.classificar(s.rk_m)            # padrão dos critérios = a tabela do 9505
    # critérios do projeto mudam a faixa: limite da estronca abaixo da maior reação → VH + VL ou fora
    from estructo.modelo import Criterio
    maior = max(abs(s.rk_m) for s in sug)
    proj.criterios = [Criterio("cortinas_estronca_limite", 0.5 * maior),
                      Criterio("cortinas_vh_limite", 0.6 * maior)]
    sug2 = es.sugestoes(ed, c, r, proj)
    assert any(s.faixa == es.ACIMA for s in sug2)


def test_sem_lajes_ou_com_erro_nao_sugere():
    proj, ed, c = _caso(integrado=False)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert es.sugestoes(ed, c, r, proj) == []
    assert es.sugestoes(ed, c, dc.ResultadoCortina(erro="x"), proj) == []
    assert es.sugestoes(ed, c, None, proj) == []


def test_reacao_de_tracao_marcada():
    s = es.SugestaoEstronca("T1", "Térreo", 0.0, -28.3, es.ESTRONCA, "estronca 50×25 cm")
    assert s.tracao and not s.fora_da_tabela
    from estructo_ui.janelas.calculo_cortina import linhas_das_estroncas, SUGESTAO, FORA_DA_TABELA
    from estructo import unidades as un
    un.definir_apresentacao()                                 # perfil TQS: tf na tela
    (linha,) = linhas_das_estroncas([s])
    assert linha[:4] == ("T1", "Térreo", "z = 0,00 m", "-2,89 tf/m (tração)")      # 28,3/9,80665
    assert linha[4] == "estronca 50×25 cm tracionada: prever a ligação à cortina"
    assert linha[5] == SUGESTAO and "a laje puxa a cortina" in linha[6]
    (fora,) = linhas_das_estroncas([es.SugestaoEstronca("T1", "S1", 3.0, 400.0, es.ACIMA, "x")])
    assert fora[5] == FORA_DA_TABELA and fora[3] == "40,79 tf/m"                                      # 400/9,80665


def test_janela_mostra_a_tabela_so_com_lajes(qtbot):
    from estructo_ui.janelas.calculo_cortina import JanelaCalculoCortina
    proj, ed, c = _caso()
    j = JanelaCalculoCortina(proj, ed, ed.pavimentos[3].id, c)
    qtbot.addWidget(j)
    assert j.tabela_estroncas.rowCount() == 2 and not j.tabela_estroncas.isHidden()
    assert [j.tabela_estroncas.item(i, 1).text() for i in range(2)] == ["Térreo", "Subsolo 01"]
    c.integrado = False
    j.calcular()
    assert j.tabela_estroncas.rowCount() == 0 and j.tabela_estroncas.isHidden()


def test_janela_abre_com_limites_invertidos(qtbot):
    """Revisão RV FR.9 (C1): limite da VH abaixo do da estronca nos critérios não derruba a janela."""
    from estructo.modelo import Criterio
    from estructo_ui.janelas.calculo_cortina import JanelaCalculoCortina
    proj, ed, c = _caso()
    proj.criterios = [Criterio("cortinas_estronca_limite", 400.0), Criterio("cortinas_vh_limite", 300.0)]
    j = JanelaCalculoCortina(proj, ed, ed.pavimentos[3].id, c)
    qtbot.addWidget(j)
    assert j.tabela_estroncas.rowCount() == 2
