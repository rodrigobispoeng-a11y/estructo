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
