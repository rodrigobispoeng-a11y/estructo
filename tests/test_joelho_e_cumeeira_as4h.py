"""AS.4h: as macros de joelho e de cumeeira no 3D, com perfil constante e de altura variável.

Oráculos à mão, com o pilar em x = 0 até z = 6 m e a viga a subir 1 m em 10 m (a cumeeira em x = 10, z = 7): retas das mesas no plano do pórtico.
W 310 × 38,7: d 310, bf 165, tw 5,8, tf 9,7 mm.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import exportar_cnc as ex
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm

W = "W 310 × 38,7"
COLUNA, VIGA = "IV 300/800 × 200 × 8 × 12,5", "IV 800/400 × 200 × 8 × 12,5"
Y, H, V, S = 50.0, 6.0, 10.0, 1.0
G = math.hypot(V, S) / V                                    # a altura da viga medida a prumo, por metro de altura no esquadro


def portico(coluna=W, viga=W, por_fora=False, H=H):
    """Dois pilares e duas vigas, como barras. `por_fora`: a linha lançada é a face da mesa de fora, que na altura variável fica reta."""
    p, e = _galpao()
    b = {n: bm.BarraMetalica(n, inicio=i, fim=f, perfil=q, funcao=u) for n, i, f, q, u in (
        ("C1", (0.0, Y, 0.0), (0.0, Y, H), coluna, "Pilar"), ("C2", (2 * V, Y, 0.0), (2 * V, Y, H), coluna, "Pilar"),
        ("V1", (0.0, Y, H), (V, Y, H + S), viga, "Viga de cobertura"), ("V2", (2 * V, Y, H), (V, Y, H + S), viga, "Viga de cobertura"))}
    for n in ("C1", "C2"):
        b[n].angulo = bm.giro_para(b[n].inicio, b[n].fim, (1.0, 0.0, 0.0))
    e.barras_metalicas += b.values()
    if por_fora:
        for n, fora in (("C1", (-1.0, 0.0, 0.0)), ("C2", (1.0, 0.0, 0.0)), ("V1", (0.0, 0.0, 1.0)), ("V2", (0.0, 0.0, 1.0))):
            _encostar(b[n], np.array(fora))
    return SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), **b)


def _encostar(b, fora) -> None:
    """A posição do perfil em que a mesa de fora corre na linha lançada."""
    for plano in bm.NO_PLANO:
        for altura in bm.NA_ALTURA:
            b.pos_plano, b.pos_altura = plano, altura
            q, = pa.prismas(SimpleNamespace(pilares=[], pavimentos=[], barras_metalicas=[b], chapas_metalicas=[], ligacoes_metalicas=[]))
            pontos = np.vstack(q.faces[:2])
            n = fora - float(fora @ np.array(_u(b))) * np.array(_u(b))
            n /= np.linalg.norm(n)
            longe = [float((f - b.inicio) @ n) for f in pontos]
            if abs(max(longe)) < 1e-6 and all(abs(max(float((f - b.inicio) @ n) for f in face)) < 1e-6 for face in q.faces[:2]) and \
                    abs(np.mean([p[1] for p in pontos]) - Y) < 1e-6:
                return
    raise AssertionError("não há posição que encoste a mesa de fora na linha")


def _u(b):
    d = np.subtract(b.fim, b.inicio)
    return tuple(d / np.linalg.norm(d))


def fazer(g, tipo, *pecas, **valores):
    novas = gl.candidatas(g.e, tipo, [x.id for x in pecas], valores)
    assert novas
    g.h.executar(lgm.lancar(g.e, novas))
    return [x for x in g.e.ligacoes_metalicas if x.id in {n.id for n in novas}]


def chapa(g, x, chave):
    return next(c for c in g.e.chapas_metalicas if c.id == x.criadas[chave])


def cantos(c):
    """Os vértices das duas faces da chapa no edifício."""
    return np.array([c.ponto(x, y, z) for x, y in c.contorno for z in c.faixa])


def ponta(g, b, perto):
    """Os vértices do perfil na ponta mais próxima do ponto."""
    s, = solidos_do_elemento(g.e, b.id)
    v = np.array(s.vertices)
    metades = v[:len(v) // 2], v[len(v) // 2:]
    return min(metades, key=lambda m: float(np.linalg.norm(m.mean(0) - perto)))


# --- o joelho de perfil constante ------------------------------------------------------------------------------------------
def test_joelho_nas_medidas_a_mao():
    g = portico()
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0, sobra_cima=90.0, sobra_baixo=10.0, sobra_pilar=10.0, sobra_lado=10.0, t_enrijecedor=9.5)
    c = cantos(chapa(g, x, "CH"))
    face = 0.310 / 2                                        # a face da mesa de dentro do pilar
    assert (c[:, 0].min(), c[:, 0].max()) == pytest.approx((face, face + 0.016), abs=1e-6)
    assert np.ptp(c[:, 1]) == pytest.approx(0.165 + 0.020, abs=1e-6) and c[:, 1].mean() == pytest.approx(Y, abs=1e-6)
    topo = H + 0.1 * (face + 0.016) + 0.155 * G             # a face de cima da viga no plano em que ela se corta
    fundo = topo - 0.310 * G
    assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((fundo - 0.010, topo + 0.090), abs=1e-5)
    v = ponta(g, g.V1, (0, Y, H))
    assert np.allclose(v[:, 0], face + 0.016, atol=1e-6) and (v[:, 2].min(), v[:, 2].max()) == pytest.approx((fundo, topo), abs=1e-6)
    p = ponta(g, g.C1, (0, Y, H))
    assert np.allclose(p[:, 2], topo + 0.090 + 0.010, atol=1e-5)
    # os enrijecedores no meio das mesas da viga, entre as do pilar
    meias = sorted({round(float(cantos(chapa(g, x, k))[:, 2].mean()), 4) for k in x.criadas if k.startswith("EN")})
    assert meias == pytest.approx([fundo + 0.00485 * G, topo - 0.00485 * G], abs=2e-4)
    e = cantos(chapa(g, x, "EN1"))
    assert np.ptp(e[:, 0]) == pytest.approx(0.310 - 2 * 0.0097, abs=2e-4) and np.ptp(e[:, 1]) == pytest.approx((0.165 - 0.0058) / 2, abs=2e-4)


def test_parafusos_atravessam_a_chapa_e_a_mesa_do_pilar():
    g = portico()
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0, diametro='5/8"', gabarito=90.0, linhas=3, passos="150; 75", borda=40.0)
    grupo, = g.e.parafusos_metalicos
    ch = chapa(g, x, "CH")
    topo = cantos(ch)[:, 2].max()
    zs = sorted({round(p[2], 5) for p in grupo.lugares}, reverse=True)
    assert zs == pytest.approx([topo - 0.040, topo - 0.190, topo - 0.265], abs=1e-5)
    assert sorted({round(p[1] - Y, 5) for p in grupo.lugares}) == pytest.approx([-0.045, 0.045], abs=1e-6)
    for p in pa.pegas(g.e, grupo):
        assert p.espessura == pytest.approx(0.016 + 0.0097, abs=1e-6) and set(p.ids) == {ch.id, g.C1.id}
    assert len(pa.furos_da_chapa(g.e, ch)) == 6


def test_os_dois_lados_do_portico_sao_espelhados():
    g = portico()
    a, b = fazer(g, lgm.JOELHO, g.C1, g.V1, g.C2, g.V2, misula=lgm.MISULA_EMBAIXO)
    assert {frozenset(x.pecas) for x in (a, b)} == {frozenset((g.C1.id, g.V1.id)), frozenset((g.C2.id, g.V2.id))}
    assert sorted(a.criadas) == sorted(b.criadas)

    def pontos(x, vira):
        p = np.vstack([cantos(chapa(g, x, k)) for k in x.criadas if any(c.id == x.criadas[k] for c in g.e.chapas_metalicas)])
        return sorted((round((2 * V - q[0]) if vira else q[0], 4) + 0.0, round(abs(q[1] - Y), 4), round(q[2], 4)) for q in p)
    assert np.allclose(pontos(a, False), pontos(b, True), atol=2e-4)


@pytest.mark.parametrize("coluna, viga", [(W, W), (COLUNA, VIGA), (COLUNA, "W 610 × 101,0")])
@pytest.mark.parametrize("valores", [{}, {"misula": lgm.MISULA_EMBAIXO, "enrijecer_viga": True, "nervura": True}, {"posicao_chapa": lgm.DEITADA},
                                     {"posicao_chapa": lgm.NO_CANTO}, {"uniao": lgm.SOLDADA}, {"fim": lgm.PONTA_INCLINADA}, {"diagonal": True},
                                     {"posicao_chapa": lgm.NO_CANTO, "uniao": lgm.SOLDADA}])
def test_joelho_encosta_sem_atravessar(coluna, viga, valores):
    """Em toda posição de chapa: as soldas se encostam, os parafusos pegam duas peças e nenhum perfil entra na chapa de ligação."""
    g = portico(coluna, viga, por_fora=coluna != W and viga == VIGA)
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, **valores)
    assert not x.problema and cs.sem_contato(g.e) == []
    for grupo in g.e.parafusos_metalicos:
        assert all(len(p.ids) == 2 for p in pa.pegas(g.e, grupo))
    if "CH" not in x.criadas:
        return
    for chave in [k for k in x.criadas if k.startswith("CH")]:
        c = chapa(g, x, chave)
        for b in (g.C1, g.V1):
            v = np.vstack([s.vertices for s in solidos_do_elemento(g.e, b.id)])
            z = np.array([c.no_plano(p)[2] for p in v])
            assert max(z.max() - c.faixa[1], 0) < 5e-5 or max(c.faixa[0] - z.min(), 0) < 5e-5


# --- altura variável -----------------------------------------------------------------------------------------------------
def test_joelho_de_altura_variavel_a_mao():
    """A mesa de fora do pilar corre em x = 0 e a da viga na reta z = 6 + 0,1·x. No pilar a altura cresce 500 mm em 6 m; a mesa de dentro está em
    x = 0,3 + z/12, e a chapa se encosta nela. Na viga, a de dentro sai da de fora e se fecha 400 mm em 10,05 m."""
    g = portico(COLUNA, VIGA, por_fora=True)
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=19.0)
    c = chapa(g, x, "CH")
    w = cantos(c)
    dentro = np.array([12.0, -1.0]) / math.hypot(12, 1)     # normal da mesa de dentro do pilar, no plano (x, z)
    longe = (w[:, [0, 2]] - (0.3, 0.0)) @ dentro
    assert (longe.min(), longe.max()) == pytest.approx((0.0, 0.019), abs=2e-5)
    v = ponta(g, g.V1, (0, Y, H))
    assert np.allclose((v[:, [0, 2]] - (0.3, 0.0)) @ dentro, 0.019, atol=2e-5)
    assert np.allclose([q[2] - H - 0.1 * q[0] for q in v if q[2] > v[:, 2].max() - 1e-4], 0.0, atol=2e-4)
    # a face de baixo da viga, a 800 mm da de cima no nó e a 400 na cumeeira, no esquadro da linha
    L = math.hypot(V, S)
    s = np.array([V, S]) / L
    n = np.array([S, -V]) / L
    for q in v[np.argsort(v @ np.array([S / L, 0, -V / L]))[-2:]]:
        p = np.array([q[0], q[2] - H])
        assert float(p @ n) == pytest.approx(0.8 - 0.4 * float(p @ s) / L, abs=2e-4)
    grupo, = g.e.parafusos_metalicos
    assert np.allclose(np.array(grupo.direcao)[[0, 2]], -dentro, atol=1e-6)


def test_faces_do_prisma_acompanham_o_corte_e_a_mesa():
    """O mesmo sólido visto pela solda e pelo desenho: as faces do prisma têm os vértices do 3D."""
    g = portico(COLUNA, VIGA, por_fora=True)
    fazer(g, lgm.JOELHO, g.C1, g.V1)
    for b in (g.C1, g.V1):
        q, = pa.prismas(g.e, {b.id})
        v = np.array(solidos_do_elemento(g.e, b.id)[0].vertices)
        for p in np.vstack(q.faces[:2]):
            assert np.linalg.norm(v - p, axis=1).min() < 2e-4


# --- cumeeira -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil, por_fora, altura", [(W, False, 0.310), (VIGA, True, 0.400)])
def test_cumeeira_nas_medidas_a_mao(perfil, por_fora, altura):
    """Vigas iguais e simétricas: as duas chapas se encostam no plano x = 10, e o alto das vigas nele é 7 m mais meia altura (ou 7 m, com a mesa de fora
    na linha)."""
    g = portico(perfil if perfil == W else COLUNA, perfil, por_fora)
    x, = fazer(g, lgm.CUMEEIRA, g.V1, g.V2, espessura=16.0, sobra_cima=10.0, sobra_baixo=10.0)
    lados = sorted((cantos(chapa(g, x, k)) for k in ("CH", "CH2")), key=lambda c: c[:, 0].mean())
    assert (lados[0][:, 0].min(), lados[0][:, 0].max(), lados[1][:, 0].min(), lados[1][:, 0].max()) == pytest.approx((9.984, 10, 10, 10.016), abs=2e-5)
    topo = H + S + (0.0 if por_fora else altura / 2 * G) - 0.1 * 0.016
    assert lados[0][:, 2].max() == pytest.approx(topo + 0.010, abs=2e-4)
    for b, xb in ((g.V1, 9.984), (g.V2, 10.016)):
        v = ponta(g, b, (V, Y, H + S))
        assert np.allclose(v[:, 0], xb, atol=2e-5) and v[:, 2].max() == pytest.approx(topo, abs=2e-4)
    assert all(len(p.ids) == 2 for p in pa.pegas(g.e, g.e.parafusos_metalicos[0])) and cs.sem_contato(g.e) == []


def test_misula_de_chapas_nas_medidas_pedidas():
    """300 mm da face de baixo da viga à de fora da mísula, na chapa; a ponta a 900 mm dela."""
    g = portico()
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, espessura=16.0, misula=lgm.MISULA_EMBAIXO, misula_h=300.0, misula_l=900.0, misula_b=165.0, misula_tf=9.5,
               misula_tw=6.35, sobra_baixo=10.0)
    x0 = 0.155 + 0.016
    fundo = H + 0.1 * x0 - 0.155 * G
    assert cantos(chapa(g, x, "CH"))[:, 2].min() == pytest.approx(fundo - 0.300 - 0.010, abs=1e-5)
    mesa = cantos(chapa(g, x, "MM1"))
    assert np.ptp(mesa[:, 1]) == pytest.approx(0.165, abs=1e-6) and x0 - 1e-6 < mesa[:, 0].min() < x0 + 1e-4
    assert mesa[:, 2].min() == pytest.approx(fundo - 0.300, abs=2e-3)
    assert 0.900 - 0.030 < mesa[:, 0].max() - x0 < 0.901
    # nenhum canto dela entra na viga nem na chapa
    assert all(q[2] < H + 0.1 * q[0] - 0.155 * G + 1e-4 for q in mesa)


# --- o que não cabe --------------------------------------------------------------------------------------------------------
def test_recusas_dizem_o_motivo():
    g = portico()
    g.C1.angulo = 0.0                                       # a alma do pilar atravessada
    with pytest.raises(cm.ComandoRecusado, match="mesmo plano"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("JO1", lgm.JOELHO, [g.V1.id, g.C1.id])))
    assert gl.candidatas(g.e, lgm.JOELHO, [g.C1.id, g.V1.id]) == []
    g = portico()
    g.V2.perfil = "W 200 × 15,0"
    with pytest.raises(cm.ComandoRecusado, match="mesmo perfil"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("CM1", lgm.CUMEEIRA, [g.V1.id, g.V2.id])))
    g = portico()
    with pytest.raises(cm.ComandoRecusado, match="não se encontram"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("CM1", lgm.CUMEEIRA, [g.V1.id, g.C2.id])))


def test_pilar_e_viga_lancados_no_pavimento():
    """O pilar comum (não a barra) sobe até a chapa e se corta no esquadro; a ponta inclinada ele não tem."""
    g = portico()
    p1 = next(p for p in g.e.pilares if p.lances and p.lances[-1].perfil)
    topo = max(s.z1 for s in solidos_do_elemento(g.e, p1.id))
    alto = np.array([p1.x, p1.y, topo])
    lado = np.array([-math.sin(p1.angulo), math.cos(p1.angulo), 0.0])
    b = bm.BarraMetalica("VX", inicio=tuple(alto), fim=tuple(alto + 5 * lado + (0, 0, 0.5)), perfil=W, funcao="Viga de cobertura")
    g.e.barras_metalicas.append(b)
    x, = fazer(g, lgm.JOELHO, p1, b, posicao_chapa=lgm.EM_PE)
    ch = cantos(chapa(g, x, "CH"))
    novo = max(s.z1 for s in solidos_do_elemento(g.e, p1.id))
    assert novo == pytest.approx(ch[:, 2].max() + 0.010, abs=1e-5) and novo > topo
    c, = [c for m in fb.fabricacao(g.e).marcas for c in m.pecas if c.elemento_id == p1.id]
    assert c.ponto(c.s1, 0, 0)[2] == pytest.approx(1000 * novo, abs=0.1)
    with pytest.raises(cm.ComandoRecusado, match="corte inclinado"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica(x.nome, lgm.JOELHO, list(x.pecas), {"fim": lgm.PONTA_INCLINADA}, id=x.id)))
    assert isinstance(p1, el.Pilar)


# --- acompanha o modelo -----------------------------------------------------------------------------------------------------
def test_refaz_com_o_perfil_novo_e_desfaz():
    g = portico()
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1)
    antes = cantos(chapa(g, x, "CH"))
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, g.V1.id, perfil="W 410 × 53,0")))
    x = next(q for q in g.e.ligacoes_metalicas if q.id == x.id)
    assert not x.problema and np.ptp(cantos(chapa(g, x, "CH"))[:, 2]) > np.ptp(antes[:, 2]) + 0.05
    g.h.desfazer()
    x = next(q for q in g.e.ligacoes_metalicas if q.id == x.id)
    assert np.allclose(cantos(chapa(g, x, "CH")), antes)


def test_furo_na_mesa_muito_inclinada_vai_ao_detalhe():
    """Pilar de 3,5 m que cresce 500 mm: a mesa de dentro faz 8,1° com a linha, e o parafuso, no esquadro dela, fura do mesmo jeito."""
    g = portico(COLUNA, VIGA, por_fora=True, H=3.5)
    fazer(g, lgm.JOELHO, g.C1, g.V1, g.C2, g.V2)
    fazer(g, lgm.CUMEEIRA, g.V1, g.V2)
    fazer(g, lgm.BASE, g.C1, g.C2)
    assert not any("fora do esquadro" in a for a in fb.fabricacao(g.e).avisos)
    mesas = [x for x in ex.linhas(g.e) if x.descricao.startswith("Mesa de " + COLUNA)]
    assert sorted(len(x.peca.furos) for x in mesas) == [0, len(g.e.parafusos_metalicos[0].lugares)] and not any(x.avisos for x in mesas)


def test_portico_inteiro_vai_ao_cnc():
    """Com base, joelhos e cumeeira, nenhuma barra sai de eixo a eixo: cada uma vai em três chapas, com os furos dos parafusos na mesa de dentro do pilar."""
    g = portico(COLUNA, VIGA, por_fora=True)
    fazer(g, lgm.JOELHO, g.C1, g.V1, g.C2, g.V2)
    fazer(g, lgm.CUMEEIRA, g.V1, g.V2)
    fazer(g, lgm.BASE, g.C1, g.C2)
    linhas = [x for x in ex.linhas(g.e) if "IV " in x.descricao]
    assert len(linhas) == 6 and all(x.peca is not None and not x.avisos and x.quantidade == 2 for x in linhas)          # as três do pilar e as três da viga
    f = fb.fabricacao(g.e)
    assert not any(c.eixo_a_eixo for m in f.marcas for c in m.pecas if hasattr(c, "eixo_a_eixo"))
    joelho = next(q for q in g.e.parafusos_metalicos if q.nome.startswith("JO1"))
    furos = sorted(len(x.peca.furos) for x in linhas)
    assert furos == [0] * 5 + [len(joelho.lugares)]
    # a mesa de fora do pilar: do topo da placa de base à ponta dele
    topo = max(p[2] for p in solidos_do_elemento(g.e, g.C1.id)[0].vertices)
    base = min(p[2] for p in solidos_do_elemento(g.e, g.C1.id)[0].vertices)
    assert any(x.peca.comprimento == pytest.approx(1000 * (topo - base), abs=0.1) for x in linhas)


def test_painel_do_joelho_cria_ajusta_e_apaga(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    c = portico(COLUNA, VIGA, por_fora=True)
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(c.projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.abrir_3d()
    vista.definir_selecao(())
    vista.usar(lgm.JOELHO)
    vista._peca_clicada_3d(c.C1.id, True)
    vista._peca_clicada_3d(c.V1.id, True)
    painel = vista.painel_ligacao
    assert painel.botao_aplicar.isEnabled(), painel.resumo.text()
    assert vista.aplicar_ligacao()
    [x] = c.e.ligacoes_metalicas
    assert x.tipo == lgm.JOELHO and set(x.pecas) == {c.C1.id, c.V1.id}
    painel.campos["espessura"].definir_valor(25.0)
    painel._ao_mudar()
    assert vista.aplicar_ligacao()
    assert next(q for q in c.e.chapas_metalicas if q.id == x.criadas["CH"]).espessura == 25.0
    vista.apagar_ligacao()
    assert not c.e.ligacoes_metalicas and not c.e.chapas_metalicas
