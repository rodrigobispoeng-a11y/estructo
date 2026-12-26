"""MET.14k: a viga em assento e a viga por cima do apoio no detalhe em DXF e na calculadora. O cálculo é conferido em test_ligacao_assento_met14k.py."""
from __future__ import annotations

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
from estructo_ui.janelas import vista_ligacao as vl

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR, APOIO = (lt.Barra(n, se.secao(p), ACO) for n, p in (("Viga", "W 310 × 38,7"), ("Pilar", "W 250 × 73,0"), ("Viga de apoio", "W 410 × 60,0")))


def _p(tipo: str, apoio: str, **k) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, APOIO if apoio == lt.NA_MESA_DA_VIGA else PILAR, apoio=apoio, assento=ass.Assento(**k))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    return p


def _documento(p: lt.Parametros):
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    return de.documento(lm.Resultado(lt.montar(p), np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))


def _textos(p: lt.Parametros) -> list[str]:
    return [o.anotacao.texto for o in _documento(p).objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


# ------------------------------------------------------------------------------------------------ detalhe
def test_a_cantoneira_sai_pelas_abas_e_o_comprimento():
    """Assento de 127 × 127 × 16 com 210 mm e trava de 76,2 × 76,2 × 6,3; as abas têm a quina na mesma direção."""
    t = _textos(_p(lt.ASSENTO, lt.MESA))
    assert "P1 - L 127x127x16x210" in t and any(x.startswith("P2 - L 76,2x76,2x6,3x") for x in t), t
    assert not any("na frente" in x or "atrás" in x for x in t)


def test_o_peso_da_cantoneira_conta_a_quina_uma_vez():
    """(127 + 127 − 16) · 16 · 210 mm³ · 7850 kg/m³ = 6,28 kg."""
    p1 = de.posicoes(lt.montar(_p(lt.ASSENTO, lt.MESA)))[0]
    assert p1.peso == pytest.approx((127 + 127 - 16) * 16 * 210 * 7850e-9, rel=0.002)


def test_os_quatro_enrijecedores_da_viga_sao_uma_posicao_so():
    q = next(q for q in de.posicoes(lt.montar(_p(lt.SOBRE, lt.NO_TOPO, enrijecedor=1.0))) if q.nome.startswith(ass.DA_VIGA))
    assert (q.nome, q.n) == (ass.DA_VIGA, 4)


@pytest.mark.parametrize("apoio", [lt.NO_TOPO, lt.NA_MESA_DA_VIGA])
def test_o_corte_nao_abre_a_alma_do_apoio(apoio):
    """O plano passa logo depois dos parafusos: a seção cortada do apoio é a das mesas ou nenhuma, nunca a alma inteira."""
    g = lt.montar(_p(lt.SOBRE, apoio))
    v = de.projetar(de._plano_do_corte(g)[0], de.solidos(g))
    alma = APOIO.secao.h if apoio == lt.NA_MESA_DA_VIGA else PILAR.secao.h
    assert all(a.area < 0.5 * alma * (a.bounds[2] - a.bounds[0]) for a in v.cortadas if a.bounds[3] < -VIGA.secao.h / 2 - 1e-3 and a.bounds[2] - a.bounds[0] > 0.3)


# ------------------------------------------------------------------------------------------------ calculadora
@pytest.fixture()
def janela(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.deleteLater()


def _por(c, w, dado) -> None:
    w.setCurrentIndex(w.findData(dado))
    assert w.currentData() == dado


@pytest.mark.parametrize("tipo, apoio", [(lt.ASSENTO, lt.MESA), (lt.ASSENTO, lt.ALMA), (lt.SOBRE, lt.NO_TOPO), (lt.SOBRE, lt.NA_MESA_DA_VIGA)])
def test_a_tela_devolve_as_medidas_sugeridas(janela, tipo, apoio):
    _por(janela, janela.tipo, tipo)
    _por(janela, janela.apoio, apoio)
    p = janela.dados()
    q = lt.sugerir(tipo, p.viga, p.pilar, apoio=apoio, assento=ass.Assento())
    assert (p.furos.posicoes, p.furos_mesa.posicoes) == (q.furos.posicoes, q.furos_mesa.posicoes)
    assert p.assento.projecao == pytest.approx(q.assento.projecao) and p.t_chapa == pytest.approx(q.t_chapa) and p.folga == q.folga
    assert janela.atualizar_previa(), janela.erro.text()


@pytest.mark.parametrize("como", list(ass.COMO))
def test_cada_assento_mostra_os_campos_dele(janela, como):
    _por(janela, janela.tipo, lt.ASSENTO)
    _por(janela, janela.assento.como, como)
    form = janela.secoes[ca.ASSENTO].layout_conteudo.itemAt(0).layout()
    assert form.isRowVisible(janela.assento.nervura) is (como == ass.CONSOLE)
    assert form.isRowVisible(janela.assento.no_pilar) is (como == ass.CANTONEIRA)
    assert (cj.SOLDAS in janela._itens) is (como != ass.CANTONEIRA)
    assert janela.atualizar_previa(), janela.erro.text()


def test_a_viga_que_segue_ganha_as_colunas_do_outro_lado(janela):
    _por(janela, janela.tipo, lt.SOBRE)
    assert janela._nomes_dos_esforcos()[-3:] == list(ass.DO_OUTRO_LADO)
    assert janela.casos.columnCount() == 10
    casos = janela._casos()["ELU 1"]
    assert casos[2] == pytest.approx(casos[7]) and casos[4] == pytest.approx(casos[8])
    janela.assento.segue.setChecked(False)
    assert janela.casos.columnCount() == 7 and len(janela._casos()["ELU 1"]) == 6
    _por(janela, janela.tipo, lt.TOPO)
    assert janela.casos.columnCount() == 7


def test_as_escolhas_ficam_quando_se_sugere_de_novo(janela):
    _por(janela, janela.tipo, lt.ASSENTO)
    _por(janela, janela.assento.como, ass.CONSOLE)
    _por(janela, janela.assento.nervuras, 2)
    _por(janela, janela.assento.trava, ass.SEM)
    janela.viga.setCurrentText("W 410 × 60,0")
    q = janela.dados().assento
    assert (q.como, q.nervuras, q.trava) == (ass.CONSOLE, 2, ass.SEM)


def test_a_trava_volta_depois_de_passar_pela_viga_sobre_o_apoio(janela):
    _por(janela, janela.tipo, lt.ASSENTO)
    _por(janela, janela.assento.trava, ass.PARAFUSADA)
    _por(janela, janela.tipo, lt.SOBRE)
    _por(janela, janela.tipo, lt.ASSENTO)
    assert janela.dados().assento.trava == ass.PARAFUSADA


@pytest.mark.parametrize("p", [_p(lt.ASSENTO, lt.MESA, como=ass.CONSOLE, nervuras=2, enrijecedor=1.0), _p(lt.ASSENTO, lt.ALMA, soldada=True, trava=ass.SOLDADA),
                               _p(lt.SOBRE, lt.NO_TOPO, girado=True, segue=False), _p(lt.SOBRE, lt.NA_MESA_DA_VIGA, calco=True)], ids=("console", "alma", "topo", "viga"))
def test_a_ligacao_guardada_abre_igual(janela, p):
    if p.tipo == lt.SOBRE and p.assento.segue:
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0, 0.0, -45.0, 20.0)}
    janela.abrir_dados(p, 5.0, 6.0)
    q = janela.dados()
    assert q.casos == p.casos and q.apoio == p.apoio
    for campo in vars(p.assento):
        a, b = getattr(q.assento, campo), getattr(p.assento, campo)
        assert a == pytest.approx(b, abs=0.51) if isinstance(b, float) else a == b, campo
    g, h = lt.montar(p), lt.montar(q)
    assert [x.nome for x in g.pecas] == [x.nome for x in h.pecas] and [s.nome for s in g.soldas] == [s.nome for s in h.soldas]
    assert gd.ler(gd.guardar(q)).assento == q.assento


