"""K.10i (revisão do lote K.10): a janela Dados do edifício valida os muros e escadas com nível vinculado com as cotas
da própria janela, antes do OK, e o edifício que ela monta já sai com os campos derivados (H do muro, desníveis da
escada) sincronizados.

Na tabela de pavimentos as cotas se encadeiam pelo pé-direito (cota do seguinte = cota + altura), então o que muda a
distância Fundação–Térreo é o pé-direito da Fundação. Casos à mão:
- Fundação na cota −3,00 com pé-direito 3,00 (Térreo em 0,00); muro M1 no Térreo com o topo no Térreo e a base na
  Fundação: H = 3,00 m, h = 0,30 m. Pé-direito da Fundação 0,20 → H = 0,20 ≤ h = 0,30: pendência e OK desligado.
  Pé-direito 1,00 → H = 1,00 > 0,30: sem pendência, e o muro do edifício da janela já tem altura 1,00 (o original
  continua com 3,00 até o OK).
- Fundação na cota −2,80 com pé-direito 2,80; escada E1 no Térreo nascendo na Fundação e morrendo no Térreo, espelho
  0,175: 2,80 / 0,175 = 16 espelhos inteiros, sem pendência. Pé-direito 3,00 → 3,00 / 0,175 = 17,14 espelhos: a
  pendência dos espelhos só aparece se o desnível derivado da escada acompanhar a cota nova (antes do K.10i a janela
  validava com o desnível velho, 2,80, e deixava passar).
"""
import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo import niveis as nv

N = nv.NivelVinculado


def _caso(com_muro=True):
    pe = 3.0 if com_muro else 2.8
    ed = Edificio("Níveis", "Residencial", pavimentos=[
        Pavimento("Fundação", -pe, pe, "Fundação", id="FUN"),
        Pavimento("Térreo", 0.0, 3.0, "Térreo", id="TER"),
        Pavimento("Cobertura", 3.0, 3.0, "Cobertura", id="COB")])
    ter = ed.pavimentos[1]
    if com_muro:
        ter.muros.append(mu.Muro(nome="M1", id="M1", pontos=[(0.0, 0.0), (10.0, 0.0)], altura_base=0.30,
                                 nivel_topo=N(None, 0.0), nivel_base=N("FUN", 0.0)))
    else:
        ter.escadas.append(el.Escada("E1", id="E1", pontos=[(0.0, 0.0), (5.0, 0.0)], espelho=0.175, piso=0.28,
                                     nivel_inicio=N("FUN", 0.0), nivel_fim=N(None, 0.0)))
    nv.sincronizar_niveis(ed)
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]), ed


def _pe_direito_da_fundacao(j, valor):
    """A distância da fundação ao térreo: o pé-direito do TÉRREO, até o pavimento de baixo (26/11/2026)."""
    modelo = j.tabela.modelo
    r = next(i for i, l in enumerate(modelo.linhas) if l.get("id") == "TER")
    modelo.setData(modelo.index(r, 3), valor)


def test_muro_h_menor_que_a_base_segura_o_ok(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    proj, ed = _caso()
    assert ed.pavimentos[1].muros[0].altura == pytest.approx(3.0)
    j = JanelaEdificio(ed, projeto=proj)
    qtbot.addWidget(j)
    assert "M1" not in j.pendencias.text()
    _pe_direito_da_fundacao(j, 0.20)
    assert "M1" in j.pendencias.text() and "H = 0,200 m" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()
    _pe_direito_da_fundacao(j, 1.00)                          # H = 1,00 > 0,30: volta a valer
    assert "M1" not in j.pendencias.text()
    assert j.barra.botao_aplicar.isEnabled()
    # o edifício da janela já sai com o muro sincronizado (o original não muda até o OK)
    assert j.edificio().pavimentos[1].muros[0].altura == pytest.approx(1.0)
    assert ed.pavimentos[1].muros[0].altura == pytest.approx(3.0)


def test_escada_valida_com_o_desnivel_novo(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    proj, ed = _caso(com_muro=False)
    j = JanelaEdificio(ed, projeto=proj)
    qtbot.addWidget(j)
    assert "E1" not in j.pendencias.text()
    _pe_direito_da_fundacao(j, 3.00)
    assert "E1" in j.pendencias.text() and "17,14 espelhos" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()
    assert j.edificio().pavimentos[1].escadas[0].desnivel_inicio == pytest.approx(3.0)
    assert ed.pavimentos[1].escadas[0].desnivel_inicio == pytest.approx(2.8)
