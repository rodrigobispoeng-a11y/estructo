r"""Rodada da PB.5 no TQS (D-1172): seção e DFS por trecho, carga em trecho, furo em viga, abertura em laje, rampa e
pilar inclinado vão pela API do TQS V26 e voltam sem diferença.

Dois edifícios, para uma falha não esconder a outra: EST-PB5 (tudo menos o pilar inclinado) e EST-PB5-INC (só o
pilar inclinado), os dois a partir do edifício de teste sem perda (`tools.edificio_teste_tqs --sem-perda`).

1. Estructo (qualquer máquina): `python -m tools.tqs_ponte.arquivo.rodada_pb5 preparar DEST`
   grava DEST/pb5/{original.estr, ida.json} e DEST/pb5-inc/{original.estr, ida.json}.
2. TQS (segundo plano), para cada pasta: `python tools/tqs_ponte/janelas.py -- <python do TQS>
   tools/tqs_ponte/montar_no_tqs.py DEST/pb5/ida.json --tudo --nome EST-PB5` (e pb5-inc → EST-PB5-INC).
3. Estructo: `python -m tools.tqs_ponte.arquivo.rodada_pb5 conferir DEST/pb5 C:\TQS\EST-PB5` (idem pb5-inc)
   a volta de um edifício que o TQS não mudou tem de vir vazia (o que o LDF não traz aparece nas linhas); imprime as
   linhas do LDF das peças da rodada (DIMENSOES, cargas, BURACO, furo, pilar) para a PB.5b ler o furo em viga e o
   pilar inclinado na volta.

Peças (valores de teste, não de projeto):
- Piso 3, V1 (0; 0) → (10; 0) → (20; 0): trecho 2 com 15/60 e DFS 10 cm;
- Piso 3, V2: carga de 9,80665 kN/m (1 tf/m) de 2 a 8 m do eixo;
- Piso 3, V5: furo 20 × 15 cm a 2,5 m do início, 10 cm abaixo do topo; furo circular Ø10 a 6,5 m, eixo
  (fora do cruzamento com a V9 a 7,5 m: lá o TQS não cria furo);
- Piso 3, L1: abertura 60 × 80 cm com canto em (2,0; 2,0);
- Cobertura, V9: rampa, DFS 0 → 20 cm (vai horizontal: a API não cria viga inclinada);
- EST-PB5-INC: P8 (10; 5) inclinado, topo 10 cm em x na Cobertura.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

PECAS = ("V1", "V2", "V5", "V9", "P8", "BURACO", "FURO")


def mexer(e) -> None:
    from estructo.modelo.elementos import Abertura, CargaAplicada, FuroViga
    p3 = next(p for p in e.pavimentos if p.nome == "Piso 3")
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    v1 = next(v for v in p3.vigas if v.nome == "V1")
    v1.pontos = [v1.pontos[0], (10.0, v1.pontos[0][1]), v1.pontos[-1]]
    v1.secoes_trecho = [{"trecho": 1, "b": v1.b, "h": 0.60, "dfs": 0.10}]
    v2 = next(v for v in p3.vigas if v.nome == "V2")
    v2.cargas.append(CargaAplicada(valor=9.80665, descricao="PB.5", trecho=(2.0, 8.0)))
    v5 = next(v for v in p3.vigas if v.nome == "V5")
    p3.furos_viga += [FuroViga("F1", viga_id=v5.id, posicao=2.5, largura=0.20, altura=0.15, referencia="Topo",
                               distancia=0.10),
                      FuroViga("F2", viga_id=v5.id, posicao=6.5, formato="Circular", largura=0.10, referencia="Eixo",
                               distancia=0.0)]
    l1 = next(lj for lj in p3.lajes if lj.nome == "L1")
    p3.aberturas.append(Abertura("A1", laje_id=l1.id, contorno=[(2.0, 2.0), (2.6, 2.0), (2.6, 2.8), (2.0, 2.8)]))
    next(v for v in cob.vigas if v.nome == "V9").dfs_fim = 0.20
    e.nome = "PB5"


def inclinar(e) -> None:
    from estructo.modelo import pilar_inclinado
    p8 = next(p for p in e.pilares if p.nome == "P8")
    p8.inclinado, p8.topo_dx = True, 0.10
    pilar_inclinado.atualizar(e, p8)
    e.nome = "PB5-INC"


def preparar(dest: Path) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    for pasta, mudar in (("pb5", mexer), ("pb5-inc", inclinar)):
        proj = projeto_teste(sem_perda=True)
        mudar(proj.edificios[0])
        d = dest / pasta
        d.mkdir(parents=True, exist_ok=True)
        original = d / "original.estr"
        if original.exists():
            original.unlink()
        arquivo.salvar(proj, original)
        dados = ida.gravar(proj.edificios[0], d / "ida.json", proj)
        print(f"{pasta}: {d / 'ida.json'} ({len(dados['avisos'])} avisos)")
    return 0


def conferir(dest: Path, pasta_tqs: Path, volta_json: Path | None) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import ida
    from estructo.tqs.edificio_pasta import importar, ler_pasta
    e = arquivo.abrir(dest / "original.estr").edificios[0]
    base = json.loads((dest / "ida.json").read_text(encoding="utf-8"))
    lido = ler_pasta(pasta_tqs)
    volta = json.loads(volta_json.read_text(encoding="utf-8")) if volta_json is not None else None
    montado, avisos = importar(lido, e.fck, volta=volta)
    plano = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=volta is not None)
    print("== avisos da importação")
    for a in avisos:
        print(a)
    print("== linhas da atualização")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    print("== linhas do LDF das peças da rodada")
    for pt in lido.plantas:
        if pt.ldf is None:
            continue
        for linha in pt.ldf.read_text(encoding="latin-1").splitlines():
            palavras = linha.replace(",", " ").split()
            if palavras and any(p in PECAS or p.startswith(("FURO", "INC")) for p in palavras[:3]):
                print(f"{pt.nome}: {linha.rstrip()}")
    d = plano.diferenca
    print(f"== conferência: conflitos {plano.conflitos}; alterados {len(d.alterados)}, criados {len(d.criados)}, "
          f"apagados {len(d.apagados)}")
    ok = d.vazia and plano.conflitos == 0
    print("RESULTADO:", "CONFERE (volta sem diferença)" if ok else "NÃO CONFERE")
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
