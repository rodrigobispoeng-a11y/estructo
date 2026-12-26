"""VI.11e3r (D-2643): negativo da nervurada bidirecional por faixa, como o TQS V25: a faixa maciça junto da viga, as nervuras e a linha do
pilar da laje lisa, cada uma com o momento e a mínima dela.

Oráculo: FOR0003.FAN (Piso 1) dos modelos-padrão EST-OP-LAJES e EST-OP-GEOMETRIA-2: Mk em tf·m/m na largura da faixa e As em cm² na faixa
ou por nervura. À mão:
- faixa junto da viga: ρmín·b·h = 0,15 % × 37,2 × 30 = 1,674 cm²;
- L1|L4, faixa da direita: Md = 3,8116 × 0,372 × 1,4 × 9,80665 = 19,47 kN·m.
"""
from __future__ import annotations

import math

import pytest

import tools.obra_padrao_lajes_tqs as op
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import memoria as me
from estructo.lajes import negativos_bi as nb
from estructo.lajes import processamento as pl
from estructo.modelo import Criterio

KNM = 1.4 * 9.80665
MIN_FAIXA = 0.0015 * 37.2 * 30
NERVURA = {"x": 1.4763, "y": 1.5400}                                          # cm² por nervura (FAN)
CONTINUIDADE = {("L1", "y1"): (3.8116, 1.8178), ("L2", "y1"): (3.7239, 1.7750), ("L3", "y1"): (3.8116, 1.8178),
                ("L1", "x1"): (3.3458, MIN_FAIXA), ("L4", "x1"): (3.3590, MIN_FAIXA)}      # a faixa mais carregada: Mk, As


def _lajes(proj, **criterios):
    ed = proj.edificios[0]
    # padrões do app que a base dos testes desliga: o d do TQS (D-2463) e as faixas negativas (D-2468)
    criterios = {"lajes_altura_util_camadas_tqs": True, "lajes_faixas_negativas_tqs": True, **criterios}
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.fixture(scope="module")
def lajes():
    return _lajes(op.projeto_lajes())


@pytest.fixture(scope="module")
def lisa():
    from tools.obra_padrao_geo_tqs import projeto_geometria
    return _lajes(projeto_geometria())["L1"]


def _camadas(lp, lado=None, macica=None):
    return [c for c in lp.dimensionamento.camadas if c.papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)
            and lado in (None, c.lado) and macica in (None, c.regioes[0][2] > 0)]


def test_faixa_junto_da_viga_na_borda_e_na_continuidade(lajes):
    vistas = 0
    for nome, lp in lajes.items():
        assert not lp.erro
        for c in _camadas(lp, macica=True):
            esperado = CONTINUIDADE.get((nome, c.lado), (0, MIN_FAIXA))[1]
            assert len(c.regioes) == 2                                          # uma em cada ponta do lado
            for t0, t1, n in c.regioes:
                vistas += 1
                assert t1 - t0 == pytest.approx(0.372, abs=5e-4)
                assert c.as_necessaria * (t1 - t0) == pytest.approx(esperado, rel=0.01), (nome, c.lado)
                assert n * dm.area_barra(c.bitola) >= c.as_necessaria * (t1 - t0)
    assert vistas == 2 * 17                                                      # 10 bordas e 7 vigas comuns


@pytest.mark.parametrize("chave", CONTINUIDADE)
def test_momento_da_faixa_e_o_da_linha_da_grelha_dela(lajes, chave):
    nome, lado = chave
    faixas = [t for t in lajes[nome].nervurada.negativos_faixas[lado].trechos if t.macica]
    assert max(t.md for t in faixas) == pytest.approx(CONTINUIDADE[chave][0] * 0.372 * KNM, rel=0.012)


def test_nervuras_ficam_com_a_minima_delas(lajes):
    """No modelo todas as nervuras têm o momento abaixo do Md,mín (o maior, 4,7654 × 0,1605 × 1,4 × 9,80665 = 10,50 kN·m)."""
    for nome, lp in lajes.items():
        for lado in {c.lado for c in _camadas(lp)}:
            (c,) = _camadas(lp, lado, macica=False)
            assert c.as_necessaria * 0.61 == pytest.approx(NERVURA[c.direcao], rel=0.003), (nome, lado)
            ((t0, t1, _n),) = c.regioes
            assert t1 - t0 == pytest.approx(5.0 - 0.15 - 2 * 0.372, abs=2e-3)
    maior = max(t.md for t in lajes["L1"].nervurada.negativos_faixas["y1"].trechos if not t.macica)
    assert maior == pytest.approx(4.7654 * 0.1605 * KNM, rel=0.02)


def test_barras_distribuidas_so_na_regiao_de_cada_uma(lajes):
    lp = lajes["L1"]
    for p in lp.armacao.posicoes:
        if p.papel not in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE):
            continue
        for f in p.faixas:
            k = 1 if f.direcao == "x" else 0
            a, b = f.inicio[k], f.fim[k]
            contadas = p.bitola == 8.0
            assert f.junto_da_viga == contadas and (f.quantidade == 4) == contadas
            assert a < f.eixo[0][k] < b and (b - a) == pytest.approx((f.quantidade - 1) * p.espacamento, abs=0.12)
            assert (b < 0.45 or a > 4.55) if contadas else (0.447 < a and b < 4.553)


