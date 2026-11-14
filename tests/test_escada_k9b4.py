"""K.9b4 (D-116): degraus acabados e camadas. Lance E1 do caso K.9b2 (Tipo na cota 3,00; de (0; 1,50) a (4; 1,50),
largura 1,20, laje de 10 cm, espelho acabado 17,5 cm, piso 4/7 m; pé no desnível 1,40, topo no nível da planta).

Contas à mão (piso acabado de partida em S0 + c_pé; degrau acabado k em S0 + c_pé + k·e; concreto em − c_d):
- Caso A: c_d = 3 cm, c_pé = 5 cm, c_topo = 5 cm. Desnível acabado = 1,40 + 0,05 − 0,05 = 1,40 = 8 × 0,175.
  Espelhos de concreto: 1.º = 0,175 + 0,05 − 0,03 = 0,195; seis de 0,175; último = 0,175 + 0,03 − 0,05 = 0,155;
  soma 0,195 + 1,050 + 0,155 = 1,400 (a subida estrutural). Primeiro degrau de concreto: topo em 1,60 + 0,195 = 1,795.
- Caso B: desnível estrutural 1,36 (pé no desnível 1,36), c_d = 3 cm, c_pé = 2 cm, c_topo = 6 cm. Desnível acabado =
  1,36 + 0,06 − 0,02 = 1,40 = 8 × 0,175. 1.º = 0,175 + 0,02 − 0,03 = 0,165; último = 0,175 + 0,03 − 0,06 = 0,145;
  soma 0,165 + 1,050 + 0,145 = 1,360.
- O perfil de concreto é o acabado deslocado: a espessura média em projeção não muda (D-115), nem o peso próprio.
- Caso C: desnível estrutural 1,225 e c_topo = 17,5 cm (c_d = c_pé = 0): acabado 1,40, n = 8, último espelho de
  concreto 0,175 + 0 − 0,175 = 0: erro.
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO, validar
from estructo.modelo import escadas as esc

from test_escada_k9b2 import _caso


def _erros(proj):
    return [p.mensagem for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho]


def test_caso_a_espelhos_de_concreto_e_3d():
    proj, ed, tipo, e1 = _caso()
    volume_sem = esc.volume(e1)
    e1.camada_degraus, e1.camada_pe, e1.camada_topo = 0.03, 0.05, 0.05
    assert esc.subida_acabada(e1) == pytest.approx(1.40) and esc.numero_de_espelhos(e1) == 8
    concreto = esc.espelhos_de_concreto(e1)
    assert concreto == pytest.approx([0.195] + [0.175] * 6 + [0.155])
    assert sum(concreto) == pytest.approx(1.40)
    assert esc.volume(e1) == pytest.approx(volume_sem, rel=1e-12)
    (lisa,) = solidos.solidos_da_escada(ed, e1, tipo.id)      # K.9b7: a lisa é um poliedro só
    pisos = sorted({round(v[2], 9) for v in lisa.vertices})
    assert 1.795 in [pytest.approx(z) for z in pisos]                 # o piso do primeiro degrau de concreto
    assert not any(1.60 + 1e-9 < z < 1.795 - 1e-9 and z > lisa.z0 + 0.12 for z in pisos)
    assert not _erros(proj)


def test_caso_b_camadas_diferentes():
    proj, ed, tipo, e1 = _caso()
    e1.desnivel_inicio = 1.36
    e1.camada_degraus, e1.camada_pe, e1.camada_topo = 0.03, 0.02, 0.06
    assert esc.numero_de_espelhos(e1) == 8
    concreto = esc.espelhos_de_concreto(e1)
    assert (concreto[0], concreto[-1]) == (pytest.approx(0.165), pytest.approx(0.145))
    assert sum(concreto) == pytest.approx(1.36)
    assert not _erros(proj)


def test_caso_c_e_camada_negativa_sao_erro():
    proj, ed, tipo, e1 = _caso()
    e1.desnivel_inicio, e1.camada_topo = 1.225, 0.175
    assert esc.espelhos_de_concreto(e1)[-1] == pytest.approx(0.0, abs=1e-12)
    assert any("sem altura" in m for m in _erros(proj))
    e1.desnivel_inicio, e1.camada_topo, e1.camada_pe = 1.40, 0.0, -0.01
    assert any("camadas" in m for m in _erros(proj))


def test_sem_camadas_nada_muda():
    _proj, _ed, _tipo, e1 = _caso()
    assert esc.espelhos_de_concreto(e1) == pytest.approx([0.175] * 8)
    assert esc.deslocamento_do_concreto(e1) == 0.0


def test_painel_mostra_os_espelhos_de_concreto():
    from estructo_ui.janelas import elementos as jel
    _proj, _ed, tipo, e1 = _caso()
    e1.camada_degraus, e1.camada_pe, e1.camada_topo = 0.03, 0.05, 0.05
    a = jel.AtributosEscada(e1, tipo)
    assert (a.get("primeiro_concreto"), a.get("ultimo_concreto")) == ("19,5 cm", "15,5 cm")
    assert a.campos_do_dominio({"camada_pe": 0.04, "primeiro_concreto": "x"}) == {"camada_pe": 0.04}
