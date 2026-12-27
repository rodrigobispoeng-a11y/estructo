"""D-4240: a torção do pórtico na verificação dos perfis de aço, com o empenamento.

Oráculos: as soluções fechadas da torção de Vlasov (Timoshenko e Gere, *Theory of Elastic Stability*, cap. 5), o Exemplo 5.1 do AISC Design Guide 9 (Seaburg e Carter, 1997), a
mesa como viga isolada no perfil sem rigidez de Saint-Venant e a estática à mão no galpão."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import torcao_das_outras_pecas as tp
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G, aco
from estructo.aco.secoes import na_altura, secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_verificacao_metalica_met21 import _de, _verificar
from tests.test_vistas_de_trabalho_met20c import W, _galpao

L, A = 6.0, 1.7                                              # m: vão e a = √(E·Cw/G·J)
GJ = 5.0                                                     # kN·m²


def _iguais(_s):
    return GJ * A * A, GJ, 0.0


def _com_torque(onde, t, vao=L, n=40):
    """Estações e T do pórtico (só Saint-Venant) com o torque `t` em `onde`, entre dois garfos."""
    x = np.sort(np.concatenate([np.linspace(0.0, vao, n + 1), [onde, onde]]))
    k = int(np.flatnonzero(np.isclose(x, onde))[-1])
    return x, np.where(np.arange(len(x)) < k, t * (1 - onde / vao), -t * onde / vao)


def _por_padrao(x, t, giros, incertos, propriedades=_iguais):
    """{padrão: (bimomento, T livre, T do empenamento) em cada estação}, com o maior dos dois lados."""
    rs = tp._resposta(np.asarray(x, float), propriedades, giros, incertos)
    return {p: [np.abs(m @ t).max(axis=0) for m in r] for p, r in zip(tp._padroes(len(incertos)), rs, strict=True)}


def _em(x, v, onde):
    return float(v[np.abs(x - onde).argmin()])


def test_torque_no_meio_entre_garfos():
    """Livre para empenar: B = T·a/2·tanh(L/2a). Preso nas pontas: T·a/2·tanh(L/4a), no meio e nas pontas."""
    x, t = _com_torque(L / 2, 3.0)
    r = _por_padrao(x, t, [0.0, L], [0.0, L])
    assert _em(x, r[False, False][0], L / 2) == pytest.approx(3.0 * A / 2 * math.tanh(L / 2 / A), rel=1e-4)
    for onde in (0.0, L / 2, L):
        assert _em(x, r[True, True][0], onde) == pytest.approx(3.0 * A / 2 * math.tanh(L / 4 / A), rel=1e-4)
    # nas pontas presas todo o torque é do empenamento; nas livres, a parte dele é T/2/cosh(L/2a)
    assert _em(x, r[True, True][2], 0.0) == pytest.approx(1.5, rel=1e-3) and _em(x, r[True, True][1], 0.0) == pytest.approx(0.0, abs=1e-9)
    assert _em(x, r[False, False][2], 0.0) == pytest.approx(1.5 / math.cosh(L / 2 / A), rel=1e-3)
    assert _em(x, r[False, False][1], 0.0) == pytest.approx(1.5 * (1 - 1 / math.cosh(L / 2 / A)), rel=1e-3)


def test_torque_repartido():
    """m = 2 kN·m/m entre garfos livres para empenar: B no meio = m·a²·(1 − 1/cosh(L/2a))."""
    x = np.linspace(0.0, L, 41)
    r = _por_padrao(x, 2.0 * (L / 2 - x), [0.0, L], [])
    assert _em(x, r[()][0], L / 2) == pytest.approx(2.0 * A * A * (1 - 1 / math.cosh(L / 2 / A)), rel=1e-4)


def test_torque_fora_do_meio_sem_saint_venant_e_a_viga_biengastada():
    """Com G·J perto de zero e as pontas presas, a mesa é uma viga biengastada: T·a·b²/L² na ponta mais perto, embora o pórtico reparta T por a/L e b/L."""
    x, t = _com_torque(L / 4, 1.0)
    r = _por_padrao(x, t, [0.0, L], [0.0, L], lambda _s: (1.0, 1e-7, 0.0))[True, True]
    assert _em(x, r[0], 0.0) == pytest.approx(L / 4 * (3 * L / 4) ** 2 / L ** 2, rel=1e-3)
    assert _em(x, r[2], 0.0) == pytest.approx(0.75 ** 2 * 1.5, rel=1e-3)          # V = b²·(3a + b)/L³


def test_balanco_com_torque_na_ponta():
    """O empenamento preso no engaste e livre na ponta: B = T·a·tanh(L/a), e a ponta só com torque leva T inteiro."""
    x = np.linspace(0.0, L, 21)
    r = _por_padrao(x, np.full(21, 2.0), [0.0], [0.0])[True,]
    assert _em(x, r[0], 0.0) == pytest.approx(2.0 * A * math.tanh(L / A), rel=1e-4) and _em(x, r[0], L) == pytest.approx(0.0, abs=1e-9)


def test_altura_variavel_a_mesa_como_balanco():
    """I de 0,8 m no engaste a 0,3 m na ponta, sem Saint-Venant: na ponta cada mesa leva T/h da ponta e trabalha em balanço; B no engaste = T·L·h0/h1."""
    h0, h1 = 0.8, 0.3

    def h(s):
        return h0 + (h1 - h0) * s / L
    x = np.linspace(0.0, L, 41)
    r = _por_padrao(x, np.full(41, 1.0), [0.0], [0.0], lambda s: (1e3 * h(s) ** 2, 1e-6, (h1 - h0) / L / h(s)))[True,]
    assert _em(x, r[0], 0.0) == pytest.approx(L * h0 / h1, rel=2e-3)
    assert _em(x, r[0], L / 2) == pytest.approx(L / 2 * h(L / 2) / h1, rel=2e-3)


def test_design_guide_9_exemplo_5_1():
    """W10 × 49, 15 ft entre garfos livres para empenar, 15 kip no meio a 6 in do centro de torção: 40,4 ksi, com 12,4 ksi da flexão. Perfil do AISC: J = 1,39 in⁴,
    Cw = 2070 in⁶, d = 9,98, bf = 10,0, tf = 0,560 e tw = 0,340 in."""
    pol, kip, ksi = 0.0254, 4.4482, 6.8948
    s = replace(secao("W 250 × 73,0"), h=9.98 * pol, b=10.0 * pol, tf=0.560 * pol, tw=0.340 * pol, j=1.39 * pol ** 4, cw=2070 * pol ** 6)
    x, t = _com_torque(90 * pol, 15 * kip * 6 * pol, 180 * pol)
    r = _por_padrao(x, t, [0.0, 180 * pol], [], lambda _s: (1e3 * E * s.cw, 1e3 * G * s.j, 0.0))[()]
    assert _em(x, r[0], 90 * pol) * tp.Tensoes.de([s]).bimomento / ksi == pytest.approx(40.4 - 12.4, rel=0.02)


def test_apoio_no_meio_da_barra_continua():
    """Dois vãos com o mesmo torque no meio de cada um: por simetria o empenamento no apoio do meio é nulo, e cada vão é o de uma ponta livre e outra presa."""
    x1, t1 = _com_torque(L / 2, 1.0)
    x, t = np.concatenate([x1, x1 + L]), np.concatenate([t1, -t1[::-1]])
    dois = _por_padrao(x, t, [0.0, L, 2 * L], [0.0, L, 2 * L])
    um = _por_padrao(x1, t1, [0.0, L], [0.0, L])
    for preso in (False, True):
        assert dois[False, preso, False][0][:len(x1)] == pytest.approx(um[False, True][0], abs=1e-6)


def test_muitos_apoios_as_janelas_dao_o_mesmo_que_todas_as_combinacoes(monkeypatch):
    vaos = 7
    x = np.sort(np.concatenate([np.linspace(0.0, vaos * L, vaos * 8 + 1), *([[(q + 0.5) * L] for q in range(vaos)])]))
    t = np.where((x / L) % 1.0 < 0.5, 0.5, -0.5) * (1 + 0.3 * np.floor(x / L))
    apoios = [q * L for q in range(vaos + 1)]

    def pior():
        return np.max([np.abs(m[0] @ t).max(axis=0) for m in tp._resposta(x, _iguais, apoios, apoios)], axis=0)
    janelas = pior()
    monkeypatch.setattr(tp, "JUNTOS", 20)
    todas = pior()
    assert (janelas <= todas * (1 + 1e-9) + 1e-12).all() and janelas == pytest.approx(todas, rel=0.02)


# --- no edifício ------------------------------------------------------------------------------------------------------
def _marquise(carga, perfil=W, **k):
    """O balanço de 2 m preso de lado no meio da viga de 6 m entre dois pilares."""
    p, e = _galpao()
    viga = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=perfil, **k)
    _barra(e, (3.0, 0.0, 2.0), (3.0, 2.0, 2.0), carga_variavel=carga)
    r = _verificar(p, e)
    return next(q for q in _de(r, viga) if q.verificado), r


def _torcao(q):
    return next((v for v in q.verificacoes if v.nome == ve.TORCAO), None)


def _passos(v):
    return {p.simbolo: p.valor for p in v.passos}


def _a_do_w():
    s = secao(W)
    return math.sqrt(E * s.cw / (G * s.j))


def test_viga_com_balanco_de_lado_no_meio():
    """T = metade de 1,5·10·2²/2 mais o peso do balanço. No meio governa a ponta livre para empenar; a tensão é B·ω/Cw, com ω = (h − tf)·b/4."""
    q, r = _marquise(10.0, funcao="Escora")
    v, s, a = _torcao(q), secao(W), _a_do_w()
    t = (1.5 * 10.0 + 1.25 * 77.0 * s.area) * 2.0 ** 2 / 2 / 2
    bim = 2 * t * a / 2 * math.tanh(3.0 / a)
    p = _passos(v)
    assert v.x == pytest.approx(3.0, abs=0.05) and p["TSd"] == pytest.approx(t, rel=0.01) and p["bimomento"] == pytest.approx(bim, rel=0.01)
    sigma = bim * (s.h - s.tf) * s.b / 4 / s.cw / 1e3
    assert p["σ do bimomento"] == pytest.approx(sigma, rel=0.01)
    outras = p["Σ das outras tensões normais"]
    assert v.aproveitamento == pytest.approx(outras + sigma / p["σ resistente"] / (1 - min(outras, 0.95)), rel=1e-6)
    assert not q.ok and not any(texto.startswith("Torção fora") for texto in (*q.avisos, *r.avisos))


def test_ponta_rotulada_nao_prende_o_empenamento_e_a_ligacao_e_avisada():
    preso, _r = _marquise(1.0, funcao="Escora")
    solto, _r = _marquise(1.0, funcao="Escora", articulada_inicio=True, articulada_fim=True)
    assert any("precisa segurar o giro" in texto for texto in solto.avisos) and not any("precisa segurar o giro" in texto for texto in preso.avisos)
    # o bimomento do meio é o mesmo, o da ponta livre
    a, s = _a_do_w(), secao(W)
    t = (1.5 * 1.0 + 1.25 * 77.0 * s.area) * 2.0
    for q in (preso, solto):
        v = _torcao(q)
        assert _passos(v)["bimomento"] == pytest.approx(t * a / 2 * math.tanh(3.0 / a), rel=0.01)


@pytest.mark.parametrize("funcao", ["Barra", "Viga", "Escora", "Montante", "Banzo superior"])
def test_a_viga_fica_com_a_conta_dela_e_as_duas_dao_o_mesmo(funcao):
    """A D-4166 resolve a mesma equação por outro método: os esforços coincidem, e cada peça usa uma conta só."""
    p, e = _galpao()
    barra = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), funcao=funcao)
    _barra(e, (3.0, 0.0, 2.0), (3.0, 2.0, 2.0), carga_variavel=1.0)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k, = v.da_peca(barra.id)
    minha, da_viga = v._das_outras.esforcos(k, v.pecas[k]), v.torcao(k)
    assert (da_viga is not None) == (funcao in ("Barra", "Viga")) == (v._torcao(k, v.pecas[k]) is None)
    if da_viga is not None:
        for a, b in zip(minha, da_viga):
            assert a.max() == pytest.approx(b.max(), rel=0.01)


def test_carga_no_eixo_nao_ganha_linha():
    p, e = _galpao()
    viga = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), carga_variavel=10.0)
    assert all(_torcao(q) is None for q in _de(_verificar(p, e), viga))


def test_tubo_com_a_torcao_do_portico():
    """5.5.2.2 com TRd de 5.5.2.1; T é o da estática."""
    tubo = "TQ 80 × 2,00"
    q, _r = _marquise(1.0, perfil=tubo)
    t = (1.5 + 1.25 * 77.0 * secao(W).area) * 2.0 / 2
    v = _torcao(q)
    p = _passos(v)
    assert v.item == "5.5.2.2" and p["TSd"] == pytest.approx(t, rel=0.02)
    assert v.aproveitamento == pytest.approx(p["Nsd/Nrd"] + p["ΣMsd/Mrd"] + (p["ΣVsd/Vrd"] + p["TSd"] / p["TRd"]) ** 2, rel=1e-6)


def test_caixao_como_tubo_e_a_solda_pela_formula_de_bredt():
    """2U 150 × 50 × 3,00: q = T/(2·Am), com Am = 14,7 × 9,7 cm; na peça que gasta mais de 20 % de TRd vale 5.5.2.2."""
    q, _r = _marquise(4.0, perfil="2U 150 × 50 × 3,00")
    v, t = _torcao(q), (1.5 * 4.0 + 1.25 * 77.0 * secao(W).area) * 2.0 / 2
    assert v.item == "5.5.2.2" and _passos(v)["TSd"] == pytest.approx(t, rel=0.02)
    texto, = (a for a in q.avisos if "solda" in a)
    assert float(texto.split("torção: ")[1].split()[0].replace(",", ".")) == pytest.approx(t / (2 * 0.147 * 0.097) / 100, rel=0.03)


def test_caixao_abaixo_dos_20_por_cento_tambem_pede_solda_continua():
    """5.5.2.2 dispensa a torção na interação, não a solda que fecha a seção."""
    q, _r = _marquise(1.0, perfil="2U 150 × 50 × 3,00")
    assert _torcao(q) is None and [("contínua" in a) for a in q.avisos if "solda" in a] == [True]


def _da_viga_com_lateral(repeticoes, x=3.0, carga=0.65):
    """V1 do mezanino, de 12 m sobre três pilares e mais 2 m se `x` passar do último, com uma barra de 2 m presa de lado em `x`."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes = repeticoes
    v1, z = e.pavimentos[1].vigas[0], e.pavimentos[1].cota
    if x > 12.0:
        v1.pontos.append((14.0, 0.0))
    _barra(e, (x, 0.0, z), (x, 2.0, z), carga_variavel=carga)
    return sorted((q.nome, round(_torcao(q).aproveitamento, 4)) for q in _de(_verificar(p, e), v1) if _torcao(q))


