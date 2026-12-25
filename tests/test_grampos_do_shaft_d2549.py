"""CT.10 (D-2549): o arranjo simplificado dos estribos junto dos shafts: um grampo só e nenhum cruzando outro. Oráculos à mão."""
from __future__ import annotations

import math
from types import SimpleNamespace as N

import pytest

from estructo.lajes import estribos_do_shaft as eds
from estructo.lajes import grampos_do_shaft as gs
from estructo.lajes import processamento as pl
from estructo.modelo import Criterio

E = eds.EPS
PAR = N(cobrimento=0.025, fck=30.0)
OP = eds.Opcoes(arranjo=eds.UM_GRAMPO)


def _processar(*criterios):
    from tools import sonda_trelicada_shaft_tqs as so
    proj = so.projeto()
    ed = proj.edificios[0]
    proj.criterios += [Criterio(c, v, "edifício", ed.id) for c, v in criterios]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res = pl.processar_pavimento(proj, ed, pav.id)
    return ed, pav, res, {x.nome: x for x in res.lajes.values()}


@pytest.fixture(scope="module")
def piso():
    # os cortantes dos grampos são os da malha com a barra na sobra de 4 cm até a viga; o TQS não a tem (D-2947)
    return _processar(("grelha_trelicada_borda_estreita_tqs", 0.0))


@pytest.fixture(scope="module")
def piso_norma():
    return _processar(("lajes_trelicada_estribo_espacamento", eds.PELA_NORMA))


def _grampos(f):
    """Os segmentos (x0, y0, x1, y1) da planta, refeitos aqui a partir do início, do espaçamento e da quantidade."""
    e, c, meia = f.estribo, f.coords[0], f.faixa / 2 - 0.025
    us = [min(e.inicio, e.fim) + (i + 0.5) * e.s for i in range(e.quantidade)]
    return [(u, c - meia, u, c + meia) if f.direcao == "x" else (c - meia, u, c + meia, u) for u in us]


