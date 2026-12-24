"""M.6 (28/11/2026): memória de cálculo dos muros de arrimo e das cortinas de estacas passo a passo, a partir do cálculo
pelo motor do MuroCalc (pedido do Eng. Rodrigo: «a indicação exatamente do passo que não atende», no modelo das memórias
do CYPE 3D). Sem Qt.

A memória não calcula: escreve as verificações que o motor fez, cada uma com a conta dele.
- Muro (`central.ResultadoMuro`): estabilidade externa por etapa construtiva (tombamento, deslizamento, e/B e tensão na
  base; NBR 11682 e NBR 6122:2022) e o dimensionamento por parte do muro (fuste, ponta e talão da base, bloco e estacas
  quando houver; NBR 6118), com o arranjo adotado. Com mais de uma etapa, a etapa vai na coluna da combinação e o
  Intermediário mostra só a pior de cada verificação.
- Cortina (`cortinas.dimensionamento.ResultadoCortina`): por trecho, a geotecnia (espaçamento, ficha, ruptura
  hidráulica, deslocamento do topo), a estaca (concreto, flexão da seção circular, cortante, espiral) e a viga de
  coroamento. O que o motor marca «Não aplicável» fica só no Completo.

O texto do motor já vem em português (vírgula decimal); `texto_pt` passa as forças para tf (tf na tela, decisão do
Eng. Rodrigo): kN → tf, kN·m → tf·m, kN/m → tf/m, kPa → tf/m², pelo fator 9,80665; quando a comparação tem a unidade
só no lado direito («VSd = 43,22 ≤? VRd1 = 110,99 kN/m»), o lado esquerdo é convertido junto, e os termos da conta que o
motor escreve sem unidade («Md = γn·M = 1,00·12,45 = 12,45 kN·m/m») também (`_CONTAS`), para a conta fechar em tf. As
tensões no concreto (MPa) e as aberturas (mm) ficam como estão.
"""
from __future__ import annotations

import re

from estructo import memoria as me
from estructo.fundacoes.sapatas.memoria_sapata import referencias

KN_POR_TF = 9.80665
ESTADOS = {"Atende": me.ATENDE, "Não atende": me.NAO_ATENDE}
NAO_APLICAVEL = "Não aplicável"
_UNIDADES = {"kN·m/m": "tf·m/m", "kN·m": "tf·m", "kN/m²": "tf/m²", "kN/m": "tf/m", "kN/estaca": "tf/estaca",
             "kN": "tf", "kPa": "tf/m²", "kN/m³": "tf/m³", "kN·m²": "tf·m²", "kN·m/estaca": "tf·m/estaca",
             "kN·m²/estaca": "tf·m²/estaca", "kN/m/m": "tf/m/m"}
_NUM = r"(?<![\d,.])(-?\d+(?:,\d+)?)"
_UNI = r"(kN·m²/estaca|kN·m/estaca|kN·m/m|kN·m²|kN·m|kN/m/m|kN/m³|kN/m²|kN/m|kN/estaca|kN|kPa)(?![\w²/·])"
_OP = r"(\s*(?:≤\?|≥\?|<=|>=|≤|≥|<|>)\s*(?:[^\s\d;()][^\s;()]*\s*=\s*)?)"   # «≤? VRd1 = »
_FORCA = r"(?:VSd|VRd[123]|Vc0?|Vsw|Md|Vd|G|C|E_A1?)"
_X = r"(?<![\d,.])-?\d+(?:,\d+)?"
# as contas em que o motor põe a unidade só no fim: o trecho achado e quais dos números dele são força, momento ou pressão
_CONTAS = tuple((re.compile(p), quais) for p, quais in (
    (rf"γn·M = {_X}·{_X}(?= = )", (1,)),                                          # «1,00·12,45 = 12,45 kN·m/m»
    (rf"\(Ø/2 \+ d/2\) = {_X} − {_X}(?=·\()", (-2, -1)),                          # «V − q·(Ø/2 + d/2) = 134,66 − 107,73·(…»
    (rf"sen²θ\) = {_X}(?=/\()", (-1,)),                                           # σ da biela: R/((t/2)·sen²θ)
    (rf"tg\(k1·φ'\) = {_X}(?=·tg)", (-1,)),                                       # atrito
    (rf"k2·c'·B = {_X}·{_X}(?=·)", (-1,)),                                        # coesão
    (rf"(?:q·ψ1|frente·D|kh·D) = {_X}(?=·{_X} = )", (-1,)),
    (rf"5·p_d·l/8 = 5·{_X}(?=·)", (-1,)),                                         # vedação da cortina
    (rf"FS = [^=;\d]\S* = {_X}/{_X}(?= = )", (-2, -1)),                           # qu/σ, E_p,disp/E_p,mob, F_máx/T
    (rf"{_X}(?: \+ {_X})+(?= = {_X} ?{_UNI})", None),                              # parcelas: «a + b + c = X kPa»
    (rf"{_X}(?= / {_X} ?{_UNI})", None),                                          # «σmáx / σmín kPa»
    # «VRd2 = a, Vc = b, VRd3 = c kN»; o termo antes de «≤»/«>» com a unidade logo depois já é da regra do `_OP`
    (rf"(?:{_FORCA} = {_X}(?:, | e | ≤\?? | > ))*{_FORCA} = {_X}(?:, | e )(?={_FORCA} = {_X} ?{_UNI})", None)))
