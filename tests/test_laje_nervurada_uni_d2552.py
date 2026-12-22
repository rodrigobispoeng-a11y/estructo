"""D-2552 (VI.11e3e3): nervurada unidirecional dimensionada e armada × faixas FAP/FAN do TQS V26 (modelo-padrão
`python -m tools.obra_padrao_lajes_tqs --uni`, Piso 1, seis lajes de 5 × 5 m, nervura 12/60, h 30, c 2,5 cm).

Oráculos:
1. FOR0003.FAP: Mk por metro de largura da seção (tf·m/m), d (cm) e As (cm²) de cada nervura (retângulo 12 × 30) e de
   cada faixa maciça das pontas (32,5 × 30). A conta fecha à mão no retângulo com fck = 300 e fyk = 5000 kgf/cm²:
   K = Md/(0,85·fcd·b·d²), λx/d = 1 − √(1 − 2K), As = Md/(d·(1 − λx/2d)·fyd). Mínima: 0,15 %·b·h = 0,54 e 1,4625 cm².
2. Tela da capa, à mão: pd = 1,4·(25·0,05 + 2,4517) = 5,182 kN/m² (1 kN/m² = 0,10 tf/m² de permanente e 0,15 de
   acidental, em kN); m = pd·0,60²/8 = 0,2332 kN·m/m; mínima 0,9 cm²/m (Tabela 19.1); Q92 tem π·0,42²/4/0,15 = 0,924.
"""
import math

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes

# laje: (origem x, origem y do painel); direção das nervuras; {coordenada: (Mk tf·m/m, d cm, As cm²)}
NERVURAS = {
    "L1": ("x", {0.665: (4.0686, 27.185, 0.5911), 1.265: (5.0058, 27.0, 0.7364), 1.865: (5.4387, 27.1, 0.7989),
                 2.465: (5.6564, 27.1, 0.8319), 3.065: (5.8672, 27.1, 0.8640), 3.665: (5.9917, 27.1, 0.8829),
                 4.265: (5.4786, 27.1, 0.8049), 4.865: (3.1581, 27.185, 0.5400)}),
    "L4": ("y", {0.135: (2.9050, 27.185, 0.5400), 0.735: (4.0863, 27.185, 0.5937), 1.335: (5.0113, 27.0, 0.7372),
                 1.935: (5.4371, 27.1, 0.7986), 2.535: (5.6507, 27.1, 0.8310), 3.135: (5.8392, 27.1, 0.8597),
                 3.735: (5.8858, 27.1, 0.8668), 4.335: (5.2078, 27.0, 0.7670)}),
    "L5": ("x", {5.665: (4.9756, 27.0, 0.7318), 6.265: (5.9925, 27.1, 0.8830), 6.865: (6.0377, 27.1, 0.8899),
                 7.465: (5.8166, 27.1, 0.8563), 8.065: (5.5053, 27.1, 0.8090), 8.665: (4.9382, 27.0, 0.7261),
                 9.265: (3.8991, 27.185, 0.5659), 9.865: (2.5482, 27.185, 0.5400)}),
}
FAIXAS = {
    "L1": ("y", {0.2375: (4.0982, 25.7, 1.7106), 4.7625: (3.0209, 26.0, 1.4625)}),
    "L4": ("x", {5.2375: (3.1795, 26.0, 1.4625), 9.7625: (4.2732, 25.7, 1.7856)}),
    "L5": ("y", {5.2375: (3.0898, 26.0, 1.4625), 9.7625: (3.0433, 26.0, 1.4625)}),
}


def _as_retangulo(mk, b, d):
    """cm²: conta à mão do cabeçalho; mk em tf·m/m, b e d em cm."""
    md = 1.4 * mk * b                                 # tf·cm (Mk·(b/100) m · 100 cm/m)
    k = md / (0.85 * 0.300 / 1.4 * b * d * d)
    x = 1 - math.sqrt(1 - 2 * k)
    return max(md / (d * (1 - x / 2) * 5.0 / 1.15), 0.0015 * b * 30)


@pytest.mark.parametrize("b, tabela", [(12.0, NERVURAS), (32.5, FAIXAS)])
def test_faixas_do_tqs_sao_retangulos(b, tabela):
    """O oráculo por si: as faixas do FAP fecham no retângulo bw × h, sem a mesa."""
    for _d, linhas in tabela.values():
        for mk, d, as_ in linhas.values():
            assert _as_retangulo(mk, b, d) == pytest.approx(as_, rel=2e-4)