LISA = [("y0", 5.952, 0.449, 3.5312, 2.0291), ("y1", 12.047, 0.449, 5.3478, 3.1344), ("y0", 12.352, 0.0, 11.9316, 2.6677),
        ("y1", 11.743, 0.0, 11.0954, 2.4196), ("y1", 12.352, 0.0, None, 1.5478)]


@pytest.mark.parametrize("lado, coord, b, mk, as_", LISA)
def test_laje_lisa_linha_do_pilar_e_nervura_do_pico(lisa, lado, coord, b, mk, as_):
    """A faixa sem cubetas na linha do pilar e a nervura do pilar, cada uma com o momento dela; antes o maior momento por metro ia todo para
    uma nervura e a laje parava («não cabe na nervura»)."""
    assert not lisa.erro
    (t,) = [t for t in lisa.nervurada.negativos_faixas[lado].trechos if abs(t.coord - coord) < 0.01]
    assert t.b == pytest.approx(b, abs=1e-3)
    if mk is not None:
        assert t.md == pytest.approx(mk * (b or 0.1605) * KNM, rel=0.012)
    (c, r), = [(c, r) for c in _camadas(lisa, lado) for r in c.regioes if r[0] < coord < r[1]]
    necessario = c.as_necessaria * (r[1] - r[0])
    # a que não tem faixa ao lado divide pelo intereixo; a que tem concentra o aço dela na largura que sobra
    assert necessario == pytest.approx(as_, rel=0.02)
    (f,) = [f for p in lisa.armacao.posicoes if p.papel == c.papel and (p.bitola, p.espacamento) == (c.bitola, c.espacamento)
            for f in p.faixas if f.lado == lado and r[0] < (f.inicio[0] + f.fim[0]) / 2 < r[1]]
    assert f.quantidade * dm.area_barra(c.bitola) >= necessario * 0.995


def test_faixas_estreitas_da_laje_lisa(lisa):
    """Junto das vigas V3 e V4 (16,75 cm) e V1 e V2 (21,5 cm): FAN 0,7538 e 0,9675 cm² = 0,15 %·b·h."""
    for lado, b in (("y0", 16.75), ("y1", 16.75), ("x0", 21.5), ("x1", 21.5)):
        c = next(c for c in _camadas(lisa, lado, macica=True) if len(c.regioes) == 2)
        assert [c.as_necessaria * (t1 - t0) for t0, t1, _n in c.regioes] == pytest.approx([0.0015 * b * 30] * 2, rel=2e-3)


def test_sem_o_criterio_um_negativo_so_no_lado():
    sem = _lajes(op.projeto_lajes(), lajes_nervurada_negativo_faixas_tqs=False)["L1"]
    cams = [c for c in sem.dimensionamento.camadas if c.papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)]
    assert sorted(c.lado for c in cams) == ["x0", "x1", "y0", "y1"] and not any(c.regioes for c in cams)
    assert not sem.nervurada.negativos_faixas


def test_nenhum_momento_se_perde():
    """Linha no eixo da nervura, entre duas nervuras (metade para cada) e dentro da faixa maciça."""
    ts = [nb.Trecho(0.25, 0.07, 0.45, 0.38), nb.Trecho(0.75, 0.45, 1.06), nb.Trecho(1.36, 1.06, 1.67)]
    linhas = [fxs.Faixa("x", y, 0.3, m, comprimento=c) for y, m, c in ((0.2, 10.0, 1.0), (0.4, 5.0, 2.0), (0.76, 20.0, 0.5), (1.05, 8.0, 0.8))]
    md = nb.momentos_do_apoio(ts, linhas, 0.61)
    assert [m for m, _c in md] == pytest.approx([4.5, 6.0 + 1.2, 1.2]) and [c for _m, c in md] == [2.0, 0.8, 0.8]


def test_faixa_que_nao_cabe_recusa_com_o_motivo():
    par = dm.ParametrosLaje(fck=25.0, cobrimento=0.025)
    with pytest.raises(ValueError, match="não cabe na faixa maciça de 20.0 cm"):
        nb._camada_macica(nb.Trecho(0.2, 0.1, 0.3, 0.2, md=60.0), "x0", dm.NEGATIVA_BORDA, 0.20, par)
    c = nb._camada_macica(nb.Trecho(0.2, 0.1, 0.3, 0.2, md=0.0), "x0", dm.NEGATIVA_BORDA, 0.20, par, existente=0.2)
    assert c.as_necessaria * 0.2 == pytest.approx(0.0015 * 20 * 20 - 0.2)


