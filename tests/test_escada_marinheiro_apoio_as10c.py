"""AS.10c: o perfil que segura a escada marinheiro. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import apoio_marinheiro as ap
from estructo.aco import marinheiro as am
from estructo.aco import verificacao_edificio as ve
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_escada_marinheiro_as10 import GAMAS, LADO
from tests.test_macros_metalicas_met20d import _galpao, _por

A572 = aco("ASTM A572 Gr. 50")
LONGE = (3000.0, 3000.0)


def _no_pilar(e, lado=cj.ATRAS, **v):
    return _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=lado, fixacao=cj.NO_PERFIL, **v)


def _nas_longarinas(e, y=2.0, linhas=1, encosto=cj.NO_EIXO, **v):
    """No eixo dos pilares a escada alcança também a viga do alto."""
    if not any(c.tipo == cj.FECHAMENTO for c in e.conjuntos_metalicos):
        _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, 6.0), (0.0, 0.0, 6.0)], linhas=linhas, encosto=encosto, **LADO)
    return _por(e, cj.MARINHEIRO, [(0.0, y, 0.0), (0.0, y, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL, **LADO, **v)


def _verificador(p, e):
    return ve.Verificador(p, e, pdm.portico_resolvido(p, e))


def _passos(c):
    return {p.simbolo: p.valor for p in c.passos}


# --- a força no pórtico -----------------------------------------------------------------------------------------------
def test_longarina_com_quem_sobe_pela_estatica():
    """Num caso, com as fixações girando, a longarina leva F1 e F2 para baixo nos dois braços. Qualquer que seja o engaste nas pontas, o cortante salta F em cada
    braço e o momento, descontada a reta entre os das pontas, é o da viga biapoiada: M(a) = F1·a·(L − a)/L + F2·a·(L − b)/L."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)                         # sem a corrente, que seguraria o meio do vão
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    ident = x.s.fixacoes[1].id
    (k,) = v.da_peca(ident)
    peca, ests = v.pecas[k], v._estacoes[k][0]
    grupos = [(b.id, [q for q in ests if q.barra == b.id]) for b in peca.barras]
    (esf,) = v.marinheiros.por_caso(grupos)
    caso = x.nomes.index("Pessoa no degrau 9, fixações girando")
    fz = {round(float(x.s.ponto(*x.m.nos[n])[1]), 3): x.reacoes[n][caso, 2] for n, (i, _l) in x.m.presos.items() if i == 1}
    (a, f1), (b, f2) = sorted(fz.items())
    assert (a, b) == (pytest.approx(2.0 - 0.255), pytest.approx(2.0 + 0.255)) and f1 > 0.5
    xs, L = v._estacoes[k][1], peca.L
    em = lambda t, lado: next(i for i, q in enumerate(ests) if abs(xs[i] - t) < 1e-3 and q.lado == lado)  # noqa: E731
    # deitada, a vertical é a largura do perfil: Vy e Mz
    q = esf[caso]
    for t, f in ((a, f1), (b, f2)):
        assert abs(q[em(t, "dir"), 1] - q[em(t, "esq"), 1]) == pytest.approx(f, rel=1e-6)
    i = em(a, "esq")
    m = q[i, 5] - (q[0, 5] + (q[-1, 5] - q[0, 5]) * a / L)
    assert abs(m) == pytest.approx(f1 * a * (L - a) / L + f2 * a * (L - b) / L, rel=1e-6)
    # a torção conta do centro de torção (AS.10f): 100 mm da face até ele na horizontal e, na vertical, 37,5 do meio da mesa à alma mais os 33,3 dele atrás dela
    salto = abs(q[em(a, "dir"), 3] - q[em(a, "esq"), 3])
    fx = {round(float(x.s.ponto(*x.m.nos[n])[1]), 3): x.reacoes[n][caso, 0] for n, (i, _l) in x.m.presos.items() if i == 1}[a]
    # My = z·Fx − x·Fz com o ponto a (−0,100; +0,0708) do centro de torção, abaixo dele: Fx = +fx e Fz = −f1 sobre o perfil giram em sentidos opostos
    assert salto == pytest.approx(abs(0.0708 * fx - 0.100 * f1), rel=2e-3)


def test_pilar_recebe_a_forca_toda():
    """No pé do pilar chega a escada inteira: 1,25 do peso dela e 1,50 · 2,5 kN de quem sobe."""
    p, e = _galpao(2)
    c = _no_pilar(e)
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    (k,) = v.da_peca(x.s.fixacoes[0].id)
    peca = v.pecas[k]
    grupos = [(b.id, [q for q in v._estacoes[k][0] if q.barra == b.id]) for b in peca.barras]
    (esf,) = v.marinheiros.por_caso(grupos)
    q = esf[x.nomes.index("Pessoa no degrau 5")]
    total = 1.25 * sum(x.m.peso.values()) + 1.50 * 2.5
    assert q[0, 0] - q[-1, 0] == pytest.approx(-total, rel=1e-6)


