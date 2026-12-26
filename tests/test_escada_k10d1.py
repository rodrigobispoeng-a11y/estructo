"""K.10d1 (pedido do Eng. Rodrigo de 13/11/2026 12h34; contrato com a frente de Análise de 14/11/2026): a viga da
escada em balanço como barra (`escadas.viga_inclinada`), para o pórtico e a grelha.

Oráculo à mão 1 (lance sem patamar): o edifício do `test_escada_k10` (Térreo na cota 0,00); E1 de (0; 0) a (4,05; 0),
espelho 0,1875, piso 0,27, 16 espelhos (15 pisos, L = 4,05), nasce 3,00 abaixo; balanço com a viga à esquerda,
b × h = 0,20 × 0,40, d = 0, placa 0,12, largura 1,20, γ = 25 kN/m³; apoios: pilar P0 no Início e P1 no Fim; carga
lançada permanente de 1,0 kN/m².
- pé = 0 − 3,00 = −3,00; topo da viga no pé = −3,00 + e + d = −2,8125; no fim −2,8125 + 15 × 0,1875 = 0,00;
- eixo em planta: faixa (0,60; 0,80) à esquerda, t = 0,70; normal à esquerda de (1, 0) é (0, 1): vértices
  (0; 0,70; −2,8125) e (4,05; 0,70; 0,00);
- 1/cos α = √(1 + (0,1875/0,27)²) = 1,217478; h mínima = (e + d + placa)·cos α = 0,3075/1,217478 = 0,252571 < 0,40;
- comprimento real 4,05 × 1,217478 = 4,930786; viga 25 × 0,20 × 0,40 = 2,0 kN/m de eixo;
- placas 0,12 × 4,05 × 1,20 = 0,5832 m³ = 14,58 kN; 14,58/4,05 = 3,6 kN/m em planta, 3,6/1,217478 = 2,956932 kN/m
  de eixo; PP = 4,956932 kN/m (excêntrico 2,956932);
- carga lançada: 1,0 × 4,05 × 1,20 = 4,86 kN; 1,2 kN/m em planta, 0,985644 kN/m de eixo, toda excêntrica;
- braço: o meio da largura (t = 0) está a −0,70 do eixo na direção da normal;
- conferência: 4,956932 × 4,930787 = 24,4416 kN = 25 × volume (0,5832 + 0,20 × 0,40 × 4,930787 = 0,977663 m³).
Oráculo à mão 2 (com patamar, o caso 2 do K.10n2, d = 0,05): topo relativo ao pé 0,225; 0,75; 0,75; 0,925; 1,45 em
s = 0; 0,84; 1,44; 1,44; 2,28. O salto vertical em s = 1,44 não tem carga; no trecho do patamar (horizontal) a
viga pesa 2,0 e as placas (0,10 × 1,68 + 0,15 × 0,60) × 1,20 = 0,3096 m³ = 7,74 kN, 7,74/2,28 = 3,394737 kN/m:
5,394737 kN/m.
"""
import pytest

from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k10 import _caso

A = el.ApoioEscada


def _plano(pontos):
    return [c for q in pontos for c in q]


def _balanco(**k):
    proj, ed, e = _caso(tipo="Balanço", lado_viga="Esquerdo", **k)
    p0 = el.Pilar("P0", id="P0", x=-0.4, y=0.7, nasce_pavimento_id="FUN", morre_pavimento_id="TER")
    el.sincronizar_lances(ed, p0)
    ed.pilares.append(p0)
    e.apoios = [A("P0", "Pilar", "Início"), A("P1", "Pilar", "Fim")]
    e.cargas = [el.CargaAplicada("Permanente", 1.0, "revestimento")]
    return proj, ed, e


def test_viga_inclinada_lance_simples():
    proj, ed, e = _balanco()
    v = esc.viga_inclinada(ed, e, "TER", 1)
    assert (v.pilar_inicio, v.pilar_fim, v.b, v.h) == ("P0", "P1", 0.20, pytest.approx(0.40))
    assert _plano(v.vertices) == pytest.approx(_plano(((0.0, 0.70, -2.8125), (4.05, 0.70, 0.0))))
    assert v.normal == pytest.approx((0.0, 1.0)) and v.braco == pytest.approx(-0.70)
    (pp,) = v.cargas["PP"]
    assert pp == pytest.approx((0.0, 0.0, -4.956932), abs=1e-6)
    assert v.excentricas["PP"][0] == pytest.approx((0.0, 0.0, -2.956932), abs=1e-6)
    assert v.cargas["Permanente"][0] == pytest.approx((0.0, 0.0, -0.985644), abs=1e-6)
    assert v.excentricas["Permanente"] == v.cargas["Permanente"]
    assert -pp[2] * 4.930786 == pytest.approx(25 * esc.volume(e), rel=1e-6)


def test_viga_do_lado_direito():
    proj, ed, e = _balanco()
    e.lado_viga = "Direito"
    v = esc.viga_inclinada(ed, e, "TER", 1)
    assert v.vertices[0] == pytest.approx((0.0, -0.70, -2.8125)) and v.braco == pytest.approx(0.70)


def test_sem_pilar_ou_outro_tipo_da_none():
    proj, ed, e = _balanco()
    e.apoios = [A("P0", "Pilar", "Início"), A("V1", "Viga", "Fim")]
    assert esc.viga_inclinada(ed, e, "TER", 1) is None               # C-10 na Central
    e.apoios = [A("P0", "Pilar", "Início"), A("NAO", "Pilar", "Fim")]
    assert esc.viga_inclinada(ed, e, "TER", 1) is None
    proj, ed, e = _balanco()
    e.tipo = "Espinha de peixe"
    assert esc.viga_inclinada(ed, e, "TER", 1) is None
    proj, ed, e = _balanco()
    assert esc.viga_inclinada(ed, e, "TER", 9) is None               # ocorrência inexistente


def test_com_patamar_salto_vertical_sem_carga():
    from test_escada_k10n import _com_patamar
    proj, ed, pav, e1 = _com_patamar("Balanço")
    e1.posicao_degraus = 0.05
    for pid in ("PA", "PB"):
        p = el.Pilar(pid, id=pid, x=0.0, y=0.0, nasce_pavimento_id=ed.pavimentos[0].id,
                     morre_pavimento_id=ed.pavimentos[-1].id)
        ed.pilares.append(p)
    e1.apoios = [A("PA", "Pilar", "Início"), A("PB", "Pilar", "Fim")]
    inst = ed.instancias_de(pav.id)[0]
    v = esc.viga_inclinada(ed, e1, pav.id, inst.indice)
    z0 = v.vertices[0][2]
    rel = [(round(x - v.vertices[0][0], 6), round(z - z0 + 0.225, 6)) for x, _y, z in v.vertices]
    assert _plano(rel) == pytest.approx(_plano([(0.0, 0.225), (0.84, 0.75), (1.44, 0.75), (1.44, 0.925), (2.28, 1.45)]))
    pp = [q[2] for q in v.cargas["PP"]]
    assert pp[2] == 0.0                                               # salto vertical: elo rígido
    assert pp[1] == pytest.approx(-5.394737, abs=1e-6)                # patamar: horizontal
    # os dois lances (u = 1,179248): 2,0 + 3,394737/1,179248
    assert pp[0] == pytest.approx(pp[3]) == pytest.approx(-(2.0 + 3.394737 / 1.179248), abs=1e-6)
