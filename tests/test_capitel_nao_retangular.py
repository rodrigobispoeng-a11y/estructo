"""L.10n6 (29/11/2026, D-505): capitel não retangular (L, T, U, cruz) na laje nervurada. Oráculos à mão, sem o código
do Estructo:

1. Faixas do capitel em cada direção das barras (cortes nas cotas transversais dos vértices, fatias vizinhas iguais
   juntas; desenho em papel quadriculado):
   - L (0,0) (3,0) (3,1) (1,1) (1,3) (0,3): barras em x → [0;3]×[0;1] e [0;1]×[1;3]; em y → [0;1]×[0;3] e
     [1;3]×[0;1];
   - cruz de braços 1 m em volta do quadrado [1;2]²: em x → [1;2]×[0;1], [0;3]×[1;2], [1;2]×[2;3]; em y → simétrico;
   - U (0,0) (3,0) (3,2) (2,2) (2,1) (1,1) (1,2) (0,2): em x → [0;3]×[0;1], [0;1]×[1;2] e [2;3]×[1;2] (a fatia de
     cima tem DOIS trechos); em y → [0;1]×[0;2], [1;2]×[0;1], [2;3]×[0;2].
2. Folga da face do pilar até a borda do capitel (punção, C″): pilar 20 × 20 em (6; 5) no capitel em cruz da laje de
   teste, braço em x de 4,8 a 7,2 (y de 4,6 a 5,4) e em y de 3,8 a 6,2 (x de 5,6 a 6,4): do meio da face direita
   (6,1; 5) até x = 7,2 → 1,10 m; da face de cima (6; 5,1) até y = 6,2 → 1,10 m; da esquerda (5,9; 5) até 4,8 → 1,10;
   de baixo (6; 4,9) até 3,8 → 1,10. No L, de um ponto do braço curto a semirreta sai logo na borda dele.
"""
from __future__ import annotations

import pytest

from estructo.lajes import memoria as mem
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as lpr
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.comandos_modelador import _vazios_fora
from estructo.puncao import do_modelo as pdm
from tests.test_laje_lisa_nervurada import lisa

# oráculos escritos com a altura útil da camada real (antes da D-3020)
pytestmark = pytest.mark.usefixtures("puncao_altura_util_camadas")

L = [(0, 0), (3, 0), (3, 1), (1, 1), (1, 3), (0, 3)]
CRUZ = [(1, 0), (2, 0), (2, 1), (3, 1), (3, 2), (2, 2), (2, 3), (1, 3), (1, 2), (0, 2), (0, 1), (1, 1)]
U = [(0, 0), (3, 0), (3, 2), (2, 2), (2, 1), (1, 1), (1, 2), (0, 2)]


# --- 1: faixas -----------------------------------------------------------------------------------------------------
def test_faixas_do_capitel_em_l():
    assert nv.retangulos_do_capitel(L, "x") == [(0, 0, 3, 1), (0, 1, 1, 3)]
    assert nv.retangulos_do_capitel(L, "y") == [(0, 0, 1, 3), (1, 0, 3, 1)]
    # sentido horário e vértice repetido no fim dão o mesmo
    assert nv.retangulos_do_capitel(list(reversed(L)) + [L[-1]], "x") == [(0, 0, 3, 1), (0, 1, 1, 3)]


def test_faixas_do_capitel_em_cruz_e_em_u():
    assert nv.retangulos_do_capitel(CRUZ, "x") == [(1, 0, 2, 1), (0, 1, 3, 2), (1, 2, 2, 3)]
    assert nv.retangulos_do_capitel(CRUZ, "y") == [(0, 1, 1, 2), (1, 0, 2, 3), (2, 1, 3, 2)]
    assert nv.retangulos_do_capitel(U, "x") == [(0, 0, 3, 1), (0, 1, 1, 2), (2, 1, 3, 2)]
    assert nv.retangulos_do_capitel(U, "y") == [(0, 0, 1, 2), (1, 0, 2, 1), (2, 0, 3, 2)]


