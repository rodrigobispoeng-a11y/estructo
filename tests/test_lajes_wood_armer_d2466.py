"""D-2466 e D-2467 (VI.11e3d4): torção da grelha somada ao fletor (Wood–Armer) e momento dividido pelo b da seção.

Oráculos à mão:
1. Cruz de quatro barras de 1 m no nó N (Mx de cálculo em kN·m): em y, de baixo 3,0 e de cima −1,0; em x, 0,8 e 0,4.
   Wood (1968) e Armer (1968), k = 1: mx* = mx ± |mxy|, com o mxy da ponta = torção média das barras da outra direção.
   - barras em x, ponta em N: |(3,0 − 1,0)/2| = 1,0 (a média é algébrica: com módulos daria 2,0);
   - barras em y, ponta em N: (0,8 + 0,4)/2 = 0,6;
   - a ponta livre não tem barra perpendicular: vale o da outra ponta; no meio da barra o valor é o mesmo.
   Com fletor M = −5,0 na ponta e b = 0,5 m: em cima (5,0 + 1,0)/0,5 = 12,0; embaixo (−5,0 + 1,0)/0,5 = −8,0 kN·m/m.
2. Valores gravados pelo TQS V25 na EST-OP-LAJES (Tipo), linha y = 5,25 na face do P7: M = 1,597 tf·m, Mx das barras em y
   do nó −0,2844 e −0,0129 → |mxy| = 0,1487; (1,597 + 0,1487)/0,175 = 9,975 tf·m/m, o Mk da faixa negativa (−9,9751).
3. Laje inteira (Tipo da EST-OP-LAJES resolvido aqui): Mk das faixas negativas máximas do TQS sobre o P6 e o P7, a 2 %, a
   tolerância de esforços da obra-padrão. O P6 cobre a D-2467: com a largura tributária (0,35 m ao lado do pilar, para
   uma seção de 0,175) o momento por metro em x saía a metade.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo import criterios as cr
from estructo.lajes import esforcos as es
from estructo.lajes import wood_armer as wa

G = 9.80665


def _barra(nome, i, j, motivo, secao="S"):
    return SimpleNamespace(id=nome, tipo="grelha_laje", no_i=i, no_j=j, secao_id=secao,
                           origem=[SimpleNamespace(motivo=motivo, elemento_id="L")])


@pytest.fixture
def cruz(monkeypatch):
    mx = {"X1": 0.8, "X2": 0.4, "Y1": 3.0, "Y2": -1.0, "P": 9.0}
    barras = [_barra("X1", "A", "N", "malha_x"), _barra("X2", "N", "B", "malha_x"), _barra("Y1", "C", "N", "malha_y"),
              _barra("Y2", "N", "D", "malha_y"), _barra("P", "N", "E", "malha_y_plastificada")]
    monkeypatch.setattr(wa.cm, "esforcos_nas_estacoes",
                        lambda _s, r, barra, ests: [(0, 0, 0, r * mx[barra], 0, 0) for _e in ests])
    return SimpleNamespace(snapshot=SimpleNamespace(barras=barras, cargas_concentradas=()), resultados={"G": 1.0, "Q": 0.5})


def test_torcao_do_no_a_mao(cruz):
    t = wa.TorcaoDaGrelha(cruz)
    g = SimpleNamespace(parcelas=(("G", 1.0),))
    assert t.nas_pontas("X1", g) == pytest.approx((1.0, 1.0))        # ponta A livre: vale a de N
    assert t.nas_pontas("Y1", g) == pytest.approx((0.6, 0.6))
    assert t.nas_pontas("P", g) == (0.0, 0.0)                         # plastificada: não soma nem entra na média
    # combinação 1,4·G + 1,4·Q, com Q = 0,5·G: 1,0 × 1,4 × 1,5 = 2,1
    c = SimpleNamespace(parcelas=(("G", 1.4), ("Q", 1.4)))
    assert t.nas_pontas("X2", c) == pytest.approx((2.1, 2.1))
    ests = [SimpleNamespace(x=x) for x in (0.0, 0.5, 1.0)]
    assert t.nas_estacoes("X1", g, ests) == pytest.approx([1.0, 1.0, 1.0])


def test_momento_concentrado_na_barra_muda_a_torcao_da_outra_ponta(monkeypatch):
    """Revisão de 26/12/2026 (P18 da Cobertura da EST-OP-TRANSICAO): pilar que nasce na laje a 15 cm da linha da malha dá à barra em y um
    momento concentrado, que nela é torção. Barra Y do nó C ao N, com carga no meio: torção 2,0 do lado de C e 2,0 − 5,0 = −3,0 do lado
    de N. A barra em x do nó N soma 3,0, e a do nó C, 2,0, nos dois sentidos em que a barra Y pode estar guardada."""
    monkeypatch.setattr(wa.cm, "comprimento", lambda _s, _b: 1.0)
    for i, j, inicio, fim in (("C", "N", 2.0, -3.0), ("N", "C", -3.0, 2.0)):
        barras = [_barra("XN", "A", "N", "malha_x"), _barra("XC", "B", "C", "malha_x"), _barra("Y", i, j, "malha_y")]
        monkeypatch.setattr(wa.cm, "esforcos_nas_estacoes",
                            lambda _s, _r, _b, ests, m=(inicio, fim): [(0, 0, 0, m[0] if (e.x, e.lado) < (0.5, "") else m[1], 0, 0) for e in ests])
        snap = SimpleNamespace(barras=barras, cargas_concentradas=(SimpleNamespace(barra_id="Y"),))
        t = wa.TorcaoDaGrelha(SimpleNamespace(snapshot=snap, resultados={"G": 1.0}))
        g = SimpleNamespace(parcelas=(("G", 1.0),))
        assert t.nas_pontas("XN", g)[1] == pytest.approx(3.0)
        assert t.nas_pontas("XC", g)[1] == pytest.approx(2.0)
        ests = [SimpleNamespace(x=0.0), SimpleNamespace(x=1.0)]
        monkeypatch.setattr(wa.cm, "esforco_nas_combinacoes", lambda _s, _r, combs, grupos, _c, m=(inicio, fim): [
            [m[0] if (e.x, e.lado) < (0.5, "") else m[1] for _b, es in grupos for e in es] for _k in combs])
        assert t.nas_combinacoes("XN", [g, g], ests)[:, 1] == pytest.approx([3.0, 3.0])       # a leitura em bloco, os mesmos números
        assert t.nas_combinacoes("XC", [g, g], ests)[:, 1] == pytest.approx([2.0, 2.0])


def test_trecho_do_eixo_a_face_da_viga_soma_como_a_barra_do_tqs(monkeypatch):
    """D-2468: linha x = 3,85 da Cobertura da EST-OP-LAJES no apoio L1–L4 (tf·m/m, por metro, TQS V25). A barra do TQS vai de
    1 cm do eixo (y = 5,01) ao nó y = 5,25 com M = −0,3970 e |mxy| = 0,0380: em cima 0,4350. Aqui a mesma barra tem um
    nó a mais na face da viga (y = 5,075), sem barra perpendicular; só a ponta de 1 cm é plastificada."""
    def toco(nome, i, j, fator, motivo="malha_y_plastificada"):
        b = _barra(nome, i, j, motivo)
        b.modificadores = (("conjunto", (1.0, fator, fator, 1.0)),)
        return b
    barras = [toco("PONTA", "EIXO", "C1", 0.025), toco("TOCO", "C1", "FACE", 1.0), toco("Y", "FACE", "N", 1.0, "malha_y"),
              _barra("X1", "A", "N", "malha_x"), _barra("X2", "N", "B", "malha_x")]
    mx = {"PONTA": 9.0, "TOCO": 9.0, "Y": 9.0, "X1": 0.0300, "X2": 0.0460}
    monkeypatch.setattr(wa.cm, "esforcos_nas_estacoes",
                        lambda _s, _r, barra, ests: [(0, 0, 0, mx[barra], 0, 0) for _e in ests])
    t = wa.TorcaoDaGrelha(SimpleNamespace(snapshot=SimpleNamespace(barras=barras, cargas_concentradas=()), resultados={"G": 1.0}))
    g = SimpleNamespace(parcelas=(("G", 1.0),))
    assert t.nas_pontas("TOCO", g) == pytest.approx((0.0380, 0.0380))
    assert 0.3970 + t.nas_pontas("TOCO", g)[0] == pytest.approx(0.4350, abs=1e-4)
    assert t.nas_pontas("Y", g) == pytest.approx((0.0380, 0.0380))
    assert t.nas_pontas("PONTA", g) == (0.0, 0.0)


def test_divisa_sem_viga_nao_traz_a_torcao_da_laje_vizinha(monkeypatch):
    """D-3946: divisa sem viga entre uma maciça de 10 cm e outra de 30 cm, lida no TQS V26 (tf·m, soma característica). No nó da divisa não chega barra
    perpendicular. A barra da laje fina tem M = −0,116 na divisa e, na outra ponta, perpendiculares com 0,058 e 0,050: |mxy| = 0,054 (regra 2), e em
    cima (0,116 + 0,054)/0,35 = 0,49 tf·m/m. A faixa do TQS nessa ponta tem Mk = 0,36. Com as perpendiculares da laje grossa (0,550 e 1,218)
    seriam (0,116 + 0,884)/0,35 = 2,86."""
    barras = [_barra("FINA", "D", "N", "malha_y"), _barra("F1", "A", "N", "malha_x"), _barra("F2", "N", "B", "malha_x"),
              _barra("GROSSA", "G", "D", "malha_y", "S30"), _barra("G1", "E", "G", "malha_x", "S30"), _barra("G2", "G", "F", "malha_x", "S30")]
    for b in barras[3:]:
        b.origem[0].elemento_id = "L30"
    mx = {"FINA": 0.0, "GROSSA": 0.0, "F1": 0.058, "F2": 0.050, "G1": 0.550, "G2": 1.218}
    monkeypatch.setattr(wa.cm, "esforcos_nas_estacoes", lambda _s, _r, barra, ests: [(0, 0, 0, mx[barra], 0, 0) for _e in ests])
    t = wa.TorcaoDaGrelha(SimpleNamespace(snapshot=SimpleNamespace(barras=barras, cargas_concentradas=()), resultados={"G": 1.0}))
    g = SimpleNamespace(parcelas=(("G", 1.0),))
    assert t.nas_pontas("FINA", g) == pytest.approx((0.054, 0.054))
    assert t.nas_pontas("GROSSA", g) == pytest.approx((0.884, 0.884))


def test_reta_entre_pontas_diferentes(cruz, monkeypatch):
    t = wa.TorcaoDaGrelha(cruz)
    monkeypatch.setattr(t, "nas_pontas", lambda _b, _c: (1.0, 3.0))
    ests = [SimpleNamespace(x=x) for x in (0.0, 0.25, 1.0)]
    assert t.nas_estacoes("X1", None, ests) == pytest.approx([1.0, 1.5, 3.0])


def test_no_da_face_do_p7_no_tqs():
    mxy = abs(wa.media_no_no([-0.2844, -0.0129], []))
    assert mxy == pytest.approx(0.14865)
    assert (1.597 + mxy) / 0.175 == pytest.approx(9.9751, rel=5e-4)


def test_largura_da_secao_so_na_macica():
    secoes = [SimpleNamespace(id="S", forma="Retangular", dimensoes=(("b", 0.175), ("h", 0.26))),
              SimpleNamespace(id="T", forma="T", dimensoes=(("bw", 0.10), ("h", 0.30)))]
    snap = SimpleNamespace(secoes=secoes, barras=[_barra("X1", "A", "N", "malha_x"), _barra("X2", "N", "B", "malha_x", "T")])
    assert es.larguras_das_secoes(snap) == {"X1": 0.175}


@pytest.fixture(scope="module")
def tipo(lajes_padrao_tqs_d2463):
    from estructo.lajes import processamento as pl
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_lajes()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    (lp,) = pl.processar_pavimento(proj, ed, pav.id).lajes.values()
    assert lp.erro is None
    return lp


@pytest.mark.parametrize("pilar, direcao, mk", [("P6", "x", 7.94), ("P6", "y", 6.8714), ("P7", "x", 9.9751),
                                                ("P7", "y", 6.065)])
def test_negativo_sobre_os_pilares_da_laje_lisa_como_o_tqs(tipo, pilar, direcao, mk):
    md = max(f.camada.md for f in tipo.faixas_pilar if f.pilar == pilar and f.direcao == direcao)
    assert md == pytest.approx(1.4 * G * mk, rel=0.02)


def test_faixas_vizinhas_iguais_viram_uma(tipo):
    # depois do alargamento, o P7 em y saía com três faixas de ø12,5 c/12 lado a lado
    for pilar in ("P6", "P7"):
        for d in ("x", "y"):
            fs = sorted((f for f in tipo.faixas_pilar if f.pilar == pilar and f.direcao == d), key=lambda f: f.t0)
            arranjos = [(f.camada.bitola, f.camada.espacamento) for f in fs]
            assert all(a != b for a, b in zip(arranjos, arranjos[1:])), (pilar, d, arranjos)
            assert all(p.t1 == pytest.approx(q.t0) for p, q in zip(fs, fs[1:]))


def test_memoria_mostra_a_torcao(tipo):
    from estructo.lajes.memoria import memoria_laje
    texto = "\n".join(linha for item in memoria_laje(tipo) for linha in item.linhas)
    assert "Wood–Armer" in texto and "(|M| + |Mxy|)/b" in texto


def test_ligados_por_padrao(lajes_padrao_tqs_d2463):
    for chave in ("lajes_wood_armer_tqs", "lajes_momento_largura_secao_tqs"):
        assert cr.valor_efetivo(chave, [], "NBR 6118:2023").valor is True