def test_soma_no_sinal_que_ja_tem():
    esf = np.array([[[-10.0, 2.0, -3.0, 0.0, 5.0, 0.0]]])
    menos, mais = np.array([[-1.0, -0.5, -0.2, 0.0, -2.0, 0.0]]), np.array([[0.5, 0.1, 0.4, 0.0, 1.0, 0.3]])
    r = ap.somar(esf, menos, mais)
    # a normal com −1 e com +0,5; no resto, o maior dos dois sentidos
    assert r[0, 0].tolist() == pytest.approx([-11.0, 2.5, -3.4, 0.0, 7.0, 0.3])
    assert r[1, 0].tolist() == pytest.approx([-9.5, 2.5, -3.4, 0.0, 7.0, 0.3])


def test_na_verificacao_e_na_troca_de_perfil():
    p, e = _galpao(2)
    sem = _verificador(p, e)
    assert not sem.marinheiros and not sem._da_escada
    c = _no_pilar(e)
    v = _verificador(p, e)
    ident = v.marinheiros.resolvidas[c.id].s.fixacoes[0].id
    (k,) = v.da_peca(ident)
    assert k in v._da_escada and len(v._da_escada) < len(v.pecas)
    assert v._esforcos(k).shape[0] == len(v._nomes_da(k)) == 3 * len(v._nomes)
    com, base = v.peca(k), sem.peca(k)
    my = lambda r: next((q for q in r.verificacoes if q.nome == ve.MY), None)  # noqa: E731
    assert my(com).combinacao.endswith(ap.SOMA) and my(com).solicitante > 0.5 + (my(base).solicitante if my(base) else 0.0)
    # outro perfil, os mesmos esforços
    assert my(v.peca(k, "HP 310 × 79,0")).solicitante == pytest.approx(my(com).solicitante, rel=0.02)


def test_duas_escadas_no_mesmo_perfil_somam():
    p, e = _galpao(2)
    _nas_longarinas(e, 1.5)
    um = _verificador(p, e)
    _nas_longarinas(e, 3.5)
    dois = _verificador(p, e)
    ident = next(iter(um.marinheiros.resolvidas.values())).s.fixacoes[0].id
    (a,), (b,) = um.da_peca(ident), dois.da_peca(ident)
    # simétricas no vão: na ponta, a força vertical das duas é a da perto mais a da longe, que é a da outra ponta da primeira
    s, t = um._da_escada[a][1] - um._da_escada[a][0], dois._da_escada[b][1] - dois._da_escada[b][0]
    assert t[0, 1] == pytest.approx(s[0, 1] + s[-1, 1], rel=0.05)


def _real(v, k):
    """Combinação × caso da escada × estação × 6, sem envoltória."""
    grupos = [(b.id, [q for q in v._estacoes[i][0] if q.barra == b.id]) for i, p in enumerate(v.pecas) for b in p.barras]
    (esf,) = v.marinheiros.por_caso(grupos)
    n = [len(e[0]) for e in v._estacoes]
    return v._do_portico(k)[:, None] + esf[None, :, sum(n[:k]):sum(n[:k + 1])]


def test_envoltoria_cobre_caso_a_caso_nas_vizinhas():
    """Os pilares em que as longarinas chegam também recebem a força, e nenhum esforço de uma combinação com um caso passa do que se verifica."""
    p, e = _galpao(2)
    _nas_longarinas(e, 1.0, linhas=0)
    v = _verificador(p, e)
    com = {v.pecas[k].elemento.nome for k in v._da_escada}
    assert {"P1", "P3", "V1"} <= com and "P2" not in com
    for k in v._da_escada:
        real, soma = _real(v, k), v._esforcos(k)[len(v._nomes):]
        n = len(v._nomes)
        assert (np.abs(real).max(axis=1) <= np.maximum(np.abs(soma[:n]), np.abs(soma[n:])) + 1e-9)[..., 1:].all()
        assert (real[..., 0].min(axis=1) >= soma[:n, :, 0] - 1e-9).all() and (real[..., 0].max(axis=1) <= soma[n:, :, 0] + 1e-9).all()


def test_longarina_em_duas_barras():
    """A longarina lançada em duas barras na mesma reta: a força da escada, presa na primeira, passa para a outra."""
    p, e = _galpao(2)
    _nas_longarinas(e, linhas=0)
    x = am.resolvida(e, next(c for c in e.conjuntos_metalicos if c.tipo == cj.MARINHEIRO), GAMAS)
    b = next(q for q in e.barras_metalicas if q.id == x.s.fixacoes[1].id)
    corte = tuple(p0 + (p1 - p0) * 0.52 for p0, p1 in zip(b.inicio, b.fim))
    outra = replace(b, id="outra", nome="metade", inicio=corte, articulada_inicio=False)
    b.fim, b.articulada_fim = corte, False
    e.barras_metalicas.append(outra)
    v = _verificador(p, e)
    (i,), (j,) = v.da_peca(b.id), v.da_peca("outra")
    assert i in v._da_escada and j in v._da_escada
    # na emenda o momento é o mesmo dos dois lados
    em = lambda k: max(np.abs(v._da_escada[k][q][n, 5]) for q in (0, 1) for n in (0, -1))  # noqa: E731
    assert em(j) == pytest.approx(em(i), rel=1e-6) and em(j) > 1.0


