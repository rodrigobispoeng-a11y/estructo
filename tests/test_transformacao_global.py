"""J.19c (pedido de 11/11/2026 20h52, decisão das 20h58): coordenada interna e origem compartilhada.

Oráculos à mão com c = O + R(θ)·i, R(θ) = [[cos θ, −sen θ], [sen θ, cos θ]]."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import coordenadas as co


def test_referencial_ida_e_volta():
    # O = (100; 50), θ = 90°: i = (1; 0) → R·i = (0; 1) → c = (100; 51); i = (0; 2) → R·i = (−2; 0) → c = (98; 50)
    r = co.Referencial(100.0, 50.0, math.pi / 2)
    assert r.compartilhada((1.0, 0.0)) == pytest.approx((100.0, 51.0))
    assert r.compartilhada((0.0, 2.0)) == pytest.approx((98.0, 50.0))
    assert r.interna((98.0, 50.0)) == pytest.approx((0.0, 2.0))
    assert co.Referencial().identidade and not r.identidade


def test_ponto_conhecido():
    # i = (3; 4) está em c = (1003; 2004) na arquitetura, sem rotação → O = (1000; 2000)
    r = co.por_ponto((3.0, 4.0), (1003.0, 2004.0))
    assert (r.x0, r.y0, r.rotacao) == pytest.approx((1000.0, 2000.0, 0.0))
    # com θ = 90°: R·i = (−4; 3) → O = (1003 + 4; 2004 − 3) = (1007; 2001)
    r = co.por_ponto((3.0, 4.0), (1003.0, 2004.0), math.pi / 2)
    assert (r.x0, r.y0) == pytest.approx((1007.0, 2001.0))
    assert r.compartilhada((3.0, 4.0)) == pytest.approx((1003.0, 2004.0))
    with pytest.raises(ValueError):
        co.por_ponto((0.0, 0.0), (float("nan"), 0.0))


def test_dois_pontos_dao_a_rotacao():
    # 1→2 é +X no modelo e +Y na arquitetura: θ = 90°; o ponto 1 vai para (500; 500), então O = (500; 500)
    r = co.por_dois_pontos((0.0, 0.0), (500.0, 500.0), (10.0, 0.0), (500.0, 510.0))
    assert (r.x0, r.y0, r.rotacao) == pytest.approx((500.0, 500.0, math.pi / 2))
    with pytest.raises(ValueError):
        co.por_dois_pontos((0.0, 0.0), (1.0, 1.0), (0.0, 0.0), (2.0, 2.0))


def test_projeto_guarda_valida_e_grava(tmp_path):
    from estructo.modelo import Obra, Projeto, validar
    from estructo.modelo.arquivo import abrir, salvar
    p = Projeto(obra=Obra("X", autores=["A"]), origem_x=1000.0, origem_y=2000.0, rotacao_origem=0.25)
    assert co.do_projeto(p) == co.Referencial(1000.0, 2000.0, 0.25)
    p.rotacao_origem = float("nan")
    assert any(e.caminho == "rotacao_origem" for e in validar(p))
    p.rotacao_origem = 0.25
    lido = abrir(salvar(p, tmp_path / "o.estr"))
    assert (lido.origem_x, lido.origem_y, lido.rotacao_origem) == (1000.0, 2000.0, 0.25)


def test_botao_transformacao_global_e_ponto_conhecido(qtbot, monkeypatch):
    from estructo_ui.janelas.transformacao_global import PEDIR_PONTO
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    respostas = []

    def caixa(j):
        acao = respostas.pop(0)
        return acao(j)
    monkeypatch.setattr(janela, "abrir_janela_transformacao", caixa)

    def digitar(x, y, r=0.0):
        def f(j):
            j.x.definir_valor(x)
            j.y.definir_valor(y)
            j.rotacao.definir_valor(r)
            return 1
        return f
    # 1) digitar a origem
    respostas.append(digitar(10.0, 20.0))
    assert janela.registro.executar("modelo.transformacao_global") is not False
    assert (janela.projeto.origem_x, janela.projeto.origem_y) == (10.0, 20.0)
    assert planta.referencial == co.Referencial(10.0, 20.0, 0.0)
    janela.pilha_configuracoes.undo()                                   # Ctrl+Z das configurações
    assert janela.projeto.origem_x == 0.0 and planta.referencial.identidade
    # 2) ponto conhecido: clicar (3; 4) e dizer que na arquitetura ele é (1003; 2004)
    respostas += [lambda j: PEDIR_PONTO, digitar(1003.0, 2004.0)]
    janela.transformacao_global()
    assert planta.comando == "origem"
    planta.ponto_escolhido((3.0, 4.0))
    assert planta.comando is None                                       # concluído: volta ao Selecionar
    assert (janela.projeto.origem_x, janela.projeto.origem_y) == pytest.approx((1000.0, 2000.0))
    # 3) barra de estado na compartilhada: o cursor em (3; 4) mostra 1003 e 2004 (em cm na tela: 100300 e 200400)
    janela.botao_compartilhada.setChecked(True)
    assert planta.coordenadas_compartilhadas
    planta.ponto_cursor = (3.0, 4.0)
    planta._atualizar_marcador()
    texto = janela.coordenadas.text()
    assert "compartilhada" in texto and "100300" in texto.replace(".", "").replace(",", "")
    # #x;y absoluta lida na compartilhada: #100300;200400 (cm) é o ponto interno (3; 4)
    janela.registro.executar("desenho.linha")
    assert planta.digitar("#100300;200400")
    assert planta.cliques_forma[0] == pytest.approx((3.0, 4.0))
    planta.cancelar()
    # revisor J.19c: x;y sem ponto base também é absoluto, na compartilhada
    janela.registro.executar("desenho.linha")
    assert planta.digitar("100300;200400")
    assert planta.cliques_forma[0] == pytest.approx((3.0, 4.0))
    planta.cancelar()
    # com rotação de 90°: o deslocamento @100;0 (1 m no X da arquitetura) é, no modelo, R(−90°)·(1; 0) = (0; −1);
    # da base (3; 4) vai a (3; 3). O polar 100<0 dá o mesmo ponto.
    janela.definir_origem_compartilhada(co.Referencial(1000.0, 2000.0, math.pi / 2))
    for texto in ("@100;0", "100<0"):
        janela.registro.executar("desenho.linha")
        planta.ponto_escolhido((3.0, 4.0))
        planta.ponto_cursor = (3.0, 4.0)
        assert planta.digitar(texto)
        fim = planta.linhas_temporarias[-1][1] if planta.linhas_temporarias else planta.cliques_forma[-1]
        assert fim == pytest.approx((3.0, 3.0)), texto
        planta.cancelar()
    janela.botao_compartilhada.setChecked(False)
    planta._atualizar_marcador()
    assert "compartilhada" not in janela.coordenadas.text()


# ---- J.19d: mover/girar o modelo inteiro ----------------------------------------------------------------------------

def test_transformar_edificio_desloca_e_gira_tudo():
    from estructo.modelo import comandos as cm
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pil = {p.id: (p.x, p.y, p.angulo) for p in ed.pilares}
    vigas = {v.id: list(v.pontos) for pav in ed.pavimentos for v in pav.vigas}
    with pytest.raises(cm.ComandoRecusado):
        cm.transformar_edificio(ed, 0.0, 0.0, 0.0)
    # só deslocamento (10; −5)
    cm.aplicar(ed, cm.transformar_edificio(ed, 10.0, -5.0))
    assert all((p.x, p.y) == pytest.approx((pil[p.id][0] + 10, pil[p.id][1] - 5)) for p in ed.pilares)
    v = next(v for pav in ed.pavimentos for v in pav.vigas)
    assert v.pontos == [pytest.approx((x + 10, y - 5)) for x, y in vigas[v.id]]
    # 90° em volta de (10; −5) e de volta (−10; 5): o ponto (x; y) original vai a (−y; x) (rotação na origem);
    # o ângulo do pilar soma 90°
    cm.aplicar(ed, cm.transformar_edificio(ed, -10.0, 5.0, math.pi / 2, (10.0, -5.0)))
    for p in ed.pilares:
        x, y, a = pil[p.id]
        assert (p.x, p.y) == pytest.approx((-y, x), abs=1e-9)
        assert math.isclose((p.angulo - a) % (2 * math.pi), math.pi / 2, abs_tol=1e-9)
    assert v.pontos == [pytest.approx((-y, x), abs=1e-9) for x, y in vigas[v.id]]


def test_transformar_leva_as_excecoes_de_geometria():
    from estructo.modelo import comandos as cm
    from estructo.modelo import pavimento_tipo as pt
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.repeticoes > 1)
    v = tipo.vigas[0]
    novos = [(x, y + 0.5) for x, y in v.pontos]
    cm.aplicar(ed, pt.alterar_ocorrencia(ed, v.id, tipo.id, 2, pontos=novos, h=0.7))
    cm.aplicar(ed, cm.transformar_edificio(ed, 3.0, 4.0))
    k = pt.chave(tipo.id, 2)
    assert v.excecoes[k]["pontos"] == [pytest.approx((x + 3, y + 4)) for x, y in novos]
    assert v.excecoes[k]["h"] == 0.7


def test_botao_mover_modelo_com_cortes_e_desfazer(qtbot, monkeypatch):
    from estructo.modelo import CortePlanta
    from estructo_ui.janelas.transformacao_global import MOVER_MODELO
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    tipo.cortes = [CortePlanta("A", (0.0, 0.0), (2.0, 0.0))]
    p0 = (ed.pilares[0].x, ed.pilares[0].y)
    respostas = [lambda j: MOVER_MODELO]

    def mover(j):
        j.dx.definir_valor(1.0)
        j.dy.definir_valor(2.0)
        return 1
    respostas.append(mover)
    monkeypatch.setattr(janela, "abrir_janela_transformacao", lambda j: respostas.pop(0)(j))
    assert janela.transformacao_global()
    assert (ed.pilares[0].x, ed.pilares[0].y) == pytest.approx((p0[0] + 1, p0[1] + 2))
    assert tipo.cortes[0].a == pytest.approx((1.0, 2.0)) and tipo.cortes[0].b == pytest.approx((3.0, 2.0))
    janela.pilha_desfazer.undo()                                       # uma ação só
    assert (ed.pilares[0].x, ed.pilares[0].y) == pytest.approx(p0)
    assert tipo.cortes[0].a == pytest.approx((0.0, 0.0))
