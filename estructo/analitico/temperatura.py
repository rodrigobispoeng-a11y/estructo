"""TR.2 (VI.12, D-2741): variação de temperatura e retração dos pavimentos como ação no pórtico e nas grelhas. Sem Qt.

Dados do pavimento (`Pavimento.temperatura`, `.temperatura_2`, `.retracao`), vazios por padrão:
- temperatura: (variação uniforme, diferença entre as faces) em °C. A uniforme positiva alonga; a diferença é a face de
  cima menos a de baixo (NBR 6118:2023, 11.4.2.1 e 11.4.2.2). O segundo caso é alternativo ao primeiro (o resfriamento,
  por exemplo): os dois nunca entram na mesma combinação;
- retração: a temperatura equivalente, em °C e em módulo; entra sempre como encurtamento (11.3.3.1: com α = 1e-5/°C, 15 °C
  equivalem a εcs = −15e-5).

A deformação livre entra em todas as barras de viga e de laje do pavimento (`contrato.DeformacaoImposta`): ε0 = α·ΔT no
eixo e κ0 = α·ΔTfaces/h no plano vertical, h = altura da seção da barra. Os pilares não recebem variação própria: são a
restrição ao movimento dos pisos. Medido no TQS V25 (rodada EST-TEMP-SONDA, `tools/sonda_temperatura_tqs.py`): os casos
vão às vigas do pórtico com a área dos pilares sem o multiplicador das cargas verticais e, na grelha, a todas as barras.

Na grelha de três graus de liberdade só o gradiente produz esforço (a parcela uniforme é do plano da laje): a troca de
forças no plano entre a laje e as vigas do mesmo piso não é representada, e a viga leva sozinha a força axial da
restrição (D-2741)."""
from __future__ import annotations

import math

from estructo.analitico import contrato as ct

TEMPERATURA_1 = "Temperatura 1"
TEMPERATURA_2 = "Temperatura 2"
RETRACAO = "Retração"
TIPO_TEMPERATURA = "temperatura"        # tipos dos casos nas combinações (`combinacoes._com_indiretas`)
TIPO_RETRACAO = "retração"
FAIXA_DE_LAJE = "faixa_laje_pilar_solto"   # `portico`: a laje entre o pilar que nasce nela e as vigas (IP.2)
CONJUNTO_PORTICO = "ELU_horizontal"     # sem o multiplicador da área dos pilares, que é só das cargas verticais


def _par(v) -> tuple[float, float]:
    a, b = v if v else (0.0, 0.0)
    return float(a or 0.0), float(b or 0.0)


def variacoes(pavimento) -> dict[str, tuple[float, float]]:
    """{caso: (uniforme, face de cima − face de baixo)} do pavimento em °C, só os casos com valor."""
    casos = {TEMPERATURA_1: _par(getattr(pavimento, "temperatura", None)),
             TEMPERATURA_2: _par(getattr(pavimento, "temperatura_2", None)),
             RETRACAO: (-abs(float(getattr(pavimento, "retracao", None) or 0.0)), 0.0)}
    return {c: v for c, v in casos.items() if any(v)}


def casos_do_edificio(edificio) -> list[str]:
    """Os casos em uso em qualquer pavimento, em ordem: a grelha e o pórtico têm de ter os mesmos (S3-CASO)."""
    em_uso = {c for p in edificio.pavimentos for c in variacoes(p)}
    return [c for c in (TEMPERATURA_1, TEMPERATURA_2, RETRACAO) if c in em_uso]


def _criterio(projeto, edificio, chave: str) -> float:
    from estructo import criterios as cr
    return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)


def _alfa(projeto, edificio) -> float:
    return 1.0e-5 * _criterio(projeto, edificio, "coef_dilatacao_termica")


def _casos(projeto, edificio, conjunto: str) -> tuple[ct.CasoAnalise, ...]:
    nomes = casos_do_edificio(edificio)
    if not nomes:
        return ()
    psi = tuple(_criterio(projeto, edificio, f"psi{k}_temperatura") for k in range(3))
    return tuple(ct.CasoAnalise(c, conjunto, "retração do concreto (NBR 6118, 11.3.3.1)", TIPO_RETRACAO) if c == RETRACAO
                 else ct.CasoAnalise(c, conjunto, "variação de temperatura (NBR 6118, 11.4.2)", TIPO_TEMPERATURA, psi)
                 for c in nomes)