def test_o_clique_no_3d_abre_o_item_da_peca(janela):
    _por(janela, janela.tipo, lt.ASSENTO)
    janela.assento.enrijecedor.setValue(8)
    assert janela.atualizar_previa(), janela.erro.text()
    for nome, item in ((f"{ass.NA_VIGA}, assento", ca.ASSENTO), (f"{ass.NO_PILAR}, trava", ca.TRAVA), (f"{ass.DA_VIGA} esq.", ca.DA_VIGA), ("Viga alma", cj.VIGA)):
        janela.escolher(vl.CHAPAS, nome)
        assert janela.item == item, nome


def test_o_resultado_avisa_do_ponto_de_apoio_e_da_falta_de_trava(janela):
    _por(janela, janela.tipo, lt.ASSENTO)
    _por(janela, janela.assento.trava, ass.SEM)
    assert janela.calcular(), janela.erro.text()
    notas = " ".join(t for _, t in janela._notas)
    assert "68 mm além da face do pilar" in notas and ca.NOTA_SEM_TRAVA in notas


def test_por_cima_do_apoio_nao_ha_aba_de_rigidez(janela):
    _por(janela, janela.tipo, lt.SOBRE)
    assert not janela.abas.isTabVisible(janela.abas.indexOf(janela.pagina_rigidez))


def test_os_esforcos_do_outro_lado_voltam_com_a_viga_que_segue(janela):
    _por(janela, janela.tipo, lt.SOBRE)
    janela.assento.segue.setChecked(True)
    janela.casos.item(0, 8).setText("-10")
    antes = janela.dados().casos
    janela.assento.segue.setChecked(False)
    assert janela.casos.columnCount() == 7
    janela.assento.segue.setChecked(True)
    assert janela.dados().casos == antes
    _por(janela, janela.tipo, lt.TOPO)
    _por(janela, janela.tipo, lt.SOBRE)
    assert janela.dados().casos == antes