PARTES_MURO = {"fuste": "Fuste", "ponta": "Base: ponta", "talão": "Base: talão", "talao": "Base: talão",
               "base": "Base: detalhamento e distribuição", "bloco": "Bloco sobre estacas", "estaca": "Estacas",
               "estacas": "Estacas", "dente": "Dente"}
PARTES_CORTINA = {"estaca": "estaca", "viga_coroamento": "viga de coroamento", "vedacao": "vedação"}
POSICOES = (("fuste_aterro", "Fuste, face do aterro"), ("fuste_livre", "Fuste, face livre"),
            ("base_superior", "Base, face superior"), ("base_inferior", "Base, face inferior"),
            ("distribuicao", "Distribuição"), ("corrida_bloco", "Corridas do bloco, cada face"),
            ("estribo_bloco", "Estribo do bloco"))


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _tf(numero: str) -> str:
    return _br(float(numero.replace(",", ".")) / KN_POR_TF)


def _contas_em_tf(t: str) -> str:
    """Os termos de força, momento e pressão sem unidade das contas do motor (`_CONTAS`) em tf, para a conta fechar com o
    resultado, que tem a unidade."""
    for padrao, quais in _CONTAS:
        def troca(m, quais=quais):
            texto = m.group(0)
            numeros = [x for x in re.finditer(_NUM, texto) if texto[:x.start()][-1:] in ("", " ", "·", "/", "(")]
            for x in reversed(numeros if quais is None else [numeros[i] for i in quais]):
                texto = texto[:x.start()] + _tf(x.group(1)) + texto[x.end():]
            return texto
        t = padrao.sub(troca, t)
    # o solo à frente do dente vem sem unidade: «(…; solo à frente γ = 18,0, φ' = 30,0°, c' = 0,0; …»
    return re.sub(rf"(solo à frente γ = )({_X})(, φ' = {_X}°, c' = )({_X})",
                  lambda m: f"{m[1]}{_tf(m[2])} tf/m³{m[3]}{_tf(m[4])} tf/m²", t)


def texto_pt(t: str, atende: bool | None = None) -> str:
    """O texto de conta do motor (já com vírgula decimal) com as forças em tf e o «≤?» resolvido pela situação («≤»
    quando atende, «×» quando não: a comparação fica, sem afirmar o que não vale)."""
    t = _contas_em_tf(_limpo(t))
    # «a ≤? b kN/m»: o lado esquerdo sem unidade é da mesma grandeza do direito
    t = re.sub(_NUM + _OP + _NUM + r" ?" + _UNI, lambda m: f"{_tf(m.group(1))}{m.group(2)}{m.group(3)} {m.group(4)}", t)
    t = re.sub(_NUM + r" ?" + _UNI, lambda m: f"{_tf(m.group(1))} {_UNIDADES[m.group(2)]}", t)
    ok = atende is not False
    return (t.replace("≤?", "≤" if ok else "×").replace("≥?", "≥" if ok else "×")
            .replace("<=", "≤").replace(">=", "≥"))


FS_UNIDADE = {"FS tombamento": "momentos em tf·m/m", "FS deslizamento": "forças em tf/m"}


def fs_em_tf(nome: str, t: str) -> str:
    """O FS de tombamento e de deslizamento: o motor escreve os momentos (kN·m/m) e as forças (kN/m) da razão sem
    unidade («FS = 111,53/42,00 = 2,66 (mín. 2,00)»); aqui eles passam a tf e a unidade vai no parêntese
    («FS = 11,37/4,28 = 2,66 (mín. 2,00; momentos em tf·m/m)»). A razão não muda."""
    unidade = next((u for pre, u in FS_UNIDADE.items() if nome.startswith(pre)), None)
    m = re.match(r"(.*?FS = )(.*) = (\d+,\d+)(.*)$", t)
    if unidade is None or m is None:
        return t
    meio = re.sub(_NUM, lambda x: _tf(x.group(1)), m.group(2))
    resto = m.group(4)
    resto = (re.sub(r"\)", f"; {unidade})", resto, count=1) if resto.lstrip().startswith("(")
             else f" ({unidade}){resto}")
    return f"{m.group(1)}{meio} = {m.group(3)}{resto}"


