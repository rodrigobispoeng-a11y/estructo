"""P.6i3c: dados das aplicações de sapata (P.6a3b) e de viga alavanca (P.6a4d2c) a partir dos elementos lançados no
modelo; P.6c8d2: os do muro de arrimo (P.6c3), com o arranjo do cálculo
(D-270). A forma, os pilares, as alturas, o cobrimento, o fck e o aço vêm do modelo; o arranjo das barras vem de `base`
(bitola e espaçamento, com a quantidade refeita para cobrir a medida nova) ou, na malha inferior, do dimensionamento
quando houver (P.6i3d5c, `armadura`). Sem Qt.

Convenções das aplicações (as do SapataCalc):
- `SapataDados`: origem no centro da base, x ao longo de B; a malha "inferior_x" (barras em x) se distribui em L e a
  "inferior_y" em B.
- `AlavancaDados`: medidas ao longo da viga (B1, bx dos pilares, f, z) e transversais (A1, by), a divisa atrás do P1.
"""
from __future__ import annotations

import dataclasses
import math

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import sapata as sp_ap


def aco_do_fyk(fyk: float | None) -> str:
    """"50A" para CA-50 (fyk None ou 500 MPa) e "60A" para CA-60; outro valor é recusado."""
    if fyk is None or abs(float(fyk) - 500.0) < 1e-6:
        return "50A"
    if abs(float(fyk) - 600.0) < 1e-6:
        return "60A"
    raise ValueError(f"aço com fyk {fyk:g} MPa sem tabela de bitolas (só CA-50 e CA-60)")


def quantidade_no_vao(vao: float, s: float) -> tuple[int, float]:
    """Barras que cobrem o vão útil `vao` (m, de eixo a eixo das barras extremas) com espaçamento até `s`: n =
    ⌈vao / s⌉ + 1 e o espaçamento refeito vao / (n − 1) (≤ s). ValueError se o vão ou s não forem positivos."""
    if not (vao > 0 and s > 0):
        raise ValueError("vão e espaçamento das barras devem ser positivos")
    n = math.ceil(vao / s - 1e-9) + 1
    return n, vao / (n - 1)


def _malha(m: sp_ap.Malha, span: float, cob: float) -> sp_ap.Malha:
    n, s = quantidade_no_vao(span - 2 * cob - m.phi / 1000.0, m.s)
    return sp_ap.Malha(m.phi, n, s)


def _alinhado(pontos, eixo) -> bool:
    """O retângulo `pontos` (planta) tem os lados na direção `eixo` e na perpendicular: a área é o produto das
    extensões nas duas direções."""
    from estructo.geometria import poligonos as pg
    a0, a1 = _extensao(pontos, eixo)
    t0, t1 = _extensao(pontos, (-eixo[1], eixo[0]))
    return abs(abs(pg.area(list(pontos))) - (a1 - a0) * (t1 - t0)) <= 1e-6 * max(1.0, (a1 - a0) * (t1 - t0))


