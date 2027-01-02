"""Levantamento medido das aberturas da interface (frente JA, 15/12/2026): menus, troca de etapa e de aba da ribbon,
janelas de configurações e critérios, janelas de propriedades dos elementos e calculadoras, numa obra aberta no
modelador, como o usuário faz.

Cada abertura é medida da chamada até a 1ª volta de eventos que vê a janela nova visível (já depois do 1º quadro dela),
em série (1ª vez e P50 das seguintes); «livre» é quando a linha da tela para de ficar ocupada (> 16 ms) depois disso (o que a janela
monta aos poucos), e o «ocupado depois» é o maior bloqueio no 1 s seguinte. Funciona
com janela modal (exec) e não modal: um relógio de 0 ms vigia as janelas de topo novas, mede e fecha (reject/hide).
Sem perfilador. Metas do plano diretor (12/12): comando ≤ 50 ms; janela abrindo ≤ 0,3 s (como as folhas).

Uso: xvfb-run -a python medir_aberturas.py <raiz> <obra.estr> <saida.json> [n=5] [grupos=menus,janelas,propriedades,calculadoras]
Variáveis: SO=<id1,id2> mede só esses comandos; PAV=<parte do nome> escolhe o pavimento do modelador; ESPERA_MS
(20000) é a espera depois de abrir a obra; AQUECER=1 aquece as fontes como o app.py (JA.24); SOLTAS=1 anota os widgets mostrados como janela do sistema sem
serem janelas (mostrados antes de ter pai, JA.30), por classe e nome, em «janelas soltas». A Estabilidade global fica de fora: ela processa o pórtico (não é abertura)."""
import sys, time, os, json
RAIZ, ARQ, SAIDA = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 5
GRUPOS = set((sys.argv[5] if len(sys.argv) > 5 else "menus,janelas,propriedades,calculadoras").split(","))
SO = set(filter(None, os.environ.get("SO", "").split(",")))
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QToolButton
from PySide6.QtCore import QEvent, QEventLoop, QTimer
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela; prioridade_tela.instalar()
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo_ui import pre_carga                 # JA.8f: como o app.py (scipy e VTK numa linha à parte na partida)
pre_carga.iniciar()
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal

SOLTAS = {}
if os.environ.get("SOLTAS"):                      # JA.30: widget mostrado antes de ter pai vira janela do sistema
    from PySide6.QtCore import QObject, Qt
    from PySide6.QtWidgets import QMainWindow, QWidget

    class _Soltas(QObject):
        TIPOS_JANELA = (Qt.WindowType.Popup, Qt.WindowType.ToolTip, Qt.WindowType.Dialog, Qt.WindowType.Tool,
                        Qt.WindowType.SplashScreen, Qt.WindowType.Drawer, Qt.WindowType.Sheet)

        def eventFilter(self, obj, ev):             # noqa: N802 (Qt)
            if ev.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() \
                    and not isinstance(obj, (QDialog, QMainWindow, QMenu)) \
                    and obj.windowType() not in self.TIPOS_JANELA:
                k = f"{type(obj).__module__}.{type(obj).__name__} «{obj.objectName()}»"
                SOLTAS[k] = SOLTAS.get(k, 0) + 1
            return False
    _soltas = _Soltas()
    app.installEventFilter(_soltas)

R = {"main": os.popen(f"git -C {RAIZ} rev-parse --short HEAD").read().strip(), "obra": os.path.basename(ARQ), "n": N}


def pq(v, q):
    v = sorted(v); k = (len(v) - 1) * q / 100.0; i = int(k); j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)


def bombear(ms=300):
    fim = time.perf_counter() + ms / 1000; maior = 0.0
    while time.perf_counter() < fim:
        t = time.perf_counter()
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        # JA.8e (19/12/2026): o processEvents não apaga os objetos do deleteLater (o laço do app.exec apaga): sem isto
        # cada janela medida ficava viva e as aberturas seguintes ficavam mais lentas (Critérios: +4 mil widgets cada)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        maior = max(maior, (time.perf_counter() - t) * 1000)
        time.sleep(0.002)
    return maior


def gravar():
    json.dump(R, open(SAIDA, "w", encoding="utf-8"), indent=1, ensure_ascii=False)   # Windows: cp1252 quebrava no «⚙»


