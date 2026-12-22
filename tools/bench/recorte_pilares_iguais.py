"""IU.F160 (22/12/2026): a cena 3D editada comando a comando (apagar viga, mover viga, mover pilar, apagar laje, com o
ajuste das lajes e desfazer/refazer) × o recorte do edifício inteiro (`recortar_encontros` sem `somente`, como abrir
o projeto de novo), com e sem o corte dos pilares vizinhos. Diz, por obra, quantos comandos deram uma cena diferente
da do edifício inteiro em cada modo (o corte não pode criar diferença nova).
Uso: recorte_pilares_iguais.py <semente> <n por obra> <obra.estr> [...]"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo import cena3d as c3  # noqa: E402
from estructo.geometria import encontros as en  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes  # noqa: E402

SEMENTE, N = int(sys.argv[1]), int(sys.argv[2])
ORIGINAL = c3._so_pilares


def cena_inteira(cena):
    en._ULTIMO.clear()
    return {p.id: p for lista in en.recortar_encontros(cena.prismas()).values() for p in lista}


def rodar(caminho, cortar):
    c3._so_pilares = ORIGINAL if cortar else (lambda prismas: False)
    projeto = arquivo.abrir(caminho)
    ed = projeto.edificios[0]
    cena = c3.Cena3D()
    cena.carregar(ed)
    cena.exibidos  # noqa: B018
    hist = cm.Historico(projeto)
    rnd = random.Random(SEMENTE)
    difs, passos = 0, 0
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
            passos += 1
            difs += cena.exibidos != cena_inteira(cena)
        if rnd.random() < 0.5:
            hist.desfazer()
            cena.aplicar(dif)
    return passos, difs


for caminho in sys.argv[3:]:
    p1, d1 = rodar(caminho, False)
    p2, d2 = rodar(caminho, True)
    print(f"{os.path.basename(caminho):20s} passos {p1}/{p2}  diferentes do edifício inteiro: sem corte {d1}, com corte {d2}",
          flush=True)