def test_retangulo_e_lado_inclinado():
    assert nv.retangulos_do_capitel([(1, 2), (3, 2), (3, 4), (1, 4)], "y") == [(1, 2, 3, 4)]
    assert nv.capitel_retangular([(1, 2), (3, 2), (3, 4), (1, 4)]) and not nv.capitel_retangular(L)
    with pytest.raises(nv.ErroNervurada, match="inclinado"):
        nv.retangulos_do_capitel([(0, 0), (2, 0), (2, 1), (1, 2), (0, 2)], "x")


def test_faixa_ate_as_cubetas_nao_invade_a_vizinha():
    """A faixa de baixo do L (barras em x) encosta na de cima entre x = 0 e 1: o lado de cima fica em y = 1."""
    faixas = nv.retangulos_do_capitel(L, "x")
    sem_cubetas = type("N", (), {"vazios": [], "angulo": 0.0, "forma": None})()
    assert nv.caixa_macica_da_faixa(sem_cubetas, faixas[0], faixas, "x") == (0, 0, 3, 1)


# --- 2: punção ----------------------------------------------------------------------------------------------------
def test_alcance_ate_a_borda_do_capitel():
    cruz = [(5.6, 3.8), (6.4, 3.8), (6.4, 4.6), (7.2, 4.6), (7.2, 5.4), (6.4, 5.4), (6.4, 6.2), (5.6, 6.2),
            (5.6, 5.4), (4.8, 5.4), (4.8, 4.6), (5.6, 4.6)]
    assert pdm.alcance_no_poligono(cruz, (6.1, 5.0), (1.0, 0.0)) == pytest.approx(1.10)
    assert pdm.alcance_no_poligono(cruz, (6.0, 5.1), (0.0, 1.0)) == pytest.approx(1.10)
    assert pdm.alcance_no_poligono(cruz, (5.9, 5.0), (-1.0, 0.0)) == pytest.approx(1.10)
    assert pdm.alcance_no_poligono(cruz, (6.0, 4.9), (0.0, -1.0)) == pytest.approx(1.10)
    # no L, do braço de cima (x = 0,5; y = 2) para a direita: sai em x = 1
    assert pdm.alcance_no_poligono(L, (0.5, 2.0), (1.0, 0.0)) == pytest.approx(0.5)
    assert pdm.alcance_no_poligono(L, (5.0, 5.0), (1.0, 0.0)) == 0.0


# --- 3: laje lisa nervurada com capitel em cruz sobre o P5 ------------------------------------------------------------
def lisa_cruz(braco=1.4, meio=0.8, carga=3.0):
    """A laje de teste da L.10n4 (2 × 2 vãos de 6 × 5 m, P5 em (6; 5) sem viga), com o capitel em cruz: quadrado
    central 2·meio e braços até `braco` do eixo do pilar."""
    proj, ed, cob = lisa(cap=0.8, carga=carga)
    laje = cob.lajes[0]
    cx, cy, b, m = 6.0, 5.0, braco, meio
    cruz = [(cx - m, cy - b), (cx + m, cy - b), (cx + m, cy - m), (cx + b, cy - m), (cx + b, cy + m),
            (cx + m, cy + m), (cx + m, cy + b), (cx - m, cy + b), (cx - m, cy + m), (cx - b, cy + m),
            (cx - b, cy - m), (cx - m, cy - m)]
    from estructo.modelo import enchimentos as en
    from tests.test_fatia_laje_nervurada import FORMA, _retangulo
    X, Y = 12.0, 10.0
    vigas = [_retangulo(-0.1, -0.1, X + 0.1, 0.1), _retangulo(-0.1, Y - 0.1, X + 0.1, Y + 0.1),
             _retangulo(-0.1, -0.1, 0.1, Y + 0.1), _retangulo(X - 0.1, -0.1, X + 0.1, Y + 0.1)]
    laje.nervura.vazios = en.distribuir(laje.contorno, FORMA, 0.0, en.CriteriosDistribuicao(), vigas=vigas)
    laje.nervura.vazios, _ = _vazios_fora(laje, cruz)
    laje.nervura.capiteis = [cruz]
    return proj, ed, cob, cruz


