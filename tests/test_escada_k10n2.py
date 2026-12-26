"""K.10n2 (continuação do pedido do Eng. Rodrigo de 13/11/2026 14h41–14h42 Cuiabá): patamar dentro do lance também na
espinha de peixe e no balanço; a viga inclinada ganha um trecho horizontal sob o patamar.

Hipótese de geometria (a mesma convenção do K.9b8/K.10g para o topo da viga):
- espinha de peixe: o patamar é uma laje de espessura t_p (com ou sem espelho nos degraus) e o topo da viga, sob ele, é
  o fundo dele (z = t_pat − t_p); nas pontas do patamar o topo da viga sobe ou desce na vertical até a reta do lance;
- balanço: o topo da viga passa d acima do topo do patamar (z = t_pat + d), como passa d acima de cada degrau;
- o fundo da viga sob o patamar é horizontal, h_v abaixo do topo (na vertical: o trecho é reto, cos α = 1), e encontra
  os fundos inclinados dos lances (h_v·u abaixo da linha dos degraus) pela mesma pilha de retas do K.10n.

Oráculo à mão: o lance do K.10n (e = 0,175, 8 espelhos, piso 0,28, placa h = 0,10, b = 1,20, linha 2,28 m, patamar a
0,70 m: piso de índice 3, comprimento 0,60, espessura 0,15), viga 20 × 40. Pisos 0,28 ×3, 0,60, 0,28 ×3; começos 0;
0,28; 0,56; 0,84; 1,44; 1,72; 2,00; 2,28. m = 0,175/0,28 = 0,625; u = √(1 + m²) = 1,179248; h_v·u = 0,471699.

1. Espinha sem espelho (pé = 0; topo da viga no pé = −h = −0,10; topo do patamar t_pat = 4 × 0,175 = 0,70):
   - topo: (0; −0,10) a (0,84; 0,425) [−0,10 + 3e], sobe a (0,84; 0,55) [0,70 − 0,15], reto a (1,44; 0,55), sobe a
     (1,44; 0,60) [−0,10 + 4e: o fundo da placa do degrau seguinte em s_5], e (2,28; 1,125) [−0,10 + 7e];
   - fundo: 1.º lance z = 0,625·s − 0,10 − 0,471699 = 0,625·s − 0,571699; patamar z = 0,55 − 0,40 = 0,15; 2.º lance
     z = 0,60 + 0,625(s − 1,44) − 0,471699 = 0,625·s − 0,771699. Encontros s = 0,721699/0,625 = 1,154718 e
     s = 0,921699/0,625 = 1,474718; fundo (0; −0,571699), (1,154718; 0,15), (1,474718; 0,15), (2,28; 0,653301);
   - ∫ topo (trapézios) = 0,84 × 0,1625 + 0,60 × 0,55 + 0,84 × 0,8625 = 1,191; ∫ fundo = −0,243471 + 0,048 + 0,323442
     = 0,127970; área = 1,063030 m²; viga = 0,20 × 1,063030 = 0,212606 m³;
   - placas: 6 × 0,28 × 0,10 × 1,20 + 0,60 × 0,15 × 1,20 = 0,2016 + 0,108 = 0,3096 m³;
   - triângulos de ligação (K.10k) só nos 6 degraus: 6 × 0,20 × 0,175 × 0,28 / 2 = 0,0294 m³; sob o patamar a viga
     encosta no fundo dele, sem triângulo;
   - total 0,3096 + 0,212606 + 0,0294 = 0,551606 m³.
2. Balanço com d = 0,05 (topo da viga no pé = e + d = 0,225):
   - topo: (0; 0,225) a (0,84; 0,75) [= t_pat + d, contínuo], reto a (1,44; 0,75), sobe a (1,44; 0,925)
     [0,225 + 4e], e (2,28; 1,45);
   - fundo: z = 0,625·s − 0,246699; patamar z = 0,75 − 0,40 = 0,35; z = 0,625·s − 0,446699; encontros 0,954718 e
     1,274718;
   - área = 1,028030 m²; viga 0,205606 m³; total com as placas (0,3096) 0,515206 m³.
3. Altura mínima da viga no balanço (K.10g + D-274): nos lances (e + d + h)·cos α = 0,325/1,179248 = 0,275599; sob o
   patamar a laje pendurada pede h_v ≥ d + t_p (trecho reto): 0,20. Vale o maior, 0,275599 (antes do K.10n2 o trecho do
   patamar entrava como lance de cos α = 1 e pedia 0,325). Com t_p = 0,40: d + t_p = 0,45 governa.
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k10n import _com_patamar


def _prismas(ed, e1):
    return {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}


def test_espinha_com_patamar_viga_horizontal_sob_o_patamar():
    proj, ed, pav, e1 = _com_patamar("Espinha de peixe")
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]
    perfil = esc.perfil_da_viga(e1, -0.10)
    esperado_topo = [(0.0, -0.10), (0.84, 0.425), (0.84, 0.55), (1.44, 0.55), (1.44, 0.60), (2.28, 1.125)]
    esperado_fundo = [(0.0, -0.571699), (1.154718, 0.15), (1.474718, 0.15), (2.28, 0.653301)]
    for q in esperado_topo + esperado_fundo:
        assert any(abs(q[0] - x) <= 1e-6 and abs(q[1] - z) <= 1e-6 for x, z in perfil), q
    assert esc.area_do_perfil(perfil) == pytest.approx(1.063030, abs=1e-6)
    assert esc.volume_da_viga(e1) == pytest.approx(0.212606, abs=1e-6)
    assert esc.volume_dos_triangulos(e1) == pytest.approx(0.0294, rel=1e-9)
    assert esc.volume(e1) == pytest.approx(0.551606, abs=1e-6)


def test_espinha_com_patamar_no_3d():
    proj, ed, pav, e1 = _com_patamar("Espinha de peixe")
    pr = _prismas(ed, e1)
    assert pr["3"].altura == pytest.approx(0.15) and pr["2"].altura == pytest.approx(0.10)
    assert "tri3" not in pr and sorted(k for k in pr if k.startswith("tri")) == [f"tri{k}" for k in (0, 1, 2, 4, 5, 6)]
    viga = pr["viga"]
    assert viga.volume == pytest.approx(0.212606, abs=1e-6)
    # sob o patamar (x de 5,84 a 6,44) o topo da viga é o fundo dele
    assert max(v[2] for v in viga.vertices if 5.85 < v[0] < 6.43 or v[0] == pytest.approx(5.84)) == pytest.approx(
        pr["3"].z0)
    assert sum(p.volume for p in pr.values()) == pytest.approx(esc.volume(e1), rel=1e-9)


def test_balanco_com_patamar():
    proj, ed, pav, e1 = _com_patamar("Balanço")
    e1.posicao_degraus = 0.05
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]
    assert esc.altura_minima_da_viga(e1) == pytest.approx(0.275599, abs=1e-6)
    perfil = esc.perfil_da_viga(e1, 0.225)
    for q in [(0.0, 0.225), (0.84, 0.75), (1.44, 0.75), (1.44, 0.925), (2.28, 1.45),
              (0.954718, 0.35), (1.274718, 0.35)]:
        assert any(abs(q[0] - x) <= 1e-6 and abs(q[1] - z) <= 1e-6 for x, z in perfil), q
    assert esc.volume_da_viga(e1) == pytest.approx(0.205606, abs=1e-6)
    assert esc.volume(e1) == pytest.approx(0.515206, abs=1e-6)
    pr = _prismas(ed, e1)
    assert pr["3"].altura == pytest.approx(0.15)
    assert sum(p.volume for p in pr.values()) == pytest.approx(esc.volume(e1), rel=1e-9)


def test_altura_minima_no_balanco_pelo_patamar():
    *_r, e1 = _com_patamar("Balanço")
    e1.posicao_degraus, e1.patamar_espessura = 0.05, 0.40
    assert esc.altura_minima_da_viga(e1) == pytest.approx(0.45, abs=1e-9)


def test_sem_patamar_nada_muda():
    from test_escada_k9b1 import _com_escada
    for tipo, volume in (("Espinha de peixe", 0.454406030), ("Balanço", 0.420106030)):
        *_r, e1 = _com_escada()
        e1.tipo = tipo
        assert esc.volume(e1) == pytest.approx(volume, rel=1e-8)