def test_sem_cb_na_envoltoria():
    """Momento quase uniforme que troca de sinal na envoltória: com quem sobe na escada o Cb é 1."""
    from types import SimpleNamespace
    x, L = np.linspace(0.0, 6.0, 9), 6.0
    peca = lambda: ve._Peca(SimpleNamespace(), "Viga", "W 310 × 21,0", [], [0.0, L], lx=L, ly=L, trechos=[(0.0, L)])  # noqa: E731
    esf = np.zeros((1, 9, 6))
    esf[0, :, 4] = np.linspace(5.0, -5.0, 9)
    limpo, com = (ve._verificar_peca(peca(), A572, [n], x, esf)[0][ve.MX].resistente for n in ("ELU", "ELU" + ap.SOMA))
    uniforme = ve._verificar_peca(peca(), A572, ["ELU"], x, np.abs(esf) * 0 + esf[:, :1])[0][ve.MX].resistente
    assert com == pytest.approx(uniforme, rel=1e-6) and com < limpo


def test_x_so_a_tracao():
    """A compressão que a escada faria numa diagonal do X some nela e puxa a outra."""
    p, e = _galpao(3)
    _por(e, cj.VERTICAL, [(0.0, 5.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, 6.0), (0.0, 5.0, 6.0)], **LADO)
    _nas_longarinas(e)
    v = _verificador(p, e)
    ks = [k for k in v._x if k in v._da_escada]
    assert len(ks) == 2 and all(v._da_escada[k][0][:, 0].max() == 0.0 for k in ks) and max(v._da_escada[k][1][:, 0].max() for k in ks) > 0.1
    assert all(v._esforcos(k)[..., 0].min() >= 0.0 for k in ks)
    # painel de 5 por 6 m, diagonal de √61: ela tirava s de compressão, e a borda leva s · 6/√61 no pilar e s · 5/√61 na viga
    grupos = [(b.id, [q for q in v._estacoes[i][0] if q.barra == b.id]) for i, q in enumerate(v.pecas) for b in q.barras]
    sem_x = v.marinheiros.envoltorias(v.pecas, grupos, {}, set())
    s = max(-sem_x[k][0][:, 0].min() for k in ks if k in sem_x)
    lados = {round(s / d, 3) for n in v._borda if (d := float((sem_x.get(n, (np.zeros((1, 6)),))[0][:, 0] - v._da_escada[n][0][:, 0]).max())) > 1e-9}
    assert s > 0.1 and {round(math.sqrt(61) / 5, 3), round(math.sqrt(61) / 6, 3)} <= lados


def test_ponta_rotulada_continua_rotulada():
    """A viga articulada nas pontas segue com a ligação simples: a torção que a escada faz nela sai em aviso na escada (D-3813)."""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.modelo import ligacoes_projeto as lgp
    p, e = _galpao(2)
    ponta = {"flexao": 0, "flexao_lateral": 0, "torcao": 1, "translacao": 1}
    for w in e.pavimentos[1].vigas:
        w.articulacoes = [{"s": 0.0, "lado": "inicio", **ponta}, {"s": 5.0, "lado": "fim", **ponta}]
    _nas_longarinas(e)
    es = lp.Esforcos(p, e, pdm.portico_resolvido(p, e))
    v1 = e.pavimentos[1].vigas[0].id
    demandas = [d for x in lp.lugares(e) if x.calculavel and x.no == lgp.MESA and v1 in x.pecas and (d := es.no_lugar(x)) is not None]
    assert demandas and all(d.rotulada and np.abs(d.valores[:, 3:]).max() == 0.0 for d in demandas)


# --- alma e mesa ------------------------------------------------------------------------------------------------------
def test_alma_de_frente_a_mao():
    """W 200 × 15: faixa de 2 · 100 mm; 200 · 4,3² · 345/(200 · 1,10) = 5,80 kN. A 40 mm da ponta, a faixa cai para 140 mm."""
    s = secao("W 200 × 15,0")
    c = ap.alma_de_frente(2.9, s, A572, 255.0, LONGE)
    assert c.rd == pytest.approx(5.799, rel=1e-3) and c.aproveitamento == pytest.approx(0.50, rel=1e-3)
    assert ap.alma_de_frente(2.9, s, A572, 255.0, (40.0, 3000.0)).rd == pytest.approx(5.799 * 0.7, rel=1e-3)


