"""MET.9h: a telha como travamento das terças do edifício metálico (D-3321).

Oráculo: a mesma terça na calculadora, onde a mesa contida e o Anexo F foram conferidos na MET.9 e na MET.9b, com esforços de outro caminho."""
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import relatorio as rl
from estructo.aco import terca_continua as tc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.criterios.catalogo.metalicas import SEM_TELHA, TELHA_COM_ANEXO_F, TELHA_NA_MESA
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _por, _superiores, _tesoura
from tests.test_terca_continua_edificio_met9g import CF, UE, UE_ALTO, _criterio, _de, _sobre_postes, _verificar

ANEXO_F = "Sucção sob a telha (Anexo F)"


def _calculadora(telha, vaos, q, perfil=UE_ALTO):
    campos = dict(perfil=perfil, aco=CF, vao=vaos[0], permanente=bc.Carga(q=q), variavel=bc.Carga(), vento=bc.Carga(), mesa_contida=telha != SEM_TELHA, limite_flecha=250.0,
                  succao_na_telha=telha == TELHA_COM_ANEXO_F, travamentos=0)
    s = bc.secao_da_barra(perfil)
    if len(vaos) == 1:
        return bc.calcular(bc.DadosBarra(esquema=bc.BIAPOIADA, **campos))
    return tc.calcular(bc.DadosBarra(esquema=bc.CONTINUA, numero_vaos=len(vaos), transpasses=(0.6,) * 3, parafuso_diametro=0.0127, **campos), s, aco(CF))


@pytest.mark.parametrize("telha", [SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F])
@pytest.mark.parametrize("q", [0.60, -0.60])
@pytest.mark.parametrize("vaos", [(6.0,), (6.0, 6.0), (6.0, 6.0, 6.0)])
def test_igual_a_calculadora(vaos, q, telha):
    """Momento no plano da alma: a mesma resistência, o mesmo modo e o mesmo aproveitamento, na carga para baixo e na sucção."""
    p, e, _t = _sobre_postes(vaos, permanente=q, perfil=UE_ALTO)
    _criterio(p, "metalicas_telha_nas_tercas", telha)
    achado = _de(_verificar(p, e)["T1"], bc.MX if len(vaos) > 1 else ve.MX)
    certo = _de(_calculadora(telha, vaos, q), bc.MX)
    assert achado.modo == certo.modo
    # o Cb do edifício é arredondado para baixo de 0,05 em 0,05: até 5 % a favor da segurança, mais 1 % do recalque dos postes
    assert 0.98 <= achado.aproveitamento / certo.aproveitamento <= 1.06


def test_o_que_cada_opcao_alivia():
    """Carga para baixo: a mesa de cima presa alivia. Sucção: só o Anexo F alivia."""
    def mx(q, telha):
        p, e, _t = _sobre_postes((6.0,), permanente=q, perfil=UE_ALTO)
        _criterio(p, "metalicas_telha_nas_tercas", telha)
        return _de(_verificar(p, e)["T1"], ve.MX)
    baixo, cima = ([mx(q, t) for t in (SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F)] for q in (0.6, -0.6))
    assert baixo[1].resistente > 1.2 * baixo[0].resistente and baixo[2].resistente == baixo[1].resistente
    assert cima[1].resistente == cima[0].resistente and cima[2].resistente > cima[0].resistente and cima[2].modo == ANEXO_F


def test_fora_do_anexo_segue_pela_flambagem_lateral_com_o_motivo():
    """Ue 200 × 75: bw/bf de 2,67, abaixo de 2,8 (F.1-d)."""
    for vaos in ((6.0,), (6.0, 6.0)):
        p, e, _t = _sobre_postes(vaos, permanente=-0.6, perfil=UE)
        _criterio(p, "metalicas_telha_nas_tercas", TELHA_COM_ANEXO_F)
        q = _verificar(p, e)["T1"]
        assert _de(q, ve.MX).modo != ANEXO_F and any("bw/bf" in a for a in q.avisos)


def test_perfil_corrido_e_balanco_ficam_sem_o_anexo():
    p, e, t = _sobre_postes((6.0, 6.0), permanente=-0.6, perfil=UE_ALTO, transpasses=())
    _criterio(p, "metalicas_telha_nas_tercas", TELHA_COM_ANEXO_F)
    vao = _verificar(p, e)["T1 vão 1"]
    assert _de(vao, ve.MX).modo != ANEXO_F and any("biapoiada ou com transpasse" in a for a in vao.avisos)


def test_galpao_as_duas_aguas_e_so_as_tercas():
    """Na macro as terças das duas águas têm a telha em cima; as outras peças não mudam, e o relatório diz o que a telha fez."""
    from tests.test_macros_metalicas_met20d import _galpao
    p, e = _galpao()
    t = _tesoura(e)
    _por(e, cj.TERCAS, base=_superiores(t), perfil=UE_ALTO)
    portico = pdm.portico_resolvido(p, e)
    sem = {q.nome: q for q in ve.verificar(p, e, portico).perfis}
    _criterio(p, "metalicas_telha_nas_tercas", TELHA_NA_MESA)
    com = ve.verificar(p, e, portico)
    for q in com.perfis:
        if q.tipo == "Terça":
            assert any("telha segura" in a for a in q.avisos) and q.aproveitamento <= sem[q.nome].aproveitamento
        else:
            assert q.verificacoes == sem[q.nome].verificacoes
    assert sum(q.tipo == "Terça" for q in com.perfis) == 27
