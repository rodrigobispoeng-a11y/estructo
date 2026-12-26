"""TK.5b, sem o Tekla: passa pela importação cada componente lido por `tekla_componentes.py` e diz a ligação do Estructo que saiu ou por que não.

    python tools/bench/tekla_componentes_lidos.py LEITURA.json [--medidas] [--so 144,1042]
"""
import json
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.modelo import ligacoes_modelo as lm                        # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402


def leitura(tudo, caso) -> dict:
    """O modelo com as peças do roteiro e só este componente."""
    x = caso["leitura"]
    lidas = {p["guid"]: p for p in tudo["pecas"]} | {p["guid"]: p for p in x["pecas"]}
    return {"formato": "estructo-tekla", "versao": 1, "tekla": {"modelo": "EST-TEKLA-01.db1"}, "pecas": list(lidas.values()), "parafusos": x["parafusos"],
            "soldas": x["soldas"], "perfis": x["perfis"], "malhas": [], "avisos": [], "outros": {}}


def _p(q):
    return tuple(round(c, 1) for c in q)


def medidas(caso):
    for p in caso["leitura"]["pecas"]:
        novo = "componente" in p
        lugar = [_p(q["p"]) for q in p["contorno"]] if p.get("contorno") else [_p(q) for q in p["linha"]]
        print("   ", "+" if novo else " ", p["classe"], p["perfil"], p["material"], "caixa", _p(p["minimo"]), _p(p["maximo"]), "pontos", lugar if novo else "",
              {q["chanfro"] for q in p.get("contorno", ())} if novo else "", [(c.get("classe"), c.get("perfil")) for c in p.get("cortes", ())])
    for b in caso["leitura"]["parafusos"]:
        print("    parafusos", b["diametro"], b["norma"], "folga", b["folga"], "compr.", b["comprimento"], "dir", _p(b["direcao"]), [_p(q) for q in b["pontos"]])
    for w in caso["leitura"]["soldas"]:
        print("    solda", w["tipo"], w["perna"], w["perna_embaixo"], "contorno" if w["contorno"] else "", "obra" if w["obra"] else "")


def main():
    tudo = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    so = {int(n) for n in sys.argv[sys.argv.index("--so") + 1].split(",")} if "--so" in sys.argv else None
    for caso in tudo["casos"]:
        if so and caso["numero"] not in so:
            continue
        print(caso["numero"], caso["nome"], caso["caso"], caso.get("estado", caso.get("erro")))
        if not caso.get("leitura"):
            continue
        dado = next((p["componente"] for k in ("pecas", "parafusos", "soldas") for p in caso["leitura"][k] if p.get("componente")), None)
        print("    componente lido:", {k: v if k != "pecas" else len(v) for k, v in (dado or {}).items() if k != "guid"})
        try:
            e, avisos = tekla_para_edificio(leitura(tudo, caso))
        except Exception:                                                 # noqa: BLE001
            print("    QUEBROU", traceback.format_exc()[-600:])
            continue
        for x in e.ligacoes_metalicas:
            padrao = lm.padroes(x.tipo)
            print("    LIGAÇÃO", x.tipo, {k: v for k, v in x.parametros.items() if v != padrao[k]})
        for a in avisos:
            if "omponente" in a or "soltas" in a:
                print("   ", a)
        if "--medidas" in sys.argv:
            medidas(caso)


if __name__ == "__main__":
    main()