@pytest.fixture(scope="module")
def processada(capitel_pelo_medio):
    proj, ed, cob, cruz = lisa_cruz()
    capitel_pelo_medio(proj, ed)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    return proj, ed, cob, cruz, lp


def test_capitel_em_cruz_uma_regiao_por_faixa(processada):
    _proj, _ed, _cob, _cruz, lp = processada
    assert lp.erro is None, lp.erro
    regs = lp.nervurada.regioes
    # 3 faixas em x e 3 em y, cada uma só com a direção dela
    assert sorted((r.faixa, tuple(r.direcoes)) for r in regs) == [
        ("x1", ("x",)), ("x2", ("x",)), ("x3", ("x",)), ("y1", ("y",)), ("y2", ("y",)), ("y3", ("y",))]
    meio = {r.faixa: r for r in regs}
    # a faixa do meio de cada direção tem o pilar e o negativo além do capitel; o cortante dela é a punção
    for f, d in (("x2", "x"), ("y2", "y")):
        r = meio[f].direcoes[d]
        assert meio[f].pilares == ("P5",) and r.sobre_pilar == "P5"
        assert r.negativo is not None
        a, b = r.negativo_de
        u0, u1 = (meio[f].caixa[0], meio[f].caixa[2]) if d == "x" else (meio[f].caixa[1], meio[f].caixa[3])
        assert a < u0 and b > u1
    # os braços (sem o pilar) têm o cortante verificado pelo VRd1, fora do C′, e o negativo (se houver) ancorado além
    for f in ("x1", "x3", "y1", "y3"):
        reg = meio[f]
        assert reg.pilares == () and next(iter(reg.direcoes.values())).sobre_pilar == ""
        r = next(iter(reg.direcoes.values()))
        if r.negativo is not None:
            assert r.negativo_de is not None
    assert meio["x2"].nome == "região maciça 1, faixa x2"


def test_capitel_em_cruz_tira_o_cortante_das_nervuras_nos_bracos(processada):
    """As nervuras que atravessam os braços contam o cortante só fora do capitel (D-502), pelas faixas da direção."""
    _proj, _ed, _cob, _cruz, lp = processada
    for n in lp.nervurada.nervuras["x"]:
        trechos = nv.trechos_macicos(nv.faixas_macicas(_cob.lajes[0].nervura, "x"), "x", n.coord)
        for e in n.estribos:
            for u0, u1 in trechos:
                assert not (u0 + 1e-3 < e.inicio < u1 - 1e-3)


def test_capitel_em_cruz_armacao_na_largura_de_cada_faixa(processada):
    _proj, _ed, _cob, _cruz, lp = processada
    regs = {r.faixa: r for r in lp.nervurada.regioes}
    pos = [p for p in lp.armacao.posicoes if p.papel in (nv.PAPEL_MACICO, nv.PAPEL_MACICO_NEG)]
    assert {p.direcao for p in pos if p.papel == nv.PAPEL_MACICO_NEG} == {"x", "y"}
    for p in pos:
        k = 1 if p.direcao == "x" else 0
        for fx in p.faixas:
            t0, t1 = sorted((fx.inicio[k], fx.fim[k]))
            # cada faixa de distribuição cabe numa faixa do capitel (até a face das cubetas) da mesma direção
            assert any(r.caixa_macica[k] - 1e-6 <= t0 and t1 <= r.caixa_macica[k + 2] + 1e-6
                       for r in regs.values() if p.direcao in r.direcoes)


