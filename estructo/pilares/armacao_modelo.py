"""U.13b: armação de um pilar do modelo a partir do dimensionamento dos lances (`dimensionamento.dimensionar_pilares`),
com as regras do U.13a (`armacao.armar_pilar`). Sem Qt; m, kN, mm nas bitolas.

- lances do pilar na ordem das cotas (de baixo para cima), com as cotas da base e do topo dos `EsforcoPilar` de ELU
  de cada lance (as mesmas do dimensionamento; com o pavimento tipo, uma ocorrência "planta#n" por lance);
- nível do lance: o nome da ocorrência de pavimento (`Edificio.instancias`, "Tipo 2" no tipo) cuja cota é a do topo
  do lance (o do título da prancha, "Lances i - j"); sem ocorrência nessa cota, o id do lance;
- de cada `ResultadoPilar`: a seção b × h do lance, o arranjo (n barras de bitola única) e o estribo adotado
  (`transversal.EstriboLance`: φt e s). Seção b × h e cobrimento da ocorrência do lance (`pavimento_tipo.ler`, com
  as exceções dela, como o dimensionamento); cobrimento diferente entre lances fica recusado. Aço do estribo:
  HIPÓTESE CA-60 no φ5 (a NBR 7480 só tem φ5 em CA-60) e CA-50 nas outras bitolas (há φ6 e φ8 em CA-60: a escolha
  do aço será critério); nos dois o fywd da emenda é limitado a 435 MPa (17.4.2.2) e o dimensionamento usa
  fywk = 500, então muda só o pino de dobra do estribo;
- barras tracionadas no lance (escolhe o traspasse da 9.5.2.2 em vez da 9.5.2.3): o plano de deformação em
  equilíbrio (`concreto.secao.equilibrio`) de cada seção verificada do lance (todas as combinações de ELU e
  estações), na seção com as barras adotadas; alguma barra com ε < 0 (tração) em alguma delas → tracionadas.
  Seção sem equilíbrio (não deveria acontecer num lance que passou) conta como tracionada (CONSERVADOR). Lance com
  torção (parte das longitudinais é a Asl de torção, tracionada na treliça: 17.5.1.6 e 17.7.1.2) e lance de
  pilar-parede com as faixas da 15.9.3 (os momentos localizados das faixas não estão nas seções verificadas) contam
  como tracionados (CONSERVADOR);
- fck da armação: o menor dos lances (o traspasse cresce com o fck menor: CONSERVADOR); cobrimento da ocorrência de cada
  lance (`dimensionamento.cobrimento_do_pilar`), o mesmo em todos.
Pilar circular (U.13e3c1): D = b da ocorrência, `forma="circular"`, sem arranjo por face ((0, 0) no
`arranjos_do_modelo`).
Ficam recusados (`ArmacaoNaoCoberta`, com o motivo): lance sem dimensionamento (a exceção dele), forma em L, em U ou
outra (U.13e3), bitolas mistas nos cantos e lances que não se encadeiam (lance do meio sem esforços).
"""
from __future__ import annotations

from itertools import pairwise

from estructo.pilares.armacao import (
    ArmacaoNaoCoberta,
    ArmacaoPilar,
    LanceArmacao,
    armar_pilar,
)

TOL_COTA = 1e-6


def barras_tracionadas(resultado) -> bool:
    """Alguma barra do arranjo adotado com tração (ε < 0) em alguma seção verificada do lance; torção e faixas do
    pilar-parede contam como tração (cabeçalho)."""
    from estructo.concreto.secao.equilibrio import equilibrio
    t = getattr(resultado, "transversal", None)
    if getattr(resultado, "torcao_no_arranjo", None) or (t is not None and getattr(t, "asl_torcao", 0.0) > 0.0):
        return True                                               # CONSERVADOR (cabeçalho)
    if getattr(resultado, "faixas", ()):
        return True                                               # CONSERVADOR (cabeçalho)
    secao = resultado.escolha.secao
    for v in resultado.escolha.resultado.verificadas:
        s = v.secao
        r = equilibrio(secao, s.n, s.mx, s.my)
        if not r.convergiu:
            return True                                           # CONSERVADOR (cabeçalho)
        if any(r.plano.em(b.x, b.y) < -1e-9 for b in secao.barras):
            return True
    return False


def aco_do_estribo(phi_t_mm: float) -> str:
    return "CA-60" if abs(phi_t_mm - 5.0) < 1e-9 else "CA-50"


def _cotas(esforcos, pid: str) -> dict:
    """{lance: (cota da base, cota do topo)} pelos `EsforcoPilar` de ELU do pilar."""
    por: dict = {}
    for e in esforcos:
        if e.pilar == pid and e.estado_limite == "ELU":
            por.setdefault(e.lance, []).append(e)
    out = {}
    for lance, es in por.items():
        base = [e.cota for e in es if e.estacao == "base"]
        topo = [e.cota for e in es if e.estacao == "topo"]
        if base and topo:
            out[lance] = (min(base), max(topo))
    return out


def _nivel(edificio, cota_topo: float, lance_id: str) -> str:
    """Nome da ocorrência de pavimento na cota do topo (`Edificio.instancias`: "nome k" no pavimento tipo); sem
    ocorrência nessa cota, o id do lance."""
    inst = next((i for i in edificio.instancias() if abs(i.cota - cota_topo) < TOL_COTA), None)
    return inst.nome if inst is not None and inst.nome else lance_id


