"""MET.21i (D-3360): força e rigidez mínimas do travamento. Oráculos: as expressões da NBR 8800:2024, 4.12, à mão, e a linha resolvida à mão."""
import math

import numpy as np
import pytest

from estructo.aco import dobrados as do
from estructo.aco import materiais as mt
from estructo.aco import monossimetricas as mono
from estructo.aco import travamento as tv
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import H, PASSO, VAO, _galpao, _por, _superiores
from tests.test_macros_metalicas_met20e import _com_tercas, _de_aco_cheio
from tests.test_pilar_trelicado_met20f import _mastro

E = 200e6                                                     # kN/m²


def _x_vertical(e):
    return _por(e, cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, PASSO, 0.0), (0.0, PASSO, H), (0.0, 0.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
                quantidade=2, afastamento=VAO)


def _verificador(p, e):
    return ve.Verificador(p, e, pdm.portico_resolvido(p, e))


def _compressao(v, nome):
    """Combinação → maior compressão (kN) da peça."""
    k = next(k for k, q in enumerate(v.pecas) if (q.rotulo or q.elemento.nome) == nome)
    return np.maximum(-v._esforcos(k)[:len(v._nomes), :, 0], 0.0).max(axis=1)


def _da(r, nome, qual):
    return next(x for q in r.perfis if q.nome == nome for x in q.verificacoes if x.nome == qual)


def test_expressoes_da_norma():
    """N = 100 kN, duas contenções a 3 m: Fbr = 1 kN e Sbr = 2·(4 − 2/2)·1,35·100/3 = 270 kN/m. M = 50 kN·m com h0 = 0,30 m: 0,02·50/0,3 = 3,333 kN e
    10·1,35·50/(3·0,3) = 750 kN/m, e o dobro com curvatura reversa."""
    zero, n, m = np.zeros(1), np.array([100.0]), np.array([50.0])
    f, s = tv.solicitacao(n, zero, 0.0, zero > 1, 3.0, 2)
    assert (f[0], s[0]) == pytest.approx((1.0, 270.0))
    f, s = tv.solicitacao(zero, m, 0.3, np.array([False]), 3.0, 1)
    assert (f[0], s[0]) == pytest.approx((3.33333, 750.0), rel=1e-5)
    f, s = tv.solicitacao(zero, m, 0.3, np.array([True]), 3.0, 1)
    assert (f[0], s[0]) == pytest.approx((6.66667, 1500.0), rel=1e-5)
    assert tv.solicitacao(n, zero, 0.0, zero > 1, 3.0, None)[1][0] == pytest.approx(2 * 4 * 1.35 * 100 / 3)


def test_dois_porticos_a_mao():
    """Uma escora entre os dois pilares e um X só à tração: trabalha uma diagonal, com 0,01·(N1 + N3)·√61/5. O pilar mais longe dela desloca
    (F1 + F3)/kd + F/ke, com kd = EA·cos²/L e ke = EA/L; a rigidez no alto de um pilar só contido ali é 2·(4 − 2)·1,35·N/6."""
    p, e = _galpao(2)
    _x_vertical(e)
    v = _verificador(p, e)
    n1, n3 = _compressao(v, "P1"), _compressao(v, "P3")
    r, L = v.resultado(), math.sqrt(61.0)
    forca = 0.01 * (n1 + n3).max() * L / 5
    kd, ke = E * secao('L 2.1/2" × 1/4"').area * (5 / L) ** 2 / L, E * secao("W 200 × 15,0").area / 5
    for nome in ("CV1.1-D1.1", "CV1.1-D1.2"):
        q = _da(r, nome, tv.FORCA)
        assert q.solicitante == pytest.approx(forca, rel=1e-6) and q.modo.startswith("Tração") and "P1" in q.modo and "P3" in q.modo
    longe = {"P1": (n1, n3), "P3": (n3, n1)}
    razao = max((2 * 2 * 1.35 * n / 6 * ((n + o) / kd + n / ke) / n).max() for n, o in longe.values())
    for nome in ("CV1.1-D1.1", "CV1.1-D1.2"):
        assert _da(r, nome, tv.RIGIDEZ).aproveitamento <= razao * (1 + 1e-6)
    assert max(_da(r, f"CV1.1-D1.{k}", tv.RIGIDEZ).aproveitamento for k in (1, 2)) == pytest.approx(razao, rel=1e-6)
    # a escora leva a força do pilar que está longe da diagonal
    assert _da(r, "V1", tv.FORCA).solicitante == pytest.approx(0.01 * max(n1.max(), n3.max()), rel=1e-6)


def test_perfil_maior_na_diagonal_da_mais_rigidez():
    p, e = _galpao(2)
    c = _x_vertical(e)
    v = _verificador(p, e)
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.id in c.barras.values())
    a, b = (next(x for x in v.peca(k, perfil).verificacoes if x.nome == tv.RIGIDEZ) for perfil in ("", 'L 4" × 3/8"'))
    assert a.solicitante == b.solicitante and 1.0 < b.resistente / a.resistente < secao('L 4" × 3/8"').area / secao('L 2.1/2" × 1/4"').area


