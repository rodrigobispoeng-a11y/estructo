"""JA.13 (20/12/2026, OBRA-7): rolar a Central de critérios travava até ~0,25 s por volta. Duas causas medidas:
o QLabel com quebra de linha refaz o texto a cada `heightForWidth` (inserir um cartão com 680 linhas montadas: 81 ms,
2 ms sem a quebra) e um cartão grande inteiro entrava numa volta só (~150 ms). Oráculos:
- `RotuloQuebrado` dá a mesma altura do QLabel em toda largura, também depois de trocar o texto;
- montado em partes de 10 linhas, cada cartão fica com as mesmas linhas, na mesma ordem e com o mesmo título da
  montagem inteira."""
from PySide6.QtWidgets import QApplication, QLabel

from estructo.modelo import Edificio, Obra, Pavimento, Projeto


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e])


def test_rotulo_quebrado_tem_a_altura_do_qlabel(qtbot):
    from estructo_ui.janelas.criterios_cartoes import RotuloQuebrado
    texto = "Cobrimento nominal das armaduras das vigas em contato com o solo, por classe de agressividade (cm)"
    r, q = RotuloQuebrado(texto), QLabel(texto)
    q.setWordWrap(True)
    for w in (r, q):
        qtbot.addWidget(w)
    for largura in (60, 120, 240, 120, 60, 480):
        assert r.heightForWidth(largura) == q.heightForWidth(largura)
    r.setText("curto")
    q.setText("curto")
    assert r.heightForWidth(60) == q.heightForWidth(60)


def test_cartoes_montados_em_partes_iguais_aos_inteiros(qtbot):
    from PySide6.QtWidgets import QFrame

    from estructo_ui.janelas import criterios_cartoes as cc
    from estructo_ui.janelas.criterios import JanelaCriterios
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    painel = j.cartoes
    while painel._pendentes:
        painel._montar_parte(10)
        QApplication.processEvents()

    def cartoes(p):
        return [(c.findChild(QLabel, "tituloCartaoCriterios").text(),
                 [lc.objectName() for lc in c.findChildren(cc.LinhaCriterio)])
                for c in p.widget().findChildren(QFrame, "cartaoCriterios")]

    j2 = JanelaCriterios(_projeto())
    qtbot.addWidget(j2)
    j2.cartoes.completar()
    assert cartoes(painel) == cartoes(j2.cartoes)
    assert max(len(linhas) for _, linhas in cartoes(painel)) > 10      # algum cartão saiu em mais de uma parte
