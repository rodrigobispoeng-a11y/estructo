"""Tempo de abertura das janelas de configuração, critérios, calculadoras e resultados (RR.11, 15/12/2026): do clique
(chamada do método da janela principal) até a 1ª pintura da janela nova, que então se fecha. Repete N vezes (a 1ª
abertura paga as importações; a meta vale para todas).

    xvfb-run -a python tools/bench/medir_janelas.py <raiz> <obra.estr> <saida.json> [n] [filtro]

Sem DISPLAY o Qt offscreen renderiza o 3D em software (tempos falsos): usar xvfb. Saída: {janela: [s, s, ...]}.
`filtro`: só os métodos cujo nome contém o texto. `ESPERA` (s, padrão 20): espera a pré-carga do app antes de medir. `PERFIL=1`: cProfile de cada abertura em <saida>.<método>.txt. A obra entra por parâmetro e a saída fica fora do repositório."""
import json
import os
import sys
import time

METODOS = [
    ("editar_criterios", ()), ("editar_criterios_pranchas", ()), ("abrir_configuracoes", ()),
    ("editar_materiais", ()), ("editar_secoes", ()), ("editar_casos_carga", ()), ("editar_tabela_cargas", ()),
    ("editar_durabilidade", ()), ("editar_unidades", ()), ("editar_camadas", ()), ("editar_estilos_planta", ()),
    ("editar_estilos_anotacao", ()), ("editar_estilo_cota", ()), ("editar_estilos_plotagem", ()),
    ("editar_esquema_plotagem", ()), ("editar_estilo_perspectivas", ()), ("editar_parametros_visualizacao", ()),
    ("editar_nomenclatura_folhas", ()), ("editar_lista_emissao", ()), ("editar_config_dwg", ()),
    ("editar_precos_materiais", ()), ("editar_funcionalidades", ()),
    ("abrir_calculadora_molas", ()), ("abrir_calculadora_laje", ()), ("abrir_calculadora_viga", ()), ("abrir_calculadora_pilar", ()),
    ("abrir_calculadora_sapata", ()), ("abrir_calculadora_bloco", ()), ("abrir_calculadora_estaca", ()),
    ("abrir_conversor_unidades", ()), ("abrir_calculadora_puncao", ()), ("abrir_calculadora_escada", ()), ("abrir_calculadora_muro", ()),
    ("abrir_calculadora_alavanca", ()), ("abrir_calculadora_chumbamento", ()), ("abrir_calculadora_vpro", ()),
    ("abrir_calculadora_furo_viga", ()), ("abrir_calculadora_consolo", ()), ("abrir_calculadora_calice", ()), ("abrir_calculadora_dente", ()), ("abrir_calculadora_ligacao", ()),
    ("mostrar_somatorio_cargas", ()), ("mostrar_janela_consistencia", ()),
]   # resultados de vigas/pilares/fundações: sem o global, o botão processa (não é abertura de janela)


if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    filtro = sys.argv[5] if len(sys.argv) > 5 else ""
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtCore import QEvent, QObject, QTimer
    from PySide6.QtWidgets import QApplication, QWidget
    app = QApplication.instance() or QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)                 # como o app: sem ele, a coleta do Python dá picos de 0,5 s
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto = arquivo.abrir(obra)
    janela = JanelaPrincipal()
    janela.definir_projeto(projeto, obra)
    janela.resize(1600, 1000)
    janela.show()
    fim = time.perf_counter() + float(os.environ.get("ESPERA", "20"))     # pré-carga do app em segundo plano
    while time.perf_counter() < fim:
        app.processEvents()
        time.sleep(0.01)

    class Pintura(QObject):
        """A 1ª pintura de uma janela de topo nova depois do início: grava o tempo e fecha a janela."""

        def __init__(self):
            super().__init__()
            self.antes, self.t0, self.t = set(), 0.0, None

        def eventFilter(self, obj, ev):
            if self.t is None and ev.type() == QEvent.Type.Paint and isinstance(obj, QWidget):
                topo = obj.window()
                if topo is not janela and id(topo) not in self.antes and topo.isVisible():
                    self.t = time.perf_counter() - self.t0
                    QTimer.singleShot(0, topo.close)
            return False

    filtro_pintura = Pintura()
    app.installEventFilter(filtro_pintura)
    resultado = {}
    for nome, args in METODOS:
        if filtro and filtro not in nome:
            continue
        metodo = getattr(janela, nome, None)
        if metodo is None:
            resultado[nome] = "sem o método"
            continue
        tempos = []
        for _ in range(n):
            filtro_pintura.antes = {id(w) for w in app.topLevelWidgets() if w.isVisible()}
            filtro_pintura.t = None
            vigia = QTimer()
            vigia.setSingleShot(True)
            vigia.timeout.connect(lambda: [w.close() for w in app.topLevelWidgets()
                                           if w is not janela and w.isVisible()])
            vigia.start(60000)
            perfil = None
            if os.environ.get("PERFIL"):
                import cProfile
                perfil = cProfile.Profile()
                perfil.enable()
            filtro_pintura.t0 = time.perf_counter()
            try:
                metodo(*args)
            except Exception as erro:              # noqa: BLE001 (janela que não abre nesta obra: anota e segue)
                tempos.append(f"erro: {type(erro).__name__}: {str(erro)[:120]}")
                break
            fim = time.perf_counter() + 30
            while filtro_pintura.t is None and time.perf_counter() < fim:
                app.processEvents()
            vigia.stop()
            if perfil is not None:
                perfil.disable()
                import io
                import pstats
                texto = io.StringIO()
                pstats.Stats(perfil, stream=texto).sort_stats("cumulative").print_stats(40)
                with open(f"{saida}.{nome}.txt", "w", encoding="utf-8") as f:
                    f.write(texto.getvalue())
            tempos.append(round(filtro_pintura.t, 3) if filtro_pintura.t is not None else "sem janela")
            for w in app.topLevelWidgets():
                if w is not janela and w.isVisible():
                    w.close()
            for _ in range(20):
                app.processEvents()
        resultado[nome] = tempos
        print(nome, tempos, flush=True)
        with open(saida, "w", encoding="utf-8") as f:
            json.dump(resultado, f, indent=1, ensure_ascii=False)
    os._exit(0)
