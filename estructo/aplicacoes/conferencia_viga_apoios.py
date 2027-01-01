"""V.8c: as pontas das barras nos apoios, na conferência da viga (`conferencia_viga`). NBR 6118:2023 com a Emenda 1:2026.

- Apoio extremo (18.3.2.4 b e d, 18.3.2.4.1): embaixo, a força Fsd/fyd que o detalhe do cálculo ancorou; em cima, o As do negativo
  do apoio. Cada barra que passa a face ancora A·L/(α·ℓb) (9.4.2.5), L = trecho reto além da face mais a perna, α = 0,7 com o
  gancho e 1,0 sem ele. Não ancora com o trecho reto menor que r + 5,5φ ou 6 cm, nem com L < ℓb,mín. A perna menor que a de
  9.4.2.3 não é gancho. Os grampos horizontais somam pelas pernas.
- Positivo que chega aos apoios (18.3.2.4 a e c): 1/3 do As do vão, ou 1/4 com o negativo do apoio maior que metade do momento do
  vão, nas barras que passam a face 10φ (apoio interno) ou r + 5,5φ e 6 cm (extremo).

O pedido nunca passa do que o próprio detalhe do cálculo tem, medido do mesmo jeito (D-4550). Só aparece linha no que falta."""
from __future__ import annotations

from types import SimpleNamespace

from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import conferencia_viga_ferros as vf
from estructo.aplicacoes.conferencia_armadura import LinhaConferencia, _area, _arranjo

FOLGA = 0.005               # m, acerto de desenho


def _extremos(ent, ini: float, fim: float) -> dict:
    """{lado: apoio} das pontas da viga que estão sobre apoio; a outra é a ponta livre de um balanço."""
    apoios = sorted(ent.apoios, key=lambda a: a.s0)
    saida = {}
    if apoios and apoios[0].s0 <= ini + 1e-6:
        saida["esq"] = apoios[0]
    if apoios and apoios[-1].s1 >= fim - 1e-6:
        saida["dir"] = apoios[-1]
    return saida


def exigencias(ex: dict, res, arm, calculo) -> dict:
    """{"apoios", "positivos", "livres", "fyk"}; `calculo`: os ferros da armação do cálculo."""
    from estructo.vigas import armacao as am
    from estructo.vigas.dimensionamento import extremo
    ent, pv, env = res.entrada, res.parametros, res.envoltoria
    extremos = _extremos(ent, *ex["pontas"])
    saida = {"fyk": float(pv.fyk), "livres": [lado for lado in ("esq", "dir") if lado not in extremos], "apoios": [], "positivos": []}
    com_fyk = {**ex, "fyk": saida["fyk"]}
    for lado, ap in extremos.items():
        x = ap.s0 if lado == "dir" else ap.s1
        dentro = x - 1e-3 if lado == "dir" else x + 1e-3
        torcao = cv._delta_torcao(res, SimpleNamespace(rotulo=f"Apoio {ap.nome}"))
        ancorar = max((a.as_calc for a in arm.ancoragens if a.rotulo.endswith(f"(inferior) em {ap.nome}")), default=0.0)
        negativo = [sec["req"] for sec in ex["secoes"] if sec["face"] == am.SUPERIOR and sec["rotulo"] == f"Apoio {ap.nome}"]
        a, b = sorted((x, ex["pontas"][lado == "dir"]))
        negativo += [p[1] for p in ex["envoltoria"][am.SUPERIOR] if a <= p[0] <= b]
        item = {"nome": ap.nome, "lado": lado, "x": float(x), "perna_max": ent.secao(dentro)[1] - 2.0 * pv.cobrimento, "req": {}}
        for face, req in ((am.INFERIOR, ancorar + torcao if ancorar else 0.0), (am.SUPERIOR, max(negativo, default=0.0))):
            req = min(req, _ancorada(com_fyk, calculo, item, face)[0])
            if req > 1e-4:
                item["req"][face] = round(float(req), 4)
        saida["apoios"].append(item)
    for v in ent.vaos:
        sf = next((sf for sf in res.flexao if sf.rotulo == f"Vão {v.indice}" and sf.resultado is not None and sf.resultado.positivo), None)
        if v.balanco or sf is None:
            continue
        for lado, ap in (("esq", v.apoio_esq), ("dir", v.apoio_dir)):
            if ap is None:
                continue
            negativo = max(0.0, -extremo(env.x, env.m_min, ap.s0, ap.s1, maior=False)[1])
            item = {"vao": v.indice, "nome": ap.nome, "lado": lado, "x": float(ap.s0 if lado == "dir" else ap.s1),
                    "extremo": extremos.get(lado) is ap}
            req = sf.resultado.as_adotada / (4.0 if negativo > 0.5 * sf.md else 3.0)
            req = min(req, _que_chega(com_fyk, calculo, item)[0])
            if req > 1e-4:
                saida["positivos"].append({**item, "req": round(float(req), 4)})
    return saida


