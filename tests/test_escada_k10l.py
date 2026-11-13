"""K.10l (pedido do Eng. Rodrigo de 13/11/2026 14h32 Cuiabá): pisada sempre múltipla de 5 cm; o espelho pode ser
quebrado (subida / n); a sobra da linha de subida vai para a primeira ou a última pisada (ajuste).

Oráculos à mão:
1. Lançamento, 2,88 m em 5,00 m, faixas padrão (Blondel 0,63–0,65, espelho 0,16–0,18, piso 0,28–0,32), módulo 5 cm:
   o único piso múltiplo de 5 cm na faixa é 0,30; 2e + 0,30 na faixa → e de 0,165 a 0,175 → n = 2,88/e de 16,46 a
   17,45 → n = 17, e = 2,88/17 = 0,169412, 2e + p = 0,638824. São 16 pisos: 15 de 0,30 (4,50 m) e o ajuste
   5,00 − 4,50 = 0,50 m.
2. 3,06 m em 5,00 m: e de 0,165 a 0,175 → n de 17,49 a 18,55 → n = 18, e = 0,17; 17 pisos: 16 × 0,30 = 4,80 e o
   ajuste 0,20.
3. Desempate pelo ajuste: 2,88 m em 5,00 m com Blondel 0,60–0,66: e de 0,15 a 0,18 → n de 16 a 19,2; n = 19 dá
   e = 0,1516 < 0,16 (fora); n = 16, 17 e 18 atendem com p = 0,30, e os ajustes são 5,00 − 14·0,30 = 0,80,
   5,00 − 15·0,30 = 0,50 e 5,00 − 16·0,30 = 0,20; distâncias à faixa do piso 0,48, 0,18 e 0,08 → n = 18
   (e = 0,16).
4. Geometria (lance do K.9b1: L = 1,96, e = 0,175, 8 espelhos, 7 pisos, h = 0,10, b = 1,20) com piso 0,25: 6 × 0,25
   = 1,50 e o ajuste 0,46 no último (ou no primeiro). Lisa: a linha dos degraus é a poligonal pelos cantos (s_k, k·e),
   inclinações m1 = e/0,25 = 0,7 e m2 = e/0,46 = 0,380435; 1/cos: u1 = √(1 + m1²) = 1,220656, u2 = √(1 + m2²) =
   1,069921. O fundo é paralelo a cada trecho, a h na perpendicular (h·u na vertical); as duas retas do fundo se
   cortam em s* = 1,5 + h(u1 − u2)/(m1 − m2) (onde a altura vertical h·u1 + (m2 − m1)(s − 1,5) do primeiro trecho,
   medida até a poligonal, vale h·u2). Área do perfil = e·L/2 (os triângulos dos degraus) + h·u1·s*
   + (m2 − m1)(s* − 1,5)²/2 + h·u2·(L − s*) = 0,404170 m²; volume × 1,20 = 0,485004 m³.
   Viga da espinha (h_v = 0,40), a mesma conta sem os degraus: s*' = 1,5 + 0,40(u1 − u2)/(m1 − m2).
"""
import math

import pytest

from estructo.geometria import solidos
from estructo.modelo import AVISO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada

E, L, B, H = 0.175, 1.96, 1.20, 0.10
M1, M2 = E / 0.25, E / 0.46
U1, U2 = math.sqrt(1 + M1 ** 2), math.sqrt(1 + M2 ** 2)


def _area_poligonal(h):
    s = 1.5 + h * (U1 - U2) / (M1 - M2)
    return h * U1 * s + (M2 - M1) * (s - 1.5) ** 2 / 2 + h * U2 * (L - s)


def test_lancamento_pisada_multipla_de_5_cm():
    n, e, p, ok = esc.degraus_por_conforto(2.88, 5.0)
    assert (n, ok) == (17, True)
    assert (e, p) == (pytest.approx(2.88 / 17), pytest.approx(0.30))
    assert 2 * e + p == pytest.approx(0.638824, abs=1e-6)
    n, e, p, ok = esc.degraus_por_conforto(3.06, 5.0)
    assert (n, ok, e, p) == (18, True, pytest.approx(0.17), pytest.approx(0.30))


def test_desempate_pelo_ajuste_mais_perto_da_faixa_do_piso():
    lim = {**esc.limites_de_conforto(), "blondel_min": 0.60, "blondel_max": 0.66}
    n, e, p, ok = esc.degraus_por_conforto(2.88, 5.0, lim)
    assert (n, ok, e, p) == (18, True, pytest.approx(0.16), pytest.approx(0.30))


def test_modulo_do_piso_nos_criterios():
    assert esc.limites_de_conforto()["modulo_piso"] == pytest.approx(0.05)
    lim = {**esc.limites_de_conforto(), "modulo_piso": 0.01}
    n, e, p, ok = esc.degraus_por_conforto(2.88, 5.0, lim)
    assert round(p / 0.01, 6) == round(p / 0.01)                       # múltiplo de 1 cm
    assert ok


def test_pisos_com_ajuste_no_ultimo_e_no_primeiro():
    *_r, e1 = _com_escada()
    assert esc.pisos(e1) == pytest.approx([0.28] * 7)                   # sem sobra: todos iguais
    assert e1.ajuste_piso == "Último"
    e1.piso = 0.25
    assert esc.pisos(e1) == pytest.approx([0.25] * 6 + [0.46])
    e1.ajuste_piso = "Primeiro"
    assert esc.pisos(e1) == pytest.approx([0.46] + [0.25] * 6)
    xs = [min(q[0] for q in c) for c, _k in esc.degraus(e1)]
    assert xs == pytest.approx([5.0, 5.46, 5.71, 5.96, 6.21, 6.46, 6.71])