def dados_da_sapata(edificio, pavimento_id: str, sapata, base: sp_ap.SapataDados,
                    eixo_x: tuple[float, float] | None = None, armadura: dict | None = None) -> sp_ap.SapataDados:
    """`SapataDados` da sapata lançada. B e L são os lados da base na direção `eixo_x` (planta; padrão: o x local da
    sapata, que gira com ela) e na perpendicular; os pilares, as seções nas mesmas direções, com a origem no centro da
    base (na de divisa o pilar fica fora do centro); h = h1, h0 só na chanfrada (h0 < h1), com a folga da plataforma.
    Cobrimento e fck: os da sapata ou os do edifício (fundações, em contato com o solo). Malhas: as de `base` com a
    quantidade refeita (`quantidade_no_vao`); sem faixas e sem estribos (dependem do dimensionamento). ValueError sem
    pilar ou com a base fora das direções de `eixo_x`.

    P.6i3d5c: `armadura` {"x": arranjo, "y": arranjo} (`fundacoes.sapatas.flexao.Arranjo`, a envoltória de
    `calculo.ResultadoSapata.armadura`) substitui a malha inferior de partida na direção dela, com a bitola, a
    quantidade e o espaçamento do dimensionamento (a mesma largura útil: lado − 2·cobrimento − Ø). Só nos eixos da
    própria sapata (sem `eixo_x`): no alinhamento com a viga alavanca, B e L podem trocar de direção. Q.9g4: `armadura`
    também pode ser a envoltória do motor do SapataCalc ({"malhas", "faixas", "estribos"}, a associada)."""
    from estructo.modelo import sapatas as sm
    from estructo.modelo import placas_de_base
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.modelo.conjuntos_metalicos import perfis_do_pilar
    alinhar_com_viga = eixo_x is not None
    if eixo_x is None:
        eixo_x = (math.cos(sapata.angulo), math.sin(sapata.angulo))
    ex, ey = eixo_x, (-eixo_x[1], eixo_x[0])
    pilares, _locais = sm.secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    base_planta = sm.contorno_na_planta(sapata)
    if not _alinhado(base_planta, ex):
        raise ValueError(f"a sapata {sapata.nome} não tem os lados na direção da viga alavanca (o editor supõe a "
                         "sapata alinhada com a viga)" if alinhar_com_viga else
                         f"a base da sapata {sapata.nome} não é um retângulo nos eixos locais")
    a0, a1 = _extensao(base_planta, ex)
    t0, t1 = _extensao(base_planta, ey)
    uc, vc = (a0 + a1) / 2, (t0 + t1) / 2
    B, L = a1 - a0, t1 - t0
    secoes = [[(x * ex[0] + y * ex[1] - uc, x * ey[0] + y * ey[1] - vc)
               for x, y in sm.secao_do_pilar(edificio, p, pavimento_id)] for p in pilares]
    perfis = {p.nome: [[(x * ex[0] + y * ex[1] - uc, x * ey[0] + y * ey[1] - vc) for x, y in c] for c in cs]
              for p in pilares if (cs := perfis_do_pilar(edificio, p, pavimento_id))}
    placas = {p.nome: [q.levar(lambda c: (c[0] * ex[0] + c[1] * ex[1] - uc, c[0] * ey[0] + c[1] * ey[1] - vc)) for q in ps]
              for p in pilares if (ps := placas_de_base.do_pilar(edificio, p, sapata))}
    if placas and sm.viga_por_cima(next(q for q in edificio.pavimentos if q.id == pavimento_id), sapata) is not None:
        placas = {}                              # a placa assenta na viga alavanca: sai no detalhe dela (D-3556)
    cob = cobrimento_do_bloco(edificio, sapata)
    chanfrada = float(sapata.altura_borda) < float(sapata.altura) - 1e-9
    malhas = {}
    for chave, m in base.malhas.items():
        if chave.endswith("_x"):
            malhas[chave] = _malha(m, L, cob)
        elif chave.endswith("_y"):
            malhas[chave] = _malha(m, B, cob)
    faixas, estribos, externa = {}, None, "x"
    if armadura and "malhas" in armadura and not alinhar_com_viga:
        # Q.9g4: a envoltória do motor do SapataCalc (`fundacoes.sapatas.motor.envoltoria`, a associada) substitui
        # as malhas de partida, com as faixas sob os pilares e a malha de estribos do dimensionamento
        if armadura.get("falhas"):
            raise ValueError(f"{sapata.nome}: detalhe não gerado ({'; '.join(armadura['falhas'])})")
        malhas = dict(armadura["malhas"])
        faixas = dict(armadura.get("faixas") or {})
        estribos = armadura.get("estribos")
        externa = armadura.get("camada_externa") or "x"          # D-423: a de maior momento por baixo
    elif armadura and not alinhar_com_viga:
        for eixo in ("x", "y"):
            arr = armadura.get(eixo)
            if arr is not None:
                malhas[f"inferior_{eixo}"] = sp_ap.Malha(float(arr.phi), int(arr.n), float(arr.s))
    tqs = dict(getattr(sapata, "armadura_tqs", None) or {}) if not alinhar_com_viga else {}
    if tqs:
        # T.5N3e: as malhas de baixo, a camada de baixo e o cobrimento do desenho do TQS no lugar das do Estructo (o
        # detalhamento põe os números e as medidas do TQS, `tqs.armadura_sapatas.aplicar`); desenho fora do arranjo
        # (sem as duas malhas de baixo): a armação do Estructo, avisada no detalhamento e sem a trava
        from estructo.tqs.armadura_sapatas import malhas_do_tqs
        try:
            malhas, externa, cob, _av = malhas_do_tqs(tqs, B, L)
            faixas, estribos = {}, None
        except ValueError:
            tqs = {}
    return sp_ap.SapataDados(
        nome=sapata.nome, B=B, L=L, h=float(sapata.altura), h0=float(sapata.altura_borda) if chanfrada else None,
        cobrimento=cob, aco=aco_do_fyk(sapata.fyk),
        fck=float(sapata.fck) if sapata.fck is not None else float(edificio.fck_fundacoes), malhas=malhas,
        pilares=[(p.nome, s) for p, s in zip(pilares, secoes)],
        folga=float(sapata.folga) if chanfrada else None, faixas=faixas, estribos=estribos, camada_externa=externa,
        tqs=tqs, perfis=perfis, placas=placas)


