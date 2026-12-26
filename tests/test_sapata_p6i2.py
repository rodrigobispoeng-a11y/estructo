"""P.6i2: lançamento da sapata e da viga alavanca (domínio e tela).

Caso à mão: Fundação na cota 0, Tipo na cota 3,00; pilares 20 × 50 (b = 0,20 em x, h = 0,50 em y, ângulo 0, inserção
no centro) nascendo na Fundação: P1 em (5,00; 2,00), P2 em (6,00; 2,00), P3 em (5,00; 3,50), P4 em (10,00; 2,00).
- Um pilar: origem no centro (5; 2), ângulo 0; seção local u ∈ [−0,10; 0,10], v ∈ [−0,25; 0,25].
  - isolada, aba 0,40: u ∈ [−0,50; 0,50], v ∈ [−0,65; 0,65] (1,00 × 1,30);
  - isolada 1,20 × 1,50: u ∈ [−0,60; 0,60], v ∈ [−0,75; 0,75];
  - divisa à esquerda 0,90 × 1,80: a face esquerda na do pilar, u ∈ [−0,10; 0,80], v ∈ [−0,90; 0,90]; planta
    x ∈ [4,90; 5,80], y ∈ [1,10; 2,90];
  - divisa abaixo, aba 0,30: v ∈ [−0,25; 0,55], u ∈ [−0,40; 0,40];
  - 0,15 × 1,00: B menor que b = 0,20, recusa.
- P1 e P2 associados: centro (5,50; 2,00), ângulo 0 (centros na horizontal); envoltória u ∈ [−0,60; 0,60],
  v ∈ [−0,25; 0,25]; aba 0,40 → u ∈ [−1,00; 1,00], v ∈ [−0,65; 0,65].
- P1 e P3 associados: centro (5,00; 2,75), ângulo atan2(1,50; 0) = 90°. Planta → local com θ = 90°: (dx, dy) →
  (dy; −dx). P1 (dy de −1,00 a −0,50) → u ∈ [−1,00; −0,50]; P3 → u ∈ [0,50; 1,00]; v ∈ [−0,10; 0,10]. Aba 0,30 →
  u ∈ [−1,30; 1,30], v ∈ [−0,40; 0,40]. Canto local (1,30; 0,40) → planta (5 − 0,40; 2,75 + 1,30) = (4,60; 4,05).
- Viga alavanca da S1 (divisa do P1) à S2 (isolada do P4): eixo do centro do P1 (5; 2) ao do P4 (10; 2).
"""
import math

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sp
from estructo.modelo.blocos import para_planta


def _caso():
    ed = Edificio("Sapatas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for nome, x, y in (("P1", 5.0, 2.0), ("P2", 6.0, 2.0), ("P3", 5.0, 3.5), ("P4", 10.0, 2.0)):
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                     nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.50
        ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed, fund


def _caixa(s):
    us, vs = [q[0] for q in s.contorno], [q[1] for q in s.contorno]
    return tuple(round(x, 9) + 0.0 for x in (min(us), max(us), min(vs), max(vs)))


@pytest.mark.parametrize("kw, caixa", [
    (dict(tipo="Isolada", aba=0.40), (-0.50, 0.50, -0.65, 0.65)),
    (dict(tipo="Isolada", dimensoes=(1.20, 1.50)), (-0.60, 0.60, -0.75, 0.75)),
    (dict(tipo="Divisa", dimensoes=(0.90, 1.80), lado_divisa="Esquerda"), (-0.10, 0.80, -0.90, 0.90)),
    (dict(tipo="Divisa", aba=0.30, lado_divisa="Abaixo"), (-0.40, 0.40, -0.25, 0.55)),
])
def test_um_pilar(kw, caixa):
    _p, ed, fund = _caso()
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], nome="S1", **kw)
    assert s.origem == pytest.approx((5.0, 2.0)) and s.angulo == pytest.approx(0.0)
    assert _caixa(s) == pytest.approx(caixa)
    assert s.pilares == ["P1"] and s.tipo == kw["tipo"]
    from estructo.geometria import poligonos as pg
    assert pg.area_assinada(s.contorno) > 0


