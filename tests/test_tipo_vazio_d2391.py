"""D-2391 (20/12/2026, Eng. Rodrigo): o X dos vazios na planta.

- «O X de aberturas nunca deve sobrepor vigas, pilares ou outros elementos (a linha secciona no elemento)»: no vão
  côncavo a diagonal de canto a canto saía do vazio; agora fica só o trecho dentro dele.
- «Definir quais aberturas são de fato vazio (elevador, shaft, duto de exaustão/ventilação)... e quais não são e não
  devem receber o X», «só na emissão»: cada vazio ganha um nome (no centro, num quadro, com o X interrompido nele) ou
  «Não é vazio» (sem o X na emissão; no modelador continua com o X). O vazio sem tipo continua com o X (cartão de
  20/12, opção «Sem tipo mantém o X»).

Oráculos à mão nos comentários de cada teste."""
from __future__ import annotations

import pytest

from estructo import planta as pl
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

QUADRADO = [(0, 0), (2, 0), (2, 2), (0, 2)]


def test_x_do_vao_em_l_nao_sai_do_vazio():
    """L de (0;0)-(6;0)-(6;3)-(3;3)-(3;6)-(0;6). Cantos da caixa mais perto: (0;0)-(6;3) e (6;0)-(0;6). A primeira fica
    dentro (y = x/2 ≤ 3 para x ≤ 6, e para x > 3 y ≤ 3: dentro). A segunda, y = 6 − x, passa no canto reentrante (3;3):
    os trechos (6;0)-(3;3) e (3;3)-(0;6) ficam na borda/dentro; nada fora do L."""
    from shapely.geometry import LineString, Polygon
    l_ = [(0, 0), (6, 0), (6, 3), (3, 3), (3, 6), (0, 6)]
    x = pl.x_recortado(l_)
    assert x == [((0, 0), (6, 3)), ((6, 0), (3, 3)), ((3, 3), (0, 6))]
    vao = Polygon(l_).buffer(1e-9)
    assert all(vao.contains(LineString(s)) for s in x)


def test_x_do_vao_em_u_secciona_no_elemento():
    """U de (0;0)-(6;0)-(6;4)-(4;4)-(4;1)-(2;1)-(2;4)-(0;4): o elemento ocupa (2..4; 1..4), entre os braços. A diagonal
    (0;0)-(6;4) é y = 2x/3: no braço esquerdo (x ≤ 2) fica dentro até x = 2 (y = 4/3 > 1, entra no elemento); volta ao
    vão no braço direito em x = 4 (y = 8/3). Ficam (0;0)-(2;4/3) e (4;8/3)-(6;4); o trecho sobre o elemento sai."""
    u = [(0, 0), (6, 0), (6, 4), (4, 4), (4, 1), (2, 1), (2, 4), (0, 4)]
    x = pl.x_recortado(u)
    na_reta = sorted(tuple(c for q in s_ for c in q) for s_ in x
                     if all(abs(q[1] - 2 * q[0] / 3) < 1e-9 for q in s_))
    assert na_reta == [pytest.approx((0, 0, 2, 4 / 3)), pytest.approx((4, 8 / 3, 6, 4))]


def test_convexo_fica_como_antes():
    assert pl.x_recortado(QUADRADO) == pl.diagonais_do_vazio(QUADRADO)


def test_classificar_e_ler_o_tipo():
    pisos, tipos = pl.classificar_vazio(QUADRADO, (1, 1), "SHAFT", [(1.5, 1.5), (5, 5)], [(0.5, 0.5, "D.E.")])
    assert pisos == [(5.0, 5.0)] and tipos == [(1.0, 1.0, "SHAFT")]          # o que havia dentro sai
    assert pl.tipo_do_vazio(QUADRADO, pisos, tipos) == "SHAFT"
    pisos, tipos = pl.classificar_vazio(QUADRADO, (1, 1), pl.NAO_E_VAZIO, pisos, tipos)
    assert pisos == [(5.0, 5.0), (1.0, 1.0)] and tipos == []
    assert pl.tipo_do_vazio(QUADRADO, pisos, tipos) == pl.NAO_E_VAZIO
    assert pl.classificar_vazio(QUADRADO, (1, 1), "", pisos, tipos) == ([(5.0, 5.0)], [])
    assert pl.tipo_do_vazio(QUADRADO, [[5, 5]], [[1, 1, "D.V."]]) == "D.V."      # como volta do arquivo (listas)


