"""S.4a (G06, D-215): combinações dos casos da análise, esforços nas estações, envoltória e entregas a pilares e blocos.

Oráculos independentes (conta à mão no próprio teste):
- combinações: NBR 8681:2003 5.1.3.1 e NBR 6118:2023 tabelas 11.1 e 11.2 (γg = γq = 1,4; γg favorável 1,0; ψ0 = 0,5,
  ψ1 = 0,4, ψ2 = 0,3), com a combinação só de permanentes (variável favorável fora);
- balanço vertical de 3 m engastado na base, carga lateral q em +Y: pela estática do trecho acima da seção (altura d =
  L − x), a ação do trecho de cima no de baixo é Vy = q·d e o vetor momento r × F = (0, 0, d/2) × (0, q·d, 0) =
  (−q·d²/2, 0, 0), logo Mx = −q·d²/2 (comprime o lado +y, como o cabeçalho do contrato dos pilares);
- viga biapoiada da grelha, q = 5 kN/m, L = 4 m: M(x) = q·x·(L − x)/2.
"""
import math
from dataclasses import replace
from itertools import product

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_solver_snapshot import _engastado, _grelha_v1, _pilar_isolado

COEF, PSI = cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3)     # tabelas 11.1 e 11.2 (padrões dos critérios)

L, Q = 3.0, 2.0


def _nomes(combs):
    return {c.nome: dict(c.parcelas) for c in combs}


def test_combinacoes_dos_casos_da_analise():
    ed = Edificio("E")
    coef, psi = cm.coeficientes_do_projeto(Projeto(obra=Obra("X"), edificios=[ed]), ed)
    assert (coef, psi) == (COEF, PSI) and cm.divisoes_do_projeto(Projeto(obra=Obra("X"), edificios=[ed], criterios=[
        Criterio("analise_divisoes_barra", 6.0, "edifício", ed.id)]), ed) == 6
    combs, avisos = cm.combinacoes(["PP", "Permanente", "Variável"], coef, psi)
    assert avisos == []
    g = {"PP": 1.4, "Permanente": 1.4}
    assert _nomes(combs) == {
        "ELU1": {**g, "Variável": 1.4},
        "ELU2 (permanentes favoráveis)": {"PP": 1.0, "Permanente": 1.0, "Variável": 1.4},
        "CAR1": {"PP": 1.0, "Permanente": 1.0, "Variável": 1.0},
        "FREQ1": {"PP": 1.0, "Permanente": 1.0, "Variável": 0.4},
        "QP1": {"PP": 1.0, "Permanente": 1.0, "Variável": 0.3},
        # só permanentes (NBR 8681, 5.1.3.1): mesma numeração que o gerador dos blocos dá no Q.4f
        "ELU3": g,
        "ELU4 (permanentes favoráveis)": {"PP": 1.0, "Permanente": 1.0},
        "CAR2": {"PP": 1.0, "Permanente": 1.0},
    }
    assert cm.explicar(combs[0]) == "ELU1 = 1,4·PP + 1,4·Permanente + 1,4·Variável"
    with pytest.raises(ValueError):
        cm.combinacoes(["Vento 0°"], COEF, PSI)


def test_coeficientes_pelos_criterios():
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X"), edificios=[ed], criterios=[
        Criterio("gama_f", 1.5, "edifício", ed.id), Criterio("psi2_variavel", 0.6, "edifício", ed.id),
        Criterio("gama_g_favoravel", 0.9, "edifício", ed.id)])
    coef, psi = cm.coeficientes_do_projeto(proj, ed)
    assert (coef.gama_g, coef.gama_g_favoravel, coef.gama_q) == (1.5, 0.9, 1.5) and psi == (0.5, 0.4, 0.6)
    n = _nomes(cm.combinacoes(["PP", "Variável"], coef, psi)[0])
    assert n["QP1"] == {"PP": 1.0, "Variável": 0.6} and n["ELU1"] == {"PP": 1.5, "Variável": 1.5}
    assert n["ELU2 (permanentes favoráveis)"] == {"PP": 0.9, "Variável": 1.5}


def _balanco(*cargas_):
    s = _pilar_isolado()
    b = s.barras[0]
    cs, cc = [], []
    for c in cargas_:
        (cs if isinstance(c, ct.CargaBarra) else cc).append(replace(c, barra_id=b.id))
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=tuple(cs),
                            cargas_concentradas=tuple(cc)))
    return s, b, cm.resolver_casos(s)


