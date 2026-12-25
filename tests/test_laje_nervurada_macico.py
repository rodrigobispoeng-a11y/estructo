"""Fatia 8 de lajes (28/11/2026, D-502): região maciça (capitel) dentro da laje nervurada apoiada em vigas. Oráculos à
mão, sem o código do Estructo:

1. Direção da região, seção contínua 100 × 26 cm, d = 22,5 cm, C30, CA-50, c = 2,5 cm, m+ = 20 kN·m/m (17.2.2:
   retângulo λ = 0,8, αc = 0,85, γc = 1,4, γs = 1,15):
   - fcd = 21 428,6 kPa; Md/(αc·fcd·b·d²) = 20/(0,85·21 428,6·1·0,050625) = 0,021690;
   - x = (d/0,8)·(1 − √(1 − 2·0,021690)) = 0,28125·0,021932 = 0,0061683 m; z = d − 0,4·x = 0,222533 m;
   - As = 20/(0,222533·434 783) = 2,0671 cm²/m;
   - mínima da maciça em duas direções (Tabela 19.1): 0,67·ρmín·b·h = 0,67·0,15 %·100·26 = 2,613 cm²/m (governa);
   - barras das nervuras: ø10 por nervura de intereixo 61 cm = 0,7854/0,61 = 1,2875 cm²/m; falta 1,3255 cm²/m;
   - complementar (bitolas 5; 6,3; 8; 10; 12,5, s ≥ 10 cm, s ≤ mín(2h; 20 cm)): ø5 → 0,19635/1,3255 = 14,8 → c/14,
     As,ef = 1,4025 cm²/m;
   - ℓb (9.4.2.4, boa aderência): fbd = 2,25·1·1·0,7·0,3·30^(2/3)/1,4 = 3,2587 MPa; ℓb = (5/4)·434,78/3,2587 =
     166,8 mm ≥ 25ø; ℓb,nec = 166,8·1,3255/1,4025 = 157,6 mm ≥ máx(0,3·ℓb; 10ø; 100 mm) (9.4.2.5);
   - cortante (19.4.1, bw = 1 m): τRd = 0,25·fctd = 0,25·1448,3 = 362,08 kPa; k = 1,6 − 0,225 = 1,375;
     ρ1 = (1,2875 + 1,4025)/(100·22,5) = 0,0011956; VRd1 = 362,08·1,375·(1,2 + 40·0,0011956)·1·0,225 = 139,8 kN/m.
2. Negativo (região que não encosta em apoio), m− = 3 kN·m/m: mínima ρmín·b·h = 0,15 %·2600 = 3,90 cm²/m (governa,
   a flexão dá 0,30); ø5 → 5,0 cm e ø6,3 → 7,99 cm abaixo de 10; ø8 → 0,50265/3,90 = 12,9 → c/12.
"""
from __future__ import annotations

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.modelo.comandos_modelador import _vazios_fora
from tests.test_fatia_laje_nervurada import _retangulo, caso

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "padroes_antes_da_d2240", "faixas_d444")  # D-2414: sem as células


PAR = dm.ParametrosLaje(30.0, 0.025)


@pytest.mark.norma("NBR 6118", "19.3.3.2", fronteira=True)
def test_direcao_da_regiao_macica_oraculo_manual():
    r = nv.dimensionar_direcao_macico("x", 20.0, 0.0, 40.0, 0.26, 0.225, 1.2875, 1.95, PAR)
    assert r.as_calc == pytest.approx(2.0671, abs=2e-4)
    assert r.as_min == pytest.approx(2.613, abs=1e-3)
    c = r.complementar
    assert (c.bitola, c.espacamento) == (5.0, 0.14)
    assert c.as_calc == pytest.approx(1.3255, abs=1e-3)
    assert r.as_efetiva == pytest.approx(1.2875 + 1.4025, abs=1e-3)
    assert r.lb_nec == pytest.approx(0.1576, abs=5e-4)
    assert r.vrd1 == pytest.approx(139.8, abs=0.1)
    assert r.negativo is None and r.ok and not r.avisos


def test_negativo_da_regiao_e_limite_do_criterio():
    r = nv.dimensionar_direcao_macico("x", 20.0, 3.0, 40.0, 0.26, 0.225, 1.2875, 1.95, PAR)
    n = r.negativo
    assert n.face == dm.SUPERIOR and (n.bitola, n.espacamento) == (8.0, 0.12)
    assert n.as_min == pytest.approx(3.90, abs=1e-3) and n.ok
    # encostada no apoio: vale o negativo de borda da laje; abaixo do limite (0,04 tf·m/m): nenhum
    assert nv.dimensionar_direcao_macico("x", 20.0, 3.0, 40.0, 0.26, 0.225, 1.2875, 1.95, PAR, True).negativo is None
    assert nv.dimensionar_direcao_macico("x", 20.0, 0.30, 40.0, 0.26, 0.225, 1.2875, 1.95, PAR).negativo is None
    assert nv.MACICO_M_NEG_LIM == pytest.approx(0.3923, abs=1e-4)


