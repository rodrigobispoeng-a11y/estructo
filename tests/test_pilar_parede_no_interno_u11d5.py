"""U.11d5 (D-4640): as faixas do pilar-parede no lance com nó interno e nos lances unidos num nível sem travamento (D-1360), com os
esforços das lâminas ou faixas dos dois lados de cada nó.

Oráculos, todos à mão ou no próprio teste:
- faixas do Modelo VI: o pórtico plano de duas colunas do `test_pilar_parede_faixas_vi_u11d3` (matriz de barra de 6 GL);
- U «Discretizado» em balanço com dois trechos de altura H (as contas do `test_pilar_parede_por_lamina_u11d2` trecho a trecho): em cada um,
  E·I·κ(z) + M_N = M(z), com M_N = E·S·κ_médio constante; na média, E·(I + S)·κ_médio = M_médio, logo M_N = M_médio·S/(I + S) e
  |Nᵢ| = M_médio·Aᵢ·dᵢ/(I + S). Com a força P no topo, M_médio = P·H/2 em cima e 3·P·H/2 embaixo: no nó o N da lâmina salta de 1 para 3;
- 2ª ordem: αb = 1 com carga no vão (15.8.2 b), M1d,mín = Nd·(0,015 + 0,03·h) (11.3.3.4.3) e κ aproximado (15.8.3.3.3);
- resistência: faixa só tracionada, As ≥ N/fyd."""
from __future__ import annotations

import dataclasses
import math
from dataclasses import replace

import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cbn
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo
from estructo.fundacoes.blocos.cargas import QUASE_PERMANENTE
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.modelo import NivelAuxiliar, Pavimento
from estructo.modelo import elementos as el
from estructo.pilares import dimensionamento as dm
from estructo.pilares import pilar_parede as pp
from estructo.pilares.contrato import EsforcoPilar
from estructo.pilares.opcoes import OpcoesPilar
from tests.test_pilar_dimensionamento_modelo import _modelo
from tests.test_pilar_parede_discretizado_u11d import _com_carga
from tests.test_pilar_parede_faixas_vi_u11d3 import DIREITA, FYD, _lam, _no_portico, _plano
from tests.test_pilar_parede_por_lamina_u11d2 import ABAS, D, I, I_V, S
from tests.test_pilar_parede_por_lamina_u11d2 import A as AREAS
from tests.test_portico_espacial import _pilar, _projeto
from tests.test_vi_pilar_em_faixas_d2930 import TESTE, A, H, _faixas, _predio

FCD = 30000 / 1.4


def _resolvidos(snap, comb=TESTE):
    r = ss.resolver_snapshot(snap, "Teste")
    return r, cbn.esforcos_de_pilares(snap, {"Teste": r}, [comb])


def _com_forcas(snap, *nos_e_forcas):
    return ct.com_hash(dataclasses.replace(snap, casos=snap.casos + (ct.CasoAnalise("Teste", "ELS"),), cargas_nodais=tuple(
        ct.CargaNodal(f"N-{i}", "Teste", no, f, (0.0, 0.0, 0.0), ()) for i, (no, f) in enumerate(nos_e_forcas))))


def _num_lance_so(snap):
    """Os dois lances do pórtico como um só, com o nível do meio como nó interno (viga rebaixada ou nível auxiliar)."""
    topo, z = max(snap.nos, key=lambda n: n.z).planta_id, {n.id: n.z for n in snap.nos}

    def acima(b):                                            # o trecho de cima continua a medida do de baixo, como no lance de verdade
        return replace(b, origem=tuple(replace(o, intervalo=tuple(v + H for v in o.intervalo)) if o.intervalo else o for o in b.origem))
    return dataclasses.replace(snap, barras=tuple(acima(b) if z[b.no_i] > H - 1e-6 else b for b in snap.barras), nos=tuple(replace(n, planta_id=topo) if 1e-6 < n.z < H + 1e-6 else n for n in snap.nos))