def test_divisa_na_planta_e_valida():
    proj, ed, fund = _caso()
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], "Divisa", dimensoes=(0.90, 1.80))
    xs = sorted({round(para_planta(s, q)[0], 9) for q in s.contorno})
    assert xs == pytest.approx([4.90, 5.80])
    fund.sapatas.append(s)
    from estructo.modelo import ERRO, validar
    assert not [p for p in validar(proj) if p.severidade == ERRO and "sapatas" in p.caminho]


def test_associadas():
    _p, ed, fund = _caso()
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1", "P2"], "Associada", aba=0.40)
    assert s.origem == pytest.approx((5.5, 2.0)) and s.angulo == pytest.approx(0.0)
    assert _caixa(s) == pytest.approx((-1.0, 1.0, -0.65, 0.65))
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1", "P3"], "Associada", aba=0.30)
    assert s.origem == pytest.approx((5.0, 2.75)) and s.angulo == pytest.approx(math.pi / 2)
    assert _caixa(s) == pytest.approx((-1.30, 1.30, -0.40, 0.40))
    assert para_planta(s, (1.30, 0.40)) == pytest.approx((4.60, 4.05))


@pytest.mark.parametrize("args, kw, trecho", [
    (["P1"], dict(dimensoes=(0.15, 1.00)), "não cobre"),
    (["P1"], dict(altura=0.60, altura_borda=0.70), "alturas"),
    (["P1", "P2"], dict(tipo="Isolada"), "um pilar só"),
    (["P1"], dict(tipo="Associada"), "ao menos dois"),
    (["P9"], {}, "inexistente"),
    (["P1"], dict(tipo="Divisa", lado_divisa="Norte"), "lado da divisa"),
    (["P1"], dict(aba=-0.1), "aba"),
])
def test_recusas(args, kw, trecho):
    _p, ed, fund = _caso()
    with pytest.raises(ValueError, match=trecho):
        sp.sapata_sob_pilares(ed, fund.id, args, **kw)


def test_pilar_de_outra_planta_recusado():
    _p, ed, fund = _caso()
    ed.pilares[0].nasce_pavimento_id = ed.pavimentos[1].id
    with pytest.raises(ValueError, match="não nasce"):
        sp.sapata_sob_pilares(ed, fund.id, ["P1"])


def test_viga_alavanca_e_eixo():
    proj, ed, fund = _caso()
    s1 = sp.sapata_sob_pilares(ed, fund.id, ["P1"], "Divisa", dimensoes=(0.90, 1.80), nome="S1")
    s2 = sp.sapata_sob_pilares(ed, fund.id, ["P4"], "Isolada", nome="S2")
    fund.sapatas += [s1, s2]
    va = sp.viga_alavanca_entre(ed, fund, s1.id, s2.id, 0.25, 0.70, "VA1")
    assert (va.sapata_divisa, va.equilibrio, va.b, va.h) == (s1.id, s2.id, 0.25, 0.70)
    fund.vigas_alavanca.append(va)
    a, b = sp.eixo_da_viga_alavanca(ed, fund, va)
    assert a == pytest.approx((5.0, 2.0)) and b == pytest.approx((10.0, 2.0))
    with pytest.raises(ValueError, match="já tem viga alavanca"):
        sp.viga_alavanca_entre(ed, fund, s1.id, "P4")
    with pytest.raises(ValueError, match="sapata de divisa"):
        sp.viga_alavanca_entre(ed, fund, s2.id, s1.id)
    fund.vigas_alavanca.clear()
    with pytest.raises(ValueError, match="pilar da própria"):
        sp.viga_alavanca_entre(ed, fund, s1.id, "P1")
    with pytest.raises(ValueError, match="outra sapata ou um pilar"):
        sp.viga_alavanca_entre(ed, fund, s1.id, "X9")
    va = sp.viga_alavanca_entre(ed, fund, s1.id, "P2")               # pilar de equilíbrio
    fund.vigas_alavanca.append(va)
    assert sp.eixo_da_viga_alavanca(ed, fund, va)[1] == pytest.approx((6.0, 2.0))


