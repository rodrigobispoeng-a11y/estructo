"""P.6c9d: fuste do muro não integrado com tração das peças no topo (flexotração), as peças no topo do muro sobre estacas
e as resultantes extremas no lugar das 2^n combinações (D-2720 e D-2721).

Oráculos à mão. Seção b = 1 m, h = 0,20 m, d = d' = 0,15 m (ys = ys' = 0,05 m), fck 25, CA-50, γc = 1,4, γs = 1,15:
σcd = 0,85·25/1,4 = 15,17857 MPa e fyd = 434,7826 MPa.
1. Resultante fora das armaduras, Md = 20 kN·m e Nd = 50 kN: Msd = 20 − 50·0,05 = 17,5; y = 0,15 − √(0,0225 −
   2·17,5/15178,57) = 0,15 − √0,02019412 = 0,00789400 m; z = 0,14605300; As = 17,5/(434782,6·0,146053) + 50/434782,6 =
   2,75585 + 1,15 = 3,90585 cm². A outra face, comprimida, sem armadura.
2. Resultante entre as armaduras, Md = 1 e Nd = 50 (e = 2 cm < 5 cm): F = (50·0,05 ± 1)/0,10 = 35 e 15 kN (soma 50):
   As = 0,805 e 0,345 cm².
3. Serviço, partindo da seção: x = 5 cm e σc = 5 MPa dão Rc = 125 kN; σs = 15·5·(15 − 5)/5 = 150 MPa; com As = 10 cm²,
   Fs = 150 kN, N = 150 − 125 = 25 kN; Ms = 125·(0,15 − 0,05/3) = 16,66667 e M = Ms + 25·0,05 = 17,91667 kN·m.
4. Serviço com a seção toda tracionada, M = 1 e N = 50, As = 5 cm²: 35/5 = 70 MPa e 15/5 = 30 MPa.
Muro do P.6c9c3 (engaste ELU 24,6064 kN·m/m, só empuxo). Muro sobre estacas: o T1 do `test_muro_p6c10_calculo` (frente
R_f = 76,950 kN/m, 153,90 kN por estaca) com a peça em x_c = 0,3 + 0,1 = 0,4 m: ΔR_f = N·(1,75 − 0,4)/1,5 = 0,9·N."""
from __future__ import annotations

import itertools

import pytest

from estructo.fundacoes.muros import central as mc
from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros.motor import dimensionamento as md
from estructo.fundacoes.muros.motor import esforcos as mes
from estructo.fundacoes.muros.motor import estacas as mest
from estructo.modelo import muros as mu
from tests.test_muro_p6c8a import _caso
from tests.test_muro_p6c9c3 import _seg

MAT = (25.0, 500.0, 1.4, 1.15)


def _topo(n, m=0.0, perm=True):
    return dict(N=n, M=m, permanente=perm)


@pytest.mark.parametrize("M, N, As", [(20.0, 50.0, 3.90585), (-20.0, 50.0, 0.0), (1.0, 50.0, 0.805), (-1.0, 50.0, 0.345)])
def test_flexotracao_a_mao(M, N, As):
    r = md.flexotracao(M, N, 1.0, 0.20, 0.15, 0.15, *MAT)
    assert r["As"] * 1e4 == pytest.approx(As, abs=2e-5) and r["ok"]


def test_flexotracao_nunca_abaixo_da_flexao_e_continua():
    """A tração não chega a todo o muro: a face também resiste ao M sozinho. Em Md = Nd·ys as duas fórmulas dão Nd/fyd."""
    so = md.flexao_simples(20.0, 1.0, 0.15, *MAT)["As"]
    assert md.flexotracao(20.0, 1e-6, 1.0, 0.20, 0.15, 0.15, *MAT)["As"] == pytest.approx(so, rel=1e-6)
    for dm in (-1e-7, 1e-7):
        assert md.flexotracao(2.5 + dm, 50.0, 1.0, 0.20, 0.15, 0.15, *MAT)["As"] * 1e4 == pytest.approx(1.15, rel=1e-5)


@pytest.mark.parametrize("M, N, As, s", [(17.916667, 25.0, 10e-4, 150.0), (1.0, 50.0, 5e-4, 70.0), (-1.0, 50.0, 5e-4, 30.0)])
def test_tensao_em_servico_a_mao(M, N, As, s):
    assert md.tensao_flexotracao(M, N, 1.0, 0.20, 0.15, 0.15, As) / 1000.0 == pytest.approx(s, rel=1e-6)


def test_tensao_sem_tracao_e_a_do_estadio_ii():
    assert md.tensao_flexotracao(20.0, 0.0, 1.0, 0.20, 0.15, 0.15, 5e-4) == pytest.approx(
        md.estadio_ii(20.0, 1.0, 0.15, 5e-4)["sigma_s"], rel=1e-9)


