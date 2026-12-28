"""D-379: vigas dimensionadas pelos esforços do pórtico espacial, como o TQS («transferir esforços do pórtico para as
vigas»; rodada R1 da ponte TQS × Estructo, 29/11/2026: o momento negativo junto aos pilares saía ~10× menor no Estructo
porque as vigas vinham da grelha, com o apoio no pilar pela mola G7, e as do TQS do pórtico).

Nenhum cálculo novo: o pórtico (`aplicacoes.pilares_do_modelo.portico_resolvido`) e a leitura das barras «portico» da
viga (`vigas.leitura.esforco_do_solver`, V.1c) já têm os oráculos deles. O oráculo aqui é a própria leitura: com o
critério no pórtico, o esforço que dimensiona a viga é, diagrama a diagrama, o do pórtico; com o critério na grelha, o
da grelha, como antes. Portal do test_fatia_pilar_2: V1 de 5 m entre P1 e P2, carga de parede uniforme.
"""
from __future__ import annotations

from dataclasses import replace

import pytest
from test_fatia_pilar_2 import caso

from estructo import execucao_global as eg
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import leitura as lt
from estructo.vigas import processamento as pv
from estructo.vigas.esforcos import ELU

# AT.3 (D-2242): oráculos com o desaprumo no pórtico (padrão de antes da troca ao TQS)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238", "padroes_antes_da_d2240")


@pytest.fixture(scope="module")
def portal():
    proj, ed = caso([("vigas_esforcos", pv.ESFORCOS_ENVOLTORIA)])
    return proj, ed, pm.portico_resolvido(proj, ed, "teste")


def _ter(ed):
    return next(p for p in ed.pavimentos if p.nome == "Térreo")


def _mesmos(a, b):
    assert [d.nome for d in a.diagramas] == [d.nome for d in b.diagramas]
    for da, db in zip(a.diagramas, b.diagramas, strict=True):
        assert da.x == pytest.approx(db.x, abs=1e-12) and da.m == pytest.approx(db.m, abs=1e-9)
        assert da.v == pytest.approx(db.v, abs=1e-9)


@pytest.fixture(scope="module")
def portal_so_portico():
    proj, ed = caso([("vigas_esforcos", pv.ESFORCOS_PORTICO)])
    return proj, ed, pm.portico_resolvido(proj, ed, "teste")


def test_criterio_no_portico_le_o_portico(portal_so_portico):
    proj, ed, portico = portal_so_portico
    proc = pv.processar_pavimento(proj, ed, _ter(ed).id, servico=False, portico=portico)
    vp = next(iter(proc.vigas.values()))
    assert vp.ok, vp.erro
    snap, res, combs, _av = portico
    elu = [c for c in combs if c.finalidade == cb.ELU]          # o pórtico só entra no ELU das vigas
    esperado = lt.esforco_do_solver(snap, res, elu, vp.viga_id, tipo=lt.PORTICO, ocorrencia=1,
                                    eixo=vp.entrada.eixo)
    # D-1054: o esforço traz também os diagramas do VTN (envoltória como o TQS), com o nome marcado
    s3, r3 = portico.vtn
    vtn = lt.esforco_do_solver(s3, r3, elu, vp.viga_id, tipo=lt.PORTICO, ocorrencia=1, eixo=vp.entrada.eixo)
    esperado = replace(esperado, diagramas=esperado.diagramas + tuple(replace(d, nome=f"{d.nome} (VTN)")
                                                                      for d in vtn.diagramas))
    _mesmos(vp.esforco, esperado)
    assert "portico" in vp.esforco.identificacao


def test_padrao_e_o_portico_como_o_tqs():
    """R1 da ponte (29/11/2026), V5 do Tipo, vão 2: a grelha do TQS sozinha dá Mk+ +40,4 kN·m e o VGESFS +30,2, menor
    que o da grelha. Logo o VGESFS não é o maior dos dois modelos: as vigas saem do pórtico (D-379)."""
    proj, ed = caso()
    assert pv.modo_dos_esforcos(proj, ed) == pv.ESFORCOS_PORTICO