def test_o_bimomento_passa_ao_vao_vizinho_sem_torcao():
    """A viga contínua: no apoio do meio o empenamento de um vão passa ao outro, mesmo com T perto de zero nele."""
    assert {n.split(" vão ")[-1] for n, _v in _da_viga_com_lateral(1)} >= {"1", "2"}


def test_pavimento_repetido_da_a_mesma_torcao():
    """Com a mesma viga em dois andares, a torção de cada um não se soma à do outro nem alonga a barra."""
    um, dois = (max(v for _n, v in _da_viga_com_lateral(k, x=14.0)) for k in (1, 2))
    assert dois == pytest.approx(um, rel=0.02)


def test_pavimento_repetido_cada_andar_e_uma_viga():
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    e.pavimentos[1].repeticoes = 2
    portico = pdm.portico_resolvido(p, e)
    v = ve.Verificador(p, e, portico)
    ks = v.da_peca(v1.id)
    assert len(ks) == 4 and all(v._das_outras._linha(k).comprimento == pytest.approx(12.0, abs=0.01) for k in ks)
    assert all(len(v._das_outras._linha(k).pecas) == 2 for k in ks)


def test_viga_em_dois_perfis_vale_o_limite():
    """A mesma barra lançada em L: |B| = a·T*, com T* a torção inteira numa ponta só."""
    class J:
        emendadas, linhas, apoiados, em_pe = ["V"], {}, set(), set()
        xyz = {"a": (0.0, 0.0, 0.0), "b": (6.0, 0.0, 0.0)}

        def direcao(self, _b):
            return 1.0, 0.0, 0.0
    from types import SimpleNamespace as N
    peca = N(elemento=N(id="v", nome="V"), tipo="Viga", perfil=W, barras=[N(no_i="a", no_j="b", origem=[N(ocorrencia=1)])], x=[0.0, 6.0], L=6.0)
    x, t = _com_torque(3.0, 1.0)
    d = tp.DasOutras(J(), [peca], lambda _k: x, lambda _k: t[None], None)
    bim, livre, empena = d.esforcos(0, peca)
    assert d.limite(0) and bim.max() == pytest.approx(_a_do_w()) and livre.max() == pytest.approx(1.0) and empena.max() == pytest.approx(2.0)