def _reto_minimo(ex: dict, bitola: float) -> float:
    """m: o maior entre r + 5,5φ e 6 cm (18.3.2.4.1)."""
    from estructo.vigas import armacao as am
    return max((am.pino(bitola, ex["fyk"]) / 2.0 + 5.5) * bitola / 1000.0, 0.06)


def _alem_e_dentro(x0: float, x1: float, item: dict) -> tuple[float, float]:
    """(m além da face do apoio, m para dentro do vão)."""
    return (x1 - item["x"], item["x"] - x0) if item["lado"] == "dir" else (item["x"] - x0, x1 - item["x"])


def _ancorada(ex: dict, doc, item: dict, face: str) -> tuple[float, list]:
    """(cm² ancorados além da face do apoio extremo, as barras e os grampos que ancoram ou, sem nenhum, os que passam por ela)."""
    from estructo.vigas import armacao as am
    ferros, soma, passam, ancoram = vf.do_desenho(doc), 0.0, [], []
    for _i, f, x0, x1, lb in cv._barras(ferros, ex, face):
        alem, dentro = _alem_e_dentro(x0, x1, item)
        if alem <= FOLGA or dentro <= FOLGA:
            continue
        passam.append(f)
        phi, perna = f.bitola / 1000.0, vf.perna(f, item["lado"], face)
        gancho = perna >= (9.0 + am.pino(f.bitola, ex["fyk"]) / 2.0) * phi - FOLGA            # 8φ retos depois da curva (9.4.2.3)
        total = alem + (min(perna, item["perna_max"]) if gancho else 0.0)
        if alem < _reto_minimo(ex, f.bitola) - FOLGA or total < max(0.3 * lb, 10.0 * phi, 0.10) - FOLGA:
            continue
        ancoram.append(f)
        soma += _area([f]) * min(1.0, total / ((0.7 if gancho else 1.0) * lb), dentro / lb)
    ids = ferros.especiais(ex)[1]
    for i, f in ferros.lista:
        if i not in ids or cv._face(f, ferros.topo) != face:
            continue
        # a curva fica no apoio; a perna que entra no vão é que ancora (D-409)
        pernas, curva = f.pontos[0][0], f.pontos[1][0]
        alem, dentro = _alem_e_dentro(min(pernas, curva), max(pernas, curva), item)
        if (curva > pernas) is (item["lado"] == "dir") and alem > FOLGA and dentro > FOLGA:
            ancoram.append(f)
            soma += 2.0 * _area([f]) * min(1.0, dentro / (ex["lb_phi"][face] * f.bitola))
    return soma, ancoram or passam


def _que_chega(ex: dict, doc, item: dict) -> tuple[float, list]:
    """(cm² do positivo do vão que passam a face do apoio, as barras)."""
    soma, passam = 0.0, []
    for _i, f, x0, x1, lb in cv._barras(doc, ex, "inferior"):
        alem, dentro = _alem_e_dentro(x0, x1, item)
        minimo = _reto_minimo(ex, f.bitola) if item["extremo"] else 10.0 * f.bitola / 1000.0
        if alem >= minimo - FOLGA and dentro > FOLGA:
            soma += _area([f]) * min(1.0, dentro / lb)
            passam.append(f)
    return soma, passam


def linhas(doc, ex: dict) -> list[LinhaConferencia]:
    saida, ruins = [], set()
    for item in ex.get("apoios") or ():
        for face, req in item["req"].items():
            tem, barras = _ancorada(ex, doc, item, face)
            if cv.falta_ao_longo((0.0, tem, req)):
                ruins.add((item["nome"], item["lado"], face))
                saida.append(LinhaConferencia(f"ancoragem_{face}_{item['lado']}", f"Ancoragem em {item['nome']}, {cv.NOME_FACE[face]}",
                                              _arranjo(barras), tem, req, "gancho e trecho reto além da face do apoio"))
    for item in ex.get("positivos") or ():
        tem, barras = _que_chega(ex, doc, item)
        repete = item["extremo"] and (item["nome"], item["lado"], "inferior") in ruins
        if cv.falta_ao_longo((0.0, tem, item["req"])) and not repete:
            saida.append(LinhaConferencia(f"positivo_{item['vao']}_{item['lado']}",
                                          f"Positivo do vão {item['vao']} que chega a {item['nome']}, embaixo", _arranjo(barras), tem,
                                          item["req"], "parte do positivo do vão que vai até o apoio"))
    return saida