def _extensao(pontos, direcao) -> tuple[float, float]:
    proj = [x * direcao[0] + y * direcao[1] for x, y in pontos]
    return min(proj), max(proj)


def dados_da_viga_alavanca(edificio, pavimento, va, base: av.AlavancaDados,
                           base_sapata2: sp_ap.SapataDados | None = None):
    """(`AlavancaDados`, `SapataDados` da sapata de equilíbrio ou None) da viga alavanca lançada. Medidas pela
    projeção na direção do eixo da viga (`sapatas.eixo_da_viga_alavanca`, do P1 ao equilíbrio) e na perpendicular:
    B1 e A1 da base da sapata de divisa, bx e by das seções dos pilares, f = da borda de trás da sapata (a divisa) à
    face do P1, z = comprimento do eixo. h1, h0 e o cobrimento da sapata de divisa; bw e hv da viga alavanca. O arranjo
    da viga (bitolas, estribos, pele) é o de `base`, com a quantidade da armadura principal e da de distribuição
    refeita em B1 e A1. A sapata 2 só existe quando o equilíbrio é uma sapata (com `base_sapata2`). ValueError com o
    motivo."""
    from estructo.modelo import placas_de_base
    from estructo.modelo import sapatas as sm
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.modelo.conjuntos_metalicos import perfis_do_pilar
    from estructo.modelo.elementos import Sapata
    sapatas = {s.id: s for s in getattr(pavimento, "sapatas", [])}
    s1 = sapatas.get(va.sapata_divisa)
    if s1 is None or not s1.pilares:
        raise ValueError(f"{va.nome}: a sapata de divisa não existe ou não tem pilar")
    eixo = sm.eixo_da_viga_alavanca(edificio, pavimento, va)
    if eixo is None:
        raise ValueError(f"{va.nome}: sem eixo (falta o equilíbrio)")
    (ax, ay), (bx_, by_) = eixo
    z = math.hypot(bx_ - ax, by_ - ay)
    if z <= 1e-9:
        raise ValueError(f"{va.nome}: o equilíbrio está sobre o P1")
    d, n = ((bx_ - ax) / z, (by_ - ay) / z), (-(by_ - ay) / z, (bx_ - ax) / z)
    por_id = {p.id: p for p in edificio.pilares}

    def pilar_av(pid):
        p = por_id.get(pid)
        if p is None:
            raise ValueError(f"{va.nome}: pilar inexistente ({pid})")
        sec = sm.secao_do_pilar(edificio, p, pavimento.id)
        if not _alinhado(sec, d):
            raise ValueError(f"{va.nome}: o {p.nome} não tem as faces na direção da viga alavanca")
        a0, a1 = _extensao(sec, d)
        t0, t1 = _extensao(sec, n)
        return av.Pilar(p.nome, a1 - a0, t1 - t0), a0

    p1, face_p1 = pilar_av(s1.pilares[0])
    base1 = sm.contorno_na_planta(s1)
    if not _alinhado(base1, d):
        raise ValueError(f"{va.nome}: a sapata {s1.nome} não tem os lados na direção da viga alavanca (o editor supõe "
                         "a sapata de divisa alinhada com a viga)")
    b0, b1 = _extensao(base1, d)
    t0, t1 = _extensao(base1, n)
    f = face_p1 - b0
    # a sapata de divisa lançada tem a face da divisa na face do P1 (`contorno_local`): a borda de trás, na direção da
    # viga, tem de ser essa face (f = 0), e o editor centra a sapata no eixo do P1 na transversal (`alavanca_desenho`)
    # sob pilar metálico, a sapata pode estar afastada da face dele (f > 0, MET.20s), com a divisa no lado oposto ao da viga
    u, v = sm.PARA_FORA.get(s1.lado_divisa, (0.0, 0.0))
    c, s = math.cos(s1.angulo), math.sin(s1.angulo)
    atras = (u * c - v * s) * d[0] + (u * s + v * c) * d[1] < -1.0 + 1e-6
    if abs(f) > 1e-6 and not (f > 0 and atras and perfis_do_pilar(edificio, por_id[s1.pilares[0]], pavimento.id)):
        raise ValueError(f"{va.nome}: a divisa da sapata {s1.nome} não fica atrás do {p1.id} na direção da viga "
                         "(a viga alavanca sai do lado oposto ao da divisa)")
    q0, q1 = _extensao(sm.secao_do_pilar(edificio, por_id[s1.pilares[0]], pavimento.id), n)
    if abs((t0 + t1) / 2 - (q0 + q1) / 2) > 1e-6:
        raise ValueError(f"{va.nome}: a sapata {s1.nome} não está centrada no {p1.id} na transversal da viga (o editor "
                         "supõe a sapata de divisa simétrica em relação ao eixo da viga)")
    s2 = sapatas.get(va.equilibrio)
    if s2 is not None:
        if not s2.pilares:
            raise ValueError(f"{va.nome}: a sapata de equilíbrio não tem pilar")
        id2 = s2.pilares[0]
    else:
        id2 = va.equilibrio
    p2, _ = pilar_av(id2)
    B1, A1 = b1 - b0, t1 - t0
    cob = cobrimento_do_bloco(edificio, s1)

    def arranjo(a, vao):
        if a is None:
            return None
        k, s = quantidade_no_vao(vao - 2 * cob - a.phi / 1000.0, a.s)
        return av.ArranjoBarras(a.phi, k, s)

    dados = dataclasses.replace(
        base, nome=va.nome, f=max(f, 0.0), p1=p1, p2=p2, z=z, B1=B1, A1=A1, h1=float(s1.altura),
        h0=float(s1.altura_borda), bw=float(va.b), hv=float(va.h), cobrimento=cob, aco=aco_do_fyk(s1.fyk),
        fck=float(s1.fck) if s1.fck is not None else float(edificio.fck_fundacoes),
        principal=arranjo(base.principal, B1), distribuicao=arranjo(base.distribuicao, A1))
    d2 = (dados_da_sapata(edificio, pavimento.id, s2, base_sapata2, eixo_x=d) if s2 is not None and base_sapata2
          else None)
    # MET.20p (D-3556): sob pilar metálico, a seção real dele e a placa de base, que assenta no topo da viga
    perfis, placas = {}, {}
    for pid, meio in ((s1.pilares[0], (ax, ay)), (id2, (bx_, by_))):
        def no_eixo(c, meio=meio):
            u, v = c[0] - meio[0], c[1] - meio[1]
            return u * d[0] + v * d[1], u * n[0] + v * n[1]
        p = por_id[pid]
        if not (cs := perfis_do_pilar(edificio, p, pavimento.id)):
            continue
        perfis[p.nome] = [[no_eixo(q) for q in c] for c in cs]
        if (ps := placas_de_base.do_pilar(edificio, p, va)):
            placas[p.nome] = [q.levar(no_eixo) for q in ps]
    if perfis:
        dados = dataclasses.replace(dados, perfis=perfis, placas=placas,
                                    alem=max(0.0, _extensao(sm.contorno_na_planta(sob), d)[1] - (bx_ * d[0] + by_ * d[1]) - p2.bx / 2)
                                    if isinstance(sob := sm.fundacao_do_equilibrio(pavimento, va), Sapata) and p2.id in perfis else 0.0)
        if d2 is not None:                       # a placa aparece no corte da viga, e não outra vez na sapata sem ela
            d2 = dataclasses.replace(d2, placas={})
    return dados, d2


