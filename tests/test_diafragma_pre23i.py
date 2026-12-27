"""PRE.23i (26/12/2026, D-4101): o vento no diafragma da laje de painéis pré-moldados. Oráculos: viga deitada resolvida à mão."""
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
from test_laje_pi_edificio_pre23 import secao
from test_peca_pre_moldada_pre4 import portico

from estructo import execucao_global as eg
from estructo import relatorio_pecas as rp
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import Criterio
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.vento import CasoVento

TRINTA = (0.0, 10.0, 20.0, 30.0)


def galpao(xs=TRINTA, y=8.0, vento=True):
    """Pilares 40 × 40 de 4 m em duas filas a 8 m, vigas de 40 e painéis π de 8 m; vento a 0° e a 90°, sem excentricidade."""
    projeto, e = portico(xs=xs)
    fund, pav = e.pavimentos
    for i, x in enumerate(xs, len(xs) + 1):
        q = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=pav.id, insercao=el.INSERCOES_PILAR[0], altura_fundacao=0.60)
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
        e.pilares.append(q)
    fim = xs[-1]
    linhas = [[(0, 0), (fim, 0)], [(0, y), (fim, y)], *([(x, 0), (x, y)] for x in xs)]
    pav.vigas = [el.Viga(f"V{i}", pontos=p, b=0.40, h=0.90) for i, p in enumerate(linhas, 1)]
    pav.lajes = [el.Laje(f"L{i}", contorno=[(a, 0), (b, 0), (b, y), (a, y)], espessura=0.12) for i, (a, b) in enumerate(zip(xs, xs[1:]), 1)]
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, 90.0, al.CriteriosPaineis()))
    e.vento.v0, e.vento.categoria, e.vento.classe, e.vento.excentricidade = 40.0, "II", "A", 0.0
    e.vento.casos = [CasoVento(0.0, ca=1.2), CasoVento(math.pi / 2, ca=1.2)] if vento else []
    projeto.criterios.append(Criterio("analise_acoes_horizontais", 1.0 if vento else 0.0, "edifício", e.id))
    return projeto, e, pav


def _no(s, vento=0.0, fd=0.0, r=0.0, fs=0.0, mz=0.0):
    return dg.NoPiso("P", s, r, vento, fd, fs, mz)


def _maiores(nos, extensao=(0.0, 20.0)):
    x = dg.cortes(nos, extensao)
    assert x[-1].sobra == pytest.approx((0.0, 0.0), abs=1e-6)
    return max(abs(c.v) for c in x), max(abs(c.m) for c in x)


def test_viga_deitada_de_20_m_com_100_kn():
    """q = 5 kN/m. Apoios nas pontas ou um só no meio: V = 50 e M = 5 · 20²/8 = 250. Tudo num pilar da ponta, com a torção num binário de
    100 · 10/8 = 125 kN entre as duas filas: balanço de 20 m, V = 100 e M = 5 · 20²/2 = 1000; o binário como torção do pilar dá o mesmo.
    O sentido vem do equilíbrio em torno do pilar: o vento gira −100 · 10, o binário +125 · 8."""
    assert _maiores([_no(0, 50, -50), _no(20, 50, -50)]) == pytest.approx((50.0, 250.0))
    assert _maiores([_no(10, 100, -100)]) == pytest.approx((50.0, 250.0))
    vento = [_no(0, 50), _no(20, 50)]
    assert _maiores([*vento, _no(0, 0, -100), _no(0, r=8, fs=125), _no(0, r=0, fs=-125)]) == pytest.approx((100.0, 1000.0))
    assert _maiores([*vento, _no(0, 0, -100, mz=1000.0)]) == pytest.approx((100.0, 1000.0))