def test_mesa_do_u_a_mao():
    """Ue 200 × 75 × 2,65: balanço 37,5 − 2,65 = 34,85 mm, que espalha 1,75 · 34,85 = 61,0 mm de cada lado. Dois parafusos a ±50: 100 + 122,0 = 222,0 mm;
    M = 222,0 · 2,65²/4 · 300/1,10 = 0,1063 kN·m. Braço de 50 soldado: 50 + 122,0 = 172,0 mm."""
    s, material = secao("Ue 200 × 75 × 25 × 2,65"), replace(A572, fy=300.0)
    c = ap.mesa_do_u(1.0, s, material, 50.0, 50.0, 255.0, LONGE)
    assert c.sd == pytest.approx(0.03485) and c.rd == pytest.approx(0.1063, rel=1e-3)
    assert ap.mesa_do_u(1.0, s, material, 0.0, 50.0, 255.0, LONGE).rd == pytest.approx(0.1063 * 172.0 / 222.0, rel=1e-3)


def test_na_mesa_do_i_a_mao():
    """HP 250 × 62: k = 10,7 + 11,98 = 22,68 mm. Alma: 1,10 · 5 · 22,68 · 345 · 10,5/1,10 = 410,9 kN; mesa: 6,25 · 10,7² · 345/1,10 = 224,4 kN;
    enrugamento: 0,66 · 10,5² · √(200000 · 345 · 10,7/10,5)/1,10 = 554,7 kN; de lado, com h = 200,6 e 6 m sem trava: (19,11)/(23,44) = 0,815 →
    32 · 200000 · 10,5³ · 10,7/(1,10 · 200,6²) · 0,37 · 0,815³ = 359,1 kN. A 100 mm da ponta: metade nas três primeiras."""
    s = secao("HP 250 × 62,0")
    r = {c.titulo.partition(" do apoio")[0]: c for c in ap.na_mesa_do_i(5.0, 7.0, s, A572, 0.0, 2000.0, 6000.0)}
    assert r["Escoamento local da alma"].rd == pytest.approx(410.9, rel=1e-3) and r["Escoamento local da alma"].sd == 7.0
    assert r["Flexão da mesa"].rd == pytest.approx(224.4, rel=1e-3) and r["Flexão da mesa"].sd == 5.0
    assert r["Enrugamento da alma"].rd == pytest.approx(554.7, rel=1e-3) and r["Enrugamento da alma"].sd == 7.0
    assert r["Flambagem lateral da alma"].rd == pytest.approx(359.1, rel=2e-3)
    perto = {c.titulo.partition(" do apoio")[0]: c.rd for c in ap.na_mesa_do_i(5.0, 7.0, s, A572, 0.0, 100.0, 6000.0)}
    assert [perto[k] / r[k].rd for k in ("Escoamento local da alma", "Flexão da mesa", "Enrugamento da alma")] == pytest.approx([0.5] * 3)


def test_ponta_da_mesa_a_mao():
    """Meia mesa do HP 250 em balanço de 122,75 mm e 100 mm de altura: λ0 = 2,1 · 122,75 · √12/(π · 10,7) · √(345/200000) = 1,103 e χ = 0,601.
    2 kN: 2000/(0,601 · 1070 · 313,6) = 0,0099; 0,5 kN de lado: 61375/(100 · 10,7²/4 · 313,6) = 0,0684; 0,1 kN·m: 1e5/(10,7 · 100²/4 · 313,6) = 0,0119."""
    c = ap.ponta_da_mesa(2.0, 0.5, 0.1, secao("HP 250 × 62,0"), A572, 100.0)
    assert _passos(c)["χ"] == pytest.approx(0.601, abs=1e-3) and c.sd == pytest.approx(0.0902, rel=3e-3)


# --- solda da travessa ------------------------------------------------------------------------------------------------
def test_grupo_de_filetes_a_mao():
    """Dois filetes de 200 a 100 mm um do outro: ∫z² = 400 · 50² = 1,0e6 e ∫y² = 2 · 200³/12 = 1,333e6. Normal: 1000/400 + 0,1e6 · 50/1,0e6 +
    0,05e6 · 100/1,333e6 = 11,25; corte 1,25 e 5: √(11,25² + 1,25² + 5²) = 12,37 N/mm. Só torção de 0,1 kN·m: 0,1e6 · √(50² + 100²)/2,333e6 = 4,792."""
    linhas = [((-100.0, z), (100.0, z)) for z in (50.0, -50.0)]
    assert ap.grupo_de_filetes("", linhas, (1.0, 0.5, 2.0), (0.0, 0.1, 0.05), 3.0, 485.0).sd == pytest.approx(12.374, rel=1e-4)
    assert ap.grupo_de_filetes("", linhas, (0.0, 0.0, 0.0), (0.1, 0.0, 0.0), 3.0, 485.0).sd == pytest.approx(4.792, rel=1e-3)
    # o mesmo grupo fora do centro dá o mesmo, com a força no centro dele
    acima = [((a, z + 30.0), (b, w + 30.0)) for (a, z), (b, w) in linhas]
    assert ap.grupo_de_filetes("", acima, (1.0, 0.0, 0.0), (0.0, 0.03, 0.0), 3.0, 485.0).sd == pytest.approx(2.5)