def visiveis():
    return {id(w): w for w in app.topLevelWidgets() if w.isVisible()}


class Vigia:
    """Relógio de 0 ms: acha a janela de topo nova. O Qt entrega os eventos postados (o pedido de pintura da janela
    recém-mostrada) antes dos relógios na mesma volta, então a 1ª volta que a vê já vem depois do 1º quadro. Mede o
    bloqueio da linha da tela no `depois_ms` seguinte (inclui o que a janela monta aos poucos) e fecha. (Um filtro de
    eventos na aplicação inteira, em Python, inflava a montagem das janelas grandes em centenas de ms.)"""

    def __init__(self, antes, depois_ms=1000):
        self.antes = set(antes); self.t0 = time.perf_counter(); self.janela = None; self.t_pronta = None
        self.maior = 0.0; self.ultimo = None; self.fim = None; self.depois_ms = depois_ms; self.fechadas = []
        self.t_ocupado_ate = None
        self.timer = QTimer(); self.timer.setInterval(0); self.timer.timeout.connect(self._tique); self.timer.start()

    def _tique(self):
        agora = time.perf_counter()
        if self.janela is None:
            novas = [w for k, w in visiveis().items() if k not in self.antes]
            if not novas:
                return
            self.janela = novas[0]
            self.t_pronta = agora; self.ultimo = agora; self.t_ocupado_ate = agora
            return
        if self.fim is None:
            gap = (agora - self.ultimo) * 1000
            if gap > 16:
                self.t_ocupado_ate = agora
            self.maior = max(self.maior, gap); self.ultimo = agora
            if (agora - self.t_pronta) * 1000 >= self.depois_ms:
                self.fim = agora
                self.fechar()

    def fechar(self):
        self.timer.stop()
        for _ in range(4):
            novas = [w for k, w in visiveis().items() if k not in self.antes]
            if not novas:
                break
            for w in novas:
                self.fechadas.append(type(w).__name__)
                try:
                    if isinstance(w, QMenu):
                        w.hide()
                    elif isinstance(w, QDialog):
                        w.reject()
                    else:
                        w.close()
                except RuntimeError:
                    pass
            app.processEvents()

    def esperar(self, maximo_s=60):
        t = time.perf_counter()
        while (self.janela is None or self.fim is None) and time.perf_counter() - t < maximo_s:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            if self.janela is None and time.perf_counter() - t > 3:
                break                              # 3 s sem janela nova depois da chamada: não abre janela
            time.sleep(0.001)
        self.timer.stop()
        if self.fim is None:
            self.fechar()


def abertura(grupo, nome, fazer, n=N, depois=1000):
    """fazer() abre a janela (ou o menu); mede até ela pintada; fecha; repete."""
    if SO and nome not in SO:
        return
    tempos, ocup, classes, chamada, completa = [], [], set(), [], []
    erro = None
    for i in range(n):
        v = Vigia(visiveis(), depois)
        try:
            t0 = time.perf_counter(); fazer(); t1 = time.perf_counter()
        except Exception:  # noqa
            import traceback; erro = traceback.format_exc()[-600:]; v.timer.stop(); v.fechar(); break
        v.esperar()
        chamada.append((t1 - t0) * 1000)
        if v.janela is None:
            tempos.append(None)
        else:
            fim_q = v.t_pronta
            tempos.append((fim_q - t0) * 1000); ocup.append(v.maior); classes.add(type(v.janela).__name__)
            completa.append(((v.t_ocupado_ate or fim_q) - t0) * 1000)
        bombear(250)
    if erro or not tempos:
        R.setdefault(grupo, {})[nome] = {"erro": erro}; print(grupo, nome, "ERRO", erro, flush=True); gravar(); return
    if all(t is None for t in tempos):
        r = {"sem janela": True, "chamada 1ª ms": round(chamada[0]), "chamada P50 ms": pq(chamada, 50)}
    else:
        ts = [t for t in tempos if t is not None]
        r = {"1ª ms": round(ts[0]), "P50 ms": pq(ts[1:] or ts, 50), "P95 ms": pq(ts[1:] or ts, 95),
             "ocupado depois P50 ms": pq(ocup, 50),
             "livre (montagem aos poucos terminada) P50 ms": pq(completa[1:] or completa, 50), "janela": ",".join(sorted(classes))}
    R.setdefault(grupo, {})[nome] = r
    print(f"{grupo:12s} {nome:42s} {r}", flush=True)
    gravar()


