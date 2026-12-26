"""MET.12: parafusos, soldas e contato na análise por elementos finitos. Oráculos: equilíbrio e contas à mão nos ligadores, e uma ligação de
chapa de topo calculada num programa comercial de ligações (NBR 8800:2024, 25/12/2026), com os valores impressos por ele."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.mef import ligadores as lg

S275, A572 = lm.Aco("S275", 275.0, 430.0), lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)


def _um_ligador(lei: lg.Lei) -> lg._Lote:
    """Nó 0 preso à chapa A e nó 1 à chapa B, sem braço, nos eixos globais."""
    L = lg.Ligadores()
    p = [lg.Ponto(np.array([[k]]), np.array([[1.0]]), np.zeros(3)) for k in (0, 1)]
    L.novo(p[0], p[1], np.eye(3), lei)
    return L.fechar().lotes[0]


def _abrir(lote, *d):
    u = np.zeros(12)
    u[6:9] = d
    f, k = lote.avaliar(u, True)
    return f[0, 6:9], k[0]


def test_contato_so_comprime_e_haste_so_traciona():
    contato, haste = _um_ligador(lg.Lei(0.0, 1e6, 0.0)), _um_ligador(lg.Lei(1e5, 0.0, 0.0, fy_abre=50.0))
    assert _abrir(contato, 1e-3, 0, 0)[0][0] == 0 and _abrir(contato, -1e-3, 0, 0)[0][0] == pytest.approx(-1000)
    assert _abrir(haste, -1e-3, 0, 0)[0][0] == 0 and _abrir(haste, 1e-4, 0, 0)[0][0] == pytest.approx(10)
    # patamar: 50 kN em 0,5 mm; mais 0,5 mm com 1/1000 da rigidez em série somam 0,05 kN; ao aliviar volta pela reta elástica
    assert _abrir(haste, 1e-3, 0, 0)[0][0] == pytest.approx(50.05, abs=0.001)
    haste.aceitar()
    assert _abrir(haste, 0.8e-3, 0, 0)[0][0] == pytest.approx(30.05, abs=0.001)
    assert _abrir(haste, 0.4e-3, 0, 0)[0][0] == 0


def test_corte_escoa_na_resultante_e_a_tangente_e_a_derivada():
    lote = _um_ligador(lg.Lei(0.0, 0.0, 1e5, fy_corte=30.0))
    f, k = _abrir(lote, 0, 3e-3, 4e-3)
    assert f[1] / f[2] == pytest.approx(0.75) and np.hypot(f[1], f[2]) == pytest.approx(30 + 0.1 * (5 - 0.3) / 1.001, abs=1e-3)
    u = np.zeros(12)
    u[7:9] = 3e-3, 4e-3
    for j in (7, 8):
        d = np.eye(12)[j] * 1e-8
        assert k[:, j] == pytest.approx((lote.avaliar(u + d, False)[0][0] - lote.avaliar(u - d, False)[0][0]) / 2e-8, rel=1e-5, abs=1e-2)


def _topo_de_referencia() -> lm.Ligacao:
    """IPE 300 em HE 200 B, S275, chapa de 170 × 322 × 12 mm, seis M16 6.8; Vz = −10 kN e My = 25 kN·m na face do pilar."""
    p = lt.Parametros(tipo=lt.TOPO, viga=lt.Barra("V1", se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015), S275),
                      pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275, t_chapa=12, sobra_sup=12, solda_mesa=4.5,
                      solda_alma=4, fw=427.62, furos=lt.Furacao(16, "6.8", 2, [(y, z) for z in (-100, 0, 100) for y in (-50, 50)]),
                      casos={"LC1": (0, 0, -10, 0, 25, 0)})
    g = lt.montar(p)
    g.e = 210000.0
    return g


def test_chapa_de_topo_como_o_programa_de_referencia():
    r = lm.calcular(_topo_de_referencia())
    c = r.casos[0]
    assert c.fator == 1.0 and r.ok
    assert np.abs(c.reacoes[:, :3].sum(axis=0) - [0, 0, 10]).max() < 1e-3
    # tração de cada fila (kN): 2,8, 17,4 e 51,2 no programa
    t = [c.parafusos[f"P{k}"].tracao for k in range(1, 7)]
    assert t[4:] == pytest.approx([50.72, 51.73], rel=0.02)
    assert t[2:4] == pytest.approx([17.54, 17.17], rel=0.12)
    assert t[:2] == pytest.approx([2.50, 3.09], abs=0.6)
    assert c.contato == pytest.approx(sum(t), rel=0.02)                     # sem força normal na viga
    a = {v.elemento: v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete"}
    assert a["alma, esquerda"] == pytest.approx(0.3296, abs=0.03)
    assert a["alma, esquerda"] == pytest.approx(a["alma, direita"], rel=1e-6)          # um tirante só, dividido entre os dois cordões
    assert a["mesa inferior, por fora"] == pytest.approx(0.9218, rel=0.05)              # governa
    assert a["mesa superior, por fora"] == pytest.approx(0.1503, abs=0.03)
    assert a["mesa superior, por dentro, direita"] == pytest.approx(0.1836, abs=0.05)
    assert c.soldas["mesa inferior, por fora"].trecho == pytest.approx(60)
    assert 1e3 * np.linalg.norm(c.u[:, :3], axis=1).max() == pytest.approx(1.3, abs=0.08)
    assert 0 < c.deformacao.max() < 0.01
    # rigidez (D-3230): os limites são os do programa, com EI/L de 5 m; a daqui sai 2 % maior, e a inicial, 3 %
    q = c.rigidez[0]
    assert [x.plano for x in c.rigidez] == ["XZ"] and q.classe == "Semirrígida"
    assert (q.rigida, q.rotulada) == pytest.approx((83989.36, 1679.79), rel=1e-5)
    assert q.sj == pytest.approx(12525.40, rel=0.04) and q.sj < q.sj_ini == pytest.approx(12598.68, rel=0.05)
    assert [m for _, m in q.curva] == pytest.approx([0, 5, 12.5, 18.75, 25], abs=1e-6)
    # as etapas da animação: em equilíbrio com cada parcela da carga e, na última, o próprio resultado
    assert [e.fator for e in c.etapas] == pytest.approx([0.2, 0.5, 0.75, 1.0])
    fim, meio, zero = c.na_carga(1.0), c.na_carga(0.35), c.na_carga(0.0)
    assert fim.u == pytest.approx(c.u, abs=1e-12) and fim.von_mises == pytest.approx(c.von_mises) and fim.deformacao == pytest.approx(c.deformacao)
    assert fim.tracoes == pytest.approx({k: b.tracao for k, b in c.parafusos.items()})
    assert meio.u == pytest.approx((c.etapas[0].u + c.etapas[1].u) / 2) and not zero.u.any() and set(zero.tracoes.values()) == {0.0}
    # flambagem (D-3231): o primeiro fator é 67,3 no programa; o daqui é menor, a favor da segurança
    assert [m.fator for m in c.flambagem] == sorted(m.fator for m in c.flambagem) and 0.78 * 67.3 < c.flambagem[0].fator < 67.3


@pytest.mark.lento
def test_malha_fina_acha_o_contato():
    """Malha de 20 mm: o contato pede mais de 16 iterações, e dividir a carga não ajuda. A solda que governa chega a 1 % do programa."""
    g = _topo_de_referencia()
    g.elemento = 0.020
    r = lm.calcular(g)
    assert r.casos[0].fator == 1.0
    f = r.casos[0].soldas["mesa inferior, por fora"]
    assert lm.lig.filete(f.forca, f.trecho, 4.5, f.teta, 427.62).aproveitamento == pytest.approx(0.9218, rel=0.02)


def _topo_com_viga_girada() -> lm.Ligacao:
    """O segundo caso do programa: a mesma ligação com a viga a 7,9° na planta e 1,1° para baixo, a chapa de 172,28 × 322 mm centrada nela e os
    dois parafusos de baixo a −10 e −5 mm. Ângulos, comprimentos dos cordões e furos saem do relatório; o lado do giro, da figura."""
    g, face, t, h2 = _topo_de_referencia(), 0.1, 0.012, (0.300 - 0.0107) / 2
    giro, queda = np.radians((7.9, 1.1))
    d = np.array([np.cos(giro) * np.cos(queda), np.sin(giro) * np.cos(queda), -np.sin(queda)])
    z = np.array([0, 0, 1.0]) - d * -np.sin(queda)
    z /= np.linalg.norm(z)
    y = np.cross(z, d)
    no = np.array([face, face * np.tan(giro), 0.0])
    ponta = no + d * t / d[0]
    corte = lambda v: ponta + v - d * v[0] / d[0]  # noqa: E731                               # no plano da face da chapa
    faixa = lambda p, q: [corte(p), corte(q), ponta + 0.33 * d + q, ponta + 0.33 * d + p]  # noqa: E731
    yc = ponta[1]
    g.pecas = g.pecas[:3] + [
        lm.Peca("V1 mesa superior", [faixa(h2 * z, h2 * z + m * 0.075 * y) for m in (1, -1)], 0.0107, S275, lm.PERFIL, "V1"),
        lm.Peca("V1 mesa inferior", [faixa(-h2 * z, -h2 * z + m * 0.075 * y) for m in (1, -1)], 0.0107, S275, lm.PERFIL, "V1"),
        lm.Peca("V1 alma", [faixa(-h2 * z, h2 * z)], 0.0071, S275, lm.PERFIL, "V1"),
        lm.Peca("Chapa de topo", [[(face + t / 2, yc + a * 0.08614, b) for a, b in ((-1, -0.16), (1, -0.16), (1, 0.162), (-1, 0.162))]], t, S275)]
    ys = {"por fora": (-0.075, 0.075), "por dentro, esquerda": (-0.01855, -0.075), "por dentro, direita": (0.01855, 0.075)}
    for s in g.soldas:
        if s.nome.startswith("mesa"):
            mesa, onde = s.nome.split(", ", 1)
            k = 1 if "superior" in mesa else -1
            s.a, s.b = (corte(k * h2 * z + v * y) for v in ys[onde])
            s.lado = (k if onde == "por fora" else -k) * z
        else:
            s.a, s.b, s.lado = corte(-0.1243 * z), corte(0.1243 * z), (1 if "direita" in s.nome else -1) * y
    for b, dy in zip(g.parafusos, (-0.010, -0.005, 0, 0, 0, 0)):
        b.centro = b.centro + [0, yc + dy, 0]
    g.extremos[-1] = lm.Extremo("V1", ponta + 0.33 * d, np.array([d, y, z]), aplicacao=no, esforcos=g.extremos[-1].esforcos)
    return g


def test_viga_girada_como_o_programa_de_referencia():
    """Independente nos parafusos e na distribuição entre mesas e alma. A divisão igual entre os cordões da alma e os 60 mm saíram também deste
    relatório (D-3053): neles o caso não prova nada de novo."""
    r = lm.calcular(_topo_com_viga_girada())
    c = r.casos[0]
    assert c.fator == 1.0
    t, v = ([getattr(c.parafusos[f"P{k}"], q) for k in range(1, 7)] for q in ("tracao", "corte"))
    assert t[4:] == pytest.approx([57.03, 51.68], rel=0.03)
    assert t[2] == pytest.approx(18.14, rel=0.10)                                            # o 4 sai 18,6 contra 13,5 kN (D-3053)
    assert v == pytest.approx([6.15, 8.07, 1.18, 4.71, 6.39, 8.59], abs=0.75)
    f = {k: s.forca for k, s in c.soldas.items()}
    assert f["alma, esquerda"] == f["alma, direita"] == pytest.approx(25.29, rel=0.08)
    assert f["mesa superior, por fora"] == pytest.approx(10.65, rel=0.08)
    assert f["mesa superior, por dentro, esquerda"] == pytest.approx(11.24, rel=0.08)
    ref = {"mesa superior, por fora": 78.5, "mesa superior, por dentro, esquerda": 77.1, "mesa superior, por dentro, direita": 83.4, "alma, esquerda": 89.4,
           "mesa inferior, por fora": 81.6, "mesa inferior, por dentro, esquerda": 86.3, "mesa inferior, por dentro, direita": 74.3}
    direcao = lambda teta: 1 + 0.5 * np.sin(np.radians(teta)) ** 1.5  # noqa: E731           # o que o ângulo muda na resistência
    for k, teta in ref.items():
        assert direcao(c.soldas[k].teta) == pytest.approx(direcao(teta), rel=0.02), k
    assert c.rigidez[0].sj == pytest.approx(9953.81, rel=0.04) and c.rigidez[0].sj_ini == pytest.approx(10163.08, rel=0.05)
    assert 0.78 * 66.3 < c.flambagem[0].fator < 66.3
    # a mesa comprimida soma o mesmo, mais concentrada na alma: por fora fica a favor da segurança (70,3 contra 53,1 kN)
    soma = sum(f[k] for k in f if k.startswith("mesa inferior"))
    assert soma == pytest.approx(53.10 + 24.91 + 16.17, rel=0.10) and f["mesa inferior, por fora"] > 53.10


def test_chapa_simples_em_equilibrio():
    """Vz = −60 kN na face do pilar: os três parafusos levam a reação e o momento 60·0,05 m do braço (furos a 50 mm da face)."""
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
    p = lt.Parametros(tipo=lt.CHAPA_SIMPLES, viga=v, pilar=lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572), t_chapa=8,
                      altura_chapa=210, largura_chapa=90, furos=lt.Furacao(19.05, posicoes=[(50, -70), (50, 0), (50, 70)]), casos={"A": (0, 0, -60, 0, 0, 0)})
    r = lm.calcular(lt.montar(p))
    c = r.casos[0]
    assert np.abs(c.reacoes[:, :3].sum(axis=0) - [0, 0, 60]).max() < 1e-3
    b = [c.parafusos[f"P{k}"].corte for k in (1, 2, 3)]
    assert b[1] == pytest.approx(20, abs=1.0) and b[0] == pytest.approx(b[2], rel=0.02)          # o do meio só leva a vertical
    assert b[0] == pytest.approx(np.hypot(20, 60 * 0.05 / 0.140), rel=0.02)
    assert r.maximos()["Parafusos"].conferencia.unidade != "mm"


def _te(t: float, forca: float) -> lm.Ligacao:
    """Mesa de 200 × 100 × t mm, presa por dois M20 8.8 a ±50 mm da alma de 10 mm, numa base grossa; a alma puxada com `forca` kN."""
    A, X, Y, Z = lm.Aco("A", 275.0, 430.0), *np.eye(3)
    ret = lambda o, u, v: np.array([o, o + u, o + u + v, o + v])  # noqa: E731
    base, mesa = 0.030, t / 1000
    g = lm.Ligacao(casos=["A"], elemento=0.012)
    metades = lambda z: [ret(np.array([0, -0.05, z]), k * 0.1 * X, 0.1 * Y) for k in (1, -1)]  # noqa: E731
    g.pecas = [lm.Peca("Base", [ret(np.array([-0.1, -0.05, 0.0]), 0.2 * X, 0.1 * Y)], base, A, barra="B"),
               lm.Peca("Mesa", metades((base + mesa) / 2), mesa, A, barra="T"),
               lm.Peca("Alma", [ret(np.array([0, -0.05, (base + mesa) / 2]), 0.1 * Y, 0.12 * Z)], 0.010, A, barra="T")]
    g.contatos = [("Base", "Mesa")]
    g.parafusos = [lm.Parafuso(f"P{k}", np.array([x, 0, 0]), Z, ("Base", "Mesa"), 20.0, "8.8", 2.0) for k, x in ((1, 0.05), (2, -0.05))]
    eixos = np.array([Z, Y, -X])
    g.extremos = [lm.Extremo("B", np.array([s * 0.1, 0, 0]), np.array([s * X, Y, s * Z]), True) for s in (1, -1)]
    g.extremos.append(lm.Extremo("T", np.array([0, 0, (base + mesa) / 2 + 0.12]), eixos, esforcos={"A": (forca, 0, 0, 0, 0, 0)}))
    return g


@pytest.mark.parametrize("t, forca", [(25.0, 200.0), (10.0, 400.0)])
def test_efeito_de_alavanca_no_te(t, forca):
    """Dois parafusos a m = 45 mm da face da alma e n = 50 mm da borda. Mesa grossa: quase sem alavanca, cada parafuso leva F/2. Mesa fina:
    colapso com a mesa plastificada na alma e na linha dos furos (EN 1993-1-8, 6.2.4, modo 1), F = 4·Mpl/m; a cabeça afasta a segunda
    charneira para a borda dela e o encruamento soma pouco, então o limite fica entre 4·Mpl/m e o do modo 1 com a cabeça (método 2)."""
    r = lm.calcular(_te(t, forca)).casos[0]
    T = r.parafusos["P1"].tracao + r.parafusos["P2"].tracao
    if t == 25.0:
        assert r.fator == 1.0 and forca <= T + 1e-6 < 1.15 * forca
        return
    F = r.fator * forca
    m, n, mpl = 45.0, 50.0, 100 * t * t / 4 * 275 / 1.1 / 1e3                    # kN·mm
    ew = 0.75 * 20 / 2
    assert 4 * mpl / m < F < 1.02 * (8 * n - 2 * ew) * mpl / (2 * m * n - ew * (m + n))          # 55,6 e 63,5 kN
    assert T > 1.2 * F
    assert T == pytest.approx(F + r.contato, rel=0.01)


def _emenda(tipo: str) -> lm.Resultado:
    grupo = lambda ys, zs: [(y, z) for z in zs for y in ys]  # noqa: E731
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
    if tipo == lt.EMENDA_TOPO:
        p = lt.Parametros(tipo=tipo, viga=v, t_chapa=50, furos=lt.Furacao(20, posicoes=grupo((-50, 50), (-100, 0, 100))), casos={"A": (0, 0, -30, 0, 50, 0)})
    else:
        p = lt.Parametros(tipo=tipo, viga=v, t_chapa=6.3, t_tala=12.5, altura_chapa=140, furos=lt.Furacao(16, posicoes=grupo((40,), (-45, 45))),
                          furos_mesa=lt.Furacao(16, posicoes=[(x, y) for x in (40, 90) for y in (-45, 45)]), casos={"A": (0, 0, 0, 0, 50, 0)}, elemento=50)
    return lm.calcular(lt.montar(p))


def test_emenda_com_chapas_de_topo_em_equilibrio():
    """Chapas de 50 mm, para não haver alavanca (com ela há contato também em cima). Sem força normal, a soma das trações é a
    compressão no contato; com o centro de compressão junto da mesa de baixo (z ≈ −150 mm), as trações vezes o braço dão os 50 kN·m."""
    r = _emenda(lt.EMENDA_TOPO)
    c = r.casos[0]
    t = {b.nome: (c.parafusos[b.nome].tracao, b.centro[2]) for b in r.ligacao.parafusos}
    soma = sum(x for x, _ in t.values())
    assert c.fator == 1.0 and soma == pytest.approx(c.contato, rel=0.01)
    centro = (sum(x * z for x, z in t.values()) - 50) / soma
    assert -0.165 < centro < -0.135
    # entre a chapa rígida (trações proporcionais aos braços de 50, 150 e 250 mm: 71 kN) e tudo na fila de cima (100 kN)
    assert 50 * 0.25 / (2 * (0.05 ** 2 + 0.15 ** 2 + 0.25 ** 2)) < max(t.values())[0] < 50 / 0.25 / 2


def test_emenda_com_talas_em_equilibrio():
    """Momento puro de 50 kN·m: cada tala leva cerca de M/(h − tf) menos a parte da alma, em quatro parafusos iguais."""
    r = _emenda(lt.EMENDA_TALAS)
    c = r.casos[0]
    assert c.fator == 1.0 and np.abs(c.reacoes[:, :3].sum(axis=0)).max() < 1e-3
    mesa = {b.nome: c.parafusos[b.nome].corte for b in r.ligacao.parafusos if b.nome[0] == "M"}
    assert len(mesa) == 16 and max(mesa.values()) < 1.05 * min(mesa.values())
    forca = sum(mesa.values()) / 4                                                            # média das quatro ligações tala-mesa
    assert 0.90 * 50 / 0.310 < forca < 1.0 * 50 / 0.3003


def test_enrijecedor_alivia_a_alma_do_pilar():
    g = _topo_de_referencia()
    p = lt.Parametros(tipo=lt.SOLDADA, viga=lt.Barra("V1", se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015), S275),
                      pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), casos={"A": (30, 5, -20, 0.2, 60, 5)}, elemento=50, cantos_vivos=True)
    eps = []
    for p.enrijecedores in (0.0, 9.5):
        r = lm.calcular(lt.montar(p))
        c = r.casos[0]
        assert np.abs(c.reacoes[:, :3].sum(axis=0) + [30, 5, -20]).max() < 1e-3
        face = np.array([0.1, 0, 0])
        assert np.abs((np.cross(r.nos - face, c.reacoes[:, :3]) + c.reacoes[:, 3:]).sum(axis=0) + [0.2, 60, 5]).max() < 1e-3
        k = [q.nome for q in g.pecas].index("P1 alma")
        eps.append(c.deformacao[r.peca_do_elemento == k].max())
    assert eps[1] < 0.8 * eps[0]


def test_carga_maior_que_a_ligacao_leva_reprova():
    """2000 kN de tração na viga soldada passam do escoamento dela, 53,8 cm² × 25 kN/cm² = 1345 kN: não pode levar mais de 67 %."""
    s = se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015)
    p = lt.Parametros(tipo=lt.SOLDADA, viga=lt.Barra("V1", s, S275), pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275),
                      casos={"A": (2000, 0, 0, 0, 0, 0)}, elemento=60)
    r = lm.calcular(lt.montar(p))
    assert 0.05 < r.casos[0].fator < 0.67 and not r.ok
    assert any("Parte da carga" in v.conferencia.titulo and not v.conferencia.ok for v in r.verificacoes)


def test_ligacao_errada_diz_o_motivo():
    g = _topo_de_referencia()
    g.parafusos[0].centro = np.array([0, 0.080, 0.1])
    with pytest.raises(lm.LigacaoInvalida, match="encosta na borda"):
        lm.calcular(g)
    g = _topo_de_referencia()
    g.extremos[-1].esforcos = {}
    with pytest.raises(lm.LigacaoInvalida, match="não tem esforços"):
        lm.calcular(g)
    g = _topo_de_referencia()
    g.parafusos[0].d, g.parafusos[0].classe = 30.0, "ASTM A325"
    with pytest.raises(lm.LigacaoInvalida, match="vai até 25,4 mm"):
        lm.calcular(g)
    g = _topo_de_referencia()
    for b in g.parafusos:                                                    # a 14 mm do eixo: a porca bate na alma do pilar ou da viga
        b.centro = b.centro * [1, 0.3, 1]
    with pytest.raises(lm.LigacaoInvalida, match="bate na peça"):
        lm.calcular(g)
    with pytest.raises(lm.LigacaoInvalida, match="perfis"):
        lt.montar(lt.Parametros())


def _cantoneiras(casos, zs, h) -> lm.Resultado:
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
    p = lt.Parametros(tipo=lt.CANTONEIRAS, viga=v, pilar=lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572), t_chapa=6.3,
                      altura_chapa=h, largura_chapa=76.2, furos=lt.Furacao(19.05, posicoes=[(45, z) for z in zs]),
                      furos_mesa=lt.Furacao(19.05, posicoes=[(y, z) for z in zs for y in (-50, 50)]), casos=casos, elemento=50)
    return lm.calcular(lt.montar(p))


def test_cantoneiras_repartem_o_cortante_como_a_conta_dos_parafusos():
    """120 kN na face do pilar, quatro parafusos na alma a 45 mm dela, de 60 em 60 mm. Cada um: 120/4 = 30 kN na vertical e, do momento de
    5,4 kN·m, M·z/Σz² = 5,4·0,09/0,018 = 27 e 9 kN na horizontal. Cada aba no pilar leva metade do cortante."""
    r = _cantoneiras({"A": (0, 0, -120, 0, 0, 0)}, (-90, -30, 30, 90), 250)
    c = r.casos[0]
    alma = np.array([c.parafusos[f"A{k}"].no_furo["V1 alma"] for k in (1, 2, 3, 4)])
    assert c.fator == 1.0 and alma[:, 2] == pytest.approx([30] * 4, rel=0.01)
    assert alma[:, 0] == pytest.approx([-27, -9, 9, 27], abs=0.8) and np.abs(alma[:, 1]).max() < 0.1
    for lado in ("esq.", "dir."):
        aba = f"Aba no pilar, {lado}"
        assert sum(f.no_furo[aba][2] for f in c.parafusos.values() if aba in f.no_furo) == pytest.approx(60, rel=0.01)


def test_cantoneiras_tracionadas_param_no_mecanismo_das_abas():
    """Tração na viga: em cada aba do pilar abrem-se duas charneiras, uma no canto e outra junto do parafuso. Mp = 6,3²/4·313,6 = 3,112 kN·mm
    por mm. Do canto ao parafuso são 50 − 6,05 = 43,95 mm; até a borda da cabeça, 14,3 a menos, 29,7. Para as duas cantoneiras, 4·Mp·h/m com
    h = 130: entre 36,8 e 54,6 kN; na chapa larga, sem deformação transversal, até 2/√3 vezes isso, 63,0 kN."""
    r = _cantoneiras({"A": (75, 0, 0, 0, 0, 0)}, (-30, 30), 130)
    assert "plástica" in r.casos[0].parada and 36.8 < 75 * r.casos[0].fator < 63.0


def test_cantoneiras_que_nao_montam_dizem_o_motivo():
    """Parafusos de 19 mm, abas de 12,5: o da viga vai a 12,5 + 15,2 = 27,7 mm da alma e o do pilar tem a borda da cabeça a 33 − 16,5 = 16,5."""
    v, pilar = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572), lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572)
    p = lt.sugerir(lt.CANTONEIRAS, v, pilar)
    p.casos, zs = {"A": (0, 0, -60, 0, 0, 0)}, sorted({z for _, z in p.furos.posicoes})
    lm.malhar(lt.montar(p))
    p.t_chapa, p.furos.posicoes, p.furos_mesa.posicoes = 12.5, [(36, z) for z in zs], [(y, z) for z in zs for y in (-36, 36)]
    with pytest.raises(lm.LigacaoInvalida, match="batem um no outro"):
        lm.malhar(lt.montar(p))
    p.furos_mesa.posicoes = [(-50, z) for z in zs]
    with pytest.raises(lm.LigacaoInvalida, match="dos dois lados"):
        lt.montar(p)
    estreito = lt.sugerir(lt.CANTONEIRAS, v, lt.Barra("P1", se.secao_i(0.200, 0.110, 0.006, 0.010, 0.010), A572))
    assert estreito.furos.d < p.furos.d
    estreito.casos = p.casos
    lm.malhar(lt.montar(estreito))