def test_equilibrio_da_linha_da_cobertura():
    """Com um nó a meia água, as diagonais que chegam à linha somam 0,01·N dos banzos dos quatro pórticos."""
    p, e, t, _tr = _com_tercas()
    _por(e, cj.COBERTURA, base=_superiores(t), paineis=2)
    v = _verificador(p, e)
    x = v._travamento
    linhas = {id(q): q for qs in x._linhas.values() for q in qs if not q.correntes and q.nos}.values()
    assert linhas
    for q in linhas:
        nos = [n for n, _t in q.nos]
        u, _r, apoio = tv.fila_de_molas(nos, [], [(n, 5.0) for n in nos], np.array([q.nos[c].forca for c in q.nos]))
        assert sum(apoio) == pytest.approx(sum(c.forca for c in q.nos.values()))
    # a força no nó: 1 % da compressão do banzo no trecho entre os nós do contraventamento
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.nome == "TS1.2-BS1")
    maior = 0.01 * np.maximum(-v._esforcos(k)[..., 0], 0.0).max()
    pedidos = [n.forca.max() for q in linhas for (_n, tipo), n in q.nos.items() if tipo == "Banzo" and "TS1.2-BS1" in q.nomes]
    assert max(pedidos) == pytest.approx(maior, rel=0.05)
    r = v.resultado()
    assert _da(r, "CC1-D1A1.1", tv.FORCA).ok and _da(r, "TR1-3.2", tv.FORCA).ok


def test_corrente_leva_a_forca_as_inclinadas():
    """As inclinadas do painel de cima somam, na direção da água, a força de todas as terças da linha: 0,02·M/h0 de cada uma."""
    p, e, _t, tr = _com_tercas()
    _por(e, cj.CORRENTES, base=tr.barras.values())
    v = _verificador(p, e)
    x = v._travamento
    linha = next(q for qs in x._linhas.values() for q in qs if q.correntes and "TR1-3.2" in q.nomes)
    total = sum(n.forca for n in linha.nos.values())
    r = v.resultado()
    L = math.sqrt(1.5 ** 2 * 1.01 + 2.5 ** 2)
    cosseno = 1.5 * math.sqrt(1.01) / L
    uma = [_da(r, f"LC1-I2{agua}.1.4.1", tv.FORCA).solicitante for agua in "AB"]
    # duas águas, duas inclinadas em cada uma; a escora da cumeeira iguala as duas águas quase por inteiro
    assert 2 * cosseno * sum(uma) == pytest.approx(total.max(), rel=0.05)
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.nome == "TR1-3.2")
    s, esf = secao(v.pecas[k].perfil), v._esforcos(k)[:len(v._nomes)]
    m, n = np.abs(esf[..., 4]).max(axis=1), np.maximum(-esf[..., 0], 0.0).max(axis=1)
    no = next(no for c in v._juncoes.contidas if c.nome == "TR1-3.2" for _x, no, _como in c.pontos)
    assert linha.nos[v._juncoes.raiz(no), "Terça"].forca[:len(n)] == pytest.approx(0.02 * m / (s.h - s.tf) + 0.01 * n, rel=1e-6)


def test_mao_francesa_da_viga_de_alma_cheia():
    p, e, base, _tr = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base, paineis=2)
    m = _por(e, cj.MAOS, base=base, cada=2)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    com = {q.nome: _da(r, q.nome, tv.FORCA).solicitante for q in r.perfis if q.nome.startswith(m.nome) and any(x.nome == tv.FORCA for x in q.verificacoes)}
    tercas = {q.nome: _da(r, q.nome, tv.FORCA).solicitante for q in r.perfis if q.tipo == "Terça" and any(x.nome == tv.FORCA for x in q.verificacoes)}
    assert com and min(com.values()) > 0.1
    for b in e.barras_metalicas:                              # lançada da viga para a terça: nada muda
        if b.id in m.barras.values():
            b.inicio, b.fim = b.fim, b.inicio
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert {n: _da(r, n, tv.FORCA).solicitante for n in com} == pytest.approx(com, rel=1e-6)
    assert {n: _da(r, n, tv.FORCA).solicitante for n in tercas} == pytest.approx(tercas, rel=1e-6)


