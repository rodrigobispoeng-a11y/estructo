"""AS.9i3: a carga concentrada do steel deck nas ações da fundação e nas terças contínuas (D-4129). Contas à mão: equilíbrio e viga contínua."""
import math

import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from tests.test_macros_metalicas_met20d import _por
from tests.test_viga_mista_as9g import _piso

P = 40.0
GRUPOS = (("ELU", "característica"), ("frequente",))


def _com_sapatas(carga, juntas=False):
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
    base = [(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)]
    p1, p2, *_ = e.pilares
    if juntas:
        meio = ((p1.x + p2.x) / 2, (p1.y + p2.y) / 2)
        largo = [(-7.0, -1.0), (7.0, -1.0), (7.0, 1.0), (-7.0, 1.0)]
        e.pavimentos[0].sapatas.append(el.Sapata("S1", tipo="Associada", origem=meio, contorno=largo, altura=0.8, altura_borda=0.8, pilares=[p1.id, p2.id]))
    else:
        for k, q in enumerate(e.pilares, 1):
            e.pavimentos[0].sapatas.append(el.Sapata(f"S{k}", origem=(q.x, q.y), contorno=base, altura=0.6, altura_borda=0.6, pilares=[q.id], tensao_admissivel=200.0))
    return p, e


def _acoes(p, e):
    return pdm.acoes_nas_fundacoes(p, e, pdm.portico_resolvido(p, e), GRUPOS)


@pytest.fixture(scope="module")
def isoladas():
    p, e = _com_sapatas(P)
    return p, e, _acoes(p, e)


def test_cada_posicao_em_equilibrio():
    """Uma força vertical P (mais o que o balanço da laje aumenta) no piso: as bases somam P e, em volta da origem, os momentos dela."""
    p, e = _com_sapatas(P)
    snap, *_ = pdm.portico_resolvido(p, e)
    local, _nomes, _av = ccp.no_portico(e, snap)
    onde = ccp.posicoes(e)
    casos = [c.id for c in local.casos]
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    resolver = ResolvedorDeCasos(minimo=0)
    por = cm.acoes_na_fundacao(local, {c: resolver(local, c) for c in casos}, [cm.CombinacaoAnalise(c, "ELU", ((c, 1.0),)) for c in casos])
    bases = {q.id: (q.x, q.y) for q in e.pilares}
    assert len(casos) == len(onde) > 20
    for caso, o in zip(casos, onde):
        a = por[caso]
        assert sum(v.N for v in a.values()) == pytest.approx(o.forca, rel=1e-6)
        # tombamento: em volta de x e de y, com a força para baixo no ponto e a reação nas bases
        assert sum(v.N * bases[i][1] - v.Mx for i, v in a.items()) == pytest.approx(o.forca * o.ponto[1], abs=0.02 * P)
        assert sum(v.N * bases[i][0] + v.My for i, v in a.items()) == pytest.approx(o.forca * o.ponto[0], abs=0.02 * P)


def test_o_pilar_recebe_a_forca_que_fica_em_cima_dele(isoladas):
    """A força a 5 cm da ponta da V1, de 5 m entre dois pilares, desce quase toda nele: γ·P no ELU, P na característica."""
    _p, e, a = isoladas
    nomes = {c.nome: c for c in a.combinacoes}
    pilar = e.pilares[0].id
    for finalidade in ("ELU", "característica"):
        sem = max(v[pilar].N for n, v in a.acoes.items() if " com " not in n and nomes[n].finalidade == finalidade)
        com = max(v[pilar].N for n, v in a.acoes.items() if " com " in n and nomes[n].finalidade == finalidade and pilar in v)
        gama = max(f for c in a.combinacoes if c.finalidade == finalidade for n, f in c.parcelas if a.tipos.get(n) == cb.VARIAVEL)
        assert 0.95 * gama * P < com - sem < 1.02 * gama * P


