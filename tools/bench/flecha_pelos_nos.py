"""Sorteia barras de aço inteiras e emendadas e compara a flecha da verificação com a tirada da descida do pórtico entre os apoios (MET.20t, D-3731).

    python tools/bench/flecha_pelos_nos.py [semente] [segundos] [pilares|vigas]

`pilares`: a reta passa pelos pilares de x = 0, 6 e 12; `vigas`: por cima de vigas nesses mesmos x. Sai o resumo e as piores diferenças: «contra», quando
a verificação dá menos que 97 % do que os nós dizem, e «a mais», quando dá 1,3 vez. Valores absurdos são quase mecanismos do sorteio."""
import random
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.aco import verificacao_edificio as ve  # noqa: E402
from estructo.analitico import cargas, combinacoes as cm, portico  # noqa: E402
from estructo.modelo import barras_metalicas as bm, nos_metalicos as nm  # noqa: E402
from tests.test_barras_no_portico_met20c2 import _barra  # noqa: E402
from tests.test_vistas_de_trabalho_met20c import _galpao  # noqa: E402

Z = 2.0


def sortear(s, vigas: bool) -> dict:
    a, b = s.choice([-3.0, -1.5, 0.0, 2.0, 6.0]), s.choice([10.0, 12.0, 13.0, 15.0, 17.0, 20.0])
    grade, y = [k / 2 for k in range(int(a * 2) + 1, int(b * 2))], 2.5 if vigas else 0.0
    alem = 1.5 if vigas else 2.5
    funcao, perfil = s.choice(["Barra", "Terça", "Viga de cobertura", bm.LONGARINA]), s.choice(["W 200 × 46,1", "W 310 × 38,7", "W 150 × 22,5"])
    vizinhas = [((x, 0.0), (x, 5.0), s.choice(["Viga de cobertura", "Barra"]), s.choice(["W 310 × 38,7", "W 610 × 155,0"]))
                for x in (0.0, 6.0, 12.0)] if vigas else []
    for x in s.sample([*grade, b], s.choice([0, 1, 2, 3])):
        if x not in (0.0, 6.0, 12.0):
            solta = s.random() < 0.25
            vizinhas.append(((x, y), (x, y + (1.0 if solta else alem)), "Barra" if solta else s.choice([bm.CORRENTE, bm.MAO, "Barra", "Viga de cobertura"]),
                             "W 200 × 46,1"))
    if s.random() < 0.4:                                         # outra reta ao lado, que as vizinhas alcançam
        vizinhas.append(((a, y + alem), (b, y + alem), funcao, perfil))
    nos = [s.choice([x for x in (*grade, b) if x > 12.0])] if b > 12.0 and s.random() < 0.3 else []
    return dict(extremos=(a, b), emendas=sorted(s.sample(grade, s.choice([1, 1, 2, 3]))), y=y, funcao=funcao, perfil=perfil, carga=s.choice([1.0, 3.0, 6.0]),
                vizinhas=vizinhas, nos=nos)


def medir(caso, pontos) -> tuple[float, float]:
    """(aproveitamento da flecha na verificação, o tirado da descida do pórtico)."""
    p, e = _galpao()
    y = caso["y"]
    ids = {_barra(e, (a, y, Z), (b, y, Z), funcao=caso["funcao"], perfil=caso["perfil"], carga_variavel=caso["carga"]).id for a, b in zip(pontos, pontos[1:])}
    for u, v, funcao, perfil in caso["vizinhas"]:
        _barra(e, (*u, Z), (*v, Z), funcao=funcao, perfil=perfil)
    e.nos_metalicos += [nm.NoMetalico(f"N{x}", ponto=(x, y, Z), vinculo=nm.OUTRO, restricoes=(False, False, True, False, False, False)) for x in caso["nos"]]
    snap = cargas.carregar_portico(p, e, portico.gerar(p, e))
    resultados = cm.resolver_casos(snap)
    v = ve.Verificador(p, e, (snap, resultados))
    app = max((w.aproveitamento for q in v.resultado().perfis if q.elemento_id in ids for w in q.verificacoes if w.nome == "Flecha"), default=0.0)
    limite = v._v("metalicas_flecha_cobertura" if caso["funcao"] in ve.COBERTURA else "metalicas_flecha_viga")  # noqa: SLF001
    xs, estacoes = {n.id: n.x for n in snap.nos}, []
    for b in snap.barras:
        if b.tipo != "elo_rigido" and b.origem and b.origem[0].elemento_id in ids:
            L = cm._comprimento(snap, b)  # noqa: SLF001
            estacoes += [(xs[b.no_i] + (xs[b.no_j] - xs[b.no_i]) * t.x / L, t) for t in cm.estacoes(snap, b.id, 8)]
    estacoes.sort(key=lambda q: q[0])
    x = np.array([q[0] for q in estacoes])
    desce = {}
    for c in {c for rara in v.raras for c, _f in rara.parcelas}:
        d = [(cm.deslocamento_na_estacao(snap, v.resultados[c], t, com_momento=True), v.resultados[c].eixos[t.barra]) for _x, t in estacoes]
        desce[c] = np.array([-sum(u[k] * eixos[k][2] for k in range(3)) for u, eixos in d])
    a, b, pior = pontos[0], pontos[-1], 0.0
    apoios = {q for q in (0.0, 6.0, 12.0, *caso["nos"]) if a <= q <= b}
    cortes = sorted({a, b, *apoios})
    for rara in v.raras:
        w = sum(f * desce[c] for c, f in rara.parcelas)
        for u, t in zip(cortes, cortes[1:]):
            onde, (wu, wt) = (x >= u - 1e-6) & (x <= t + 1e-6), np.interp((u, t), x, w)
            reta = wu + (wt - wu) * (x[onde] - u) / (t - u) if u in apoios and t in apoios else wu if u in apoios else wt
            vao = (t - u) * (1.0 if u in apoios and t in apoios else 2.0)
            pior = max(pior, float(np.abs(w[onde] - reta).max()) * limite / vao)
    return app, pior


def main(semente=1, segundos=50.0, cena="pilares"):
    comeco, resumo, piores, k = time.time(), Counter(), [], 0
    while time.time() - comeco < segundos:
        caso, k = sortear(random.Random(semente * 100000 + k), cena == "vigas"), k + 1
        a, b = caso["extremos"]
        for nome, pontos in (("inteira", (a, b)), ("emendada", (a, *caso["emendas"], b))):
            try:
                app, nos = medir(caso, pontos)
            except Exception as erro:  # noqa: BLE001 — o sorteio também monta mecanismos
                resumo[type(erro).__name__] += 1
                continue
            resumo["casos"] += 1
            if nos > 0.05 and not 0.97 * nos <= app <= 1.3 * nos:
                tipo = "contra" if app < nos else "a mais"
                resumo[tipo] += 1
                piores.append((nos / max(app, 1e-3) if app < nos else app / nos, tipo, nome, round(app, 3), round(nos, 3), caso))
    print(dict(resumo))
    for q in sorted(piores, key=lambda q: -q[0])[:10]:
        print(*q[1:])


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 50.0, sys.argv[3] if len(sys.argv) > 3 else "pilares")