def test_alto_do_pilar_trelicado():
    """Dois pilares treliçados com escora e X só à tração ligados num banzo de cada: o banzo pede 1 % da compressão dele no alto."""
    p, e = _mastro(quantidade=2, afastamento=PASSO)
    a = e.barras_metalicas[-1]
    e.barras_metalicas.append(bm.BarraMetalica("B2", inicio=(a.inicio[0], PASSO, a.inicio[2]), fim=(a.fim[0], PASSO, a.fim[2]), perfil=a.perfil,
                                               carga_permanente=a.carga_permanente))
    _por(e, cj.VERTICAL, [(-0.3, 0.0, 0.0), (-0.3, PASSO, 0.0), (-0.3, PASSO, 8.0), (-0.3, 0.0, 8.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0), topo=True)
    v = _verificador(p, e)
    altos = {c.nome: c for c in v._juncoes.contidas if c.tipo == "Pilar"}
    assert set(altos) == {"PT1.1-BZ1", "PT1.2-BZ1"} and all(c.pontos[-1][0] == pytest.approx(8.0) for c in altos.values())
    n = sum(_compressao(v, nome) for nome in altos)
    r = v.resultado()
    assert _da(r, "CV1-D1.1", tv.FORCA).solicitante == pytest.approx(0.01 * n.max() * math.hypot(8, 5) / 5, rel=0.02)


def test_travado_nas_pecas_sem_contraventamento_sai_em_aviso():
    p, e, _t, tr = _com_tercas()
    _por(e, cj.CORRENTES, base=tr.barras.values(), inclinadas=cj.SEM_INCLINADA)
    p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_travamento_lateral"]
    p.criterios.append(Criterio("metalicas_travamento_lateral", ve.NAS_PECAS, "edifício", e.id))
    v = _verificador(p, e)
    assert v._juncoes.nas_pecas and {"TS1.2-BS1", "TR1-3.2"} <= set(v._travamento._sem_apoio)
    assert any("sem a força mínima de travamento" in a for a in v.avisos)


def test_pilar_seguro_so_por_escora_rotulada_sai_em_aviso():
    """Pilares ligados só por escoras rotuladas: nada leva a força ao chão. Com a viga engastada nos pilares, o pórtico segura."""
    p, e = _galpao(2)
    assert not _verificador(p, e)._travamento._sem_apoio
    e.pavimentos[-1].vigas.clear()
    for x in (0.0, VAO):
        e.barras_metalicas.append(bm.BarraMetalica(f"E{len(e.barras_metalicas) + 1}", inicio=(x, 0.0, H), fim=(x, PASSO, H), perfil="TQ 100 × 3,00",
                                                   articulada_inicio=True, articulada_fim=True))
    assert {"P1", "P3"} <= set(_verificador(p, e)._travamento._sem_apoio)


def test_linha_interrompida_confere_o_lado_das_diagonais():
    """Sem a escora do segundo vão, a linha acaba no segundo pórtico: a diagonal leva só P1 e P3, e o resto não a derruba."""
    nos, retas = ["a", "b"], [("a", "b", 10.0)]
    u, na_reta, apoio = tv.fila_de_molas(nos, retas, [("a", 5.0)], np.array([[1.0], [2.0]]))
    assert u[:, 0] == pytest.approx([3 / 5, 3 / 5 + 2 / 10]) and na_reta[0][0] == pytest.approx(2.0) and apoio[0][0] == pytest.approx(3.0)


@pytest.mark.parametrize("perfil", ["2Ue 200 × 75 × 25 × 2,65", '2L 3" × 1/4" (8 mm)'])
def test_escora_composta_trava_com_a_resistencia_dela(perfil):
    """BP.4b: o caixão dobrado resiste pela NBR 14762 e a dupla cantoneira com a esbeltez entre as ligações, como na compressão da peça."""
    p, e = _galpao(2)
    _x_vertical(e)
    v = _verificador(p, e)
    k = next(k for k, q in enumerate(v.pecas) if (q.rotulo or q.elemento.nome) == "V1")
    r, q = v.peca(k, perfil), v.pecas[k]
    s, aco = secao(perfil), mt.aco(r.aco)
    if perfil.startswith("2Ue"):
        rd = do.compressao(s, aco, q.lx, q.ly)
    else:
        n = mono.ligacoes_minimas(s, q.L, q.lx, q.ly, True)
        rd = mono.compressao_composta(s, aco, q.lx, q.ly, q.L / (n + 1), quantidade=n)
    assert next(x for x in r.verificacoes if x.nome == tv.FORCA).resistente == pytest.approx(rd.rd, rel=1e-3)


def test_terca_em_t_pede_a_parte_do_momento():
    """D-3579: 0,02·M/(2/3·h) + 0,01·N, com o T no lugar do perfil da terça."""
    p, e, _t, tr = _com_tercas()
    _por(e, cj.CORRENTES, base=tr.barras.values())
    v = _verificador(p, e)
    x = v._travamento
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.nome == "TR1-3.2")
    c = next(c for c in v._juncoes.contidas if c.nome == "TR1-3.2")
    v.pecas[k].perfil = '2L 3" × 1/4" (8 mm)'
    esf = v._esforcos(k)[:len(v._nomes)]
    m, n = np.abs(esf[..., 4]).max(axis=1), np.maximum(-esf[..., 0], 0.0).max(axis=1)
    assert x._pedido(c, c.pontos[0][0]).forca[:len(n)] == pytest.approx(0.02 * m / (2 / 3 * 0.0762) + 0.01 * n, rel=1e-3)
