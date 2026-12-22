"""IU.F163 (22/12/2026): o recorte da edição contado no núcleo em Rust (`estructo_nucleo.recortar_edicao`) × a referência
em Python (`encontros._recortar_encontros` com ESTRUCTO_RECORTE_NUCLEO desligado), prisma a prisma e bit a bit (ids na
ordem, contornos, furos e cotas em `float.hex`, emendas e o resto dos campos por `==`), em cada obra: (1) os elementos que
a `Cena3D` manda recortar em comandos sorteados (apagar viga, mover viga, mover pilar, apagar laje, com o ajuste das
lajes, desfazer e refazer) e (2) três elementos sorteados de cada tipo por vez. Diz por obra quantos recortes foram
conferidos, quantos deram diferente (tem de ser 0), quantos o núcleo recusou (a referência fez a conta) e o tempo de
cada modo.
Uso: recorte_nucleo_igual.py <semente> <n por obra> <obra.estr> [...]"""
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

assert en._rs is not None and hasattr(en._rs, "recortar_edicao"), "núcleo em Rust sem recortar_edicao"
SEMENTE, N = int(sys.argv[1]), int(sys.argv[2])
TEMPO = {"python": 0.0, "nucleo": 0.0}
RECUSAS = [0]
_ORIG = en._recortar_edicao_no_nucleo


def _contar(prismas, somente):
    r = _ORIG(prismas, somente)
    RECUSAS[0] += r is None
    return r


en._recortar_edicao_no_nucleo = _contar


def recorte(prismas, somente, nucleo):
    en.RECORTE_NO_NUCLEO = nucleo
    t = time.perf_counter()
    r = en._recortar_encontros(tuple(prismas), frozenset(somente))
    TEMPO["nucleo" if nucleo else "python"] += time.perf_counter() - t
    return r


def _bits(aneis):
    return tuple(tuple((float(x).hex(), float(y).hex()) for x, y in a) for a in aneis)


def igual(prismas, somente) -> bool:
    a, b = recorte(prismas, somente, False), recorte(prismas, somente, True)
    if a != b or list(a) != list(b):
        return False
    for k in a:
        if [p.id for p in a[k]] != [p.id for p in b[k]]:
            return False
        for p, q in zip(a[k], b[k]):
            if (_bits([p.contorno]) != _bits([q.contorno]) or _bits(p.furos) != _bits(q.furos)
                    or float(p.z0).hex() != float(q.z0).hex() or float(p.z1).hex() != float(q.z1).hex()
                    or type(p) is not type(q)):
                return False
    return True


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
            ok = igual(prismas, {ident})
            difs += not ok
            if not ok:
                print("  DIFERENTE", tipo, ident, flush=True)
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
                ok = igual(cena.prismas(), cena._recorte[1])
                difs += not ok
                if not ok:
                    print("  DIFERENTE", acao, passo, flush=True)
            cena._descartar_recorte()
        if rnd.random() < 0.5:
            hist.desfazer()
            cena.aplicar(dif)
            cena._descartar_recorte()
    return conferidos, difs


gc.disable()
total = 0
for caminho in sys.argv[3:]:
    TEMPO.update(python=0.0, nucleo=0.0)
    RECUSAS[0] = 0
    n, d = rodar(caminho)
    total += d
    print(f"{os.path.basename(caminho):24s} recortes {n:4d}  diferentes {d}  recusas do núcleo {RECUSAS[0]}  "
          f"tempo Python {TEMPO['python']:.2f} s, núcleo {TEMPO['nucleo']:.2f} s", flush=True)
    gc.collect()
print("TOTAL diferentes:", total)
sys.exit(1 if total else 0)
