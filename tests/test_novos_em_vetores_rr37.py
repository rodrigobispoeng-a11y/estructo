"""RR.37 (16/12/2026, desempenho das flechas do processamento global): o fator de Branson das barras em vetores
(`els_grelha._Calculo.novos`) e os esforços do lote lidos direto da pilha (`nucleo.Esforcos`, `ResultadoParcial.ponta_i`).
Sem oráculo novo: os números têm de ser os MESMOS, bit a bit, do caminho anterior (o laço por barra de antes, copiado
aqui, e as tuplas de `_esforcos_dos_elementos`), que segue com os oráculos dele (`test_flechas_grelha_nl`)."""
from __future__ import annotations

import random
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import processamento as lp
from estructo.vigas import processamento as vp

from test_fatia_laje import caso

pytestmark = pytest.mark.usefixtures("faixas_d444")


@pytest.fixture(scope="module")
def pav():
    proj, ed, ter, _laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    lajes = lp.processar_pavimento(proj, ed, ter.id, proc=proc)
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    return proj, ed, proc, qp, arm


def _novos_de_antes(calc, sk, res):
    """`_Calculo.novos` antes da RR.37 (o laço por barra), com os mesmos guardados de `calc`."""
    novos, sem_tracao, mas = {}, set(), {}
    for b in sk.barras:
        if b.id not in calc.alvo:
            continue
        sec_cm, escala = calc.alvo[b.id]
        L = cm._comprimento(sk, b)
        unif, pont = cm._cargas_locais(sk, b.id, res.caso, res.eixos[b.id], L)
        cargas = tuple((x, eg._termos_my(x, unif, pont, lado)) for x, lado in ((0.0, "esq"), (L / 2, "esq"), (L, "dir")))
        f = res.esforcos[b.id]
        mys = [eg._my_no_ponto(f[4], f[2], x, termos) for x, termos in cargas]
        mat = calc.materiais[b.material_id]
        ma = max(mys, key=abs)
        mas[b.id] = float(ma)
        novos[b.id], aviso = eg.fator_branson(sec_cm, escala, ma, res.eixos[b.id][2][2] > 0.0, mat.fck, calc.norma,
                                              res.modulos[b.material_id][0], calc.armaduras.get(b.id),
                                              calc.taxa_laje if b.tipo == "grelha_laje" else calc.taxa, calc.dist)
        if aviso:
            sem_tracao.add(b.id)
    return novos, mas, sem_tracao


def test_novos_em_vetores_igual_ao_laco(pav):
    """Três níveis de carga (sem fissura, parte fissurada, quase tudo fissurado) e fatores sorteados nas barras: o
    fator, o Ma e os avisos de cada barra, bit a bit (repr, que também distingue float de np.float64)."""
    proj, ed, proc, qp, arm = pav
    sorteio = random.Random(37)
    fissuradas = set()
    for escala_carga in (0.05, 1.0, 3.0):
        c = replace(qp, parcelas=tuple((k, f * escala_carga) for k, f in qp.parcelas))
        pr = eg._preparar(proc.snapshot, c, proj, ed, arm)
        # sem armadura em parte das barras: a taxa mínima e o aviso de face sem aço (armadura nula) entram também
        armaduras = dict(pr.calc_args[2])
        for bid in sorteio.sample(sorted(armaduras), len(armaduras) // 5):
            del armaduras[bid]
        for bid in sorteio.sample(sorted(armaduras), 3):
            armaduras[bid] = replace(armaduras[bid], as_inf=0.0, as_sup=0.0)
        args = (pr.calc_args[0], pr.calc_args[1], armaduras) + pr.calc_args[3:]
        calc = eg._Calculo(pr.s0, *args)
        rc = ss.ResolucaoComTrocas(pr.s0, c.nome)
        trocadas = {}
        for _rodada in range(3):
            res = rc.resolver(dict(trocadas), parcial=True)
            novos = calc.novos(pr.s0, res)
            antes, mas, sem = _novos_de_antes(calc, pr.s0, res.completo())
            assert repr(novos) == repr(antes)
            assert repr(calc.ma) == repr(mas) and calc.sem_tracao == sem
            fissuradas |= {b for b, v in novos.items() if v < 1.0}
            for b in sorteio.sample(sorted(calc.alvo), len(calc.alvo) // 3):
                trocadas[b] = eg._barra_com_fator(next(x for x in pr.s0.barras if x.id == b), pr.base, pr.conjunto,
                                                  sorteio.uniform(0.2, 1.0))
        # o resultado inteiro (sem `ponta_i`) passa pelo mesmo caminho
        cheio = eg._Calculo(pr.s0, *args)
        assert repr(cheio.novos(pr.s0, res.completo())) == repr(novos)
    assert fissuradas and len(fissuradas) < len(calc.alvo)


def test_ponta_i_igual_aos_esforcos(pav):
    _proj, _ed, proc, qp, _arm = pav
    s = proc.snapshot
    caso_ = s.casos[0].id
    rc = ss.ResolucaoComTrocas(s, caso_)
    rc.resolver({}, parcial=True)
    res = rc.resolver({}, parcial=True)
    ids = [b.id for b in s.barras][::-1]
    fz, my = res.ponta_i(ids)
    assert repr(fz.tolist()) == repr([float(res.esforcos[b][2]) for b in ids])
    assert repr(my.tolist()) == repr([float(res.esforcos[b][4]) for b in ids])


def test_ponta_i_com_giro():
    """Barras com giro dos eixos principais (`_aos_locais`): as mesmas contas em vetor."""
    sorteio = random.Random(371)
    n = 40
    lista = [None] * n
    lote = [k for k in range(n) if k % 7]
    for k in range(n):
        if k not in lote:
            lista[k] = tuple(np.float64(sorteio.uniform(-50, 50)) for _j in range(12))
    es = np.array([[sorteio.uniform(-50, 50) for _j in range(12)] for _k in lote])
    esf = nu.Esforcos(lista, lote, es)
    esf[3] = tuple(np.float64(v) for v in es[lote.index(3)] + 1.5)          # trocado (momento imposto)
    ids = [f"B{k}" for k in range(n)]
    partes = {f"B{k}": (k, k) for k in range(n)}
    girados = {f"B{k}": (0.8, 0.6) for k in range(0, n, 3)}

    class _M:
        pass
    m = _M()
    m.partes, m.girados, m.mods, m.eixos = partes, girados, {}, {}
    parcial = ss.ResultadoParcial(None, "", "C", m, type("R", (), {"esforcos": esf})(), None)
    fz, my = parcial.ponta_i(ids[::-1])
    tuplas = list(esf)
    antes = {b: ss._aos_locais(tuplas[partes[b][0]][:6] + tuplas[partes[b][1]][6:], girados.get(b)) for b in ids}
    assert repr(fz.tolist()) == repr([float(antes[b][2]) for b in ids[::-1]])
    assert repr(my.tolist()) == repr([float(antes[b][4]) for b in ids[::-1]])
    assert repr(esf.componente(np.arange(n), 7).tolist()) == repr([float(t[7]) for t in tuplas])