def test_opcao_envoltoria_da_grelha_e_do_portico(portal, portal_so_portico):
    """Opção do critério: o esforço leva os diagramas das duas origens e o dimensionamento toma a envoltória: o
    negativo da ponta é o mais negativo dos dois, o positivo o maior."""
    proj, ed, portico = portal
    assert pv.modo_dos_esforcos(proj, ed) == pv.ESFORCOS_ENVOLTORIA
    ter = _ter(ed)
    env = next(iter(pv.processar_pavimento(proj, ed, ter.id, servico=False, portico=portico).vigas.values()))
    grelha = next(iter(pv.processar_pavimento(proj, ed, ter.id, servico=False).vigas.values()))
    proj_p, ed_p, portico_p = portal_so_portico
    so_p = next(iter(pv.processar_pavimento(proj_p, ed_p, _ter(ed_p).id, servico=False,
                                            portico=portico_p).vigas.values()))
    nomes = [f"{d.nome} (grelha)" for d in grelha.esforco.diagramas] + \
        [f"{d.nome} (pórtico)" for d in so_p.esforco.diagramas]
    assert [d.nome for d in env.esforco.diagramas] == nomes
    e, g, p = (x.esforco.envoltoria(ELU) for x in (env, grelha, so_p))
    assert min(e.m_min) == pytest.approx(min(min(g.m_min), min(p.m_min)), abs=1e-9)
    assert max(e.m_max) == pytest.approx(max(max(g.m_max), max(p.m_max)), abs=1e-9)
    assert min(p.m_min) < min(g.m_min)              # no portal, o negativo da ponta vem do pórtico


def test_criterio_na_grelha_mantem_a_grelha(portal):
    _proj, _ed, portico = portal
    proj2, ed2 = caso([("vigas_esforcos", pv.ESFORCOS_GRELHA)])
    ter = _ter(ed2)
    com = pv.processar_pavimento(proj2, ed2, ter.id, servico=False, portico=portico)
    sem = pv.processar_pavimento(proj2, ed2, ter.id, servico=False)
    a, b = next(iter(com.vigas.values())), next(iter(sem.vigas.values()))
    assert "grelha_viga" in a.esforco.identificacao
    _mesmos(a.esforco, b.esforco)


def test_portico_engasta_mais_que_a_grelha_e_fecha_o_equilibrio(portal_so_portico):
    """Oráculo de estática (viga simétrica com carga uniforme, Beer e Johnston, *Mecânica Vetorial para Engenheiros:
    Estática*, 9.ª ed., cap. 7). A carga de ELU1 da viga inteira, P = 1,4·30·5 = 210 kN (NBR 8681), chega ao trecho
    deformável do pórtico, ℓ = x_fim − x_início entre as estações das pontas, distribuída nele (transferência S.3b, que
    preserva a resultante): V_ponta = P/2 = 105 kN e M_meio − M_ponta = (P/2)·(ℓ/2) − (P/ℓ)·(ℓ/2)²/2 = P·ℓ/8. Leitura
    física, o achado da R1: o
    pórtico dá à viga o engaste dos pilares, e o negativo na ponta sai maior, em módulo, que o da grelha (mola G7)."""
    proj, ed, portico = portal_so_portico
    ter = _ter(ed)
    pelo_portico = next(iter(pv.processar_pavimento(proj, ed, ter.id, servico=False, portico=portico).vigas.values()))
    pela_grelha = next(iter(pv.processar_pavimento(proj, ed, ter.id, servico=False).vigas.values()))
    d = next(x for x in pelo_portico.esforco.do_tipo(ELU) if x.nome == "ELU1")
    ell = d.x[-1] - d.x[0]
    assert d.m[0] == pytest.approx(d.m[-1], rel=1e-9)                       # simetria
    p_total = 1.4 * 30.0 * 5.0
    assert d.v[0] == pytest.approx(p_total / 2, rel=1e-9)
    assert max(d.m) - d.m[0] == pytest.approx(p_total * ell / 8.0, rel=1e-9)
    g = next(x for x in pela_grelha.esforco.do_tipo(ELU) if x.nome == "ELU1")
    assert d.m[0] < g.m[0] < 0.0


def test_troca_depois_da_grelha_da_o_mesmo_que_direto(portal):
    """Caminho do global com processos: a grelha sem o pórtico e a troca depois (`trocar_pelo_portico`)."""
    proj, ed, portico = portal
    ter = _ter(ed)
    direto = next(iter(pv.processar_pavimento(proj, ed, ter.id, servico=False, portico=portico).vigas.values()))
    proc = pv.processar_pavimento(proj, ed, ter.id, servico=False)
    pv.trocar_pelo_portico(proc, proj, ed, portico)
    _mesmos(next(iter(proc.vigas.values())).esforco, direto.esforco)