def test_vento_excentrico_vira_carga_linear():
    """100 kN a 2 m do meio de 20 m: q = 5 ± 12 · 200/20³ · 10 = 5 ± 3, 2 kN/m numa ponta e 8 na outra. Até o meio, (2 + 5)/2 · 10 = 35 kN, com
    momento 2 · 10²/2 + 3 · 10²/6 = 150."""
    f = dg.Fachada([_no(12, 100)], (0.0, 20.0))
    assert f.ate(10.0) == pytest.approx((35.0, 150.0)) and f.ate(20.0) == pytest.approx((100.0, 100 * 8.0))


def test_braco_e_resistencias():
    """Laje de 30 × 8: 0,8 · 8 = 6,40; de 8 × 8, 0,6 · 8 = 4,80; de 12 × 8, 0,15 · (12 + 24) = 5,40. C25 com capa de 5 cm: fctd = 0,7 · 2,565/1,4 = 1,2825;
    0,15 · 1,2825 · 50 = 9,62 kN/m; bielas: 0,27 · 0,9 · 25/1,4 · 50 = 217 kN/m."""
    assert [dg.braco(v, 8.0) for v in (30.0, 8.0, 12.0)] == pytest.approx([6.40, 4.80, 5.40])
    assert dg.resistencias(25.0, 0.05) == pytest.approx((9.62, 216.96), rel=1e-3)


def _a_90(projeto, e):
    return next(d for d in dg.verificar(projeto, e) if d.direcao == "90°")


def test_galpao_de_pilares_iguais():
    """O piso rígido divide F por igual entre as quatro linhas de pilares. A fachada tem 30,40 m: no eixo da primeira linha,
    V = F · (0,25 − 0,20/30,4) = 0,2434·F; no meio, M = F · 30,4/8 − F/4 · (15 + 5) = −1,2·F. O corte tem 8,40 m, z = 6,72 m."""
    projeto, e, _pav = galpao()
    casos = dg.vt.casos_do_edificio(projeto, e)[0]
    do_vento = next(c for c in casos if abs(c.angulo) > 1.0).forcas
    forca = sum(p.forca for p in do_vento.pisos) + do_vento.na_base            # a meia faixa de baixo soma-se ao 1º piso (D-2351)
    d = _a_90(projeto, e)
    assert not d.motivo and d.forca == pytest.approx(forca, rel=1e-6)
    assert d.vd == pytest.approx(1.4 * 0.24342 * forca, rel=1e-3) and d.junta == pytest.approx(d.vd / 6.72, rel=1e-5)
    assert d.md == pytest.approx(1.4 * 1.2 * forca, rel=5e-3)
    assert d.borda == pytest.approx(d.md / 6.72 / 434.78 * 10.0, rel=1e-3)
    assert d.rd == pytest.approx(1.4 * forca / 8.0, rel=1e-3)


def test_pilar_parede_na_ponta_puxa_a_forca():
    """Com a primeira linha muito mais rígida, a laje leva quase tudo a ela: a junta passa do limite que dispensa e pede tela, As = v/(µ·fyd)."""
    projeto, e, _pav = galpao()
    e.vento.v0 = 45.0
    folgado = _a_90(projeto, e)
    for q in e.pilares:
        if q.x == 0.0:
            for lance in q.lances:
                lance.h = 2.0
    d = _a_90(projeto, e)
    assert d.rd > 1.5 * folgado.rd and d.pilar in ("P1", "P5")
    assert folgado.tela == 0.0 and d.junta > d.dispensa and d.tela == pytest.approx(d.junta / 434.78 * 10.0, rel=1e-4)
    assert dg.avisos([folgado, d]) == [f"Cobertura: diafragma da laje, vento a 90°: tela de {d.tela:.2f} cm²/m a mais nas juntas".replace(".", ",")]


def test_o_que_nao_se_verifica():
    projeto, e, pav = galpao()
    pav.lajes[1].nervura.capa = 0.0
    assert {d.motivo for d in dg.verificar(projeto, e)} == {dg.SEM_CAPA}
    assert [d.motivo for d in dg.verificar(*galpao(vento=False)[:2])] == [dg.SEM_VENTO]
    projeto, e, pav = galpao()
    del pav.lajes[1]                                     # o vão do meio sem laje: só as vigas ligam os dois lados
    assert "pedaços" in _a_90(projeto, e).motivo
    assert dg.verificar(*portico()) == []