def test_memoria_do_capitel_em_cruz(processada):
    _proj, _ed, _cob, _cruz, lp = processada
    texto = mem.texto(mem.memoria_laje(lp))
    assert "faixa x2" in texto and "capitel não retangular" in texto


@pytest.mark.usefixtures("rho_da_puncao_pela_minima")      # L.10n7 (D-506): oráculo com a ρ mínima
def test_puncao_no_capitel_em_cruz():
    """Com armadura de punção, o C″ fica a 101 cm da face (da memória do CalcPunc). Braços até 1,4 m do eixo: folga de
    1,4 − 0,1 = 1,30 m em cada face, cabe; até 1,0 m: 0,90 m nas quatro faces, sai do capitel."""
    proj, ed, cob, _cruz = lisa_cruz(braco=1.4)
    res, avisos = pdm.processar_pavimento(proj, ed, cob.id)
    assert not [a for a in avisos if "capitel não cobre" in a]
    p5 = next(r for r in res if r.nome == "P5")
    assert p5.entrada.laje.h == pytest.approx(30.0)
    a = p5.resultado.armadura
    assert p5.resultado.precisa_armadura
    assert (a.distancia_linha(a.n_linhas) + 2.0 * p5.resultado.d) == pytest.approx(101.0, abs=0.5)
    assert not p5.erros_capitel and p5.ok
    proj, ed, cob, _cruz = lisa_cruz(braco=1.0)
    res, _ = pdm.processar_pavimento(proj, ed, cob.id)
    p5 = next(r for r in res if r.nome == "P5")
    assert p5.erros_capitel and not p5.ok
    for face in ("esquerda", "direita", "inferior", "superior"):
        assert f"{face} (90 cm)" in p5.erros_capitel[0]


def test_capitel_em_cruz_curto_nao_cobre_o_c_linha():
    """Braços de 0,45 m do eixo: a 2d da face (d ≈ 26 cm) o ponto sai do capitel e cai nas cubetas."""
    proj, ed, cob, _cruz = lisa_cruz(braco=0.45, meio=0.3)
    res, avisos = pdm.processar_pavimento(proj, ed, cob.id)
    assert not [r for r in res if r.nome == "P5"]
    assert any("capitel não cobre o contorno C′" in a for a in avisos)


# --- 4: comando do modelador ----------------------------------------------------------------------------------------
def test_comando_capitel_poligonal():
    proj, ed, cob = lisa(cap=0.8)
    laje = cob.lajes[0]
    laje.nervura.capiteis = []
    antes = len(laje.nervura.vazios)
    # L em volta do (3; 3), horário, com um vértice no meio de um lado (sai)
    pts = [(2.0, 2.0), (2.0, 4.0), (3.0, 4.0), (3.0, 3.0), (4.0, 3.0), (4.0, 2.5), (4.0, 2.0)]
    dif = cmd.inserir_capitel_poligonal(ed, laje.id, pts)
    depois = dif.alterados[0].depois
    cap = depois.nervura.capiteis[-1]
    assert len(cap) == 6 and (4.0, 2.5) not in cap
    from estructo.geometria import poligonos as pg
    assert pg.area_assinada(cap) > 0 and pg.area(cap) == pytest.approx(1.0 * 2.0 + 1.0 * 1.0)
    assert len(depois.nervura.vazios) < antes
    assert "Capitel poligonal" in dif.descricao
    with pytest.raises(ComandoRecusado, match="paralelos"):
        cmd.inserir_capitel_poligonal(ed, laje.id, [(2, 2), (4, 2), (4, 3), (3, 4), (2, 4)])
    with pytest.raises(ComandoRecusado, match="quatro"):
        cmd.inserir_capitel_poligonal(ed, laje.id, [(2, 2), (4, 2), (4, 3)])
    with pytest.raises(ComandoRecusado, match="fora"):
        cmd.inserir_capitel_poligonal(ed, laje.id, [(-1, 2), (4, 2), (4, 3), (-1, 3)])


