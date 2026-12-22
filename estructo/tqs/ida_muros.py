"""PB.7 (T.13, ponte Estructo ↔ TQS sem perda): muros de arrimo, cortinas de estacas e empuxo na ida. Sem Qt.

Como o TQS representa a contenção (sonda só de leitura do pacote tqs-3.0.23 e dos edifícios do escritório, 06/12/2026,
hipóteses D-1175):
- muro de arrimo: VIGA-CORTINA da planta do topo, como o escritório lança a contenção no TQS (`V901 'PAR1'` 19/340
  «CORTINA» no LDF): `BeamDetailing.simulatesCurtain` = 1 e `exposure` = 1 (em contato com o solo). O eixo é o do fuste
  no topo (face livre + t/2), b = espessura média do fuste (no trapezoidal, a média de t_topo e t_base, com aviso),
  h = altura do fuste (H − h da base) e DFS = o do muro. A base (sapata corrida, talão, dente), as estacas, as camadas
  e as etapas não existem no TQS: ficam no Estructo e saem no balanço;
- empuxo: carga de empuxo do TQS (`SoilPressureLoad`, «carga de empuxo lateral aplicada em pilares», objeto espacial
  entre um pavimento-base e um pavimento-topo, pressão em tf/m² linear entre eles; caso EMPU do edifício; manual
  Programação TQS Python 12.22 e TSTMODEL1.PY). O diagrama do Estructo é o do pórtico (S.7h,
  `analitico.empuxo_muro.perfil`, motor do MuroCalc), com o topo travado pela laje na última etapa e o critério
  `muros_empuxo_repouso_travado` (K0, o conservador quando a laje trava). Entre cada par de plantas seguidas do trecho
  com aterro vai um objeto, com o trapézio EQUIVALENTE ao diagrama no intervalo (mesma resultante e mesmo momento em
  relação à planta de baixo; estática exata do intervalo). Se o trapézio daria pressão negativa numa ponta, vai o
  triângulo de mesma resultante com zero nessa ponta (aviso). Parcela permanente = solo + água (o caso «Empuxo» do
  Estructo); acidental = K·q da sobrecarga no aterro;
- cortina de estacas: a viga de coroamento vai como viga da planta (b, h, DFS do Estructo, eixo pelas estacas das
  pontas, `cortinas.pontos_da_viga`), em contato com o solo; as estacas, os tirantes e o cálculo da cortina (isolado,
  pelas fases do MuroCalc) ficam no Estructo. As reações das lajes que travam a cortina integrada (P.6h7b) vão na
  PB.7b como cargas horizontais no caso EMPU (`reacoes_das_cortinas`, D-1176).

O TQS liga a carga de empuxo aos pilares a até 100 cm dela (PARFOR.DAT «Distância máx carga de empuxo a pilar»): muro
sem pilar na linha tem o empuxo sem destino no pórtico do TQS, com aviso. O lado em que o TQS aplica a carga (pela
ordem dos dois pontos) não está no manual: a ida manda os pontos com o aterro à ESQUERDA do primeiro para o segundo
(hipótese a conferir na rodada EST-PB7).
"""
from __future__ import annotations

import math
from typing import Any

from estructo.unidades import KN_POR_TF

CM = 100.0
TOL = 1e-9
DISTANCIA_PILAR_TQS = 100.0      # cm: PARFOR.DAT do TQS V26, «Distância máx carga de empuxo a pilar cm» = 100


def _cm(v: float) -> float:
    return round(float(v) * CM, 4) + 0.0


def _xy(p) -> list[float]:
    return [_cm(p[0]), _cm(p[1])]


def _tfm2(kpa: float) -> float:
    return round(float(kpa) / KN_POR_TF, 6)


def _tf(kn: float) -> float:
    return round(float(kn) / KN_POR_TF, 6) + 0.0


def espessura_media(m) -> float:
    return (float(m.espessura_topo) + float(m.espessura_base)) / 2.0


