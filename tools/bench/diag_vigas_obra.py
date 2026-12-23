"""Diagnóstico das vigas de uma obra do TQS no Estructo, sem a rodada inteira do `validar_obra` (VI.11t, 15/12/2026).

Importa a pasta do TQS como o `tools/validar_obra.py` (mesmos critérios, mesmos `--criterio`), roda só os passos que
as vigas pedem (fôrmas, grelhas, pórtico, vigas) e guarda o resultado das vigas num pickle; as chamadas seguintes com
`--de <pickle>` só leem e imprimem. Para cada viga pedida: a envoltória de cálculo (Md mín e máx nos 13 pontos de cada
vão, de eixo a eixo dos apoios), as seções de flexão (rótulo, s, Md, As, x/d, bf) e os lados do negativo (D-2313).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/diag_vigas_obra.py <pasta TQS> --guardar /tmp/vigas.pkl "Piso 2:V5" "Tipo:V5"
    python tools/bench/diag_vigas_obra.py --de /tmp/vigas.pkl "Transição:V5"
    python tools/bench/diag_vigas_obra.py --de /tmp/vigas.pkl --mesas <pasta TQS>
`--mesas`: a largura da mesa de cada vão (bw + abas) contra o «BCs» do RELGER de cada planta (D-2315).
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

GRUPOS = ("formas", "grelhas", "portico", "vigas")


def processar(pasta: str, criterios_extra: dict, processos: int) -> dict:
    """{nome da planta (maiúsculo): {nome da viga: ProcessamentoViga}} como o `validar_obra` monta o projeto."""
    from pathlib import Path

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841 (os passos usam o Qt sem janela)
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.importar_rpus import criterios_sem_hiperestatico
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=[*ep.criterios_do_tqs(lido, edificio), *criterios_sem_hiperestatico(lido, edificio)])
    if criterios_extra:
        from estructo import criterios as cr
        projeto.criterios = [c for c in projeto.criterios if c.chave not in criterios_extra]
        projeto.criterios += [Criterio(k, bool(v) if cr.POR_CHAVE[k].tipo == "sim/não" else v, "edifício",
                                       edificio.id) for k, v in criterios_extra.items()]
    r = eg.executar(projeto, edificio, GRUPOS, processos=processos)
    for k, v in {**r.erros, **r.erros_vigas}.items():
        print(f"erro {k}: {v}", flush=True)
    saida = {}
    for pav in edificio.pavimentos:
        proc = r.vigas.get(pav.id)
        if proc is not None:
            saida[pav.nome.strip().upper()] = {v.nome: v for v in proc.vigas.values()}
    return saida


def _n(x: float) -> str:
    return f"{x:8.2f}"


def imprimir(vp) -> None:
    from estructo.vigas import dimensionamento as dm
    ent, res = vp.entrada, vp.dimensionamento
    if ent is None or res is None:
        print("  sem cálculo")
        return
    env = res.envoltoria
    print(f"  bw × h = {ent.b:.2f} × {ent.h:.2f}; apoios: "
          + ", ".join(f"{a.nome} [{a.s0:.3f}; {a.s1:.3f}]" for a in ent.apoios))
    for v in sorted(ent.vaos, key=lambda w: w.s0):
        if v.apoio_esq is None or v.apoio_dir is None:
            continue
        e0 = 0.5 * (v.apoio_esq.s0 + v.apoio_esq.s1)
        e1 = 0.5 * (v.apoio_dir.s0 + v.apoio_dir.s1)
        pts = [e0 + i * (e1 - e0) / 12 for i in range(13)]
        mn = [dm._interp_x(list(env.x), list(env.m_min), s) for s in pts]
        mx = [dm._interp_x(list(env.x), list(env.m_max), s) for s in pts]
        print(f"  vão {v.indice} (eixos {e0:.3f} a {e1:.3f}; mesa {ent.mesa_vao(v) if ent.mesas else None})")
        print("    Md mín:" + "".join(_n(x) for x in mn))
        print("    Md máx:" + "".join(_n(x) for x in mx))
    for nome, secs in (("flexão", res.flexao), ("lados", res.flexao_lados)):
        for s in secs:
            r = s.resultado
            print(f"  {nome:6s} {s.rotulo:24s} s = {s.s:7.3f}  Md = {s.md:8.2f}  As = {r.as_adotada:6.2f} "
                  f"(calc {r.as_calc:5.2f}, mín {r.as_min:5.2f})  x/d = {r.x_d:.2f}  bf = {r.sec.bf:.0f}")


def mesas(dados: dict, pasta: str, tol: float = 0.0055) -> None:
    """VI.11u (D-2315): bw + abas do vão no Estructo × «BCs» da geometria do vão no RELGER de cada planta."""
    import re
    from pathlib import Path

    from estructo.tqs import normalizar_nome
    tot = iguais = 0
    for rel in sorted(Path(pasta).glob("*/VIGAS/RELGER.LST")):
        planta = rel.parent.parent.name
        vs = {normalizar_nome(k): v for k, v in dados.get(planta.strip().upper(), {}).items()}
        for bloco in rel.read_text(encoding="latin1").split("Viga=")[1:]:
            nome = bloco.split()[1]
            vp = vs.get(normalizar_nome(nome))
            if vp is None or vp.entrada is None:
                continue
            ent = vp.entrada
            vaos = sorted(ent.vaos, key=lambda v: v.s0)
            for m in re.finditer(r"Vao=\s*(\d+)\s*/L=\s*([\d.]+)\s*/B=\s*[\d.]+\s*/H=\s*[\d.]+\s*/BCs=\s*([\d.]+)",
                                 bloco):
                k, ell, bcs = int(m.group(1)), float(m.group(2)), float(m.group(3))
                if k > len(vaos):
                    continue
                v = vaos[k - 1]
                tot += 1
                ms = ent.mesa_vao(v) if ent.mesas else None
                bf = ent.secao_vao(v)[0] + (ms[0] if ms else 0.0)
                if abs(bf - bcs) > tol:
                    print(f"  {planta:10s} {nome:5s} vão {k}: TQS BCs {bcs:.3f} (L {ell:.2f}) × Estructo {bf:.3f}")
                else:
                    iguais += 1
    print(f"mesas iguais: {iguais} de {tot} vãos")


def _redimensionar(dados: dict, pares: list[str]) -> None:
    """Refaz o dimensionamento de cada viga do pickle com o código atual e os campos trocados (VI.11y, 15/12/2026)."""
    import ast
    from dataclasses import replace

    from estructo.vigas import dimensionamento as dm
    troca = {k: ast.literal_eval(v) for k, v in (p.split("=", 1) for p in pares)}
    for vs in dados.values():
        for vp in vs.values():
            if vp.entrada is None or vp.dimensionamento is None:
                continue
            par = replace(vp.dimensionamento.parametros, **troca)
            vp.dimensionamento = dm.dimensionar_viga(vp.entrada, vp.esforco, par)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta_tqs", nargs="?")
    ap.add_argument("vigas", nargs="*", help="«Planta:Viga», ex. «Piso 2:V5»")
    ap.add_argument("--de", default="", help="pickle de uma rodada anterior")
    ap.add_argument("--guardar", default="", help="grava o pickle das vigas")
    ap.add_argument("--processos", type=int, default=2)
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    ap.add_argument("--par", action="append", default=[], metavar="CAMPO=VALOR",
                    help="com --de: redimensiona do pickle com o código atual e este campo de ParametrosViga trocado")
    ap.add_argument("--mesas", default="", metavar="PASTA_TQS", help="compara a largura da mesa com o BCs do RELGER")
    a = ap.parse_args()
    if a.de:
        vigas = [x for x in ([a.pasta_tqs] if a.pasta_tqs else []) + a.vigas]
        with open(a.de, "rb") as f:
            dados = pickle.load(f)
    else:
        vigas = a.vigas
        extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
        dados = processar(a.pasta_tqs, extra, a.processos)
        if a.guardar:
            with open(a.guardar, "wb") as f:
                pickle.dump(dados, f)
    if a.de and a.par:
        _redimensionar(dados, a.par)
        if a.guardar:                    # D-2454: o pickle redimensionado, para o `placar_vigas_pickle.py`
            with open(a.guardar, "wb") as f:
                pickle.dump(dados, f)
    if a.mesas:
        mesas(dados, a.mesas)
    for alvo in vigas:
        planta, viga = alvo.split(":", 1)
        vp = dados.get(planta.strip().upper(), {}).get(viga.strip())
        print(f"== {planta} · {viga}")
        if vp is None:
            print("  não achada")
            continue
        imprimir(vp)


if __name__ == "__main__":
    main()
