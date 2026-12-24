"""PC.4: a planta de cargas NBR 6122 do Estructo × a do TQS (PORLID2.XLSX), extremo por extremo.

placar_porlid2.py <portico.pkl> <PORLID2.XLSX> [--caracteristico] [--els] [--linhas] [--obra PASTA]

`portico.pkl` = pickle de (projeto, edifício, tuple(pórtico), vtn, enrijecido) do `pilares_do_modelo.portico_resolvido`.
A PORLID2.XLSX sai do FPORLIDC.EXE rodado na pasta ESPACIAL do edifício (ou Pórtico-TQS › Planta de cargas › ABNT NBR
6122). Precisa do openpyxl (só este roteiro). Imprime, por grupo e componente, o maior desvio do valor do extremo, em
% e em tf ou tf·m, e as combinações que o TQS e o Estructo escolheram."""
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def ler_porlid2(caminho: str) -> dict:
    """{(grupo, «FZ», «MAX»): {elemento: {coluna: valor}}} da planilha do TQS."""
    import openpyxl
    saida, grupo, titulos, cab = {}, None, None, None
    for r in openpyxl.load_workbook(caminho).active.iter_rows(values_only=True):
        a = str(r[0] or "")
        if a.startswith("Grupo "):
            grupo, titulos, cab = a[6], None, None
        elif grupo and titulos is None and "ximo" in a:
            titulos = [(t[:2].upper(), "MAX" if "ximo" in t else "MIN") for t in r if t]
        elif a == "Elem.":
            cab = r
        elif not a:
            continue
        elif cab is not None and a != "Soma" and r[1]:
            inicios = [i for i, c in enumerate(cab) if c == "Elem."] + [len(cab)]
            for (comp, e), i, j in zip(titulos, inicios, inicios[1:]):
                d = {str(c): v for c, v in zip(cab[i + 1:j], r[i + 1:j]) if c}
                saida.setdefault((grupo, comp, e), {})[a] = {c.upper(): float(v) for c, v in d.items()}
        elif not r[1]:
            grupo = None
    return saida


def _com_os_criterios_da_obra(projeto, edificio, portico, pasta: str):
    from pathlib import Path

    from estructo.analitico import combinacoes as cm
    from estructo.modelo import Criterio
    from estructo.tqs import carrpor
    projeto.criterios += [Criterio(k, v, "edifício", edificio.id)
                          for k, v in carrpor.criterios_do_carrpor(Path(pasta)).items()]
    snap, res, _combs, avisos = portico
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    combs, _av = cm.combinacoes(snap.casos, coef, psi, excepcional=cm.excepcionais_do_projeto(projeto, edificio),
                                pares_que_somam=cm.pares_do_projeto(projeto, edificio),
                                variaveis_sempre=cm.variaveis_sempre_do_projeto(projeto, edificio))
    novo = type(portico)((snap, res, combs, avisos))
    novo.vtn, novo.enrijecido = portico.vtn, portico.enrijecido
    return novo


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pickle")
    ap.add_argument("xlsx")
    ap.add_argument("--caracteristico", action="store_true")
    ap.add_argument("--els", default="", help="frequente, quase permanente ou característica: a planilha é a do ELS")
    ap.add_argument("--linhas", action="store_true")
    ap.add_argument("--obra", default="", help="pasta do edifício do TQS: as combinações do Estructo são refeitas com "
                    "os ψ e o γg favorável do ESPACIAL/CARRPOR.DAT, para comparar com as mesmas entradas")
    a = ap.parse_args()
    from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
    from estructo.fundacoes import planta_cargas as pc
    with open(a.pickle, "rb") as arq:
        projeto, edificio, partes, vtn, enrijecido = pickle.load(arq)
    portico = PorticoResolvido(partes)
    portico.vtn, portico.enrijecido = vtn, enrijecido
    if a.obra:
        portico = _com_os_criterios_da_obra(projeto, edificio, portico, a.obra)
    op = pc.OpcoesPlantaCargas(modelo="nbr6122", valores="caracteristico" if a.caracteristico else "calculo",
                               els=[a.els] if a.els else [])
    casos, _chaves, linhas, _avisos = pc.processar(projeto, edificio, portico, op)
    tqs, estado = ler_porlid2(a.xlsx), a.els or "ELU"
    nossos = {(c.grupo.split("/")[1], c.componente, c.extremo): c.curto for c in casos if c.grupo.startswith(estado + "/")}
    print("grupos TQS", sorted({k[0] for k in tqs}), "Estructo", sorted({k[0] for k in nossos}))
    por_nome = {ln.elemento: ln for ln in linhas}
    for serie, elementos in tqs.items():
        if serie not in nossos:
            print("FALTA", serie)
            continue
        k, piores = pc.COMPONENTES.index(serie[1]), []
        for nome, t in elementos.items():
            ln = por_nome.get(nome)
            if ln is None:
                print("sem o elemento", nome)
                continue
            v, ref = ln.valores[nossos[serie]][k], t[serie[1]]
            piores.append((abs(v - ref), nome, ref, v, int(t["COMBINAÇÃO"]), ln.combinacoes[nossos[serie]]))
            if a.linhas:
                print("  ", serie, nome, ref, round(v, 2), int(t["COMBINAÇÃO"]), ln.combinacoes[nossos[serie]].numero)
        d, nome, ref, v, n, c = max(piores)
        iguais = sum(1 for x in piores if x[4] == x[5].numero)
        print(f"{'/'.join(serie):12s} pior {nome:5s} TQS {ref:9.2f} Estructo {v:9.2f} dif {v - ref:+7.2f} "
              f"({(v - ref) / ref * 100 if ref else 0:+6.1f} %)  combinação igual em {iguais}/{len(piores)}"
              f"  (nesta: TQS {n}, Estructo {c.numero} {c.titulo})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
