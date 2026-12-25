"""D-3124 (VI.11h6): laje sobre base elástica cercada de vigas no Modelo IV. No FOR0001.POR do TQS V26 (Térreo da OBRA-8, lajes L1 a L4 com
BEL) a reação da mola de cada nó da malha volta ao pórtico, sem momento, na viga do contorno mais perto do nó, somada ao que a laje já entrega à
viga: nos 33 nós da V51 e da V11, a carga concentrada é a soma das duas parcelas, até a 3ª casa. LDF inventado; oráculos à mão abaixo."""
import math
from collections import defaultdict

import pytest

from estructo import criterios as cr
from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Obra, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
LADO_X, LADO_Y = 4.20, 3.50                                # entre eixos

PILARES = "".join(f"  P{i} {i} NAS\n" for i in range(1, 5))
SECOES = "".join(f"  V{i} S1 20.0/50.0\n" for i in range(1, 5)) + "".join(
    f"  P{i} R 20.000/20.000 BASE 10.000000,10.000000\n" for i in range(1, 5))
NOS = " 1 0.0, 0.0\n 2 420.0, 0.0\n 3 420.0, 350.0\n 4 0.0, 350.0\n"
VIGAS = "  V1 EIXO 1P1 2P2\n  V2 EIXO 4P4 3P3\n  V3 EIXO 1P1 4P4\n  V4 EIXO 2P2 3P3\n"
FUND = (f"GEOMETRIA\n{NOS} 5 10.0, 10.0\n 6 410.0, 10.0\n 7 410.0, 340.0\n 8 10.0, 340.0\n{VIGAS}{PILARES}"
        "  L1 GRE AREA 132000.0 5 6 7 8 ANG 0.000\nFIM\n"
        f"DIMENSOES\n{SECOES}  L1     20.000 BEL 500.00,0.00,0.00\nFIM\n")
CIMA = f"GEOMETRIA\n{NOS}{VIGAS}{PILARES.replace('NAS', 'MOR')}FIM\nDIMENSOES\n{SECOES}FIM\n"


def _caso(criterio=None):
    plantas = [PlantaTQS("Fund", "Fundação", 0.0, 3.0, ler_ldf(FUND, FATOR)),
               PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(CIMA, FATOR))]
    e, _avisos = edificio_de_ldf("D3124", plantas, 25.0)
    proj = Projeto(obra=Obra("D3124"), edificios=[e])
    if criterio is not None:
        proj.criterios.append(Criterio("grelha_base_elastica_volta_as_vigas", criterio, "edifício", e.id))
    pav = e.pavimentos[0]
    snap = grelha.carregada(proj, e, pav.id, 1, 0)
    assert not snap.erros, snap.erros
    p = portico.gerar(proj, e)
    t = transferencia.transferir_edificio(proj, e, cg.carregar_portico(proj, e, p))
    assert not [d for d in t.portico.diagnosticos if d.gravidade == "erro" and d.codigo.startswith("S3")]
    return e, pav, snap, t


def _na_viga(e, pav, t, papel_da_laje=True):
    """{nome da viga: carga vertical do PP que veio da laje} e a lista (viga, posição, F, M)."""
    nomes = {v.id: v.nome for v in pav.vigas}
    barras = {b.id: b for b in t.portico.barras}
    soma, lista = defaultdict(float), []
    for c in t.portico.cargas_concentradas:
        if c.caso == "PP" and any(o.elemento_id == pav.lajes[0].id for o in c.origem):
            o = barras[c.barra_id].origem[0]
            soma[nomes.get(o.elemento_id, "pilar")] -= c.forca[2]
            lista.append((nomes.get(o.elemento_id, "pilar"), c))
    return soma, lista


def _molas(snap):
    r = ss.resolver_snapshot(snap, "PP")
    nos = {n.id: n for n in snap.nos}
    return [((nos[v.no].x, nos[v.no].y), -dict(v.molas)["UZ"] * r.deslocamentos[v.no][2]) for v in snap.vinculos
            if v.origem and v.origem[0].motivo == grelha.MOTIVO_BASE_ELASTICA]


def test_o_peso_inteiro_da_laje_chega_as_vigas():
    """Oráculo à mão: a laje pesa 0,20 × 25 = 5 kN/m² na área entre as faces, 4,00 × 3,30 = 13,2 m²: 66,0 kN. As molas levam a
    maior parte ao solo na grelha, mas o pórtico recebe a laje inteira, e as vigas opostas recebem o mesmo (simetria)."""
    e, pav, snap, t = _caso()
    no_solo = sum(q for _xy, q in _molas(snap))
    assert no_solo > 0.5 * 66.0
    soma, _l = _na_viga(e, pav, t)
    assert sum(soma.values()) == pytest.approx(66.0, rel=1e-2)
    entrada, saida = t.balanco[(pav.id, 1, 0, "PP")]
    assert saida[0] == pytest.approx(entrada[0], rel=1e-6)


def test_cada_mola_vai_a_viga_mais_perto_sem_momento():
    """Com e sem o critério, a diferença em cada viga é a soma das molas dos nós mais perto dela (distância ao eixo, à mão
    pelas coordenadas) e nenhuma carga nova traz momento."""
    e, pav, snap, t = _caso()
    e0, pav0, _s0, t0 = _caso(0.0)
    com, cargas = _na_viga(e, pav, t)
    sem, cargas0 = _na_viga(e0, pav0, t0)
    esperado, empate = defaultdict(float), 0.0
    for (x, y), q in _molas(snap):
        d = sorted([(y, "V1"), (LADO_Y - y, "V2"), (x, "V3"), (LADO_X - x, "V4")])
        if d[1][0] - d[0][0] < 1e-6:
            empate += q                                    # na bissetriz do canto as duas vigas servem
        else:
            esperado[d[0][1]] += q
    assert sum(esperado.values()) > 0.0
    for v in ("V1", "V2", "V3", "V4"):
        assert esperado[v] - 1e-3 <= com[v] - sem[v] <= esperado[v] + empate + 1e-3
    assert sum(com.values()) - sum(sem.values()) == pytest.approx(sum(esperado.values()) + empate, rel=1e-6)
    m = lambda l: sum(math.hypot(*c.momento) for _v, c in l)
    assert m(cargas) == pytest.approx(m(cargas0), abs=1e-6)


def test_sem_o_criterio_a_mola_fica_no_solo():
    e, pav, snap, t = _caso(0.0)
    soma, _l = _na_viga(e, pav, t)
    assert sum(soma.values()) == pytest.approx(66.0 - sum(q for _xy, q in _molas(snap)), rel=2e-2)


def test_criterio_no_catalogo_como_o_tqs_por_padrao():
    d = cr.POR_CHAVE["grelha_base_elastica_volta_as_vigas"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)
