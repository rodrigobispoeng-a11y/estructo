"""M.1 (28/11/2026): a memória de cálculo do pilar, lance a lance, no passo a passo das memórias do CYPE 3D. Sem Qt.

Pedido do Eng. Rodrigo (28/11/2026): memorial por elemento com a parte de cálculo passo a passo (fórmula, valores e
verificação da NBR 6118:2023) e «a indicação exatamente do passo que não atende»; referência: as memórias do CYPE 3D,
em que cada verificação traz a condição, a conta com os números do elemento e «cumpre / não cumpre». Mantém o padrão
de memorial já definido (`estructo.memoria`, P.9b; `PADRAO-MEMORIAL-PDF` da família).

Nada é recalculado aqui: os números saem do resultado do dimensionamento (`calculadora.ResultadoPilar`, o mesmo do
processamento global, da tela de Resultados e do detalhe; lição 51 do HANDOFF, «um elemento, um motor»). As
verificações do detalhamento da armadura longitudinal são as do próprio motor (`verificacao.verificar_arranjo`, que o
`arranjos.menor_arranjo` já usou para aceitar o arranjo), pedidas de novo só para escrevê-las.

Unidades na memória: as da tela (tf, tf·m; decisão do Eng. Rodrigo), cm e cm² nas seções e armaduras, mm nas bitolas
e espaçamentos; o cálculo é feito em kN e m e só a escrita converte (`estructo.unidades.KN_POR_TF`).

Seções da memória de cada lance (a numeração do PDF aponta o passo exato que não atende):
1. dados do lance (seção, comprimento, materiais, cobrimento, armadura e estribo adotados);
2. dimensões mínimas e γn (13.2.3, Tabela 13.1);
3. solicitações de cálculo nas seções de verificação, já com a 2ª ordem local e o momento mínimo (11.3.3.4.3, 15.8);
4. flexão composta oblíqua (17.2), uma verificação por estação do lance;
5. armadura longitudinal: mínima e máxima (17.3.5.3) e detalhamento (18.4.2);
6. estribos: bitola e espaçamento (18.4.3);
7. força cortante pelo modelo I (17.4.2.2) e interação com a torção (17.7.2.2).
"""
from __future__ import annotations

import re

from estructo import memoria as me
from estructo.concreto import memoria_alca
from estructo.modelo.pre_moldado import fck_do_pilar, fck_final_da_peca
from estructo.pilares.dimensionamento import com_o_desaprumo_da_peca
from estructo.unidades import KN_POR_TF
from estructo.memoria import numero_br as _br

NORMA = "NBR 6118:2023"
CATEGORIA = "Pilares"


def _tf(v_kn: float, casas: int = 2) -> str:
    return _br(v_kn / KN_POR_TF, casas)


