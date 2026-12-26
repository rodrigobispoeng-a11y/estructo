r"""Rodada da PB.7 no TQS (D-1175): muro como viga-cortina com a carga de empuxo, viga de coroamento da cortina de
estacas e viga marcada «Simula cortina» vão pela API do TQS V26 e voltam sem diferença.

1. Estructo (qualquer máquina): `python -m tools.tqs_ponte.arquivo.rodada_pb7 preparar DEST`
   grava DEST/pb7/{original.estr, ida.json}.
2. TQS (segundo plano, com o janelas.py do PR #1022): `python tools/tqs_ponte/janelas.py -- <python do TQS>
   tools/tqs_ponte/montar_no_tqs.py DEST/pb7/ida.json --tudo --nome EST-PB7`; depois `<python do TQS>
   tools/tqs_ponte/ler_do_tqs.py EST-PB7 --saida DEST/pb7/volta.json`.
3. Estructo: `python -m tools.tqs_ponte.arquivo.rodada_pb7 conferir DEST/pb7 C:\TQS\EST-PB7 --volta DEST/pb7/volta.json`
   a volta de um edifício que o TQS não mudou tem de vir vazia; imprime as linhas do LDF das peças (V901, V902, V4,
   CORTINA, empuxo), as cargas de empuxo e o caso EMPU lidos pela API e as linhas das listagens do edifício que citam
   empuxo, para conferir as hipóteses da D-1175 (lado da carga pela ordem dos pontos, caso de grelha 5 do EMPU, os
   casos do usuário depois dele).

Peças (valores de teste, não de projeto), a partir do edifício de teste sem perda (`tools.edificio_teste_tqs`):
- Piso 1 (cota 3,00; Fundação na cota 0): sai a V3 (x = 0) e entra o muro M1 de arrimo em L na mesma linha, com o
  eixo do fuste em x = 0 (sobre P1, P6 e P11), aterro do lado de fora (x < 0), H = 3,00 m (topo no Piso 1, fundo na
  Fundação), h = 0,40, B = 1,50, a = 0,30, t = 0,20; a L1 trava o topo (repouso);
- Piso 1: sai a V2 (y = 10) e entra a cortina CE1 de estacas Ø 60 a 1,00 m na mesma linha, viga de coroamento 80/75;
- Piso 1: a V4 (x = 20) marcada «Simula cortina» e em contato com o solo.

Variantes (rodada EST-PB7 de 06/12/2026: o lote parou no FXEXTME do Piso 1), para isolar a causa, cada uma num
edifício próprio (`preparar DEST --variante X` grava DEST/pb7X; montar com `--nome EST-PB7X`):
- A: só o muro M1 como viga-cortina, SEM a carga de empuxo (EMPU desligado);
- B: só o muro M1 com a carga de empuxo (como na rodada inteira, sem CE1 e sem a V4 marcada);
- C: só a cortina CE1 (viga de coroamento);
- D: só a V4 marcada «Simula cortina» e em contato com o solo.
Resultado (06/12/2026): só a B parou (FXEXTME, Piso 1): a linha de empuxo sobre o eixo da viga e os pilares.
- E: como a B, com a linha afastada para o lado do aterro (hipótese 7 da D-1175); dá também o lado da força.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PECAS = ("V4", "V901", "V902", "M1", "CE1")


VARIANTES = {"": ("M1", "CE1", "V4"), "A": ("M1",), "B": ("M1",), "C": ("CE1",), "D": ("V4",), "E": ("M1",)}


def mexer(e, pecas=VARIANTES[""]) -> None:
    from estructo.modelo import cortinas as co
    from estructo.modelo import muros as mu
    p1 = next(p for p in e.pavimentos if p.nome == "Piso 1")
    p1.vigas = [v for v in p1.vigas if not (v.nome == "V3" and "M1" in pecas or v.nome == "V2" and "CE1" in pecas)]
    # linha de referência (face livre, L-INT) em x = 0,10: o fuste vai de 0,10 a −0,10, eixo em x = 0; de (0,1; 0) a
    # (0,1; 10) o aterro (x < 0) fica à esquerda
    if "M1" in pecas:
        p1.muros.append(mu.Muro(nome="M1", pontos=[(0.10, 0.0), (0.10, 10.0)], lado_aterro="Esquerdo", altura=3.0,
                                altura_base=0.40, largura_base=1.50, ponta=0.30, espessura_topo=0.20,
                                espessura_base=0.20, integrado=True, tensao_admissivel=200.0))
    if "CE1" in pecas:
        p1.cortinas.append(co.CortinaEstacas(nome="CE1", pontos=[(0.0, 10.0), (20.0, 10.0)], largura_viga=0.80,
                                             altura_viga=0.75, altura_escavacao=3.0))
    if "V4" in pecas:
        v4 = next(v for v in p1.vigas if v.nome == "V4")
        v4.simula_cortina, v4.ambiente = True, "Solo"
    e.nome = "PB7"


def preparar(dest: Path, variante: str = "") -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(sem_perda=True)
    mexer(proj.edificios[0], VARIANTES[variante])
    d = dest / f"pb7{variante}"
    d.mkdir(parents=True, exist_ok=True)
    original = d / "original.estr"
    if original.exists():
        original.unlink()
    arquivo.salvar(proj, original)
    dados = ida.gravar(proj.edificios[0], d / "ida.json", proj)
    if variante == "A":            # sem a carga de empuxo: o muro vai só como viga-cortina
        for p in dados["plantas"]:
            for m in p.get("muros", ()):
                m["empuxo"] = []
        (d / "ida.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pb7: {d / 'ida.json'} ({len(dados['avisos'])} avisos)")
    for a in dados["avisos"]:
        print("  ", a)
    for p in dados["plantas"]:
        for m in p.get("muros", ()):
            print(f"  {p['nome']}, muro {m['nome']}: eixo {m['pontos']}, empuxo {m['empuxo']}")
    return 0


def _listagens_com_empuxo(pasta_tqs: Path) -> None:
    """As linhas das listagens do edifício processado que citam empuxo (EMPU, EMPUXO), para achar onde o TQS mostra a
    carga e o sentido dela (o manual não diz o lado)."""
    vistas = 0
    for arq in sorted(pasta_tqs.rglob("*")):
        if arq.suffix.upper() not in (".LST", ".TXT", ".LDF", ".REL", ".DAT") or not arq.is_file():
            continue
        try:
            linhas = arq.read_text(encoding="latin-1").splitlines()
        except OSError:
            continue
        achadas = [lin.rstrip() for lin in linhas if "EMPU" in lin.upper()]
        if achadas:
            print(f"-- {arq.relative_to(pasta_tqs)} ({len(achadas)} linha(s))")
            for lin in achadas[:12]:
                print("   ", lin)
            vistas += 1
        if vistas >= 25:
            print("   (parei em 25 arquivos)")
            return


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
    print("== cargas de empuxo e caso EMPU lidos pela API")
    for x in (volta or {}).get("empuxos", ()):
        print(x)
    print("caso EMPU:", (volta or {}).get("caso_empuxo"))
    print("casos:", [(c.get("prefixo"), c.get("titulo")) for c in (volta or {}).get("casos", ())])
    print("== vigas da rodada no edifício que voltou")
    for pav in montado.pavimentos:
        for v in pav.vigas:
            if v.nome in PECAS or getattr(v, "simula_cortina", False):
                print(pav.nome, v.nome, v.b, v.h, v.dfs, v.pontos, "cortina" if v.simula_cortina else "")
    print("== linhas da atualização")
    for rotulo, texto in plano.linhas:
        print(f"{rotulo}: {texto}")
    print("== linhas do LDF das peças da rodada")
    for pt in lido.plantas:
        if pt.ldf is None:
            continue
        for linha in pt.ldf.read_text(encoding="latin-1").splitlines():
            palavras = linha.replace(",", " ").replace("'", " ").split()
            if palavras and (any(p in PECAS for p in palavras[:3]) or "CORTINA" in palavras
                             or any("EMP" in p.upper() for p in palavras)):
                print(f"{pt.nome}: {linha.rstrip()}")
    print("== listagens que citam empuxo")
    _listagens_com_empuxo(pasta_tqs)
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
