"""S.5c: laje PavPlus (lisa nervurada da Impacto) na grelha, pela regra da nervurada (K.3d8b, D-99).

O TQS lança a PavPlus como laje nervurada T com as fôrmas do fabricante Impacto (manual do sistema PavPlus da Impacto
Protensão, 15/06/2021, item 4.4, na pasta privada REF-LAJES). Aqui a laje é uma nervurada comum com a fôrma Impacto
10+10. Os números de conferência são do fabricante (mesmo manual, tabela 2 das fôrmas, molde de 10 cm com lâmina de
10 cm), independentes do código:
- cubeta de 61 × 61 cm (sistema modular de 61 cm): intereixo 0,61 m nas duas direções;
- nervura de 12,5 cm embaixo e 15,5 em cima (média 14): vazio de 0,61 − 0,125 = 0,485 embaixo e 0,61 − 0,155 = 0,455
  em cima;
- altura total 20 cm, área da seção de uma nervura 750 cm², centro de gravidade a 13,2 cm da face inferior;
- inércia equivalente à de uma laje maciça de 15,0 cm: 0,61 · 0,15³ / 12 = 1,7156e-4 m⁴ por nervura;
- consumo equivalente ao de uma maciça de 14,1 cm (352 kg/m² com 2500 kg/m³).

Cálculo à mão da seção T (Beer e Johnston, apêndice de momentos de inércia; trapézio de bases b1 e b2 e altura h:
centroide h(b1 + 2b2)/(3(b1 + b2)), inércia própria h³(b1² + 4b1b2 + b2²)/(36(b1 + b2))):
- trapézio 0,125/0,155 × 0,10: A = 0,014; z = 0,1 · 0,435 / 0,84 = 0,0517857; I = 0,001 · 0,11715 / 10,08 =
  1,16220e-5;
- capa 0,61 × 0,10: A = 0,061; z = 0,15; I = 0,61 · 0,001 / 12 = 5,08333e-5;
- A = 0,075 m² (= 750 cm²); zc = (0,000725 + 0,00915) / 0,075 = 0,131667 (13,2 cm);
- I = 1,16220e-5 + 0,014 · 0,0798810² + 5,08333e-5 + 0,061 · 0,0183333² = 1,722917e-4 m⁴; maciça equivalente
  (12 I / 0,61)^(1/3) = 0,15021 m (15,0 cm).
Vazio (prismatoide, V = h/6 · (A_inf + 4 A_meio + A_sup)): 0,1/6 · (0,485² + 4 · 0,47² + 0,455²) = 0,0220975 m³;
consumo na região nervurada: (0,61² · 0,20 − 0,0220975) / 0,61² = 0,140614 m (14,1 cm).

Caso: laje lisa de 3,66 × 3,66 m (6 módulos de 0,61), sem vigas, pilares 20 × 20 nos cantos, espessura 0,20.
Cubetas só nos 4 × 4 módulos do meio; a faixa de um módulo na borda e em volta dos pilares é maciça (Plasterit).
Linhas da malha a meio intereixo dos centros das cubetas: 0, 0,61, ..., 3,66. Na linha x = 1,83: de y = 0,61 a 3,05
as barras têm cubeta dos dois lados (nervura, T); de 0 a 0,61 e de 3,05 a 3,66, faixa maciça (retângulo 0,61 × 0,20,
I = 0,61 · 0,2³ / 12 = 4,06667e-4).
Peso próprio no somatório: volume 3,66² · 0,20 − 4 · (0,10 · 0,10 · 0,20) (quarto de pilar em cada canto) − 16 ·
0,0220975 = 2,67912 − 0,008 − 0,35356 = 2,31756 m³; com γ = 25 kN/m³, 57,939 kN.
"""
import pytest

from estructo.cargas import somatorios as som
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura, secao_da_nervura, volume_do_vazio
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pilar, _pontos

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "nervurada_linhas_no_intereixo")      # D-1079: oráculos com linhas no intereixo

