"""P.3h: a janela do detalhe do elemento (documento do projeto) com as barras de edição do editor de detalhe típico.

Edita o detalhe gerado com as mesmas ferramentas (desenho, ferros, níveis), desfazer, conferência refeita a cada
mudança; OK grava objetos e níveis por um comando de domínio que passa o detalhe para «editado» (ciclo da 11.3)."""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dc
from estructo.desenho import verificacao as vf
from estructo.desenho.ferro_desenho import Ferro
from tests.test_detalhes_arvore_p7i import _com_detalhes


def _doc():
    doc = dc.DocumentoDesenho(tipo="armadura_fundacao", nome="S9")
    doc.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.05), (2.0, 0.05)], bitola=10.0, marca=1)))
    return doc


def _janela(qtbot, doc):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    return j


def test_barras_de_edicao_na_janela_do_elemento(qtbot):
    j = _janela(qtbot, _doc())
    for nome in ("Linha", "Mover", "Ferro reto", "Estribo", "Grampo", "Tabela de ferros"):
        assert nome in j.botoes
    assert j.botao_verificar.text() == "Salvar e verificar" and j.botao_3d.text() == "Ferros em 3D"
    assert j.nivel.count() == len(j.vista.doc.niveis) and j.botao_selecionar.isChecked()
    assert j.titulo_conferencia.text().startswith("Conferência")


def test_desenhar_ferro_desfazer_e_campos_para_gravar(qtbot):
    doc = _doc()
    j = _janela(qtbot, doc)
    assert not j.alterado() and j.campos_alterados() == {}
    assert j.usar("Ferro reto")
    j.vista.clicar_ponto((0.0, 0.40))
    j.vista.clicar_ponto((1.5, 0.40))
    ferros = [o for o in j.vista.doc.objetos if o.ferro is not None]
    assert len(ferros) == 2 and len(doc.objetos) == 1                   # edita a cópia; o original fica
    assert set(j.campos_alterados()) == {"objetos"}
    j.vista.desfazer()
    assert not j.alterado()
    # nível novo pelo comando do documento: entra nos campos a gravar
    j.perguntar_texto = lambda *_a, **_k: "Ferros extra"
    assert j.novo_nivel()
    assert set(j.campos_alterados()) == {"niveis"}
    assert any(n.nome == "Ferros extra" for n in j.campos_alterados()["niveis"])


def test_cancelar_com_mudanca_pergunta(qtbot):
    j = _janela(qtbot, _doc())
    j.show()
    assert j.usar("Ferro reto")
    j.vista.clicar_ponto((0.0, 0.40))
    j.vista.clicar_ponto((1.0, 0.40))
    perguntas = []
    j.confirmar = lambda texto: perguntas.append(texto) or False
    j.reject()
    assert perguntas and j.isVisible()                                   # recusou descartar: continua aberta
    j.confirmar = lambda texto: True
    j.reject()
    assert not j.isVisible()


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_ok_grava_objetos_e_niveis_e_marca_editado(janela, qtbot, monkeypatch):
    from estructo_ui.folha import editor_documento as ed_doc
    projeto, e, s1 = _com_detalhes()
    janela.definir_projeto(projeto)
    real = ed_doc.JanelaDocumentoProjeto

    class Editada(real):
        def exec(self):
            self.usar("Ferro reto")
            self.vista.clicar_ponto((0.0, 0.40))
            self.vista.clicar_ponto((1.5, 0.40))
            self.perguntar_texto = lambda *_a, **_k: "Ferros extra"
            self.novo_nivel()
            self.vista.ativar_selecionar()
            return 1
    monkeypatch.setattr(ed_doc, "JanelaDocumentoProjeto", Editada)
    antes = len(s1.objetos)
    assert s1.verificacao == vf.GERADA
    janela.abrir_documento_do_projeto(e, s1.id)
    assert len(s1.objetos) == antes + 1 and any(n.nome == "Ferros extra" for n in s1.niveis)
    assert s1.verificacao == vf.estado_apos_edicao(vf.GERADA) != vf.GERADA
    janela.pilha_desfazer.undo()                                        # um comando só desfaz tudo
    assert len(s1.objetos) == antes and not any(n.nome == "Ferros extra" for n in s1.niveis)


# --- P.3i (D-390): ampliação da vista na conferência ------------------------------------------------------------
def test_esquematico_nao_mede_o_c():
    from estructo.desenho.relacao_ferros import conferir
    d = dc.DocumentoDesenho(tipo="armadura_pilar", nome="P")
    d.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=1,
                                                  comprimento_cm=100, esquematico=True)))
    assert [a for a in conferir(d) if a.codigo == "COMPRIMENTO-DECLARADO"] == []


