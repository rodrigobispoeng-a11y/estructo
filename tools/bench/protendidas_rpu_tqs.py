"""VI.11b2c11: lajes com RPU × TQS, região a região, contra o RPU-<nnnn>.DAT da obra.

Uso: python tools/bench/protendidas_rpu_tqs.py <pasta do edifício no TQS> [--plantas A B] [--guardar pasta] [--saida placar.json]

Importa a obra, resolve a grelha de cada planta com RPU e compara, nas estações que o TQS gravou: geometria da seção, forças
P(t = 0) e P∞, excentricidade, momento médio por metro (PP e quase permanente) e hiperestático, tensões (ato, quase permanente
e frequente, nas duas fibras) e passiva. A diferença de cada grandeza numa RPU é a mediana de |Estructo − TQS| sobre o maior
valor da RPU no TQS; «na meta» = até 5 % (D-1881; 10 % na passiva). `--guardar` reaproveita a obra importada e as grelhas resolvidas
entre rodadas (apagar a pasta depois de mudar a importação ou a grelha).
As linhas «(barras)» fazem a média como o TQS (D-3011): a média simples do momento por metro de cada barra de laje no corte, em que a barra
estreita da faixa maciça pesa como a da nervura; as outras usam a do Estructo, momento total ÷ largura. Só lê a pasta do TQS; a saída com dados de obra fica fora do repositório."""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np

TF = 9.80665
KGF_CM2 = 10.19716                    # MPa → kgf/cm²
META, META_ACO = 0.05, 0.10
SEM_SOLUCAO = 21.9                   # cm²/m no RPU-DAT
GRANDEZAS = ("área", "inércia", "P(t=0)", "P∞", "excentricidade", "M pp", "M qp", "hiperestático",
             "M pp (barras)", "hiper. (barras)", "σ ato", "σ qp", "σ freq", "passiva")


def projeto_da_pasta(pasta: str):
    """(projeto, edifício, leitura da pasta) montados como no `validar_obra`."""
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.importar_rpus import criterios_sem_hiperestatico
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    edificio, _avisos = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    criterios = [*ep.criterios_do_tqs(lido, edificio), *criterios_sem_hiperestatico(lido, edificio)]
    return Projeto(obra=Obra("diag", autores=["A"]), edificios=[edificio], criterios=criterios), edificio, lido


def comparar_rpu(grelha, edificio, pavimento, rpu, reg, central, fck: float) -> dict:
    """{grandeza: (vetor do TQS, vetor do Estructo)} nas estações do TQS, em unidades do TQS (tf, cm, kgf/cm²)."""
    from estructo.analitico import combinacoes as cm
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import esforcos_rpu as er
    from estructo.lajes import hiperestatico as hp
    from estructo.tqs import rpu_dat as rd
    from estructo.vigas import processamento as vpr
    grelha = vpr.grelha_das_rpus(grelha)                          # D-3010
    env, ev, c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central)
    fins = dt.finalidades_da_elevacao(grelha, env, central)
    s0, x = env.s[0], np.array(reg.x) / 100.0
    est, corte = np.array(ev.estacoes) - s0, np.array(env.s) - s0
    v = lambda k: np.array(reg.vetor(k))                                                          # noqa: E731
    area, _yc, inercia = (np.array(q) for q in zip(*(rd.secao_t(*q) for q in zip(v(36), v(37), v(38), v(39)))))
    # com RTE o TQS divide por metro da região (vetor 37) e o Estructo, por metro da RPU: compara no divisor do TQS
    b = 100.0 * ev.largura / v(rd.V_LARGURA)
    secoes = [ev.secao_em(s0 + q) for q in x]
    perdas = el.perdas_da_rpu(ev, rpu, float(c["mu"]), float(c["k"]), float(c["acomodacao"]), float(c["ep"]))
    r = {"área": (area, np.array([1e4 * s.area for s in secoes])),
         "inércia": (inercia, np.array([1e8 * s.inercia for s in secoes])),
         "P(t=0)": (v(rd.V_P0), np.interp(x, est, perdas.p_t0) / TF),
         "P∞": (v(rd.V_PINF), np.interp(x, est, perdas.p_inf) / TF),
         "excentricidade": (v(1), np.array([100.0 * ev.excentricidade(s0 + q) for q in x]))}
    casos = {n: k for k, n in enumerate(env.combinacoes)}
    por_fin = {}
    for n, f in zip(env.combinacoes, fins):
        por_fin.setdefault((f or "").lower(), n)
    pp = er.envoltoria_da_rpu(grelha, pavimento, rpu, finalidade="nenhuma",
                              extras=[cm.CombinacaoAnalise("PP", "caso", (("PP", 1.0),), "")])
    r["M pp"] = (v(28), np.interp(x, np.array(pp.s) - pp.s[0], pp.por_metro(0)) / TF * b)
    hiper = np.interp(x, corte, env.por_metro(casos[por_fin["hiperestático"]])) / TF * b if "hiperestático" in por_fin else 0.0 * x
    r["hiperestático"] = (v(32), hiper)
    for nome, fin, (inf, sup) in (("σ ato", el.FINALIDADE_ATO, (14, 15)), ("σ qp", "quase permanente", (16, 17)),
                                  ("σ freq", "frequente", (18, 19))):
        if fin.lower() not in por_fin:
            continue
        k = casos[por_fin[fin.lower()]]
        forcas = dt.forcas_da_combinacao(ev, rpu, fin, c)
        mp = el.momentos_de_projeto(env.por_metro(k), [q[k] for q in env.pico_max], [q[k] for q in env.pico_min],
                                    *el.criterios_de_momento(fin, c))
        m = np.interp(x, corte, mp)
        s = np.array([ev.tensoes(s0 + q, mm, dt.forca_no_ponto(ev, forcas, s0 + q)) for q, mm in zip(x, m)]) * KGF_CM2
        r[nome] = (np.concatenate([v(inf), v(sup)]), np.concatenate([s[:, 1], s[:, 0]]))
        if nome == "σ qp":
            r["M qp"] = (v(29), np.interp(x, corte, env.por_metro(k)) / TF * b - hiper)
    if hp.CASO in grelha.resultados:
        barras = media_das_barras(grelha, pavimento, rpu, x, ("PP", hp.CASO))
        r["M pp (barras)"], r["hiper. (barras)"] = (v(28), barras[:, 0]), (v(32), barras[:, 1])
    adotada = passiva(ev, env, fins, rpu, fck, c)
    if adotada is not None:
        # 22 = fibra inferior, 23 = superior; o TQS só arma a face tracionada, e 22 cm²/m é a marca «sem solução» dele
        t, e = np.concatenate([v(22), v(23)]), np.concatenate([np.interp(x, est, adotada[q]) * b for q in (2, 1)])
        com = (t > 0.0) & (t < SEM_SOLUCAO)
        if com.any():
            r["passiva"] = (t[com], e[com])
    return r


