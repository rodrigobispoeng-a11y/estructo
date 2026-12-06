"""Achado da VI.10 (Ronaldo, 06/12/2026) na T.10h: com o topo do pilar acompanhando as vigas que chegam nele
(`Pilar.desnivel_topo`), o lance de baixo deixava de terminar na cota da planta e a grelha ficava sem a mola G7
(K3-G7-SEM-LANCE). A mola continua medida até a planta, como antes da T.10h.

Oráculo: o próprio edifício com `desnivel_topo` = 0 (a mola de antes da T.10h, medida no Mod-Padrão, D-183): as molas
dos pilares com o topo 0,30 abaixo (PA) e 0,20 acima (PB) da planta têm de ser as mesmas."""
from test_importar_ldf import BASE, FATOR, TOPO_DESNIVEL

from estructo.analitico import grelha
from estructo.modelo import Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf


def _molas(zerar: bool):
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(TOPO_DESNIVEL, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _avisos = edificio_de_ldf("Teste", plantas, 25.0)
    assert {p.nome: round(p.desnivel_topo, 2) for p in e.pilares} == {"PA": 0.30, "PB": -0.20}
    if zerar:
        for p in e.pilares:
            p.desnivel_topo = 0.0
    topo = next(p for p in e.pavimentos if p.nome == "Topo")
    snap = grelha.gerar(Projeto(edificios=[e]), e, topo.id, 1)
    assert not any(d.codigo == "K3-G7-SEM-LANCE" for d in snap.diagnosticos)
    return sorted((v.mola_regra.coeficientes for v in snap.vinculos if v.mola_regra is not None), key=str)


def test_mola_g7_medida_ate_a_planta_com_o_topo_do_pilar_desnivelado():
    com = _molas(zerar=False)
    assert com and com == _molas(zerar=True)
