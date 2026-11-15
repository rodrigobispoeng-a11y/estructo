"""U.13b: armação de um pilar do modelo a partir do dimensionamento dos lances (`dimensionamento.dimensionar_pilares`),
com as regras do U.13a (`armacao.armar_pilar`). Sem Qt; m, kN, mm nas bitolas.

- lances do pilar na ordem das cotas (de baixo para cima), com as cotas da base e do topo dos `EsforcoPilar` de ELU
  de cada lance (as mesmas do dimensionamento; com o pavimento tipo, uma ocorrência "planta#n" por lance);
- nível do lance: o nome do pavimento cuja cota é a do topo do lance (o do título da prancha, "Lances i - j");
  sem pavimento nessa cota, o id do lance;
- de cada `ResultadoPilar`: a seção b × h do lance, o arranjo (n barras de bitola única) e o estribo adotado
  (`transversal.EstriboLance`: φt e s). Aço do estribo: CA-60 no φ5 (a NBR 7480 só tem φ5 em CA-60) e CA-50 nas
  outras bitolas; nos dois o fywd da emenda é limitado a 435 MPa (17.4.2.2), e o dimensionamento usa fywk = 500;
- barras tracionadas no lance (escolhe o traspasse da 9.5.2.2 em vez da 9.5.2.3): o plano de deformação em
  equilíbrio (`concreto.secao.equilibrio`) de cada seção verificada do lance (todas as combinações de ELU e
  estações), na seção com as barras adotadas; alguma barra com ε < 0 (tração) em alguma delas → tracionadas.
  Seção sem equilíbrio (não deveria acontecer num lance que passou) conta como tracionada (CONSERVADOR);
- fck da armação: o menor dos lances (o traspasse cresce com o fck menor: CONSERVADOR); cobrimento do pilar
  (`dimensionamento.cobrimento_do_pilar`).
Ficam recusados (`ArmacaoNaoCoberta`, com o motivo): lance sem dimensionamento (a exceção dele), forma que não é
retangular, bitolas mistas nos cantos e mudança de seção entre lances (U.13e).
"""
from __future__ import annotations

from estructo.pilares.armacao import (
    ArmacaoNaoCoberta,
    ArmacaoPilar,
    LanceArmacao,
    armar_pilar,
)

TOL_COTA = 1e-6


def barras_tracionadas(resultado) -> bool:
    """Alguma barra do arranjo adotado com tração (ε < 0) em alguma seção verificada do lance."""
    from estructo.concreto.secao.equilibrio import equilibrio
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
    pav = next((p for p in edificio.pavimentos if abs(p.cota - cota_topo) < TOL_COTA), None)
    return pav.nome if pav is not None and pav.nome else lance_id


def lances_de_armacao(edificio, pilar, resultados: dict, esforcos) -> list[LanceArmacao]:
    """`LanceArmacao` de cada lance dimensionado do pilar, de baixo para cima."""
    cotas = _cotas(esforcos, pilar.id)
    chaves = sorted((k for k in resultados if k[0] == pilar.id and k[1] in cotas), key=lambda k: cotas[k[1]][0])
    if not chaves:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: nenhum lance dimensionado")
    if pilar.forma != "Retangular":
        raise ArmacaoNaoCoberta(f"{pilar.nome}: pilar {pilar.forma.lower()} (armação no U.13e)")
    out = []
    for k in chaves:
        lance_id = k[1]
        r = resultados[k]
        if isinstance(r, Exception):
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem dimensionamento ({r})")
        arr = r.escolha.arranjo
        if arr.bitola_canto_mm is not None and abs(arr.bitola_canto_mm - arr.bitola_mm) > 1e-9:
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: bitolas mistas nos cantos (U.13e)")
        t = r.transversal
        if t is None or t.phi_t is None:
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem estribo adotado")
        planta = lance_id.partition("#")[0]
        lance = pilar.lance(planta)
        base, topo = cotas[lance_id]
        out.append(LanceArmacao(_nivel(edificio, topo, lance_id), base, topo, lance.b, lance.h, arr.n_barras,
                                arr.bitola_mm, t.phi_t, t.s / 1000.0, tracionadas=barras_tracionadas(r),
                                aco_estribo=aco_do_estribo(t.phi_t)))
    return out


def armar_pilar_do_modelo(edificio, pilar, resultados: dict, esforcos, *, prolongamento_topo: float,
                          embutimento_arranque: float | None = None, n_phi: int | None = None) -> ArmacaoPilar:
    """`ArmacaoPilar` do pilar do modelo com os `resultados` do `dimensionar_pilares` e os `esforcos` (ELU) que os
    geraram. `prolongamento_topo` e `embutimento_arranque` como no `armacao.armar_pilar`."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    lances = lances_de_armacao(edificio, pilar, resultados, esforcos)
    fcks = []
    for k in (k for k in resultados if k[0] == pilar.id):
        planta, _, n = k[1].partition("#")
        p = pt.ler(pilar, planta, int(n) if n else 1)
        pav = next((x for x in edificio.pavimentos if x.id == planta), None)
        if pav is not None:
            fcks.append(p.fck or edificio.fck_do_pavimento(pav, pilares=True))
    kw = {} if n_phi is None else {"n_phi": n_phi}
    return armar_pilar(lances, fck=min(fcks), cobrimento=cobrimento_do_pilar(edificio, pilar),
                       prolongamento_topo=prolongamento_topo, embutimento_arranque=embutimento_arranque, **kw)
