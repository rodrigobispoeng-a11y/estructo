"""D-2140 (regressão do #1331/D-1857 achada pelo placar em 12/12/2026): encontro de vigas que cai na estação de eixo fora.

Oráculo: o pórtico do TQS da OBRA-3 (ESPACIAL/FOR0001.POR do pacote R00, lido barra a barra; números só na pasta privada).
No 02-SUPERIOR, «V110 EIXO 7AV114 44N 45P23» e «V118 EIXO 35RV112 45P23 46RP109 …»: o P23 (30/40, centro no nó 44) fica
no eixo da V110, que segue 32 cm além dele até o nó 45, onde termina sobre a V118; a V118 passa a 32 cm do centro do
P23, fora da seção. No .POR as barras 275/276 da V118 chegam ao nó 179 do P23 com offset rígido de 0,321 m e a barra 235
da V110 termina no mesmo nó 179: as duas vigas e o pilar se encontram num nó só. Com a D-1857 a V118 ganhou a estação de
eixo fora no P23 no ponto do encontro, e a fusão das estações engolia o encontro com a V110 sem passar adiante: a ponta
da V110 ficava solta (rótula em RY na ponta apoiada) e o pórtico inteiro da OBRA-3 virava mecanismo («GL sem rigidez:
UX e RY»), sem pilares nem sapatas.

Caso (geometria à mão, LDF em cm): plantas N0 (cota 0) e N1 (3 m). P1 (0; 0), P2 (500; 0), P3 (532; −300) e
P4 (532; 300), todos 20 × 20. A V1 (14/40) vai de (0; 0) a (532; 0) passando pelo centro do P2 («2N») e termina em
(532; 0) com «3P2»; a V2 (14/40) vai de (532; −300) a (532; 300) com «3P2» no meio: o eixo dela passa a 32 cm do centro
do P2 (mais que b/2 = 7 cm e que a meia seção de 10 cm). Esperado (como o TQS): a ponta da V1 liga ao nó do P2 pelo
encontro com a V2 e o pórtico resolve uma força vertical na ponta da V1 sem mecanismo.
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665


def _edificio():
    nos = (" 1 0.0, 0.0\n 2 500.0, 0.0\n 3 532.0, 0.0\n 4 532.0, -300.0\n 5 532.0, 300.0\n")
    dims = "".join(f"  {p} R 20.000/20.000 BASE 10.000000,10.000000\n" for p in ("P1", "P2", "P3", "P4"))
    dims += "  V1 S1 14.0/40.0\n  V2 S1 14.0/40.0\n"

    def planta(fim):
        return ("GEOMETRIA\n" + nos + "  V1 EIXO 1P1 2N 3P2\n  V2 EIXO 4P3 3P2 5P4\n"
                + f"  P1 1 {fim}\n  P2 2 {fim}\n  P3 4 {fim}\n  P4 5 {fim}\nFIM\nDIMENSOES\n" + dims + "FIM\n")
    plantas = [PlantaTQS("N0", "Fundação", 0.0, 3.0, ler_ldf(planta("NAS"), FATOR, tolerante=True)),
               PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(planta("MOR"), FATOR, tolerante=True))]
    return edificio_de_ldf("D2140", plantas, 25.0)


def _ponta_da_v1(e, snap):
    v1 = next(v for p in e.pavimentos if p.nome == "N1" for v in p.vigas if v.nome == "V1")
    nos = [n for n in snap.nos if n.origem and n.origem[0].elemento_id == v1.id]
    return max(nos, key=lambda n: n.x)


def test_v2_ganha_a_estacao_de_eixo_fora_no_p2():
    e, avisos = _edificio()
    assert any("V2" in a and "P2" in a and "D-1857" in a for a in avisos)
    snap = portico.gerar(Projeto(edificios=[e]), e)
    assert any(d.codigo == "K2-PILAR-NA-LARGURA" and "V2" in d.mensagem and "D-1857" in d.mensagem
               for d in snap.diagnosticos)


def test_ponta_da_v1_liga_ao_no_do_p2_pelo_encontro():
    e, _ = _edificio()
    snap = portico.gerar(Projeto(edificios=[e]), e)
    ponta = _ponta_da_v1(e, snap)
    assert ponta.x == pytest.approx(5.32) and ponta.y == pytest.approx(0.0)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    topo_p2 = max((n for n in snap.nos if n.origem and n.origem[0].elemento_id == p2.id), key=lambda n: n.z)
    elos = [b for b in snap.barras if {b.no_i, b.no_j} == {ponta.id, topo_p2.id}
            and any(o.motivo == "encontro_vigas" for o in b.origem)]
    assert len(elos) == 1


def test_portico_resolve_sem_mecanismo():
    e, _ = _edificio()
    s = portico.gerar(Projeto(edificios=[e]), e)
    ponta = _ponta_da_v1(e, s)
    snap = replace(s, casos=(ct.CasoAnalise("P", "ELU_vertical"),),
                   cargas_nodais=(ct.CargaNodal("FP", "P", ponta.id, (0.0, 0.0, -10.0), (0.0, 0.0, 0.0),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "P")       # antes: nucleo.Mecanismo (UX e RY da ponta)
    # a ponta está presa ao nó do P2 por elo rígido (braço d = 0,32 m em x): cinemática de corpo rígido,
    # uz(ponta) = uz(P2) − θy(P2)·d (McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    topo_p2 = max((n for n in s.nos if n.origem and n.origem[0].elemento_id == p2.id), key=lambda n: n.z)
    u_p2, u_ponta = r.deslocamentos[topo_p2.id], r.deslocamentos[ponta.id]
    d = ponta.x - topo_p2.x
    assert d == pytest.approx(0.32)
    assert u_ponta[2] == pytest.approx(u_p2[2] - u_p2[4] * d, rel=1e-6, abs=1e-12)
    assert u_ponta[2] < 0.0