# --- a soma -----------------------------------------------------------------------------------------------------------
def _uma(perfil, forma, normais=0.0, cortes=0.0, plastica=None, **partes):
    s, a = secao(perfil), aco("ASTM A572 Gr. 50")
    um = np.ones((1, 1))
    q = tp.Tensoes.so_livre(s) if forma == "L" else tp.Tensoes.de([s])
    e = [um * partes.get(nome, 0.0) for nome in ("bimomento", "livre", "empenada")]
    return float(tp.somar(q, *e, a.fy / 1.10, 0.60 * a.fy / 1.10, um * (normais if plastica is None else plastica), um * normais, um * cortes)[0, 0])


def _bimomento_de(razao):
    s = secao(W)
    return razao * 345.0 / 1.10 * 1e3 * s.cw / ((s.h - s.tf) * s.b / 4)


def test_soma_a_mao():
    """0,6 + 0,16/(1 − 0,6) = 1; abaixo de 1 % não entra; até 5 % a flexão fica com a resistência dela, e acima com a tensão elástica."""
    assert _uma(W, "I", 0.6, bimomento=_bimomento_de(0.16)) == pytest.approx(1.0)
    assert _uma(W, "I", 0.6, bimomento=_bimomento_de(0.009)) == 0.0
    assert _uma(W, "I", 0.6, plastica=0.5, bimomento=_bimomento_de(0.04)) == pytest.approx(0.5 + 0.04 / 0.5)
    assert _uma(W, "I", 0.6, plastica=0.5, bimomento=_bimomento_de(0.08)) == pytest.approx(0.6 + 0.08 / 0.4)


