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


def test_cabo_de_outra_viga_para_o_grupo():
    """«mantenha a VPROT208 separada, mas iguale a elevação dos cabos da VPROT209=VPROT210» (19/12/2026): o grupo fica
    com o cabo do TQS e os ajustes da VPROT208 (9 cabos); a passiva e a igualação dele não mudam."""
    import copy
    from tools.emitir_obra import aplicar_ajustes_protensao as aplicar
    proj, ed, ter, v = _caso()
    v.titulo_tqs, v.protensao_tqs = "VPROT208", {"cabo": {"nome": "C8"}}
    a = copy.deepcopy(v)
    a.id, a.nome, a.titulo_tqs, a.protensao_tqs, a.armadura_tqs = "a", "V909", "VPROT209", {"cabo": {"nome": "C9"}}, {
        "iguais": ["VPROT209", "VPROT210"]}
    b = copy.deepcopy(a)
    b.id, b.nome, b.titulo_tqs = "b", "V910", "VPROT210"
    a.igualado = b.igualado = "a"
    ter.vigas += [a, b]
    feitos = aplicar(ed, {"térreo": {"VPROT208": {"ativas": 9}, "VPROT209": {"cabo_de": "VPROT208"}}})
    assert not any("não encontrada" in f for f in feitos)
    vs = {x.titulo_tqs: x for x in ter.vigas}
    assert vs["VPROT208"].igualado == "" and vs["VPROT210"].igualado == "a"
    for t in ("VPROT209", "VPROT210"):
        assert vs[t].protensao_tqs == {"cabo": {"nome": "C8"}} and vs[t].protensao_ajustes["ativas"] == 9
    assert vs["VPROT209"].armadura_tqs["iguais"] == ["VPROT209", "VPROT210"]


def test_colunas_de_placas_2x2():
    """VPROT204=VPROT205 (19/12/2026): 4 placas em «2x2» (2 colunas de 2 na vertical) em vez de 4x1: ajuste
    «colunas» = 2. Numa face 50 × 60, com 15 cm entre eixos, cabem 3 por camada; com 2 colunas, 2 camadas de 2."""
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    livre = pdet.arranjo_placas(50.0, 60.0, 4, 30.0, deitada=False)
    duas = pdet.arranjo_placas(50.0, 60.0, 4, 30.0, deitada=False, esp=pdet.Espacamentos(colunas=2))
    def forma(arr):
        zs = sorted({round(p[0], 3) for p in arr.placas}) if hasattr(arr, "placas") else None
        return zs
    assert len(forma(duas)) == 2 and len(forma(livre)) > 2
    assert cabos.espacamentos({"colunas": 2}).colunas == 2


def test_colunas_valem_tambem_na_regra_da_grade():
    # 19/12/2026 (OBRA-14 VPROT204=VPROT205 «2x2»): as folhas desenham com a regra da grade ligada (`com_grade`);
    # 4 placas numa face larga saíam 4x1 mesmo com «colunas: 2».
    from estructo.protensao import grade
    from estructo.protensao.vigacalc import protensao_detalhe as pdet
    with grade.grade():
        livre = pdet.arranjo_placas(60, 30, 4, 15, None, pdet.PADRAO)
        duas = pdet.arranjo_placas(60, 30, 4, 15, None, pdet.Espacamentos(colunas=2))
    assert len(livre.colunas) == 4
    assert len(duas.colunas) == 2 and len(duas.placas) == 4


def test_viga_deixa_de_ser_protendida():
    # Eng. Rodrigo, 19/12/2026 (OBRA-14): «V212 não é mais protendida, foi armada em concreto armado».
    from estructo.modelo.elementos import viga_protendida
    proj, ed, ter, v = _caso(L=12.0, g=5.0, q=2.0)
    assert viga_protendida(v)
    feitos = aplicar_ajustes_protensao(ed, {"térreo": {v.nome: {"protendida": False}}})
    v = next(x for x in ter.vigas if x.id == v.id)
    assert not viga_protendida(v) and "deixa de ser protendida" in feitos[0]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    assert getattr(proc.vigas.get(v.id), "protensao", None) is None


def test_tabela_em_cabos_iguais():
    # Eng. Rodrigo, 19/12/2026 (OBRA-14 VPROT303, cabo calculado de 4 cordoalhas): «2 de 2», 2 cabos de 2 Ø na tabela.
    proj, ed, ter, v = _caso(L=12.0, g=5.0, q=2.0)
    aplicar_ajustes_protensao(ed, {"térreo": {v.nome: {"ativas": 4, "cabos": 2}}})
    v = next(x for x in ter.vigas if x.id == v.id)
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    ln = pdes.documento(vp, v, "V1").aplicacao[pdes.CHAVE_APLICACAO]["tabela"][0]
    um = pdes.documento(vp, v.__class__(**{**v.__dict__, "protensao_ajustes": {**v.protensao_ajustes, "cabos": 1}}),
                        "V1").aplicacao[pdes.CHAVE_APLICACAO]["tabela"][0]
    assert (um["cordoalhas"], um["quantidade"]) == (4, 1)
    assert (ln["cordoalhas"], ln["quantidade"]) == (2, 2)
    # a mesma cordoalha: comprimento unitário, total e ancoragens iguais
    assert (ln["unitario"], ln["total"], ln["ativas"]) == (um["unitario"], um["total"], um["ativas"])