def test_nome_em_duas_linhas_e_x_interrompido_no_quadro():
    assert pl.linhas_do_nome("Fosso do elevador") == ["FOSSO DO", "ELEVADOR"]
    assert pl.linhas_do_nome("D.E.") == ["D.E."]
    # quadrado 2 × 2, quadro (0,7; 0,8)-(1,3; 1,2): a diagonal y = x entra em x = 0,8 e sai em x = 1,2
    x = pl.x_fora_do_quadro(pl.diagonais_do_vazio(QUADRADO), (0.7, 0.8, 1.3, 1.2))
    assert sorted(x) == sorted([((0, 0), (0.8, 0.8)), ((1.2, 1.2), (2, 2)), ((2, 0), (1.2, 0.8)),
                                ((0.8, 1.2), (0, 2))])


def _abrir_vazio(planta, tipo_pav):
    """Tira a primeira laje do Tipo do exemplo: o painel dela vira vazio."""
    laje = sorted(tipo_pav.lajes, key=lambda lj: lj.nome)[0]
    tipo_pav.lajes.remove(laje)
    planta.redesenhar()
    contorno = next(c for c in pl.vazios(planta.figuras) if pl._dentro(pl.centro_do_vazio(laje.contorno), c))
    return contorno


def test_comando_tipo_do_vazio_na_planta_e_na_emissao(janela_planta, monkeypatch):
    janela, planta, _ed, tipo = janela_planta
    contorno = _abrir_vazio(planta, tipo)
    centro = pl.centro_do_vazio(contorno)
    monkeypatch.setattr(janela, "_escolher_tipo_vazio", lambda atual: "FOSSO DO ELEVADOR")
    janela.registro.executar("lajes.tipo_vazio")
    assert planta.comando == "tipo_vazio"
    assert janela.classificar_vazio(planta, centro)
    assert pl.tipo_do_vazio(contorno, tipo.pisos_sobre_solo, tipo.tipos_vazios) == "FOSSO DO ELEVADOR"
    nomes = [i.text() for i in planta.cena.items() if i.data(1) == "vazio_nome" and hasattr(i, "text")]
    assert sorted(nomes) == ["ELEVADOR", "FOSSO DO"]
    # «Não é vazio»: no modelador o X fica (com o aviso); na emissão some
    monkeypatch.setattr(janela, "_escolher_tipo_vazio", lambda atual: pl.NAO_E_VAZIO)
    assert janela.classificar_vazio(planta, centro)
    assert tipo.tipos_vazios == [] and len(tipo.pisos_sobre_solo) == 1
    assert [i for i in planta.cena.items() if i.data(1) == "vazio"]
    planta.na_emissao = True
    planta.redesenhar()
    x_dentro = [i for i in planta.cena.items() if i.data(1) == "vazio"
                and pl._dentro((i.sceneBoundingRect().center().x(), i.sceneBoundingRect().center().y()), contorno)]
    assert x_dentro == []
    planta.na_emissao = False
    janela.pilha_desfazer.undo()                                   # Ctrl+Z volta ao FOSSO DO ELEVADOR
    assert pl.tipo_do_vazio(contorno, tipo.pisos_sobre_solo, tipo.tipos_vazios) == "FOSSO DO ELEVADOR"


def test_clique_fora_de_vazio_avisa(janela_planta, monkeypatch):
    janela, planta, _ed, tipo = janela_planta
    monkeypatch.setattr(janela, "_escolher_tipo_vazio", lambda atual: pytest.fail("não devia perguntar"))
    laje = tipo.lajes[0]
    assert not janela.classificar_vazio(planta, pl.centro_do_vazio(laje.contorno))
    assert "clique dentro de um vazio" in janela.statusBar().currentMessage()
