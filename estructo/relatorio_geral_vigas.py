"""R.8 (22/12/2026): o Relatório geral de vigas de um pavimento, com o conteúdo do RELGER do TQS no layout dos relatórios
do Estructo (pedido do Eng. Rodrigo, 22/12/2026: «mesmo conteúdo, vamos mudar apenas o layout»).

Para cada viga, os quadros do RELGER, um vão por linha em vez de um bloco de texto por vão: geometria e cargas; flexão
(esquerda, meio do vão e direita); cisalhamento; torção; reações de apoio; e a legenda. Momentos e reações são
característicos (o de cálculo ÷ γf), VSd e TSd são de cálculo, como no RELGER.

Nenhuma conta nova: tudo sai da viga processada (`vigas.processamento.VigaProcessada`). Só a torção desprezada
(TSd < 5 % de TRd2) refaz a seção equivalente e o TRd2 com `torcao.dimensionar`, porque o dimensionamento não a guarda.
O que o Estructo não calcula (armadura de tirante, momento imposto) sai «—». Sem Qt.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape

CM = 100.0
LEGENDA = (
    ("Geometria", (("L", "vão efetivo"), ("BCs, BCi", "mesa colaborante superior e inferior"),
                   ("Seção", "retangular, T ou L, pela mesa das lajes"),
                   ("Laje sup., inf.", "espessura da laje na face superior e na inferior"),
                   ("Eixo-topo, eixo-lateral", "distância da face superior e da lateral ao eixo"),
                   ("δ", "coeficiente de redistribuição à esquerda e à direita"))),
    ("Flexão", (("SRAS, SRAD", "seção retangular com armadura simples ou dupla"),
                ("STAS, STAD", "seção T com armadura simples ou dupla"), ("As", "armadura tracionada adotada, com a "
                 "parcela longitudinal da torção"), ("AsL", "armadura de compressão"),
                ("x/d, x/d máx", "profundidade relativa da linha neutra e o limite"), ("CG", "distância do centro da "
                 "armadura à face"), ("As apoio", "armadura positiva que chega ao extremo"),
                ("Esp.", "espaço livre entre as barras da camada"), ("Posição de M máx", "posição do momento máximo a partir do "
                 "eixo do apoio esquerdo"), ("LN", "profundidade da linha neutra no meio do vão"))),
    ("Cisalhamento", (("MdC", "modelo de cálculo (I ou II)"), ("θ", "ângulo da biela de compressão"),
                      ("Asw [C]", "armadura calculada para a cortante"), ("Asw mín", "armadura mínima"),
                      ("Asw [C+T]", "cortante mais torção, com a mínima"), ("Ramos", "número de ramos do estribo"),
                      ("AsTrt", "armadura transversal de tirante"), ("AsSus", "armadura de suspensão das vigas "
                       "apoiadas no vão"))),
    ("Torção", (("%dT", "limite de TRd2 abaixo do qual a torção é desprezada"), ("he", "espessura da parede "
                 "equivalente"), ("b-núc., h-núc.", "largura e altura do núcleo"), ("Asw-1R", "armadura de torção em um "
                 "ramo do estribo"), ("Asw mín", "armadura transversal mínima de torção"), ("Asl mín, Asl-b, Asl-h",
                 "armadura longitudinal mínima, no lado b e no lado h"), ("Biela", "compressão diagonal da cortante com "
                 "a torção (limite 1,00)"), ("Ad. plástica", "capacidade de adaptação plástica no vão"))),
    ("Reações", (("DEPEV", "distância do eixo do pilar ao eixo efetivo de apoio da viga"), ("Pilar", "segue, morre ou é "
                  "apoio em viga"), ("M.I.", "momento imposto máximo e mínimo"))),
)


@dataclass
class Flexao:
    """Uma seção de flexão da linha do vão, já nas unidades do relatório (kN·m; cm²; cm)."""
    m: float = 0.0
    as_: float = 0.0
    tipo: str = "—"
    barras: str = "—"
    as_comp: float = 0.0
    x_d: float | None = None
    x_d_max: float | None = None
    cg: float | None = None
    bc: float | None = None
    m_min: float | None = None
    as_min: float | None = None
    as_apoio: float | None = None
    espaco: float | None = None


@dataclass
class Vao:
    numero: int
    l: float                                       # m
    b: float
    h: float
    bcs: float
    secao: str
    laje_sup: float
    laje_inf: float
    lateral: str
    ln: float | None                               # cm
    posicao_max: float | None                          # cm
    esq: Flexao | None
    meio: Flexao | None
    dir: Flexao | None
    cisalhamento: list[dict] = field(default_factory=list)
    torcao: dict | None = None
    mensagens: list[str] = field(default_factory=list)
    bci: float = 0.0                               # m, D-3153


def _tipo(r) -> str:
    """SRAS, SRAD, STAS ou STAD, os códigos do RELGER. No momento negativo a mesa de cima está tracionada e a seção
    resistente é a retangular da alma, ou a T da mesa de baixo na viga invertida (D-3153)."""
    te = r.sec.bf > r.sec.bw + 1e-6 if r.positivo else r.sec.abas_inf > 1e-6
    return ("ST" if te else "SR") + ("AD" if r.armadura_dupla else "AS")


def _barras_na_secao(arm, face: str, s: float) -> list:
    from estructo.vigas.armacao import PRINCIPAL
    return [b for b in arm.barras if b.face == face and b.papel == PRINCIPAL and b.s0 - 1e-6 <= s <= b.s1 + 1e-6]


def _texto_barras(barras) -> str:
    soma: dict[float, int] = {}
    for b in barras:
        soma[b.phi] = soma.get(b.phi, 0) + b.qtd
    return " + ".join(f"{q}&nbsp;φ&nbsp;{phi:g}".replace(".", ",") for phi, q in sorted(soma.items(), reverse=True)) or "—"


def _pele_na_secao(pele: list) -> list:
    """As barras de pele da seção com mais delas (no meio de cada barra): os pedaços de um lado e do outro de um furo
    não somam (D-2701)."""
    secoes = [[b for b in pele if b.s0 <= (x.s0 + x.s1) / 2 <= b.s1] for x in pele]
    return max(secoes, key=lambda bs: sum(b.qtd for b in bs), default=[])


def _espaco(barras, bw: float, par, brita: float) -> float | None:
    """ah: o espaço livre entre as barras da camada mais cheia (`detalhamento.arranjar`), em cm."""
    from estructo.vigas import detalhamento as dt
    n = sum(b.qtd for b in barras)
    if n < 2:
        return None
    try:
        return dt.arranjar(n, max(b.phi for b in barras), bw, par.cobrimento * CM, par.phi_estribo, brita).ah
    except dt.ErroDetalhamento:
        return None


def _secao_do_apoio(res, nome: str, s: float, lado: str):
    """O negativo do apoio pelo lado do vão («dir.» = à direita do apoio, a esquerda do vão); sem a leitura por lado,
    o do apoio inteiro. Vale o rótulo do apoio mais perto de s (dois apoios podem ter o mesmo nome)."""
    for lista, rotulo in ((res.flexao_lados, f"Apoio {nome} ({lado})"), (res.flexao, f"Apoio {nome}")):
        achados = [x for x in lista if x.rotulo == rotulo]
        if achados:
            x = min(achados, key=lambda x: abs(x.s - s))
            return getattr(x, "do_meio", None) or x                      # D-4451: sem a As do outro lado
    return None


def _flexao(sf, res, arm, s: float, face: str, brita: float, dasl: float) -> Flexao | None:
    if sf is None:
        return None
    r, par = sf.resultado, res.parametros
    barras = _barras_na_secao(arm, face, s) if arm is not None else []
    return Flexao(max(sf.md if face == "inferior" else -sf.md, 0.0) / par.crit.gama_f, r.as_adotada + dasl, _tipo(r), _texto_barras(barras), r.as_comp, r.x_d,
                  sf.xd_lim if sf.xd_lim is not None else r.conc.xd_lim, r.d_linha, r.sec.bf,
                  r.md_min / CM / par.crit.gama_f, r.as_min, None, _espaco(barras, r.sec.bw, par, brita))


def _as_no_apoio(res, arm, apoio, vao_sf, extremo: bool, ms) -> float | None:
    """Armadura positiva exigida no apoio (18.3.2.4): no extremo, a que ancora RSd (`armacao.ancoragens`); no interno,
    As do vão/3, ou /4 se o negativo passa da metade do positivo."""
    if apoio is None or vao_sf is None:
        return None
    if extremo and arm is not None:
        achados = [a.as_calc for a in arm.ancoragens if "(inferior)" in a.rotulo
                   and a.rotulo.endswith(f"em {apoio.nome}")]
        if achados:
            return max(achados)
    fracao = 4.0 if any(abs(min(m, 0.0)) > 0.5 * vao_sf.md for m in ms) else 3.0
    return vao_sf.resultado.as_adotada / fracao


def _lajes(entrada, v, h: float, hf: float) -> tuple[float, float]:
    """(espessura da laje de cima, da de baixo) no vão, em m, pelos lados da viga (`lajes_lado`: s0, s1, lado, desnível
    do topo, espessura). A laje com a face inferior na da viga é a invertida (a de baixo)."""
    sup = inf = 0.0
    for s0, s1, _lado, desnivel, esp in entrada.lajes_lado:
        if min(s1, v.s1) - max(s0, v.s0) <= 1e-6:
            continue
        if abs(desnivel) + esp >= h - 1e-3 and abs(desnivel) > 1e-3:
            inf = max(inf, esp)
        else:
            sup = max(sup, esp)
    return (sup or (hf if not inf else 0.0)), inf


def _cisalhamento(t, v, suspensas) -> list[dict]:
    from estructo.vigas import cortante as ct
    c, est = t.cortante, t.estribos

    def linha(s0, s1, vsd, e):
        # a taxa calculada de cada faixa: com a cortante dela, Asw = (VSd − Vc)/(0,9·d·fywd), nunca negativa
        calc = c.asw_calc if e is est else max(vsd - c.vc, 0.0) / (c.fator * 0.9 * c.d * c.fywd) \
            if c.modelo == ct.MODELO_I else None
        total = max(calc or 0.0, e.por_ramo * e.ramos, e.total_min)
        sus = sum(max(q.rd, 0.0) / c.fywd for q in suspensas if s0 - 1e-6 <= q.s <= s1 + 1e-6)
        return {"xi": (s0 - v.s0) * CM, "xf": (s1 - v.s0) * CM, "vsd": vsd, "vrd2": c.vrd2, "modelo": c.modelo,
                "theta": c.theta, "asw": None if calc is None else calc * CM, "asw_min": c.asw_min * CM,
                "asw_ct": total * CM, "phi": e.phi, "s": e.s, "ramos": e.ramos, "suspensao": sus}
    if t.faixas:
        return [linha(s0, s1, abs(vsd), e) for s0, s1, vsd, e in t.faixas]
    return [linha(v.s0, v.s1, abs(t.vsd), est)]


def _torcao(t, res, b: float, h: float) -> dict | None:
    from estructo.vigas import torcao as tc
    par, r = res.parametros, t.torcao
    desprezada = r is None
    if desprezada:
        try:
            r = tc.dimensionar(b * CM, h * CM, t.cortante.conc, abs(t.tsd) * CM, t.cortante.theta, par.c1 * CM,
                               cortante=t.cortante, fywk=t.cortante.fywk, crit=par.crit)
        except ValueError:                         # seção fora do 17.5.1.4: a linha fica só com o TSd
            return {"tsd": abs(t.tsd), "desprezada": True}
    p = r.parede
    zero = desprezada
    return {"tsd": abs(t.tsd), "desprezada": desprezada, "trd2": r.trd2 / CM, "he": p.he, "b": p.lado_b, "h": p.lado_h,
            "a90": 0.0 if zero else r.a90 * CM, "asw_min": 0.0 if zero else r.rho_min * b * CM * CM,
            "asl_min": 0.0 if zero else r.asl_min * p.ue, "asl_b": 0.0 if zero else r.asl_face(True),
            "asl_h": 0.0 if zero else r.asl_face(False), "biela": r.interacao}


def vaos_da_viga(vp, suspensas=(), brita: float = 19.0) -> list[Vao]:
    """Os vãos da viga processada, com tudo o que os quadros mostram."""
    ent, res, arm = vp.entrada, vp.dimensionamento, vp.armacao
    corte = {t.vao: t for t in res.cortante}
    n, saida = len(ent.vaos), []
    for k, v in enumerate(ent.vaos):
        b, h = ent.secao_vao(v)
        t = corte.get(v.indice)
        dasl = t.torcao.asl_face(True) if t is not None and t.torcao is not None else 0.0
        meio_sf = next((x for x in res.flexao if x.rotulo == f"Vão {v.indice}"), None)
        lados = []
        for apoio, lado in ((v.apoio_esq, "dir."), (v.apoio_dir, "esq.")):
            lados.append(None if apoio is None else _secao_do_apoio(res, apoio.nome, apoio.centro, lado))
        ms = [x.md if x is not None else 0.0 for x in lados]
        esq, dir_ = (None if a is None else _flexao(sf, res, arm, min(max(a.centro, 0.0), ent.comprimento), "superior",
                                                    brita, dasl)
                     for a, sf in zip((v.apoio_esq, v.apoio_dir), lados))
        meio = _flexao(meio_sf, res, arm, meio_sf.s, "inferior", brita, dasl) if meio_sf is not None else None
        for f, apoio, extremo in ((esq, v.apoio_esq, k == 0), (dir_, v.apoio_dir, k == n - 1)):
            if f is not None:
                f.as_apoio = _as_no_apoio(res, arm, apoio, meio_sf, extremo, ms)
        sec = meio_sf.resultado.sec if meio_sf is not None else None
        bf = sec.bf / CM if sec is not None else b
        sup, inf = _lajes(ent, v, h, sec.hf / CM if sec is not None and bf > b + 1e-6 else 0.0)
        com_laje = {x[2] for x in ent.lajes_lado if min(x[1], v.s1) - max(x[0], v.s0) > 1e-6}
        inferior = ent.mesa_inf_vao(v)
        secao = "Retangular" if bf <= b + 1e-6 else "L" if len(com_laje) == 1 else "T"
        pele = [x for x in (arm.barras if arm is not None else ()) if x.face == "pele" and x.s0 < v.s1 - 1e-6
                and x.s1 > v.s0 + 1e-6]
        origem = v.apoio_esq.centro if v.apoio_esq is not None else v.s0
        saida.append(Vao(v.indice, v.efetivo(h), b, h, bf if bf > b + 1e-6 else 0.0, secao, sup, inf,
                         _texto_barras(_pele_na_secao(pele)), meio_sf.resultado.x if meio_sf is not None else None,
                         (meio_sf.s - origem) * CM if meio_sf is not None else None, esq, meio, dir_,
                         _cisalhamento(t, v, suspensas) if t is not None else [],
                         _torcao(t, res, b, h) if t is not None else None,
                         list(t.cortante.avisos) + (list(t.torcao.avisos) if t.torcao is not None else [])
                         if t is not None else [], b + inferior[0] if inferior is not None else 0.0))
    return saida


def situacao_do_apoio(edificio, pavimento_id: str, apoio) -> str:
    """«Segue» ou «Morre» do pilar na planta (o código Morte do RELGER); «Viga» no apoio indireto."""
    if apoio.tipo != "pilar":
        return "Viga"
    p = next((x for x in edificio.pilares if x.nome == apoio.nome), None)
    if p is None:
        return "—"
    ordem = [x.id for x in sorted(edificio.pavimentos, key=lambda x: x.cota)]
    acima = ordem[ordem.index(pavimento_id) + 1:] if pavimento_id in ordem else []
    pav = next(x for x in edificio.pavimentos if x.id == pavimento_id)
    return "Segue" if any(p.lance(i) is not None for i in acima) or (
        (pav.repeticoes or 1) > 1 and p.lance(pavimento_id) is not None) else "Morre"


# --------------------------------------------------------------------------------------------- apresentação
def _linhas_flexao(v: Vao) -> list[list[str]]:
    from estructo import relatorios_resultados as rr
    n, g = rr._n, rr._g
    linhas = []
    for nome, f in (("Esq.", v.esq), ("Meio", v.meio), ("Dir.", v.dir)):
        if f is None:
            linhas.append([str(v.numero), nome] + ["—"] * 13)
            continue
        linhas.append([str(v.numero), nome, g(f.m, "momento", 1), n(f.as_, 2), f.tipo, f.barras, n(f.as_comp, 2),
                       n(f.x_d, 2), n(f.x_d_max, 2), n(f.cg, 1), n(f.bc, 0), g(f.m_min, "momento", 2), n(f.as_min, 2),
                       n(f.as_apoio, 2), n(f.espaco, 1)])
    return linhas


def _viga_html(ctx, pav, vp, suspensas, brita: float) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.tqs.comparar_vigas import reacoes_por_apoio
    n, g, u = rr._n, rr._g, rr._u
    titulo = (f"<a name='{escape(vp.viga_id)}'></a><h2><a href='estructo:viga/{escape(vp.viga_id)}'>"
              f"{escape(vp.nome)}</a></h2>")
    if not vp.calculada or vp.entrada is None:
        return titulo + (f"<p style='color:{rr.COR['sem']}'>Sem dimensionamento: "
                         f"{escape(str(vp.erro or vp.erro_calculo or 'viga não processada'))}</p>")
    res, par = vp.dimensionamento, vp.dimensionamento.parametros
    viga = next((x for x in pav.vigas if x.id == vp.viga_id), None)
    vaos = vaos_da_viga(vp, suspensas, brita)
    rep = max(int(pav.repeticoes or 1), 1)
    reduz = any(t.cortante.vsd_asw is not None for t in res.cortante)

    def sim(x):
        return "Sim" if x else "Não"
    dados = [f"Engaste à esquerda: {sim(getattr(viga, 'engaste_inicio', False))}",
             f"à direita: {sim(getattr(viga, 'engaste_fim', False))}", f"Repetições: {rep}", f"Andares: {rep}",
             f"Redução da cortante no extremo: {sim(reduz)}", "Alternância de cargas: 1,00",
             f"Cobrimento: {n(par.cobrimento * CM, 1)} cm (adicional superior 0,0)",
             "Estrutura de nós " + ("móveis" if par.nos_moveis else "fixos")]
    corpo = [titulo, f"<p class='sub'>{' · '.join(dados)}</p>"]
    if vp.protensao is not None:
        corpo.append(rr._notas("Viga protendida: a flexão abaixo é a da armadura passiva; a protensão está na página "
                               "da viga."))
    corpo.append("<h3>Geometria e cargas</h3>" + rr._tabela(
        ["Vão", "L (m)", "B (m)", "H (m)", "BCs (m)", "BCi (m)", "Seção", "Laje sup. (m)", "Laje inf. (m)",
         "Eixo-topo (m)", "Eixo-lateral (m)", "δ esq. / dir."],
        [[str(v.numero), n(v.l, 2), n(v.b, 2), n(v.h, 2), n(v.bcs, 2), n(v.bci, 2), v.secao, n(v.laje_sup, 2),
          n(v.laje_inf, 2), n(v.h / 2, 2), n(v.b / 2, 3), f"{n(par.delta, 2)} / {n(par.delta, 2)}"] for v in vaos],
        ["center"] + ["right"] * 5 + ["center"] + ["right"] * 4 + ["center"]))
    um = u("momento")
    corpo.append("<h3>Flexão</h3>" + rr._tabela(
        ["Vão", "Seção", f"M ({um})", "As (cm²)", "Tipo", "Barras (mm)", "AsL (cm²)", "x/d", "x/d máx", "CG (cm)",
         "BCs (cm)", f"M mín ({um})", "As mín (cm²)", "As apoio (cm²)", "Esp. (cm)"],
        [ln for v in vaos for ln in _linhas_flexao(v)],
        ["center", "left", "right", "right", "left", "left"] + ["right"] * 9,
        larguras=[5, 6, 7, 6, 7, 12, 6, 5, 6, 5, 5, 8, 7, 8, 7]))
    corpo.append(rr._notas(" · ".join(
        f"Vão {v.numero}: M máx a {n(v.posicao_max, 0)} cm do apoio, LN {n(v.ln, 1)} cm, armadura lateral {v.lateral}"
        for v in vaos)))
    linhas = [[str(v.numero), f"{n(c['xi'], 0)} a {n(c['xf'], 0)}", g(c["vsd"], "forca"), g(c["vrd2"], "forca"),
               str(c["modelo"]), n(c["theta"], 0), n(c["asw"], 1), n(c["asw_min"], 1), n(c["asw_ct"], 1),
               f"{c['phi']:g}".replace(".", ","), n(c["s"], 1), str(c["ramos"]), "—", n(c["suspensao"], 1)]
              for v in vaos for c in v.cisalhamento]
    corpo.append("<h3>Cisalhamento</h3>" + rr._tabela(
        ["Vão", "Trecho (cm)", f"VSd ({u('forca')})", f"VRd2 ({u('forca')})", "MdC", "θ (°)", "Asw [C] (cm²/m)",
         "Asw mín (cm²/m)", "Asw [C+T] (cm²/m)", "φ (mm)", "Esp. (cm)", "Ramos", "AsTrt (cm²)", "AsSus (cm²)"], linhas,
        ["center", "center", "right", "right", "center", "center"] + ["right"] * 5 + ["center", "center", "right"]))
    linhas = []
    for v in vaos:
        x = v.torcao
        if x is None:
            continue
        if "trd2" not in x:
            linhas.append([str(v.numero), "—", g(x["tsd"], "momento")] + ["—"] * 12)
            continue
        fim = v.cisalhamento[-1]["xf"] if v.cisalhamento else v.l * CM
        linhas.append([str(v.numero), f"0 a {n(fim, 0)}", g(x["tsd"], "momento"), g(x["trd2"], "momento"),
                       n(par.torcao_limite_trd2 * 100, 0), n(x["he"], 1), n(x["b"], 1), n(x["h"], 1), n(x["a90"], 1),
                       n(x["asw_min"], 1), n(x["asl_min"], 1), n(x["asl_b"], 1), n(x["asl_h"], 1), n(x["biela"], 2),
                       "Não"])
    corpo.append("<h3>Torção</h3>" + rr._tabela(
        ["Vão", "Trecho (cm)", f"TSd ({um})", f"TRd2 ({um})", "%dT", "he (cm)", "b-núc. (cm)", "h-núc. (cm)",
         "Asw-1R (cm²/m)", "Asw mín (cm²/m)", "Asl mín (cm²)", "Asl-b (cm²)", "Asl-h (cm²)", "Biela", "Ad. plástica"],
        linhas, ["center", "center"] + ["right"] * 12 + ["center"]))
    avisos = [f"Vão {v.numero}: {escape(rr._texto_de_tela(m))}" for v in vaos for m in dict.fromkeys(v.mensagens)]
    if avisos:
        corpo.append(rr._notas(*avisos))
    linhas = []
    for k, (a, r) in enumerate(zip(vp.entrada.apoios, reacoes_por_apoio(vp, par.crit.gama_f)), 1):
        v = next((x for x in vp.entrada.vaos if x.apoio_esq is a or x.apoio_dir is a), vp.entrada.vaos[0])
        h = vp.entrada.secao_vao(v)[1]
        linhas.append([str(k), escape(a.nome), g(r[0], "forca") if r else "—", g(r[1], "forca") if r else "—",
                       n(a.largura, 2), n(max(a.largura / 2 - 0.3 * h, 0.0), 2),
                       situacao_do_apoio(ctx.edificio, pav.id, a), "—", "—"])
    corpo.append("<h3>Reações de apoio</h3>" + rr._tabela(
        ["Nº", "Apoio", f"Máxima ({u('forca')})", f"Mínima ({u('forca')})", "Largura (m)", "DEPEV (m)", "Pilar",
         "M.I. máx", "M.I. mín"], linhas,
        ["center", "left", "right", "right", "right", "right", "center", "center", "center"]))
    return "".join(corpo)


def pagina(ctx, pavimento_id: str = "") -> str:
    """O relatório geral de vigas do pavimento; sem ele, a lista dos pavimentos."""
    from estructo import relatorios_resultados as rr
    from estructo.vigas import armacao as am
    from estructo.vigas.processamento import cargas_indiretas
    e = ctx.edificio
    procs = getattr(ctx.resultado, "vigas", None) or {}
    pavs = [p for p in sorted(e.pavimentos, key=lambda p: -p.cota) if p.id in procs and procs[p.id].vigas]
    pav = next((p for p in pavs if p.id == pavimento_id), None)
    if pav is None:
        corpo = ["<h1>Relatório geral de vigas</h1>"]
        if pavimento_id:
            corpo.append("<p class='sub'>Sem vigas processadas neste pavimento.</p>")
        corpo.append(rr._tabela(["Pavimento", "Vigas", "Relatório"], [
            [escape(p.nome), str(len(procs[p.id].vigas)), f"<a href='estructo:geral/vigas/{p.id}'>Abrir</a>"]
            for p in pavs], ["left", "center", "center"]))
        return rr._pagina("".join(corpo))
    proc = procs[pav.id]
    indiretas = cargas_indiretas(proc)
    brita = am.ParametrosArmacao().brita
    ok = next((v for v in proc.vigas.values() if v.calculada), None)
    par = ok.dimensionamento.parametros if ok is not None else None
    corpo = [f"<h1>Relatório geral de vigas — {escape(pav.nome)}</h1>",
             f"<p class='sub'>{len(proc.vigas)} viga(s)" + (
                 f" · concreto C{par.fck:.0f} · aço CA-{par.fyk / 10:.0f}" if par is not None else "")
             + " · momentos e reações característicos; VSd e TSd de cálculo</p>",
             rr.barra_de_acoes(("pdf", "", "Exportar PDF")),
             "<p>" + " · ".join(f"<a href='#{escape(v.viga_id)}'>{escape(v.nome)}</a>" for v in proc.vigas.values())
             + "</p>"]
    for vp in proc.vigas.values():
        try:
            corpo.append(_viga_html(ctx, pav, vp, indiretas.get(vp.viga_id, ()), brita))
        except Exception as erro:                  # noqa: BLE001 (a viga que falha não tira as outras do relatório)
            corpo.append(f"<h2>{escape(vp.nome)}</h2><p style='color:{rr.COR['aviso']}'>Viga indisponível no relatório: "
                         f"{escape(str(erro))}</p>")
    corpo.append("<h2>Legenda</h2>")
    corpo.append(rr._tabela(["Símbolo", "Significado"],
                            [x for titulo, itens in LEGENDA for x in (titulo, *[[k, v] for k, v in itens])],
                            ["left", "left"], larguras=[22, 78]))
    return rr._pagina("".join(corpo))