def eixo_do_fuste(m) -> list[tuple[float, float]]:
    """Eixo da viga-cortina em planta (m): a linha a meia espessura média do fuste a partir da face livre (x = a), com
    os vértices em esquadria (`muros.paralela`)."""
    from estructo.modelo import muros as mu
    return mu.paralela(m.pontos, mu.deslocamento_esquerda(m, float(m.ponta) + espessura_media(m) / 2.0))


def aterro_a_esquerda(m, pontos) -> bool:
    """O aterro está à esquerda do eixo `pontos` (no sentido do primeiro para o último)? O x da seção cresce para o
    aterro (`muros`), então o aterro fica do lado em que `deslocamento_esquerda` cresce com x."""
    from estructo.modelo import muros as mu
    return mu.deslocamento_esquerda(m, 1.0) > mu.deslocamento_esquerda(m, 0.0)


def muros_da_planta(pav, avisos: list[str]) -> list[dict[str, Any]]:
    """Os muros da planta no formato do pacote (cm), sem o empuxo (que precisa das cotas de todas as plantas)."""
    from estructo.modelo import muros as mu
    saida = []
    for m in getattr(pav, "muros", ()) or ():
        if len(m.pontos) < 2 or mu.problema_da_linha(m):
            avisos.append(f"{pav.nome}, muro {m.nome}: linha inválida, fica fora da ida")
            continue
        hf = mu.altura_util_fuste(m)
        if hf is None:
            avisos.append(f"{pav.nome}, muro {m.nome}: seção inválida, fica fora da ida")
            continue
        if m.trapezoidal:
            avisos.append(f"{pav.nome}, muro {m.nome}: fuste trapezoidal ({_cm(m.espessura_topo):g} a "
                          f"{_cm(m.espessura_base):g} cm) vai como viga-cortina de b = {_cm(espessura_media(m)):g} cm, "
                          "a espessura média (D-1175)")
        eixo = eixo_do_fuste(m)
        saida.append({"id": m.id, "nome": m.nome, "tipo": "muro", "pontos": [_xy(p) for p in eixo],
                      "b": _cm(espessura_media(m)), "h": _cm(hf), "dfs": _cm(m.dfs),
                      "altura": _cm(m.altura), "altura_base": _cm(m.altura_base), "integrado": bool(m.integrado),
                      "aterro_a_esquerda": aterro_a_esquerda(m, eixo), "empuxo": []})
        fora = ["base (sapata corrida" + (", dente" if m.dente else "") + ")"]
        if m.estacas is not None:
            fora.append("estacas")
        if m.camadas:
            fora.append("camadas do aterro")
        if len(m.etapas) > 1:
            fora.append("etapas construtivas")
        avisos.append(f"{pav.nome}, muro {m.nome}: vai como viga-cortina com o empuxo; {', '.join(fora)} fica(m) "
                      "no Estructo (o TQS não os representa, D-1175)")
    return saida


def cortinas_da_planta(pav, avisos: list[str]) -> list[dict[str, Any]]:
    """As cortinas de estacas da planta: a viga de coroamento (cm)."""
    from estructo.modelo import cortinas as mc
    saida = []
    for c in getattr(pav, "cortinas", ()) or ():
        pts = mc.pontos_da_viga(c)
        if len(pts) < 2:
            avisos.append(f"{pav.nome}, cortina {c.nome}: linha inválida, fica fora da ida")
            continue
        saida.append({"id": c.id, "nome": c.nome, "tipo": "cortina", "pontos": [_xy(p) for p in pts],
                      "b": _cm(c.largura_viga), "h": _cm(c.altura_viga), "dfs": _cm(c.dfs),
                      "integrado": bool(c.integrado)})
        avisos.append(f"{pav.nome}, cortina {c.nome}: só a viga de coroamento vai ao TQS; estacas, tirantes e empuxo "
                      "ficam no Estructo (cortina calculada isolada, D-1175)"
                      + ("; as reações das lajes que a travam vão como cargas horizontais no caso EMPU (D-1176)"
                         if c.integrado else ""))
    return saida


# ------------------------------------------------------------------------------------------------- empuxo


