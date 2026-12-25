r"""SE.5g (D-2853): insere no Modelador do TQS as estacas do radier do pacote de ida e confere as molas delas na grelha processada.

O pacote Python do TQS só lê e move a estaca de radier (`SlabFoundationPile`), não a cria. O Modelador a cria pelos comandos Lajes › Radier ›
«Dados de estacas» (uma janela) e «Inserir estacas» (pontos e Enter), acionados aqui pela «Ponte Claude», em segundo plano, como as RPUs em
`editor_protendidas.py`. Só grava em edifícios de teste `C:\TQS\EST-…`.

O `montar_no_tqs.py` chama `lancar` depois de salvar o modelo e `conferir` depois de processar. À mão, num edifício já montado e sem estacas:

    python tools/tqs_ponte/estacas_radier.py ida.json C:\TQS\EST-<nome>
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor_protendidas as ep  # noqa: E402 (janelas do Windows, a ponte e a trava dos edifícios de teste)

TITULO = "Dados de estacas sob lajes radier"
# janela «Dados de estacas sob lajes radier» (EAGME.DLL da V26.8.42): campos, botões e, de cada mola, (Não, Sim, valor) na ordem Z, X, Y
DIAMETRO, COMPRIMENTO, DENTRO_DA_LAJE, SEM_SECAO_GENERICA = 14169, 14176, 14177, 13534
MOLAS = ((14183, 14184, 14187), (14179, 14180, 14185), (14181, 14182, 14186))
CONTAR = "sm, modelo_, planta_ = modelo()\nresultado = planta_.iterator.GetNumObjects(TQSModel.TYPE_ESTACRAD)"
NO_CRUZAMENTO = 0.011      # m: o .GRE grava a posição do nó com quatro casas; a estaca do pacote vem em cm


def grupos(estacas) -> list[tuple[dict, list[tuple[float, float]]]]:
    """[(dados, pontos)]: estacas seguidas com os mesmos dados vão num comando só; a ordem do pacote fica, porque o TQS as numera nela."""
    saida: list = []
    for e in estacas:
        if not e.get("molas"):
            raise ValueError(f"{e['nome']} sem as molas no pacote")
        dados = {k: e[k] for k in ("diametro", "comprimento", "embutimento", "molas")}
        if not saida or saida[-1][0] != dados:
            saida.append((dados, []))
        saida[-1][1].append(tuple(e["ponto"]))
    return saida


def preencher(d, dados: dict) -> None:
    """Preenche a janela de dados e a fecha com OK."""
    if d.titulo.strip() != TITULO:
        raise RuntimeError(f"diálogo inesperado: {d.titulo!r} {d.controles()}")
    d.clicar(SEM_SECAO_GENERICA)
    for campo, valor in ((DIAMETRO, dados["diametro"]), (COMPRIMENTO, dados["comprimento"]), (DENTRO_DA_LAJE, dados["embutimento"])):
        d.escrever(campo, f"{valor:.2f}")
    for (nao, sim, campo), valor in zip(MOLAS, dados["molas"]):
        d.clicar(sim if valor > 0.0 else nao)
        if valor > 0.0:
            d.escrever(campo, f"{valor:.2f}")
    d.clicar("OK")


class Modelador(ep.EditorProtendidas):
    MENU = "EAGME.MEN"
    NOME = "o Modelador"

    def inserir(self, dados: dict, pontos) -> None:
        self.comando("ID_LAJES_RADIER_DADOS", dialogo=lambda d: preencher(d, dados), espera=40)
        self.comando("ID_LAJES_RADIER_INSEST", [("p", x, y) for x, y in pontos] + ["enter"], espera=60)


def lancar(edificio: Path, ests, numeros: dict[str, int], pacote_tqs: str | None = None) -> None:
    """`ests`: [(planta, laje, estacas do pacote)]; `numeros`: {planta: número do projeto dela}. Salva o modelo de cada planta."""
    por_planta: dict[str, list] = {}
    for planta, _laje, estacas in ests:
        por_planta.setdefault(planta, []).extend(estacas)
    for planta, estacas in por_planta.items():
        lotes = grupos(estacas)
        with Modelador(edificio / planta, numeros[planta], pacote_tqs) as m:
            if m.exec(CONTAR):
                raise RuntimeError(f"{planta} já tem estacas de radier; nada foi inserido")
            for dados, pontos in lotes:
                m.inserir(dados, pontos)
            n = m.exec(CONTAR)
            if n != len(estacas):
                raise RuntimeError(f"{planta}: o Modelador ficou com {n} estacas, e o pacote tem {len(estacas)}")
            m.confirmar("ID_ARQUIVO_SALVAREDIFICIO")
        print(f"{planta}: {len(estacas)} estacas do radier inseridas")


def molas_da_grelha(gre: str) -> list[tuple[float, float, list[float]]]:
    """(x, y em m, [molas Z em tf/m]) de cada nó com restrição do FOR<nnnn>M.GRE de seis graus. O nó com mais de uma linha é a estaca em cima
    de um cruzamento da malha: no pórtico só a primeira vale (medido na V26.8.42, D-2819)."""
    linhas = gre.splitlines()

    def bloco(chave):
        i = next((i for i, x in enumerate(linhas) if x.startswith(chave)), None)
        if i is None:
            raise ValueError(f"sem o bloco {chave} no .GRE")
        return linhas[i + 1:i + 1 + int(linhas[i].split()[1])]
    nos = {int(x.split()[0]): tuple(map(float, x.split()[1:3])) for x in bloco("NOS")}
    molas: dict[int, list[float]] = {}
    for x in bloco("RESTRICOES"):
        m = re.match(r"\s*(\d+)([A-Z]{3}[A-Z\d]{3})\s", x)
        if not m:
            raise ValueError("a grelha não é a de seis graus do Modelo VI")
        molas.setdefault(int(m.group(1)), []).append(float(x.split()[-4]))
    return [(*nos[n], v) for n, v in molas.items()]


def conferir(edificio: Path, ests) -> list[str]:
    """Avisos das estacas cuja mola não chegou à grelha do TQS."""
    avisos = []
    for planta in dict.fromkeys(p for p, _l, _e in ests):
        pasta = edificio / planta
        arq = pasta / f"FOR{ep.numero_da_planta(pasta):04d}M.GRE"
        molas = molas_da_grelha(arq.read_text(encoding="cp1252"))
        for e in (e for p, _l, estacas in ests if p == planta for e in estacas):
            x, y, kz = e["ponto"][0] / 100.0, e["ponto"][1] / 100.0, e["molas"][0]
            no = next((v for xn, yn, v in molas if math.hypot(xn - x, yn - y) < NO_CRUZAMENTO), None)
            if no is None or not any(math.isclose(k, kz, rel_tol=2e-3, abs_tol=0.01) for k in no):
                avisos.append(f"{planta}, {e['nome']}: a mola de {kz:g} tf/m não está na grelha do TQS; confira a estaca no Modelador (D-2853)")
            elif len(no) > 1:
                avisos.append(f"{planta}, {e['nome']}: a estaca caiu num cruzamento da malha do TQS, que ignora a mola dela no cálculo; desloque-a "
                              "alguns centímetros e processe de novo (D-2819)")
    return avisos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Insere no TQS as estacas de radier do pacote de ida do Estructo")
    ap.add_argument("ida", type=Path)
    ap.add_argument("edificio", type=Path, help=r"C:\TQS\EST-<nome>, já montado")
    ap.add_argument("--so-conferir", action="store_true", help="só confere as molas na grelha já processada")
    args = ap.parse_args(argv)
    dados = json.loads(args.ida.read_text(encoding="utf-8"))
    ests = [(p["nome"], lj["nome"], lj["estacas"]) for p in dados["plantas"] for lj in p["lajes"] if lj.get("estacas")]
    if args.so_conferir:
        avisos = conferir(args.edificio, ests)
        print("\n".join(avisos) or "todas as molas das estacas estão na grelha do TQS")
        return 1 if avisos else 0
    if not ests:
        print("o pacote não tem estacas de radier")
        return 0
    from montar_no_tqs import importar_tqs, inserir_estacas
    erro = inserir_estacas(importar_tqs()[0], args.edificio.name, str(args.edificio), ests)
    print(erro or "pronto")
    return 1 if erro else 0


if __name__ == "__main__":
    raise SystemExit(main())
