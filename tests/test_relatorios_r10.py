"""R.10 (24/12/2026, pedido do Eng. Rodrigo: otimizar a apresentação dos resultados): notas de rotina fora dos avisos,
«O que conferir primeiro», mais solicitados, grupo sem resultado e ordem pelo aproveitamento.

Oráculo: textos e situações escritos à mão; a viga é a V1 da fatia (`test_fatia_viga_grelha`, 20 kN/m), cujos números
já têm oráculo em `test_relatorios_vigas`."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import avisos as av
from estructo import execucao_global as eg
from estructo import notas_calculo as nc
from estructo import relatorio_completo as rc
from estructo import relatorios_piscinas_escadas as rpe
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo.vigas import processamento as pr

from test_fatia_viga_grelha import caso

MIN_1 = "Vão 1: As calculada (0,50 cm²) menor que As,min (1,39 cm²): adotada As,min."
MIN_P2 = "Apoio P2: As calculada (0,84 cm²) menor que As,min (1,85 cm²): adotada As,min."
TORCAO = ("Vão 1: TSd = 0,12 kN·m < 5 % de TRd2 = 10,14 kN·m: torção desprezada (resíduo da torção de compatibilidade, "
          "17.5.1.2; D-1229)")
FLECHA = ("Flecha diferida com αf por incremento como o TQS: 1,50 em 5, 1,30 em 5 e 0 em 2 dos 12 incrementos iguais da carga "
          "(D-2605): αf equivalente 1.17.")
SERIO = "Armadura superior insuficiente de s = 7,94 a 10,96 m: detalhe à mão."


def test_so_a_rotina_sai_do_texto():
    for t in (MIN_1, MIN_P2, TORCAO, FLECHA, "vão 1: " + FLECHA):
        assert nc.separar(t)[1] == "", t
    notas, resto = nc.separar(" ".join((MIN_1, SERIO, MIN_P2, TORCAO)))
    assert resto == SERIO and [n[:2] for n in notas] == [("minima", "Vão 1"), ("minima", "Apoio P2"), ("torcao", "Vão 1")]
    for t in (SERIO, "As + As′ = 45,00 cm² passa de As,max = 4 % Ac = 40,00 cm²: aumente a seção.",
              "Vão 1: torção não desprezada", "flecha não calculada (sem apoio)"):
        assert nc.separar(t) == ([], t)


def test_notas_resumidas_numa_linha_por_tipo():
    notas = [n for t in (MIN_1, MIN_P2, TORCAO, "vão 1: " + FLECHA) for n in nc.separar(t)[0]]
    minima, torcao, flecha = nc.resumir(notas)
    assert minima.endswith("As,mín): Vão 1, Apoio P2") and torcao.endswith(": Vão 1")
    assert "TQS" not in flecha and flecha.endswith(": Vão 1") and "1,50 em 5" in flecha


def test_aviso_da_central_nao_repete_nem_perde():
    a = rgp._Acumulador(rgp.VIGAS, "v1", "V1", "Tipo")
    a.avisar(MIN_1)
    assert a.situacao == rgp.ATENDE and a.motivos == [] and len(a.notas) == 1
    a.avisar_central("VIG-06", f"V1 (Tipo): {MIN_1} vão 1: {FLECHA}")
    assert a.situacao == rgp.ATENDE and a.motivos == [] and len(a.notas) == 2
    a.avisar(SERIO)
    a.avisar_central("VIG-06", f"V1 (Tipo): {MIN_1} {SERIO}")            # já está nos motivos
    assert a.situacao == rgp.COM_AVISOS and a.motivos == [SERIO]
    a.avisar_central("VIG-06", f"V1 (Tipo): {MIN_1} {SERIO} Outra coisa a ver.")
    assert a.motivos == [SERIO, "VIG-06: V1 (Tipo): Outra coisa a ver."]


@pytest.fixture(scope="module")
def global_viga():
    proj, ed, ter, v = caso(q=20.0)
    r = eg.ResultadoGlobal((eg.VIGAS,))
    r.vigas = {ter.id: pr.processar_pavimento(proj, ed, ter.id)}
    return ed, ter, v, r


def test_viga_so_com_rotina_atende_e_o_erro_da_central_continua(global_viga):
    ed, _ter, v, r = global_viga
    vp = next(iter(r.vigas.values())).vigas[v.id]
    guardados = list(vp.avisos)
    try:
        vp.avisos[:] = [MIN_1, TORCAO]
        el = rgp.grupos(ed, r)[0].elementos[0]
        assert el.situacao == rgp.ATENDE and el.motivos == () and len(el.notas) >= 2
        pagina = rr.pagina(f"viga/{v.id}", rr.Contexto(ed, r))
        assert "<h2>Notas de cálculo</h2>" in pagina and "Avisos (" not in pagina
        central = av.Central()
        central.registrar(av.VIGAS, [av.Aviso("VIG-05", av.ERRO, "V1 (Térreo): flecha acima do limite.", v.id, av.VIGAS)])
        el = rgp.grupos(ed, r, central)[0].elementos[0]
        assert el.situacao == rgp.NAO_ATENDE and el.motivos == ("VIG-05: V1 (Térreo): flecha acima do limite.",)
        vp.avisos[:] = [MIN_1, SERIO]
        inicio = rr.pagina("inicio", rr.Contexto(ed, r))
        assert "O que conferir primeiro" in inicio and SERIO.split(" de s")[0] in inicio and "adotada As,min" not in inicio
    finally:
        vp.avisos[:] = guardados


def test_mais_solicitados_e_ordem_pelo_uso(global_viga):
    ed, _ter, v, r = global_viga
    ctx = rr.Contexto(ed, r)
    rv = ctx.resumo_viga(v.id)
    itens = {x[4]: x[5] for x in rr.mais_solicitados(ctx)}
    assert itens["Cortante, VSd/VRd2"] == rv.vsd_vrd2_max and itens["Flecha / limite"] == rv.flecha_rel_max
    assert list(itens.values()) == sorted(itens.values(), reverse=True)
    pagina = rr.pagina("grupo/vigas/uso", ctx)
    assert "Todas as vigas" in pagina and "estructo:grupo/vigas'" in pagina
    papel = rc.para_impressao(pagina)
    assert "Do mais solicitado" not in papel and "Por pavimento" not in papel
    # sem dimensionamento antes de todas; depois, a de maior fração em qualquer das verificações
    def res(vv, fl, erro=None):
        return NS(erro=erro, vsd_vrd2_max=vv, torcao_max=None, flecha_rel_max=fl)
    usos = [rr._uso_da_viga(x) for x in (res(0.2, 0.9), res(0.5, 0.1), res(None, None, "sem apoio"), None)]
    assert usos == [0.9, 0.5, float("inf"), float("inf")]


def test_grupo_do_modelo_sem_resultado_aparece(global_viga):
    ed, _ter, _v, r = global_viga
    pav = NS(id="t", nome="Tipo", lajes=[NS(base_elastica=0.0), NS(base_elastica=0.0), NS(base_elastica=500.0)], muros=[NS()],
             cortinas=[], piscinas=[], escadas=[])
    ctx = rr.Contexto(ed, r)
    ctx.edificio = NS(nome="E", pavimentos=[pav])
    assert rr.grupos_sem_resultado(ctx) == [(rgp.LAJES, 2), (rgp.MUROS, 1)]          # o radier não conta como laje
    assert "Sem resultado" in rr._validacao(ctx)
    ctx.grupos = [NS(chave=rgp.LAJES), NS(chave=rgp.MUROS)]
    assert rr.grupos_sem_resultado(ctx) == []


def test_fundacao_sem_admissivel_nao_sai_ok():
    for situacao, texto, esperada in ((rgp.ATENDE, "Não verificado", rgp.COM_AVISOS), (rgp.ATENDE, "OK", rgp.ATENDE),
                                      (rgp.NAO_ATENDE, "Não verificado", rgp.NAO_ATENDE)):
        a = rgp._Acumulador(rgp.SAPATAS, "s", "S1", "", situacao=situacao, valores=("",) * 7 + (texto,) + ("OK",) * 4)
        rgp._sem_verificar(a, 7, "tensão no solo não verificada")
        assert a.situacao == esperada


def test_sem_barra_horizontal_por_arredondamento(qtbot, global_viga):
    from PySide6.QtCore import Qt
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    ed, _ter, _v, r = global_viga
    j = JanelaRelatorioGlobal([], contexto=rr.Contexto(ed, r))
    qtbot.addWidget(j)
    j.show()
    j.navegador._barra_horizontal(0, 2)
    assert j.navegador.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    j.navegador._barra_horizontal(0, 300)
    assert j.navegador.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded


def test_mesmo_motivo_numa_linha_so(global_viga):
    ed, _ter, _v, r = global_viga
    ctx = rr.Contexto(ed, r)
    motivo = ("carga na estaca não verificada",)
    ctx.grupos = [rgp.GrupoConferido(rgp.BLOCOS, tuple(rgp.ElementoConferido(rgp.BLOCOS, f"b{k}", f"B{k}", "Fundação", s, m)
                                     for k, s, m in ((1, rgp.COM_AVISOS, motivo), (2, rgp.COM_AVISOS, motivo),
                                                     (3, rgp.NAO_ATENDE, ("BLO-04: B3: a biela esmaga",)))))]
    t = rr._a_conferir(ctx)
    assert t.count("carga na estaca não verificada") == 1 and t.count("<tr") == 3          # título, B3, B1 e B2
    assert t.index(">B3<") < t.index(">B1<") < t.index(">B2<") and "BLO-04" not in t


def test_numero_com_ponto_decimal_ou_milhar_vai_inteiro_para_a_unidade_da_tela():
    # à mão: 44,39/9,80665 = 4,53; 1.234,56/9,80665 = 125,89; 200/9,80665 = 20,39
    assert rr._texto_de_tela("Md = 44.39 kN·m/m não cabe") == "Md = 4,53 tf·m/m não cabe"
    assert rr._texto_de_tela("Md = 44,39 kN·m") == "Md = 4,53 tf·m"
    assert rr._texto_de_tela("N = 1.234,56 kN") == "N = 125,89 tf"
    assert rr._texto_de_tela("VSd = 200.0 kN") == "VSd = 20,39 tf"
    assert rpe._tela("carga de 1.234,56 kN/m²") == "carga de 125,89 tf/m²"


def test_o_motivo_que_piora_a_situacao_vem_primeiro():
    a = rgp._Acumulador(rgp.SAPATAS, "x", "S1", "Fundação")
    a.piorar(rgp.COM_AVISOS, "falta a tensão admissível")
    a.piorar(rgp.SEM_DIMENSIONAMENTO, "impossível dimensionar")
    a.piorar(rgp.COM_AVISOS, "outro aviso")
    assert a.congelar().motivos == ("impossível dimensionar", "falta a tensão admissível", "outro aviso")
