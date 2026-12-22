"""D-2079 (OBRA-7, 13/12/2026): carga variável reduzida por piso nos pilares e fundações, como o caso ACID_R do TQS.

Oráculos:
- NBR 6120:2019, 6.12 (texto do projeto de revisão de 2017, tabela 6.10): nos pilares e fundações a carga variável
  dos pisos acima vale × 1,0 até 3 pisos, × 0,8 com 4, × 0,6 com 5 e × 0,4 com 6 ou mais. Contada piso a piso de
  cima para baixo (como o redutor por piso do TQS): fração reduzida 0, 0, 0, 0,20, 0,40, 0,60, 0,60…
- Caso à mão: P1 (0; 0) e P2 (6; 0) da fundação (cota 0) até o 6º piso (cota 18 m), viga V (0; 0)–(6; 0) em cada um
  dos 6 pisos com 10 kN/m de carga variável. Equilíbrio vertical do caso «Variável»: 6 pisos × 10 kN/m × 6,00 m =
  360,0 kN nas duas bases. «Variável reduzida», pisos de cima para baixo com 1,0; 1,0; 1,0; 0,8; 0,6; 0,4:
  60,0 × (1 + 1 + 1 + 0,8 + 0,6 + 0,4) = 60,0 × 4,8 = 288,0 kN. Por simetria, metade em cada base (144,0 kN).
- A redução é opcional e informada pelo engenheiro em cada pavimento, como no TQS (Eng. Rodrigo, 13/12/2026): sem
  redutor informado, a carga vai inteira e o caso não existe; a regra da NBR só sugere os valores. No caso à mão os
  redutores são os da sugestão; com o 1º piso trocado para 0: 60,0 × (1 + 1 + 1 + 0,8 + 0,6 + 1,0) = 324,0 kN.
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import sobrecarga_reduzida as sr
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.tqs import redutores_sobrecarga as rs

Q = 10.0       # kN/m
L = 6.0        # m


def _pilar(ed, nome, x, y, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.30
    ed.pilares.append(p)
    return p


def _caso(criterios=(), informar=True):
    pavs = [Pavimento("Fundação", 0.0, 3.0, "Fundação")] + [Pavimento(f"Piso {k}", 3.0 * k, 3.0, "Tipo")
                                                           for k in range(1, 7)]
    ed = Edificio("Seis pisos", "Residencial", pavimentos=pavs)
    proj = Projeto(edificios=[ed], criterios=list(criterios))
    p1 = _pilar(ed, "P1", 0.0, 0.0, pavs[0], pavs[5])
    p2 = _pilar(ed, "P2", L, 0.0, pavs[0], pavs[5])
    for k, pav in enumerate(pavs[1:], start=1):
        pav.vigas.append(el.Viga(f"V{k}", b=0.20, h=0.50, pontos=[(0.0, 0.0), (L, 0.0)],
                                 cargas=[el.CargaAplicada("Variável", Q, "sobrecarga")]))
    if informar:                       # o engenheiro preenche pela sugestão da NBR 6120
        for (pid, _k), r in sr.sugestao_nbr(ed).items():
            next(p for p in ed.pavimentos if p.id == pid).redutor_sobrecarga = r
    return proj, ed, p1, p2


def _bases(port, caso, proj, ed):
    snap, res, _c, _a = port
    comb = cm.CombinacaoAnalise("Q", "característica", ((caso, 1.0),))
    return cm.acoes_na_fundacao(snap, res, [comb])["Q"]


def test_tabela_da_nbr_6120_contada_de_cima():
    assert [sr.reducao_nbr(k) for k in range(1, 9)] == [0.0, 0.0, 0.0, 0.20, 0.40, 0.60, 0.60, 0.60]


def test_sugestao_da_nbr_e_redutor_so_o_informado():
    _proj, ed, _p1, _p2 = _caso(informar=False)
    sug = sr.sugestao_nbr(ed)
    por_cota = {round(i.cota): sug[(i.pavimento_id, i.indice)] for i in ed.instancias()}
    assert por_cota == {18: 0.0, 15: 0.0, 12: 0.0, 9: 0.20, 6: 0.40, 3: 0.60, 0: 0.60}
    assert set(sr.redutores(ed).values()) == {0.0}            # nada informado: carga inteira
    ed.pavimentos[3].redutor_sobrecarga = 0.20
    assert sr.redutores(ed)[(ed.pavimentos[3].id, 1)] == 0.20


@pytest.fixture(scope="module")
def portico():
    proj, ed, p1, p2 = _caso()
    return proj, ed, p1, p2, pm.portico_resolvido(proj, ed, "teste", extras=False)


def test_caso_reduzido_no_portico_equilibrio_a_mao(portico):
    proj, ed, p1, p2, port = portico
    snap = port[0]
    assert any(c.id == sr.CASO for c in snap.casos)
    cheia = _bases(port, "Variável", proj, ed)
    red = _bases(port, sr.CASO, proj, ed)
    assert cheia[p1.id].N + cheia[p2.id].N == pytest.approx(6 * Q * L, abs=1e-6)           # 360,0 kN
    assert red[p1.id].N + red[p2.id].N == pytest.approx(4.8 * Q * L, abs=1e-6)             # 288,0 kN
    assert red[p1.id].N == pytest.approx(red[p2.id].N, rel=1e-6)                           # simetria


def test_redutor_informado_no_1o_piso(portico):
    proj, ed, p1, p2, _port = portico
    ed.pavimentos[1].redutor_sobrecarga = 0.0
    try:
        port = pm.portico_resolvido(proj, ed, "teste", extras=False)
        red = _bases(port, sr.CASO, proj, ed)
        # 1º piso inteiro: 60,0 × (1 + 1 + 1 + 0,8 + 0,6 + 1,0) = 324,0 kN
        assert red[p1.id].N + red[p2.id].N == pytest.approx(5.4 * Q * L, abs=1e-6)
    finally:
        ed.pavimentos[1].redutor_sobrecarga = None


def test_so_elu_e_caracteristica_trocam_e_o_gerador_nao_ve_o_caso(portico):
    _proj, _ed, _p1, _p2, port = portico
    snap, _res, combs, _av = port
    assert not any(k == sr.CASO for c in combs for k, _f in c.parcelas)       # fora do gerador
    trocadas = sr.combinacoes_de_pilares(snap, combs)
    assert trocadas is sr.combinacoes_de_pilares(snap, combs)                   # a mesma lista (2ª ordem guardada)
    for c, t in zip(combs, trocadas):
        tem = any(k == "Variável" for k, _f in c.parcelas)
        if tem and c.finalidade in ("ELU", "característica"):
            assert [f for k, f in t.parcelas if k == sr.CASO] == [f for k, f in c.parcelas if k == "Variável"]
            assert not any(k == "Variável" for k, _f in t.parcelas)
        else:
            assert t == c                                                        # serviço com a carga inteira


@pytest.mark.parametrize("criterios, informar", [(([Criterio("cargas_reducao_sobrecarga", 0.0)]), True),
                                                ((), False)])
def test_sem_o_caso_com_criterio_desligado_ou_sem_redutor(criterios, informar):
    proj, ed, _p1, _p2 = _caso(criterios, informar)
    port = pm.portico_resolvido(proj, ed, "teste", extras=False)
    assert not any(c.id == sr.CASO for c in port[0].casos)
    assert sr.combinacoes_de_pilares(port[0], port[2]) is port[2]


TEXTO_LST = """Fatores de redução de sobrecarga por piso
------------------------------------------

