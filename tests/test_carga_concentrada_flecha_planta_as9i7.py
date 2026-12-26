"""AS.9i7: a carga concentrada do steel deck na flecha e na fissuração das vigas de concreto e na planta de cargas (D-4226, D-4227). Contas à mão: viga
biapoiada e equilíbrio; e a conta direta, com uma combinação para cada posição."""
import copy
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.analitico import flechas_grelha as fg
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.unidades import KN_POR_TF
from estructo.vigas import processamento as pv
from estructo.vigas.esforcos import ELS_FREQ
from tests.test_carga_concentrada_concreto_as9i4 import P, _obra

L = 12.0


def _processada(p, e, **k):
    proc = pv.processar_pavimento(p, e, e.pavimentos[-1].id, portico=pdm.portico_resolvido(p, e), **k)
    return proc, next(v for v in proc.vigas.values() if v.nome == "V3")


@pytest.fixture(scope="module")
def obra():
    p, e = _obra(P)
    return p, e, *_processada(p, e)


def test_fissuracao_com_o_momento_da_frequente_a_mao():
    """V3 articulada nos pilares: a força soma ψ1 · P · L/4 ao momento da frequente no meio do vão."""
    p, e = _obra(P, soltas=True)
    proc, v = _processada(p, e, servico=False)
    psi = cm.coeficientes_do_projeto(p, e)[1]
    freq = pv.esforco_de_servico(proc, v.viga_id, v, 1, p, e).do_tipo(ELS_FREQ)
    sem = max(max(d.m) for d in freq if "concentrada" not in d.nome)
    com = max((d for d in freq if "concentrada" in d.nome), key=lambda d: max(d.m))
    assert max(com.m) - sem == pytest.approx(psi[1] * P * L / 4, rel=0.03) and "em V3 a 6,00 m" in com.nome
    assert any("concentrada" in s.combinacao for s in v.fissuracao.secoes)


def test_deformada_da_forca_a_mao():
    """Na grelha linear, V3 articulada: P · L³/(48 · E · I) no meio, com a força ali."""
    from types import SimpleNamespace

    from estructo.vigas import els
    from estructo.vigas import servico as sv
    p, e = _obra(P, soltas=True)
    proc, v = _processada(p, e, servico=False)
    nas = ccp.na_grelha_das_vigas(e, proc)
    caso = next(c for c, nome in nas.nomes.items() if nome.endswith("em V3 a 6,00 m"))
    qp = next(c for c in proc.combinacoes if c.finalidade == cb.QUASE_PERMANENTE)
    d = sv.deformada_da_viga(SimpleNamespace(snapshot=nas.snap, resultado=nas.resultados[caso], combinacao=qp, avisos=()), v.viga_id)
    b = next(b for b in nas.snap.barras if b.origem[0].elemento_id == v.viga_id)
    modulo = next(els.modulo(m.fck, "granito").ecs * m.fator_e * 1000.0 for m in nas.snap.materiais if m.id == b.material_id)
    assert d.valor(6.0) - (d.w[0] + d.w[-1]) / 2 == pytest.approx(P * L ** 3 / (48 * modulo * 0.25 * 0.8 ** 3 / 12), rel=0.03)


def test_flecha_e_a_pior_de_todas_as_posicoes(obra):
    """A grelha não linear com uma quase permanente para cada posição, sem escolher."""
    p, e, proc, _v = obra
    nas = ccp.na_grelha_das_vigas(e, proc)
    psi = cm.coeficientes_do_projeto(p, e)[1]
    qp = next(c for c in proc.combinacoes if c.finalidade == cb.QUASE_PERMANENTE)
    todas = [qp, *(replace(qp, nome=f"QP {k.id}", parcelas=(*qp.parcelas, (k.id, psi[2]))) for k in nas.casos)]
    direta = pv.flechas_do_pavimento(nas.snap, todas, p, e, pv._dados_das_vigas(proc), 1)                   # noqa: SLF001
    for v in proc.vigas.values():
        assert [f.at for f in v.flechas] == pytest.approx([f.at for f in direta[v.viga_id]], rel=1e-3)
    so_ela = pv.flechas_do_pavimento(nas.snap, [qp], p, e, pv._dados_das_vigas(proc), 1)                    # noqa: SLF001
    assert all(v.flechas[0].at > 1.01 * so_ela[v.viga_id][0].at for v in proc.vigas.values())