def _confere_trechos(topo, ref, c=1.0, s=0.0):
    assert len(topo.trechos) == 2
    for lc, trecho in enumerate(topo.trechos):
        for ponta, laminas in zip(("base", "topo"), trecho, strict=True):
            assert len(laminas) == 2
            for x in laminas:
                assert x.cota == pytest.approx(H * (lc + (ponta == "topo")))
                col = int(c * x.faixa[0] + s * x.faixa[1] > 0)
                assert (x.N, x.M_plano) == pytest.approx(ref[col, lc, ponta], rel=2e-3, abs=0.05), (lc, ponta, col)


@pytest.mark.parametrize("giro", [0.0, math.radians(30.0)])
def test_faixas_dos_dois_lados_do_no_interno(giro):
    """50 kN no plano e 400 para baixo no topo da faixa da direita; no nó do meio dela, 30 e 250 kN: o N e o M saltam ali."""
    snap, pid, topo = _no_portico(giro=giro)
    c, s = math.cos(giro), math.sin(giro)
    meio = next(n.id for n in snap.nos if math.hypot(n.x - A * c, n.y - A * s) < 1e-6 and abs(n.z - H) < 1e-6)
    snap = _num_lance_so(_com_forcas(snap, (topo, (50.0 * c, 50.0 * s, -400.0)), (meio, (30.0 * c, 30.0 * s, -250.0))))
    r, es = _resolvidos(snap)
    assert [e.estacao for e in es] == ["base", "intermediaria", "topo"]
    assert es[0].trechos is None and es[1].trechos is None
    ref = _plano(r.modulos[_faixas(snap, pid)[0].material_id][0], 50.0, -400.0, (30.0, -250.0))
    assert abs(ref[1, 0, "topo"][0] - ref[1, 1, "base"][0]) > 100.0            # o salto que o teste quer ver
    _confere_trechos(es[2], ref, c, s)
    assert es[2].laminas == es[2].trechos[-1][1] and es[0].laminas == es[2].trechos[0][0]


def test_lances_unidos_no_nivel_sem_viga_nem_laje():
    """D-1360: sem viga nem laje no Piso 1, os dois lances viram um, com as faixas das pontas dos dois."""
    proj, ed = _predio(so_p1=True)
    snap, _pid, topo = _no_portico()
    pid = ed.pilares[0].id
    snap = _com_forcas(snap, (topo, (50.0, 0.0, -400.0)))
    r, es = _resolvidos(snap)
    de = {e.pilar for e in es}
    assert len(de) == 1 and len(es) == 4
    plantas = dict(zip(dict.fromkeys(e.lance for e in sorted(es, key=lambda e: e.cota)), (p.id for p in ed.pavimentos[1:]), strict=True))
    es = [replace(e, pilar=pid, lance=plantas[e.lance]) for e in es]           # o pórtico é de outro projeto igual a este
    unidos = dm.unir_lances_sem_travamento(proj, ed, es)
    assert [e.estacao for e in unidos] == ["base", "topo"]
    _confere_trechos(unidos[1], _plano(r.modulos[_faixas(snap, de.pop())[0].material_id][0], 50.0, -400.0))
    # um lance sem as faixas, ou com outras, deixa o grupo só com a resultante
    sem = [replace(e, laminas=None) if e.cota == 0.0 else e for e in es]
    outras = [replace(e, laminas=tuple(replace(x, faixa=(*x.faixa[:4], 0.80, x.faixa[5])) for x in e.laminas)) if e.cota == 0.0 else e
              for e in es]
    for lista in (sem, outras):
        assert all(e.laminas is None and e.trechos is None for e in dm.unir_lances_sem_travamento(proj, ed, lista))


def _u_de_dois_trechos(forca):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, _piso, cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, cob, forma="Em U")
    for lc in p.lances:
        el.definir_abas(p, lc, ABAS)
    p.pilar_parede = "Discretizado"
    _r, es = _resolvidos(_com_carga(portico.gerar(proj, ed), forca=(0.0, forca, 0.0)))
    return p, dm.unir_lances_sem_travamento(proj, ed, es)


