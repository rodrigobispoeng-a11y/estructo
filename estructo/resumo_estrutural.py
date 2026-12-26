"""R.8 (22/12/2026): o Resumo estrutural do edifício com o conteúdo do resumo estrutural do TQS (RESEST), no layout dos
relatórios do Estructo. Pedido do Eng. Rodrigo (22/12/2026): «relatório geral e resumo estrutural idêntico ao TQS
(mesmo conteúdo), vamos mudar apenas o layout».

As doze seções, na ordem do RESEST: Dados do edifício; Parâmetros de durabilidade; Modelo estrutural; Ações e
combinações; Estabilidade global; Comportamento em serviço (ELS); Parâmetros qualitativos; Parâmetros quantitativos;
Dimensionamento de armaduras; Verificação em incêndio; Consumo; Avisos e erros.

Nenhuma conta nova de engenharia: cada número vem do motor que já o calcula (consumo, somatório de cargas, grelhas e
pórtico do último global, estabilidade, flechas guardadas). O que ainda não foi calculado sai «Não calculada», como no
RESEST, nunca com um valor suposto; o link do topo calcula o que falta (`o_que_falta`, `calcular_o_que_falta`).
Sem Qt: devolve HTML para a janela única de Relatórios.
"""
from __future__ import annotations

import math
from html import escape

from estructo.modelo.elementos import ALVEOLAR, LAJE_PI

BITOLAS = ("5", "6.3", "8", "10", "12.5", "16", "20", "25", "32", "40")       # mm, as colunas do RESEST
ESPESSURA_REFERENCIA = 15.0        # cm, valor de referência da espessura média (RESEST)
FREQUENCIA_CRITICA = 3.5           # Hz, frequência crítica de referência (RESEST)
NAO_CALCULADA = "Não calculada"
VERIFIQUE = "Verifique este item."
SECOES = (("dados", "Dados do edifício"), ("durabilidade", "Parâmetros de durabilidade"),
          ("modelo", "Modelo estrutural"), ("acoes", "Ações e combinações"), ("estabilidade", "Estabilidade global"),
          ("els", "Comportamento em serviço (ELS)"), ("qualitativos", "Parâmetros qualitativos"),
          ("quantitativos", "Parâmetros quantitativos"), ("armaduras", "Dimensionamento de armaduras"),
          ("incendio", "Verificação em incêndio"), ("consumo", "Consumo"), ("avisos", "Avisos e erros"))
TITULO_COMBINACAO = (("ELU", "Estado limite último: vigas, lajes, pilares e fundações"),
                     ("característica", "Estado limite de serviço: combinações características (raras)"),
                     ("frequente", "Estado limite de serviço: combinações frequentes"),
                     ("quase permanente", "Estado limite de serviço: combinações quase permanentes (flechas)"))


# --------------------------------------------------------------------------------------------- dados
def _cr(ctx, chave):
    from estructo import criterios as cr
    e = ctx.edificio
    return cr.valor_efetivo(chave, ctx.projeto.criterios, e.norma, edificio=e.id).valor


def pavimentos_de_cima(edificio) -> list:
    return sorted(edificio.pavimentos, key=lambda p: -p.cota)


def pisos(edificio) -> list[tuple]:
    """(ocorrência, número do piso) de cima para baixo; o piso 0 é o mais baixo, como no RESEST."""
    inst = edificio.instancias()
    return [(i, k) for k, i in reversed(list(enumerate(inst)))]


def altura_total(edificio) -> float:
    cotas = [i.cota for i in edificio.instancias()]
    return max(cotas) - min(cotas) if cotas else 0.0


def _caixa(edificio, instancias) -> tuple[float, float]:
    """(lado em x, lado em y) do retângulo que envolve as plantas, em m."""
    from estructo.analitico.vento import _pontos
    pts, vistos = [], set()
    for i in instancias:
        if i.pavimento_id not in vistos:
            vistos.add(i.pavimento_id)
            pts += _pontos(edificio, i)
    if not pts:
        return 0.0, 0.0
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return max(xs) - min(xs), max(ys) - min(ys)


def esbeltez(edificio) -> list[tuple[str, int, float | None]]:
    """(parte, número de pisos, altura ÷ menor dimensão) da Torre Tipo e do Edifício. A torre tipo começa no piso
    abaixo do primeiro pavimento «Tipo» ou «Primeiro» (o piso de onde ele sobe), como no RESEST: numa obra com 22
    pisos e o primeiro tipo no piso 3, ele conta 20 pisos (2 a 21). Sem pavimento desses, é o edifício inteiro."""
    inst = edificio.instancias()
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    k = next((n for n, i in enumerate(inst) if tipos.get(i.pavimento_id) in ("Tipo", "Primeiro")), 0)
    saida = []
    for nome, parte in (("Torre tipo", inst[max(k - 1, 0):]), ("Edifício", inst)):
        menor = min(_caixa(edificio, parte)) if parte else 0.0
        h = parte[-1].cota - parte[0].cota if parte else 0.0
        saida.append((nome, len(parte), h / menor if menor > 0 else None))
    return saida


def pilares_do_pavimento(edificio, pavimento_id: str) -> list:
    """Os pilares que têm lance na planta, com o lance dela."""
    saida = []
    for p in edificio.pilares:
        la = p.lance(pavimento_id)
        if la is not None:
            saida.append((p, la))
    return saida


def _secao_do_lance(p, la) -> tuple:
    if la.poligono:
        x0, y0 = la.poligono[0]
        return ("poligonal",) + tuple((round(x - x0, 3), round(y - y0, 3)) for x, y in la.poligono)
    if la.abas:
        return (p.forma,) + tuple((round(a, 3), round(b, 3)) for a, b in la.abas)
    return (p.forma,) + tuple(sorted((round(la.b, 3), round(la.h, 3))))


def padronizacao(edificio, pav) -> dict[str, tuple[int, int]]:
    """Grupo → (número de elementos, número de variações): seções nos pilares e nas vigas, tipo e espessura nas
    lajes."""
    pil = pilares_do_pavimento(edificio, pav.id)
    return {"Pilares": (len(pil), len({_secao_do_lance(p, la) for p, la in pil})),
            "Vigas": (len(pav.vigas), len({(round(v.b, 3), round(v.h, 3)) for v in pav.vigas})),
            "Lajes": (len(pav.lajes), len({(x.tipo, round(x.espessura, 3)) for x in pav.lajes}))}


def vaos_medios(ctx, pav) -> tuple[float | None, float | None]:
    """(vigas, lajes) em m: a média dos vãos efetivos das vigas processadas (NBR 6118 14.6.2.4) e a média do menor vão
    das lajes da planta."""
    from estructo.analitico.flechas_grelha import largura_minima
    proc = (getattr(ctx.resultado, "vigas", None) or {}).get(pav.id)
    vaos = [v.efetivo(vp.entrada.secao_vao(v)[1]) for vp in (proc.vigas.values() if proc is not None else ())
            if vp.entrada is not None for v in vp.entrada.vaos]
    lajes = [largura_minima(x.contorno) for x in pav.lajes if len(x.contorno) >= 3]
    return (sum(vaos) / len(vaos) if vaos else None, sum(lajes) / len(lajes) if lajes else None)


def modelo_do_pavimento(edificio, pav) -> str:
    """O modelo estrutural da planta, com os nomes do RESEST."""
    if not pav.lajes:
        return "Pórtico somente de vigas" if pav.vigas else "Não processada"
    tipos = {x.tipo for x in pav.lajes}
    lajes = "nervuradas" if "Nervurada" in tipos else "treliçadas" if "Treliçada" in tipos else \
        "alveolares" if ALVEOLAR in tipos else "de painéis π" if LAJE_PI in tipos else "planas"
    return ("Pórtico" if edificio.modelo_estrutural == "VI" else "Grelha") + f" de lajes {lajes}"