def _situacao(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


# item do `verificar_arranjo` → (nome, condição com símbolos, «≥» quando o valor do elemento é a capacidade, fator e
# unidade de escrita, item da norma)
_ARRANJO = {
    "17.3.5.3.1": ("Armadura longitudinal mínima", "As ≥ As,mín = máx(0,15·Nd/fyd; 0,004·Ac)", True, 1e4, "cm²",
                   "17.3.5.3.1", ("As", "As,mín"), 2),
    "17.3.5.3.2": ("Armadura longitudinal máxima", "As ≤ As,máx = 0,08·Ac (2·As na região de emenda por traspasse)",
                   False, 1e4, "cm²", "17.3.5.3.2", ("As", "As,máx"), 2),
    "18.4.2.1 (φ mín)": ("Bitola mínima das barras", "φℓ ≥ 10 mm", True, 1.0, "mm", "18.4.2.1",
                         ("φℓ,mín", "10 mm"), 1),
    "18.4.2.1 (φ máx)": ("Bitola máxima das barras", "φℓ ≤ bmín/8", False, 1.0, "mm", "18.4.2.1",
                         ("φℓ,máx", "bmín/8"), 1),
    "18.4.2.2 (livre mín)": ("Espaçamento livre mínimo", "aℓ ≥ máx(20 mm; φℓ; 1,2·dmáx)", True, 1.0, "mm",
                             "18.4.2.2", ("aℓ", "aℓ,mín"), 1),
    "18.4.2.2 (eixos máx)": ("Espaçamento máximo entre eixos", "s ≤ mín(2·bmín; 400 mm)", False, 1.0, "mm",
                             "18.4.2.2", ("s", "smáx"), 0),
    "18.4.2.2 (vértices)": ("Barra em cada vértice da seção", "uma barra em cada vértice do contorno", True, 1.0,
                            "vértices", "18.4.2.2", ("vértices com barra", "vértices da seção"), 0),
    "18.4.2.2 (circular)": ("Número mínimo de barras na seção circular", "n ≥ 6", True, 1.0, "barras", "18.4.2.2",
                            ("n", "6"), 0),
}


def _verificacao_arranjo(v) -> me.Verificacao:
    nome, expr, capacidade, fator, unidade, item, (s_val, s_lim), casas = _ARRANJO.get(
        v.item, (v.item, "", False, 1.0, "", v.item, ("valor", "limite"), 2))
    valor, limite = v.valor * fator, v.limite * fator
    sol, res = (limite, valor) if capacidade else (valor, limite)
    op = ("≥" if v.ok else "<") if capacidade else ("≤" if v.ok else ">")
    u = f" {unidade}" if unidade in ("cm²", "mm") else ""
    lim = s_lim if s_lim[0].isdigit() else f"{s_lim} = {_br(limite, casas)}{u}"
    calculo = f"{s_val} = {_br(valor, casas)}{u} {op} {lim}"
    if v.item == "17.3.5.3.2" and "emenda" in v.porque:
        calculo = f"2·As (emenda) = {_br(valor, casas)}{u} {op} {lim}"
    taxa = re.search(r"([\d.]+)%·Ac", v.porque) if v.item == "17.3.5.3.2" else None
    if taxa:                                   # a do critério `pilares_taxa_maxima` (D-2065)
        expr = expr.replace("0,08", _br(float(taxa[1]) / 100, 3).rstrip("0"))
    teto = re.search(r"2·bmín; ([\d.]+)\)", v.porque) if v.item == "18.4.2.2 (eixos máx)" else None
    if teto:                                   # o do critério `pilares_espacamento_maximo` (D-4539)
        expr = expr.replace("400", _br(float(teto[1]), casas))
    return me.Verificacao(nome, sol, res, unidade, f"{NORMA}, {item}", _situacao(v.ok), expressao=expr,
                          calculo=calculo, construtiva=not item.startswith("17."))


def _dados(la, res, fck: float, cobrimento: float, gama_c: float) -> me.Secao:
    arr = res.escolha.arranjo
    desc = arr.descricao() if hasattr(arr, "descricao") else str(arr)
    trans = res.transversal
    estribo = trans.texto() if trans is not None else f"φ{res.estribo.phi_t_min:g} c/{res.estribo.s_max / 10:g}"
    fcd = fck / gama_c
    pares = [("Seção (b × h)", f"{_br(la.b * 100, 0)} × {_br(la.h * 100, 0)} cm"),
             ("Trecho do lance", f"cota {_br(la.cota_base)} m a {_br(la.cota_topo)} m"),
             ("Concreto", f"fck = {_br(fck, 0)} MPa; fcd = fck/γc = {_br(fck, 0)}/{_br(gama_c)} = {_br(fcd)} MPa"),
             ("Cobrimento nominal", f"{_br(cobrimento * 100, 1)} cm"),
             ("Armadura longitudinal adotada", (f"{desc}; As = {_br(arr.area * 1e4)} cm²; "
                                                f"ρ = As/Ac = {_br(res.taxa * 100)} %")),
             ("Estribo adotado", estribo.replace("φ", "φ "))]
    if trans is not None and trans.governa:
        pares.append(("Espaçamento dos estribos governado por", me.limpar(trans.governa)))
    # na tabela, só o número e a bitola; a distribuição por face fica nos dados de cada lance (Completo)
    linha = [la.nivel, f"{_br(la.b * 100, 0)} × {_br(la.h * 100, 0)}", f"{_br(la.cota_base)} a {_br(la.cota_topo)}",
             desc.split(" (")[0], _br(arr.area * 1e4), _br(res.taxa * 100), estribo.replace("φ", "φ ")]
    blocos = [me.ChaveValor(pares)]
    fig = _figura_da_secao(la, res, desc, estribo, cobrimento)
    if fig is not None:
        blocos.append(fig)
    return me.Secao(f"{la.nivel}: dados do lance", blocos, resumo=(COLUNAS_DADOS, linha))


def _figura_da_secao(la, res, desc: str, estribo: str, cobrimento: float) -> me.Figura | None:
    """U.15r: a seção dimensionada desenhada (contorno, furos e barras do arranjo adotado, `res.escolha.secao`) e, na
    retangular, o eixo do estribo a c + φt/2 das faces. Só desenho: nenhum número novo."""
    secao = getattr(res.escolha, "secao", None)
    if secao is None or not getattr(secao, "contornos", None):
        return None
    poligonos = [[[float(x), float(y)] for x, y in c] for c in list(secao.contornos) + list(secao.furos)]
    circulos = [[float(b.x), float(b.y), b.bitola_mm / 2000.0, True] for b in secao.barras]
    linhas = []
    xs = [p[0] for p in poligonos[0]]
    ys = [p[1] for p in poligonos[0]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    trans = res.transversal
    phi_t = trans.phi_t if trans is not None and trans.phi_t else res.estribo.phi_t_min
    if len(poligonos) == 1 and len(poligonos[0]) == 4:            # retangular: eixo do estribo
        r = cobrimento + phi_t / 2000.0
        a, b, c, d = x0 + r, x1 - r, y0 + r, y1 - r
        linhas = [[a, c, b, c], [b, c, b, d], [b, d, a, d], [a, d, a, c]]
    textos = [[(x0 + x1) / 2, y0, f"{_br((x1 - x0) * 100, 0)}"], [x1, (y0 + y1) / 2, f"{_br((y1 - y0) * 100, 0)}"]]
    return me.Figura(f"Seção transversal: {_br(la.b * 100, 0)} × {_br(la.h * 100, 0)} cm, "
                     f"{desc.split(' (')[0]}, estribo {estribo.replace('φ', 'φ ')} (cotas em cm)",
                     poligonos, circulos, linhas, textos)


# Intermediário (níveis do memorial, 28/11/2026): cada passo de todos os lances numa tabela só, uma linha por lance;
# o concreto e o cobrimento estão em Materiais e Durabilidade; a conta de cada linha fica no «Completo».
COLUNAS_FLEXAO = ("Lance", "Estação que governa", "Nd (tf)", "Mxd (tf·m)", "Myd (tf·m)", "η (≤ 1)")
COLUNAS_LONGITUDINAL = ("Lance", "Nd,máx (tf)", "As (cm²)", "As,mín (cm²)", "As,máx (cm²)")
COLUNAS_ESBELTEZ = ("Lance", "λx", "λy", "Método de 2ª ordem local")
COLUNAS_CORTANTE = ("Lance", "VSd,x (tf)", "VRd2,x (tf)", "VSd,y (tf)", "VRd2,y (tf)", "Asw/s x / y (cm²/m)")
COLUNAS_DADOS = ("Lance", "Seção (cm)", "Cotas (m)", "Armadura longitudinal", "As (cm²)", "ρ (%)", "Estribo")


def _dimensoes(la, res) -> me.Secao:
    dim = res.dimensoes
    blocos = []
    if dim is None:
        return me.Secao(f"{la.nivel}: dimensões mínimas (13.2.3)",
                        [me.Paragrafo("Seção não retangular: dimensões conferidas no lançamento.")])
    bmin_cm, ac_cm2 = dim.b_min * 100, dim.area * 1e4
    blocos.append(me.Verificacao("Menor dimensão da seção", 14.0, bmin_cm, "cm", f"{NORMA}, 13.2.3",
                                 _situacao(bmin_cm >= 14.0 - 1e-9), expressao="b ≥ 14 cm", construtiva=True,
                                 calculo=f"b = {_br(bmin_cm, 1)} cm ≥ 14 cm"))
    blocos.append(me.Verificacao("Área mínima da seção", 360.0, ac_cm2, "cm²", f"{NORMA}, 13.2.3",
                                 _situacao(ac_cm2 >= 360.0 - 1e-6), expressao="Ac ≥ 360 cm²", construtiva=True,
                                 calculo=f"Ac = {_br(ac_cm2, 0)} cm² ≥ 360 cm²"))
    if dim.gama_n > 1.0 + 1e-9:
        txt = (f"γn = 1,95 − 0,05·b = 1,95 − 0,05·{_br(bmin_cm, 1)} = {_br(dim.gama_n)}: esforços de cálculo "
               "multiplicados por γn (Tabela 13.1)")
    else:
        txt = "b ≥ 19 cm: γn = 1,00 (Tabela 13.1)"
    blocos.append(me.Paragrafo(txt))
    return me.Secao(f"{la.nivel}: dimensões mínimas e γn (13.2.3)", blocos)


ESTACOES = {"topo": "Topo", "base": "Base", "intermediaria": "Intermediária",
            "max_1a_ordem": "Máximo de 1ª ordem no vão", "envoltoria_minima": "Envoltória mínima"}


def _estacao(e: str) -> str:
    return ESTACOES.get(e, e)


MINIMO = "M1d,mín = Nd·(0,015 + 0,03·h)"


def _minimo_da_peca(la, opcoes) -> str:
    """PRE.13: a expressão do momento mínimo do lance pré-moldado, com a parcela fixa que H/400 aumenta."""
    fixa, da_altura = opcoes.m1d_min_coef
    fixa_da_peca, _h = com_o_desaprumo_da_peca(opcoes, la.cota_topo - la.cota_base, min(la.b, la.h)).m1d_min_coef
    return f"M1d,mín = Nd·({_br(fixa_da_peca, 4)} + {_br(da_altura, 2)}·h), por H/400 da NBR 9062:2017, 5.2.3" if fixa_da_peca > fixa else MINIMO


def _origem(porque: str, minimo: str = MINIMO) -> str:
    """A origem da seção para o memorial: as contas internas do motor (em kN) saem do texto."""
    if porque.startswith("envoltória mínima"):
        return f"envoltória mínima, {minimo}, com a 2ª ordem quando λ ≥ λ1 (11.3.3.4.3 e 15.3.2)"
    return me.limpar(porque).replace("(D-226)", "").strip()


def _solicitacoes(la, res, minimo: str = MINIMO) -> me.Secao:
    linhas = []
    for estacao, v in res.escolha.resultado.por_estacao().items():
        s = v.secao
        linhas.append([_estacao(estacao), s.combinacao, _tf(s.n), _tf(s.mx), _tf(s.my), _origem(s.porque, minimo)])
    # níveis do memorial (28/11/2026): Nd, Mxd e Myd de cada estação já estão nas linhas da flexão; a tabela (com a
    # origem de cada momento) fica só no «Completo»
    return me.Secao(f"{la.nivel}: solicitações de cálculo (11.3.3.4.3 e 15.8)", [
        me.Paragrafo("Seção governante de cada estação do lance, com a 2ª ordem local e o momento mínimo de 1ª ordem "
                     "já somados (Md,tot), e γn quando se aplica."),
        me.Tabela(["Estação", "Combinação", "Nd (tf)", "Mxd (tf·m)", "Myd (tf·m)", "Origem"], linhas)], completo=True)


def _flexao(la, res) -> me.Secao:
    blocos = [me.Paragrafo("Aproveitamento η na superfície de interação da seção armada (domínios de deformação da "
                           "17.2.2), com Nd constante: η ≤ 1 atende.")]
    n = getattr(res.escolha.secao, "divisoes_malha", 0)
    if n:                                                                 # D-2626: hipótese marcada na memória
        blocos.append(me.Paragrafo(
            f"Hipótese (critério «pilares_secao_malha_tqs»): os encurtamentos limites do concreto valem no centro do quadro "
            f"extremo de uma malha de {n} × {n} da seção, a 1/{2 * n} do lado para dentro da face, e não na borda. "
            "A armadura fica até cerca de 4 % menor que com o limite na borda."))
    for estacao, v in res.escolha.resultado.por_estacao().items():
        s = v.secao
        blocos.append(me.Verificacao(
            f"Flexão composta oblíqua ({_estacao(estacao).lower()})", v.aproveitamento, 1.0, "", f"{NORMA}, 17.2",
            _situacao(v.ok), combinacao=s.combinacao,
            expressao="η = (Nd; Mxd; Myd) / superfície resistente com Nd constante ≤ 1",
            calculo=(f"Nd = {_tf(s.n)} tf; Mxd = {_tf(s.mx)} tf·m; Myd = {_tf(s.my)} tf·m → "
                     f"η = {_br(v.aproveitamento, 3)} {'≤' if v.ok else '>'} 1")))
    pior = max(res.escolha.resultado.por_estacao().items(), key=lambda kv: kv[1].aproveitamento, default=None)
    resumo = ()
    if pior is not None:
        estacao, v = pior
        resumo = (COLUNAS_FLEXAO, [la.nivel, _estacao(estacao), _tf(v.secao.n), _tf(v.secao.mx), _tf(v.secao.my),
                                   _br(v.aproveitamento, 3)])
    return me.Secao(f"{la.nivel}: flexão composta oblíqua (17.2)", blocos, resumo=resumo)


def _longitudinal(la, res, cobrimento: float, opcoes, circular: bool) -> me.Secao:
    """As verificações do detalhamento do arranjo escolhido: as mesmas que o aceitaram no motor
    (`arranjos.Escolha.detalhamento`); só nos resultados antigos, sem elas, o `verificar_arranjo` é pedido de novo."""
    nd = max((v.secao.n for v in res.escolha.resultado.verificadas), default=0.0)
    det = tuple(getattr(res.escolha, "detalhamento", ()) or ())
    if not det:
        from estructo.pilares.verificacao import verificar_arranjo
        phi_t = (res.transversal.phi_t if res.transversal is not None and res.transversal.phi_t
                 else res.estribo.phi_t_min)
        det = verificar_arranjo(res.escolha.secao, [("Nd", nd, 0.0, 0.0)], emenda_traspasse=opcoes.emenda_traspasse,
                                circular=circular, cobrimento=cobrimento, estribo_mm=phi_t, aproveitamento=False,
                                fator_vertice=opcoes.fator_vertice, taxa_maxima=opcoes.taxa_maxima,
                                espacamento_maximo_mm=opcoes.espacamento_maximo_mm)
    blocos = [me.Paragrafo(f"Nd máximo do lance = {_tf(nd)} tf (com γn).")]
    blocos += [_verificacao_arranjo(v) for v in det]
    recusados = getattr(res.escolha, "recusados", ()) or ()
    if recusados:
        blocos.append(me.Paragrafo("Arranjos mais leves testados antes do adotado, do mais leve ao mais pesado, com o "
                                   "passo que reprovou cada um:", completo=True))
        blocos.append(me.Tabela(["Arranjo", "Passo que reprovou"],
                                [[a.descricao() if hasattr(a, "descricao") else str(a), _texto(m)]
                                 for a, m in recusados], completo=True))
    def _lim(item, campo):          # As,mín é o solicitante da 17.3.5.3.1 (As ≥ As,mín); As,máx o resistente
        v = next((b for b in blocos if isinstance(b, me.Verificacao) and b.referencia.endswith(item)), None)
        return getattr(v, campo) if v is not None else None
    as_min, as_max = _lim("17.3.5.3.1", "solicitante"), _lim("17.3.5.3.2", "resistente")
    area = res.escolha.arranjo.area * 1e4
    resumo = (COLUNAS_LONGITUDINAL, [la.nivel, _tf(nd), _br(area), "—" if as_min is None else _br(as_min),
                                     "—" if as_max is None else _br(as_max)])
    return me.Secao(f"{la.nivel}: armadura longitudinal (17.3.5.3 e 18.4.2)", blocos, resumo=resumo)


def _texto(t: str) -> str:
    """Texto de motor para o memorial: sem referências internas e com vírgula decimal nos números (os itens da norma,
    como 17.3.5.3.1, ficam)."""
    import re
    t = me.limpar(t)
    return re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])",
                  lambda m: m.group(0) if t[:m.start()].endswith(("(", "Tabela ", "item ")) else
                  f"{m.group(1)},{m.group(2)}", t)


