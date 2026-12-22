"""D-1662 (VI.10b3b, achado C3 da VI.10): no Modelo IV o eixo da viga fica no plano do piso, como no pórtico do TQS.

Oráculos:
1. Geometria do pórtico do TQS (medida, não o código): nos FOR0001.POR da OBRA-2 e da OBRA-3 (Modelo IV, TQS V26), os
   nós das vigas ficam todos na cota dos pisos (OBRA-2: 9,30, 13,20 e 15,00 m; nenhum na cota do centroide) e nenhuma
   barra de viga tem offset vertical. Logo, com o critério no padrão, nenhum offset de viga do Estructo tem componente
   vertical; com o critério em 0 volta o centroide (h/2 = 0,25 m abaixo do topo da viga 15/50).
2. Pórtico simples, cálculo à mão pelo método dos deslocamentos (Süssekind, *Curso de análise estrutural*, vol. 3,
   cap. 1; Hibbeler, *Structural Analysis*, 8.ª ed., 11.3), simétrico e sem deslocamento lateral: pilares 30 × 30 cm,
   h = 3 m, engastados na base; viga 15 × 50 cm, L = 5 m, q = 20 kN/m; rigidezes do conjunto ELU_vertical
   (NBR 6118:2023 15.7.3: 0,4·EI na viga, 0,8·EI no pilar), sem ligação flexível nem trecho rígido. Com E em evidência:
     Ic = 0,3⁴/12 = 6,75e-4 m⁴     Ib = 0,15·0,5³/12 = 1,5625e-3 m⁴
     rigidez do pilar na ponta B (base engastada):  4·0,8·Ic/h = 7,2e-4
     viga com θC = −θB:  M_BC = −qL²/12 + (4 − 2)·0,4·Ib/L·θB = −41,667 + 2,5e-4·θB
     equilíbrio do nó B:  7,2e-4·θB − 41,667 + 2,5e-4·θB = 0  →  E·θB = 42 955
     M na ponta da viga = 7,2e-4·42 955 = 30,93 kN·m;  no meio, qL²/8 − 30,93 = 31,57 kN·m.
   A deformação axial da viga (desprezada à mão) muda o resultado em ~0,6 %: tolerância de 1 %.
3. Contraprova (não é oráculo numérico): com o eixo no centroide (critério 0), os braços rígidos de h/2 mudam a
   ligação e o momento na ponta da viga sai menor, como na V50 da OBRA-2 (5,7 × 7,2 kN·m do TQS).
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, nasce, morre):
    p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.30
    ed.pilares.append(p)


def _portico(no_plano=None):
    ed = Edificio("D1662", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, fund, fund)
    _pilar(ed, "P2", 5.0, fund, fund)
    v = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], sem_peso_proprio=True)
    cob.vigas.append(v)
    crit = [Criterio("portico_flexibilizar_ligacoes", 0.0, "edifício", ed.id),
            Criterio("portico_trecho_rigido", 0.0, "edifício", ed.id)]
    if no_plano is not None:
        crit.insert(0, Criterio("portico_viga_no_plano_do_piso", float(no_plano), "edifício", ed.id))
    proj = Projeto(edificios=[ed], criterios=crit)
    return portico.gerar(proj, ed), v


def _barras_da_viga(s, v):
    return [b for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == v.id]


def _momentos(s, v, q=-20.0):
    barras = _barras_da_viga(s, v)
    cargas = tuple(ct.CargaBarra(f"Q{k}", "T", b.id, (0.0, 0.0, q), ()) for k, b in enumerate(barras))
    r = ss.resolver_snapshot(replace(s, casos=(ct.CasoAnalise("T", "ELU_vertical"),), cargas=cargas,
                                     cargas_nodais=(), cargas_concentradas=()), "T")
    assert len(barras) == 1
    e = r.esforcos[barras[0].id]
    return abs(e[4]), abs(e[10])


def test_padrao_viga_no_plano_do_piso_sem_offset_vertical():
    s, v = _portico()
    assert not s.erros
    barras = _barras_da_viga(s, v)
    offs = {o.id: o for o in s.offsets}
    usados = [offs[i] for b in barras for i in (b.offset_i, b.offset_j) if i]
    assert all(abs(o.vetor[2]) < 1e-9 for o in usados)
    for b in barras:
        pi = offs[b.offset_i].ponto_fisico if b.offset_i else (s.no(b.no_i).x, s.no(b.no_i).y, s.no(b.no_i).z)
        pj = offs[b.offset_j].ponto_fisico if b.offset_j else (s.no(b.no_j).x, s.no(b.no_j).y, s.no(b.no_j).z)
        assert pi[2] == pytest.approx(3.0) and pj[2] == pytest.approx(3.0)


def test_criterio_zero_volta_ao_centroide():
    s, v = _portico(no_plano=0)
    offs = {o.id: o for o in s.offsets}
    usados = [offs[i] for b in _barras_da_viga(s, v) for i in (b.offset_i, b.offset_j) if i]
    assert usados
    assert all(o.vetor[2] == pytest.approx(-0.25) for o in usados)


def test_portico_simples_metodo_dos_deslocamentos():
    s, v = _portico()
    m_i, m_j = _momentos(s, v)
    assert m_i == pytest.approx(30.93, rel=1e-2)
    assert m_j == pytest.approx(30.93, rel=1e-2)
    # meio do vão: qL²/8 − M ponta
    assert 20.0 * 5.0 ** 2 / 8 - m_i == pytest.approx(31.57, rel=1e-2)


def test_contraprova_eixo_no_centroide_engasta_menos():
    s0, v0 = _portico(no_plano=0)
    s1, v1 = _portico()
    assert _momentos(s0, v0)[0] < 0.97 * _momentos(s1, v1)[0]
