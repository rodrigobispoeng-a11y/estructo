"""P.15d3a: armadura adotada × calculada da viga, pelos ferros do desenho (`conferencia_armadura`).

O detalhe da viga guarda, na criação, o As que o dimensionamento pediu em cada seção da flexão (vão e apoio), a armadura
comprimida das seções de armadura dupla e os estribos de cada faixa. Na elevação e nas barras rebatidas x é a posição ao longo
da viga, então a adotada de uma seção soma as barras da face que passam por ela no desenho.

- Cada barra conta pela fração de ℓb que tem além da seção (NBR 6118:2023, 9.4.2.4 e 9.4.2.5); a que vai até a ponta da viga,
  inteira. No vão, pelo lado mais curto.
- Traspasse: as duas peças somadas valem no máximo a maior delas, e menos quando o comprimento em comum é menor que ℓb.
- Apoio, negativo: cada lado do apoio com vão se confere em separado, e vale o menor: no degrau do topo as barras de um lado não
  servem ao outro. Armadura comprimida: nas duas faces do apoio, como `armacao.area_de_baixo_no_ponto` (D-2621).
- Estribos: em todo o trecho da faixa tem de haver um estribo do mesmo tipo com a taxa por ramo e o espaçamento máximo.

O gancho não é conferido. Viga inclinada fica sem a conferência (o desenho dela é girado)."""
from __future__ import annotations

import math

from estructo.aplicacoes.conferencia_armadura import LinhaConferencia, _area, _arranjo, arranjo_texto, area_barra_cm2
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf

FOLGA_PONTA = 0.02          # m: acerto de desenho na ponta da barra
TRASPASSE_LB = 2.5
NOME_FACE = {"inferior": "embaixo", "superior": "em cima"}
NOME_PAPEL = {"": "estribos", "externo": "estribos externos", "interno": "estribos internos"}


def _intervalo(f) -> tuple[float, float]:
    xs = [p[0] for p in f.pontos]
    return min(xs), max(xs)


def _face(f, topo: float) -> str | None:
    """A face pela posição da barra rebatida: acima da elevação ou abaixo dela."""
    y = sum(p[1] for p in f.pontos) / len(f.pontos)
    return "superior" if y > topo else "inferior" if y < 0.0 else None