def _esbeltez(la, res, minimo: str = MINIMO) -> me.Secao | None:
    """λx e λy do lance (15.8.2) e o método de 2ª ordem local, quando o dimensionamento os guarda."""
    esb = tuple(getattr(res, "esbeltez", ()) or ())
    if not esb:
        return None
    from estructo.pilares.calculadora import METODOS_2A_ORDEM
    lx, ly = esb
    metodo = METODOS_2A_ORDEM.get(getattr(res, "metodo", ""), getattr(res, "metodo", "") or "não informado")
    pares = [("λx = ℓe,x/ix", _br(lx, 1)), ("λy = ℓe,y/iy", _br(ly, 1)),
             ("Raio de giração", "i = √(I/Ac) da seção bruta"),
             ("Método de 2ª ordem local", metodo)]
    blocos = [me.ChaveValor(pares)]
    blocos.append(me.Paragrafo("O lance foi aceito pelo motor nos limites da 15.8.1 (λ ≤ 200, ou Nd < 0,10·fcd·Ac) "
                               "e com o método da 15.8.3 próprio da esbeltez; a 2ª ordem local entra nos Md,tot das "
                               "solicitações a seguir."))
    blocos += _passo_da_segunda_ordem(res, minimo)
    return me.Secao(f"{la.nivel}: esbeltez e 2ª ordem local (15.8)", blocos,
                    resumo=(COLUNAS_ESBELTEZ, [la.nivel, _br(lx, 1), _br(ly, 1), metodo]))


