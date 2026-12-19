"""Ajustes do detalhe dos cabos por viga na emissão (Eng. Rodrigo, 19/12/2026, OBRA-14: «na VPROT304=VPROT305 faça o
encontro dos cabos ocorrer aproximadamente aos 5 m a partir das ancoragens»): `desvio_ini`/`desvio_fim` = 500 cm."""
import sys
from pathlib import Path

from estructo.protensao import cabos
from estructo.protensao import desenho as pdes
from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.emitir_obra import aplicar_ajustes_protensao  # noqa: E402


def test_encontro_dos_cabos_a_5_m_pela_viga_ou_titulo():
    proj, ed, ter, v = _caso(L=12.0, g=5.0, q=2.0)
    v.titulo_tqs = "VPROT304"
    feitos = aplicar_ajustes_protensao(ed, {"térreo": {"VPROT304": {"desvio_ini": 500, "desvio_fim": 500}},
                                            "Térreo ": {"V99": {"desvio_ini": 1}}})
    assert feitos[0].endswith("{'desvio_ini': 500, 'desvio_fim': 500}") and "não encontrada" in feitos[1]
    v = next(x for x in ter.vigas if x.id == v.id)            # o comando de domínio troca o objeto da viga
    assert v.protensao_ajustes["desvio_ini"] == 500
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    _doc, det, _a = cabos.documento_dxf(vp.protensao, vp.entrada, "V1", v)
    assert det.desvio_inicio == 500 and det.desvio_fim == 500
    pdes.documento(vp, v, "V1")                                  # o detalhe sai


def test_igualar_tres_protendidas_a_primeira():
    """«faça a VPROT208=VPROT209=VPROT210 todas com o mesmo traçado, mesma passiva e mesma quantidade de cabos»
    (19/12/2026): as três igualadas à VPROT208, com o desenho do TQS e o cabo dela, e o «ativas» dado na primeira vale
    para o grupo."""
    import copy
    from estructo.modelo import elementos as el
    from tools.emitir_obra import aplicar_ajustes_protensao as aplicar
    proj, ed, ter, v = _caso()
    v.titulo_tqs = "VPROT208"
    v.armadura_tqs = {"arquivo": "00050908.DWG", "ferros": []}
    v.protensao_tqs = {"cabo": {"nome": "C8"}}
    outras = []
    for k, t in ((2, "VPROT209"), (3, "VPROT210")):
        w = copy.deepcopy(v)
        w.id, w.nome, w.titulo_tqs, w.armadura_tqs, w.protensao_tqs = f"v{k}", f"V90{k}", t, {"arquivo": "x"}, {}
        ter.vigas.append(w)
        outras.append(w)
    feitos = aplicar(ed, {"igualar": {"térreo": [["VPROT208", "VPROT209", "VPROT210"]]},
                          "térreo": {"VPROT208": {"ativas": 9}}})
    assert feitos[0].endswith("VPROT208=VPROT209=VPROT210 igualadas à V1")
    vs = {x.titulo_tqs: x for x in ter.vigas}
    assert {x.igualado for x in vs.values()} == {v.id}
    assert vs["VPROT208"].armadura_tqs["iguais"] == ["VPROT208", "VPROT209", "VPROT210"]
    assert all(x.protensao_tqs == {"cabo": {"nome": "C8"}} for x in vs.values())
    assert all(x.protensao_ajustes.get("ativas") == 9 for x in vs.values())
    assert pp.armadura_tqs_da_protendida(ter, vs["VPROT210"]) is vs["VPROT208"].armadura_tqs
    assert isinstance(vs["VPROT209"], el.Viga)