def test_conferencia_divide_pela_ampliacao_da_vista():
    """Cálculo manual: ferro reto desenhado de (0; 0) a (2,00; 0) m = 200 cm de eixo. Numa vista ampliada 2× (1:25
    dentro de 1:50) o real é 200 / 2 = 100 cm, que confere com C = 100; sem a ampliação, 200 ≠ 100 é acusado."""
    from estructo.desenho.relacao_ferros import conferir

    def doc(ampliacao):
        d = dc.DocumentoDesenho(tipo="armadura_pilar", nome="P")
        d.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=1,
                                                      comprimento_cm=100, ampliacao=ampliacao)))
        return d
    assert [a.codigo for a in conferir(doc(1.0)) if a.codigo == "COMPRIMENTO-DECLARADO"] == ["COMPRIMENTO-DECLARADO"]
    assert [a for a in conferir(doc(2.0)) if a.codigo == "COMPRIMENTO-DECLARADO"] == []


def test_ampliacao_invalida_e_lida_do_arquivo():
    from estructo.desenho import ferro_desenho as fdz
    assert any("ampliação" in e for e in fdz.validar_ferro(Ferro(pontos=[(0, 0), (1, 0)], ampliacao=0)))
    f = fdz.de_dict({"pontos": [[0, 0], [1, 0]], "ampliacao": 2.0})
    assert f.ampliacao == 2.0 and fdz.de_dict({"pontos": [[0, 0], [1, 0]]}).ampliacao == 1.0


def test_pilar_sem_aviso_de_comprimento_no_croqui():
    """O estribo do pilar (1:25 em 1:50) não acusa mais o C declarado (o caso da captura da P.3h): o rebatido e o grampo
    (forma do modelo da prancha 011, só desenho) não são medidos; a ampliação 2 fica gravada para a edição."""
    from estructo.aplicacoes import pilar_desenho as pdz
    from estructo.desenho.relacao_ferros import conferir
    from estructo.pilares import armacao as arp
    ls = [arp.LanceArmacao("TER", 0.0, 3.35, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          arp.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          arp.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          arp.LanceArmacao("COB3", 8.40, 11.40, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
    arm = arp.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    doc = pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025, embutimento_arranque=0.35,
                        arranjos=[(2, 2), (2, 2), (2, 2), (2, 4)])
    croquis = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo in ("estribo", "grampo")]
    assert croquis and all(f.ampliacao == pdz.K_SECAO for f in croquis)
    # o estribo rebatido e o grampo têm a forma do modelo da prancha 011 (só desenho): esquemáticos
    assert all(f.esquematico for f in croquis)
    assert [a.mensagem for a in conferir(doc) if a.codigo == "COMPRIMENTO-DECLARADO"] == []


def test_c_pela_convencao_divide_pela_ampliacao():
    """Cálculo manual: ferro reto desenhado de 0 a 3,00 m numa vista ampliada 2× → eixo real 150 cm; reto, as externas
    são o próprio eixo: C = 150 (sem a ampliação seria 300)."""
    from estructo.desenho import ferro_desenho as fdz
    f = Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], bitola=10.0, marca=1, ampliacao=2.0)
    assert fdz.comprimento_cm(f) == 150
    assert fdz.comprimento_cm(Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], bitola=10.0, marca=1)) == 300


def test_editar_croqui_esquematico_mantem_o_c_da_aplicacao():
    """Mexer no eixo do croqui esquemático não troca o C da aplicação pelo do desenho; outra bitola é recusada. No
    ferro comum (não esquemático) o eixo editado tira o C declarado (P.6c5c, como antes)."""
    from estructo.desenho import comandos_documento as cd

    def doc(esq):
        d = dc.DocumentoDesenho(tipo="armadura_pilar", nome="P")
        d.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=1,
                                                      comprimento_cm=100, ampliacao=2.0, esquematico=esq)))
        return d
    from estructo.desenho import ferro_desenho as fdz
    d = doc(True)
    oid = d.objetos[0].id
    cd.aplicar(d, cd.editar_ferro(d, oid, pontos=[(0.0, 0.0), (2.2, 0.0)]))
    f = d.objetos[0].ferro
    assert f.pontos[-1] == (2.2, 0.0) and f.comprimento_cm == 100 and fdz.comprimento_cm(f) == 100
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferro(d, oid, bitola=12.5)
    d = doc(False)
    cd.aplicar(d, cd.editar_ferro(d, d.objetos[0].id, pontos=[(0.0, 0.0), (2.2, 0.0)]))
    f = d.objetos[0].ferro
    assert f.comprimento_cm is None and fdz.comprimento_cm(f) == 110      # 220 cm desenhados / 2
