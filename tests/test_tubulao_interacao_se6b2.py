"""SE.6b2: o tubulão nas molas do pórtico e no modelo conjunto.

Caso à mão: fuste 1,00 m, base 2,00 m, 6,00 m de comprimento, base com 1,10 m; volume 6,126106 m³ (SE.6b1), peso 153,153 kN. Pórtico isostático: um
pilar engastado na base e livre no topo, com as forças no topo. A carga no fundo sai do equilíbrio, sem depender das molas."""
import math

import numpy as np
import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_tubuloes as mtb
from estructo.analitico import portico
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import profundas
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_portico_blocos_vizinhos_se3d import furo
from tests.test_portico_molas_dos_blocos_p12e6 import _avisos, _pilar
from tests.test_portico_molas_reacoes_se3e import criterio

PESO = 25.0 * 6.126106


def edificio(modelo=3, dois=False, furos=None, lado=0.40, **medidas):
    """`lado` (m): o pilar quadrado; 20 cm com dois num fuste só. Era 20 cm em todos até a SE.6d, que confere o contato: 100 tf em 20 × 20 esmagam o topo."""
    ed = Edificio("SE6b2", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    pilares = [_pilar(ed, "P1", 0.0, fund)] + ([_pilar(ed, "P2", 0.6, fund)] if dois else [])
    for p in pilares:
        p.lances[0].b = p.lances[0].h = 0.20 if dois else lado
    fund.tubuloes.append(el.Tubulao("T1", origem=(0.3 if dois else 0.0, 0.0), pilares=[p.id for p in pilares], escavacao="Mecânica",
                                    **({"fuste": 1.0, "base": 2.0, "comprimento": 6.0, "altura_base": 1.10} | medidas)))
    fund.sondagens += furos if furos is not None else [furo("SP-01", 3.0, 20)]
    return ed, fund.tubuloes[0], Projeto(edificios=[ed], criterios=[Criterio("portico_molas_dos_blocos", float(modelo), "edifício", ed.id)])


def test_rigidez_vertical_no_vinculo():
    """Base e fuste em série: 1/K = 1/(CRV·πD²/4) + L/(E·A)."""
    ed, t, projeto = edificio()
    s = portico.gerar(projeto, ed)
    [v] = s.vinculos
    d = mtb.dados_do_tubulao(projeto, ed, ed.pavimentos[0], t)
    flex = 1.0 / (d.solo.kv * math.pi) + 6.0 / d.fuste.ea                # base de 2,00 m: área π
    assert dict(v.molas)["UZ"] == pytest.approx(1.0 / flex, rel=1e-6)
    assert v.acopladas and [x[2].id for x in mbl.tubuloes_discretizados(ed, s)] == [t.id] and mbl.apoios_discretizados(ed, s) == []
    assert any("tubulão T1: fundação discretizada" in a for a in _avisos(s))


def test_dois_pilares_num_apoio_so():
    ed, _t, projeto = edificio(dois=True)
    s = portico.gerar(projeto, ed)
    [v] = s.vinculos
    n = s.no(v.no)
    assert (n.x, n.y) == pytest.approx((0.3, 0.0), abs=1e-9) and v.acopladas


@pytest.mark.parametrize("modelo, furos, trecho", [(1, None, "fundação discretizada"), (3, [], "sem sondagem"),
                                                   (3, [furo("SP-01", 3.0, 20, boca=-10.0)], "acima da boca")])
def test_sem_molas_fica_a_base_dos_criterios(modelo, furos, trecho):
    ed, _t, projeto = edificio(modelo, furos=furos)
    s = portico.gerar(projeto, ed)
    assert not s.vinculos[0].acopladas and trecho in " ".join(_avisos(s))


def test_peso_no_fuste():
    """O nó do fundo recalca W/kz; o trecho de cima encurta com meio metro de fuste (o nó da cabeça), q·h²/(2·E·A)."""
    ed, t, projeto = edificio()
    d = mtb.dados_do_tubulao(projeto, ed, ed.pavimentos[0], t)
    w = mtb.recalque_do_peso(d.geometria, d.fuste)
    assert mtb.pesos_dos_nos(d.geometria, [n.z for n in d.fuste.nos]).sum() == pytest.approx(PESO, rel=1e-6)
    assert w[-1] == pytest.approx(PESO / d.fuste.nos[-1].kz, rel=1e-6)
    assert w[0] - w[1] == pytest.approx(25.0 * math.pi / 4.0 / 2.0 / d.fuste.ea, rel=1e-6)
    assert np.all(np.diff(w) < 0.0)


def test_fatores_e_sondagens():
    ed, t, projeto = edificio(furos=[furo("SP-01", 3.0, 10), furo("SP-02", -3.0, 20)])
    d = mtb.dados_do_tubulao(projeto, ed, ed.pavimentos[0], t)
    assert [w for _p, w in d.perfis] == pytest.approx([0.5, 0.5]) and "SP-01" in d.sondagem and "SP-02" in d.sondagem
    um, outro = (profundas.tubulao(p, 1.0, 2.0, p.profundidade(0.0), 6.0) for p, _w in d.perfis)
    assert d.fuste.nos[3].kh == pytest.approx((um.nos[3].kh + outro.nos[3].kh) / 2.0)
    assert d.fuste.nos[-1].kz == pytest.approx((um.nos[-1].kz + outro.nos[-1].kz) / 2.0, rel=1e-6)
    f = mtb.fundacao(d, (0.0, 0.0, 0.0), (2.0, 3.0)).subestrutura.estacas[0].fuste
    assert f.nos[-1].kz == pytest.approx(2.0 * d.fuste.nos[-1].kz) and f.nos[2].kh == pytest.approx(3.0 * d.fuste.nos[2].kh)


# ------------------------------------------------------------------------------------------------ modelo conjunto
def conjunto(forcas, fatores=(), **opcoes):
    ed, t, projeto = edificio(modelo=0, **opcoes)
    for chave, valor in fatores:
        criterio(projeto, ed, chave, valor)
    m = mc.calcular(projeto, ed, resolver(forcas))
    return ed, t, projeto, m


def test_carga_tensao_e_recalque_no_fundo():
    """Carga centrada de 1200 kN: N = 1200 + 153,15; σ = N/(π·2²/4), igual em toda a base; recalque da base = σ/CRV (tubulão sozinho). No ELU1, 1,4
    vez a carga e o peso."""
    _ed, t, _p, m = conjunto({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 200.0)]})
    [e] = m.tubuloes
    assert m.elementos == () and m.fora == () and (e.nome, e.pilares) == ("T1", ("P1",))
    [c] = e.casos
    assert c.combinacao == "CAR1" and c.n == pytest.approx(1200.0 + PESO, rel=1e-6) and c.m == pytest.approx(0.0, abs=1e-6)
    v = c.verificacao
    assert v.tensoes.maxima == pytest.approx((1200.0 + PESO) / math.pi, rel=1e-6) and v.tensoes.comprimida == 1.0
    assert e.recalque == pytest.approx((1200.0 + PESO) / math.pi / e.solo.kv, rel=1e-6)
    assert m.no_fundo(t.id, "ELU1")[0] == pytest.approx(1.4 * (1200.0 + PESO), rel=1e-6)
    normal = m.esforcos(t.id, "CAR1")[0].n
    assert normal[0] == pytest.approx(1200.0 + 25.0 * math.pi / 4.0 / 2.0, rel=1e-6)        # meio metro de fuste acima do meio do 1º trecho
    assert m.recalque_em(t.id, (0.0, 0.0), "CAR1") == pytest.approx(m.esforcos(t.id, "CAR1")[0].recalque[0], rel=1e-9)
    assert e.solo.tensao > 450.0 and e.recalque < 0.025 and e.situacao == "Atende"