C1 = cm.CombinacaoAnalise("C1", cb.ELU, (("Lateral", 1.0),))


def _pilar(s, r, est):
    return cm._pilar_global(cm.esforcos_combinados(s, r, C1, est), r["Lateral"].eixos[est.barra])


def test_estacoes_do_balanco_com_carga_uniforme():
    s, b, r = _balanco(ct.CargaBarra("Q1", "Lateral", "", (0.0, Q, 0.0), ()))
    for x in (0.0, 0.75, 1.5, 3.0):
        n, vx, vy, mx, my, t = _pilar(s, r, cm.Estacao(b.id, x, "esq"))
        d = L - x
        assert (vy, mx) == (pytest.approx(Q * d, abs=1e-9), pytest.approx(-Q * d * d / 2, abs=1e-9))
        assert (n, vx, my, t) == pytest.approx((0.0,) * 4, abs=1e-9)
    # fechamento: S(0) = −Fi e S(L) = Fj
    f = r["Lateral"].esforcos[b.id]
    assert cm.esforcos_na_estacao(s, r["Lateral"], cm.Estacao(b.id, 0.0, "esq")) == pytest.approx(
        tuple(-v for v in f[:6]), abs=1e-9)
    assert cm.esforcos_na_estacao(s, r["Lateral"], cm.Estacao(b.id, L, "dir")) == pytest.approx(f[6:], abs=1e-9)