def _deformacoes(snap: ct.AnalysisSnapshot, barras, vars_: dict, alfa: float) -> list[ct.DeformacaoImposta]:
    nos = {n.id: n for n in snap.nos}
    offsets = {o.id: o.vetor for o in snap.offsets}
    alturas = {s.id: dict(s.dimensoes).get("h", 0.0) for s in snap.secoes}
    saida = []
    for b in barras:
        i, j = nos[b.no_i], nos[b.no_j]
        oi, oj = offsets.get(b.offset_i, (0.0, 0.0, 0.0)), offsets.get(b.offset_j, (0.0, 0.0, 0.0))
        dx, dy = j.x + oj[0] - i.x - oi[0], j.y + oj[1] - i.y - oi[1]
        plano = math.hypot(dx, dy)
        if plano < 1e-9:                                   # barra vertical: não é do piso
            continue
        h = float(alturas.get(b.secao_id) or 0.0)
        origem = tuple(ct.OrigemAnalitica(o.elemento_id, o.elemento_revisao, "carga", o.intervalo, o.ocorrencia,
                                          o.sentido, "temperatura_retracao") for o in b.origem[:1])
        for caso, (uniforme, faces) in vars_.items():
            k = alfa * faces / h if faces and h > 0.0 else 0.0
            # z × x: com a face de cima mais quente a barra arqueia para cima (convexa em cima)
            curvatura = (round(-dy / plano * k, 12), round(dx / plano * k, 12), 0.0)
            eps = round(alfa * uniforme, 12)
            if eps or any(curvatura):
                saida.append(ct.DeformacaoImposta(ct.id_curto("DI", caso, b.id), caso, b.id, eps, curvatura, origem))
    return saida


def no_portico(projeto, edificio, snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """O pórtico com os casos de temperatura e de retração nas vigas de cada pavimento; sem eles, o mesmo objeto."""
    casos = _casos(projeto, edificio, CONJUNTO_PORTICO)
    if not casos:
        return snap
    pavimento = {e.id: p.id for p in edificio.pavimentos for e in (*p.vigas, *p.lajes)}
    vigas, faixas = {}, {}
    for b in snap.barras:
        o = b.origem[0] if b.origem else None
        if b.tipo != "portico" or o is None or o.papel != "barra" or o.elemento_id not in pavimento:
            continue
        # a faixa de laje do pilar solto (IP.2) é laje do mesmo piso: fria, prenderia a dilatação das vigas. Só a
        # parcela uniforme, que é a do plano; o gradiente da laje está na grelha
        alvo = {"trecho_viga": vigas, FAIXA_DE_LAJE: faixas}.get(o.motivo)
        if alvo is not None:
            alvo.setdefault(pavimento[o.elemento_id], []).append(b)
    grupos = []
    for p in edificio.pavimentos:
        v = variacoes(p)
        grupos += [(vigas.get(p.id, ()), v), (faixas.get(p.id, ()), {c: (u, 0.0) for c, (u, _f) in v.items()})]
    return _com(snap, casos, grupos, _alfa(projeto, edificio))


def na_grelha(projeto, edificio, snap: ct.AnalysisSnapshot, pavimento, conjunto: str = "grelha") -> ct.AnalysisSnapshot:
    """A grelha do pavimento com os mesmos casos em todas as barras de viga e de laje."""
    casos = _casos(projeto, edificio, conjunto)
    if not casos:
        return snap
    barras = [b for b in snap.barras if b.tipo in ("grelha_viga", "grelha_laje")]
    return _com(snap, casos, [(barras, variacoes(pavimento))], _alfa(projeto, edificio))


def _com(snap, casos, grupos, alfa: float) -> ct.AnalysisSnapshot:
    from dataclasses import replace
    novas = [d for barras, vars_ in grupos if vars_ for d in _deformacoes(snap, barras, vars_, alfa)]
    ordem = ct.ordem_de_cargas(snap)
    return ct.com_hash(replace(snap, casos=(*snap.casos, *casos),
                               deformacoes_impostas=tuple(sorted((*snap.deformacoes_impostas, *novas), key=ordem))))


__all__ = ["TEMPERATURA_1", "TEMPERATURA_2", "RETRACAO", "TIPO_TEMPERATURA", "TIPO_RETRACAO", "variacoes",
           "casos_do_edificio", "no_portico", "na_grelha"]