def test_momento_no_fundo_pelo_equilibrio():
    """Força de 50 kN no topo do pilar, 3 m acima do topo do tubulão: no fundo, M = 50·(3 + 6) menos o que o solo tira com as molas do fuste."""
    _ed, t, _p, m = conjunto({"PP": [(50.0, 1000.0)], "Variável": [(0.0, 0.0)]})
    e, f = m.esforcos(t.id, "ELU2")[0], m.fuste(t.id, 0)
    solo = sum(n.kh * u * (6.0 - n.z) for n, u in zip(f.nos, e.ux))
    assert abs(m.no_fundo(t.id, "ELU2")[1]) == pytest.approx(50.0 * 9.0 - solo, rel=1e-5)
    assert sum(n.kh * u for n, u in zip(f.nos, e.ux)) == pytest.approx(50.0, rel=1e-6)


def test_base_que_nao_atende():
    ed, _t, projeto, m = conjunto({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 200.0)]}, tensao_admissivel=200.0)
    [e] = m.tubuloes
    assert e.pior.aproveitamento == pytest.approx((1200.0 + PESO) / math.pi / 200.0, rel=1e-6) and "tensão no solo" in e.situacao
    puxado = mc.calcular(projeto, ed, resolver({"PP": [(0.0, -500.0)], "Variável": [(0.0, 0.0)]})).tubuloes[0]
    assert "equilíbrio da base" in puxado.situacao and puxado.nk_min == pytest.approx(PESO - 500.0, rel=1e-6) and puxado.comprimida == 0.0