def _alfa_b(d) -> str:
    """αb com o caso da 15.8.2 que o deu (os momentos e o mínimo são os da análise do motor)."""
    e = d.esbeltez
    if d.m_vao is not None:
        caso = "carga transversal no lance"
    elif e.alfa_b == 1.0 and max(abs(d.m_topo), abs(d.m_base)) < e.m1d_min:
        caso = "momentos de 1ª ordem menores que M1d,mín"
    else:
        caso = "0,60 + 0,40·MB/MA, com 0,40 ≤ αb ≤ 1,0"
    return f"{_br(e.alfa_b)} ({caso})"


def _passo_da_segunda_ordem(res, minimo: str = MINIMO) -> list:
    """U.15b: αb, λ1, M1d,mín e M2 de cada direção (15.8.2, 11.3.3.4.3 e 15.8.3.3), da combinação que governa a
    seção intermediária. Os números são os que o motor guardou (`secoes_lance.DirecaoLance.esbeltez`); no método geral
    e nos resultados antigos, sem esse registro, a seção fica só com o λ."""
    inter = res.escolha.resultado.por_estacao().get("intermediaria")
    direcoes = tuple(getattr(inter.secao, "direcoes", ()) or ()) if inter is not None else ()
    if len(direcoes) != 2 or any(d.esbeltez is None for d in direcoes):
        return []
    s = inter.secao
    blocos = [me.Paragrafo(f"Passo a passo da 15.8.2 na combinação {s.combinacao} (a que governa a seção "
                           f"intermediária), com Nd = {_tf(direcoes[0].nd)} tf, o maior N do lance.")]
    if "× γn" in s.porque and "entrada × γn" not in s.porque:
        blocos.append(me.Paragrafo("Os valores abaixo são anteriores ao γn, que multiplica Nd e Md,tot no fim "
                                   "(13.2.3)."))
    for nome, momento, d in (("x", "Mx", direcoes[0]), ("y", "My", direcoes[1])):
        e = d.esbeltez
        dispensa = e.lam < e.lambda_1
        blocos.append(me.Paragrafo(f"Direção {nome} ({momento}, h = {_br(d.h * 100, 1)} cm)"))
        blocos.append(me.ChaveValor([
            ("M1d no topo; M1d na base", f"{_tf(d.m_topo)}; {_tf(d.m_base)} tf·m"),
            (minimo, f"{_tf(e.m1d_min)} tf·m"),
            ("αb (15.8.2)", _alfa_b(d)),
            ("e1/h = M1d,A/(Nd·h)", _br(e.e1_sobre_h, 3)),
            ("λ1 = (25 + 12,5·e1/h)/αb, 35 ≤ λ1 ≤ 90", _br(e.lambda_1, 1)),
            ("λ × λ1", f"{_br(e.lam, 1)} < {_br(e.lambda_1, 1)}: 2ª ordem local dispensada" if dispensa else
             f"{_br(e.lam, 1)} ≥ {_br(e.lambda_1, 1)}: 2ª ordem local calculada"),
            # D-1081: com o mínimo só pela envoltória mínima (15.3.2), a seção intermediária leva o M1d,A real
            ("M1d,A (com o mínimo)" if d.m1d_a >= e.m1d_min - 1e-9 else
             "M1d,A (real; o mínimo fica na envoltória mínima, 15.3.2)", f"{_tf(d.m1d_a)} tf·m"),
            ("Md,tot (15.8.3.3.4, com a fluência da 15.8.4 somada ao M1d,A)" if e.lam > 90.0 else "Md,tot (15.8.3.3)",
             f"{_tf(d.md_tot)} tf·m"),
            ("M2 = Md,tot − M1d,A", f"{_tf(max(0.0, d.md_tot - d.m1d_a))} tf·m")]
            # D-1760: na seção intermediária vai αb·M1d,A + M2, sem o «≥ M1d,A» (coberto pelo topo e pela base)
            + ([("Seção intermediária: αb·M1d,A + M2 (D-1760)", f"{_tf(d.md_meio)} tf·m")]
               if getattr(d, "md_meio", None) is not None else [])))
    return blocos


