"""M3 (12/12/2026) e IU.F118 (15/12/2026, grip nas pontas das vigas): figuras da planta por partes × conta inteira
depois de comandos aleatórios (mover, apagar, seção, vértice, grip na ponta, desfazer, refazer). Na diferença, mostra a
viga e os campos que diferem; ATE=n para depois do comando n. Roda com ESTRUCTO_CONFERIR_PLANTA=1: cada chamada por partes também faz a inteira e levanta AssertionError
se der diferente. AJUSTAR=1 (IU.F153): apagar e mover viga como a tela (`propagar` e `ajustar_lajes`: lajes abrem).
Uso: igual_planta.py <raiz> <obra.estr> <semente> <n>"""
import os, sys, random, traceback
os.environ["ESTRUCTO_CONFERIR_PLANTA"] = "1"
sys.path.insert(0, sys.argv[1])
from estructo.modelo import arquivo, comandos as cm
from estructo import planta as pl
from estructo.modelo.contorno_lajes import ajustar_lajes
p = arquivo.abrir(sys.argv[2]); ed = p.edificios[0]
h = cm.Historico(p); h.conferir_depois = True
random.seed(int(sys.argv[3]))
pavs = [pv for pv in ed.pavimentos if pv.vigas]
ok = falhas = recusas = 0
AJUSTAR = os.environ.get("AJUSTAR") == "1"
ULTIMO = []
# IU.F121: as linhas dos vizinhos com a guarda de cada pavimento (só os perto do que mudou refeitos) × conta inteira;
# a própria função confere com ESTRUCTO_CONFERIR_PLANTA=1 e levanta AssertionError se der diferente
GUARDAS_VIZINHOS = {}
def tudo(pv):
    global ok, falhas
    try:
        figs = pl.figuras_da_planta(ed, pv.id)
        pl.linhas_visiveis_dos_vizinhos(figs, guarda=GUARDAS_VIZINHOS.setdefault(pv.id, {})); ok += 1
    except AssertionError:
        falhas += 1; print("DIFERE", pv.nome, "depois de", ULTIMO, flush=True)
        # quais vigas e quais campos: a conta por partes sem a conferência × a inteira
        os.environ["ESTRUCTO_CONFERIR_PLANTA"] = "0"
        try:
            pil = pl._figuras_pilares(ed, pv)
            partes = {f.elemento_id: f for f in pl._vigas_da_planta_guardadas(pv, pil)}
            inteiro = {f.elemento_id: f for f in pl._vigas_da_planta(pv, pil)}
            nomes = {v.id: v.nome for v in pv.vigas}
            for vid in sorted(partes.keys() | inteiro.keys(), key=lambda i: nomes.get(i, i)):
                a, b = partes.get(vid), inteiro.get(vid)
                if a != b:
                    campos = [k for k in vars(b) if a is None or getattr(a, k) != getattr(b, k)] if b else "sumiu"
                    print("   viga", nomes.get(vid, vid), "campos", campos, flush=True)
        finally:
            os.environ["ESTRUCTO_CONFERIR_PLANTA"] = "1"
for pv in pavs:
    tudo(pv)
for n in range(int(sys.argv[4])):
    pv = random.choice(pavs)
    tipo = random.choice(["pilar", "pilar", "viga", "viga", "laje", "apagar_viga", "apagar_pilar", "desfazer", "refazer",
                          "secao", "vertice", "ponta", "ponta", "ponta"])
    ULTIMO[:] = [n, tipo, pv.nome]
    if os.environ.get("ATE") and n > int(os.environ["ATE"]):
        break
    try:
        if tipo == "pilar":
            lances = [x for x in ed.pilares if any(l.pavimento_id == pv.id for l in x.lances)] or ed.pilares
            x = random.choice(lances); h.executar(cm.mover(ed, [x.id], random.choice([0.05, -0.1, 0.3, 1.5]), random.choice([0.0, 0.02, -0.4])))
        elif tipo == "viga":
            v = random.choice(pv.vigas); dif = cm.mover(ed, [v.id], random.choice([0.0, 0.1]), random.choice([0.05, -0.2, 0.5, 2.0]))
            h.executar(ajustar_lajes(ed, dif) if AJUSTAR else dif)
        elif tipo == "laje" and pv.lajes:
            lj = random.choice(pv.lajes); h.executar(cm.apagar(ed, [lj.id]))
        elif tipo == "apagar_viga":
            v = random.choice(pv.vigas)
            h.executar(ajustar_lajes(ed, cm.apagar(ed, [v.id], propagar=True)) if AJUSTAR else cm.apagar(ed, [v.id]))
        elif tipo == "apagar_pilar":
            x = random.choice(ed.pilares); h.executar(cm.apagar(ed, [x.id]))
        elif tipo == "secao":
            v = random.choice(pv.vigas); h.executar(cm.alterar(ed, v.id, b=round(v.b + random.choice([0.05, -0.02, 0.2]), 3)))
        elif tipo == "vertice":
            v = random.choice(pv.vigas); a = v.pontos[-1]; ULTIMO.append(v.nome)
            h.executar(cm.mover_vertice(ed, v.id, len(v.pontos) - 1, (a[0] + random.choice([0.1, -0.3]), a[1] + 0.05), pv.id))
        elif tipo == "ponta":          # IU.F118: grip na ponta, esticando ou encurtando na mesma reta (ou de lado)
            v = random.choice(pv.vigas); i = random.choice([0, len(v.pontos) - 1]); j = 1 if i == 0 else i - 1
            ULTIMO.append(v.nome)
            (x, y), (x1, y1) = v.pontos[i], v.pontos[j]
            d = max(((x - x1) ** 2 + (y - y1) ** 2) ** 0.5, 1e-9)
            t = random.choice([0.05, 0.3, -0.05, -0.2, 1.0])
            lado = random.choice([0.0, 0.0, 0.0, 0.1])
            alvo = (x + (x - x1) / d * t - (y - y1) / d * lado, y + (y - y1) / d * t + (x - x1) / d * lado)
            h.executar(ajustar_lajes(ed, cm.mover_vertice(ed, v.id, i, alvo, pv.id)))
        elif tipo == "desfazer" and h.pode_desfazer:
            h.desfazer()
        elif tipo == "refazer" and h.pode_refazer:
            h.refazer()
    except cm.ComandoRecusado:
        recusas += 1
    except Exception:
        print("ERRO DO COMANDO", tipo, traceback.format_exc()[-300:], flush=True)
    tudo(pv)
    if random.random() < 0.3:
        tudo(random.choice(pavs))
print(sys.argv[2].split("/")[-1], "seed", sys.argv[3], "conferidas", ok, "diferentes", falhas, "recusas", recusas, flush=True)