def test_u_discretizada_em_lances_unidos():
    p, (base, topo) = _u_de_dois_trechos(100.0)
    assert topo.cota - base.cota == pytest.approx(6.0)
    for (pe, cima), media, m_pe in zip(topo.trechos, (100.0 * 4.5, 100.0 * 1.5), (600.0, 300.0), strict=True):
        m_n = media * S / (I + S)
        for laminas, soma in ((pe, m_pe - m_n), (cima, m_pe - 300.0 - m_n)):
            for x in laminas:
                k = x.lamina
                assert x.N == pytest.approx(media * AREAS[k] * D[k] / (I + S), rel=1e-3)
                assert (x.M_plano if k != "L1" else -x.M_fora) == pytest.approx(soma * I_V[k] / I, rel=2e-3)
    # a alma toda tracionada: 3 faixas nas 4 seções (base, topo e os dois lados do nó), com N1/3 do trecho de cada uma
    es = [replace(e, estado_limite="ELU") for e in (base, topo)]
    lance = p.lances[-1]
    fs = [d.faixa for d in dm.demandas_das_faixas(p, lance, es, dm.efeitos_localizados(p, lance, 6.0), FCD, 6.0, OpcoesPilar(), 30.0)]
    alma = sorted(f.ni for f in fs if f.lamina == "L1")
    n = [100.0 * m * 0.32 * (6 / 35) / (I + S) / 3 for m in (4.5, 1.5)]
    assert alma == pytest.approx([-n[0]] * 6 + [-n[1]] * 6, rel=1e-3)


def _meio(nos, topo=(1000.0, 60.0, 30.0), base=(1040.0, -30.0, -20.0)):
    """As demandas da faixa de 0,85 × 0,25 (ℓ = 3,0 m) com os nós internos dados: [(fração, (N, M_plano, M_fora))]."""
    return pp.demandas_da_faixa_do_portico("F2", _lam("F2", "topo", *topo), _lam("F2", "base", *base), DIREITA, None, FCD, 3.0, 1.0,
                                           None, [(s, _lam("F2", "intermediaria", *v)) for s, v in nos])


def test_no_na_reta_entre_base_e_topo_fica_com_o_alfa_b_das_pontas():
    """M_fora de −20 (base) a 30 (topo): a meia altura, 5 kN·m. Só entram as duas seções do nó a mais; Md,tot não muda."""
    sem, com = _meio([]), _meio([(0.5, (1020.0, 15.0, 5.0)), (0.5, (1010.0, 10.0, 5.0))])
    assert [(f.ni, f.m_plano, f.md_tot) for f in com[:4]] == [(1000.0, 60.0, -30.0), (1040.0, -30.0, 20.0), (1020.0, 15.0, -5.0),
                                                              (1010.0, 10.0, -5.0)]
    assert all(f.com_sinal for f in com[:4]) and com[4] == sem[2]


def test_no_fora_da_reta_e_carga_no_vao():
    """A 0,4 da altura, −50 kN·m logo acima do nó (a reta dá 0) e N = 1100 embaixo dele: αb = 1 (15.8.2 b), M1d,A = 50 (> 1100·0,0225 = 24,75)
    e Ni = 1100. λ1 = (25 + 12,5·(50/1100)/0,25)/1 = 27,3 → 35 < λ = 41,57: há 2ª ordem. Pelo κ aproximado (15.8.3.3.3), Md,tot é a raiz
    positiva de 19.200·M² + (3840·h·N − λ²·h·N − 19.200·αb·M1)·M − 3840·αb·h·N·M1 = 0. No plano, um de
    cada sinal: αb·MA = (0,6 − 0,4·30/60)·60 = 24 das pontas e o do nó, −70."""
    *pontas, outro, meio = _meio([(0.4, (1100.0, -10.0, 0.0)), (0.4, (1005.0, -70.0, -50.0))])
    assert len(pontas) == 4 and not meio.com_sinal
    assert outro == replace(meio, m_plano=pytest.approx(24.0))
    n, h, m1, lam = 1100.0, 0.25, 50.0, 3.0 * math.sqrt(12) / 0.25
    b = 3840 * h * n - lam ** 2 * h * n - 19200 * m1
    md = (-b + math.sqrt(b * b + 4 * 19200 * 3840 * h * n * m1)) / (2 * 19200)
    assert (meio.ni, meio.alfa_b, meio.m1d_a, meio.m_plano) == pytest.approx((1100.0, 1.0, 50.0, -70.0))
    assert not meio.dispensada and meio.md_tot == pytest.approx(md, rel=1e-6) and md > 50.0


