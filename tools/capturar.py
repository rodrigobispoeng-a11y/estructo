"""Captura de telas para docs/capturas/ (modo offscreen, sem abrir janela).

Uso: python tools/capturar.py amostra docs/capturas/B1.png
     python tools/capturar.py principal docs/capturas/B2.png
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def criar(nome: str):
    if nome == "calculadora_furo_viga":          # P.12e2: ESTRUCTO_CASO "duplo" (vizinho e dois sinais) ou "reprova"
        from estructo_ui.janelas.calculadora_furo_viga import CalculadoraFuroViga
        tela = CalculadoraFuroViga()
        caso = os.environ.get("ESTRUCTO_CASO", "")
        if caso == "duplo":
            tela.forma.definir_valor(True)
            tela.tem_vizinho.setChecked(True)
        elif caso == "reprova":
            tela.topo.setValue(2.0)
        tela.calcular()
        return tela
    if nome == "conversor_unidades":             # P.12e3: ESTRUCTO_CASO = índice da grandeza
        from estructo_ui.janelas.conversor_unidades import ConversorUnidades
        tela = ConversorUnidades()
        tela.mostrar(int(os.environ.get("ESTRUCTO_CASO", "2")))
        return tela
    if nome == "pilar_interacao":              # U.12a: superfície e curvas de interação do pilar (dados de exemplo)
        from estructo_ui.pilares.visualizador import exemplo as exemplo_pilar
        tela = exemplo_pilar()
        tela.resize(1500, 900)
        aba = os.environ.get("ESTRUCTO_ABA_PILAR")       # U.12b: "1" seção no ELU, "2" método geral
        if aba:
            tela.abas.setCurrentIndex(int(aba))
        comb = os.environ.get("ESTRUCTO_COMB_PILAR")     # índice da combinação mostrada
        if comb:
            tela.combinacao.setCurrentIndex(int(comb))
        modo = os.environ.get("ESTRUCTO_MODO_3D")        # U.12g: "1" combinação com os planos N-Mx e N-My
        if modo:
            tela.modo_3d.setCurrentIndex(int(modo))
            for k in ("plano_nmx", "plano_nmy"):
                tela.camadas[k].setChecked(modo == "1")
        mapa = os.environ.get("ESTRUCTO_MAPA_PILAR")     # índice do mapa de cores (critério de Pilares)
        if mapa:
            tela.mapa_cores.setCurrentIndex(int(mapa))
        return tela
    if nome == "calculadora_molas":              # P.12e4: ESTRUCTO_CASO = número de estacas do bloco; vazio = sapata
        from estructo_ui.janelas.calculadora_molas import CalculadoraMolas
        tela = CalculadoraMolas()
        if os.environ.get("ESTRUCTO_CASO"):
            tela.tipo.definir_valor("bloco")
            tela.n_estacas.definir_valor(int(os.environ["ESTRUCTO_CASO"]))
            tela._entrada_mudou()
            tela.calcular()
        return tela
    if nome == "calculadora_pilar":             # U.12e: calculadora de pilar isolado (aba Calculadora)
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        for campo, v in (("le_x", 2.8), ("le_y", 2.8), ("n", 1200.0), ("mx_topo", -40.0), ("my_topo", 25.0),
                         ("mx_base", 20.0), ("my_base", -10.0), ("vx", 15.0), ("vy", 40.0)):
            getattr(tela, campo).definir_valor(v)
        tela.recalcular()
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1300")), int(os.environ.get("ESTRUCTO_ALTURA", "800")))
        aba = os.environ.get("ESTRUCTO_ABA_PILAR", "")         # P.12d2: Resumo, secoes, memoria, interacao, erro
        if aba == "secoes":
            tela.abas.setCurrentIndex(1)
            tela.tabela_secoes.selectRow(0)
        elif aba == "memoria":
            tela.abas.setCurrentIndex(2)
        elif aba == "interacao":
            tela.tabela_secoes.selectRow(1)
            tela.abrir_interacao()
        elif aba == "erro":
            tela.n.definir_valor(60_000.0)                    # nenhum arranjo passa: sem resultado, nada antigo
            tela.recalcular()
        return tela
    if nome == "calculadora_pilar_l":           # U.10b2e: pilar em L 60 × 60 com a 2ª ordem pelo método geral
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        for campo, v in (("b", 0.60), ("h", 0.60), ("esp_x", 0.20), ("esp_y", 0.20), ("comprimento", 3.0),
                         ("le_x", 3.0), ("le_y", 3.0), ("n", 1500.0), ("mx_topo", 40.0), ("my_topo", 25.0),
                         ("mx_base", -20.0), ("my_base", 10.0)):
            getattr(tela, campo).definir_valor(v)
        tela.forma.setCurrentIndex(tela.forma.findData("L"))
        tela.resize(1300, 900)
        return tela
    if nome == "calculadora_pilar_u_cortante":  # U.10b2f: U com cortante nas duas direções e torção
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        for campo, v in (("b", 0.60), ("h", 0.50), ("esp_x", 0.15), ("esp_y", 0.20), ("comprimento", 3.0),
                         ("le_x", 3.0), ("le_y", 3.0), ("n", 1500.0), ("mx_topo", 40.0), ("my_topo", 25.0),
                         ("mx_base", -20.0), ("my_base", 10.0), ("vx", 80.0), ("vy", 120.0), ("t", 5.0)):
            getattr(tela, campo).definir_valor(v)
        tela.forma.setCurrentIndex(tela.forma.findData("U"))
        tela.resize(1300, 1000)
        return tela
    if nome == "calculadora_pilar_torcao":      # U.10c2: estribo automático com torção
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        for campo, v in (("le_x", 2.8), ("le_y", 2.8), ("n", 1200.0), ("mx_topo", -40.0), ("my_topo", 25.0),
                         ("mx_base", 20.0), ("my_base", -10.0), ("vx", 15.0), ("vy", 80.0), ("t", 12.0)):
            getattr(tela, campo).definir_valor(v)
        tela.estribo.setCurrentIndex(0)
        tela.recalcular()
        tela.resize(1300, 900)
        return tela
    if nome == "calculadora_pilar_gama_n":      # U.10d: pilar de 15 cm com γn = 1,20
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        for campo, v in (("b", 0.15), ("h", 0.40), ("le_x", 2.8), ("le_y", 2.8), ("n", 400.0), ("mx_topo", -10.0),
                         ("my_topo", 4.0), ("mx_base", 5.0), ("my_base", -2.0), ("vx", 10.0), ("vy", 30.0)):
            getattr(tela, campo).definir_valor(v)
        tela.recalcular()
        tela.resize(1300, 900)
        return tela
    if nome == "calculadora_pilar_mistas":     # U.10b2b: cantos com bitola maior (critério com 1 salto)
        from dataclasses import replace

        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        tela = JanelaCalculadoraPilar(perfil="TQS")
        tela.opcoes = replace(tela.opcoes, saltos_canto=1)
        for campo, v in (("n", 900.0), ("mx_topo", -120.0), ("my_topo", 10.0), ("mx_base", 60.0),
                         ("my_base", -5.0), ("vy", 40.0)):
            getattr(tela, campo).definir_valor(v)
        tela.recalcular()
        tela.resize(1300, 900)
        return tela
    if nome == "secao_obliqua":                 # U.12f1: seção circular 50 cm com 13 φ 20 (calculadora de seção)
        from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
        tela = JanelaSecaoObliqua(perfil="TQS")
        tela.forma.setCurrentIndex(tela.forma.findData(os.environ.get("ESTRUCTO_FORMA_SECAO", "circular")))
        tela.diametro.definir_valor(0.50)
        tela.cobrimento.definir_valor(0.045)
        tela.bitola.setCurrentIndex(tela.bitola.findData(20.0))
        tela.estribo.setCurrentIndex(tela.estribo.findData(6.3))
        tela.nb.setValue(13)
        tela.nsd.definir_valor(1000.0)
        tela.msdx.definir_valor(250.0)
        tela.msdy.definir_valor(80.0)
        forma = tela.forma.currentData()
        if forma in ("L", "U", "vazada"):         # U.10b2c: L 60 × 60, U 80 × 50 e vazada 80 × 60
            b, h, ex, ey = {"L": (0.60, 0.60, 0.20, 0.20), "U": (0.80, 0.50, 0.15, 0.20),
                            "vazada": (0.80, 0.60, 0.20, 0.20)}[forma]
            for c, v in ((tela.b, b), (tela.h, h), (tela.esp_x, ex), (tela.esp_y, ey), (tela.cobrimento, 0.03)):
                c.definir_valor(v)
            tela.bitola.setCurrentIndex(tela.bitola.findData(16.0))
            tela.estribo.setCurrentIndex(tela.estribo.findData(6.3))
            tela.espacamento.setValue(200)
            tela.nsd.definir_valor(2000.0)
            tela.msdx.definir_valor(200.0)
            tela.msdy.definir_valor(120.0)
        tela.recalcular()
        tela.n_serv.definir_valor(700.0)       # U.12f3: esforços de serviço
        tela.mx_serv.definir_valor(170.0)
        tela.my_serv.definir_valor(50.0)
        # U.12f2: "1" diagrama N, M, 1/r; U.12f3: "2" tensões em serviço
        tela.abas.setCurrentIndex(int(os.environ.get("ESTRUCTO_ABA_SECAO", "0")))
        tela.atualizar_interacao()
        tela.resize(1500, 950)
        return tela
    if nome == "calculadora_sapata":            # P.12d4: calculadora de sapata com G e Q de exemplo
        from estructo.fundacoes.blocos.contrato import Esforcos
        from estructo_ui.sapatas.calculadora import CalculadoraSapata
        tela = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0, Mx=20.0), "Q": Esforcos(N=200.0, My=15.0)})
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1600")), int(os.environ.get("ESTRUCTO_ALTURA", "950")))
        tela.calculo.abas.setCurrentIndex(int(os.environ.get("ESTRUCTO_ABA_SAPATA", "0")))
        return tela
    if nome == "calculadora_viga":              # P.12d4: calculadora de viga com Md, Vd e fissuração
        from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
        tela = JanelaCalculadoraViga(perfil="TQS")
        tela.vd.definir_valor(120.0)
        tela.com_fissuracao.setChecked(True)
        tela.recalcular()
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1500")), int(os.environ.get("ESTRUCTO_ALTURA", "900")))
        return tela
    if nome == "alavanca":                      # P.12d4: janela da viga alavanca com o caso inicial
        from estructo_ui.janelas.alavanca import JanelaAlavanca
        tela = JanelaAlavanca()
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1600")), int(os.environ.get("ESTRUCTO_ALTURA", "950")))
        return tela
    if nome == "sapata":                        # P.12d3: janela da sapata (desenho e detalhamento), aba por variável
        from estructo_ui.janelas.sapata import JanelaSapata
        tela = JanelaSapata()
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1600")), int(os.environ.get("ESTRUCTO_ALTURA", "1000")))
        tela.abas.setCurrentIndex(int(os.environ.get("ESTRUCTO_ABA_SAPATA", "0")))
        if os.environ.get("ESTRUCTO_SAPATA_TRAPEZOIDAL"):
            tela.trapezoidal.setChecked(True)
        return tela
    if nome == "bloco":                         # Q.8a: visualizador do bloco isolado com o exemplo de 4 estacas
        from estructo_ui.blocos.visualizador import exemplo
        tela = exemplo()
        tela.resize(1500, 900)
        return tela
    if nome == "calculadora_bloco":             # P.12c: calculadora de bloco isolado (aba Calculadora)
        from estructo_ui.blocos.calculadora import CalculadoraBloco
        tela = CalculadoraBloco()
        tela.resize(int(os.environ.get("ESTRUCTO_LARGURA", "1700")), int(os.environ.get("ESTRUCTO_ALTURA", "950")))
        cena = os.environ.get("ESTRUCTO_CENA_BLOCO", "")    # P.12d1: abas e estados para as capturas
        v = tela.visualizador
        if cena == "bielas":
            v.abas.setCurrentWidget(v.tab_barras)
            k = next(i for i in range(v.tab_barras.rowCount()) if v.tab_barras.item(i, 0).text() == "Tirante")
            v.tab_barras.selectRow(k)
            v.rotulos_todos.setCurrentIndex(1)
        elif cena == "nos":
            v.abas.setCurrentWidget(v.tab_nos)
        elif cena == "avisos":
            v.abas.setCurrentWidget(v.lista_avisos)
        elif cena == "desatualizado":
            tela.altura.setValue(1.30)
        elif cena == "falha":
            tela.tabela.item(0, 0).setText("x")
            tela.calcular()
        elif cena == "secoes_fechadas":
            for s in ("Geometria", "Pilar e materiais"):
                tela.secoes[s].definir_aberta(False)
        return tela
    if nome == "amostra":
        from estructo_ui.amostra_tema import AmostraTema
        return AmostraTema()
    if nome == "principal":
        from estructo_ui.janela_principal import JanelaPrincipal
        return JanelaPrincipal()
    if nome == "etapas":
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.definir_projeto(Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]), edificios=[
            Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                          Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
                                          Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])]))
        janela.barra_topo.pavimento.setCurrentIndex(1)
        janela.trocar_etapa(5)
        return janela
    if nome == "navegador":
        from PySide6.QtCore import QItemSelectionModel
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.definir_projeto(Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]), edificios=[
            Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                          Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
                                          Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])]))
        tipo = janela.pavimentos_do_edificio(janela.nos["Edifícios"].child(0))[1]
        janela.selecionar_na_arvore(tipo.child(0).data())  # Vigas do Tipo
        return janela
    if nome == "detalhar_elementos":             # P.15a: Detalhar elementos no edifício-modelo, pasta Pilares
        from estructo_ui.janela_principal import JanelaPrincipal
        from tools.exemplo_3d import projeto_exemplo
        janela = JanelaPrincipal()
        janela.resize(1600, 900)
        p = projeto_exemplo()
        janela.definir_projeto(p)
        janela.trocar_etapa(6)
        janela.detalhar_elementos(("pilares", "blocos", "sapatas", "escadas"))
        # B2 editado à mão e depois o bloco fica mais alto no modelo: o Detalhar não sobrescreve e marca ⚠
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        e = p.edificios[0]
        b2 = next(d for d in e.documentos if d.nome == "B2")
        janela._executar_dominio(vf.alterar_detalhe(e, b2.id, objetos=b2.objetos[:-1]))
        pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
        bloco = next(x for x in pav.blocos if x.nome == "B2")
        janela._executar_dominio(cm.alterar(e, bloco.id, altura=bloco.altura + 0.30))
        janela.detalhar_elementos(("pilares", "blocos", "sapatas", "escadas"))
        janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
        return janela
    if nome == "colocar_laje_retangulo":         # P.16a: aba «Colocar laje» com os modos ligados; retângulo pela metade
        janela = criar("exemplo_3d")
        e = janela.projeto.edificios[0]
        tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
        combo = janela.barra_topo.pavimento
        combo.setCurrentIndex(combo.findData(tipo.id))
        janela.definir_arranjo("Só planta")
        janela.abrir_editor(janela.vista_principal.alvo)
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        removida = tipo.lajes.pop(0)                 # abre um vazio onde estava a primeira laje
        planta.redesenhar()
        xs, ys = [q[0] for q in removida.contorno], [q[1] for q in removida.contorno]
        janela.registro.executar("colocar.laje.retangulo")
        planta.enquadrar()
        planta.ponto_escolhido((min(xs) + 0.8, min(ys) + 0.8))   # longe das vigas, para o retângulo aparecer
        planta.ponto_cursor = (max(xs) - 0.8, max(ys) - 0.8)
        planta._atualizar_marcador()
        return janela
    if nome == "exemplo_3d":                     # edifício de exemplo para testes à mão (exemplos/)
        from estructo.modelo import arquivo
        from estructo_ui.janela_principal import JanelaPrincipal
        from tools.exemplo_3d import DESTINO
        janela = JanelaPrincipal()
        janela.resize(1600, 900)
        janela.definir_projeto(arquivo.abrir(DESTINO))
        janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
        janela.statusBar().clearMessage()
        return janela
    if nome == "tabelas":                       # J.10: painel Tabelas com o cenário do aceite do G05A, P8 selecionado
        from estructo.modelo import comandos as cm
        from estructo.modelo import pavimento_tipo as pt
        from tools.ensaio_g05a import aceite
        ed = aceite.edificio_inicial()
        janela, _vistas = aceite._janela(ed, 1600, 900)
        tipo = ed.pavimentos[1]
        pilares, vigas, lajes = aceite.elementos_do_tipo(ed)
        for obj in (*pilares, *vigas, *lajes):
            janela._executar_dominio(cm.criar(ed, obj, "" if type(obj).__name__ == "Pilar" else tipo.id))
        aceite._replicar(janela, ed, aceite.REPETICOES_TIPO)
        janela._executar_dominio(pt.alterar_ocorrencia(ed, pilares[7].id, tipo.id, aceite.OCORRENCIA_EDITADA, b=0.30))
        from PySide6.QtCore import Qt
        janela.resizeDocks([janela.painel_tabelas], [230], Qt.Orientation.Vertical)
        from PySide6.QtCore import QCoreApplication
        QCoreApplication.processEvents()
        janela._selecionar_do_3d(frozenset({pilares[7].id}))
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_vazio":                  # J.1e: o Tipo sem a primeira laje mostra o vazio com o X azul
        janela = criar("planta")
        e = janela.projeto.edificios[0]
        tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
        tipo.lajes.pop(0)
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.aplicar()
        return janela
    if nome == "planta_selecao":                # J.1i: caixa de cruzamento (direita → esquerda) em curso
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        from PySide6.QtCore import QPointF
        a = planta.canvas.mapFromScene(7.5, 6.0)
        b = planta.canvas.mapFromScene(3.0, 2.5)
        planta.clique(QPointF(a))
        planta.arrastar_caixa(QPointF(b))
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_chamada":                # J.1j: títulos de pilar e laje movidos pelo grip, com linha de chamada
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        tipo = next(p for p in e.pavimentos if p.id == planta.pavimento_ativo)
        e.pilares[5].deslocamento_titulo = (1.6, -1.2)
        tipo.lajes[0].deslocamento_titulo = (0.4, 0.3)
        planta.redesenhar()
        planta.elementoClicado.emit(e.pilares[5].id, False)
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_lancar_viga":            # J.2: viga poligonal em lançamento, presa no vértice do P6 (PLA-46)
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        p6 = e.pilares[5]
        for _ in range(4):
            planta.zoom_em(planta.canvas.mapFromScene(p6.x, p6.y), 1.25)
        janela.iniciar_comando("modelagem.viga")
        planta.ponto_escolhido((p6.x - 3.0, p6.y + 2.0))
        planta.ponto_escolhido((p6.x - 1.0, p6.y + 2.0))
        lance = p6.lance(planta.pavimento_ativo)
        from estructo.geometria.solidos import retangulo_pilar
        canto = retangulo_pilar(p6.x, p6.y, lance.b, lance.h, p6.angulo, p6.insercao)[3]
        planta.mover_cursor(planta.canvas.mapFromScene(canto[0] - 0.05, canto[1] + 0.03).toPointF())
        return janela
    if nome == "planta_colar":                  # J.2d (PLA-41): Ctrl+Shift+C com ponto base e Ctrl+V com a prévia no cursor
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        p6 = e.pilares[5]
        janela._selecionar_do_3d(frozenset({p6.id}))
        janela.copiar_selecao()
        planta.ponto_escolhido((p6.x, p6.y))
        janela.colar()
        planta.mover_cursor(planta.canvas.mapFromScene(p6.x + 2.5, p6.y + 2.0).toPointF())
        return janela
    if nome == "planta_laje_vazio":             # J.2e (PLA-27): vazio confirmado, título da laje seguindo o cursor
        from estructo.geometria import poligonos as pg
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        tipo = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo)
        tipo.lajes = [lj for lj in tipo.lajes if lj.nome != "L4"]          # abre um vazio onde estava a L4
        planta.redesenhar()
        janela.iniciar_comando("modelagem.laje")
        janela.barra_opcoes.campos["h"].definir_valor(0.12)
        if planta.vazios:
            c = pg.centroide(planta.vazios[0])
            planta.ponto_escolhido(c)
            planta.confirmar_vazio()
            planta.mover_cursor(planta.canvas.mapFromScene(c[0] + 0.6, c[1] - 0.4).toPointF())
        return janela
    if nome == "planta_bordo":                  # J.2f (PLA-27): balanço fechado por fechamento de bordo, vazio com X
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        p1, p4 = e.pilares[0], e.pilares[3]
        janela.iniciar_bordo()
        for q in ((p1.x, p1.y), (p1.x, p1.y - 2.0), (p4.x, p4.y - 2.0), (p4.x, p4.y)):
            planta.ponto_escolhido(q)
        planta.concluir_viga()
        planta.ativar_selecionar()
        planta.enquadrar()
        return janela
    if nome == "planta_insercao":              # J.2g (MOD-17): janela de inserção do pilar e a prévia fantasma no 3D
        from estructo_ui.janelas.insercao import JanelaInsercao
        abertas = []
        JanelaInsercao.exec = lambda self: (abertas.append(self), 1)[1]
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        janela.iniciar_comando("modelagem.pilar")
        planta.mover_cursor(planta.canvas.mapFromScene(2.2, 2.5).toPointF())
        dialogo = abertas[0]
        dialogo.adjustSize()
        from PySide6.QtWidgets import QWidget
        ancora = QWidget(planta.canvas.viewport())
        ancora.setGeometry(560, 40, 1, 1)
        janela._popup_para_captura, janela._ancora_popup = dialogo, ancora
        janela.statusBar().clearMessage()
        return janela
    if nome in ("planta_corte_simbolo", "planta_corte_nivel"):   # símbolos do Eng. Rodrigo (blocos 1:75), de perto
        janela = criar("planta_corte_vista")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        if nome == "planta_corte_simbolo":
            from PySide6.QtCore import QPointF as Ponto
            alvo = Ponto(15.0, 1.0)                                      # ponta a da linha de corte
        else:
            alvo = next(i for i in planta.cena.items() if i.data(1) == "nivel_corte"
                        and hasattr(i, "text")).sceneBoundingRect().center()
        for _ in range(7):
            planta.zoom_em(planta.canvas.mapFromScene(alvo), 1.4)
        planta.canvas.centerOn(alvo)
        return janela
    if nome == "planta_corte_vista":           # J.1p: corte do pavimento com a vista além do plano e a cota do nível
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.acoes_corte["completo"].trigger()
        for p in ((15.0, 1.0), (-1.0, 1.0), (5.0, -0.5)):
            planta.ponto_escolhido(p)
        planta.cancelar()
        planta.cancelar()
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        planta.enquadrar()                              # a planta (com a linha de corte e os símbolos) e o corte
        return janela
    if nome == "planta_laje_desenhada":        # J.3: laje desenhada (sacada), abertura na laje e a laje no painel
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        janela.iniciar_comando("modelagem.laje")
        janela.barra_opcoes.campos["h"].definir_valor(0.10)
        for p in ((15.1, 3.0), (16.6, 3.0), (16.6, 7.0), (15.1, 7.0)):
            planta.ponto_escolhido(p)
        planta.confirmar_vazio()
        planta.ponto_escolhido((15.8, 5.0))
        planta.cancelar()
        planta.cancelar()
        janela.registro.executar("modelagem.abertura")
        for p in ((2.0, 6.5), (3.0, 6.5), (3.0, 7.3), (2.0, 7.3)):
            planta.ponto_escolhido(p)
        planta.concluir_viga()
        planta.cancelar()
        janela.resize(1600, 900)
        janela.show()
        pav = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo)
        janela._ao_clicar_no_3d(pav.lajes[-1].id, False)
        planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_laje_base_elastica":    # BE.2 (D-2093): laje sobre base elástica no painel (σadm 2 kgf/cm²)
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        pav = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo)
        laje = pav.lajes[0]
        laje.base_elastica_tensao_admissivel = 2.0 * 98.0665
        if os.environ.get("ESTRUCTO_BEL"):                  # só a mola por nó do BEL (importada do TQS)
            laje.base_elastica_tensao_admissivel = 0.0
            laje.base_elastica = float(os.environ["ESTRUCTO_BEL"])
        janela.resize(1600, int(os.environ.get("ESTRUCTO_ALTURA", "1000")))
        janela.show()
        janela._ao_clicar_no_3d(laje.id, False)
        planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_laje_sem_contorno":     # J.3c: V1 apagada: L1, L6 e L4 só com o título vermelho, sem geometria
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        pav = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo)
        janela._selecionar_do_3d(frozenset({next(v for v in pav.vigas if v.nome == "V1").id}))
        janela.apagar_selecao()
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_leitura_mover":         # 22h32: Mover com a linha tracejada e DIST/DX/DY/ANG junto ao ponteiro
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        p5 = next(p for p in planta.edificio.pilares if p.nome == "P5")
        janela._selecionar_do_3d(frozenset({p5.id}))
        janela.mover_selecao()
        planta.ponto_escolhido((p5.x, p5.y))
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        planta.ponto_cursor = (p5.x + 3.0, p5.y + 1.5)
        planta._atualizar_marcador()
        return janela
    if nome == "planta_espelhar":              # 22h34: Espelhar com a prévia do espelho e a Linha de construção
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        pav = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo)
        janela.definir_arranjo("Só planta")
        janela.resize(1600, 900)
        janela.show()
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.enquadrar()
        from PySide6.QtCore import QPointF
        planta.zoom_em(QPointF(planta.canvas.mapFromScene(QPointF(0.0, 5.0))), 0.6)
        janela.iniciar_linha()
        for q in ((15.0, -1.0), (15.0, 12.0)):
            planta.ponto_escolhido(q)
        planta.cancelar()
        planta.cancelar()
        ids = {p.id for p in planta.edificio.pilares if p.nome in ("P1", "P2", "P5", "P6")}
        ids |= {lj.id for lj in pav.lajes if lj.nome == "L1"}
        janela._selecionar_do_3d(frozenset(ids))
        janela.espelhar_selecao()
        planta.ponto_escolhido((15.0, -1.0))
        planta.ponto_cursor = (15.0, 8.0)
        planta._atualizar_marcador()
        return janela
    if nome == "planta_desenho":               # J.3g: aba Desenho com formas de construção na planta
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        janela.definir_arranjo("Só planta")
        janela.resize(1600, 900)
        janela.show()
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.enquadrar()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Desenho"))
        janela.iniciar_forma("retangulo")
        for q in ((1.0, 1.0), (3.5, 3.5)):
            planta.ponto_escolhido(q)
        janela.iniciar_forma("circulo")
        for q in ((7.0, 7.5), (8.2, 7.5)):
            planta.ponto_escolhido(q)
        janela.perguntar_lados = lambda atual: 6
        janela.iniciar_forma("poligono")
        for q in ((11.0, 2.5), (12.2, 2.5)):
            planta.ponto_escolhido(q)
        janela.iniciar_forma("arco")
        for q in ((1.0, 7.0), (2.5, 9.0), (4.0, 7.0)):
            planta.ponto_escolhido(q)
        janela.iniciar_forma("elipse")
        planta.ponto_escolhido((11.0, 7.5))
        planta.ponto_escolhido((12.8, 8.2))
        planta.ponto_cursor = (11.0, 8.6)
        planta._atualizar_marcador()
        return janela
    if nome == "planta_anotacoes":             # J.3h: texto, níveis, inclinação e nota gravados na planta
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        janela.definir_arranjo("Só planta")
        janela.resize(1600, 900)
        janela.show()
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.enquadrar()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Desenho"))
        janela.perguntar_texto = lambda titulo, atual="": ("SHAFT\nver detalhe 3" if titulo == "Texto" else
                                                           "Conferir a posição do shaft com a arquitetura (rev. B)")
        janela.perguntar_inclinacao = lambda: ("RAMPA", 8.33)
        for comando, pontos in (("texto", [(1.0, 2.0)]), ("nivel", [(6.0, 8.0)]), ("nivel_vista", [(10.5, 2.0)]),
                                ("inclinacao", [(1.0, 7.5), (4.0, 7.5)]), ("nota", [(10.5, 7.0)])):
            janela.iniciar_anotacao(comando)
            for q in pontos:
                planta.ponto_escolhido(q)
        planta.ativar_selecionar()
        from PySide6.QtCore import QPointF
        planta.zoom_em(QPointF(planta.canvas.mapFromScene(QPointF(7.0, 5.0))), 1.8)
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_malha_eixos":           # J.3i: malha de eixos do edifício
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        janela.definir_arranjo("Só planta")
        janela.resize(1600, 900)
        janela.show()
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        janela.abrir_malha_eixos = lambda origem: {"origem": (0.0, 0.0), "espacos_x": [4.5, 5.0, 4.5],
                                                   "espacos_y": [5.0, 5.5], "angulo": 0.0, "extensao": 1.5,
                                                   "primeiro_x": "1", "primeiro_y": "A"}
        janela.malha_de_eixos()
        planta.enquadrar()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Desenho"))
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_corte_3d":              # J.1q: corte do pavimento mostrado no 3D (renderizado, de frente)
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.acoes_corte["completo"].trigger()
        for p in ((-1.0, 5.0), (15.0, 5.0), (5.0, 8.0)):
            planta.ponto_escolhido(p)
        planta.cancelar()
        planta.cancelar()
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        corte = next(p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo).cortes[0]
        janela._ao_clicar_no_3d(corte.id, False)
        janela.mostrar_corte_no_3d(corte.id, planta)
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_corte_grips":           # J.1h: corte do edifício escolhido, na cor da seleção, com os grips
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.acoes_corte["edificio"].trigger()
        for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
            planta.ponto_escolhido(p)
        planta.cancelar()
        planta.cancelar()
        janela.resize(1600, 900)
        janela.show()
        janela._ao_clicar_no_3d(planta.edificio.cortes[0].id, False)
        planta.enquadrar()
        return janela
    if nome == "planta_apoios":                # J.2c: P1 apagado; V4 apoia na V1 (barra no canto); comando Apoios ativo
        from estructo.modelo import comandos as cm
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela._executar_dominio(cm.apagar(e, [e.pilares[0].id]))
        pav = next(p for p in e.pavimentos if p.id == planta.pavimento_ativo)
        v1 = next(v for v in pav.vigas if v.nome == "V1")
        v4 = next(v for v in pav.vigas if v.nome == "V4")
        janela.definir_apoio(planta, v4.id, v1.id)
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        for _ in range(6):
            planta.zoom_em(planta.canvas.mapFromScene(0.0, 0.0), 1.25)
        planta.canvas.centerOn(1.2, 1.2)
        janela.iniciar_apoios()
        return janela
    if nome == "planta_encontro":              # 09/11/2026: canto em L de vigas sem pilar (P1 apagado), acabamento
        from estructo.modelo import comandos as cm
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela._executar_dominio(cm.apagar(e, [e.pilares[0].id]))
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        for _ in range(8):                                  # aproxima no canto (0; 0)
            planta.zoom_em(planta.canvas.mapFromScene(0.0, 0.0), 1.25)
        planta.canvas.centerOn(0.6, 0.6)
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_ponto_fixo":             # J.1k: pilar P6 com o canto 1 fixo (triângulo vermelho, PLA-47)
        from estructo.modelo import comandos as cm
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela._executar_dominio(cm.fixar_canto_pilar(e, e.pilares[5].id, "Canto 1", planta.pavimento_ativo))
        janela.resize(1600, 900)
        janela.show()
        planta.enquadrar()
        p6 = e.pilares[5]
        for _ in range(8):                                  # aproxima no P6
            planta.zoom_em(planta.canvas.mapFromScene(p6.x, p6.y), 1.25)
        planta.elementoClicado.emit(p6.id, False)
        pixel = planta.canvas.mapFromScene(p6.x + 0.4, p6.y - 0.4)
        menu = janela.menu_da_planta(planta, p6.id, "Canto 1")
        menu.adjustSize()
        from PySide6.QtWidgets import QWidget
        ancora = QWidget(planta.canvas.viewport())
        ancora.setGeometry(pixel.x(), pixel.y(), 1, 1)
        janela._popup_para_captura, janela._ancora_popup = menu, ancora
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_corte":                  # J.1c: os três tipos de corte no Tipo
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.botao_corte.setChecked(True)
        for ponto in ((2.5, -1.5), (2.5, 11.5)):             # A: junto das vigas, sobre a planta
            planta.ponto_escolhido(ponto)
        planta.acoes_corte["completo"].trigger()             # B: pavimento inteiro, abaixo da planta, 2 m de vista
        for ponto in ((-1.5, 3.0), (15.5, 3.0), (7.0, 5.0)):
            planta.ponto_escolhido(ponto)
        planta.acoes_corte["edificio"].trigger()             # C: corte do edifício, só a linha, 3 m de vista
        for ponto in ((12.0, -1.5), (12.0, 13.0), (9.0, 6.0)):
            planta.ponto_escolhido(ponto)
        planta.botao_corte.setChecked(False)
        planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "dialogo_bloco":                  # Q.2b4: janela das dimensões do bloco (Modelagem › Fundação)
        from estructo_ui.blocos.lancamento import DialogoBloco
        tela = DialogoBloco()
        tela.resize(700, 380)
        return tela
    if nome == "planta_bloco_pilares":           # Q.2b4: depois do Aplicar, a planta pede os pilares (dois escolhidos)
        janela = criar("planta_blocos")
        e = janela.projeto.edificios[0]
        fund = next(p for p in e.pavimentos if p.nome == "Fundação")
        livres = [p for p in e.pilares if p.nasce_pavimento_id == fund.id
                  and p.id not in {i for b in fund.blocos for i in b.pilares}]
        janela.lancar_bloco(lambda dlg: True)
        janela._selecionar_do_3d(frozenset(p.id for p in livres[:2]))
        return janela
    if nome == "dialogo_associar":               # Associar pilares: a janela com os pilares escolhidos e o tipo
        from estructo_ui.blocos.lancamento import DialogoBloco
        tela = DialogoBloco(pilares=("P5", "P6"), anteriores={"n": 6})
        tela.resize(720, 420)
        return tela
    if nome == "associar_pilares":               # Associar pilares: aba Fundações, dois pilares escolhidos, barra pede Enter
        janela = criar("planta_blocos")
        e = janela.projeto.edificios[0]
        fund = next(p for p in e.pavimentos if p.nome == "Fundação")
        livres = [p for p in e.pilares if p.nasce_pavimento_id == fund.id
                  and p.id not in {i for b in fund.blocos for i in b.pilares}]
        janela.registro.executar("fundacoes.associar_pilares")
        janela._selecionar_do_3d(frozenset(p.id for p in livres[:2]))
        janela.mostrar_aba("Fundações")          # depois da seleção (que abre a aba contextual do pilar)
        return janela
    if nome == "editar_bloco":                   # Q.2b3: dois cliques no bloco de dois pilares abrem a janela preenchida
        from estructo.modelo import blocos as bl
        from estructo_ui.blocos.lancamento import DialogoBloco
        janela = criar("planta_blocos")
        e = janela.projeto.edificios[0]
        fund = next(p for p in e.pavimentos if p.nome == "Fundação")
        b = max(fund.blocos, key=lambda x: len(x.pilares))
        nomes = {p.id: p.nome for p in e.pilares}
        tela = DialogoBloco(None, bl.parametros_do_bloco(b), pilares=tuple(nomes[i] for i in b.pilares), editar=b.nome)
        tela._janela_dona = janela
        tela.resize(720, 420)
        return tela
    if nome == "calcular_bloco":                 # Q.8b1: bloco de dois pilares do modelo calculado (esforços de exemplo)
        from estructo.fundacoes.blocos.contrato import Esforcos
        janela = criar("planta_blocos")
        e = janela.projeto.edificios[0]
        fund = next(p for p in e.pavimentos if p.nome == "Fundação")
        b = next(x for x in fund.blocos if len(x.estacas) == 4)   # bloco de 4 estacas sob um pilar
        from estructo.modelo import comandos as cm
        # altura informada de 0,80 m: com a automática (0,60 m) a treliça deste pilar alongado não resolve (D-247)
        janela._executar_dominio(cm.alterar(e, b.id, altura=0.80, altura_automatica=False))
        janela._selecionar_do_3d(frozenset({b.id}))
        pa = b.pilares[0]
        tela = janela.calcular_bloco_selecionado({(pa, "G"): Esforcos(N=1100.0, My=30.0), (pa, "Q"): Esforcos(N=400.0),
                                                  (pa, "Vento 0°"): Esforcos(Vx=25.0, My=90.0)})
        tela._janela_dona = janela
        return tela
    if nome == "planta_blocos":                  # Q.2b2: blocos lançados na Fundação do exemplo (4 estacas e 2 pilares)
        from PySide6.QtWidgets import QApplication
        from estructo.fundacoes.blocos import arranjos as ar
        janela = criar("exemplo_3d")
        e = janela.projeto.edificios[0]
        fund = next(p for p in e.pavimentos if p.nome == "Fundação")
        combo = janela.barra_topo.pavimento
        combo.setCurrentIndex(combo.findData(fund.id))
        janela.definir_arranjo("Planta e 3D")
        janela.abrir_editor(janela.vista_principal.alvo)
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        nascem = [p for p in e.pilares if p.nasce_pavimento_id == fund.id]
        grupos = [[nascem[0]], nascem[1:3], [nascem[3]]] if len(nascem) >= 4 else [nascem[:1]]
        escolha = {0: (4, 0, 0.40), 1: (6, 0, 0.40), 2: (2, 0, 0.30)}
        for k, grupo in enumerate(grupos):
            n, ia, d = escolha.get(k, (4, 0, 0.40))

            def aceitar(dlg, n=n, ia=ia, d=d):
                dlg.n.setCurrentIndex(list(ar.CATALOGO).index(n))
                dlg.arranjo.setCurrentIndex(ia)
                dlg.diametro.setValue(d)
                return True
            janela.lancar_bloco(aceitar)            # Q.2b4: a janela primeiro, depois os pilares e o Enter
            janela._selecionar_do_3d(frozenset(p.id for p in grupo))
            janela.concluir_bloco()
        QApplication.instance().processEvents()
        planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome in ("planta", "planta_cobertura"):  # J.1: modelador com a planta de lançamento e o 3D lado a lado
        from PySide6.QtCore import QPointF
        from PySide6.QtWidgets import QApplication
        janela = criar("exemplo_3d")
        e = janela.projeto.edificios[0]
        alvo = next(p for p in e.pavimentos if p.nome == ("Tipo" if nome == "planta" else "Cobertura"))
        combo = janela.barra_topo.pavimento
        combo.setCurrentIndex(combo.findData(alvo.id))
        janela.definir_arranjo("Planta e 3D")
        janela.abrir_editor(janela.vista_principal.alvo)
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        app = QApplication.instance()
        app.processEvents()
        planta.enquadrar()
        p6 = next(p for p in e.pilares if p.nome == "P6")
        janela._selecionar_do_3d({p6.id})
        if nome == "planta":                     # Medir em curso: base num canto e o cursor no snap de interseção
            planta.botao_medir.setChecked(True)
            planta.ponto_escolhido((0.0, 0.0))
            alvo_px = planta.canvas.mapFromScene(9.5, 5.0)
            planta.mover_cursor(QPointF(alvo_px.x() + 4, alvo_px.y() + 3))
        janela.statusBar().clearMessage()
        return janela
    if nome == "articulacao_dialogo":           # AT.1 (D-2290): janela «Vinculação de trecho de viga»
        from estructo_ui.janelas.modelador_dialogos import JanelaVinculacaoTrecho
        tela = JanelaVinculacaoTrecho({"flexao": 0.5, "torcao": 0.0})
        tela.resize(560, 420)
        return tela
    if nome == "planta_articulacao":            # AT.1: articulações em trecho na planta (símbolo com o fator)
        from PySide6.QtWidgets import QApplication

        from estructo.modelo import articulacao_trecho as at
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.cancelar()
        e = planta.edificio
        pav = next(p for p in e.pavimentos if p.id == planta.pavimento_ativo)
        vigas = sorted((v for v in pav.vigas if len(at.apoios_da_viga(e, pav.id, v)) >= 3), key=lambda v: v.nome)
        for v, fatores in zip(vigas[:3], ({"flexao": 0.0}, {"flexao": 0.5, "torcao": 0.0},
                                          {"flexao": 0.0, "translacao": 0.0})):
            s = at.apoios_da_viga(e, pav.id, v)[1]
            janela._executar_dominio(at.articular_trecho(e, v.id, s, "inicio", **fatores))
            v2 = next(x for x in pav.vigas if x.id == v.id)
            janela._executar_dominio(at.articular_trecho(e, v2.id, s, "fim", **fatores))
        janela._selecionar_do_3d(frozenset())
        from PySide6.QtWidgets import QTabBar
        for barra in janela.findChildren(QTabBar):                  # a aba Vigas do Modelo, com o botão novo
            k = next((i for i in range(barra.count()) if barra.tabText(i) == "Vigas"), None)
            if k is not None:
                barra.setCurrentIndex(k)
        QApplication.instance().processEvents()
        v = next(x for x in pav.vigas if x.id == vigas[0].id)
        s = at.apoios_da_viga(e, pav.id, v)[1]
        from estructo.planta import simbolos_de_articulacao
        (cx, cy), _a, _t = simbolos_de_articulacao([{"s": s, "lado": "inicio", "flexao": 0.0}], v.pontos)[0]
        zoom = float(os.environ.get("ESTRUCTO_ZOOM_ARTICULACAO", "0") or 0)
        janela._depois_de_mostrar = lambda: planta.enquadrar(caixa=(cx - zoom, cy - zoom, cx + zoom, cy + zoom)) \
            if zoom else planta.enquadrar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "planta_brilho_ponta":           # AT.1b: no «Articular um trecho», a ponta do trecho perto do apoio acende
        from PySide6.QtCore import QPointF as _QP

        from estructo.modelo import articulacao_trecho as at
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        planta.cancelar()
        e = planta.edificio
        pav = next(p for p in e.pavimentos if p.id == planta.pavimento_ativo)
        v = sorted((v for v in pav.vigas if len(at.apoios_da_viga(e, pav.id, v)) >= 3), key=lambda v: v.nome)[0]
        s = at.apoios_da_viga(e, pav.id, v)[1]
        pts = [tuple(map(float, q)) for q in v.pontos]
        (ax, ay), (bx, by) = pts[0], pts[1]
        c = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        lado = os.environ.get("ESTRUCTO_LADO_PONTA", "inicio")
        d = s + (0.35 if lado == "inicio" else -0.35)
        alvo = (ax + (bx - ax) * d / c, ay + (by - ay) * d / c)
        janela.comandos_modelador.pedir_vinculacao = lambda: {"flexao": 0.0}
        zoom = float(os.environ.get("ESTRUCTO_ZOOM_ARTICULACAO", "2.5") or 2.5)

        def depois():
            planta.enquadrar(caixa=(alvo[0] - zoom, alvo[1] - zoom, alvo[0] + zoom, alvo[1] + zoom))
            janela.registro.executar("vigas.articular_trecho")
            planta.ponto_cursor = alvo                # o brilho do comando usa o ponto do cursor no modelo
            planta.atualizar_brilho(_QP(0, 0))
        janela._depois_de_mostrar = depois
        janela.statusBar().clearMessage()
        return janela
    if nome in ("pilar_em_t_lancando", "pilar_em_t_propriedades", "pilar_mola_base"):   # 20/11/2026: pilar Em T tirante pela barra
        from PySide6.QtWidgets import QApplication
        janela = criar("planta")
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        planta.botao_medir.setChecked(False)
        e = planta.edificio
        janela.resize(1600, 900)
        janela.show()
        janela.iniciar_comando("modelagem.pilar")
        campos = janela.barra_opcoes.campos
        campos["b"].definir_valor(0.60)
        campos["h"].definir_valor(0.50)
        campos["forma"].definir_valor("Em T")
        campos["trabalho"].definir_valor("Só tração (tirante)")
        x, y = 4.2, 2.6
        if nome in ("pilar_em_t_propriedades", "pilar_mola_base"):
            planta.ponto_escolhido((x, y))
            planta.cancelar()
            janela._selecionar_do_3d({e.pilares[-1].id})
        if nome == "pilar_mola_base":           # S.11h: grupo Pórtico do pilar com a mola de giro da base
            janela.inspector.focar_grupos(["Pórtico"])
        planta.enquadrar()
        for _ in range(5):
            planta.zoom_em(planta.canvas.mapFromScene(x, y), 1.25)
        planta.canvas.centerOn(x, y)
        if nome == "pilar_em_t_lancando":
            planta.mover_cursor(planta.canvas.mapFromScene(x, y).toPointF())
        QApplication.instance().processEvents()
        janela.statusBar().clearMessage()
        return janela
    if nome == "desenho_pilar":                  # U.13c: armação do pilar no modelo da prancha (3 lances e arranque)
        from estructo.aplicacoes import pilar_desenho as pdz
        from estructo.pilares import armacao as arp
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        ls = [arp.LanceArmacao("TER", 0.0, 3.35, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
              arp.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
              arp.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "grampos":     # U.13e1: 30 × 60 com 2 × 4 barras e grampos
            ls = [arp.LanceArmacao("TER", 0.0, 1.0, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4)),
                  arp.LanceArmacao("COB", 1.0, 4.0, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "reducao":     # U.13e2a: seção que diminui (esperas)
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, 0.30, 0.60, 4, 12.5, 5.0, 0.15),
                  arp.LanceArmacao("COB", 3.0, 6.0, 0.25, 0.50, 4, 12.5, 5.0, 0.15)]
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "aumento":     # U.13e3a: seção que aumenta (emenda no pé)
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, 0.25, 0.50, 4, 12.5, 5.0, 0.15),
                  arp.LanceArmacao("COB", 3.0, 6.0, 0.30, 0.60, 4, 12.5, 5.0, 0.15)]
        inclinacao = 0.0
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "circular":     # U.13e3c1: pilar circular
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular"),
                  arp.LanceArmacao("COB", 3.0, 6.0, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular")]
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "canto":     # U.13e3d: 4 φ20 nos cantos e 4 φ16
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, 0.30, 0.60, 8, 16.0, 5.0, 0.12, arranjo=(2, 4), bitola_canto_mm=20.0),
                  arp.LanceArmacao("COB", 3.0, 6.0, 0.30, 0.60, 8, 16.0, 5.0, 0.12, arranjo=(2, 4), bitola_canto_mm=20.0)]
        if os.environ.get("ESTRUCTO_CENA_PILAR") in ("L", "U"):     # U.13e3e2: L 60 × 60 e U 80 × 50, pernas de 20
            d_, e_, f_, g_ = 0.03625, 0.16375, 0.46375, 0.63625
            if os.environ["ESTRUCTO_CENA_PILAR"] == "L":
                kw = {"forma": "L", "caixas": ((0.0, 0.0, 0.60, 0.20), (0.0, 0.0, 0.20, 0.60)),
                      "barras_xy": ((d_, d_), (0.30, d_), (0.56375, d_), (0.56375, e_), (0.36375, e_), (e_, e_),
                                    (e_, 0.36375), (e_, 0.56375), (d_, 0.56375), (d_, 0.30))}
                bh, n_ = (0.60, 0.60), 10
            else:
                kw = {"forma": "U", "caixas": ((0.0, 0.0, 0.80, 0.20), (0.0, 0.0, 0.20, 0.50), (0.60, 0.0, 0.80, 0.50)),
                      "barras_xy": ((d_, d_), (0.76375, d_), (0.76375, f_), (g_, f_), (g_, e_), (e_, e_), (e_, f_),
                                    (d_, f_), (0.40, d_))}
                bh, n_ = (0.80, 0.50), 9
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, *bh, n_, 12.5, 5.0, 0.15, **kw),
                  arp.LanceArmacao("COB", 3.0, 6.0, *bh, n_, 12.5, 5.0, 0.15, **kw)]
        if os.environ.get("ESTRUCTO_CENA_PILAR") == "engarrafamento":   # U.13e3b: dobra em vez de esperas
            ls = [arp.LanceArmacao("TER", 0.0, 3.0, 0.30, 0.60, 4, 16.0, 5.0, 0.12),
                  arp.LanceArmacao("COB", 3.0, 6.0, 0.25, 0.55, 4, 16.0, 5.0, 0.12)]
            inclinacao = 1.0 / 6.0
        junto = os.environ.get("ESTRUCTO_CENA_PILAR") != "arranque_separado"     # U.13e3f (D-317)
        arm = arp.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35,
                              engarrafamento_inclinacao=inclinacao, arranque_junto=junto)
        ed = JanelaDocumentoProjeto(pdz.documento("P39", ls, arm, nivel_base="SUB", cobrimento=0.025,
                                                  embutimento_arranque=0.35))
        ed.resize(1500, 1300)                     # P.3h: as barras de edição pedem a janela mais larga
        ed.show()
        from PySide6.QtWidgets import QApplication as _App
        _App.instance().processEvents()
        ed.vista.enquadrar(0.03)
        return ed
    if nome == "editor_2d_bloco":                 # P.3h: o detalhe do bloco na janela do elemento, com as barras de edição
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        from PySide6.QtWidgets import QApplication as _App
        from estructo.aplicacoes import bloco_desenho as bdz
        from estructo.fundacoes.blocos import armacao as arb
        from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
        est = tuple(Estaca(f"E{i}", x, y, 0.30) for i, (x, y) in
                    enumerate([(-0.375, -0.375), (0.375, -0.375), (0.375, 0.375), (-0.375, 0.375)], 1))
        bl = Bloco("B4", ((-0.675, -0.675), (0.675, -0.675), (0.675, 0.675), (-0.675, 0.675)), 0.60, est,
                   (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),), embutimento=0.05, cobrimento=0.04)
        nec = arb.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5,
                               faixas=tuple(arb.Faixa(dr, v, 3.0) for dr in ("x", "y") for v in (-0.375, 0.375)))
        # D-384: folgas ligadas por padrão (23/11/2026); ESTRUCTO_BLOCO_FOLGAS=0 mostra o modelo do escritório
        doc = bdz.documento(bl, arb.armar(bl, nec, arb.Parametros(
            folgas_3d=os.environ.get("ESTRUCTO_BLOCO_FOLGAS", "1") == "1")))
        ed = JanelaDocumentoProjeto(doc)
        ed.resize(1500, 950)
        ed.show()
        _App.instance().processEvents()
        ed.vista.enquadrar(0.03)
        return ed
    if nome in ("armaduras_3d_bloco", "armaduras_3d_bloco_folgas"):   # P.4e3b3/P.4e3b4: bloco de 4 estacas em 3D pela aplicação, a partir do editor
        from estructo.aplicacoes import bloco_desenho as bdz
        from estructo.fundacoes.blocos import armacao as arb
        from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        est = tuple(Estaca(f"E{i}", x, y, 0.30) for i, (x, y) in
                    enumerate([(-0.375, -0.375), (0.375, -0.375), (0.375, 0.375), (-0.375, 0.375)], 1))
        bl = Bloco("B4", ((-0.675, -0.675), (0.675, -0.675), (0.675, 0.675), (-0.675, 0.675)), 0.60, est,
                   (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),), embutimento=0.05, cobrimento=0.04)
        nec = arb.Necessidades(as_dist_x=1.0, as_dist_y=1.0, as_face=0.5,
                               faixas=tuple(arb.Faixa(dr, v, 3.0) for dr in ("x", "y") for v in (-0.375, 0.375)))
        par = arb.Parametros(folgas_3d=nome.endswith("folgas"))      # P.4e3b4: opção da D-384
        ed = JanelaDocumentoProjeto(bdz.documento(bl, arb.armar(bl, nec, par)))
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        n1 = [o.id for o in ed.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 1]
        ed.vista.selecionar(n1[:1])
        return tela
    if nome == "armaduras_3d_muro":               # P.4e3c: muro de arrimo (exemplo L-INT do MuroCalc) em 3D, do editor
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from estructo.aplicacoes import muro_desenho as mdz
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        from test_muro_p6c3 import _dados as _dados_muro
        ed = JanelaDocumentoProjeto(mdz.documento(_dados_muro(pontos=[(0.0, 0.0), (3.0, 0.0)]), 0))
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        return tela
    if nome == "detalhe_bim_travado":             # 01/12/2026: painel Detalhe BIM, vista travada com tags, cota e título
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        from test_pilar_desenho import _doc as _doc_pilar
        from PySide6.QtWidgets import QApplication as _QApp
        ed = JanelaDocumentoProjeto(_doc_pilar()[2])
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        _QApp.processEvents()
        tela.definir_detalhe_bim(True)
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        tela.show()
        _QApp.processEvents()
        tela.abrir_painel("detalhe_bim")
        e = tela.editor_bim
        e.escala.setCurrentIndex(e.escala.findData(int(os.environ.get("ESTRUCTO_BIM_ESCALA", "50"))))
        e.botao_travar.setChecked(True)
        r = tela.vista.renderer
        r.janela.Render()
        barras = tela.sessao.barras
        long_ = next(b for b in barras if b.papel != "estribo")
        estr = next(b for b in barras if b.papel == "estribo" and b.pontos[0][2] > 1.0)
        w, h = r.janela.GetSize()
        for b, dx, dy in ((long_, 0.22, 0.10), (estr, -0.20, 0.06)):
            ax, ay = r.ponto_na_tela(tela.ancora_da_tag(b.id))
            e.inserir_tag((b.id, tela.ancora_da_tag(b.id), ""), ax + dx * w, ay + dy * h, texto=tela.texto_da_tag(b.id))
        hs = [x for x in tela.sessao.hospedeiros if hasattr(x, "contorno")]
        lance = next(x for x in hs if "fund" not in x.id)
        g = lance.global_
        us = [p[0] for p in lance.contorno]
        vs = [p[1] for p in lance.contorno]
        a, b = g((min(us), min(vs), 0.0)), g((min(us), min(vs), lance.comprimento))
        u = lance.base[0]
        e.inserir_cota(a, b, tuple(a[k] - 0.35 * u[k] for k in range(3)))
        e.titulo.setText("Detalhe 3D - Pilar P39")
        e.subtitulo.setText("Arranque e lances")
        e.descricao.setPlainText("Concreto translúcido; fundação opaca")
        tela.vista.desenhar()
        return tela
    if nome == "armaduras_3d_pilar":              # P.4e3d: pilar P39 da prancha (3 lances, arranque) em 3D, do editor
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        from test_pilar_desenho import _doc as _doc_pilar
        from PySide6.QtWidgets import QApplication as _QApp
        ed = JanelaDocumentoProjeto(_doc_pilar()[2])
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        _QApp.processEvents()
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        # pilar alto e fino: o enquadramento padrão (1,5 diagonal) corta o topo; a câmera recua mais 60 %
        from dataclasses import replace as _rep
        cam = tela.vista.cena.camera
        pos = tuple(a + 1.6 * (p - a) for p, a in zip(cam.posicao, cam.alvo))
        tela.vista.cena.camera = _rep(cam, posicao=pos)
        tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
        return tela
    if nome.startswith("armaduras_3d_viga"):     # frente «Detalhe de armadura em 3D» (23/11/2026): viga CA realista
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from dataclasses import replace as _rep
        from estructo.aplicacoes import viga_desenho as _vd
        from estructo.colisao import colocacao as _co
        from estructo.vigas import armacao as _am
        from estructo.vigas import dimensionamento as _dm
        from estructo.vigas.esforcos import DIGITADO, EsforcoViga
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        from tests.test_vigas_v6_armacao import _dois_vaos, _par, _viga
        caso = os.environ.get("ESTRUCTO_VIGA_3D", "continua")
        if caso == "6ramos":
            from tests.test_vigas_ramos_estribos import _caso as _c6
            res, arm = _c6(120.0)
        elif caso == "torcao":
            from tests.test_vigas_torcao_detalhe import _caso as _ct
            res, arm = _ct()
        else:
            res = _dm.dimensionar_viga(_viga([0.0, 5.0, 10.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)),
                                       _par())
            arm = _am.armar_viga(res)
        c = _co.do_documento(_vd.documento(res, arm, "V1"))
        tela = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="V1", contatos=c.contatos, pecas=c.pecas, nos=c.nos)
        tela.resize(1500, 900)
        tela.show()
        if os.environ.get("ESTRUCTO_3D_COR") == "bitola":
            tela.cor.setCurrentIndex(tela.cor.findData("bitola"))
        if os.environ.get("ESTRUCTO_3D_CONCRETO") == "0":
            tela.grupos_vista["concreto"][0].setChecked(False)
        acao = os.environ.get("ESTRUCTO_3D_ACAO", "")
        if acao == "secao":
            tela.criar_secao(float(os.environ.get("ESTRUCTO_3D_POS", "2.5")), float(os.environ.get("ESTRUCTO_3D_ESP", "0.04")))
        elif acao == "elevacao":
            tela.elevacao()
            tela.vista.enquadrar()
        elif acao == "no":
            tela.modo.setCurrentIndex(tela.modo.findData("nos"))
            tela.escolha_no.setCurrentIndex(int(os.environ.get("ESTRUCTO_3D_NO", "1")))
        else:
            tela.vista.vista_padrao("iso")
            tela.vista.enquadrar()
        alvo = os.environ.get("ESTRUCTO_3D_ALVO")         # "x,y,z;dx,dy,dz": câmera perto de um ponto
        if alvo:
            a, d = (tuple(float(v) for v in t.split(",")) for t in alvo.split(";"))
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a,
                                          posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
        return tela
    if nome == "lajes_prot_vista_espacial":         # LP.8: Cabos › Vista espacial (edifício-exemplo, RPU nas 2 direções)
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from dataclasses import replace as _rep
        from tools.exemplo_3d import projeto_exemplo
        from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
        proj = projeto_exemplo()
        ed = proj.edificios[0]
        pav = next(p for p in ed.pavimentos if p.lajes)
        pav.protendido = True
        editor = JanelaLajesProtendidas(proj, ed, pav.id)
        la = pav.lajes[0]
        xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
        editor.proxima.largura, editor.proxima.alinhamento = 2.0, "Central"
        editor.escolher_direcao("Principal")
        my = round((min(ys) + max(ys)) / 2, 2)
        editor.criar_rpu_com([(round(min(xs) + 0.05, 2), my), (round(max(xs) - 0.05, 2), my)])
        editor.escolher_direcao("Secundária")
        mx = round((min(xs) + max(xs)) / 2, 2)
        editor.criar_rpu_com([(mx, round(min(ys) + 0.05, 2)), (mx, round(max(ys) - 0.05, 2))])
        editor.escolher_direcao("Principal")
        if os.environ.get("ESTRUCTO_LP8B_PASSIVA") == "1":  # LP.8b: as plantas positiva e negativa gravadas
            from estructo.aplicacoes import laje_desenho as _ld
            _docs, _ = _ld.documentos(proj, ed, grelhas={}, pavimentos={pav.id})
            ed.documentos.extend(_docs)
        editor.gerar_cabos(confirmar=False)
        h_fixa = os.environ.get("ESTRUCTO_LP8B_ALTURA")    # LP.8b: perfil reto a h cm do fundo (provocar o choque)
        if h_fixa:
            for _c in pav.cabos_laje:
                _c.alturas = [(0.0, float(h_fixa)), (1.0, float(h_fixa))]
        tela = editor.vista_espacial()
        tela._rodape_lp8b = editor.rodape.text()
        if os.environ.get("ESTRUCTO_LP8B_PASSIVA") == "1":
            print("RODAPE:", tela._rodape_lp8b)
            for c in (editor.colisoes_passiva or [])[:5]:
                print("CHOQUE:", c.ponto, c.mensagem())
        tela.setParent(None)
        tela.resize(1500, 900)
        if os.environ.get("ESTRUCTO_3D_CONCRETO") == "0":
            tela.grupos_vista["concreto"][0].setChecked(False)
        tela.vista.enquadrar()
        alvo = os.environ.get("ESTRUCTO_3D_ALVO")         # "x,y,z;dx,dy,dz": câmera perto de um ponto
        if alvo:
            a, d = (tuple(float(v) for v in t.split(",")) for t in alvo.split(";"))
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a, posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        perto = os.environ.get("ESTRUCTO_LP8_PERTO")      # "A" ou "P": a câmera junto da 1ª ancoragem desse tipo
        if perto:
            from estructo.lajes import cabos_3d as _c3
            res = _c3.cabos_3d(ed, pav, ocorrencia=_c3.PRIMEIRA)
            an = next(a for a in res.ancoragens if a.tipo == perto)
            ux, uy = an.direcao
            a = (an.origem[0] - 0.2 * ux, an.origem[1] - 0.2 * uy, an.origem[2])
            d = (-0.5 * ux + 1.6 * uy, -0.5 * uy - 1.6 * ux, 0.7)
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a, posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        choque = os.environ.get("ESTRUCTO_LP8B_PERTO")    # LP.8b: a câmera junto do pior choque cabo × passiva
        if choque and editor.colisoes_passiva:
            a = editor.colisoes_passiva[0].ponto
            d = tuple(float(v) for v in choque.split(","))
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a, posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
        tela._editor_lp8 = editor
        return tela
    if nome == "modelo_3d_cortina":                    # CA3D: a cortina atirantada do caso C12 na Estrutura 3D do modelo
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from dataclasses import replace as _rep
        from estructo.aplicacoes import detalhar as _dtl
        from estructo.aplicacoes import impossivel_dimensionar as _imp
        from estructo.modelo import comandos as _cm
        from estructo_ui.janela_principal import JanelaPrincipal
        from test_cortina_p6h8 import _caso_com_lajes
        _proj, ed, _c = _caso_com_lajes()
        if os.environ.get("ESTRUCTO_CA3D_CALCULO", "1") == "1":      # «0»: sem detalhamento (estaca com o toco)
            _cm.aplicar(ed, _dtl.detalhar(_proj, ed, ("cortinas",)).diferenca)   # recusada (ID.2): o pé vem igual
        janela = JanelaPrincipal()
        janela.resize(1600, 900)
        janela.definir_projeto(_proj)
        propria = janela.abrir_vista3d_em_janela()
        propria.resize(1500, 950)
        vista = propria.vista
        orientar = os.environ.get("ESTRUCTO_3D_ORIENTAR")           # «1,0,0»: olhar do lado +X (lateral, como o corte)
        if orientar:
            vista.orientar(tuple(float(v) for v in orientar.split(",")))
        else:
            vista.vista_padrao(os.environ.get("ESTRUCTO_3D_VISTA", "iso"))
            vista.enquadrar()
        alvo = os.environ.get("ESTRUCTO_3D_ALVO")
        if alvo:
            a, d = (tuple(float(v) for v in t.split(",")) for t in alvo.split(";"))
            vista.cena.camera = _rep(vista.cena.camera, alvo=a, posicao=tuple(x + y for x, y in zip(a, d)))
            vista.renderer.definir_camera(vista.cena.camera)
        vista.desenhar()
        janela.hide()
        return propria
    if nome == "armaduras_3d_cortina":                 # P.6h8e: o trecho da cortina atirantada (caso C12) montado no 3D
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from dataclasses import replace as _rep
        from estructo.aplicacoes import detalhar as _dtl
        from estructo.colisao import colocacao as _co
        from estructo.modelo import comandos as _cm
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        from estructo.aplicacoes import impossivel_dimensionar as _imp
        from test_cortina_p6h8 import _caso_com_lajes
        _proj, ed, _c = _caso_com_lajes()
        # o C12 não atende no ELU (arrancamento da linha 2) e sairia «IMPOSSÍVEL DIMENSIONAR» (ID.2), sem as barras:
        # a captura mostra o detalhe armado, sem o crivo da recusa (CA3D, 11/12/2026)
        _recusa, _imp.recusa_cortina = _imp.recusa_cortina, (lambda res: None)
        try:
            _cm.aplicar(ed, _dtl.detalhar(_proj, ed, ("cortinas",)).diferenca)
        finally:
            _imp.recusa_cortina = _recusa
        parte = os.environ.get("ESTRUCTO_3D_DOC", "ESTACAS")
        doc = next(d for d in ed.documentos if parte in d.nome)
        c = _co.do_documento(doc, inicio=float(os.environ.get("ESTRUCTO_3D_INICIO", "0")))

        def _deslocar(x0, doc=doc):
            k = _co.do_documento(doc, inicio=x0)
            return k.barras, k.hospedeiros, k.contatos, k.pecas
        tela = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas,
                                 nos=c.nos, janela=c.janela, deslocar=_deslocar)
        tela.resize(1600, 950)
        tela.show()
        if os.environ.get("ESTRUCTO_3D_CONCRETO") == "0":
            tela.grupos_vista["concreto"][0].setChecked(False)
        if os.environ.get("ESTRUCTO_3D_ACAO") == "colisao":
            tela.ir_para_colisao()
        else:
            tela.vista.vista_padrao("iso")
            tela.vista.enquadrar()
        alvo = os.environ.get("ESTRUCTO_3D_ALVO")
        if alvo:
            a, d = (tuple(float(v) for v in t.split(",")) for t in alvo.split(";"))
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a,
                                          posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
        return tela
    if nome in ("armaduras_3d_pilar_emenda", "armaduras_3d_pilar_engarrafado"):   # P.4f: antes e depois, na emenda
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from estructo.colisao import colocacao as _co
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        from test_pilar_desenho import _doc as _doc_pilar
        c = _co.do_documento(_doc_pilar()[2])
        tela = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="P39", contatos=c.contatos)
        tela.resize(1400, 860)
        tela.show()
        tela.ir_para_colisao()
        if nome.endswith("engarrafado"):
            cam = tela.vista.cena.camera
            pend = tela.sessao.pendentes()
            tela.sessao.aceitar([k for k, (_i, p) in enumerate(pend) if p.codigo == "engarrafar"])
            tela._carregar()
            tela.vista.cena.camera = cam
            tela.vista.renderer.definir_camera(cam)
            tela.vista.desenhar()
        return tela
    if nome == "armaduras_3d_pilar_rampa":       # U.13e3b2c: engarrafamento da armação com os grampos na rampa
        from estructo.aplicacoes import pilar_desenho as _pdz
        from estructo.colisao import colocacao as _co
        from estructo.pilares import armacao as _ar
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        ls = [_ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4)),
              _ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
        arm = _ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
        c = _co.do_documento(_pdz.documento("P7", ls, arm, nivel_base="FUN", cobrimento=0.025))
        tela = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="P7 engarrafado", contatos=c.contatos)
        tela.resize(1400, 860)
        tela.show()
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        from dataclasses import replace as _rep       # perto da rampa (2,51 a 3,00)
        alvo = (0.0, 0.0, 2.75)
        tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=alvo,
                                      posicao=(alvo[0] + 1.3, alvo[1] - 1.7, alvo[2] + 0.7))
        tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
        return tela
    if nome == "armaduras_3d_pilar_circular":     # P.4e3d4: pilar circular D = 40, 6 φ12,5, dois lances, em 3D
        from estructo.aplicacoes import pilar_desenho as _pdz
        from estructo.colisao import colocacao as _co
        from estructo.pilares import armacao as _ar
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        ls = [_ar.LanceArmacao("L1", 0.0, 3.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular"),
              _ar.LanceArmacao("L2", 3.00, 6.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular")]
        arm = _ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
        c = _co.do_documento(_pdz.documento("P7", ls, arm, nivel_base="FUN", cobrimento=0.025))
        tela = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="P7 circular", contatos=c.contatos)
        tela.resize(1400, 860)
        tela.show()
        tela.ir_para_colisao()
        return tela
    if nome == "armaduras_3d_alavanca":          # P.4e3b: viga alavanca com as sapatas em 3D, a partir do editor
        from estructo.aplicacoes import alavanca_desenho as ad
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        from estructo_ui.janelas.alavanca import dados_iniciais, sapata2_inicial
        d = dados_iniciais()
        ed = JanelaDocumentoProjeto(ad.novo(d, sapata2_inicial(d)))
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        n1 = [o.id for o in ed.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 1]
        ed.vista.selecionar(n1[:1])
        return tela
    if nome == "armaduras_3d_sapata_malhas":     # D-382: quatro malhas com as regras adotadas (superior por dentro)
        from estructo.aplicacoes import sapata as sap
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        d = sap.SapataDados(nome="S1", B=2.0, L=2.0, h=0.6, cobrimento=0.05, aco="50A",
                            malhas={k: sap.Malha(10.0, 10, 0.2)
                                    for k in ("inferior_x", "inferior_y", "superior_x", "superior_y")},
                            pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])
        ed = JanelaDocumentoProjeto(sd.novo(d))
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        n3 = [o.id for o in ed.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 3]
        ed.vista.selecionar(n3[:1])
        return tela
    if nome == "armaduras_3d_sapata":            # P.4e3a: sapata em 3D pela aplicação, a partir do editor
        from estructo.aplicacoes import sapata as sap
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        d = sap.SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A",
                            malhas={"inferior_x": sap.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                    "inferior_y": sap.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                            pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])
        ed = JanelaDocumentoProjeto(sd.novo(d))
        ed.show()
        tela = ed.abrir_3d()
        tela.resize(1400, 860)
        tela._editor = ed
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        n2 = [o.id for o in ed.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 2]
        ed.vista.selecionar(n2[:1])
        return tela
    if nome in ("armaduras_3d", "armaduras_3d_ir"):   # P.4e2: ferros em 3D com o menu de avisos de colisão
        from estructo.colisao import barra3d as b3
        from estructo.colisao import hospedeiro as hp
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        pilar = hp.Prisma("P1", contorno=((0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)), comprimento=3.5, origem=(0, 0, -3.0))
        vx = hp.Prisma("VX", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
                       origem=(-2.0, 0, 0), eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))
        vy = hp.Prisma("VY", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
                       origem=(0, 2.3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))
        barras = [b3.Barra3D(f"X{i}", ((-1.9, y, 0.45), (0.27, y, 0.45)), bitola=12.5, elemento="VX")
                  for i, y in enumerate((0.10, 0.20))]
        barras += [b3.Barra3D(f"Y{i}", ((x, 2.2, 0.45), (x, 0.03, 0.45)), bitola=10.0, elemento="VY")
                   for i, x in enumerate((0.10, 0.20))]
        barras += [b3.Barra3D(f"XP{i}", ((-1.9, y, 0.045), (0.25, y, 0.045)), bitola=10.0, elemento="VX")
                   for i, y in enumerate((0.09, 0.21))]
        barras += [b3.Barra3D(f"P{i}", ((x, y, -2.95), (x, y, 0.42)), bitola=16.0, elemento="P1")
                   for i, (x, y) in enumerate(((0.046, 0.046), (0.254, 0.046), (0.254, 0.254), (0.046, 0.254)))]
        barras += [b3.Barra3D(f"E{k}", ((0.031, 0.031, z), (0.269, 0.031, z), (0.269, 0.269, z), (0.031, 0.269, z)),
                              bitola=5.0, aco="60A", uso="estribo", fechada=True, papel="estribo", elemento="P1")
                   for k, z in enumerate([-2.9 + 0.15 * i for i in range(20)])]
        tela = JanelaArmaduras3D(barras, [pilar, vx, vy], titulo="Nó P1 com VX e VY")
        tela.resize(1400, 860)
        tela.vista.vista_padrao("iso")
        tela.vista.enquadrar()
        if nome == "armaduras_3d_ir":
            tela.ir_para_colisao()
        return tela
    if nome in ("d798_v209_planta", "d798_v209_3d"):   # D-798: V209 da OBRA-5 com o desnível do S1
        # a pasta do TQS não vai para o repositório: ESTRUCTO_PASTA_TQS aponta a cópia de trabalho
        from estructo.geometria import recorte_malha as rm
        from estructo.modelo import Obra, Projeto
        from estructo.tqs import edificio_pasta as ep
        from estructo_ui.janela_principal import JanelaPrincipal
        recortar = rm.recortar_solido

        def _recortar(p, cortadores):         # pendência antiga da OBRA-5 (escada E1 não recorta no 3D)
            try:
                return recortar(p, cortadores)
            except ValueError:
                return p
        rm.recortar_solido = _recortar
        e, _avisos = ep.importar(ep.ler_pasta(os.environ["ESTRUCTO_PASTA_TQS"]), 25.0)
        alvo = next(p for p in e.pavimentos if p.nome == "02-TERREO")
        if nome == "d798_v209_3d":
            from estructo.cena3d import Camera
            from estructo_ui.vista3d.janela import JanelaVista3D
            janela = JanelaVista3D(e, alvo.id, False)
            janela.resize(1400, 850)
            vista = janela.vista
            z = next(i.cota for i in e.instancias() if i.pavimento_id == alvo.id)
            vista.cena.definir_modo("isolado", alvo.id)
            vista.cena.camera = Camera((1.0, 17.26, z - 0.3), (3.6, 19.9, z + 0.9), (0.0, 0.0, 1.0), False)
            vista.renderer.definir_camera(vista.cena.camera)
            vista.desenhar()
            return janela
        janela = JanelaPrincipal()
        janela.resize(1600, 900)
        janela.definir_projeto(Projeto(obra=Obra("OBRA-5 (conferência)", autores=["Eng. Rodrigo"]),
                                       edificios=[e]))
        janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
        combo = janela.barra_topo.pavimento
        combo.setCurrentIndex(combo.findData(alvo.id))
        janela.definir_arranjo("Planta")
        janela.abrir_editor(janela.vista_principal.alvo)
        planta = janela.abas_centrais.currentWidget().plantas["Planta"]
        janela.show()
        from PySide6.QtWidgets import QApplication as _App
        _App.instance().processEvents()
        planta.enquadrar(caixa=(-0.6, 14.8, 11.4, 19.6))
        janela.statusBar().clearMessage()
        return janela
    if nome == "vista3d_secao":                  # I.6c: caixa de corte com as seções cheias e hachuradas
        from estructo.cena3d import Camera
        janela = criar("exemplo_3d")
        propria = janela.abrir_vista3d_em_janela()
        propria.resize(1400, 850)
        vista = propria.vista
        vista.ajustar_caixa_corte((-1.0, -1.0, -1.5), (9.6, 12.5, 4.6))
        vista.cena.camera = Camera((7.0, 5.0, 3.2), (14.5, -3.5, 10.0), (0.0, 0.0, 1.0), False)
        vista.renderer.definir_camera(vista.cena.camera)
        vista.desenhar()
        janela.hide()
        return propria
    if nome == "vista3d_encontro":              # VIS-09: encontro pilar, viga e laje no topo, sem sobreposição
        from estructo.cena3d import Camera
        janela = criar("exemplo_3d")
        propria = janela.abrir_vista3d_em_janela()
        propria.resize(1400, 850)
        vista = propria.vista
        vista.cena.camera = Camera((4.5, 0.0, 2.6), (6.0, -2.2, 4.6), (0.0, 0.0, 1.0), False)
        vista.renderer.definir_camera(vista.cena.camera)
        vista.desenhar()
        janela.hide()
        return propria
    if nome == "vista3d_secao_detalhe":         # I.6c: de perto, pilar e viga cortados com a hachura
        from estructo.cena3d import Camera
        propria = criar("vista3d_secao")
        vista = propria.vista
        vista.cena.camera = Camera((4.5, 0.6, 4.3), (6.3, -1.6, 6.0), (0.0, 0.0, 1.0), False)
        vista.renderer.definir_camera(vista.cena.camera)
        vista.desenhar()
        return propria
    if nome == "estilos_3d":                     # I.6d: caixa Estilos de visualização
        from estructo_ui.janelas.estilos_3d import JanelaEstilos3D
        propria = criar("vista3d_secao")
        janela = propria.parent() or propria
        caixa = JanelaEstilos3D(propria.vista.cena.estilo, propria.vista, propria)
        caixa.abas.setCurrentIndex(1)
        janela.hide()
        return caixa
    if nome.startswith("vista3d_trimble"):       # VIS-T1: janela no layout do Trimble Connect, edifício-modelo
        import os as _os
        from estructo.modelo import arquivo
        from estructo_ui.vista3d.janela import JanelaVista3D
        origem = _os.environ.get("ESTRUCTO_EDIFICIO") or "exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO
        projeto = arquivo.abrir(origem)
        janela = JanelaVista3D(projeto.edificios[0])
        janela.resize(1568, 698)
        v = janela.vista
        janela.vista_padrao(None)
        caso = nome.removeprefix("vista3d_trimble").lstrip("_")
        if caso == "selecao":
            pilar = projeto.edificios[0].pilares[len(projeto.edificios[0].pilares) // 2]
            v.selecionar([pilar.id])
        elif caso == "frontal":
            janela.vista_padrao((0, -1, 0))
        elif caso == "corte":                    # seção cheia (pedido de 27/11: sólida, não casca como no Trimble)
            c = v.cena.caixa()
            v.ajustar_caixa_corte(((c[0] + c[3]) / 2, c[1] + 0.35 * (c[4] - c[1]), c[2] - 0.5),
                                  (c[3] + 0.5, c[4] + 0.5, c[2] + 0.62 * (c[5] - c[2])))
            cam = v.renderer.ren.GetActiveCamera()
            cam.SetFocalPoint((c[0] + c[3]) / 2, c[1] + 0.6 * (c[4] - c[1]), c[2] + 0.45 * (c[5] - c[2]))
            cam.Dolly(2.6)
            v.renderer.ren.ResetCameraClippingRange()
        elif caso in ("corte_livre", "caixas"):  # 28/11/2026: caixa de corte livre, girada 30° em planta
            import math as _m
            c = v.cena.caixa()
            a = _m.radians(30.0)
            eixos = ((_m.cos(a), _m.sin(a), 0.0), (-_m.sin(a), _m.cos(a), 0.0), (0.0, 0.0, 1.0))
            cx, cy = (c[0] + c[3]) / 2, (c[1] + c[4]) / 2
            cu, cv = cx * eixos[0][0] + cy * eixos[0][1], cx * eixos[1][0] + cy * eixos[1][1]
            lu, lv = 0.32 * (c[3] - c[0]), 0.30 * (c[4] - c[1])
            v.ajustar_caixa_corte((cu - lu, cv - lv, c[2] - 0.5), (cu + lu, cv + lv, c[2] + 0.55 * (c[5] - c[2])),
                                  livre=True, eixos=eixos)
            if caso == "caixas":                 # painel «Caixas de corte» com duas caixas salvas
                janela.salvar_caixa("Centro girado 30°")
                janela.caixas_corte[-1].na_prancha = True
                v.ajustar_caixa_corte((c[0] - 0.5, c[1] - 0.5, c[2] - 0.5), (c[3] + 0.5, c[4] + 0.5, c[2] + 3.5))
                janela.salvar_caixa("Térreo inteiro")
                janela.caixas_corte[-1].na_prancha = False
                janela.caixas.montar()
                janela.acoes_trilho["caixas"].trigger()
                janela.ligar_caixa(janela.caixas_corte[0].id)
                janela.caixas.lista.setCurrentRow(0)
            if _os.environ.get("ESTRUCTO_CAIXA_TOPO"):
                janela.vista_padrao((0, 0, 1))
            cam = v.renderer.ren.GetActiveCamera()
            cam.SetFocalPoint(cx, cy, c[2] + 0.3 * (c[5] - c[2]))
            cam.Dolly(1.7)
            v.renderer.ren.ResetCameraClippingRange()
        elif caso.startswith("marcacao"):        # 04/12/2026: marcações escolhidas (grips), movidas e o texto
            def _marcar(janela=janela, v=v, caso=caso):
                janela.marcar(True)
                v.janela.SetSize(v.width(), v.height())     # o quadro fora da tela sai do tamanho do widget
                v.desenhar_agora()
                largura, altura = v.renderer.ren.GetSize()
                cx, cy = largura // 2, altura // 2
                v.comecar_marcacao(cx - 260, cy - 60)
                nuvem = v.terminar_marcacao(cx + 40, cy + 140)
                janela.barra_marcacao.escolher("Texto")
                v.pedir_texto = lambda: "Conferir a viga sobre a escada"
                v.comecar_marcacao(cx + 120, cy + 40)
                texto = v.terminar_marcacao(cx + 220, cy + 170)
                janela.barra_marcacao.escolher("Seta")
                v.comecar_marcacao(cx + 330, cy - 160)
                v.terminar_marcacao(cx + 230, cy - 60)
                janela.barra_marcacao.escolher("Nuvem")
                if caso == "marcacao_texto":
                    v.selecionar_marcacao(texto)
                    return
                if caso.startswith("marcacao_editar"):  # 05/12/2026: duplo clique no texto abre a edição no lugar
                    v.editar_texto_marcacao(texto)
                    v.editor_texto_marcacao.setText("Conferir a viga sobre a escada (V12")
                    if caso == "marcacao_editar_feito":
                        v.editor_texto_marcacao.setText("Conferir a viga V12 sobre a escada")
                        v.confirmar_texto_marcacao()
                    v.desenhar_agora()
                    return
                v.selecionar_marcacao(nuvem)
                if caso == "marcacao_movida":        # arrasto da nuvem inteira e depois do canto de cima à direita
                    v.pegar_marcacao(cx - 110, cy - 60)
                    v.soltar_marcacao(cx - 200, cy - 120)
                    v.pegar_marcacao(cx - 50, cy + 80)
                    v.soltar_marcacao(cx + 10, cy + 160)
                v.desenhar_agora()
            janela._depois_de_mostrar = _marcar
        if _os.environ.get("ESTRUCTO_3D_SOMBRA"):    # 30/11/2026: prévia da sombra do sol no visualizador (pergunta)
            from estructo.geometria.sombra import direcao_sol, projetar
            from estructo_ui.vista3d.malha import malha_de_prismas
            prismas = list(v.cena.mostrados())
            m = malha_de_prismas(prismas)
            z0 = min(p.z0 for p in prismas)
            cor = tuple(float(x) for x in _os.environ["ESTRUCTO_3D_SOMBRA"].split(",")) \
                if "," in _os.environ["ESTRUCTO_3D_SOMBRA"] else (0.70, 0.70, 0.70)
            v.renderer.definir_sombra([(projetar(m.pontos, direcao_sol(), z0), m.triangulos, cor)])
        v.desenhar()
        return janela
    if nome == "vista3d_cor":                    # I.6: janela própria com pilares em cor e lajes transparentes
        janela = criar("vista3d")
        e = janela.projeto.edificios[0]
        propria = janela.abrir_vista3d_em_janela()
        propria.resize(1400, 850)
        v = propria.vista
        v.cena.definir_cor([p.id for p in e.pilares], (0.80, 0.33, 0.16))
        v.cena.definir_transparencia([la.id for pav in e.pavimentos for la in pav.lajes])
        v.desenhar()
        janela.hide()
        return propria
    if nome == "vista3d_corte":                  # I.4: pilar selecionado pela árvore e caixa de corte no térreo
        janela = criar("vista3d")
        vista = janela.vista_principal.vista3d
        e = janela.projeto.edificios[0]
        janela.selecionar_na_arvore(("pilar", e.id, e.pilares[0].id))
        caixa = vista.cena.caixa()
        vista.ajustar_caixa_corte((caixa[0] - 0.5, caixa[1] - 0.5, caixa[2] - 0.5),
                                  ((caixa[0] + caixa[3]) / 2 + 2.0, caixa[4] + 0.5, caixa[5] * 0.6))
        return janela
    if nome in ("vista3d", "modelador_3d"):     # I.3: Estrutura 3D na tela inicial e janela 3D do modelador
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janela_principal import JanelaPrincipal
        from tools.ensaio_renderer.capturas_cena import edificio_modelo
        janela = JanelaPrincipal()
        janela.resize(1600, 900)
        e = edificio_modelo()
        e.nome = "Torre"
        janela.definir_projeto(Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]), edificios=[e]))
        janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
        if nome == "modelador_3d":
            janela.barra_topo.pavimento.setCurrentIndex(3)
            janela.definir_arranjo("Planta e 3D")
            janela.abrir_editor(janela.vista_principal.alvo)
        janela.statusBar().clearMessage()
        return janela
    if nome == "editor_em_aba":
        janela = criar("navegador")
        janela.abrir_editor(janela.vista_principal.alvo)
        return janela
    if nome in ("aba_pilares", "aba_vigas", "aba_cargas"):   # D.2L: abas de lançamento por elemento
        janela = criar("aba_modelo")
        if nome == "aba_cargas":
            janela.trocar_etapa(3)
        else:
            janela.ribbon.setCurrentIndex(1 if nome == "aba_pilares" else 2)
        janela.statusBar().clearMessage()
        return janela
    if nome == "aba_tqs":                          # T.8 (05/12/2026): TQS › Promover a ferros
        janela = criar("aba_modelo")
        janela.trocar_etapa(8)                     # BIM
        janela.mostrar_aba("TQS")
        janela.statusBar().clearMessage()
        return janela
    if nome in ("aba_ver", "tema_escuro"):          # D.2M: aba Ver, planta e elevação, tema escuro
        if nome == "tema_escuro":
            from PySide6.QtWidgets import QApplication
            from estructo_ui.tema.qt import aplicar_tema
            aplicar_tema(QApplication.instance(), "escuro")
        janela = criar("aba_modelo")
        janela.definir_arranjo("Planta e elevação")
        janela.ribbon.setCurrentIndex(janela.ribbon.count() - 1 if nome == "aba_ver" else 0)
        janela.statusBar().clearMessage()
        return janela
    if nome == "parametros_visualizacao":
        from estructo.modelo import Projeto
        from estructo_ui.janelas.parametros_visualizacao import JanelaParametrosVisualizacao
        janela = JanelaParametrosVisualizacao(Projeto())
        janela.lista.setCurrentRow(1)
        return janela
    if nome == "padroes_titulo":     # 07/11/2026: prefixo, sufixo e nota por tipo de elemento
        from estructo.modelo import Projeto
        from estructo_ui.janelas.titulos import JanelaPadroesTitulo
        projeto = Projeto()
        projeto.padroes_titulo[0].nota = "fck 40 MPa"
        janela = JanelaPadroesTitulo(projeto, "Pilar")
        janela.campos["Pilar"]["sufixo"].setText("-A")
        return janela
    if nome == "aba_modelo":      # D.2J: duplo clique no pavimento, aba Modelo, filtro e processar travado
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        projeto = Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]))
        adicionar_edificio(projeto, Edificio("Torre", "Residencial", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, -2.88, "Tipo", repeticoes=8)]))
        janela.definir_projeto(projeto)
        torre = janela.nos["Edifícios"].child(0)
        janela.arvore.expandAll()
        janela.arvore.doubleClicked.emit(janela.pavimentos_do_edificio(torre)[0].index())
        janela.definir_filtro_selecao(("Vigas",))
        janela.processar()
        janela.painel_ocorrencias.raise_()
        return janela
    if nome == "propriedades_pilar_plantas":   # D.2K: nasce/morre do pilar (grupos de cima recolhidos)
        janela = criar("propriedades_pilar")
        for grupo in ("Identificação", "Seção"):
            janela.inspector.grupos[grupo].botao.setChecked(False)
        return janela
    if nome in ("propriedades_pilar", "propriedades_viga"):   # D.2K: elemento no painel Propriedades
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, Secao, adicionar_edificio
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        projeto = Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]),
                          secoes=[Secao("P 25x60", "retangular", {"b": 0.25, "h": 0.60}),
                                  Secao("V 14x50", "retangular", {"b": 0.14, "h": 0.50})])
        adicionar_edificio(projeto, Edificio("Torre", "Residencial", pavimentos=[
            Pavimento("Fundação", -1.5, 1.5, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
            Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8), Pavimento("Cobertura", 26.04, 3.0, "Cobertura")]))
        janela.definir_projeto(projeto)
        combo = janela.barra_topo.pavimento
        combo.setCurrentIndex(combo.findData(projeto.edificios[0].pavimentos[2].id))   # Tipo
        janela.trocar_etapa(2)
        comando = "modelagem.pilar" if nome == "propriedades_pilar" else "modelagem.viga"
        for _ in range(3 if nome == "propriedades_pilar" else 2):
            janela.registro.executar(comando)
            if nome == "propriedades_viga":
                janela.barra_opcoes.campos["secao"].setCurrentIndex(1)
            janela.barra_opcoes.aceitar()
        janela.barra_opcoes.cancelar()
        janela.statusBar().clearMessage()
        return janela
    if nome == "contexto":
        from PySide6.QtCore import QItemSelectionModel
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, Secao
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.definir_projeto(Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]), edificios=[
            Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                          Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])],
            secoes=[Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60})]))
        torre = janela.nos["Edifícios"].child(0)
        primeiro = janela.pavimentos_do_edificio(torre)[0]
        janela.arvore.selectionModel().select(primeiro.index(), QItemSelectionModel.SelectionFlag.ClearAndSelect)
        janela.registro.executar("modelagem.viga")
        return janela
    if nome == "inspector":
        from PySide6.QtCore import QItemSelectionModel
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.arvore.selectionModel().select(janela.item_projeto.index(),
                                              QItemSelectionModel.SelectionFlag.ClearAndSelect)
        return janela
    if nome == "novo_projeto":
        from estructo_ui.janelas.projeto import AssistenteNovoProjeto
        assistente = AssistenteNovoProjeto()
        assistente.show()
        assistente.next()
        assistente.next()
        return assistente
    if nome == "edificio":
        from estructo.modelo import Edificio, Pavimento
        from estructo_ui.janelas.edificio import JanelaEdificio
        exemplo = Edificio("Torre (exemplo)", "Residencial", pavimentos=[
            Pavimento("Fundação", -1.5, 1.5, "Fundação"),
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
            Pavimento("Ático", 26.04, 2.7, "Ático"), Pavimento("Cobertura", 28.74, 3.0, "Cobertura")])
        janela = JanelaEdificio(exemplo)
        janela.tabela.selectRow(1)
        janela.abas.setCurrentIndex(2)      # Pavimentos
        return janela
    if nome == "edificio_sapatas":
        janela = criar("edificio")
        janela.fundacao.setCurrentText("Sapatas")
        janela.botoes_modelo["VI"].setChecked(True)
        janela.tabela.selectRow(2)
        janela.abas.setCurrentIndex(4)      # Cobrimentos
        return janela
    if nome == "vento":     # D.2Q: clique no mapa de isopletas, sugestão confirmada
        janela = criar("edificio")
        janela.resize(1180, 640)
        janela.abas.setCurrentIndex(5)      # Vento
        janela.mapa_vento.escolher(700.0, 380.0)
        janela.usar_sugestao_v0()
        janela.categoria.setCurrentIndex(janela.categoria.findData("IV"))
        return janela
    if nome == "casos_vento":   # VEN-02: tabela de casos de vento e Ca
        janela = criar("vento")
        janela.resize(1180, 820)
        m = janela.tabela_vento.modelo
        for linha, ca in enumerate(("1,35", "1,35", "1,20", "1,20")):
            m.setData(m.index(linha, 1), ca)
        return janela
    if nome in ("processamento", "processamento_pavimento"):   # D.2P: plano global e trava do pavimento
        from estructo.modelo import Edificio, Pavimento
        from estructo.modelo.elementos import Viga
        from estructo.modelo.emissao import Folha, emitir
        from estructo.processamento import PAVIMENTO, registrar_global
        from estructo_ui.janelas.processamento import JanelaProcessamento
        tipo = Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)
        tipo.vigas = [Viga("V1")]
        e = Edificio("Torre (exemplo)", "Residencial", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), tipo, Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
        e.folhas = [Folha("Formas — Tipo"), Folha("Formas — Térreo")]
        emitir(e.folhas[0], "07/11/2026")
        registrar_global(e, e.processamento, 12, "07/11/2026")
        tipo.vigas[0].h = 0.50                     # forma do Tipo alterada depois do global
        if nome == "processamento":
            return JanelaProcessamento(e)
        return JanelaProcessamento(e, PAVIMENTO, e.pavimentos[0].id)
    if nome == "recentes":
        import tempfile
        from datetime import datetime
        from PySide6.QtCore import QSettings
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto
        from estructo_ui import recentes as rec
        from estructo_ui.janela_principal import JanelaPrincipal
        cfg = QSettings(str(Path(tempfile.mkdtemp()) / "c.ini"), QSettings.Format.IniFormat)
        for k, (obra, edificios) in enumerate((("Residencial exemplo", (("Torre A", 18), ("Torre B", 12))),
                                                ("Galpão Industrial", (("Galpão", 1),)),
                                                ("Clínica Centro", (("Bloco 1", 4), ("Garagem", 2))))):
            p = Projeto(obra=Obra(obra), edificios=[Edificio(n, pavimentos=[
                Pavimento("Tipo", 0.0, 3.0, "Tipo", repeticoes=a)]) for n, a in edificios])
            rec.registrar(cfg, p, f"D:/Projetos/{obra}.estructo.json", datetime(2026, 11, 5 + k, 9 + k, 30))
        janela = JanelaPrincipal(configuracoes=cfg)
        janela.atualizar_estado_do_projeto()
        return janela
    if nome == "novo_edificio":
        from estructo_ui.janelas.novo_edificio import DialogoNovoEdificio
        return DialogoNovoEdificio()
    if nome == "unidades":
        from estructo.modelo import Projeto
        from estructo_ui.janelas.unidades import JanelaUnidades
        janela = JanelaUnidades(Projeto())
        janela.definir_casas("comprimento", 2)
        return janela
    if nome == "materiais":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO, JanelaMateriais
        janela = JanelaMateriais(Projeto(obra=Obra("exemplo"), materiais=list(BIBLIOTECA_PADRAO)))
        janela.tabela.selectRow(1)
        return janela
    if nome == "secoes":
        from estructo.modelo import Obra, Projeto, Secao
        from estructo_ui.janelas.secoes import JanelaSecoes
        return JanelaSecoes(Projeto(obra=Obra("exemplo"), secoes=[
            Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60}),
            Secao("VT 20x60", "T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10})]))
    if nome == "durabilidade":
        from estructo.modelo import Incendio, Obra, Projeto, RegiaoDurabilidade
        from estructo_ui.janelas.durabilidade import JanelaDurabilidade
        return JanelaDurabilidade(Projeto(obra=Obra("exemplo"), regioes=[
            RegiaoDurabilidade("Superestrutura", "II"),
            RegiaoDurabilidade("Fundação", "III", cobrimentos_usuario={"em contato com o solo": 50.0},
                               justificativa="exemplo: exigência do contratante")],
            incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)")))
    if nome == "central_filtrada":
        from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.criterios import JanelaCriterios
        e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
        janela = JanelaCriterios(Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]), edificios=[e],
                                         criterios=[Criterio("inercia_vigas", 0.35, autor="Eng. Rodrigo")]),
                                 assunto="Estabilidade",
                                 chaves=("inercia_pilares", "inercia_vigas", "inercia_lajes", "gama_z_nos_fixos"))
        janela.lista.selectRow(4)   # redução de rigidez das vigas
        return janela
    if nome == "busca":
        from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.definir_projeto(Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]), edificios=[
            Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                          Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])],
            materiais=[Material("C30", "concreto", 30.0)],
            secoes=[Secao("V 20x60", "retangular", {"b": 0.2, "h": 0.6})]))
        janela.show()
        janela.barra_topo.pesquisa.setText("viga")
        janela._atualizar_busca("viga")
        janela._popup_para_captura = janela.completador.popup()
        return janela
    if nome == "funcionalidades":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades
        return JanelaFuncionalidades(Projeto(obra=Obra("exemplo"), funcionalidades=["incendio", "protensao"]))
    if nome == "tabela_cargas":
        import tempfile
        from estructo.cargas.biblioteca import ler_arquivo
        from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
        from tests.test_biblioteca_cargas import SINTETICO   # valores fictícios: o arquivo real fica fora do Git
        caminho = Path(tempfile.mkdtemp()) / "TABELA-EXEMPLO.DAT"
        caminho.write_bytes(SINTETICO.encode("cp1252"))
        janela = JanelaTabelaCargas(ler_arquivo(caminho), "TQS")
        janela.arvore.setCurrentItem(janela.arvore.topLevelItem(0).child(3))
        return janela
    if nome == "lancadores":
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.trocar_etapa(4)
        janela.ribbon.setCurrentIndex(2)
        return janela
    if nome == "criterios":
        from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.criterios import JanelaCriterios
        e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
        janela = JanelaCriterios(Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]), edificios=[e], criterios=[
            Criterio("inercia_vigas", 0.5, "escritório", autor="Eng. Rodrigo", data="05/11/2026"),
            Criterio("inercia_vigas", 0.35, "pavimento", e.pavimentos[0].id, "Eng. Rodrigo", "05/11/2026")]))
        janela.lista.selectRow(4)
        return janela
    if nome == "biblioteca":
        from estructo.modelo import Criterio, Material, Obra, Projeto
        from estructo.modelo.biblioteca import Biblioteca
        from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca
        projeto = Projeto(obra=Obra("exemplo"), materiais=[Material("C30", "concreto", 30.0),
                                                           Material("CA-50", "aço passivo", 500.0, None, 78.5)],
                          criterios=[Criterio("gama_c", 1.5, "escritório")])
        lida = Biblioteca("Escritório (exemplo)", [Material("C30", "concreto", 30.0),
                                                   Material("CA-50", "aço passivo", 500.0, 200000.0, 78.5),
                                                   Material("C40", "concreto", 40.0)],
                          [Criterio("gama_c", 1.4, "escritório"), Criterio("flecha_denominador", 300.0, "escritório")])
        return JanelaAplicarBiblioteca(projeto, lida)
    if nome == "configuracoes":
        from PySide6.QtCore import QSettings
        from estructo_ui.comandos import RegistroComandos
        from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
        from estructo_ui.preferencias import Preferencias
        import tempfile
        temporario = QSettings(str(Path(tempfile.mkdtemp()) / "c.ini"), QSettings.Format.IniFormat)
        return JanelaConfiguracoes(Preferencias(), RegistroComandos(temporario))
    if nome == "camadas":
        from estructo.desenho import camadas as cm
        from estructo_ui.janelas.camadas import JanelaCamadas
        exemplo = ("VIGAS,1,0,7\nPILNASC,2,0,13\nPILARES,3,0,13\nPILHACH,6,0,2\nNOMEPIL,9,0,113\n"
                   "SECVIGA2,18,2,40\nDESNIVEL,60,0,5\nDESNIVEL,61,0,5\nEIXOS,205,0,170\n")
        return JanelaCamadas({"formas": cm.ler_texto(exemplo, "formas", "exemplo sintético")})
    if nome in ("colocar_pilar", "area_1920", "area_maxima", "ribbon_minimizado"):   # D.2R
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        projeto = Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]))
        adicionar_edificio(projeto, Edificio("Torre", "Residencial", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)]))
        projeto.secoes = projeto.secoes or []
        janela.definir_projeto(projeto)
        torre = janela.nos["Edifícios"].child(0)
        janela.arvore.expandAll()
        janela.arvore.doubleClicked.emit(janela.pavimentos_do_edificio(torre)[0].index())
        if nome != "colocar_pilar":
            janela.resize(1920, 1080)
        janela.minimizar_ribbon(False)   # a preferência gravada por outra captura não vale aqui
        if nome == "colocar_pilar":
            janela.registro.executar("modelagem.pilar")
        elif nome == "area_maxima":
            janela.area_maxima()
        elif nome == "ribbon_minimizado":
            janela.minimizar_ribbon(True)
        janela.statusBar().clearMessage()
        return janela
    if nome == "menu_ferramentas":   # Ferramentas: etapa da ribbon desde 09/11/2026 (era o menu do D.2N)
        janela = criar("etapas")
        janela.registro.executar("etapa.11")
        return janela
    if nome in ("anotacoes", "compatibilizacao", "pasta_compatibilizacao"):   # D.2O.1
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
        from estructo.modelo.anotacoes import Anotacao
        projeto = Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]))
        e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                         Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])
        adicionar_edificio(projeto, e)
        tipo = e.pavimentos[1].id
        e.anotacoes = [
            Anotacao("Furo para tubulação de esgoto na V12", "Conferir posição do furo com o projeto hidráulico.",
                     "Verificação", "Pendente", "Eng. Rodrigo", "07/11/2026", "Modelador", "", "V12", tipo),
            Anotacao("Confirmar sobrecarga da área técnica", "Cliente informar equipamentos da cobertura.",
                     "Informação ao cliente", "Em análise", "Eng. Rodrigo", "06/11/2026", "Vista 3D"),
            Anotacao("Rebaixo do banheiro da suíte", "", "Correção", "Resolvida", "Eng. Rodrigo", "05/11/2026",
                     "Prancha", "", "L4", tipo),
            Anotacao("Shaft cruzando a V5", "Desviar o shaft ou prever furo com reforço.", "Dúvida", "Pendente",
                     "Eng. Rodrigo", "07/11/2026", "Vista 3D", "EST × HID", "V5", tipo),
            Anotacao("Prumada de águas pluviais no P8", "", "Verificação", "Em análise", "Eng. Rodrigo",
                     "07/11/2026", "Modelador", "EST × HID", "P8", tipo),
        ]
        if nome == "pasta_compatibilizacao":
            from estructo_ui.janela_principal import JanelaPrincipal
            janela = JanelaPrincipal()
            janela.definir_projeto(projeto)
            janela.minimizar_ribbon(False)
            torre = janela.nos["Edifícios"].child(0)
            janela.arvore.expandAll()
            pasta = next(torre.child(i) for i in range(torre.rowCount())
                         if torre.child(i).data()[-1] == "compatibilizacao")
            janela.arvore.setCurrentIndex(pasta.index())
            janela.statusBar().clearMessage()
            return janela
        from estructo_ui.janelas.anotacoes import JanelaAnotacoes
        return JanelaAnotacoes(projeto, e, "EST × HID" if nome == "compatibilizacao" else "")
    if nome in ("lista_emissao", "criar_folha", "pasta_desenhos"):   # D.2O.2
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
        from estructo.modelo.emissao import Folha, emitir, marcar_alterada
        projeto = Projeto(obra=Obra("Residencial exemplo", autores=["Eng. Rodrigo"]))
        e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                         Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
                                                         Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
        adicionar_edificio(projeto, e)
        ter, tipo, cob = (p.id for p in e.pavimentos)
        e.folhas = [Folha("Formas — Térreo", "Formas", "A1", ter), Folha("Formas — Tipo", "Formas", "A1", tipo),
                    Folha("Formas — Cobertura", "Formas", "A1", cob, "Aguardando emissão"),
                    Folha("Locação — Térreo", "Locação", "A1", ter), Folha("Armação de vigas — Tipo",
                                                                           "Armação de vigas", "A0", tipo),
                    Folha("Detalhes gerais", "Detalhes", "A2")]
        emitir(e.folhas[0], "03/11/2026")
        emitir(e.folhas[3], "03/11/2026")
        marcar_alterada(e.folhas[3])
        emitir(e.folhas[1], "05/11/2026")
        if nome == "lista_emissao":
            from estructo_ui.janelas.emissao import JanelaListaEmissao
            return JanelaListaEmissao(projeto, e)
        if nome == "criar_folha":
            from estructo_ui.janelas.emissao import DialogoCriarFolha
            d = DialogoCriarFolha(e, tipo)
            d.conteudo.setCurrentText("Armação de lajes")
            return d
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.definir_projeto(projeto)
        janela.minimizar_ribbon(False)
        janela.selecionar_na_arvore(("grupo", e.id, tipo, "desenhos"))
        janela.trocar_etapa(7)
        janela.statusBar().clearMessage()
        return janela
    if nome == "criterios_pranchas":   # D.2O.3
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.criterios_pranchas import JanelaCriteriosPranchas
        return JanelaCriteriosPranchas(Projeto(obra=Obra("Residencial exemplo")))
    if nome in ("etapa_geotecnia", "etapa_protensao"):   # D.2O.4 (ADR-0003 rev. 3)
        janela = criar("etapas")
        janela.minimizar_ribbon(False)
        janela.trocar_etapa(9 if nome == "etapa_geotecnia" else 10)
        if nome == "etapa_geotecnia":
            janela.ribbon.setCurrentIndex(1)   # Contenções
        janela.statusBar().clearMessage()
        return janela
    raise SystemExit(f"tela desconhecida: {nome}")


def main() -> None:
    nome, destino = sys.argv[1], Path(sys.argv[2])
    # capturas sempre com as configurações de fábrica (ribbon aberto etc.), nunca com as do usuário da máquina
    import tempfile

    from PySide6.QtCore import QSettings
    limpo = tempfile.mkdtemp()
    for formato in (QSettings.Format.NativeFormat, QSettings.Format.IniFormat):
        QSettings.setPath(formato, QSettings.Scope.UserScope, limpo)
    app = QApplication.instance() or QApplication(sys.argv)
    aplicar_tema(app, os.environ.get("ESTRUCTO_TEMA") or None)
    from estructo_ui.janelas.insercao import JanelaInsercao
    JanelaInsercao.exec = lambda self: 1          # MOD-17: nas capturas a janela de inserção aceita os valores lembrados
    tela = criar(nome)
    estilo_3d = os.environ.get("ESTRUCTO_3D_ESTILO")      # 30/11/2026: «bim» liga o estilo Detalhe BIM da janela 3D
    if estilo_3d and hasattr(tela, "estilo") and hasattr(tela.estilo, "findData"):
        tela.estilo.setCurrentIndex(tela.estilo.findData(estilo_3d))
        alvo = os.environ.get("ESTRUCTO_3D_ALVO")           # "x,y,z;dx,dy,dz": câmera perto de um ponto
        if alvo:
            from dataclasses import replace as _rep
            a, d = (tuple(float(v) for v in t.split(",")) for t in alvo.split(";"))
            tela.vista.cena.camera = _rep(tela.vista.cena.camera, alvo=a, posicao=tuple(x + y for x, y in zip(a, d)))
            tela.vista.cena.renderer.definir_camera(tela.vista.cena.camera)
        tela.vista.desenhar()
    elif estilo_3d == "bim" and hasattr(tela, "definir_detalhe_bim"):     # janela 3D única (01/12/2026)
        tela.definir_detalhe_bim(True)
    tela.show()
    for _ in range(5):
        app.processEvents()
    depois = getattr(tela, "_depois_de_mostrar", None)     # 04/12/2026: o que precisa da vista já na tela (pixels)
    if depois is not None:
        depois()
        for _ in range(5):
            app.processEvents()
    destino.parent.mkdir(parents=True, exist_ok=True)
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        # com OpenGL na tela (vista 3D), o grab do widget não pega o desenho do VTK: captura a tela
        import time
        for _ in range(20):
            app.processEvents()
            time.sleep(0.05)
        imagem = app.primaryScreen().grabWindow(tela.winId())
    else:
        imagem = tela.grab()
        # Q.8a e U.12a: vistas 3D (bloco, interação do pilar) desenhadas fora da tela pelo VTK, coladas na posição
        from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
        from PySide6.QtGui import QPainter as _Pintor
        from estructo_ui.vista3d.widget import Vista3D as _V3
        for v3 in ([tela] if isinstance(tela, _V3) else []) + tela.findChildren(_V3):
            # 23/11/2026: a vista 3D comum (ferros em 3D) também, pelo quadro fora da tela do VTK
            if v3.na_tela or not v3.isVisibleTo(tela) and v3 is not tela:
                continue
            from estructo_ui.blocos.vista3d_bloco import Vista3DBloco as _B
            # 28/11/2026: a vista no estilo do Trimble sai com o antisserrilhado da tela (MSAA 8, Vista3D na tela), para
            # a comparação lado a lado mostrar as arestas como o Eng. Rodrigo as vê
            v3.janela.SetMultiSamples(8 if getattr(v3.renderer, "aparencia_trimble", False) else 0)
            quadro = _B.imagem(type("J", (), {"janela": v3.janela})(), v3.width(), v3.height())
            pintor = _Pintor(imagem)
            pintor.drawImage(v3.mapTo(tela, v3.rect().topLeft()), quadro)
            # 28/11/2026: barras flutuantes por cima do VTK (janela nativa própria, como a barra da seleção no estilo
            # do Trimble) entram por cima do quadro, na posição em que aparecem
            from PySide6.QtCore import Qt as _Qt
            from PySide6.QtWidgets import QWidget as _W
            for filho in v3.findChildren(_W):
                if filho.testAttribute(_Qt.WidgetAttribute.WA_NativeWindow) and filho.isVisible() \
                        and filho.objectName().startswith("tc_"):
                    pintor.drawPixmap(filho.mapTo(tela, filho.rect().topLeft()), filho.grab())
            pintor.end()
        for v3 in tela.findChildren(Vista3DBloco):
            if not v3.isVisibleTo(tela):              # U.12f2: vista 3D em aba escondida não entra na captura
                continue
            pintor = _Pintor(imagem)
            pintor.drawImage(v3.mapTo(tela, v3.rect().topLeft()), v3.imagem(v3.width(), v3.height()))
            pintor.end()
    popup = getattr(tela, "_popup_para_captura", None)
    if popup is not None and (popup.isVisible() or getattr(tela, "_ancora_popup", None) is not None):
        # janela flutuante (lista da busca): desenhada por cima, na posição em que aparece
        from PySide6.QtGui import QPainter
        pintor = QPainter(imagem)
        ancora = getattr(tela, "_ancora_popup", None)
        if ancora is not None:   # menu: abaixo do botão, alinhado à esquerda
            canto = ancora.mapTo(tela, ancora.rect().bottomLeft())
        else:
            campo = tela.barra_topo.pesquisa   # sem gerenciador de janelas a lista não se posiciona sozinha
            canto = campo.mapTo(tela, campo.rect().bottomRight())
            canto.setX(canto.x() - popup.width())
        pintor.drawPixmap(canto, popup.grab())
        pintor.end()
    imagem.save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