def _distribuir(bloco=None, angulo=0.0):
    """As mesmas lajes com outro bloco ou com as vigotas na outra direção."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo import enchimentos as en
    from tools import obra_padrao_lajes_tqs as obra
    from tools import sonda_trelicada_shaft_tqs as so
    proj = obra.projeto_lajes(uni=True)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    for k, laje in enumerate(pav.lajes, 1):
        if laje.nome in so.SHAFTS:
            x, y = min(q[0] for q in laje.contorno), min(q[1] for q in laje.contorno)
            a, b, c, d = so.SHAFTS[laje.nome]
            pav.aberturas.append(el.Abertura(f"A{k}", laje_id=laje.id, contorno=[(x + a, y + b), (x + c, y + b), (x + c, y + d), (x + a, y + d)]))
    item = en.item_de_enchimento_tqs(bloco or so.BLOCO, 0.13, False)
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [x.id for x in pav.lajes], item, 0.04, angulo, en.CriteriosDistribuicao()))
    res = pl.processar_pavimento(proj, ed, pav.id)
    return ed, pav, res, {x.nome: x for x in res.lajes.values()}


@pytest.fixture(scope="module")
def piso_y():
    """As vigotas em y: o papel das duas direções troca."""
    r = _distribuir(angulo=90.0)
    assert all(lp.trelicada.direcao == "y" for lp in r[3].values())
    return r


@pytest.mark.parametrize("caso", ["piso", "piso_norma", "piso_y"])
def test_nenhum_grampo_cruza_outro(caso, request):
    lajes = request.getfixturevalue(caso)[3]
    for lp in lajes.values():
        for f in lp.estribos_do_shaft:
            for g in lp.estribos_do_shaft:
                if (f.direcao, g.direcao) != ("x", "y"):
                    continue
                for x0, y0, _x, y1 in _grampos(f):
                    for a0, b0, a1, _b in _grampos(g):
                        assert not (a0 - 0.01 < x0 < a1 + 0.01 and y0 - 0.01 < b0 < y1 + 0.01), (lp.nome, f.coords, g.coords)
        assert not [a for a in lp.avisos if "se cruzam" in a or "VRd1" in a and "sem nervura que o arme" not in a
                    or "grampos não bastam" in a]             # o maciço sem nervura (D-2546) é outro aviso


def test_um_grampo_so(piso):
    fs = [f for lp in piso[3].values() for f in lp.estribos_do_shaft]
    assert {(f.estribo.phi, f.estribo.ramos, f.estribo.base_cm) for f in fs} == {(8.0, 1, 4)}
    # c/10, e c/5 só nos dois jogos do shaft da L4 em que duas linhas c/10 (10,05 cm²/m) não bastam aos dois cortantes
    assert sorted(round(f.estribo.asw_calc, 1) for f in fs if f.estribo.s < 0.099) == [10.1, 12.9]
    assert {round(f.estribo.s, 3) for f in fs} == {0.10, 0.05}
    assert {(f.direcao, f.estribo.altura_cm) for f in fs} == {("x", 11), ("y", 8)}          # só a perna muda, com a altura da peça
    # uma linha por barra: nunca mais linhas do que cabem a 4 cm uma da outra
    assert all(f.estribo.linhas <= 1 + math.floor((f.faixa - 0.05) / 0.04 + 1e-6) for f in fs)


def _capacidade(f):
    """kN/m que o jogo resiste por metro de largura, à mão, 17.4.2.2: 0,6·fctd·d + Asw/(s·b)·0,9·d·fywd, com fctd = 0,21·30^(2/3)/1,4 =
    1,448 MPa e fywd = 250 (h 13) ou 259,25 MPa (h 16); d = 13 cm nas tiras e vigotas (h 16) e 10 nas transversais (h 13)."""
    e, h16 = f.estribo, f.estribo.altura_cm == 11
    d, asw = (0.13 if h16 else 0.10), e.linhas * e.ramos * math.pi * (e.phi / 1000) ** 2 / 4 / e.s
    return 0.6 * 0.21 * 30 ** (2 / 3) / 1.4 * 1e3 * d + asw / f.faixa * 0.9 * d * (259250.0 if h16 else 250000.0)


def _alcanca(f, k: int, u: float, t: float) -> bool:
    """O ponto (u ao longo de k, t atravessado) está a menos de meio espaçamento de um grampo do jogo."""
    a, c = (u, t) if (f.direcao == "x") == (k == 0) else (t, u)
    u0, u1 = sorted((f.estribo.inicio, f.estribo.fim))
    return u0 - 0.055 <= a <= u1 + 0.055 and abs(c - f.coords[0]) <= f.faixa / 2 + 0.055


@pytest.mark.parametrize("caso", ["piso", "piso_norma", "piso_y"])
def test_todo_cortante_acima_de_vrd1_tem_grampo_que_basta(caso, request):
    """Cada estação da grelha com V > VRd1 da peça, nas vigotas, tiras e transversais dos blocos, tem ao alcance um jogo (o dela ou, nas
    duas primeiras, o da transversal que a cruza) que resiste a V/b; e cada cruzamento tem o jogo da transversal que resiste a ele."""
    _ed, _pav, res, lajes = request.getfixturevalue(caso)
    vistos = {"vigota": 0, "tira": 0, "transversal": 0, "cruzamento": 0}
    for lp in lajes.values():
        fs, dv = lp.estribos_do_shaft, lp.trelicada.direcao
        k, dn = (0, "y") if dv == "x" else (1, "x")

        def conferir(tipo, kk, u, t, por_metro, direcao=None, lp=lp, fs=fs):
            perto = [f for f in fs if _alcanca(f, kk, u, t) and direcao in (None, f.direcao)]
            assert perto, (tipo, lp.nome, u, t)
            assert max(map(_capacidade, perto)) >= 0.985 * por_metro, (tipo, lp.nome, u, t)         # d da vigota: 13,1 a 13,2
            vistos[tipo] += 1
        ls = eds.linhas(res.grelha, lp.laje_id, dv)
        for v in lp.trelicada.vigotas:
            for q in ls:
                if v.estribada and v.trecho and abs(q.coord - v.linha_grelha) < 2e-3:
                    for u, x in q.perfil:
                        if v.trecho[0] + 0.14 < u < v.trecho[1] - 0.001 and x > v.vrd1 + 0.01:
                            conferir("vigota", k, u, v.coord, x / 0.09)
        for t in lp.tiras_do_shaft:
            a = t.armadura
            minhas = [q for q in ls if t.tira[0] < q.coord < t.tira[1] and q.b < t.tira[1] - t.tira[0] + 5e-3]
            for q in minhas:
                for u, x in q.perfil:
                    if a.estribada and t.vao[0] <= u <= t.vao[1] and len(minhas) * x > a.vrd1 + 0.01:
                        conferir("tira", k, u, sum(t.tira) / 2, len(minhas) * x / a.b)
        calha = [q for q in eds.linhas(res.grelha, lp.laje_id, dn) if q.calha]
        for n in lp.nervuras_do_bloco:
            for q in calha:
                if n.armadura.estribada and abs(q.coord - n.coord) < 0.01:
                    for u, x in q.perfil:
                        if n.inicio + 0.3 < u < n.fim - 0.3 and x > n.armadura.vrd1 + 0.01:
                            conferir("transversal", 1 - k, u, n.coord, x / n.armadura.b, dn)
        for c in lp.cruzamentos_do_shaft:
            for g in fs:
                if g.direcao == dn and c.de < g.coords[0] < c.ate and _alcanca(g, 1 - k, (c.u0 + c.u1) / 2, g.coords[0]):
                    conferir("cruzamento", 1 - k, (c.u0 + c.u1) / 2, g.coords[0], c.por_metro, dn)
                    break
            else:
                raise AssertionError((lp.nome, c))
        assert all(f.estribo.ok for f in fs)
    assert min(vistos.values()) >= 3, vistos


def test_cruzamento_a_mao():
    """Vigota de 9 × 16 (d 13) em y = 2,00 com V = 20 kN de x = 0,90 a 1,30 (VRd1 = 10) e transversal de 0,95 a 1,05 (b 10, h 13, d 10) de
    y = 1 a 3, com V = 12 kN de 1,90 a 2,10 (VRd1 = 8). Sobra para a vigota só de 1,05 a 1,30: 25 cm, 3 grampos c/10, o primeiro a 5 cm
    da face dela (1,10, 1,20 e 1,30); os 5 cm antes da transversal ficam para ela. A transversal: vx = 20/0,09 = 222,2 kN/m; V = raiz(12² +
    22,22²) = 25,26 kN em 9 cm (1,955 a 2,045), dentro do trecho de 20 cm dela: 2 grampos. No d da transversal, que é o do grampo: Vc =
    0,6·1448·0,10·0,10 = 8,69; Asw/s = 16,57/(0,9·0,10·250·10³) = 7,36 cm²/m > ø 8 c/10 (5,03): 2 linhas (10,05)."""
    t = gs.Transversal(0.95, 1.05, 1.0, 3.0)
    cruz: list = []
    perfil = [(0.5, 5.0), (0.9 - E, 5.0), (0.9 + E, 20.0), (1.3 - E, 20.0), (1.3 + E, 5.0), (2.0, 5.0)]
    (f,), avisos = eds.estribar("x", 2.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil, (0.5, 2.0), PAR, OP, True, [t], cruz)
    e = f.estribo
    assert not avisos and [round(e.inicio + (i + 0.5) * e.s, 3) for i in range(e.quantidade)] == [1.1, 1.2, 1.3]
    assert len(cruz) == 1 and cruz[0].por_metro == pytest.approx(222.2, abs=0.1) and (cruz[0].u0, cruz[0].u1) == (1.955, 2.045)
    outro = [(1.0, 5.0), (1.9 - E, 5.0), (1.9 + E, 12.0), (2.1 - E, 12.0), (2.1 + E, 5.0), (3.0, 5.0)]
    (g,), avisos = eds.estribar("y", 1.0, 0.10, 0.13, 0.10, 8.0, (2, 8.0), outro, (1.0, 3.0), PAR, OP, cruzamentos=cruz, faixa=(0.95, 1.05))
    e = g.estribo
    assert not avisos and e.vsd == pytest.approx(25.26, abs=0.01) and e.asw_calc == pytest.approx(7.36, abs=0.02)
    assert (e.linhas, e.quantidade, e.inicio) == (2, 2, pytest.approx(1.9, abs=1e-4))
    assert not gs.cruzados([f, g], 0.025)


def test_trecho_curto_so_encostado_na_transversal_leva_grampo():
    """V = 20 > 10 só de 1,05 a 1,095, com a transversal até 1,05: nada passa para ela, e os 4,5 cm ficam com um grampo a 5 cm da face."""
    perfil = [(0.5, 5.0), (1.05, 5.0), (1.05 + E, 20.0), (1.095, 20.0), (1.095 + E, 5.0), (2.0, 5.0)]
    cruz: list = []
    (f,), avisos = eds.estribar("x", 2.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil, (0.5, 2.0), PAR, OP, True,
                                [gs.Transversal(0.95, 1.05, 1.0, 3.0)], cruz)
    assert not avisos and not cruz and f.estribo.quantidade == 1 and f.estribo.inicio + 0.05 == pytest.approx(1.10)


def test_transversal_que_nao_alcanca_a_faixa_toda_nao_leva():
    """Tira de 30 cm (1,85 a 2,15): a transversal que acaba no eixo dela deixaria 15 cm sem grampo, e a tira fica com os dela."""
    zonas = [(0.9, 1.1, 20.0)]
    fora, cruz = gs.separar(2.0, 0.30, zonas, (0.5, 2.0), [gs.Transversal(0.95, 1.05, 2.0, 3.0)], 0.10)
    assert not cruz and [z[:3] for z in fora] == zonas
    fora, cruz = gs.separar(2.0, 0.30, zonas, (0.5, 2.0), [gs.Transversal(0.95, 1.05, 1.0, 3.0)], 0.10)
    assert len(cruz) == 1 and not fora                 # sobram 5 cm de cada lado, a meio espaçamento


def test_linhas_que_cabem():
    """b 27,5: 22,5 cm livres a cada 4 cm = 5 vãos, 6 linhas; b 9: 4 cm, 2 linhas; b 5,5: 1."""
    assert [gs.linhas_que_cabem(b, 0.025) for b in (0.275, 0.09, 0.055)] == [6, 2, 1]


def test_cruzados_ve_o_cruzamento():
    """O do shaft A2 no arranjo do TQS: tira em y = 3,1075 (b 18,5) com o grampo em x = 6,879, e transversal em x = 6,90 (b 19,9) com um
    em y = 3,139."""
    f = N(direcao="x", coords=[3.1075], faixa=0.185, estribo=N(inicio=6.789, fim=6.969, s=0.18))
    g = N(direcao="y", coords=[6.90], faixa=0.199, estribo=N(inicio=2.899, fim=3.379, s=0.16))
    assert gs.cruzados([f, g], 0.025) == [(f, g)]
    g.estribo = N(inicio=3.30, fim=3.62, s=0.16)
    assert not gs.cruzados([f, g], 0.025)


def test_planta_com_poucos_detalhes(piso):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    ed, pav, _res, lajes = piso
    lps = [lajes[n] for n in sorted(lajes)]
    planta = ld.documento(ed, pav, lps, ld.CISALHAMENTO)
    assert not dd.validar(planta)
    textos = [o.anotacao.texto for o in planta.objetos if o.anotacao is not None]
    detalhes = [t for t in textos if " C/" in t and " C=" in t]
    faixas = [f for lp in lps for f in lp.estribos_do_shaft]
    assert len(detalhes) == 3 and len({t.split(" N")[1][0] for t in detalhes}) == 2         # duas posições; o c/5 é outro detalhe
    assert sum(int(t.split()[0]) for t in detalhes) == sum(f.quantidade for f in faixas)
    # os símbolos «2x3» somam os mesmos grampos, também quando dois jogos vizinhos levam um só
    vezes = [t.split("x") for t in textos if t.replace("x", "").isdigit() and "x" in t]
    assert sum(int(a or 1) * int(b) for a, b in vezes) == sum(f.quantidade for f in faixas) and len(vezes) < len(faixas)


def test_memoria_diz_o_arranjo(piso):
    from estructo.lajes import memoria as ml
    texto = ml.texto(ml.memoria_trelicada(piso[3]["L5"]))
    assert "um grampo só (D-2549)" in texto and "resultante" in texto and "rever pela norma" in texto


def test_calha_larga_desenha_as_barras_dos_grampos():
    """Calha de 7 cm (nervura de 14): onde o cruzamento pede três linhas de grampos, a nervura ganha a terceira barra de baixo, e a
    armadura desenhada tem as três: o total de barras de baixo é a soma das de cada trecho."""
    from estructo.tqs.catalogo_lajes import Enchimento
    lajes = _distribuir(Enchimento("EPS", "calha 7", 0.12, 0.46, 0.50, 0.40, 0.07, 0.17))[3]
    achadas = 0
    for lp in lajes.values():
        for n in lp.nervuras_do_bloco:
            linhas = [f.estribo.linhas for f in lp.estribos_do_shaft if f.direcao == "y" and abs(f.coords[0] - n.coord) < 0.01]
            assert max(linhas, default=1) <= n.armadura.n_inf
            achadas += n.armadura.n_inf > 2
        assert {q.por_nervura for q in lp.transversais} == {n.armadura.n_inf for n in lp.nervuras_do_bloco}
    assert achadas
