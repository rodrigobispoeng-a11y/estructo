"""K.3d3b: leitura dos catálogos de lajes do TQS (FABNER.DAT, fôrmas de nervurada; ENCHTRE.DAT, enchimentos de
treliçada e mista), enviados pelo Eng. Rodrigo em 12/11/2026. Os arquivos do TQS não entram no repositório: o Estructo
lê os da instalação do usuário. Aqui, textos sintéticos no mesmo formato (D-96).

Colunas da FABNER (interpretadas com as telas "Nervurada T", "Treliçada" e "Mista" do TQS e conferidas pela inércia):
nome, capa (cm), altura da nervura (cm), peso do enchimento (tf/m³), e por direção (horizontal e vertical) o tamanho
médio do vazio TM, a largura da nervura embaixo EI e em cima ES (cm), depois inércias (cm⁴, horizontal e vertical) e
volume da fôrma (cm³). Intereixo = TM + (EI + ES)/2.
"""
import pytest

from estructo.tqs.catalogo_lajes import inercia_difere, ler_enchimentos, ler_formas

# fôrma do oráculo de tests/test_formas_nervura.py: intereixo 60, nervura 10 embaixo e 20 em cima, fôrma 20, capa 5:
# TM = 60 − 15 = 45; inércia à mão 2,97107e-4 m⁴ = 29 710,7 cm⁴
FABNER = (
    '[Fabricante A]\r\n'
    '"Forma 60 Capa 5 H 20",5.00,20.00,0.00,45.00,10.00,20.00,45.00,10.00,20.00,29711.00,29711.00,40500.00\r\n'
    '"Forma 60 errada",5.00,20.00,0.00,45.00,10.00,20.00,45.00,10.00,20.00,40000.00,40000.00,40500.00\r\n'
    '\r\n'
    '[Blocos B]\r\n'
    '"Bloco 38 Capa 4",4.00,15.00,1.25,38.00,7.00,0.00,38.00,7.00,0.00,0.00,0.00,0.00\r\n'
)

ENCHTRE = (
    '[EPS Unidirecional\x00\x00\x00]\r\n'
    '"H08/40/90         ",    8.00,   36.00,   40.00,   90.00,    1.50,   18.00\r\n'
    ' \r\n'
    '[Cerâmica\x00\x00]\r\n'
    '"Blo10/28/22         ",   10.00,   23.00,   28.00,   22.00,    0.00,  700.00\r\n'
).encode("latin-1")


def test_le_formas_por_fabricante_e_converte_para_metros():
    formas = ler_formas(FABNER)
    assert [(f.fabricante, f.forma.nome) for f in formas] == [
        ("Fabricante A", "Forma 60 Capa 5 H 20"), ("Fabricante A", "Forma 60 errada"), ("Blocos B", "Bloco 38 Capa 4")]
    f = formas[0]
    assert f.capa == pytest.approx(0.05) and f.forma.altura == pytest.approx(0.20)
    assert f.forma.intereixo_x == pytest.approx(0.60) and f.forma.intereixo_y == pytest.approx(0.60)
    assert f.forma.vazio_inferior_x == pytest.approx(0.50) and f.forma.vazio_superior_x == pytest.approx(0.40)
    assert f.forma.tipo == "bidirecional"
    assert f.inercia_catalogo == pytest.approx((2.9711e-4, 2.9711e-4))
    assert f.volume_forma == pytest.approx(0.0405)
    assert f.peso_enchimento == 0.0                    # cubeta plástica: vazio
    assert f.secao("x").inercia == pytest.approx(2.97107e-4, rel=1e-5)


def test_inercia_do_catalogo_conferida():
    """A seção calculada concorda com a coluna de inércia do TQS a 0,01 %; a linha com 40 000 cm⁴ difere 35 %."""
    boa, errada, _b = ler_formas(FABNER)
    assert inercia_difere(boa) is None
    dif = inercia_difere(errada)
    assert dif == pytest.approx((29710.7 - 40000) / 40000, rel=1e-4)


def test_nervura_retangular_quando_es_e_zero_e_peso_do_bloco():
    """Bloco de concreto: ES = 0 lido como nervura retangular (ES = EI, D-96); peso do enchimento 1,25 tf/m³ =
    1,25 × 9,80665 = 12,2583125 kN/m³ (fator explícito, D-17)."""
    *_r, b = ler_formas(FABNER)
    assert b.forma.vazio_inferior_x == pytest.approx(b.forma.vazio_superior_x)
    assert b.forma.intereixo_x == pytest.approx(0.45)                 # 38 + 7
    assert b.peso_enchimento == pytest.approx(12.2583125)
    assert inercia_difere(b) is None                                  # catálogo sem inércia: nada a conferir
    assert b.avisos and "retangular" in b.avisos[0]


def test_enchimentos_e_largura_da_nervura_com_a_vigota():
    """Oráculo das telas do TQS (Treliçada e Mista, 12/11/2026): bloco de altura 8 e tamanho tl = 40 com vigota de
    base 13 → largura bl = 9; com perfil de base 14 → bl = 10; daí a largura inferior 36 (13 − 9 = 40 − 36). Comprimento
    e coluna 5 inventados. Intereixo = 36 + 13 = 49. Peso 18 kgf/m³ (a tela mostra 0,018 tf/m³) = 0,018 × 9,80665
    kN/m³. Cerâmica inventada: 700 kgf/m³."""
    e, c = ler_enchimentos(ENCHTRE)
    assert (e.fabricante, e.nome, c.fabricante) == ("EPS Unidirecional", "H08/40/90", "Cerâmica")
    assert (e.altura, e.largura_inferior, e.largura_superior, e.comprimento) == pytest.approx((0.08, 0.36, 0.40, 0.9))
    assert e.calha == pytest.approx(0.015)
    assert e.largura_nervura(0.13) == pytest.approx(0.09) and e.largura_nervura(0.14) == pytest.approx(0.10)
    assert e.intereixo(0.13) == pytest.approx(0.49)
    assert e.peso_especifico == pytest.approx(0.018 * 9.80665)
    assert c.peso_especifico == pytest.approx(0.700 * 9.80665)


def test_linha_mal_formada_e_erro_com_numero_da_linha():
    with pytest.raises(ValueError, match="linha 2"):
        ler_formas('[A]\n"X",5.00,abc\n')