def exigencias(doc, res, arm) -> dict | None:
    """`aplicacao["exigido"]` da viga recém-desenhada; None sem seções calculadas ou na viga inclinada."""
    from estructo.vigas import armacao as am
    ent, pv = res.entrada, res.parametros
    if abs(getattr(ent, "inclinacao", 0.0)) > 1e-9:
        return None
    # a barra começa no cobrimento da ponta: o Md da ponta da viga se confere ali (como `armacao.descobertos`)
    ini, fim = ent.s_inicio + pv.cobrimento, ent.s_fim - pv.cobrimento
    secoes = []
    for sf in res.flexao:
        r = getattr(sf, "resultado", None)
        if r is None:
            continue
        face, outra = (am.INFERIOR, am.SUPERIOR) if r.positivo else (am.SUPERIOR, am.INFERIOR)
        s = float(min(max(sf.s, ini), fim))
        lados = _lados_do_apoio(ent, sf.rotulo)
        secoes.append({"rotulo": sf.rotulo, "s": s, "face": face, "req": float(r.as_adotada + _delta_torcao(res, sf)),
                       "lados": [lado for lado, _x in lados], "degrau": _degrau_no_apoio(ent, lados, s)})
        comp = max(r.as_comp, sf.as_comp_vao or 0.0)                       # a maior das duas, como D-2621
        if r.armadura_dupla and comp > 0:
            secoes.append({"rotulo": f"{sf.rotulo}, comprimida", "s": s, "face": outra, "req": float(comp),
                           "faces_apoio": [float(x) for _lado, x in lados]})
    if not secoes:
        return None
    estribos, outros = {}, []
    livres = list(arm.barras)
    faixas = [e for e in arm.estribos if not e.suspensao]
    for id_, f in rf._ferros(doc):
        x0, x1 = _intervalo(f)
        if f.faixa is None:
            b = next((b for b in livres if arm.marca(b) == f.marca and b.qtd == f.quantidade
                      and abs(b.s0 - x0) + abs(b.s1 - x1) < 2e-3), None)
            if b is not None and b.face in NOME_FACE:
                livres.remove(b)
                continue
        else:
            meio = (f.faixa[0][0] + f.faixa[1][0]) / 2
            e = next((e for e in faixas if arm.marca(e) == f.marca and abs((e.s0 + e.s1) / 2 - meio) < 2e-3
                      and e.qtd == fdz.quantidade_total(f)), None)
            ref = _referencia(res, e) if e is not None else {}
            if ref:
                faixas.remove(e)
                posicoes = max(1, math.ceil((e.s1 - e.s0) * 100 / e.s - 1e-6))
                estribos[id_] = {"rotulo": f"Vão {e.vao}", "s0": float(e.s0), "s1": float(e.s1), "papel": e.papel,
                                 "ramos": e.ramos, "por_posicao": max(1, round(e.qtd / posicoes)), **ref}
                continue
        outros.append(id_)
    lb_phi = {face: am.lb_cm(am.fck_das_barras(res.entrada, pv, face == am.SUPERIOR), 10.0, pv.fyk, face == am.INFERIOR, pv.crit) / 1000.0
              for face in NOME_FACE}                                                                               # m/mm
    return {"secoes": secoes, "estribos": estribos, "outros": outros, "lb_phi": lb_phi,
            "pontas": [float(ini), float(fim)]}


def _lados_do_apoio(ent, rotulo: str) -> list[tuple[str, float]]:
    """[(lado com vão, face do apoio daquele lado)] do apoio do rótulo; vazio no vão."""
    if not rotulo.startswith("Apoio"):
        return []
    saida = []
    for lado, do_vao, face in (("esq", "apoio_dir", "s0"), ("dir", "apoio_esq", "s1")):
        ap = next((a for v in ent.vaos if (a := getattr(v, do_vao)) is not None and f"Apoio {a.nome}" == rotulo), None)
        if ap is not None:
            saida.append((lado, getattr(ap, face)))
    return saida


def _degrau_no_apoio(ent, lados: list, s: float) -> bool:
    """O topo da viga muda de nível no apoio: as barras de cima param nele de cada lado, sem traspasse (D-798)."""
    from estructo.vigas.armacao import DEGRAU_MINIMO
    xs = [x for _lado, x in lados] + [s]
    return bool(lados) and any(min(xs) - 0.05 <= g[0] <= max(xs) + 0.05 and abs(g[2] - g[1]) >= DEGRAU_MINIMO - 1e-9
                               for g in ent.degraus)


def _delta_torcao(res, sf) -> float:
    """ΔAsl (cm²) que a torção soma à flexão da face (17.5.1.6 b, D-408); no apoio, o maior dos vãos vizinhos, como
    `armacao.armar_viga`."""
    from estructo.vigas.armacao import ParametrosArmacao
    vaos = res.entrada.vaos
    if sf.rotulo.startswith("Apoio"):
        perto = [v for v in vaos for a in (v.apoio_esq, v.apoio_dir) if a is not None and f"Apoio {a.nome}" == sf.rotulo]
    else:
        perto = [v for v in vaos if v.s0 - 1e-6 <= sf.s <= v.s1 + 1e-6][:1]
    trechos = [t for t in res.cortante if t.vao in {v.indice for v in perto}]
    return max([0.0] + [t.torcao.asl_face(True) for t in trechos
                        if t.torcao is not None and t.tsd >= ParametrosArmacao().tsd_ruido])


def _referencia(res, e) -> dict:
    from estructo.aplicacoes.viga_desenho import _referencia_estribo
    return _referencia_estribo(res, e)