def test_vento_sobe_a_tensao_admissivel():
    from estructo.fundacoes.interacao import tubuloes_do_conjunto as tc
    ed, t, _p, m = conjunto({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 0.0)]})
    [com] = tc.elementos(ed, m, [(ed.pavimentos[0], t)], m._dados_tubuloes, lambda c: True, {mbl.MINIMO: 1.0})
    assert com.pior.verificacao.admissivel == pytest.approx(1.15 * m.tubuloes[0].pior.verificacao.admissivel)


def test_dois_modelos_de_molas():
    """CRV pela metade no modelo de mínimas: o dobro do recalque; a tensão não muda com a carga centrada."""
    _ed, _t, _p, m = conjunto({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 0.0)]}, fatores=[("portico_molas_vertical_minimo", 0.5)])
    mole, normal = m.tubuloes[0].casos
    assert (mole.modelo, normal.modelo) == (mbl.MINIMO, mbl.MAXIMO)
    assert mole.verificacao.recalque == pytest.approx(2.0 * normal.verificacao.recalque) and mole.n == pytest.approx(normal.n)


def test_armadura_do_fuste():
    """A mínima da Tabela 4 (0,4 % em 3,0 m) com a carga centrada: As ≥ 0,004·π·100²/4 = 31,4 cm². Concreto abaixo de C25: não dimensiona, com o motivo."""
    ed, t, projeto, m = conjunto({"PP": [(5.0, 1000.0)], "Variável": [(0.0, 0.0)]})
    a = m.armadura(t.id, 0)
    assert a.adotada.as_cm2 >= 31.4 and a.adotada.comprimento_m >= 3.0
    t.fck = 20.0
    m = mc.calcular(projeto, ed, resolver({"PP": [(5.0, 1000.0)], "Variável": [(0.0, 0.0)]}))
    assert "C25" in m.sem_armadura[t.id]


def test_tubulao_ao_lado_de_bloco():
    """Os dois no mesmo edifício: cada um na sua lista, com a sua carga."""
    from estructo.fundacoes.blocos.contrato import Estaca
    ed, t, projeto = edificio(modelo=0)
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P2", 8.0, fund)
    fund.blocos.append(el.BlocoEstacas("B1", origem=(8.0, 0.0), altura=0.60, contorno=[(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)],
                                       estacas=[Estaca("E", 0.0, 0.0, 0.40, comprimento=8.5)], pilares=[p.id]))
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 900.0), (0.0, 200.0)], "Variável": [(0.0, 0.0), (0.0, 0.0)]}))
    assert [e.nome for e in m.elementos] == ["B1"] and m.elementos[0].pior.nk_max == pytest.approx(200.0 + 25.0 * 0.60, rel=1e-5)
    assert m.tubuloes[0].nk_max == pytest.approx(900.0 + PESO, rel=1e-5) and m.elemento(t.id) is m.tubuloes[0]


# ------------------------------------------------------------------------------------------------ pórtico com a fundação
def test_visualizador_igual_ao_portico_com_todas_as_barras():
    """O fuste com as molas de cada nó e a de giro da base, resolvido inteiro, dá o mesmo que a condensação; no peso próprio, o que o tubulão pesa
    chega à mola da base."""
    from estructo.fundacoes.interacao import portico_com_fundacao as pf
    from tests.test_portico_com_fundacao_se7c import _perto, direto, montado
    ed, t, projeto = edificio(modelo=0)
    forcas = {"PP": [(0.0, 1000.0)], "Variável": [(40.0, 200.0)]}
    snap, res, _c, _a = montado(ed, projeto, forcas=forcas)
    r = res["Variável"]
    d = direto(snap, r)["Variável"]
    _perto(r.deslocamentos, d.deslocamentos)
    esc = max(abs(v) for f in d.esforcos.values() for v in f)
    assert set(r.esforcos) == set(d.esforcos) and all(r.esforcos[b] == pytest.approx(f, abs=1e-7 * esc) for b, f in d.esforcos.items())
    ultimo = f"ES-{t.id}-0-N{len(mtb.dados_do_tubulao(projeto, ed, ed.pavimentos[0], t).fuste.nos) - 1}"
    assert res["PP"].reacoes[ultimo][2] == pytest.approx(1000.0 + PESO, rel=1e-6)
    assert pf.nomes(ed)[pf.elemento_da_estaca(t, 0)] == "T1" and pf.modelos(projeto, ed) == (mbl.MINIMO,)


# ------------------------------------------------------------------------------------------------ janela e relatório
FORCAS = {"PP": [(20.0, 1000.0)], "Variável": [(0.0, 200.0)]}


