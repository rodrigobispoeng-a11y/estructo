"""I.2 (capturas visuais, pedido de 09/11/2026): cena comum aos dois candidatos (sem GPU).

Oráculos por contagem manual:
- 5 × 3 = 15 pilares, nascem no pavimento 0 e morrem no 5: 6 lances cada = 90 prismas.
- 6 pisos (pavimentos 1 a 6) × (3 vigas em x + 5 em y) = 48 vigas, um trecho cada.
- 6 pisos × (4 × 2 vãos − 1 escada) = 42 lajes.
- Caixa = 8 vértices e 12 triângulos.
- Seleção: pilar 25 × 50 de 6 a 9 m, com folga de 3 mm em cada face: 0,256 × 0,506 × 3,006 m.
- float32 perto de 7 400 000: 2²² ≤ 7,4·10⁶ < 2²³, passo = 2^(22 − 23) = 0,5 m.
"""
import pytest

np = pytest.importorskip("numpy", reason="numpy só entra com requirements-ensaio.txt (I.2)")
from tools.ensaio_renderer import capturas_cena as cc  # noqa: E402


def test_grupos_tem_as_pecas_contadas_a_mao():
    g = cc.grupos()
    assert len(g["estrutura"].posicoes) == 8 * (90 + 48)
    assert len(g["estrutura"].triangulos) == 12 * (90 + 48)
    assert len(g["lajes"].posicoes) == 8 * 42
    assert len(g["selecao"].posicoes) == 8
    for grupo in g.values():
        assert grupo.triangulos.max() < len(grupo.posicoes)


def test_selecao_cobre_o_pilar_com_folga():
    v = cc.grupos()["selecao"].posicoes
    lado = v.max(axis=0) - v.min(axis=0)
    assert lado == pytest.approx([0.256, 0.506, 3.006], abs=1e-9)
    assert v.min(axis=0)[2] == pytest.approx(6.0 - 0.003)


def test_utm_desloca_em_precisao_dupla_e_float32_perde_meio_metro():
    local, utm = cc.grupos(), cc.grupos(utm=True)
    d = utm["estrutura"].posicoes - local["estrutura"].posicoes
    assert np.allclose(d, cc.DESLOCAMENTO_UTM, atol=1e-6)
    y = np.float64(7_400_000.0)
    assert np.spacing(np.float32(y)) == 0.5
    erro = np.abs(utm["estrutura"].posicoes.astype(np.float32).astype(np.float64) - utm["estrutura"].posicoes)
    assert erro.max() > 0.1          # o caminho padrão do three.js (Float32Array) entorta o modelo


def test_vistas_tem_nomes_unicos_e_uma_de_cada_recurso():
    nomes = [v.nome for v in cc.VISTAS]
    assert len(set(nomes)) == len(nomes) == 6
    assert sum(v.corte is not None for v in cc.VISTAS) == 1
    assert sum(v.lajes_transparentes for v in cc.VISTAS) == 1
    assert sum(v.selecao for v in cc.VISTAS) == 1
    assert sum(v.utm for v in cc.VISTAS) == 1
