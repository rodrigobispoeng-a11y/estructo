"""P.6d4: roda o CalcPunc ORIGINAL (o app, repositório rodrigobispoeng-a11y/calcpunc) nos casos do comparativo.

Uso (pelo `tools/puncao/comparativo_calcpunc.py`, num processo à parte, para os módulos do app não se misturarem com
os do Estructo): python -I tools/puncao/rodar_calcpunc.py <pasta do calcpunc> < casos.json > saida.json

Cada caso é um pilar digitado como no app (`pilar`: mudanças sobre `projeto.novo_pilar`; `criterios`: campos de
`parametros.Criterios`), calculado por `projeto.calcular_pilar`, ou uma `entrada` pronta (a que o modelo do Estructo
gerou), calculada por `calculo.calcular`. Saída por caso: a entrada que o app montou, o resultado, o memorial em texto
(`relatorio_texto.relatorio`), o detalhamento (`detalhamento.detalhar`) e o DXF do app (`exportar_dxf.dxf_bytes` do
`detalhamento.desenho`, escala 1:25, sem contornos: o botão «DXF do pilar» da página Detalhamento). Só lê o app.
Só biblioteca padrão e o app.
"""
import copy
import dataclasses
import json
import sys

sys.path.insert(0, sys.argv[1])

import calculo as calc            # noqa: E402  (módulos do app)
import detalhamento as dt         # noqa: E402
import exportar_dxf as ex         # noqa: E402
import geometria as geo           # noqa: E402
import parametros as pm           # noqa: E402
import projeto as pj              # noqa: E402
import relatorio_texto as rl      # noqa: E402

ESCALA = 25


def para_json(v):
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: para_json(getattr(v, f.name)) for f in dataclasses.fields(v)}
    if isinstance(v, (frozenset, set)):
        return sorted(para_json(x) for x in v)
    if isinstance(v, (list, tuple)):
        return [para_json(x) for x in v]
    if isinstance(v, dict):
        return {str(k): para_json(x) for k, x in v.items()}
    return v


def _mesclar(base: dict, mudancas: dict) -> dict:
    for k, v in mudancas.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mesclar(base[k], v)
        else:
            base[k] = v
    return base


def criterios(d: dict) -> pm.Criterios:
    campos = {f.name: f for f in dataclasses.fields(pm.Criterios)}
    k = {}
    for nome, v in d.items():
        if nome not in campos:
            raise SystemExit(f"critério {nome!r} não existe no CalcPunc")
        k[nome] = tuple(v) if isinstance(v, list) else v
    return pm.Criterios(**k)


def _so_do_app(cls, d: dict) -> dict:
    """Os campos que o app conhece; um campo a mais (do Estructo) só passa se vier vazio."""
    nomes = {f.name for f in dataclasses.fields(cls)}
    extra = {k: v for k, v in d.items() if k not in nomes}
    if any(v not in (None, "", [], {}) for v in extra.values()):
        raise SystemExit(f"{cls.__name__}: campos que o CalcPunc não tem: {sorted(extra)}")
    return {k: v for k, v in d.items() if k in nomes}


def entrada(d: dict) -> calc.Entrada:
    barras = lambda b: None if b is None else calc.Barras(**b)            # noqa: E731
    laje = dict(_so_do_app(calc.Laje, d["laje"]))
    laje["neg_x"] = [calc.Barras(**b) for b in laje.get("neg_x", [])]
    laje["neg_y"] = [calc.Barras(**b) for b in laje.get("neg_y", [])]
    laje["pos_x"], laje["pos_y"] = barras(laje.get("pos_x")), barras(laje.get("pos_y"))
    k = _so_do_app(calc.Entrada, d)
    k.update(pilar=calc.Pilar(**_so_do_app(calc.Pilar, d["pilar"])), laje=calc.Laje(**laje),
             carregamentos=[calc.Carregamento(**c) for c in d["carregamentos"]],
             armadura=calc.ArmaduraPuncao(**d["armadura"]), furos=[geo.Furo(**f) for f in d["furos"]],
             criterios=criterios(d["criterios"]), faces_viga=frozenset(d.get("faces_viga", ())))
    return calc.Entrada(**k)


def rodar(caso: dict) -> dict:
    if "entrada" in caso:
        res = calc.calcular(entrada(caso["entrada"]))
    else:
        p = _mesclar(pj.novo_pilar(caso.get("nome", "P1")), copy.deepcopy(caso["pilar"]))
        res, erro = pj.calcular_pilar(p, criterios(caso.get("criterios", {})))
        if res is None:
            raise SystemExit(f"{caso['id']}: o CalcPunc recusou o pilar: {erro}")
    det = dt.detalhar(res)
    resultado = para_json(res)
    resultado.pop("entrada")
    dxf = ex.dxf_bytes([dt.desenho(res, det, ESCALA, False)]).decode("utf-8")
    return {"entrada": para_json(res.entrada), "resultado": resultado, "relatorio": rl.relatorio(res),
            "detalhamento": para_json(det), "dxf": dxf}


if __name__ == "__main__":
    casos = json.load(sys.stdin)
    json.dump({c["id"]: rodar(c) for c in casos}, sys.stdout, ensure_ascii=False)