def _estribos(la, res) -> me.Secao:
    m, t = res.estribo, res.transversal
    blocos = [me.Paragrafo(_texto(m.porque))]
    phi_t = t.phi_t if t is not None and t.phi_t is not None else None
    s = t.s if t is not None and t.s is not None else None
    if phi_t is not None:
        blocos.append(me.Verificacao("Bitola do estribo", m.phi_t_min, phi_t, "mm", f"{NORMA}, 18.4.3",
                                     _situacao(phi_t >= m.phi_t_min - 1e-9), expressao="φt ≥ máx(5 mm; φℓ/4)",
                                     construtiva=True,
                                     calculo=f"φt = {_br(phi_t, 1)} mm ≥ {_br(m.phi_t_min, 1)} mm"))
    if s is not None:
        blocos.append(me.Verificacao("Espaçamento dos estribos", s, m.s_max, "mm", f"{NORMA}, 18.4.3",
                                     _situacao(s <= m.s_max + 1e-9), expressao="s ≤ mín(200 mm; bmín; 12·φℓ)",
                                     construtiva=True,
                                     calculo=f"s = {_br(s, 0)} mm ≤ {_br(m.s_max, 0)} mm"))
    if t is not None and t.phi_t is None:
        blocos.append(me.Verificacao("Estribo do lance", None, None, "", f"{NORMA}, 18.4.3", me.NAO_ATENDE,
                                     expressao="uma bitola de estribo dos critérios que atenda",
                                     calculo="; ".join([me.limpar(t.porque)] + [
                                         f"φt = {_br(phi, 1)} mm recusado: {_texto(motivo)}"
                                         for phi, motivo in t.recusadas])))
    return me.Secao(f"{la.nivel}: estribos (18.4.3)", blocos)