def _barras(doc, ex: dict, face: str) -> list:
    """[(id, ferro, x0, x1, ℓb)] das barras longitudinais desenhadas na face."""
    topo = float((doc.aplicacao or {}).get("elevacao_topo") or 0.0)
    return [(id_, f, *_intervalo(f), ex["lb_phi"][face] * f.bitola) for id_, f in rf._ferros(doc)
            if id_ not in ex["outros"] and id_ not in ex["estribos"] and f.faixa is None and f.tipo != "estribo"
            and _face(f, topo) == face]


def _parcelas(ex: dict, barras: list, s: float, lado: str | None = None, emendas: bool = True) -> list[tuple]:
    """[(ferro, cm² que trabalham na seção)]. A fração de cada barra é a ancoragem reta além da seção sobre ℓb, no máximo 1
    (9.4.2.5), para o lado pedido ou, sem lado, para o mais curto dos dois. A barra que vai até a ponta da viga ancora no gancho:
    inteira.

    Traspasse: uma peça termina e a outra começa, com até `TRASPASSE_LB` ℓb em comum (ℓ0t = 2·ℓb com todas emendadas,
    9.5.2.2.1). Cada peça entra num par só, de preferência com outra igual. O par passa pela seção a força que cada peça ancora
    dos dois lados dela, no máximo a da peça maior."""
    ini, fim = ex["pontas"]
    pecas = []
    for _i, f, x0, x1, lb in barras:
        if not x0 - FOLGA_PONTA <= s <= x1 + FOLGA_PONTA:
            continue
        esq = 1.0 if x0 <= ini + FOLGA_PONTA else min(1.0, max(0.0, (s - x0) / lb))
        dir_ = 1.0 if x1 >= fim - FOLGA_PONTA else min(1.0, max(0.0, (x1 - s) / lb))
        dois = _area([f]) * min(esq, dir_)
        pecas.append((f, x0, x1, lb, _area([f]) * {"esq": esq, "dir": dir_}[lado] if lado else dois, dois))
    pares = []
    for i, (f, x0, x1, lb, _v, _d) in enumerate(pecas):
        for j, (g, y0, y1, lg, _w, _e) in enumerate(pecas):
            if emendas and x0 + 1e-6 < y0 and x1 + 1e-6 < y1 and x1 - y0 <= TRASPASSE_LB * max(lb, lg):
                pares.append((f.bitola != g.bitola, f.quantidade != g.quantidade, x1 - y0, i, j))
    saida, usadas = [], set()
    for *_ordem, i, j in sorted(pares):
        if {i, j} & usadas:
            continue
        usadas |= {i, j}
        maior = max((pecas[i][0], pecas[j][0]), key=lambda f: _area([f]))
        saida.append((maior, min(_area([maior]), pecas[i][5] + pecas[j][5])))
    saida += [(p[0], p[4]) for k, p in enumerate(pecas) if k not in usadas]
    return [(f, a) for f, a in saida if a > 1e-3 * _area([f])]


def _linha_da_secao(doc, ex: dict, i: int, sec: dict) -> LinhaConferencia:
    s, barras = sec["s"], _barras(doc, ex, sec["face"])
    nome = f"{sec['rotulo']}, {NOME_FACE[sec['face']]}"
    if sec.get("faces_apoio"):                    # comprimida no apoio: nas duas faces dele
        opcoes = [_parcelas(ex, barras, x) for x in sec["faces_apoio"]]
    elif sec.get("lados"):
        # no apoio extremo não há barra do outro lado para emendar
        emendas = len(sec["lados"]) == 2 and not sec.get("degrau")
        opcoes = [_parcelas(ex, barras, s, lado, emendas) for lado in sec["lados"]]
    else:
        opcoes = [_parcelas(ex, barras, s)]

    def area(partes):
        return sum(a for _f, a in partes)
    pior = min(opcoes, key=area)
    return LinhaConferencia(f"secao{i}", nome, _arranjo([f for f, _a in pior]), area(pior), sec["req"])