@pytest.mark.parametrize("cargas, nd", [
    ([_topo(-20.0)], 28.0),                                         # 1,4·20
    ([_topo(10.0), _topo(-12.0, perm=False)], 6.8),                 # 1,4·12 − 1,0·10
    ([_topo(-10.0), _topo(5.0, perm=False)], 14.0),                 # a variável que comprime fica fora
    ([_topo(20.0), _topo(-10.0, perm=False)], None)])               # 14 − 20 < 0: não traciona
def test_tracao_de_calculo_no_fuste(cargas, nd):
    c = mes.fuste(_seg(*cargas))["combinacoes"]["ELU"]
    assert c.get("N_tracao") == (None if nd is None else pytest.approx(nd, rel=1e-9))


def _checks(r):
    return {c["verificacao"]: c for c in r["checks"] if c["elemento"] == "fuste"}


def test_fuste_com_tracao_no_topo():
    """N = −20 kN/m permanente: Nd = 28. No engaste a face do aterro tem Md = 24,6064 e no topo, sem momento, as duas
    faces dividem a tração pela alavanca (o cobrimento de cada uma dá o ys)."""
    s = _seg(_topo(-20.0))
    r = md.dimensionar_trecho(s)
    am = r["elementos"]["fuste"]["amostras"]
    eng = next(a for a in am if a["face"] == "aterro")
    ys = eng["d"] - 0.10
    sig, fyd = 0.85 * s["materials"]["fck"] / 1.4 * 1000.0, 500e3 / 1.15
    msd = 24.6064 - 28.0 * ys
    y = eng["d"] - (eng["d"] ** 2 - 2.0 * msd / sig) ** 0.5
    assert eng["Md"] == pytest.approx(24.6064, rel=1e-6)
    assert eng["As_calc"] == pytest.approx(msd / (fyd * (eng["d"] - y / 2.0)) + 28.0 / fyd, rel=1e-6)
    topo = {a["face"]: a for a in am if a["y"] == pytest.approx(3.0)}
    assert (topo["aterro"]["As_calc"] + topo["livre"]["As_calc"]) * fyd == pytest.approx(28.0, rel=1e-6)
    ys1, ys2 = topo["aterro"]["d"] - 0.10, topo["livre"]["d"] - 0.10
    assert topo["livre"]["As_calc"] * fyd == pytest.approx(28.0 * ys1 / (ys1 + ys2), rel=1e-6)
    assert "Flexão — face livre" in _checks(r)
    # cortante: σcp = −28/0,20 = −140 kPa tira 0,15·140·d da VRd1 (19.4.1)
    v0 = _checks(md.dimensionar_trecho(_seg()))["Cortante sem armadura transversal"]
    v = _checks(r)["Cortante sem armadura transversal"]
    assert v0["VRd1"] - v["VRd1"] == pytest.approx(0.15 * 140.0 * eng["d"], rel=1e-6)
    assert md.AVISO_TRACAO_NO_TOPO in r["avisos"]
    assert any("D-2720" in h for h in mes.fuste(s)["hipoteses"])
    # a ancoragem na base usa a As da flexotração
    assert r["ancoragem"]["ancoragem"]["As_nec"] == pytest.approx(eng["As_nec"], rel=1e-9)


def test_compressao_no_topo_nao_muda_o_fuste():
    a, b = _checks(md.dimensionar_trecho(_seg())), _checks(md.dimensionar_trecho(_seg(_topo(20.0))))
    for k in ("Flexão — face do aterro", "Cortante sem armadura transversal", "Fissuração (ELS-W)"):
        assert b[k]["valor"] == a[k]["valor"]


@pytest.mark.parametrize("n, esperado", [(0.0, 153.90), (10.0, 171.90), (-10.0, 135.90)])
def test_pecas_no_topo_vao_as_estacas(n, esperado):
    """Compressão da linha da frente, característica, 2,0 m entre estacas: 153,90 + 0,9·N·2,0."""
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0, horizontal=60.0))
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], None, None, [_topo(n)])
    b = mest.binario_trecho(s)["combinacoes"]["CARACTERISTICA"]
    assert b["frente"]["P_max"] == pytest.approx(esperado, rel=1e-4)


def test_pecas_no_topo_vao_ao_bloco():
    """O bloco vê a mesma reação: na rara, R_f da frente = 76,950 + 0,9·10 = 85,950 kN/m."""
    from estructo.fundacoes.muros.motor import bloco_estacas as be
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0, horizontal=60.0))
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], None, None, [_topo(10.0)])
    casos = be.esforcos_bloco(s)["combinacoes"]["RARA"]["casos"]
    assert max(c["F_front"] for c in casos) == pytest.approx(85.950, rel=1e-4)


