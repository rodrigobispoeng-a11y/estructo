"""PRE.23q e PRE.23r: varredura das vigas pré-moldadas I, L e T invertidos em «Ferros em 3D», com a alça de içamento e o que o verificador de colisões aponta.
Sem capa, biapoiadas; com `--capa`, dois vãos com capa, sem e com engaste. Vãos acima de 12 m têm barras emendadas.

PRE.23s: `--abas`, L e T invertidos com capa e sem dente, com abas de 8 a 20 cm e almas de 12 a 20.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/varrer_colisoes_vigas_pre.py [--capa | --abas] [--raiz <pasta do repositório>] [I | "L invertido" | "T invertido" | ...]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(sys.argv[sys.argv.index("--raiz") + 1] if "--raiz" in sys.argv else Path(__file__).resolve().parents[2])
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

MEDIDAS = {"I": ((0.30, 0.60), (0.35, 0.70), (0.40, 0.70), (0.40, 0.80), (0.50, 0.90), (0.50, 1.00)),
           "L invertido": ((0.30, 0.60), (0.40, 0.60), (0.40, 0.80)), "T invertido": ((0.60, 0.60), (0.50, 0.70), (0.60, 0.80))}
VAOS = (6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 12.5, 14.0)
COM_CAPA = {"I": ((0.30, 0.50), (0.30, 0.55), *MEDIDAS["I"]), "L invertido": MEDIDAS["L invertido"], "T invertido": MEDIDAS["T invertido"]}
ABAS = ({"peca_hi": 0.08}, {"peca_hi": 0.12}, {"peca_hi": 0.15}, {"peca_hi": 0.20}, {"peca_alma": 0.15, "peca_hi": 0.15}, {"peca_alma": 0.20, "peca_hi": 0.20}, {"peca_alma": 0.20})
MEDIDAS_DAS_ABAS = ((0.30, 0.60), (0.35, 0.60), (0.40, 0.60), (0.45, 0.60), (0.50, 0.60), (0.60, 0.80))
VAOS_COM_CAPA, ENGASTES, CARGAS = (6.0, 7.5, 9.0), (0.0, 1.0), (10.0, 30.0)


def _documentos(q):
    from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

    from estructo.aplicacoes import detalhar
    forma, b, h, vao, dente, capa, *campos = q
    campos = dict(campos)
    if capa:
        from test_viga_capa_negativa_pre11b import _engastada
        engaste, carga = capa
        p, e = _engastada(q=carga, f=engaste, xs=(0.0, vao, 2 * vao), secao_peca=forma, **(DENTES if dente else {}), **campos)
        for v in e.pavimentos[1].vigas:
            v.b, v.h = b, h
    else:
        p, e = _edificio((0.0, vao), b, h, secao_peca=forma, **({} if dente else {k: 0.0 for k in DENTES}))
    _sem_forma(p)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    return [d for d in docs if d.aplicacao["tipo"] == "viga_peca"], avisos


def caso(q) -> str:
    from estructo.colisao import colocacao as co
    from estructo.colisao import propostas as pr
    forma, b, h, vao, dente, capa, *campos = q
    nome = f"{forma} {b * 100:.0f} x {h * 100:.0f} vão {vao:g} {'com' if dente else 'sem'} dente" + (f" capa, engaste {capa[0]:g}, {capa[1]:g} kN/m" if capa else "") + "".join(f" {k}={v:g}" for k, v in campos)
    linhas = []
    try:
        docs, avisos = _documentos(q)
        if not docs:
            return nome + f": sem desenho {avisos[:1]}"
        for doc in docs:
            d, c = doc.aplicacao["modelo_3d"], co.do_documento(doc)
            a = d.get("alca")
            linhas.append(f"{nome} {doc.nome}" + (f": alça ø{a['phi']:g} desce {a['desce'] * 100:.0f} perna {a['perna'] * 100:.0f}" if a else ": sem alça"))
            for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens:
                i = i[0] if isinstance(i, tuple) else i.ocorrencia
                nomes = " ".join(i.ids)
                if i.severidade == "grave" or "ALÇA" in nomes or i.classe == "C4":
                    linhas.append(f"   {i.classe} {i.severidade:8} {nomes:28} {i.distancia * 1000:6.1f} de {i.limite * 1000:.1f} mm | {i.mensagem[:110]}")
    except Exception as erro:  # noqa: BLE001 - a varredura mostra o erro e segue
        linhas.append(f"{nome}: ERRO {type(erro).__name__} {erro}")
    return "\n".join(linhas)


def main(formas, capa: bool, abas: bool) -> None:
    if abas:
        casos = [(f, b, h, v, False, (0.0, q), *campos.items()) for f in formas if f != "I" for b, h in MEDIDAS_DAS_ABAS for campos in ({}, *ABAS)
                 for v, q in ((6.0, 20.0), (9.0, 30.0))]
    elif capa:
        casos = [(f, b, h, v, dente, (e, q)) for f in formas for b, h in COM_CAPA[f] for v in VAOS_COM_CAPA for dente in (False, True) for e in ENGASTES for q in CARGAS]
    else:
        casos = [(f, b, h, v, dente, None) for f in formas for b, h in MEDIDAS[f] for v in VAOS for dente in (False, True)]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(caso, casos):
            print(r, flush=True)


if __name__ == "__main__":
    main([x for x in sys.argv[1:] if x in MEDIDAS] or tuple(MEDIDAS), "--capa" in sys.argv, "--abas" in sys.argv)
