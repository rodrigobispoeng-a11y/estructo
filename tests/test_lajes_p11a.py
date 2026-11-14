"""P.11a: fôrma, capa e ângulo das vigotas no painel da laje; símbolo da direção das vigotas na planta.

Oráculos à mão em cada teste (espessura = capa + altura da fôrma, D-99; geometria do símbolo pelas constantes de
`estructo.planta`)."""
from __future__ import annotations

import math

import pytest

from estructo import planta as pl
from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from estructo.modelo.elementos import Laje, NervuraLaje
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_enchimentos_lajes import ITEM, _projeto
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

# treliçada de teste: EPS 1,00 × 0,40 (comprimento ao longo das vigotas), base da vigota 0,10, altura 0,08
EPS = FormaNervura("EPS", "teste", "unidirecional", 0.08, 0.50, 0.40, 0.40, 0.0, 0.0, 0.0, comprimento=1.0)
ITEM_EPS = en.ItemEnchimento("EPS", "teste", "Treliçada", EPS, capa=0.04)


def test_capa_refaz_a_espessura_e_desfaz():
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], ITEM, 0.05, 0.0, en.CriteriosDistribuicao(0.10)))
    n = len(laje.nervura.vazios)
    hist.executar(en.alterar_nervura(ed, [laje.id], capa=0.07))
    # T80: altura 0,20 → h = 0,07 + 0,20 = 0,27; a planta não muda (os vazios ficam)
    assert laje.nervura.capa == 0.07 and laje.espessura == pytest.approx(0.27) and len(laje.nervura.vazios) == n
    for ruim in (0.0, -0.01, float("nan")):
        with pytest.raises(cm.ComandoRecusado):
            en.alterar_nervura(ed, [laje.id], capa=ruim)
    hist.desfazer()
    assert laje.nervura.capa == 0.05 and laje.espessura == pytest.approx(0.25)


def test_angulo_novo_redistribui_e_tira_as_justapostas():
    # laje 5 × 4 com o EPS a 0°: vigotas em x. Girando para 90°, as vigotas correm em y: a distribuição é a mesma que
    # `distribuir` dá direto a 90° com os mesmos critérios guardados
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    crit = en.CriteriosDistribuicao(0.10)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], ITEM_EPS, 0.04, 0.0, crit))
    hist.executar(en.definir_justapostas(ed, laje.id, (0.5, 2.0), (4.5, 2.0), 2))
    assert laje.nervura.justapostas
    hist.executar(en.alterar_nervura(ed, [laje.id], angulo=90.0))
    assert laje.nervura.angulo == 90.0 and laje.nervura.justapostas == []
    pav = next(p for p in ed.pavimentos if laje in p.lajes)
    vigas, pilares, aberturas = en.obstaculos_da_planta(ed, pav.id)
    esperado = en.distribuir(laje.contorno, EPS, 90.0, en.criterios_guardados(laje.nervura),
                             [*laje.furos, *aberturas], vigas, pilares)
    assert [tuple(v.centro) for v in laje.nervura.vazios] == [tuple(v.centro) for v in esperado]
    assert all(abs(v.centro[0] - laje.nervura.vazios[0].centro[0]) < 5.0 for v in laje.nervura.vazios)
    hist.desfazer()
    assert laje.nervura.angulo == 0.0 and len(laje.nervura.justapostas) == 1


def test_simbolo_da_direcao_das_vigotas():
    # laje 4 × 2 a 0°: extensão em x 4,0 → comprimento 2,0 (no máximo); centro 0,45 abaixo do título (2,0; 1,0) →
    # (2,0; 0,55); linha de (1,0; 0,55) a (3,0; 0,55); setas de 0,15 a ±155° da direção na ponta direita e a ±25° na
    # esquerda: ponta direita → (3 + 0,15·cos 155°, 0,55 ± 0,15·sin 155°) = (2,8641; 0,55 ± 0,0634)
    contorno = ((0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0))
    laje = Laje(contorno=list(contorno), nervura=NervuraLaje(forma=EPS, angulo=0.0))
    s = pl.simbolo_direcao_vigotas(laje, contorno, (2.0, 1.0))
    assert len(s) == 5
    assert s[0][0] == pytest.approx((1.0, 0.55)) and s[0][1] == pytest.approx((3.0, 0.55))
    pontas = sorted(b for a, b in s[1:3])
    assert pontas[0] == pytest.approx((3 + 0.15 * math.cos(math.radians(155)), 0.55 - 0.15 * math.sin(math.radians(155))))
    assert pontas[1] == pytest.approx((3 + 0.15 * math.cos(math.radians(155)), 0.55 + 0.15 * math.sin(math.radians(155))))
    esquerda = sorted(b for a, b in s[3:])
    assert esquerda[0] == pytest.approx((1 + 0.15 * math.cos(math.radians(25)), 0.55 - 0.15 * math.sin(math.radians(25))))
    # laje curta (1,0 em x): metade 0,5 → sobe ao mínimo de 0,60; bidirecional ou sem fôrma: nada
    curta = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    s = pl.simbolo_direcao_vigotas(laje, curta, (0.5, 0.5))
    assert math.dist(*s[0]) == pytest.approx(0.60)
    assert pl.simbolo_direcao_vigotas(Laje(contorno=list(curta)), curta, (0.5, 0.5)) == ()
    bi = Laje(contorno=list(curta), nervura=NervuraLaje(forma=ITEM.forma))
    assert pl.simbolo_direcao_vigotas(bi, curta, (0.5, 0.5)) == ()


def test_painel_da_laje_com_forma(janela_planta):
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    laje = next(x for x in tipo.lajes if len(x.contorno) >= 3)
    janela._executar_dominio(en.distribuir_nas_lajes(ed, [laje.id], ITEM_EPS, 0.04, 0.0, en.CriteriosDistribuicao()))
    janela._selecionar_do_3d(frozenset({laje.id}))
    chaves = {p.chave for p in janela.inspector.descricao.propriedades}
    assert set(jel.CAMPOS_NERVURA) <= chaves and "nervura_forma" in chaves
    o = janela.inspector.objetos[0]
    assert o.get("nervura_forma") == "EPS" and o.get("nervura_capa") == 0.04 and o.get("nervura_angulo") == 0.0
    janela._aplicar_propriedades({"nervura_angulo": math.radians(90.0), "nervura_capa": 0.05})
    assert laje.nervura.angulo == pytest.approx(90.0) and laje.espessura == pytest.approx(0.13)
    f = next(f for f in planta.figuras if f.elemento_id == laje.id and f.tipo == "Laje")
    assert f.direcao and abs(f.direcao[0][0][0] - f.direcao[0][1][0]) < 1e-9          # linha vertical a 90°
    item = planta.itens[laje.id][0]
    assert [c for c in item.childItems() if c.data(1) == "direcao_vigotas"]
    janela.pilha_desfazer.undo()
    assert laje.nervura.angulo == 0.0 and laje.espessura == pytest.approx(0.12)
