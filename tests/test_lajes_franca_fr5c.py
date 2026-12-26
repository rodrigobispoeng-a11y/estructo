"""FR.5c (procedimento França 9501/9503, D-1240): malha dupla na casa de máquinas e momento volvente junto a cortina.

Oráculos à mão (sem o código do Estructo); procedimento de escritório não é oráculo (Lição 7): o que se confere aqui é
a aritmética da regra e a NBR 6118 (9.4.2.4, 20.1) aplicada à mão.

1. Malha dupla (FR.5c1). Laje 4,0 × 5,0 m entre eixos, h = 10 cm, vigas 20 cm, pavimento «Casa de Máquinas»; mínima
   de 12,27 cm²/m em cada face e direção (ø12,5 c/10 do 9501).
   - ø10 daria s = 0,7854/12,27 = 0,064 m < 10 cm (espaçamento mínimo); ø12,5: 1,2272/12,27 = 0,1000 → c/10, e
     ø12,5 ≤ h/8 = 12,5 mm (20.1). Positivos e malha de cima: ø12,5 c/10 nas duas direções.
   - A barra da malha em x vai da face de fora da V3 menos o cobrimento da viga (cv) à da V4:
     reta = 4,00 + 2·(0,10 − cv); dobras de 15 cm (a menor dobra que entra na viga, critério do escritório) > h − 2c.
   - O negativo de borda (mínima de borda, poucos cm²/m) cabe na malha de 12,27 cm²/m: sai.
2. Volvente junto a cortina (FR.5c2). Painel sintético do teste da L.7c5 (4,0 × 5,0, vigas 20 cm com cobrimento 3,0,
   C30, CA-50; positivo em x ø8 c/12 = 4,189 cm²/m, o maior; negativo de borda ø6,3 c/20 nos quatro lados, de −0,07 a
   1,78 m da viga, distribuído de 0,20 a 3,80 (y0) e de 0,20 a 4,80 (x0)). Só o canto x0/y0 junto à cortina.
   - As,canto = 1,0 × 4,189 = 4,189 cm²/m; região a = ℓx/3 = 4,0/3 = 1,3333 m a partir da face (0,10): até 1,4333.
   - Já passam 7 barras do negativo de borda (0,20 … 1,40): 7 × 0,3117 = 2,182 cm² em 1,3333 m = 1,636 cm²/m.
     Faltam (4,189 − 1,636) × 1,3333 = 3,404 cm² em 6 espaços entre as barras: ø6,3 pede 11, ø8 pede 7 (0,5027),
     ø10 pede teto(3,404/0,7854) = 5 ≤ 6 → 5 ø10 em 0,30; 0,50; 0,70; 0,90; 1,10 (nas duas direções).
     Total 1,636 + 5 × 0,7854/1,3333 = 4,581 ≥ 4,189.
   - ℓb (9.4.2.4) ø10, C30, boa aderência: fctd = 0,21·30^(2/3)/1,4 = 1,4482 MPa; fbd = 2,25·1,4482 = 3,2585;
     ℓb = (10/4)·434,78/3,2585 = 333,6 mm (> 25φ). Barra da viga (−0,07) até 1,4333 + 0,3336 = 1,7669: 1,8369 m →
     184 cm; com a dobra de 15 na viga e a ponta reta: 199 → submúltiplo da barra de usina 200 → [15, 185, 0].
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import cantos as ct
from estructo.lajes import dimensionamento as dm
from estructo.lajes import painel as pn
from estructo.lajes import volvente as vo
from tests.test_laje_macica_canto import _armar, _canto, _edificio, _lp, _painel, _ts

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes


# --- 1. malha dupla da casa de máquinas -----------------------------------------------------------------------------
def _processar(tipo="Casa de Máquinas", criterios=(("lajes_casa_maquinas_malha_dupla", True),)):
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, cob = _edificio()
    cob.tipo = tipo
    for chave, valor in criterios:
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.erro is None, lp.erro
    return lp, ed, cob


def _cm(v):
    import math
    return int(math.ceil(v * 100 - 1e-6))


@pytest.mark.norma("NBR 6118", "20.1")
def test_casa_de_maquinas_malha_dupla_a_mao():
    lp, _ed, _cob = _processar()
    cam = lp.dimensionamento.camadas
    positivos = [c for c in cam if c.face == dm.INFERIOR]
    malhas = [c for c in cam if c.papel == dm.MALHA_SUPERIOR]
    assert {(c.direcao, c.bitola, round(c.espacamento, 3)) for c in positivos} == {("x", 12.5, 0.10), ("y", 12.5, 0.10)}
    assert {(c.direcao, c.bitola, round(c.espacamento, 3)) for c in malhas} == {("x", 12.5, 0.10), ("y", 12.5, 0.10)}
    assert all(c.face == dm.SUPERIOR for c in malhas)
    # o negativo de borda cabe na malha: sai, com aviso
    assert not [c for c in cam if c.papel == dm.NEGATIVA_BORDA]
    assert len([a for a in lp.dimensionamento.avisos if "atendido pela malha superior" in a]) == 4
    cv = lp.painel.apoios["x0"].cobrimento
    (mx,) = [p for p in lp.armacao.posicoes if p.papel == dm.MALHA_SUPERIOR and p.direcao == "x"]
    assert mx.trechos == [15, _cm(4.0 + 2 * (0.10 - cv)), 15]
    (my,) = [p for p in lp.armacao.posicoes if p.papel == dm.MALHA_SUPERIOR and p.direcao == "y"]
    assert my.trechos == [15, _cm(5.0 + 2 * (0.10 - cv)), 15]
    # a malha já dá a armadura de cima dos cantos (L.7c5): nenhuma barra de canto
    assert not [p for p in lp.armacao.posicoes if p.papel == ct.PAPEL_CANTO]


def test_fora_da_casa_de_maquinas_ou_desligado_sem_malha():
    """Desligado por padrão (D-1240, decisão do Eng. Rodrigo de 06/12/2026)."""
    for lp in (_processar("Cobertura")[0], _processar(criterios=())[0]):
        assert not [c for c in lp.dimensionamento.camadas if c.papel == dm.MALHA_SUPERIOR]
        assert len([c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA]) == 4
        assert all(c.bitola < 12.5 for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR)


def test_malha_na_planta_negativa_e_na_memoria():
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import memoria as me
    lp, ed, cob = _processar()
    doc = ld.documento(ed, cob, [lp], dm.SUPERIOR)
    papeis = [v[1] for v in doc.aplicacao["papeis"].values()]
    assert papeis.count(dm.MALHA_SUPERIOR) == 2
    titulos = [it.titulo for it in me.memoria_laje(lp)]
    assert sum(t.startswith("Malha superior: barras em") for t in titulos) == 2


# --- 2. momento volvente junto a cortina ----------------------------------------------------------------------------
@pytest.mark.norma("NBR 6118", "9.4.2.4")
def test_canto_junto_a_cortina_a_mao():
    lp = _lp()
    avisos = _armar(lp, apoiados=False, rigidos={("x0", "y0"): "cortina V1"})
    (pos,) = _canto(lp)
    assert pos.bitola == 10.0 and pos.trechos == [15, 185, 0]
    por = {(f.canto, f.direcao): f for f in pos.faixas}
    assert set(por) == {(("x0", "y0"), "x"), (("x0", "y0"), "y")}
    assert _ts(por[(("x0", "y0"), "x")]) == [0.30, 0.50, 0.70, 0.90, 1.10]
    assert _ts(por[(("x0", "y0"), "y")]) == [0.30, 0.50, 0.70, 0.90, 1.10]
    assert sorted(p[0] for p in por[(("x0", "y0"), "x")].eixo) == pytest.approx([-0.07, 1.78])
    assert len(avisos) == 2 and all("4,58 cm²/m" in a and "4,19 cm²/m" in a and "cortina V1" in a
                                    and "França 9501" in a for a in avisos)


def test_canto_da_cortina_prevalece_e_os_outros_seguem_pinheiro():
    lp = _lp()
    _armar(lp, rigidos={("x0", "y0"): "cortina V1"})
    cantos = {(f.canto, f.direcao): p.bitola for p in _canto(lp) for f in p.faixas}
    assert cantos[(("x0", "y0"), "x")] == 10.0
    assert cantos[(("x1", "y1"), "x")] == 6.3                     # Pinheiro (L.7c5), 2 ø6,3


def test_canto_de_borda_livre_nao_entra():
    pa = _painel()
    pa.apoios["y0"] = pn.Apoio("y0", "", "", 0.0, 0.025)
    lp = _lp()
    lp.painel.apoios["y0"] = pa.apoios["y0"]
    assert _armar(lp, apoiados=False, rigidos={("x0", "y0"): "cortina"}) == []


# --- 3. quais cantos ficam junto à cortina (hipóteses da D-1240) -----------------------------------------------------
def _pav(vigas=(), muros=(), cortinas=()):
    return SimpleNamespace(vigas=list(vigas), muros=list(muros), cortinas=list(cortinas))


def test_viga_que_simula_cortina():
    pa = _painel()
    v = SimpleNamespace(id="v", simula_cortina=True)
    assert vo.lados_rigidos(_pav([v]), pa, 1 / 3) != {}                       # os quatro lados usam a viga «v»
    pa2 = _painel()
    pa2.apoios["y0"] = pn.Apoio("y0", "c", "V1", 0.20, 0.03)
    r = vo.lados_rigidos(_pav([SimpleNamespace(id="v", simula_cortina=False),
                               SimpleNamespace(id="c", simula_cortina=True)]), pa2, 1 / 3)
    assert r == {"y0": {("x0", "y0"): "cortina (viga V1)", ("x1", "y0"): "cortina (viga V1)"}}


def test_cortina_de_estacas_so_em_parte_do_lado():
    """Cortina de 0 a 1,0 m ao longo do y0 (eixo das estacas a 0,05 do eixo da viga): a região do canto x0/y0 vai de
    0 a ℓx/3 = 1,333; a cortina cobre 1,0 ≥ metade → x0/y0 entra; a do x1/y0 (2,667 a 4,0) não."""
    pa = _painel()
    c = SimpleNamespace(nome="CE1", pontos=[(0.0, -0.05), (1.0, -0.05)], largura_viga=0.30)
    r = vo.lados_rigidos(_pav([SimpleNamespace(id="v", simula_cortina=False)], cortinas=[c]), pa, 1 / 3)
    assert r == {"y0": {("x0", "y0"): "cortina CE1"}}
    longe = SimpleNamespace(nome="CE2", pontos=[(0.0, -0.40), (4.0, -0.40)], largura_viga=0.30)
    # 0,40 > (0,20 + 0,30)/2 + 0,05 = 0,30: não acompanha a viga
    assert vo.lados_rigidos(_pav([SimpleNamespace(id="v", simula_cortina=False)], cortinas=[longe]), pa, 1 / 3) == {}


def test_muro_de_arrimo_sob_a_viga():
    """Muro L-INT com o aterro à esquerda, linha lançada em y = −0,10 de x = −1 a 5, topo de 20 cm: a linha do meio do
    topo fica a a + t/2 − a = 0,10 à esquerda da linha (y = 0), sobre o eixo da viga do y0 → os dois cantos do y0."""
    from estructo.modelo.muros import Muro
    pa = _painel()
    m = Muro("M1", pontos=[(-1.0, -0.10), (5.0, -0.10)], lado_aterro="Esquerdo", altura=2.5)
    r = vo.lados_rigidos(_pav([SimpleNamespace(id="v", simula_cortina=False)], muros=[m]), pa, 1 / 3)
    assert r == {"y0": {("x0", "y0"): "muro M1", ("x1", "y0"): "muro M1"}}


def test_pilar_parede_no_canto_no_pavimento():
    """Edifício da L.7c5 com o P1 (canto x0/y0) em 20 × 120 (120 > 5 × 20, pilar-parede pela 14.4.2.4): só esse
    canto recebe a armadura do volvente (As do maior positivo em ℓx/3); os outros três seguem a L.7c5."""
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, cob = _edificio()
    proj.criterios.append(Criterio("lajes_volvente_cortina", True, "edifício", ed.id))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 1.20
    assert vo.cantos_rigidos(ed, cob, lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id].painel,
                             1 / 3) == {("x0", "y0"): "pilar-parede P1"}
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    franca = [a for a in lp.avisos if "pilar-parede P1" in a]
    assert len(franca) == 2 and all("x0/y0" in a for a in franca)
    assert len([a for a in lp.avisos if "Pinheiro 11.10" in a]) == 6


def test_volvente_desligado():
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, cob = _edificio()
    cob.vigas[0].simula_cortina = True                                       # V1, lado y0
    proj.criterios.append(Criterio("lajes_volvente_cortina", True, "edifício", ed.id))
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert len([a for a in lp.avisos if "França 9501" in a]) == 4             # x0/y0 e x1/y0, duas direções
    proj.criterios.pop()                                                      # padrão: desligado (D-1240)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert not [a for a in lp.avisos if "França 9501" in a]
