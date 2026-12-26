r"""Rodada da PB.7b no TQS (D-1176): reações das lajes que travam a cortina de estacas como cargas horizontais no caso
EMPU e o pilar «Simula cortina» em contato com o solo vão pela API do TQS V26 e voltam sem diferença.

1. Estructo (qualquer máquina): `python -m tools.tqs_ponte.arquivo.rodada_pb7b preparar DEST`
   grava DEST/pb7b/{original.estr, ida.json} e imprime as forças esperadas por planta (tf).
2. TQS (segundo plano, com o janelas.py da main, PR #1022): `python tools/tqs_ponte/janelas.py -- <python do TQS>
   tools/tqs_ponte/montar_no_tqs.py DEST/pb7b/ida.json --tudo --nome EST-PB7B`; depois `<python do TQS>
   tools/tqs_ponte/ler_do_tqs.py EST-PB7B --saida DEST/pb7b/volta.json`.
3. Estructo: `python -m tools.tqs_ponte.arquivo.rodada_pb7b conferir DEST/pb7b C:\TQS\EST-PB7B --volta DEST/pb7b/volta.json`
   a volta tem de vir vazia; imprime as linhas do LDF do P15 e das cargas concentradas (para ver como o TQS grava o
   «Simula cortina» do pilar e as cargas só com FX/FY) e as linhas «SOMA F. EXTERNAS» e «REACOES DOS APOIOS NC. 5»
   das listagens do pórtico (FOR*.LST), para conferir se o pórtico do TQS recebe as forças horizontais do caso EMPU e
   com que sinal (D-1176; o FY esperado é o que o `preparar` imprime).

Peças (valores de teste, não de projeto), a partir do edifício de teste sem perda (`tools.edificio_teste_tqs`):
- Piso 2 (cota 6,00; Piso 1 na 3,00; Fundação na 0): sai a V2 (y = 10) e entra a cortina CE1 integrada de estacas
  Ø 60 a 1,00 m na mesma linha, viga de coroamento 80/75, escavação de 6,00 m (fundo na Fundação), terreno contido do
  lado de fora (y > 10, à esquerda de (0; 10) → (20; 10)): travam o Piso 2 e o Piso 1 (D-684); as reações empurram as
  lajes para −y;
- o P15 marcado «Simula cortina» e em contato com o solo.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PECAS = ("P15", "CE1", "V901")


# Variantes (rodada EST-PB7B de 06/12/2026: o FXEXTME parou no Piso 2 com e sem as cargas da cortina), cada uma num
# edifício próprio (`preparar DEST --variante X` grava DEST/pb7bX; montar com `--nome EST-PB7BX`):
# - P: CE1 com as cargas, P15 SEM «Simula cortina» (isola o pilar);
# - Q: só o P15 «Simula cortina» e solo, sem a CE1 (a V2 fica);
# - C: só a CE1 sem as cargas (viga de coroamento no Piso 2), P15 sem marca.
VARIANTES = {"": ("CE1", "P15", "cargas"), "P": ("CE1", "cargas"), "Q": ("P15",), "C": ("CE1",)}


def mexer(e, pecas=VARIANTES[""]) -> None:
    from estructo.modelo import cortinas as co
    e.caa = "II"
    e.nome = "PB7B"
    if "P15" in pecas:
        p15 = next(p for p in e.pilares if p.nome == "P15")
        p15.simula_cortina, p15.ambiente = True, "Solo"
    if "CE1" not in pecas:
        return
    p2 = next(p for p in e.pavimentos if p.nome == "Piso 2")
    p2.vigas = [v for v in p2.vigas if v.nome != "V2"]
    p2.cortinas.append(co.CortinaEstacas(nome="CE1", pontos=[(0.0, 10.0), (20.0, 10.0)], lado_contido="Esquerdo",
                                         largura_viga=0.80, altura_viga=0.75, altura_escavacao=6.0, integrado=True))
    # a cortina do Estructo não passa na CAA III do edifício de teste (cobrimentos padrão do motor do app abaixo dos
    # 40 mm da Tab. 7.2; achado da PB.7b): a rodada vai em CAA II (acima), que não mexe no que ela confere


def preparar(dest: Path, variante: str = "") -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(sem_perda=True)
    pecas = VARIANTES[variante]
    mexer(proj.edificios[0], pecas)
    d = dest / f"pb7b{variante}"
    d.mkdir(parents=True, exist_ok=True)
    original = d / "original.estr"
    if original.exists():
        original.unlink()
    arquivo.salvar(proj, original)
    dados = ida.gravar(proj.edificios[0], d / "ida.json", proj)
    if "cargas" not in pecas and [p.pop("reacoes_cortina") for p in dados["plantas"] if "reacoes_cortina" in p]:
        (d / "ida.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pb7b{variante}: {d / 'ida.json'} ({len(dados['avisos'])} avisos)")
    for a in dados["avisos"]:
        print("  ", a)
    total = [0.0, 0.0]
    for p in dados["plantas"]:
        for r in p.get("reacoes_cortina", ()):
            total[0] += r["fx"]
            total[1] += r["fy"]
            print(f"  {p['nome']}, cortina {r['cortina']}: FX {r['fx']:.4f} FY {r['fy']:.4f} tf em {len(r['cargas'])} "
                  f"pilares; resultante na linha de ação por {r['ponto']} cm")
    print(f"ESPERADO no caso EMPU do pórtico: SOMA F. EXTERNAS FX {total[0]:.2f} FY {total[1]:.2f} tf")
    return 0


def _listagens_do_portico(pasta_tqs: Path) -> None:
    """As linhas das listagens do pórtico com as somas das forças externas e as reações do caso 5."""
    for arq in sorted(pasta_tqs.rglob("*")):
        if not arq.is_file() or arq.suffix.upper() not in (".LST", ".TXT") or not arq.name.upper().startswith("FOR"):
            continue
        try:
            linhas = arq.read_text(encoding="latin-1").splitlines()
        except OSError:
            continue
        achadas = [k for k, lin in enumerate(linhas) if "SOMA F" in lin.upper() or "NC. 5" in lin.upper()]
        if achadas:
            print(f"-- {arq.relative_to(pasta_tqs)}")
            for k in achadas[:20]:
                for lin in linhas[k:k + 3]:
                    print("   ", lin.rstrip())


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
    print("== avisos da importação")
    for a in avisos:
        print(a)
    print("caso EMPU:", (volta or {}).get("caso_empuxo"))
    print("== pilares que voltaram com «Simula cortina» ou solo")
    for p in montado.pilares:
        if p.simula_cortina or p.ambiente == "Solo" or p.nome in PECAS:
            print(p.nome, "cortina" if p.simula_cortina else "-", p.ambiente)
    print("== linhas da atualização")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    print("== linhas do LDF: P15, cortina, cargas concentradas")
    for pt in lido.plantas:
        if pt.ldf is None:
            continue
        for linha in pt.ldf.read_text(encoding="latin-1").splitlines():
            palavras = linha.replace(",", " ").replace("'", " ").split()
            if palavras and (any(p in PECAS for p in palavras[:3]) or "CORTINA" in palavras or "CON" in palavras[:3]
                             or "FOR" in palavras or "EMCONTSOL" in palavras or linha.strip().startswith("CARGAS")):
                print(f"{pt.nome}: {linha.rstrip()}")
    print("== listagens do pórtico (caso 5 = EMPU)")
    _listagens_do_portico(pasta_tqs)
    d = plano.diferenca
    print(f"== conferência: conflitos {plano.conflitos}; alterados {len(d.alterados)}, criados {len(d.criados)}, "
          f"apagados {len(d.apagados)}")
    ok = d.vazia and plano.conflitos == 0
    print("RESULTADO:", "CONFERE (volta sem diferença)" if ok else "NÃO CONFERE")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "preparar":
        variante = argv[argv.index("--variante") + 1].upper() if "--variante" in argv else ""
        return preparar(Path(argv[2]), variante)
    if len(argv) >= 4 and argv[1] == "conferir":
        volta = Path(argv[argv.index("--volta") + 1]) if "--volta" in argv else None
        return conferir(Path(argv[2]), Path(argv[3]), volta)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