def test_barras_das_nervuras_bastam_sem_complementar():
    r = nv.dimensionar_direcao_macico("x", 20.0, 0.0, 40.0, 0.26, 0.225, 2.70, 1.95, PAR)
    assert r.complementar is None and r.ok


def test_avisos_de_ancoragem_e_cortante():
    r = nv.dimensionar_direcao_macico("x", 20.0, 0.0, 40.0, 0.26, 0.225, 1.2875, 0.20, PAR)
    assert any("ℓb,nec" in a for a in r.avisos) and r.ok           # a ancoragem é aviso; o aço atende
    r = nv.dimensionar_direcao_macico("x", 20.0, 0.0, 200.0, 0.26, 0.225, 1.2875, 1.95, PAR)
    assert not r.ok and any("VRd1" in a for a in r.avisos)


def test_capitel_nao_retangular_recusa():
    with pytest.raises(nv.ErroNervurada):
        nv.caixa_do_capitel([(0, 0), (1, 0), (1.2, 1), (0, 1)])
    assert nv.caixa_do_capitel(_retangulo(1, 2, 3, 4)) == (1, 2, 3, 4)
    assert nv.trechos_macicos([(1, 2, 3, 4)], "x", 2.5) == [(1, 3)]
    assert nv.trechos_macicos([(1, 2, 3, 4)], "y", 2.5) == [(2, 4)]
    assert nv.trechos_macicos([(1, 2, 3, 4)], "x", 5.0) == []


def _com_capitel(carga, caixa):
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso(carga=carga)
    laje = cob.lajes[0]
    cap = _retangulo(*caixa)
    laje.nervura.vazios, _ = _vazios_fora(laje, cap)
    laje.nervura.capiteis = [cap]
    return lpr.processar_pavimento(proj, ed, cob.id).lajes[laje.id]


def test_regiao_no_meio_da_laje_com_complementar_e_memoria():
    from estructo.lajes import memoria as me
    lp = _com_capitel(3.0, (2.0, 1.5, 4.0, 3.5))
    assert lp.erro is None and lp.ok
    (reg,) = lp.nervurada.regioes
    assert set(reg.direcoes) == {"x", "y"}
    for d, r in reg.direcoes.items():
        assert r.m_pos > 0 and not r.encosta and r.ok
        assert r.as_efetiva >= r.as_necessaria - 1e-9
        # as nervuras que atravessam a região contam a menor barra delas por intereixo
        sec = lp.nervurada.secoes[d]
        cruzam = [n for n in lp.nervurada.nervuras[d] if (1.5 if d == "x" else 2.0) <= n.coord
                  <= (3.5 if d == "x" else 4.0)]
        assert r.as_nervuras == pytest.approx(min(n.arranjo.area for n in cruzam) / sec.intereixo)
    comp = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO]
    assert comp, "a mínima da maciça pede complementar"
    for p in comp:
        assert p.face == dm.INFERIOR and p.por_nervura == 0 and p.trechos[0] == p.trechos[2] == 0
        # até a face das cubetas (pedido do Eng. Rodrigo, 28/11/2026): fileiras de cubetas com centro em y = 0,975 e
        # 4,025, vazio de baixo 52 cm → faces 1,235 e 3,765; menos 2,5 cm de cobrimento de cada lado = 248 cm
        assert p.trechos[1] == 248
        for f in p.faixas:
            xs = [q[0] for q in (*f.eixo, f.inicio, f.fim)]
            ys = [q[1] for q in (*f.eixo, f.inicio, f.fim)]
            assert 1.43 - 1e-6 <= min(xs) and max(xs) <= 4.57 + 1e-6      # até as faces das cubetas
            assert 1.235 - 1e-6 <= min(ys) and max(ys) <= 3.765 + 1e-6
    texto = me.texto(me.memoria_laje(lp))
    assert "Região maciça 1" in texto and "Tabela 19.1" in texto and "seção contínua" in texto


# D-2666: oráculo escrito com as linhas das nervuras dentro da faixa maciça larga (hoje, tiras de 0,60 m)
@pytest.mark.usefixtures("nervuras_sem_faixas_antes_d2641", "nervurada_linhas_no_intereixo")
def test_regiao_junto_do_apoio_tira_o_cortante_das_nervuras():
    """Faixa maciça ao longo da V de x = 0 (x de 0 a 1,20 m): as nervuras em x contam o cortante da face da região para
    dentro, e os estribos do lado a começam nela; a região verifica o cortante como laje maciça."""
    lp = _com_capitel(12.0, (0.0, 0.0, 1.2, 5.0))
    assert lp.erro is None
    (reg,) = lp.nervurada.regioes
    assert all(r.encosta for r in reg.direcoes.values())
    assert all(r.negativo is None for r in reg.direcoes.values())
    rx = reg.direcoes["x"]
    assert rx.v > 0 and rx.v <= rx.vrd1
    for n in lp.nervurada.nervuras["x"]:
        for e in n.estribos:
            if e.lado == "a":
                assert e.inicio >= 1.2 - 1e-9
    # a nervura em y dentro da região fica toda no maciço: sem cortante próprio
    dentro = [n for n in lp.nervurada.nervuras["y"] if n.coord < 1.2]
    assert dentro and all(n.v == 0.0 and not n.estribos for n in dentro)
    # a complementar em y encosta nas duas vigas: vai até a face de fora delas menos o cobrimento, como as positivas
    comp = [p for p in lp.armacao.posicoes if p.papel == nv.PAPEL_MACICO and p.direcao == "y"]
    assert comp and comp[0].trechos[1] == 514


