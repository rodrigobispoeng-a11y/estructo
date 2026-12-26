"""P.6c8d2: o arranjo do cálculo do muro levado ao detalhamento (P.6c3) e ao documento (P.6c4), D-270.

Oráculo: o T1 do `test_muro_p6c8a` com drenagem eficaz, C30 (fck das fundações do edifício), CAA II, γc = 1,4,
γs = 1,15 (critérios), cobrimento no solo 45 mm (NBR 6118, tabela 7.2, nota das peças junto à fundação) e na face livre
30 mm (tabela 7.2, viga/pilar, CAA II), os mesmos do `test_muro_p6c8b.test_cobrimento_e_fck_do_muro`. O detalhamento
recebe o arranjo do dimensionamento sem mudança: cada posição do P.6c3 sai com o Ø e o espaçamento da família dela.
"""
import pytest

from estructo.aplicacoes import do_modelo as dmo
from estructo.aplicacoes import muro as am
from estructo.fundacoes.muros import central as mc
from tests.test_muro_p6c8a import _caso

FAMILIA = {"fuste_terra_longa": "fuste_aterro", "fuste_livre": "fuste_livre", "fuste_livre_arranque": "fuste_livre",
           "base_inferior": "base_inferior", "base_superior": "base_superior", "dist_fuste_terra": "distribuicao",
           "dist_fuste_livre": "distribuicao", "dist_base_inferior": "distribuicao",
           "dist_base_superior": "distribuicao", "fuste_terra_curta": "fuste_aterro",
           "fuste_terra_arranque": "fuste_aterro", "dente": "dente", "dist_dente": "distribuicao"}


def test_dados_do_muro_com_o_calculo():
    ed, m = _caso(drenagem_eficaz=True)
    r = mc.calcular_muro(None, ed, m)
    d = dmo.dados_do_muro(m, r)
    assert d.arranjo == r.dimensionamento.arranjo and d.arranjo is not r.dimensionamento.arranjo
    assert d.muro == m and d.muro is not m
    assert (d.fck, d.cobrimento_solo, d.cobrimento_livre, d.aco) == (30.0, pytest.approx(0.045), pytest.approx(0.03),
                                                                    "CA-50")
    assert (d.gama_c, d.gama_s) == (1.4, 1.15)
    assert am.validar_dados(d) == []
    (det,) = am.detalhar_muro(d)
    vistos = set()
    for p in det.posicoes:
        fam = getattr(d.arranjo, FAMILIA[p.papel])
        if p.papel.startswith("fuste") and p.espacamento != fam.espacamento:
            # P.4e3c3 (D-387): as verticais vão para o espaçamento do U de cima (≤ o do cálculo), com aviso
            assert p.phi == fam.diametro and p.espacamento < fam.espacamento, p.papel
            assert any("D-387" in a for a in det.avisos)
        else:
            assert (p.phi, p.espacamento) == (fam.diametro, fam.espacamento), p.papel
        vistos.add(p.papel)
    assert {"fuste_terra_longa", "base_inferior", "base_superior"} <= vistos


def test_materiais_sao_os_do_calculo_e_nao_os_do_edificio_atual():
    """O edifício muda depois do cálculo (C20, CAA IV): o detalhamento continua com os materiais do cálculo, coerentes
    com o arranjo (C30, 45/30 mm)."""
    ed, m = _caso(drenagem_eficaz=True)
    r = mc.calcular_muro(None, ed, m)
    ed.fck_fundacoes, ed.caa = 20.0, "IV"
    d = dmo.dados_do_muro(m, r)
    assert (d.fck, d.cobrimento_solo, d.cobrimento_livre) == (30.0, pytest.approx(0.045), pytest.approx(0.03))


def test_cobrimento_e_fck_do_muro_valem():
    ed, m = _caso(drenagem_eficaz=True, cobrimento=0.05, fck=35.0)
    d = dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m))
    assert (d.fck, d.cobrimento_solo) == (35.0, 0.05)


def test_sem_calculo_valido_recusa():
    ed, m = _caso(tensao_admissivel=None)
    with pytest.raises(ValueError, match="cálculo"):
        dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m))
    with pytest.raises(ValueError, match="cálculo"):
        dmo.dados_do_muro(m, None)


def test_documento_grava_o_arranjo_do_calculo():
    ed, m = _caso(drenagem_eficaz=True)
    d = dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m))
    lido = am.de_dict(am.para_dict(d))
    assert lido.arranjo == d.arranjo and lido.fck == d.fck


pytest.importorskip("PySide6")
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_janela_guarda_o_calculo_para_o_detalhamento(janela_planta):
    import math

    from estructo.modelo import comandos as cmd
    from estructo.modelo import muros as mu
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)], tensao_admissivel=200.0,
                 atrito_base=math.radians(30.0), drenagem_eficaz=True,
                 integrado=False)                       # o isolado (o integrado: P.6c9b)
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    m = tipo.muros[0]
    assert janela.dados_do_detalhamento_do_muro(m) is None                  # ainda sem cálculo
    janela._ao_clicar_no_3d(m.id, False)
    jm = janela.calcular_muro_selecionado()
    d = janela.dados_do_detalhamento_do_muro(m)
    assert d is not None and d.arranjo == jm.resultado.dimensionamento.arranjo and d.muro == m
    janela._aplicar_propriedades({"passivo": True})                          # o muro mudou: o arranjo não vale mais
    assert janela.dados_do_detalhamento_do_muro(m) is None
    jm.calcular()                                                            # recalculado: volta a valer
    assert janela.dados_do_detalhamento_do_muro(m) is not None
    ed.caa = "IV"                                   # muda o cobrimento herdado do edifício: o arranjo não vale mais
    assert janela.dados_do_detalhamento_do_muro(m) is None
    jm.close()
