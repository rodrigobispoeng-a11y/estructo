"""MET.42e: a resistência do perfil na seção da abertura da alma (NBR 8800:2024, Anexo F, e AISC Design Guide 2, D-4404).

Oráculo principal: Exemplo 1 do AISC Design Guide 2 (Darwin, 1990, seções 4.2 e 4.3 e Tabela 4.6): W24×55 em ASTM A36 (36 ksi), 36 ft biapoiada e contida de
lado, wu = 1,2·0,607 + 1,6·0,8 = 2,008 kip/ft, abertura de 10 × 20 in com o centro 2 in abaixo do meio. O guia publica φMm = 3766 kip·in, φVm = 54,28 kip,
R = 0,93 a 12 ft do apoio e R = 1,01 a 15 ft. Seção do W24×55: d 23,57, bf 7,005, tw 0,395, tf 0,505 in, Zx 134 in³ (manual da AISC).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.aco import abertura_alma as aa
from estructo.aco import barras as ba
from estructo.aco import relatorio as ra
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import Aco, aco
from estructo.aco.secoes import secao, secao_i
from estructo.analitico import cargas, portico
from estructo.analitico import combinacoes as cm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm_modelo
from estructo.modelo import ligacoes_modelo as lgm

POL, PE, KIP = 0.0254, 0.3048, 4.4482216
KIP_POL, KIP_PE = KIP * POL, KIP * PE
A36 = Aco("A36 em ksi", 36 * 6.894757, 400.0)
W24 = replace(secao_i(23.57 * POL, 7.005 * POL, 0.395 * POL, 0.505 * POL), zx=134 * POL ** 3)
W, GR50 = "W 310 × 38,7", aco("ASTM A572 Gr. 50")


def do_guia(x=12 * PE):
    return aa.Abertura("AB1", x, 20 * POL, 10 * POL, -2 * POL, 0.8 * POL)


def _uniforme(q, L, divisoes=20):
    x = np.linspace(0, L, divisoes + 1)
    return x, q * (L / 2 - x)[None, :], -q * x * (L - x)[None, :] / 2          # Vy, e Mx com a tração embaixo


def _conferir(s, material, aberturas, x, vy, mx, n=None, my=None, apoios=()):
    pior, zero = ve._Pior(), np.zeros_like(mx)                                  # noqa: SLF001
    falta = aa.verificar(pior, s, material, aberturas, [f"C{k + 1}" for k in range(len(mx))], x, zero if n is None else n, vy, mx, zero if my is None else my,
                         ba.flexao_y(s, material).rd, apoios)
    return pior, falta


# --- o exemplo do guia --------------------------------------------------------------------------------------------------
def test_as_resistencias_do_exemplo_1():
    r = aa.resistencias(W24, A36, do_guia())
    assert r.momento / KIP_POL == pytest.approx(3766, abs=0.5)
    assert r.cortante / KIP == pytest.approx(54.28, rel=1e-3)
    assert not aa.fora(W24, A36, do_guia())


@pytest.mark.parametrize(("pes", "r"), [(12, 0.93), (15, 1.01)])
def test_a_interacao_da_tabela_4_6(pes, r):
    x, vy, mx = _uniforme(2.008 * KIP / PE, 36 * PE)
    pior, falta = _conferir(W24, A36, [do_guia(pes * PE)], x, vy, mx, apoios=(0.0, 36 * PE))
    assert not falta and pior[aa.JUNTOS].aproveitamento == pytest.approx(r, abs=0.005) and pior[aa.JUNTOS].ok is (r < 1)
    # M = wu·x·(L − x)/2 e V = wu·(L/2 − x)
    assert pior[aa.MOMENTO].solicitante == pytest.approx(2.008 * pes * (36 - pes) / 2 * KIP_PE, rel=2e-3)
    assert pior[aa.CORTANTE].solicitante == pytest.approx(2.008 * (18 - pes) * KIP, rel=1e-3)


# --- contas à mão -------------------------------------------------------------------------------------------------------
def test_a_redonda_vale_a_retangular_do_guia():
    """ø150 no meio do W 310 × 38,7 (d 310, tw 5,8): no cortante, 135 × 67,5; cada tê tem 87,5 e ν = 0,7714."""
    s, a = secao(W), aa.Abertura("AB1", 3.0, 0.15, 0.15, 0.0, 0.075)
    r = aa.resistencias(s, GR50, a)
    assert a.redonda and r.nus == pytest.approx((67.5 / 87.5, 67.5 / 87.5))
    # Vpt = 345·5,8·87,5/√3 = 101,088 kN; √6/(0,7714 + 1,7321) = 0,97843; ×2 = 197,82 kN; o teto é 0,45·345·5,8·310/√3 = 161,16
    assert sum(r.tes) == pytest.approx(0.9 * 197.82, rel=1e-4) and r.cortante == pytest.approx(0.9 * 161.16, rel=1e-4)
    # ΔMp = 345·150·5,8·37,5 = 11,256 kN·m
    assert r.momento == pytest.approx(0.9 * (345e3 * s.zx - 11.256), rel=1e-4)


def _plastico(s, a, n):
    """Mp (kN·m) em volta do meio da altura, com a força normal `n` (kN), da seção de três chapas furada, por 40.000 fibras; o maior dos dois sentidos não: o menor."""
    y = (np.arange(40000) + 0.5) / 40000 * s.h - s.h / 2
    b = np.where(np.abs(y) > s.h / 2 - s.tf, s.b, np.where(np.abs(y - a.e) < a.altura / 2, 0.0, s.tw))
    da = b * s.h / 40000 * 248.0e3
    ate = np.cumsum(da)
    saida = []
    for lado in (1, -1):                                      # tração embaixo ou em cima: ΣσdA = n
        k = np.searchsorted(ate, (ate[-1] + lado * n) / 2)
        sinal = np.where(np.arange(40000) < k, 1.0, -1.0) * lado
        saida.append(abs(float((sinal * da * y).sum())))
    return min(saida)


@pytest.mark.parametrize("e", [0.0, 0.03, -0.05, 0.08])
def test_o_momento_nao_passa_do_das_fibras(e):
    s, a = secao_i(0.4, 0.18, 0.008, 0.012), aa.Abertura("AB1", 1.0, 0.2, 0.12, e, 0.02)
    mm, exato = aa.resistencias(s, Aco("", 248, 400), a).momento / aa.FI, _plastico(s, a, 0.0)
    assert mm <= exato * (1 + 1e-4) and mm >= 0.98 * exato
    if e == 0.0 or abs(e) >= 0.06:                            # a linha neutra fica no meio do vazio, ou fora dele: a equação é exata
        assert mm == pytest.approx(exato, rel=1e-4)


@pytest.mark.parametrize("e", [0.0, 0.03, -0.05])
@pytest.mark.parametrize("n", [-600.0, 400.0])
def test_com_forca_normal_fica_dentro_do_plastico_das_fibras(e, n):
    """O par (N, M) que dá 1,00 na soma está dentro da superfície plástica exata da seção furada."""
    material, s, a = Aco("", 248, 400), secao_i(0.4, 0.18, 0.008, 0.012), aa.Abertura("AB1", 3.0, 0.2, 0.12, e, 0.02)
    x = np.linspace(0, 6, 7)
    u = lambda m: _conferir(s, material, [a], x, np.zeros((1, 7)), np.full((1, 7), m), n=np.full((1, 7), n))[0][aa.JUNTOS].aproveitamento  # noqa: E731
    de, ate = 0.0, 400.0
    assert u(de) < 1.0 < u(ate)
    for _ in range(40):
        de, ate = ((de + ate) / 2, ate) if u((de + ate) / 2) < 1 else (de, (de + ate) / 2)
    assert 0.0 < de < _plastico(s, a, n)


def test_o_j_cai_na_flambagem_lateral():
    """W24×55, 20 × 10 in, Lb = 10 ft: 1 − (20/120)·(10·0,395)/(0,395·(23,57 + 14,01)) = 0,95565; ao quadrado, 0,91327."""
    com = aa.com_menos_torcao(W24, [do_guia()], 10 * PE)
    assert com.j / W24.j == pytest.approx(0.91327, rel=1e-4) and com.zx == W24.zx
    assert aa.com_menos_torcao(W24, [], 3.0) is W24
    assert ba.flexao_x(com, A36, 8.0).rd < ba.flexao_x(W24, A36, 8.0).rd


def test_o_te_comprido_se_confere_como_coluna():
    """Tê de 65 mm com 360 de vão (ν = 5,5): a força é M sobre a distância entre os centros dos tês; em cima com o momento positivo, embaixo com o negativo."""
    s, a = secao(W), aa.Abertura("AB1", 3.0, 0.36, 0.18, 0.0, 0.02)
    x = np.linspace(0, 6, 7)
    for sinal, onde in ((-1.0, "em cima"), (1.0, "embaixo")):
        pior, falta = _conferir(s, GR50, [a], x, np.zeros((1, 7)), np.full((1, 7), sinal * 60.0))
        # áreas: 165·9,7 = 1600,5 e 55,3·5,8 = 320,74; centro do tê a (1600,5·4,85 + 320,74·37,35)/1921,24 = 10,276 da face; braço 310 − 2·10,276 = 289,45
        assert not falta and pior[aa.TE].solicitante == pytest.approx(60 / 0.28945, rel=1e-3) and onde in pior[aa.TE].modo
    curta, _f = _conferir(s, GR50, [replace(a, comprimento=0.25)], x, np.zeros((1, 7)), np.full((1, 7), -60.0))
    assert aa.TE not in curta


# --- o que fica sem conta -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("troca", "motivo"), [
    (dict(altura=0.22, comprimento=0.22, raio=0.11), "70 %"), (dict(e=0.05), "15 %"), (dict(comprimento=0.35), "2,2 vezes"),
    (dict(altura=0.21, comprimento=0.40), "5,6"), (dict(raio=0.010), "raio"), (dict(altura=0.08, comprimento=0.10), "")])
def test_os_limites_do_guia(troca, motivo):
    a = replace(aa.Abertura("AB1", 3.0, 0.20, 0.15, 0.0, 0.02), **troca)
    assert (motivo in aa.fora(secao(W), GR50, a)) if motivo else aa.fora(secao(W), GR50, a) == ""


def test_perfil_u_nao_tem_conta():
    assert "perfil I" in aa.fora(secao('U 10" × 22,77'), GR50, aa.Abertura("AB1", 3.0, 0.1, 0.1, 0.0, 0.05))


def test_carga_concentrada_apoio_e_vizinha_perto_demais():
    s, a = secao(W), aa.Abertura("AB1", 3.0, 0.15, 0.15, 0.0, 0.075)
    x, vy, mx = np.array([0.0, 1.5, 3.1, 3.1, 4.5, 6.0]), np.array([[20.0, 20.0, 20.0, -20.0, -20.0, -20.0]]), -np.array([[0.0, 30.0, 62.0, 62.0, 30.0, 0.0]])
    pior, falta = _conferir(s, GR50, [a], x, vy, mx)
    assert "carga concentrada a 3,10 m" in falta and not pior
    x, vy, mx = _uniforme(20.0, 6.0)
    assert "310 mm do apoio" in _conferir(s, GR50, [replace(a, x=0.35)], x, vy, mx, apoios=(0.0, 6.0))[1]
    assert not _conferir(s, GR50, [replace(a, x=0.40)], x, vy, mx, apoios=(0.0, 6.0))[1]
    b = aa.Abertura("AB1", 2.5, 0.30, 0.15, 0.0, 0.02)                             # retangulares: o comprimento, 300 livres e 600 entre centros
    assert "300 mm" in _conferir(s, GR50, [b, replace(b, x=3.09)], x, vy, mx)[1] and not _conferir(s, GR50, [b, replace(b, x=3.11)], x, vy, mx)[1]
    # redondas de 150: 225 livres, 375 entre centros
    assert "225 mm" in _conferir(s, GR50, [a, replace(a, x=3.37)], x, vy, mx)[1] and not _conferir(s, GR50, [a, replace(a, x=3.38)], x, vy, mx)[1]


# --- no edifício --------------------------------------------------------------------------------------------------------
def _travessa(g, y=0.0, carga=4.0, **k):
    t = bm.BarraMetalica("T1", inicio=(0.0, y, 2.0), fim=(6.0, y, 2.0), perfil=k.pop("perfil", W), articulada_inicio=True, articulada_fim=True, carga_permanente=carga,
                         carga_variavel=2.5 * carga, **k)
    g.e.barras_metalicas = [t]
    g.mez.vigas[2:] = []
    return t


def _verificar(g):
    s = cargas.carregar_portico(g.projeto, g.e, portico.gerar(g.projeto, g.e))
    return ve.verificar(g.projeto, g.e, (s, cm.resolver_casos(s)))


def _de(r, ident):
    return [q for q in r.perfis if q.elemento_id == ident]


def test_a_travessa_com_a_abertura_no_edificio():
    g = galpao()
    t = _travessa(g)
    [antes] = _de(_verificar(g), t.id)
    fazer(g, lgm.ABERTURA, t, forma=lgm.QUADRADA, largura=300.0, altura=150.0, posicao=1500.0, excentricidade=10.0)
    [q] = _de(_verificar(g), t.id)
    v = {c.nome: c for c in q.verificacoes}
    s = secao(W)
    qd = 1.25 * 77.0 * s.area + 1.5 * 14.0
    [x] = g.e.ligacoes_metalicas
    centro = (x.vazios[0][1][0] + x.vazios[0][2][0]) / 2                       # a posição se mede da ponta da peça, e o pórtico do eixo do pilar
    assert v[aa.MOMENTO].x == pytest.approx(centro) and v[aa.MOMENTO].solicitante == pytest.approx(qd * centro * (6 - centro) / 2, rel=5e-3)
    assert v[aa.CORTANTE].solicitante == pytest.approx(qd * (3 - centro), rel=5e-3)
    r = aa.resistencias(s, GR50, aa.Abertura("AB1", 1.5, 0.3, 0.15, 0.01, 0.02))
    assert (v[aa.MOMENTO].resistente, v[aa.CORTANTE].resistente) == pytest.approx((r.momento, r.cortante))
    assert v[ve.MX].resistente < next(c for c in antes.verificacoes if c.nome == ve.MX).resistente          # o J menor
    assert aa.NOTA_DO_J in q.avisos and aa.NOTA_DO_J not in antes.avisos and any(a.startswith(aa.COMECO_DO_J) and "T1" in a for a in _verificar(g).avisos)
    assert q.verificado and aa.NOTA_DA_FLECHA in q.avisos and not any(c.nome.startswith("Abertura") for c in antes.verificacoes)


def test_sem_conta_a_peca_nao_sai_como_atende():
    g = galpao()
    t = _travessa(g, carga=1.0)
    fazer(g, lgm.ABERTURA, t, diametro=150.0, posicao=250.0)                   # a menos de 310 do apoio
    r = _verificar(g)
    [q] = _de(r, t.id)
    assert not q.ok and not q.verificado and "abertura na alma sem conta: AB1" in q.motivo and "apoio" in q.motivo
    assert any("AB1" in a.mensagem for a in ra.avisos_dos_perfis(g.projeto, g.e, r))
    t.carga_variavel = 40.0                                                     # a que já não passa continua reprovada, com o aviso
    [q] = _de(_verificar(g), t.id)
    assert q.verificado and not q.ok and any(a.startswith("Abertura na alma sem conta: AB1") for a in q.avisos)


def test_a_viga_que_torce_ali_fica_sem_conta():
    p = ve._Peca(bm.BarraMetalica(), "Barra", W, [], [0.0, 6.0], lx=6.0, ly=6.0, trechos=[(0.0, 6.0)],                   # noqa: SLF001
                 aberturas=(aa.Abertura("AB1", 3.0, 0.15, 0.15, 0.0, 0.075),))
    x, vy, mx = _uniforme(5.0, 6.0)
    esf = np.zeros((1, len(x), 6))
    esf[..., 2], esf[..., 4] = vy, mx
    conferir = lambda **k: ve._nas_aberturas(p, GR50, ["C1"], x, esf, ve._Pior(), **{"calha": False, **k})               # noqa: E731, SLF001
    assert conferir() == "" and "torce" in conferir(calha=True)
    esf[..., 3] = 1.0
    assert "torce" in conferir()


def test_a_abertura_vai_para_o_vao_dela():
    g = galpao()
    _travessa(g)
    fazer(g, lgm.ABERTURA, g.v1, diametro=150.0, posicao=8500.0)               # no segundo vão da V1, de 6 a 12 m
    um, dois = sorted(_de(_verificar(g), g.v1.id), key=lambda q: q.nome)
    assert not any(c.nome.startswith("Abertura") for c in um.verificacoes) and not um.motivo
    assert next(c for c in dois.verificacoes if c.nome == aa.JUNTOS).x == pytest.approx(2.5, abs=0.2) and dois.verificado


def _mista(perfil, **abertura):
    from types import SimpleNamespace

    from tests.test_viga_mista_as9g import _perfis, _piso
    p, e, _area = _piso(perfil)
    v6 = next(v for v in e.pavimentos[-1].vigas if v.nome == "V6")
    fazer(SimpleNamespace(e=e, h=cm_modelo.Historico(p)), lgm.ABERTURA, v6, **abertura)
    return next(q for n, q in _perfis(p, e).items() if n.startswith("V6"))


def test_a_viga_mista_vale_o_perfil_sozinho_com_o_momento_inteiro(monkeypatch):
    """A carga da laje chega na viga em pontos a cada 10 cm: é repartida, e não concentrada em cima da abertura."""
    q = _mista(W, diametro=100.0)
    v = {c.nome: c for c in q.verificacoes}
    assert q.costura and q.ok and v[aa.MOMENTO].solicitante == pytest.approx(v["Momento da viga mista"].solicitante, rel=0.03)
    monkeypatch.setattr(aa, "FI", 0.30)                                         # como se só passasse com a laje
    q = _mista(W, diametro=100.0)
    assert not q.verificado and "viga mista na abertura" in q.motivo


def test_a_concentrada_no_meio_da_repartida():
    x = np.repeat(np.arange(1, 11) / 10, 2)
    salto = np.array([3.0] * 5 + [20.0] + [3.0] * 4)
    vy = np.repeat(-np.cumsum(salto), 2)[None, :]
    vy[0, ::2] += salto                                                         # antes de cada salto
    assert aa._concentradas(x, vy, 1.0) == pytest.approx([0.6])                 # noqa: SLF001


def test_o_par_de_cargas_e_a_vizinha_do_apoio_contam_como_concentradas():
    x = np.array([0.0, 2.75, 2.75, 3.25, 3.25, 6.0])
    assert aa._concentradas(x, np.array([[20.0, 20.0, 0.0, 0.0, -20.0, -20.0]]), 1.0) == pytest.approx([2.75, 3.25])          # noqa: SLF001
    x = np.array([0.0, 2.0, 2.0, 2.55, 2.55, 6.0])                              # a reação de 200 kN a 55 cm da carga de 60
    assert 2.55 in aa._concentradas(x, np.array([[-50.0, -50.0, 150.0, 150.0, 90.0, 90.0]]), 1.0)                          # noqa: SLF001


def test_o_bimomento_no_meio_do_vao_conta_com_o_t_zero():
    """Momentos torçores simétricos: no meio T = 0 e o bimomento é o maior. Antes a viga saía «atende» ali."""
    from estructo.modelo import cargas_3d as c3
    motivos = []
    for posicao in (2835.0, 1335.0):
        g = galpao()
        t = _travessa(g, carga=2.0)
        t.cargas_3d = [c3.CargaNaBarra(tipo=c3.MOMENTO, valor=0.1, inicio=0.25 + 0.5 * i, direcao=c3.LOCAIS[0]) for i in range(12)]
        fazer(g, lgm.ABERTURA, t, diametro=200.0, posicao=posicao)
        motivos.append(_de(_verificar(g), t.id)[0].motivo)
    assert all("torce ali" in m for m in motivos)


def test_o_negativo_da_mista_continua_cresce_na_abertura():
    """AS.9l5: com as barras da laje no apoio, o momento negativo da peça cresce, e o da abertura junto."""
    from types import SimpleNamespace

    from tests.test_barras_viga_mista_as9l5 import piso
    p, e = piso("W 200 × 26,6")
    v = next(v for v in e.pavimentos[-1].vigas if v.nome == "V1")
    fazer(SimpleNamespace(e=e, h=cm_modelo.Historico(p)), lgm.ABERTURA, v, diametro=110.0, posicao=5450.0)
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    c = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    [k] = [k for k in c.da_peca(v.id) if c.pecas[k].aberturas]
    q, aco_, _f = c._com(k, "")                                                 # noqa: SLF001
    x, m, onde = c._estacoes[k][1], c._esforcos(k)[..., 4], q.aberturas[0].x     # noqa: SLF001
    cresce = float(np.max(c._barras_nos_apoios(k, q, aco_, c._mista(k, q, aco_)[0])[1]))                                     # noqa: SLF001
    conferido = next(r for r in c.peca(k).verificacoes if r.nome == aa.MOMENTO).solicitante
    assert cresce > 1.03 and conferido >= cresce * max(float(np.interp(onde, x, linha)) for linha in m)


def test_a_abertura_que_nao_cai_em_peca_nenhuma_avisa():
    g = galpao()
    t = _travessa(g)
    fazer(g, lgm.ABERTURA, t, diametro=150.0, posicao=2500.0)
    assert not any("fora do eixo da peça" in a for a in _verificar(g).avisos)
    [y] = g.e.ligacoes_metalicas
    y.vazios = [(i, (a[0], a[1] + 5.0, a[2]), (b[0], b[1] + 5.0, b[2]), *resto) for i, a, b, *resto in y.vazios]
    assert any("fora do eixo da peça" in a and y.nome in a for a in _verificar(g).avisos)


@pytest.mark.parametrize(("horizontal", "conta"), [(0.4, False), (0.02, True)])
def test_a_torcao_do_guarda_corpo_conta_inteira(horizontal, conta):
    """O T do guarda-corpo não está nos esforços da peça: a 1,5 m do apoio, 3,11 kN·m gastam 24 % do cisalhamento do W 200 × 86,0 com o bimomento em 4 %."""
    from types import SimpleNamespace

    from tests.test_torcao_do_guarda_corpo_as5e import _modelo, _resolver
    p, e = _modelo(vao=12.0, perfil="W 200 × 86,0", horizontal=horizontal)
    v = e.pavimentos[1].vigas[0]
    fazer(SimpleNamespace(e=e, h=cm_modelo.Historico(p)), lgm.ABERTURA, v, diametro=90.0, posicao=1500.0)
    c, _r = _resolver(p, e)
    q = c.peca(c.da_peca(v.id)[0])
    assert ("torce ali" in q.motivo) is not conta and q.verificado is conta


def test_a_alma_esbelta_fica_sem_conta():
    """NBR 8800, 5.4.3.1.1 com kv = 5,0: 1,10·√(5·200000/345) = 59,2."""
    a = aa.Abertura("AB1", 3.0, 0.2, 0.2, 0.0, 0.1)
    por = lambda tw: aa.fora(secao_i(0.5, 0.2, tw, 0.0125), GR50, a)             # noqa: E731
    assert por(0.475 / 59.0) == "" and "esbelta" in por(0.475 / 59.4)


def test_a_concretagem_da_mista_sem_escora_conta_com_a_abertura():
    """O J cai para (1 − 5·0,33·0,16/(5·(0,309 + 2·0,102)))²; a flambagem lateral na obra cai com ele, e a peça avisa."""
    from types import SimpleNamespace

    from estructo.aco import viga_mista as vm
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_viga_mista_as9g import _perfis, _piso
    r = []
    for com in (False, True):
        p, e, _area = _piso("W 310 × 28,3", sentido=cj.VERTICAL_DA_VISTA)
        v6 = next(v for v in e.pavimentos[-1].vigas if v.nome == "V6")
        if com:
            fazer(SimpleNamespace(e=e, h=cm_modelo.Historico(p)), lgm.ABERTURA, v6, forma=lgm.QUADRADA, largura=330.0, altura=160.0, posicao=1000.0, quantidade=5, passo=700.0)
        r.append(next(q for n, q in _perfis(p, e).items() if n.startswith("V6")))
    s = secao("W 310 × 28,3")
    furada = replace(s, j=s.j * (1 - 5 * 0.33 * 0.16 / (5 * (s.h + 2 * s.b))) ** 2)
    x = np.linspace(0, 5, 41)
    rds = [vm._concretagem(q, GR50, x, x * (5 - x), [])[0][0].rd for q in (s, furada)]                                      # noqa: SLF001
    obra = [next(v.resistente for v in q.verificacoes if v.nome == vm.OBRA) for q in r]
    assert obra[1] < obra[0] and obra[1] / obra[0] == pytest.approx(rds[1] / rds[0], rel=0.01)
    assert r[1].avisos.count(aa.NOTA_DO_J) == 1 and aa.NOTA_DO_J not in r[0].avisos


def test_a_torcao_com_flexao_usa_o_j_menor():
    """O momento crítico da soma com a torção é o da seção com o J menor."""
    from estructo.modelo import cargas_3d as c3
    g = galpao()
    t = _travessa(g, carga=3.0)
    t.cargas_3d = [c3.CargaNaBarra(tipo=c3.MOMENTO, valor=0.45, inicio=0.8, direcao=c3.LOCAIS[0])]
    [antes] = _de(_verificar(g), t.id)
    fazer(g, lgm.ABERTURA, t, forma=lgm.QUADRADA, largura=330.0, altura=180.0, posicao=4500.0)
    c = ve.Verificador(g.projeto, g.e, (s := cargas.carregar_portico(g.projeto, g.e, portico.gerar(g.projeto, g.e)), cm.resolver_casos(s)))
    [k] = c.da_peca(t.id)
    p = replace(c.pecas[k])
    com, _a = ve._verificar_peca(p, GR50, c._nomes_da(k), c._estacoes[k][1], c._esforcos(k), torcao=c.torcao(k))            # noqa: SLF001
    passo = lambda v: next(q.valor for q in v.passos if q.simbolo == "MSd/Mcr")     # noqa: E731
    perfil, cheio = secao(W), next(v for v in antes.verificacoes if v.nome == ve.TORCAO)
    menor = replace(perfil, j=perfil.j * (1 - 0.33 * 0.18 / (6 * (perfil.h + 2 * perfil.b))) ** 2)
    assert passo(com[ve.TORCAO]) / passo(cheio) == pytest.approx(ba.momento_critico(perfil, 6.0, 1.0) / ba.momento_critico(menor, 6.0, 1.0), rel=1e-6)
