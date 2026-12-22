"""Sondas no TQS V26 da CARGA de peso próprio da faixa maciça de borda da nervurada na grelha (VI.11z25, D-2355).

No FOR*M.GRE o TQS dá a cada barra da nervurada uma carga fixa por seção: a nervura (seção T) leva (e²·h − V)·γ/e/2,
com V o volume do vazio da tabela do FABNER.DAT, e a faixa maciça de borda (retângulo b = w, a largura da face da viga
ao vazio médio, D-2333) leva um valor que as sondas S5d-borda de 30/11 (PavPlus 610 C10 H10: w 0,15/0,25/0,36/0,50 →
0,071/0,102/0,136/0,178 tf/m) e a obra-padrão (Atex 610 N125 C5 H25, w 0,372 → 0,206) não bastam para separar. Estas
sondas variam w, capa, altura e fôrma, uma coisa por vez.

Cada sonda: 1 painel, 4 pilares 20 × 20 nos cantos, 4 vigas 15/50 no eixo, L1 nervurada com n × n vazios pelo centro e
a mesma borda w (face da viga → borda do vazio médio) nos 4 lados. Só grava em C:\\TQS\\EST-SONDA-FX-… (novo);
C:\\TQSW só leitura. Depois de processar, imprime e grava (sonda-faixa-<NOME>.txt, ao lado deste arquivo) as seções de
laje do FOR0003M.GRE (b, h, bf, hf, tipo) com as cargas do caso 2 (peso próprio), o volume e a carga da L1 do GREFOR.LST.

Uso (no notebook, Python313 do TQS, na pasta da ponte; em segundo plano com tools/tqs_ponte/janelas.py):
    python tools/tqs_ponte/sonda_faixa_nervurada.py --lista
    python tools/tqs_ponte/sonda_faixa_nervurada.py EST-SONDA-FX-ATEX-W37 [--so-medir]
"""
from __future__ import annotations

import math
import shutil
import sys
import time
import traceback
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

VIGA_B = 15.0                       # cm
FABNER_V26 = Path(r"C:\TQSW\SUPORTE\FORMAS\FABNER.DAT")
# fôrmas do FABNER.DAT de fábrica da V26 (pasta suporte): (fabricante, nome, capa, altura, LN, DN, LS) em cm
ATEX_C5_H25 = ("Atex", "Atex 610 N125 Capa 5.0 H 25.0", 5.0, 25.0, 12.5, 44.9, 19.6)
ATEX_C10_H25 = ("Atex", "Atex 610 N125 Capa 10.0 H 25.0", 10.0, 25.0, 12.5, 44.9, 19.6)
ATEX_C5_H20 = ("Atex", "Atex 610 N125 Capa 5.0 H 20.0", 5.0, 20.0, 12.5, 45.6, 18.3)
PAV_C12_H10 = ("Impacto", "PavPlus 610 Capa 12 H 10", 12.0, 10.0, 12.5, 47.0, 15.5)
PAV_C10_H20 = ("Impacto", "PavPlus 610 Capa 10 H 20", 10.0, 20.0, 12.5, 45.0, 19.5)
# nome → (fôrma, w em cm, n vazios por direção)
SONDAS = {
    "EST-SONDA-FX-ATEX-W37": (ATEX_C5_H25, 37.2, 7),       # a obra-padrão (L9 do Piso 2)
    "EST-SONDA-FX-ATEX-W20": (ATEX_C5_H25, 20.0, 7),
    "EST-SONDA-FX-ATEX-W50": (ATEX_C5_H25, 50.0, 7),
    "EST-SONDA-FX-ATEXC10-W37": (ATEX_C10_H25, 37.2, 7),   # só a capa muda
    "EST-SONDA-FX-ATEXH20-W37": (ATEX_C5_H20, 37.2, 7),    # só a altura muda
    "EST-SONDA-FX-PAVC12-W36": (PAV_C12_H10, 36.0, 7),     # a S5d-borda W36 com a capa 12
    "EST-SONDA-FX-PAVH20-W36": (PAV_C10_H20, 36.0, 7),     # a S5d-borda W36 com a altura 20
    # D-2355: o tamanho da laje muda com a faixa fixa («faixa = resto do total da laje»?)
    "EST-SONDA-FX-ATEX-W37-N4": (ATEX_C5_H25, 37.2, 4),
    "EST-SONDA-FX-ATEX-W37-N10": (ATEX_C5_H25, 37.2, 10),
    "EST-SONDA-FX-ATEX-W37-N13": (ATEX_C5_H25, 37.2, 13),
}


