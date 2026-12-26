r"""Rodada da PB.8 [validação] (T.13, docs/validacao/PONTE-TQS-SEM-PERDA.md, item 3 dos princípios): ida e volta sem
diferença fora do balanço, em dois edifícios.

- Sentido A (Estructo → TQS → Estructo): o edifício-modelo completo (`tools.exemplo_3d.projeto_exemplo`, gerado na hora,
  sem regravar o de `exemplos/`), com fundações, muro, escada, abertura, furo em viga e cargas;
- Sentido B (TQS → Estructo → TQS → Estructo): uma obra real do TQS importada como na tela («Importar do TQS», com o fck
  do TQS e ids reproduzíveis, como o `tools/validar_obra.py`), mandada de volta ao TQS num edifício EST-… novo e
  relida. A pasta da obra só é LIDA; o TQS só grava no edifício EST-… (CLAUDE.md).

Passos (segundo plano, com o janelas.py da main, regra do Eng. Rodrigo de 05/12/2026):
1. Estructo: `python -m tools.tqs_ponte.rodada_pb8 preparar DEST modelo`
   ou `python -m tools.tqs_ponte.rodada_pb8 preparar DEST obra C:\TQS\<obra> --rotulo OBRA-1`
   grava DEST/pb8-<rótulo>/{original.estr, ida.json, balanco.txt}.
2. TQS: `python tools/tqs_ponte/janelas.py -- <python do TQS> tools/tqs_ponte/montar_no_tqs.py DEST/pb8-<rótulo>/ida.json
   --tudo --nome EST-PB8-<rótulo>`; depois `<python do TQS> tools/tqs_ponte/ler_do_tqs.py EST-PB8-<rótulo> --saida
   DEST/pb8-<rótulo>/volta.json`.
3. Estructo: `python -m tools.tqs_ponte.rodada_pb8 conferir DEST/pb8-<rótulo> C:\TQS\EST-PB8-<rótulo> --volta
   DEST/pb8-<rótulo>/volta.json` imprime o balanço da ida (o que ficou no Estructo ou foi diferente, por elemento), os
   avisos da volta, as linhas da atualização (cada uma é uma diferença FORA do balanço) e grava resultado.json. CONFERE
   quando a atualização vem vazia e sem conflito.

Parada do lote numa planta: `resumo DEST/pb8-<rótulo>` e `variante DEST/pb8-<rótulo> --planta NOME --tirar a,b`
(chaves em TIRAR) gravam variantes com uma peça a menos por vez, para achar a que derruba o FXEXTME.

Os arquivos da obra real têm dados de cliente: DEST fica no material privado do notebook, nunca no repositório.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# o balanço da ponte (princípio 2): cada aviso da ida diz se o elemento «ficou» no Estructo, foi «diferente» ou foi
# com um valor a dar no TQS. A classificação é só para o relatório; a prova é a volta sem diferença.
_FICOU = ("fica fora", "ficam fora", "fica no Estructo", "ficam só no Estructo", "fica só no Estructo",
          "não vai ao TQS", "fica(m) no Estructo", "fora da ida", "fora desta fatia")
_DIFERENTE = ("não confere com as cotas", "a 1ª repetição fica", "vai como", "sai como", "vão a metade", "vai pela caixa", "pilar fictício")


def classificar(aviso: str) -> str:
    """«ficou» (o elemento ou parte dele não foi ao TQS), «diferente» (foi representado de outro jeito) ou «a dar no TQS»
    (foi com um valor que o Estructo não tinha)."""
    if "(D-1177)" in aviso:          # pé-direito: vai pelas cotas, o campo do Estructo fica nele
        return "diferente"
    if any(t in aviso for t in _FICOU):
        return "ficou"
    if any(t in aviso for t in _DIFERENTE):
        return "diferente"
    return "a dar no TQS"


def balanco(avisos: list[str]) -> list[tuple[str, str]]:
    return [(classificar(a), a) for a in avisos]


def _gravar_ida(projeto, d: Path) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    d.mkdir(parents=True, exist_ok=True)
    original = d / "original.estr"
    if original.exists():
        original.unlink()
    arquivo.salvar(projeto, original)
    dados = ida.gravar(projeto.edificios[0], d / "ida.json", projeto)
    linhas = [f"{c}: {a}" for c, a in balanco(dados["avisos"])]
    (d / "balanco.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"{d.name}: {d / 'ida.json'} ({len(dados['avisos'])} avisos = balanço da ida)")
    for lin in linhas:
        print("  ", lin)
    for p in dados["plantas"]:
        conta = {k: len(v) for k, v in p.items() if isinstance(v, list) and v}
        print(f"  {p['nome']}: {conta}")
    return 0


def preparar_modelo(dest: Path) -> int:
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    proj.edificios[0].nome = "PB8-MODELO"
    return _gravar_ida(proj, dest / "pb8-MODELO")


def preparar_obra(dest: Path, pasta_tqs: Path, rotulo: str) -> int:
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta_tqs)
    lido = ep.ler_pasta(pasta_tqs)
    edificio, avisos = ep.importar(lido, fck_v or 25.0, semente_ids=f"PB.8:{rotulo}")
    if fck_p:
        edificio.fck_pilares = fck_p
    edificio.nome = f"PB8-{rotulo}"
    print(f"importação de {rotulo}: {len(avisos)} avisos")
    for a in avisos:
        print("   imp:", a)
    proj = Projeto(obra=Obra(f"PB.8: {rotulo}", autores=["Eng. Rodrigo"]), edificios=[edificio])
    return _gravar_ida(proj, dest / f"pb8-{rotulo}")


def conferir(dest: Path, pasta_tqs: Path, volta_json: Path | None) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import ida
    from estructo.tqs.edificio_pasta import importar, ler_pasta
    e = arquivo.abrir(dest / "original.estr").edificios[0]
    base = json.loads((dest / "ida.json").read_text(encoding="utf-8"))
    lido = ler_pasta(pasta_tqs)
    for pt in lido.plantas:          # rodada PB.6: planta sem LST não tem cota nem altura; vêm do original
        pav = next((p for p in e.pavimentos if p.nome == pt.nome), None)
        if pav is not None and (pt.cota is None or pt.altura is None):
            acima = min((p.cota for p in e.pavimentos if p.cota > pav.cota + 1e-6), default=pav.cota + pav.pe_direito)
            pt.cota, pt.altura = pav.cota, (acima - pav.cota) / max(int(pav.repeticoes or 1), 1)
    volta = json.loads(volta_json.read_text(encoding="utf-8")) if volta_json is not None else None
    montado, avisos = importar(lido, e.fck, volta=volta)
    plano = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=volta is not None)
    bal = balanco(base.get("avisos", []))
    print(f"== balanço da ida ({len(bal)})")
    for c, a in bal:
        print(f"{c}: {a}")
    print(f"== avisos da volta ({len(avisos)})")
    for a in avisos:
        print(a)
    print("== diferenças fora do balanço (linhas da atualização)")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    d = plano.diferenca
    ok = d.vazia and plano.conflitos == 0
    print(f"== conferência: conflitos {plano.conflitos}; alterados {len(d.alterados)}, criados {len(d.criados)}, "
          f"apagados {len(d.apagados)}")
    print("RESULTADO:", "CONFERE (volta sem diferença fora do balanço)" if ok else "NÃO CONFERE")
    resultado = {"edificio": dest.name, "confere": ok, "conflitos": plano.conflitos,
                 "alterados": len(d.alterados), "criados": len(d.criados), "apagados": len(d.apagados),
                 "diferencas": [list(x) for x in plano.linhas], "balanco": [list(x) for x in bal],
                 "avisos_volta": avisos}
    (dest / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok else 1


# Variantes para isolar a parada do FXEXTME numa planta (lição da PB.7/PB.7b: tirar uma peça por vez). Cada uma grava
# <pasta>-<sufixo>/{ida.json, original.estr} a partir do ida.json da rodada; montar com --nome EST-PB8-<rótulo>-<sufixo>.
TIRAR = {
    "nervuras": "lajes nervuradas/treliçadas vão como maciças da mesma espessura; «nervuras=L1+L2» só essas",
    "furos_laje": "lajes sem furos",
    "rebaixos": "lajes sem rebaixo",
    "cargas": "sem as cargas da planta (pontuais, lineares, por área soltas)",
    "cargas_viga": "vigas sem cargas em trecho",
    "cargas_laje": "lajes sem carga por área",
    "furos_viga": "sem furos em viga",
    "escadas": "sem escadas (e sem as cargas que a ida pôs por elas)",
    "aberturas": "sem aberturas",
    "trechos": "vigas sem seção/DFS por trecho",
    "dfs": "vigas com DFS 0",
    "repeticoes": "planta com 1 repetição",
    "lajes": "sem nenhuma laje",
    "vazios": "nervuradas sem os vazios (VNERV); «vazios=L1+L2» só essas",
    "fundacoes": "sem fundações (sapatas, blocos) nem vigas alavanca; «fundacoes=S1,B2» tira só essas",
    "alavancas": "sem vigas alavanca",
    "muros": "sem muros (viga-cortina e empuxo) nem cortinas",
    "vigas": "«vigas=V1,V2»: sem essas vigas (para dividir ao meio)",
    "poligonais": "pilares de seção poligonal nesta planta vão como retângulo da caixa",
}


def variante(pasta: Path, planta: str, tirar: list[str]) -> int:
    import shutil
    dados = json.loads((pasta / "ida.json").read_text(encoding="utf-8"))
    alvo = [p for p in dados["plantas"] if planta in ("*", p["nome"])]
    if not alvo:
        print(f"planta {planta} não está no ida.json: {[p['nome'] for p in dados['plantas']]}")
        return 2
    nomes = {}
    for k, t in enumerate(tirar):
        if "=" in t:
            t, lista = t.split("=", 1)
            nomes[t] = set(lista.split("+"))
            tirar[k] = t
        if t not in TIRAR:
            print(f"«{t}» desconhecido; use: {', '.join(TIRAR)}")
            return 2
    for p in alvo:
        for lj in p.get("lajes", ()):
            # PB.8d: «nervuras=L304+L309» e «vazios=L304» só nessas lajes
            def nesta(chave, lj=lj):
                return chave in tirar and (chave not in nomes or lj["nome"] in nomes[chave])
            if nesta("nervuras"):
                lj.pop("nervura", None)
                lj["tipo"] = "Maciça"
            if "furos_laje" in tirar:
                lj["furos"] = []
            if "rebaixos" in tirar:
                lj["rebaixo"] = 0.0
            if "cargas_laje" in tirar:
                lj["cargas"] = {}
            if nesta("vazios") and lj.get("nervura"):
                lj["nervura"]["vazios"] = []
        if "vigas" in tirar:
            p["vigas"] = [v for v in p.get("vigas", ()) if v["nome"] not in nomes.get("vigas", ())]
        if "alavancas" in tirar or "fundacoes" in tirar and "fundacoes" not in nomes:
            p["vigas"] = [v for v in p.get("vigas", ()) if not v.get("alavanca")]
        if "fundacoes" in tirar:
            so = nomes.get("fundacoes")
            p["fundacoes"] = [f for f in p.get("fundacoes", ()) if so is not None and f["nome"] not in so]
        if "muros" in tirar:
            p.pop("muros", None)
            p.pop("cortinas", None)
        for v in p.get("vigas", ()):
            if "cargas_viga" in tirar:
                v["cargas"] = []
            if "escadas" in tirar:
                v["cargas"] = [c for c in v.get("cargas", ()) if not c.get("escada")]
            if "trechos" in tirar:
                v.pop("trechos", None)
            if "dfs" in tirar:
                v["dfs"] = 0.0
                v.pop("dfs_fim", None)
        if "cargas" in tirar:
            p["cargas"] = []
        if "escadas" in tirar:
            p["cargas"] = [c for c in p.get("cargas", ()) if not c.get("escada")]
            p.pop("escadas", None)
        for chave in ("furos_viga", "aberturas"):
            if chave in tirar:
                p.pop(chave, None)
        if "repeticoes" in tirar:
            p["repeticoes"] = 1
        if "lajes" in tirar:
            p["lajes"] = []
    if "poligonais" in tirar:
        for pil in dados["pilares"]:
            for lc in pil.get("lances", ()):
                if lc.get("planta") in {p["nome"] for p in alvo} and lc.get("poligono"):
                    xs, ys = [q[0] for q in lc["poligono"]], [q[1] for q in lc["poligono"]]
                    lc.update(secao="R", b=round(max(xs) - min(xs), 4), h=round(max(ys) - min(ys), 4), angulo=0.0,
                              centro=[round((max(xs) + min(xs)) / 2, 4), round((max(ys) + min(ys)) / 2, 4)])
                    lc.pop("poligono")
    sufixo = "-".join(t.replace("_", "") + ("".join(sorted(nomes[t]))[:12] if t in nomes else "")
                      for t in tirar).upper()[:40]
    destino = pasta.with_name(f"{pasta.name}-{sufixo}")
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "ida.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    if (pasta / "original.estr").exists():
        shutil.copy2(pasta / "original.estr", destino / "original.estr")
    print(f"{destino / 'ida.json'}: {planta} sem {', '.join(tirar)}")
    return 0


def resumo(pasta: Path) -> int:
    """O que cada planta do ida.json leva, para escolher as variantes."""
    dados = json.loads((pasta / "ida.json").read_text(encoding="utf-8"))
    for p in dados["plantas"]:
        lajes = p.get("lajes", ())
        print(f"{p['nome']}: pé-direito {p['pe_direito']}, ×{p['repeticoes']}, "
              f"{ {k: len(v) for k, v in p.items() if isinstance(v, list) and v} }")
        print(f"   lajes: {sum('nervura' in lj for lj in lajes)} nervuradas, "
              f"{sum(bool(lj.get('furos')) for lj in lajes)} com furo, {sum(bool(lj.get('rebaixo')) for lj in lajes)} "
              f"com rebaixo; vigas: {sum(bool(v.get('cargas')) for v in p.get('vigas', ()))} com carga, "
              f"{sum(bool(v.get('trechos')) for v in p.get('vigas', ()))} com trechos, "
              f"{sum(bool(v.get('dfs')) for v in p.get('vigas', ()))} com DFS")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "resumo":
        return resumo(Path(argv[2]))
    if len(argv) >= 6 and argv[1] == "variante" and "--planta" in argv and "--tirar" in argv:
        return variante(Path(argv[2]), argv[argv.index("--planta") + 1], argv[argv.index("--tirar") + 1].split(","))
    if len(argv) >= 4 and argv[1] == "preparar" and argv[3] == "modelo":
        return preparar_modelo(Path(argv[2]))
    if len(argv) >= 5 and argv[1] == "preparar" and argv[3] == "obra":
        rotulo = argv[argv.index("--rotulo") + 1] if "--rotulo" in argv else "OBRA"
        return preparar_obra(Path(argv[2]), Path(argv[4]), rotulo)
    if len(argv) >= 4 and argv[1] == "conferir":
        volta = Path(argv[argv.index("--volta") + 1]) if "--volta" in argv else None
        return conferir(Path(argv[2]), Path(argv[3]), volta)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
