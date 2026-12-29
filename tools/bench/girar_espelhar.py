"""O edifício girado ou espelhado inteiro tem de dar a mesma armadura (revisão de 26/12/2026).

Processa o mesmo edifício como está e transformado e mostra o que mudou: esforços e aço de vigas, lajes, pilares, sapatas, blocos e perfis
metálicos. Acha leitura que depende do sentido da barra, da ordem dos elementos ou de um lado só do salto.

Uso, na pasta do repositório (1 a 4 min por edifício):
    python tools/bench/girar_espelhar.py tools.obra_padrao_trans_tqs:projeto_transicao espelho
    python tools/bench/girar_espelhar.py obra.estr 90 --pavimento Tipo
O 1º argumento é um `modulo:funcao` que devolve o Projeto, ou um tuplo com ele na frente, ou um arquivo `.estr`. Transformações: 90, 180, espelho,
ordem (elementos na ordem contrária) e sentido (as barras metálicas de trás para a frente).

Diferenças esperadas, que não são erro: a 90° trocam a camada de fora da laje (x na de fora, como o TQS), o número de posições e a malha da grelha;
no espelho, a viga em x muda a numeração dos vãos (por isso os valores são comparados como conjunto)."""
from __future__ import annotations

import argparse
import importlib
import math
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
FORA = ("DocumentoDesenho", "VistaFolha", "GrupoTitulosPlanta", "CotagemPlanta", "PerfilCatalogado", "NumeracaoMetalica", "GrupoOrganizador")
OPCOES = ("90", "180", "espelho", "ordem", "sentido")


def abrir(origem: str):
    if origem.endswith(".estr"):
        from estructo.modelo import arquivo
        return arquivo.abrir(origem)
    modulo, _, funcao = origem.partition(":")
    r = getattr(importlib.import_module(modulo), funcao)()
    return r[0] if isinstance(r, tuple) else r


def transformar(e, como: str) -> None:
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cmd
    if como == "sentido":
        for b in e.barras_metalicas:
            b.inicio, b.fim, b.angulo = b.fim, b.inicio, -b.angulo
            b.articulada_inicio, b.articulada_fim = b.articulada_fim, b.articulada_inicio
            b.semirrigidas = bm.molas_viradas(b.semirrigidas)
        return
    listas = [getattr(d, nome) for t, nome in cmd.LISTAS.items() if t not in FORA
              for d in ([e] if t in cmd.DO_EDIFICIO else e.pavimentos) if getattr(d, nome, None)]
    if como == "ordem":
        for x in listas:
            x.reverse()
        return

    def f(o):
        if como == "espelho":
            return cmd._espelhar_objeto(o, (0.0, 0.0), (0.0, 1.0))
        return cmd._girar_objeto(o, (0.0, 0.0), math.radians(float(como)))
    for o in [o for x in listas for o in x]:
        f(o)
        cmd._excecoes_junto(o, f)


def _lista(saida: dict, chave: str, *valores) -> None:
    saida.setdefault(chave, []).append(tuple(round(v, 3) if isinstance(v, float) else v for v in valores))


def medir(origem: str, como: str, pavimentos) -> dict[str, list[tuple]]:
    """{o que é: [valores]}, sem posição nem identificador."""
    os.environ["ESTRUCTO_MEMORIA_GLOBAL"] = ""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import processamento as bp
    from estructo.fundacoes.sapatas import processamento as sp
    from estructo.lajes import processamento as lp
    from estructo.vigas import processamento as vp
    projeto = abrir(origem)
    e, saida, vistos = projeto.edificios[0], {}, set()
    if como:
        transformar(e, como)
    portico = pm.portico_resolvido(projeto, e)
    for inst in e.instancias():
        pav = next(p for p in e.pavimentos if p.id == inst.pavimento_id)
        if pav.id in vistos or not (pav.vigas or pav.lajes) or pavimentos and pav.nome not in pavimentos:
            continue
        vistos.add(pav.id)
        vigas = vp.processar_pavimento(projeto, e, pav.id, inst.indice)
        for v in vigas.vigas.values():
            d = v.dimensionamento
            if v.erro or d is None:
                _lista(saida, f"{pav.nome} {v.nome}", v.erro or "sem cálculo")
                continue
            for q in d.flexao:
                _lista(saida, f"{pav.nome} {v.nome} Md (kN·m)", q.md)
            for q in d.cortante:
                _lista(saida, f"{pav.nome} {v.nome} |VSd| e |TSd|", abs(q.vsd), abs(q.tsd))
        for q in lp.processar_pavimento(projeto, e, pav.id, inst.indice, vigas).lajes.values():
            if q.erro or q.dimensionamento is None:
                _lista(saida, f"{pav.nome} {q.nome}", q.erro or "sem cálculo")
                continue
            for c in q.dimensionamento.camadas:
                _lista(saida, f"{pav.nome} {q.nome} {c.papel}: Md, ø e espaçamento", c.md, c.bitola, c.espacamento)
    if e.pilares:
        nomes = {p.id: p.nome for p in e.pilares}
        pilares = pm.dimensionar(projeto, e, portico=portico)[0]
        for chave, r in pilares.items():
            nome = next((nomes[i] for i in chave if i in nomes), "?")
            _lista(saida, f"pilar {nome}: aço", *((sum(b.area for b in r.escolha.secao.barras),) if r.escolha else ("sem armadura",)))
        for proc, pasta in ((sp, "sapatas"), (bp, "blocos")):
            if any(getattr(p, pasta, None) for p in e.pavimentos):
                for x in proc.linhas(e, proc.processar(projeto, e, portico, pilares=pilares)):
                    _lista(saida, f"{pasta} {x[0]}", *x[1:])
    if e.barras_metalicas or any(lc.perfil for p in e.pilares for lc in p.lances) or any(v.perfil for p in e.pavimentos for v in p.vigas):
        from estructo.aco import verificacao_edificio as ve
        for p in ve.verificar(projeto, e, portico).perfis:
            nome = re.sub(r" vão \d+", "", p.nome)
            if p.motivo:
                _lista(saida, f"perfil {nome} {p.local}", p.motivo)
            for v in p.verificacoes:
                _lista(saida, f"perfil {nome} {p.local} {v.nome}", v.solicitante, v.resistente)
    return saida


def iguais(x: tuple, y: tuple, tolerancia: float) -> bool:
    return len(x) == len(y) and all(abs(a - b) <= tolerancia * max(abs(a), abs(b), 1.0) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b
                                    for a, b in zip(x, y))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("origem")
    ap.add_argument("como", choices=OPCOES)
    ap.add_argument("--pavimento", action="append")
    ap.add_argument("--tolerancia", type=float, default=0.02)
    a = ap.parse_args(argv)
    with ProcessPoolExecutor(2) as pool:
        antes, depois = pool.map(medir, [a.origem] * 2, ["", a.como], [a.pavimento] * 2)
    mudou = 0
    for k in sorted(antes.keys() | depois.keys()):
        x, y = (sorted(d.get(k, []), key=lambda v: tuple((isinstance(q, str), q if q is not None else 0) for q in v)) for d in (antes, depois))
        if len(x) != len(y) or not all(iguais(p, q, a.tolerancia) for p, q in zip(x, y)):
            mudou += 1
            print(k, *(f"    {nome}: {v}" for nome, v in (("como está", x), (a.como, y))), sep="\n")
    print(f"{mudou} diferenças em {len(antes)} grandezas")
    return 1 if mudou else 0


if __name__ == "__main__":
    raise SystemExit(main())