def test_figuras_na_planta():
    from estructo.planta import figuras_da_planta
    proj, ed, fund = _caso()
    s1 = sp.sapata_sob_pilares(ed, fund.id, ["P1"], "Divisa", dimensoes=(0.90, 1.80), nome="S1")
    s2 = sp.sapata_sob_pilares(ed, fund.id, ["P4"], "Isolada", nome="S2")
    fund.sapatas += [s1, s2]
    fund.vigas_alavanca.append(sp.viga_alavanca_entre(ed, fund, s1.id, s2.id, 0.25, 0.60, "VA1"))
    figs = {f.nome: f for f in figuras_da_planta(ed, fund.id) if f.tipo == "Bloco"}
    assert set(figs) == {"S1", "S2", "VA1"}
    # 21/11/2026 (Eng. Rodrigo): "B/L" e "HF=altura/H0=borda" na linha de baixo (antes "h=60/25")
    assert figs["S1"].dimensao == "90/180" and figs["S1"].dimensao_superior == "HF=60/H0=25"
    assert figs["VA1"].dimensao == "25x60"
    xs = sorted({round(q[0], 9) for q in figs["S1"].contornos[0]})
    assert xs == pytest.approx([4.90, 5.80])
    # viga de (5; 2) a (10; 2), b = 0,25: y de 1,875 a 2,125
    caixa = figs["VA1"].contornos[0]
    assert sorted({round(q[1], 9) for q in caixa}) == pytest.approx([1.875, 2.125])
    assert sorted({round(q[0], 9) for q in caixa}) == pytest.approx([5.0, 10.0])


# --- tela ------------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def _na_fundacao(janela, ed):
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    return fund, {p.nome: p for p in ed.pilares}


def test_janela_da_sapata_previa_e_recusa(qtbot):
    from estructo_ui.sapatas.lancamento import DialogoSapata
    d = DialogoSapata()
    qtbot.addWidget(d)
    assert d.previa.medidas() == pytest.approx((1.00, 1.30))        # pilar de referência 20 × 50, aba 0,40
    assert not d.lado.isEnabled() and not d.b.isEnabled()
    d.modo.setCurrentIndex(d.modo.findData("dimensoes"))
    d.b.setValue(0.15)                                               # menor que o pilar de 0,20: recusa
    from PySide6.QtWidgets import QDialogButtonBox
    assert not d.botoes.button(QDialogButtonBox.StandardButton.Ok).isEnabled() and "não cobre" in d.previa.motivo
    d.b.setValue(0.90)
    d.l.setValue(1.80)
    d.tipo.setCurrentIndex(d.tipo.findData("Divisa"))
    assert d.lado.isEnabled() and d.previa.medidas() == pytest.approx((0.90, 1.80))
    assert d.botoes.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
    d.h0.setValue(0.70)                                              # h0 > h1 = 0,60
    assert not d.botoes.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def test_lancar_sapata_pela_tela(janela_planta):
    """Fundações › Sapata: a janela, depois o pilar na planta; Enter sem pilar avisa; com o pilar, a sapata entra pelo
    comando de domínio, aparece na planta e fica selecionada; pilar já com fundação é recusado; Ctrl+Z desfaz."""
    janela, planta, ed, _tipo = janela_planta
    fund, pil = _na_fundacao(janela, ed)
    assert janela.registro.implementado("fundacoes.sapata")

    def aceitar(d):
        d.tipo.setCurrentIndex(d.tipo.findData("Divisa"))
        d.modo.setCurrentIndex(d.modo.findData("dimensoes"))
        d.b.setValue(0.90)
        d.l.setValue(1.80)
        return True
    assert janela.lancar_sapata(aceitar)
    assert planta.confirma_selecao and not fund.sapatas
    janela._selecionar_do_3d(frozenset())
    planta.repetirPedido.emit()
    assert not fund.sapatas and "pilar" in janela.statusBar().currentMessage().lower()
    p1 = pil["P1"]                                                   # 20 × 40 em (0; 0), ângulo 0
    janela._selecionar_do_3d(frozenset({p1.id}))
    planta.repetirPedido.emit()
    (s,) = fund.sapatas
    assert (s.nome, s.tipo, s.pilares) == ("S1", "Divisa", [p1.id])
    assert _caixa(s) == pytest.approx((-0.10, 0.80, -0.90, 0.90))   # face esquerda na do pilar (u = −0,10)
    assert any(f.elemento_id == s.id for f in planta.figuras)
    assert planta.selecao == frozenset({s.id}) and not planta.confirma_selecao
    assert janela.lancar_sapata(lambda d: True)                      # repete as escolhas
    janela._selecionar_do_3d(frozenset({p1.id}))
    assert not janela.concluir_sapata() and "já tem sapata" in janela.statusBar().currentMessage()
    planta.escNoSelecionar.emit()
    assert janela._sapata_por_selecao is None
    assert janela.desfazer_modelo() and not fund.sapatas