def _limpo(t: str) -> str:
    """O texto sem as referências internas e sem o que sobra delas («(… — D-06)» → «(…)», «()», «( do app)»)."""
    t = me.limpar(t)
    t = re.sub(r"\s*[—;,/]\s*\)", ")", t)
    t = re.sub(r"\(\s*[—;,/]?\s*\)", "", t)
    t = re.sub(r"\(\s+", "(", t)
    return re.sub(r"\s+([.,;])", r"\1", t)


def _referencia(fonte: str) -> str:
    """Os itens da norma para a coluna de referência; fonte que começa por uma decisão interna («D-35 (… da NBR 6118:2026,
    Tab. 19.1, …)») dá a norma e os itens que vêm logo depois dela."""
    ref = referencias(fonte)
    if ref.startswith(("NBR", "Das", "Bowles", "Moliterno")):
        return ref
    m = re.search(r"NBR \d+:\d{4}(?:,?\s*(?:Tab\.|Tabela)\s*[\d.]+|,\s*\d+(?:\.\d+)+)*", fonte)
    return m.group(0) if m else "critério do MuroCalc"          # só decisões internas do app


def _linhas(memoria) -> list[str]:
    if isinstance(memoria, (list, tuple)):
        return [str(x) for x in memoria if str(x).strip()]
    return [str(memoria)] if memoria else []


def _secoes_dos_checks(por_etapa: list[tuple[str, list]], titulo_de) -> tuple[list[me.Secao], list[str]]:
    """As verificações do motor agrupadas por seção (`titulo_de(check)`) e por verificação; com várias etapas, uma
    linha por etapa e só a pior no Intermediário (as outras `detalhe`). Devolve (seções, pendências)."""
    ordem = me.SITUACOES
    grupos: dict[str, dict[str, list]] = {}
    pend = []
    varias = len(por_etapa) > 1
    for etapa, checks in por_etapa:
        for k in checks:
            nome = str(k.get("verificacao", ""))
            estado = k.get("estado")
            titulo = titulo_de(k)
            if estado == NAO_APLICAVEL:
                grupos.setdefault(titulo, {}).setdefault(f"\0{nome}", []).append(
                    me.Paragrafo(f"{nome}: não aplicável ({texto_pt(str(k.get('detalhe', '')), True)})", completo=True))
                continue
            situacao = ESTADOS.get(estado, me.NAO_VERIFICADO)
            atende = {me.ATENDE: True, me.NAO_ATENDE: False}.get(situacao)
            fonte = str(k.get("fonte") or "")
            v = me.Verificacao(nome, None, None, "", _referencia(fonte), situacao,
                               combinacao=etapa if varias else "",
                               calculo=fs_em_tf(nome, texto_pt(str(k.get("detalhe", "")), atende)),
                               construtiva=bool(k.get("informativo")))
            linhas = [fs_em_tf(nome, texto_pt(x, atende)) for x in _linhas(k.get("memoria"))]
            grupos.setdefault(titulo, {}).setdefault(nome, []).append((v, linhas))
            if situacao == me.NAO_VERIFICADO:
                pend.append(f"{nome}{f' ({etapa})' if varias else ''}: {v.calculo or 'sem resultado do motor'}")
    secoes = []
    for titulo, por_nome in grupos.items():
        blocos = []
        for nome, itens in por_nome.items():
            if nome.startswith("\0"):
                blocos += itens
                continue
            pior = max(range(len(itens)), key=lambda i: ordem.index(itens[i][0].situacao))
            for i, (v, linhas) in enumerate(itens):
                if i != pior:
                    v.detalhe = True
                blocos.append(v)
                if linhas and linhas != [v.calculo]:
                    blocos.append(me.Paragrafo("; ".join(linhas), completo=True))
        secoes.append(me.Secao(titulo, blocos))
    return secoes, pend