def _cargas(n):
    """n casos com sinais e razões M/N diferentes, o primeiro permanente."""
    return [dict(N=0.0, M=0.0, N_max=9.0 + 4 * i, N_min=-7.0 + 3 * i, M_max=1.0 + (i * 7) % 5, M_min=-2.0 - (i * 3) % 4,
                 permanente=i == 0) for i in range(n)]


@pytest.mark.parametrize("comb", ["ELU", "FREQUENTE"])
def test_resultantes_extremas_iguais_ao_produto_inteiro(comb):
    """Ponta e talão com os vértices das somas = com todas as somas (todos os fatores e extremos de três casos)."""
    s = _seg(*_cargas(3))
    d, crit = mes.preparar_base(s), s["criteria"]
    fp = mes.fatores_possiveis(crit, comb)
    x = d["topo"]["x_c"]
    pts = [{(g * n, g * (n * x - m)) for g in fp[e["natureza"]] for n in (e["N_max"], e["N_min"])
            for m in (e["M_max"], e["M_min"])} for e in d["topo"]["entradas"]]
    somas = {(sum(p[0] for p in q), sum(p[1] for p in q)) for q in itertools.product(*pts)}
    gs = mes._grupos_presentes(d)
    todos = [mes.base_caso(d, dict(zip(gs, fs)), t)
             for fs in itertools.product(*(fp[mes.NATUREZA[g]] for g in gs)) for t in somas]
    poucos = mes.casos_base(d, crit, comb)
    assert len(poucos) < len(todos) / 4
    for nome in ("ponta", "talao"):
        a, b = mes._envoltoria(poucos, nome), mes._envoltoria(todos, nome)
        for k in ("M_max", "M_min"):
            assert a[k] == pytest.approx(b[k], rel=1e-9, abs=1e-9)
        assert abs(a["V"]) == pytest.approx(abs(b["V"]), rel=1e-9)


def test_dez_casos_no_topo_crescem_com_n():
    s = _seg(*_cargas(10))
    d = mes.preparar_base(s)
    assert len(mes.topo_resultantes(d["topo"], mes.fatores_possiveis(s["criteria"], "ELU"))) <= 60     # antes 4·2^10


def test_armadura_automatica_com_tracao_atende():
    """O arranjo escolhido com a tração no topo atende o fuste nas duas faces e cresce em relação ao sem carga."""
    from estructo.fundacoes.muros import dimensionamento as dm
    ed, m = _caso()
    sem = dm.dimensionar_muro(ed, m)
    com = dm.dimensionar_muro(ed, m, cargas_topo=[_topo(-60.0)])
    assert com.erro is None
    fuste = [c for c in com.etapas[-1].checks if c["elemento"] == "fuste"]
    assert all(c["estado"] != mc.es.NAO_ATENDE for c in fuste)

    def area(b):
        return b.diametro ** 2 / b.espacamento
    assert area(com.arranjo.fuste_aterro) > area(sem.arranjo.fuste_aterro)


@pytest.mark.parametrize("desvio", [0.0, 0.05, 0.10])
def test_tracao_no_eixo_do_fuste_chega_ao_motor(monkeypatch, desvio):
    """À mão: 80 kN para cima no meio do muro de 10 m: média −80/10 = −8 kN/m e pico −80/[2·(h − hb)], também com a peça
    bem no eixo do fuste (M = 0 e N máximo 0 nos trechos sem carga), que sumia do cálculo."""
    from types import SimpleNamespace

    from estructo.analitico import cargas, combinacoes, esforcos_muro, portico, transferencia
    from estructo.fundacoes.muros import cargas_topo as ct
    ed, m = _caso()
    peca = SimpleNamespace(muro_id=m.id, ponto=(5.0, desvio), forca=(0.0, 0.0, 80.0), momento=(0.0, 0.0, 0.0),
                           ocorrencia=0, caso="G")
    monkeypatch.setattr(ct, "_tem_apoio", lambda *a: True)
    monkeypatch.setattr(portico, "gerar", lambda *a, **k: None)
    monkeypatch.setattr(cargas, "carregar_portico", lambda *a, **k: SimpleNamespace(erros=[]))
    monkeypatch.setattr(transferencia, "transferir_edificio",
                        lambda *a, **k: SimpleNamespace(portico=None, cargas_muros=None))
    monkeypatch.setattr(combinacoes, "resolver_casos", lambda *a, **k: None)
    monkeypatch.setattr(esforcos_muro, "cargas_no_muro_isolado", lambda *a, **k: [peca])
    c = ct.cargas_no_topo(None, ed, m)["G"]
    assert c.n_medio == pytest.approx(-8.0)
    assert c.n_min == pytest.approx(-80.0 / (2.0 * (m.altura - m.altura_base)))
    assert c.n_max == 0.0
