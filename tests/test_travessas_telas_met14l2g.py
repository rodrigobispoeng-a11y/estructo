"""MET.14l2g: a calculadora e o detalhe das travessas de perfis duplos. O cálculo é conferido em test_travessas_met14l2c.py."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import unidades as un
from estructo.aco import secoes as se
from estructo.aco import travessas as tr
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aco.materiais import Aco
from estructo.aplicacoes import travessas_desenho as td
from estructo.desenho import dxf_documento
from estructo.modelo import perfis_metalicos as pf
from estructo_ui.janelas import calculadora_travessas as ct

A36 = Aco("ASTM A36", 250.0, 400.0)
U8, W, L2, U2 = 'U 8" × 17,10', "W 200 × 46,1", '2L 3" × 5/16" (6,3 mm)', '2U 4" × 8,04 (6,3 mm)'


def _t(perfil: str = U8, presa: str = tr.PARAFUSADA, largura: float = 300.0, **k) -> tr.Travessas:
    return replace(tr.sugerir(se.secao(perfil), A36, largura, 6.0, presa, casos={"C": tr.Forcas(300.0)}), **k)


def _textos(doc) -> str:
    return "\n".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto")


@pytest.fixture()
def janela(qapp):
    c = ct.CalculadoraTravessas(calcular_ao_abrir=False)
    yield c
    c.deleteLater()


def _por(w, dado) -> None:
    w.setCurrentIndex(w.findData(dado))
    assert w.currentData() == dado


# --- a arruela em cunha -----------------------------------------------------------------------------------------------------
def test_a_arruela_em_cunha_so_entra_na_mesa_inclinada():
    """A mesa do U americano sobe 1 em 6 (16,7 %); a do W é paralela; a soldada não tem porca."""
    u = td.documento(_t(), "TR1")
    assert "Arruela em cunha sob cada porca" in _textos(u) and "Arruela em cunha, 16,7 %" in _textos(u) and "arruela em cunha" in _textos(u)
    for doc in (td.documento(_t(W, largura=600.0), "TR1"), td.documento(_t(presa=tr.SOLDADA), "TR1")):
        assert "cunha" not in _textos(doc)


def test_o_aperto_soma_a_mesa_e_a_cunha():
    """U 8" × 17,10: mesa de 9,5 mm no meio do trecho livre, a (57,4 + 5,59)/2 = 31,5 mm das costas. Parafuso de 15,9 a 25 mm da borda: 32,4 das costas, onde ela tem
    9,5 − (32,4 − 31,5)/6 = 9,35. A arruela em cunha quadrada da ASTM F436 tem 5/16" = 7,94 mm no meio, onde o parafuso passa (é o que a RCSC, Tabela C-2.2, manda somar).
    Com a chapa de 8: 8 + 9,35 + 7,94 = 25,3 mm."""
    t = _t(d=15.9, t=8.0, furos=((25.0, 40.0), (25.0, -40.0)))
    assert td.aperto(t) == pytest.approx(25.3, abs=0.1)
    assert td.aperto(replace(t, alma_por_fora=False, furos=((32.4, 40.0), (32.4, -40.0)))) == pytest.approx(25.3, abs=0.1)
    w = _t(W, largura=600.0, d=15.9, t=12.5)
    # o do U 8" das capturas: 8 + 9,35 + 7,94 + porca e ponta de 1" = 50,7 mm, e 2" são 50,8; com 3/4" a 30 mm da borda (27,4 das costas), a mesa tem 10,2: 51,5, e pede 2 1/4"
    assert td.parafuso(_t(d=19.0, t=8.0, furos=((30.0, 40.0), (30.0, -40.0)))) == 'ASTM A325 ø 3/4" x 2 1/4"'
    assert td.aperto(w) == pytest.approx(12.5 + 11.0 + 4.0, abs=0.05)                              # chapa, mesa de 11 e arruela plana de 4


# --- o detalhe ----------------------------------------------------------------------------------------------------------------
def test_a_lista_conta_as_duas_mesas_e_as_duas_pontas():
    """6 m a cada 0,60: 10 trechos, 11 travessas em cada mesa, 22 ao todo, com 2 × n furos cada. Peso de cada uma: 7850 kg/m³."""
    t = _t(passo=0.6)
    chapa, parafusos, cunhas = td.materiais(t)
    n = len(t.furos)
    assert (chapa.n, parafusos.n, cunhas.n) == (22, 44 * n, 44 * n)
    assert chapa.peso == pytest.approx(22 * 7850 * (t.vao + 2 * t.sobrepoe) * t.altura * t.t * 1e-9)
    e = tr.Espacadoras(se.secao(L2), A36, 3.0, 0.6, 12.7)
    assert [x.n for x in td.materiais_das_espacadoras(e)] == [4, 4]                                # as das pontas são da ligação de lá


def test_os_furos_da_mesa_e_da_travessa_coincidem():
    t = _t()
    chapa, mesa = td._folhas(t)
    b = t.perfil.b
    da_mesa = {round(b - y, 6) for _, y, _ in mesa.furos}                                          # da borda do lado do vão
    meio = chapa.largura / 2
    assert da_mesa == {round(abs(x - meio) - t.vao / 2000, 6) for x, _, _ in chapa.furos}
    assert len(chapa.furos) == 2 * len(mesa.furos) == 2 * len(t.furos)


@pytest.mark.parametrize("p", [_t(), _t(presa=tr.SOLDADA), _t(alma_por_fora=False), _t(W, largura=600.0), _t(W, tr.SOLDADA, 600.0),
                               tr.Espacadoras(se.secao(L2), A36, 3.0, 0.6), tr.Espacadoras(se.secao(U2), A36, 3.0, 0.6, 12.7)], ids=range(7))
def test_o_detalhe_grava_em_dxf_e_os_textos_nao_se_encontram(p, tmp_path):
    from shapely.geometry import Polygon

    from estructo.aplicacoes.ligacao_metalica_desenho import _caixa_do_texto
    doc = (td.documento_espacadoras if isinstance(p, tr.Espacadoras) else td.documento)(p, "TR1")
    dxf_documento.exportar(doc, str(tmp_path / "t.dxf"))
    assert (tmp_path / "t.dxf").stat().st_size > 1000 and "TQS" not in _textos(doc)
    m = doc.escala / 100
    caixas: list[tuple[str, Polygon]] = [(a.texto, _caixa_do_texto([v / m for v in a.pontos[0]], a.texto, a.altura_texto / 10, a.angulo * 57.29578))
                                         for o in doc.objetos if (a := o.anotacao) is not None and a.tipo == "Texto"]
    juntos = [(a, b) for i, (a, p1) in enumerate(caixas) for b, p2 in caixas[:i] if p1.intersection(p2).area > 1e-3]
    assert juntos == []


def test_a_chapa_soldada_passa_da_aba():
    """Perna de 5 mm e mais 3 de cada lado: 76,2 + 16 = 92,2 mm. Parafusada, fica rente."""
    e = tr.Espacadoras(se.secao(L2), A36, 3.0, 0.6, perna=5.0)
    assert e.altura == pytest.approx(92.2) and replace(e, parafuso=12.7).altura == pytest.approx(76.2)


@pytest.mark.parametrize("por_fora", (True, False))
def test_a_arruela_em_cunha_e_a_de_catalogo_e_se_apara_na_alma(por_fora):
    """Lado de 1 3/4" = 44,45 mm e 1 em 6: a 22,2 mm do centro, na ponta da mesa, tem 7,94 + 22,2/6 = 11,64 mm. Do lado da alma, a curva do U começa antes do meio lado e ela se apara,
    a não menos de 7/8 do diâmetro do centro (16,7 mm com 3/4")."""
    t = _t(d=19.0, alma_por_fora=por_fora, furos=tuple((30.0 if por_fora else 27.4, y) for y in (40.0, -40.0)))
    corpo = td._corpos(t)[0]
    x = 27.4 if por_fora else 30.0
    esq, dir_, assenta = td._arruela(t, corpo, x)
    alma, ponta = (esq, dir_) if por_fora else (dir_, esq)
    assert abs(ponta[0] - x) == pytest.approx(22.2, abs=0.05) and 16.7 <= abs(alma[0] - x) + 0.05 < 22.2
    if por_fora:
        assert assenta - ponta[1] == pytest.approx(11.64, abs=0.05)
    assert assenta - alma[1] < 7.94 and "Aparar a arruela" in _textos(td.documento(t, "TR1"))


def test_o_memorial_leva_a_figura(janela):
    from estructo_ui.exportar_calculadora import FIGURAS
    assert type(janela.croqui).__name__ in FIGURAS


def test_a_perna_sugerida_passa_na_propria_conta(janela):
    """2U 4" × 8,04: alma de 4,67 mm, e a borda de chapa abaixo de 6,35 aceita perna até a espessura: 4 mm inteiros."""
    _por(janela.tipo, ct.ENCOSTADOS)
    _por(janela.presa, tr.SOLDADA)
    janela.perfil.setCurrentText(U2)
    assert janela.perna.value() == 4.0


def test_coluna_repetida_e_nome_de_caso(janela):
    _por(janela.presa, tr.PARAFUSADA)
    janela.colunas.setText("30; 30")
    assert not janela.calcular() and "duas colunas" in janela.erro.text()
    janela.novo_caso.click()
    janela.casos.removeRow(0)
    janela.novo_caso.click()
    assert sorted(janela.casos.item(i, 0).text() for i in range(2)) == ["ELU 1", "ELU 2"]


def test_as_chapas_juntam_os_casos():
    s = se.secao(L2)
    e = tr.Espacadoras(s, A36, 3.0, 0.75, casos={"A": tr.Forcas(150.0), "B": tr.Forcas(50.0, 0.0, 3.0)})
    r = tr.verificar_espacadoras(e)
    assert dict(r.forcas) == {"A": tr.na_espacadora(s, A36, 3.0, 0.75, 150.0)[0], "B": tr.na_espacadora(s, A36, 3.0, 0.75, 50.0, 3.0)[0]}
    assert {c for _, c, _ in r.verificacoes} == {"A", "B", ""} and r.ok
    with pytest.raises(LigacaoInvalida, match="um caso"):
        tr.verificar_espacadoras(replace(e, casos={}))


# --- a tela ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("presa", [tr.SOLDADA, tr.PARAFUSADA])
@pytest.mark.parametrize("perfil", [U8, W])
def test_a_tela_calcula_o_que_mostra(janela, perfil, presa):
    janela.perfil.setCurrentText(perfil)
    _por(janela.presa, presa)
    p = janela.dados()
    esperada = tr.sugerir(se.secao(perfil), p.aco, janela.largura.value(), 6.0, presa, casos=p.casos)
    assert (p.altura, p.t, p.presa) == (esperada.altura, esperada.t, presa) and p.passo == pytest.approx(esperada.passo)
    assert p.sobrepoe == pytest.approx(esperada.sobrepoe, abs=0.01)
    if presa == tr.PARAFUSADA:
        assert p.d == esperada.d and sum(map(list, sorted(p.furos)), []) == pytest.approx(sum(map(list, sorted(esperada.furos)), []))
    assert p.casos["ELU 1"].n == pytest.approx(300.0, rel=1e-3)
    assert janela.calcular(), janela.erro.text()
    r = tr.verificar(p)
    assert janela.resultado.ok is r.ok and janela.verificacoes.rowCount() == len({(o, c.titulo) for o, _, c in r.verificacoes})
    assert janela.forcas.item(0, 5).text() == f"{un.formatar_numero(un.de_interna(r.casos[0].travessa, 'forca', janela.u_f), 2)} {janela.u_f}"


def test_a_conta_acompanha_o_calculo_novo(janela):
    """A primeira linha continua escolhida; a conta dela tem de ser a do cálculo novo."""
    assert janela.calcular()
    antes = [janela.conta.item(i, 1).text() for i in range(janela.conta.rowCount())]
    janela.comprimento.setValue(8.0)
    assert janela.calcular()
    assert [janela.conta.item(i, 1).text() for i in range(janela.conta.rowCount())] != antes


def test_cada_tipo_mostra_os_campos_dele(janela):
    ve = lambda s, w: janela.secoes[s].layout_conteudo.itemAt(0).layout().isRowVisible(w)  # noqa: E731
    assert ve("Barra", janela.posicao) and ve("Ligação", janela.perna) and not ve("Ligação", janela.colunas)
    janela.perfil.setCurrentText(W)
    assert not ve("Barra", janela.posicao) and janela.aco.currentData().nome == "ASTM A572 Gr. 50"
    _por(janela.presa, tr.PARAFUSADA)
    assert ve("Ligação", janela.colunas) and not ve("Ligação", janela.perna) and not ve("Ligação", janela.protendido)
    _por(janela.tipo, ct.ENCOSTADOS)
    assert not ve("Barra", janela.largura) and ve("Ligação", janela.protendido) and janela.casos.isColumnHidden(2)
    _por(janela.protendido, False)
    assert janela.dados().protendido is False and janela.calcular(), janela.erro.text()
    assert janela.forcas.rowCount() == 1 and janela.documentos_do_detalhe()
    _por(janela.tipo, ct.AFASTADOS)
    assert janela.protendido.currentData() is True and janela.calcular(), janela.erro.text()


def test_o_que_se_digitou_nos_casos_fica(janela):
    janela.casos.item(0, 1).setText("12")
    _por(janela.tipo, ct.ENCOSTADOS)
    assert janela.casos.item(0, 1).text() == "12" and janela.comprimento.value() == 6.0


def test_o_erro_apaga_o_resultado(janela):
    assert janela.calcular()
    janela.altura.setValue(900.0)
    assert not janela.calcular() and "umas sobre as outras" in janela.erro.text()
    assert janela.resultado is None and not janela.verificacoes.rowCount() and not janela.conta.rowCount() and janela.croqui.documento is None


def test_so_entram_os_perfis_que_a_conta_aceita(janela):
    todos = pf.catalogo()
    nomes = {t: {janela.perfil.itemText(i) for i in range(janela.perfil.count())} for t in (ct.AFASTADOS, ct.ENCOSTADOS) if _por(janela.tipo, t) is None}
    assert U8 in nomes[ct.AFASTADOS] and W in nomes[ct.AFASTADOS] and not any(todos[n].forma == "U" and todos[n].familia != pf.U_LAMINADO for n in nomes[ct.AFASTADOS])
    assert {todos[n].forma for n in nomes[ct.ENCOSTADOS]} == {"2L", "2UC"}


def test_o_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.travessas")
    j.registro.executar("calculadora.travessas")
    qtbot.waitUntil(lambda: j._calculadora_travessas.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_travessas)
    assert j._calculadora_travessas.resultado.ok