def test_flecha_igual_nos_outros_caminhos(obra):
    """Uma grelha por viga, os processos do global e a janela «Flechas»; sem a força, a grelha é a mesma."""
    from concurrent.futures import ProcessPoolExecutor
    p, e, proc, v = obra
    outro = copy.copy(proc)
    outro.vigas = {k: copy.copy(x) for k, x in proc.vigas.items()}
    with ProcessPoolExecutor(2, initializer=pv.iniciar_processo, initargs=(p,)) as ex:
        pv.flechas_em_paralelo({"a": outro}, e, ex, projeto=p)
    assert outro.vigas[v.viga_id].flechas == v.flechas
    assert pv._flechas(proc, p, e, v, 1)[0].at > 0                                                         # noqa: SLF001
    janela = fg.calcular(p, e, e.pavimentos[-1].id, proc=proc)
    assert max(f.flecha.at for f in janela.vigas if f.viga_id == v.viga_id) == pytest.approx(v.flechas[0].at, rel=1e-6)
    p0, e0 = _obra(0.0)
    sem, _v = _processada(p0, e0, servico=False)
    assert ccp.na_flecha(p0, e0, sem, [], 1) is sem


# --- planta de cargas -----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def planta():
    p, e = _obra(P)
    return p, e, pdm.portico_resolvido(p, e)


def test_planta_com_a_forca_em_cima_do_pilar(planta):
    """À mão, com a força em cima do pilar: FZ sobe P em tf, na característica, e 1,4 · P no modelo da NBR 6122."""
    p, e, portico = planta
    p0, e0 = _obra(0.0)
    portico0 = pdm.portico_resolvido(p0, e0)
    for modelo, serie, fator in (("geral", "ELU2-FZ MAX", 1.0), ("nbr6122", "6122/ELU/A/FZ MAX", 1.4)):
        op = pc.OpcoesPlantaCargas(modelo=modelo)
        com, sem = pc.processar(p, e, portico, op)[2], pc.processar(p0, e0, portico0, op)[2]
        assert len(com) == len(sem) == 4
        for a, b in zip(com, sem):
            assert a.valores[serie][2] - b.valores[serie][2] == pytest.approx(fator * P / KN_POR_TF, rel=0.03)
    assert "carga concentrada" in com[0].combinacoes[serie].titulo


def test_planta_com_o_pior_de_todas_as_posicoes(planta):
    """As envoltórias do ELU contra cada combinação com cada posição, somada direto."""
    p, e, portico = planta
    snap, resultados, combs, _av = portico
    coef, psi = cm.coeficientes_do_projeto(p, e)
    casos = pc.casos_da_planta(snap, combs, coef.gama_q, psi[2])
    tem = pc.reacoes_por_caso(snap, resultados, casos, edificio=e)
    nas = ccp.nas_vigas(e, portico)
    da_forca = cm.acoes_na_fundacao(nas.snap, nas.resultados, nas.unitarias)
    direta = pc.reacoes_por_caso(snap, resultados, casos)
    for k, nome in enumerate(pc.COMPONENTES[:5]):
        for q in e.pilares:
            todas = []
            for c in casos:
                if c.grupo == "ELU1" and c.tipo == "combinação":
                    base, f = direta[c.curto][q.id][k], dict(c.parcelas).get("Variável", 0.0)
                    todas += [base] + [base + f * pc._vetor(por[q.id])[k] for por in da_forca.values() if f]        # noqa: SLF001
            folga = 1e-6 + 2e-3 * np.ptp(todas)
            assert tem[f"ELU1-{nome} MAX"][q.id][k] == pytest.approx(max(todas), abs=folga)
            assert tem[f"ELU1-{nome} MIN"][q.id][k] == pytest.approx(min(todas), abs=folga)
    simples = [c.curto for c in casos if c.tipo != "envoltória"]
    assert all(tem[c] == direta[c] for c in simples)                                      # casos e combinações escolhidos ficam como eram


def test_o_aviso_so_na_viga_que_apoia_barra_solta():
    p, e = _obra(P)
    assert ccp.quem_nao_recebe(p, e) == []
    pav = e.pavimentos[-1]
    for v in list(pav.vigas[4:]):                                                           # as secundárias de aço viram barras soltas
        a, b = v.pontos[0], v.pontos[-1]
        pav.vigas.remove(v)
        e.barras_metalicas.append(bm.BarraMetalica(nome=f"B{v.nome}", inicio=(*a, pav.cota), fim=(*b, pav.cota), perfil="W 310 × 28,3"))
    (_i, texto), = ccp.quem_nao_recebe(p, e)
    assert "na flecha e na fissuração das vigas de concreto (V3, V4)" in texto and "planta" not in texto
    p.criterios = [Criterio("vigas_esforcos", pv.ESFORCOS_GRELHA)]
    assert "não entra nas vigas de concreto (V1" in ccp.quem_nao_recebe(p, e)[0][1]