Piso Redutor Proj          Cota             Pd   Título
                              m              m
 6    0.00   0007          18.00           3.00  P6
 5    0.00   0006          15.00           3.00  P5
 4    0.00   0005          12.00           3.00  P4
 3    0.20   0004           9.00           3.00  P3
 2    0.40   0003           6.00           3.00  P2
 1    0.00   0002           3.00           3.00  P1
 0    0.00   0001           0.00            0.0  FUN

Casos de vento
"""


def test_leitura_do_quadro_do_tqs_e_gravacao_por_cota(tmp_path):
    assert rs.ler(TEXTO_LST)[:2] == [(6, 0.0, 18.0), (5, 0.0, 15.0)]
    assert len(rs.ler(TEXTO_LST)) == 7
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "FLCARRPO.LST").write_bytes(TEXTO_LST.encode("latin-1"))
    _proj, ed, _p1, _p2 = _caso(informar=False)
    avisos = rs.importar(ed, tmp_path)
    assert [p.redutor_sobrecarga for p in ed.pavimentos] == [0.0, 0.0, 0.40, 0.20, 0.0, 0.0, 0.0]
    assert any("FLCARRPO" in a for a in avisos)


def test_tqs_v25_traz_o_quadro_no_porfor(tmp_path):
    # D-2450: o TQS V25 do notebook (EST-OP-CARGAS-16B, 21/12/2026) não grava o FLCARRPO.LST; o quadro «Fatores de
    # redução de sobrecarga por piso» sai no ESPACIAL/PORFOR.LST, no mesmo formato
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "PORFOR.LST").write_bytes(TEXTO_LST.encode("latin-1"))
    _proj, ed, _p1, _p2 = _caso(informar=False)
    avisos = rs.importar(ed, tmp_path)
    assert [p.redutor_sobrecarga for p in ed.pavimentos] == [0.0, 0.0, 0.40, 0.20, 0.0, 0.0, 0.0]
    assert any("PORFOR" in a for a in avisos)