def _cortante(la, res) -> me.Secao:
    blocos = [me.Paragrafo("Modelo de cálculo I, estribos a 90°: VRd2 = 0,27·(1 − fck/250)·fcd·bw·d; "
                           "Vc0 = 0,6·fctd·bw·d; Asw/s = (VSd − Vc)/(0,9·d·fywd).")]
    for eixo, c in (("x", res.cortante_x), ("y", res.cortante_y)):
        blocos.append(me.Verificacao(
            f"Compressão da biela, cortante em {eixo}", abs(c.vsd) / KN_POR_TF, c.vrd2 / KN_POR_TF, "tf",
            f"{NORMA}, 17.4.2.2", _situacao(c.ok_biela), expressao="VSd ≤ VRd2",
            calculo=(f"VSd = {_tf(abs(c.vsd))} tf {'≤' if c.ok_biela else '>'} VRd2 = {_tf(c.vrd2)} tf; "
                     f"Vc0 = {_tf(c.vc0)} tf; Vc = {_tf(c.vc)} tf; "
                     f"Asw/s = {_br(c.asw_s * 1e4)} cm²/m (mínima {_br(c.asw_s_min * 1e4)} cm²/m)")))
    t = res.transversal
    if t is not None and t.combinacoes:
        for eixo, chave in (("x", "interacao_x"), ("y", "interacao_y")):
            pior = max(t.combinacoes, key=lambda c: getattr(c, chave))
            u = getattr(pior, chave)
            if pior.torcao is None and not pior.torcoes:
                continue                                  # sem torção: a interação é a própria biela acima
            blocos.append(me.Verificacao(
                f"Cortante e torção juntas, em {eixo}", u, 1.0, "", f"{NORMA}, 17.7.2.2", _situacao(u <= 1.0 + 1e-9),
                combinacao=pior.combinacao, expressao="VSd/VRd2 + TSd/TRd2 ≤ 1",
                calculo=f"VSd/VRd2 + TSd/TRd2 = {_br(u, 3)} {'≤' if u <= 1.0 + 1e-9 else '>'} 1",
                detalhe=u <= 0.10))        # interação até 10 %: só no memorial «Completo» (níveis, 28/11/2026)
    cx, cy = res.cortante_x, res.cortante_y
    resumo = (COLUNAS_CORTANTE, [la.nivel, _tf(abs(cx.vsd)), _tf(cx.vrd2), _tf(abs(cy.vsd)), _tf(cy.vrd2),
                                 f"{_br(max(cx.asw_s, cx.asw_s_min) * 1e4)} / {_br(max(cy.asw_s, cy.asw_s_min) * 1e4)}"])
    return me.Secao(f"{la.nivel}: força cortante (17.4.2.2 e 17.7.2.2)", blocos, resumo=resumo)


def secoes_do_lance(la, res, *, fck: float, cobrimento: float, opcoes=None, circular: bool = False,
                    gama_c: float = 1.4, pre_moldado: bool = False) -> list:
    """As seções da memória de um lance dimensionado (`la`: `processamento.LanceProcessado`; `res`: o
    `ResultadoPilar` dele)."""
    from estructo.pilares.opcoes import OpcoesPilar
    opcoes = opcoes or OpcoesPilar()
    minimo = _minimo_da_peca(la, opcoes) if pre_moldado else MINIMO
    secoes = [_dados(la, res, fck, cobrimento, gama_c), _dimensoes(la, res), _esbeltez(la, res, minimo),
              _solicitacoes(la, res, minimo), _flexao(la, res), _longitudinal(la, res, cobrimento, opcoes, circular),
              _estribos(la, res), _cortante(la, res)]
    secoes = [x for x in secoes if x is not None]
    if res.pendencias:
        secoes.append(me.Secao(f"{la.nivel}: pendências do cálculo", [
            me.Verificacao("Cálculo completo do lance", None, None, "", NORMA, me.PENDENTE,
                           expressao="nenhuma pendência do motor", calculo=_texto(p)) for p in res.pendencias]))
    return secoes