def test_criterio_do_negativo_da_regiao():
    from estructo import criterios as cr
    d = cr.POR_CHAVE["lajes_nervurada_macico_m_neg_lim"]
    assert d.padrao == pytest.approx(nv.MACICO_M_NEG_LIM) and d.grandeza == "forca"


def test_complementar_na_planta_positiva_sem_sobreposicao():
    """A barra da região maciça fica dentro da região, com a faixa só na largura dela, e nenhum texto dela (chamada e
    comprimento) cai sobre outro texto (nome da laje incluído) nem sobre linha de ferro (regra do Eng. Rodrigo)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    proj, ed, cob = caso(carga=3.0)
    laje = cob.lajes[0]
    cap = _retangulo(2.0, 1.5, 4.0, 3.5)
    laje.nervura.vazios, _ = _vazios_fora(laje, cap)
    laje.nervura.capiteis = [cap]
    docs, _avisos = ld.documentos(proj, ed)
    pos = next(d for d in docs if d.aplicacao.get("face") == dm.INFERIOR)
    mm = ld.E / 1000.0
    # as barras da região maciça pelo papel da posição (a chamada em duas linhas, `vao_chamada` 0, também vale para
    # outros ferros desde a P.12d6f)
    papeis = pos.aplicacao["papeis"]
    reg = [o.ferro for o in pos.objetos if o.ferro is not None and papeis.get(o.id, [None, None])[1] == nv.PAPEL_MACICO]
    assert reg
    for f in reg:
        xs, ys = [p[0] for p in f.pontos], [p[1] for p in f.pontos]
        # a região maciça de verdade vai até as faces das cubetas: x de 1,43 a 4,57 e y de 1,235 a 3,765
        assert 1.43 - 1e-6 <= min(xs) and max(xs) <= 4.57 + 1e-6 and 1.235 - 1e-6 <= min(ys) and max(ys) <= 3.765 + 1e-6
        (a, b) = f.faixa[0], f.faixa[1]
        assert 1.43 - 1e-6 <= min(a[0], b[0]) and max(a[0], b[0]) <= 4.57 + 1e-6
    caixas, linhas = [], []
    for o in pos.objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            q = ld._caixa_texto(o.anotacao, mm, False)
            caixas.append((None, o.anotacao.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
        if o.ferro is None:
            continue
        r = fd.representacao(o.ferro, ld.E, formato=fd.FORMATO_LAJE)
        for t in r.textos:
            q = ld._caixa_texto(t, mm, True)
            caixas.append((o.ferro, t.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
        if o.ferro not in reg:
            linhas += [(o.ferro, s) for pr in r.eixo if pr.tipo in ("Linha", "Polilinha")
                       for s in zip(pr.pontos, pr.pontos[1:])]
    for f in reg:
        for a in [c for c in caixas if c[0] is f and c[1][0] != "("]:
            for b in [c for c in caixas if c[0] is not f]:
                assert not (a[2] < b[4] and b[2] < a[4] and a[3] < b[5] and b[3] < a[5]), (a[1], b[1])
            for _g, s in linhas:
                assert not ld._seg_no_retangulo(s[0], s[1], a[2:]), (a[1], s)


def test_regiao_macica_ate_a_face_das_cubetas():
    """Pedido do Eng. Rodrigo (28/11/2026): a armadura do capitel vai até a face da cubeta e se distribui em toda a
    faixa maciça. Oráculo à mão: cubetas ATEX 61 com vazio de baixo de 52 cm; centros em x = 1,17 e 4,83 (as de 1,78
    e 4,22 saem, pois tocam o capitel de 2,0 a 4,0) → faces 1,17 + 0,26 = 1,43 e 4,83 − 0,26 = 4,57; em y, centros
    0,975 e 4,025 → faces 1,235 e 3,765."""
    proj, ed, cob = caso(carga=3.0)
    laje = cob.lajes[0]
    laje.nervura.vazios, _ = _vazios_fora(laje, _retangulo(2.0, 1.5, 4.0, 3.5))
    assert nv.caixa_ate_as_cubetas(laje.nervura, (2.0, 1.5, 4.0, 3.5)) == pytest.approx((1.43, 1.235, 4.57, 3.765))