def _chaves(pilar, resultados: dict, cotas: dict) -> list:
    """Chaves (pilar, lance) dos resultados do pilar com esforços, de baixo para cima."""
    return sorted((k for k in resultados if k[0] == pilar.id and k[1] in cotas), key=lambda k: cotas[k[1]][0])


def arranjos_do_modelo(edificio, pilar, resultados: dict, esforcos) -> list[tuple[int, int]]:
    """(nx, ny) do arranjo adotado em cada lance, na ordem de `lances_de_armacao` (barras por face paralela a x, ao
    longo de b, e por face paralela a y, cantos incluídos; `arranjos.ArranjoRetangular`): o `arranjos` que o
    `aplicacoes.pilar_desenho.documento` pede. Valida os lances como `lances_de_armacao`."""
    lances_de_armacao(edificio, pilar, resultados, esforcos)
    cotas = _cotas(esforcos, pilar.id)
    if pilar.forma == "Circular":         # barras no círculo, sem arranjo por face (U.13e3c1)
        return [(0, 0)] * len(_chaves(pilar, resultados, cotas))
    return [(resultados[k].escolha.arranjo.nx, resultados[k].escolha.arranjo.ny)
            for k in _chaves(pilar, resultados, cotas)]


def lances_de_armacao(edificio, pilar, resultados: dict, esforcos) -> tuple[list[LanceArmacao], float]:
    """(`LanceArmacao` de cada lance dimensionado do pilar, de baixo para cima; cobrimento, m)."""
    cotas = _cotas(esforcos, pilar.id)
    chaves = _chaves(pilar, resultados, cotas)
    if not chaves:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: nenhum lance dimensionado")
    if pilar.forma not in ("Retangular", "Circular"):
        raise ArmacaoNaoCoberta(f"{pilar.nome}: pilar {pilar.forma.lower()} (armação no U.13e3)")
    circular = pilar.forma == "Circular"
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    out = []
    for a, b in pairwise(chaves):
        if abs(cotas[a[1]][1] - cotas[b[1]][0]) > TOL_COTA:
            raise ArmacaoNaoCoberta(f"{pilar.nome}: lances {a[1]} e {b[1]} não se encadeiam (lance sem esforços?)")
    for k in chaves:
        lance_id = k[1]
        r = resultados[k]
        if isinstance(r, Exception):
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem dimensionamento ({r})")
        arr = r.escolha.arranjo
        canto = getattr(arr, "bitola_canto_mm", None)
        if canto is not None and abs(canto - arr.bitola_mm) > 1e-9:
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: bitolas mistas nos cantos (U.13e)")
        t = r.transversal
        if t is None or t.phi_t is None:
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem estribo adotado")
        planta, _, n = lance_id.partition("#")
        ocorrencia = pt.ler(pilar, planta, int(n) if n else 1)
        lance = ocorrencia.lance(planta)
        base, topo = cotas[lance_id]
        # circular: D = b (K.2e1, D-81), sem arranjo por face
        h = lance.b if circular else lance.h
        out.append((LanceArmacao(_nivel(edificio, topo, lance_id), base, topo, lance.b, h, arr.n_barras,
                                 arr.bitola_mm, t.phi_t, t.s / 1000.0, tracionadas=barras_tracionadas(r),
                                 aco_estribo=aco_do_estribo(t.phi_t),
                                 arranjo=None if circular else (arr.nx, arr.ny),
                                 forma="circular" if circular else "retangular"),
                    cobrimento_do_pilar(edificio, ocorrencia)))
    cobs = {round(c, 6) for _, c in out}
    if len(cobs) > 1:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: cobrimento diferente entre os lances (U.13e)")
    return [la for la, _ in out], out[0][1]


def armar_pilar_do_modelo(edificio, pilar, resultados: dict, esforcos, *, prolongamento_topo: float,
                          embutimento_arranque: float | None = None, n_phi: int | None = None,
                          engarrafamento_inclinacao: float = 0.0, **opcoes) -> ArmacaoPilar:
    """`ArmacaoPilar` do pilar do modelo com os `resultados` do `dimensionar_pilares` e os `esforcos` (ELU) que os
    geraram. `prolongamento_topo`, `embutimento_arranque` e `engarrafamento_inclinacao` (critério
    `pilares_engarrafamento_inclinacao`) e as `opcoes` (`estribos_traspasse`, D-356) como no `armacao.armar_pilar`."""
    from estructo.modelo import pavimento_tipo as pt
    lances, cobrimento = lances_de_armacao(edificio, pilar, resultados, esforcos)
    fcks = []
    for k in (k for k in resultados if k[0] == pilar.id):
        planta, _, n = k[1].partition("#")
        p = pt.ler(pilar, planta, int(n) if n else 1)
        pav = next((x for x in edificio.pavimentos if x.id == planta), None)
        if pav is not None:
            fcks.append(p.fck or edificio.fck_do_pavimento(pav, pilares=True))
    kw = dict(opcoes) if n_phi is None else {"n_phi": n_phi, **opcoes}
    return armar_pilar(lances, fck=min(fcks), cobrimento=cobrimento,
                       prolongamento_topo=prolongamento_topo, embutimento_arranque=embutimento_arranque,
                       engarrafamento_inclinacao=engarrafamento_inclinacao, **kw)
