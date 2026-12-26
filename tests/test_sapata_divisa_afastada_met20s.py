"""MET.20s: a sapata de divisa afastada da face do pilar metálico (D-3557). Medidas contadas à mão; P1 HP 250 × 62,0 (d 246, bf 256) em (0; 0), com a alma em y;
chapa de 400 (em x) × 440 com os furos a 60 mm da borda: a placa passa (400 − 256)/2 = 72 mm da face para a divisa, e 72 + 50 = 122 → 150 mm de afastamento."""
import dataclasses

import pytest

from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import alavanca_desenho as avd
from estructo.aplicacoes import concreto_da_base as cb
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import sapatas as sm
from tests.test_placa_na_prancha_met20l import _linhas, _textos
from tests.test_placa_na_viga_alavanca_met20p import dados, obra

MEDIDAS = dict(dimensoes=(1.6, 2.6), altura=0.6, altura_borda=0.6, nome="S1")


def afastada(af=None, lado="Esquerda", placas=True, **mais):
    """A obra da MET.20p com a S1 refeita com o afastamento `af` (None = o que a placa pede)."""
    g = obra(placas=placas)
    f = g.e.pavimentos[0]
    nova = sm.sapata_sob_pilares(g.e, f.id, f.sapatas[0].pilares, "Divisa", lado_divisa=lado, afastamento=af, **{**MEDIDAS, **mais})
    nova.id = f.sapatas[0].id
    f.sapatas[0] = nova
    return g


def caixa(g):
    q = sm.contorno_na_planta(g.e.pavimentos[0].sapatas[0])
    return min(x for x, _y in q), max(x for x, _y in q), min(y for _x, y in q), max(y for _x, y in q)


def de_concreto(g):
    """O mesmo P1, sem o perfil: retangular de 25,6 × 24,6."""
    p = g.e.pilares[0]
    for lc in p.lances:
        lc.perfil, lc.b, lc.h = "", 0.256, 0.246
    return g


@pytest.mark.parametrize("af, placas, esperado", [(None, True, 0.15), (None, False, 0.20), (0.30, True, 0.30), (0.0, True, 0.0)])
def test_o_afastamento(af, placas, esperado):
    """A divisa a `esperado` da face (x = −0,128) e a base de 1,60 a partir dela, centrada na outra direção."""
    g = afastada(af, placas=placas)
    e0 = -0.128 - esperado
    assert caixa(g) == pytest.approx((e0, e0 + 1.6, -1.3, 1.3))
    assert g.e.pavimentos[0].sapatas[0].lado_divisa == ("Esquerda" if esperado else "")


def test_por_abas_e_nos_quatro_lados():
    """Aba de 0,50 nos três lados e o afastamento no da divisa. Na direção da alma a placa passa (440 − 246)/2 = 97: 97 + 50 = 147 → 150 mm."""
    faces = {"Esquerda": 0.128, "Direita": 0.128, "Abaixo": 0.123, "Acima": 0.123}
    for lado in sm.LADOS_DIVISA:
        g = afastada(None, lado, dimensoes=None, aba=0.5)
        m = {k: v + (0.15 if k == lado else 0.5) for k, v in faces.items()}
        assert caixa(g) == pytest.approx((-m["Esquerda"], m["Direita"], -m["Abaixo"], m["Acima"])), lado
        s = g.e.pavimentos[0].sapatas[0]
        v = sm.parametros_da_sapata(g.e, g.e.pavimentos[0].id, s)
        assert (v["modo"], v["lado_divisa"]) == ("aba", lado) and (v["aba"], v["afastamento"]) == pytest.approx((0.5, 0.15))


def test_base_que_nao_cobre_o_pilar_afastado():
    with pytest.raises(ValueError, match="não cobre"):
        afastada(0.30, dimensoes=(0.5, 1.0))
    with pytest.raises(ValueError, match="não negativo"):
        afastada(-0.1)


