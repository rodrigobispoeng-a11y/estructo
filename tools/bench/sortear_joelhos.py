"""AS.4k: cria, move, copia com vínculo, muda e apaga joelhos ao acaso num pilar com até quatro vigas e confere, a cada passo, o que tem de valer sempre.

python tools/bench/sortear_joelhos.py <primeira semente> <última>

O que vale sempre: a ação recusada não muda nada; refazer logo depois não muda nada; nenhuma peça é de duas ligações; a ligação tem peças ou o motivo;
criar, mudar ou vincular um joelho não tira as peças do que estava bom."""
import copy
import random
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(RAIZ), str(RAIZ / "tests")) if p not in sys.path]

PASSOS = 9


def _uma_acao(g, r, op: str, vigas) -> bool:
    """False quando não havia o que fazer."""
    from test_joelho_dois_lados_3d_as4k import S, H, V, Y, _trocar, comando, por

    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    ligacoes = g.e.ligacoes_metalicas
    if op == "criar":
        por(g, r.choice(vigas), **r.choice(({}, {}, {"diagonal": True}, {"espessura": 19.0}, {"sobra_cima": 80.0}, {"enrijecer": False})))
    elif op == "mover":
        ident = r.choice(vigas[1:]).id
        b = next(b for b in g.e.barras_metalicas if b.id == ident)
        z, lado = H + r.uniform(-1.0, 0.0), 1 if b.fim[0] > 2 * V else -1
        _trocar(g, "barras_metalicas", b.id, inicio=(2 * V, Y, z), fim=(2 * V + lado * V, Y, z + r.choice((-S, S, S, 14.0))))
    elif op == "mudar" and ligacoes:
        x = r.choice(ligacoes)
        comando(g, lgm.lancar(g.e, replace(x, parametros={**x.parametros, "espessura": r.choice((16.0, 25.0))})))
    elif op == "apagar" and ligacoes:
        comando(g, cm.apagar(g.e, [r.choice(ligacoes).id]))
    elif op == "vincular" and len(ligacoes) > 1:
        x, y = r.sample(ligacoes, 2)
        if x.mestre or y.mestre:
            return False
        _trocar(g, "ligacoes_metalicas", y.id, mestre=x.id)
    else:
        return False
    return True


def sortear(semente: int) -> tuple[list[str], str]:
    """(as ações, o defeito); o defeito é vazio quando está tudo certo."""
    from test_joelho_dois_lados_3d_as4k import H, _estado, _mais_uma, dois_vaos

    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    r, g, feitas = random.Random(semente), dois_vaos(), []
    vigas = [g.V2, g.V3] + [_mais_uma(g, f"X{k}", r.choice((-1, 1)), H - r.choice((0.0, -0.25, 0.1, 0.3, 0.5, 0.9, 3.0))) for k in range(2)]
    for _ in range(PASSOS):
        op, antes = r.choice(["criar"] * 4 + ["mover"] * 3 + ["mudar", "apagar", "vincular"]), copy.deepcopy(_estado(g))
        try:
            if not _uma_acao(g, r, op, vigas):
                continue
            feitas.append(op)
        except cm.ComandoRecusado as erro:
            feitas.append(f"{op}, recusada: {erro}")
            if _estado(g) != antes:
                return feitas, "a ação recusada mudou o modelo"
            continue
        bons = {x.id for x in antes[0] if not x.problema}
        if op in ("criar", "mudar", "vincular") and any(x.id in bons and x.problema and not x.mestre for x in g.e.ligacoes_metalicas):
            return feitas, "a ação aceita tirou as peças de um joelho que estava bom"
        ids = [i for x in g.e.ligacoes_metalicas for i in x.criadas.values()]
        if len(ids) != len(set(ids)):
            return feitas, "uma peça é de duas ligações"
        if any(bool(x.problema) == bool(x.criadas) for x in g.e.ligacoes_metalicas):
            return feitas, "ligação sem peças e sem motivo, ou com os dois"
        if lgm.refazer(g.e, [g.C2.id]) is not None:
            return feitas, "refazer logo depois ainda muda o modelo"
    return feitas, ""


if __name__ == "__main__":
    conta = Counter()
    for n in range(int(sys.argv[1]), int(sys.argv[2]) + 1):
        acoes, defeito = sortear(n)
        conta.update(a.split(",")[0] + (" (recusada)" if "," in a else "") for a in acoes)
        if defeito:
            conta["DEFEITO"] += 1
            print(n, defeito, acoes)
    print(dict(conta))
