"""MET.29l: o tubo do nó de treliça na lista de ligações, no 3D, no detalhe em DXF, no ajuste e na calculadora (D-3520). O 3D se confere contra a geometria da
análise, que é outro código (`conferir_no_3d`)."""
from __future__ import annotations

import math

import pytest
from test_ligacoes_do_projeto_met29 import importar, leitura, macro
from test_no_de_trelica_no_3d_met29h import L2, NO_PLANO, PERPENDICULAR, aprovada, com_pilar, conferir_no_3d, contraventado, no_da_altura, nos, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_modelo as lgm

TC, TQ, TR = "TC 48,30 × 3,00", "TQ 50 × 2,00", "TR 60 × 40 × 2,00"
A36 = "ASTM A36"


def _no(perfil: str = "TC 73,00 × 3,75", forcas=(60.0, -60.0), vira: bool = False, **campos) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", "W 200 × 46,1", "ASTM A572 Gr. 50"),
                   diagonais=[lt.Diagonal(gd.barra(f"D{k + 1}", perfil, A36), a, pecas=1, vira=vira) for k, a in enumerate((45.0, -45.0))])
    p.casos = {"ELU 1": tuple(forcas)}
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


# --- a lista e o 3D -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil, alma", ((TC, PERPENDICULAR), (TQ, NO_PLANO), (TR, PERPENDICULAR)))
def test_o_detalhe_calculado_e_o_do_3d(perfil, alma):
    g = com_pilar(alma, diagonal=perfil)
    meio = [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]
    assert len(meio) == 9
    x = aprovada(g, lj.nova(leitura(g), meio))
    r = importar(g)
    assert not r.fora and r.lugares == 9
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    for k in (0, 4, 8):
        m = conferir_no_3d(g, x, k)
    p = gd.ler(x.entrada)
    assert m.parametros["prender"] == lgm.SOLDADA and m.parametros["cobre"] == p.cobre and not g.e.parafusos_metalicos
    solda = next(s for s in g.e.soldas_metalicas if s.id == m.criadas["SB"])
    assert solda.perna == pytest.approx(6.0) and set(solda.secundarias) == set(x.lugares[8].pecas[1:])
    assert il.situacao(g.e, x).nome == il.NO_3D


def test_detalhe_mudado_na_calculadora():
    g = com_pilar(NO_PLANO, diagonal=TC)
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    assert importar(g).lugares == 1
    antes = macro(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).id
    x = aprovada(g, trocar(x, t_chapa=12.5, cobre=120.0, solda_alma=12.0 / math.sqrt(2), altura_chapa=260.0, folga=20.0))
    assert not importar(g).fora
    assert conferir_no_3d(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).id == antes


@pytest.mark.parametrize("perfil, angulo, vira, motivo", ((TR, 0.0, False, ""), (TR, math.pi / 2, True, ""), (TR, math.pi / 6, False, "gire o perfil para duas faces"),
                                                         (TC, math.pi / 6, False, "")))
def test_posicao_do_tubo_no_no(perfil, angulo, vira, motivo):
    """Em pé, a altura do tubo retangular fica no plano da chapa; girado de 90°, para fora dele. O redondo serve em qualquer giro."""
    g = contraventado(perfil, angulo=angulo)
    achados = nos(g, not motivo)
    assert len(achados) == 2 and all(motivo in x.motivo for x in achados)
    if not motivo:
        assert all(x.barras[0].vira is vira and not x.barras[0].atras for x in achados) and achados[0].iguais[:3] == achados[1].iguais[:3]
        x = aprovada(g, lj.nova(leitura(g), achados[:1]))
        assert not importar(g).fora
        conferir_no_3d(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))


def test_tubo_que_troca_por_outro_ou_gira_desatualiza():
    g = contraventado(TR)
    x = aprovada(g, lj.nova(leitura(g), nos(g)[:1]))
    importar(g)
    b = next(b for b in g.e.barras_metalicas if b.nome == "CV1")
    for mudar, motivo in (({"perfil": TQ}, "o perfil no nó é"), ({"angulo": math.pi / 2}, "girada")):
        velho = {k: getattr(b, k) for k in mudar}
        for k, v in mudar.items():
            setattr(b, k, v)
        assert motivo in il.situacao(g.e, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).motivo
        for k, v in velho.items():
            setattr(b, k, v)


