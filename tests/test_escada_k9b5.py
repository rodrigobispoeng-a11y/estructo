"""K.9b5 (D-116): modelo da escada (lisa, plissada, espinha de peixe, em balanço).

Volumes à mão no lance do K.9b1 (L = 1,96, b = 1,20, h = 0,10, e = 0,175, p = 0,28, 1/cos α = 1,179247642):
- Plissada: dobra h × (e + p) = 0,1 × 0,455 = 0,0455 m² por degrau; 7 degraus × 0,0455 × 1,20 = 0,3822 m³ (igual a
  h (e + p)/p × L × b = 0,1625 × 2,352).
- Espinha de peixe e balanço, viga 20 × 40: placas 0,1 × 1,96 × 1,20 = 0,2352; viga 0,2 × 0,4 × 1,96 × 1,179247642 =
  0,1568 × 1,179247642 = 0,184906030; soma 0,420106030 m³.
Cargas no caso do K.9b2 (E1 de (0; 1,50) a (4; 1,50), u = (1; 0), largura 1,20, 1/cos α = 1,045843708), balanço com a
viga 20 × 40 à esquerda (faixa de y = 2,10 a 2,30; braço do meio da largura ao eixo da viga t = 0,70):
- PP: placas 0,1 × 4 × 1,2 = 0,48; viga 0,2 × 0,4 × 4 × 1,045843708 = 0,334669987; 0,814669987 m³ × 25 = 20,36674968 kN;
  metade 10,18337484 kN em cada ponta, na linha da viga; momento t × metade = 7,128362388 kN·m em torno de u.
- Revestimento 1,0 × 4,80 = 4,80 kN; metade 2,40; momento 1,68 kN·m.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha
from estructo.geometria import solidos
from estructo.modelo import ERRO, validar
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada
from test_escada_k9b2 import _caso as caso_k9b2
from test_escada_k9b2 import _da_escada


@pytest.mark.parametrize("tipo, volume", [("Lisa", 0.483159045), ("Plissada", 0.3822),
                                          ("Espinha de peixe", 0.420106030), ("Balanço", 0.420106030)])
def test_volume_por_tipo(tipo, volume):
    proj, _ed, _tipo, e1 = _com_escada()
    e1.tipo = tipo
    assert esc.volume(e1) == pytest.approx(volume, rel=1e-8)
    assert not [p for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho]


def test_validacao_do_tipo():
    proj, _ed, _tipo, e1 = _com_escada()
    e1.tipo = "Helicoidal"
    assert any("tipo de escada" in p.mensagem for p in validar(proj) if p.severidade == ERRO)
    e1.tipo, e1.viga_b = "Balanço", 0.0
    assert any("b e h positivos" in p.mensagem for p in validar(proj) if p.severidade == ERRO)


def test_linha_das_pontas_na_viga():
    _proj, ed, _tipo, e1 = caso_k9b2()
    e1.tipo = "Espinha de peixe"
    pe = next(p for p in ae.pontas(ed) if p.ponta == "pé")
    assert sorted(pe.pontos) == [pytest.approx((0.0, 1.4)), pytest.approx((0.0, 1.6))] and pe.braco_torcao == 0.0
    e1.tipo = "Balanço"
    pe = next(p for p in ae.pontas(ed) if p.ponta == "pé")
    assert sorted(pe.pontos) == [pytest.approx((0.0, 2.1)), pytest.approx((0.0, 2.3))]
    assert pe.braco_torcao == pytest.approx(0.70)


def test_balanco_forca_e_momento_nas_pontas():
    proj, ed, tipo, e1 = caso_k9b2()
    e1.tipo = "Balanço"
    for g, viga in ((cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=1), tipo.id), "VE1"),
                    (cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id), "V3")):
        soma, alvos = _da_escada(g)
        assert soma == pytest.approx({"PP": 10.18337484, "Permanente": 2.40}, rel=1e-6) and alvos == {viga}
        momentos = {c.caso: c.momento for c in g.cargas_concentradas if c.origem[0].elemento_id == "E1"}
        assert momentos["PP"] == pytest.approx((7.128362388, 0.0, 0.0), rel=1e-6)
        assert momentos["Permanente"] == pytest.approx((1.68, 0.0, 0.0), rel=1e-6)
        assert "K9-ESCADA-TORCAO" in {d.codigo for d in g.diagnosticos}


def test_lisa_sem_momento_e_solidos_por_tipo():
    proj, ed, tipo, e1 = caso_k9b2()
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    assert not [c for c in g.cargas_concentradas if c.origem[0].elemento_id == "E1"]
    n = {}
    for t in ("Lisa", "Plissada", "Espinha de peixe", "Balanço"):
        e1.tipo = t
        n[t] = len(solidos.solidos_da_escada(ed, e1, tipo.id))
    assert n == {"Lisa": 7, "Plissada": 14, "Espinha de peixe": 14, "Balanço": 14}
    assert len(esc.linhas_da_planta(e1)) == 6 + 3 + 4          # degraus, seta, faces e pontas da viga do balanço
