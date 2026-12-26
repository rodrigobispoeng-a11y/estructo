"""Caixas de corte salvas da vista 3D, com nome, e a caixa como detalhe da folha «Perspectivas da estrutura»
(pedido do Eng. Rodrigo de 28/11/2026, opção recomendada «As duas»).

Oráculos: geometria analítica à mão.
- Caixa girada 45° em torno de z, centrada em (5; 5), lado 2 m: em planta é o losango |dx| + |dy| ≤ √2. Na laje
  10 × 10 m sobra a área do quadrado, 2 × 2 = 4 m². O pilar 6,1..6,3 × 6,1..6,3 está na caixa envolvente do losango
  (5 ± √2 = 3,59..6,41) mas fora dele (dx + dy ≥ 2,2 > √2): fica de fora (a caixa alinhada o pegaria).
- Caixa livre deitada (u = x, v = z, w = −y; u × v = w), mínimo (0, 0, 0), máximo (2, 3, 4): os cantos têm
  x 0..2, z 0..3 e y −4..0; em planta, o retângulo 0..2 × −4..0, cotas 0..3.
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import perspectivas_detalhes as pd
from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma
from estructo.modelo.caixas_corte import CaixaSalva, recorte_da_caixa, validar_caixa, validar_caixas

R = math.sqrt(2) / 2
U, V, W = (R, R, 0.0), (-R, R, 0.0), (0.0, 0.0, 1.0)


def _caixa(ident, x0, y0, x1, y1, z0, z1, tipo="Pilar"):
    return Prisma(ident, ident, tipo, "T", 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0=z0, z1=z1)


def _girada(z0=0.1, z1=5.0):
    c = 5 * math.sqrt(2)                                  # u do centro (5; 5)
    return {"tipo": "caixa", "minimo": (c - 1, -1.0, z0), "maximo": (c + 1, 1.0, z1), "eixos": [U, V, W]}


def test_recorte_pela_caixa_girada():
    laje = _caixa("L", 0, 0, 10, 10, 0.0, 0.2, tipo="Laje")
    dentro = _caixa("P1", 4.9, 4.9, 5.1, 5.1, 0.2, 3.0)
    quina = _caixa("P2", 6.1, 6.1, 6.3, 6.3, 0.2, 3.0)
    longe = _caixa("P3", 8, 8, 8.2, 8.2, 0.2, 3.0)
    rec = recorte_da_caixa(_girada())
    assert len(rec) == 15
    r = {p.id: p for p in pd.recortar_regiao([laje, dentro, quina, longe], rec)}
    assert set(r) == {"L", "P1"}
    assert pg.area(r["L"].contorno) == pytest.approx(4.0, abs=1e-5)       # Clipper arredonda a 1 μm
    assert (r["L"].z0, r["L"].z1) == pytest.approx((0.1, 0.2))
    assert r["P1"] == dentro                              # inteiro dentro: o mesmo prisma
    # a alinhada continua a de antes
    assert {p.id for p in pd.recortar_regiao([quina], (3.59, 3.59, 0.0, 6.41, 6.41, 5.0))} == {"P2"}


def test_planta_da_caixa_inclinada_contem_a_caixa():
    rec = (0.0, 0.0, 0.0, 2.0, 3.0, 4.0) + (1.0, 0.0, 0.0) + (0.0, 0.0, 1.0) + (0.0, -1.0, 0.0)
    planta, z0, z1 = pd.planta_da_caixa(rec)
    assert sorted(planta) == sorted([(0.0, -4.0), (2.0, -4.0), (2.0, 0.0), (0.0, 0.0)])
    assert pg.area(planta) == pytest.approx(8.0) and (z0, z1) == pytest.approx((0.0, 3.0))
    with pytest.raises(ValueError):
        pd.planta_da_caixa((0.0,) * 7)


def test_caixa_salva_validada():
    assert validar_caixa(CaixaSalva("Escada", _girada())) == []
    assert validar_caixa(CaixaSalva("", _girada()))
    assert validar_caixa(CaixaSalva("X", {"tipo": "plano", "ponto": (0, 0, 0), "normal": (0, 0, 1)}))
    assert validar_caixa(CaixaSalva("X", {**_girada(), "eixos": [U, U, W]}))
    assert validar_caixas([CaixaSalva("A", _girada()), CaixaSalva("a", _girada())])
    alinhada = {"tipo": "caixa", "minimo": (0, 0, 0), "maximo": (1, 2, 3)}
    assert recorte_da_caixa(alinhada) == (0.0, 0.0, 0.0, 1.0, 2.0, 3.0)


def test_caixa_salva_vai_e_volta_no_arquivo(tmp_path):
    from estructo.modelo import arquivo
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    e.caixas_corte = [CaixaSalva("Escada", _girada(), na_prancha=False)]
    destino = arquivo.salvar(projeto, tmp_path / ("p" + arquivo.EXTENSAO))
    volta = arquivo.abrir(destino).edificios[0].caixas_corte
    assert len(volta) == 1 and volta[0].nome == "Escada" and not volta[0].na_prancha
    assert recorte_da_caixa(volta[0].corte) == pytest.approx(recorte_da_caixa(_girada()))
    assert validar_caixa(volta[0]) == []


def test_caixa_na_prancha_vira_detalhe_alem_dos_automaticos():
    from estructo import perspectiva as pv
    from estructo.desenho import documento as dd
    from estructo.desenho import perspectivas_folha as pf
    from tools.exemplo_3d import projeto_exemplo
    ed = projeto_exemplo().edificios[0]
    pilar = next(p for p in pv.prismas_da_perspectiva(ed) if p.tipo == "Pilar")
    cx, cy = (pilar.caixa[0] + pilar.caixa[3]) / 2, (pilar.caixa[1] + pilar.caixa[4]) / 2
    a = math.radians(30.0)
    u, v = (math.cos(a), math.sin(a), 0.0), (-math.sin(a), math.cos(a), 0.0)
    cu, cv = cx * u[0] + cy * u[1], cx * v[0] + cy * v[1]
    corte = {"tipo": "caixa", "minimo": (cu - 1.0, cv - 1.0, pilar.z0 - 0.2), "maximo": (cu + 1.0, cv + 1.0, pilar.z1),
             "eixos": [u, v, (0.0, 0.0, 1.0)]}
    ed.caixas_corte = [CaixaSalva("Pilar girado", corte), CaixaSalva("Fora", corte, na_prancha=False)]
    estilo = pv.EstiloPerspectiva(detalhes_ampliados=0)
    doc = pf.documento(ed, 700.0, 520.0, estilo)
    assert dd.validar(doc) == []
    detalhes = [f for f in pf.figuras(doc) if f.recorte]
    # só a marcada «na prancha», mesmo com 0 detalhes automáticos; o recorte é o da caixa livre
    assert len(detalhes) == 1 and detalhes[0].recorte == pytest.approx(recorte_da_caixa(corte))
    pecas = pd.recortar_regiao(pv.prismas_da_perspectiva(ed), detalhes[0].recorte)
    assert pilar.id in {p.id for p in pecas}
    # o máximo vale só para os automáticos: com 1, a caixa salva vem a mais (quando há lugar livre na folha)
    com = [f for f in pf.figuras(pf.documento(ed, 700.0, 520.0, pv.EstiloPerspectiva(detalhes_ampliados=1)))
           if f.recorte]
    assert sorted(len(f.recorte) for f in com) == [6, 15]


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    return j


def test_painel_caixas_salvar_ligar_renomear_marcar_e_excluir(janela):
    recebidas = []
    janela.caixasCorteAlteradas.connect(recebidas.append)
    janela.acoes_trilho["caixas"].trigger()
    p = janela.caixas
    assert janela.paineis.currentWidget() is p and p.vazio.isVisible()
    assert set(p.acoes) == {"nova", "salvar", "atualizar", "renomear", "excluir"}
    assert all(a.toolTip() and not a.icon().isNull() for a in p.acoes.values())
    assert janela.salvar_caixa() is None and not recebidas           # sem caixa ligada
    v = janela.vista
    v.ajustar_caixa_corte((0.0, 0.0, -1.0), (4.0, 3.0, 5.0))
    c1 = janela.salvar_caixa()
    assert c1.nome == "Caixa 1" and c1.corte["minimo"] == (0.0, 0.0, -1.0) and "eixos" not in c1.corte
    # nova caixa livre: os 2 cliques salvam com o próximo nome
    janela.nova_caixa_livre()
    v.registrar_canto_caixa((1.0, 1.0, 0.0))
    v.registrar_canto_caixa((3.0, 4.0, 0.0))
    c2 = janela.caixas_corte[-1]
    assert c2.nome == "Caixa 2" and c2.corte["eixos"] and p.lista.count() == 2
    assert recebidas[-1][-1].nome == "Caixa 2"
    # ligar a primeira: a vista volta à caixa alinhada
    janela.ligar_caixa(c1.id)
    assert not v.cena.corte.livre and v.cena.corte.maximo == (4.0, 3.0, 5.0)
    janela.ligar_caixa(c2.id)
    assert v.cena.corte.livre and v.cena.corte.minimo[:2] == pytest.approx((1.0, 1.0))
    assert janela.renomear_caixa(c2.id, "Escada") and not janela.renomear_caixa(c1.id, "escada")
    item = p.lista.item(1)
    assert item.text() == "Escada (livre)"
    from PySide6.QtCore import Qt
    item.setCheckState(Qt.CheckState.Unchecked)                    # a marca do item tira da prancha
    assert not janela.caixas_corte[1].na_prancha and not recebidas[-1][1].na_prancha
    janela.confirmar_ifc = lambda _p: True
    janela.pedir_excluir_caixa(c1.id)
    assert [c.nome for c in janela.caixas_corte] == ["Escada"] and [c.nome for c in recebidas[-1]] == ["Escada"]


def test_janela_principal_grava_as_caixas_com_desfazer(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janelas.anotacoes import SubstituirCaixasCorte
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    cmd = SubstituirCaixasCorte(projeto, e, [CaixaSalva("A", _girada())])
    cmd.redo()
    assert [c.nome for c in e.caixas_corte] == ["A"]
    cmd.undo()
    assert e.caixas_corte == []
