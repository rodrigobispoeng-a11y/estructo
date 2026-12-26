"""G.10b1: chamadas automáticas das perspectivas da estrutura (pedido do Eng. Rodrigo de 26/11/2026 23h20 Cuiabá,
prancha 001 do escritório: «FACHADA FRONTAL (RUA ...)», «RESERVATÓRIO SUPERIOR», «PAREDE DE CONTENÇÃO (VER
DETALHAMENTO EM PRANCHA ESPECÍFICA)»).

Oráculos por cálculo manual (geometria analítica):
- Vista «Frontal esquerda»: azimute 225°, elevação e = atan(1/√2) = 35,264°; direção do alvo para a câmera
  d = (cos e·cos 225°, cos e·sin 225°, sin e) = (−0,57735, −0,57735, 0,57735) (os três iguais em módulo, a
  isométrica verdadeira). Direita do papel = (−d_y, d_x, 0)/|·| = (0,70711, −0,70711, 0).
- Um cubo A de 1 m (0..1 em x, y, z) e um ponto P = (2, 2, 0,5) atrás dele: o raio P + t·d passa por
  (1, 1, 1,5) em t = 1,732 (acima do cubo, z > 1) e entra na faixa 0 < z < 1 só para t < 0,866, quando
  x = y = 2 − 0,5 = 1,5 > 1, fora do cubo: o cubo NÃO esconde P. Já Q = (1,5; 1,5; 0,2): para z entre 0,2 e 1,
  t vai de 0 a 1,386; em t = 1,0 o raio está em (0,923; 0,923; 0,777), dentro do cubo: esconde.
- O lado frontal (normal −y) aparece à direita na «Frontal esquerda» (normal·direita = +0,707) e a lateral
  esquerda (normal −x), à esquerda (−0,707); na «Posterior direita» (azimute 45°) as duas ficam de costas
  (normal·d < 0).
"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo import perspectiva as pv
from estructo.desenho import documento as dd
from estructo.desenho import perspectivas_chamadas as pc
from estructo.desenho import perspectivas_folha as pf
from estructo.geometria.solidos import Prisma
from tests.test_cena3d import _edificio

# o padrão (folha 001 do escritório) vem sem chamadas nem pavimento isolado: estes testes partem da referência G.10
REF = pv.estilo_pre_definido(pv.REFERENCIA_G10)


def _caixa(ident, x0, y0, x1, y1, z0, z1, tipo="Pilar", pav="P"):
    return Prisma(ident, ident, tipo, pav, 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0=z0, z1=z1)


def test_direcao_e_direita_da_isometrica():
    d = pv.direcao_da_vista("Frontal esquerda")
    assert d == pytest.approx((-0.57735, -0.57735, 0.57735), abs=1e-5)
    direita, _cima = pv.base_da_vista(d)
    assert direita == pytest.approx((0.70711, -0.70711, 0.0), abs=1e-5)


def test_raio_ate_a_camera_contra_o_prisma():
    cubo = _caixa("A", 0, 0, 1, 1, 0, 1)
    d = pv.direcao_da_vista("Frontal esquerda")
    assert not pc.esconde(cubo, (2.0, 2.0, 0.5), d)          # passa por cima do cubo
    assert pc.esconde(cubo, (1.5, 1.5, 0.2), d)              # entra no cubo em t ≈ 1,0
    assert pc.visivel((1.5, 1.5, 0.2), d, [cubo], ignorar=frozenset({"A"}))
    # furo: o raio que só passa pelo furo da laje não é escondido por ela
    laje = Prisma("L", "L", "Laje", "P", 1, ((-5, -5), (5, -5), (5, 5), (-5, 5)),
                  furos=(((-1, -1), (1, -1), (1, 1), (-1, 1)),), z0=1.0, z1=1.2)
    assert not pc.esconde(laje, (0.3, 0.3, 0.5), d)          # em z 1,0..1,2 o raio está em x = y ≈ −0,2..−0,4
    assert pc.esconde(laje, (3.0, 3.0, 0.5), d)


def test_quebra_em_linhas_curtas_e_antes_do_nome_da_rua():
    assert pc.quebrar("Fachada frontal\n(Rua Francisco Souza da Cruz (08-A))") == [
        "FACHADA FRONTAL", "(RUA FRANCISCO SOUZA", "DA CRUZ (08-A))"]
    assert pc.quebrar(pc.TEXTO_CONTENCAO) == ["PAREDE DE CONTENÇÃO", "(VER DETALHAMENTO EM", "PRANCHA ESPECÍFICA)"]
    assert pc.quebrar("PALAVRAMUITOLONGAQUENAOCABENALINHA X") == ["PALAVRAMUITOLONGAQUENAOCABENALINHA", "X"]


def _predio():
    """Quatro pilares 0,2 × 0,2 nos cantos de 6 × 4 m, de 0 a 3 m; laje de cobertura do reservatório em cima."""
    pilares = [_caixa(f"P{i}", x, y, x + 0.2, y + 0.2, 0.0, 3.0, pav="T")
               for i, (x, y) in enumerate([(0, 0), (5.8, 0), (0, 3.8), (5.8, 3.8)])]
    laje = _caixa("L1", 0, 0, 6, 4, 3.0, 3.12, tipo="Laje", pav="R")
    muro = _caixa("M1", -3.0, 0.0, -2.8, 4.0, 0.0, 1.5, tipo="Muro", pav="T")
    edificio = SimpleNamespace(pavimentos=[SimpleNamespace(id="T", nome="Térreo", tipo="Térreo", cota=0.0),
                                           SimpleNamespace(id="R", nome="Reservatório superior", tipo="Cobertura",
                                                           cota=3.0)])
    return edificio, pilares + [laje, muro]


def test_alvos_do_modelo():
    ed, prismas = _predio()
    alvos = {a.texto: a for a in pc.alvos(ed, prismas, {"Frontal": "Rua A"})}
    assert set(alvos) == {"FACHADA FRONTAL\n(RUA A)", "FACHADA LATERAL DIREITA", "FACHADA POSTERIOR",
                          "FACHADA LATERAL ESQUERDA", "RESERVATÓRIO SUPERIOR", pc.TEXTO_CONTENCAO}
    # a fachada frontal (y mínimo = 0): as faces de y = 0 dos pilares P0 e P1 (a laje não define o lado quando há
    # pilares: patamar e sacada em balanço ficariam com a chamada), normal −y, 2 cm fora
    frontal = alvos["FACHADA FRONTAL\n(RUA A)"]
    assert frontal.prisma_ids == {"P0", "P1"}
    assert all(n == (0.0, -1.0, 0.0) and p[1] == pytest.approx(-pc.FOLGA_FACE) for p, n in frontal.candidatos)
    # pilar: três alturas (1/4, 1/2, 3/4 de 3 m)
    assert sorted({round(p[2], 3) for p, _ in frontal.candidatos}) == [0.75, 1.5, 2.25]
    # sem pilares nem vigas, a borda da laje (meia espessura: 3 + 0,06)
    so_laje = {a.texto: a for a in pc.alvos(ed, [x for x in prismas if x.tipo == "Laje"])}
    assert {round(p[2], 3) for p, _ in so_laje["FACHADA FRONTAL"].candidatos} == {3.06}
    # o reservatório no topo da laje dele (3,12 m)
    assert {round(p[2], 3) for p, _ in alvos["RESERVATÓRIO SUPERIOR"].candidatos} == {3.12 + pc.FOLGA_FACE}


def test_lado_do_texto_e_fachadas_de_costas():
    ed, prismas = _predio()
    fig = pc.preparar(ed, prismas, "Frontal esquerda")
    lados = {t.split("\n")[0]: lado for t, _p, lado in fig.escolhidos}
    assert lados["FACHADA FRONTAL"] == 1 and lados["FACHADA LATERAL ESQUERDA"] == -1
    assert "FACHADA POSTERIOR" not in lados and "FACHADA LATERAL DIREITA" not in lados
    fig = pc.preparar(ed, prismas, "Posterior direita")
    textos = {t for t, _p, _l in fig.escolhidos}
    assert "FACHADA FRONTAL" not in textos and "FACHADA LATERAL ESQUERDA" not in textos


def test_textos_fora_da_silhueta_e_sem_sobreposicao():
    ed, prismas = _predio()
    for vista in pv.VISTAS_PADRAO:
        fig = pc.preparar(ed, prismas, vista)
        assert fig.escolhidos
        for escala in (25, 50, 100):
            chamadas = pc.chamadas_da_figura(fig, escala, 2.0)
            assert pc.sobreposicoes(chamadas) == []
            mm = escala / 1000.0
            for c in chamadas:
                # nenhum bloco de texto sobre a figura (casco projetado de cada prisma)
                assert not any(pc._x_na_faixa(k, c.caixa[1], c.caixa[3]) and
                               _cruza_x(pc._x_na_faixa(k, c.caixa[1], c.caixa[3]), c.caixa) for k in fig.cascos)
                # linha de chamada de pelo menos 8 mm no papel e o patamar no lado do texto
                assert abs(c.quebra[0] - c.ponta[0]) >= pc.CHAMADA_MINIMA_MM * mm - 1e-9
                assert (c.quebra[0] - c.ponta[0]) * c.lado > 0
                # altura do bloco: n linhas de 2 mm com entrelinha 1,6
                n = len(c.texto)
                assert c.caixa[3] - c.caixa[1] == pytest.approx(((n - 1) * 1.6 * 2.0 + 2.0) * mm)


def _cruza_x(faixa, caixa):
    return faixa[0] < caixa[2] and faixa[1] > caixa[0]


def test_sobreposicao_detectada():
    a = pc.Chamada(["A"], (0.0, 0.0), (1.0, 0.0), 1, (1.0, -0.1, 2.0, 0.1))
    b = pc.Chamada(["B"], (0.0, -0.05), (1.5, 0.05), 1, (1.5, -0.05, 2.5, 0.15))
    assert {t for _i, _j, t in pc.sobreposicoes([a, b])} == {"texto × texto", "linha × texto", "linha × linha"}


def test_documento_com_chamadas_e_tudo_na_area():
    e = _edificio()
    estilo = replace(REF, fachadas={"Frontal": "Rua X"})
    doc = pf.documento(e, 500.0, 700.0, estilo)
    assert dd.validar(doc) == []
    chamadas = [o.anotacao for o in doc.objetos if o.nivel == pf.NIVEL_CHAMADAS]
    assert chamadas and all(a.tipo == "Chamada" and a.terminacao == "Ponto" and a.altura_texto == 2.0
                            for a in chamadas)
    assert any(a.texto.startswith("FACHADA FRONTAL\n(RUA X)") for a in chamadas)
    # cada ponta dentro da caixa da imagem de uma figura
    caixas = [f.caixa for f in pf.figuras(doc)]
    for a in chamadas:
        x, y = a.pontos[0]
        assert any(c[0] - 1e-9 <= x <= c[2] + 1e-9 and c[1] - 1e-9 <= y <= c[3] + 1e-9 for c in caixas)
    # tudo (imagens, chamadas e título) cabe na área pedida
    c = dd.caixa(doc)
    assert (c[2] - c[0]) * 1000 / doc.escala <= 500.0 + 1e-6 and (c[3] - c[1]) * 1000 / doc.escala <= 700.0 + 1e-6
    # desligadas: só as molduras e o título
    sem = pf.documento(e, 500.0, 700.0, replace(REF, chamadas=False))
    assert not [o for o in sem.objetos if o.nivel == pf.NIVEL_CHAMADAS]
    assert sem.escala <= doc.escala


def test_estilo_com_fachadas_validado_e_sem_novo_render():
    e = pv.EstiloPerspectiva(fachadas={"Frontal": "Rua X"})
    assert e.validar() == []
    assert pv.EstiloPerspectiva(fachadas={"Norte": "Rua X"}).validar()
    assert pv.EstiloPerspectiva(altura_chamada=0.5).validar()
    assert pv.EstiloPerspectiva.de_dict(e.para_dict()).fachadas == {"Frontal": "Rua X"}
    # nome da rua não muda a imagem renderizada (a chave do PNG guardado)
    assert e.para_render() == pv.EstiloPerspectiva().para_render()


# --- G.10b2: perspectiva isolada de pavimento ---------------------------------------------------------------------
def test_pavimento_isolado_automatico_nenhum_e_pelo_nome():
    """Automático = maior área de laje entre os que não se repetem e não são a fundação (D-801). No _edificio de
    teste: Térreo (laje 5 × 4 = 20 m², menos o furo 1 × 1 e a abertura 1 × 2 → a área do contorno conta: 20 m²);
    Tipo repete 2 vezes (fica de fora) e a Cobertura não tem elementos: o Térreo."""
    e = _edificio()
    assert pf.pavimento_isolado(e, REF).nome == "Térreo"
    assert pf.pavimento_isolado(e, pv.EstiloPerspectiva(pavimento_isolado="Nenhum")) is None
    assert pf.pavimento_isolado(e, pv.EstiloPerspectiva(pavimento_isolado="Tipo")).nome == "Tipo"
    assert pf.pavimento_isolado(e, pv.EstiloPerspectiva(pavimento_isolado="Inexistente")) is None
    assert pv.EstiloPerspectiva(pavimento_isolado="").validar()


def test_documento_do_pavimento_titulo_e_escala_usual():
    e = _edificio()
    pav = pf.pavimento_isolado(e, REF)
    doc = pf.documento_do_pavimento(e, pav, 180.0, 250.0)
    assert dd.validar(doc) == []
    assert doc.escala in pv.ESCALAS
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert textos == ["PERSPECTIVA ESQUEMÁTICA - PAVIMENTO TÉRREO", f"ESCALA 1:{doc.escala}"]
    # só os prismas do pavimento e sem as chamadas das fachadas
    assert [f.pavimentos for f in pf.figuras(doc)] == [(pav.id,)]
    chamadas = [o.anotacao.texto for o in doc.objetos if o.nivel == pf.NIVEL_CHAMADAS]
    assert not any(t.startswith("FACHADA") for t in chamadas)
    c = dd.caixa(doc)
    assert (c[2] - c[0]) * 1000 / doc.escala <= 180.0 + 1e-6 and (c[3] - c[1]) * 1000 / doc.escala <= 250.0 + 1e-6
    # a menor escala usual que cabe: a seguinte da lista não caberia
    menor = [n for n in pv.ESCALAS if n < doc.escala]
    if menor:
        f = pf.figuras(doc)[0]
        w, h = f.caixa[2] - f.caixa[0], f.caixa[3] - f.caixa[1]
        n = max(menor)
        assert w * 1000 / n > 180.0 or h * 1000 / n > 250.0 - pf.ALTURA_TITULO_PAVIMENTO_MM * 2.5 - 2.0 * 1.6