def _integral(diagrama, z0: float, z1: float) -> tuple[float, float]:
    """(R, M) de um diagrama linear por trechos [(z, p)] (com pontos duplos nas descontinuidades) entre z0 e z1:
    R = ∫p dz e M = ∫p·(z − z0) dz, exatos (cada pedaço é linear: regra do trapézio para R, e para M a do produto de
    duas funções lineares, Simpson exato)."""
    R = M = 0.0
    for (za, pa), (zb, pb) in zip(diagrama, diagrama[1:]):
        lo, hi = max(min(za, zb), z0), min(max(za, zb), z1)
        if hi - lo <= TOL or abs(zb - za) <= TOL:
            continue

        inc = (pb - pa) / (zb - za)
        p_lo, p_hi, p_m = (pa + inc * (z - za) for z in (lo, hi, (lo + hi) / 2.0))
        L = hi - lo
        R += L * (p_lo + p_hi) / 2.0
        M += L / 6.0 * (p_lo * (lo - z0) + 4.0 * p_m * ((lo + hi) / 2.0 - z0) + p_hi * (hi - z0))
    return R, M


def trapezio_equivalente(diagrama, z0: float, z1: float) -> tuple[float, float, bool]:
    """(p na base z0, p no topo z1, ajustado) do trapézio com a mesma resultante e o mesmo momento em relação a z0
    que o diagrama no intervalo. Para p linear de pb a pt num vão L: R = L·(pb + pt)/2 e M = L²·(pb/6 + pt/3), donde
    pt = 6M/L² − 2R/L e pb = 2R/L − pt. Com uma ponta negativa vai o triângulo de mesma resultante com zero nela
    (`ajustado` = True)."""
    L = z1 - z0
    R, M = _integral(diagrama, z0, z1)
    if L <= TOL or abs(R) <= TOL:
        return 0.0, 0.0, False
    pt = 6.0 * M / L ** 2 - 2.0 * R / L
    pb = 2.0 * R / L - pt
    if pt < -TOL:
        return 2.0 * R / L, 0.0, True
    if pb < -TOL:
        return 0.0, 2.0 * R / L, True
    return max(pb, 0.0), max(pt, 0.0), False


def _criterio(projeto, edificio, chave: str, elemento: str | None = None) -> float:
    from estructo import criterios as cr
    return float(cr.valor_efetivo(chave, projeto.criterios if projeto is not None else (), edificio.norma,
                                  edificio=edificio.id, elemento=elemento).valor)


