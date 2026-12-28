"""AS.9i7: a carga concentrada do steel deck na flecha e na fissuração das vigas de concreto e na planta de cargas (D-4226, D-4227). Contas à mão: viga
biapoiada e equilíbrio; e a conta direta, com uma combinação para cada posição."""
import copy
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.analitico import flechas_grelha as fg
from estructo.analitico.solver.casos import ResolvedorDeCasos
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import CasoCarga
from estructo.unidades import KN_POR_TF
from estructo.vigas import leitura as lt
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


# --- a força que chega à viga por fora da grelha da planta ----------------------------------------------------------
def _ganho_na_frequente(preparar, nome="V3", k=-1, ocorrencia=1):
    """(kN·m que a força soma ao maior momento da frequente, a viga com ela, a obra)."""
    m = []
    for carga in (0.0, P):
        p, e = _obra(carga, soltas=True)
        preparar(e)
        proc = pv.processar_pavimento(p, e, e.pavimentos[k].id, ocorrencia, portico=pdm.portico_resolvido(p, e))
        v = next(v for v in proc.vigas.values() if v.nome == nome)
        assert v.erro is None and ccp.quem_nao_recebe(p, e) == []
        m.append(max(max(d.m) for d in pv.esforco_de_servico(proc, v.viga_id, v, ocorrencia, p, e).do_tipo(ELS_FREQ)))
    return m[1] - m[0], v, (p, e, proc)


def test_barra_solta_sobre_outra_barra():
    """Barras soltas em y = 1, 2,5 e 4 sobre outras duas, em x = 3 e 9, que se apoiam em V3 e V4. Com a força na de y = 1, a 0,55 m da ponta dela, V3
    recebe 0,8 · P: a parte 5,45/6 em x = 3 e o resto em x = 9. No meio do vão, onde está o maior momento, as duas somam ψ1 · 0,8 · P · 3/2."""
    def preparar(e):
        pav, z = e.pavimentos[-1], e.pavimentos[-1].cota
        del pav.vigas[4:]
        for x in (3.0, 9.0):
            e.barras_metalicas.append(bm.BarraMetalica(nome=f"P{x:.0f}", inicio=(x, 0.0, z), fim=(x, 5.0, z), perfil="W 310 × 28,3", articulada_inicio=True, articulada_fim=True))
        for y in (1.0, 2.5, 4.0):
            e.barras_metalicas.append(bm.BarraMetalica(nome=f"S{y}", inicio=(3.0, y, z), fim=(9.0, y, z), perfil="W 310 × 28,3", articulada_inicio=True, articulada_fim=True))
        area = next(c for c in e.conjuntos_metalicos if c.parametros.get("carga_concentrada") is not None)
        area.pontos = [(3.5 if q[0] < 6 else 8.5, 1.0 if q[1] < 2 else 4.0, q[2]) for q in area.pontos]
    ganho, v, (p, e, _proc) = _ganho_na_frequente(preparar)
    psi1 = cm.coeficientes_do_projeto(p, e)[1][1]
    _nome, ((x0, p0), (x1, p1)) = v.carga_de_fora[0]
    assert (x0, p0, x1, p1) == pytest.approx((3.0, 0.8 * P * 5.45 / 6, 9.0, 0.8 * P * 0.55 / 6), rel=0.01)
    assert ganho == pytest.approx(psi1 * 0.8 * P * 3 / 2, rel=0.05)
    assert v.flechas and v.carga_de_fora


def test_piso_repetido_com_a_laje_so_na_segunda_ocorrencia():
    """O serviço sai da primeira ocorrência, e a força, da segunda: soma o mesmo ψ1 · P · L/4 da laje na própria ocorrência."""
    def preparar(e):
        pav = e.pavimentos[-1]
        pav.repeticoes = 2
        cotas = [i.cota for i in e.instancias_de(pav.id)]
        for c in e.conjuntos_metalicos:
            c.pontos = [(q[0], q[1], q[2] + cotas[1] - cotas[0]) for q in c.pontos]
    ganho, _v, (p, e, _proc) = _ganho_na_frequente(preparar)
    assert ganho == pytest.approx(cm.coeficientes_do_projeto(p, e)[1][1] * P * L / 4, rel=0.03)


