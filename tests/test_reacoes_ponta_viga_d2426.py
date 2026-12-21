"""D-2426 (VI.11c2r): reações da V1 do Tipo da geometria especial 3 % abaixo do TQS nas pontas. Duas regras do TQS V25
(FOR0004M.GRE e FOR0001.POR da geometria especial):

1. `grelha_apoio_fim_trecho_rigido`: na PONTA da viga desenhada até o centro do pilar, a mola G7 fica no fim do trecho
   rígido (face menos 0,3·h do trecho que chega), sem barra rígida até o centro (nó 25 do .GRE em x = 0,03 =
   0,15 − 0,3 × 0,40);
2. `cargas_trecho_viga_no_pilar_na_viga`: a carga em trecho da viga (DIP) que cai na seção do pilar fica na barra da
   viga onde ela existe (FUZLL da V1 de 0,03 a 6,00 no .POR), em vez de ir direto ao pilar.

Oráculo (conta à mão), caso base do K.4a com pilares 30 × 30 nos cantos (faces a 0,15 do centro) e a V1 de (0; 0) a
(4; 0) em dois trechos, h = 0,40 de 0 a 2 e h = 0,50 de 2 a 4 (a altura da viga, a do `_ponta_alem_do_desenho` da
D-2031, fica 0,50, como a V1 do Tipo: S1 15/40, S2 e S3 15/50):
- apoio G7 da V1 no P1 em x = 0,15 − 0,3 × 0,40 = 0,03; no P2 o trecho que chega tem 0,50: 3,85 + 0,15 = 4,00, o
  centro (como o nó 1579 do .GRE no P4); a V3 (h 0,50) fica no centro do P1; sem a regra 1, a V1 apoia no centro do
  P1 (0), com o trecho rígido de 0 a 0,03;
- parede de 5 kN/m em toda a V1 (trecho 0 a 4): 40 parcelas de 0,1 m (0,5 kN) nos meios 0,05, 0,15, …, 3,95. As de
  0,05, 0,15, 3,85 e 3,95 caem na seção dos pilares (borda inclusive). Com a regra 2 as quatro se projetam dentro das
  barras da V1 (0,03 a 4,00) e ficam nela: 20 kN na V1, nada no pilar; sem ela, 4 × 0,5 = 2 kN vão aos pilares e
  18 kN à viga. No pórtico o trecho deformável da V1 também vai de 0,03 a 4,00 (D-2043): os mesmos 20 × 18 kN.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares


def _modelo(apoio=None, trecho=None):
    proj, ed, tipo, _laje = _caso()
    _pilares(ed, 0.30, 0.30)
    v1 = next(v for v in tipo.vigas if v.id == "V1")
    v1.pontos = [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)]
    v1.secoes_trecho = [{"trecho": 0, "b": 0.20, "h": 0.40}, {"trecho": 1, "b": 0.20, "h": 0.50}]
    v1.cargas.append(el.CargaAplicada("Permanente", 5.0, "parede", trecho=(0.0, 4.0)))
    for chave, valor in (("grelha_apoio_fim_trecho_rigido", apoio), ("cargas_trecho_viga_no_pilar_na_viga", trecho)):
        if valor is not None:
            proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return proj, ed, tipo


def _apoios(snap, viga_id):
    nos = {n.id: n for n in snap.nos}
    vigas_do_no = {}
    for b in snap.barras:
        if b.tipo == "grelha_viga":
            for n in (b.no_i, b.no_j):
                vigas_do_no.setdefault(n, set()).add(b.origem[0].elemento_id)
    elos = {}
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            elos.setdefault(b.no_i, set()).add(b.no_j)
            elos.setdefault(b.no_j, set()).add(b.no_i)
    saida = []
    for v in snap.vinculos:
        donos = set(vigas_do_no.get(v.no, ()))
        for m in elos.get(v.no, ()):
            donos |= vigas_do_no.get(m, set())
        if viga_id in donos:
            saida.append(round(nos[v.no].x, 6) + 0.0)
    return sorted(saida)


def test_apoio_da_ponta_no_fim_do_trecho_rigido():
    proj, ed, tipo = _modelo()
    s = grelha.gerar(proj, ed, tipo.id, 1)
    assert s.erros == []
    assert _apoios(s, "V1") == pytest.approx([0.03, 4.0])
    assert _apoios(s, "V3") == pytest.approx([0.0, 0.0])           # h 0,50: face − 0,15 = centro (as duas pontas)
    assert not any(b.tipo == "elo_rigido" and any(o.motivo == "trecho_rigido_viga" for o in b.origem)
                   and b.origem[0].elemento_id == "V1" for b in s.barras)


def test_apoio_no_centro_com_o_criterio_desligado():
    proj, ed, tipo = _modelo(apoio=0.0)
    s = grelha.gerar(proj, ed, tipo.id, 1)
    assert _apoios(s, "V1") == pytest.approx([0.0, 4.0])
    assert any(b.tipo == "elo_rigido" and b.origem[0].elemento_id == "V1" for b in s.barras)


def _na_grelha(proj, ed, tipo):
    s = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)
    viga = {b.id for b in s.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == "V1"}
    cs = [c for c in s.cargas_concentradas if c.caso == "Permanente" and c.origem[0].motivo == "carga_trecho"]

    def no_pilar(c):        # D-1675: na ponta que é o nó de apoio, marcada para ir direto ao pilar no pórtico
        return c.barra_id not in viga or c.origem[0].papel == cg.PAPEL_NO_PILAR
    return -sum(c.forca[2] for c in cs if not no_pilar(c)), -sum(c.forca[2] for c in cs if no_pilar(c))


def _no_portico(proj, ed):
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    barras = {b.id: b for b in p.barras}
    cs = [c for c in p.cargas_concentradas if c.caso == "Permanente" and c.origem[0].motivo == "carga_trecho"]

    def da_v1(c):
        o = barras[c.barra_id].origem[0]
        return o.motivo == "trecho_viga" and o.elemento_id == "V1"
    return -sum(c.forca[2] for c in cs if da_v1(c)), -sum(c.forca[2] for c in cs if not da_v1(c))


def test_parede_sobre_o_pilar_fica_na_viga():
    proj, ed, tipo = _modelo()
    assert _na_grelha(proj, ed, tipo) == pytest.approx((20.0, 0.0), abs=1e-9)
    assert _no_portico(proj, ed) == pytest.approx((20.0, 0.0), abs=1e-9)


def test_parede_sobre_o_pilar_vai_ao_pilar_com_o_criterio_desligado():
    proj, ed, tipo = _modelo(trecho=False)
    assert _na_grelha(proj, ed, tipo) == pytest.approx((18.0, 2.0), abs=1e-9)
    assert _no_portico(proj, ed) == pytest.approx((18.0, 2.0), abs=1e-9)


def test_padroes_como_o_tqs():
    from estructo import criterios as cr
    assert cr.POR_CHAVE["grelha_apoio_fim_trecho_rigido"].padrao == 1.0
    assert cr.POR_CHAVE["cargas_trecho_viga_no_pilar_na_viga"].padrao is True