def test_volume_e_malha_da_lisa_com_ajuste():
    proj, ed, tipo, e1 = _com_escada()
    e1.piso = 0.25
    area = E * L / 2 + _area_poligonal(H)
    assert area == pytest.approx(0.404170, abs=1e-6)
    assert esc.volume(e1) == pytest.approx(area * B, rel=1e-9)
    (malha,) = solidos.solidos_do_elemento(ed, e1.id)
    assert malha.volume == pytest.approx(area * B, rel=1e-9)
    # o último degrau (o do ajuste) vai de 1,50 a 1,96 na linha
    topo = max(v[2] for v in malha.vertices)
    no_topo = sorted({round(v[0], 9) for v in malha.vertices if v[2] == pytest.approx(topo)})
    assert no_topo == pytest.approx([6.5, 6.96])


def test_viga_da_espinha_com_ajuste_e_triangulos():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo, e1.piso = "Espinha de peixe", 0.25
    viga = 0.20 * _area_poligonal(0.40)
    assert esc.volume_da_viga(e1) == pytest.approx(viga, rel=1e-9)
    assert esc.volume_dos_triangulos(e1) == pytest.approx(0.20 * E * L / 2, rel=1e-12)
    pr = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}
    assert pr["viga"].volume == pytest.approx(viga, rel=1e-9)
    assert pr["tri6"].volume == pytest.approx(0.20 * E * 0.46 / 2, rel=1e-9)     # o do piso de ajuste
    assert pr["tri0"].volume == pytest.approx(0.20 * E * 0.25 / 2, rel=1e-9)


def test_sem_sobra_o_volume_nao_muda():
    *_r, e1 = _com_escada()
    for tipo, volume in (("Lisa", 0.483159045), ("Plissada", 0.3822), ("Balanço", 0.420106030)):
        e1.tipo = tipo
        assert esc.volume(e1) == pytest.approx(volume, rel=1e-8)


def test_validacao_do_ajuste():
    *_r, e1 = _com_escada()
    e1.ajuste_piso = "Meio"
    assert any(p.caminho == "e.ajuste_piso" for p in el.validar_escada(e1, "e"))
    e1.ajuste_piso, e1.piso = "Último", 0.40                           # 6 × 0,40 = 2,40 > 1,96: não cabe
    avisos = [p.mensagem for p in el.validar_escada(e1, "e") if p.severidade == AVISO]
    assert any("não comporta" in m for m in avisos)
    assert esc.pisos(e1) == pytest.approx([0.28] * 7)                   # sem ajuste possível: divide igual


def test_ajuste_fora_da_faixa_vai_para_a_central():
    """Lance do K.9b1 com piso 0,25: ajuste 0,46 fora de 0,28–0,32 (e 2e + p = 0,60 fora de 0,63–0,65): um ESC-01."""
    from estructo import avisos as av
    proj, ed, tipo, e1 = _com_escada()
    e1.piso = 0.25
    (a,) = av.avisos_das_escadas(proj, ed)
    assert "piso de ajuste (último) 46,0 cm (faixa 28,0 a 32,0)" in a.mensagem
    e1.piso = 0.28                                                      # sem sobra, só o conforto normal
    assert all("ajuste" not in x.mensagem for x in av.avisos_das_escadas(proj, ed))


def test_ajuste_curto_no_ultimo_nao_dobra_o_perfil():
    """Revisão do K.10l: piso de ajuste curto e íngreme no último degrau; as retas do fundo se cortariam além de L. O
    fundo fica a reta do trecho normal (paralela a h·u1) até L, e a área entre a poligonal e ela é
    h·u1·L + (m2 − m1)·a²/2 (no trecho do ajuste a poligonal sobe (m2 − m1)·(s − s_a) acima da reta).
    - Lisa do K.9b1 com piso 0,315: a = 1,96 − 6 × 0,315 = 0,07; m1 = 0,555556, u1 = 1,149197; m2 = 2,5;
      s* = 1,89 + 0,10(u1 − u2)/(m1 − m2) = 1,9696 > 1,96. Área = 0,10 × 1,149197 × 1,96 + 1,944444 × 0,07²/2
      + e·L/2 (0,1715) = 0,400480 m²; volume × 1,20 = 0,480576 m³.
    - Espinha com viga 20 × 40 e piso 0,30: a = 0,16, m1 = 0,583333, u1 = 1,157704, m2 = 1,09375; s* = 2,05 > 1,96.
      Área da viga = 0,40 × 1,157704 × 1,96 + 0,510417 × 0,16²/2 = 0,914173 m²; volume × 0,20 = 0,182835 m³."""
    proj, ed, tipo, e1 = _com_escada()
    e1.piso = 0.315
    perfil = esc.perfil_da_lisa(e1)
    assert max(q[0] for q in perfil) == pytest.approx(L)
    assert esc.volume(e1) == pytest.approx(0.480576, abs=1e-6)
    (malha,) = solidos.solidos_do_elemento(ed, e1.id)
    assert malha.volume == pytest.approx(esc.volume(e1), rel=1e-9)
    e1.tipo, e1.piso = "Espinha de peixe", 0.30
    assert max(q[0] for q in esc.perfil_da_viga(e1, 0.0)) == pytest.approx(L)
    assert esc.volume_da_viga(e1) == pytest.approx(0.182835, abs=1e-6)
    viga = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}["viga"]
    assert viga.volume == pytest.approx(esc.volume_da_viga(e1), rel=1e-9)