L = 3.66
I_PAVPLUS = 1.722917e-4
IMPACTO_10_10 = FormaNervura("Impacto 10", "Impacto", "bidirecional", 0.10, 0.61, 0.485, 0.455, 0.61, 0.485, 0.455)


def _caso():
    ed = Edificio("PavPlus", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (L, 0.0), (L, L), (0.0, L)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    vazios = [el.VazioLaje((0.305 + 0.61 * i, 0.305 + 0.61 * j)) for i in range(1, 5) for j in range(1, 5)]
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (L, 0.0), (L, L), (0.0, L)], espessura=0.20,
                   nervura=el.NervuraLaje(IMPACTO_10_10, 0.10, 0.0, 0.0, vazios))
    cob.lajes.append(laje)
    return proj, ed, cob


def test_secao_da_nervura_confere_com_o_fabricante():
    s = secao_da_nervura(IMPACTO_10_10, "x", 0.10)
    assert s.altura_total == pytest.approx(0.20)
    assert s.bw_medio == pytest.approx(0.14)
    assert s.area == pytest.approx(0.0750, rel=1e-9)                     # 750 cm² do fabricante
    assert s.centroide == pytest.approx(0.132, abs=0.0005)               # 13,2 cm do fabricante
    assert s.inercia == pytest.approx(I_PAVPLUS, rel=1e-5)               # à mão
    h_eq = (12 * s.inercia / 0.61) ** (1 / 3)
    assert h_eq == pytest.approx(0.150, abs=0.0005)                      # maciça de 15,0 cm do fabricante


def test_consumo_de_concreto_confere_com_o_fabricante():
    v = volume_do_vazio(IMPACTO_10_10)
    assert v == pytest.approx(0.0220975, rel=1e-6)
    consumo = (0.61 ** 2 * 0.20 - v) / 0.61 ** 2
    assert consumo == pytest.approx(0.141, abs=0.0005)                   # maciça de 14,1 cm do fabricante
    assert consumo * 2500 == pytest.approx(352, abs=0.5)                 # 352 kg/m² do fabricante


def test_malha_nervura_e_faixa_macica():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes = _de_tipo(s, "grelha_laje")
    assert sorted({round(_pontos(s, b)[0][0], 6) for b in lajes if _direcao(s, b) == "y"}) == [
        0.0, 0.61, 1.22, 1.83, 2.44, 3.05, 3.66]
    secoes = {x.id: x for x in s.secoes}
    linha = {}
    for b in lajes:
        (xa, ya), (xb, yb) = _pontos(s, b)
        if _direcao(s, b) == "y" and abs(xa - 1.83) < 1e-6:
            linha[(round(min(ya, yb), 6), round(max(ya, yb), 6))] = b
    assert set(linha) == {(0.0, 0.61), (0.61, 1.22), (1.22, 1.83), (1.83, 2.44), (2.44, 3.05), (3.05, 3.66)}
    for trecho in ((0.61, 1.22), (1.22, 1.83), (1.83, 2.44), (2.44, 3.05)):
        b = linha[trecho]
        sec = secoes[b.secao_id]
        assert sec.forma == "T_nervura"
        assert sec.area == pytest.approx(0.075, rel=1e-9) and sec.iy == pytest.approx(I_PAVPLUS, rel=1e-5)
        assert b.largura_tributaria == pytest.approx(0.61)
        assert dict(b.modificadores)["grelha"][3] == pytest.approx(1 / 100)      # divisor de torção das nervuras
    for trecho in ((0.0, 0.61), (3.05, 3.66)):
        sec = secoes[linha[trecho].secao_id]
        assert sec.forma == "Retangular" and sec.iy == pytest.approx(0.61 * 0.2 ** 3 / 12, rel=1e-12)


def test_peso_proprio_desconta_as_cubetas():
    proj, ed, cob = _caso()
    s = som.somar(proj, ed, cob.id)
    pp = next(p for p in s.parcelas if p.caso == "PP" and p.nome == "L1")
    assert "16 vazios" in pp.descricao
    assert pp.medida == pytest.approx(2.31756, rel=1e-6)
    assert pp.total == pytest.approx(57.939, rel=1e-6)
