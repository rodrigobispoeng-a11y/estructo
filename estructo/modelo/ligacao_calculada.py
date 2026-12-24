"""PRE.6c (ADR-0022, 2): a calculadora da ligação viga-pilar (`concreto.ligacao_viga_pilar`) no modelo. Sem Qt.

A ponta da viga guarda, em `Viga.articulacoes`, o fator f e os dados de que ele saiu (`ligacoes_pre_moldadas.CALCULADA`). O programa
não refaz o fator sozinho: quando a seção, o vão, o concreto ou a armadura mudam, a Central avisa que ele ficou velho. O fator
digitado, ou o padrão do edifício, sai na Central como não justificado pela NBR 9062, com o αR que lhe corresponde.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

from estructo.concreto import ligacao_viga_pilar as lvp
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo.comandos import ComandoRecusado, Diferenca, alterar, localizar
from estructo.modelo.pre_moldado import cobrimento_da_peca, e_pre_moldado, fck_final_da_peca

SEM_JUSTIFICATIVA, NAO_VERIFICADA = "PRE-18", "PRE-19"
FOLGA_DO_FATOR = 0.02                    # diferença de f que ainda é a mesma ligação
FOLGA_DA_AREA = 0.01                     # fração da armadura
ESTRIBO = 0.010                          # m, entre o cobrimento e as barras de cima, enquanto não há detalhe
LADOS = {"inicio": "início", "fim": "fim"}


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _vizinha(a: dict, ligacoes) -> dict | None:
    """A ligação da outra ponta da mesma peça."""
    if a["lado"] == "inicio":
        return min((x for x in ligacoes if x["lado"] == "fim" and x["s"] > a["s"]), key=lambda x: x["s"], default=None)
    return max((x for x in ligacoes if x["lado"] == "inicio" and x["s"] < a["s"]), key=lambda x: x["s"], default=None)


def _giro(a: dict) -> float:
    """m, abscissa do centro de giro: onde a peça assenta; sem consolo nem topo de pilar conhecidos, a face."""
    return a["face"] if a.get(lig.GIRO) is None else a[lig.GIRO]


def _distancias(a: dict, ligacoes) -> tuple[float, float, float] | None:
    """(vão até o apoio seguinte, Lef, La) da ligação; None sem outro apoio (balanço). O vão é o da mola no pórtico. Na peça contínua
    sobre um apoio do meio, os dois vão até ele (D-2924)."""
    if a.get(lig.NO_MEIO) is not None:
        s = giro = a[lig.NO_MEIO]
    elif (outra := _vizinha(a, ligacoes)) is not None:
        s, giro = outra["s"], _giro(outra)
    else:
        return None
    sentido = 1.0 if a["lado"] == "inicio" else -1.0
    return abs(s - a["s"]), abs(giro - _giro(a)), max(0.0, sentido * (_giro(a) - a["face"]))


def _com_geometria(d: lvp.DadosLigacao, distancias, secao, fck: float) -> lvp.DadosLigacao:
    dims = dict(secao.dimensoes)
    vao, lef, la = distancias
    return replace(d, b=dims.get("bw", dims.get("b", d.b)), h=dims.get("h", d.h), inercia=secao.iy, fck=fck, vao=vao, lef=lef, la=la)


def fator_velho(a: dict, ligacoes, secao, vao: float, fck: float) -> str:
    """O que dizer quando a ligação `a`, refeita com a seção e o `vao` da mola no pórtico, dá outro fator; vazio quando ele ainda vale."""
    distancias = _distancias(a, ligacoes)
    if distancias is None:
        return ""
    distancias = (vao, *distancias[1:])
    try:
        novo = lvp.calcular(_com_geometria(lvp.de_dicionario(a[lig.CALCULADA]), distancias, secao, fck)).fator
    except (ValueError, TypeError) as erro:
        return f"os dados guardados da ligação em s = {_n(a['s'])} m não servem ({erro}); refaça-a na calculadora"
    if abs(novo - a["flexao"]) <= FOLGA_DO_FATOR:
        return ""
    return (f"o fator da ligação em s = {_n(a['s'])} m ({LADOS[a['lado']]}) ficou velho: está {_n(a['flexao'])} e, com a seção e o vão "
            f"de agora, dá {_n(novo)}; refaça-a na calculadora da ligação (PRE.6c)")


@dataclass(frozen=True)
class PontaDaViga:
    """Uma ponta de peça no modelo, pronta para a calculadora."""
    viga_id: str
    viga: str
    pilar: str
    s: float
    lado: str
    fator: float                         # o que a análise usa hoje
    dados: lvp.DadosLigacao
    sem_a_laje: bool = False             # há laje no pavimento e a inércia ainda é a do retângulo


def na_ponta(edificio, viga_id: str, ponto, criterios=(), snapshot=None, barras=()) -> PontaDaViga:
    """A ligação da viga pré-moldada mais perto do `ponto` clicado. `snapshot`: a última grelha do pavimento, de onde sai a mesa da
    laje na peça retangular sem capa dada; `barras`: a armação já detalhada da viga."""
    from estructo.analitico import secao_peca
    from estructo.modelo import pecas_pre_moldadas as pecas
    from estructo.modelo.articulacao_trecho import abscissa
    from estructo.modelo.elementos import trecho_em, trechos_ao_longo
    pav_id, viga = _viga(edificio, viga_id)
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    leituras = pecas.leituras(edificio, pav)
    ocorrencia = min(i for *_r, indices in leituras for i in indices)
    vista = next(v for v, _p, _t, indices in leituras if ocorrencia in indices)
    lida = next(v for p in vista.pavimentos if p.id == pav_id for v in p.vigas if v.id == viga_id)
    ligacoes = lig.ligacoes(edificio, pav_id, ocorrencia, criterios).get(viga_id, [])
    no_pilar = [a for a in ligacoes if a[lig.PILAR_DO_APOIO]]
    if not no_pilar:
        raise ComandoRecusado(f"{viga.nome}: nenhuma ponta da peça se liga a um pilar")
    s = abscissa(viga.pontos, ponto)
    a = min(no_pilar, key=lambda x: abs(x["face"] - s))
    distancias = _distancias(a, ligacoes)
    if distancias is None:
        raise ComandoRecusado(f"{viga.nome}: o balanço no {a[lig.PILAR_DO_APOIO]} não tem a ligação da calculadora, que é de vão entre "
                              "apoios. Clique do outro lado do pilar")
    b, h, _dfs = trecho_em(trechos_ao_longo(lida), a["face"])
    fck = fck_final_da_peca(edificio, viga, "Viga")
    achada = secao_peca.secao(edificio, pav, lida, b, h, criterios=criterios)
    secao = achada[0] if achada else _secao_da_grelha(snapshot, viga_id, a, b, h)
    if a.get(lig.CALCULADA):
        d = lvp.de_dicionario(a[lig.CALCULADA])
    else:
        d = replace(lvp.DadosLigacao(), **_armadura(barras, a["face"]))
        d = replace(d, d_linha=round(cobrimento_da_peca(edificio, "viga") / 1000 + ESTRIBO + d.phi_dentro / 2000, 4))
    if secao is not None:
        d = _com_geometria(d, distancias, secao, fck)
    else:
        vao, lef, la = distancias
        d = replace(d, b=b, h=h, inercia=0.0, fck=fck, vao=vao, lef=lef, la=la)
    return PontaDaViga(viga_id, viga.nome, a[lig.PILAR_DO_APOIO], a["s"], a["lado"], a["flexao"], replace(d, nome=viga.nome),
                       secao is None and bool(pav.lajes))


def _viga(edificio, viga_id: str) -> tuple:
    tipo, pav_id, _i, viga = localizar(edificio, viga_id)
    if tipo != "Viga":
        raise ComandoRecusado(f"{getattr(viga, 'nome', viga_id)} não é uma viga")
    if not e_pre_moldado(edificio) or viga.moldada_no_local:
        raise ComandoRecusado(f"{viga.nome} não é pré-moldada: a ligação da NBR 9062 é da peça pré-moldada")
    if not lig.solidarizada(viga):
        raise ComandoRecusado(f"{viga.nome} não é solidarizada: a ligação é articulada. Dê a capa ou marque a viga como solidarizada")
    return pav_id, viga


def _secao_da_grelha(snapshot, viga_id: str, a: dict, b: float, h: float):
    if snapshot is None:
        return None
    barras = {x.id: x for x in snapshot.barras if x.origem and x.origem[0].elemento_id == viga_id and x.origem[0].intervalo}
    k = lig.barra_da_ponta([(i, *x.origem[0].intervalo) for i, x in barras.items()], a)
    secao = next((s for s in snapshot.secoes if k is not None and s.id == barras[k].secao_id), None)
    dims = dict(secao.dimensoes) if secao is not None else {}
    da_viga = abs(dims.get("bw", dims.get("b", -1.0)) - b) < 1e-6 and abs(dims.get("h", -1.0) - h) < 1e-6       # a viga não mudou depois da análise
    return secao if da_viga else None


def _de_cima(barras, s: float) -> dict[float, int]:
    """{φ: quantidade} das barras principais de cima que passam em s."""
    from estructo.vigas.armacao import PRINCIPAL, SUPERIOR
    saida: dict[float, int] = defaultdict(int)
    for x in barras:
        if x.face == SUPERIOR and x.papel == PRINCIPAL and x.s0 - 1e-6 <= s <= x.s1 + 1e-6:
            saida[x.phi] += x.qtd
    return dict(saida)


def _area(por_bitola: dict[float, int]) -> float:
    return sum(n * lvp.area_da_barra(phi) for phi, n in por_bitola.items())


def _armadura(barras, s: float) -> dict:
    """Os campos das barras da calculadora com a armação detalhada. Todas atravessam o pilar, até o usuário dizer o contrário; com
    três bitolas ou mais, as menores entram na segunda."""
    grupos = sorted(_de_cima(barras, s).items(), key=lambda x: (-x[1] * x[0] ** 2, -x[0]))
    if not grupos:
        return {}
    (phi, n), resto = grupos[0], dict(grupos[1:])
    campos = {"n_dentro": n, "phi_dentro": phi, "n_fora": 0}
    if resto:
        fino = min(resto)
        campos |= {"n_fora": math.floor(_area(resto) / lvp.area_da_barra(fino) + 1e-6), "phi_fora": fino}
    return campos


def aplicar(edificio, viga_id: str, s: float, lado: str, dados: dict) -> Diferenca:
    """Grava na ponta (s, lado) da viga o fator f calculado e os `dados` dele (`lvp.para_dicionario`). As outras restrições dadas na
    mesma ponta ficam; o fator dado à mão depois apaga os dados da ligação."""
    from estructo.modelo.articulacao_trecho import apoios_da_viga
    pav_id, viga = _viga(edificio, viga_id)
    if lado not in LADOS:
        raise ComandoRecusado(f"lado {lado!r}: use «inicio» ou «fim»")
    try:
        r = lvp.calcular(lvp.de_dicionario(dados))
    except (ValueError, TypeError) as erro:
        raise ComandoRecusado(f"{viga.nome}: {erro}") from erro
    apoios = apoios_da_viga(edificio, pav_id, viga)

    def apoio(x: float) -> float:
        return min(apoios, key=lambda y: abs(y - x))
    lista = [dict(a) for a in viga.articulacoes or [] if isinstance(a, dict)]
    perto = min((a for a in lista if a.get("lado", "inicio") == lado and abs(float(a.get("s", 0.0)) - s) <= lig.PERTO
                 and apoio(float(a.get("s", 0.0))) == apoio(s)),
                key=lambda a: abs(float(a.get("s", 0.0)) - s), default=None)
    if perto is None:
        perto = {}
        lista.append(perto)
    perto.update({"s": round(float(s), 6), "lado": lado, "flexao": round(r.fator, 4), lig.CALCULADA: lvp.para_dicionario(r.dados)})
    lista.sort(key=lambda a: (float(a.get("s", 0.0)), a.get("lado") != "fim"))
    return Diferenca(f"{viga.nome}: ligação {r.classe} no {LADOS[lado]} da peça em s = {_n(s)} m, f = {_n(r.fator)}", edificio.id,
                     alterados=alterar(edificio, viga_id, articulacoes=lista).alterados)


def _pode_engastar(viga, vertical: float) -> bool:
    if getattr(viga, "moldada_no_local", False) or not lig.solidarizada(viga):
        return False
    return bool(vertical > 0.0 or viga.capa_ligacao == lig.NA_MONTAGEM or viga.fixidez_inicio or viga.fixidez_fim
                or any(isinstance(a, dict) and a.get("flexao", 0.0) for a in viga.articulacoes or []))


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    """(código, mensagem): ligação com o pilar que transmite momento sem cálculo, ou calculada e não verificada."""
    from estructo.modelo import pecas_pre_moldadas as pecas
    if not e_pre_moldado(edificio):
        return []
    vertical = pecas._criterio("pre_moldados_engaste_vigas", edificio, criterios)
    sem_calculo: dict[tuple[str, str], dict[str, None]] = defaultdict(dict)
    saida: dict[tuple[str, str], None] = {}
    for pav in edificio.pavimentos:
        if not any(_pode_engastar(v, vertical) for v in pav.vigas):
            continue
        vigas = {v.id: v for v in pav.vigas}
        for *_r, indices in pecas.leituras(edificio, pav):
            for viga_id, ligacoes in lig.ligacoes(edificio, pav.id, min(indices), criterios).items():
                viga = vigas[viga_id]
                fck = fck_final_da_peca(edificio, viga, "Viga")
                for a in ligacoes:
                    distancias = _distancias(a, ligacoes)
                    if not a[lig.PILAR_DO_APOIO] or a["flexao"] <= 0.0 or distancias is None:      # o balanço só fica de pé engastado
                        continue
                    onde = f"{viga.nome} no {a[lig.PILAR_DO_APOIO]} ({pav.nome})"
                    if a.get(lig.CALCULADA):
                        saida |= dict.fromkeys((NAO_VERIFICADA, f"{onde}: {m}") for m in _pendencias(a[lig.CALCULADA]))
                    else:
                        alfa = _n(lvp.alfa_do_fator(a["flexao"], fck, distancias[1] / distancias[0]))
                        sem_calculo[(_n(a["flexao"]), alfa)][onde] = None
    for (f, alfa), onde in sem_calculo.items():
        saida[(SEM_JUSTIFICATIVA, f"ligação com fator f = {f} (αR = {alfa}) não justificada pela NBR 9062: calcule-a em «Ligação "
               f"pré-moldada», no Modelo, ou articule a ponta. São {len(onde)}: {_resumo(list(onde))}.")] = None
    return list(saida)


def _resumo(nomes: list[str], ate: int = 6) -> str:
    return ", ".join(nomes[:ate]) + (f" e mais {len(nomes) - ate}" if len(nomes) > ate else "")


def _pendencias(dados: dict) -> list[str]:
    try:
        r = lvp.calcular(lvp.de_dicionario(dados))
    except (ValueError, TypeError) as erro:
        return [f"os dados guardados da ligação não servem ({erro})."]
    if r.classe == lvp.ARTICULADA:
        return []
    saida = []
    if not r.armadura_ok:
        saida.append("menos de 50 % da armadura de cima da ligação atravessa o pilar (NBR 9062, 5.1.2.9 h).")
    if not r.verificada:
        saida.append(f"ligação {r.classe} sem o momento de engaste perfeito; a NBR 9062 pede a comparação com o momento limite (5.1.2.8 e 5.1.2.9).")
    elif not r.momento_ok:
        saida.append(f"ligação {r.classe} não atende: o momento de engaste perfeito passa do limite em {_n(100 * (r.momento / r.limite_momento - 1), 0)} % "
                     "(NBR 9062, 5.1.2.8 e 5.1.2.9). Aumente a armadura de cima ou articule a ponta.")
    return saida


def conferir_armadura(ligacoes, entrada, dimensionamento, barras) -> tuple[str, ...]:
    """A armadura de cima com que cada ligação com pilar foi calculada contra a que o cálculo da viga pede e a que o detalhe põe na
    face do pilar. `ligacoes`: as da viga (`ligacoes_pre_moldadas.ligacoes`)."""
    saida = []
    for a in ligacoes:
        pilar = a[lig.PILAR_DO_APOIO]
        if not pilar or a["flexao"] <= 0.0:
            continue
        detalhada = _area(_de_cima(barras, a["face"] / (math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0)))
        if not a.get(lig.CALCULADA):
            if detalhada <= 0.0:
                saida.append(f"o fator da ligação no {pilar} pede barras de cima atravessando o pilar, e o detalhe não tem nenhuma.")
            continue
        d = lvp.de_dicionario(a[lig.CALCULADA])
        usada = _area({d.phi_dentro: d.n_dentro}) + (_area({d.phi_fora: d.n_fora}) if d.n_fora else 0.0)
        pedida = max((x.resultado.as_adotada for x in dimensionamento.flexao if x.rotulo == f"Apoio {pilar}"), default=0.0)
        if pedida > usada * (1 + FOLGA_DA_AREA):
            saida.append(f"a ligação no {pilar} foi calculada com {_n(usada)} cm² em cima e o cálculo da viga pede {_n(pedida)} cm²: "
                         "refaça-a na calculadora.")
        elif detalhada < usada * (1 - FOLGA_DA_AREA):
            saida.append(f"a ligação no {pilar} foi calculada com {_n(usada)} cm² em cima e o detalhe da viga tem {_n(detalhada)} cm²: "
                         "o fator f ficou maior que o real. Refaça-a na calculadora ou aumente a armadura.")
    return tuple(saida)