def test_pilar_de_concreto_nao_se_afasta():
    """Sob concreto, a base é a de antes em tudo; pedir afastamento é recusado."""
    g = de_concreto(obra(placas=False))
    f = g.e.pavimentos[0]
    ids = f.sapatas[0].pilares
    antes = sm.sapata_sob_pilares(g.e, f.id, ids, "Divisa", **MEDIDAS)
    sem = sm.sapata_sob_pilares(g.e, f.id, ids, "Divisa", afastamento=None, **MEDIDAS)
    assert dataclasses.replace(sem, id=antes.id) == antes and min(u for u, _v in antes.contorno) == pytest.approx(-0.128)
    with pytest.raises(ValueError, match="sob pilar metálico"):
        sm.sapata_sob_pilares(g.e, f.id, ids, "Divisa", afastamento=0.2, **MEDIDAS)
    with pytest.raises(cm.ComandoRecusado, match="sob pilar metálico"):
        f.sapatas, f.vigas_alavanca = [], []
        cat.criar_sapata(g.e, f.id, [g.e.pilares[0].id], "Divisa", afastamento=20)


@pytest.mark.parametrize("lado, borda, face", [("Esquerda", 0, -0.128), ("Direita", 1, 0.128), ("Abaixo", 2, -0.123), ("Acima", 3, 0.123)])
def test_o_pilar_que_vira_concreto_fica_do_mesmo_lado(lado, borda, face):
    """Pelo painel: mudar só a altura não mexe na base nem esquece o lado; depois, mudar B leva a base à face, do lado da divisa em que estava."""
    from estructo_ui.janelas.elementos import AtributosSapata
    g = de_concreto(afastada(0.15, lado, placas=False))
    f = g.e.pavimentos[0]
    antes = caixa(g)
    for mudanca in ({"altura": 0.7}, {"b": 1.7}):
        s = f.sapatas[0]
        cm.aplicar(g.e, cm.alterar(g.e, s.id, **AtributosSapata(s, f, g.e).campos_do_dominio(mudanca)))
        if "altura" in mudanca:
            assert caixa(g) == antes
    c = caixa(g)
    assert c[borda] == pytest.approx(face) and c[1] - c[0] == pytest.approx(1.7)


def test_o_pilar_que_vira_concreto_volta_a_face():
    """O perfil trocado por concreto: a viga alavanca recusa a sapata afastada, como antes, e refazer a base a leva à face do pilar."""
    g = de_concreto(afastada(0.15, placas=False))
    f = g.e.pavimentos[0]
    with pytest.raises(ValueError, match="não fica atrás"):
        dados(g)
    s = f.sapatas[0]
    v = sm.parametros_da_sapata(g.e, f.id, s)
    assert v["afastamento"] == 0.0
    cm.aplicar(g.e, cm.alterar(g.e, s.id, **sm.campos_redimensionados(g.e, f.id, s, v)))
    assert f.sapatas[0].lado_divisa == "" and caixa(g)[0] == pytest.approx(-0.128)


def test_editar_repete_e_troca_o_lado():
    g = afastada()
    f = g.e.pavimentos[0]
    s = f.sapatas[0]
    v = sm.parametros_da_sapata(g.e, f.id, s)
    assert (v["b"], v["l"], v["afastamento"], v["lado_divisa"]) == pytest.approx((1.6, 2.6, 0.15, "Esquerda"))
    campos = sm.campos_redimensionados(g.e, f.id, s, v)
    assert "lado_divisa" not in campos and [c for q in campos["contorno"] for c in q] == pytest.approx([c for q in s.contorno for c in q])
    cm.aplicar(g.e, cm.alterar(g.e, s.id, **sm.campos_redimensionados(g.e, f.id, s, v | {"lado_divisa": "Direita", "afastamento": None})))
    assert f.sapatas[0].lado_divisa == "Direita" and caixa(g)[1] == pytest.approx(0.128 + 0.15)