def test_global_serial_usa_o_portico():
    proj, ed = caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=1)
    assert r.ok, (r.erros, r.erros_vigas)
    for proc in r.vigas.values():
        for vp in proc.vigas.values():
            assert "portico" in vp.esforco.identificacao, vp.nome


def test_com_acoes_horizontais_o_portico_da_so_o_elu():
    """Achado da frente do pilar que nasce em viga (29/11/2026, edifício de fronteira): com vento ou desaprumo, as
    combinações de serviço do pórtico somariam casos de ELU_vertical (MULAXI) e ELU_horizontal, que só se superpõem no
    ELU (Modelo IV, `combinacoes._conferir_superposicao`); todas as vigas caíam com CAR2. O pórtico só entra no ELU das
    vigas (a flecha e o serviço ficam na grelha): oráculo = o esforço do pórtico tem só diagramas de ELU, iguais aos
    da leitura com as combinações de ELU, e a viga fecha."""
    proj, ed = caso([("analise_acoes_horizontais", 1.0), ("vigas_esforcos", pv.ESFORCOS_ENVOLTORIA)])
    portico = pm.portico_resolvido(proj, ed, "teste")
    snap, res, combs, _av = portico
    assert any(c.id.startswith("Desaprumo") for c in snap.casos)
    vp = next(iter(pv.processar_pavimento(proj, ed, _ter(ed).id, servico=False, portico=portico).vigas.values()))
    assert vp.ok, vp.erro
    so_elu = [c for c in combs if c.finalidade == cb.ELU]
    esperado = lt.esforco_do_solver(snap, res, so_elu, vp.viga_id, tipo=lt.PORTICO, ocorrencia=1,
                                    eixo=vp.entrada.eixo)
    s3, r3 = portico.vtn                                                                           # D-1054
    vtn = lt.esforco_do_solver(s3, r3, so_elu, vp.viga_id, tipo=lt.PORTICO, ocorrencia=1, eixo=vp.entrada.eixo)
    esperado = replace(esperado, diagramas=esperado.diagramas + tuple(replace(d, nome=f"{d.nome} (VTN)")
                                                                      for d in vtn.diagramas))
    do_portico = [d for d in vp.esforco.diagramas if d.nome.endswith("(pórtico)")]
    assert [d.nome for d in do_portico] == [f"{d.nome} (pórtico)" for d in esperado.diagramas]
    assert all(d.tipo in (ELU, "caso") for d in esperado.diagramas)



def test_fissuracao_com_o_portico_usa_o_servico_da_grelha(portal_so_portico):
    """VT.2 (D-1681): com o ELU pelo pórtico (padrão), a abertura de fissuras usa os diagramas ELS-FREQ da grelha do
    pavimento, como a flecha (D-287); antes ficava sem verificação («Sem combinação frequente»). Oráculo: a leitura da
    grelha, diagrama a diagrama, e o mesmo resultado da verificação feita à mão com esses diagramas."""
    from estructo.vigas import fissuracao as fs
    from estructo.vigas.esforcos import ELS_FREQ
    proj, ed, portico = portal_so_portico
    proc = pv.processar_pavimento(proj, ed, _ter(ed).id, servico=False, portico=portico)
    vp = next(iter(proc.vigas.values()))
    assert vp.ok, vp.erro
    assert not vp.esforco.do_tipo(ELS_FREQ)                         # o pórtico só traz o ELU
    servico = pv.esforco_de_servico(proc, vp.viga_id, vp, 1, proj, ed)
    grelha = lt.esforco_do_solver(proc.snapshot, proc.resultados, proc.combinacoes, vp.viga_id, ocorrencia=1,
                                  eixo=vp.entrada.eixo)
    freq = grelha.do_tipo(ELS_FREQ)
    assert freq and [d.nome for d in servico.do_tipo(ELS_FREQ)] == [d.nome for d in freq]
    assert servico.do_tipo(ELU) == vp.esforco.do_tipo(ELU)
    assert vp.fissuracao.secoes and not any("Sem combinação frequente" in a for a in vp.fissuracao.avisos)
    mao = fs.verificar_fissuracao(vp.dimensionamento, vp.armacao, replace(vp.esforco, diagramas=tuple(freq)))
    assert [(s.rotulo, s.face, s.m_freq, s.wk) for s in vp.fissuracao.secoes] == \
           [(s.rotulo, s.face, s.m_freq, s.wk) for s in mao.secoes]