def _parede(n_no, t=0.0, trechos=True, antes=list, **opcoes):
    """Parede 1,50 × 0,25 (duas faixas), lance de 3,0 m com nó a 1,2 m: 200 kN em cada faixa nas pontas e, logo abaixo do nó, `n_no` a
    menos na F1 e a mais na F2 (os vizinhos do nó trocam força entre as faixas)."""
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede = 0.03, "Inércia à torção aproximada"
    lugares = {"F1": (-0.375, 0.0, 1.0, 0.0, 0.75, 0.25), "F2": (0.375, 0.0, 1.0, 0.0, 0.75, 0.25)}

    def lams(est, z, d=0.0):
        return tuple(replace(_lam(k, est, 200.0 + x, faixa=lugares[k], pilar=p.id, lance=pav.id), cota=z) for k, x in (("F1", -d), ("F2", d)))
    b, abaixo, acima, t3 = lams("base", 0.0), lams("intermediaria", 1.2, n_no), lams("intermediaria", 1.2), lams("topo", 3.0)
    es = [EsforcoPilar(p.id, pav.id, "base", 0.0, "C1", N=400.0, T=t, laminas=b),
          EsforcoPilar(p.id, pav.id, "intermediaria", 1.2, "C1", N=400.0, My=0.75 * n_no, T=t, laminas=abaixo),
          EsforcoPilar(p.id, pav.id, "topo", 3.0, "C1", N=400.0, T=t, laminas=t3, trechos=((b, abaixo), (acima, t3)) if trechos else None)]
    (r,) = dm.dimensionar_pilares(ed, antes(es), opcoes=OpcoesPilar(**opcoes)).values()
    return r, p, pav


def test_lance_armado_pela_faixa_tracionada_no_no():
    """Com 700 kN trocados no nó, a F1 fica com −500 kN logo abaixo dele: 500/43,478 = 11,5 cm² só nela."""
    r, p, pav = _parede(700.0)
    assert r.ok, r.pendencias
    assert len(r.faixas) == 2 * (4 + 1) and min(d.faixa.ni for d in r.faixas) == pytest.approx(-500.0)
    barras = dm.filtro_do_lance(p, pav.id, r.faixas, r.escolha.secao.concreto)._barras(r.escolha.secao)
    f1 = pp.barras_das_faixas_do_portico([d.faixa.lugar for d in r.faixas], barras)[(-0.375, 0.0, 1.0, 0.0, 0.75, 0.25)]
    assert sum(math.pi * b.bitola_mm ** 2 / 400 for b in f1) > 500.0 / FYD


def test_carga_concentrada_do_piso_fica_com_a_resultante(monkeypatch):
    """D-4220: a força do piso não vem por faixa. Com 3000 kN dela, as faixas somam 400 + 3000 = 3400 kN, e não os 400 do pórtico."""
    monkeypatch.setattr(ccp, "no_portico", lambda *_a: (object(), {"X": "carga concentrada"}, []))
    monkeypatch.setattr(ccp, "_tipos", lambda _s: {})
    monkeypatch.setattr(ccp, "_fatores_por_nome", lambda *_a: {"C1": 1.0})

    def com_a_carga(es):
        lance = es[0].pilar, es[0].lance
        forcas = {(*lance, e.estacao, round(e.cota, 4)): Esforcos(3000.0, 0.0, 0.0, 0.0, 0.0, 0.0) for e in es}
        monkeypatch.setattr(ccp, "_nos_lances", lambda *_a: ({"X": forcas}, {lance: ["X"]}))
        extra = ccp.nos_pilares(None, None, [], es, 1.4)
        assert len(extra) == 3 and all(e.laminas is None and e.trechos is None for e in extra)
        return extra
    r, *_ = _parede(0.0, antes=com_a_carga)
    assert r.faixas and sum(d.faixa.ni for d in r.faixas) == pytest.approx(3400.0)
    assert r.faixas[0].combinacao == "C1 com carga concentrada"