def _linha_dos_estribos(por_id: dict, ex: dict, id_: str, e: dict) -> LinhaConferencia:
    """O ponto do trecho com a menor taxa em relação ao pedido, por ramo. Valem as faixas do cálculo com o mesmo papel e
    ramos que bastem, e as cópias delas (mesma marca)."""
    varios = sum(o["rotulo"] == e["rotulo"] and o["papel"] == e["papel"] for o in ex["estribos"].values()) > 1
    trecho = f" de {e['s0']:.2f} a {e['s1']:.2f} m".replace(".", ",") if varios else ""
    nome = f"{e['rotulo']}, {NOME_PAPEL.get(e['papel'], e['papel'])}{trecho} (cm²/m por ramo)"
    vazio = 100 * max(e["por_ramo"], area_barra_cm2(e.get("bitola", 0.0)) / e["s_max"])        # sem estribo nenhum
    por_marca = {por_id[i].marca: o for i, o in ex["estribos"].items() if i in por_id}
    faixas, eixo = [], ex.get("eixo", 0)          # no pilar (`conferencia_pilar`) a faixa corre em y
    for i, f in por_id.items():
        o = ex["estribos"].get(i) or (por_marca.get(f.marca) if i not in ex["outros"] else None)
        if f.faixa is None or o is None or o["papel"] != e["papel"] or o["ramos"] < e["ramos"]:
            continue
        s, area = float(f.faixa[2]), area_barra_cm2(f.bitola)
        x0, x1 = sorted((f.faixa[0][eixo], f.faixa[1][eixo]))
        n = fdz.quantidade_total(f) / o["por_posicao"]
        taxa = area / (100 * s)
        if x1 - x0 > s:                           # menos estribos que o espaçamento diz
            # a faixa do pilar fecha com um espaço a mais que os estribos (o das pontas)
            taxa = min(taxa, area * (n + e.get("espaco_da_ponta", 0)) / (100 * (x1 - x0)))
        req = area / e["s_max"]
        if f.bitola < e.get("phi_min", 0.0):          # bitola que o cálculo recusou: não serve em espaçamento nenhum
            req = area_barra_cm2(e["phi_min"]) / min(e["s_max"], 100 * s)
        req = max(e["por_ramo"], req)
        faixas.append((x0 - s / 2 - 1e-6, x1 + s / 2 + 1e-6, taxa, req, f, i == id_))
    cortes = sorted({e["s0"], e["s1"]} | {x for fx in faixas for x in fx[:2] if e["s0"] < x < e["s1"]})
    pior = None
    for a, b in zip(cortes, cortes[1:]):
        meio = (a + b) / 2
        melhor = max((fx for fx in faixas if fx[0] <= meio <= fx[1]), key=lambda fx: (fx[2] / fx[3], fx[5]), default=None)
        if melhor is None:
            return LinhaConferencia(id_, nome, "— trecho sem estribos", 0.0, vazio)
        if pior is None or melhor[2] / melhor[3] < pior[2] / pior[3]:
            pior = melhor
    if pior is None:
        return LinhaConferencia(id_, nome, "— sem barras", 0.0, vazio)
    _a, _b, taxa, req, f, _dele = pior
    return LinhaConferencia(id_, nome, arranjo_texto(fdz.quantidade_total(f), f.bitola, float(f.faixa[2])), 100 * taxa,
                            100 * req)


def conferir(doc, ex: dict) -> list[LinhaConferencia]:
    """As seções da flexão ao longo da viga e, depois, as faixas de estribos."""
    por_id = dict(rf._ferros(doc))
    return ([_linha_da_secao(doc, ex, i, sec) for i, sec in enumerate(ex["secoes"])]
            + [_linha_dos_estribos(por_id, ex, id_, e) for id_, e in ex["estribos"].items()])