def test_viga_alavanca_com_a_sapata_afastada():
    """f = 0,15; o eixo do P1 a 0,15 + 0,128 da divisa, a placa de 0,278 − 0,20 = 0,078 a 0,478 e os furos a 0,138 e 0,418."""
    d, _d2 = dados(g := afastada())
    assert (d.f, d.B1, d.z, d.x_p1) == pytest.approx((0.15, 1.6, 6.0, 0.278))
    [q] = d.do_pilar(d.p1)[1]
    assert sorted({round(x, 4) for x, _y in q.chumbadores}) == pytest.approx([0.138, 0.418])
    textos = _textos(avd.novo(*dados(g)))
    assert not [t for t in textos if "PASSA" in t.upper()]
    assert [t for t in _textos(avd.novo(*dados(afastada(0.0)))) if "PASSA" in t.upper()], "na face do pilar, a placa passa da divisa"


def test_a_viga_sai_do_lado_oposto_ao_da_divisa():
    """Divisa acima e viga para a direita: recusada, como antes. A sapata afastada sem o lado guardado, também."""
    with pytest.raises(ValueError, match="não fica atrás"):
        dados(afastada(0.15, "Acima"))
    g = afastada(0.15)
    g.e.pavimentos[0].sapatas[0].lado_divisa = ""
    with pytest.raises(ValueError, match="não fica atrás"):
        dados(g)


def test_o_concreto_da_base_ate_a_divisa():
    """Do eixo do P1 à divisa: 128 + 150 = 278 mm de concreto, contra os 200 da placa; antes, 128."""
    for af, ate in ((None, 278), (0.0, 128)):
        g = afastada(af)
        p = g.e.pilares[0]
        c, _porque = cb.sob_o_pe(g.e, p.id, (p.x, p.y, 0.0), (0.0, 1.0, 0.0))
        assert min(c.margens) == ate or ate in c.margens


def test_espelhar_leva_o_lado():
    g = afastada(None, "Acima")
    s = g.e.pavimentos[0].sapatas[0]
    cm._espelhar_objeto(s, (0.0, 0.0), (1.0, 0.0))
    assert s.lado_divisa == "Abaixo"
    x0, x1, y0, y1 = caixa(g)
    assert y0 == pytest.approx(-0.123 - 0.15) and y1 == pytest.approx(y0 + 2.6)


def test_grava_e_le():
    from estructo.modelo.elementos import construir_sapata
    g = afastada()
    s = g.e.pavimentos[0].sapatas[0]
    lida = construir_sapata(dataclasses.asdict(s), lambda tipo, d, _n: tipo(**d))
    assert lida.lado_divisa == "Esquerda"
    s.lado_divisa = "Norte"
    assert [p for p in sm.validar_sapata(s, "s", g.e, g.e.pavimentos[0]) if "lado da divisa" in p.mensagem]


def test_a_janela(qapp):
    from estructo_ui.sapatas.lancamento import DialogoSapata
    d = DialogoSapata({"tipo": "Divisa"})
    assert d.afastamento.isHidden() and d.pela_placa.isHidden() and d.valores()["afastamento"] is None
    assert min(u for u, _v in d.previa.contorno) == pytest.approx(-0.10), "sem pilar metálico, a face no pilar de referência"
    m = DialogoSapata({"tipo": "Divisa"}, metalico=True, da_placa=lambda lado: 0.15 if lado == "Esquerda" else 0.25)
    assert not m.afastamento.isHidden() and m.afastamento.value() == 0.15 and m.valores()["afastamento"] is None
    m.lado.setCurrentIndex(1)
    assert m.afastamento.value() == 0.25 and max(u for u, _v in m.previa.contorno) == pytest.approx(0.10 + 0.25)
    m.pela_placa.setChecked(False)
    m.afastamento.setValue(0.125)
    assert m.valores()["afastamento"] == 0.125
    m.afastamento.setValue(0.40)
    assert m.valores()["afastamento"] == 0.40 and max(u for u, _v in m.previa.contorno) == pytest.approx(0.50)
    m.tipo.setCurrentIndex(m.tipo.findData("Isolada"))
    assert m.afastamento.isHidden() and m.valores()["afastamento"] is None
