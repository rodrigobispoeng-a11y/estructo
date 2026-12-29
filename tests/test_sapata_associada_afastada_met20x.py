"""MET.20x: a sapata associada com o pilar metálico na divisa, afastada da face dele (D-3758). Medidas contadas à mão; P1 em (0; 0) e P2 em (6; 0), HP 250 × 62,0
(d 246, bf 256) com a alma em y; chapa de 400 (em x) × 440: ela passa (400 − 256)/2 = 72 mm da face, e 72 + 50 = 122 → 150 mm. O x local vai do P1 ao P2."""
import pytest

from estructo.aplicacoes import concreto_da_base as cb
from estructo.modelo import comandos as cm
from estructo.modelo import sapatas as sm
from tests.test_placa_na_viga_alavanca_met20p import obra

BASE = dict(aba=0.5, altura=0.8, altura_borda=0.8, nome="S1", com_divisa=True)


def associada(af=None, lado="Esquerda", placas=True, concreto=(), **mais):
    """A obra da MET.20p com uma associada sob P1 e P2; `concreto`: os pilares (0, 1) que viram retangulares de 25,6 × 24,6."""
    g = obra(placas=placas)
    f = g.e.pavimentos[0]
    for k in concreto:
        for lc in g.e.pilares[k].lances:
            lc.perfil, lc.b, lc.h = "", 0.256, 0.246
    f.vigas_alavanca = []
    f.sapatas = [sm.sapata_sob_pilares(g.e, f.id, [p.id for p in g.e.pilares[:2]], "Associada", lado_divisa=lado, afastamento=af, **{**BASE, **mais})]
    return g


def caixa(g):
    q = sm.contorno_na_planta(g.e.pavimentos[0].sapatas[0])
    return min(x for x, _y in q), max(x for x, _y in q), min(y for _x, y in q), max(y for _x, y in q)


@pytest.mark.parametrize("af, placas, esperado", [(None, True, 0.15), (None, False, 0.20), (0.30, True, 0.30), (0.0, True, 0.0)])
def test_o_afastamento(af, placas, esperado):
    """Da divisa à face do P1, `esperado`; do P2 para fora, a aba de 0,50: 6,128 + 0,50."""
    g = associada(af, placas=placas)
    assert caixa(g) == pytest.approx((-0.128 - esperado, 6.628, -0.623, 0.623))
    assert g.e.pavimentos[0].sapatas[0].lado_divisa == ("Esquerda" if esperado else "")


def test_a_divisa_ao_longo_dos_dois_pilares():
    """Abaixo, os dois ficam junto da divisa: na direção da alma a placa passa (440 − 246)/2 = 97, e 97 + 50 = 147 → 150 mm."""
    assert caixa(associada(None, "Abaixo")) == pytest.approx((-0.628, 6.628, -0.123 - 0.15, 0.623))


def test_com_pilar_de_concreto():
    """Vale o pilar junto da divisa: com o P1 de concreto a base fica na face dele, e do outro lado, no P2 metálico, afasta-se. Com um de cada na mesma divisa, não."""
    assert caixa(associada(None, placas=False, concreto=(0,)))[0] == pytest.approx(-0.128)
    assert caixa(associada(None, "Direita", placas=False, concreto=(0,)))[1] == pytest.approx(6.128 + 0.20)
    assert caixa(associada(None, "Abaixo", placas=False, concreto=(0,)))[2] == pytest.approx(-0.123)
    with pytest.raises(ValueError, match="sob pilar metálico"):
        associada(0.2, placas=False, concreto=(0,))
    with pytest.raises(ValueError, match="só da sapata na divisa"):
        associada(0.2, com_divisa=False)
    assert caixa(associada(None, com_divisa=False)) == pytest.approx((-0.628, 6.628, -0.623, 0.623))


def test_o_concreto_quase_na_mesma_divisa_tambem_segura():
    """O P1 de concreto 2 cm para dentro: a base fica na face do P2."""
    g = associada(None, "Abaixo", placas=False, concreto=(0,))
    f = g.e.pavimentos[0]
    for lc in g.e.pilares[0].lances:
        lc.h = 0.206
    s = sm.sapata_sob_pilares(g.e, f.id, [p.id for p in g.e.pilares[:2]], "Associada", lado_divisa="Abaixo", afastamento=None, **BASE)
    assert min(v for _u, v in s.contorno) == pytest.approx(-0.123) and s.lado_divisa == ""


