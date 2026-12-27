"""AS.7b na tela: furar e escarear pela barra «Chapas» e o grupo de parafusos em círculo, pelos cliques."""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import achar, clicar, j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.aplicacoes import lancar_pecas as lp
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.vista_trabalho import chapas as ch
from estructo_ui.vista_trabalho import quadro as qd


def olhar(k):  # noqa: F811
    """De cima e de perto, com 1 pixel em menos de 1 mm."""
    camera = k.quadro_3d._camera()  # noqa: SLF001
    camera.giro, camera.altura, camera.alvo, camera.escala = math.radians(-70.0), math.radians(60.0), (22.3, 5.2, 10.0), 1200.0
    k.quadro_3d.update()


def test_furar_no_ponto_clicado(k):  # noqa: F811
    olhar(k)
    k.usar(ch.FURAR)
    p = k.painel_chapas
    assert p.botao.text() == ch.ABRIR and not p.botao.isEnabled()
    clicar(k, (22.351, 5.249, 10.0))                    # vai à medida redonda: 350 e 250
    assert (p.furo_x.valor(), p.furo_y.valor()) == pytest.approx((0.35, 0.25)) and p.botao.isEnabled()
    # as duas medidas chegam ao centro do furo, na face da frente
    assert sum(b == pytest.approx((22.35, 5.25, 10.004)) for _a, b in k.quadro_3d.previa) == 2
    p.furo_y.definir_valor(0.26)
    p._ao_mudar()  # noqa: SLF001
    assert k.aplicar_ajuste() and achar(k, k.c).furos[-1] == (0.35, 0.26, 21.0)
    assert p.furo_x.valor() is None and p.furo_y.valor() == pytest.approx(0.26) and not p.botao.isEnabled()
    # em cima de outro furo, o painel diz e não deixa
    clicar(k, (22.1, 5.1, 10.0))
    assert "já há um furo" in p.resumo.text().lower() and not p.botao.isEnabled()
    p.que_furo.definir_valor(ch.FECHAR)
    p._ao_mudar()  # noqa: SLF001
    clicar(k, (22.36, 5.27, 10.0))
    assert p.botao.text() == ch.FECHAR and k.aplicar_ajuste() and [f[:2] for f in achar(k, k.c).furos] == [(0.1, 0.1), (0.1, 0.3)]


def test_o_clique_acha_o_ponto_na_aba_dobrada(k):  # noqa: F811
    k.executor(tc.criar_aba(k.edificio, k.c, 1, 0.2, 90.0, 12.0))
    k.recarregar()
    c = achar(k, k.c)
    x = max(p[0] for p in c.contorno) - 0.1               # 100 mm da ponta da aba, no meio dela
    k.quadro.onde_clicou = k.quadro._ponto_na_tela(c.ponto(x, 0.2))  # noqa: SLF001
    k.usar(ch.FURAR)
    assert k._ponto_clicado(c) == pytest.approx((x, 0.2), abs=1e-6)  # noqa: SLF001
    k._pecas_do_ajuste([c.id])  # noqa: SLF001
    assert k.aplicar_ajuste() and len(achar(k, k.c).furos) == 3


def test_escarear_um_e_todos_e_voltar(k):  # noqa: F811
    olhar(k)
    from estructo_ui.janelas import elementos as el
    c = achar(k, k.c)
    c.espessura = 12.5
    k.recarregar()
    k.usar(ch.ESCAREAR)
    p = k.painel_chapas
    p.todos_a_escarear.setChecked(False)
    clicar(k, (22.11, 5.12, 10.0))
    assert "boca de 37 mm e cone de 9,2 mm" in p.resumo.text()
    assert len(k.quadro_3d.previa) > 60 and ch.AVISO_DO_ESCAREADO in p.resumo.text()
    assert k.aplicar_ajuste() and [e[:4] for e in achar(k, k.c).escareados] == [(0.1, 0.1, 37.0, 82.0)]
    p.todos_a_escarear.setChecked(True)
    assert k.aplicar_ajuste() and len(achar(k, k.c).escareados) == 2
    atributos = el.AtributosChapaMetalica(achar(k, k.c), k.edificio)
    assert atributos.get("escareados") == "2 de 37 mm × 82°, frente"
    assert p.botao_tirar.isEnabled() and k.tirar_das_chapas() and achar(k, k.c).escareados == [] and not p.botao_tirar.isEnabled()


def test_parafusos_em_circulo(k):  # noqa: F811
    k.abrir_vista(vt.VistaTrabalho("Cima", (0.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    k.usar(qd.PARAFUSOS)
    p = k.painel_pecas
    forma = p.formas["parafusos"].layout()
    assert forma.isRowVisible(p.parafusos["linhas"]) and not forma.isRowVisible(p.parafusos["circulo"])
    p.parafusos["arranjo"].definir_valor(lp.CIRCULAR)
    p._mostrar_do_grupo()  # noqa: SLF001
    assert not forma.isRowVisible(p.parafusos["linhas"]) and forma.isRowVisible(p.parafusos["circulo"])
    p.parafusos["quantidade"].setValue(8)
    p.parafusos["circulo"].definir_valor(0.24)
    p.parafusos["inicio"].definir_valor(math.radians(22.5))
    lugares, _raio = k._grade_de_parafusos((22.3, 5.2))  # noqa: SLF001
    assert len(lugares) == 8 and lugares[0] == pytest.approx((22.3 + 0.12 * math.cos(math.pi / 8), 5.2 + 0.12 * math.sin(math.pi / 8)))
    assert k.lancar_peca(qd.PARAFUSOS, [(22.3, 5.2)]) and len(k.edificio.parafusos_metalicos[-1].lugares) == 8
    assert {round(q[2], 6) for q in k.edificio.parafusos_metalicos[-1].lugares} == {10.0}