_CAMPOS: dict = {}            # os campos da última grelha (uma por planta)


def media_das_barras(proc, pavimento, rpu, x, casos) -> np.ndarray:
    """[x][caso] a média simples, como o TQS, do momento por metro (tf·m/m) das barras de laje cortadas na abscissa x (m) da RPU:
    uma por linha da grelha (no nó, a média das duas barras), a menos de 45° da RPU."""
    import math

    from estructo.analitico import combinacoes as cm
    from estructo.lajes import esforcos_rpu as er
    if _CAMPOS.get("de") is not proc:
        extras = [cm.CombinacaoAnalise(k, "caso", ((k, 1.0),), "") for k in casos]
        _CAMPOS.update(de=proc, campos=er.campos_da_grelha(proc, [la.id for la in pavimento.lajes], "nenhuma", extras,
                                                          er.vigas_protendidas(pavimento))[0])
    campos = _CAMPOS["campos"]
    env = er.envoltoria_da_rpu(proc, pavimento, rpu, finalidade="nenhuma",
                               extras=[cm.CombinacaoAnalise(casos[0], "caso", ((casos[0], 1.0),), "")])
    s = np.array(env.s) - env.s[0]
    regioes = [g[0] for g in er.regioes_da_rpu(pavimento, rpu)]
    a = np.array([q.a for q in campos])
    d = np.array([q.direcao() for q in campos])
    comp = np.array([math.dist(q.a, q.b) for q in campos])
    saida = []
    for q in x:
        i = min(max(int(np.searchsorted(s, q)) - 1, 0), len(s) - 2)
        f = min(max((q - s[i]) / max(s[i + 1] - s[i], 1e-9), 0.0), 1.0)
        p = np.array(env.pontos[i]) * (1.0 - f) + np.array(env.pontos[i + 1]) * f
        t = np.array(env.tangentes[i])
        cos = d @ t
        paralelas = np.abs(cos) > 0.707
        z = np.where(paralelas, -((a - p) @ t) / np.where(paralelas, cos, 1.0), -1.0)
        lado = (a + d * z[:, None] - p) @ np.array((-t[1], t[0]))
        faixas = [w for g in regioes for w in er._intervalos_no_poligono(tuple(p), (-t[1], t[0]), g)]
        linhas: dict = {}
        for k in np.nonzero(paralelas & (z >= -1e-6) & (z <= comp + 1e-6))[0]:
            if any(u - 1e-3 <= lado[k] <= v + 1e-3 for u, v in faixas):
                linhas.setdefault(round(float(lado[k]), 3), []).append(campos[k].no_ponto(float(z[k])))
        saida.append(np.mean([np.mean(v, axis=0) for v in linhas.values()], axis=0) if linhas else [0.0] * len(casos))
    return np.array(saida) / TF