def test_filetes_no_pilar():
    # na mesa de 256: dois deitados no comprimento dela, a 100 mm; nas pontas das mesas: quatro em pé, 100 menos as dobras de 2 · 3 mm
    deitados = ap.filetes_da_travessa("HP 250 × 62,0", True, "U 100 × 50 × 3,00", (-295.0, 295.0))
    assert [math.dist(*q) for q in deitados] == [256.0, 256.0] and {q[0][1] for q in deitados} == {50.0, -50.0}
    em_pe = ap.filetes_da_travessa("HP 250 × 62,0", False, "U 100 × 50 × 3,00", (-295.0, 295.0))
    assert [math.dist(*q) for q in em_pe] == pytest.approx([88.0] * 4)
    assert sorted(q[0][0] for q in em_pe) == pytest.approx([-123.0, -112.3, 112.3, 123.0])
    # no tubo, só a parte plana: 100 − 4 · 3
    assert math.dist(*ap.filetes_da_travessa("TQ 100 × 3,00", True, "U 100 × 50 × 3,00", (-295.0, 295.0))[0]) == pytest.approx(88.0)


def test_travessa_alcanca_o_pilar_alto():
    """AS.10e. No VS 800 as mesas ficam de 375 a 400 mm do eixo: a travessa passa delas 15 mm, com 830 no todo. Presa no meio das mesas, a 387,5 mm, com os braços a
    255 mm, ela vence de mesa a mesa. No HP 250, mais estreito que a escada, segue com 590 mm."""
    for perfil, comprimento, meio in (("VS 800 × 173", 0.830, 0.3875), ("HP 250 × 62,0", 0.590, 0.123 - 0.0107 / 2)):
        p, e = _galpao(2)
        for q in e.pilares:
            q.lances[0].perfil = perfil
        c = _no_pilar(e, cj.A_DIREITA)
        assert next(b.comprimento for b in e.barras_metalicas if b.id == c.barras["TV1"]) == pytest.approx(comprimento)
        assert "P1" not in str(sem_contato(e))
        x = am.resolvida(e, c, GAMAS)
        assert sorted({round(x.m.nos[n][1], 5) for n in x.m.presos}) == pytest.approx([-meio, meio], abs=1e-5)
        r = {q.nome: q for q in _verificador(p, e).resultado().perfis}
        assert r["EM1-apoio P1"].verificacoes and any(q.nome == "Solda da travessa no pilar" for q in r["EM1-fixação"].verificacoes)


@pytest.mark.parametrize("lado", [cj.A_DIREITA, cj.A_ESQUERDA])
def test_meio_da_escada_na_ponta_da_mesa(lado):
    """A 115 mm do eixo do HP 250, o meio da escada cai na espessura de uma mesa (112,3 a 123): entre as mesas só há a alma, e a travessa leva solda."""
    _p, e = _galpao(2)
    c = _por(e, cj.MARINHEIRO, [(0.0, 0.115, 0.0), (0.0, 0.115, 6.0)], lado=lado, fixacao=cj.NO_PERFIL)
    assert "PT1" not in c.criadas and "ST1" in c.criadas


@pytest.mark.parametrize("perfil, y", [("W 530 × 72,0", 0.0), ("VS 800 × 173", 0.133)])
def test_mesa_junto_do_braco(perfil, y):
    """A mesa a poucos milímetros do braço conta no mesmo ponto: sem isso, o toco entre os dois levava à torção o momento do braço (0,78 e 1,54)."""
    _p, e = _galpao(2)
    for q in e.pilares:
        q.lances[0].perfil = perfil
    c = _por(e, cj.MARINHEIRO, [(0.0, y, 0.0), (0.0, y, 6.0)], lado=cj.A_DIREITA, fixacao=cj.NO_PERFIL)
    x = am.resolvida(e, c, GAMAS)
    assert any(abs(abs(x.m.nos[n][1]) - 0.255) < 1e-6 for n in x.m.presos)
    r = {q.nome: q for q in am.verificar(e, c, lambda _n: A572, GAMAS, {})}
    assert next(q for q in r["EM1-fixação"].verificacoes if q.nome == "Tensão na travessa").aproveitamento < 0.35


