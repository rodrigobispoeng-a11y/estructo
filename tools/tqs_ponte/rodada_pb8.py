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
_DIFERENTE = ("vai como", "sai como", "vão a metade", "vai pela caixa", "pilar fictício")


def classificar(aviso: str) -> str:
    """«ficou» (o elemento ou parte dele não foi ao TQS), «diferente» (foi representado de outro jeito) ou «a dar no TQS»
    (foi com um valor que o Estructo não tinha)."""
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


def main(argv: list[str]) -> int:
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