def _modulos(snap) -> list[float]:
    """Os módulos (MPa) que o modelo usou: fator·Ecs de cada concreto (NBR 6118 8.2.8), sem os materiais rígidos."""
    from estructo.normas.materiais_6118 import modulo_secante
    if snap is None:
        return []
    return sorted({round(m.fator_e * modulo_secante(m.fck)) for m in snap.materiais if not m.id.endswith("_RIGID")})


def _portico(ctx):
    """O pórtico do último global, se o modelo não mudou; None sem ele."""
    if ctx.projeto is None:
        return None
    if not hasattr(ctx, "_portico_resumo"):
        from estructo import execucao_global as eg
        try:
            ctx._portico_resumo = eg.portico_guardado(ctx.projeto, ctx.edificio)
        except Exception:                          # noqa: BLE001 (sem o pórtico, os itens dele saem «Não calculada»)
            ctx._portico_resumo = None
    return ctx._portico_resumo


def cargas_do_piso(ctx, pav, consumo_pav) -> tuple[float, float]:
    """(carga aplicada com o peso dos pilares, peso dos pilares) de um piso, em kN característicos: o somatório das
    cargas da planta (`cargas.somatorios.somar`, peso próprio, permanentes e variáveis inteiras)."""
    from estructo.cargas import somatorios as sm
    s = sm.somar(ctx.projeto, ctx.edificio, pav.id, 1)
    ids = {p.id for p in ctx.edificio.pilares}
    pilares = sum(x.total for x in s.parcelas if x.elemento_id in ids and x.caso == "PP")
    return sum(s.por_caso().values()), pilares


def reacoes_da_grelha(ctx, pav) -> float | None:
    """Σ das reações verticais características da grelha da planta (100 % das variáveis), em kN."""
    from estructo.analitico import estabilidade as es
    proc = (getattr(ctx.resultado, "vigas", None) or {}).get(pav.id)
    if proc is None or proc.snapshot is None or not proc.resultados:
        return None
    casos = [c for c in es.casos_verticais(proc.snapshot) if c in proc.resultados]
    return es.carga_vertical(proc.resultados, casos) if casos else None


def reacoes_do_portico(ctx) -> float | None:
    from estructo.analitico import estabilidade as es
    portico = _portico(ctx)
    if portico is None:
        return None
    snap, resultados = portico[0], portico[1]
    casos = [c for c in es.casos_verticais(snap) if c in resultados]
    return es.carga_vertical(resultados, casos) if casos else None


def enchimentos(edificio) -> tuple[list[str], dict[str, dict[str, int]]]:
    """(dimensões, id do pavimento → {dimensão: quantidade de todas as repetições}): os vazios das nervuradas e os
    blocos das treliçadas, pela medida em planta em cm («47 x 47»), como no RESEST."""
    from estructo.modelo.enchimentos import pegada
    contagem: dict[str, dict[str, int]] = {}
    for pav in edificio.pavimentos:
        do_pav = contagem.setdefault(pav.id, {})
        for laje in pav.lajes:
            n = laje.nervura
            if n is None or not n.vazios:
                continue
            ex, ey = pegada(n.forma)
            for v in n.vazios:
                a, b = (v.medida_x or ex), (v.medida_y or ey)
                if n.forma.tipo == "bidirecional":        # cubeta cortada é a mesma cubeta (a obra compra a inteira)
                    a, b = ex, ey
                if a <= 0 or b <= 0:
                    continue
                nome = f"{a * 100:.0f} x {b * 100:.0f}"
                do_pav[nome] = do_pav.get(nome, 0) + max(int(pav.repeticoes or 1), 1)

    def ordem(t):
        a, b = t.split(" x ")
        return float(a), float(b)
    nomes = sorted({k for d in contagem.values() for k in d}, key=ordem)
    return nomes, contagem


def total_de_enchimentos(edificio) -> int:
    return sum(sum(d.values()) for d in enchimentos(edificio)[1].values())


def estabilidade_do(ctx):
    from estructo.analitico import estabilidade_guardada as eg
    if ctx.projeto is None:
        return None
    return eg.guardada(ctx.projeto, ctx.edificio)


def _conteudo(ctx) -> bytes | None:
    """O conteúdo do modelo para as flechas guardadas: um só durante a montagem da página (`pagina`), que pergunta por
    todos os pavimentos duas vezes; fora dela, o de agora."""
    from estructo import memoria_global as mg
    guardado = getattr(ctx, "_conteudo_da_pagina", None)
    if guardado is None:
        return mg.conteudo_do_modelo(ctx.projeto, ctx.edificio)
    if not guardado:
        guardado.append(mg.conteudo_do_modelo(ctx.projeto, ctx.edificio))
    return guardado[0]


def flechas_do(ctx, pav):
    from estructo.analitico import flechas_guardadas as fg
    if ctx.projeto is None:
        return None
    return fg.guardadas(ctx.projeto, ctx.edificio, pav.id, conteudo=_conteudo(ctx))


def o_que_falta(ctx) -> list[tuple[str, str]]:
    """[(o que é, id do pavimento ou "")] do que o resumo mostra e ainda não foi calculado para o modelo de agora."""
    if ctx.projeto is None or ctx.resultado is None:
        return []
    falta = [] if estabilidade_do(ctx) is not None else [("estabilidade", "")]
    falta += [("flechas", p.id) for p in pavimentos_de_cima(ctx.edificio)
              if p.lajes and p.id in (getattr(ctx.resultado, "vigas", None) or {}) and flechas_do(ctx, p) is None]
    return falta


def calcular_o_que_falta(ctx, aviso=None) -> list[str]:
    """Calcula e guarda a estabilidade global e as flechas que faltam; devolve as falhas. Pode levar minutos: chamar
    fora da linha da interface. `aviso(feitos, total, texto)`: o andamento."""
    from estructo.analitico import estabilidade_guardada as eg
    from estructo.analitico import flechas_guardadas as fg
    nomes = {p.id: p.nome for p in ctx.edificio.pavimentos}
    falta, falhas = o_que_falta(ctx), []
    for k, (o_que, pav_id) in enumerate(falta):
        titulo = "Estabilidade global" if o_que == "estabilidade" else f"Flechas do {nomes[pav_id]}"
        if aviso is not None:
            aviso(k, len(falta), titulo)
        try:
            if o_que == "estabilidade":
                eg.calcular(ctx.projeto, ctx.edificio)
            else:
                fg.calcular(ctx.projeto, ctx.edificio, pav_id)
        except Exception as erro:                  # noqa: BLE001 (um item que falha não tira os outros do resumo)
            falhas.append(f"{titulo}: {erro}")
    ctx.falhas_do_resumo = falhas
    if getattr(ctx, "_portico_resumo", None) is None and hasattr(ctx, "_portico_resumo"):
        del ctx._portico_resumo                    # R.14: a estabilidade resolve o pórtico; a página o procura de novo
    return falhas


# --------------------------------------------------------------------------------------------- apresentação
def _kv(pares) -> str:
    """Quadro de pares nome/valor, na largura da página (o «nome ..... valor» do RESEST)."""
    from estructo import relatorios_resultados as rr
    linhas = [f"<tr bgcolor='{rr.COR['linha_alt'] if k % 2 else rr.COR['linha']}'><td width='52%'>{escape(n)}</td>"
              f"<td><b>{v}</b></td></tr>" for k, (n, v) in enumerate(pares)]
    return f"<table class='t' cellspacing='0' width='100%'>{''.join(linhas)}</table>"


def _situacao(ok: bool | None, sim: str = "OK", nao: str = "Acima do limite") -> str:
    from estructo import relatorios_resultados as rr
    if ok is None:
        return "Não verificada"
    return f"<span style='color:{rr.COR['ok'] if ok else rr.COR['erro']}; font-weight:600'>{sim if ok else nao}</span>"


def _verifique() -> str:
    from estructo import relatorios_resultados as rr
    return f"<p style='color:{rr.COR['aviso']}; font-weight:600; margin:4px 0'>{VERIFIQUE}</p>"


def _sim(v) -> str:
    return "Sim" if v else "Não"


