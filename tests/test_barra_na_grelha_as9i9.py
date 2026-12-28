"""AS.9i9 (D-4360): a barra metálica solta apoiada em viga de concreto na flecha e na fissuração da viga.

Oráculos independentes do código novo:
- estática à mão: barra biarticulada de 4 m entre duas vigas de 6 m biarticuladas; cada viga recebe R = q · 4 / 2 no meio do vão, e M = R · 6 / 4;
- o mesmo prédio sem a barra, com R lançada à mão como carga pontual na viga: a flecha e a abertura de fissuras têm de ser as mesmas;
- corpo livre de um braço engastado na viga: a força P na ponta dele, a 1 m, dá um salto P no cortante e P · 1 no momento.
"""
import numpy as np
import pytest

from estructo.analitico import barras_na_grelha as bg
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo.nos_metalicos import CargaNoNo, NoMetalico
from estructo.modelo.perfis_metalicos import perfil
from estructo.vigas import processamento as pv
from estructo.vigas.esforcos import ELS_FREQ

W, G, Q = "W 310 × 38,7", 20.0, 10.0                          # kN/m permanente e variável na barra
ROT = {"articulada_inicio": True, "articulada_fim": True}


def _obra(repeticoes=1):
    """Quatro pilares de 20 × 20 e duas vigas de 20 × 50 com 6 m, em y = 0 e y = 4, articuladas nas pontas."""
    e = Edificio("Barra na viga", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso", 3.0, 3.0, "Tipo")])
    p = Projeto(edificios=[e])
    fund, piso = e.pavimentos
    piso.repeticoes = repeticoes
    for k, (x, y) in enumerate(((0.0, 0.0), (6.0, 0.0), (0.0, 4.0), (6.0, 4.0))):
        q = el.Pilar(f"P{k + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
        q.lances = [el.LancePilar(piso.id, b=0.2, h=0.2)]
        e.pilares.append(q)
    for k, y in enumerate((0.0, 4.0)):
        piso.vigas.append(el.Viga(f"V{k + 1}", b=0.20, h=0.50, pontos=[(0.0, y), (6.0, y)], articulacoes=[
            {"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 6.0, "lado": "fim", "flexao": 0.0}]))
    return p, e


def _com_barra(ocorrencias=(1,), repeticoes=1, g=G, x=3.0, obra=None):
    p, e = obra or _obra(repeticoes)
    for i in e.instancias_de(e.pavimentos[1].id):
        if i.indice in ocorrencias:
            e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(x, 0.0, i.cota), fim=(x, 4.0, i.cota), perfil=W, carga_permanente=g,
                                                       carga_variavel=Q, **ROT))
    return p, e


def _proc(p, e, portico=None, servico=False):
    return pv.processar_pavimento(p, e, e.pavimentos[1].id, portico=portico or pdm.portico_resolvido(p, e), servico=servico)


def _v1(proc):
    v = next(v for v in proc.vigas.values() if v.nome == "V1")
    assert v.erro is None, v.erro
    return v


def _freq(p, e, proc):
    v = _v1(proc)
    return max(pv.esforco_de_servico(proc, v.viga_id, v, 1, p, e).do_tipo(ELS_FREQ), key=lambda d: max(d.m))


def _cargas(proc, viga="V1"):
    ident = next(i for i, v in proc.vigas.items() if v.nome == viga)
    return {c.caso: c for c in proc.snapshot.cargas_concentradas if c.origem[0].motivo == bg.MOTIVO and c.origem[0].elemento_id == ident}


def _psi1(p, e):
    return cm.coeficientes_do_projeto(p, e)[1][1]


@pytest.fixture(scope="module")
def com():
    p, e = _com_barra()
    return p, e, _proc(p, e, servico=True)


@pytest.fixture(scope="module")
def sem():
    p, e = _obra()
    return p, e, _proc(p, e, servico=True)


def test_reacao_da_barra_a_mao(com):
    _p, _e, proc = com
    for viga in ("V1", "V2"):
        c = _cargas(proc, viga)
        assert -c["Permanente"].forca[2] == pytest.approx(G * 4 / 2, abs=1e-3) and -c["Variável"].forca[2] == pytest.approx(Q * 4 / 2, abs=1e-3)
        assert -c["PP"].forca[2] == pytest.approx(perfil(W).massa * 9.80665e-3 * 4 / 2, rel=0.01)
        assert np.abs([x.momento for x in c.values()]).max() < 1e-3


def test_momento_frequente_a_mao(com, sem):
    p, e, proc = com
    r = 2 * (G + _psi1(p, e) * Q + perfil(W).massa * 9.80665e-3)
    assert max(_freq(p, e, proc).m) - max(_freq(*sem).m) == pytest.approx(r * 6 / 4, rel=0.005)


def test_flecha_e_fissuracao_iguais_as_da_carga_lancada_na_viga(com, sem):
    p, e = _obra()
    c = _cargas(com[2])
    for y in (0.0, 4.0):
        e.pavimentos[1].cargas_pontuais.append(el.CargaPontual(pontos=[(3.0, y)], permanente=[0.0, 0.0, -c["PP"].forca[2] + 2 * G, 0.0, 0.0],
                                                               variavel=[0.0, 0.0, 2 * Q, 0.0, 0.0]))
    a, b, antes = (_v1(x) for x in (com[2], _proc(p, e, servico=True), sem[2]))
    assert [f.at for f in a.flechas] == pytest.approx([f.at for f in b.flechas], rel=1e-3) and a.flechas[0].at > 2 * antes.flechas[0].at
    wk = [max(s.wk for s in v.fissuracao.secoes) for v in (a, b)]
    assert wk[0] == pytest.approx(wk[1], rel=1e-3) and wk[0] > 0


def test_braco_engastado_leva_a_forca_e_o_momento():
    """Poste de 1 m em cima da V1, em x = 3, com um braço de 1 m para +x e 10 kN para baixo na ponta (nó de aço)."""
    p, e = _obra()
    for a, b in (((3.0, 0.0, 3.0), (3.0, 0.0, 4.0)), ((3.0, 0.0, 4.0), (4.0, 0.0, 4.0))):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=W))
    e.nos_metalicos.append(NoMetalico(ponto=(4.0, 0.0, 4.0), cargas=[CargaNoNo(fz=10.0)]))
    proc = _proc(p, e)
    c = _cargas(proc)["Permanente"]
    assert c.forca[2] == pytest.approx(-10.0, abs=1e-3) and c.momento[1] == pytest.approx(10.0, abs=1e-3) and abs(c.momento[0]) < 1e-3
    # biapoiada com P no meio e o momento de P · 1 m: a reação da direita é P/2 + P · 1/6
    r = proc.resultados["Permanente"]
    do_p2 = {v.id: v.no for v in proc.snapshot.vinculos if proc.snapshot.no(v.no).x > 5 and proc.snapshot.no(v.no).y < 1}
    assert sum(r.reacoes.get(i, r.reacoes.get(n))[2] for i, n in do_p2.items()) == pytest.approx(5 + 10 / 6, rel=0.02)


def test_carga_no_no_de_aco_em_cima_da_viga():
    p, e = _obra()
    e.nos_metalicos.append(NoMetalico(ponto=(3.0, 0.0, 3.0), cargas=[CargaNoNo(fz=10.0)]))
    c = _cargas(_proc(p, e))
    assert c["Permanente"].forca[2] == pytest.approx(-10.0, abs=1e-3)


def test_barra_no_pilar_nao_carrega_a_viga():
    p, e = _com_barra(x=0.0)
    proc = _proc(p, e)
    assert not _cargas(proc) and not _cargas(proc, "V2")


@pytest.mark.parametrize("onde, carga", [((2,), G), ((1, 2), G)])
def test_piso_repetido(onde, carga):
    """A grelha é a da primeira ocorrência: a barra que só está na segunda conta, e a que está nas duas conta uma vez."""
    c = _cargas(_proc(*_com_barra(onde, repeticoes=2)))
    assert -c["Permanente"].forca[2] == pytest.approx(2 * carga, rel=0.01)


def test_piso_repetido_com_a_mais_pesada_em_cima():
    p, e = _com_barra((1,), repeticoes=2, g=5.0)
    _com_barra((2,), obra=(p, e))
    assert -_cargas(_proc(p, e))["Permanente"].forca[2] == pytest.approx(2 * G, rel=0.01)


def test_sem_o_portico_avisa_e_sem_barra_nada_muda():
    p, e = _com_barra()
    piso = e.pavimentos[1]
    assert bg.vigas_com_aco(e, piso.id) == {v.id for v in piso.vigas} and pv.muda_com_o_portico(e, piso.id)
    avisos = [d for d in pv.resolver_grelha(p, e, piso.id).snapshot.diagnosticos if d.codigo == "K4-BARRA-SEM-PORTICO"]
    assert {d.elemento_id for d in avisos} == {v.id for v in piso.vigas}
    p, e = _obra()
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(3.0, 2.0, 0.0), fim=(3.0, 2.0, 2.0), perfil=W))               # longe das vigas
    assert not bg.vigas_com_aco(e, e.pavimentos[1].id)
    assert not [d for d in pv.resolver_grelha(p, e, e.pavimentos[1].id).snapshot.diagnosticos if d.codigo.startswith("K4-BARRA")]


