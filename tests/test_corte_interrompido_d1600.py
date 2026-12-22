"""D-1600 (10/12/2026, OBRA-7 × entrega 801–803): o pavimento tipo repetido muitas vezes sai interrompido no corte do
edifício («INTERRUPÇÃO PAV. TIPO 04 AO PAV. TIPO 13»), com a primeira e a última ocorrência desenhadas.

Oráculo à mão: TERREO na cota 0, TIPO na cota 3 com pé-direito 3 e 6 repetições (3, 6, 9, 12, 15 e 18), COB na 21. Tira
de 0,5 m acima da 1ª ocorrência (za = 3,5) a 0,5 m acima da penúltima (zb = 15,5); o vão fica com 3 pés-direitos (9 m),
então o que está acima de zb desce 12 − 9 = 3 m. Um pilar de 0 a 21 vira [0; 3,5] e [12,5; 18]; os níveis 6, 9, 12 e
15 saem; a cobertura (21) fica na altura 18 do desenho."""
import pytest

from estructo.desenho import cortes_edificio as ce
from estructo.modelo import Edificio, Pavimento


def _edificio(repeticoes=6):
    e = Edificio(nome="teste")
    e.pavimentos = [Pavimento(nome="TERREO", cota=0.0, pe_direito=0.0),
                    Pavimento(nome="TIPO", cota=3.0, pe_direito=3.0, repeticoes=repeticoes),
                    Pavimento(nome="COB", cota=3.0 + 3.0 * repeticoes, pe_direito=3.0)]
    return e


def test_trecho_interrompido_do_tipo_repetido():
    za, zb, vao, texto = ce.trecho_interrompido(_edificio())
    assert (za, zb, vao) == pytest.approx((3.5, 15.5, 9.0))
    assert texto == "INTERRUPÇÃO PAV. TIPO 2 AO PAV. TIPO 5"


def test_poucas_repeticoes_nao_interrompem():
    assert ce.trecho_interrompido(_edificio(3)) is None


def test_pilar_partido_e_niveis_de_dentro_saem():
    ed = _edificio()
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p1", "Pilar", 0.0, 0.3, 0.0, 21.0, 0.0, (3.0, 6.0, 18.0, 21.0))]
    g.cortados = [ce.Retangulo("v", "Viga", 0.0, 4.0, 8.5, 9.0)]          # viga do meio: sai
    g.niveis = [(c, "") for c in (0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0)]
    ce.interromper_repeticoes(g, ed)
    assert [(r.z0, r.z1) for r in g.vistos] == [pytest.approx((0.0, 3.5)), pytest.approx((12.5, 18.0))]
    assert g.vistos[0].topos == pytest.approx((3.0,)) and g.vistos[1].topos == pytest.approx((15.0, 18.0))
    assert g.cortados == []
    assert [c for c, _n in g.niveis] == [0.0, 3.0, 18.0, 21.0]
    assert g.y(21.0) == pytest.approx(18.0) and g.y(3.0) == pytest.approx(3.0)


def test_dxf_tem_o_texto_e_as_linhas_da_interrupcao():
    ed = _edificio()
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p1", "Pilar", 0.0, 0.3, 0.0, 21.0, 0.0, (21.0,))]
    g.niveis = [(c, "") for c in (0.0, 3.0, 6.0, 18.0, 21.0)]
    ce.interromper_repeticoes(g, ed)
    from types import SimpleNamespace
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 100, g)
    msp = dxf.modelspace()
    textos = [t.dxf.text for t in msp.query('TEXT[layer=="CORTE-INTERRUPCAO"]')]
    assert textos == ["INTERRUPÇÃO PAV. TIPO 2 AO PAV. TIPO 5"]
    ys = {round(e.dxf.start.y) for e in msp.query('LINE[layer=="CORTE-INTERRUPCAO"]')}
    assert ys == {3500, 12500}
    # a medida de piso a piso não atravessa o vão: 3,00 (0 → 3) e 3,00 (18 → 21), nada de 15,00
    medidas = [t.dxf.text for t in msp.query('TEXT[layer=="CORTE-NIVEL"]') if t.dxf.rotation == 90.0]
    assert "15,00" not in medidas and medidas.count("3,00") == 2


def test_escala_do_corte_no_maximo_1_75():
    """Eng. Rodrigo (10/12/2026): cortes em 1:50 ou 1:75 no máximo. Um pilar de 50 m não cabe em 260 mm em 1:75
    (50 000 / 75 = 667 mm): fica 1:75 (a folha cresce), não 1:200."""
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p1", "Pilar", 0.0, 0.3, 0.0, 50.0)]
    assert ce.escala_que_cabe(g, 600.0, 260.0) == 200
    assert ce.escala_que_cabe(g, 600.0, 260.0, ce.ESCALAS_CORTE) == 75