def dados_do_muro(muro, resultado, edificio=None, pavimento_id: str | None = None):
    """P.6c8d2 (D-270): dados do detalhamento do muro (`aplicacoes.muro.MuroDados`) com o arranjo do cálculo
    (`fundacoes.muros.central.ResultadoMuro`, a envoltória das etapas) e os materiais com que ele foi calculado (fck,
    cobrimentos na face do solo e na livre, γc e γs; CA-50), lidos do próprio resultado, nunca do edifício atual.
    Cópias: o detalhamento não muda o muro nem o resultado. Com o edifício e o pavimento, leva a cota absoluta do topo
    (P.17m, as marcas de nível da seção com as cotas reais do edifício). Sem cálculo válido (ausente, com erro ou sem arranjo) é
    recusado: o arranjo não é dado do modelador."""
    import copy

    from estructo.aplicacoes import muro as am
    dim = None if resultado is None or resultado.erro is not None else resultado.dimensionamento
    if dim is None or dim.arranjo is None or not dim.etapas:
        raise ValueError(f"{muro.nome}: sem cálculo válido do muro; calcule-o antes de detalhar (Calcular muro)")
    mat = dim.etapas[0].trecho["materials"]           # os mesmos em todas as etapas (`dimensionamento._materiais`)
    cota_topo = None
    if edificio is not None and pavimento_id is not None:
        from estructo.modelo import niveis
        cota_topo = float(niveis.cotas_na_ocorrencia(edificio, muro, pavimento_id)["topo"])
    return am.MuroDados(copy.deepcopy(muro), copy.deepcopy(dim.arranjo), float(mat["fck"]), float(mat["cover_soil"]),
                        float(mat["cover_free"]), aco="CA-50", gama_c=float(mat["gamma_c"]),
                        gama_s=float(mat["gamma_s"]), cota_topo=cota_topo)