def _janela(**medidas):
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas import interacao_solo_estrutura as ise
    app = QApplication.instance() or QApplication([])
    ed, t, projeto = edificio(modelo=0, **medidas)
    j = ise.JanelaInteracao(projeto, ed, configurar=lambda novos: setattr(projeto, "criterios", novos), calcular=lambda: mc.calcular(projeto, ed, resolver(FORCAS)))
    j._app = app
    return ed, t, j


def test_janela_mostra_o_tubulao():
    from estructo import unidades as un
    _ed, _t, j = _janela()
    j.processar()
    [e] = j.modelo.tubuloes
    assert j.fundacoes.isTabVisible(1) and not j.fundacoes.isTabVisible(0) and j._fundacao() is e
    linha = [j.tabela_tubuloes.item(0, c).text() for c in range(j.tabela_tubuloes.columnCount())]
    sigma = un.formatar_numero(un.em_apresentacao(e.pior.verificacao.tensoes.maxima, "pressao"), 2)
    assert linha[:4] == ["T1", "P1", "ø100 / ø200 × 6,0 m", sigma] and linha[-1] == "Atende"
    assert j.tabela_estacas.rowCount() == len(e.casos) and j.tabela_estacas.item(0, 0).text() == "CAR1"
    assert "O tubulão atende" in j.estado.text() and j.tabela_molas.rowCount() == 7
    j.abas.setCurrentWidget(j.aba_armadura)
    assert j.texto_armadura.text().startswith("Fuste do tubulão T1") and j.tabela_armadura.rowCount() > 5
    j.abas.setCurrentWidget(j.aba_tensoes)
    assert sigma in j.texto_tensoes.text() and j.tabela_tensoes.rowCount() == len(e.solo.memoria)
    j.abas.setCurrentIndex(0)
    j.grab()


def test_janela_tubulao_sem_molas_e_tensao_baixa():
    _ed, _t, j = _janela(tensao_admissivel=100.0)
    j.processar()
    assert "O tubulão não atende" in j.estado.text() and "tensão no solo" in j.tabela_tubuloes.item(0, 8).text()
    _ed, _t, j = _janela(furos=[])
    j.processar()
    assert j.tabela_tubuloes.item(0, 8).text() == "Base dos critérios" and "sem sondagem" in j.avisos.text() and j._fundacao() is None


def test_relatorio(tmp_path):
    import pypdfium2
    from estructo.desenho import relatorio_interacao as ri
    ed, _t, projeto, m = conjunto(FORCAS)
    destino = tmp_path / "r.pdf"
    assert ri.gerar_pdf(projeto, ed, m, destino, "24/12/2026") >= 3
    texto = " ".join(" ".join(p.get_textpage().get_text_range() for p in pypdfium2.PdfDocument(str(destino))).split())
    assert "Interação solo-estrutura: tubulões" in texto and "Tubulão T1" in texto and "Base nas combinações características" in texto
    assert "25 mm (tubulões)" in texto and "Armadura do fuste" in texto
    assert "não atende" not in texto.lower()


@pytest.mark.parametrize("tipo, fator", [("sobrecarga", 1.0), ("vento", 1.15)])
def test_admissivel_so_sobe_na_combinacao_com_vento(tipo, fator):
    """NBR 6122:2022, 6.3.2: a tensão admissível informada, 400 kPa, só sobe 15 % quando a combinação tem um caso de vento."""
    from dataclasses import replace
    ed, _t, projeto = edificio(modelo=0, tensao_admissivel=400.0)

    def com_tipo(p, e):
        s, *resto = resolver(FORCAS)(p, e)
        return (replace(s, casos=type(s.casos)(replace(c, tipo=tipo) if c.id == "Variável" else c for c in s.casos)), *resto)
    [e] = mc.calcular(projeto, ed, com_tipo).tubuloes
    assert [c.verificacao.admissivel for c in e.casos] == pytest.approx([400.0 * fator] * len(e.casos))


def test_fuste_excentrico():
    """Fuste a 0,20 m do pilar, 1000 kN: o momento na cabeça do fuste é N·e = 200 kN·m; no fundo chegam N e o peso."""
    ed, t, projeto = edificio(modelo=0)
    t.origem = (0.20, 0.0)
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 0.0)]}))
    s = m.esforcos(t.id, "CAR1")[0]
    assert max(abs(s.mx[0]), abs(s.my[0])) == pytest.approx(200.0, rel=1e-6) and min(abs(s.mx[0]), abs(s.my[0])) < 1e-6
    assert m.no_fundo(t.id, "CAR1", m.modelos[0])[0] == pytest.approx(1000.0 + PESO, rel=1e-6)


def test_janela_fuste_que_nao_se_dimensiona():
    _ed, _t, j = _janela(fck=20.0)
    j.processar()
    assert "armadura do fuste" in j.tabela_tubuloes.item(0, 8).text() and "não atende" in j.estado.text()
