"""Sorteia vigas protendidas e confere a As de cima nas faces dos apoios contra o pedido do VigaCalc (V.8h, D-4557).

    QT_QPA_PLATFORM=offscreen OMP_NUM_THREADS=1 python tools/bench/sortear_protendidas_apoios.py [semente] [n]

De 1 a 3 vãos, com e sem balanço, 30 % com a altura mudando de vão para vão, 40 % com o começo apoiado em outra viga. O pedido é o `as_sup` do VigaCalc interpolado na face,
com a mínima da seção dali, sem passar pelas seções do dimensionamento da passiva. Ficam fora as vigas que não passam no ELU ou em serviço. Sementes 1 e 2, 40 vigas cada: 10 com falta
antes da D-4557 e nenhuma depois; aço de 20 585,0 para 20 768,6 kg."""
import pathlib
import random
import sys

import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from test_grelha_pavimento import _pilar  # noqa: E402

from estructo.modelo import Edificio, Pavimento, Projeto  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402
from estructo.protensao import processamento as pp  # noqa: E402
from estructo.vigas import armacao as am  # noqa: E402
from estructo.vigas import processamento as pr  # noqa: E402


RHO_MIN_C35, AP_127 = 0.00164, 0.987          # cm²/cm² e cm²: C35 e cordoalha de 12,7 mm


def viga(rnd: random.Random):
    """(projeto, edifício, pavimento, viga, descrição)."""
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    xs = [0.0]
    for _ in range(rnd.randint(1, 3)):
        xs.append(xs[-1] + rnd.choice([5, 7, 9, 11]))
    em_viga = rnd.random() < 0.4
    for i, x in enumerate(xs):
        if em_viga and i == 0:
            _pilar(ed, "PA", x, -2.5, fund, fund, b=0.3, h=0.3)
            _pilar(ed, "PB", x, 2.5, fund, fund, b=0.3, h=0.3)
            ter.vigas.append(el.Viga("VA", b=0.3, h=0.7, pontos=[(x, -2.5), (x, 2.5)]))
        else:
            _pilar(ed, f"P{i + 1}", x, 0.0, fund, fund, b=rnd.choice([0.3, 0.6]), h=0.3)
    fim = xs[-1] + rnd.choice([0, 0, 1.5, 2.5])
    b, h, g, q = rnd.choice([0.25, 0.35]), rnd.choice([0.6, 0.7, 0.9]), rnd.choice([10, 20, 30]), rnd.choice([5, 10, 15])
    pts = xs + ([fim] if fim > xs[-1] else [])
    alturas = [rnd.choice([h, h + 0.3]) for _ in pts[1:]] if rnd.random() < 0.3 else []
    v = el.Viga("V1", b=b, h=h, pontos=[(x, 0.0) for x in pts], protensao="Viga protendida", sem_peso_proprio=True,
                secoes_trecho=[{"trecho": i, "b": b, "h": z} for i, z in enumerate(alturas)])
    v.cargas += [el.CargaAplicada(valor=g, descricao="l"), el.CargaAplicada(natureza="Variável", valor=q, descricao="u")]
    ter.vigas.append(v)
    return Projeto(edificios=[ed]), ed, ter, v, f"x = {pts}, {b}/{alturas or h}, g = {g}, q = {q}{', começo em viga' if em_viga else ''}"


def faltas(vp) -> list[str]:
    res, r = vp.dimensionamento, vp.protensao.dimensionamento
    xs, lb, saida = vp.protensao.s(r.x), am._lb_porta(res), []
    for ap in res.entrada.apoios:
        for lado, x in (("esq.", ap.s0), ("dir.", ap.s1)):
            if not res.entrada.s_inicio + 0.01 < x < res.entrada.s_fim - 0.01:
                continue
            pede = float(np.interp(x, xs, r.as_sup))
            if pede > 0.01:                                  # a mínima da seção dali, que na viga de altura variável não é a do VigaCalc (Tabela 19.1)
                b, h = (100.0 * z for z in res.entrada.secao(x + (-1e-3 if lado == "esq." else 1e-3)))
                pede = max(pede, RHO_MIN_C35 * b * h - 0.5 * r.n * AP_127, 0.5 * RHO_MIN_C35 * b * h)
            tem = sum(b.qtd * np.pi * b.phi ** 2 / 400 * am._fracao_principal(b, x, lb) for b in vp.armacao.barras
                      if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL and b.s0 <= x <= b.s1)
            if pede > 0.01 and tem < pede * 0.995:
                saida.append(f"{ap.nome} ({lado}): {tem:.2f} < {pede:.2f} cm²")
    return saida


def main() -> None:
    rnd = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    total = com_falta = 0
    kg = 0.0
    for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 20):
        proj, ed, ter, v, descricao = viga(rnd)
        proc = pr.resolver_grelha(proj, ed, ter.id)
        pp.processar_protendidas(proj, ed, proc)
        vp = proc.vigas[v.id]
        if vp.erro:
            print(descricao, vp.erro)
            continue
        total, kg, r = total + 1, kg + am.massa_kg(vp.armacao), vp.protensao.dimensionamento
        if r.ok_elu and r.ok_servico and (ruins := faltas(vp)):
            com_falta += 1
            print(descricao, ruins, "aviso:", vp.falta_no_apoio)
    print(f"{total} vigas, {com_falta} com falta, {kg:.1f} kg")


if __name__ == "__main__":
    main()