def _nome(p) -> str:
    return escape(p.nome) + (f" (×{p.repeticoes})" if (p.repeticoes or 1) > 1 else "")


def _dados(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e, n = ctx.edificio, rr._n
    obra = getattr(ctx.projeto, "obra", None)
    area = {p.id: cp.area / max(cp.repeticoes, 1) for p, cp in zip(pavimentos_de_cima(e), c.pavimentos)}
    linhas = [[escape(i.nome), str(k), n(i.pe_direito, 2), n(i.cota, 2), n(area.get(i.pavimento_id, 0.0), 2)]
              for i, k in pisos(e)]
    linhas.append(["<b>Total</b>", "", "", "", f"<b>{n(c.area, 2)}</b>"])
    dados = [("Título do edifício", escape(e.nome)),
             ("Cliente", escape(getattr(obra, "cliente", "") or "") or "—"), ("Norma em uso", escape(e.norma))]
    return ("<h3>Dados gerais</h3>" + _kv(dados) + "<h3>Pavimentos</h3>"
            + _kv([("Altura total do edifício (m)", n(altura_total(e), 2))])
            + rr._tabela(["Pavimento", "Piso", "Piso a piso (m)", "Cota (m)", "Área (m²)"], linhas,
                         ["left", "center", "right", "right", "right"])
            + rr._notas("A área do pavimento corresponde à área estruturada (projeção das peças em planta)."))


def cobrimentos(edificio) -> list[tuple[str, tuple, float, bool]]:
    """(elemento, cobrimentos adotados em cm, mínimo da tabela 7.2 em cm, atende): as linhas do RESEST. Nas lajes, o
    inferior e o superior."""
    from estructo.normas import durabilidade_6118 as du
    e = edificio

    def nominal(elemento, protendido=False):
        return du.cobrimento_nominal(e.caa_projeto, elemento, e.norma, protendido, e.controle_rigoroso).valor / 10.0

    def adotado(elemento, protendido=False):
        v = e.cobrimentos_usuario.get(elemento)
        return nominal(elemento, protendido) if v is None else float(v) / 10.0
    vp, lj = adotado("viga/pilar"), adotado("laje")
    linhas = [("Pilares", (vp,), nominal("viga/pilar")), ("Vigas", (vp,), nominal("viga/pilar")),
              ("Lajes convencionais", (lj, lj), nominal("laje"))]
    if any(getattr(p, "protendido", False) or p.rpus for p in e.pavimentos):
        lp = max(adotado("laje"), nominal("laje", True)) if "laje" not in e.cobrimentos_usuario else lj
        linhas.append(("Lajes protendidas", (lp, lp), nominal("laje", True)))
    return [(nome, adot, minimo, min(adot) >= minimo - 1e-9) for nome, adot, minimo in linhas]


def _durabilidade(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.normas import durabilidade_6118 as du
    e, n = ctx.edificio, rr._n
    nomes = {"I": "Fraca", "II": "Moderada", "III": "Forte", "IV": "Muito forte"}
    caa = e.caa_projeto
    minimo = du.classe_minima(caa)
    classes = [("Pilares", e.fck_pilares), ("Vigas e lajes", e.fck), ("Fundações", e.fck_fundacoes)]
    ok_c = [f >= minimo - 1e-9 for _g, f in classes]
    corpo = ["<h3>Classe de agressividade</h3>",
             _kv([("Classe de agressividade ambiental", f"{caa} - {nomes.get(caa, '')}")]),
             "<h3>Concreto</h3>", _kv([("Mínimo (MPa)", n(minimo, 0))]),
             rr._tabela(["Elemento", "Classe", "Situação"],
                        [[g, f"C{f:.0f}", _situacao(ok, nao="Abaixo do mínimo")]
                         for (g, f), ok in zip(classes, ok_c)], ["left", "center", "center"])]
    outros = [f"{escape(p.nome)}: " + ", ".join(
        t for t in (f"vigas e lajes C{p.fck:.0f}" if p.fck and p.fck != e.fck else "",
                    f"pilares C{p.fck_pilares:.0f}" if p.fck_pilares and p.fck_pilares != e.fck_pilares else "") if t)
        for p in pavimentos_de_cima(e) if (p.fck and p.fck != e.fck) or (p.fck_pilares
                                                                          and p.fck_pilares != e.fck_pilares)]
    if outros:
        corpo.append(rr._notas("Pavimentos com concreto diferente do geral: " + "; ".join(outros) + "."))
    cob = cobrimentos(e)
    corpo += ["<h3>Cobrimentos</h3>",
              rr._tabela(["Elemento", "Cobrimento (cm)", "Cobrimento mínimo (cm)", "Situação"],
                         [[nome, " / ".join(n(v, 1) for v in adot), n(m, 1), _situacao(ok, nao="Menor que o mínimo")]
                          for nome, adot, m, ok in cob], ["left", "center", "center", "center"]),
              rr._notas("Nas lajes, cobrimento inferior / superior.")]
    proprios = [f"{escape(v.nome)} ({escape(p.nome)})" for p in e.pavimentos for v in p.vigas
                if getattr(v, "cobrimento", None)]
    if proprios:
        corpo.append(rr._notas("Vigas com cobrimento próprio, diferente do geral: " + ", ".join(proprios) + "."))
    if not all(ok_c) or not all(x[3] for x in cob):
        corpo.append(_verifique())
    return "".join(corpo)


def _modelo(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.modelo import DESCRICAO_MODELO
    e = ctx.edificio
    pavs = pavimentos_de_cima(e)
    procs = getattr(ctx.resultado, "vigas", None) or {}
    pares = [("Modelo espacial global", escape(DESCRICAO_MODELO.get(e.modelo_estrutural, e.modelo_estrutural)))]
    if ctx.projeto is not None:
        p_delta = str(_cr(ctx, "p_delta_aplicar"))
        metodo = {"nunca": "γz", "sempre": "P-Δ", "0,95·γz sem limite": "γz, também acima de 1,3"}.get(
            p_delta, "γz; P-Δ quando γz > 1,3")
        pares += [("Flexibilização das ligações viga/pilar", _sim(float(_cr(ctx, "portico_flexibilizar_ligacoes")) >= 0.5)),
                  ("Modelo enrijecido para viga de transição",
                   _sim(float(_cr(ctx, "portico_transicao_multiplicador")) > 1.0)),
                  ("Método para análise de 2ª ordem global", metodo)]
    portico = _portico(ctx)
    e_portico = _modulos(portico[0]) if portico is not None else []

    def texto(valores):
        return "; ".join(rr._n(v, 0) for v in valores) or NAO_CALCULADA
    return ("<h3>Modelo global do edifício</h3>" + _kv(pares)
            + "<h3>Modelo dos pavimentos</h3>"
            + rr._tabela(["Pavimento", "Modelo estrutural", "Módulo adotado (MPa)"],
                         [[_nome(p), modelo_do_pavimento(e, p),
                           texto(_modulos(getattr(procs.get(p.id), "snapshot", None)))] for p in pavs],
                         ["left", "left", "right"])
            + _kv([("Módulo de elasticidade longitudinal do pórtico espacial (MPa)", texto(e_portico))])
            + rr._notas("Os módulos de elasticidade são os valores adotados na análise estrutural do edifício."))


def linhas_do_vento(projeto, edificio) -> list[tuple[str, float, float, float, float]]:
    """(caso, ângulo em graus, Ca, área de fachada em m², pressão média em kN/m²) por direção. A pressão é a dinâmica
    q = 0,613·Vk² (NBR 6123) média, ponderada pela área das faixas."""
    from estructo.analitico import vento as vt
    casos, _avisos = vt.casos_do_edificio(projeto, edificio)
    saida, vistos = [], set()
    for k in casos:
        if k.angulo in vistos:
            continue
        vistos.add(k.angulo)
        areas = [(f.largura * (f.z1 - f.z0), f.q) for f in k.forcas.faixas]
        total = sum(a for a, _q in areas)
        saida.append((vt.nome_do_caso(k.angulo, 0), math.degrees(k.angulo), k.forcas.ca, total,
                      sum(a * q for a, q in areas) / total if total > 0 else 0.0))
    return saida


def _acoes(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.modelo import vento as mv
    e, n = ctx.edificio, rr._n
    pavs = pavimentos_de_cima(e)
    corpo = ["<h3>Carga vertical</h3>",
             _kv([("Separação de carga permanente e variável", "Sim"),
                  ("Redução de sobrecargas", _sim(any(p.redutor_sobrecarga is not None and p.redutor_sobrecarga < 1.0
                                                      for p in pavs)))]), "<h3>Vento</h3>"]
    v = e.vento
    if v.informado:
        corpo.append(_kv([
            ("Velocidade básica V0 (m/s)", n(v.v0, 0)), ("Fator topográfico (S1)", n(v.s1, 2)),
            ("Categoria de rugosidade (S2)", f"{v.categoria} - {escape(mv.DESCRICAO_CATEGORIA.get(v.categoria, ''))}"),
            ("Classe da edificação (S2)", f"{v.classe} - {escape(mv.DESCRICAO_CLASSE.get(v.classe, ''))}"),
            ("Fator estatístico (S3)", n(v.s3, 2))]))
        if ctx.projeto is not None:
            linhas = [[escape(nome), n(ang, 1), n(ca, 2), n(area, 2), rr._g(q, "pressao", 3)]
                      for nome, ang, ca, area, q in linhas_do_vento(ctx.projeto, e)]
            corpo += [rr._tabela(["Caso", "Ângulo (°)", "Coef. arrasto", "Área (m²)",
                                  f"Pressão ({rr._u('pressao')})"], linhas,
                                 ["left", "right", "right", "right", "right"]),
                      rr._notas("Pressão dinâmica média na fachada, ponderada pela área das faixas (o coeficiente de "
                                "arrasto entra à parte).")]
    else:
        corpo.append("<p>Nenhum caso foi considerado (V0 não informado).</p>")
    corpo.append("<h3>Desaprumo global</h3>")
    desaprumo = ctx.projeto is not None and float(_cr(ctx, "desaprumo_no_portico")) >= 0.5
    corpo.append("<p>Considerado no pórtico espacial.</p>" if desaprumo else "<p>Nenhum caso foi considerado.</p>")
    empuxos = {k.caso for p in pavs for k in p.cargas_empuxo}
    corpo += ["<h3>Empuxo</h3>", _kv([("Número de casos independentes", str(len(empuxos)))]) if empuxos
              else "<p>Nenhum caso foi considerado.</p>", "<h3>Cargas adicionais</h3>"]
    corpo.append(rr._tabela(["Caso", "Natureza", "Descrição"],
                            [[escape(k.nome), escape(k.natureza), escape(k.descricao or "—")] for k in e.casos_carga],
                            ["left", "left", "left"])
                 if e.casos_carga else "<p>Nenhuma carga adicional foi considerada.</p>")

    def marca(x):
        return "Sim" if x else "-"
    corpo += ["<h3>Carregamentos nos pavimentos</h3>",
              rr._tabela(["Pavimento", "Temperatura", "Retração", "Protensão", "Dinâmica"],
                         [[_nome(p), marca(any(x.temperatura for x in p.vigas)), marca(any(x.retracao for x in p.vigas)),
                           marca(p.protendido or p.rpus or p.cabos_laje), "-"] for p in pavs],
                         ["left", "center", "center", "center", "center"]), "<h3>Combinações no modelo global</h3>"]
    portico = _portico(ctx)
    if portico is None:
        corpo.append(f"<p>{NAO_CALCULADA}: sem o pórtico do último processamento.</p>")
    else:
        combs = portico[2]
        nomes = dict(TITULO_COMBINACAO)
        ordem = [k for k, _t in TITULO_COMBINACAO] + sorted({x.finalidade for x in combs} - set(nomes))
        linhas = [[escape(k if k == "ELU" else f"ELS {k}"), escape(nomes.get(k, k)), str(q)] for k in ordem
                  if (q := sum(1 for x in combs if x.finalidade == k))]
        linhas.append(["<b>Total</b>", "", f"<b>{len(combs)}</b>"])
        corpo.append(rr._tabela(["Tipo", "Título", "Número de casos"], linhas, ["left", "left", "center"]))
    return "".join(corpo)


def maximos_da_estabilidade(rel) -> tuple[float | None, float | None, float | None]:
    """(γz, FAVt, α) máximos dos casos de vento e das combinações."""
    gz = [x.gama_z for x in rel.casos if x.gama_z is not None]
    fv = [x.favt for x in rel.combinacoes if x.favt is not None]
    al = [x.alfa.valor for x in rel.casos if x.alfa is not None]
    return max(gz, default=None), max(fv, default=None), max(al, default=None)


def _estabilidade(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    rel, n = estabilidade_do(ctx), rr._n
    if rel is None:
        return f"<p>{NAO_CALCULADA}.</p>"
    gz, fv, al = maximos_da_estabilidade(rel)
    corpo = ["<h3>Parâmetros de instabilidade</h3>",
             rr._tabela(["Parâmetro", "Valor máximo"], [["γz", n(gz, 2)], ["FAVt", n(fv, 2)], ["α", n(al, 2)]],
                        ["left", "right"]),
             rr._notas("Valores máximos. A avaliação detalhada está em «Estabilidade global», caso a caso.",
                       "γz: não considera os deslocamentos horizontais provocados pelas cargas verticais (casos de "
                       "vento).",
                       "FAVt: fator de amplificação dos esforços horizontais, que pode considerar os deslocamentos "
                       "horizontais das cargas verticais (combinações ELU, com a formulação do γz).")]
    adotado = rel.maior_gama_z[1] if rel.maior_gama_z is not None else None
    corpo.append("<h3>Avaliação e classificação da estrutura</h3>")
    if adotado is None:
        # γz sem valor numa combinação: ΔM ≥ M1 (instável) ou sem momento de tombamento; o maior dos calculados não
        # representa a combinação que falhou
        corpo.append("<p>Parâmetro adotado: não aplicável (sem ação horizontal ou combinação sem γz válido).</p>")
        return "".join(corpo) + (_verifique() if rel.casos else "")
    ok = adotado <= rel.limite_nos_fixos + 1e-9
    corpo.append(_kv([("Parâmetro adotado na análise do edifício", f"{n(adotado, 2)} ({_situacao(ok)})"),
                      ("Valor limite de referência", n(rel.limite_nos_fixos, 2)),
                      ("Tipo da estrutura", "Nós fixos" if ok else "Nós móveis")]))
    return "".join(corpo) + ("" if ok else _verifique())


def _vento_sintetico(d) -> str:
    """DIN.4: a tabela do vento sintético, com o critério dele ligado."""
    from estructo import relatorios_resultados as rr
    casos, n = [r for r in d.casos if r.sintetico is not None], rr._n
    if not casos:
        return ""
    linhas = []
    for r in casos:
        s = r.sintetico
        a = math.hypot(*s.aceleracao)
        linhas.append([escape(r.caso), n(s.centro, 2), n(s.aceleracao[0], 3), n(s.aceleracao[1], 3), n(r.limite, 3),
                       n(100.0 * math.hypot(*s.deslocamento), 2), n(a / r.aceleracao if r.aceleracao > 0.0 else None, 2)])
    return ("<h3>Vento sintético</h3>"
            + rr._tabela(["Caso", "Centro da rajada (m)", "Acel. X (m/s²)", "Acel. Y (m/s²)", "Limite (m/s²)",
                          "Desloc. flutuante (cm)", "Sintético/norma"], linhas, ["left"] + ["right"] * 6)
            + rr._notas("Resposta no tempo com 11 harmônicos de fases aleatórias (Franco) e o vento de um ano; valor característico de "
                        "20 sorteios (95\u00a0%). Estudo de conforto: a verificação é a da tabela anterior."))


def conforto_ao_vento(ctx, d) -> str:
    """Acelerações por caso de vento (NBR 6123:2023, 9.6) e, embaixo, os modos do edifício e o vento com resposta dinâmica.
    `d`: a `dinamica_vento.DinamicaDoVento` da estabilidade guardada; None: não calculada."""
    from estructo import relatorios_resultados as rr
    from estructo.analitico import dinamica_vento as dv
    from estructo.analitico.vento import nome_do_caso
    e, n, uf = ctx.edificio, rr._n, rr._u("forca")
    escala = "Escala de percepção humana: imperceptível, perceptível, incômoda, muito incômoda, intolerável."
    if not e.vento.informado:
        return "<p>Sem casos de vento.</p>"
    if d is None or not d.casos:
        return (rr._tabela(["Caso", "Aceleração X (m/s²)", "Aceleração Y (m/s²)", "Percepção humana"],
                           [[escape(nome_do_caso(k.angulo, 0)), "—", "—", "—"] for k in e.vento.casos],
                           ["left", "center", "center", "center"])
                + rr._notas("Acelerações máximas nas direções globais em cada caso de vento. Não calculadas: ligue a "
                            "análise dinâmica do vento nos critérios do edifício (Análise global) e calcule a "
                            "estabilidade global.", escala, *(f"Atenção: {escape(a.split(': ', 1)[-1])}." for a in getattr(d, "avisos", ()))))
    ok = all(r.ok for r in d.casos)
    corpo = [rr._tabela(
        ["Caso", "Modo", "Freq. (Hz)", "Acel. X (m/s²)", "Acel. Y (m/s²)", "Limite (m/s²)", "Percepção", "Situação"],
        [[escape(r.caso), str(r.modo), n(r.frequencia, 3), n(r.aceleracao_x, 3), n(r.aceleracao_y, 3), n(r.limite, 3),
          r.percepcao, _situacao(r.ok)] for r in d.casos],
        ["left", "center", "right", "right", "right", "right", "center", "center"]), "" if ok else _verifique(),
        rr._notas("Acelerações máximas dos pisos (no centro de massa) nas direções globais, com o vento de um ano, e limite "
                  f"para uso {d.uso} (NBR 6123, 9.6).", escala),
        _vento_sintetico(d),
        "<h3>Modos de vibração do edifício</h3>",
        rr._tabela(["Modo", "Frequência (Hz)", "Período (s)", "Tipo", "Massa em X (%)", "Massa em Y (%)", "Torção (%)"],
                   [[str(m.numero), n(m.frequencia, 3), n(1.0 / m.frequencia, 2), m.tipo[0].upper() + m.tipo[1:],
                     *(n(100.0 * q, 1) for q in m.participacao)] for m in d.modos.modos],
                   ["center", "right", "right", "center", "right", "right", "right"]),
        rr._notas(f"Massa total {n(d.modos.massa_total, 0)} t. Participação: massa efetiva do modo sobre a total."),
        "<h3>Vento com resposta dinâmica</h3>",
        rr._tabela(["Caso", "Vp (m/s)", "Vp/(f·L)", "Fator ξ", f"Média ({uf})", f"Flutuante ({uf})", f"Total ({uf})",
                    f"Estático ({uf})", "Dinâmico/estático"],
                   [[escape(r.caso), n(r.projeto.vp, 1), n(r.projeto.vp_fl, 3), n(r.projeto.xi, 2),
                     rr._g(sum(r.projeto.medias), "forca", 1), rr._g(sum(r.projeto.flutuantes), "forca", 1),
                     rr._g(sum(r.projeto.forcas), "forca", 1), rr._g(r.estatica, "forca", 1),
                     n(sum(r.projeto.forcas) / r.estatica if r.estatica > 0.0 else None, 2)] for r in d.casos],
                   ["left"] + ["right"] * 8)]
    no_portico = ctx.projeto is not None and dv.nivel_de_analise(ctx.projeto, e) == dv.FORCAS
    pela_estatica = ctx.projeto is None or dv.area_da_estatica(ctx.projeto, e)
    avisos = list(d.avisos)
    for r in d.casos:
        avisos += [a for a in r.avisos if a not in avisos]
    corpo.append(rr._notas(
        f"Modelo discreto da NBR 6123, 9.4, no modo de flexão de cada direção; amortecimento {n(100 * d.amortecimento, 1)} %. "
        + ("Nas forças, a área de cada piso sai da força estática dele, com a altura desde o piso mais baixo; as acelerações usam "
           "a fachada acima do terreno. " if pela_estatica else "")
        + ("Estas forças substituem as estáticas no pórtico." if no_portico else
           "O pórtico usa as forças estáticas (critério da análise dinâmica do vento)."), *(f"Atenção: {escape(a.split(': ', 1)[-1])}." for a in avisos)))
    return "".join(corpo)


def _els(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e, n, rel = ctx.edificio, rr._n, estabilidade_do(ctx)
    corpo, falhou = ["<h3>Deslocamentos horizontais</h3>"], False
    desl = list(rel.deslocamentos) if rel is not None else []
    if not desl:
        corpo.append(f"<p>{NAO_CALCULADA}.</p>")
    else:
        topo = max(desl, key=lambda d: abs(d.verificacao.topo) / d.verificacao.limite_topo)
        pisos_ = [(d.caso, p) for d in desl for p in d.verificacao.pisos if p.limite > 0]
        v = topo.verificacao

        def razao(h, d):
            return f"H/{h / abs(d):.0f}" if abs(d) > 1e-9 else "—"
        linhas = [["Topo do edifício", f"({razao(v.htot, v.topo)}) {n(abs(v.topo) * 100, 2)}", escape(topo.caso),
                   f"(H/{v.limites.topo:.0f}) {n(v.limite_topo * 100, 2)}", _situacao(v.ok_topo)]]
        falhou = not v.ok_topo
        hi = None
        if pisos_:
            caso, p = max(pisos_, key=lambda x: abs(x[1].relativo) / x[1].limite)
            hi = p.altura
            linhas.append(["Entre pisos", f"({razao(p.altura, p.relativo).replace('H/', 'Hi/')}) "
                           f"{n(abs(p.relativo) * 100, 2)}", escape(caso), f"(Hi/{v.limites.piso:.0f}) {n(p.limite * 100, 2)}",
                           _situacao(p.ok)])
            falhou = falhou or not p.ok
        corpo += [_kv([("Altura total do edifício - H (m)", n(v.htot, 2)), ("Altura entre pisos - Hi (m)", n(hi, 2))]),
                  rr._tabela(["Deslocamento", "Valor máximo (cm)", "Caso", "Referência (cm)", "Situação"], linhas,
                             ["left", "right", "left", "right", "center"])]
        if falhou:
            corpo.append(_verifique())
    corpo.append("<h3>Conforto perante o vento</h3>")
    corpo.append(conforto_ao_vento(ctx, getattr(rel, "dinamica", None)))
    corpo.append("<h3>Flechas nos pavimentos</h3>")
    linhas, fora = [], False
    for p in pavimentos_de_cima(e):
        if not p.lajes:
            continue
        fl = flechas_do(ctx, p)
        ver = fl.verificacoes.get("visual") if fl is not None else None
        lajes = [x for x in (ver.lajes if ver is not None else ()) if x.lim > 0]
        if not lajes:
            linhas.append([_nome(p), "—", "—", "—", NAO_CALCULADA, "—", _situacao(None)])
            continue
        x = max(lajes, key=lambda k: k.at / k.lim)
        fora = fora or not x.ok
        linhas.append([_nome(p), "Não linear", escape(ver.combinacao), escape(x.nome), n(x.at * 100, 2),
                       n(x.lim * 100, 2), _situacao(x.ok)])
    corpo += [rr._tabela(["Pavimento", "Análise", "Caso", "Laje", "Flecha máxima (cm)", "Flecha limite (cm)",
                          "Situação"], linhas, ["left", "center", "left", "center", "right", "right", "center"]),
              rr._notas("A laje de cada pavimento com a maior flecha em relação ao limite (aceitabilidade visual, NBR "
                        "6118, Tabela 13.3), na grelha não linear com a fluência.",
                        "As flechas das vigas não entram nesta tabela: estão no relatório de cada viga.")]
    if fora:
        corpo.append(_verifique())
    corpo += ["<h3>Vibrações nos pavimentos</h3>",
              _kv([("Frequência crítica de referência (Hz)", n(FREQUENCIA_CRITICA, 1))]),
              rr._tabela(["Pavimento", "Frequência mínima (Hz)", "Situação"],
                         [[_nome(p), NAO_CALCULADA, _situacao(None)] for p in pavimentos_de_cima(e)],
                         ["left", "center", "center"]),
              rr._notas("As vibrações são verificadas nos modos de vibração do visualizador de esforços.")]
    return "".join(corpo)


def _qualitativos(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e, n = ctx.edificio, rr._n
    pavs = pavimentos_de_cima(e)
    pad = {p.id: padronizacao(e, p) for p in pavs}
    linhas = []
    for p, cp in zip(pavs, c.pavimentos):
        area, np = cp.area / max(cp.repeticoes, 1), pad[p.id]["Pilares"][0]
        vv, vl = vaos_medios(ctx, p)
        linhas.append([_nome(p), n(area / np, 2) if np else "—", n(vv * 100, 1) if vv else "—",
                       n(vl * 100, 1) if vl else "—"])
    return ("<h3>Esbeltez do edifício</h3>"
            + rr._tabela(["", "Número de pisos", "Esbeltez"],
                         [[nome, str(q), n(x, 1)] for nome, q, x in esbeltez(e)], ["left", "center", "right"])
            + rr._notas("Torre tipo é a parte do edifício acima do primeiro pavimento «Tipo» ou «Primeiro», contada do "
                        "piso de onde ele sobe.", "Esbeltez é a altura dividida pela menor dimensão em planta.")
            + "<h3>Padronização de elementos</h3>"
            + rr._tabela(["Pavimento", "Pilares", "Vigas", "Lajes"],
                         [[_nome(p)] + [f"{a} / {b}" for a, b in pad[p.id].values()] for p in pavs],
                         ["left", "center", "center", "center"])
            + rr._notas("Número de elementos / número de variações (seções ou espessuras diferentes).")
            + "<h3>Densidade de pilares e vãos médios</h3>"
            + rr._tabela([("Pavimento", 1, 2), ("Densidade de pilares (m²)", 1, 2), ("Vão médio (cm)", 2, 1)], linhas,
                         ["left", "right", "right", "right"], cab2=["Vigas", "Lajes"])
            + rr._notas("Densidade de pilares é a área do pavimento dividida pelo número de pilares.",
                        "Vão médio: vão efetivo nas vigas; menor vão nas lajes."))


def _quantitativos(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e, n, g = ctx.edificio, rr._n, rr._g
    if ctx.projeto is None:
        return "<p>Os quantitativos de carga aparecem com o projeto aberto.</p>"
    pavs = {p.id: (p, cp) for p, cp in zip(pavimentos_de_cima(e), c.pavimentos)}
    cargas = {}
    for pid, (p, cp) in pavs.items():
        try:
            cargas[pid] = (*cargas_do_piso(ctx, p, cp), reacoes_da_grelha(ctx, p))
        except Exception:                          # noqa: BLE001 (a planta sem cargas legíveis não derruba a tabela)
            cargas[pid] = None
    linhas, soma, completo, com_reacao = [], [0.0, 0.0, 0.0, 0.0], True, True
    for i, k in pisos(e):
        cp = pavs[i.pavimento_id][1]
        area = cp.area / max(cp.repeticoes, 1)
        soma[2] += area
        if cargas[i.pavimento_id] is None:
            completo = com_reacao = False
            linhas.append([escape(i.nome), str(k), "—", "—", "—", n(area, 2), "—", "—"])
            continue
        q, pil, reac = cargas[i.pavimento_id]
        soma[0], soma[1] = soma[0] + q, soma[1] + pil
        if reac is not None:
            soma[3] += reac
        elif abs(q) > 1e-6:                        # piso carregado e sem grelha: a soma do edifício seria parcial
            com_reacao = False
        linhas.append([escape(i.nome), str(k), g(q, "forca"), g(pil, "forca"), g(q - pil, "forca"), n(area, 2),
                       g(q / area, "pressao", 3) if area > 0 else "—", g(reac, "forca")])
    if completo:
        linhas.append(["<b>Total</b>", "", *(f"<b>{t}</b>" for t in (
            g(soma[0], "forca"), g(soma[1], "forca"), g(soma[0] - soma[1], "forca"), n(soma[2], 2),
            g(soma[0] / soma[2], "pressao", 3) if soma[2] > 0 else "—", g(soma[3], "forca") if com_reacao else "—"))])
    uf = rr._u("forca")
    portico = reacoes_do_portico(ctx)
    esp = [[_nome(p), n(_so_do_piso(cp)[0] / cp.area * 100, 1) 
            if cp.area > 0 and _so_do_piso(cp)[0] > 0 else "—"] for p, cp in pavs.values()]
    return ("<h3>Distribuição de cargas</h3>"
            + _kv([(f"Soma de reações do pórtico espacial ({uf})",
                    g(portico, "forca") if portico is not None else NAO_CALCULADA)])
            + rr._tabela([("Pavimento", 1, 2), ("Piso", 1, 2), (f"Carga aplicada ({uf})", 3, 1), ("Área<br>(m²)", 1, 2),
                          (f"Carga média<br>({rr._u('pressao')})", 1, 2), (f"Soma de reações<br>({uf})", 1, 2)],
                         linhas, ["left", "center"] + ["right"] * 6, cab2=["Total", "PP pilares", "Líquida"])
            + rr._notas("Carga aplicada: soma das cargas da planta; a líquida desconta o peso próprio dos pilares. A "
                        "carga média é a total pela área.",
                        "A soma de reações é a da grelha do pavimento (com as cargas dos pilares que nascem nele, "
                        "quando há).",
                        "Todos os valores são característicos (não majorados) e incluem 100 % das cargas variáveis.")
            + "<h3>Espessuras médias</h3>" + _kv([("Valor de referência (cm)", n(ESPESSURA_REFERENCIA, 0))])
            + rr._tabela(["Pavimento", "Espessura média (cm)"], esp, ["left", "right"]))


def _armaduras(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e = ctx.edificio
    procs = getattr(ctx.resultado, "vigas", None) or {}

    def grupos(*chaves):
        linhas = [[escape(g.titulo), str(len(g.elementos)), rr.selo(g.situacao),
                   f'<a href="estructo:grupo/{g.chave}">Dimensionamento</a>']
                  for g in (ctx.grupo(k) for k in chaves) if g is not None]
        return rr._tabela(["Elementos", "Quantidade", "Pior situação", "Relatório"], linhas,
                          ["left", "center", "center", "left"]) if linhas else "<p>Sem elementos dimensionados.</p>"
    linhas = []
    for p in pavimentos_de_cima(e):
        proc = procs.get(p.id)
        if proc is None or not proc.vigas:
            linhas.append([_nome(p), "—", "—", "—"])
            continue
        linhas.append([_nome(p), str(len(proc.vigas)),
                       f'<a href="acao:diagramas/{next(iter(proc.vigas))}">Diagramas de solicitações</a>',
                       f'<a href="estructo:geral/vigas/{p.id}">Relatório geral de vigas</a>'])
    return ("<h3>Pilares</h3>" + grupos("pilares") + "<h3>Vigas</h3>"
            + rr._tabela(["Pavimento", "Vigas", "Diagramas", "Relatório"], linhas, ["left", "center", "left", "left"])
            + "<h3>Fundações</h3>" + grupos("sapatas", "blocos"))


def _incendio(ctx, c) -> str:
    inc = getattr(ctx.projeto, "incendio", None)
    trrf = int(getattr(inc, "trrf", 0) or 0)
    from estructo.incendio.relatorio import resumo_html
    return resumo_html(getattr(ctx.resultado, "incendio", None), trrf)


COLUNAS = ("Pilares", "Vigas", "Lajes", "Fundações", "Outros")


def _so_do_piso(cp) -> tuple[float, float, float]:
    """(concreto, fôrmas, aço) do pavimento sem as fundações e as contenções, que o RESEST lista em linhas próprias."""
    fora = ("Fundações", "Muros e cortinas")
    return tuple(sum(v for g, v in d.items() if g not in fora) for d in (cp.concreto, cp.forma, cp.aco))


def quadro_do_consumo(c, o_que: str) -> list[tuple[str, dict[str, float]]]:
    """[(pavimento ou pasta, {coluna: valor})] de `concreto`, `forma` ou `aco`, com as colunas do RESEST. Os pavimentos
    ficam sem as fundações e as contenções, que vêm depois em linhas próprias; o aço dos pilares é o da prumada."""
    linhas = []
    fund = cont = 0.0
    for cp in c.pavimentos:
        d = getattr(cp, o_que)
        linhas.append((cp.nome + (f" (×{cp.repeticoes})" if cp.repeticoes > 1 else ""),
                       {"Pilares": d.get("Pilares", 0.0), "Vigas": d.get("Vigas", 0.0), "Lajes": d.get("Lajes", 0.0),
                        "Fundações": 0.0, "Outros": d.get("Escadas", 0.0)}))
        fund, cont = fund + d.get("Fundações", 0.0), cont + d.get("Muros e cortinas", 0.0)
    if o_que == "aco":
        if c.aco_prumadas > 0:
            linhas.append(("Pilares (prumadas)", {"Pilares": c.aco_prumadas}))
        # detalhe sem pavimento que não é pilar (fundação ou contenção do edifício)
        for g, kg in c.aco_por_grupo.items():
            resto = kg - sum(cp.aco.get(g, 0.0) for cp in c.pavimentos)
            if g == "Fundações":
                fund += resto
            elif g == "Muros e cortinas":
                cont += resto
    linhas.append(("Muros e cortinas", {"Outros": cont}))
    linhas.append(("Sapatas e blocos", {"Fundações": fund}))
    return linhas


def _consumo(ctx, c) -> str:
    from estructo import relatorios_resultados as rr
    e, n = ctx.edificio, rr._n
    quadros = {k: quadro_do_consumo(c, k) for k in ("concreto", "forma", "aco")}

    def total(q):
        return {k: sum(d.get(k, 0.0) for _n, d in q) for k in COLUNAS}
    # concreto e fôrmas
    linhas = [[escape(nome)] + [n(a.get(k, 0.0), 2) for k in COLUNAS] + [n(b.get(k, 0.0), 1) for k in COLUNAS]
              for (nome, a), (_m, b) in zip(quadros["concreto"], quadros["forma"])]
    tc, tf = total(quadros["concreto"]), total(quadros["forma"])
    linhas.append(["<b>Total</b>"] + [f"<b>{n(tc[k], 2)}</b>" for k in COLUNAS] + [f"<b>{n(tf[k], 1)}</b>" for k in COLUNAS])
    corpo = ["<h3>Consumo de concreto e fôrmas</h3>",
             rr._tabela([("Pavimento", 1, 2), ("Concreto (m³)", 5, 1), ("Fôrmas (m²)", 5, 1)], linhas,
                        ["left"] + ["right"] * 10, cab2=list(COLUNAS) * 2), "<h3>Consumo de aço</h3>",
             rr.aviso_detalhes_fora(c)]
    # aço
    areas = {cp.nome + (f" (×{cp.repeticoes})" if cp.repeticoes > 1 else ""): cp.area for cp in c.pavimentos}
    ta = total(quadros["aco"])
    if c.aco > 0:
        linhas = [[escape(nome), n(areas[nome], 2) if nome in areas else "—"] + [n(d.get(k, 0.0), 0) for k in COLUNAS]
                  for nome, d in quadros["aco"]]
        linhas.append(["<b>Total</b>", f"<b>{n(c.area, 2)}</b>"] + [f"<b>{n(ta[k], 0)}</b>" for k in COLUNAS])
        corpo += [rr._tabela([("Pavimento", 1, 2), ("Área (m²)", 1, 2), ("Aço (kgf)", 5, 1)], linhas,
                             ["left"] + ["right"] * 6, cab2=list(COLUNAS)),
                  rr._notas("Aço dos detalhes já gerados, com as perdas. Escadas na coluna Outros; o aço dos pilares é "
                            "o da prumada inteira.")]
    else:
        corpo.append("<p>Sem detalhes de armadura gerados: o aço aparece depois de «Gerar detalhamento».</p>")

    # resumo e taxas
    def taxa(v, base, casas=2):
        return n(v / base, casas) if base > 0 and v > 0 else "—"
    somas = {k: {nome: sum(d.values()) for nome, d in q} for k, q in quadros.items()}
    linhas = []
    for nome, _d in quadros["aco"]:
        vc, vf, va = (somas[k].get(nome, 0.0) for k in ("concreto", "forma", "aco"))
        a = areas.get(nome, 0.0)
        linhas.append([escape(nome), n(vc, 2), taxa(vc, a), n(vf, 1), taxa(vf, a), n(va, 0), taxa(va, a), taxa(va, vc)])
    linhas.append(["<b>Total</b>", f"<b>{n(c.concreto, 2)}</b>", taxa(c.concreto, c.area), f"<b>{n(c.forma, 1)}</b>",
                   taxa(c.forma, c.area), f"<b>{n(c.aco, 0)}</b>", taxa(c.aco, c.area), taxa(c.aco, c.concreto)])
    corpo += ["<h3>Resumo do consumo e taxas</h3>",
              rr._tabela([("Pavimento", 1, 2), ("Concreto", 2, 1), ("Fôrmas", 2, 1), ("Aço", 3, 1)], linhas,
                         ["left"] + ["right"] * 7, cab2=["m³", "m³/m²", "m²", "m²/m²", "kgf", "kgf/m²", "kgf/m³"]),
              rr._notas("Os valores das taxas são divididos pela área do pavimento e pelo volume de concreto.")]
    # bitolas
    if c.aco > 0:
        extras = [b for b in sorted(c.aco_por_bitola, key=float) if b not in BITOLAS]
        colunas = sorted([*BITOLAS, *extras], key=float)
        linhas = [[_nome_cp(cp)] + [n(cp.aco_por_bitola.get(b, 0.0), 0) for b in colunas] for cp in c.pavimentos]
        resto = {b: c.aco_por_bitola.get(b, 0.0) - sum(cp.aco_por_bitola.get(b, 0.0) for cp in c.pavimentos)
                 for b in colunas}
        if sum(resto.values()) > 0.5:
            linhas.append(["Pilares (prumadas) e gerais"] + [n(max(resto[b], 0.0), 0) for b in colunas])
        linhas.append(["<b>Total</b>"] + [f"<b>{n(c.aco_por_bitola.get(b, 0.0), 0)}</b>" for b in colunas])
        corpo += ["<h3>Consumo de aço por bitola (kgf)</h3>",
                  rr._tabela([("Pavimento", 1, 2), ("Bitola (mm)", len(colunas), 1)], linhas,
                             ["left"] + ["right"] * len(colunas), cab2=[b.replace(".", ",") for b in colunas])]
    corpo += ["<h3>Consumo de enchimentos de lajes</h3>", tabela_de_enchimentos(e),
              "<p>Resumo completo e estimativa de custo: <a href='estructo:materiais'>Resumo de plantas e materiais</a>."
              "</p>"]
    return "".join(corpo)


def _nome_cp(cp) -> str:
    return escape(cp.nome) + (f" (×{cp.repeticoes})" if cp.repeticoes > 1 else "")


def tabela_de_enchimentos(edificio) -> str:
    """Quantidade de enchimentos e cubetas por medida (cm) em cada pavimento (RESEST e RESDES). As medidas vão em
    linhas quando são muitas, para a tabela caber na folha."""
    from estructo import relatorios_resultados as rr
    nomes, cont = enchimentos(edificio)
    if not nomes:
        return "<p>Não há enchimentos definidos.</p>"
    pavs = [p for p in pavimentos_de_cima(edificio)]
    if len(nomes) <= 8:
        linhas = [[_nome(p)] + [str(cont[p.id].get(k, 0)) for k in nomes] + [str(sum(cont[p.id].values()))] for p in pavs]
        linhas.append(["<b>Total</b>"] + [f"<b>{sum(cont[p.id].get(k, 0) for p in pavs)}</b>" for k in nomes]
                      + [f"<b>{sum(sum(d.values()) for d in cont.values())}</b>"])
        return rr._tabela([("Pavimento", 1, 2), ("Enchimentos (cm)", len(nomes), 1), ("Total", 1, 2)], linhas,
                          ["left"] + ["right"] * (len(nomes) + 1), cab2=nomes)
    linhas = []
    for p in pavs:
        if cont[p.id]:
            linhas.append(_nome(p))
            linhas += [[k, str(cont[p.id][k])] for k in nomes if k in cont[p.id]]
    linhas.append(["<b>Total</b>", f"<b>{sum(sum(d.values()) for d in cont.values())}</b>"])
    return rr._tabela(["Enchimento (cm)", "Quantidade"], linhas, ["left", "right"])


def _avisos(ctx, c) -> str:
    from estructo import relatorio_global as rg
    from estructo import relatorios_resultados as rr
    lista = rg.ocorrencias(ctx.edificio, ctx.resultado)
    q = rg.contagem(lista)
    corpo = ["<h3>Quantitativo</h3>",
             rr._tabela(["Classificação", "Quantidade"],
                        [["Aviso / leve", str(q[rg.AVISO])],
                         ["Sem dimensionamento / médio", str(q[rg.SEM_DIMENSIONAMENTO])],
                         ["Erro / grave", str(q[rg.ERRO])]], ["left", "center"])]
    graves: dict[tuple[str, str], list[str]] = {}
    for o in lista:
        if o.gravidade == rg.ERRO:
            graves.setdefault((o.etapa, o.mensagem), []).append(" ".join(x for x in (o.elemento, f"({o.local})") if x))
    if graves:
        corpo += ["<p>Existem mensagens de erros graves:</p>",
                  rr._tabela(["Etapa", "Mensagem", "Onde"],
                             [[escape(etapa), escape(rr._texto_de_tela(m)),
                               escape(", ".join(onde[:6]) + (f" e mais {len(onde) - 6}" if len(onde) > 6 else ""))]
                              for (etapa, m), onde in graves.items()], ["left", "left", "left"])]
    corpo.append(rr._notas("A lista completa está na aba «Ocorrências» desta janela e na Central de avisos."))
    return "".join(corpo)


_MONTAR = {"dados": _dados, "durabilidade": _durabilidade, "modelo": _modelo, "acoes": _acoes,
           "estabilidade": _estabilidade, "els": _els, "qualitativos": _qualitativos, "quantitativos": _quantitativos,
           "armaduras": _armaduras, "incendio": _incendio, "consumo": _consumo, "avisos": _avisos}


def pagina(ctx) -> str:
    """O Resumo estrutural inteiro. Uma seção que falha diz o motivo no lugar dela e não derruba as outras."""
    ctx._conteudo_da_pagina = []             # R.14: o conteúdo do modelo se converte uma vez por página
    try:
        return _pagina(ctx)
    finally:
        ctx._conteudo_da_pagina = None


def _pagina(ctx) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.consumo import Consumo, ConsumoPavimento, consumo_do_edificio
    e = ctx.edificio
    corpo = [f"<h1>Resumo estrutural — {escape(e.nome)}</h1>",
             f"<p class='sub'>{len(e.pavimentos)} pavimento(s) · {len(e.pilares)} pilar(es) · altura "
             f"{rr._n(altura_total(e), 2)} m · {escape(e.norma)}</p>"]
    falta = o_que_falta(ctx)
    acoes = [("pdf", "", "Exportar PDF"), ("comparar", "", "Comparar o consumo com outros edifícios")]
    if falta:
        acoes.insert(0, ("calcular_resumo", "", "Calcular estabilidade, deslocamentos e flechas"))
    corpo.append(rr.barra_de_acoes(*acoes))
    if falta:
        corpo.append(rr._notas(f"{len(falta)} item(ns) deste resumo ainda não calculado(s) para o modelo atual."))
    for f in getattr(ctx, "falhas_do_resumo", ()) or ():
        corpo.append(f"<p style='color:{rr.COR['aviso']}'>{escape(f)}</p>")
    corpo.append("<h2>Conteúdo</h2><p>" + "<br>".join(
        f"<a href='#{chave}'>{k}. {titulo}</a>" for k, (chave, titulo) in enumerate(SECOES, 1)) + "</p>")
    medido = None
    try:
        c = medido = consumo_do_edificio(e)
    except Exception as erro:                      # noqa: BLE001 (sem o consumo, as áreas e os volumes saem zerados)
        corpo.append(f"<p style='color:{rr.COR['aviso']}'>Consumo de materiais indisponível: {escape(str(erro))}</p>")
        c = Consumo([ConsumoPavimento(p.nome, p.repeticoes or 1, 0.0) for p in pavimentos_de_cima(e)])
    if ctx.projeto is None:
        corpo.append("<p class='sub'>Materiais, cargas e combinações aparecem com o projeto aberto.</p>")
    for k, (chave, titulo) in enumerate(SECOES, 1):
        corpo.append(f"<a name='{chave}'></a><h2>{k}. {titulo}</h2>")
        try:
            corpo.append(_MONTAR[chave](ctx, c))
        except Exception as erro:                  # noqa: BLE001 (a página não cai por uma seção)
            corpo.append(f"<p style='color:{rr.COR['aviso']}'>Seção indisponível: {escape(str(erro))}</p>")
    corpo.append(_complementos(ctx, medido))
    return rr._pagina("".join(corpo))


def _complementos(ctx, consumo=None) -> str:
    """O que o Estructo já mostrava no resumo além do RESEST: situação dos grupos com a conferência, as seções gerais
    do memorial (materiais e coeficientes), os gráficos do consumo com o custo e a comparação com a base de índices."""
    from estructo import relatorios_resultados as rr
    e = ctx.edificio
    corpo = ["<h2>Complementos</h2><h3>Situação dos grupos</h3>",
             rr._tabela(["Grupo", "Elementos", "Pior situação", "Conferência"],
                        [[f'<a href="estructo:grupo/{g.chave}">{g.titulo}</a>', str(len(g.elementos)),
                          rr.selo(g.situacao), rr._conferencia(ctx, g)] for g in ctx.grupos],
                        ["left", "center", "center", "left"])]
    if ctx.projeto is not None:
        try:
            from estructo.aplicacoes.memorias import secoes_gerais
            corpo.append(rr.html_da_memoria(secoes_gerais(ctx.projeto, e)))
        except Exception as erro:                  # noqa: BLE001 (a página não cai por uma seção)
            corpo.append(f"<p style='color:{rr.COR['aviso']}'>Seções gerais indisponíveis: {escape(str(erro))}</p>")
    try:
        precos = None
        if ctx.projeto is not None:
            from estructo.consumo import precos_do_projeto
            precos = precos_do_projeto(ctx.projeto, e)
        corpo.append(rr._consumo_html(e, precos, consumo))
        if getattr(ctx, "caminho_base", ""):
            from estructo import base_indices as bi
            from estructo.comparacao_edificios import indices_do_edificio
            corpo.append(bi.faixa_html(indices_do_edificio(e), bi.ler(ctx.caminho_base), ctx.caminho_base))
    except Exception as erro:                      # noqa: BLE001 (a página não cai pelo consumo)
        corpo.append(f"<p style='color:{rr.COR['aviso']}'>Consumo de materiais indisponível: {escape(str(erro))}</p>")
    return "".join(corpo)
