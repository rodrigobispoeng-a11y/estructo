"""K.10g (pedidos do Eng. Rodrigo de 13/11/2026 16h4x): degraus com ou sem espelho na espinha de peixe e no balanço
(padrão sem espelho: placas soltas de espessura h sobre a viga); no balanço, posição dos degraus em relação à viga e
altura da viga ajustada à geometria dos degraus.

Oráculo à mão no lance do K.9b1 (L = 1,96, b = 1,20, h = 0,10, e = 0,175, p = 0,28, 7 degraus, 1/cos α = 1,179247642,
área projetada A = L·b = 2,352 m²; viga 20 × 40: b·h·L/cos α = 0,184906030 m³):
- sem espelho (placa h): h·A = 0,2352; com espelho (degrau maciço): e·A = 0,4116.
  Espinha ou balanço sem espelho: 0,2352 + 0,184906030 = 0,420106030 m³; com espelho: 0,596506030 m³.
- Balanço, viga lateral; topo da viga na reta z = t_0 + d + s·e/p (t_0 = topo do primeiro degrau, d = posição dos
  degraus: quanto o topo da viga passa acima do topo do degrau no começo dele). Para o degrau k (s de k·p a (k+1)·p,
  z de t_k − placa a t_k, t_k = t_0 + k·e) caber na face da viga: topo da viga em s = k·p ≥ t_k (vale com d ≥ 0) e
  fundo em s = (k+1)·p ≤ t_k − placa → altura vertical h_v/cos α ≥ e + d + placa.
  Com d = 0,05 e placa h = 0,10: vertical mínima 0,175 + 0,05 + 0,10 = 0,325 → h_v mínima = 0,325 / 1,179247642 =
  0,275600... Viga de 0,20 × 0,20 é aumentada para 0,2756 (aviso); volume da viga = b·L·(vertical) = 0,20 × 1,96 ×
  0,325 = 0,1274 m³; total 0,2352 + 0,1274 = 0,3626 m³.
- Espinha sem espelho: as placas assentam na viga pela aresta de trás (a viga sobe e/p por metro e não pode furar a
  placa): topo da viga em s = (k+1)·p igual ao fundo da placa k, t_k − h → topo em s = 0: t_0 − e − h.
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import AVISO, ERRO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada

UM_SOBRE_COS = 1.179247642


def _prismas(ed, e1):
    return {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}


def test_padroes():
    e = el.Escada()
    assert (e.degraus_com_espelho, e.posicao_degraus) == (None, 0.0)
    for tipo, esperado in (("Espinha de peixe", False), ("Balanço", False), ("Lisa", True), ("Plissada", True)):
        e.tipo = tipo
        assert esc.com_espelho(e) is esperado
    e.tipo = "Balanço"
    e.degraus_com_espelho = True
    assert esc.com_espelho(e) is True


# K.10k (pedido de 13/11/2026 14h30): a espinha sem espelho ganhou os triângulos de ligação, b·e·L/2 = 0,0343 m³
# (oráculo à mão em test_escada_k10k.py): 0,420106030 + 0,0343 = 0,454406030 m³
@pytest.mark.parametrize("tipo, com, volume", [("Espinha de peixe", None, 0.454406030),
                                               ("Espinha de peixe", True, 0.596506030),
                                               ("Balanço", None, 0.420106030),
                                               ("Balanço", True, 0.596506030),
                                               ("Balanço", False, 0.420106030)])
def test_volume_com_e_sem_espelho(tipo, com, volume):
    *_r, e1 = _com_escada()
    e1.tipo, e1.degraus_com_espelho = tipo, com
    assert esc.volume(e1) == pytest.approx(volume, rel=1e-8)


def test_altura_minima_da_viga_do_balanco():
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_h, e1.posicao_degraus = "Balanço", 0.20, 0.05
    assert esc.altura_minima_da_viga(e1) == pytest.approx(0.325 / UM_SOBRE_COS, rel=1e-8)
    assert esc.altura_da_viga(e1) == pytest.approx(0.275600, abs=1e-6)
    assert esc.volume_da_viga(e1) == pytest.approx(0.1274, rel=1e-8)
    assert esc.volume(e1) == pytest.approx(0.3626, rel=1e-8)
    avisos = [p.mensagem for p in el.validar_escada(e1, "e") if p.severidade == AVISO]
    assert any("aumentada" in m and "27,6" in m for m in avisos)
    e1.viga_h = 0.40                                              # comporta: sem aviso, h informado
    assert esc.altura_da_viga(e1) == pytest.approx(0.40)
    assert not any("aumentada" in p.mensagem for p in el.validar_escada(e1, "e"))


def test_espinha_nao_tem_altura_minima():
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_h = "Espinha de peixe", 0.05
    assert esc.altura_da_viga(e1) == pytest.approx(0.05)


def test_validacao_dos_campos():
    *_r, e1 = _com_escada()
    e1.tipo = "Balanço"
    e1.posicao_degraus = -0.01
    assert any(p.caminho == "e.posicao_degraus" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.posicao_degraus, e1.degraus_com_espelho = 0.0, "sim"
    assert any(p.caminho == "e.degraus_com_espelho" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)


def test_3d_balanco_degraus_na_face_da_viga():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo, e1.viga_h, e1.posicao_degraus = "Balanço", 0.20, 0.05
    pr = _prismas(ed, e1)
    t0 = pr["0"].z1
    assert pr["0"].altura == pytest.approx(0.10)                  # placa h, sem espelho
    viga = pr["viga"]
    assert viga.volume == pytest.approx(0.1274, rel=1e-8)
    # topo da viga em s = 0: t_0 + d; fundo: t_0 + d − 0,325; em s = L: + 7 × 0,175
    zs = sorted({round(v[2], 9) for v in viga.vertices})
    assert zs == pytest.approx(sorted([t0 + 0.05 - 0.325, t0 + 0.05, t0 + 0.05 - 0.325 + 1.225, t0 + 0.05 + 1.225]))
    for k in range(7):                                          # cada degrau dentro da altura da viga
        degrau = pr[str(k)]
        topo_viga_no_inicio = t0 + 0.05 + k * 0.175
        fundo_viga_no_fim = t0 + 0.05 - 0.325 + (k + 1) * 0.175
        assert topo_viga_no_inicio >= degrau.z1 - 1e-9 and fundo_viga_no_fim <= degrau.z0 + 1e-9


def test_3d_balanco_com_espelho():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo, e1.degraus_com_espelho = "Balanço", True
    assert _prismas(ed, e1)["0"].altura == pytest.approx(0.175)


def test_3d_espinha_sem_espelho_placas_sobre_a_viga():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo = "Espinha de peixe"
    pr = _prismas(ed, e1)
    t0 = pr["0"].z1
    assert pr["0"].altura == pytest.approx(0.10)
    topo_s0 = t0 - 0.175 - 0.10
    viga = pr["viga"]
    assert max(v[2] for v in viga.vertices) == pytest.approx(topo_s0 + 7 * 0.175)
    assert viga.z0 == pytest.approx(topo_s0 - 0.40 * UM_SOBRE_COS)
    for k in range(7):                                          # a viga toca o fundo da placa na aresta de trás
        assert topo_s0 + (k + 1) * 0.175 == pytest.approx(pr[str(k)].z0)


def test_painel():
    from estructo_ui.janelas import elementos as jel
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_h, e1.posicao_degraus = "Balanço", 0.20, 0.05
    a = jel.AtributosEscada(e1)
    assert a.get("degraus_com_espelho") == jel.ESPELHO_DO_TIPO
    assert a.get("altura_viga_usada") == "27,6 cm (aumentada para os degraus)"
    assert a.campos_do_dominio({"degraus_com_espelho": jel.ESPELHO_DO_TIPO}) == {"degraus_com_espelho": None}
    assert a.campos_do_dominio({"degraus_com_espelho": True, "altura_viga_usada": "x"}) == {"degraus_com_espelho": True}
    e1.tipo = "Lisa"
    assert a.get("altura_viga_usada") == "—"
    chaves = [p.chave for p in jel.DESCRICAO_ESCADA.propriedades]
    assert {"degraus_com_espelho", "posicao_degraus", "altura_viga_usada"} <= set(chaves)