@pytest.fixture(scope="module")
def piso():
    proj = projeto_lajes(True)
    ed = proj.edificios[0]
    proc = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id)
    lajes = {lp.nome: lp for lp in proc.lajes.values()}
    assert all(lp.erro in (None, "") for lp in lajes.values())
    return proj, ed, proc, lajes


@pytest.mark.parametrize("nome", sorted(NERVURAS))
def test_nervuras_como_o_fap(piso, nome):
    lp = piso[3][nome]
    direcao, linhas = NERVURAS[nome]
    nd = lp.nervurada
    assert nd.unidirecional and nd.ordem[0] == direcao and nd.ok
    feitas = {round(n.coord, 4): n for n in nd.nervuras[direcao]}
    assert sorted(feitas) == pytest.approx(sorted(linhas))
    for coord, (_mk, d, as_) in linhas.items():
        n = feitas[coord]
        assert n.d * 100 == pytest.approx(d, abs=0.001) or as_ <= 0.54      # na mínima, o arranjo pode variar
        assert n.as_necessaria == pytest.approx(as_, rel=0.05)              # aço necessário: meta de 5 %


@pytest.mark.parametrize("nome", sorted(FAIXAS))
def test_faixas_macicas_como_o_fap(piso, nome):
    lp = piso[3][nome]
    direcao, linhas = FAIXAS[nome]
    feitas = {round(n.coord, 4): n for n in lp.nervurada.nervuras[direcao]}
    assert sorted(feitas) == pytest.approx(sorted(linhas))
    for coord, (_mk, _d, as_) in linhas.items():
        n = feitas[coord]
        assert n.faixa == pytest.approx(0.325)
        assert n.as_necessaria == pytest.approx(as_, rel=0.05)
        s = nv.espacamento_na_faixa(n.faixa, n.arranjo.n, n.arranjo.phi, 0.025)
        assert 0.08 - 1e-9 <= s <= 0.20 + 1e-9


def test_positivos_nas_nervuras_e_dentro_das_faixas(piso):
    lp = piso[3]["L1"]
    inferiores = [p for p in lp.armacao.posicoes if p.face == dm.INFERIOR]
    nas_nervuras = [p for p in inferiores if p.por_nervura]
    assert {p.direcao for p in nas_nervuras} == {"x"}
    assert sum(f.quantidade for p in nas_nervuras for f in p.faixas) == 8
    nas_faixas = [f for p in inferiores if not p.por_nervura for f in p.faixas]
    assert len(nas_faixas) == 2
    for f, centro in zip(sorted(nas_faixas, key=lambda q: q.inicio[0]), (0.2375, 4.7625)):
        assert centro - 0.325 / 2 + 0.025 <= f.inicio[0] <= f.fim[0] <= centro + 0.325 / 2 - 0.025


def test_negativos_do_lado_paralelo_so_nas_faixas(piso):
    """L1: viga V1 (y = 0) paralela às nervuras: o negativo de borda em y fica nas duas faixas, com a mínima da seção
    cheia, 0,15 % · 30 · 100 = 4,5 cm²/m; em x = 0 (ponta das nervuras), distribuído no lado inteiro."""
    lp = piso[3]["L1"]
    borda = {p.direcao: p for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA}
    assert len(borda["y"].faixas) == 2 and all(f.parcial for f in borda["y"].faixas)
    for f in borda["y"].faixas:
        assert min(abs(0.5 * (f.inicio[0] + f.fim[0]) - c) for c in (0.2375, 4.7625)) < 1e-6
    cam = next(c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA and c.direcao == "y")
    assert cam.as_necessaria == pytest.approx(4.5)
    assert len(borda["x"].faixas) == 1 and borda["x"].faixas[0].quantidade > 20


def test_continuidade_completa_nas_faixas(piso):
    """Viga entre L1 (nervuras em x) e L2 (em y): o negativo das nervuras cruza o lado inteiro e o das faixas maciças de
    L2 completa a mínima da seção cheia (4,5 cm²/m)."""
    lp = piso[3]["L1"]
    cams = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_CONTINUIDADE and c.lado == "x1"]
    assert len(cams) == 2 and all(c.ok for c in cams)
    assert sum(c.as_efetiva for c in cams) >= 4.5
    assert cams[0].as_efetiva + cams[1].as_necessaria == pytest.approx(4.5)


def test_capa_sempre_com_tela(piso):
    m = piso[3]["L1"].nervurada.mesa_dim
    assert m.uma_direcao and m.md == pytest.approx(0.2332, abs=2e-4)
    assert m.as_min == pytest.approx(0.9) and m.tela == "Q92" and m.ok