@pytest.mark.parametrize("de, ate", [(14.5, 15.5), (12.31, 12.45)])
def test_laje_partida(de, ate):
    """Vazio de fora a fora: no meio, onde o cortante é nulo e o momento, máximo; e estreito, entre dois cortes."""
    projeto, e, pav = galpao()
    pav.aberturas.append(el.Abertura("S1", laje_id=pav.lajes[1].id, contorno=[(de, -1), (ate, -1), (ate, 9), (de, 9)]))
    assert "pedaços" in _a_90(projeto, e).motivo


def test_rasgo_estreito_que_deixa_um_metro_de_laje():
    """O corte passa pelo rasgo de 14 cm: sobra laje de y = −0,20 a 1,00, z = 0,8 · 1,20 = 0,96 m, e o aço da borda é o do momento dali."""
    projeto, e, pav = galpao()
    inteira = _a_90(projeto, e)
    pav.aberturas.append(el.Abertura("S1", laje_id=pav.lajes[1].id, contorno=[(12.31, 1), (12.45, 1), (12.45, 9), (12.31, 9)]))
    d = _a_90(projeto, e)
    assert d.md < inteira.md and d.borda == pytest.approx(d.md / 0.96 / 434.78 * 10.0, rel=1e-2)


def test_folga_de_desenho_e_laje_solta():
    """1 mm entre a laje e a face da viga não parte o piso; nem a laje maciça de 2 × 2 m ao lado do prédio. A primeira junta passa a ser a da face da
    viga, a 0,401 m da ponta: V = F · (0,25 − 0,401/30,4) = 0,2368·F, com os mesmos 6,72 m de braço."""
    projeto, e, pav = galpao()
    inteira = _a_90(projeto, e)
    for x, (a, b) in zip(pav.lajes, zip(TRINTA, TRINTA[1:])):
        x.contorno = [(a + 0.201, 0.201), (b - 0.201, 0.201), (b - 0.201, 7.799), (a + 0.201, 7.799)]
    pav.lajes.append(el.Laje("L9", contorno=[(12, 12), (14, 12), (14, 14), (12, 14)], espessura=0.12))
    d = _a_90(projeto, e)
    assert not d.motivo and d.borda == pytest.approx(inteira.borda, rel=1e-3)
    assert d.junta == pytest.approx(1.4 * 0.2368 * d.forca / 6.72, rel=2e-3)


def test_pilar_longe_da_laje():
    """O último vão sem laje: o P4 e o P8 ficam a 30 − 20,20 = 9,80 m dela."""
    projeto, e, pav = galpao()
    del pav.lajes[2]
    assert _a_90(projeto, e).motivo.endswith("está a 9,80 m da laje")


def test_forcas_que_nao_fecham():
    """Sem as barras de um pilar, o piso não se equilibra."""
    projeto, e, _pav = galpao()
    snap, resultados = dg.portico_do_vento(projeto, e)
    fora = next(p.id for p in e.pilares if p.nome == "P1")
    manco = replace(snap, barras=tuple(b for b in snap.barras if not b.origem or b.origem[0].elemento_id != fora))
    assert all("não equilibram" in d.motivo for d in dg.do_portico(projeto, e, (manco, resultados)))


def test_no_global_e_no_relatorio():
    projeto, e, _pav = galpao()
    r = eg.executar(projeto, e, ("grelhas", "portico"))
    assert len(r.diafragmas) == 2
    pagina = rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=r))
    assert "Vento no diafragma da laje" in pagina and "90°" in pagina and "Atende" in pagina
    assert "rode o processamento global" in rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=SimpleNamespace(lajes={})))