def test_braco_largo_e_travessa_na_borda_da_mesa():
    """Braço de 120 mm com o pilar a 230 do eixo da escada: os dois apoios, a ± 50 do eixo dele, cairiam no mesmo braço e a escada viraria um mecanismo. A 280, a travessa
    vai até o apoio mais longe, a 330."""
    for y, v, pontos in ((0.23, {"braco": "TQ 120 × 3,75", "travessa": "U 200 × 50 × 3,00", "largura": 0.40}, [-0.28, -0.18]), (0.28, {}, [-0.33, -0.255])):
        _p, e = _galpao(2)
        for q in e.pilares:
            q.lances[0].perfil = "CS 600 × 250"
        c = _por(e, cj.MARINHEIRO, [(y, 0.0, 0.0), (y, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL, prender=cj.SOLDADO, **v)
        x = am.resolvida(e, c, GAMAS)
        achados = sorted({round(x.m.nos[n][1] * -math.copysign(1.0, x.s.fixacoes[0].eixo), 4) for n in x.m.presos})
        assert achados == pytest.approx(pontos, abs=1e-4)
        tv = next(b for b in e.barras_metalicas if b.id == c.barras["TV1"])
        assert max(abs(tv.inicio[0] - y), abs(tv.fim[0] - y)) >= -pontos[0] - 1e-6
        assert am.verificar(e, c, lambda _n: A572, GAMAS, {})


def test_parafusos_fora_do_lugar_da_macro():
    """Os parafusos que uma versão antiga pôs no meio da escada, e não do pilar, tiram a conta e pedem a macro de novo."""
    _p, e = _galpao(2)
    c = _por(e, cj.MARINHEIRO, [(0.08, 0.0, 0.0), (0.08, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL)
    g = next(q for q in e.parafusos_metalicos if q.id == c.criadas["PT1"])
    g.lugares = [(x + 0.08, y, z) for x, y, z in g.lugares]
    faltas: dict = {}
    assert am.verificar(e, c, lambda _n: A572, GAMAS, faltas) == [] and any("aplique a macro de novo" in t for _k, t in faltas)


def test_travessa_de_mesa_a_mesa():
    """Girando, a travessa do VS 800 é biapoiada nas mesas: o momento nela, onde o braço chega, é a reação da mesa vezes 0,3875 − 0,255 = 0,1325 m."""
    _p, e = _galpao(2)
    for q in e.pilares:
        q.lances[0].perfil = "VS 800 × 173"
    x = am.resolvida(e, _no_pilar(e, cj.A_DIREITA), GAMAS)
    caso = x.nomes.index("Pessoa no degrau 9, fixações girando")
    for n in x.m.presos:
        (i, el), = [(i, el) for i, (t, el) in enumerate(zip(x.m.tipos, x.m.elementos)) if t == am.TRAVESSA and n in (el.i, el.j)]
        pontas = x.esforcos[caso, i].reshape(2, 6)
        no_braco = pontas[1 if el.i == n else 0]
        fx, _fy, fz = x.reacoes[n][caso, :3] - (0.0, 0.0, 1.25 * x.m.peso[n])            # o peso que cai no próprio apoio não flete
        assert sorted(np.abs(no_braco[4:])) == pytest.approx(sorted((0.1325 * abs(fx), 0.1325 * abs(fz))), abs=1e-6)


@pytest.mark.parametrize("lado, ponto", [(cj.A_DIREITA, (0.0, 0.08)), (cj.ATRAS, (0.08, 0.0))])
def test_escada_fora_do_eixo_do_pilar(lado, ponto):
    """A 80 mm do eixo do pilar, os parafusos seguem no meio das meias mesas (± 64) e a solda, nas mesas; a força fica fora do centro e gira o grupo."""
    p, e = _galpao(2)
    c = _por(e, cj.MARINHEIRO, [(*ponto, 0.0), (*ponto, 6.0)], lado=lado, fixacao=cj.NO_PERFIL)
    x = am.resolvida(e, c, GAMAS)
    ys = sorted({round(x.m.nos[n][1], 5) for n in x.m.presos})
    assert sum(ys) / 2 == pytest.approx(x.s.fixacoes[0].eixo) and abs(x.s.fixacoes[0].eixo) == pytest.approx(0.08)
    if lado == cj.ATRAS:
        eixos = {round(float(q[0]), 4) for g in e.parafusos_metalicos if g.id == c.criadas["PT1"] for q in g.lugares}
        assert eixos == {-0.064, 0.064}
    r = {q.nome: q for q in _verificador(p, e).resultado().perfis}
    assert r["EM1-apoio P1"].verificacoes


def test_solda_da_travessa_com_as_duas_forcas():
    """2 kN para baixo em cada nó, a 25 mm da face: M = 4 · 0,025 = 0,10 kN·m. Dois filetes de 256 a 100 mm: 0,10e6/(100 · 256) = 3,91 N/mm para fora e
    4000/512 = 7,81 para baixo: 8,73 N/mm."""
    p, e = _galpao(2)
    c = _no_pilar(e, prender=cj.SOLDADO)
    x = am.resolvida(e, c, GAMAS)
    f = ap.conferencias(x, 1, lambda _n: A572, pytest.fail, (3.0, 485.0))
    _perfil, (solda,) = f({lado: (np.array([0.0, 0.0, -2.0]), np.zeros(3)) for lado in (1, -1)})
    assert solda.sd == pytest.approx(math.hypot(3.906, 7.8125), rel=1e-3)


# --- no edifício ------------------------------------------------------------------------------------------------------
def test_linhas_do_apoio_e_avisos():
    p, e = _galpao(2)
    _nas_longarinas(e)
    r = _verificador(p, e).resultado()
    apoios = {x.nome: x for x in r.perfis if "-apoio " in x.nome}
    assert len(apoios) == 4 and "EM1-apoio V1" in apoios and all(x.verificacoes for x in apoios.values())
    avisos = [a for a in r.avisos if "EM1" in a]
    assert not any("torção que ela causa" in a for a in avisos) and any("pontas dos perfis com a torção" in a for a in avisos)
    assert any("giro da escada impõe ao W 200" in a for a in avisos)
    assert any("flecha dos perfis com quem sobe" in a for a in avisos)
    assert not any("flexão de" in a or "solda da travessa" in a for a in avisos)


@pytest.mark.parametrize("lado", [cj.ATRAS, cj.A_DIREITA])
def test_travessa_soldada_no_pilar(lado):
    p, e = _galpao(2)
    _no_pilar(e, lado, prender=cj.SOLDADO)
    r = _verificador(p, e).resultado()
    fixacao = next(x for x in r.perfis if x.nome == "EM1-fixação")
    solda = next(q for q in fixacao.verificacoes if q.nome == "Solda da travessa no pilar")
    assert 0.0 < solda.aproveitamento < 1.0
    assert next(x for x in r.perfis if x.nome == "EM1-apoio P1").verificacoes
    assert not any("solda da travessa" in a for a in r.avisos)


def test_sem_portico_a_flexao_vira_aviso():
    _p, e = _galpao(2)
    c, faltas = _no_pilar(e), {}
    am.verificar(e, c, lambda _n: A572, GAMAS, faltas)
    assert any(t == "flexão de P1 com quem sobe na escada" for _k, t in faltas)


def test_fixacoes_firmes_e_girando():
    p, e = _galpao(2)
    x = am.resolvida(e, _no_pilar(e), GAMAS)
    n = len(x.nomes) // 2
    # girando, a fixação não leva momento nenhum e a força da escada continua inteira
    assert max(np.abs(r[n:, 3:]).max() for r in x.reacoes.values()) < 1e-9 < max(np.abs(r[:n, 3:]).max() for r in x.reacoes.values())
    assert sum(r[0, 2] for r in x.reacoes.values()) == pytest.approx(sum(r[n, 2] for r in x.reacoes.values()))
    # na parede não há perfil que ceda
    y = am.resolvida(e, _por(e, cj.MARINHEIRO, [(6.0, 0.0, 0.0), (6.0, 1.0, 0.0)], altura=6.0), GAMAS)
    assert not y.com_giro and not y.apoios


def test_pilar_partido_no_piso_e_continuo():
    """Dois lances do mesmo perfil contam como uma peça só até a ponta; com outro perfil, o lance acaba no piso."""
    from types import SimpleNamespace

    from estructo.geometria.pecas_de_aco import PrismaDeAco
    R = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])
    lance = lambda a, b, nome: PrismaDeAco("P", np.zeros(3), R, (), a, b, (), nome)  # noqa: E731
    s = SimpleNamespace(ponto=lambda x, y, z: np.array([x, y, z]))
    f = SimpleNamespace(id="P", face=0.0, z=4.0)
    q = ap.prisma_da_fixacao(s, f, [lance(0.0, 3.0, "A"), lance(3.0, 6.0, "A"), lance(6.0, 9.0, "B")])
    assert (q.s0, q.s1, q.nome) == (0.0, 6.0, "A")


def test_no_suporte_da_longarina_entra_quem_sobe():
    """A longarina por fora do pilar apoia-se no suporte (AS.9e e MET.9): a força nele é a da ponta dela, com a escada, em cada uma das três vezes. A do outro
    alinhamento, sem escada, repete as mesmas."""
    from estructo.aco import suportes_do_edificio as sde
    p, e = _galpao(2)
    _nas_longarinas(e, encosto=cj.POR_FORA_DO_PILAR)
    v = _verificador(p, e)
    leitor = sde._Leitor(v)
    n = len(leitor.nomes) // 3
    assert leitor.nomes[n] == leitor.nomes[0] + ap.SOMA
    k = next(k for k, q in enumerate(v.pecas) if q.tipo == "Longarina" and k in v._da_escada)
    outra = next(k for k, q in enumerate(v.pecas) if k not in v._da_escada and q.barras[0].id in leitor.onde)
    assert len(leitor.esforcos(k)) == len(leitor.esforcos(outra)) == 3 * n
    assert leitor.esforcos(outra)[n:2 * n] == pytest.approx(leitor.esforcos(outra)[:n])
    # o cortante de cada combinação cresce, no sinal que tem, pelo que a escada soma na ponta
    menos, mais = v._da_escada[k]
    assert np.abs(leitor.esforcos(k)[n:2 * n, 0, 2]) == pytest.approx(np.abs(leitor.esforcos(k)[:n, 0, 2]) + max(-menos[0, 2], mais[0, 2]))
    r = v.resultado()
    assert any(x.tipo == ve.SUPORTE_DA_LONGARINA for x in r.suportes)


def test_na_chapa_de_no_entra_quem_sobe():
    """O contraventamento ao lado da escada leva parte da força: a chapa de nó dele tem as combinações com ela e nenhuma força menor que sem ela."""
    from estructo.aco import verificacao_chapas_de_no as vc
    maiores = []
    for com in (False, True):
        p, e = _galpao(3)
        _por(e, cj.VERTICAL, [(0.0, 5.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, 6.0), (0.0, 5.0, 6.0)], **LADO)
        if com:
            _nas_longarinas(e)
        v = _verificador(p, e)
        ks = [k for k, q in enumerate(v.pecas) if q.tipo == "Contraventamento"]
        assert any(k in v._da_escada for k in ks) is com
        juntas = v.alinhados(ks)
        assert len({len(esf) for _n, esf in juntas}) == 1 and all(len(n) == len(esf) for n, esf in juntas)
        chapas, _faltam = vc.verificar(v, p, e)
        assert chapas and any(q.combinacao.endswith(ap.SOMA) for x in chapas for q in x.verificacoes) is com
        maiores.append(max(float(np.abs(esf[..., 0]).max()) for _n, esf in juntas))
    assert maiores[1] > maiores[0]


def test_misturar_comprime_uma_e_traciona_a_outra():
    # duas peças com N = 1 e 2; a escada soma ∓0,5 na primeira e ∓0,3 na segunda
    f = np.array([[1.0, 2.0], [0.5, 1.7], [1.5, 2.3]])
    g, nomes = ap.misturar(f, ["C", "C+", "C+"])
    assert g[3:].tolist() == [[0.5, 2.3], [1.5, 1.7]] and nomes == ["C", "C+", "C+", "C+", "C+"]
    um, nomes = ap.misturar(f[:, :1], ["C", "C+", "C+"])
    assert um.tolist() == f[:, :1].tolist() and len(nomes) == 3


def test_no_travamento_a_escada_comprime():
    """A força que a peça pede de quem a trava (NBR 8800:2024, 4.12) sai da normal dela: com a escada, é a combinação mais a compressão de quem sobe."""
    p, e = _galpao(2)
    _no_pilar(e)
    v = _verificador(p, e)
    k = max((k for k, q in enumerate(v.pecas) if k in v._da_escada and len(q.barras) and k not in v._do_conjunto), key=lambda k: float(-v._da_escada[k][0][:, 0].min()))
    menos, b, n = v._da_escada[k][0][:, 0], v.pecas[k].barras[0], len(v._nomes)
    assert menos.min() < -0.1
    aqui = np.array([x.barra == b.id for x in v._estacoes[k][0]])
    assert v._travamento._esforcos(b)[:n, :, 0] == pytest.approx(v._do_portico(k)[:n, aqui, 0] + menos[aqui])


def test_combinacoes_do_no_com_escada_numa_peca_so():
    """Na ligação e na base, a peça sem a escada entra com a combinação de sempre, e a que tem a força do corrimão, com a dela."""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    com, sem = ["C1", "C2", *("C1" + ap.SOMA, "C2" + ap.SOMA) * 2], ["C1", "C2"]
    nomes, a, b = lp._mesmas_combinacoes(com, sem)
    assert nomes == com and a == [0, 1, 2, 3, 4, 5] and b == [0, 1, 0, 1, 0, 1]
    assert lp._mesmas_combinacoes(sem, com)[1:] == ([0, 1, 0, 1, 0, 1], [0, 1, 2, 3, 4, 5])          # a escada só na outra barra também conta
    corrimao = ["C1", "C1" + ap.NO_CORRIMAO, "C1" + ap.NO_CORRIMAO]
    nomes, a, b = lp._mesmas_combinacoes(["C1", *["C1" + ap.SOMA] * 2], corrimao)
    assert nomes[:3] == ["C1", *["C1" + ap.SOMA] * 2] and b[:3] == [0, 1, 2] and a[3:] == [1, 2]
    assert lp._mesmas_combinacoes(["C1"], ["C3"]) is None