def test_carga_concentrada_gera_salto_e_parcial_entra_no_trecho():
    """P = 10 kN em +Y a 1,0 m da base e q = 2 kN/m de 0,5 a 2,0 m. Base: Vy = 10 + 2·1,5 = 13;
    Mx = −(10·1,0 + 3·1,25) = −13,75. Em x = 1,0: Vy à esquerda (com P) = 13 − 2·0,5 = 12 e à direita (sem P) = 2."""
    s, b, r = _balanco(ct.CargaBarra("Q1", "Lateral", "", (0.0, Q, 0.0), (), (0.5, 2.0)),
                       ct.CargaConcentrada("P1", "Lateral", "", 1.0, (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()))
    ests = cm.estacoes(s, b.id, divisoes=6)
    xs = [(e.x, e.lado) for e in ests]
    assert (1.0, "esq") in xs and (1.0, "dir") in xs and (0.5, "esq") in xs and (2.0, "esq") in xs
    assert xs[0] == (0.0, "esq") and xs[-1] == (L, "dir")
    base = _pilar(s, r, cm.Estacao(b.id, 0.0, "esq"))
    assert base[2] == pytest.approx(13.0, rel=1e-9) and base[3] == pytest.approx(-13.75, rel=1e-9)
    assert _pilar(s, r, cm.Estacao(b.id, 1.0, "esq"))[2] == pytest.approx(12.0, rel=1e-9)
    assert _pilar(s, r, cm.Estacao(b.id, 1.0, "dir"))[2] == pytest.approx(2.0, rel=1e-9)
    # o momento não salta na força concentrada: Mx(1,0) = −2·1,0·0,5 = −1,0 dos dois lados
    for lado in ("esq", "dir"):
        assert _pilar(s, r, cm.Estacao(b.id, 1.0, lado))[3] == pytest.approx(-1.0, rel=1e-9)


def test_esforco_de_pilar_e_acao_na_fundacao():
    """Força de 100 kN para baixo e 5 kN em +X no topo, aplicadas na ponta da barra: na base, N = 100 (compressão),
    Vx = 5 e My = r × F = (0, 0, 3) × (5, 0, 0) → My = +15 (comprime o lado +x)."""
    s, b, r = _balanco(ct.CargaConcentrada("P1", "Lateral", "", L, (5.0, 0.0, -100.0), (0.0, 0.0, 0.0), ()))
    por = {e.estacao: e for e in cm.esforcos_de_pilares(s, r, [C1])}
    base = por["base"]
    # o topo é a seção logo abaixo do nó: a carga em x = L entra (N = 100, Vx = 5, braço nulo)
    assert (por["topo"].N, por["topo"].Vx, por["topo"].My) == pytest.approx((100.0, 5.0, 0.0), abs=1e-9)
    assert por["topo"].cota == pytest.approx(L)
    assert (base.N, base.Vx, base.Vy, base.Mx, base.My, base.T) == pytest.approx((100.0, 5.0, 0.0, 0.0, 15.0, 0.0),
                                                                                 abs=1e-9)
    assert base.origem == "Estructo" and base.combinacao == "C1" and base.estado_limite == "ELU"
    assert base.cota == pytest.approx(0.0) and base.lance == s.no(b.no_j).planta_id
    acao = cm.acoes_na_fundacao(s, r, [C1])["C1"]
    (pid,) = acao
    assert acao[pid].valores() == pytest.approx((base.N, base.Vx, base.Vy, base.Mx, base.My, base.T), abs=1e-9)


def test_envoltoria_com_concomitantes():
    s, b, r = _balanco(ct.CargaBarra("Q1", "Lateral", "", (0.0, Q, 0.0), ()))
    combs = [C1, cm.CombinacaoAnalise("C2", cb.ELU, (("Lateral", -0.5),))]
    (env,) = cm.envoltoria(s, r, combs, [cm.Estacao(b.id, 0.0, "esq")])
    k = cm.COMPONENTES.index
    f = cm.esforcos_na_estacao(s, r["Lateral"], env.estacao)
    comp = max(range(6), key=lambda i: abs(f[i]))          # a maior componente da carga lateral
    a, bb = (f[comp], "C1"), (-0.5 * f[comp], "C2")
    alto, baixo = max(a, bb), min(a, bb)
    assert (env.maximos[comp].valor, env.maximos[comp].combinacao) == (pytest.approx(alto[0]), alto[1])
    assert (env.minimos[comp].valor, env.minimos[comp].combinacao) == (pytest.approx(baixo[0]), baixo[1])
    fator = 1.0 if env.maximos[comp].combinacao == "C1" else -0.5
    assert env.maximos[comp].concomitantes == pytest.approx(tuple(fator * v for v in f), abs=1e-12)
    assert k("Mz") == 5


def test_superposicao_recusa_conjuntos_diferentes():
    s, b, r = _balanco(ct.CargaBarra("Q1", "Lateral", "", (0.0, Q, 0.0), ()))
    outro = replace(r["Lateral"], caso="X", conjunto="ELU_vertical")
    with pytest.raises(ValueError, match="conjuntos de rigidez"):
        cm.combinar({**r, "X": outro}, cm.CombinacaoAnalise("C", cb.ELU, (("Lateral", 1.0), ("X", 1.0))))


def test_viga_da_grelha_em_servico():
    """ELS pela grelha do pavimento (decisão do Eng. Rodrigo de 13/11/2026): QP1 = PP + Permanente + 0,3·Variável sem
    aviso de conjunto; M(0,5) = 5·0,5·3,5/2 = 4,375 na barra de 0 a 1 m e continuidade entre barras."""
    s = _grelha_v1()
    r = cm.resolver_casos(s)
    combs, _ = cm.combinacoes([c.id for c in s.casos], COEF, PSI)
    qp = next(c for c in combs if c.nome == "QP1")
    res = cm.combinar(r, qp)
    assert res.avisos == () and res.conjunto == "grelha"
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert res.deslocamentos[meio][2] == pytest.approx(sum(
        f * r[c].deslocamentos[meio][2] for c, f in qp.parcelas), rel=1e-12)
    vigas = sorted((b for b in s.barras if b.tipo == "grelha_viga"), key=lambda b: s.no(b.no_i).x)
    primeira = vigas[0]
    o = cm.origem_da_barra(s, r["Permanente"], primeira.id)
    assert o.elemento_id == primeira.origem[0].elemento_id and o.comprimento == pytest.approx(1.0)
    c = cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),))
    m = cm.esforcos_combinados(s, r, c, cm.Estacao(primeira.id, 0.5, "esq"))
    # z local para cima e y = z × x = +Y: a parte da frente age na de trás com −M em torno de +y (viga tracionada embaixo)
    assert r["Permanente"].eixos[primeira.id] == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    assert m[cm.COMPONENTES.index("My")] == pytest.approx(-4.375, rel=1e-9)
    for b1, b2 in zip(vigas, vigas[1:]):
        fim = cm.esforcos_combinados(s, r, c, cm.Estacao(b1.id, 1.0, "dir"))
        ini = cm.esforcos_combinados(s, r, c, cm.Estacao(b2.id, 0.0, "esq"))
        assert fim == pytest.approx(ini, abs=1e-9)
    # pórtico: serviço com casos da rigidez de ELU sai com aviso
    elu = replace(r["Permanente"], conjunto="ELU_vertical")
    assert cm.combinar({"Permanente": elu}, replace(c, finalidade=cb.QUASE_PERMANENTE)).avisos


