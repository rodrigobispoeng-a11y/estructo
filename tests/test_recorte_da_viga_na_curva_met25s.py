"""MET.25s: a ponta da viga recortada na curva do pilar de tubo redondo (pedido do Eng. Rodrigo de 27/12/2026).

A viga W 310 × 38,7 (d 310, bf 165, tf 9,7, tw 5,8 mm) chega ao eixo do pilar TC 323,80 × 12,50 (raio 161,9). Contas à mão, em mm: no meio da alma a ponta fica a 161,9 do eixo e na
ponta da mesa a √(161,9² − 82,5²) = 139,30; o fundo do recorte tem 161,9 − 139,30 = 22,60.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_boca_de_lobo_met34b import barra, fazer, g  # noqa: F401
from test_misula_na_alma_met25n import _no, _solda
from test_recorte_no_encontro_met34 import fabricada, fechada
from test_soldas_do_modelo_met25b import _verificador_falso
from test_tubo_parafusado_e_redondo_met25s import REDONDO, _com, _topo
from test_viga_na_alma_met25o import _momento

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import misula_na_alma as na
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf

R, W, Y = 161.9, "W 310 × 38,7", (0.0, 1.0, 0.0)
NA_PONTA = math.sqrt(R ** 2 - 82.5 ** 2)
PERFIS = [W, 'U 10" × 22,77', "Ue 300 × 85 × 25 × 3,00", "TR 150 × 100 × 6,30", "TC 141,30 × 6,30"]


def _ponta(solido, o=(0.0, 50.0), ate=400.0) -> np.ndarray:
    """mm, do eixo do pilar: os vértices da ponta que chega a ele."""
    q = 1000 * (np.array(solido.vertices) - (*o, 3.5))
    return q[np.hypot(q[:, 0], q[:, 1]) < ate]


def _soldada(perfil=W, pilar=REDONDO, fim=(4.0, 50.0, 3.5)):
    x, p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=pilar)
    b.perfil, b.fim = perfil, fim
    _com(x, lgm.VIGA_SOLDADA, [p.id, b.id], misula=lgm.SEM_MISULA)
    return x, p, b


def _sob_o_arco(meia: float) -> float:
    """mm²: ∫ √(R² − u²) du de −meia a meia."""
    return meia * math.sqrt(R ** 2 - meia ** 2) + R ** 2 * math.asin(meia / R)


def test_a_ponta_da_mesa_e_o_meio_da_alma():
    x, _p, b = _soldada()
    [s] = solidos_do_elemento(x.e, b.id)
    q = _ponta(s)
    assert np.hypot(q[:, 0], q[:, 1]) == pytest.approx(R, abs=1e-3)
    assert q[:, 0].min() == pytest.approx(NA_PONTA, abs=1e-3) and q[:, 0].max() == pytest.approx(R, abs=0.1)
    assert fechada(s)


def test_o_volume_a_mao():
    """Duas mesas e a alma até a curva; as concordâncias, a 5 mm da alma ou pouco mais, até a coroa."""
    x, _p, b = _soldada()
    [s] = solidos_do_elemento(x.e, b.id)
    p = pf.perfil(W)
    area = abs(sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(pf.contorno(p), [*pf.contorno(p)[1:], pf.contorno(p)[0]]))) / 2 * 1e6
    retas = 2 * p.b * p.tf + (p.h - 2 * p.tf) * p.tw
    falta = 2 * p.tf * _sob_o_arco(p.b / 2) + (p.h - 2 * p.tf) * _sob_o_arco(p.tw / 2) + (area - retas) * R
    # a curva da mesa sai em cordas de até 10,3 mm, por dentro do tubo: em média, até c²/(12·R·cos³) = 0,086 mm a mais nas duas mesas
    a_mais = s.volume_exato * 1e9 - (area * 4000 - falta)
    assert 0 < a_mais < 0.086 * 2 * p.b * p.tf


@pytest.mark.parametrize("perfil", PERFIS)
@pytest.mark.parametrize("fim", [(4.0, 50.0, 3.5), (3.0, 52.0, 3.5), (4.0, 50.0, 4.7), (-2.0, 47.0, 3.0)])
def test_todo_perfil_acaba_no_tubo_em_qualquer_direcao(perfil, fim):
    x, _p, b = _soldada(perfil, fim=fim)
    [s] = solidos_do_elemento(x.e, b.id)
    longe = np.hypot(*_ponta(s, ate=600.0)[:, :2].T)
    assert fechada(s) and longe.min() >= R - 0.01
    if pf.perfil(perfil).forma not in bl.DE_TUBO:            # na parede do tubo, só o ponto que toca primeiro
        assert longe == pytest.approx(R, abs=0.01)


@pytest.mark.parametrize("fim", [(24.0, 20.0), (23.0, 22.0)])
def test_a_viga_do_pavimento(g, fim):  # noqa: F811
    """A mesma viga lançada no pavimento e como barra: mesmo volume, mesma ponta."""
    cota = next(i.cota for i in g.e.instancias_de(g.mez.id))
    pilar = barra(g, "P9", (20.0, 20.0, cota - 3), (20.0, 20.0, cota + 3), REDONDO)
    v = el.Viga(nome="V9", pontos=[(20.0, 20.0), fim], perfil=W)
    g.mez.vigas.append(v)
    [feita] = fazer(g, lgm.VIGA_SOLDADA, v, pilar)
    assert len(feita.bocas) == 1
    [s] = das_vigas(g.e, {v.id})[v.id]
    q = 1000 * (np.array(s.vertices)[:, :2] - (20.0, 20.0))
    longe = np.hypot(*q.T)
    assert fechada(s) and longe[longe < 400] == pytest.approx(R, abs=0.01)
    z = cota - 0.155
    outro, b = barra(g, "P8", (40.0, 20.0, cota - 3), (40.0, 20.0, cota + 3), REDONDO), barra(g, "B8", (40.0, 20.0, z), (fim[0] + 20, fim[1], z), W)
    fazer(g, lgm.VIGA_SOLDADA, b, outro)
    [t] = solidos_do_elemento(g.e, b.id)
    assert s.volume_exato == pytest.approx(t.volume_exato, rel=2e-5)
    assert fabricada(g, v).comprimento == pytest.approx(fabricada(g, b).comprimento, abs=0.01) == pytest.approx(1000 * math.dist((20, 20), fim) - NA_PONTA, abs=0.01)


def test_o_recorte_no_encontro_tambem_corta_a_viga():
    x, p, b = _soldada()
    [solda] = solidos_do_elemento(x.e, b.id)
    _com(x, lgm.ENCONTRO, [b.id, p.id])
    [s] = solidos_do_elemento(x.e, b.id)
    assert s.volume_exato == pytest.approx(solda.volume_exato) and np.hypot(*_ponta(s)[:, :2].T) == pytest.approx(R, abs=1e-3)


def test_a_curva_numa_ponta_e_o_recorte_da_mesa_na_outra():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    x, _p, b = _soldada()
    [so] = solidos_do_elemento(x.e, b.id)
    outra = bm.BarraMetalica("VP", inicio=(4.0, 48.0, 3.5), fim=(4.0, 52.0, 3.5), perfil="W 410 × 60,0", funcao="Viga")
    outra.inicio, outra.fim = (4.0, 48.0, 3.45), (4.0, 52.0, 3.45)          # os topos no mesmo nível
    x.e.barras_metalicas.append(outra)
    cm.Historico(x.projeto).executar(lgm.lancar(x.e, gl.candidatas(x.e, lgm.ENCONTRO, [b.id, outra.id], {})))
    [s] = solidos_do_elemento(x.e, b.id)
    c = fabricada(x, b)
    assert c.recortes and any(c.bocas) and fechada(s) and s.volume_exato < so.volume_exato
    assert np.hypot(*_ponta(s)[:, :2].T) == pytest.approx(R, abs=1e-3)


def test_a_mesa_mais_larga_que_o_tubo_sai_plana_e_avisa():
    x, _p, b = _soldada(pilar="TC 141,30 × 6,30")
    [feita] = x.e.ligacoes_metalicas
    [s] = solidos_do_elemento(x.e, b.id)
    q = _ponta(s)
    assert not feita.bocas and np.ptp(q[:, 0]) < 0.01 and q[:, 0].min() == pytest.approx(70.65, abs=0.7)
    assert na.SEM_O_RECORTE in "; ".join(_solda(_verificador_falso(x, {b.id: _momento(0.5)}), x, "P", "V0").avisos)


@pytest.mark.parametrize("giro, tubo", [(20.0, ((0.0, 50.0, 0.0), (0.0, 50.0, 6.0))), (90.0, ((0.0, 50.0, 0.0), (0.0, 50.0, 6.0))),
                                        (0.0, ((0.0, 48.0, 3.5), (0.0, 52.0, 3.5)))])
def test_a_viga_girada_ou_no_tubo_deitado_sai_plana(giro, tubo):
    """A curva corre na altura da alma, que se corta reta: a ponta para na face do tubo, sem entrar nele, com aviso."""
    x, p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    b.perfil, b.inicio, b.fim, b.angulo = W, (0.0, 50.0, 3.5), (4.0, 50.0, 3.5), math.radians(giro)
    p.inicio, p.fim = tubo
    _com(x, lgm.ENCONTRO, [b.id, p.id])
    [feita] = x.e.ligacoes_metalicas
    [s] = solidos_do_elemento(x.e, b.id)
    q = 1000 * (np.array(s.vertices) - (0.0, 50.0, 3.5))
    ponta = q[q[:, 0] < 400.0]
    assert not feita.bocas and len(ponta) and ponta[:, 0] == pytest.approx(R, abs=0.05)


def test_o_fundo_na_viga_inclinada_e_o_da_mesa():
    """Subindo 1 em 4, o corte anda √17/4 do que anda em planta: 22,60 × 1,0308 = 23,29 mm na mesa, sem o esquadro da altura."""
    x, _p, b = _soldada(fim=(4.0, 50.0, 4.5))
    [(_q, _fora, raio, fundo)] = fabricada(x, b).recortes_na_curva()
    assert (raio, fundo) == (pytest.approx(R), pytest.approx((R - NA_PONTA) * math.sqrt(17) / 4, abs=0.01))


def test_os_cordoes_seguem_a_curva_no_desenho():
    """A conta fica com a largura da mesa, no plano que tangencia o tubo; no 3D e na prancha, os cordões vão da coroa às pontas da mesa."""
    from estructo.aplicacoes import soldas_no_desenho as sd
    x, p, b = _soldada()
    s = _solda(_verificador_falso(x, {b.id: _momento(20.0)}), x, "P", "V0")
    for linhas in (s.linhas, sd.da_peca(x.e, b.id)[0].linhas):
        q = 1000 * (np.array(linhas).reshape(-1, 3) - (0.0, 50.0, 3.5))
        assert np.hypot(q[:, 0], q[:, 1]) == pytest.approx(R, abs=0.01)
        assert np.ptp(q[:, 1]) == pytest.approx(165.0, abs=0.01) and q[:, 0].min() == pytest.approx(NA_PONTA, abs=0.01)
    assert na.SEM_O_RECORTE not in "; ".join(s.avisos)


def test_a_prancha_da_o_raio_e_o_fundo():
    x, _p, b = _soldada()
    c = fabricada(x, b)
    [(q, fora, raio, fundo)] = c.recortes_na_curva()
    assert (raio, fundo) == (pytest.approx(R), pytest.approx(R - NA_PONTA, abs=0.001)) and abs(q[1]) == 41.25 and fora[0] in (-1.0, 1.0)
    assert c.comprimento == pytest.approx(4000 - NA_PONTA, abs=0.001)
    nome = next(i.nome for i in md.inventario(md.montar(x.e)) if i.grupo == md.GRUPO_CONJUNTOS and b.id in i.elementos)
    docs, _avisos = md.documentos(x.e, (), md.Escolha(desenhos=frozenset({nome})))
    textos = " ".join(getattr(y, "texto", "") or "" for doc in docs for o in doc.objetos for y in (o.primitiva, o.anotacao))
    assert "RECORTE NA CURVA DO TUBO" in textos and "R161,9, 23 DE FUNDO" in textos


def test_o_arquivo_de_cnc_leva_a_curva_da_mesa():
    """4000 de eixo a eixo, menos a ponta da mesa a 139,30 do eixo do tubo e a meia alma de 10,5 do HP. As mesas (faces «o» e «u») acabam no círculo do tubo,
    sem chanfro; a alma, no esquadro."""
    from estructo.aplicacoes import exportar_cnc as ec
    x, _p, b = _soldada()
    b.inicio, b.fim = (0.0, 50.0, 3.5), (4.0, 50.0, 3.5)
    assert _outra_ponta(x, b)
    comprimento = 4000.0 - NA_PONTA - 5.25
    [peca] = [q.peca for q in ec.linhas(x.e) if q.peca is not None and "W 310" in q.descricao and q.peca.comprimento == pytest.approx(comprimento, abs=0.05)]
    c = {q.face: q.pontos for q in peca.contornos}
    assert set(c) == {"v", "o", "u"}
    raio, eixo = R, comprimento + NA_PONTA if max(p.x for p in c["v"]) < comprimento - 1 else -NA_PONTA
    for face in "ou":
        na_curva = [p for p in c[face] if abs(p.x - eixo) < raio + 1]
        assert len(na_curva) >= 5 and [math.hypot(p.x - eixo, p.y - 82.5) for p in na_curva] == pytest.approx([raio] * len(na_curva), abs=0.05)
        assert all(not p.raio or abs(p.raio) == pytest.approx(raio, abs=1.0) for p in na_curva) and all(p.chanfro in ((), (0.0, 0.0)) for p in na_curva)
    assert min(abs(p.x - eixo) for p in c["v"]) == pytest.approx(raio, abs=0.1)


def _outra_ponta(x, b):
    """A outra ponta num pilar HP, também soldada: sem ela a barra vai «de eixo a eixo» e não sai no arquivo."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    p = bm.BarraMetalica("P2", inicio=(4.0, 50.0, 0.0), fim=(4.0, 50.0, 6.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
    x.e.barras_metalicas.append(p)
    novas = gl.candidatas(x.e, lgm.VIGA_SOLDADA, [p.id, b.id], {"misula": lgm.SEM_MISULA, "enrijecer": False})
    cm.Historico(x.projeto).executar(lgm.lancar(x.e, novas))
    return novas


def test_a_chapa_de_topo_entre_duas_barras_nao_vira_no_de_contraventamento():
    """«Gerar detalhamento» parava com erro: a viga lançada como barra, com chapa de topo, passava por barra em X."""
    x, _p, (b,) = _topo()
    itens = md.inventario(md.montar(x.e))
    assert not any(i.grupo == md.GRUPO_LIGACOES and b.id in i.elementos for i in itens)
    assert md.documentos(x.e, (), md.Escolha(desenhos=frozenset(i.nome for i in itens)))[0]
