"""Sorteia vigas contínuas e confere cada detalhe recém-gerado (`conferencia_viga`): sem edição, nada deveria faltar (V.8c a V.8e).

    QT_QPA_PLATFORM=offscreen OMP_NUM_THREADS=1 python tools/bench/sortear_vigas_conferencia.py [semente] [segundos] [largos] [degraus] [n=150]

De 1 a 4 vãos, com e sem balanço, larguras de 12 a 30 cm e alturas de 40 a 100 cm, 30 % delas com a altura mudando de vão para vão.
Imprime as vigas com falta e o tempo da conferência. Em 01/01/2027, sementes 1 a 3: 533 vigas, 13 com falta, todas na As′ do apoio,
quase sempre onde a altura muda; com a V.8f, nenhuma nas sementes 1 e 2. `largos`: pilares de 20 a 80 cm, no lugar de 20 (as vigas da
semente são as mesmas).

Conta também os lados de apoio sem a As de cima (`armacao.falta_no_apoio`). V.8g, sementes 1, 2, 3, 11, 12 e, com `largos`, 5, 13 e 14: 1718 vigas, 4 com
falta antes e nenhuma depois.

`degraus`: o topo de cada trecho desce 0, 10, 20 ou 30 cm (V.8h, D-4556). `n=150`: para nesse número de vigas, para medir as mesmas antes e depois.
No fim sai também o peso das barras."""
import pathlib
import random
import statistics
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from test_grelha_pavimento import _pilar  # noqa: E402

from estructo.aplicacoes import conferencia_viga as cv  # noqa: E402
from estructo.aplicacoes import vigas_do_modelo as vm  # noqa: E402
from estructo.modelo import Edificio, Pavimento, Projeto  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402
from estructo.vigas import armacao as am  # noqa: E402


LARGURAS = random.Random(7)


def viga(largos: bool = False):
    """(projeto, edifício, pavimento, descrição) de uma viga sorteada."""
    ed = Edificio("x", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    xs = [0.0]
    for _ in range(random.randint(1, 4)):
        xs.append(round(xs[-1] + random.choice([2, 3, 4, 5, 6, 7.5]), 2))
    for i, x in enumerate(xs, 1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=LARGURAS.choice([0.2, 0.3, 0.5, 0.8]) if largos else 0.20)
    pts = sorted({-random.choice([0, 0, 0, 1.5]), *xs, xs[-1] + random.choice([0, 0, 0, 1.2])})
    b, h, q = random.choice([0.12, 0.15, 0.2, 0.3]), random.choice([0.4, 0.5, 0.6, 0.8, 1.0]), random.choice([8, 15, 25, 40, 60])
    trechos = [{"trecho": i, "b": b, "h": random.choice([0.4, 0.6, 0.8])} for i in range(len(pts) - 1)] if random.random() < 0.3 else []
    v = el.Viga("V1", b=b, h=h, pontos=[(x, 0.0) for x in pts], secoes_trecho=trechos)
    v.cargas.append(el.CargaAplicada(valor=q, descricao="p"))
    ter.vigas.append(v)
    return Projeto(edificios=[ed]), ed, ter, f"x = {pts}, b = {b}, h = {[t['h'] for t in trechos] or h}, q = {q}"


def com_degraus(v) -> None:
    """Sorteia o desnível do topo de cada trecho."""
    trechos = v.secoes_trecho or [{"trecho": i, "b": v.b, "h": v.h} for i in range(len(v.pontos) - 1)]
    v.secoes_trecho = [{**t, "dfs": random.choice([0, 0.1, 0.2, 0.3])} for t in trechos]


def main() -> None:
    random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    fim = time.time() + (float(sys.argv[2]) if len(sys.argv) > 2 else 50.0)
    tempos, com_falta, sem_as, original = [], 0, {}, am.armar_viga
    kg, limite = {}, next((int(x[2:]) for x in sys.argv if x.startswith("n=")), None)

    def guarda(res, *a, **k):
        arm = original(res, *a, **k)
        sem_as[descricao] = am.falta_no_apoio(arm.barras, res)
        kg[descricao] = am.massa_kg(arm)
        return arm
    am.armar_viga = guarda
    while time.time() < fim and (limite is None or len(sem_as) < limite):
        proj, ed, ter, descricao = viga("largos" in sys.argv)
        if "degraus" in sys.argv:
            com_degraus(ter.vigas[0])
            descricao += f", topo = {[t['dfs'] for t in ter.vigas[0].secoes_trecho]}"
        for doc in vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)[0]:
            if not doc.aplicacao.get("exigido"):
                continue
            ini = time.perf_counter()
            linhas = cv.conferir(doc, doc.aplicacao["exigido"])
            tempos.append((time.perf_counter() - ini) * 1e3)
            faltas = [f"{x.descricao}: {x.adotada:.2f} < {x.requerida:.2f}" for x in linhas if x.atende is False]
            com_falta += bool(faltas)
            if faltas:
                print(descricao, faltas)
    am.armar_viga = original
    for descricao, lados in sem_as.items():
        if lados:
            print(descricao, lados)
    print(f"{sum(map(bool, sem_as.values()))} de {len(sem_as)} vigas com um lado de apoio sem a As de cima; {sum(kg.values()):.1f} kg")
    print(f"{len(tempos)} vigas, {com_falta} com falta; conferência: mediana {statistics.median(tempos):.1f} ms, máximo {max(tempos):.1f} ms")


if __name__ == "__main__":
    main()