def _na_transicao(e):
    """A VT articulada no piso de baixo, com o P9 no meio dela, e a laje no piso de cima."""
    cob = e.pavimentos[-1]
    piso = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    e.pavimentos.insert(1, piso)
    cob.pe_direito = 3.0
    for q in e.pilares:
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.perfil, lance.b, lance.h = "", 0.4, 0.4
    piso.vigas.append(el.Viga("VT", b=0.3, h=1.0, pontos=[(0.0, 0.0), (L, 0.0)],
                              articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": L, "lado": "fim", "flexao": 0.0}]))
    q = el.Pilar("P9", x=6.0, y=0.0, nasce_pavimento_id=piso.id, morre_pavimento_id=cob.id, nasce_em="Viga")
    el.sincronizar_lances(e, q)
    for lance in q.lances:
        lance.b = lance.h = 0.3
    e.pilares.append(q)


def _direto(e, snap):
    """(o pórtico `snap` com um caso por posição, os resultados, uma combinação por caso), resolvidos aqui."""
    local, _nomes, _a = ccp.no_portico(e, snap)
    resolver = ResolvedorDeCasos(minimo=0)
    com = replace(snap, casos=(*snap.casos, *local.casos), cargas_concentradas=(*snap.cargas_concentradas, *local.cargas_concentradas))
    return com, {c.id: replace(resolver(local, c.id), hash_snapshot=snap.hash) for c in local.casos}, \
        [cm.CombinacaoAnalise(c.id, cb.ELU, ((c.id, 1.0),)) for c in local.casos]


def test_pilar_que_nasce_na_viga():
    """Soma ψ1 · N · L/4, com N a normal do P9 pela força no pórtico com a transição enrijecida, de onde a grelha tira as outras cargas dele."""
    ganho, v, (p, e, proc) = _ganho_na_frequente(_na_transicao, "VT", 1)
    portico = pdm.portico_resolvido(p, e)
    normal, elastica = (max(x.N for x in cm.esforcos_de_pilares(*_direto(e, s)) if x.pilar == e.pilares[-1].id) for s in (portico.enrijecido[0], portico[0]))
    assert normal > 1.2 * elastica > 0.3 * P and ganho == pytest.approx(cm.coeficientes_do_projeto(p, e)[1][1] * normal * L / 4, rel=0.03)
    qps = [c.nome for c in ccp.na_flecha(p, e, proc, pv._dados_das_vigas(proc), 1).combinacoes if c.finalidade == cb.QUASE_PERMANENTE]        # noqa: SLF001
    assert len(qps) == 2 and "concentrada" in qps[1] and v.flechas


def test_transicao_no_dimensionamento():
    """Cada combinação da VT, dos pilares e das fundações com a força resolvida no pórtico dela: a envoltória é a de todas as posições, somadas à mão."""
    p, e = _obra(P)
    _na_transicao(e)
    portico = pdm.portico_resolvido(p, e)
    vt, pav = e.pavimentos[1].vigas[-1], e.pavimentos[1]
    snaps = {" (transição enrijecida)": portico.enrijecido[0], " (VTN)": portico.vtn[0]}
    direto = {fim: _direto(e, s) for fim, s in snaps.items()}
    f = 1.4                                                                                    # a sobrecarga é a única variável
    diagramas = pv.esforco_do_portico(e, pav.id, vt.id, portico).diagramas
    por_viga = {fim: lt.esforco_do_solver(*d, vt.id, tipo=lt.PORTICO, ocorrencia=1).diagramas for fim, d in direto.items()}
    antes = [d for d in diagramas if " com carga" not in d.nome]
    assert {ccp._qual(d.nome, snaps) for d in antes} >= {" (transição enrijecida)", " (VTN)"}                                          # noqa: SLF001
    for fim in {ccp._qual(d.nome, snaps) for d in antes}:                                                                              # noqa: SLF001
        meus = [d for d in diagramas if ccp._qual(ccp.sem_a_posicao(d.nome), snaps) == fim]                                            # noqa: SLF001
        maior = max(max(d.m) for d in meus if " com carga" not in d.nome)
        assert max(max(d.m) for d in meus) == pytest.approx(maior + f * max(max(d.m) for d in por_viga[fim]), rel=1e-3)
    esforcos, base = pdm.esforcos_do_dimensionamento(p, e, portico)[0], e.pilares[0].id
    da_base = {fim: max(x.N for x in cm.esforcos_de_pilares(*d) if x.pilar == base) for fim, d in direto.items()}
    _combs, acoes, _tipos, _avisos = pdm.acoes_nas_fundacoes(p, e, portico, ((cb.ELU,),))
    for fim in (" (transição enrijecida)", " (VTN)"):
        ns = {com: max(x.N for x in esforcos if x.pilar == base and (" com carga" in x.combinacao) == com and
                       ccp._qual(ccp.sem_a_posicao(x.combinacao), snaps) == fim) for com in (False, True)}                              # noqa: SLF001
        assert ns[True] - ns[False] == pytest.approx(f * da_base[fim], rel=1e-3)
        n = {com: max(a[base].N for c, a in acoes.items() if base in a and (" com carga" in c) == com and
                      ccp._qual(ccp.sem_a_posicao(c), snaps) == fim) for com in (False, True)}                                          # noqa: SLF001
        assert n[True] - n[False] == pytest.approx(f * da_base[fim], rel=1e-3)


def test_diagramas_em_bloco_iguais_a_um_a_um():
    p, e = _obra(P)
    _na_transicao(e)
    nas = ccp.nas_vigas(e, pdm.portico_resolvido(p, e))
    for pav in e.pavimentos[1:]:
        for v in pav.vigas[:4]:
            casos = [c.id for c in nas.casos]
            um = lt.esforco_do_solver(nas.snap, nas.resultados, nas.unitarias, v.id, tipo=lt.PORTICO, ocorrencia=1, eixo=v.pontos).diagramas
            x, *mvt, saltos = lt.das_posicoes(nas.snap, nas.resultados, casos, nas.barras, v.id, ocorrencia=1, eixo=v.pontos)
            assert x == um[0].x and saltos == um[0].cargas
            for serie, valores in zip("mvt", mvt):
                assert np.abs(valores - np.array([getattr(d, serie) for d in um])).max() < 1e-9


def test_planta_com_caso_do_usuario_que_acaba_em_v():
    """O nome do caso do usuário não troca o pórtico em que a força se resolve: as envoltórias são as mesmas."""
    envoltorias = []
    for nome in ("EQUIPA", "EQUIP_V"):
        p, e = _obra(P)
        _na_transicao(e)
        caso = CasoCarga(nome=nome, natureza="Variável")
        e.casos_carga = [caso]
        e.pavimentos[1].vigas[-1].cargas.append(el.CargaAplicada("Variável", 1.0, "equipamento", caso=caso.id))
        portico = pdm.portico_resolvido(p, e)
        casos = pc.casos_da_planta(portico[0], portico[2], 1.4, 0.3, com_vtn=True)
        reacoes = pc.reacoes_por_caso(portico[0], portico[1], casos, portico.vtn, portico.enrijecido, edificio=e)
        k = [reacoes[c.curto][q.id][pc.COMPONENTES.index(c.componente)] for c in casos if c.tipo == "envoltória" and c.curto in reacoes for q in e.pilares[:4]]
        envoltorias.append(k)
    assert len(envoltorias[0]) > 40 and envoltorias[0] == pytest.approx(envoltorias[1], rel=1e-9, abs=1e-9)


def test_caso_do_usuario_com_o_nome_parecido():
    """Um caso «Carga concentrada da ponte» do usuário não tira a força da flecha."""
    flechas = []
    for nome in ("Ponte", "Carga concentrada da ponte"):
        p, e = _obra(P)
        caso = CasoCarga(nome=nome, natureza="Variável")
        e.casos_carga = [caso]
        e.pavimentos[-1].vigas[2].cargas.append(el.CargaAplicada("Variável", 1.0, "ponte", caso=caso.id))
        flechas.append([f.at for f in _processada(p, e)[1].flechas])
    assert flechas[0] == pytest.approx(flechas[1], rel=1e-9)


def test_o_aviso_so_com_as_vigas_pela_grelha():
    p, e = _obra(P)
    assert ccp.quem_nao_recebe(p, e) == []
    p.criterios = [Criterio("vigas_esforcos", pv.ESFORCOS_GRELHA)]
    assert "não entra nas vigas de concreto (V1" in ccp.quem_nao_recebe(p, e)[0][1]
