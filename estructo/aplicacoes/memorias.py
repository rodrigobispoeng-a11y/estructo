"""P.9b: a memória (`estructo.memoria`) da sapata, da viga alavanca e do muro, primeiro corte. Sem Qt.

Hoje esses motores entregam o detalhamento (posições, avisos e, no muro, pendências); o dimensionamento chega com os
esforços (G04T/G10A; no muro, o dimensionamento do processamento). Por isso a memória traz o objeto, os dados, a
armadura adotada com a massa nominal e os avisos, e o elemento fica «NÃO VERIFICADO», com a pendência escrita: nada
é dado como atendido sem cálculo. Quando o dimensionamento chegar, cada verificação entra como bloco `Verificacao` na
seção própria, sem mudar o resto.

Massa nominal da barra: NBR 7480, ρ·π·ø²/4 (`desenho.ferros.massa_linear`), sem perdas (o acréscimo de perdas é da
tabela de aço da prancha, D-344).
"""
from __future__ import annotations

from estructo import memoria as me
from estructo.desenho.ferros import massa_linear, texto_bitola

PENDENCIA_DIMENSIONAMENTO = ("Dimensionamento e verificações ainda não calculados pelo programa: a armadura foi "
                             "informada e só o detalhamento foi gerado.")
COLUNAS_ACO = ["Posição", "ø (mm)", "Quant.", "Compr. unit. (cm)", "Compr. total (m)", "Massa (kg)"]


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _m(v) -> str:
    return me.NAO_INFORMADO if v is None else f"{_br(v)} m"


def _comprimento_cm(p) -> int | None:
    if hasattr(p, "comprimento_cm"):
        return p.comprimento_cm                      # muro: comprimento em m
    c = getattr(p, "comprimento", None)
    return c if isinstance(c, (int, float)) else None


def tabela_aco(posicoes) -> me.Tabela:
    """Quadro da armadura adotada: comprimento total e massa nominal por posição, com o total."""
    linhas, total = [], 0.0
    for p in posicoes:
        nome = getattr(p, "nome", "") or getattr(p, "N", "") or getattr(p, "papel", "")
        n = getattr(p, "quantidade", None)
        if n is None:                                # estribos da sapata: um por altura
            n = len(getattr(p, "alturas", []) or [])
        c = _comprimento_cm(p)
        if c is None:
            c = _comprimento_estribo(p)
        if c is None or not n:
            linhas.append([nome, texto_bitola(p.phi), str(n or "—"), "variável", "—", "—"])
            continue
        comp = n * c / 100.0
        massa = comp * massa_linear(p.phi)
        total += massa
        linhas.append([nome, texto_bitola(p.phi), str(n), str(round(c)), _br(comp), _br(massa)])
    return me.Tabela(list(COLUNAS_ACO), linhas, ["Total", "", "", "", "", _br(total)])


def _comprimento_estribo(p) -> int | None:
    """Estribo fechado da sapata: 2·(b + h) + 2 ganchos, com as alturas iguais; alturas diferentes → «variável»."""
    alturas = getattr(p, "alturas", None)
    if not alturas or len(set(alturas)) != 1:
        return None
    return 2 * (p.b + alturas[0]) + 2 * p.gancho


def _secoes(objeto: str, dados: list, posicoes, avisos) -> list:
    secoes = [me.Secao("Objeto e escopo", [me.Paragrafo(objeto)]),
              me.Secao("Dados de entrada", [me.ChaveValor(dados)]),
              me.Secao("Armadura e detalhamento", [tabela_aco(posicoes)])]
    if avisos:
        secoes.append(me.Secao("Avisos do detalhamento", [me.Aviso(me.limpar(a)) for a in avisos]))
    return secoes


