"""BE.1 (D-2090, D-2091): laje sobre base elástica do TQS («BEL k,kx,ky» na dimensão da laje do LDF), como na planta
01-TOPO-FUND1 da OBRA-7 (L1 e L2 de 40 cm, «BEL 500.00,0.00,0.00», GREFOR.LST: «Lajes cujo carregamento não foi
distribuído para as vigas»). Medido no FOR0001M.GRE dessa planta (TQS V26.8.42, material privado):
- cada nó de cruzamento da malha das lajes tem «RRE000» com Z = 500 tf/m (151 nós, borda ou meio: a mola é o valor do
  BEL por nó, sem área de influência); nós de ponta (contorno, face de pilar, ponta plastificada) não têm mola. Nenhum
  bordo livre dessa planta cai numa linha da malha; quando cai, o cruzamento tem mola (SE.4a2, D-2817, FOR0002M.GRE do EST-RADIER);
- o G11 dos pilares que nascem nessa planta (a mais baixa) sai com o lance fictício de 1,0 m do G7 (D-183): b = 0,35,
  d = 0,60 (1,5 · 0,40), E = 3,506E6 tf/m² dão Z = E·b·d/1,0/4 = 1,841E5 tf/m, giro na barra E·d·b³/12 = 7516 e
  flexão E·b·d³/12 = 22090 tf·m/rad (Σ = 1/1,0, divisores 4 do G11), os valores do .GRE.
LDF inventado no formato do real; oráculos à mão abaixo (tf → kN por 9,80665)."""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Obra, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

# Fundação (cota 0, a mais baixa): V1 de P1 (0; 0) a P2 (400; 0); L1 de 40 cm sobre base elástica encostada na V1 e
# nos dois pilares, bordo livre nos outros três lados (faixa sobre o solo, como as L1/L2 da OBRA-7).
FUND = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 7 400.0, 140.0
 8 0.0, 140.0
  V1 EIXO 1P1 2P2
  P1 1 NAS
  P2 2 NAS
  L1 GRE AREA 56000.0 1 P1 2 P2 LIV 7 LIV 8 LIV ANG 0.000
FIM
DIMENSOES
  V1 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  L1     40.000 BEL 500.00,0.00,0.00 BALANCO LARM 1 1
FIM
"""

CIMA = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V1 EIXO 1P1 2P2
  P1 1 MOR
  P2 2 MOR
FIM
DIMENSOES
  V1 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
FIM
"""


def _importar(fund=FUND):
    plantas = [PlantaTQS("Fund", "Fundação", 0.0, 3.0, ler_ldf(fund, FATOR)),
               PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(CIMA, FATOR))]
    e, _avisos = edificio_de_ldf("BE1", plantas, 25.0)
    return Projeto(obra=Obra("BE1"), edificios=[e]), e


def test_ldf_le_o_bel_da_laje():
    """A linha real da OBRA-7: espessura, BEL (tf/m → kN/m) e o BALANCO que vem depois."""
    p = ler_ldf("DIMENSOES\n  L1     40.000 BEL 500.00,0.00,0.00 BALANCO LARM 1 1\nFIM\n".replace(
        "DIMENSOES", "GEOMETRIA\n 1 0.0, 0.0\n 2 100.0, 0.0\n 3 100.0, 100.0\n"
        "  L1 GRE AREA 5000.0 1 LIV 2 LIV 3 LIV ANG 0.000\nFIM\nDIMENSOES"), FATOR)
    (laje,) = p.lajes
    assert laje.espessura == pytest.approx(0.40)
    assert laje.balanco
    assert laje.base_elastica == pytest.approx((500.0 * FATOR, 0.0, 0.0))


def test_importacao_grava_a_base_elastica_na_laje():
    _proj, e = _importar()
    (laje,) = e.pavimentos[0].lajes
    assert laje.base_elastica == pytest.approx(500.0 * FATOR)
    assert laje.base_elastica_horizontal == pytest.approx((0.0, 0.0))
    sem = FUND.replace(" BEL 500.00,0.00,0.00", "")
    _p, e2 = _importar(sem)
    assert e2.pavimentos[0].lajes[0].base_elastica == 0.0


def _grelha():
    proj, e = _importar()
    pav = e.pavimentos[0]
    return proj, e, pav, grelha.carregada(proj, e, pav.id, 1, 0)