def laje_trava_o_topo(edificio, projeto, pav, m) -> bool:
    """A regra do pórtico (`portico.topos_travados`, S.7b4, D-193 item 5) no topo do muro em planta: alguma laje da
    planta, na altura do topo (rebaixo ≤ dfs ≤ rebaixo + espessura), a até máx(t_base + t_topo, 3·t_topo − t_base)/4 +
    `grelha_folga_laje_viga` de um ponto do eixo do fuste (vértices e meios dos trechos). O pórtico trava nó a nó; a
    ida decide pelo muro inteiro: travado se algum ponto está travado (o repouso, maior, vale no muro todo)."""
    from estructo.analitico.portico import _distancia_a_regiao, _no_intervalo
    tb, tt, dfs = float(m.espessura_base), float(m.espessura_topo), float(m.dfs)
    alcance = max(tb + tt, 3.0 * tt - tb) / 4.0 + _criterio(projeto, edificio, "grelha_folga_laje_viga") + TOL
    eixo = eixo_do_fuste(m)
    pontos = list(eixo) + [((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0) for a, b in zip(eixo, eixo[1:])]
    for laje in getattr(pav, "lajes", ()):
        if len(laje.contorno) < 3 or getattr(laje, "nivel_auxiliar", 0):
            continue                                  # como o pórtico (K.9a2): o patamar no nível auxiliar não trava
        if not _no_intervalo(dfs, float(laje.rebaixo), float(laje.espessura)):
            continue
        contorno = [tuple(map(float, q)) for q in laje.contorno]
        vazios = [[tuple(map(float, q)) for q in f] for f in getattr(laje, "furos", ()) if len(f) >= 3]
        vazios += [[tuple(map(float, q)) for q in a.contorno] for a in getattr(pav, "aberturas", ())
                   if getattr(a, "laje_id", None) == laje.id and len(a.contorno) >= 3]
        if any(_distancia_a_regiao(q, contorno, vazios) <= alcance for q in pontos):
            return True
    return False


def diagramas_do_muro(edificio, projeto, pav, m, z_fundo: float):
    """(empuxo, sobrecarga) do muro como [(z, kPa)] em cota absoluta (m): o diagrama do pórtico (S.7h, `perfil`) da
    obra pronta (última etapa), com o topo travado quando a etapa diz que a laje trava e há laje no topo
    (`laje_trava_o_topo`), e o repouso pelo critério `muros_empuxo_repouso_travado`, como o pórtico do Estructo."""
    from estructo.analitico import empuxo_muro as em
    from estructo.modelo import muros as mu
    etapa = mu.etapas_efetivas(edificio, m)[-1]
    repouso = _criterio(projeto, edificio, "muros_empuxo_repouso_travado", m.id) >= 0.5
    travado = bool(etapa.travado_pela_laje) and bool(m.integrado) and laje_trava_o_topo(edificio, projeto, pav, m)
    pf = em.perfil(projeto, edificio, m, etapa, z_fundo, travado, repouso)
    pontos = sorted({y for y, _p in (*pf.empuxo, *pf.agua, *pf.com_sobrecarga)} | {pf.h, pf.y_s})
    g, q = [], []
    for y in pontos:
        for lado in (-1, 1):
            g.append((z_fundo + y, pf.pressao(y, lado)))
            q.append((z_fundo + y, pf.pressao_q(y, lado)))
    return g, q, pf


def empuxos(edificio, projeto, plantas: list[dict], avisos: list[str]) -> None:
    """Preenche o «empuxo» de cada muro do pacote: [{base, topo, g: [p_base, p_topo], q: [...]}] (tf/m²), um por par de
    plantas seguidas entre a planta logo abaixo do topo da base do muro e a planta do muro."""
    por_id = {m.id: (pav, m) for pav in edificio.pavimentos for m in getattr(pav, "muros", ()) or ()}
    ordem = sorted(plantas, key=lambda p: p["cota"])
    cotas = [(p["nome"], float(p["cota"])) for p in ordem]
    for p in plantas:
        for d in p.get("muros", ()):
            pav, m = por_id[d["id"]]
            if int(pav.repeticoes) > 1:
                avisos.append(f"{pav.nome}, muro {m.nome}: planta repetida; o empuxo vai pela 1ª ocorrência")
            z_topo = float(pav.cota) - float(m.dfs)
            z_fundo = z_topo - float(m.altura)
            try:
                g, q, pf = diagramas_do_muro(edificio, projeto, pav, m, z_fundo)
            except (ValueError, KeyError, TypeError) as erro:
                avisos.append(f"{pav.nome}, muro {m.nome}: empuxo sem cálculo ({erro}); vai só a viga-cortina")
                continue
            z_lo, z_hi = z_fundo + pf.h, z_fundo + pf.y_s
            if z_hi - z_lo <= TOL:
                continue
            abaixo = [c for c in cotas if c[1] <= z_lo + TOL]
            base = abaixo[-1] if abaixo else cotas[0]
            if not abaixo:
                avisos.append(f"{pav.nome}, muro {m.nome}: o aterro começa {z_lo:.2f} m, abaixo da planta mais baixa "
                              f"({cotas[0][0]}, {cotas[0][1]:.2f} m); a parte abaixo dela não vai ao TQS")
            topo_pl = next(c for c in cotas if c[0] == pav.nome)
            trecho = [c for c in cotas if base[1] - TOL <= c[1] <= topo_pl[1] + TOL]
            if len(trecho) < 2:
                avisos.append(f"{pav.nome}, muro {m.nome}: sem planta abaixo para a carga de empuxo do TQS (vai de um "
                              "pavimento-base a um pavimento-topo); o empuxo fica no Estructo")
                continue
            for (nb, cb), (nt, ct) in zip(trecho, trecho[1:]):
                gb, gt, ag = trapezio_equivalente(g, cb, ct)
                qb, qt, aq = trapezio_equivalente(q, cb, ct)
                if max(gb, gt, qb, qt) <= TOL:
                    continue
                if ag or aq:
                    avisos.append(f"{pav.nome}, muro {m.nome}: empuxo de {nb} a {nt} vai como triângulo de mesma "
                                  "resultante (o trapézio equivalente teria pressão negativa numa ponta, D-1175)")
                d["empuxo"].append({"base": nb, "topo": nt, "g": [_tfm2(gb), _tfm2(gt)], "q": [_tfm2(qb), _tfm2(qt)]})


# ------------------------------------------------------------------------------------- reações das lajes (PB.7b)


def reacoes_das_cortinas(edificio, projeto, plantas: list[dict], pilares: list[dict], avisos: list[str]) -> None:
    """PB.7b (D-1176): as reações das lajes que travam as cortinas integradas (P.6h7b, `cortina_portico`: F = Rk_m·L
    por trecho e laje, normal à linha, do lado contido para o escavado, no meio do trecho) vão ao TQS como cargas
    concentradas horizontais (FX, FY) no caso EMPU da planta da laje. O TQS não tem a cortina nem o objeto «reação de
    laje»; a carga de empuxo dele (`SoilPressureLoad`) só se liga a pilares a até 1 m e é por faixa de pavimentos, não
    uma força numa laje. Então cada resultante vai repartida pelos centros dos pilares que chegam à planta como corpo
    rígido no plano (`cortina_portico.repartir`, a mesma regra D-685 do pórtico do Estructo sem diafragma): soma das
    forças e momento em torno do centro iguais aos da resultante (estática). Com menos de dois pilares na planta, a
    resultante vai no próprio ponto (meio do trecho), com aviso. Na planta repetida o TQS põe a mesma carga em todas as
    repetições: vai a ocorrência de maior resultante (a favor da segurança), com aviso.

    Preenche `planta["reacoes_cortina"]`: [{cortina, ocorrencia, fx, fy, ponto (resultante, cm), cargas: [{ponto,
    fx, fy}]}] em tf e cm."""
    from estructo.analitico import cortina_portico as cp
    cortinas = [c for pav in edificio.pavimentos for c in getattr(pav, "cortinas", ()) or () if c.integrado]
    if not cortinas:
        return
    if projeto is None:
        from estructo.modelo import Obra, Projeto
        projeto = Projeto(obra=Obra(edificio.nome), edificios=[edificio])
    pavs = {p.id: p for p in edificio.pavimentos}
    insts = [i for i in edificio.instancias() if getattr(pavs[i.pavimento_id], "tipo", "") != "Fundação"]
    por_nome = {p["nome"]: p for p in plantas}
    for c in sorted(cortinas, key=lambda x: x.id):
        diag: list = []
        forcas = cp.forcas_da_cortina(edificio, c, projeto, diag)
        avisos += [d.mensagem for d in diag if getattr(d, "gravidade", "") == "erro"]
        # (planta, ocorrência) → [ΣFx, ΣFy, ΣMz em torno da origem] (kN, m)
        soma: dict[tuple[str, int], list[float]] = {}
        for cota, x, y, fx, fy in forcas:
            inst = next((i for i in insts if abs(i.cota - cota) <= cp.TOL_COTA), None)
            if inst is None:
                avisos.append(f"cortina {c.nome}: sem planta na cota {cota:.2f} m para a reação da laje; fica no "
                              "Estructo (D-1176)")
                continue
            acc = soma.setdefault((pavs[inst.pavimento_id].nome, inst.indice), [0.0, 0.0, 0.0])
            acc[0] += fx
            acc[1] += fy
            acc[2] += x * fy - y * fx
        escolhida: dict[str, tuple[int, list[float]]] = {}
        for (planta, k), v in sorted(soma.items()):
            if planta in escolhida:
                avisos.append(f"{planta}, cortina {c.nome}: planta repetida com reações diferentes por ocorrência; o "
                              "TQS repete a carga em todas: vai a de maior resultante (D-1176)")
                if math.hypot(v[0], v[1]) <= math.hypot(*escolhida[planta][1][:2]):
                    continue
            escolhida[planta] = (k, v)
        for planta, (k, (fx, fy, mz)) in escolhida.items():
            if math.hypot(fx, fy) <= TOL or planta not in por_nome:
                continue
            # ponto da resultante na linha de ação: o mais perto da origem (fx·y − fy·x = −mz); só para registro
            f2 = fx * fx + fy * fy
            px, py = mz * fy / f2, -mz * fx / f2
            centros = {f"{pil['nome']}": tuple(lc["centro"]) for pil in pilares for lc in pil.get("lances", ())
                       if lc.get("planta") == planta and lc.get("centro")}
            if len(centros) >= 2:
                nos = {n: (xy[0] / CM, xy[1] / CM) for n, xy in centros.items()}
                partes = cp.repartir(nos, px, py, fx, fy)
                cargas = [{"pilar": n, "ponto": list(centros[n]), "fx": _tf(gx), "fy": _tf(gy)}
                          for n, (gx, gy) in sorted(partes.items())]
            else:
                # o ponto da linha de ação mais perto do meio da linha da cortina
                xs = [float(q[0]) for q in c.pontos]
                ys = [float(q[1]) for q in c.pontos]
                mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
                t = ((mx - px) * fx + (my - py) * fy) / f2
                ponto = (px + t * fx, py + t * fy)
                cargas = [{"pilar": "", "ponto": _xy(ponto), "fx": _tf(fx), "fy": _tf(fy)}]
                avisos.append(f"{planta}, cortina {c.nome}: menos de dois pilares na planta; a reação da laje vai "
                              "inteira na linha de ação, junto da cortina (D-1176)")
            por_nome[planta].setdefault("reacoes_cortina", []).append(
                {"cortina": c.nome, "ocorrencia": k, "fx": _tf(fx), "fy": _tf(fy), "ponto": _xy((px, py)),
                 "cargas": cargas})
            avisos.append(f"{planta}, cortina {c.nome}: reação das lajes {_tf(fx):g}; {_tf(fy):g} tf (FX; FY) "
                          f"vai ao caso EMPU do TQS em {len(cargas)} carga(s) concentrada(s) horizontal(is) "
                          "(D-1176)")


# ---------------------------------------------------------------------------------------- carga de empuxo solta (EMP.1)
def cargas_empuxo_da_planta(edificio, pav, avisos: list[str]) -> list[dict]:
    """EMP.1 (D-2274): as cargas de empuxo soltas da planta (`CargaEmpuxo`, como a do Modelador do TQS) no formato do
    pacote: pontos em cm, plantas base e topo pelo nome, pressões permanente (g) e acidental (q) na base e no topo em
    tf/m². O TQS liga a carga aos pilares a até 1 m (PARFOR.DAT): sem pilar perto, ela fica sem destino lá."""
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    saida = []
    for c in getattr(pav, "cargas_empuxo", ()) or ():
        base = nomes.get(c.pavimento_base_id)
        if base is None or len(c.pontos) != 2:
            avisos.append(f"{pav.nome}, empuxo {c.nome}: sem planta da base ou sem os dois pontos; não vai ao TQS")
            continue
        if int(c.caso) != 1:
            avisos.append(f"{pav.nome}, empuxo {c.nome}: caso de empuxo {c.caso}; a ida liga só um caso EMPU no TQS e "
                          "ele vai junto do caso 1 (D-2274)")
        saida.append({"nome": c.nome, "pontos": [_xy(q) for q in c.pontos], "base": base, "topo": pav.nome,
                      "g": [_tfm2(c.g_base), _tfm2(c.g_topo)], "q": [_tfm2(c.q_base), _tfm2(c.q_topo)]})
    return saida