def test_dois_lances_com_ajuste_da_base_e_carga_do_piso():
    """Pilar 20×60 de dois lances (0–3 e 3–6 m), altura da fundação 1,0 m (barra de −1 a 0), base engastada. Carga
    do piso como a transferência põe (concentrada em x = L do lance de baixo): 100 kN para baixo e 5 kN em +X em z = 3;
    no topo, 50 kN para baixo em z = 6. Pela estática do trecho acima de cada seção:
    - topo do lance 1 (z = 3⁻): N = 150, Vx = 5, My = 0;   topo do lance 2 (z = 6⁻): N = 50;
    - intermediária (z = 0, fim da barra de ajuste): My = (0, 0, 3) × (5, 0, 0) → +15;   base (z = −1): My = +20."""
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, cob = ed.pavimentos
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id, altura_fundacao=1.0)
    # D-1552: a regra da base que desce a altura da fundação ficou no critério (o padrão é a do TQS, sem descer)
    proj.criterios.append(Criterio("portico_base_na_altura_fundacao", 1.0, "edifício", ed.id))
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.60
    ed.pilares.append(p)
    s = _engastado(portico.gerar(proj, ed))
    b_ajuste, b1, b2 = sorted((b for b in s.barras), key=lambda b: s.no(b.no_i).z)
    assert s.no(b_ajuste.no_i).z == pytest.approx(-1.0) and s.no(b2.no_j).z == pytest.approx(6.0)
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("P1", "Lateral", b1.id, 3.0, (5.0, 0.0, -100.0), (0.0, 0.0, 0.0), ()),
        ct.CargaConcentrada("P2", "Lateral", b2.id, 3.0, (0.0, 0.0, -50.0), (0.0, 0.0, 0.0), ()))))
    r = cm.resolver_casos(s)
    # D-590: cada lance é o da planta a que chega (0–3 m, do Tipo; 3–6 m, da Cobertura)
    es = {(e.lance, e.estacao): e for e in cm.esforcos_de_pilares(s, r, [C1])}
    assert set(es) == {(tipo.id, "base"), (tipo.id, "intermediaria"), (tipo.id, "topo"), (cob.id, "base"),
                       (cob.id, "topo")}
    def v(e):
        return (e.cota, e.N, e.Vx, e.Vy, e.Mx, e.My, e.T)
    assert v(es[(tipo.id, "base")]) == pytest.approx((-1.0, 150.0, 5.0, 0.0, 0.0, 20.0, 0.0), abs=1e-9)
    assert v(es[(tipo.id, "intermediaria")]) == pytest.approx((0.0, 150.0, 5.0, 0.0, 0.0, 15.0, 0.0), abs=1e-9)
    assert v(es[(tipo.id, "topo")]) == pytest.approx((3.0, 150.0, 5.0, 0.0, 0.0, 0.0, 0.0), abs=1e-9)
    assert v(es[(cob.id, "base")]) == pytest.approx((3.0, 50.0, 0.0, 0.0, 0.0, 0.0, 0.0), abs=1e-9)
    assert v(es[(cob.id, "topo")]) == pytest.approx((6.0, 50.0, 0.0, 0.0, 0.0, 0.0, 0.0), abs=1e-9)
    acao = cm.acoes_na_fundacao(s, r, [C1])["C1"][p.id]
    assert acao.valores() == pytest.approx((150.0, 5.0, 0.0, 0.0, 20.0, 0.0), abs=1e-9)
    # a envoltória vê os dois lados da carga na ponta: em L⁻ do lance 1 sai N = 150, em L⁺ (= Fj) sai 50
    ests = [e for e in cm.estacoes(s, b1.id) if e.x == pytest.approx(3.0)]
    assert [e.lado for e in ests] == ["esq", "dir"]
    n = [cm._pilar_global(cm.esforcos_combinados(s, r, C1, e), r["Lateral"].eixos[b1.id])[0] for e in ests]
    assert n == pytest.approx([150.0, 50.0], abs=1e-9)
    # resultado de outro snapshot é recusado
    with pytest.raises(ValueError, match="outro snapshot"):
        cm.esforcos_na_estacao(replace(s, hash="x"), r["Lateral"], ests[0])