def geometria(nome: str):
    """(L de eixo em cm, dict da nervura do `ida` com os vazios pelo centro, info)."""
    (fab, forma, capa, altura, ln, dn, ls), w, n = SONDAS[nome]
    nerv_media = (ln + ls) / 2                       # intereixo = DN + (LN + LS)/2
    livre = 2 * w + n * dn + (n - 1) * nerv_media
    L = round(livre + VIGA_B, 4)
    a = VIGA_B / 2
    c = [a + w + dn / 2 + i * (dn + nerv_media) for i in range(n)]
    vazios = [{"centro": [round(x, 4), round(y, 4)], "dx": dn, "dy": dn} for y in c for x in c]
    nerv = {"capa": capa, "altura": altura, "angulo": 0.0, "enchimento": 0.0, "x": [ln, dn, ls], "y": [ln, dn, ls],
            "catalogo_tqs": [fab, forma], "capiteis": [], "vazios": vazios}
    return L, nerv, {"forma": forma, "w": w, "n": n, "livre": round(livre, 3), "intereixo": dn + nerv_media}


def ida(nome: str, L: float, nerv: dict) -> dict:
    pil = lambda p, x, y: {"nome": p, "nasce": "Fundação", "morre": "Piso 1", "nasce_em": "Vinculado no solo",
                           "trabalho": "Compressão",
                           "lances": [{"planta": "Piso 1", "secao": "R", "b": 20.0, "h": 20.0, "angulo": 0.0,
                                       "centro": [x, y]}]}
    viga = lambda v, a, b: {"nome": v, "pontos": [a, b], "b": VIGA_B, "h": 50.0, "dfs": 0.0, "cargas": [],
                            "apoios": []}
    return {"formato": "estructo-ida-tqs", "versao": 1, "edificio": {"nome": nome},
            "casos": [{"nome": "G", "natureza": "Permanente"}, {"nome": "Q", "natureza": "Variável"}],
            "analise": {"acoes_horizontais": False, "vento": None, "p_delta": "nunca"},
            "plantas": [
                {"nome": "Fundação", "classe": 1, "pe_direito": 0.0, "repeticoes": 1, "fck": 30.0,
                 "vigas": [], "lajes": [], "cargas": []},
                {"nome": "Piso 1", "classe": 7, "pe_direito": 3.0, "repeticoes": 1, "fck": 30.0,
                 "vigas": [viga("V1", [0, 0], [L, 0]), viga("V2", [0, L], [L, L]),
                           viga("V3", [0, 0], [0, L]), viga("V4", [L, 0], [L, L])],
                 "lajes": [{"nome": "L1", "ponto": [L / 2, L / 2], "espessura": nerv["capa"] + nerv["altura"],
                            "rebaixo": 0.0, "cargas": {"G": 0.2, "Q": 0.3}, "nervura": nerv}],
                 "cargas": []}],
            "pilares": [pil("P1", 0.0, 0.0), pil("P2", L, 0.0), pil("P3", 0.0, L), pil("P4", L, L)]}