def test_lance_continuo_da_etapa_de_montagem():
    """PRE.10: o lance contínuo da etapa (0 a 6 m, nó a 3 m) vem repetido em cada lance do modelo, com a cota dele: o nó segue a meia
    altura das lâminas; unidos no modelo, os trechos entram uma vez só."""
    p, (base, topo) = _u_de_dois_trechos(100.0)
    copias = [[replace(base, lance=lance.pavimento_id, cota=z), replace(topo, lance=lance.pavimento_id, cota=z + 3.0)] for lance, z in zip(p.lances[-2:], (0.0, 3.0), strict=True)]
    for es in copias:
        ((_c, est),) = dm._laminas_por_combinacao(es).items()
        assert [s for s, _p in est["nos"]] == pytest.approx([0.5, 0.5])
    assert dm._trechos_unidos(copias[0] + copias[1]) == topo.trechos


def test_torcao_fora_das_barras_tambem_com_no_interno():
    """D-4536: com as faixas do pórtico nos trechos, o torsor já está nelas; sem os trechos, a Asl continua saindo das barras."""
    com, *_ = _parede(0.0, t=30.0)
    sem, *_ = _parede(0.0, t=30.0, trechos=False)
    desligado, *_ = _parede(0.0, t=30.0, faixas_do_portico=False)
    assert com.ok and com.faixas and not com.torcao_no_arranjo
    for r in (sem, desligado):
        assert r.torcao_no_arranjo and not any(d.faixa.lugar for d in r.faixas)


def test_n_quase_permanente_do_no_e_o_maior_dos_dois_lados():
    snap, _pid, topo = _no_portico()
    meio = next(n.id for n in snap.nos if math.hypot(n.x - A, n.y) < 1e-6 and abs(n.z - H) < 1e-6)
    snap = _num_lance_so(_com_forcas(snap, (topo, (0.0, 0.0, -400.0)), (meio, (0.0, 0.0, -250.0))))
    r, es = _resolvidos(snap)
    qp = cbn.CombinacaoAnalise("QP", QUASE_PERMANENTE, (("Teste", 0.5),))
    feitos = dm.com_o_quase_permanente(snap, {"Teste": r}, [qp], es)
    (_b, abaixo), (acima, t) = feitos[-1].trechos
    assert all(x.n_qp == pytest.approx(max(0.0, 0.5 * x.N)) for x in t)
    for x, y in zip(abaixo, acima, strict=True):
        assert x.n_qp == y.n_qp == pytest.approx(0.5 * max(x.N, y.N, 0.0))


def test_nivel_auxiliar_do_proprio_portico():
    """O nó interno que o `portico.gerar` põe no lance pela viga num nível auxiliar: dois trechos, e as faixas dos dois lados do nó somam a
    resultante do lance (equilíbrio)."""
    proj, ed = _predio()
    piso = ed.pavimentos[1]
    piso.niveis_auxiliares = [NivelAuxiliar(1, -1.3, "aux")]
    v = el.Viga("V9", b=0.2, h=0.4, pontos=[(0.0, 0.0), (6.0, 0.0)])
    v.nivel_auxiliar = 1
    piso.vigas.append(v)
    es = [e for e in pilares_do_modelo.esforcos_do_dimensionamento(proj, ed)[0] if e.pilar == ed.pilares[0].id]
    com_no = {(e.lance, e.combinacao): e for e in es if e.estacao == "intermediaria"}
    topos = [e for e in es if e.estacao == "topo" and (e.lance, e.combinacao) in com_no]
    assert topos
    for topo in topos:
        (_b, abaixo), (_acima, _t) = topo.trechos
        no = com_no[topo.lance, topo.combinacao]
        assert abaixo[0].cota == pytest.approx(no.cota) and sum(x.N for x in abaixo) == pytest.approx(no.N, abs=1e-6)
        assert sum(x.N for x in topo.laminas) == pytest.approx(topo.N, abs=1e-6)