def _com_unidirecional(unis):
    """O modelo com as lajes `unis` trocadas pela unidirecional do modelo próprio dela (nervuras em x ou em y)."""
    proj, outro = op.projeto_lajes(), op.projeto_lajes(uni=True)
    a, b = (p.edificios[0].pavimentos[1].lajes for p in (proj, outro))
    for i, laje in enumerate(b):
        if laje.nome in unis:
            laje.contorno = a[i].contorno
            a[i] = laje
    return proj


def test_faixa_da_bidirecional_ao_lado_de_unidirecional():
    """O TQS pede a mesma faixa de 1,674 cm² em 37,2 cm (EST-OP-LAJES-UNB). O negativo que cruza o apoio conta, e só o que falta vira barra."""
    lajes = _lajes(_com_unidirecional({"L2", "L4", "L6"}))
    vistas = 0
    for lp in lajes.values():
        assert not lp.erro, lp.erro
        for lado, ap in lp.painel.apoios.items():
            cams = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_CONTINUIDADE and c.lado == lado]
            if not ap.vizinha or not cams:
                continue
            corrida = sum(c.as_efetiva for c in cams if not c.regioes)
            for c in (c for c in cams if c.regioes):
                for t0, t1, n in c.regioes:
                    assert corrida * (t1 - t0) + c.as_necessaria * (t1 - t0) >= MIN_FAIXA * 0.999
                    assert n * dm.area_barra(c.bitola) >= c.as_necessaria * (t1 - t0) - 1e-9
                    assert "além do que cruza o apoio" in c.regra_min
                    vistas += 1
            assert any(c.regioes for c in cams) or corrida * 0.372 >= MIN_FAIXA * 0.999
    assert vistas


def test_memoria_diz_a_regiao_e_a_secao(lajes):
    texto = "\n".join(linha for it in me.memoria_nervurada(lajes["L1"]) for linha in it.linhas)
    assert "faixa maciça 37,2 × 30 cm" in texto and "4 barras" in texto and "TQS" not in texto.split("seção resistente: faixa maciça")[1][:80]


def _ferros(lajes, proj):
    from estructo.aplicacoes import laje_desenho as ld
    ed = proj.edificios[0]
    doc = ld.documento(ed, ed.pavimentos[1], [lajes[k] for k in sorted(lajes)], dm.SUPERIOR)
    return [o.ferro for o in doc.objetos if o.ferro is not None]


def test_planta_chamadas_da_faixa_junto_da_viga_sem_encostar():
    """As barras das duas direções se cruzam nos cantos: a chamada de cada uma começa depois da outra e não toca nenhuma outra chamada; a
    faixa não leva a largura «(27)», que a chamada «4 N2» já diz."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    proj = op.projeto_lajes()
    ferros = _ferros(_lajes(proj), proj)
    juntos = [f for f in ferros if not f.largura_da_faixa_na_planta]
    assert len(juntos) == 34
    caixas = []
    for f in ferros:
        textos = fd.representacao(f, 50, fd.FORMATO_LAJE).textos
        if f in juntos:
            assert not any(t.texto.startswith("(") for t in textos)
        caixas += [(f, ld._caixa_do_texto(t, 0.05)) for t in textos if " N" in t.texto or "C/" in t.texto]
    for f, a in caixas:
        if f in juntos:
            assert not [g.marca for g, b in caixas if g is not f and ld._caixas_se_tocam(a, b)]
    for f in juntos:                               # a chamada não cruza a barra da outra direção
        (a,) = [q for g, q in caixas if g is f]
        for g in juntos:
            p, q = ld._reta(g)
            assert g is f or not ld._segmento_corta_caixa(p, q, a)


def test_faixa_das_nervuras_fora_da_viga_de_borda():
    from estructo.aplicacoes import laje_desenho as ld
    proj = op.projeto_lajes()
    borda = [f for f in _ferros(_lajes(proj), proj) if getattr(f, "trecho_na_viga", None) and f.largura_da_faixa_na_planta]
    assert len(borda) == 10
    for f in borda:
        p, q = sorted(ld._reta(f))
        k = 0 if abs(p[1] - q[1]) < 1e-9 else 1
        fr = (f.faixa[0][k] - p[k]) / math.dist(p, q)
        assert not f.trecho_na_viga[0] <= fr <= f.trecho_na_viga[1]


def test_faixas_juntas_na_minima_mostram_o_maior_momento():
    """Revisão de 26/12/2026 (EST-OP-VAOS, L4 do Tipo): as faixas das duas pontas do lado, 10,72 e 21,13 kN·m/m, têm as duas a armadura
    mínima. A camada junta ficava com o momento da primeira, e a laje espelhada, com o outro."""
    a, b = (dm.Camada(dm.NEGATIVA_BORDA, "y", dm.SUPERIOR, "y1", md, 0.26, as_calc=0.5, as_min=4.5, regra_min="r", bitola=10.0, espacamento=0.135,
                      regioes=((t, t + 0.6, 5),)) for md, t in ((10.72, 10.0), (21.13, 19.4)))
    for cams in ([a, b], [b, a]):
        (c,) = nb._iguais(cams)
        assert c.md == 21.13 and c.regioes == ((10.0, 10.6, 5), (19.4, 20.0, 5))