def test_so_as_combinacoes_com_sobrecarga_e_so_os_extremos(isoladas):
    _p, e, a = isoladas
    extras = [c for c in a.combinacoes if " com carga concentrada" in c.nome]
    assert extras and all("," not in c.nome.split(" com ")[1].split(" a ")[0] for c in extras)
    for c in extras:
        caso, f = c.parcelas[-1]
        assert caso.startswith("Carga concentrada") and a.tipos[caso] == cb.VARIAVEL
        assert f == max(g for n, g in c.parcelas[:-1] if a.tipos.get(n) == cb.VARIAVEL)


def test_escolha_das_posicoes_a_mao():
    """Cinco posições num pilar: a de N maior, a de Mx maior, a de N e Mx quase no máximo juntos e a de Mx para o outro lado; a do meio não."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    por = {k: {"P": Esforcos(N=n, Mx=m)} for k, (n, m) in {"a": (10.0, 0.0), "b": (0.0, 5.0), "c": (9.0, 4.5), "d": (2.0, -5.0), "e": (5.0, 1.0)}.items()}
    assert ccp._que_pedem(list(por), por, {"P"}) == ["a", "b", "c", "d"]                                    # noqa: SLF001


def test_sem_a_carga_nada_muda():
    p, e = _com_sapatas(0.0)
    assert not any("concentrada" in c.nome for c in _acoes(p, e).combinacoes)


def test_sapatas_dimensionadas_com_ela(isoladas):
    from estructo.fundacoes.sapatas import processamento as ps
    p, e, a = isoladas
    com = ps.processar(p, e, acoes=a)
    p0, e0 = _com_sapatas(0.0)
    sem = ps.processar(p0, e0)
    por_nome = {s.nome: s for s in sem.sapatas.values()}
    for s in com.sapatas.values():
        antes = por_nome[s.nome]
        assert len(s.combinacoes) > len(antes.combinacoes) and all(c.esforcos for c in s.combinacoes)
        assert max(x.N for c in s.combinacoes for x in c.esforcos.values()) > max(x.N for c in antes.combinacoes for x in c.esforcos.values()) + P


def test_os_pilares_da_mesma_sapata_vem_juntos():
    p, e = _com_sapatas(P, juntas=True)
    a = _acoes(p, e)
    dois = {q.id for q in e.pilares[:2]}
    assert dois in ccp.grupos_da_fundacao(e)
    assert all(len(dois & set(v)) in (0, 2) for n, v in a.acoes.items() if " com " in n)


def test_blocos_e_brocas():
    from estructo.fundacoes.blocos.processamento import combinacoes_do_bloco
    from estructo.fundacoes.estacas import broca_carga as bcg
    p, e = _com_sapatas(P)
    e.pavimentos[0].sapatas.clear()
    q = e.pilares[0]
    b = el.BlocoEstacas("B1", origem=(q.x, q.y), pilares=[q.id])
    e.pavimentos[0].blocos.append(b)
    portico = pdm.portico_resolvido(p, e)
    a = pdm.acoes_nas_fundacoes(p, e, portico, GRUPOS)
    minhas = combinacoes_do_bloco(b, a.combinacoes, a.acoes, a.tipos)
    assert any("concentrada" in c.nome for c in minhas)
    snap, resultados, combs, _av = portico
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    sem = bcg.reacoes_caracteristicas(e, snap, resultados, combs, {q.id})[q.id]
    com = bcg.reacoes_caracteristicas(e, snap, resultados, combs, {q.id}, lambda car, acoes: ccp.na_fundacao(e, snap, car, acoes, tipos_dos_casos(snap), 0.0, 0.0)[1])[q.id]
    assert com[0] - sem[0] == pytest.approx(P, rel=0.05) and "carga concentrada" in com[1]


@pytest.mark.parametrize("fundacao", ["sapata", "bloco"])
def test_com_a_reducao_da_sobrecarga_a_forca_vai_inteira(fundacao):
    """O redutor do piso troca a «Variável» pela reduzida (D-2079); a força em cima do pilar continua a somar γ·P no ELU e P na característica."""
    from estructo.modelo import Criterio
    normais = {}
    for carga in (0.0, P):
        p, e = _com_sapatas(carga)
        q = e.pilares[0]
        if fundacao == "bloco":
            e.pavimentos[0].sapatas.clear()
            e.pavimentos[0].blocos.append(el.BlocoEstacas("B1", origem=(q.x, q.y), pilares=[q.id]))
        e.pavimentos[-1].redutor_sobrecarga = 0.2
        p.criterios = [Criterio("cargas_reducao_sobrecarga", 1.0)]
        a = _acoes(p, e)
        assert any(n == "Variável reduzida" for c in a.combinacoes for n, _f in c.parcelas)
        for f in ("ELU", "característica"):
            normais[carga, f] = max(a.acoes[c.nome][q.id].N for c in a.combinacoes if c.finalidade == f and q.id in a.acoes[c.nome])
    for f, gama in (("ELU", 1.4), ("característica", 1.0)):
        assert normais[P, f] - normais[0.0, f] == pytest.approx(gama * P, rel=0.05)


def test_pavimento_repetido_nao_perde_posicao():
    """Dois pisos iguais, com a força em cada um: os nomes não se repetem, e cada base recebe o pior dos dois, conferido contra todas as posições."""
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from tests.test_macros_metalicas_met20d import H
    p, e = _com_sapatas(20.0)
    e.pavimentos[-1].repeticoes, e.pavimentos[-1].pe_direito = 2, 6.0
    z = H + 6.0
    _por(e, cj.AREA, [(0.0, 0.0, z), (12.0, 0.0, z), (12.0, 5.0, z), (0.0, 5.0, z)], normal=(0.0, 0.0, 1.0),
         **{"sentido": cj.HORIZONTAL_DA_VISTA, "espessura": "0,95 mm", "viga_mista": False, "carga_concentrada": P})
    snap, *_ = pdm.portico_resolvido(p, e)
    local, nomes, _av = ccp.no_portico(e, snap)
    assert len(set(nomes.values())) == len(nomes) and any("cota" in n for n in nomes.values())
    a = _acoes(p, e)
    assert len({c.nome for c in a.combinacoes}) == len(a.combinacoes)
    resolver, casos = ResolvedorDeCasos(minimo=0), [c.id for c in local.casos]
    por = cm.acoes_na_fundacao(local, {c: resolver(local, c) for c in casos}, [cm.CombinacaoAnalise(c, "ELU", ((c, 1.0),)) for c in casos])
    elu = [c for c in a.combinacoes if c.finalidade == "ELU"]
    base = [(a.acoes[c.nome], f) for c in elu if " com " not in c.nome and (f := ccp._da_sobrecarga(c, a.tipos))]                 # noqa: SLF001
    for q in e.pilares:
        for i in range(5):                                                                                 # N, Vx, Vy, Mx, My
            for s in (1.0, -1.0):
                deve = max(s * (b[q.id].valores()[i] + f * por[k][q.id].valores()[i]) for b, f in base for k in casos)
                assert max(s * a.acoes[c.nome][q.id].valores()[i] for c in elu if q.id in a.acoes[c.nome]) >= deve - 1e-6


def test_a_tela_de_tensoes_usa_a_mesma_carga(isoladas):
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.fundacoes.sapatas import tensoes_base as tb
    p, e, a = isoladas
    da_tela = {t.nome: t for t in tb.tensoes_das_sapatas(p, e)[0]}
    for s in ps.processar(p, e, acoes=a).sapatas.values():
        calculo = max((r.contato_solo or r.contato).qmax for r in s.resultado.solo if r.natureza == "característica")
        assert max(c.contato.qmax for c in da_tela[s.nome].combinacoes if c.natureza == "característica") == pytest.approx(calculo, rel=1e-6)


# --- terças contínuas -----------------------------------------------------------------------------------------------
def _tercas(carga, lado=0.9):
    """Duas terças de dois vãos de 5 m, a 1,5 m uma da outra, sob uma área de steel deck."""
    from estructo.modelo import barras_metalicas as bm
    from tests.test_nos_e_barras_met20g import _b
    from tests.test_terca_continua_edificio_met9g import ALTO, _sobre_postes
    p, e, _t = _sobre_postes((5.0, 5.0), lado, perfil="Ue 250 × 85 × 25 × 3,00")
    for x in (0.0, 5.0, 10.0):
        _b(e, (x, 1.5, 0.0), (x, 1.5, ALTO), perfil="TQ 50 × 2,00", funcao=bm.PILAR)
    outra = _b(e, (0.0, 1.5, ALTO), (10.0, 1.5, ALTO), perfil="Ue 250 × 85 × 25 × 3,00", funcao="Terça", articulada_inicio=True, articulada_fim=True,
               transpasses=((5.0, lado, lado),))
    outra.nome = "T2"
    _por(e, cj.AREA, [(0.0, 0.0, ALTO), (10.0, 0.0, ALTO), (10.0, 1.5, ALTO), (0.0, 1.5, ALTO)], normal=(0.0, 0.0, 1.0),
         **{"sentido": cj.HORIZONTAL_DA_VISTA, "espessura": "0,95 mm", "viga_mista": False, "carga_concentrada": carga})
    return p, e


def test_terca_continua_recebe_a_carga_a_mao():
    """Dois vãos L: a força P em a do primeiro vão dá, na viga de inércia uniforme, M = P·a·(L² − a²)/(4·L²) no apoio e, em a, P·a·(L − a)/L − M·a/L, com o
    maior em 0,43·L (0,2075·P·L). Com o transpasse de 90 cm dobrado o apoio puxa mais, e o momento do vão baixa menos de 5 %."""
    from estructo.aco import verificacao_edificio as ve
    p, e = _tercas(6.0)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "T1")
    assert k in v._moveis and not any("terças contínuas" in a for a in v.avisos)                           # noqa: SLF001
    x, casos = v._estacoes[k][1], v._moveis[k][1]                                                          # noqa: SLF001
    da_posicao = -casos[..., 4]                                                                            # positivo traciona embaixo
    c, onde = np.unravel_index(da_posicao.argmax(), da_posicao.shape)
    a, L = min(x[onde], 10.0 - x[onde]), 5.0
    no_vao = 6.0 * a * (L - a) / L - 6.0 * a * (L ** 2 - a ** 2) / (4 * L ** 2) * a / L
    assert 0.40 * L < a < 0.44 * L and 0.95 * no_vao < da_posicao[c, onde] < no_vao
    # a força cai numa estação: os dois lados dela têm a mesma cortante somada, P
    vz = casos[c][:, 2]
    assert np.ptp(vz) == pytest.approx(6.0, rel=1e-3)
    # e os dois vãos, simétricos, dão o mesmo
    metade = x <= 5.0
    assert da_posicao[:, metade].max() == pytest.approx(da_posicao[:, ~metade].max(), rel=1e-3)
    com, sem = (ve.verificar(*q, pdm.portico_resolvido(*q)) for q in ((p, e), _tercas(0.0)))
    com, sem = ({q.nome: q for q in r.perfis}["T1"] for r in (com, sem))
    maior = {w.nome: w.aproveitamento for w in sem.verificacoes}
    assert com.verificado and all(w.aproveitamento >= maior.get(w.nome, 0.0) - 1e-9 for w in com.verificacoes)
    assert com.aproveitamento > sem.aproveitamento and any("carga concentrada" in w.combinacao for w in com.verificacoes)
    assert any("carga concentrada" in w.combinacao for w in com.verificacoes if w.nome == "Flecha")


def test_a_sobrecarga_alternada_acompanha_a_carga():
    """As combinações sem vento se repetem com a sobrecarga em vãos alternados, também com a carga concentrada."""
    from estructo.aco import verificacao_edificio as ve
    p, e = _tercas(6.0)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "T1")
    nomes, onde = v._nomes_da(k), v._alternam(k, v.ultimas, (), v._com_sobrecarga)                         # noqa: SLF001
    base = ve._sem_vento(v.ultimas)                                                                        # noqa: SLF001
    por_nome = {nomes[i]: f for i, f in onde.items()}
    assert base and len(onde) > len(base)
    for n, f in por_nome.items():
        assert math.isclose(f, por_nome[n.split(" com ")[0]])
    raras = v._raras_da(k)                                                                                 # noqa: SLF001
    das_raras = v._alternam(k, v.raras, (), np.flatnonzero(v._f_raras > 0.0))                              # noqa: SLF001
    assert len(das_raras) > len(ve._sem_vento(v.raras)) and max(das_raras) < len(raras)                    # noqa: SLF001
