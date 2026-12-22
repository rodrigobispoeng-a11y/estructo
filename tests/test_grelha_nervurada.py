"""K.3d8b: grelha da laje nervurada pelas nervuras (D-99). Oráculos à mão.

Caso: laje nervurada de 2,60 × 1,95 m (eixos das vigas 20 × 50 em x = 0 e 2,6, y = 0 e 1,95; pilares 20 × 20 nos
cantos), fôrma bidirecional de 21 cm, intereixo 65 cm, vazio de 60 cm embaixo e 56 em cima (nervura de 5 e 9 cm),
capa 4 cm (espessura 25 cm), ângulo 0. Dois vazios inteiros, centros em (0,975; 0,975) e (1,625; 0,975). O resto é
maciço.

Linhas da malha nas nervuras, a meio intereixo dos centros dos vazios e a cada intereixo: x = 0,325 + k·0,65 dentro
da laje sem cair nas vigas: x = 0,65, 1,30, 1,95 (x = 0 e 2,6 estão nas vigas); y = 0,65, 1,30.

Seção T de uma nervura (Beer e Johnston, apêndice de momentos de inércia; fórmulas do trapézio em
`formas_nervura`): trapézio de bases 0,05 e 0,09 e altura 0,21: A = 0,0147, centroide a 0,21·(0,05 + 0,18)/(3·0,14) =
0,115 da base, I = 0,21³·(0,0025 + 0,018 + 0,0081)/(36·0,14) = 5,2553e-5; capa 0,65 × 0,04: A = 0,026, a 0,23, I =
3,4667e-6. A = 0,0407, zc = (0,0016905 + 0,00598)/0,0407 = 0,188464; I = 5,2553e-5 + 0,0147·0,073464² +
3,4667e-6 + 0,026·0,041536² = 1,80211e-4 m⁴ (a mesma da barra de nervura da grelha do TQS no Mod-Padrão).
- barra na linha x = 1,30 de y = 0,65 a 1,30: entre os dois vazios, nervura: T de largura 0,65 (largura tributária
  0,65, vizinhas a 0,65 dos dois lados), divisor de torção das nervuras 100 (critério, padrão observado no .GRE);
- barra na linha x = 1,30 de y = 1,30 até a face da viga: sem vazio ao lado, maciço: retângulo 0,65 × 0,25,
  I = 0,65·0,25³/12 = 8,46354e-4, divisor de torção das lajes 6 (G1).
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pilar, _pontos

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "padroes_antes_da_d2240", "nervurada_linhas_no_intereixo")      # D-1079: oráculos com linhas no intereixo

I_NERVURA = 1.80211e-4


def _caso(angulo=0.0, vazios=((0.975, 0.975), (1.625, 0.975))):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (2.6, 0.0), (2.6, 1.95), (0.0, 1.95)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (2.6, 0.0)]), ("V2", [(0.0, 1.95), (2.6, 1.95)]),
                      ("V3", [(0.0, 0.0), (0.0, 1.95)]), ("V4", [(2.6, 0.0), (2.6, 1.95)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (2.6, 0.0), (2.6, 1.95), (0.0, 1.95)],
                   espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, angulo, 0.0,
                                                          [el.VazioLaje(c) for c in vazios]))
    cob.lajes.append(laje)
    return proj, ed, cob, laje


def _barra(s, x, y0, y1):
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if _direcao(s, b) == "y" and abs(xa - x) < 1e-6 and {round(ya, 6), round(yb, 6)} == {y0, y1}:
            return b
    raise AssertionError(f"sem barra em x = {x} de {y0} a {y1}")


def test_linhas_nas_nervuras():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes = _de_tipo(s, "grelha_laje")
    assert sorted({round(_pontos(s, b)[0][0], 6) for b in lajes if _direcao(s, b) == "y"}) == [0.65, 1.3, 1.95]
    assert sorted({round(_pontos(s, b)[0][1], 6) for b in lajes if _direcao(s, b) == "x"}) == [0.65, 1.3]


def test_secao_da_nervura_e_do_macico():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    nervura = _barra(s, 1.3, 0.65, 1.3)
    sec = secoes[nervura.secao_id]
    assert sec.forma == "T_nervura" and sec.iy == pytest.approx(I_NERVURA, rel=1e-5)
    assert sec.area == pytest.approx(0.0407, rel=1e-9)
    assert dict(nervura.modificadores)["grelha"][3] == pytest.approx(1 / 100)
    assert nervura.largura_tributaria == pytest.approx(0.65)
    macico = _barra(s, 1.3, 1.3, 1.85)                 # até a face da viga V2 (y = 1,95 − 0,10)
    sec = secoes[macico.secao_id]
    assert sec.forma == "Retangular" and sec.iy == pytest.approx(0.65 * 0.25 ** 3 / 12, rel=1e-12)
    assert dict(macico.modificadores)["grelha"][3] == pytest.approx(1 / 6)


def test_divisor_de_torcao_das_nervuras_e_criterio():
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_divisor_torcao_nervuras", 10.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert dict(_barra(s, 1.3, 0.65, 1.3).modificadores)["grelha"][3] == pytest.approx(0.1)


def test_forma_girada_90_graus():
    """Fôrma girada 90°: com intereixos iguais nas duas direções, as mesmas linhas e a mesma seção."""
    proj, ed, cob, _laje = _caso(angulo=90.0)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert next(x for x in s.secoes if x.id == _barra(s, 1.3, 0.65, 1.3).secao_id).iy == pytest.approx(I_NERVURA,
                                                                                                         rel=1e-5)


def test_angulo_fora_dos_eixos_e_nervurada_sem_vazios_sao_erro():
    proj, ed, cob, _laje = _caso(angulo=30.0)
    assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}
    proj, ed, cob, _laje = _caso(vazios=())
    assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def _retangular(angulo):
    """Fôrma retangular: nervuras que correm em x da fôrma com intereixo 0,65 (vazio 0,60/0,56, medido em y da fôrma);
    nervuras que correm em y com intereixo 0,80 (vazio 0,75/0,71, medido em x). Vazio inteiro: 0,75 em x por 0,60 em
    y da fôrma (embaixo)."""
    proj, ed, cob, laje = _caso(angulo=angulo, vazios=())
    laje.nervura.forma = FormaNervura("R", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.80, 0.75, 0.71)
    return proj, ed, cob, laje


def test_forma_retangular_a_0_graus():
    """Vazio em (1,0; 0,975): base de 0,625 a 1,375 em x e de 0,675 a 1,275 em y. Linhas x = c (nervuras em y, intereixo
    0,80): 1,0 ± 0,40 + k·0,80 → 0,6, 1,4, 2,2; linhas y = c (intereixo 0,65): 0,65, 1,30. Barras em x = 0,6 e 1,4 de
    y = 0,65 a 1,30 encostam no vazio: nervura (T da nervura que corre em y, intereixo 0,80)."""
    proj, ed, cob, laje = _retangular(0.0)
    laje.nervura.vazios = [el.VazioLaje((1.0, 0.975))]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes = _de_tipo(s, "grelha_laje")
    assert sorted({round(_pontos(s, b)[0][0], 6) for b in lajes if _direcao(s, b) == "y"}) == [0.6, 1.4, 2.2]
    assert sorted({round(_pontos(s, b)[0][1], 6) for b in lajes if _direcao(s, b) == "x"}) == [0.65, 1.3]
    secoes = {x.id: x for x in s.secoes}
    for x in (0.6, 1.4):
        sec = secoes[_barra(s, x, 0.65, 1.3).secao_id]
        assert sec.forma == "T_nervura" and dict(sec.dimensoes)["intereixo"] == pytest.approx(0.80)


def test_forma_retangular_a_90_graus():
    """A 90°, x da fôrma é o y da planta: linhas x = c com o intereixo 0,65 (nervuras que correm em x da fôrma) e o
    vazio com 0,60 em x da planta e 0,75 em y. Vazio em (0,975; 0,975): base de 0,675 a 1,275 em x. Linhas x = c:
    0,975 ± 0,325 → 0,65, 1,30, 1,95; y = c (intereixo 0,80): 0,975 + 0,40 + k·0,80 → 0,575, 1,375. Barra em x = 1,30
    de y = 0,575 a 1,375: nervura, intereixo 0,65."""
    proj, ed, cob, laje = _retangular(90.0)
    laje.nervura.vazios = [el.VazioLaje((0.975, 0.975))]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes = _de_tipo(s, "grelha_laje")
    assert sorted({round(_pontos(s, b)[0][0], 6) for b in lajes if _direcao(s, b) == "y"}) == [0.65, 1.3, 1.95]
    assert sorted({round(_pontos(s, b)[0][1], 6) for b in lajes if _direcao(s, b) == "x"}) == [0.575, 1.375]
    sec = next(x for x in s.secoes if x.id == _barra(s, 1.3, 0.575, 1.375).secao_id)
    assert sec.forma == "T_nervura" and dict(sec.dimensoes)["intereixo"] == pytest.approx(0.65)


def test_so_vazios_cortados_e_erro():
    proj, ed, cob, laje = _caso(vazios=())
    laje.nervura.vazios = [el.VazioLaje((0.975, 0.975), 0.29, 0.0)]
    assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def test_capitel_divide_flexao_e_torcao():
    """K.3d8c: capitel (região maciça desenhada junto do pilar, o CAPITEL do LDF) de (0; 0) a (0,70; 0,70). A barra
    na linha x = 0,65 da face da V1 (y = 0,10) a y = 0,65 tem o meio (0,65; 0,375) dentro do capitel: retângulo com a
    flexão dividida por 1,6 e a torção por 6 (padrões do NERVURA.DAT). A de y = 0,65 a 1,30, fora dele, é nervura."""
    proj, ed, cob, laje = _caso()
    laje.nervura.capiteis = [[(0.0, 0.0), (0.7, 0.0), (0.7, 0.7), (0.0, 0.7)]]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    cap = _barra(s, 0.65, 0.1, 0.65)
    assert dict(cap.modificadores)["grelha"] == pytest.approx((1.0, 1 / 1.6, 1 / 1.6, 1 / 6))
    assert next(x for x in s.secoes if x.id == cap.secao_id).forma == "Retangular"
    fora = _barra(s, 0.65, 0.65, 1.3)
    assert next(x for x in s.secoes if x.id == fora.secao_id).forma == "T_nervura"
    proj.criterios += [Criterio("grelha_capitel_divisor_flexao", 2.0, "edifício", ed.id),
                       Criterio("grelha_capitel_divisor_torcao", 4.0, "edifício", ed.id)]
    s = _gerar(proj, ed, cob)
    assert dict(_barra(s, 0.65, 0.1, 0.65).modificadores)["grelha"] == pytest.approx((1.0, 0.5, 0.5, 0.25))


def test_forma_a_89_999_graus_conta_como_90_d1222():
    """D-1222 (hipótese): fôrma importada a 89,999° (ângulo arredondado na gravação) gera a mesma malha da de 90°;
    a 89,9° (fora da tolerância de 0,01°) continua erro."""
    proj, ed, cob, _laje = _caso(angulo=89.999)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert next(x for x in s.secoes if x.id == _barra(s, 1.3, 0.65, 1.3).secao_id).iy == pytest.approx(I_NERVURA,
                                                                                                         rel=1e-5)
    proj, ed, cob, _laje = _caso(angulo=89.9)
    assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def test_sem_vazio_inteiro_alinha_pelo_vazio_corrente_d1422():
    """D-1422 (hipótese; OBRA-7 L202/L801/L902, vazios do LDF de 47 × 47 na fôrma de 61): todos os vazios com as duas
    medidas, nenhum inteiro. O mais comum (dois de 0,55 × 0,55 nos centros do caso) alinha a malha; o cortado de
    0,30 × 0,55 fora da modulação, em (2,20; 0,975), não. Linhas a meio intereixo dos centros, como no caso com os
    vazios inteiros: x = 0,65, 1,30, 1,95 e y = 0,65, 1,30; aviso K3-NERVURA-ALINHAMENTO, sem erro."""
    proj, ed, cob, laje = _caso(vazios=())
    laje.nervura.vazios = [el.VazioLaje((2.20, 0.975), 0.30, 0.55), el.VazioLaje((0.975, 0.975), 0.55, 0.55),
                           el.VazioLaje((1.625, 0.975), 0.55, 0.55)]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert "K3-NERVURA-ALINHAMENTO" in {d.codigo for d in s.diagnosticos}
    lajes = _de_tipo(s, "grelha_laje")
    assert sorted({round(_pontos(s, b)[0][0], 6) for b in lajes if _direcao(s, b) == "y"}) == [0.65, 1.3, 1.95]
    assert sorted({round(_pontos(s, b)[0][1], 6) for b in lajes if _direcao(s, b) == "x"}) == [0.65, 1.3]


def test_lasca_de_laje_menor_que_1mm_nao_vira_trecho_bot2():
    """BOT.2 (OBRA-7 L303/L407): pilar importado a 0,16 mm do bordo da laje. Na reta x = 1 (ao longo de y), a laje
    vai de y = 0 a 3 e o pilar ocupa y de 0,00016 a 0,30: sobram a lasca (0; 0,00016), que sai por ter menos de 1 mm,
    e o trecho (0,30; 3,00)."""
    from estructo.analitico.grelha import _intervalos
    contorno = [(0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (0.0, 3.0)]
    pilar = [(0.9, 0.00016), (1.1, 0.00016), (1.1, 0.30), (0.9, 0.30)]
    trechos = _intervalos((1.0, 0.0), (0.0, 1.0), (contorno, [pilar]))
    assert trechos == [pytest.approx((0.30, 3.0))]