@pytest.mark.parametrize("esforcos", [pv.ESFORCOS_PORTICO, pv.ESFORCOS_GRELHA])
def test_global_em_processos_igual_ao_serial(esforcos):
    """O caminho do processamento global: com processos, a planta espera o pórtico (duas plantas, para a grelha ir aos processos)."""
    from estructo import execucao_global as eg
    flechas = []
    for n in (1, 3):
        p, e = _com_barra()
        p.criterios = [Criterio("vigas_esforcos", esforcos, "edifício", e.id)]
        e.pavimentos.append(Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
        cob = e.pavimentos[-1]
        for q in e.pilares:
            q.morre_pavimento_id = cob.id
            q.lances.append(el.LancePilar(cob.id, b=0.2, h=0.2))
        cob.vigas.append(el.Viga("V1", b=0.2, h=0.4, pontos=[(0.0, 0.0), (6.0, 0.0)]))
        r = eg.executar(p, e, eg.DIMENSIONAR["vigas"], processos=n)
        assert not r.erros_vigas
        proc = r.vigas[e.pavimentos[1].id]
        assert -_cargas(proc)["Permanente"].forca[2] == pytest.approx(2 * G, rel=0.01)
        flechas.append([f.at for f in _v1(proc).flechas])
    assert flechas[0] and flechas[1] == pytest.approx(flechas[0], rel=1e-6)


def test_global_com_vigas_de_aco_sob_laje_de_concreto():
    """O piso só com vigas de aço: a laje sai da mesma grelha, que recebe a barra também com processos. Reação da barra à mão: G · 4 / 2 por viga."""
    from estructo import execucao_global as eg
    deslocamentos = []
    for n in (1, 3):
        p, e = _com_barra()
        piso = e.pavimentos[1]
        for v in piso.vigas:
            v.perfil = W
        piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)], espessura=0.12))
        e.pavimentos.append(Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
        for q in e.pilares:
            q.morre_pavimento_id = e.pavimentos[-1].id
            q.lances.append(el.LancePilar(e.pavimentos[-1].id, b=0.2, h=0.2))
        e.pavimentos[-1].vigas.append(el.Viga("V1", b=0.2, h=0.4, pontos=[(0.0, 0.0), (6.0, 0.0)]))
        proc = eg.executar(p, e, eg.DIMENSIONAR["vigas"], processos=n).vigas[piso.id]
        assert [-c.forca[2] for c in proc.snapshot.cargas_concentradas if c.origem[0].motivo == bg.MOTIVO and c.caso == "Permanente"] == \
            pytest.approx([2 * G, 2 * G], rel=0.01)
        r = proc.resultados["Permanente"]
        deslocamentos.append(min(d[2] for d in r.deslocamentos.values()))
    assert deslocamentos[0] < 0 and deslocamentos[1] == pytest.approx(deslocamentos[0], rel=1e-6)
