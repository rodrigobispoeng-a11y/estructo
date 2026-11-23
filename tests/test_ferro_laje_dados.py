"""Janela «Dados de armadura de flexão» do ferro de laje (pedido do Eng. Rodrigo, 22/11/2026, a do TQS).

Oráculos feitos à mão:
- ferro U 21 | 300 | 21 cm: total 342 cm;
- faixa de 3,00 m, s = 12,5 cm, barras a s/2 das faces: 1ª a 6,25 cm, última a 293,75 cm, (293,75 − 6,25)/12,5 = 23
  intervalos → 24 barras; 24 barras → s = 300/24 = 12,5 cm; 25 → 12,0 cm; 7 → 300/7 = 42,86 → 42,5 cm (para baixo a
  0,5 cm);
- dobra dupla de 10 cm à esquerda: do fim da dobra de 21 cm, 10 cm paralelo ao reto, para dentro."""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dc
from estructo.desenho.ferro_desenho import FORMATO_LAJE, Ferro, texto_chamada
from estructo.lajes import ferro_laje as fl


def _plano(pts):
    """Os pontos numa lista só de números (o pytest.approx não compara listas de pares)."""
    return [float(v) for p in pts for v in p]


def _u():
    return Ferro(pontos=[(0.0, 0.21), (0.0, 0.0), (3.0, 0.0), (3.0, 0.21)], bitola=8.0, marca=3,
                 faixa=[(1.0, -1.0), (1.0, 2.0), 0.125, 24], comprimento_cm=342, arcos=[])


def test_le_as_dobras_e_o_total():
    d = fl.dados(_u())
    assert (d.dobra_e_cm, d.reto_cm, d.dobra_d_cm, d.dobra2_e_cm, d.dobra2_d_cm) == (21.0, 300.0, 21.0, 0.0, 0.0)
    assert d.comprimento_total_cm == pytest.approx(342.0)
    assert d.quantidade == 24 and d.espacamento_cm == pytest.approx(12.5) and d.bitola == 8.0
    assert d.descricao() == "Dobra à esquerda; Dobra à direita"


def test_quantidade_e_espacamento_pela_regra_da_faixa():
    faixa = [(1.0, -1.0), (1.0, 2.0)]
    assert fl.quantidade_na_faixa(faixa, 0.125) == 24
    assert fl.espacamento_na_faixa(faixa, 24) == pytest.approx(0.125)
    assert fl.espacamento_na_faixa(faixa, 25) == pytest.approx(0.120)
    assert fl.espacamento_na_faixa(faixa, 7) == pytest.approx(0.425)


def test_refaz_o_eixo_com_dobra_dupla_e_reto_novo():
    f = _u()
    d = fl.dados(f)
    d.dobra2_e_cm, d.reto_cm, d.bitola, d.espacamento_cm, d.quantidade = 10.0, 280.0, 10.0, 15.0, 20
    d.texto_adicional, d.nervura = "(alternado)", True
    c = fl.campos(f, d)
    # reto de 280 centrado no antigo (1,50 m): de 0,10 a 2,90; dobras para +y como as atuais
    esperado = [(0.20, 0.21), (0.10, 0.21), (0.10, 0.0), (2.90, 0.0), (2.90, 0.21)]
    assert all(p == pytest.approx(q) for p, q in zip(c["pontos"], esperado)) and len(c["pontos"]) == 5
    assert c["comprimento_cm"] == 21 + 280 + 21 + 10
    assert c["faixa"] == [[1.0, -1.0], [1.0, 2.0], 0.15, 20] and c["bitola"] == 10.0 and c["nervura"]
    g = Ferro(**{**f.__dict__, **c})
    assert texto_chamada(g, formato=FORMATO_LAJE).endswith("C=332 (alternado)")
    d.dobra_e_cm = 0.0
    with pytest.raises(ValueError):
        fl.campos(f, d)                               # dobra dupla sem a primeira


def test_ferro_reto_ganha_dobra_a_esquerda_do_sentido():
    f = Ferro(pontos=[(0.0, 5.0), (0.0, 8.0)], bitola=6.3, marca=1, faixa=[(-1.0, 6.0), (2.0, 6.0), 0.2, 15])
    d = fl.dados(f)
    assert d.dobra_e_cm == 0 and d.reto_cm == 300.0
    d.dobra_e_cm = 7.0
    c = fl.campos(f, d)
    assert c["pontos"][0] == pytest.approx((-0.07, 5.0))     # barra em +y: à esquerda é −x (a positiva do TQS)


