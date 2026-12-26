r"""Rodada da PB.4b no TQS (D-1170): as fundações e a viga alavanca voltam como atualização do edifício original.

Como o «Atualizar o original» compara a volta com o `ida.json` do envio, a rodada envia ao TQS uma CÓPIA MEXIDA do
edifício de teste sem perda (`tools.edificio_teste_tqs --sem-perda`), no lugar de mexer pela API (achado da PB.4:
mudanças pela API param o FXEXTME), e confere o que volta contra o original e o `ida.json` dele.

1. Estructo (qualquer máquina): `python -m tools.tqs_ponte.arquivo.rodada_pb4b preparar DEST`
   grava DEST/original.estr, DEST/ida.json (a base) e DEST/mexido/ida.json (o que vai ao TQS, como EST-PB4B).
2. TQS (segundo plano): `python tools/tqs_ponte/janelas.py -- <python do TQS> tools/tqs_ponte/montar_no_tqs.py
   DEST/mexido/ida.json --tudo --nome EST-PB4B` e, para os critérios, `ler_do_tqs.py EST-PB4B`.
3. Estructo: `python -m tools.tqs_ponte.arquivo.rodada_pb4b conferir DEST C:\TQS\EST-PB4B [--volta ARQ.json]`
   mostra as linhas da atualização, confere as mudanças esperadas e imprime os números do FUNDACAO de cada fundação no
   LDF (para identificar embutimento, comprimento e distância à face, D-1170).

Mudanças da cópia (valores de teste, não de projeto; oráculo do `conferir`):
- S1 (sapata isolada sob o P2): base 120 × 120 → 140 × 140, altura 50 → 60;
- B1 (bloco de 4 estacas sob o P8): altura 60 → 70, estacas ø30 → ø35 a 90 → 105 cm entre eixos (±0,525), caixa
  150 × 150 → 175 × 175; embutimento 5 → 8 cm e comprimento 10 → 12 m (voltam pelo LDF desde a PB.4c, D-1171);
- VA1: h 60 → 70.
O resto (S2, B2, pilares, vigas, lajes) não muda: nada além disso pode aparecer como «Muda».
"""
from __future__ import annotations

import copy
import dataclasses
import json
import sys
from pathlib import Path

ESPERADO = (
    "Fundação, sapata S1: base (cm) 120 × 120 → 140 × 140",
    "Fundação, sapata S1: altura (cm) 50 → 60",
    "Fundação, bloco B1: caixa (cm) 150 × 150 → 175 × 175",
    "Fundação, bloco B1: altura (cm) 60 → 70",
    "Fundação, bloco B1: diâmetro das estacas (cm) 30 → 35",
    "Fundação, bloco B1: espaçamento entre eixos (cm) 90 → 105",
    "Fundação, bloco B1: embutimento das estacas (cm) 5 → 8",
    "Fundação, bloco B1: comprimento das estacas (cm) 1000 → 1200",
    "Fundação, VA1: h (cm) 60 → 70",
)


def mexer(e) -> None:
    fund = e.pavimentos[0]
    s1 = next(s for s in fund.sapatas if s.nome == "S1")
    s1.contorno = [(-0.70, -0.70), (0.70, -0.70), (0.70, 0.70), (-0.70, 0.70)]
    s1.altura = 0.60
    b1 = next(b for b in fund.blocos if b.nome == "B1")
    b1.altura, b1.embutimento = 0.70, 0.08
    b1.contorno = [(-0.875, -0.875), (0.875, -0.875), (0.875, 0.875), (-0.875, 0.875)]
    b1.estacas = [dataclasses.replace(s, x=0.525 if s.x > 0 else -0.525, y=0.525 if s.y > 0 else -0.525,
                                      diametro=0.35, comprimento=12.0) for s in b1.estacas]
    next(v for v in fund.vigas_alavanca if v.nome == "VA1").h = 0.70
    e.nome = "PB4B"


def preparar(dest: Path) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(sem_perda=True)
    dest.mkdir(parents=True, exist_ok=True)
    original = dest / "original.estr"
    if original.exists():
        original.unlink()
    arquivo.salvar(proj, original)
    e = proj.edificios[0]
    ida.gravar(e, dest / "ida.json", proj)
    mexido = copy.deepcopy(proj)
    mexer(mexido.edificios[0])
    (dest / "mexido").mkdir(exist_ok=True)
    dados = ida.gravar(mexido.edificios[0], dest / "mexido" / "ida.json", mexido)
    print(f"original: {original}\nbase: {dest / 'ida.json'}\nao TQS: {dest / 'mexido' / 'ida.json'} "
          f"({len(dados['avisos'])} avisos)")
    return 0


def conferir(dest: Path, pasta_tqs: Path, volta_json: Path | None) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import ida
    from estructo.tqs.edificio_pasta import importar, ler_pasta
    e = arquivo.abrir(dest / "original.estr").edificios[0]
    base = json.loads((dest / "ida.json").read_text(encoding="utf-8"))
    lido = ler_pasta(pasta_tqs)
    volta = None
    if volta_json is not None:
        volta = json.loads(volta_json.read_text(encoding="utf-8"))
    montado, avisos = importar(lido, e.fck, volta=volta)
    plano = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=volta is not None)
    print("== linhas da atualização")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    print("== números do FUNDACAO no LDF")
    for pt in lido.plantas:
        if pt.ldf is None:
            continue
        linhas = pt.ldf.read_text(encoding="latin-1").splitlines()
        for k, linha in enumerate(linhas):
            if "FUNDACAO" in linha and "'" not in linha:      # na DIMENSOES; os números seguem na linha de baixo
                print(f"{pt.nome}: {linha.strip()} {linhas[k + 1].strip() if k + 1 < len(linhas) else ''}")
    muda = {t for r, t in plano.linhas if r == "Muda"}
    faltam = [x for x in ESPERADO if x not in muda]
    sobram = sorted(t for t in muda if t not in ESPERADO and not t.startswith("edifício"))
    print("== conferência")
    print(f"esperadas que faltam: {faltam or 'nenhuma'}")
    print(f"mudanças a mais: {sobram or 'nenhuma'}")
    print(f"conflitos: {plano.conflitos}; criados {len(plano.diferenca.criados)}, apagados "
          f"{len(plano.diferenca.apagados)}")
    ok = not faltam and not sobram and plano.conflitos == 0 and not plano.diferenca.apagados
    print("RESULTADO:", "CONFERE" if ok else "NÃO CONFERE")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "preparar":
        return preparar(Path(argv[2]))
    if len(argv) >= 4 and argv[1] == "conferir":
        volta = Path(argv[argv.index("--volta") + 1]) if "--volta" in argv else None
        return conferir(Path(argv[2]), Path(argv[3]), volta)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