def test_associar_pilares_em_sapata(janela_planta):
    """Associar pilares com «Sapata associada»: a janela do bloco fecha ao escolher a sapata e a da sapata abre com os
    pilares escolhidos (tipo fixo); Aplicar insere a associada sob os dois."""
    janela, planta, ed, _tipo = janela_planta
    fund, pil = _na_fundacao(janela, ed)
    vistos = {}

    def aceitar(d):
        if hasattr(d, "n"):                                          # janela do bloco: escolhe a sapata
            d.tipo.setCurrentIndex(d.tipo.findData("sapata"))
            vistos["fechou"] = d.result() == d.DialogCode.Accepted
            return True
        vistos["tipo"], vistos["fixo"] = d.tipo.currentData(), not d.tipo.isEnabled()
        vistos["secoes"] = len(d.secoes)
        return True
    janela._aceitar_dialogo_teste = aceitar
    janela.registro.executar("fundacoes.associar_pilares")
    janela._selecionar_do_3d(frozenset({pil["P1"].id, pil["P5"].id}))
    planta.repetirPedido.emit()
    (s,) = fund.sapatas
    assert vistos == {"fechou": True, "tipo": "Associada", "fixo": True, "secoes": 2}
    assert s.tipo == "Associada" and set(s.pilares) == {pil["P1"].id, pil["P5"].id} and not fund.blocos


def test_lancar_viga_alavanca_pela_tela(janela_planta):
    janela, planta, ed, _tipo = janela_planta
    fund, pil = _na_fundacao(janela, ed)
    janela._aceitar_dialogo_teste = None
    s1 = sp.sapata_sob_pilares(ed, fund.id, [pil["P1"].id], "Divisa", nome="S1")
    s2 = sp.sapata_sob_pilares(ed, fund.id, [pil["P4"].id], "Isolada", nome="S2")
    from estructo.modelo.comandos import criar
    for s in (s1, s2):
        assert janela._executar_dominio(criar(ed, s, fund.id))
    assert janela.lancar_viga_alavanca(lambda d: (d.h.setValue(0.70), True)[1])
    janela._selecionar_do_3d(frozenset({s2.id, pil["P4"].id}))       # sem sapata de divisa: avisa e espera
    planta.repetirPedido.emit()
    assert not fund.vigas_alavanca and "divisa" in janela.statusBar().currentMessage()
    janela._selecionar_do_3d(frozenset({s1.id, s2.id}))
    planta.repetirPedido.emit()
    (va,) = fund.vigas_alavanca
    assert (va.nome, va.sapata_divisa, va.equilibrio, va.h) == ("VA1", s1.id, s2.id, 0.70)
    assert any(f.elemento_id == va.id for f in planta.figuras)
    assert janela.desfazer_modelo() and not fund.vigas_alavanca