LADOS_DA_MONTAGEM = ("+x", "+y", "−x", "−y")
COLUNAS_PECA = ("Armadura", "ρ (%)", "Saque (%)", "Levantamento (%)", "Montagem (%)")


def _da_montagem(m, d) -> me.Verificacao:
    """D-2971: a pior seção do pilar em pé sozinho, com as vigas de um lado, ou de dois lados vizinhos."""
    x, vigas = m.secao, " e ".join(LADOS_DA_MONTAGEM[k] for k in m.caso.lados)
    termos = " + ".join(f"({_tf(abs(sd))}/{_tf(rd)})^1,2" for sd, rd in ((x.mu, m.mru), (x.mv, m.mrv)))
    return me.Verificacao(
        "Pilar sozinho na montagem", m.indice, 1.0, "", "NBR 9062:2017 5.2.3 e Anexo A; NBR 6118:2023 17.2.5.2", _situacao(m.atende),
        combinacao=f"{f'vigas só do lado {vigas}' if vigas else 'sem vigas'}, seção a {_br(x.s)} m da base, Nd = {_tf(x.n)} tf",
        expressao="[(Mdx/MRdx)^1,2 + (Mdy/MRdy)^1,2]^(1/1,2) ≤ 1,0", calculo=f"[{termos}]^(1/1,2) = {_br(m.indice)}")


def _das_ligacoes(peca) -> list:
    """PRE.13b: a face atrás do consolo mais armado de cada direção e o cintamento do topo."""
    from estructo.pilares.peca_ligacoes import area_da_face, pior_da_face
    blocos = []
    for t in pior_da_face(peca.tirantes):
        area = area_da_face(peca.arranjo, t.eixo)
        blocos.append(me.Verificacao(f"Armadura da face do consolo {t.consolo}", t.area * 1e4, area * 1e4, "cm²", "NBR 9062:2017 7.3.3.14", _situacao(area >= t.area),
                                     expressao="As,tirante ≤ As,face", calculo=f"{_br(t.area * 1e4)} contra {_br(area * 1e4)} cm²"))
    c = peca.cintamento
    if c is not None:
        k = max((0, 1), key=lambda i: c.fendilhamento[i] + c.hd[i])
        phi = _br(c.phi, 1).removesuffix(",0")
        blocos.append(me.Verificacao(
            "Cintamento do topo", c.area * 1e4, c.adotada * 1e4, "cm²", "NBR 9062:2017 6.2.3", _situacao(c.atende),
            combinacao=f"ø {phi} c/{_br(c.espacamento_cm, 1).removesuffix(',0')} nos {_br(c.altura)} m de cima, 2 ramos",
            expressao="As = γn·(ΣT + Hd)/fyd, T = 0,25·Fd·(1 − a/b); 2/3 no terço de cima",
            calculo=f"{_br(c.gama_n)}·({_tf(c.fendilhamento[k])} + {_tf(c.hd[k])}) tf → {_br(c.area * 1e4)} cm²; no terço de cima "
                    f"{_br(c.no_terco * 1e4)} de {_br(c.area * 2e4 / 3.0)} cm²"))
    pior = max(peca.contatos, key=lambda x: x.tensao, default=None)
    if pior is not None and pior.a * pior.b > 0.0:
        blocos.append(me.Verificacao(
            f"Almofada da {pior.viga} no topo", pior.tensao, pior.limite, "MPa", "NBR 9062:2017 7.2.1.6", _situacao(pior.atende), combinacao="em serviço, Fk = Fd/1,4",
            expressao="σ = Fk/(a·b) ≤ σadm", calculo=f"{_tf(pior.fk)} tf em {_br(pior.a * 100, 0)} × {_br(pior.b * 100, 0)} cm → {_br(pior.tensao)} MPa"))
    return blocos


