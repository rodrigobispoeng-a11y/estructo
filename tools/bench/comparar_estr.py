"""Compara duas obras com o detalhamento gerado: folhas, documentos (com o DXF guardado lido de novo: entidades, layers,
linhas e estilos) e vistas, sem os ids sorteados. Mostra as 8 primeiras diferenças.

    comparar_estr.py <raiz> <a.estr> <b.estr>"""
import json
import re
import sys
from dataclasses import asdict

sys.path.insert(0, sys.argv[1])
from estructo.desenho import planta_folha  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402

ID = re.compile(r"\b[0-9a-f]{32}\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b|\b[0-9a-f]{12}\b")


def _dxf(texto) -> str:
    x = planta_folha.dxf_do_texto(texto)
    return repr((planta_folha._assinatura(x), sorted(c.dxf.name + str(c.dxf.color) + c.dxf.linetype for c in x.layers),
                 sorted(c.dxf.name for c in x.linetypes), sorted(c.dxf.name + c.dxf.font for c in x.styles),
                 x.header.get("$LTSCALE"), x.header.get("$INSUNITS"), len(x.blocks)))


def retrato(caminho) -> list:
    edificio, ordem = arquivo.abrir(caminho).edificios[0], {}

    def norma(o) -> str:
        t = json.dumps(o, default=repr, sort_keys=True, ensure_ascii=False)
        return ID.sub(lambda m: f"#{ordem.setdefault(m[0], len(ordem))}", t)
    saida = [("folha " + f.titulo, norma(asdict(f))) for f in edificio.folhas]
    for d in edificio.documentos:
        aplicacao, desenho = dict(d.aplicacao or {}), ""
        if "dxf" in aplicacao:
            desenho = _dxf(aplicacao.pop("dxf"))
            aplicacao["assinatura"] = aplicacao.pop("assinatura", [0, 0])[1]      # a outra é a do texto comprimido
            aplicacao.pop("entrada", None)                                        # a marca leva a impressão do código
        o = asdict(d)
        o["aplicacao"] = aplicacao
        saida.append((f"documento {d.tipo} {d.nome}", norma(o) + desenho))
    return saida + [("vista", norma(asdict(v))) for v in edificio.vistas_folha]


a, b = retrato(sys.argv[2]), retrato(sys.argv[3])
diferentes = [(x, y) for x, y in zip(a, b) if x != y]
for x, y in diferentes[:8]:
    k = next((i for i, (p, q) in enumerate(zip(x[1], y[1])) if p != q), 0)
    print("DIFERENTE", x[0], "|", y[0], "\n  ", x[1][max(0, k - 80):k + 80], "\n  ", y[1][max(0, k - 80):k + 80])
print(f"{len(a)} x {len(b)} itens, {len(diferentes)} diferentes")
sys.exit(bool(diferentes) or len(a) != len(b))