def memoria_sapata(d, armacao, elemento_id: str = "") -> me.Memoria:
    """`d`: SapataDados; `armacao`: ArmacaoSapata (`sapata.detalhar`)."""
    forma = "trapezoidal" if d.h0 is not None else "retangular"
    dados = [("Elemento", d.nome), ("Forma", forma), ("B × L", f"{_br(d.B)} × {_br(d.L)} m"), ("h", _m(d.h)),
             ("h0 (borda)", _m(d.h0) if d.h0 is not None else "não se aplica"),
             ("Cobrimento", f"{_br(d.cobrimento * 100, 1)} cm"), ("Aço", d.aco),
             ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    posicoes = list(armacao.posicoes) + list(getattr(armacao, "estribos", None) or [])
    regras = ("pelas regras da família (SapataCalc)" if getattr(armacao, "compativel_sapatacalc", False) else
              "pelas regras da família (SapataCalc) com as hipóteses da D-382")
    objeto = (f"Sapata {d.nome}, {forma}: armadura de flexão detalhada {regras}. "
              "Ações, solo, verificações geotécnicas e dimensionamento entram com os esforços.")
    return me.Memoria(elemento_id or d.nome, f"Sapata {d.nome}", "Fundações", "",
                      _secoes(objeto, dados, posicoes, armacao.avisos), [], [PENDENCIA_DIMENSIONAMENTO])


def memoria_alavanca(d, posicoes, avisos, elemento_id: str = "") -> me.Memoria:
    """`d`: AlavancaDados; `posicoes, avisos`: o retorno de `alavanca.detalhar`."""
    dados = [("Elemento", d.nome), ("Sapata de divisa B1 × A1", f"{_br(d.B1)} × {_br(d.A1)} m"),
             ("h1 / h0", f"{_br(d.h1)} / {_br(d.h0)} m"), ("Viga bw × hv", f"{_br(d.bw)} × {_br(d.hv)} m"),
             ("Distância entre pilares z", _m(d.z)), ("Cobrimento", f"{_br(d.cobrimento * 100, 1)} cm"),
             ("Aço", d.aco), ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    objeto = (f"Sapata de divisa com viga alavanca {d.nome}: viga e sapata detalhadas pelas regras da família "
              "(SapataCalc). Reações, diagramas e verificações entram com os esforços.")
    return me.Memoria(elemento_id or d.nome, f"Viga alavanca {d.nome}", "Fundações", "",
                      _secoes(objeto, dados, posicoes, avisos), [], [PENDENCIA_DIMENSIONAMENTO])


def memoria_trecho_muro(d, detalhe, elemento_id: str = "") -> me.Memoria:
    """`d`: MuroDados; `detalhe`: DetalheTrecho (`muro.detalhar_trecho`). As pendências do detalhamento entram na
    lista de pendências, depois da do dimensionamento."""
    dados = [("Trecho", detalhe.nome), ("Comprimento", _m(detalhe.comprimento)),
             ("Cobrimento (solo / livre)", f"{_br(d.cobrimento_solo * 100, 1)} / {_br(d.cobrimento_livre * 100, 1)} cm"),
             ("Aço", d.aco), ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    objeto = (f"Muro de arrimo em L, trecho {detalhe.nome}: armadura detalhada pelas regras da família (MuroCalc). "
              "Empuxo, estabilidade e dimensionamento entram pelo processamento do edifício.")
    pend = [PENDENCIA_DIMENSIONAMENTO] + [me.limpar(p) for p in (detalhe.pendencias or [])]
    return me.Memoria(elemento_id or detalhe.nome, f"Muro {detalhe.nome}", "Muros", "",
                      _secoes(objeto, dados, detalhe.posicoes, detalhe.avisos), [], pend)


FAMILIAS_ESCADA = {"inferior": "longitudinal inferior", "negativa": "negativa", "distribuicao": "distribuição",
                   "reforco": "reforço do canto"}


def memoria_escada(doc) -> me.Memoria:
    """M.5 (28/11/2026): a escada armada por arranjo, sem esforços (a lisa com cálculo é a `_memoria_escada_lisa`; D-266, P.6g1: a verificação
    entra com os esforços validados, G04 e K.9d): a memória escreve o arranjo e deixa a verificação NÃO VERIFICADA,
    com a pendência, para o memorial não dar como atendida uma escada que não foi calculada."""
    app = doc.aplicacao or {}
    m = me.Memoria(app.get("escada_id") or doc.id, f"Escada {doc.nome}", "Escadas", doc.pavimento_id)
    linhas = []
    for p in app.get("pecas") or []:
        fam = FAMILIAS_ESCADA.get(p.get("familia"), str(p.get("familia", "")))
        linhas.append([f"N{p.get('marca')}", fam, texto_bitola(float(p.get("bitola", 0.0))),
                       f"c/{_br(float(p.get('espacamento', 0.0)) * 100, 0)}", str(p.get("quantidade", "")),
                       str(p.get("comprimento_cm", ""))])
    m.secoes.append(me.Secao("Arranjo da armação", [
        me.Paragrafo("Escada armada por arranjo (D-266), pela prancha de escadas do escritório; ancoragens pela "
                     "NBR 6118:2023, 9.4.2.4 (ℓb ≥ 25Ø) e distribuição pela 20.1 (≥ 20 % da principal e 0,9 cm²/m)."),
        me.Tabela(["Posição", "Família", "Bitola", "Espaçamento", "Quantidade", "C (cm)"], linhas)]))
    motivo = "escada armada por arranjo, sem esforços: a verificação entra com os esforços validados (G04, K.9d)"
    m.secoes.append(me.Secao("Verificação", [me.Verificacao(
        "Flexão e cortante do lance", None, None, "", "NBR 6118:2023, 17.2.2 e 19.4.1", me.NAO_VERIFICADO,
        observacao=motivo)]))
    m.pendencias.append(f"Escada {doc.nome}: {motivo}.")
    return m


def memoria_escada_especial(doc) -> me.Memoria:
    """K.9d5: a escada em L, em U ou helicoidal do modelo, com as verificações do cálculo que armou o detalhe, gravadas nele."""
    from estructo.unidades import KN_POR_TF
    app = doc.aplicacao or {}
    m = me.Memoria(app.get("escada_id") or doc.id, f"Escada {doc.nome}", "Escadas", doc.pavimento_id)
    e, par = app["dados"]["escada"], app["dados"]["parametros"]
    lances = f"{e['degraus']} + {e['degraus_2']}" if e["degraus_2"] else str(e["degraus"])
    largura, espessura = f"{_br(100 * e['largura'], 0)} cm", f"{_br(100 * e['espessura'], 0)} cm"
    if e.get("largura_2"):
        largura = f"{largura} e {_br(100 * e['largura_2'], 0)} cm"
    if e.get("espessura_patamar"):                         # VI.10e8: os lances e o patamar do modelo
        espessura = f"{espessura}; patamar, {_br(100 * e['espessura_patamar'], 0)} cm"
    revestimento, acidental = (f"{_br(e[k] / KN_POR_TF, 3)} tf/m²" + ("" if e.get(f"{k}_patamar") is None else
                                                                  f"; patamar, {_br(e[f'{k}_patamar'] / KN_POR_TF, 3)} tf/m²")
                               for k in ("revestimento", "acidental"))
    m.secoes.append(me.Secao("Dados e modelo", [
        me.ChaveValor([("Tipo", e["tipo"]), ("Largura", largura), ("Espessura", espessura),
                       ("Degraus", f"{lances}, espelho {_br(100 * e['espelho'], 1)} cm e piso {_br(100 * e['piso'], 1)} cm"),
                       ("Revestimento", revestimento), ("Acidental", acidental),
                       ("Pé / topo", f"{e['apoio_pe']} / {e['apoio_topo']}"), ("fck", f"{_br(e['fck'], 0)} MPa"),
                       ("Cobrimento", f"{_br(100 * par['cobrimento'], 1)} cm")]),
        me.Paragrafo("Análise elástica linear em elementos finitos de casca com os apoios indeslocáveis, seção bruta e a acidental por "
                     "partes; armaduras pela NBR 6118:2023 (D-2726 a D-2728 e D-2802).")]))
    verificacoes = []
    for v in app.get("verificacoes") or ():
        k, unidade = (KN_POR_TF, "tf/m") if v["grandeza"] == "V (kN/m)" else (1.0, v["grandeza"].partition("(")[2].rstrip(")"))
        s, r = v["solicitante"] / k, v["resistente"] / k
        # na armadura a necessária é a solicitante e a adotada, a resistente
        verificacoes.append(me.Verificacao(f"{v['nome']}: {v['grandeza'].partition(' (')[0]}", s, r, unidade, f"NBR 6118:2023, {v['item']}",
                                           me.ATENDE if s <= r * (1 + 1e-3) else me.NAO_ATENDE))
    m.secoes.append(me.Secao("Verificações", verificacoes))
    linhas = [[f"N{p['marca']}", f"{p['vista']}, {p['familia']}", texto_bitola(float(p["bitola"])),
               f"c/{_br(100 * float(p['espacamento']), 1)}" if p["espacamento"] else "avulsas", str(p["quantidade"]), str(p["comprimento_cm"])]
              for p in app.get("pecas") or ()]
    m.secoes.append(me.Secao("Arranjo da armação", [me.Tabela(["Posição", "Família", "Bitola", "Espaçamento", "Quantidade", "C (cm)"], linhas)]))
    return m


def _memoria_escada_lisa(doc) -> me.Memoria | None:
    """R.9: a escada lisa com cálculo (P.12c-escada4), pelas mesmas verificações da página dos Relatórios, com as barras do
    detalhe (também as ajustadas à mão); None sem os dados gravados ou sem cálculo (fica o arranjo, NÃO VERIFICADO)."""
    dados = (doc.aplicacao or {}).get("dados")
    if not dados:
        return None
    from estructo import relatorios_piscinas_escadas as rpp
    from estructo import resumos_piscinas_escadas as rpe
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.modelo import escadas as es
    d = ea.de_dict(dados)
    if es.tipo(d.escada) != "Lisa":
        return None
    r = rpe._da_lisa(d.escada, d.apoios, d.cobrimento, d.fck, {"escada_id": d.escada.id, "nome": d.escada.nome,
                                                                "tipo": "Lisa"}, d.parametros)
    if r.erro or not r.verificacoes:
        return None
    m = memoria_escada(doc)
    tabela = m.secoes[0].blocos[1:]                          # sem o parágrafo do arranjo sem esforços
    blocos = [me.Verificacao(
        v.nome, v.eta, None if v.eta is None else 1.0, "", v.fonte,
        me.ATENDE if v.estado == rpe.ATENDE else me.NAO_ATENDE,
        calculo=rpp._tela(v.detalhe).replace("≤?", "≤" if v.estado == rpe.ATENDE else ">")) for v in r.verificacoes]
    m.pendencias = []
    topo = r.armadura("Negativo do topo")
    if topo is not None and topo.texto == rpe.SEM_BARRA and topo.ok:
        motivo = (f"ponta apoiada sem barra em cima no detalhe; a mínima de borda é de {_br(topo.as_nec, 2)} cm²/m")
        blocos.append(me.Verificacao("Negativo do topo", None, None, "", "NBR 6118:2023, 19.3.3.2", me.NAO_VERIFICADO,
                                     observacao=motivo))
        m.pendencias.append(f"Escada {doc.nome}: {motivo}.")
    if getattr(doc, "desatualizado", False):
        m.pendencias.append(f"Escada {doc.nome}: detalhe desatualizado; esta memória usa os dados gravados nele.")
    m.secoes = [me.Secao("Verificações do lance", blocos), me.Secao("Armação do detalhe", tabela)]
    m.hipoteses += [rpp._tela(x) for x in (*r.hipoteses, *r.avisos)]
    return m


def _memoria_escada_viga(doc) -> me.Memoria | None:
    """U.15m: a escada espinha de peixe ou em balanço tem a viga dimensionada (D-575): a memória sai do mesmo resultado
    que armou o detalhe (`escada_viga._dimensionar`, refeito dos dados gravados no documento, como na sapata)."""
    dados = (doc.aplicacao or {}).get("dados")
    if not dados:
        return None
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.aplicacoes import escada_viga as ev
    from estructo.aplicacoes import memoria_escada_viga as mev
    from estructo.modelo import escadas as es
    d = ea.de_dict(dados)
    if es.tipo(d.escada) not in ("Espinha de peixe", "Balanço"):
        return None
    calc, _n, _pe = ev._dimensionar(d.escada, d.apoios, d.cobrimento, 20.0 if d.fck is None else float(d.fck),
                                    d.parametros)
    if calc is None:
        return None
    m = mev.memoria_da_escada_viga((doc.aplicacao or {}).get("escada_id") or doc.id, f"Escada {doc.nome}",
                                   doc.pavimento_id, d.escada, calc["res"])
    if es.tem_triangulos_de_ligacao(d.escada):                # K.10k2
        from estructo.aplicacoes import escada_lisa as el
        arm = el.armar(d.escada, d.cobrimento, d.parametros, d.apoios, 20.0 if d.fck is None else float(d.fck))
        m.secoes.append(mev.ligacao(arm.geo["ligacao"]))
        m.hipoteses.append(mev.HIPOTESE_LIGACAO)
    m.secoes.append(memoria_escada(doc).secoes[0])           # o arranjo do detalhe, por último
    return m


def memoria_do_documento(doc) -> me.Memoria | None:
    """A memória do elemento de um documento feito por aplicação (sapata, alavanca, muro), refeita dos dados gravados
    no documento (`doc.aplicacao`); None para o documento desenhado à mão ou de outra aplicação."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import muro as am
    from estructo.aplicacoes import sapata as sp
    app = doc.aplicacao or {}
    tipo = app.get("tipo")
    if tipo == "piscina":                                    # PS.5f: gravada no detalhe das paredes (só nele); RS.4: na fôrma do reservatório
        if doc.tipo not in ("armadura_piscina", "forma_piscina") or not app.get("memoria"):
            return None
        m = me.Memoria.de_dict(app["memoria"])
        m.elemento_id = doc.id
    elif tipo == "sapata":
        d = sp.de_dict(app["dados"])
        m = memoria_sapata(d, sp.detalhar(d), doc.id)
    elif tipo == "alavanca":
        d = av.de_dict(app["dados"])
        pos, avisos = av.detalhar(d, sp.de_dict(app["sapata2"]) if app.get("sapata2") else None)
        m = memoria_alavanca(d, pos, avisos, doc.id)
    elif tipo == "escada":                                   # M.5
        return _memoria_escada_viga(doc) or _memoria_escada_lisa(doc) or memoria_escada(doc)
    elif tipo == "escada_especial" and app.get("dados"):
        return memoria_escada_especial(doc)
    elif tipo == "muro":
        d = am.de_dict(app["dados"])
        trechos = am.detalhar_muro(d)
        k = int(app.get("trecho", 0) or 0)
        if not 0 <= k < len(trechos):
            raise ValueError(f"trecho {k + 1} não existe no muro {d.muro.nome}")
        m = memoria_trecho_muro(d, trechos[k], doc.id)
    else:
        return None
    m.pavimento_id = doc.pavimento_id
    return m


def nomes_do_detalhe_de_pilar(doc) -> list[str]:
    """Os pilares de um detalhe de pilar (tipo «pilar»): o nome gravado nos dados, que nos pilares igualados junta
    vários («P1=P3»); [] para outro documento e para os lances seguintes do mesmo pilar («pilar_lance»), que não
    repetem a memória."""
    import re
    app = doc.aplicacao or {}
    if app.get("tipo") != "pilar":
        return []
    nome = (app.get("dados") or {}).get("nome") or doc.nome
    return [n for n in re.split(r"\s*[=,;]\s*", str(nome)) if n]


def _salvas(processamentos, chaves, pavimento_id: str = "") -> list:
    """U.15p (D-1040): as memórias do arquivo de resultados do projeto (`processamentos["salvos"]`, já conferidas com
    a assinatura do modelo por `resultados_salvos.memorias_validas`) dos grupos `chaves`; entram só no grupo sem
    processamento na sessão."""
    ms = [m for m in (processamentos or {}).get("salvos") or [] if chave_do_grupo(m) in chaves]
    return [m for m in ms if not pavimento_id or m.pavimento_id == pavimento_id]


def memorias_de_pilares(edificio, processamentos, nomes=None, projeto=None) -> list:
    """M.1: as memórias passo a passo dos pilares a partir do processamento (`processamentos["pilares"]`, o
    `pilares.processamento.ProcessamentoPilares` guardado pela janela depois do processamento global); com `nomes`,
    só esses pilares. Sem processamento, nenhuma: o memorial não refaz o pórtico."""
    from estructo import criterios as cr
    from estructo.pilares import memoria_pilar as mp
    proc = (processamentos or {}).get("pilares")
    if proc is None:
        ms = _salvas(processamentos, ("pilares",))
        return ms if nomes is None else [m for m in ms if nome_curto(m) in set(nomes)]
    if nomes is not None:
        nomes = set(nomes)
        from dataclasses import replace
        proc = replace(proc, pilares={k: p for k, p in proc.pilares.items() if p.nome in nomes})
    sobrescritas = projeto.criterios if projeto is not None else ()
    gama_c = float(cr.valor_efetivo("gama_c", sobrescritas, edificio.norma, edificio=edificio.id).valor)
    from estructo.pilares.opcoes import opcoes_dos_criterios

    def opcoes_de(pilar_id, planta):           # as mesmas do processamento (`dimensionamento.processar_pilares`)
        return opcoes_dos_criterios(sobrescritas, edificio.norma, edificio=edificio.id, pavimento=planta,
                                    elemento=pilar_id)
    # PRE.13: a armadura única do pilar pré-moldado, com as verificações da peça antes da obra pronta
    from estructo.aplicacoes import ligacoes_do_pilar
    from estructo.aplicacoes import peca_pre_moldada_armadura as pa
    from estructo.aplicacoes import pilares_do_modelo as pm
    ligacoes = (processamentos or {}).get("ligacoes_dos_pilares")            # o relatório por lance as calcula uma vez só
    if ligacoes is None and projeto is not None and proc.esforcos:
        ligacoes = ligacoes_do_pilar.do_modelo(projeto, edificio, dict((processamentos or {}).get("vigas") or {}), processar=False)
    guardadas = (processamentos or {}).get("pecas_dos_pilares")            # idem, com os grupos da PRE.15b, que dependem de todos os pilares
    igualar = pa.pc._criterio(pa.CRITERIO_IGUALAR, edificio, sobrescritas) > 0.0
    pecas = guardadas if igualar and guardadas else {}
    if not pecas and proc.esforcos:
        ids = None if igualar and guardadas is not None else {p.pilar_id for p in proc.pilares.values()}
        pecas = pa.pecas_da_memoria(edificio, proc.esforcos, sobrescritas, pm.opcoes_de_arranque(projeto, edificio), ids, ligacoes, proc.resultados)
        if ids is None:
            guardadas.update(pecas)
    return mp.memorias_do_processamento(edificio, proc, opcoes_de, gama_c=gama_c, pecas=pecas)


def memorias_de_vigas(edificio, processamentos, pavimento_id: str = "", viga_ids=None) -> list:
    """M.3: as memórias passo a passo das vigas a partir do processamento das grelhas (`processamentos["vigas"]`,
    {pavimento_id: ProcessamentoGrelha}, guardado pela janela); com `pavimento_id`, só as desse pavimento; com
    `viga_ids`, só essas vigas. Sem processamento, nenhuma."""
    from estructo.vigas import memoria_viga as mv
    procs = (processamentos or {}).get("vigas") or {}
    if pavimento_id:
        procs = {k: v for k, v in procs.items() if k == pavimento_id}
    ms = (mv.memorias_do_processamento(edificio, procs) if (processamentos or {}).get("vigas")
          else _salvas(processamentos, ("vigas",), pavimento_id))
    return [m for m in ms if viga_ids is None or m.elemento_id in set(viga_ids)]


def memorias_de_lajes(edificio, processamentos, pavimento_id: str = "", projeto=None, laje_ids=None) -> list:
    """M.5: as memórias passo a passo das lajes. `processamentos["lajes"]` ({pavimento_id: ProcessamentoLajes}) quando
    a janela os guardou; senão, refeitas das grelhas já resolvidas das vigas (`processamentos["vigas"]`, a mesma
    grelha do pavimento: `lajes.processamento.processar_pavimento(proc=)` não resolve de novo). Sem nenhum, nenhuma."""
    from estructo.lajes import memoria_memorial as mlj
    procs = dict((processamentos or {}).get("lajes") or {})
    if projeto is not None:
        from estructo.lajes import processamento as plj
        for pid, g in ((processamentos or {}).get("vigas") or {}).items():
            if pid in procs or g is None or (pavimento_id and pid != pavimento_id):
                continue
            pav = next((p for p in edificio.pavimentos if p.id == pid), None)
            if pav is None or not getattr(pav, "lajes", None):
                continue
            try:
                procs[pid] = plj.processar_pavimento(projeto, edificio, pid, proc=g)
            except (ValueError, KeyError):                  # o pavimento que não fecha não derruba o memorial
                continue
    sessao = bool((processamentos or {}).get("lajes") or (processamentos or {}).get("vigas"))
    if pavimento_id:
        procs = {k: v for k, v in procs.items() if k == pavimento_id}
    ms = mlj.memorias_do_processamento(edificio, procs) if sessao else _salvas(processamentos, ("lajes",), pavimento_id)
    if laje_ids is not None:
        ms = [m for m in ms if m.elemento_id in set(laje_ids)]
    return ms


def nome_curto(m) -> str:
    """O nome do elemento sem o tipo («Sapata corrida SC1» → «SC1»), como o detalhe e o processamento o guardam."""
    for prefixo in ("Sapata corrida ", "Viga alavanca ", "Sapata ", "Bloco "):
        if m.elemento.startswith(prefixo):
            return m.elemento[len(prefixo):]
    return m.elemento.split(" ", 1)[-1]


def memorias_de_fundacoes(edificio, processamentos, pavimento_id: str = "", nomes=None) -> list:
    """M.4: as memórias passo a passo das sapatas e dos blocos a partir do processamento (`processamentos["sapatas"]`,
    `ProcessamentoSapatas`; `processamentos["blocos"]`, `ProcessamentoBlocos`, guardados pela janela); com
    `pavimento_id`, só as desse pavimento; com `nomes`, só esses elementos. Sem processamento, nenhuma."""
    from estructo.fundacoes.blocos import memoria_bloco as mbl
    from estructo.fundacoes.sapatas import memoria_sapata as msp
    procs = processamentos or {}
    ms = []
    if procs.get("sapatas") is not None:
        ms += msp.memorias_do_processamento(edificio, procs["sapatas"], pavimento_id)
    elif procs.get("salvos"):                          # U.15p: as do arquivo do projeto (a alavanca vai junto)
        ms += _salvas(procs, ("sapatas",), pavimento_id)
    if procs.get("blocos") is not None:
        ms += mbl.memorias_do_processamento(edificio, procs["blocos"], pavimento_id)
    elif procs.get("salvos"):
        ms += _salvas(procs, ("blocos",), pavimento_id)
    if procs.get("radier") is not None:                # SE.4b
        from estructo.fundacoes import radier_resultados as rr
        ms += rr.memorias_do_processamento(procs["radier"], pavimento_id)
    elif procs.get("salvos"):
        ms += _salvas(procs, ("radier",), pavimento_id)
    if nomes is not None:
        nomes = set(nomes)
        ms = [m for m in ms if nome_curto(m) in nomes or m.elemento_id in nomes]
    return ms


def memorias_de_contencoes(edificio, processamentos, pavimento_id: str = "", ids=None) -> list:
    """M.6: as memórias passo a passo dos muros (`processamentos["muros"]`, {id: ResultadoMuro}) e das cortinas
    (`processamentos["cortinas"]`, {id: ResultadoCortina}) calculados; sem resultado, nenhuma."""
    from estructo.fundacoes.muros import memoria_muro as mmu
    procs = processamentos or {}
    if not procs.get("muros") and not procs.get("cortinas"):
        ms = _salvas(procs, ("muros", "cortinas"), pavimento_id)
        return ms if ids is None else [m for m in ms if m.elemento_id in set(ids)]
    return mmu.memorias_dos_resultados(edificio, procs.get("muros"), procs.get("cortinas"), pavimento_id,
                                       None if ids is None else set(ids))


# --- M.7 (28/11/2026): o memorial pela janela de Relatórios, por grupo e por elemento ----------------------------------
_PREFIXOS_GRUPO = (("Pilar ", "pilares"), ("Viga alavanca ", "sapatas"), ("Viga ", "vigas"), ("Laje ", "lajes"),
                   ("Sapata ", "sapatas"), ("Bloco ", "blocos"), ("Radier ", "radier"), ("Muro ", "muros"), ("Cortina ", "cortinas"),
                   ("Piscina ", "piscinas"), ("Escada ", "escadas"))


def chave_do_grupo(m) -> str | None:
    """O grupo dos Relatórios (`resultados_grupos`) a que a memória pertence, pelo tipo no nome do elemento; None para
    o que não tem grupo."""
    return next((g for pre, g in _PREFIXOS_GRUPO if m.elemento.startswith(pre)), None)


def _memorias_dos_detalhes(edificio, chave: str) -> list:
    """R.9: as memórias das piscinas ou das escadas pelos detalhes gravados, uma por elemento do modelo: o recusado
    («IMPOSSÍVEL DIMENSIONAR») sai NÃO ATENDE com o motivo e o sem detalhe, NÃO VERIFICADO, para nenhum sumir do memorial."""
    tipo, rotulo, grupo = {"piscinas": ("piscina", "Piscina", "Piscinas"), "escadas": ("escada", "Escada", "Escadas")}[chave]
    por_id: dict[str, me.Memoria] = {}
    por_nome: dict[tuple, me.Memoria] = {}
    for d in getattr(edificio, "documentos", None) or []:
        app = d.aplicacao or {}
        if app.get("tipo") == tipo:
            m = memoria_do_documento(d)
        elif app.get("tipo") == "impossivel_dimensionar" and app.get("elemento") == tipo:
            motivo = str(app.get("motivo") or "o cálculo recusou o elemento")
            m = me.Memoria(app.get("elemento_id") or d.id, f"{rotulo} {app.get('piscina') or d.nome}", grupo, d.pavimento_id)
            m.secoes.append(me.Secao("Verificação", [me.Verificacao(
                "Dimensionamento", None, None, "", "NBR 6118:2023", me.NAO_ATENDE, observacao=motivo)]))
            m.pendencias.append(f"{m.elemento}: impossível dimensionar ({motivo}).")
        else:
            continue
        if m is not None:
            por_id[m.elemento_id] = por_nome[m.elemento, d.pavimento_id] = m
    saida = []
    for pav in edificio.pavimentos:
        da_piscina = {i for p in getattr(pav, "piscinas", None) or [] for i in p.escadas}     # D-819: carga da piscina
        for e in getattr(pav, chave, None) or []:
            if chave == "escadas" and e.id in da_piscina:
                continue
            m = por_id.get(e.id) or por_nome.get((f"{rotulo} {e.nome}", pav.id))
            if m is None:
                motivo = "sem detalhe com cálculo; veja o motivo nos Relatórios"
                m = me.Memoria(e.id, f"{rotulo} {e.nome}", grupo, pav.id)
                m.secoes.append(me.Secao("Verificação", [me.Verificacao(
                    "Dimensionamento", None, None, "", "NBR 6118:2023", me.NAO_VERIFICADO, observacao=motivo)]))
                m.pendencias.append(f"{m.elemento}: {motivo}.")
            m.elemento_id = e.id                             # a da piscina vem com o id do documento
            saida.append(m)
    return saida


def memorias_do_grupo(edificio, processamentos, chave: str, projeto=None, elemento_id: str | None = None) -> list:
    """As memórias passo a passo de um grupo dos Relatórios (pilares, vigas, lajes, sapatas, blocos, muros, cortinas)
    pelo último processamento, ou dos detalhes gravados (piscinas e escadas); com `elemento_id`, só a desse elemento."""
    if chave == "pilares":
        ms = memorias_de_pilares(edificio, processamentos, projeto=projeto)
    elif chave == "vigas":
        ms = memorias_de_vigas(edificio, processamentos)
    elif chave == "lajes":
        ms = memorias_de_lajes(edificio, processamentos, projeto=projeto)
    elif chave in ("sapatas", "blocos", "radier"):
        ms = memorias_de_fundacoes(edificio, processamentos)
    elif chave in ("muros", "cortinas"):
        ms = memorias_de_contencoes(edificio, processamentos)
    elif chave in ("piscinas", "escadas"):       # R.9: dos detalhes gravados no edifício
        ms = _memorias_dos_detalhes(edificio, chave)
    else:
        ms = []
    ms = [m for m in ms if chave_do_grupo(m) == chave]
    return [m for m in ms if m.elemento_id == elemento_id] if elemento_id else ms


def avisos_de_conferencia(registro, memorias) -> list[str]:
    """R.1b no memorial: os grupos das memórias que o último processamento registrou e que não têm o aceite do
    engenheiro com a mesma assinatura (avisa, não bloqueia)."""
    from estructo import resultados_grupos as rgp
    feitos = getattr(registro, "grupos_processados", None) or {}
    conf = getattr(registro, "conferencias", None) or {}
    avisos = []
    for chave in dict.fromkeys(c for c in (chave_do_grupo(m) for m in memorias) if c in feitos):
        reg = conf.get(chave) or {}
        titulo = rgp.TITULOS.get(chave, chave)
        if not reg:
            avisos.append(f"{titulo}: grupo não conferido nos Relatórios; o memorial sai, mas falta o aceite do "
                          "engenheiro.")
        elif reg.get("assinatura") != feitos[chave]:
            avisos.append(f"{titulo}: o resultado mudou desde o aceite de {reg.get('data', '')}; confira de novo nos "
                          "Relatórios.")
    return avisos


def auditoria_do_memorial(registro, memorias) -> list:
    """U.15r3: o anexo de auditoria do memorial (`me.Secao`), pelo registro do último processamento global: revisão e
    data, a conferência de cada grupo das memórias (assinatura do processamento e aceite do engenheiro, R.1) e os
    avisos da Central dos elementos do memorial. Só escreve o que foi registrado."""
    from estructo import resultados_grupos as rgp
    from estructo import memoria_enxuta as me_enxuta
    from estructo.avisos import Central
    if registro is None or not getattr(registro, "existe", False):
        return [me.Secao("Processamento", [me.Paragrafo(
            "Memorial gerado do cálculo desta sessão, sem processamento global registrado no projeto: não há "
            "assinatura nem aceite dos grupos a conferir.")])]
    secoes = [me.Secao("Processamento", [me.ChaveValor([
        ("Revisão do processamento global", str(registro.revisao)), ("Data", registro.data or me.NAO_INFORMADO)])])]
    feitos = registro.grupos_processados or {}
    conf = registro.conferencias or {}
    por_grupo: dict[str, list] = {}
    for m in memorias:
        por_grupo.setdefault(chave_do_grupo(m) or "", []).append(m)
    linhas = []
    for chave, ms in por_grupo.items():
        assinatura = feitos.get(chave, "")
        reg = conf.get(chave) or {}
        if not assinatura:
            aceite = "grupo fora do processamento global"
        elif not reg:
            aceite = "não conferido"
        elif reg.get("assinatura") != assinatura:
            aceite = f"resultado mudou desde o aceite de {reg.get('data', '')}".strip()
        else:
            quem = reg.get("responsavel")
            aceite = f"aceito em {reg.get('data', '')}" + (f" ({quem})" if quem else "")
        linhas.append([rgp.TITULOS.get(chave, chave or "Outros"), str(len(ms)), me.pior(m.situacao for m in ms),
                       assinatura[:8] or "—", aceite])
    secoes.append(me.Secao("Conferência dos grupos", [me.Tabela(
        ["Grupo", "Elementos", "Situação no memorial", "Assinatura", "Aceite do engenheiro"], linhas,
        larguras=[0.19, 0.16, 0.23, 0.15, 0.27])]))
    nomes = {m.elemento_id: m.elemento for m in memorias}
    try:
        central = Central.de_dicionario(registro.avisos or {})
    except (ValueError, KeyError, TypeError):
        central = Central()
    avisos = [a for a in central.avisos() if a.elemento_id in nomes]
    # RE.1: o mesmo aviso em vários elementos numa linha só, com o nome deles
    juntos = me_enxuta.juntar_por_texto((nomes[a.elemento_id], (a.gravidade, a.codigo, me.limpar(a.mensagem))) for a in avisos)
    blocos = ([me.Tabela(["Gravidade", "Código", "Elemento", "Mensagem"],
                         [[g, c, ", ".join(quais), t] for quais, (g, c, t) in juntos], larguras=[0.13, 0.16, 0.2, 0.51])]
              if avisos else [me.Paragrafo("Nenhum aviso da Central para os elementos deste memorial.")])
    secoes.append(me.Secao("Avisos da Central dos elementos do memorial", blocos))
    return secoes


def id_da_contencao(doc) -> str | None:
    """O id do muro ou da cortina de um detalhe de contenção (o que o resultado do cálculo usa), ou None."""
    app = doc.aplicacao or {}
    if app.get("tipo") == "muro":
        return str(((app.get("dados") or {}).get("muro") or {}).get("id") or "") or None
    if app.get("tipo") == "cortina":
        return str((app.get("cortina") or {}).get("cortina_id") or "") or None
    return None


def nome_do_detalhe_de_fundacao(doc) -> str | None:
    """O nome do elemento de um detalhe de sapata ou de bloco (o que o processamento usa), ou None."""
    app = doc.aplicacao or {}
    if app.get("tipo") not in ("sapata", "bloco", "alavanca"):
        return None
    dados = app.get("dados") or {}
    return str(dados.get("nome") or dados.get("id") or doc.nome)


def memorias_do_edificio(edificio, pavimento_id: str = "", processamentos=None, projeto=None) -> tuple[list, list]:
    """As memórias dos elementos detalhados do edifício (documentos do projeto feitos por aplicação), na ordem dos
    documentos; com `pavimento_id`, só os desse pavimento. Devolve (memórias, avisos dos que não puderam ser
    refeitos). M.1: com `processamentos` ({"pilares": ProcessamentoPilares}), os pilares do processamento entram com
    a memória passo a passo (no memorial do edifício; o de um pavimento não tem pilares, que são do edifício). M.3: as
    vigas processadas (`processamentos["vigas"]`) entram do mesmo modo, também no memorial do pavimento. M.4: as
    sapatas e os blocos processados também, no lugar da memória do detalhe (que só tem a armadura). M.5: as lajes,
    pelas grelhas das vigas. M.6: os muros e as cortinas calculados, no lugar da memória do detalhe."""
    memorias, avisos = [], []
    fundacoes = memorias_de_fundacoes(edificio, processamentos, pavimento_id)            # M.4
    contencoes = memorias_de_contencoes(edificio, processamentos, pavimento_id)          # M.6
    calculadas = {m.elemento_id for m in contencoes}
    processadas = {nome_curto(m) for m in fundacoes} | {m.elemento_id for m in fundacoes}
    for doc in edificio.documentos:
        if pavimento_id and doc.pavimento_id != pavimento_id:
            continue
        if nome_do_detalhe_de_fundacao(doc) in processadas:
            continue                     # M.4: a memória passo a passo do processamento substitui a do detalhe
        if id_da_contencao(doc) in calculadas:
            continue                     # M.6: idem para o muro (todos os trechos) e a cortina
        try:
            m = memoria_do_documento(doc)
        except (KeyError, TypeError, ValueError) as erro:
            avisos.append(f"{doc.nome}: memória não gerada ({erro}).")
            continue
        if m is not None:
            memorias.append(m)
    memorias += fundacoes
    memorias += contencoes
    memorias += memorias_de_vigas(edificio, processamentos, pavimento_id)          # M.3
    memorias += memorias_de_lajes(edificio, processamentos, pavimento_id, projeto)  # M.5
    if not pavimento_id:
        memorias += memorias_de_pilares(edificio, processamentos, projeto=projeto)
    from estructo.tqs.forma_importada import marcar_memorias
    marcar_memorias(edificio, memorias)          # T.9 (R16): a origem «importado do TQS» no memorial
    return memorias, avisos


# --- P.9c: dados gerais do edifício, uma vez no memorial ----------------------------------------------------------
NORMAS_DO_MEMORIAL = (
    ("NBR 6118", "Projeto de estruturas de concreto (edição do edifício)"),
    ("NBR 6120:2019", "Ações para o cálculo de estruturas de edificações"),
    ("NBR 6122:2022", "Projeto e execução de fundações"),
    ("NBR 7480", "Aço destinado às armaduras para estruturas de concreto armado"),
    ("NBR 8681:2003", "Ações e segurança nas estruturas"),
)


def secoes_gerais(projeto, edificio) -> list:
    """P.9c: o que o memorial resumido diz uma vez para o edifício todo, tirado do modelo e dos critérios efetivos
    (nada é escrito à mão aqui): normas (a NBR 6118 na edição fixada no edifício), materiais (fck por grupo e por
    pavimento que difere; γc e γs dos critérios), durabilidade (CAA e cobrimentos nominais pela tabela 7.2, ou os do
    usuário com a justificativa) e combinações (γ e ψ dos critérios, NBR 8681 e NBR 6118 11.7)."""
    from estructo import criterios as cr
    from estructo.analitico.combinacoes import coeficientes_do_projeto
    from estructo.normas import durabilidade_6118 as du
    from estructo.unidades import formatar_grandeza

    def crit(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor

    normas = me.Tabela(["Norma", "Assunto"],
                       [[edificio.norma if n == "NBR 6118" else n, a] for n, a in NORMAS_DO_MEMORIAL])
    fck = [["Vigas e lajes", _br(edificio.fck, 0)], ["Pilares", _br(edificio.fck_pilares, 0)],
           ["Fundações", _br(edificio.fck_fundacoes, 0)]]
    for p in edificio.pavimentos:
        if getattr(p, "fck", None) is not None and p.fck != edificio.fck:
            fck.append([f"Vigas e lajes do {p.nome}", _br(p.fck, 0)])
        if getattr(p, "fck_pilares", None) is not None and p.fck_pilares != edificio.fck_pilares:
            fck.append([f"Pilares do {p.nome}", _br(p.fck_pilares, 0)])
    materiais = [me.Tabela(["Elementos", "fck (MPa)"], fck),
                 me.ChaveValor([("γc (combinações normais)", _br(float(crit("gama_c")))),
                                ("γs (combinações normais)", _br(float(crit("gama_s")))),
                                ("Aço das armaduras", "o informado em cada elemento (padrão CA-50, NBR 7480)"),
                                ("Peso específico do concreto armado",
                                 formatar_grandeza(float(crit("peso_especifico_concreto_armado")), "peso_especifico",
                                                   2, True))])]          # M.2: tf na tela, como nas ações
    linhas = []
    for elemento in du.ELEMENTOS_EDIFICIO:
        if elemento in edificio.cobrimentos_usuario:
            linhas.append([elemento, _br(float(edificio.cobrimentos_usuario[elemento]), 0),
                           f"informado pelo usuário: {edificio.justificativa_cobrimento or me.NAO_INFORMADO}"])
            continue
        c = du.cobrimento_nominal(edificio.caa_projeto, elemento, edificio.norma, controle_rigoroso=edificio.controle_rigoroso)
        linhas.append([elemento, _br(c.valor, 0), me.limpar(c.origem)])
    caa_texto = edificio.caa if edificio.caa_projeto == edificio.caa else (
        f"{edificio.caa}; de projeto {edificio.caa_projeto} (tabela 6.1, nota "
        f"{'a' if edificio.caa_nota_a else 'b'}, uma classe mais branda)")
    durabilidade = [me.ChaveValor([("Classe de agressividade ambiental", caa_texto),
                                   ("Controle rigoroso de execução", "sim" if edificio.controle_rigoroso else "não")]),
                    me.Tabela(["Elemento", "Cobrimento nominal (mm)", "Origem"], linhas)]
    coef, psi = coeficientes_do_projeto(projeto, edificio)
    combinacoes = [me.ChaveValor([("γg (permanentes, desfavorável)", _br(coef.gama_g)),
                                  ("γg (permanentes, favorável)", _br(coef.gama_g_favoravel)),
                                  ("γq (variáveis)", _br(coef.gama_q)),
                                  ("ψ0 / ψ1 / ψ2 da ação variável", " / ".join(_br(v) for v in psi))]),
                   me.Paragrafo("Combinações últimas normais e de serviço pela NBR 8681:2003 e pela NBR 6118, seção "
                                "11; os valores acima são os dos critérios do projeto.")]
    return [me.Secao("Normas", [normas]), me.Secao("Materiais", materiais),
            me.Secao("Durabilidade e cobrimentos", durabilidade), me.Secao("Coeficientes e combinações", combinacoes)]


def conclusao(memorias, avisos=()) -> tuple[str, str, list]:
    """P.9c (`PADRAO-MEMORIAL-PDF`, seção 7): («Conclusão condicionada.» ou «Conclusão.», o texto, as pendências para
    liberação). Condicionada quando algum elemento não está ATENDE ou quando há pendência, hipótese ou aviso."""
    pend = []
    for m in memorias:
        if m.situacao != me.ATENDE:
            pend.append(f"{m.elemento}: situação {m.situacao}.")
        pend += [x if x.startswith(f"{m.elemento}: ") else f"{m.elemento}: {x}" for x in (*m.hipoteses, *m.pendencias)]
    pend += [me.limpar(a) for a in avisos]
    vistos, unicos = set(), []
    for x in pend:
        if x not in vistos:
            vistos.add(x)
            unicos.append(x)
    if not memorias:
        return "Conclusão condicionada.", "Nenhum elemento detalhado no edifício.", unicos
    if unicos:
        return ("Conclusão condicionada.", ("Os elementos só podem ser liberados depois de resolvidos os itens da "
                                            "lista de pendências para liberação."), unicos)
    return "Conclusão.", "Todos os elementos do memorial atendem às verificações calculadas.", []