def medir(pasta: Path) -> str:
    """Seções de laje (tipo 2 e 4) do FOR*M.GRE com as cargas do caso 2 (tf/m) e a L1 do GREFOR.LST."""
    gre = sorted(pasta.glob("FOR*M.GRE"))
    if not gre:
        return f"sem FOR*M.GRE em {pasta}"
    linhas = gre[0].read_text(encoding="latin-1").splitlines()

    def bloco(chave):
        i = next(k for k, s in enumerate(linhas) if s.startswith(chave))
        return linhas[i + 1:i + 1 + int(linhas[i].split()[1])], i
    nos = {int(a[0]): (float(a[1]), float(a[2])) for a in (s.split() for s in bloco("NOS")[0])}
    secs = {int(a[0]): [float(x) for x in a[1:11]] + [int(x) for x in a[11:]] for a in (s.split() for s in bloco("SECOES")[0])}
    bars = {int(a[0]): (int(a[1]), int(a[2]), int(a[5])) for a in (s.split() for s in bloco("BARRAS")[0])}
    casos = [k for k, s in enumerate(linhas) if s.startswith("CASO")]
    pp = {}
    if len(casos) >= 2:
        j = casos[1] + 3
        while j < len(linhas) and not linhas[j].startswith(("CASO", "COMBIN")):
            a = linhas[j].split()
            if len(a) >= 3 and a[1] == "FUZLL":
                pp[int(a[0])] = float(a[2])
            j += 1
    por_sec = defaultdict(list)
    for b, (ni, nf, s) in bars.items():
        por_sec[s].append((pp.get(b, 0.0), math.dist(nos[ni], nos[nf])))
    out = [f"{gre[0].name}: seções de laje (I, h, b, divisor, bf, hf, tipo) e caso 2 (q tf/m, n barras, ΣL m, Σq·L tf)"]
    for s, v in sorted(secs.items()):
        if len(v) > 10 and v[10] in (2, 4) and s in por_sec:
            qs = sorted({round(q, 4) for q, _l in por_sec[s]})
            out.append(f"  sec {s:3d} I {v[0]:.4e} h {v[3]:.4f} b {v[4]:.4f} div {v[5]:g} bf {v[6]:.4f} hf {v[7]:.4f} "
                       f"tipo {v[10]}: q {qs} n {len(por_sec[s])} ΣL {sum(l for _q, l in por_sec[s]):.3f} "
                       f"Σq·L {sum(q * l for q, l in por_sec[s]):.4f}")
    xs = sorted({round(p[0], 4) for p in nos.values()})
    out.append(f"  linhas x (m): {xs[:6]} … {xs[-3:]}")
    for nome in ("GREFOR.LST",):
        f = pasta / nome
        if f.exists():
            out += ["  " + s.rstrip() for s in f.read_text(encoding="latin-1").splitlines() if s.startswith("L1 ")]
    lst = sorted(pasta.glob("*.LST"))
    for f in lst:
        if f.name.upper().startswith("PISO"):
            out += ["  " + s.rstrip() for s in f.read_text(encoding="latin-1").splitlines() if s.strip().startswith("L1 ")]
    return "\n".join(out)


def main() -> int:
    if "--lista" in sys.argv:
        for nome in SONDAS:
            print(nome, geometria(nome)[2])
        return 0
    nome = sys.argv[1]
    if nome not in SONDAS:
        raise SystemExit(f"sonda desconhecida {nome!r}; --lista mostra as sondas")
    pasta = Path(rf"C:\TQS\{nome}")
    log_f = open(AQUI / f"sonda-faixa-{nome}.log", "a", encoding="utf-8")  # noqa: SIM115 — aberto até o fim

    def log(*a):
        s = " ".join(str(x) for x in a)
        print(s, flush=True)
        log_f.write(s + "\n")
        log_f.flush()
    log(f"=== {nome} {time.strftime('%Y-%m-%d %H:%M:%S')}")
    try:
        if "--so-medir" not in sys.argv:
            import montar_no_tqs as mt
            L, nerv, info = geometria(nome)
            log(f"vão de eixo {L:g} cm; {info}")
            dados = ida(nome, L, nerv)
            B, M, E = mt.importar_tqs()
            if pasta.exists():
                raise RuntimeError(f"{pasta} já existe: não sobrescrevo")
            ops, avisos = mt.plano(dados)
            log(mt.texto_do_plano(ops, avisos))
            m = mt.Montador(B, M, log=log)
            m.edificio(nome, mt.MODELO_PADRAO, [op for op in ops if op[0] == "planta"], dados.get("analise"))
            # o FABNER.DAT do modelo-padrão é o de 2021 (V22), sem as fôrmas N125 nem algumas PavPlus: o de fábrica da
            # V26 (só lido) vai para a pasta da sonda antes de lançar a laje (rodada de 16/12/2026)
            shutil.copyfile(FABNER_V26, pasta / "FABNER.DAT")
            m.modelo([op for op in ops if op[0] != "planta"])
            t = time.time()
            erro = mt.processar(E, nome, str(pasta))
            log(f"processamento em {time.time() - t:.0f} s; erro: {erro or '(nenhum)'}")
        texto = medir(pasta / "Piso 1")
        log(texto)
        (AQUI / f"sonda-faixa-{nome}.txt").write_text(texto, encoding="utf-8")
    except Exception:  # noqa: BLE001 — a sonda grava o erro no log
        log(traceback.format_exc())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