# --- muro de arrimo -------------------------------------------------------------------------------------------------
def _dados_do_muro(muro, r) -> me.Secao:
    def cm(v):
        return f"{_br(v * 100, 0)} cm"
    pares = [("Altura do fuste", f"H = {_br(muro.altura)} m"),
             ("Fuste", f"espessura no topo {cm(muro.espessura_topo)}, na base {cm(muro.espessura_base)}"),
             ("Base", f"B = {_br(muro.largura_base)} m, h = {cm(muro.altura_base)}, ponta a = {_br(muro.ponta)} m")]
    if getattr(muro, "fck", None):
        pares.append(("Concreto", f"fck = {_br(muro.fck, 0)} MPa"))
    if getattr(muro, "tensao_admissivel", None):
        pares.append(("Solo de fundação", f"σadm = {_br(muro.tensao_admissivel / KN_POR_TF)} tf/m²"))
    pares.append(("Origem dos esforços", r.origem))
    blocos = [me.ChaveValor(pares)]
    hip = getattr(r.estabilidade, "hipoteses", ()) or ()
    if hip:
        blocos.append(me.Paragrafo("Hipóteses: " + "; ".join(_limpo(h) for h in hip) + "."))
    for a in (r.dimensionamento.avisos or ()):
        blocos.append(me.Aviso(texto_pt(a)))
    return me.Secao("Dados do muro", blocos)


def _arranjo(arranjo) -> me.Secao | None:
    if arranjo is None:
        return None
    pares = []
    for campo, rotulo in POSICOES:
        b = getattr(arranjo, campo, None)
        if b is not None:
            pares.append((rotulo, f"Ø{_br(b.diametro, 1).replace(',0', '')} c/{_br(b.espacamento * 100, 0)}"))
    if getattr(arranjo, "emenda", None):
        pares.append(("Emenda do fuste", str(arranjo.emenda)))
    return me.Secao("Armaduras adotadas", [me.ChaveValor(pares)]) if pares else None


def memoria_do_muro(edificio, muro, r) -> me.Memoria:
    """`r`: `central.ResultadoMuro`. Dados, estabilidade externa, dimensionamento por parte e o arranjo; com erro do
    cálculo, NÃO VERIFICADO com a pendência."""
    m = me.Memoria(muro.id, f"Muro {muro.nome}", "Contenções", _pavimento(edificio, muro, "muros"))
    m.secoes.append(_dados_do_muro(muro, r))
    est, dim = r.estabilidade, r.dimensionamento
    if est.erro:
        m.secoes.append(me.Secao("Estabilidade externa (NBR 11682)", [me.Verificacao(
            "Estabilidade externa", None, None, "", "NBR 11682", me.NAO_VERIFICADO, observacao=me.limpar(est.erro))]))
        m.pendencias.append(f"Muro {muro.nome} sem estabilidade: {me.limpar(est.erro)}.")
    else:
        secoes, pend = _secoes_dos_checks([(e.etapa, e.checks) for e in est.etapas],
                                          lambda _k: "Estabilidade externa (NBR 11682 e NBR 6122:2022)")
        m.secoes += secoes
        m.pendencias += pend
    if dim.erro:
        if dim.erro != est.erro:
            m.pendencias.append(f"Muro {muro.nome} sem dimensionamento: {me.limpar(dim.erro)}.")
        m.secoes.append(me.Secao("Dimensionamento (NBR 6118)", [me.Verificacao(
            "Dimensionamento", None, None, "", "NBR 6118", me.NAO_VERIFICADO, observacao=me.limpar(dim.erro))]))
        return m
    secoes, pend = _secoes_dos_checks(
        [(e.etapa, e.checks) for e in dim.etapas],
        lambda k: PARTES_MURO.get(str(k.get("elemento", "")).lower(), str(k.get("elemento", "Muro")).capitalize()))
    m.secoes += secoes
    m.pendencias += pend
    arr = _arranjo(dim.arranjo)
    if arr is not None:
        m.secoes.append(arr)
    return m


