"""D-2985 e D-2986 (VI.11f4d, 25/12/2026): vigas ao lado da treliçada, como o TQS da OBRA-10.

Oráculos à mão:
- D-2985 (VIGAS/RELGER.LST do TQS em Modelo VI: mesa da capa na flexão; FOR000xMSE.GRE: viga retangular). Viga 15 × 50 de 5 m com
  treliçada de capa 0,04 de um lado: rigidez da alma, A = 0,15·0,50 = 0,075 m² e I = 0,15·0,50³/12 = 1,5625e-3 m⁴; mesa da flexão pelo
  item 14.6.2.2 da NBR 6118, um lado só, 0,1·a com a = ℓ (biapoiada, ℓ entre 4,7 e 5,0 m): aba entre 0,47 e 0,50 m, espessura 0,04 m.
- D-2986 (FOR*M.GRE do TQS da OBRA-2, da OBRA-10 e da OBRA-12): entre a viga e a primeira vigota, sem barra os pedaços de 0 a 0,185 m e
  com barra os de 0,202 a 0,327 m, todos com blocos de 0,40 m de largura: limite de meio bloco, 0,20 m.
"""
from types import SimpleNamespace

import pytest

from estructo.analitico import grelha, portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

from test_portico_espacial import _portico_simples, _secao

VIGOTAS = FormaNervura("Teste treliçada", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, 0.0, 0.0, 0.0)


def _secao_no_vi(macica=False, capa=0.04, **criterios):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    ed.modelo_estrutural = "VI"
    cob = ed.pavimentos[1]
    cob.lajes.append(el.Laje("L1", tipo="Treliçada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                             espessura=0.12 + capa, nervura=el.NervuraLaje(VIGOTAS, capa, 0.0, 0.0)))
    if macica:
        cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(0.0, -3.0), (5.0, -3.0), (5.0, 0.0), (0.0, 0.0)], espessura=0.12))
    for chave, valor in {"portico_mesa_capa_nervurada": 1.0, **criterios}.items():       # como `grelha.mesas_do_portico` pede
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv)


def _abas(sec):
    d = dict(sec.dimensoes)
    return sorted((d.get("b_esq", 0.0), d.get("b_dir", 0.0))), max(d.get("hf_esq", 0.0), d.get("hf_dir", 0.0))


@pytest.mark.parametrize("macica", [False, True])
def test_mesa_da_capa_so_na_flexao(macica):
    sec = _secao_no_vi(macica)
    assert sec.area == pytest.approx(0.075, rel=1e-9) and sec.iy == pytest.approx(1.5625e-3, rel=1e-9)
    (menor, maior), hf = _abas(sec)
    assert 0.47 <= maior <= 0.50 and hf == pytest.approx(0.04)
    assert menor == (pytest.approx(maior) if macica else 0.0)          # uma aba só por vão (D-2327)


def test_capa_grossa_com_macica_mantem_a_rigidez_da_macica():
    """D-1415: com capa a partir da mínima, a viga fica em L só com a maciça, na rigidez e na flexão."""
    sec = _secao_no_vi(macica=True, capa=0.10)
    (menor, maior), hf = _abas(sec)
    assert menor == 0.0 and 0.47 <= maior <= 0.50 and hf == pytest.approx(0.12)
    assert sec.area == pytest.approx(0.075 + maior * 0.12, rel=1e-9)


def test_sem_o_criterio_a_viga_e_retangular():
    sec = _secao_no_vi(grelha_mesa_vi_na_flexao=0.0)
    assert _abas(sec)[0] == [0.0, 0.0] and sec.area == pytest.approx(0.075, rel=1e-9)


PILAR = [(-0.3, 4.8), (0.0, 4.8), (0.0, 5.2), (-0.3, 5.2)]


VIGA_ANTES = [(-0.19, 4.0), (0.0, 4.0), (0.0, 6.0), (-0.19, 6.0)]                 # face em 0, com a transversal em 5,0
VIGA_DEPOIS = [(a + 0.19 + 0.1, b) for a, b in VIGA_ANTES]                         # face em 0,1


def _pedacos(trechos, vigotas, fator=0.5, bloco=0.40, trav=True, pilares=(), vigas=(VIGA_ANTES,), direcao="x"):
    def gira(poli):
        return poli if direcao == "x" else [(b, a) for a, b in poli]
    g = SimpleNamespace(p=lambda _k: fator, _nerv={"trelicada": "y" if direcao == "x" else "x", "bloco": bloco,
                                                   "trav": {direcao: {5.0: 0.1} if trav else {}}},
                        pilares=[(None, gira(p), None) for p in pilares], faixas=[(None, None, None, [gira(v) for v in vigas])])
    return grelha._Gerador.sem_toco_da_viga_a_vigota(g, direcao, 5.0, trechos, vigotas)


@pytest.mark.parametrize("direcao", ["x", "y"])
@pytest.mark.parametrize("livre", [0.042, 0.050, 0.073, 0.144, 0.185])
def test_toco_ate_meio_bloco_sem_barra(livre, direcao):
    assert _pedacos([(0.0, livre)], [livre, livre + 0.49], direcao=direcao) == []


def test_toco_com_a_viga_do_outro_lado():
    assert _pedacos([(0.0, 0.1)], [0.0, -0.49], vigas=(VIGA_DEPOIS,)) == []


@pytest.mark.parametrize("livre", [0.202, 0.216, 0.233, 0.279, 0.327])
def test_a_partir_de_meio_bloco_tem_barra(livre):
    assert _pedacos([(0.0, livre)], [livre, livre + 0.49]) == [(0.0, livre)]


@pytest.mark.parametrize("muda", [dict(fator=0.0), dict(trav=False), dict(pilares=[PILAR]),      # D-2982: chega ao pilar
                                  dict(vigas=()),                                                 # muro, furo ou bordo
                                  dict(vigotas=[0.0, 0.1]),                                        # liga duas vigotas
                                  dict(vigotas=[0.05])])                                          # segue além da vigota
def test_o_que_fica(muda):
    vigotas = muda.pop("vigotas", [0.1])
    assert _pedacos([(0.0, 0.1)], vigotas, **muda) == [(0.0, 0.1)]
