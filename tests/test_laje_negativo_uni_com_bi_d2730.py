"""D-2730 (VI.11e3r1): negativo no apoio de nervurada unidirecional com bidirecional de mesma altura × FAN do TQS V26.8
(modelo-padrão `python -m tools.obra_padrao_lajes_tqs --uni-bi`, Piso 2, 1,00 tf/m² de uso).

Oráculo, FOR0004.FAN: cada laje tem as faixas dela no apoio. Unidirecional: retângulo 12 × 30, d de 27,1 a 27,18 cm nas duas
direções. Bidirecional: 1,4763 cm² por nervura em x e 1,5400 em y, a cada 60,95 cm. Mk em tf·m por metro da largura b da seção;
Md = 1,4·Mk·b·9,80665. A barra cruza a viga, então o apoio pede o maior dos dois por metro.
"""
import dataclasses

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
# (laje, lado): (b da seção em m, {coordenada: Mk}) do FAN
MOMENTOS = {
    ("L1", "x1"): (0.12, {0.665: 2.0800, 1.265: 1.0330, 1.865: 1.1687, 2.465: 1.2518, 3.065: 1.3416, 3.665: 1.4174, 4.265: 1.1351,
                          4.865: 6.6595}),
    ("L2", "x0"): (0.1605, {0.976: 0.6913, 1.586: 0.8381, 2.195: 0.9197, 2.805: 0.9871, 3.414: 1.0521, 4.024: 1.0344}),
    ("L3", "y1"): (0.12, {14.335: 2.0858, 13.735: 1.0601, 13.135: 1.1756, 12.535: 1.2591, 11.935: 1.3673, 11.335: 1.4693,
                          10.735: 1.2071, 10.135: 6.4006}),
    ("L6", "y0"): (0.1605, {14.024: 0.7256, 13.414: 0.8472, 12.805: 0.9199, 12.195: 0.9943, 11.586: 1.0776, 10.976: 1.0793}),
    ("L5", "x0"): (0.12, {5.665: 1.0257, 6.265: 1.4421, 6.865: 1.3922, 7.465: 1.3082, 8.065: 1.2312, 8.665: 1.1190, 9.265: 1.8441,
                          9.865: 4.5806}),
    ("L4", "x1"): (0.1605, {5.976: 1.0364, 6.586: 1.0725, 7.195: 1.0173, 7.805: 0.9552, 8.414: 0.8820, 9.024: 0.7544}),
}
# apoio: As (cm²/m) do FAN; a nervura da ponta da unidirecional tem 0,36 m de laje (meio intereixo + 6 cm até a face da viga)
BI_X, BI_Y = 1.4763 / 0.6095, 1.5400 / 0.6095
APOIOS = {("L1", "x1"): max(0.9852 / 0.36, BI_X), ("L3", "y1"): max(0.9454 / 0.36, BI_Y), ("L4", "x1"): max(0.6722 / 0.36, BI_X),
          ("L5", "x1"): max(0.6534 / 0.36, BI_X)}


@pytest.fixture(scope="module")
def piso():
    proj = projeto_lajes(uni_bi=True)
    ed = proj.edificios[0]
    proc = pl.processar_pavimento(proj, ed, ed.pavimentos[2].id)
    lajes = {lp.nome: lp for lp in proc.lajes.values()}
    assert not any(lp.erro for lp in lajes.values())
    lajes["par"] = pl.parametros(proj, ed, ed.pavimentos[2])
    return lajes


def _continuidade(lp, lado):
    """(camada que cruza o apoio inteiro, camadas só nas faixas junto das vigas)."""
    cams = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_CONTINUIDADE and c.lado == lado]
    corrida, = [c for c in cams if not c.regioes]
    return corrida, [c for c in cams if c is not corrida]


@pytest.mark.parametrize("apoio", sorted(MOMENTOS))
def test_momento_de_cada_nervura_como_o_fan(piso, apoio):
    b, linhas = MOMENTOS[apoio]
    feitas = piso[apoio[0]].momentos.faixas[apoio[1]]
    for coord, mk in linhas.items():
        f = min(feitas, key=lambda q: abs(q.coord - coord))
        assert abs(f.coord - coord) < 0.002
        assert f.m * f.largura == pytest.approx(1.4 * mk * b * TF, rel=0.02)


@pytest.mark.parametrize("apoio", sorted(APOIOS))
def test_aco_do_apoio_como_o_fan(piso, apoio):
    cam, _junto = _continuidade(piso[apoio[0]], apoio[1])
    assert cam.as_necessaria == pytest.approx(APOIOS[apoio], rel=0.02)
    assert cam.as_efetiva >= APOIOS[apoio]


def test_a_ordem_dos_nomes_nao_muda_o_aco(piso):
    """Antes valia a seção da primeira laje pelo nome."""
    par = piso["par"]
    for (a, la), (b, lb), d in ((("L1", "x1"), ("L2", "x0"), "x"), (("L3", "y1"), ("L6", "y0"), "y"), (("L4", "x1"), ("L5", "x0"), "x")):
        ida = pl._negativo_uni_com_bi(piso[a], la, piso[b], lb, d, par)
        volta = pl._negativo_uni_com_bi(piso[b], lb, piso[a], la, d, par)
        assert dataclasses.replace(ida, lado="") == dataclasses.replace(volta, lado="")


@pytest.mark.parametrize("nome, lado", [("L1", "y1"), ("L2", "x1"), ("L2", "y1")])
def test_faixas_das_duas_lajes_no_mesmo_lugar_nao_se_somam(piso, nome, lado):
    """FAN, lado paralelo às nervuras da unidirecional: 1,4625 cm² em 32,5 cm de um lado do apoio e 1,674 em 37,2 do outro, no mesmo lugar.
    A barra cruza a viga: valem 1,674 cm² por ponta, e não a soma."""
    corrida, junto = _continuidade(piso[nome], lado)
    regioes = sorted(r for c in junto for r in c.regioes)
    assert len(regioes) == 2 and all(c.regioes for c in junto)
    for c in junto:
        for t0, t1, _n in c.regioes:
            assert t1 - t0 == pytest.approx(0.372, abs=0.001)
            assert (corrida.as_efetiva + c.as_necessaria) * (t1 - t0) == pytest.approx(1.674, rel=0.01)
