"""VI.10d6: fôrma PavPlus × tabela do fabricante (OBRA-4, laje nervurada protendida com cubetas de 61 cm).

Oráculo independente: tabela de especificações das fôrmas PavPlus do Manual de Boas Práticas do Sistema PavPlus
(Impacto Protensão, 15/06/2021, Tabela 2; pasta privada REF-LAJES, fora do repositório). Valores numéricos do
fabricante: altura da fôrma h, capa hm, área da seção de UMA nervura com a mesa do intereixo (Ac), altura do CG até a
face de baixo (Ycg), larguras da nervura embaixo (bi) e em cima (bs), espessura de maciça de mesma inércia e de mesmo
consumo de concreto, e peso próprio (2500 kg/m³). Arredondamento da tabela: 1 casa nos centímetros, inteiro no
peso.

Conta à mão da 1ª linha (h = 10 cm, hm = 10 cm, intereixo 61 cm, bi 12,5 cm, bs 15,5 cm):
- nervura: trapézio (12,5 + 15,5)/2 × 10 = 140 cm², CG a 10·(12,5 + 2·15,5)/(3·28,0) = 5,179 cm do fundo;
- capa: 61 × 10 = 610 cm², CG a 15 cm. Ac = 750 cm²; Ycg = (140·5,179 + 610·15)/750 = 13,17 cm (tabela 13,2);
- consumo: vazio de 48,5 cm embaixo e 45,5 cm em cima, prismatoide V = 10/6·(48,5² + 4·47² + 45,5²) =
  22 131 cm³; (20·61² − 22 131)/61² = 14,05 cm (tabela 14,1) e 0,1405 × 2500 = 351 kg/m² (tabela 352).
A OBRA-4 importa do TQS exatamente esta fôrma (h 10, capa 10, intereixo 61, vazio 48,5/45,5) em todos os pavimentos
protendidos (relatório privado da OBRA-4, seção 4.5).
"""
import pytest

from estructo.modelo.formas_nervura import FormaNervura, secao_da_nervura, volume_do_vazio

INTEREIXO = 0.61          # m, cubeta PavPlus (Manual, Tabela 2: Ac/(h·b) fecha com mesa de 61 cm)

# h, hm, Ac (cm²), Ycg (cm), bi, bs (cm), maciça de mesma inércia (cm), de mesmo consumo (cm), PP (kg/m²)
TABELA_2 = [
    (10, 10, 750, 13.2, 12.5, 15.5, 15.0, 14.1, 352),
    (10, 12, 872, 14.3, 12.5, 15.5, 16.7, 16.1, 402),
    (15, 10, 835, 16.7, 12.5, 17.5, 18.7, 16.5, 412),
    (15, 12, 957, 17.9, 12.5, 17.5, 20.3, 18.5, 462),
    (20, 10, 930, 20.1, 12.5, 19.5, 22.6, 19.1, 477),
    (20, 12, 1052, 21.4, 12.5, 19.5, 24.1, 21.1, 527),
]


def _forma(h, bi, bs):
    vi, vs = INTEREIXO - bi / 100, INTEREIXO - bs / 100
    return FormaNervura(f"PavPlus h{h}", "Impacto", "bidirecional", h / 100, INTEREIXO, vi, vs, INTEREIXO, vi, vs)


@pytest.mark.parametrize("h, hm, ac, ycg, bi, bs, h_inercia, h_consumo, pp", TABELA_2)
def test_secao_da_nervura_igual_a_tabela_do_fabricante(h, hm, ac, ycg, bi, bs, h_inercia, h_consumo, pp):
    s = secao_da_nervura(_forma(h, bi, bs), "x", hm / 100)
    assert s.area * 1e4 == pytest.approx(ac, abs=0.5)                       # cm², tabela inteira
    assert s.centroide * 100 == pytest.approx(ycg, abs=0.06)               # cm, 1 casa
    h_eq = (12 * s.inercia_por_metro) ** (1 / 3) * 100                     # maciça de mesma inércia por metro
    assert h_eq == pytest.approx(h_inercia, abs=0.06)
    sy = secao_da_nervura(_forma(h, bi, bs), "y", hm / 100)                # bidirecional simétrica
    assert (sy.area, sy.centroide, sy.inercia) == pytest.approx((s.area, s.centroide, s.inercia), rel=1e-12)


@pytest.mark.parametrize("h, hm, ac, ycg, bi, bs, h_inercia, h_consumo, pp", TABELA_2)
def test_consumo_e_peso_proprio_iguais_a_tabela(h, hm, ac, ycg, bi, bs, h_inercia, h_consumo, pp):
    v = volume_do_vazio(_forma(h, bi, bs))                                  # m³ por cubeta
    consumo = (h + hm) / 100 - v / INTEREIXO ** 2                            # m de concreto por m²
    assert consumo * 100 == pytest.approx(h_consumo, abs=0.06)
    assert consumo * 2500 == pytest.approx(pp, abs=1.0)                     # kg/m², a 2500 kg/m³ do fabricante