def test_no_que_mistura_tubo_e_cantoneira_diz_o_motivo():
    fora = nos(com_pilar(diagonal=TC, montante=L2), False)
    assert any("mistura tubos" in x.motivo for x in fora)


# --- guardar, desenhar e ajustar ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil, vira", (("TC 73,00 × 3,75", False), ("TR 120 × 60 × 3,00", True)))
def test_guardar_e_desenhar(perfil, vira):
    p = _no(perfil, vira=vira, passo_chapa=0.0)
    assert gd.guardar(gd.ler(gd.guardar(p))) == gd.guardar(p) and gd.ler(gd.guardar(p)).cobre == p.cobre
    g = lt.montar(p)
    dos_tubos = [c for c in de.cordoes(g) if c.de in ("D1", "D2")]
    assert [(c.perna, c.dois_lados, c.bordas, c.comprimento) for c in dos_tubos] == [(6.0, True, 2, p.cobre)] * 2 and len(de.cordoes(g)) == 3
    r = lm.calcular(g, rigidez=False)
    textos = " ".join(o.anotacao.texto for o in de.documento(r, "LG1", de.perfis_dos(p)).objetos if o.anotacao is not None)
    assert textos.split().count(f"{p.cobre:.0f}") == 6                         # nos dois lados de cada símbolo de solda e a cota de cada tubo na chapa solta
    assert "PONTA: D1 e D2" in textos and f"rasgo de 11 x {p.cobre + 10:.0f} mm" in textos and "Parafuso" not in textos and perfil.split(" ×")[0] in textos


def test_ajuste_aumenta_o_comprimento_soldado():
    """TC 73,0 × 3,75 com 30 mm soldados: a parede resiste 4·30·3,75·0,6·250/1,1 = 61,4 kN. Para 100 kN pede 48,9 mm, e a seção rasgada, com o Ct da
    norma, ainda mais: o tubo entra mais na chapa e o perfil não muda."""
    r = aj.ajustar(_no(forcas=(100.0, -20.0), cobre=40.0), 5.0, 5.0)
    assert r.ok, r.motivo
    assert r.parametros.cobre >= 50 and "Comprimento soldado dos tubos" in [m.o_que for m in r.mudancas]
    ec, l = 73.0 / math.pi, r.parametros.cobre
    an = math.pi * (73.0 - 3.75) * 3.75 - 2 * 3.75 * (r.parametros.t_chapa + 3)
    assert (1 + (ec / l) ** 3.2) ** -10 * an * 400 / 1.35 / 1000 >= 100.0


def test_ajuste_diz_quando_o_tubo_nao_resiste():
    r = aj.ajustar(_no(forcas=(230.0, -20.0)), 5.0, 5.0)
    assert not r.ok and "troque" in r.motivo


# --- a calculadora ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
    return c


def test_trocar_para_tubo_troca_todas_as_barras(calc):
    calc.barras.cellWidget(0, 4).setCurrentText("1 TC")
    p = calc.dados()
    assert [(d.barra.secao.forma, d.pecas, d.vira) for d in p.diagonais] == [("TC", 1, False)] * 2 and lt.montar(p).tubos
    assert calc.barras.item(1, 3).text() == "—" and p.cobre == 110.0 and not calc.cobre.isHidden() and "parafusos" not in calc._itens  # noqa: SLF001
    calc.barras.cellWidget(1, 4).setCurrentText("1 TR deitado")
    assert [(d.barra.secao.forma, d.vira) for d in calc.dados().diagonais] == [("TC", False), ("TR", True)]
    calc.barras.cellWidget(0, 4).setCurrentText("2 L")
    p = calc.dados()
    assert [(d.barra.secao.forma, d.pecas, d.n) for d in p.diagonais] == [("L", 2, 2)] * 2 and lt.montar(p).parafusos and "parafusos" in calc._itens  # noqa: SLF001


def test_abrir_e_calcular_com_tubos(calc):
    p = _no("TR 120 × 60 × 3,00", vira=True, cobre=150.0)
    p.solda_mesa = p.solda_alma                               # o nó só tem uma perna
    calc.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(calc.dados()) == gd.guardar(p)
    calc.calcular()
    titulos = {v.conferencia.titulo for v in calc.resultado.verificacoes}
    assert {lm.PAREDE_DO_TUBO, lm.SECAO_RASGADA, lm.RASGAMENTO} <= titulos