# --- 5: capitel em L na nervurada apoiada em vigas (sem pilar: D-502 em cada faixa) ---------------------------------
def test_capitel_em_l_sem_pilar_como_a_regiao_retangular():
    """L feito de dois retângulos do caso da fatia 8: a faixa em x de baixo é o retângulo (2,0; 1,5)–(4,0; 2,5) e o
    braço de cima (2,0; 2,5)–(3,0; 3,5). Sem pilar, cada faixa é a região da D-502 numa direção: positiva por metro,
    complementar onde a mínima da maciça pede, negativo só dentro da faixa."""
    from estructo.lajes import processamento as lp_
    from tests.test_laje_nervurada_macico import caso
    proj, ed, cob = caso(carga=3.0)
    laje = cob.lajes[0]
    cap = [(2.0, 1.5), (4.0, 1.5), (4.0, 2.5), (3.0, 2.5), (3.0, 3.5), (2.0, 3.5)]
    laje.nervura.vazios, _ = _vazios_fora(laje, cap)
    laje.nervura.capiteis = [cap]
    lp = lp_.processar_pavimento(proj, ed, cob.id).lajes[laje.id]
    assert lp.erro is None, lp.erro
    regs = {r.faixa: r for r in lp.nervurada.regioes}
    assert sorted(regs) == ["x1", "x2", "y1", "y2"]
    assert regs["x1"].caixa == (2.0, 1.5, 4.0, 2.5) and regs["x2"].caixa == (2.0, 2.5, 3.0, 3.5)
    assert regs["y1"].caixa == (2.0, 1.5, 3.0, 3.5) and regs["y2"].caixa == (3.0, 1.5, 4.0, 2.5)
    for reg in regs.values():
        (d, r), = reg.direcoes.items()
        assert reg.pilares == () and r.sobre_pilar == "" and r.negativo_de is None
        assert r.as_efetiva >= r.as_necessaria - 1e-9
    # a faixa x1 não sobe além de y = 2,5 entre x = 2 e 3 (lá está a faixa x2)
    assert regs["x1"].caixa_macica[3] == pytest.approx(2.5)


# --- 6: desenho -------------------------------------------------------------------------------------------------------
def test_desenho_do_capitel_em_cruz_sem_texto_sobre_o_pilar():
    """Nas plantas da cruz, nenhuma barra das faixas do capitel passa sobre o nome do pilar («P5», «20/20») e o nome
    da laje não cai sobre ele (regra do Eng. Rodrigo: texto nunca sobre texto nem sobre linha)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    from estructo.lajes import dimensionamento as dm
    proj, ed, _cob, _cruz = lisa_cruz()
    docs, _avisos = ld.documentos(proj, ed)
    mm = ld.E / 1000.0
    vistos = 0
    for doc in docs:
        if doc.aplicacao.get("face") not in (dm.INFERIOR, dm.SUPERIOR):
            continue
        textos = {}
        for o in doc.objetos:
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                q = ld._caixa_texto(o.anotacao, mm, False)
                textos.setdefault(o.nivel, []).append(
                    (o.anotacao.texto, (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                                        max(c[1] for c in q))))
        pilar = [b for nivel, lst in textos.items() if nivel != ld.N_NOME for t, b in lst if t in ("P5", "20/20")]
        assert pilar
        for _t, a in textos.get(ld.N_NOME, []):
            for b in pilar:
                assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])
        for o in doc.objetos:
            if o.ferro is None or o.ferro.vao_chamada != 0.0:
                continue
            vistos += 1
            r = fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE)
            eixo = [s for pr in r.eixo if pr.tipo in ("Linha", "Polilinha") for s in zip(pr.pontos, pr.pontos[1:])]
            for b in pilar:
                assert not any(ld._seg_no_retangulo(s[0], s[1], b) for s in eixo)
    assert vistos >= 4
