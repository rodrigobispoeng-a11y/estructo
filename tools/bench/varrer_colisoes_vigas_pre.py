"""PRE.23q: varredura das vigas biapoiadas sem capa, em seção pré-moldadas I, L e T invertidos em «Ferros em 3D», com a alça de içamento e o que o verificador de colisões aponta.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/varrer_colisoes_vigas_pre.py [I | "L invertido" | "T invertido" | ...]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

MEDIDAS = {"I": ((0.30, 0.60), (0.35, 0.70), (0.40, 0.70), (0.40, 0.80), (0.50, 0.90), (0.50, 1.00)),
           "L invertido": ((0.30, 0.60), (0.40, 0.60), (0.40, 0.80)), "T invertido": ((0.60, 0.60), (0.50, 0.70), (0.60, 0.80))}
VAOS = (6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0)


def caso(q) -> str:
    from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

    from estructo.aplicacoes import detalhar
    from estructo.colisao import colocacao as co
    from estructo.colisao import propostas as pr
    forma, b, h, vao, dente = q
    linhas = [f"{forma} {b * 100:.0f} x {h * 100:.0f} vão {vao:g} {'com' if dente else 'sem'} dente"]
    try:
        p, e = _edificio((0.0, vao), b, h, secao_peca=forma, **({} if dente else {k: 0.0 for k in DENTES}))
        _sem_forma(p)
        docs, avisos = detalhar.gerar(p, e, ("vigas",))
        if not docs:
            return linhas[0] + f": sem desenho {avisos[:1]}"
        d, c = docs[0].aplicacao["modelo_3d"], co.do_documento(docs[0])
    except Exception as erro:  # noqa: BLE001 - a varredura mostra o erro e segue
        return linhas[0] + f": ERRO {type(erro).__name__} {erro}"
    a = d.get("alca")
    linhas[0] += f": alça ø{a['phi']:g} desce {a['desce'] * 100:.0f} perna {a['perna'] * 100:.0f}" if a else ": sem alça"
    for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens:
        i = i[0] if isinstance(i, tuple) else i.ocorrencia
        nomes = " ".join(i.ids)
        if i.severidade == "grave" or "ALÇA" in nomes or i.classe == "C4":
            linhas.append(f"   {i.classe} {i.severidade:8} {nomes:28} {i.distancia * 1000:6.1f} de {i.limite * 1000:.1f} mm | {i.mensagem[:110]}")
    return "\n".join(linhas)


def main(formas) -> None:
    casos = [(f, b, h, v, dente) for f in formas for b, h in MEDIDAS[f] for v in VAOS for dente in (False, True)]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(caso, casos):
            print(r, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or tuple(MEDIDAS))