def test_conferir_da_as_mesmas_recusas_e_avisos_que_combinar():
    """PG.2 (28/11/2026): `conferir` devolve o conjunto e os avisos de `combinar` e recusa o mesmo, sem somar."""
    s = _grelha_v1()
    r = cm.resolver_casos(s)
    combs, _ = cm.combinacoes([c.id for c in s.casos], COEF, PSI)
    for c in combs:
        rc = cm.combinar(r, c)
        assert cm.conferir(r, c) == (rc.conjunto, rc.avisos)
    s2, _b, r2 = _balanco(ct.CargaBarra("Q1", "Lateral", "", (0.0, Q, 0.0), ()))
    outro = replace(r2["Lateral"], caso="X", conjunto="ELU_vertical")
    with pytest.raises(ValueError, match="conjuntos de rigidez"):
        cm.conferir({**r2, "X": outro}, cm.CombinacaoAnalise("C", cb.ELU, (("Lateral", 1.0), ("X", 1.0))))
    with pytest.raises(ValueError, match="snapshots diferentes"):
        cm.conferir({**r2, "X": replace(r2["Lateral"], caso="X", hash_snapshot="outro")},
                    cm.CombinacaoAnalise("C", cb.ELU, (("Lateral", 1.0), ("X", 1.0))))


def test_envoltoria_com_parte_das_secundarias_favoravel():
    """Auditoria de 24/12/2026: com duas ou mais variáveis secundárias, uma pode ser desfavorável e a outra favorável
    no mesmo efeito; a favorável sai sozinha (NBR 8681:2003, 5.1.3.1). Oráculo: o máximo de 1,4·(ΣG ou 1,0·ΣG) +
    1,4·(Fq1 + Σ ψ0·Fqj) somando só as parcelas positivas, enumerado aqui sem o gerador. O critério como o TQS
    (`variaveis_sempre`, D-2236) continua sem elas."""
    ventos = ("Vento 0°", "Vento 90°")
    tipos = {"PP": cb.PERMANENTE, "Q1": cb.VARIAVEL, "Q2": cb.VARIAVEL, **{v: cb.VENTO for v in ventos}}
    psi0 = {"Q1": 0.5, "Q2": 0.5, **{v: 0.6 for v in ventos}}
    argumentos = (list(tipos), cb.Coeficientes(), (0.5, 0.4, 0.3), tipos)
    elu = [c for c in cm.combinacoes(*argumentos)[0] if c.finalidade == cb.ELU]
    for pp, q1, q2, v0 in product((-3.0, 2.0), (-10.0, 9.5), (-9.8, 6.0), (-4.0, 9.3)):
        s = {"PP": pp, "Q1": q1, "Q2": q2, "Vento 0°": v0, "Vento 90°": -v0 / 3}
        esperado = -math.inf
        for v in ventos:                                    # um vento por vez
            variaveis = ("Q1", "Q2", v)
            for principal in variaveis:
                q = sum(max(0.0, s[n]) * (1.0 if n == principal else psi0[n]) for n in variaveis)
                esperado = max(esperado, max(1.4 * pp, pp) + 1.4 * q)
        assert max(sum(f * s[n] for n, f in c.parcelas) for c in elu) == pytest.approx(esperado, abs=1e-9)
    como_tqs = [c for c in cm.combinacoes(*argumentos, variaveis_sempre=True)[0] if c.finalidade == cb.ELU]
    # D-3783: a única com variável e sem a outra é a «PERMACID» do TQS, permanentes + a primeira variável
    sem_uma = [dict(c.parcelas) for c in como_tqs if len(c.parcelas) > 1 and not {"Q1", "Q2"} <= {n for n, _f in c.parcelas}]
    assert sem_uma and all(c == {"PP": c["PP"], "Q1": 1.4} for c in sem_uma)
