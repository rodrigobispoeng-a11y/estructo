"""IU.F164 (24/12/2026): os vizinhos do recorte 3D com as vigas esticadas até o canto (`encontros.CantosGuardados`), em
obras reais. Em comandos sorteados num pavimento (apagar e mover viga e pilar, apagar laje, mover 5 e 20 vigas, e desfazer) confere que:
(1) as vigas esticadas guardadas são as de `fechar_cantos` no edifício inteiro e (2) todo elemento que toca, já
esticado, um prisma que mudou entre antes e depois foi refeito (menos o pilar que não mudou, IU.F160). Mede a parte do
comando na linha da tela (`Cena3D.aplicar` com o recorte em segundo plano), a montagem do índice e quantos elementos vão
ao recorte.
Uso: cantos_vizinhos_iu_f164.py <raiz> <n> <obra.estr> <pavimento>. Com ESTRUCTO_SO_TEMPO=1 só mede (serve na versão
anterior, para comparar)."""
import gc
import os
import random
import statistics
import sys
import time

sys.path.insert(0, sys.argv[1])
from estructo.cena3d import Cena3D  # noqa: E402
from estructo.geometria import encontros as en  # noqa: E402
from estructo.geometria.solidos import solidos_do_edificio  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402

SO_TEMPO = os.environ.get("ESTRUCTO_SO_TEMPO") == "1"
ed = arquivo.abrir(sys.argv[3]).edificios[0]
pav = next(p for p in ed.pavimentos if sys.argv[4].upper() in p.nome.upper())
cena = Cena3D()
cena.por_elemento = solidos_do_edificio(ed)
cena.edificio = ed
cena.recorte_em_segundo_plano = True
refeitos: list[set] = []
cena._recortar_noutra_linha = refeitos.append
print(f"{pav.nome}: {len(pav.vigas)} vigas, {len(cena.prismas())} prismas no edifício", flush=True)
rnd = random.Random(164)
gc.disable()
tempos: dict[str, list[float]] = {}
faltam = errados = 0
tamanhos = []


def esticados():
    return {p.id: p for p in en.fechar_cantos(cena.prismas())}


def executar(nome, dif):
    global faltam, errados
    antes = None if SO_TEMPO else esticados()
    cm.aplicar(ed, dif)
    t = time.perf_counter()
    afetados = cena.aplicar(dif)
    tempos.setdefault(nome, []).append((time.perf_counter() - t) * 1000)
    tamanhos.append(len(refeitos[-1]))
    if SO_TEMPO:
        return
    depois = esticados()
    guardados = {p.id: p.contorno for ps in cena.por_elemento.values() for p in cena._cantos.esticar(ps)}
    errados += sum(guardados[i] != p.contorno for i, p in depois.items() if i in guardados and "^" not in i
                   and not _cortada(p, guardados[i]))
    mudados = [p for i, p in antes.items() if depois.get(i) != p] + [p for i, p in depois.items() if antes.get(i) != p]
    pedidos = en._vizinhos(tuple(depois.values()), mudados)
    pilares = {p.elemento_id for p in depois.values() if p.tipo == "Pilar"} - afetados
    faltam += len(pedidos - pilares - refeitos[-1])


def _cortada(p, guardado):
    """O trecho que perde o canto para outro da mesma viga sai de `fechar_cantos` já cortado: fica dentro do guardado."""
    a, b = en._caixa_contorno(p.contorno), en._caixa_contorno(guardado)
    return p.contorno != guardado and all(x >= y - 1e-5 for x, y in zip(a[:2], b[:2])) and all(
        x <= y + 1e-5 for x, y in zip(a[2:], b[2:])) and any(q is not p and q.elemento_id == p.elemento_id
                                                              for q in cena.por_elemento[p.elemento_id])


pilares = [p for p in ed.pilares if pav.id in {lc.pavimento_id for lc in p.lances}]
for k in range(int(sys.argv[2])):
    tipo = ("viga", "pilar", "laje")[k % 3]
    lista = {"viga": pav.vigas, "pilar": pilares, "laje": pav.lajes}[tipo]
    if not lista:
        continue
    alvo = rnd.choice(lista)
    acao = "apagar" if tipo == "laje" or k % 2 else "mover"
    dif = (cm.apagar(ed, [alvo.id], propagar=True) if acao == "apagar"
           else cm.mover(ed, [alvo.id], rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1)))
    executar(f"{acao} {tipo}", dif)
    executar(f"desfazer {acao} {tipo}", dif.inversa())
for n in (5, 20):                       # muitas vigas de uma vez (o pavimento repetido refaz os cantos em cada ocorrência)
    if len(pav.vigas) >= n:
        dif = cm.mover(ed, [v.id for v in rnd.sample(pav.vigas, n)], 0.02, 0.02)
        executar(f"mover {n} vigas", dif)
        executar(f"desfazer mover {n} vigas", dif.inversa())
primeiro = next(iter(tempos.values())).pop(0)
print(f"1º comando (monta o índice): {primeiro:.0f} ms; elementos ao recorte: P50 {statistics.median(tamanhos):.0f}, "
      f"máx {max(tamanhos)}, soma {sum(tamanhos)}")
for nome, ts in tempos.items():
    if ts:
        print(f"  {nome:24s} n {len(ts):3d}  P50 {statistics.median(ts):6.1f}  máx {max(ts):6.1f} ms")
if not SO_TEMPO:
    print(f"vizinhos que faltaram: {faltam}; vigas esticadas diferentes: {errados}")
