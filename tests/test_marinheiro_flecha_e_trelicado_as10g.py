"""AS.10g: flecha dos perfis e pilar treliçado inteiro com quem sobe na escada marinheiro, e solda do braço direto no perfil. As contas de referência estão feitas à mão em
cada teste."""
from __future__ import annotations

import itertools
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import apoio_marinheiro as ap
from estructo.aco import marinheiro as am
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G
from estructo.aco.secoes import secao
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.barras_metalicas import BarraMetalica
from tests.test_escada_marinheiro_apoio_as10c import _galpao, _nas_longarinas, _no_pilar, _verificador
from tests.test_escada_marinheiro_as10 import GAMAS, LADO
from tests.test_macros_metalicas_met20d import _por
from tests.test_pilar_trelicado_met20f import _mastro


def _por_nome(v, k):
    return {q.nome: q for q in v.peca(k).verificacoes}


# --- em serviço -------------------------------------------------------------------------------------------------------
def test_reacoes_em_servico_sem_o_gama():
    """Pessoa num degrau: o peso da escada e 2,5 kN, sem 1,25 nem 1,50. O ensaio da gaiola já entra com 1,0."""
    _p, e = _galpao(2)
    x = am.resolvida(e, _nas_longarinas(e), GAMAS)
    peso = sum(x.m.peso.values())
    total = sum(r[:, 2] for r in x.em_servico.values())
    assert len(total) == len(x.nomes)
    i, j = x.nomes.index("Pessoa no degrau 5"), next(k for k, n in enumerate(x.nomes) if n.startswith("1 kN no arco"))
    assert total[i] == pytest.approx(peso + 2.5) and total[i + len(total) // 2] == pytest.approx(peso + 2.5)
    assert total[j] == pytest.approx(peso + 1.0)


# --- flecha -----------------------------------------------------------------------------------------------------------
def _pela_curvatura(x, m, ei):
    """A flecha em relação à reta entre as pontas, de w″ = M/EI, integrado duas vezes (trapézios em malha fina)."""
    fina = np.linspace(x[0], x[-1], 20001)
    _x, onde = np.unique(x, return_index=True)
    k, d = np.interp(fina, x[onde], m[onde]) / ei, fina[1] - fina[0]
    giro = np.concatenate([[0.0], np.cumsum((k[1:] + k[:-1]) / 2) * d])
    w = np.concatenate([[0.0], np.cumsum((giro[1:] + giro[:-1]) / 2) * d])
    return np.interp(x, fina, w - w[-1] * (fina - fina[0]) / (fina[-1] - fina[0]))


def test_flecha_da_longarina_pela_curvatura():
    """O que a escada soma à flecha é a dupla integral do momento em serviço dela; o pior caso soma-se ao da combinação rara."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    (k,) = v.da_peca(x.s.fixacoes[1].id)
    peca, (ests, xs, _b), s = v.pecas[k], v._estacoes[k], secao(v.pecas[k].perfil)
    (w,) = v._descidas_da_escada(k, peca, ests, (0.0, 0.0, -1.0))
    relativa = w - w[:, :1] - (w[:, -1:] - w[:, :1]) * xs / peca.L
    # o momento de projeto de cada caso, com o γ: o peso (1,25) e a pessoa (1,50) separam-se por dois casos
    grupos = [(b.id, [q for q in ests if q.barra == b.id]) for b in peca.barras]
    (esf,) = v.marinheiros.por_caso(grupos)
    so_peso = 1.25 * am.resolver(x.m, [{n: (0.0, 0.0, -q, 0.0, 0.0, 0.0) for n, q in x.m.peso.items()}])[1][next(iter(x.m.presos))][0, 2]
    assert so_peso > 0.0
    i, j = x.nomes.index("Pessoa no degrau 9"), x.nomes.index("Pessoa no degrau 5")
    # na diferença de dois casos o peso some e fica só a pessoa: divide-se por 1,50
    dele = _pela_curvatura(xs, (esf[i, :, 5] - esf[j, :, 5]) / 1.5, 1e3 * E * s.iy)
    assert np.abs(dele).max() > 1e-4
    assert np.abs(relativa[i] - relativa[j]) == pytest.approx(np.abs(dele), rel=1e-3, abs=2e-6)


def test_flecha_com_a_escada_nao_e_menor_que_caso_a_caso():
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)
    v = _verificador(p, e)
    (k,) = v.da_peca(v.marinheiros.resolvidas[c.id].s.fixacoes[1].id)
    peca, (ests, xs, _b) = v.pecas[k], v._estacoes[k]
    com = _por_nome(v, k)["Flecha"]
    (w,), rara = v._descidas_da_escada(k, peca, ests, (0.0, 0.0, -1.0)), v._deslocamentos(k, peca, ests, (0.0, 0.0, -1.0))
    maior = 0.0
    for comb in v._raras_da(k):
        total = sum(f * rara[n] for n, f in comb.parcelas) + w
        maior = max(maior, float(np.abs(total - total[:, :1] - (total[:, -1:] - total[:, :1]) * xs / peca.L).max()))
    assert com.solicitante == pytest.approx(1e3 * maior, rel=1e-6) and com.combinacao.endswith(ap.SOMA) and com.resistente == pytest.approx(1e3 * peca.L / 250)
    v.marinheiros.em_servico = []
    v._w.clear()
    v._w_da_escada.clear()
    assert _por_nome(v, k)["Flecha"].solicitante < com.solicitante and not _por_nome(v, k)["Flecha"].combinacao.endswith(ap.SOMA)


# --- movimento da face ------------------------------------------------------------------------------------------------
def test_giro_com_as_pontas_seguras():
    """T = 1 kN·m no meio de 5 m. Tubo: T·L/(4·G·J). I com empenamento livre nas pontas: T·L/(4GJ)·(1 − tanh(λ)/λ), λ = L/2a (Vlasov). Em balanço, T·x/(G·J)."""
    tubo, i, L = secao("TQ 100 × 3,00"), secao("W 200 × 15,0"), 5.0
    um = [(L / 2, np.array([1.0]))]
    gj = lambda s: 1e3 * G * s.j  # noqa: E731
    assert ap.giro(tubo, L, um, L / 2, "")[0] == pytest.approx(L / (4 * gj(tubo)))
    lam = L / 2 / math.sqrt(E * i.cw / (G * i.j))
    assert ap.giro(i, L, um, L / 2, "")[0] == pytest.approx(L / (4 * gj(i)) * (1 - math.tanh(lam) / lam))
    # simétrico, e zero na ponta
    assert ap.giro(i, L, [(1.0, np.array([1.0]))], 3.0, "")[0] == pytest.approx(ap.giro(i, L, [(3.0, np.array([1.0]))], 1.0, "")[0])
    assert ap.giro(i, L, um, 0.0, "")[0] == pytest.approx(0.0, abs=1e-12)
    assert ap.giro(tubo, L, [(3.0, np.array([1.0]))], 4.0, "j")[0] == pytest.approx(3.0 / gj(tubo))
    assert ap.giro(tubo, L, [(3.0, np.array([1.0]))], 4.0, "i")[0] == pytest.approx(1.0 / gj(tubo))


def test_movimento_da_face_na_longarina():
    """Na longarina Ue com a escada na mesa, o giro vezes o braço passa da flecha: ela torce muito. O tubo quase não gira. Limite: o vão sobre 250, o da flecha dela."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)
    v = _verificador(p, e)
    (k,) = v.da_peca(v.marinheiros.resolvidas[c.id].s.fixacoes[1].id)
    r, tubo = _por_nome(v, k)[ap.MOVIMENTO], {q.nome: q for q in v.peca(k, "TQ 150 × 4,75").verificacoes}[ap.MOVIMENTO]
    assert r.resistente == pytest.approx(1e3 * v.pecas[k].L / 250) and r.combinacao.startswith(("Pessoa no degrau", "Mão no alto"))
    assert not r.ok and tubo.ok and tubo.solicitante < r.solicitante / 5


def test_movimento_a_mao_num_caso():
    """A flecha do eixo nos dois rumos mais θ × r. A face fica em r = (−0,100; 0; +0,0708) m do centro de torção (teste da AS.10c): com θ em torno de +y ela anda
    +0,0708·θ em x e +0,100·θ em z. Quem sobe pesa do lado de −x, o que dá θ < 0 e faz a face descer mais que o eixo."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    (k,) = v.da_peca(x.s.fixacoes[1].id)
    peca, (ests, xs, _b), s = v.pecas[k], v._estacoes[k], secao(v.pecas[k].perfil)
    caso = x.nomes.index("Pessoa no degrau 9, fixações girando")
    L, nos = peca.L, [n for n, (i, _l) in x.m.presos.items() if i == 1]
    ys = {n: float(x.s.ponto(*x.m.nos[n])[1]) for n in nos}
    # a força no perfil é a reação com o sinal trocado, e x da escada aponta para −x do edifício: Fx = +Rx, Fz = −Rz. Em torno de +y, T = rz·Fx − rx·Fz
    torque = {n: 0.0708 * x.em_servico[n][caso, 0] - 0.100 * x.em_servico[n][caso, 2] for n in nos}
    aqui = max(ys.values())
    teta = ap.giro(s, L, [(ys[n], np.array([torque[n]])) for n in nos], aqui, "")[0]
    i = next(i for i, xi in enumerate(xs) if abs(xi - aqui) < 1e-3)
    desce, sai = (v._descidas_da_escada(k, peca, ests, para)[0][caso] for para in ((0.0, 0.0, -1.0), (1.0, 0.0, 0.0)))
    w, u = (q[i] - q[0] - (q[-1] - q[0]) * xs[i] / L for q in (desce, sai))
    achado = next(m for q in v.marinheiros.movimentos(v, k, peca) for m in q if m[0] == pytest.approx(aqui, abs=2e-3))
    assert teta < 0 < w and achado[1][caso] == pytest.approx(math.hypot(w - 0.100 * teta, u + 0.0708 * teta), rel=2e-3)


def test_movimento_no_pilar_e_sem_escada():
    p, e = _galpao(2)
    c = _no_pilar(e)
    v = _verificador(p, e)
    (k,) = v.da_peca(v.marinheiros.resolvidas[c.id].s.fixacoes[0].id)
    r = _por_nome(v, k)
    assert r[ap.MOVIMENTO].ok and r[ap.MOVIMENTO].solicitante > 0.01 and "Flecha" not in r
    # a peça vizinha não segura a escada
    assert all(ap.MOVIMENTO not in _por_nome(v, i) for i in range(len(v.pecas)) if i != k)


def _com_pilar(cortes=(), topo=True, perfil="W 150 × 13,0", descem=False, balanco=False, h=6.0, x=0.0, y=2.5):
    """Um pilar a mais, emendado nas alturas `cortes`, com a escada nele; `topo`: articulado na viga do alto, ou engastado na base e solto."""
    p, e = _galpao(2)
    zs = [0.0, *cortes, h]
    for i, (a, b) in enumerate(itertools.pairwise(zs)):
        pontas, solto = ((x, y, a), (x, y, b)), (topo and a == 0.0, topo and b == h)
        if descem:
            pontas, solto = pontas[::-1], solto[::-1]
        e.barras_metalicas.append(BarraMetalica(f"PE{i}", inicio=pontas[0], fim=pontas[1], perfil=perfil if isinstance(perfil, str) else perfil[i], funcao=bm.PILAR, articulada_inicio=solto[0], articulada_fim=solto[1]))
    if balanco:
        e.barras_metalicas.append(BarraMetalica("BL", inicio=(x, y, 3.0), fim=(x + 1.5, y, 3.0), perfil="W 150 × 13,0", articulada_inicio=False, articulada_fim=False))
    _por(e, cj.MARINHEIRO, [(x, y, 0.0), (x, y, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL, **(LADO if topo else {}))
    v = _verificador(p, e)
    return v, [k for k, q in enumerate(v.pecas) if q.elemento.nome.startswith("PE")]


def _movimentos(v, ks):
    return [m for k in ks for q in v.marinheiros.movimentos(v, k, v.pecas[k]) for m in q]


@pytest.mark.parametrize("perfil", ["W 150 × 13,0", "Ue 150 × 60 × 20 × 3,00"])
@pytest.mark.parametrize("valores", [{"cortes": (3.0,)}, {"cortes": (3.0,), "descem": True}, {"balanco": True}])
def test_pilar_emendado_mede_se_entre_os_apoios(perfil, valores):
    """A emenda e a barra em balanço que chega a ele não são apoio: o movimento e o limite são os do pilar inteiro, como na barra única. No rumo da viga do alto ele vence
    6 m; de través, onde nada segura o topo, conta como balanço."""
    inteiro, partes = _com_pilar(perfil=perfil, descem=valores.get("descem", False)), _com_pilar(perfil=perfil, **valores)
    assert len(inteiro[1]) == 1 and len(partes[1]) > 1
    um, varios = _movimentos(*inteiro), _movimentos(*partes)
    assert {round(m[2], 3) for m in um} == {round(m[2], 3) for m in varios} == {6.0, 12.0}
    a, b = (max(float(m[1].max()) for m in q) for q in (um, varios))
    assert b == pytest.approx(a, rel=0.12 if "balanco" in valores else 1e-3)
    assert any(ap.MOVIMENTO in _por_nome(partes[0], k) for k in partes[1])


def test_topo_so_apoiado_na_viga_mede_se_tambem_da_reta():
    """Pé e topo articulados, e a viga do alto de través, que não conta como travamento: o topo quase não anda e quem flete é o vão. O eixo e o giro medem-se também da reta
    entre a base e o topo, com 6000/250 = 24 mm, e o Ue não passa."""
    v, (k,) = _com_pilar(perfil="Ue 150 × 60 × 20 × 3,00")
    q = _por_nome(v, k)[ap.MOVIMENTO]
    ests, xs, _b = v._estacoes[k]
    w = v._andar(ests)[0] @ np.asarray(v._juncoes.eixos[v.pecas[k].barras[0].id][2], float)
    assert q.resistente == pytest.approx(24.0) and not q.ok
    eixo = np.abs(w - w[:, :1] - (w[:, -1:] - w[:, :1]) * xs / 6.0).max()
    assert q.solicitante > 1e3 * eixo > 0.0


def test_pilar_de_topo_livre_mede_se_da_base():
    """Engastado na base e solto no alto: o eixo conta em relação à base, com o limite do balanço, 2·7000/250 = 56 mm (Tabela B.1, nota a). Na flexão, no plano da alma (x), um
    momento M e uma força F no alto dão M·z²/2EI + F·z²·(3z′ − z)/6EI; aqui, a dupla integral do momento da escada."""
    v, (k,) = _com_pilar(topo=False, perfil="W 200 × 35,9", h=7.0, x=-3.0, y=2.0)
    x = next(iter(v.marinheiros.resolvidas.values()))
    peca, (ests, xs, _b), s = v.pecas[k], v._estacoes[k], secao("W 200 × 35,9")
    mov = v.marinheiros.movimentos(v, k, peca)[0]
    assert {m[2] for m in mov} == {14.0, 7.0} and _por_nome(v, k)[ap.MOVIMENTO].resistente == pytest.approx(56.0)
    assert _por_nome(v, k)[ap.MOVIMENTO].solicitante == pytest.approx(1e3 * max(float(m[1].max()) for m in mov if m[2] == 14.0))
    (esf,) = v.marinheiros.por_caso([(b.id, [q for q in ests if q.barra == b.id]) for b in peca.barras])
    i, j = x.nomes.index("Pessoa no degrau 15"), x.nomes.index("Pessoa no degrau 5")
    fina = np.linspace(0.0, 7.0, 20001)
    _x, um = np.unique(xs, return_index=True)
    m = np.interp(fina, xs[um], (esf[i, um, 4] - esf[j, um, 4]) / 1.5) / (1e3 * E * s.ix)
    giro = np.concatenate([[0.0], np.cumsum((m[1:] + m[:-1]) / 2) * (fina[1] - fina[0])])
    w = np.concatenate([[0.0], np.cumsum((giro[1:] + giro[:-1]) / 2) * (fina[1] - fina[0])])
    alto = max(mov[::4], key=lambda q: q[0])                 # o primeiro de cada braço é o plano da alma
    assert abs(alto[1][i] - alto[1][j]) == pytest.approx(abs(float(np.interp(alto[0], fina, w))), rel=0.01)


def test_pilar_de_dois_perfis_avisa():
    v, ks = _com_pilar(cortes=(3.0,), perfil=("Ue 150 × 60 × 20 × 3,00", "Ue 150 × 60 × 20 × 2,65"))
    assert all(ap.MOVIMENTO not in _por_nome(v, k) for k in ks)
    assert any("mais de um perfil" in a for a in v.resultado().avisos)


def test_banzo_do_trelicado_livre_mede_se_da_base():
    """O pilar treliçado solto no alto: o banzo anda com o pilar inteiro, medido da base, e o limite é o do balanço, 2·8000/250 = 64 mm."""
    p, e = _mastro()
    _por(e, cj.MARINHEIRO, [(0.3, 0.0, 0.0), (0.3, 0.0, 7.0)], lado=cj.NA_FRENTE, fixacao=cj.NO_PERFIL)
    v = _verificador(p, e)
    ids = {f.id for x in v.marinheiros.resolvidas.values() for f in x.s.fixacoes}
    (k,) = [k for i in ids for k in v.da_peca(i)]
    r, w = _por_nome(v, k)[ap.MOVIMENTO], v._andar(v._estacoes[k][0])[0]
    x = v.marinheiros.movimentos(v, k, v.pecas[k])[0]
    assert r.resistente == pytest.approx(64.0)
    # o eixo, da base ao braço do alto: fora do plano da treliça os dois banzos fletem como barras soltas, e ali anda mais
    alto = max(q[0] for q in x)
    i = int(np.abs(v._estacoes[k][1] - alto).argmin())
    eixo = 1e3 * np.abs(w[:, i] - w[:, 0]).max(axis=0)
    assert eixo[1] > eixo[0] and r.solicitante == pytest.approx(float(eixo[1]), rel=0.1)


def test_duas_escadas_somam_o_movimento():
    p, e = _galpao(2)
    c = _nas_longarinas(e, 1.5, linhas=0)
    um = _verificador(p, e)
    _nas_longarinas(e, 3.5, linhas=0)
    dois = _verificador(p, e)
    ident = um.marinheiros.resolvidas[c.id].s.fixacoes[1].id
    a, b = (_por_nome(v, v.da_peca(ident)[0])[ap.MOVIMENTO].solicitante for v in (um, dois))
    assert 1.2 * a < b < 2.0 * a


# --- pilar treliçado inteiro ------------------------------------------------------------------------------------------
def _entre_trelicados(carga=100.0, **valores):
    """Dois pilares treliçados a 5 m, três barras entre eles e a escada no meio delas."""
    p, e = _mastro(carga=carga, **valores)
    macro = cj.ConjuntoMetalico("PT2", cj.PILAR, [(0.0, 5.0, 0.0), (0.0, 5.0, 8.0)], parametros=valores)
    cm.aplicar(e, cj.lancar(e, macro))
    for i, n in enumerate((3, 7, 11), 1):
        z = 8.0 / 14 * n
        e.barras_metalicas.append(BarraMetalica(f"T{i}", inicio=(0.3, 0.0, z), fim=(0.3, 5.0, z), perfil="TQ 150 × 4,75"))
    c = _por(e, cj.MARINHEIRO, [(0.3, 2.5, 0.0), (0.3, 2.5, 7.0)], lado=cj.NA_FRENTE, fixacao=cj.NO_PERFIL, **LADO)
    return p, e, c


def _inteiro(v, nome="PT1"):
    (r,) = [v._pilar_inteiro(*c) for c in v.conjuntos if c[1].nome == nome]
    return {q.nome: q for q in r.verificacoes}


def test_pilar_trelicado_leva_quem_sobe():
    """Cada um dos dois pilares leva metade da escada, no meio do vão: a compressão do conjunto cresce de (1,25·peso + 1,50·2,5)/2, mais o que o engaste reparte entre os
    banzos e as diagonais, que na soma se anula."""
    p, e, c = _entre_trelicados()
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    com = _inteiro(v)
    v.marinheiros._casos.clear()
    sem = {c[1].nome: c for c in v.conjuntos}["PT1"]
    base = max(float(q[1][:len(v._nomes)].max()) for q in sem[4])
    metade = (1.25 * sum(x.m.peso.values()) + 1.5 * 2.5) / 2
    assert com["Compressão do conjunto"].combinacao.endswith(ap.SOMA)
    assert com["Compressão do conjunto"].solicitante - base == pytest.approx(metade, rel=0.05)


@pytest.mark.parametrize("valores", [{}, {"banzos": "4"}, {"trelicado": cj.TRAVESSAS}])
def test_trelicado_nao_menor_que_caso_a_caso(valores):
    """Cada combinação com cada caso da escada, sem envoltória, na 2ª ordem do conjunto: nem o pilar inteiro nem o banzo ficam abaixo dela."""
    p, e, _c = _entre_trelicados(**valores)
    v = _verificador(p, e)
    onde = {q.elemento.id: k for k, q in enumerate(v.pecas)}
    grupos = [(b.id, [q for q in v._estacoes[i][0] if q.barra == b.id]) for i, q in enumerate(v.pecas) for b in q.barras]
    (esf,) = v.marinheiros.por_caso(grupos)
    cortes = np.cumsum([0, *(len(q[0]) for q in v._estacoes)])
    for conjunto, q, _motivo, ks, _achados in v.conjuntos:
        centros = (np.arange(round(q.comprimento / q.painel)) + 0.5) * q.painel
        real = {k: (v._lineares(k)[:, None] + esf[None, :, cortes[k]:cortes[k + 1]]).reshape(-1, cortes[k + 1] - cortes[k], 6) for k in {*ks, *(onde[b.id] for b, _e, _p in q.alma)}}
        normais = np.stack([[np.interp(centros, v._estacoes[k][1], -n) for n in real[k][..., 0]] for k in ks])
        da_alma = np.zeros(normais.shape[1:])
        for b, _eixo, papel in q.alma:
            if papel == "Diagonal":
                reta = np.subtract(b.fim, b.inicio)
                da_alma[:, int(np.dot(np.add(b.inicio, reta / 2) - q.pe, q.t) / q.painel)] -= real[onde[b.id]][..., 0].mean(axis=1) * abs(float(reta @ q.t)) / b.comprimento
        r = _inteiro(v, q.nome)
        pior = conjunto.acrescimos(normais, centros, da_alma)
        n = max(float(a[1].max()) for a in pior)
        assert n <= r["Compressão do conjunto"].solicitante * (1 + 1e-9) and n == pytest.approx(r["Compressão do conjunto"].solicitante, rel=0.03)
        banzo = max(float((a[1] / len(ks) + (a[2] + a[3] + a[4]) / (q.h[a[0].eixo] * conjunto.lados)).max()) for a in pior)
        assert banzo <= r["Banzo mais comprimido"].solicitante * (1 + 1e-9) and banzo == pytest.approx(r["Banzo mais comprimido"].solicitante, rel=0.15)
        # e o que a 2ª ordem acrescenta com a escada chega às barras
        for i, k in enumerate(ks):
            a_mais = np.max([(a[3] + a[4]) / (q.h[a[0].eixo] * conjunto.lados) for a in pior], axis=0) if len(q.h) == 1 else 0.0
            fim = real[k][:, 0, 0] - a_mais
            assert v._esforcos(k)[:, 0, 0].min() <= fim.min() + 1e-6
        for b, eixo, papel in q.alma:                         # e às diagonais, o cortante dela: π·M/L por plano de alma
            if papel == "Diagonal":
                corte = max(float((math.pi * (a[3] + a[4]) / a[0].kl).max()) for a in pior if a[0].eixo == eixo) / conjunto.lados * b.comprimento / q.h[eixo]
                assert np.abs(v._esforcos(onde[b.id])[..., 0]).max() >= corte


def test_x_so_a_tracao_aperta_o_trelicado():
    """O contraventamento em X ao lado: o que a escada tira da diagonal frouxa comprime o banzo que é borda do painel, e entra no pilar inteiro."""
    p, e, _c = _entre_trelicados()
    _por(e, cj.VERTICAL, [(-0.3, 0.0, 0.0), (-0.3, 5.0, 0.0), (-0.3, 5.0, 8.0), (-0.3, 0.0, 8.0)], **LADO)
    v = _verificador(p, e)
    achou = False
    for conjunto, q, _motivo, ks, achados in v.conjuntos:
        for k in ks:
            do_x = -v._da_escada[k][0][:, 0] - np.maximum(-v.marinheiros.na_peca(k)[0][..., 0].min(axis=0), 0.0)
            if k in v._borda and do_x.max() > 0.05:
                achou = True
                n = len(v._nomes)
                dela = sum(np.maximum(-v.marinheiros.na_peca(i)[0][..., 0].min(axis=0), 0.0).min() for i in ks)
                assert max(float((a[1][n:] - a[1][:n]).min()) for a in achados) > 0.8 * do_x.min() + 0.5 * dela
    assert achou


# --- solda do braço ---------------------------------------------------------------------------------------------------
def test_filetes_do_braco():
    """Braço de 50 × 50 com filete de 3 mm. Na alma do W 200 × 15, plana entre os raios, o contorno todo. Numa face plana de 40 mm não há onde pôr os deitados: ficam os
    dois em pé, no comprimento dela. Com menos de 40 mm (NBR 8800:2024, 6.2.6.2), nada."""
    braco = secao("TQ 50 × 3,00")
    todo = ap.filetes_do_braco((-80.0, 80.0), braco, 3.0)
    assert len(todo) == 4 and sum(math.dist(*q) for q in todo) == pytest.approx(200.0)
    so_em_pe = ap.filetes_do_braco((-20.0, 20.0), braco, 3.0)
    assert [q for q in so_em_pe] == [((y, -20.0), (y, 20.0)) for y in (25.0, -25.0)]
    # a face acaba 10 mm acima do eixo do braço: o de baixo cabe, o de cima não
    um = ap.filetes_do_braco((-80.0, 20.0), braco, 3.0)
    assert len(um) == 3 and ((-25.0, -25.0), (25.0, -25.0)) in um
    assert ap.filetes_do_braco((-15.0, 15.0), braco, 3.0) is None


def test_face_plana():
    """Ue 200 × 75 × 25 × 2,65 na mesa: 75 menos as duas dobras de 5,3. TQ 100 × 3: 100 − 4·3. Tubo redondo e cantoneira: nenhuma."""
    assert ap.face_plana("Ue 200 × 75 × 25 × 2,65", True, False) == pytest.approx((-32.2, 32.2))
    assert ap.face_plana("TQ 100 × 3,00", False, False) == pytest.approx((-44.0, 44.0))
    a, b = ap.face_plana("W 200 × 15,0", False, False, na_alma=True)
    assert -a == b and 80.0 < b < 100 - 5.2
    assert ap.face_plana('L 2" × 1/4"', True, False) is None


def test_solda_do_braco_a_mao():
    """Contorno de 50 × 50: 2 kN para baixo dão 2000/200 = 10 N/mm; 0,05 kN·m em pé, com ∫z² = 2·50·25² + 2·50³/12 = 83 333 mm³, 0,05e6·25/83 333 = 15: √(10² + 15²) = 18,03."""
    linhas = ap.filetes_do_braco((-80.0, 80.0), secao("TQ 50 × 3,00"), 3.0)
    assert ap.grupo_de_filetes("", linhas, (0.0, 0.0, -2.0), (0.0, 0.05, 0.0), 3.0, 485.0).sd == pytest.approx(18.03, rel=1e-3)


@pytest.mark.parametrize("prender, tem", [(cj.SOLDADO, True), (cj.PARAFUSADO, False)])
def test_solda_do_braco_no_edificio(prender, tem):
    p, e = _galpao(2)
    _nas_longarinas(e, prender=prender)
    r = _verificador(p, e).resultado()
    fixacao = {q.nome: q for q in next(x for x in r.perfis if x.nome == "EM1-fixação").verificacoes}
    assert (ap.SOLDA_DO_BRACO in fixacao) == tem
    assert not any("solda do braço direto" in a for a in r.avisos)


def test_solda_do_braco_no_edificio_a_mao():
    """O contorno do braço de 50 × 50: 200 mm, ∫z² = ∫y² = 2·50·25² + 2·50³/12 = 83 333 mm³ e o polar, o dobro. Em cada canto, com a reação da escada (x para fora da face,
    y para o lado, z para cima), já com o γ: qx = Fx/200 ± My·25/I ± Mz·25/I, qy = Fy/200 ∓ Mx·25/Ip e qz = Fz/200 ± Mx·25/Ip."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, prender=cj.SOLDADO)
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    r = next(q for q in v.resultado().perfis if q.nome == "EM1-fixação")
    solda = next(q for q in r.verificacoes if q.nome == ap.SOLDA_DO_BRACO)
    d, maior = 25.0, 0.0
    inercia = 2 * 2 * d * d * d + 2 * (2 * d) ** 3 / 12
    for n, (k, _lado) in x.m.presos.items():
        assert k in x.apoios
        fx, fy, fz = 1e3 * x.reacoes[n][:, :3].T
        mx, my, mz = 1e6 * x.reacoes[n][:, 3:].T
        for a, b in itertools.product((d, -d), repeat=2):
            qx, qy, qz = fx / (8 * d) + my * b / inercia - mz * a / inercia, fy / (8 * d) - mx * b / (2 * inercia), fz / (8 * d) + mx * a / (2 * inercia)
            maior = max(maior, float(np.sqrt(qx * qx + qy * qy + qz * qz).max()))
    assert solda.solicitante == pytest.approx(maior, rel=1e-6)


def test_sem_face_para_o_braco_avisa():
    """No tubo redondo não há face plana."""
    p, e = _galpao(2)
    c = _nas_longarinas(e, prender=cj.SOLDADO)
    v = _verificador(p, e)
    x = v.marinheiros.resolvidas[c.id]
    q = x.apoios[1]
    assert ap.face_do_braco(x.s, x.s.fixacoes[1], q) is not None
    assert ap.face_do_braco(x.s, x.s.fixacoes[1], replace(q, nome='TC 33,70 × 2,00')) is None


# --- avisos -----------------------------------------------------------------------------------------------------------
def test_avisos_que_saem():
    p, e, _c = _entre_trelicados()
    avisos = _verificador(p, e).resultado().avisos
    assert not any("flecha dos perfis" in a or "pilar treliçado inteiro" in a for a in avisos)


def test_barra_emendada_avisa_o_movimento():
    p, e = _galpao(2)
    c = _nas_longarinas(e, linhas=0)
    b = next(q for q in e.barras_metalicas if q.id == am.resolvida(e, c, GAMAS).s.fixacoes[1].id)
    corte = tuple(a + (z - a) * 0.52 for a, z in zip(b.inicio, b.fim))
    outra = replace(b, id="outra", nome="metade", inicio=corte, articulada_inicio=False)
    b.fim, b.articulada_fim = corte, False
    e.barras_metalicas.append(outra)
    v = _verificador(p, e)
    assert ap.MOVIMENTO not in _por_nome(v, v.da_peca(b.id)[0])
    assert any("movimento da face" in a and b.nome in a for a in v.resultado().avisos)