def test_espelhada():
    """No espelho em x a divisa passa para cima."""
    g = associada(None, "Abaixo")
    s = g.e.pavimentos[0].sapatas[0]
    cm._espelhar_objeto(s, (0.0, 0.0), (1.0, 0.0))
    assert s.lado_divisa == "Acima" and caixa(g)[2:] == pytest.approx((-0.623, 0.273))
    v = sm.parametros_da_sapata(g.e, g.e.pavimentos[0].id, s)
    assert v["divisa"] and v["lado_divisa"] == "Acima" and v["afastamento"] == pytest.approx(0.15)


def test_na_resultante():
    """600 kN em cada um: a resultante em x = 3,00, a 3,278 da divisa; 2 × 3,278 = 6,556 → 6,60 m, da divisa em diante. Sem o afastamento, 2 × 3,128 = 6,256 → 6,30."""
    for af, x0, b in ((None, -0.278, 6.60), (0.0, -0.128, 6.30)):
        g = associada(af)
        f = g.e.pavimentos[0]
        s = f.sapatas[0]
        campos = sm.campos_na_resultante(g.e, f.id, s, {i: 600.0 for i in s.pilares})
        cm.aplicar(g.e, cm.alterar(g.e, s.id, **campos))
        assert caixa(g)[:2] == pytest.approx((x0, x0 + b))
        v = sm.parametros_da_sapata(g.e, f.id, f.sapatas[0])
        assert v["divisa"] and v["lado_divisa"] == "Esquerda" and v["afastamento"] == pytest.approx(-0.128 - x0)
        direto = associada(af, cargas=[600.0, 600.0])
        assert caixa(direto)[:2] == pytest.approx((x0, x0 + b))


def test_a_pressao_no_solo_com_a_base_afastada():
    """Os pilares de concreto do caso da associada, com a base desenhada a 0,20 da face do P1 e centrada na resultante: a pressão máxima fica entre N/(B·L) + 0,6·25 +
    0,4·18 (a sapata e o reaterro) e isso mais 6·M/(L·B²), com M dos momentos e cortantes dos pilares e do arredondamento, N·0,025."""
    from estructo.fundacoes.sapatas import processamento as ps
    from tests.test_sapata_associada_divisa import _pressao_maxima, caso_modelo
    proj, ed = caso_modelo()
    f = ed.pavimentos[0]
    s = f.sapatas[0]
    es = max((c.esforcos for c in ps.processar(proj, ed).sapatas[s.id].combinacoes if c.finalidade == "característica"), key=lambda e: sum(x.N for x in e.values()))
    _p, locais = sm.secoes_no_sistema_da_sapata(ed, f.id, s)
    s.contorno = sm.contorno_na_resultante(locais, [es[i].N for i in s.pilares], aba=0.4, lado_divisa="Esquerda", afastamento=0.2)
    us = [u for u, _v in s.contorno]
    b = max(us) - min(us)
    assert min(us) == pytest.approx(min(u for q in locais for u, _v in q) - 0.2)
    r = ps.processar(proj, ed).sapatas[s.id]
    n = sum(e.N for e in es.values())
    m = sum(abs(e.My) + 0.6 * abs(e.Vx) for e in es.values()) + 0.025 * n
    media = n / (1.2 * b) + 0.6 * 25 + 0.4 * 18
    assert r.ok and media <= _pressao_maxima(r) <= media + 6 * m / (1.2 * b ** 2)


