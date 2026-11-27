"""N.2 e N.3 na tela: criar sólidos de volumetria pela planta (BIM › Volumetria), ver na árvore, no painel, na planta
(projeção tracejada) e no 3D; transformar com os comandos da aba Modelo; desfazer.

Oráculos à mão: a caixa clicada de (20; 2) a (22; 5) tem centro (21; 3,5), 200 × 300 cm e 1 m de altura (padrão,
D-102); no painel, altura 250 cm → V = 2 × 3 × 2,5 = 15 m³. O cilindro de centro (25; 2) e borda (25,5; 2) tem
raio 50 cm. A projeção da caixa tem os cantos (20; 2), (22; 2), (22; 5), (20; 5).
"""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import Qt

from estructo.geometria import volumetria as gv
from tests.test_cortes_edicao import _janela, _pixel


def _caixa(janela, planta, tipo):
    janela.registro.executar("volumetria.caixa")
    assert planta.comando == "vol_caixa"
    planta.ponto_escolhido((20.0, 2.0))
    planta.ponto_escolhido((22.0, 5.0))
    obj, = tipo.volumetria
    return obj


def test_criar_caixa_pela_planta_painel_3d_e_desfazer(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    obj = _caixa(janela, planta, tipo)
    assert (obj.tipo, obj.nome, obj.origem) == ("Caixa", "VOL1", (21.0, 3.5))
    assert (obj.largura, obj.profundidade, obj.altura) == pytest.approx((2.0, 3.0, 1.0))
    # planta: a projeção tracejada, com o ID para o clique
    raiz, = planta.itens_desenho[obj.id]
    assert raiz.pen().style() != Qt.PenStyle.SolidLine
    r = raiz.path().boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((20.0, 2.0, 22.0, 5.0))
    planta.ativar_selecionar()
    assert planta.elemento_em(_pixel(planta, 20.0, 3.0)) == obj.id
    # árvore: grupo Volumetria do pavimento
    nomes = []
    pilha = [janela.modelo_arvore.invisibleRootItem()]
    while pilha:
        item = pilha.pop()
        if isinstance(item.data(), tuple) and item.data()[0] == "objeto_volumetria":
            nomes.append(item.text())
        pilha.extend(item.child(k) for k in range(item.rowCount()))
    assert nomes == ["VOL1"]
    # painel: a caixa mostra largura, profundidade e altura; o cilindro não aparece
    janela._selecionar_do_3d(frozenset({obj.id}))
    atributos, = janela.inspector.objetos
    assert atributos.get("tipo") == "Caixa" and atributos.get("volume") == "6,000 m³"
    assert {"largura", "profundidade", "altura"} <= set(janela.inspector.campos)
    assert "raio" not in janela.inspector.campos
    janela._aplicar_propriedades({"altura": 2.5, "material": "Vidro", "opacidade": 0.4})
    assert obj.altura == 2.5 and obj.material == "Vidro" and gv.volume(obj) == pytest.approx(15.0)
    # 3D: o sólido na cena com a cor do material e a transparência própria
    vistas = janela._vistas_3d()
    for vista in vistas:
        solidos = vista.cena.por_elemento[obj.id]                 # um por ocorrência do pavimento-tipo
        assert len(solidos) == tipo.repeticoes
        solido = solidos[0]
        assert solido.tipo == "Volumetria" and solido.opacidade == pytest.approx(0.4)
        assert (solido.z0, solido.z1) == pytest.approx((tipo.cota, tipo.cota + 2.5))
        assert solidos[-1].z0 == pytest.approx(tipo.cota + (tipo.repeticoes - 1) * tipo.pe_direito)
    # desfazer o painel (uma ação) e a criação
    janela.pilha_desfazer.undo()
    assert obj.altura == 1.0 and obj.material == "Genérico"
    janela.pilha_desfazer.undo()
    assert tipo.volumetria == [] and obj.id not in planta.itens_desenho


def test_painel_recusa_classe_e_texto_invalidos(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    obj = _caixa(janela, planta, tipo)
    janela._selecionar_do_3d(frozenset({obj.id}))
    janela._aplicar_propriedades({"atributos_texto": "sem igual"})
    assert obj.atributos == {}
    janela._aplicar_propriedades({"atributos_texto": "Uso=Caixa d'água | Fabricante=X"})
    assert obj.atributos == {"Uso": "Caixa d'água", "Fabricante": "X"}
    janela._aplicar_propriedades({"largura": -1.0})                 # a validação do domínio recusa
    assert obj.largura == 2.0


def test_texto_do_contorno_nao_perde_casas():
    """Regravar o texto do painel não arredonda vértices: 12,3456 m = 1234,56 cm volta a 12,3456 m."""
    from estructo_ui.volumetria import _texto_dos_pares, pares_do_texto
    pares = [(12.3456, 0.1), (0.3, 7.0)]
    assert _texto_dos_pares(pares) == "1234,56;10 | 30;700"
    assert [c for p in pares_do_texto(_texto_dos_pares(pares)) for c in p] == pytest.approx([12.3456, 0.1, 0.3, 7.0])


def test_cilindro_extrusao_e_revolucao_pela_planta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.cilindro")
    planta.ponto_escolhido((25.0, 2.0))
    planta.ponto_escolhido((25.5, 2.0))
    janela.registro.executar("volumetria.extrusao")
    for p in ((30.0, 0.0), (33.0, 0.0), (33.0, 1.0), (31.0, 1.0), (31.0, 2.0), (30.0, 2.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    janela.registro.executar("volumetria.revolucao")
    planta.ponto_escolhido((40.0, 0.0))
    cil, ext, rev = tipo.volumetria
    assert (cil.tipo, cil.raio, cil.origem) == ("Cilindro", pytest.approx(0.5), (25.0, 2.0))
    assert ext.tipo == "Extrusão" and ext.origem == (30.0, 0.0) and gv.volume(ext) == pytest.approx(4.0)
    assert rev.tipo == "Revolução" and rev.origem == (40.0, 0.0)
    assert [o.nome for o in tipo.volumetria] == ["VOL1", "VOL2", "VOL3"]
    janela._selecionar_do_3d(frozenset({rev.id}))
    janela._aplicar_propriedades({"perfil_texto": "100;0 | 200;0 | 200;100 | 100;100",
                                  "angulo_revolucao_graus": 180.0})
    assert gv.volume(rev) == pytest.approx(1.5 * math.pi)        # meia volta do anel r 1–2 m, z 0–1 m


def test_previa_na_planta_e_no_3d(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("volumetria.cone")
    planta.ponto_escolhido((25.0, 2.0))
    planta.ponto_cursor = (26.0, 2.0)
    assert planta.previa_do_lancamento() == ("Volumetria:Cone", ((25.0, 2.0), (26.0, 2.0)))
    from estructo.geometria.previa import solidos_da_previa
    prismas = solidos_da_previa(ed, tipo.id, "Volumetria:Cone", ((25.0, 2.0), (26.0, 2.0)), {})
    assert prismas and all(p.id.startswith("previa:") for p in prismas)
    planta._desenhar_previa()
    r = planta.previa.path().boundingRect()
    assert (r.width(), r.height()) == pytest.approx((2.0, 2.0), abs=0.01)   # o círculo de raio 1 m


def test_transformar_pela_aba_modelo(qtbot):
    """N.3: os sinais da planta (Mover, Rodar, Espelhar, Escalar da aba Modelo) levam o sólido; cada um desfaz."""
    janela, planta, ed, tipo = _janela(qtbot)
    obj = _caixa(janela, planta, tipo)
    planta.ativar_selecionar()
    janela._selecionar_do_3d(frozenset({obj.id}))
    assert obj.id in planta.selecao and obj.id in planta.ids_escalaveis()
    planta.moverPedido.emit((20.0, 2.0), (30.0, 2.0))                 # +10 m em x
    assert obj.origem == pytest.approx((31.0, 3.5))
    janela._selecionar_do_3d(frozenset({obj.id}))                  # o comando concluído limpa a seleção
    planta.rodarPedido.emit((31.0, 3.5), math.pi / 2)
    assert obj.angulo == pytest.approx(math.pi / 2)
    r = planta.itens_desenho[obj.id][0].path().boundingRect()       # girada: 3 m em x e 2 m em y
    assert (r.width(), r.height()) == pytest.approx((3.0, 2.0))
    janela._selecionar_do_3d(frozenset({obj.id}))
    planta.escalarPedido.emit((31.0, 3.5), 2.0)
    assert gv.volume(obj) == pytest.approx(48.0)                    # 2³ × 6 m³
    for vista in janela._vistas_3d():
        assert vista.cena.por_elemento[obj.id][0].volume == pytest.approx(48.0)
    for _ in range(3):
        janela.pilha_desfazer.undo()
    assert obj.origem == (21.0, 3.5) and obj.angulo == 0.0 and gv.volume(obj) == pytest.approx(6.0)
