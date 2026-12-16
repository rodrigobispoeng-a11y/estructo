"""IU.F123 (15/12/2026): o plano do redesenho por partes em blocos × o laço figura a figura, na planta (VistaPlanta) de
uma obra real, depois de comandos aleatórios (mover pilar e viga, apagar, seção, vértice, grip na ponta com a viga suja,
desfazer, refazer, zoom). Em cada redesenho os dois planos rodam no mesmo estado e têm de dar as mesmas figuras, chaves,
valores, segmentos mantidos e itens tirados da cena. RETRATO=k: a cada k comandos, a cena também é comparada com a planta
desenhada inteira numa vista nova (o retrato do teste do MS.2). ETAPAS=1: a 2ª etapa pelas voltas da tela. Uso:
igual_plano_blocos.py <raiz> <obra.estr> <pavimento> <semente> <n>"""
import os, sys, random, traceback
RAIZ = sys.argv[1]
sys.path.insert(0, RAIZ); sys.path.insert(0, os.path.join(RAIZ, "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo, comandos as cm
from estructo.modelo.contorno_lajes import ajustar_lajes
from estructo_ui.planta import VistaPlanta
from estructo_ui.planta.desenho import DesenhoPlantaMixin
p = arquivo.abrir(sys.argv[2]); ed = p.edificios[0]
pv = next(x for x in ed.pavimentos if sys.argv[3] in x.nome)
h = cm.Historico(p)
random.seed(int(sys.argv[4]))
RETRATO = int(os.environ.get("RETRATO", "0"))
CONTA = {"blocos": 0, "laco": 0, "diferentes": 0, "figuras": 0}
_original = DesenhoPlantaMixin._plano_em_blocos


def _aberto(plano, visiveis, segs):
    saida = []
    for op in plano:
        if op[0] == "b":
            for k in range(op[1], op[2]):
                saida.append((visiveis[len(saida)], segs[k][0], segs[k][1], segs[k]))
        else:
            saida.append(op[1:])
    return saida


def _conferido(self, visiveis, partes, apoios_iguais, partes_iguais):
    laco_t, blocos_t = [], []
    self._tirar_itens = lambda itens: laco_t.append(id(itens))
    try:
        laco = self._plano_figura_a_figura(visiveis, partes, apoios_iguais, partes_iguais)
        self._tirar_itens = lambda itens: blocos_t.append(id(itens))
        plano = _original(self, visiveis, partes, apoios_iguais, partes_iguais)
    finally:
        del self._tirar_itens
    if plano is None:
        CONTA["laco"] += 1
        tirar = laco_t
    else:
        CONTA["blocos"] += 1
        CONTA["figuras"] += len(visiveis)
        aberto = _aberto(plano, visiveis, partes["figuras"])
        iguais = len(aberto) == len(laco) and all(
            a[0] is b[0] and a[1] == b[1] and a[2] == b[2] and a[3] is b[3] for a, b in zip(aberto, laco))
        if not iguais or sorted(blocos_t) != sorted(laco_t):
            CONTA["diferentes"] += 1
            print("DIFERE depois de", ULTIMO, flush=True)
        tirar = blocos_t
    por_id = {id(s[2]): s[2] for s in partes["figuras"]}
    for ident in tirar:
        self._tirar_itens(por_id[ident])
    if plano is None:          # o caminho de sempre (os itens já saíram pelo laço conferido acima)
        return [("u", *x) for x in laco]
    return plano


DesenhoPlantaMixin._plano_em_blocos = _conferido
# ETAPAS=1 (IU.F126): o comando em duas etapas, a 2ª nas voltas da tela, antes do redesenho conferido; o retrato confere o
# desenho que as voltas deixaram (sem ETAPAS, o redesenho de sempre logo depois do comando)
ETAPAS = os.environ.get("ETAPAS") == "1"
if ETAPAS:
    VistaPlanta.redesenho_em_duas_etapas = True
vista = VistaPlanta(None)
vista.resize(1400, 900)
vista.show()
vista.carregar(ed, pv.id)
ULTIMO = []
retratos = diferencas_retrato = 0
for n in range(int(sys.argv[5])):
    tipo = random.choice(["pilar", "viga", "viga", "apagar_viga", "desfazer", "refazer", "secao", "vertice", "ponta",
                          "ponta", "ponta", "zoom"])
    ULTIMO[:] = [n, tipo]
    try:
        if tipo == "pilar":
            lances = [x for x in ed.pilares if any(l.pavimento_id == pv.id for l in x.lances)] or ed.pilares
            x = random.choice(lances); vista.aplicar(h.executar(cm.mover(ed, [x.id], random.choice([0.05, -0.1]), 0.02)))
        elif tipo == "viga":
            v = random.choice(pv.vigas); vista.aplicar(h.executar(cm.mover(ed, [v.id], 0.0, random.choice([0.05, -0.2]))))
        elif tipo == "apagar_viga":
            v = random.choice(pv.vigas); vista.aplicar(h.executar(cm.apagar(ed, [v.id])))
        elif tipo == "secao":
            v = random.choice(pv.vigas)
            vista.aplicar(h.executar(cm.alterar(ed, v.id, b=round(v.b + random.choice([0.05, -0.02]), 3))))
        elif tipo == "vertice":
            v = random.choice(pv.vigas); a = v.pontos[-1]
            vista.aplicar(h.executar(cm.mover_vertice(ed, v.id, len(v.pontos) - 1, (a[0] + 0.1, a[1] + 0.05), pv.id)))
        elif tipo == "ponta":        # o grip: a viga é marcada suja (o 1º quadro a desenhou sozinha)
            v = random.choice(pv.vigas); i = random.choice([0, len(v.pontos) - 1]); j = 1 if i == 0 else i - 1
            (x, y), (x1, y1) = v.pontos[i], v.pontos[j]
            d = max(((x - x1) ** 2 + (y - y1) ** 2) ** 0.5, 1e-9)
            t = random.choice([0.05, -0.05, 0.3])
            entrada = h.executar(ajustar_lajes(ed, cm.mover_vertice(ed, v.id, i, (x + (x - x1) / d * t,
                                                                                  y + (y - y1) / d * t), pv.id)))
            vista.marcar_sujo(v.id)
            vista.aplicar(entrada)
        elif tipo == "zoom":
            vista._aplicar_escala(vista._escala * random.choice([1.3, 1 / 1.3])); vista.redesenhar()
        elif tipo == "desfazer" and h.pode_desfazer:
            vista.aplicar(h.desfazer())
        elif tipo == "refazer" and h.pode_refazer:
            vista.aplicar(h.refazer())
    except cm.ComandoRecusado:
        pass
    except Exception:
        print("ERRO DO COMANDO", tipo, traceback.format_exc()[-400:], flush=True)
    voltas = ETAPAS and vista._etapa2_pendente
    if voltas:      # IU.F126: a 2ª etapa nas voltas da tela (figuras, contas, desenho); o retrato confere o que elas deixam
        CONTA["voltas"] = CONTA.get("voltas", 0) + 1
        vista._etapa2_depois_do_quadro()
        for _ in range(200):
            app.processEvents()
            if not vista._etapa2_pendente:
                break
    if not voltas or vista._planta_desatualizada:
        vista.redesenhar()           # a 2ª etapa (o comando adiado desenha a planta inteira só depois)
    if RETRATO and n % RETRATO == 0:
        from test_planta_por_partes_ms2 import _desenhada_inteira, _retrato
        inteira = _desenhada_inteira(vista)
        retratos += 1
        if _retrato(vista) != _retrato(inteira):
            diferencas_retrato += 1
            print("RETRATO DIFERE depois de", ULTIMO, flush=True)
        inteira.deleteLater()
print(os.path.basename(sys.argv[2]), pv.nome, "seed", sys.argv[4], CONTA, "retratos", retratos, "diferentes",
      diferencas_retrato, flush=True)