def tempo_simples(grupo, nome, fazer, desfazer=None, n=N):
    """Troca sem janela nova (etapa, aba): da chamada até pintada (duas voltas de eventos)."""
    if SO and nome not in SO:
        return
    ts, ds = [], []
    for i in range(n + 1):
        t0 = time.perf_counter(); fazer(); app.processEvents(); app.processEvents(); t = (time.perf_counter() - t0) * 1000
        d = bombear(400)
        if i:
            ts.append(t); ds.append(d)
        if desfazer:
            desfazer(); bombear(300)
    r = {"P50 ms": pq(ts, 50), "P95 ms": pq(ts, 95), "ocupado depois P50 ms": pq(ds, 50)}
    R.setdefault(grupo, {})[nome] = r
    print(f"{grupo:12s} {nome:42s} {r}", flush=True)
    gravar()


if __name__ == "__main__":
    t = time.perf_counter(); projeto = arquivo.abrir(ARQ); R["arquivo.abrir s"] = round(time.perf_counter() - t, 2)
    janela = JanelaPrincipal()
    janela.resize(1600, 900); janela.show(); app.processEvents()
    if os.environ.get("AQUECER") == "1":        # JA.24: como o app.py (fonte de reserva numa linha à parte)
        from estructo_ui import aquecer_fontes
        aquecer_fontes.iniciar()
    t = time.perf_counter(); janela.definir_projeto(projeto, ARQ); R["definir_projeto s"] = round(time.perf_counter() - t, 2)
    ed = projeto.edificios[0]
    alvo = os.environ.get("PAV", "")
    pav = (next((p for p in ed.pavimentos if alvo.upper() in p.nome.upper()), None) if alvo else None) or \
        max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    janela.configuracoes.setValue("interface/arranjo", "Só planta")
    t = time.perf_counter(); janela.abrir_modelador(("pavimento", ed.id, pav.id)); R["abrir_modelador s"] = round(time.perf_counter() - t, 2)
    R["pavimento"] = pav.nome
    bombear(int(os.environ.get("ESPERA_MS", "20000")))
    gravar(); print(R, flush=True)
    reg = janela.registro

    def cmd(ident):
        return lambda: reg.executar(ident)

    if "menus" in GRUPOS:
        etapas = sorted(janela.acoes_etapa)
        for k in etapas:
            ant = janela.etapa_atual
            outra = etapas[0] if k != etapas[0] else etapas[1]
            tempo_simples("menus", f"etapa {k} ({janela.ribbon._etapas[k].nome})",
                          lambda k=k: janela.trocar_etapa(k), lambda o=outra: janela.trocar_etapa(o))
        janela.trocar_etapa(etapas[1] if len(etapas) > 1 else etapas[0]); bombear(300)
        rb = janela.ribbon
        if rb.count() > 1:
            tempo_simples("menus", "aba da ribbon (Modelo: 1ª ↔ 2ª)", lambda: rb.setCurrentIndex(1), lambda: rb.setCurrentIndex(0))
        abertura("menus", "≡ Arquivo", lambda: janela.barra_topo.arquivo.showMenu())
        for ident in ("ver.lado_a_lado", "janela.paineis", "editar.filtro"):
            abertura("menus", ident, cmd(ident))
        # listas suspensas da ribbon (botões com menu) da etapa Modelo
        botoes = [b for b in rb.findChildren(QToolButton) if b.menu() is not None and b.isVisible()]
        for b in botoes[:3]:
            abertura("menus", f"lista «{b.text().replace(chr(10), ' ')[:24]}»", b.showMenu)
        planta = janela._planta_de_trabalho()
        vista = getattr(planta, "vista", None) or planta
        for nome_botao in ("botao_exibir", "botao_corte"):
            b = getattr(vista, nome_botao, None) or getattr(planta, nome_botao, None)
            if b is not None:
                abertura("menus", f"planta {nome_botao}", b.showMenu)

    if "janelas" in GRUPOS:
        for ident in ("projeto.criterios", "projeto.criterios_alterados", "programa.configuracoes", "projeto.edificio",
                      "projeto.durabilidade", "projeto.unidades", "projeto.materiais", "secao.editar", "programa.camadas",
                      "projeto.tabela_cargas", "projeto.incendio", "projeto.funcionalidades", "projeto.esquema_plotagem",
                      "projeto.config_dwg", "modelagem.padrao_titulos", "modelo.parametros_visualizacao", "ver.parametros",
                      "ver.estilos_plotagem", "ferramentas.estilos_planta", "desenho.estilo_cota",
                      "desenho.estilos_anotacao", "desenho.detalhes_tipicos", "ferramentas.blocos", "cargas.casos",
                      "cargas.ler", "documentacao.lista_emissao",
                      "documentacao.criterios_pranchas", "documentacao.nomenclatura_folhas",
                      "documentacao.estilo_perspectivas", "documentacao.anotacoes", "modelagem.consistencia",
                      "programa.sobre", "programa.licenca", "programa.ajuda", "programa.manual",
                      "ferramentas.versoes", "pilares.dados", "vigas.dados", "lajes.dados"):
            abertura("janelas", ident, cmd(ident))
        # ⚙ dos grupos (critérios do assunto)
        from estructo_ui.ribbon import ETAPAS
        grupos_crit = [(g.nome, g.criterios) for e in ETAPAS for a in e.abas for g in a.grupos if g.criterios][:3]
        for nome, chaves in grupos_crit:
            abertura("janelas", f"⚙ critérios «{nome}»", lambda n=nome, c=chaves: janela.ribbon.criteriosPedidos.emit(n, c))

    if "propriedades" in GRUPOS:
        def primeiro(lista):
            return sorted(lista, key=lambda o: o.nome)[0] if lista else None
        pil = next((p for p in ed.pilares if getattr(p, "nome", "")), None)
        alvos = [("pilar", pil), ("viga", primeiro(pav.vigas)), ("laje", primeiro(pav.lajes))]
        for tipo in ("blocos", "sapatas"):
            lst = [o for p in ed.pavimentos for o in getattr(p, tipo, []) or []]
            if lst:
                alvos.append((tipo[:-1], primeiro(lst)))
        for tipo, obj in alvos:
            if obj is not None:
                abertura("propriedades", f"{tipo} {obj.nome}", lambda i=obj.id: janela._dois_cliques_no_elemento(i))
        abertura("propriedades", "edifício", lambda: janela.editar_edificio(ed.id))

    if "calculadoras" in GRUPOS:
        for ident in ("calculadora.molas", "calculadora.viga", "calculadora.pilar", "calculadora.secao_obliqua", "calculadora.viga_protendida",
                      "calculadora.laje", "calculadora.laje_protendida", "calculadora.muro", "calculadora.estaca",
                      "calculadora.escada", "calculadora.puncao", "calculadora.chumbamento", "calculadora.consolo", "calculadora.calice", "calculadora.dente", "calculadora.ligacao",
                      "calculadora.sapata",
                      "calculadora.alavanca", "calculadora.bloco", "calculadora.mef",
                      "calculadora.furo_viga", "calculadora.unidades"):
            if os.environ.get("CALC") and ident.split(".", 1)[1] not in os.environ["CALC"].split(","):
                continue                                    # CALC=pilar,laje: só essas
            abertura("calculadoras", ident, cmd(ident))

    # resumo: o que passa da meta
    acima = []
    for g in ("menus", "janelas", "propriedades", "calculadoras"):
        for nome, r in R.get(g, {}).items():
            meta = 50 if g == "menus" else 300
            v = r.get("P50 ms")
            if v is not None and (v > meta or r.get("1ª ms", 0) > meta):
                acima.append((g, nome, r.get("1ª ms"), v, meta))
    R["acima da meta"] = sorted(acima, key=lambda x: -(x[3] or 0))
    if os.environ.get("SOLTAS"):
        R["janelas soltas"] = SOLTAS
        print("JANELAS SOLTAS:"); [print(f"  {n:4d}  {k}") for k, n in sorted(SOLTAS.items(), key=lambda x: -x[1])]
    gravar()
    print("ACIMA DA META:"); [print(" ", a) for a in R["acima da meta"]]
    print("FIM", flush=True); os._exit(0)
