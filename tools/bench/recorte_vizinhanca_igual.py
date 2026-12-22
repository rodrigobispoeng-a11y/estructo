"""IU.F161 (22/12/2026): o recorte da edição só na vizinhança de cota (`encontros._vizinhanca_da_edicao`) × o mesmo
recorte com o edifício inteiro, prisma a prisma, em cada obra: (1) os elementos que a `Cena3D` manda recortar em
comandos sorteados (apagar viga, mover viga, mover pilar, apagar laje, com o ajuste das lajes, desfazer e refazer) e
(2) um elemento sorteado de cada tipo por vez. Diz por obra quantos recortes foram conferidos e quantos deram diferente
(tem de ser 0) e o tempo somado de cada modo.
Uso: recorte_vizinhanca_igual.py <semente> <n por obra> <obra.estr> [...]"""
import gc
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo import cena3d as c3  # noqa: E402
from estructo.geometria import encontros as en  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes  # noqa: E402

SEMENTE, N = int(sys.argv[1]), int(sys.argv[2])
VIZINHANCA = en._vizinhanca_da_edicao
TEMPO = {"inteiro": 0.0, "vizinhanca": 0.0}


def recorte(prismas, somente, vizinhanca):
    en._vizinhanca_da_edicao = VIZINHANCA if vizinhanca else (lambda prismas, somente: list(prismas))
    try:
        t = time.perf_counter()
        r = en._recortar_encontros(tuple(prismas), frozenset(somente))
        TEMPO["vizinhanca" if vizinhanca else "inteiro"] += time.perf_counter() - t
        return r
    finally:
        en._vizinhanca_da_edicao = VIZINHANCA


def igual(prismas, somente) -> bool:
    return recorte(prismas, somente, False) == recorte(prismas, somente, True)


def rodar(caminho):
    projeto = arquivo.abrir(caminho)
    ed = projeto.edificios[0]
    cena = c3.Cena3D()
    cena.carregar(ed)
    cena.exibidos  # noqa: B018
    cena.recorte_em_segundo_plano = True
    hist = cm.Historico(projeto)
    rnd = random.Random(SEMENTE)
    conferidos, difs = 0, 0
    por_tipo: dict[str, list[str]] = {}
    for ident, lista in cena.por_elemento.items():
        if lista:
            por_tipo.setdefault(lista[0].tipo, []).append(ident)
    prismas = cena.prismas()
    for tipo in sorted(por_tipo):
        for ident in rnd.sample(por_tipo[tipo], min(3, len(por_tipo[tipo]))):
            conferidos += 1
            difs += not igual(prismas, {ident})
    for _ in range(N):
        pav = rnd.choice([p for p in ed.pavimentos if p.vigas])
        acao = rnd.choice(["apagar viga", "mover viga", "mover pilar", "apagar laje"])
        if acao == "mover pilar":
            pilares = [p for p in ed.pilares if pav.id in {lc.pavimento_id for lc in p.lances}]
            if not pilares:
                continue
            dif = cm.mover(ed, [rnd.choice(pilares).id], rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1))
        elif acao == "apagar laje" and pav.lajes:
            dif = cm.apagar(ed, [rnd.choice(pav.lajes).id], propagar=True)
        else:
            v = rnd.choice(pav.vigas)
            dif = (cm.apagar(ed, [v.id], propagar=True) if acao == "apagar viga"
                   else cm.mover(ed, [v.id], rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1)))
        try:
            dif = ajustar_lajes(ed, dif)
            hist.executar(dif)
        except Exception:  # noqa: BLE001 (comando recusado: segue)
            continue
        for passo in ("executar", "desfazer", "refazer"):
            if passo == "desfazer":
                hist.desfazer()
            elif passo == "refazer":
                hist.refazer()
            cena.aplicar(dif)
            if cena._recorte is not None:
                conferidos += 1
                difs += not igual(cena.prismas(), cena._recorte[1])
            cena._descartar_recorte()
        if rnd.random() < 0.5:
            hist.desfazer()
            cena.aplicar(dif)
            cena._descartar_recorte()
    return conferidos, difs


gc.disable()
total = 0
for caminho in sys.argv[3:]:
    TEMPO.update(inteiro=0.0, vizinhanca=0.0)
    n, d = rodar(caminho)
    total += d
    print(f"{os.path.basename(caminho):24s} recortes {n:4d}  diferentes {d}  tempo inteiro {TEMPO['inteiro']:.2f} s, "
          f"vizinhança {TEMPO['vizinhanca']:.2f} s", flush=True)
    gc.collect()
print("TOTAL diferentes:", total)
sys.exit(1 if total else 0)
