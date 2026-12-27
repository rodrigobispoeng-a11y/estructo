"""D-2042 e D-2043 (VI.5, OBRA-9, 11/12/2026): o P12 do Térreo e da Superior contra o pórtico do TQS V22 em Modelo VI.

Oráculo: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR e .RSX, caso 6 «- VTN», pasta privada).

D-2042 — na Superior (nó 291 do P12, 14 × 40, centro (8,156; 2,487)) a V211 (30/40) passa com o eixo em x = 8,236,
1 cm fora da face, e a V205 cruza a V211 em y = 2,357 (D-1529: o cruzamento cai na ligação). No .POR as barras 520 e
521 da V211 chegam ao nó 291 com o offset (0,080; −0,130): a V211 liga ao pilar no ponto do cruzamento com a V205, não
na projeção do centro (0,080; 0) que o Estructo usava. O braço de 13 cm em y leva a carga da V211 (≈ 170 kN dos dois
lados) excêntrica ao pilar: o momento do P12 em torno de x no topo do lance de baixo passa de 15,7 a 23,2 kN·m
(TQS 23,5) e o do pé do lance de cima de 7,6 a 14,6 (TQS 15,3).

D-2043 — no Térreo (nó 69 do P12) a V17 (14/50) começa na face do pilar e a barra 234 sai com o offset 0,050 = 0,20 −
0,3 · 0,50 (NBR 6118:2023 14.6.2.1); é a regra da D-1968 (OBRA-4, TQS V26), que a main ganhou em paralelo. No nó 297
(pilar 34 × 40) a V219 14/50 começa 10 cm DENTRO da face e a barra 645 também sai com o offset 0,05: a ponta desenhada
dentro do retangular, antes da face menos 0,3·h, vai até ela (a D-1968 só pega a ponta na face). Com as duas, os pontos
de ligação viga-pilar do Estructo sem par no .POR caem de 11 para 6 em 103 (OBRA-9) e de 16 para 7 em 173 (OBRA-10).

Casos (cálculo à mão):
1. Fundação 0, Piso 1 a 3 m. P2 (4; 0) 14 × 40 (faces x = 3,93 e 4,07; y = −0,20 e 0,20). VB 30/40 de (4,08; −3) a
   (4,08; 3), eixo 1 cm fora da face, sobre P4 (4,08; −3) e P5 (4,08; 3). VA 19/40 de (0; −0,13) a (8; −0,13),
   sobre P1 e P3, cruza a VB em (4,08; −0,13), a 1 cm da face, dentro da largura da VB. Esperado: as duas barras da VB
   no P2 com offset (0,08; −0,13) (antes (0,08; 0)). Contraprova: com `portico_eixo_fora_no_cruzamento` 0, (0,08; 0).
2. P2 (4; 0) 30 × 20 (faces x = 3,85 e 4,15). VA 19/40 de (0; 0) a (3,85; 0), desenhada até a face (D-1968). Esperado:
   ponta em x = 3,85 + 0,3 · 0,40 = 3,97 (offset −0,03); com `portico_trecho_rigido_face_retangular` 0, na face (3,85).
3. A mesma VA até (3,90; 0), 5 cm dentro da face (D-2043). Esperado: 3,97 (offset −0,03); com
   `portico_trecho_rigido_ponta_dentro_retangular` 0, no ponto desenhado (3,90)."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _gerar(ed, **crit):
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio(k, float(v), "edifício", ed.id) for k, v in crit.items()]
    return portico.gerar(proj, ed)


def _ligacoes(snap, pilar, viga_id):
    """Pontos (x, y) em que as barras da viga chegam ao topo do pilar (nó + offset)."""
    topo = _topo_do_pilar(snap, pilar)
    offs = {o.id: o for o in snap.offsets}
    saida = []
    for b in snap.barras:
        if not b.origem or b.origem[0].motivo != "trecho_viga" or b.origem[0].elemento_id != viga_id:
            continue
        for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
            if no == topo.id:
                v = offs[off].vetor if off else (0.0, 0.0, 0.0)
                saida.append((round(v[0], 6), round(v[1], 6)))
    return saida


def _cruzamento(ponta_da_va=8.0, **crit):
    ed = Edificio("D-2042", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    p2 = _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    for lc in p2.lances:
        lc.b, lc.h = 0.14, 0.40
    for nome, x, y in (("P1", 0.0, -0.13), ("P3", 8.0, -0.13), ("P4", 4.08, -3.0), ("P5", 4.08, 3.0)):
        _pilar(ed, nome, x, y, fund, fund)
    va = el.Viga("VA", b=0.19, h=0.40, pontos=[(0.0, -0.13), (ponta_da_va, -0.13)])
    vb = el.Viga("VB", b=0.30, h=0.40, pontos=[(4.08, -3.0), (4.08, 3.0)])
    piso.vigas += [va, vb]
    snap = _gerar(ed, **crit)
    return _ligacoes(snap, p2, vb.id)


def test_viga_de_eixo_fora_liga_no_cruzamento_com_a_outra_viga_do_pilar():
    pontos = _cruzamento()
    assert len(pontos) == 2
    for dx, dy in pontos:
        assert dx == pytest.approx(0.08, abs=1e-6)
        assert dy == pytest.approx(-0.13, abs=1e-6)


def test_sem_o_criterio_a_viga_de_eixo_fora_liga_na_projecao_do_centro():
    pontos = _cruzamento(portico_eixo_fora_no_cruzamento=0)
    assert len(pontos) == 2
    for dx, dy in pontos:
        assert dx == pytest.approx(0.08, abs=1e-6)
        assert dy == pytest.approx(0.0, abs=1e-6)


def test_a_viga_que_para_ao_lado_do_eixo_nao_leva_a_ligacao_consigo_d4086():
    """D-4086 (OBRA-15, FOR0001.POR do TQS V25, V907 no P14): a VA para em x = 4,00, 8 cm antes do eixo da VB (4,08); os eixos não
    se cruzam, e a VB liga na projeção do centro (0,08; 0)."""
    pontos = _cruzamento(ponta_da_va=4.0)
    assert pontos == [(0.08, 0.0), (0.08, 0.0)]


def _ate_a_face(x_ponta=3.85, **crit):
    ed = Edificio("D-2043", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    for lc in p2.lances:
        lc.b, lc.h = 0.30, 0.20
    va = el.Viga("VA", b=0.19, h=0.40, pontos=[(0.0, 0.0), (x_ponta, 0.0)])
    piso.vigas.append(va)
    snap = _gerar(ed, **crit)
    return _ligacoes(snap, p2, va.id)


def test_viga_ate_a_face_do_pilar_retangular_entra_ate_a_face_menos_03h():
    pontos = _ate_a_face()
    assert len(pontos) == 1
    assert pontos[0][0] == pytest.approx(-0.03, abs=1e-6)       # 3,97 − 4,00
    assert pontos[0][1] == pytest.approx(0.0, abs=1e-6)


def test_sem_o_criterio_a_viga_ate_a_face_para_no_ponto_desenhado():
    pontos = _ate_a_face(portico_trecho_rigido_face_retangular=0)
    assert len(pontos) == 1
    assert pontos[0][0] == pytest.approx(-0.15, abs=1e-6)       # 3,85 − 4,00


def test_viga_que_acaba_dentro_do_pilar_retangular_entra_ate_a_face_menos_03h():
    pontos = _ate_a_face(3.90)
    assert len(pontos) == 1
    assert pontos[0][0] == pytest.approx(-0.03, abs=1e-6)       # 3,97 − 4,00


def test_sem_o_criterio_a_ponta_dentro_fica_no_ponto_desenhado():
    pontos = _ate_a_face(3.90, portico_trecho_rigido_ponta_dentro_retangular=0)
    assert len(pontos) == 1
    assert pontos[0][0] == pytest.approx(-0.10, abs=1e-6)       # 3,90 − 4,00