# --- cortina de estacas ---------------------------------------------------------------------------------------------
def _dados_da_cortina(cortina, r) -> me.Secao:
    pares = [("Tipologia", (f"{cortina.tipologia}, estacas Ø{_br(cortina.diametro * 100, 0)} cm "
                            f"c/{_br(cortina.espacamento * 100, 0)} cm")),
             ("Escavação", f"H = {_br(cortina.altura_escavacao)} m"),
             ("Viga de coroamento", f"{_br(cortina.largura_viga * 100, 0)} × {_br(cortina.altura_viga * 100, 0)} cm")]
    blocos = [me.ChaveValor(pares)]
    for t in r.trechos:
        arm = t.armadura or {}
        esp = arm.get("espiral") or {}
        linha = [("Trecho", f"{t.nome}: {_br(t.comprimento)} m, {t.n_estacas} estacas, s = {_br(t.s_real * 100, 0)} cm")]
        if t.ficha is not None:
            linha.append(("Ficha e estaca", (f"ficha {_br(t.ficha)} m; estaca de {_br(t.comprimento_estaca or 0)} m, "
                                             f"pé na cota {_br(t.cota_pe or 0)} m")))
        if arm:
            texto = f"{arm.get('n')} Ø{_br(float(arm.get('diameter', 0)), 1).replace(',0', '')}"
            if esp:
                texto += (f", espiral Ø{_br(float(esp.get('diameter', 0)), 1).replace(',0', '')} "
                          f"c/{_br(float(esp.get('passo', 0)) * 100, 0)} cm")
            if arm.get("cobrimento") is not None:
                texto += f", c = {_br(float(arm['cobrimento']) * 100, 1)} cm"
            linha.append(("Armadura da estaca", texto))
        if t.Md is not None and t.Vd is not None:
            linha.append(("Esforços de cálculo por estaca",
                          f"Md = {_br(t.Md / KN_POR_TF)} tf·m; Vd = {_br(t.Vd / KN_POR_TF)} tf"))
        blocos.append(me.ChaveValor(linha))
        for a in t.avisos:
            if not str(a).startswith("Não atende"):            # o que não atende já é um passo da memória
                blocos.append(me.Aviso(texto_pt(a)))
    hip = r.hipoteses or ()
    if hip:
        blocos.append(me.Paragrafo("Hipóteses: " + "; ".join(_limpo(h) for h in hip) + "."))
    for a in r.avisos:
        blocos.append(me.Aviso(texto_pt(a)))
    return me.Secao("Dados da cortina", blocos)


def memoria_da_cortina(edificio, cortina, r) -> me.Memoria:
    """`r`: `cortinas.dimensionamento.ResultadoCortina`. Dados e, por trecho, geotecnia, estaca e viga de coroamento."""
    m = me.Memoria(cortina.id, f"Cortina {cortina.nome}", "Contenções", _pavimento(edificio, cortina, "cortinas"))
    m.secoes.append(_dados_da_cortina(cortina, r))
    if r.erro or not r.trechos:
        motivo = me.limpar(r.erro or "sem trechos calculados")
        m.secoes.append(me.Secao("Cálculo", [me.Verificacao("Cálculo da cortina", None, None, "", "",
                                                             me.NAO_VERIFICADO, observacao=motivo)]))
        m.pendencias.append(f"Cortina {cortina.nome} sem cálculo: {motivo}.")
        return m
    for t in r.trechos:
        a = t.analise or {}
        geo, pend = _secoes_dos_checks([("", (a.get("geotecnia") or {}).get("checks") or [])],
                                       lambda _k, n=t.nome: f"Trecho {n}: geotecnia (NBR 11682 e NBR 6122:2022)")
        estr, pend2 = _secoes_dos_checks(
            [("", (a.get("estrutura") or {}).get("checks") or [])],
            lambda k, n=t.nome: f"Trecho {n}: " + PARTES_CORTINA.get(str(k.get("elemento") or "estaca"),
                                                                    str(k.get("elemento")).replace("_", " ")))
        m.secoes += geo + estr
        m.pendencias += pend + pend2
        for f in t.falhas:
            m.pendencias.append(f"Trecho {t.nome}: {texto_pt(f)}")
    return m


def _pavimento(edificio, elemento, campo: str) -> str:
    return next((p.id for p in edificio.pavimentos if any(x is elemento for x in getattr(p, campo, None) or [])), "")


def memorias_dos_resultados(edificio, muros: dict | None, cortinas: dict | None, pavimento_id: str = "",
                            ids=None) -> list[me.Memoria]:
    """Os muros ({id: ResultadoMuro}) e as cortinas ({id: ResultadoCortina}) do edifício que têm resultado, na ordem
    natural dos nomes; com `pavimento_id`, só os desse pavimento; com `ids`, só esses elementos."""
    from estructo.desenho.montagem import chave_natural
    saida = []
    for p in edificio.pavimentos:
        if pavimento_id and p.id != pavimento_id:
            continue
        for mu in getattr(p, "muros", None) or []:
            if mu.id in (muros or {}) and (ids is None or mu.id in ids):
                saida.append((mu.nome, memoria_do_muro(edificio, mu, muros[mu.id])))
        for c in getattr(p, "cortinas", None) or []:
            if c.id in (cortinas or {}) and (ids is None or c.id in ids):
                saida.append((c.nome, memoria_da_cortina(edificio, c, cortinas[c.id])))
    return [m for _n, m in sorted(saida, key=lambda t: chave_natural(t[0]))]
