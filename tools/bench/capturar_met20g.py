"""MET.20g: capturas do lançamento por nós e barras em 3D: um galpão só de barras, do primeiro pórtico às cargas e ao aproveitamento.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20g.py <pasta de saída>"""
import os
import sys


def vazio():
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import pre_moldado as pm
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 6.0, 6.0, "Cobertura")
    e = Edificio("Galpão", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    e.vento.v0 = 35.0
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e]), e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    projeto, ed = vazio()
    j.definir_projeto(projeto)

    def girar(n=20):
        for _ in range(n):
            app.processEvents()

    def foto(w, nome):
        girar()
        w.grab().save(os.path.join(saida, nome))
        print(nome)
    w = j.abrir_nos_e_barras()
    w.resize(1500, 880)
    foto(w, "MET.20g-0-vazio.png")
    w.campos["modo"].definir_valor(av.SO_BARRA)

    def perfil(nome, funcao="Barra", extremos=0):
        w.campos["familia"].definir_valor(w_familia(nome))
        w.campos["perfil"].trocar_opcoes([(n, n) for n in ba.da_familia(w_familia(nome))], nome)
        w.campos["funcao"].definir_valor(funcao)
        w.campos["extremos"].definir_valor(extremos)
    from estructo.modelo import barras_de_aco as ba
    w_familia = ba.familia_de

    def digitar(*textos):
        for t in textos:
            w.coordenada.setText(t)
            w._ponto_digitado()
            girar(3)
        w._esc()
    perfil("W 310 × 52,0")
    digitar("0;0;0", "@0;0;6")
    digitar("0;12;0", "@0;0;6")
    perfil("W 310 × 38,7", "Viga de cobertura")
    digitar("0;0;6", "0;6;7,2", "0;12;6")
    w.quadro_3d.enquadrar()
    girar()
    # o traço no meio: do topo do pilar, preso ao eixo X
    w.usar(qd.BARRA)
    perfil("W 200 × 26,6")
    w.quadro_3d.marcar((0.0, 0.0, 6.0))
    w.quadro_3d.camera.aproximar((750, 400), 0.75)
    q = w.quadro_3d.camera.na_tela((4.5, 0.0, 6.0))
    w.quadro_3d.apontar(QPointF(*q), Qt.KeyboardModifier.NoModifier)
    foto(w, "MET.20g-1-lancar.png")
    w._esc()
    w.usar(qd.SELECIONAR)
    w._janela_escolheu([b.id for b in ed.barras_metalicas], [], False)
    w.painel_nos.vezes.setValue(3)
    w.quadro_3d.enquadrar()
    girar()
    w.quadro_3d.camera.aproximar((750, 400), 0.5)
    foto(w, "MET.20g-2-copiar.png")
    assert w.copiar_escolhidas(), w.statusBar().currentMessage()
    girar()
    perfil("TC 88,90 × 3,00", "Contraventamento", 1)
    for y in (0.0, 12.0):
        w.usar(qd.BARRA)
        digitar(f"0;{int(y)};0", f"6;{int(y)};6")
        digitar(f"6;{int(y)};0", f"0;{int(y)};6")
        digitar(f"12;{int(y)};0", f"18;{int(y)};6")
        digitar(f"18;{int(y)};0", f"12;{int(y)};6")
    for a, b in (("0;0;6", "6;6;7,2"), ("6;0;6", "0;6;7,2"), ("0;12;6", "6;6;7,2"), ("6;12;6", "0;6;7,2")):
        digitar(a, b)
    print(len(ed.barras_metalicas), w.statusBar().currentMessage())
    w.usar(qd.SELECIONAR)
    w.executor(nm.definir(ed, [n.ponto for n in nm.nos(ed) if n.ponto[2] == 7.2], nm.AUTOMATICO,
                          cargas=[nm.CargaNoNo("Permanente", fz=15.0), nm.CargaNoNo("Variável", fz=20.0)]))
    w.executor(nm.definir(ed, [n.ponto for n in nm.nos(ed) if n.ponto[2] == 0.0 and n.ponto[1] == 0.0], nm.ARTICULADO))
    girar()
    w._nos_escolhidos([(6.0, 6.0, 7.2)], False)
    w.quadro_3d.enquadrar()
    foto(w, "MET.20g-3-no.png")
    w._nos_escolhidos([(0.0, 0.0, 0.0)], False)
    w.quadro_3d.camera.escala *= 2.2
    w.quadro_3d.camera.alvo = (0.0, 1.0, 2.6)
    foto(w, "MET.20g-4-apoio.png")
    # os rótulos conforme o zoom: de longe somem, perto do limite só os que não se sobrepõem
    w._nos_escolhidos([], False)
    w.usar(qd.SELECIONAR)
    w.quadro_3d.enquadrar()
    w.quadro_3d.grab()
    cheia = w.quadro_3d.camera.escala
    for nome, k in (("5-longe", 0.25), ("6-meio", 0.6)):
        w.quadro_3d.camera.escala = cheia * k
        foto(w, f"MET.20g-{nome}.png")