def passiva(ev, env, fins, rpu, fck: float, c: dict):
    """Passiva adotada (cm²/m) nas estações da elevação, (superior, inferior), pela envoltória das combinações de ELU."""
    from estructo.lajes import elevacao_rpu as el
    colunas = [el.momentos_de_projeto(env.por_metro(k), [q[k] for q in env.pico_max], [q[k] for q in env.pico_min],
                                      *el.criterios_de_momento("ELU", c)) for k, f in enumerate(fins) if f == "ELU"]
    if not colunas:
        return None
    arm = el.armaduras_da_rpu(ev, rpu, [max(q) for q in zip(*colunas)], [min(q) for q in zip(*colunas)], fck,
                              float(c["c_passiva_sup"]), float(c["c_passiva_inf"]))
    n = len(arm.s)
    return arm, [arm.adotada_sup(i) for i in range(n)], [arm.adotada_inf(i) for i in range(n)]


def resumo(tqs, estructo) -> tuple[float, float, float]:
    """(maior valor no TQS, mediana de |Δ|, mediana de |Δ| ÷ maior), sem as duas pontas da RPU."""
    n = 2 if len(tqs) > 6 else 0
    t, e = (np.asarray(q, float)[n:len(q) - n or None] for q in (tqs, estructo))
    maior, dif = float(np.max(np.abs(t))), float(np.median(np.abs(e - t)))
    return maior, dif, dif / maior if maior > 1e-9 else 0.0


def comparar_planta(projeto, edificio, pavimento, pasta: Path, guardar: Path | None) -> dict:
    from estructo.lajes import esforcos_rpu as er
    from estructo.lajes import hiperestatico as hp
    from estructo.tqs import rpu_dat as rd
    from estructo.vigas import processamento as vpr
    arq = guardar / f"grelha_{pavimento.nome}.pk" if guardar else None
    if arq is not None and arq.exists():
        grelha = pickle.loads(arq.read_bytes())               # gravado por este mesmo roteiro
    else:
        grelha = vpr.resolver_grelha(projeto, edificio, pavimento.id)
        if arq is not None:
            guardar.mkdir(parents=True, exist_ok=True)
            arq.write_bytes(pickle.dumps(grelha))
    central = hp.central(projeto, edificio, pavimento)
    _indice, vivas = rd.ler_pavimento(pasta, rd.planta_atual(pasta))
    fck = float(edificio.fck_do_pavimento(pavimento))
    por_nome = {r.nome: r for r in pavimento.rpus}
    saida = {}
    with er.campos_guardados():
        for reg in vivas:
            pares = comparar_rpu(grelha, edificio, pavimento, por_nome[f"RPU {reg.numero}"], reg, central, fck)
            saida[reg.numero] = {g: resumo(*p) for g, p in pares.items()}
    return saida


def placar(plantas: dict) -> list[str]:
    """Uma linha por grandeza: RPUs na meta e a mediana das diferenças, por planta e no total."""
    linhas = [f"{'grandeza':16s}" + "".join(f"{p[:14]:>16s}" for p in plantas) + f"{'total':>16s}"]
    for g in GRANDEZAS:
        colunas = [[r[g][2] for r in rpus.values() if g in r] for rpus in plantas.values()]
        colunas.append([q for c in colunas for q in c])
        meta = META_ACO if g == "passiva" else META
        if colunas[-1]:
            linhas.append(f"{g:16s}" + "".join(
                f"{f'{sum(q <= meta for q in c)}/{len(c)} {100 * float(np.median(c)):.1f}%' if c else '-':>16s}" for c in colunas))
    return linhas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta")
    ap.add_argument("--plantas", nargs="*")
    ap.add_argument("--guardar", type=Path)
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--piores", type=int, default=0, help="lista as N maiores diferenças de cada grandeza")
    args = ap.parse_args(argv)
    arq = args.guardar / "projeto.pk" if args.guardar else None
    if arq is not None and arq.exists():
        projeto, lido = pickle.loads(arq.read_bytes())        # gravado por este mesmo roteiro
        edificio = projeto.edificios[0]
    else:
        projeto, edificio, lido = projeto_da_pasta(args.pasta)
        if arq is not None:
            args.guardar.mkdir(parents=True, exist_ok=True)
            arq.write_bytes(pickle.dumps((projeto, lido)))
    pastas = {p.nome: p.ldf.parent for p in lido.plantas if p.ldf is not None}
    plantas = {}
    for pav in edificio.pavimentos:
        if not pav.rpus or (args.plantas and pav.nome not in args.plantas):
            continue
        t = time.time()
        plantas[pav.nome] = comparar_planta(projeto, edificio, pav, pastas[pav.nome], args.guardar)
        print(f"{pav.nome}: {len(plantas[pav.nome])} RPUs em {time.time() - t:.0f} s", flush=True)
    print("\n".join(placar(plantas)))
    if args.piores:
        for g in GRANDEZAS:
            itens = sorted(((r[g][2], p, n, r[g]) for p, q in plantas.items() for n, r in q.items() if g in r), reverse=True)
            print(g, "; ".join(f"{p} RPU {n}: {100 * d:.0f}% ({v[1]:.2f} de {v[0]:.2f})" for d, p, n, v in itens[:args.piores]))
    if args.saida:
        args.saida.write_text(json.dumps(plantas, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