def test_mola_do_bel_em_cada_cruzamento_da_malha():
    _proj, _e, pav, snap = _grelha()
    assert not snap.erros, snap.erros
    (laje,) = pav.lajes
    nos = {n.id: n for n in snap.nos}
    solo = [v for v in snap.vinculos if v.origem and v.origem[0].motivo == grelha.MOTIVO_BASE_ELASTICA]
    assert solo and all(v.origem[0].elemento_id == laje.id for v in solo)
    # o valor do BEL por nó, sem área de influência (500 tf/m em todos, como os 151 nós do .GRE real)
    assert {round(dict(v.molas)["UZ"], 6) for v in solo} == {round(500.0 * FATOR, 6)}
    assert all(v.restricoes == (False,) * 6 and v.unidade_molas == "kN/m" for v in solo)
    # nenhum nó com mola no eixo da V1 (y = 0) nem no bordo x = 4 (fora das linhas da malha), nem dentro dos pilares (0,30 × 0,30 nos
    # cantos); os bordos livres x = 0 e y = 1,40 (4 × 0,35) caem em linhas da malha e têm (D-2817)
    for v in solo:
        n = nos[v.no]
        assert n.x < 4.0 - 1e-3 and 1e-3 < n.y < 1.40 + 1e-3
        assert not (n.x < 0.15 + 1e-3 and n.y < 0.15 + 1e-3)
    assert any(abs(nos[v.no].y - 1.40) < 1e-3 for v in solo)
    # cada nó com mola é cruzamento: chegam 3 ou mais barras da laje; no bordo livre, que não tem barra ao longo, só a que vem de dentro
    grau = {}
    for b in snap.barras:
        if b.tipo == "grelha_laje":
            for x in (b.no_i, b.no_j):
                grau[x] = grau.get(x, 0) + 1
    assert all(grau[v.no] >= (3 if nos[v.no].y < 1.40 - 1e-3 and nos[v.no].x > 1e-3 else 1) for v in solo)


def test_g11_do_pilar_que_nasce_na_fundacao_com_o_lance_de_1_m():
    """Antes: «G11 sem lance abaixo» e S2-MOLA-REGRA (a grelha da 01-TOPO-FUND1 não resolvia). Fórmula medida (D-186)
    com Σ = 1/1,0 m: Z = b·d/1,0/4 (× E), d = mín(corda 0,30; 1,5 · 0,40 = 0,60) = 0,30, b a largura da barra."""
    _proj, e, _pav, snap = _grelha()
    assert not [d for d in snap.diagnosticos if d.codigo in ("K3-G11-SEM-LANCE", "K3-G11-SEM-REGRA")]
    erros, _avisos = ss.capacidades(snap, snap.casos[0].id)
    assert not erros, erros
    pilares = {p.id for p in e.pilares}
    g11 = [v for v in snap.vinculos if v.mola_regra is not None and v.origem and v.origem[0].elemento_id in pilares
           and v.origem[0].motivo == "apoio_laje_grelha"]
    assert g11
    secoes = {x.id: dict(x.dimensoes) for x in snap.secoes}
    larguras = {}
    for b in snap.barras:
        if b.tipo == "grelha_laje" and "b" in secoes.get(b.secao_id, {}):
            for x in (b.no_i, b.no_j):
                larguras.setdefault(x, set()).add(round(secoes[b.secao_id]["b"], 6))
    for v in g11:
        kz = dict(((a, c), k) for a, c, k in v.mola_regra.coeficientes)[("UZ", "UZ")]
        assert any(kz == pytest.approx(b * 0.30 / 1.0 / 4.0) for b in larguras[v.no]), (kz, larguras[v.no])


def test_carga_que_vai_ao_solo_nao_sobe_ao_portico():
    """Equilíbrio (oráculo à mão): no peso próprio, Σ molas do solo + reações nos pilares = peso da laje e da viga.
    Laje 4,00 × 1,40 × 0,40 × 25 = 56,0 kN; na transferência, a parte das molas fica no solo: o pórtico recebe da grelha
    só o resto (soma das reações dos pilares), sem resíduo nem destino faltando."""
    proj, e, pav, snap = _grelha()
    caso = "PP"
    r = ss.resolver_snapshot(snap, caso)
    nos = {n.id: n for n in snap.nos}
    solo = [v for v in snap.vinculos if v.origem and v.origem[0].motivo == grelha.MOTIVO_BASE_ELASTICA]
    no_solo = sum(dict(v.molas)["UZ"] * -r.deslocamentos[v.no][2] for v in solo)
    assert no_solo > 0.0
    # a laje sozinha pesa 56,0 kN: o solo leva uma parte dela, nunca mais que ela inteira mais a viga (0,2·0,5·4·25 = 10)
    assert 0.0 < no_solo < 56.0 + 10.0
    p = portico.gerar(proj, e)
    t = transferencia.transferir_edificio(proj, e, cg.carregar_portico(proj, e, p))
    erros = [d for d in t.portico.diagnosticos if d.gravidade == "erro" and d.codigo.startswith("S3")]
    assert not erros, erros
    entrada, saida = t.balanco[(pav.id, 1, 0, caso)]
    assert saida[0] == pytest.approx(entrada[0], rel=1e-6)
    subiu = sum(-c.forca[2] for c in t.portico.cargas_concentradas if c.caso == caso
                and c.origem and any(o.elemento_id == pav.lajes[0].id for o in c.origem))
    # o que sobe da laje ao pórtico é o peso dela menos o que o solo levou (só a laje carrega a grelha no PP)
    assert subiu == pytest.approx(entrada[0] - no_solo, rel=1e-3, abs=1e-3)
    assert math.isfinite(subiu)
