"""D-1964 (VI.10d8f, OBRA-4, FOR0001.POR do TQS V26 em Modelo IV, 00-TOPO-FUND): o bloco com dois ou mais pilares é UM
nó de apoio, no centro do bloco, com um jogo só de molas (RESTRICOES do .POR: nó 5 no centro do bloco 0013 = P5 + P6);
cada pilar liga a ele por trecho rígido (barras 99 e 100 com offsets até as bases). Critério `portico_bloco_no_unico`,
padrão 1. A ação de cada pilar no bloco sai do equilíbrio do nó da base dele (`combinacoes.acoes_na_fundacao`).

Caso de teste: Fundação 0, Cobertura 3 m. P1 (0; 0) e P2 (2; 0), 20 × 20, nascem no bloco B1 (origem (1; 0), contorno
±1,4 × ±0,5: centro em (1; 0)); viga V1 15 × 50 de P1 a P2 na Cobertura. Base presa (molas 0 = restrito, como o TQS).

Oráculos independentes:
1. Geometria: um vínculo só, no nó (1; 0; 0), com as origens dos dois pilares, e dois trechos rígidos de 1 m.
2. Equilíbrio (estática, conta à mão): força de 10 kN em +x no topo do P1 (z = 3): a reação do apoio único soma
   Fx = −10 kN e, em torno do centro (1; 0; 0), My = −(z·Fx) = −(3·10) = −30 kN·m (Fz = 0 porque a força é horizontal;
   o binário de Fz não aparece), Mx = Mz = 0.
3. Contraprova: com a base presa, os trechos rígidos até um apoio preso equivalem a prender cada base; a ação de cada
   pilar (equilíbrio do nó da base) é igual à reação do pilar no modelo com um apoio por pilar (critério 0)."""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cb
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, fund):
    p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id, nasce_em=el.APOIOS_PILAR[3])
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _gerar(no_unico: float):
    ed = Edificio("D-1964", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1, p2 = _pilar(ed, "P1", 0.0, fund), _pilar(ed, "P2", 2.0, fund)
    fund.blocos.append(el.BlocoEstacas("B1", origem=(1.0, 0.0),
                                       contorno=[(-1.4, -0.5), (1.4, -0.5), (1.4, 0.5), (-1.4, 0.5)],
                                       pilares=[p1.id, p2.id]))
    cob.vigas.append(el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (2.0, 0.0)]))
    crit = [Criterio(k, v, "edifício", ed.id) for k, v in (
        ("portico_bloco_no_unico", no_unico), ("portico_mola_base_horizontal", 0.0),
        ("portico_mola_base_rotacao", 0.0), ("portico_mola_base_torcao", 0.0))]
    s = portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)
    topo = next(n for n in s.nos if abs(n.x) < 1e-9 and abs(n.y) < 1e-9 and abs(n.z - 3.0) < 1e-9)
    carga = ct.CargaNodal("Cteste", "H", topo.id, (10.0, 0.0, 0.0), (0.0, 0.0, 0.0), ())
    s = replace(s, cargas_nodais=tuple(s.cargas_nodais) + (carga,),
                casos=tuple(s.casos) + (ct.CasoAnalise("H", "ELU_horizontal"),))
    res = {"H": ss.resolver_snapshot(s, "H")}
    acoes = cb.acoes_na_fundacao(s, res, [cb.CombinacaoAnalise("c", "ELU", (("H", 1.0),))])["c"]
    return s, res["H"], acoes, p1, p2


def test_bloco_com_dois_pilares_e_um_apoio_no_centro_com_trechos_rigidos():
    s, _r, _a, p1, p2 = _gerar(1.0)
    assert len(s.vinculos) == 1
    (v,) = s.vinculos
    no = s.no(v.no)
    assert (no.x, no.y, no.z) == pytest.approx((1.0, 0.0, 0.0))
    assert {o.elemento_id for o in v.origem} == {p1.id, p2.id}
    assert {o.motivo for o in v.origem} == {"base_bloco"}
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "base_bloco"]
    assert len(elos) == 2
    for b in elos:
        a, c = s.no(b.no_i), s.no(b.no_j)
        assert ((a.x - c.x) ** 2 + (a.y - c.y) ** 2 + (a.z - c.z) ** 2) ** 0.5 == pytest.approx(1.0)
    assert any(d.codigo == "D1964-BLOCO" for d in s.diagnosticos)


def test_reacao_do_apoio_unico_equilibra_a_forca():
    s, r, acoes, p1, p2 = _gerar(1.0)
    (v,) = s.vinculos
    fx, fy, fz, mx, my, mz = r.reacoes[v.no]
    assert (fx, fy, fz) == pytest.approx((-10.0, 0.0, 0.0), abs=1e-6)
    assert (mx, my, mz) == pytest.approx((0.0, -30.0, 0.0), abs=1e-6)
    # a soma das ações dos dois pilares (Vx = −Fx da reação) é a força aplicada
    assert acoes[p1.id].Vx + acoes[p2.id].Vx == pytest.approx(10.0, abs=1e-6)


def test_acao_de_cada_pilar_igual_a_do_apoio_por_pilar_com_base_presa():
    _s, _r, unico, p1, p2 = _gerar(1.0)
    _s0, _r0, separado, _q1, _q2 = _gerar(0.0)
    for a, b in ((unico[p1.id], separado[_q1.id]), (unico[p2.id], separado[_q2.id])):
        assert a.valores() == pytest.approx(b.valores(), abs=1e-6)
    # não trivial: os dois pilares dividem o cortante e têm momentos
    assert abs(unico[p1.id].Vx) > 1.0 and abs(unico[p2.id].Vx) > 1.0


def test_criterio_desligado_um_apoio_por_pilar():
    s, _r, _a, _p1, _p2 = _gerar(0.0)
    assert len(s.vinculos) == 2
    assert not [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "base_bloco"]
