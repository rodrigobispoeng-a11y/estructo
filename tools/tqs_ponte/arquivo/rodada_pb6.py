r"""Rodada da PB.6 no TQS (D-1174): níveis auxiliares (PAX), escada como carga nas pontas e pilar fictício vão pela API
do TQS V26 e voltam sem diferença.

1. Estructo (qualquer máquina): `python -m tools.tqs_ponte.arquivo.rodada_pb6 preparar DEST`
   grava DEST/pb6/{original.estr, ida.json}.
2. TQS (segundo plano): `python tools/tqs_ponte/janelas.py -- <python do TQS> tools/tqs_ponte/montar_no_tqs.py
   DEST/pb6/ida.json --tudo --nome EST-PB6`; depois `<python do TQS> tools/tqs_ponte/ler_do_tqs.py EST-PB6 --saida
   DEST/pb6/volta.json`.
3. Estructo: `python -m tools.tqs_ponte.arquivo.rodada_pb6 conferir DEST/pb6 C:\TQS\EST-PB6 --volta DEST/pb6/volta.json`
   a volta de um edifício que o TQS não mudou tem de vir vazia; imprime as linhas do LDF das peças da rodada (PAX,
   cargas das escadas nas vigas, pilar fictício) e os pisos auxiliares lidos pela API, para conferir as hipóteses
   da D-1174 (PAX k no índice k − 1, rebaixo em m positivo para baixo, carga linear sobre a viga volta na viga).

Peças (valores de teste, não de projeto), a partir do edifício de teste sem perda (`tools.edificio_teste_tqs`):
- Piso 3: nível auxiliar 1 a 1,50 m abaixo; viga VP 15/40 no PAX 1, em diagonal de P8 (10; 5) a P14 (15; 10) (na 1ª
  rodada, sobre a V8, ela sumiu no TQS), num vão sem laje (a L6 sai); o PAX vai como rebaixo no nível da planta
  (rodada EST-PB6B: o FXEXTME para numa planta com PAX gravado pela API);
- Piso 3, escada E1 (lisa, 1,20 m): pé (2,5; 5) no nível do Piso 2 (3,00 m abaixo, sobre a V5 do Piso 2), topo
  (2,5; 10) no Piso 3 (sobre a V2), 17 espelhos, carga variável 2,5 kN/m²;
- Piso 3, escada E2 (lisa, 1,00 m): pé (12,5; 7,5) no PAX 1 (sobre a VP), topo (12,5; 5) no Piso 3, sobre a viga
  P8–P9 (sem a L6 não há laje para a carga linear da planta);
- P15 fictício e sem detalhar.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PECAS = ("VP", "V2", "V4", "V5", "P15")


def mexer(e) -> None:
    from estructo.modelo import NivelAuxiliar
    from estructo.modelo.elementos import CargaAplicada, Escada, Viga
    p3 = next(p for p in e.pavimentos if p.nome == "Piso 3")
    p3.niveis_auxiliares.append(NivelAuxiliar(1, 1.50, "patamar"))
    # rodada PB.6 de 06/12: a VP em cima da V8 (P9–P14) sumiu no TQS; em diagonal (P8–P14) não coincide com viga
    p3.vigas.append(Viga("VP", b=0.15, h=0.40, pontos=[(10.0, 5.0), (15.0, 10.0)], nivel_auxiliar=1))
    # rodada EST-PB6B: sem PAX no TQS (D-1174) a VP vai no nível da planta com rebaixo e dividiria a L6 (10–15; 5–10)
    # que ela cruza 1,5 m abaixo; o vão da escada fica sem laje
    p3.lajes = [lj for lj in p3.lajes if lj.nome != "L6"]
    p3.escadas += [Escada("E1", pontos=[(2.5, 5.0), (2.5, 10.0)], largura=1.20, espessura=0.12, espelho=3.0 / 17,
                          piso=5.0 / 16, desnivel_inicio=3.0, desnivel_fim=0.0,
                          cargas=[CargaAplicada("Variável", 2.5, "PB.6")]),
                   Escada("E2", pontos=[(12.5, 7.5), (12.5, 5.0)], largura=1.00, espessura=0.12, espelho=1.5 / 9,
                          piso=2.5 / 8, desnivel_inicio=1.50, desnivel_fim=0.0)]
    p15 = next(p for p in e.pilares if p.nome == "P15")
    p15.ficticio, p15.detalhar = True, False
    e.nome = "PB6"


def preparar(dest: Path) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(sem_perda=True)
    mexer(proj.edificios[0])
    d = dest / "pb6"
    d.mkdir(parents=True, exist_ok=True)
    original = d / "original.estr"
    if original.exists():
        original.unlink()
    arquivo.salvar(proj, original)
    dados = ida.gravar(proj.edificios[0], d / "ida.json", proj)
    print(f"pb6: {d / 'ida.json'} ({len(dados['avisos'])} avisos)")
    for a in dados["avisos"]:
        print("  ", a)
    return 0


def conferir(dest: Path, pasta_tqs: Path, volta_json: Path | None) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import ida
    from estructo.tqs.edificio_pasta import importar, ler_pasta
    e = arquivo.abrir(dest / "original.estr").edificios[0]
    base = json.loads((dest / "ida.json").read_text(encoding="utf-8"))
    lido = ler_pasta(pasta_tqs)
    # rodada PB.6: planta sem LST (processamento parado) não tem cota nem altura; vêm do original, pelo nome
    for pt in lido.plantas:
        pav = next((p for p in e.pavimentos if p.nome == pt.nome), None)
        if pav is not None and (pt.cota is None or pt.altura is None):
            acima = min((p.cota for p in e.pavimentos if p.cota > pav.cota + 1e-6), default=pav.cota + pav.pe_direito)
            altura = (acima - pav.cota) / max(int(pav.repeticoes or 1), 1)
            print(f"{pt.nome}: sem cota/altura na listagem; usadas as do original ({pav.cota:g}; {altura:g} m)")
            pt.cota, pt.altura = pav.cota, altura
    volta = json.loads(volta_json.read_text(encoding="utf-8")) if volta_json is not None else None
    montado, avisos = importar(lido, e.fck, volta=volta)
    plano = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=volta is not None)
    print("== avisos da importação")
    for a in avisos:
        print(a)
    print("== pisos auxiliares lidos pela API")
    for pl in (volta or {}).get("plantas", ()):
        print(f"{pl.get('nome')}: {pl.get('pisos_auxiliares')}")
    print("== níveis auxiliares e vigas no PAX do edifício que voltou")
    for pav in montado.pavimentos:
        print(pav.nome, [(n.numero, n.desnivel) for n in pav.niveis_auxiliares],
              [(v.nome, v.nivel_auxiliar, [(c.natureza, round(c.valor, 3), c.trecho) for c in v.cargas])
               for v in pav.vigas if v.nome in PECAS])
    print("pilares fictícios:", [p.nome for p in montado.pilares if getattr(p, "ficticio", False)])
    print("== linhas da atualização")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    print("== linhas do LDF das peças da rodada")
    for pt in lido.plantas:
        if pt.ldf is None:
            continue
        for linha in pt.ldf.read_text(encoding="latin-1").splitlines():
            palavras = linha.replace(",", " ").split()
            if palavras and (any(p in PECAS for p in palavras[:3]) or "PAX" in palavras or "FICTICIO" in palavras):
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