def test_editar_repete_e_o_concreto_volta_a_face():
    g = associada()
    f = g.e.pavimentos[0]
    s = f.sapatas[0]
    v = sm.parametros_da_sapata(g.e, f.id, s)
    assert (v["modo"], v["divisa"], v["lado_divisa"]) == ("aba", True, "Esquerda") and (v["aba"], v["afastamento"]) == pytest.approx((0.5, 0.15))
    campos = sm.campos_redimensionados(g.e, f.id, s, v)
    assert "lado_divisa" not in campos and [c for q in campos["contorno"] for c in q] == pytest.approx([c for q in s.contorno for c in q])
    g = associada(0.15, placas=False)
    f = g.e.pavimentos[0]
    s = f.sapatas[0]
    for lc in g.e.pilares[0].lances:
        lc.perfil, lc.b, lc.h = "", 0.256, 0.246
    v = sm.parametros_da_sapata(g.e, f.id, s)
    assert v["divisa"] and v["lado_divisa"] == "Esquerda" and v["afastamento"] == 0.0
    na_resultante = sm.campos_na_resultante(g.e, f.id, s, {i: 600.0 for i in s.pilares})
    assert na_resultante["lado_divisa"] == "" and min(u for u, _v in na_resultante["contorno"]) == pytest.approx(-3.128)
    cm.aplicar(g.e, cm.alterar(g.e, s.id, **sm.campos_redimensionados(g.e, f.id, s, v)))
    assert f.sapatas[0].lado_divisa == "" and caixa(g)[0] == pytest.approx(-0.128)


def test_a_associada_salva_na_face_nao_anda():
    """A lançada antes, com o P1 na face: reabrir e aplicar não a afasta."""
    g = associada(0.0)
    f = g.e.pavimentos[0]
    v = sm.parametros_da_sapata(g.e, f.id, f.sapatas[0])
    assert v["afastamento"] == 0.0 and "lado_divisa" not in sm.campos_redimensionados(g.e, f.id, f.sapatas[0], v)


def test_o_concreto_da_base_ate_a_divisa():
    """Do eixo do P1 à divisa, 128 + 150 = 278 mm."""
    g = associada()
    p = g.e.pilares[0]
    c, _porque = cb.sob_o_pe(g.e, p.id, (p.x, p.y, 0.0), (0.0, 1.0, 0.0))
    assert 278 in c.margens


def test_a_janela(qapp):
    """O afastamento só aparece com o pilar na divisa, e some do lado em que o pilar é de concreto."""
    from estructo_ui.sapatas.lancamento import DialogoSapata
    secoes = [("P1", [(0.0, -0.1), (0.2, -0.1), (0.2, 0.1), (0.0, 0.1)]), ("P2", [(4.0, -0.1), (4.2, -0.1), (4.2, 0.1), (4.0, 0.1)])]
    d = DialogoSapata({}, pilares=secoes, tipo_fixo="Associada", metalico=True, da_placa=lambda lado: 0.15 if lado == "Esquerda" else 0.0)
    assert d.afastamento.isHidden()
    d.na_divisa.setChecked(True)
    assert not d.afastamento.isHidden() and d.afastamento.value() == 0.15 and d.valores()["afastamento"] is None
    assert min(u for u, _v in d.previa.contorno) == pytest.approx(-0.15)
    d.pela_placa.setChecked(False)
    d.afastamento.setValue(0.25)
    assert d.valores()["afastamento"] == 0.25
    e = DialogoSapata({"divisa": True, "lado_divisa": "Direita", "afastamento": 0.0}, pilares=secoes, tipo_fixo="Associada", metalico=True, da_placa=d.da_placa)
    e.lado.setCurrentIndex(e.lado.findData("Esquerda"))
    assert e.pela_placa.isChecked() and e.afastamento.value() == 0.15
    d.lado.setCurrentIndex(d.lado.findData("Direita"))
    assert d.afastamento.isHidden() and d.valores()["afastamento"] is None and max(u for u, _v in d.previa.contorno) == pytest.approx(4.2)


def test_associar_pilares_na_janela_principal(qtbot):
    """Pelo comando: a janela já pede o que a placa do P1 passa, e a sapata lançada fica afastada."""
    from estructo_ui.janela_principal import JanelaPrincipal
    g = obra()
    f = g.e.pavimentos[0]
    f.vigas_alavanca, f.sapatas = [], []
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    j.definir_arranjo("Só planta")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    vistos = []

    def aceitar(d):
        d.na_divisa.setChecked(True)
        vistos.append(d.afastamento.value())
        return True
    assert j._associar_em_sapata(g.e, f, g.e.pilares[:2], aceitar)
    assert vistos == [0.15] and f.sapatas[0].lado_divisa == "Esquerda" and caixa(g)[0] == pytest.approx(-0.278)