def test_cortante_da_nervura_vrd1(piso):
    """VRd1 (19.4.1) à mão, nervura com 2 ø8: fctd = 0,21·30^(2/3)/1,4 = 1,4482 MPa; τRd = 0,3621; k = 1,6 − 0,271 =
    1,329; ρ1 = 1,0053/(12·27,1) = 0,003091; VRd1 = 362,1·1,329·(1,2 + 0,12365)·0,12·0,271 = 20,71 kN."""
    n = next(q for q in piso[3]["L1"].nervurada.nervuras["x"] if abs(q.coord - 3.065) < 1e-6)
    assert (n.arranjo.n, n.arranjo.phi) == (2, 8.0)
    assert n.vrd1 == pytest.approx(20.71, abs=0.02) and n.v <= n.vrd1


def test_memoria_resumo_e_3d(piso):
    from estructo import resumos_lajes_contencoes as rl
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import memoria_memorial as mm
    from estructo.lajes.memoria import memoria_laje
    _proj, ed, _proc, lajes = piso
    lp = lajes["L1"]
    texto = "\n".join(x for it in memoria_laje(lp) for x in [it.titulo, *it.linhas])
    assert "Faixa maciça em y" in texto and "retângulo bw × h, sem a mesa" in texto
    titulos = [s.titulo for s in mm.memoria_da_laje(lp).secoes]
    assert any(t.startswith("Faixas maciças em y") for t in titulos)
    assert any(a.rotulo.startswith("Faixa maciça y") for a in rl.resumo_da_laje(lp).armaduras)
    dados = ld._laje_3d(lajes["L4"], ed)
    assert dados["direcao_principal"] == "y" and {r["d"] for r in dados["nervuras"]} == {"y"}


def test_enchimento_3d_para_na_faixa_macica(piso):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.colisao import colocacao as co
    _proj, ed, _proc, lajes = piso
    dados = ld._laje_3d(lajes["L1"], ed)
    peças = co._enchimentos(dados)
    assert peças and all(p.origem[0] == pytest.approx(0.40) for p in peças)      # face da viga 0,075 + 0,325


def test_capitel_na_unidirecional_continua_recusado():
    proj = projeto_lajes(True)
    ed = proj.edificios[0]
    laje = next(x for x in ed.pavimentos[1].lajes if x.nome == "L1")
    laje.nervura.capiteis = [[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]]
    proc = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id, lajes=[laje.id])
    assert "D-2552" in proc.lajes[laje.id].erro


def test_malha_comum_nao_vira_faixa_macica():
    """Sem uma peça no meio da L2 a malha é a comum: as transversais são linhas da capa de 5 cm. A T de borda dela tem por
    acaso a área do retângulo da nervura (0,060·0,36/0,60 = 0,12·0,30 m²), que não a torna a malha da D-2550."""
    proj = projeto_lajes(True)
    ed = proj.edificios[0]
    laje = next(x for x in ed.pavimentos[1].lajes if x.nome == "L2")
    v = laje.nervura.vazios
    xs, ys = (sorted({round(q.centro[k], 3) for q in v}) for k in (0, 1))
    laje.nervura.vazios = [q for q in v if abs(q.centro[0] - xs[4]) > 0.01 or abs(q.centro[1] - ys[3]) > 0.01]
    assert len(laje.nervura.vazios) == len(v) - 1
    n = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id, lajes=[laje.id]).lajes[laje.id].nervurada
    assert not n.nervuras[n.ordem[1]] and any("só a tela da capa" in a for a in n.avisos)


def test_faixa_estreita_com_uma_barra():
    """b = 8 cm e c = 2,5 cm: 8 − 5 − 0,8 = 2,2 cm entre eixos, duas barras não cabem com folga. b = 32,5 cm: 26,7 cm em
    dois vãos = 13,35 → 13,0 cm."""
    from types import SimpleNamespace as N
    par = dm.ParametrosLaje(30.0, 0.025)
    mom = N(faixas={"y": [N(coord=1.0, m=10.0, largura=0.08, combinacao="C1")]})
    (n,) = nv.dimensionar_faixas_macicas(N(h=0.30), mom, "y", {1.0: 0.08}, par, None, (8.0, 10.0), 8.0)
    assert n.arranjo.n == 1
    assert nv.espacamento_na_faixa(0.325, 3, 8.0, 0.025) == pytest.approx(0.13)