def test_campos_de_laje_na_janela_comum_do_ferro(qtbot):
    """Pedido de 23/11/2026: sem editor próprio; os campos da laje entram na barra lateral da janela do ferro."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    dlg = JanelaFormaFerro(_u(), laje=True)
    qtbot.addWidget(dlg)
    c = dlg.laje
    assert c is not None and c.quantidade.value() == 24
    dlg.espacamento.setValue(15.0)
    c.recalcular_quantidade()
    assert c.quantidade.value() == 20                     # (300 − 15)/15 = 19 intervalos → 20
    c.quantidade.setValue(25)
    c.recalcular_espacamento()
    assert dlg.espacamento.value() == pytest.approx(12.0)
    c.texto.setText("(alternado)")
    c.opcoes["nervura"].setChecked(True)
    v = c.valores(_u(), 0.12)
    assert v["faixa"] == [(1.0, -1.0), (1.0, 2.0), 0.12, 25] and v["texto_adicional"] == "(alternado)" and v["nervura"]
    assert JanelaFormaFerro(_u()).laje is None             # vigas, sapatas e pilares sem os campos

    o = dc.ObjetoDesenho(ld.N_FERRO, ferro=_u())
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Térreo - Armadura positiva", objetos=[o],
                              niveis=[dc.NivelDesenho(n, t) for n, t in ld.NIVEIS])
    doc.aplicacao = {"tipo": "laje", "lajes": [], "face": "inferior", "formato": ld.FORMATO_LAJE}
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    j.perguntar_forma_ferro = lambda _f: {"texto_adicional": "ALT", "faixa": [(1.0, -1.0), (1.0, 2.0), 0.15, 20]}
    assert j.editar_forma_ferro(o.id)
    f2 = next(x for x in j.vista.doc.objetos if x.id == o.id).ferro
    assert f2.texto_adicional == "ALT" and f2.faixa[2:] == [0.15, 20]
    j.vista.desfazer()
    assert next(x for x in j.vista.doc.objetos if x.id == o.id).ferro.texto_adicional == ""


def test_dividir_com_traspasse_e_unir_de_volta():
    """Traspasse 40φ para cima a 5 cm (D-517): ø8 → 32 → 35 cm; ø10 → 40 cm. Dividir o U 21|300|21 em x = 1,00 m com
    40 cm: esquerda 21 + (1,00 + 0,20) = 21 + 120 = 141 cm; direita (3,00 − 0,80) + 21 = 220 + 21 = 241 cm."""
    assert fl.traspasse_padrao_m(8.0) == pytest.approx(0.35) and fl.traspasse_padrao_m(10.0) == pytest.approx(0.40)
    e, d = fl.dividir(_u(), (1.0, 0.05), 0.40, 4)
    assert _plano(e.pontos) == pytest.approx(_plano([(0.0, 0.21), (0.0, 0.0), (1.2, 0.0)])) and e.comprimento_cm == 141
    assert _plano(d.pontos) == pytest.approx(_plano([(0.8, 0.0), (3.0, 0.0), (3.0, 0.21)])) and d.comprimento_cm == 241
    assert e.marca == 3 and d.marca == 4 and e.faixa[2:] == d.faixa[2:] == [0.125, 24]
    u = fl.unir(e, d)
    assert _plano(u.pontos) == pytest.approx(_plano([(0.0, 0.21), (0.0, 0.0), (3.0, 0.0), (3.0, 0.21)])) and u.comprimento_cm == 342
    assert _plano(fl.unir(d, e).pontos) == pytest.approx(_plano(u.pontos))          # a ordem do clique não muda a forma
    with pytest.raises(ValueError):
        fl.dividir(_u(), (0.1, 0.0), 0.40, 4)                       # o traspasse sai do reto
    torto = Ferro(pontos=[(0.0, 1.0), (2.0, 1.0)], bitola=8.0, marca=9)
    with pytest.raises(ValueError):
        fl.unir(_u(), torto)


def test_ferramentas_dividir_e_unir_no_documento():
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import ferramentas_documento as fdoc
    from estructo.desenho.ferramentas_ferro import dividir_no_documento, unir_no_documento
    assert {"Dividir ferro", "Unir ferros"} <= set(fdoc.FERRAMENTAS)
    o = dc.ObjetoDesenho(220, ferro=_u())
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="x", objetos=[o])
    dif = dividir_no_documento(doc, o.id, (1.5, 0.0))
    cd.aplicar(doc, dif)
    ferros = [x for x in doc.objetos if x.ferro is not None]
    assert len(ferros) == 2 and {f.ferro.marca for f in ferros} == {3, 4}
    cd.aplicar(doc, unir_no_documento(doc, ferros[0].id, ferros[1].id))
    assert [_plano(x.ferro.pontos) for x in doc.objetos] == [pytest.approx(_plano(_u().pontos))]
