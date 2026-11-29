"""PS.6b: as reações da piscina elevada como cargas no edifício (D-834).

O pavimento «Tipo» de `test_cargas_k4a._caso` (cota 3,00; vigas V1 a V4 de 20 × 50 nos eixos x = 0; 4 e y = 0; 2,5), sem a
L1 e com uma piscina elevada sobre as vigas: fundo LF1 de −0,10 a 4,10 × −0,10 a 2,60, h = 0,25, rebaixo 1,20 (topo
1,80); parede PA1 de t = 0,20 pelos eixos das vigas, topo na cota da planta (3,00); folga do extravasor 0,10 (N.A.
2,90).

Contas à mão (cascas pela superfície média, ADR-0012):
- fundo: 25·4,20·2,70·0,25 = 70,875 kN;
- paredes: da superfície média do fundo (1,675) ao topo (3,00) = 1,325; perímetro pelos eixos 2·(4,00 + 2,50) = 13,00;
  25·0,20·1,325·13,00 = 86,125 kN;
- água: face interna de 0,10 a 3,90 × 0,10 a 2,40 = 3,80·2,30 = 8,74 m², altura 2,90 − 1,80 = 1,10: 96,14 kN;
- caso Permanente (fundo e paredes): 157,00 kN; caso Variável (água, decisão do Eng. Rodrigo de 29/11/2026):
  96,14 kN; pela simetria, o centro de cada uma em (2,00; 1,25). A LF1 sai da grelha e do somatório (o peso dela vem pelas reações).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from estructo.modelo import elementos as el
from estructo.modelo.piscinas import Parede, Piscina

from test_cargas_k4a import _caso

PP = 70.875 + 86.125
AGUA = 96.14


def _elevada():
    proj, ed, tipo, laje = _caso()
    tipo.lajes.remove(laje)
    lf = el.Laje("LF1", contorno=[(-0.1, -0.1), (4.1, -0.1), (4.1, 2.6), (-0.1, 2.6)], espessura=0.25, rebaixo=1.2)
    tipo.lajes.append(lf)
    pa = Parede(nome="PA1", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5), (0.0, 0.0)], espessura=0.2,
                altura=1.45)
    tipo.paredes.append(pa)
    pis = Piscina(nome="PIS1", paredes=[pa.id], lajes=[lf.id], folga_agua=0.10, elevada=True)
    tipo.piscinas.append(pis)
    return proj, ed, tipo, lf


def test_somatorio_com_a_piscina_pelas_reacoes():
    proj, ed, tipo, lf = _elevada()
    s = som.somar(proj, ed, tipo.id)
    assert not [p for p in s.parcelas if p.elemento_id == lf.id]
    pp, agua = [x for x in s.parcelas if x.parte == "piscina"]
    assert (pp.caso, pp.total) == ("Permanente", pytest.approx(PP, rel=1e-4))
    assert (agua.caso, agua.total) == ("Variável", pytest.approx(AGUA, rel=1e-4))


def test_grelha_recebe_as_reacoes_nas_vigas():
    proj, ed, tipo, lf = _elevada()
    snap = grelha.gerar(proj, ed, tipo.id, 1)
    assert not [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == lf.id]
    g = cg.carregar_grelha(proj, ed, snap, tipo.id, 1)
    assert any(c.origem[0].motivo == "carga_piscina" for c in g.cargas_concentradas)
    b = cg.balanco(g)
    for caso, total in (("Permanente", PP), ("Variável", AGUA)):
        f, my, mx = b[caso]
        assert f == pytest.approx(total, rel=1e-4)
        assert my == pytest.approx(total * 1.25, rel=1e-4) and mx == pytest.approx(total * 2.0, rel=1e-4)


def test_marca_elevada_no_arquivo_e_no_painel(tmp_path):
    from estructo.modelo import arquivo
    from estructo_ui.janelas import elementos as je
    proj, ed, tipo, _lf = _elevada()
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    assert lido.edificios[0].pavimentos[1].piscinas[0].elevada is True
    prop = next(p for p in je.DESCRICAO_PISCINA.propriedades if p.chave == "elevada")
    assert prop.opcoes == je.SIM_NAO
    assert je.AtributosPiscina(tipo.piscinas[0], tipo, ed).get("elevada") is True
