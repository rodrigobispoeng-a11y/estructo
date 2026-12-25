r"""Rodada da PRE.6i no TQS (D-2927): a excentricidade do trecho da viga vai pela API e volta igual, com o sinal certo também na
viga desenhada no sentido contrário. Conferido no TQS V25 em 24/12/2026: `BeamGeometry.eccentricity` tem o sinal do «EXC» do LDF (positivo à
direita do sentido em que o TQS guardou a viga).

1. Estructo: `python -m tools.tqs_ponte.rodada_exc_trecho preparar DEST` grava DEST/{original.estr, ida.json}.
2. TQS (segundo plano): `python tools/tqs_ponte/janelas.py -- <python do TQS> tools/tqs_ponte/montar_no_tqs.py DEST/ida.json
   --tudo --nome EST-EXC`.
3. Estructo: `python -m tools.tqs_ponte.rodada_exc_trecho conferir DEST C:\TQS\EST-EXC`. Tem de dar «CONFERE». Nas linhas do LDF, o
   trecho de 25 cm sai com EXC −5,00 se a viga foi guardada para +x e +5,00 se foi guardada para −x, na V1 e na V2.

Peças, valores de teste (Piso 3 do edifício de teste, vigas 15/50 de x = 0 a x = 20, vértice em x = 10): a metade da direita, de
x = 10 a x = 20, com 25 cm e o centro 5 cm acima do eixo, em +y. A V1 é desenhada para +x e a V2, para −x.
"""
from __future__ import annotations

import sys
from pathlib import Path


def mexer(e) -> None:
    piso = next(p for p in e.pavimentos if p.nome == "Piso 3")
    for nome, contrario in (("V1", False), ("V2", True)):
        v = next(x for x in piso.vigas if x.nome == nome)
        y = v.pontos[0][1]
        v.pontos = [(0.0, y), (10.0, y), (20.0, y)]
        if contrario:
            v.pontos.reverse()
        v.secoes_trecho = [{"trecho": 0 if contrario else 1, "b": 0.25, "h": v.h, "exc": -0.05 if contrario else 0.05}]
    e.nome = "EXC"


def preparar(dest: Path) -> int:
    from estructo.modelo import arquivo
    from estructo.tqs import ida
    from tools.edificio_teste_tqs import projeto_teste
    projeto = projeto_teste(sem_perda=True)
    mexer(projeto.edificios[0])
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "original.estr").unlink(missing_ok=True)
    arquivo.salvar(projeto, dest / "original.estr")
    dados = ida.gravar(projeto.edificios[0], dest / "ida.json", projeto)
    print(f"{dest / 'ida.json'} ({len(dados['avisos'])} avisos)")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "preparar":
        return preparar(Path(argv[2]))
    if len(argv) >= 4 and argv[1] == "conferir":
        from tools.tqs_ponte.arquivo.rodada_pb5 import conferir
        return conferir(Path(argv[2]), Path(argv[3]), Path(argv[argv.index("--volta") + 1]) if "--volta" in argv else None)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
