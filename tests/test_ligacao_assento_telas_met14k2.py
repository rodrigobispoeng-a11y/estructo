"""MET.14k2: as duas vigas no mesmo apoio e a viga inclinada no detalhe em DXF e na calculadora. O cálculo é conferido em test_ligacao_assento_met14k2.py."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_assento as ca
from estructo_ui.janelas import calculadora_ligacao_metalica as cj

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR, APOIO = (lt.Barra(n, se.secao(p), ACO) for n, p in (("Viga", "W 310 × 38,7"), ("Pilar", "W 250 × 73,0"), ("Viga de apoio", "W 410 × 60,0")))


def _p(tipo: str, apoio: str, **k) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, APOIO if apoio == lt.NA_MESA_DA_VIGA else PILAR, apoio=apoio, assento=ass.Assento(**k))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    return p


def _textos(p: lt.Parametros) -> list[str]:
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(lt.montar(p), np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


# ------------------------------------------------------------------------------------------------ detalhe
def test_as_duas_vigas_iguais_ficam_com_um_corte_so():
    t = _textos(_p(lt.SOBRE, lt.NO_TOPO, duas=True, enrijecedor=1.0, entre_vigas=14.0))
    assert "CORTE A-A" in t and "CORTE B-B" not in t
    assert t.count("14") == 1 and t.count("W 310x38,7") == 2       # a folga entre elas uma vez só, e o perfil nas duas
    assert sum(x.startswith("2x ASTM") for x in t) == 1 and not any(x.startswith("4x ASTM") for x in t)


@pytest.mark.parametrize("graus", [0.0, 10.0])
def test_vigas_diferentes_ganham_o_corte_da_outra(graus):
    """Cada corte com a altura da viga dele, a tampa de 16 mm e os dois parafusos daquele lado: 310 + 16 e 258 + 16."""
    t = _textos(_p(lt.SOBRE, lt.NO_TOPO, duas=True, outra="W 250 × 32,7", inclinacao=graus))
    assert {"CORTE A-A", "CORTE B-B", "310", "326", "258", "274"} <= set(t)
    assert t.count("16") == 2 and sum(x.startswith("2x ASTM") for x in t) == 2
    assert any(x.startswith("W 250x32,7") for x in t)


@pytest.mark.parametrize("tipo, apoio, escolhas, t_chapa", [(lt.ASSENTO, lt.MESA, {"como": ass.CONSOLE}, "12,5"), (lt.ASSENTO, lt.MESA, {"como": ass.CHAPA}, "37,5"), (lt.SOBRE, lt.NO_TOPO, {}, "16")])
@pytest.mark.parametrize("graus", [-15.0, 12.0])
def test_o_corte_da_viga_inclinada_sai_em_verdadeira_grandeza(tipo, apoio, escolhas, t_chapa, graus):
    """A altura do W 310 é 310 mm no corte em esquadro com ele; a prumo seria 310/cos α."""
    t = _textos(_p(tipo, apoio, inclinacao=graus, **escolhas))
    assert "310" in t and t_chapa in t
    assert any(f"i = {100 * math.tan(math.radians(abs(graus))):.1f} %".replace(".", ",") in x for x in t), t


@pytest.mark.parametrize("graus", [-25.0, 16.0, 25.0])
def test_o_corte_pega_as_duas_mesas_da_viga_que_acaba_a_prumo(graus):
    """Com a ponta a prumo, a mesa de cima de um W 530 começa bem depois da de baixo: o corte espera por ela."""
    p = lt.sugerir(lt.SOBRE, lt.Barra("Viga", se.secao("W 530 × 66,0"), ACO), PILAR, apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, inclinacao=graus))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    assert "525" in _textos(p)


# ------------------------------------------------------------------------------------------------ calculadora
@pytest.fixture()
def janela(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.deleteLater()


def _por(c, w, dado) -> None:
    w.setCurrentIndex(w.findData(dado))
    assert w.currentData() == dado


def _visivel(c, secao, w) -> bool:
    return c.secoes[secao].layout_conteudo.itemAt(0).layout().isRowVisible(w)


def test_as_duas_vigas_mostram_os_campos_delas(janela):
    _por(janela, janela.tipo, lt.SOBRE)
    q = janela.assento
    assert _visivel(janela, ca.PASSAGEM, q.duas) and not _visivel(janela, ca.PASSAGEM, q.outra)
    q.duas.setChecked(True)
    assert _visivel(janela, ca.PASSAGEM, q.outra) and _visivel(janela, ca.PASSAGEM, q.entre_vigas)
    _por(janela, q.outra, "W 250 × 32,7")
    p = janela.dados()
    assert (p.assento.duas, p.assento.outra) == (True, "W 250 × 32,7")
    assert p.casos["ELU 1"][4] == p.casos["ELU 1"][8] == 0          # cada viga acaba ali: não há momento a passar
    assert janela.atualizar_previa(), janela.erro.text()
    q.segue.setChecked(False)
    assert not janela.dados().assento.duas and not _visivel(janela, ca.PASSAGEM, q.duas)


def test_a_viga_inclinada_troca_a_cantoneira_pelo_console(janela):
    """E a cantoneira, escolhida depois, traz a viga de volta à horizontal."""
    _por(janela, janela.tipo, lt.ASSENTO)
    q = janela.assento
    assert q.como.currentData() == ass.CANTONEIRA and _visivel(janela, cj.VIGA, q.inclinacao)
    q.inclinacao.setValue(12)
    assert q.como.currentData() == ass.CONSOLE and not q.trava.isEnabled() and not _visivel(janela, ca.TRAVA, q.trava_aba)
    assert janela.atualizar_previa(), janela.erro.text()
    _por(janela, q.como, ass.CANTONEIRA)
    assert q.inclinacao.value() == 0 and q.trava.isEnabled()
    assert janela.atualizar_previa(), janela.erro.text()


def test_o_caso_de_exemplo_da_viga_inclinada_e_uma_reacao_a_prumo(janela):
    """N·cos α − Vz·sen α = 0 na horizontal, dos dois lados do apoio."""
    _por(janela, janela.tipo, lt.SOBRE)
    _por(janela, janela.apoio, lt.NO_TOPO)
    janela.assento.inclinacao.setValue(15)
    n, _, vz, _, _, _, n_la, vz_la, _ = janela.dados().casos["ELU 1"]
    s, c = math.sin(math.radians(15)), math.cos(math.radians(15))
    assert vz == pytest.approx(-60, abs=0.1) and n * c - vz * s == pytest.approx(0, abs=0.1) and n_la * c + vz_la * s == pytest.approx(0, abs=0.1)


def test_sobre_outra_viga_nao_ha_inclinacao(janela):
    _por(janela, janela.tipo, lt.SOBRE)
    _por(janela, janela.apoio, lt.NO_TOPO)
    janela.assento.inclinacao.setValue(10)
    _por(janela, janela.apoio, lt.NA_MESA_DA_VIGA)
    assert janela.dados().assento.inclinacao == 0 and not _visivel(janela, cj.VIGA, janela.assento.inclinacao)
    assert janela.atualizar_previa(), janela.erro.text()


@pytest.mark.parametrize("p", [_p(lt.SOBRE, lt.NO_TOPO, duas=True, outra="W 250 × 32,7", enrijecedor=1.0), _p(lt.ASSENTO, lt.MESA, como=ass.CONSOLE, inclinacao=-12.0), _p(lt.SOBRE, lt.NA_MESA_DA_VIGA, duas=True)],
                         ids=("duas", "inclinada", "sobre viga"))
def test_a_ligacao_guardada_abre_igual(janela, p):
    if p.tipo == lt.SOBRE:
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0, 0.0, -45.0, 0.0)}
    janela.abrir_dados(p, 5.0, 6.0)
    q = janela.dados()
    assert q.casos == p.casos
    for campo in vars(p.assento):
        a, b = getattr(q.assento, campo), getattr(p.assento, campo)
        assert a == pytest.approx(b, abs=0.51) if isinstance(b, float) else a == b, campo
    assert gd.ler(gd.guardar(q)).assento == q.assento


def test_as_notas_dizem_onde_as_duas_vigas_descarregam(janela):
    """Tampa de 290 e 10 mm entre as pontas: o contato vai de 5 a 145 mm, com o meio a 75 mm do eixo."""
    _por(janela, janela.tipo, lt.SOBRE)
    _por(janela, janela.apoio, lt.NO_TOPO)
    janela.assento.duas.setChecked(True)
    p = janela.dados()
    assert (p.placa_x, p.assento.entre_vigas) == (290, 10)
    assert "a 75 mm do eixo" in " ".join(janela.assento.notas(p))
