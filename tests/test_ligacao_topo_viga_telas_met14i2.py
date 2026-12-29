"""MET.14i2: a chapa de topo em outra viga e as duas vigas com chapas de topo em cima do pilar, no ajuste automático, no detalhe em DXF e na calculadora. O cálculo é
conferido em test_ligacao_topo_viga_met14i2.py."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_assento as ca
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import calculadora_ligacao_topo_viga as ct

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, APOIO, PILAR = (lt.Barra(n, se.secao(s), ACO) for n, s in (("Viga", "W 310 × 38,7"), ("Viga de apoio", "W 410 × 60,0"), ("Pilar", "W 250 × 73,0")))


def _na_viga(como: str) -> lt.Parametros:
    p = lt.sugerir(lt.TOPO, VIGA, APOIO, apoio=lt.VIGA, na_viga=tv.NaViga(como))
    p.casos = {"ELU 1": (0.0, 0.0, -40.0, 0.0, 20.0, 0.0)}
    return p


def _sobre_o_pilar(**k) -> lt.Parametros:
    p = lt.sugerir(lt.SOBRE, VIGA, PILAR, apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, chapas=True, **k))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 30.0, 0.0, 0.0, -60.0, 30.0)}
    return p


def _textos(p: lt.Parametros) -> list[str]:
    g = lt.montar(p)
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


# --- ajuste automático
def test_perna_maior_empurra_a_chapa_de_compensacao():
    """O cordão de cima da chapa de compensação cabe entre ela e a borda do recorte: perna de 18 mm pede recuo de 20, o múltiplo de 5 que a recebe."""
    a = aj._Ajustador(_na_viga(tv.COMPENSADA))
    assert a.p.na_viga.recuo == 15.0
    a._por("na_viga.solda", 18 / math.sqrt(2), "teste")
    assert a.p.na_viga.recuo == 20.0
    assert [m.o_que for m in a.mudancas()] == ["Perna da solda das chapas de compensação", "Recuo das chapas de compensação"]


@pytest.mark.parametrize("p, donos", [
    (_na_viga(tv.COMPENSADA), {"na_viga.t", "na_viga.solda", "t_chapa"}), (_na_viga(tv.FRONTAL), {"na_viga.t", "na_viga.nervura", "na_viga.solda", "t_chapa"}),
    (_sobre_o_pilar(), {"assento.t_topo", "assento.t_pe", "assento.nervura", "t_chapa"})], ids=("compensada", "frontal", "sobre o pilar"))
def test_o_ajuste_conhece_cada_chapa_nova(p, donos):
    """Toda chapa e toda solda da ligação tem uma medida que o ajuste muda."""
    pecas, soldas = aj._Ajustador(p)._donos()
    g = lt.montar(p)
    assert donos <= {v[1] if isinstance(v, tuple) else v for v in (*pecas.values(), *soldas.values())}
    assert {q.nome for q in g.pecas if q.grupo == lm.CHAPA} <= set(pecas) and {s.nome for s in g.soldas} <= set(soldas)


def test_a_perna_para_onde_a_ligacao_ainda_se_monta():
    """Pedindo 25 mm: na chapa de compensação os parafusos junto dela limitam a perna, e em cima do pilar a sobra acompanha."""
    for p, campo in ((_na_viga(tv.COMPENSADA), "na_viga.solda"), (_sobre_o_pilar(), "solda_mesa")):
        a = aj._Ajustador(p)
        g = lt.montar(a.p)
        s = next(s for s in g.soldas if a._donos()[1].get(s.nome) == (0, campo))
        a._perna(campo, 25.0, s, g.peca(s.de), "teste")
        lm.malhar(lt.montar(a.p))
        if campo == "solda_mesa":
            assert a.p.solda_mesa > p.solda_mesa - 1e-9 and a.p.assento.sobra_topo >= a.p.solda_mesa * math.sqrt(2) - 0.05


# --- detalhe em DXF
def test_detalhe_da_chapa_frontal():
    """A chapa frontal repete a furação da chapa de topo, e a nervura vai da alma da viga de apoio à chapa: (178 − 7,7)/2 + 35 = 120,2 mm, com 407 − 2 · 12,8 = 381,4 de altura."""
    t = _textos(_na_viga(tv.FRONTAL))
    assert "Chapa frontal CH 16 x 185 x 340" in t and "Chapa de topo CH 16 x 185 x 340" in t and "Nervura da chapa frontal CH 8 x 120,2 x 381,4" in t


def test_detalhe_da_cumeeira_em_cima_do_pilar():
    """Uma marca serve às duas chapas de topo, aos dois pés e às duas nervuras; os 6 parafusos entre as chapas e os 4 dos pés somam 10. O corte fica a prumo, pela chapa."""
    p = _sobre_o_pilar(inclinacao=-5.7, inclinacao_outra=-5.7)
    g = lt.montar(p)
    qtd = {q.descricao.split(" CH ")[0].split(" ø ")[0]: q.n for q in de.lista_de_materiais(g)}
    assert [qtd[k] for k in ("Tampa do pilar", "Chapa de topo", "Pé", "Nervura do pé", "Parafuso")] == [1, 2, 2, 2, 10]
    assert abs(de._plano_do_corte(g)[0].fundo[2]) < 1e-9 and not de._do_outro_lado(g)


def test_cantos_quase_juntos_da_nervura_inclinada_sao_cotados_cada_um_do_seu_lado():
    """Nervura de 94 mm depois do chanfro sob a viga a 5,7°: a borda de fora desce 94 · tan 5,7° = 9,4 mm, que com os 22,5 do canto de dentro não cabiam na mesma cadeia."""
    p = _sobre_o_pilar(inclinacao=-5.7, inclinacao_outra=-5.7)
    t = _textos(p)
    assert de._mm(0.094 * math.tan(math.radians(5.7))) == "9,4" and "9,4" in t and "13,1" not in t


def test_nervura_do_assento_inclinado_tem_as_duas_alturas():
    """Console de 160 mm com a chapa a 12°: 160 no pilar, 95 · tan 12° = 20,2 acima disso na ponta; de fora, o corte de baixo sobe 150,2 − 0 e a borda tem 30."""
    p = lt.sugerir(lt.ASSENTO, VIGA, PILAR, apoio=lt.MESA, assento=ass.Assento(como=ass.CONSOLE, enrijecedor=1.0, inclinacao=12.0))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    t = _textos(p)
    assert "20,2" in t and "180,2" in t


# --- calculadora
@pytest.fixture
def calc(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.close()


def _por(w, dado) -> None:
    w.setCurrentIndex(w.findData(dado))
    assert w.currentData() == dado


def _na_outra_viga(c, como) -> None:
    _por(c.tipo, lt.TOPO)
    _por(c.apoio, lt.VIGA)
    _por(c.na_viga.como, como)


def _em_cima(c) -> None:
    _por(c.tipo, lt.SOBRE)
    _por(c.apoio, lt.NO_TOPO)
    c.assento.duas.setChecked(True)
    _por(c.assento.pontas, True)


def _visivel(c, secao, w) -> bool:
    return c.secoes[secao].layout_conteudo.itemAt(0).layout().isRowVisible(w)


def test_a_passagem_do_momento_so_aparece_na_chapa_de_topo_em_outra_viga(calc):
    c = calc
    _por(c.tipo, lt.TOPO)
    assert ct.NA_VIGA not in c._itens
    _por(c.apoio, lt.VIGA)
    assert ct.NA_VIGA in c._itens and c.dados().na_viga is None
    _por(c.tipo, lt.CHAPA_SIMPLES)
    assert ct.NA_VIGA not in c._itens and c.dados().na_viga is None


def test_calculadora_monta_os_dois_reforcos_e_volta(calc):
    c, q = calc, calc.na_viga
    for como, peca in ((tv.COMPENSADA, "Chapa de compensação"), (tv.FRONTAL, tv.CHAPA_FRONTAL), (None, "")):
        _na_outra_viga(c, como)
        assert c.atualizar_previa(), c.erro.text()
        nomes = [x.nome for x in c._malha[0].pecas]
        assert any(n.startswith(("Chapa de compensação", tv.CHAPA_FRONTAL)) for n in nomes) is (como is not None) and (not peca or any(n.startswith(peca) for n in nomes))
        assert _visivel(c, ct.NA_VIGA, q.recuo) is (como == tv.COMPENSADA) and _visivel(c, ct.NA_VIGA, q.nervura) is (como == tv.FRONTAL)
        assert _visivel(c, cj.RECORTE, c.recorte_cima) is (como != tv.FRONTAL)          # por fora das mesas do apoio, a viga não tem recorte
        assert (c.dados().recorte_cima > 0) is (como != tv.FRONTAL)


def test_o_caso_de_exemplo_traz_momento_quando_a_ligacao_o_leva(calc):
    _na_outra_viga(calc, tv.FRONTAL)
    assert calc.dados().casos["ELU 1"][4] != 0


def test_calculadora_guarda_e_abre_igual(calc):
    c = calc
    _na_outra_viga(c, tv.FRONTAL)
    c.na_viga.atras.setChecked(True)
    c.na_viga.nervura.setValue(12.5)
    _guarda_e_abre(c, lambda d: d["na_viga"]["nervura"] == 12.5 and d["na_viga"]["atras"])


def test_calculadora_guarda_e_abre_as_duas_com_chapas(calc):
    c = calc
    _em_cima(c)
    c.assento.inclinacao.setValue(-5)
    c.assento.inclinacao_outra.setValue(-8)
    c.assento.t_pe.setValue(19)
    _guarda_e_abre(c, lambda d: d["assento"]["chapas"] and d["assento"]["t_pe"] == 19 and d["assento"]["inclinacao_outra"] == -8 and len(d["furos_mesa"]["posicoes"]) == 6)


def _guarda_e_abre(c, confere) -> None:
    d = gd.guardar(c.dados())
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    outra.abrir_dados(gd.ler(d), 5.0, 5.0)
    assert gd.guardar(outra.dados()) == d and confere(d)
    outra.close()


@pytest.mark.parametrize("de_, para", [(tv.COMPENSADA, tv.FRONTAL), (tv.FRONTAL, tv.COMPENSADA), (tv.FRONTAL, None)])
def test_com_duas_vigas_a_escolha_passa_para_a_outra(calc, de_, para):
    _na_outra_viga(calc, de_)
    calc.dois_lados.setChecked(True)
    _por(calc.na_viga.como, para)
    p = calc.dados()
    assert getattr(p.na_viga, "como", None) == getattr(p.outra.na_viga, "como", None) == para
    assert calc.atualizar_previa(), calc.erro.text()


def test_a_segunda_viga_desliga_a_nervura_de_tras(calc):
    _na_outra_viga(calc, tv.FRONTAL)
    calc.na_viga.atras.setChecked(True)
    assert calc.dados().na_viga.atras
    calc.dois_lados.setChecked(True)
    p = calc.dados()
    assert not p.na_viga.atras and not p.outra.na_viga.atras and calc.atualizar_previa(), calc.erro.text()


def test_as_duas_vigas_com_chapas_em_cima_do_pilar(calc):
    c = calc
    _em_cima(c)
    assert c.atualizar_previa(), c.erro.text()
    assert ca.DE_TOPO in c._itens and _visivel(c, cj.PARAFUSOS, c.mesa_colunas) and not _visivel(c, ca.PASSAGEM, c.assento.entre_vigas)
    assert any(n.nome == ass.PE for n in c._malha[0].pecas)
    _por(c.assento.pontas, False)
    assert c.atualizar_previa(), c.erro.text()
    assert ca.DE_TOPO not in c._itens and not c.dados().assento.chapas and _visivel(c, ca.PASSAGEM, c.assento.entre_vigas)


def test_clique_no_3d_abre_o_item_da_peca():
    da, do = ct.TopoNaViga.da_peca, ca.AssentoDaLigacao.da_peca
    assert {da(n) for n in (tv.CHAPA_FRONTAL, tv.NERVURA, tv.NERVURA_DE_TRAS, "Chapa de compensação de cima, na frente")} == {ct.NA_VIGA} and da("Chapa de topo") == ""
    assert {do(n) for n in (ass.CHAPA_DE_TOPO, ass.PE, ass.NERVURA_DO_PE)} == {ca.DE_TOPO}


def test_memorial_e_notas_contam_as_chapas(calc):
    c = calc
    _na_outra_viga(c, tv.COMPENSADA)
    p = c.dados()
    assert ct.TopoNaViga.descrever(p).startswith("Chapas de compensação de 12,5 mm") and "D-4034" in c.na_viga.notas(p)[0]
    _em_cima(c)
    assert "D-4035" in c.assento.notas(c.dados())[0]
