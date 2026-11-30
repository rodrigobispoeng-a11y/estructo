"""Furo inserido no editor de armaduras da viga (pedido do Eng. Rodrigo, 22/11/2026): o retângulo desenhado na elevação
vira um furo da viga, que entra no cálculo; o editor pergunta se o furo também vai para a planta do modelador.

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m). Na elevação x é a posição ao longo do eixo e o topo da viga está
em `elevacao_topo`. À mão: retângulo de (2,00; topo − 0,35) a (2,20; topo − 0,15) → centro 2,10 m, 20 × 20 cm, topo do
furo 0,15 m abaixo do topo da viga (referência Topo, H = 15)."""
from __future__ import annotations

import pytest

from estructo.aplicacoes.viga_desenho import furo_do_retangulo
from estructo.modelo import elementos as el

from test_fatia_viga_grelha import caso


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _detalhe(janela):
    proj, ed, ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    return proj, ed, ter, v, next(d for d in ed.documentos if d.tipo == "armadura_viga")


def test_furo_do_retangulo_contra_a_conta_a_mao(janela):
    _, _, ter, v, doc = _detalhe(janela)
    topo = doc.aplicacao["elevacao_topo"]
    f = furo_do_retangulo(doc, v, [], (2.20, topo - 0.15), (2.00, topo - 0.35))
    assert (f.nome, f.viga_id, f.formato, f.referencia) == ("F1", v.id, "Retangular", "Topo")
    assert (f.posicao, f.largura, f.altura, f.distancia) == pytest.approx((2.10, 0.20, 0.20, 0.15))
    assert furo_do_retangulo(doc, v, [f], (1, topo - 0.1), (1.1, topo - 0.2)).nome == "F2"
    with pytest.raises(ValueError, match="altura da viga"):
        furo_do_retangulo(doc, v, [], (1, topo + 0.05), (1.2, topo - 0.1))
    with pytest.raises(ValueError, match="largura e altura"):
        furo_do_retangulo(doc, v, [], (1, topo - 0.1), (1, topo - 0.2))


@pytest.mark.parametrize("em_planta", [True, False])
def test_editor_pergunta_cria_o_furo_e_refaz(janela, qtbot, em_planta):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, v, doc = _detalhe(janela)
    topo = doc.aplicacao["elevacao_topo"]
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert "Furo na viga" in ed_j.botoes                    # grupo «Viga» da ribbon: Inserir furo
    perguntas = []
    ed_j.perguntar_sim_nao = lambda t, texto: perguntas.append(texto) or em_planta
    assert ed_j.furo_desenhado((2.00, topo - 0.35), (2.20, topo - 0.15))
    assert "planta do modelador" in perguntas[0]
    furo, pav_id = ed_j.furo_pedido
    assert pav_id == ter.id and furo.em_planta is em_planta and ed_j.result() == ed_j.DialogCode.Accepted
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_furo_da_viga(ed, doc.id, furo, pav_id)
    assert [f.nome for f in ter.furos_viga] == ["F1"] and ter.furos_viga[0].viga_id == v.id


def test_furo_fora_da_planta_valida_e_e_desfeito(janela):
    f = el.FuroViga(viga_id="v", em_planta=False)
    assert f.em_planta is False
    _, ed, ter, v, doc = _detalhe(janela)
    janela.confirmar_detalhar = lambda texto: True
    topo = doc.aplicacao["elevacao_topo"]
    furo = furo_do_retangulo(doc, v, [], (2.0, topo - 0.35), (2.2, topo - 0.15))
    furo.em_planta = False
    assert janela.aplicar_furo_da_viga(ed, doc.id, furo, ter.id)
    janela.pilha_desfazer.undo()     # desfaz o refazer do detalhe
    janela.pilha_desfazer.undo()     # desfaz o furo
    assert ter.furos_viga == []


def test_furo_nao_corta_a_armadura_longitudinal(janela):
    """1ª camada de cima: c + φt + φ = 3 + 0,5 + 1,6 = 5,1 cm da face. Topo do furo a 5 cm: recusa; a 6 cm: aceita."""
    _, _, ter, v, doc = _detalhe(janela)
    topo = doc.aplicacao["elevacao_topo"]
    with pytest.raises(ValueError, match="corta a armadura longitudinal superior"):
        furo_do_retangulo(doc, v, [], (2.0, topo - 0.05), (2.2, topo - 0.15))
    assert furo_do_retangulo(doc, v, [], (2.0, topo - 0.06), (2.2, topo - 0.16)).distancia == pytest.approx(0.06)


def _com_furo(janela):
    proj, ed, ter, v, doc = _detalhe(janela)
    topo = doc.aplicacao["elevacao_topo"]
    furo = furo_do_retangulo(doc, v, [], (2.0, topo - 0.35), (2.2, topo - 0.15))
    janela.confirmar_detalhar = lambda texto: True
    avisos = []
    janela.avisar_furo = lambda titulo, linhas: avisos.append((titulo, list(linhas)))
    assert janela.aplicar_furo_da_viga(ed, doc.id, furo, ter.id)
    return proj, ed, ter, v, doc, furo, avisos


def test_verificar_furo_pela_secao_remanescente(janela, qtbot):
    """Furo 20 × 20 a 15 cm do topo na viga de 50: b) 20 > mín(12; 50/3) = 12 cm, não dispensa (13.2.5.1); banzos
    à mão: hs = 15, hi = 50 − 15 − 20 = 15 cm, z = 50 − 15/2 − 15/2 = 35 cm."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, v, doc, furo, avisos = _com_furo(janela)
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert {"Editar furo", "Verificar furo"} <= set(ed_j.botoes)
    mostrado = []
    ed_j.mostrar_verificacao_furo = lambda titulo, atende, linhas: mostrado.append((atende, linhas))
    ed_j.usar("Verificar furo")
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.vista.clicar_ponto((2.1, topo - 0.25))
    ((atende, linhas),) = mostrado
    texto = "\n".join(linhas)
    assert "✗ b) dimensão (retangular)" in texto and "20,0 ≤ 12,0 cm" in texto
    assert "Banzos: superior 15,0 cm, inferior 15,0 cm, braço z = 35,0 cm" in texto
    assert ("ATENDE aos esforços" in texto) and atende == ("NÃO ATENDE" not in texto)
    assert bool(avisos) == (not atende)                  # inadequado: aviso na inserção


def test_editar_furo_muda_e_refaz(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, v, doc, furo, avisos = _com_furo(janela)
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    campos = {"formato": "Circular", "posicao": 1.5, "largura": 0.10, "altura": 0.10, "referencia": "Base",
              "distancia": 0.20}
    ed_j.perguntar_furo = lambda f: campos
    ed_j.usar("Editar furo")
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.vista.clicar_ponto((1.0, topo - 0.25))          # fora do furo: nada
    assert ed_j.furo_editado_pedido is None and "Clique dentro" in ed_j.mensagem.text()
    ed_j.vista.clicar_ponto((2.15, topo - 0.2))
    assert ed_j.furo_editado_pedido == (furo.id, campos)
    assert janela.alterar_furo_da_viga(ed, doc.id, *ed_j.furo_editado_pedido)
    f = ter.furos_viga[0]
    assert (f.formato, f.posicao, f.largura, f.referencia, f.distancia) == ("Circular", 1.5, 0.10, "Base", 0.20)
    assert f.profundidade_topo(v.h) == pytest.approx(0.5 - 0.20 - 0.10)