def secao_da_peca(peca) -> me.Secao:
    """PRE.13: a armadura única da peça e as verificações dela antes da obra pronta. `peca`: a `peca_unica.PecaArmada`, ou o motivo da falta."""
    titulo = "Peça pré-moldada: armadura única"
    if isinstance(peca, str):
        return me.Secao(titulo, [me.Aviso(f"Sem a armadura única da peça ({me.limpar(peca)}); vale a de cada lance.")])
    d, arr = peca.dados, peca.arranjo
    taxa = arr.area / (d.b * d.h) * 100.0
    dados = [("Armadura", f"{arr.n_barras} ø {_br(arr.bitola_mm, 1).removesuffix(',0')}, As = {_br(arr.area * 1e4)} cm², ρ = {_br(taxa)} %, igual em "
                          f"todos os lances (peça de {_br(d.comprimento)} m)"),
             ("Estribos", "; ".join(f"{f.quantidade} c/{_br(f.espacamento_cm, 1).removesuffix(',0')} de {_br(f.s0)} a {_br(f.s1)} m" for f in peca.faixas)
              + ", da base para o topo")]
    m, da_montagem = peca.montagem, peca.dados_montagem
    if m is not None:
        dados.append(("Montagem", f"balanço de {_br(da_montagem.comprimento - da_montagem.embutimento)} m engastado no cálice, fck = {_br(da_montagem.fck, 0)} MPa, "
                                  f"γf = {_br(da_montagem.gama_f)}, desaprumo H/400, peso das vigas onde assentam (o do balanço engastado, no centro de gravidade) e 2ª ordem com 0,4·Eci·Ic"))
    blocos: list = [me.ChaveValor(dados)]
    pior: dict[str, float] = {}
    for v in peca.verificacoes:
        uso = max(v.msd / v.mrd, v.sigma / v.limite)
        pior[v.fase.nome] = max(pior.get(v.fase.nome, 0.0), uso)
        blocos.append(me.Verificacao(f"Flexão no {v.fase.nome}", v.msd / KN_POR_TF, v.mrd / KN_POR_TF, "tf·m", "NBR 9062:2017 5.3.2", _situacao(v.atende),
                                     combinacao=f"altura {v.face}, fck = {_br(v.fase.fck, 0)} MPa", expressao="MSd ≤ MRd; σs ≤ limite",
                                     calculo=f"MSd = {_tf(v.msd)} ≤ MRd = {_tf(v.mrd)} tf·m; σs = {_br(v.sigma, 0)} ≤ {_br(v.limite, 0)} MPa"))
    blocos += memoria_alca.blocos(peca.alca, peca.sem_alca)
    if m is not None:
        blocos.append(_da_montagem(m, d))
    blocos += _das_ligacoes(peca)
    blocos += [me.Aviso(me.limpar(x)) for x in peca.avisos]
    usos = [_br(u * 100.0, 0) for u in pior.values()][:2]
    return me.Secao(titulo, blocos, resumo=(COLUNAS_PECA, [f"{arr.n_barras} ø {_br(arr.bitola_mm, 1).removesuffix(',0')}", _br(taxa), *usos,
                                                           _br(m.indice * 100.0, 0) if m is not None else "—"]))


def memoria_do_pilar(pilar, *, fck, cobrimento: float, opcoes=None, circular: bool = False,
                     gama_c: float = 1.4, pecas=(), pre_moldado: bool = False) -> me.Memoria:
    """A memória do pilar (`processamento.PilarProcessado`), lance a lance, de baixo para cima. Lance sem
    dimensionamento (erro do motor ou sem esforços) entra como NÃO VERIFICADO, com o motivo, e vai às pendências.
    `fck`: MPa, ou uma função (lance) → MPa quando muda por pavimento (o mesmo do dimensionamento); `opcoes`:
    `OpcoesPilar`, ou uma função (lance) → `OpcoesPilar` (critérios por planta e elemento, como o processamento).
    `gama_c`: o dos critérios (combinações normais). `pecas`: as peças pré-moldadas dele (`secao_da_peca`).
    `pre_moldado`: o momento mínimo dele olha o H/400."""
    secoes, pendencias = [], []
    for la in pilar.lances:
        if la.erro is not None:
            secoes.append(me.Secao(f"{la.nivel}: dimensionamento", [
                me.Verificacao("Dimensionamento do lance", None, None, "", NORMA, me.NAO_VERIFICADO,
                               expressao="lance dimensionado pelo processamento", calculo=me.limpar(la.erro))]))
            pendencias.append(f"lance {la.nivel}: {me.limpar(la.erro)}")
            continue
        f = fck(la) if callable(fck) else fck
        o = opcoes(la) if callable(opcoes) else opcoes
        secoes += secoes_do_lance(la, la.resultado, fck=float(f), cobrimento=cobrimento, opcoes=o,
                                  circular=circular, gama_c=gama_c, pre_moldado=pre_moldado)
        pendencias += [f"lance {la.nivel}: {me.limpar(p)}" for p in la.resultado.pendencias]
    secoes += [secao_da_peca(x) for x in pecas]
    pendencias += [me.limpar(a) for a in pilar.avisos]
    return me.Memoria(pilar.pilar_id, f"Pilar {pilar.nome}", CATEGORIA, "", secoes, [], pendencias)


def memorias_do_processamento(edificio, proc, opcoes_de=None, gama_c: float = 1.4, pecas=None) -> list[me.Memoria]:
    """As memórias de todos os pilares de um `processamento.ProcessamentoPilares`, na ordem natural dos nomes.
    `opcoes_de(pilar_id, planta)`: as `OpcoesPilar` efetivas (as do processamento); None = as padrão. O fck de
    cada lance é o do dimensionamento: o do pilar ou o da planta do lance (`Edificio.fck_do_pavimento`). `pecas`: {id do pilar: [peça armada]} (PRE.13)."""
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    pilares = {p.id: p for p in edificio.pilares}
    pavs = {p.id: p for p in edificio.pavimentos}
    saida = []
    for pp in proc.ordenados():
        p = pilares.get(pp.pilar_id)
        if p is None:
            continue

        def fck(la, p=p):
            pav = pavs.get(la.lance_id.partition("#")[0])
            return fck_do_pilar(edificio, p, pav) if pav is not None else p.fck or edificio.fck_pilares
        saida.append(memoria_do_pilar(pp, fck=fck, cobrimento=cobrimento_do_pilar(edificio, p),
                                      opcoes=((lambda la, pid=pp.pilar_id: opcoes_de(pid, la.lance_id.partition("#")[0]))
                                              if opcoes_de else None),
                                      circular=getattr(p, "forma", "") == "Circular", gama_c=gama_c, pecas=(pecas or {}).get(p.id, ()),
                                      pre_moldado=fck_final_da_peca(edificio, p, "Pilar") is not None))
    return saida
