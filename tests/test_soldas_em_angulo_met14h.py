"""Pedido do Eng. Rodrigo (25/12/2026): a geometria das soldas onde o perfil encontra a chapa inclinado. Oráculos à mão: o ângulo entre as peças pela inclinação
da viga (atan 10 % = 5,71°), a garganta do filete de pernas iguais em um diedro ψ, perna · cos(ψ/2), e as distâncias do cordão às duas faces."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
CASOS = {"mísula": (lt.JOELHO, {}), "diagonal": (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), "deitada": (lt.JOELHO, {"chapa": po.HORIZONTAL}),
         "cumeeira": (lt.CUMEEIRA, {}), "soldado": (lt.JOELHO, {"parafusada": False, "misula": po.NENHUMA})}


def _g(caso: str) -> tuple[lm.Ligacao, lt.Parametros]:
    tipo, k = CASOS[caso]
    b = lambda nome, perfil: lt.Barra(nome, se.secao(perfil), ACO)  # noqa: E731
    base = po.Portico() if tipo == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
    p = po.sugerir(tipo, b("Viga", "W 360 × 44,6"), b("Pilar", "W 360 × 64,0"), replace(base, **k))
    p.casos = {"A": (0.0,) * 6}
    return lt.montar(p), p


def test_garganta_no_diedro_da_mesa_com_a_chapa():
    """A mesa da viga a 10 % chega à chapa em pé com 90 ± 5,71°: em um lado 84,29°, no outro 95,71°. No agudo fica a garganta de 90° (perna/√2 = 0,7071·perna);
    no obtuso ela cai para perna · cos(47,855°) = 0,6710·perna."""
    g, p = _g("soldado")
    das_mesas = [s for s in g.soldas if g.peca(s.de).barra == "Viga" and "mesa" in s.de]
    assert {round(lm.canto(g, s).diedro, 2) for s in das_mesas} == {84.29, 95.71}
    for s in das_mesas:
        assert s.perna == pytest.approx(p.solda_mesa * math.sqrt(2))
        assert s.garganta / s.perna == pytest.approx(0.6710 if lm.canto(g, s).diedro > 90 else 0.7071, abs=2e-4)


@pytest.mark.parametrize("caso", CASOS)
def test_cordao_encosta_nas_duas_faces(caso):
    """No 3D, a raiz do cordão está nas duas faces ao mesmo tempo, uma perna corre em cada face, e nada dele entra nas chapas."""
    from estructo_ui.janelas import vista_ligacao as vl

    g, _ = _g(caso)
    _, _, malha, peca = lm.malhar(g)
    soldas = {c.nome: c for c in vl.corpos(g, malha.nos, malha.quads, peca) if c.grupo == vl.SOLDAS}
    assert g.soldas and len(soldas) == len({s.nome for s in g.soldas})
    for s in g.soldas:
        if [x.nome for x in g.soldas].count(s.nome) > 1:
            continue
        pde, na, pts = g.peca(s.de), g.peca(s.na), soldas[s.nome].p
        lado = np.asarray(s.lado, float)
        a_na = np.abs((pts - na.poligonos[0][0]) @ na.normal) - na.t / 2
        n = pde.normal * (1 if pde.normal @ lado > 0 else -1)
        a_de = (pts - np.asarray(s.a, float)) @ n - pde.t / 2
        assert a_na.min() > -1e-6 and a_de.min() > -1e-6, s.nome
        assert (np.abs(a_na) < 1e-6).sum() == 4 and (np.abs(a_de) < 1e-6).sum() == 4, s.nome          # raiz e pé, nas duas pontas
        raiz = pts[(np.abs(a_na) < 1e-6) & (np.abs(a_de) < 1e-6)]
        assert len(raiz) == 2, s.nome
        d = np.sort(np.linalg.norm(pts - raiz[0], axis=1))
        assert d[1:3] == pytest.approx(s.perna / 1000, abs=1e-6), s.nome


@pytest.mark.parametrize("caso", ["mísula", "diagonal", "cumeeira"])
def test_ponta_inclinada_acaba_rente_a_face(caso):
    """Os dois cantos da ponta da mesa, em cima e embaixo da espessura, ficam à mesma distância da chapa. Em esquadro eles estariam a t·sen(inclinação) um do outro."""
    g, _ = _g(caso)
    inclinadas = 0
    for s in g.soldas:
        pde, na = g.peca(s.de), g.peca(s.na)
        torta = abs(float(pde.normal @ na.normal)) * pde.t
        if torta < 1e-6:
            continue
        inclinadas += 1
        n, borda = na.normal, float(np.asarray(s.a) @ na.normal)
        pts = np.concatenate(de.solido(g, pde).partes)
        t = (np.asarray(s.b) - np.asarray(s.a)) / np.linalg.norm(np.asarray(s.b) - np.asarray(s.a))
        w = pts - np.asarray(s.a)
        perto = pts[(np.linalg.norm(w - np.outer(w @ t, t), axis=1) < 4 * pde.t) & (np.abs(np.abs(w @ pde.normal) - pde.t / 2) < 1e-6)]
        rentes = perto[np.abs(perto @ n - borda) < 1e-6]
        assert {round(float((x - np.asarray(s.a)) @ pde.normal) / pde.t, 3) for x in rentes} == {-0.5, 0.5}, s.nome
    assert inclinadas


def test_simbolo_do_furo_segue_as_pranchas_do_escritorio():
    """ø15 só a cruz, ø18 a metade direita, ø21 a de cima, ø24 a diagonal, ø27 o quarto de baixo à direita sem a cruz; ø34 e ø60 abertos, com o número ao lado."""
    from estructo.desenho import furos_metalica as fm

    def centro(d):
        linhas, cheio = fm.tracos(fm.simbolo(d), (0.0, 0.0), 1.0)
        c = np.mean(cheio, axis=0) if cheio else (0, 0)
        return len(linhas), tuple(int(np.sign(round(float(v), 6))) for v in c)

    assert [centro(d) for d in (15, 18, 21, 24, 27, 34, 60)] == [(2, (0, 0)), (2, (1, 0)), (2, (0, 1)), (3, (0, 0)), (0, (1, -1)), (2, (0, 0)), (2, (0, 0))]
    # parafusos de 1/2" a 1" e M12 a M24, com 1,5 e 2 mm de folga, caem no símbolo da bitola
    for bitolas, ref in (((12.7, 12.0), 15), ((15.9, 16.0), 18), ((19.05, 20.0), 21), ((22.2, 22.0), 24), ((25.4, 24.0), 27)):
        assert all(fm.simbolo(b + f).furo == ref for b in bitolas for f in (1.5, 2.0)), ref
    # o quadro tem sempre os cinco; os do desenho entram com o diâmetro deles
    q = fm.quadro([(20.6, 'Par. 3/4"'), (34.0, 'Chumb. 1"')])
    assert [round(d, 1) for _, d, _ in q] == [15, 18, 20.6, 24, 27, 34.0]
