"""Acha a peça que para a extração de fôrmas do TQS (FXEXTME) numa planta da ida (VI.11j, 26/12/2026).

O FXEXTME para sem dizer por quê. Esta sonda monta variantes limpas da mesma ida, sem uma categoria de peças da planta
por vez, processa só as fôrmas de cada uma e, quando tirar a categoria resolve, reduz a lista à menor parte que ainda
para (ddmin). Cada variante leva de 10 a 20 s. Só cria edifícios novos (<prefixo>-<n>) e apaga cada um depois de medido.
Uso (Python do TQS, na pasta com o montar_no_tqs.py e o janelas.py):
    python sonda_formas.py ida.json PLANTA --prefixo EST-SF-X [--enchtre ENCHTRE.DAT] [--so cargas,vigas]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import sys
from pathlib import Path

LISTAS = ("rpus", "furos_viga", "cargas", "aberturas", "escadas", "apoios_planta", "fundacoes", "lajes", "vigas")


def variante(dados: dict, planta: str, categoria: str, ficam=()) -> dict:
    """Cópia da ida com só os itens `ficam` (índices) da categoria na planta. «cargas_vigas» e «cargas_lajes» tiram as
    cargas das peças; «furos_lajes», os furos; «protendido», a marca da planta."""
    d = copy.deepcopy(dados)
    p = next(x for x in d["plantas"] if x["nome"] == planta)
    ficam = set(ficam)
    if categoria == "pilares":             # os que chegam a esta planta ou nascem nela, tirados do edifício inteiro
        meus = pilares_da_planta(dados, planta)
        saem = {n for i, n in enumerate(meus) if i not in ficam}
        d["pilares"] = [x for x in d["pilares"] if x["nome"] not in saem]
    elif categoria == "protendido":
        p.pop("protendido", None)
    elif categoria.startswith(("cargas_", "furos_")):
        campo, lista = categoria.split("_", 1)
        for i, x in enumerate(p.get(lista, ())):
            if i not in ficam and x.get(campo):
                x[campo] = type(x[campo])()
    else:
        p[categoria] = [x for i, x in enumerate(p.get(categoria, ())) if i in ficam]
    return d


def pilares_da_planta(dados: dict, planta: str) -> list[str]:
    return [x["nome"] for x in dados["pilares"]
            if x.get("nasce") == planta or any(lc["planta"] == planta for lc in x["lances"])]


def categorias(p: dict) -> list[tuple[str, int]]:
    saida = [(k, len(p[k])) for k in LISTAS if p.get(k)]
    for campo, lista in (("cargas", "vigas"), ("cargas", "lajes"), ("furos", "lajes")):
        if any(x.get(campo) for x in p.get(lista, ())):
            saida.append((f"{campo}_{lista}", len(p[lista])))
    if p.get("protendido"):
        saida.append(("protendido", 0))
    return sorted(saida, key=lambda c: c[0] in ("vigas", "lajes"))


def menor_que_para(indices: list[int], para) -> list[int]:
    """ddmin: a menor lista de itens que, sozinha com o resto da planta, ainda para o FXEXTME."""
    n = 2
    while len(indices) >= 2:
        tam = max(1, len(indices) // n)
        partes = [indices[i:i + tam] for i in range(0, len(indices), tam)]
        for i, parte in enumerate(partes):
            resto = [x for j, q in enumerate(partes) if j != i for x in q]
            if para(parte):
                indices, n = parte, 2
                break
            if n > 2 and para(resto):
                indices, n = resto, max(n - 1, 2)
                break
        else:
            if n >= len(indices):
                break
            n = min(len(indices), 2 * n)
    return indices


class Sonda:
    def __init__(self, prefixo: str, planta: str, enchtre: Path | None, balanco_min: float | None = None,
                 guardar: Path | None = None, minimos: bool = False):
        import montar_no_tqs as m
        self.m, self.prefixo, self.planta, self.enchtre, self.n = m, prefixo, planta, enchtre, 0
        self.balanco_min, self.guardar, self.minimos = balanco_min, guardar, minimos
        self.B, self.M, self.X = m.importar_tqs()

    def para(self, dados: dict) -> bool:
        """Monta e extrai as fôrmas; True se o TQS parou NESTA planta (as de cima já foram extraídas antes)."""
        return self.onde_para(dados).split(" (prj")[0].strip() == self.planta and "FXEXTME" in self.texto

    def onde_para(self, dados: dict) -> str:
        """Monta e extrai as fôrmas; «planta (prj n)» em que o TQS parou ou "" se passou inteira."""
        m = self.m
        self.n += 1
        nome = f"{self.prefixo}-{self.n}"
        ops, _ = m.plano(dados)
        mo = m.Montador(self.B, self.M, log=lambda *a: None, modelo_iv=False)
        raiz = Path(mo.raiz())
        pasta = raiz / nome
        with m._vigia(None):
            mo.edificio(nome, "", [o for o in ops if o[0] == "planta"], m.analise_do_pacote(dados),
                        [o for o in ops if o[0] in ("materiais", "caso", "caso_empuxo", "redutores", "acoes_indiretas",
                                                    "pisos_auxiliares", "protendido")])
            m.completar_enchimentos(pasta, ops, self.enchtre)
            os.chdir(pasta)
            mo.modelo([o for o in ops if o[0] not in ("planta", "materiais", "redutores", "acoes_indiretas",
                                                      "pisos_auxiliares", "protendido", "estacas_radier")])
            m.liberar_rebaixo_fundacao(str(pasta), ops)
            if self.balanco_min is not None:
                m.gravar_balanco_min(str(pasta), self.balanco_min)
            if self.minimos:
                m.baixar_minimos(str(pasta), dados)
            os.chdir(pasta)
            job = self.X.Job()
            job.EnterTask(self.X.TaskFolder(nome, self.X.TaskFolder.FOLDER_FRAMES))
            job.EnterTask(self.X.TaskGlobalProc(**{**dict.fromkeys(m.PROCESSAMENTO, 0), "floorPlan": 2}))
            job.Execute()
        erros = pasta / "ERROS.TXT"
        texto = erros.read_bytes().decode("cp1252", "replace") if erros.is_file() else ""
        onde = m.re.search(r"\) Pavimento (.*?\(prj \d+\))", texto)
        onde = onde.group(1) if onde else ""
        self.texto = texto
        print(f"    {nome}: {'para em ' + onde if texto.strip() else 'passa'}", flush=True)
        if self.guardar:                # os LDF já saíram quando o FXEXTME para: comparar com os da obra
            destino = self.guardar / nome
            destino.mkdir(parents=True, exist_ok=True)
            for a in [*pasta.glob("*/*.LDF"), *([erros] if texto.strip() else [])]:
                shutil.copy2(a, destino / a.name)
        os.chdir(raiz)
        shutil.rmtree(pasta, ignore_errors=True)       # só a variante que esta sonda acabou de criar
        return onde or ("?" if texto.strip() else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ida", type=Path)
    ap.add_argument("planta")
    ap.add_argument("--prefixo", required=True)
    ap.add_argument("--enchtre", type=Path)
    ap.add_argument("--balanco-min", type=float, metavar="CM", help="o mesmo do montar_no_tqs.py (D-1522)")
    ap.add_argument("--minimos-das-pecas", action="store_true", help="o mesmo do montar_no_tqs.py (D-3794)")
    ap.add_argument("--guardar", type=Path, metavar="PASTA", help="guarda os LDF e o ERROS.TXT de cada variante")
    ap.add_argument("--so", default="", help="só estas categorias, separadas por vírgula")
    a = ap.parse_args(argv)
    if not a.prefixo.startswith("EST-"):
        ap.error("o prefixo tem de começar com EST-")
    dados = json.loads(a.ida.read_text(encoding="utf-8"))
    enchtre = a.enchtre.resolve() if a.enchtre else None
    p = next(x for x in dados["plantas"] if x["nome"] == a.planta)
    s = Sonda(a.prefixo, a.planta, enchtre, a.balanco_min, a.guardar.resolve() if a.guardar else None,
              a.minimos_das_pecas)
    if (Path(s.m.Montador(s.B, s.M, log=lambda *x: None).raiz()) / f"{a.prefixo}-1").exists():
        ap.error(f"já existe {a.prefixo}-1: use outro prefixo")
    print("ida completa", flush=True)
    if not s.para(dados):
        print("a ida completa não para nesta planta")
        return 0
    quer = [c for c in categorias(p) if not a.so or c[0] in a.so.split(",")]
    for cat, n in quer:
        print(f"sem {cat} ({n})", flush=True)
        if s.para(variante(dados, a.planta, cat)):
            continue
        if n:
            print(f"  a causa está em {cat}; reduzindo", flush=True)
            culpados = menor_que_para(list(range(n)), lambda ix, c=cat: s.para(variante(dados, a.planta, c, ix)))
            lista = p[cat.split("_", 1)[1]] if "_" in cat and cat not in LISTAS else p[cat]
            for i in culpados:
                print(f"  CULPADO {cat}[{i}] {lista[i].get('nome', '')} {json.dumps(lista[i], ensure_ascii=False)[:300]}")
        else:
            print(f"  CULPADO {cat}")
        return 0
    # mais de uma causa, ou a causa está nos pilares: tira tudo menos vigas e lajes, uma categoria por cima da outra
    base = dados
    for cat, _n in quer:
        base = variante(base, a.planta, cat)
        print(f"acumulado, sem {cat} também", flush=True)
        if not s.para(base):
            print("  resolve junto com as anteriores")
            return 1
    nomes = pilares_da_planta(dados, a.planta)
    print(f"nem tirando tudo resolve; sobre isso, sem os {len(nomes)} pilares da planta", flush=True)
    if s.para(variante(base, a.planta, "pilares")):
        print("a causa está em outra planta")
        return 1
    for i in menor_que_para(list(range(len(nomes))), lambda ix: s.para(variante(base, a.planta, "pilares", ix))):
        print(f"  CULPADO pilar {nomes[i]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
