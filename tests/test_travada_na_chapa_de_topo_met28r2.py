"""MET.28r2 (D-4374): «Travada contra a torção» na viga U com chapa de topo ou soldada."""
from dataclasses import replace

import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from tests.test_viga_u_e_tubo_de_topo_met28m import TR, U8, _p


@pytest.mark.parametrize("tipo", [lt.TOPO, lt.SOLDADA])
def test_a_travada_pede_bem_menos_da_solda(tipo):
    """20 kN no centro de gravidade. Livre, a solda recebe também a torção e o empenamento do resto da viga."""
    maior = lambda t: max(float(v.conferencia.aproveitamento) for v in lm.calcular(lt.montar(replace(_p(U8, tipo), travada=t)), rigidez=False).verificacoes  # noqa: E731
                          if v.conferencia.titulo.startswith("Solda de filete"))
    assert maior(True) < 0.6 * maior(False)


def test_a_travada_nao_esconde_forca_lateral():
    with pytest.raises(lm.LigacaoInvalida, match="desmarque «Travada contra a torção»"):
        lt.montar(_p(U8, forcas=(0.0, 5.0, -20.0, 0.0, 0.0, 0.0), travada=True))


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


@pytest.mark.parametrize("tipo", [lt.TOPO, lt.SOLDADA])
def test_a_opcao_na_calculadora(calc, tipo):
    calc.tipo.setCurrentIndex(calc.tipo.findData(tipo))
    calc.viga.setCurrentText(U8)
    assert not calc.travada.isHidden() and not calc.dados().travada
    calc.travada.setChecked(True)
    extremo = lt.montar(calc.dados()).extremos[-1]
    assert extremo.guia and not extremo.segue
    calc.viga.setCurrentText(TR)
    assert calc.travada.isHidden() and not calc.dados().travada


@pytest.mark.parametrize("travada, texto", [(False, "Sem travamento"), (True, "dada como travada")])
def test_a_nota_diz_quem_leva_a_torcao(calc, travada, texto):
    calc.abrir_dados(_p(U8, travada=travada), 5.0, 5.0)
    assert calc.dados().travada == travada
    calc.calcular()
    assert calc.nota.text().count("Viga em perfil U") == 1 and texto in calc.nota.text()


def _duas(calc, travadas) -> None:
    calc.viga.setCurrentText(U8)
    calc.dois_lados.setChecked(True)
    calc.travada.setChecked(travadas[0])
    calc.trocar_lado(True)
    calc.viga.setCurrentText(U8)
    calc.travada.setChecked(travadas[1])
    calc.trocar_lado(False)


def test_trocar_de_tipo_mantem_o_travamento_das_duas_vigas(calc):
    _duas(calc, (True, True))
    for tipo in (lt.SOLDADA, lt.TOPO, lt.CHAPA_SIMPLES):
        calc.tipo.setCurrentIndex(calc.tipo.findData(tipo))
        p = calc.dados()
        assert (p.travada, p.outra.travada) == (True, True), tipo
    calc.sugerir(manter=False)
    assert calc.dados().outra.travada


def test_a_nota_diz_qual_das_duas_esta_travada(calc):
    _duas(calc, (False, True))
    juntas = "Viga deste lado: sem travamento", "Viga do outro lado: a viga foi dada como travada"
    for no_outro in (False, True):
        calc.trocar_lado(no_outro)
        nota = calc._nota_do_u([calc.travada.isChecked(), calc._la.travada])
        assert all(t in nota for t in juntas) and calc._nota_do_u([True, True]).count("dada como travada") == 1


def test_o_perfil_apagado_da_biblioteca_nao_quebra_a_escolha(calc, monkeypatch):
    from estructo.modelo import perfis_metalicos as pf
    resto = {k: v for k, v in pf.catalogo().items() if k != calc.viga.currentText()}
    monkeypatch.setattr(pf, "catalogo", lambda: resto)
    assert calc._viga_em_u() is False
