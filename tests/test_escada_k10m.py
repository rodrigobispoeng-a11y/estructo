"""K.10m (pedido do Eng. Rodrigo de 13/11/2026 14h40 Cuiabá): ajuste manual do início e do fim da viga inclinada da
escada (desnível), para pequenos acertos da geometria.

Oráculo à mão (lance do K.9b1: L = 1,96, e = 0,175, p = 0,28, 7 degraus, placa h = 0,10; viga 20 × 40, altura
vertical h_v/cos α = 0,40 × 1,179247642 = 0,4716991; volume b·h_v·L/cos α = 0,1849060 m³):
- Balanço, desnível 5 cm no início e −3 cm no fim (positivo para baixo): o topo da viga, que era t_0 + s·e/p
  (t_0 = topo do 1.º degrau, d = 0), vira t_0 − 0,05 em s = 0 e t_0 + 7 × 0,175 + 0,03 = t_0 + 1,255 em s = L; o fundo
  fica 0,4716991 abaixo nas duas pontas; o volume não muda (cisalhamento vertical).
- Espinha sem espelho, desnível 5 cm no início e 3 cm no fim: d(s) = 0,05 − 0,02·s/1,96. A ligação desce com a viga:
  o degrau k vira o trapézio de alturas e + d(s_k) na frente e d(s_{k+1}) atrás. Degrau 3 (s de 0,84 a 1,12):
  d = 0,0414286 e 0,0385714; área (0,175 + 0,0414286 + 0,0385714)·0,28/2 = 0,0357; × 0,20 = 0,00714 m³. No lance:
  0,20·1,96·(0,175 + 0,05 + 0,03)/2 = 0,04998 m³; total 0,2352 + 0,1849060 + 0,04998 = 0,4700860 m³.
- Espinha com espelho ou desnível para cima: erro (D-274).
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada

HV = 0.40 * 1.179247642


def _pr(ed, e1):
    return {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}


def test_desnivel_da_viga_do_balanco():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo = "Balanço"
    assert (e1.viga_desnivel_inicio, e1.viga_desnivel_fim) == (0.0, 0.0)
    t0 = _pr(ed, e1)["0"].z1
    e1.viga_desnivel_inicio, e1.viga_desnivel_fim = 0.05, -0.03
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]
    viga = _pr(ed, e1)["viga"]
    no_pe = sorted(round(v[2], 9) for v in viga.vertices if v[0] == pytest.approx(5.0))
    no_topo = sorted(round(v[2], 9) for v in viga.vertices if v[0] == pytest.approx(6.96))
    assert no_pe == pytest.approx([t0 - 0.05 - HV] * 2 + [t0 - 0.05] * 2)
    assert no_topo == pytest.approx([t0 + 1.255 - HV] * 2 + [t0 + 1.255] * 2)
    assert viga.volume == pytest.approx(0.20 * 0.40 * 1.96 * 1.179247642, rel=1e-8)
    assert esc.volume_da_viga(e1) == pytest.approx(viga.volume, rel=1e-9)


def test_espinha_sem_espelho_a_ligacao_desce_com_a_viga():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo = "Espinha de peixe"
    e1.viga_desnivel_inicio, e1.viga_desnivel_fim = 0.05, 0.03
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]
    pr = _pr(ed, e1)
    t3, placa = pr["tri3"], pr["3"]
    assert t3.volume == pytest.approx(0.00714, rel=1e-8)
    assert t3.z1 == pytest.approx(placa.z0)
    assert t3.z0 == pytest.approx(placa.z0 - 0.175 - 0.0414286, abs=1e-7)
    assert esc.volume_dos_triangulos(e1) == pytest.approx(0.04998, rel=1e-9)
    assert sum(p.volume for k, p in pr.items() if k.startswith("tri")) == pytest.approx(0.04998, rel=1e-9)
    assert esc.volume(e1) == pytest.approx(0.4700860, abs=1e-7)
    # a ligação encosta na viga: o vértice de baixo da frente de cada degrau está no topo da viga deslocado
    viga = pr["viga"]
    topo_viga_em = {round(v[0], 6): v[2] for v in viga.vertices}
    pe_topo = max(z for x, z in ((v[0], v[2]) for v in viga.vertices) if x == pytest.approx(5.0))
    assert pe_topo == pytest.approx(pr["0"].z0 - 0.175 - 0.05)
    assert topo_viga_em


def test_validacao():
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_desnivel_fim = "Balanço", float("nan")
    assert any(p.caminho == "e.viga_desnivel_fim" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.tipo, e1.viga_desnivel_fim = "Espinha de peixe", -0.02                  # para cima: entraria nas placas
    assert any("só vale para baixo" in p.mensagem for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.viga_desnivel_fim, e1.degraus_com_espelho = 0.02, True                  # maciços ficariam soltos
    assert any("só vale para baixo" in p.mensagem for p in el.validar_escada(e1, "e") if p.severidade == ERRO)


def test_altura_minima_do_balanco_considera_o_desnivel():
    """D-274 (decisão de 13/11/2026 15h14): no balanço do K.10g (viga 20 × 20, posição dos degraus 0,05, placa 0,10),
    a vertical mínima era e + d_pos + placa = 0,325. Com a viga subindo 4 cm no fim (desnível −0,04), o fundo sobe junto
    e precisa de 0,325 + 0,04 = 0,365 → h_v = 0,365 / 1,179247642 = 0,309519. Descendo 5 cm no início (0,05 ≤ d_pos),
    a mínima não diminui abaixo da do lado sem desnível (0,325); descendo 8 cm (> 0,05), aviso: o topo da viga fica
    abaixo do topo dos degraus."""
    from estructo.modelo import AVISO
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_h, e1.posicao_degraus = "Balanço", 0.20, 0.05
    e1.viga_desnivel_fim = -0.04
    assert esc.altura_minima_da_viga(e1) == pytest.approx(0.365 / 1.179247642, rel=1e-9)
    e1.viga_desnivel_inicio, e1.viga_desnivel_fim = 0.05, 0.0
    assert esc.altura_minima_da_viga(e1) == pytest.approx(0.325 / 1.179247642, rel=1e-9)
    assert not any("abaixo do topo" in p.mensagem for p in el.validar_escada(e1, "e"))
    e1.viga_desnivel_inicio = 0.08
    assert any("abaixo do topo" in p.mensagem for p in el.validar_escada(e1, "e") if p.severidade == AVISO)