def test_cantoneira_so_com_o_cisalhamento():
    """τ = T·t/J, com J = (2b − t)·t³/3, contra 0,60·fy/1,10."""
    nome = 'L 2.1/2" × 1/4"'
    s, b, t = secao(nome), 0.0635, 0.00635
    por_kn_m = 1e-3 / ((2 * b - t) * t * t / 3) / (0.60 * 345.0 / 1.10)
    assert s.tw == pytest.approx(t, rel=0.01)
    assert _uma(nome, "L", cortes=0.2, livre=0.1) == pytest.approx(0.2 + 0.1 * por_kn_m, rel=0.02)


def test_altura_variavel_no_edificio():
    """A viga de altura variável com o balanço de lado: T é o da estática, e o bimomento fica entre os das duas alturas constantes, livre para empenar."""
    nome = pf.nome_variavel(400.0, 200.0, 150.0, 6.3, 9.5)
    q, _r = _marquise(1.0, perfil=nome, articulada_inicio=True, articulada_fim=True)
    v = _torcao(q)
    p, t = _passos(v), (1.5 * 1.0 + 1.25 * 77.0 * secao(W).area) * 2.0

    def de(altura):
        s = na_altura(nome, 0.0 if altura == 400.0 else 1.0)
        a = math.sqrt(E * s.cw / (G * s.j))
        return t * a / 2 * math.tanh(3.0 / a)
    assert de(200.0) * 0.9 < p["bimomento"] < de(400.0) * 1.1
