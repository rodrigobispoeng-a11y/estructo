"""M.4a (28/11/2026): memória de cálculo da sapata passo a passo, a partir do processamento das sapatas (pedido do Eng.
Rodrigo: «a indicação exatamente do passo que não atende», no modelo das memórias do CYPE 3D). Sem Qt.

A memória não calcula: escreve o que o processamento guardou (`processamento.SapataProcessada`):
- o solo de `cargas.verificar_sapata`, por combinação: área comprimida mínima (2/3 nas características, 50 % nas de
  cálculo) e pressão de borda × σadm nas características (NBR 6122:2022, 7.6.2);
- a flexão do motor do SapataCalc na combinação que governa cada malha (`motor.envoltoria`): Md, d, As calculada,
  As,mín (NBR 6118, 17.3.5.2.1) e o arranjo adotado;
- as demais verificações estruturais do motor (`motor.verificacoes_estruturais`: punção, cortante, bielas e tirantes,
  pressão de contato, ancoragem, arranque), uma linha por resultado diferente, com a conta que o motor escreveu e as
  combinações em que ela vale.

Unidades: as forças saem em tf, os momentos em tf·m e as pressões no solo em tf/m² (tf na tela, decisão do Eng.
Rodrigo); as tensões no concreto ficam em MPa, como na norma.
"""
from __future__ import annotations

import re
from types import SimpleNamespace as NS

from estructo import memoria as me
from estructo.memoria_enxuta import combinacoes_curtas
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

KN_POR_TF = 9.80665
NORMA_SOLO = "NBR 6122:2022, 7.6.2"
FLEXAO = "Flexão e armaduras"            # o motor escreve a flexão em texto; a memória usa os números do `design`
CHAVES_MALHA = {"inferior_x": "inferior em x", "inferior_y": "inferior em y", "superior_x": "superior em x",
                "superior_y": "superior em y"}


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _tf(kn: float, casas: int = 2) -> str:
    return _br(kn / KN_POR_TF, casas)


def texto_do_motor(t: str, atende: bool | None = None) -> str:
    """O texto de conta do motor no padrão do memorial: kN → tf, kN·m → tf·m, kN/m → tf/m, kPa → tf/m², vírgula
    decimal (os itens da norma, como 19.5.3.1, ficam) e o «≤?» do motor resolvido pela situação («≤» quando atende,
    «×» quando não: a comparação fica, sem afirmar o que não vale)."""
    def conv(m, fator, unidade):
        return f"{float(m.group(1)) / fator:.2f} {unidade}"
    t = _comparacoes(me.limpar(t), atende)           # antes da conversão: os dois números na unidade do motor
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN·m", lambda m: conv(m, KN_POR_TF, "tf·m"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN/m(?![²\w])", lambda m: conv(m, KN_POR_TF, "tf/m"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN(?![·/\w])", lambda m: conv(m, KN_POR_TF, "tf"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kPa", lambda m: conv(m, KN_POR_TF, "tf/m²"), t)
    return re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])", lambda m: m.group(0) if _e_item(t[:m.start()])
                  and not _com_unidade(t[m.end():]) else f"{m.group(1)},{m.group(2)}", t)


def _comparacoes(t: str, atende: bool | None) -> str:
    """RE.1: o sinal pelos dois números da comparação («VSd = 56,16 tf > VRd1 = 39,81 tf» na seção que atende com
    estribos); sem os dois números na mesma unidade, ou iguais no arredondamento, pela situação."""
    def sinal(m):
        a, b = float(m.group(1)), float(m.group(5))
        unidade, outra = m.group(2).strip(), re.match(r"\s?([^\s;,.()]*)", t[m.end():]).group(1)
        if a == b or (unidade and unidade != outra):
            return m.group(0)
        menor = m.group(3) == "≤?"
        ok = a < b if menor else a > b
        return f"{m.group(1)}{m.group(2)}{('≤' if ok else '>') if menor else ('≥' if ok else '<')}{m.group(4)}{m.group(5)}"
    t = re.sub(r"(?<![\d.])(-?\d+(?:\.\d+)?)([^\d≤≥;=]{0,8})(≤\?|≥\?)(\s*(?:(?!-?\d)[^=≤≥;()]*(?:\([^()]*\)[^=≤≥;()]*)*= ?)?)(-?\d+(?:\.\d+)?)(?![\d.]*[·Ø/])",
               sinal, t)
    return t.replace("≤?", "≤" if atende else "×").replace("≥?", "≥" if atende else "×")


def _com_unidade(depois: str) -> bool:
    """Número seguido de unidade («(6.03 cm²)», «(3.59 cm²/m»): é medida, não item de norma."""
    return bool(re.match(r"\s?(cm|mm|m|tf|kN|MPa|kPa|%)(?![a-zA-Z])", depois))


def _e_item(antes: str) -> bool:
    """O número de dois níveis é item de norma (fica com ponto) quando vem depois de «(», «item», «Tabela», da norma
    («NBR 6118:2026, 17.2») ou de outro item na mesma lista («22.3.1 e 22.3.2»)."""
    return bool(antes.endswith(("(", "item ", "itens ", "Tabela ", "seção ")) or
                re.search(r"NBR \d+:\d{4},?\s*$", antes) or re.search(r"\d+\.\d+(\.\d+)*\)?\s*(e|,|;)\s*$", antes))


def referencias(fonte: str, maximo: int = 4) -> str:
    """Os itens de norma da fonte do motor (os de três ou mais níveis, na ordem, sem repetir), para a coluna de
    referência: «NBR 6118:2026, 22.3.1 (…) e 22.3.2 (…); 22.6.3» → «NBR 6118:2026, 22.3.1, 22.3.2, 22.6.3»; a fonte
    inteira vai para o Completo."""
    norma = re.search(r"NBR \d+:\d{4}", fonte)
    itens = list(dict.fromkeys(m.group(0) for m in re.finditer(r"(?<![\d.])\d+\.\d+\.\d+(?:\.\d+)*", fonte)
                               if not re.search(r"(?<![:\d])\d{4},\s*$", fonte[:m.start()])))[:maximo]   # livro: (Bastos, 2019, 1.6)
    if norma and itens:
        return f"{norma.group(0)}, {', '.join(itens)}"
    return me.limpar(fonte).split(" (")[0]


def _situacao(atende: bool | None) -> str:
    return me.ATENDE if atende is True else me.NAO_ATENDE if atende is False else me.NAO_VERIFICADO


def _sapata_do_modelo(edificio, sp):
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", []) or []:
            if s.id == sp.sapata_id:
                return pav, s
    return None, None


def _dados(edificio, sp, pav, s) -> me.Secao:
    from estructo.fundacoes.sapatas.calculo import materiais
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    xs = [x for x, _y in s.contorno]
    ys = [y for _x, y in s.contorno]
    mat, cob = materiais(edificio, s)
    forma = "reta" if abs(s.altura_borda - s.altura) < 1e-9 else "chanfrada"
    pares = [("Pilares", ", ".join(nomes.get(i, i) for i in s.pilares) or "—"),
             ("Base B × L", f"{_br(max(xs) - min(xs))} × {_br(max(ys) - min(ys))} m"),
             ("Altura h1 / h0", f"{_br(s.altura)} / {_br(s.altura_borda)} m ({forma})"),
             ("Profundidade de apoio Df", me.NAO_INFORMADO if s.profundidade is None else f"{_br(s.profundidade)} m"),
             ("Tensão admissível σadm", me.NAO_INFORMADO if s.tensao_admissivel is None else
              f"{_tf(s.tensao_admissivel)} tf/m²"),
             ("Concreto e aço", f"fck = {_br(mat.fck, 0)} MPa; fyk = {_br(mat.fyk, 0)} MPa"),
             ("Cobrimento nominal", f"{_br(cob * 100, 1)} cm"),
             ("Modelo", "motor do SapataCalc (rígida: CEB-70 e bielas; flexível: placa), solo de contato rígido"),
             ("Combinações", combinacoes_curtas(", ".join(c.nome for c in sp.combinacoes)) or "—")]
    return me.Secao("Dados da sapata", [me.ChaveValor(pares)])


def _solo(sp) -> me.Secao:
    """Área comprimida e pressão de borda: a linha da combinação que governa cada uma e a tabela de todas (Completo)."""
    r = sp.resultado
    linhas, area, pressao = [], [], []
    for so in r.solo:
        a = next((v for v in so.verificacoes if v.nome.lower().startswith("área")), None)
        p = next((v for v in so.verificacoes if v.nome.lower().startswith("pressão")), None)
        car = so.natureza == "característica"
        if a is not None:
            area.append((so, a))
        if p is not None and car:
            pressao.append((so, p))
        linhas.append([so.combinacao.nome, so.natureza or "—",
                       "—" if a is None or a.valor is None else f"{_br(a.valor * 100, 0)} %",
                       "—" if p is None or p.valor is None else _tf(p.valor),
                       "—" if p is None or p.limite is None or not car else _tf(p.limite)])
    blocos = [me.Paragrafo("Contato rígido sem tração (pressão afim sobre a área comprimida), com o peso próprio e o "
                           "reaterro. A área comprimida mínima é 2/3 da base nas combinações características e 50 % "
                           "nas de cálculo; a pressão de borda se compara à σadm nas características, com 1,15·σadm "
                           "quando o vento é a ação principal.")]
    falhas_area = [(so, v) for so, v in area if v.atende is False]
    for so, v in falhas_area or ([min(area, key=lambda x: x[1].valor - x[1].limite)] if area else []):
        blocos.append(me.Verificacao(
            "Área comprimida mínima", v.limite, v.valor, "", NORMA_SOLO, _situacao(v.atende),
            combinacao=so.combinacao.nome, expressao="Ac/A ≥ 2/3 (característica) ou 0,50 (cálculo)",
            calculo=(f"Ac/A = {_br(v.valor * 100, 0)} % {'≥' if v.atende else '<'} "
                     f"{_br(v.limite * 100, 0)} %")))
    if pressao:
        falhas = [(so, v) for so, v in pressao if v.atende is False]
        verificadas = [(so, v) for so, v in pressao if v.limite is not None]
        for so, v in falhas or ([max(verificadas, key=lambda x: x[1].valor / x[1].limite)] if verificadas else []):
            blocos.append(me.Verificacao(
                "Pressão de borda no solo", v.valor / KN_POR_TF, v.limite / KN_POR_TF, "tf/m²", v.fonte or NORMA_SOLO,
                _situacao(v.atende), combinacao=so.combinacao.nome, expressao="σmáx ≤ σadm",
                calculo=(f"σmáx = {_tf(v.valor)} tf/m² {'≤' if v.atende else '>'} σadm = {_tf(v.limite)} tf/m²")))
        if not verificadas:
            blocos.append(me.Verificacao("Pressão de borda no solo", None, None, "tf/m²", NORMA_SOLO,
                                         me.NAO_VERIFICADO, expressao="σmáx ≤ σadm",
                                         calculo="sem a tensão admissível do solo na sapata"))
    blocos.append(me.Tabela(["Combinação", "Natureza", "Ac/A", "σmáx (tf/m²)", "σadm (tf/m²)"], linhas,
                            completo=True))
    return me.Secao("Solo: área comprimida e pressão de borda (NBR 6122:2022, 7.6.2)", blocos)


def _design(r, combinacao: str) -> dict:
    for res in r.motor["analise"].get("results") or []:
        if res.get("case") == combinacao:
            return res.get("design") or {}
    return {}


def _flexao(sp) -> me.Secao:
    """Cada malha na combinação que a governa (`motor.envoltoria`): Md, d, As calculada, As,mín e o arranjo."""
    r = sp.resultado
    env = r.motor["envoltoria"]
    blocos, linhas = [me.Paragrafo(
        "Momento na seção S1 do CEB-70 (0,15·ap dentro do pilar) na sapata rígida, ou o da placa na flexível; "
        "armadura pelo diagrama retangular (17.2.2) com x/d ≤ 0,45 (14.6.4.3) e As,mín pela Tabela 17.3 sobre b·h na "
        "largura toda (17.3.5.2.1).")], []
    for chave, comb in (env.get("combinacoes") or {}).items():
        a = (_design(r, comb).get("armaduras") or {}).get(chave)
        if not a:
            continue
        nome = CHAVES_MALHA.get(chave, chave.replace("_", " "))
        req, ef = float(a.get("req") or 0.0), float(a.get("As") or 0.0)
        md, minimo, calc = a.get("Md"), float(a.get("minimo") or 0.0), float(a.get("calc") or 0.0)
        arranjo = f"{a.get('n')} Ø{_br(float(a.get('phi')), 1)} c/{_br(float(a.get('s')) * 100, 1)} cm"
        ok = bool(a.get("ok")) and ef >= req - 1e-9
        linhas.append([nome, comb, "—" if md is None else _tf(md), _br(calc), _br(minimo), _br(req), arranjo,
                       _br(ef)])
        blocos.append(me.Verificacao(
            f"Armadura {nome}", req, ef, "cm²", "NBR 6118:2023, 17.2.2 e 17.3.5.2.1", _situacao(ok), combinacao=comb,
            expressao="As,ef ≥ máx(As,calc; As,mín)",
            calculo=(f"Md = {'—' if md is None else _tf(md)} tf·m; As,calc = {_br(calc)} cm²; As,mín = {_br(minimo)} "
                     f"cm² → {arranjo}: As,ef = {_br(ef)} cm² {'≥' if ok else '<'} {_br(req)} cm²")))
        if a.get("ok_xd") is False:
            blocos.append(me.Verificacao(f"Ductilidade {nome}", None, None, "", "NBR 6118:2023, 14.6.4.3",
                                         me.NAO_ATENDE, combinacao=comb, expressao="x/d ≤ 0,45",
                                         calculo=f"x/d = {_br(float(a.get('x_d') or 0.0), 3)} > 0,45"))
    for falha in env.get("falhas") or []:
        blocos.append(me.Verificacao("Armadura sem arranjo", None, None, "", "NBR 6118:2023, 17.3.5.2", me.NAO_ATENDE,
                                     calculo=texto_do_motor(falha)))
    if any("10 kN/tf" in str((_design(r, c).get("armaduras") or {}).get(k, {}).get("nota") or "")
           for k, c in (env.get("combinacoes") or {}).items()):              # D-2499
        blocos.insert(1, me.Paragrafo(
            "A As,calc da malha inferior sai do momento em tf·m convertido a 10 kN/tf, com fck e fyk a 9,80665 (critério de "
            "projeto): cerca de 2 % acima da área do Md listado, que é o momento verdadeiro."))
    if linhas:
        blocos.insert(1, me.Tabela(["Malha", "Combinação", "Md (tf·m)", "As,calc (cm²)", "As,mín (cm²)",
                                    "As,nec (cm²)", "Arranjo", "As,ef (cm²)"], linhas, completo=True))
    return me.Secao("Flexão e armaduras (17.2.2 e 17.3.5.2.1)", blocos)


def _itens_do_motor(sp) -> list[me.Secao]:
    """Uma seção por verificação estrutural do motor, na ordem em que ele as faz; resultados iguais em várias
    combinações viram uma linha só («ELU1, ELU3»)."""
    return _secoes_de(sp.resultado.motor["verificacoes"])


def _indice(item: str, detalhe: str) -> float | None:
    """RE.1: a armadura superior não tem comparação que ordene as combinações: governa o maior momento negativo."""
    if item != "Armadura superior (tração no topo)":
        return None
    return max((abs(float(x)) for x in re.findall(r"momento negativo (-?\d+(?:\.\d+)?)", detalhe)), default=0.0)


def _secoes_de(verificacoes) -> list[me.Secao]:
    """[(combinação, item, estado, atende, detalhe, fonte)] do motor → uma seção por item (`_itens_do_motor`)."""
    por_item: dict[str, dict[tuple, list[str]]] = {}
    fontes: dict[str, str] = {}
    for comb, item, _estado, atende, detalhe, fonte in verificacoes:
        if item == FLEXAO:
            continue
        por_item.setdefault(item, {}).setdefault((detalhe, atende), []).append(comb)
        fontes.setdefault(item, fonte)
    secoes = []
    for item, resultados in por_item.items():
        ref = referencias(fontes[item])
        blocos = []
        for (detalhe, atende), combs in sorted(resultados.items(), key=lambda kv: (kv[0][1] is not False,
                                                                                    kv[0][1] is not None)):
            blocos.append(me.Verificacao(item, None, None, "", ref, _situacao(atende), combinacao=", ".join(combs),
                                         calculo=texto_do_motor(detalhe, atende), indice=_indice(item, detalhe)))
        if fontes[item]:
            blocos.append(me.Paragrafo(f"Fonte do motor: {texto_do_motor(fontes[item], True)}", completo=True))
        secoes.append(me.Secao(item, blocos))
    return secoes


def memoria_da_sapata(edificio, sp) -> me.Memoria:
    """`sp`: `processamento.SapataProcessada`. Sem resultado (sem ações do pórtico, base fora do cálculo): a memória
    traz os dados e a pendência, «NÃO VERIFICADO»."""
    pav, s = _sapata_do_modelo(edificio, sp)
    m = me.Memoria(sp.sapata_id, f"Sapata {sp.nome}", "Fundações", "")
    if s is not None:
        m.secoes.append(_dados(edificio, sp, pav, s))
    r = sp.resultado
    if r is None or getattr(r, "erro", None):
        m.pendencias.append(f"Sapata {sp.nome} sem cálculo: {me.limpar(sp.erro or 'sem resultado')}.")
        return m
    m.secoes.append(_solo(sp))
    if r.motor is None:
        m.pendencias.append(f"Sapata {sp.nome}: a memória passo a passo sai pelo motor do SapataCalc, que não rodou.")
        return m
    m.secoes.append(_flexao(sp))
    m.secoes += _itens_do_motor(sp)
    for aviso in (r.motor["envoltoria"].get("avisos") or []):
        m.secoes[0].blocos.append(me.Aviso(texto_do_motor(aviso)))
    if any(v.situacao == me.NAO_VERIFICADO for v in m.verificacoes()):
        m.pendencias.append("há verificação sem dado para concluir (ver a memória).")
    return m


# --- U.15k (28/11/2026): sapata corrida, por metro de parede (`fundacoes.sapatas.corrida`, sem o motor do SapataCalc)


def memoria_da_corrida(edificio, cp) -> me.Memoria:
    """A corrida (`processamento.CorridaProcessada`) passo a passo: dados, solo (NBR 6122:2022, 7.6.2), rigidez (22.6.1),
    flexão na seção S1 do CEB-70 (Bastos, 2019, 1.6.2; 17.3.5.2.1), cortante (19.5.3.1 rígida, 19.4.1 flexível) e
    distribuição (Tabela 19.1). Números do `corrida.ResultadoCorrida`, em tf e cm por metro de parede."""
    import math
    m = me.Memoria(cp.sapata_id, f"Sapata corrida {cp.nome}", "Fundações", cp.pavimento_id)
    r, d = cp.resultado, cp.dados
    if r is None or d is None:
        motivo = cp.erro_calculo or "sem resultado do cálculo"
        m.secoes.append(me.Secao("Cálculo", [me.Verificacao("Cálculo da sapata corrida", None, None, "", NORMA_SOLO,
                                                             me.NAO_VERIFICADO, observacao=motivo)]))
        m.pendencias.append(f"sapata corrida não calculada: {motivo}")
        return m
    sob = f"pilar-parede {cp.pilar_nome}" if cp.pilar_nome else "parede"
    carga = (f"pórtico, {len(d.cargas_k or ())} combinações características" if d.cargas_k else
             f"q = {_tf(d.q)} tf/m" + (" (paredes do pavimento de cima)" if cp.carga_paredes is not None else ""))
    m.secoes.append(me.Secao("Dados da sapata corrida", [me.ChaveValor([
        ("Sob", f"{sob}, bw = {_br(d.bw * 100, 0)} cm"), ("Carga", carga),
        ("Largura B e altura h", f"B = {_br(r.B)} m; h = {_br(d.h)} m (reta)"),
        ("Profundidade de apoio Df", f"{_br(d.profundidade)} m"), ("Tensão admissível σadm", f"{_tf(d.sigma_adm)} tf/m²"),
        ("Concreto e aço", f"fck = {_br(d.fck, 0)} MPa; fyk = {_br(d.fyk, 0)} MPa; Ø{_br(d.phi, 1).replace(',0', '')}"),
        ("Cobrimento nominal", f"{_br(d.cobrimento * 100, 1)} cm"),
        ("Modelo", "cálculo por metro de parede; rígida se h ≥ (B − bw)/3 (22.6.1), seção S1 do CEB-70")])]))
    # solo: B·σadm ≥ q + γc·B·h + γsolo·(B − bw)·(Df − h) (7.6.2 e 5.6)
    ok_s = r.sigma <= d.sigma_adm + 1e-9
    solo = [me.Verificacao(
        "Pressão no solo", r.sigma / KN_POR_TF, d.sigma_adm / KN_POR_TF, "tf/m²", NORMA_SOLO, _situacao(ok_s),
        combinacao="característica", expressao="σ = (q + γc·B·h + γsolo·(B − bw)·(Df − h))/B ≤ σadm",
        calculo=f"σ = {_tf(r.sigma)} tf/m² {'≤' if ok_s else '>'} σadm = {_tf(d.sigma_adm)} tf/m²")]
    if r.sigma_min is not None and (d.cargas_k or d.m):           # só com momento transversal (pilar-parede)
        ok_t = r.sigma_min >= -1e-9
        solo.append(me.Verificacao(
            "Base toda comprimida", r.sigma_min / KN_POR_TF, 0.0, "tf/m²", NORMA_SOLO, _situacao(ok_t),
            combinacao="característica", expressao="σmín = V/B·(1 − 6e/B) ≥ 0 (e ≤ B/6)",
            calculo=f"σmín = {_tf(r.sigma_min)} tf/m² {'≥' if ok_t else '<'} 0"))
    m.secoes.append(me.Secao("Solo (NBR 6122:2022, 7.6.2)", solo))
    c = (r.B - d.bw) / 2
    m.secoes.append(me.Secao("Rigidez (22.6.1)", [me.Paragrafo(
        f"(B − bw)/3 = {_br(2 * c / 3)} m {'≤' if r.rigida else '>'} h = {_br(d.h)} m: sapata "
        f"{'rígida' if r.rigida else 'flexível'}.")]))
    area = math.pi * (d.phi / 10) ** 2 / 4                                     # cm²
    as_ef = area / (r.s_principal * 100) * 100                                 # cm²/m
    nec = max(r.As_calc or 0.0, r.As_min) * 1e4
    ok_f = r.As_calc is not None and as_ef >= nec - 1e-6
    calc_f = (f"x = (B − bw)/2 + 0,15·bw = {_br(r.x_secao, 3)} m; p = γf·q/B = {_tf(r.p)} tf/m²; "
              f"Md = {_tf(r.Md)} tf·m/m; d = {_br(r.d * 100, 1)} cm; As,calc = "
              + ("x/d além do limite" if r.As_calc is None else f"{_br(r.As_calc * 1e4)} cm²/m")
              + f"; As,mín = {_br(r.As_min * 1e4)} cm²/m; Ø{_br(d.phi, 1).replace(',0', '')} c/"
              f"{_br(r.s_principal * 100, 1)}: As,ef = {_br(as_ef)} cm²/m {'≥' if ok_f else '<'} {_br(nec)} cm²/m")
    m.secoes.append(me.Secao("Flexão (CEB-70, 17.3.5.2.1)", [me.Verificacao(
        "Armadura principal (transversal à parede)", nec, as_ef, "cm²/m", "NBR 6118:2023, 17.3.5.2.1 e 22.6",
        _situacao(ok_f), combinacao="ELU", expressao="As,ef ≥ máx(As,calc; ρmín·h)", calculo=calc_f)]))
    ok_v = r.VSd <= r.VRd + 1e-9
    ref_v = "19.5.3.1" if r.rigida else "19.4.1"
    m.secoes.append(me.Secao(f"Força cortante ({ref_v})", [me.Verificacao(
        "Compressão diagonal na face da parede" if r.rigida else "Cortante a d da face (sem estribos)",
        r.VSd / KN_POR_TF, r.VRd / KN_POR_TF, "tf/m", f"NBR 6118:2023, {ref_v}", _situacao(ok_v), combinacao="ELU",
        expressao="VSd ≤ 0,27·αv2·fcd·d" if r.rigida else "VSd ≤ VRd1",
        calculo=f"VSd = {_tf(r.VSd)} tf/m {'≤' if ok_v else '>'} VRd = {_tf(r.VRd)} tf/m")]))
    dist_ef = r.n_dist * area / r.B                                            # cm²/m
    ok_d = dist_ef >= r.As_dist * 1e4 - 1e-6
    m.secoes.append(me.Secao("Armadura de distribuição (Tabela 19.1)", [me.Verificacao(
        "Distribuição ao longo da parede", r.As_dist * 1e4, dist_ef, "cm²/m", "NBR 6118:2023, Tabela 19.1 e 20.1",
        _situacao(ok_d), expressao="As,dist ≥ máx(As/5; 0,9 cm²/m; 0,5·ρmín·h)",
        calculo=(f"{r.n_dist} Ø{_br(d.phi, 1).replace(',0', '')} c/{_br(r.s_dist * 100, 0)} na largura B: "
                 f"{_br(dist_ef)} cm²/m {'≥' if ok_d else '<'} {_br(r.As_dist * 1e4)} cm²/m"))]))
    explicadas = ("pressão", "base com tração", "flexão", "cortante")
    for f in r.falhas:
        if not f.startswith(explicadas):
            m.secoes[1].blocos.append(me.Aviso(texto_do_motor(f)))
    return m


# --- U.15k: viga alavanca com a sapata de divisa (motor do SapataCalc, `sapatacalc.alavanca`; Bastos, 2019, 1.10)

ESTADOS = {"Atende": True, "Não atende": False}
GRUPOS_ALAVANCA = (("Viga alavanca:", "Viga alavanca"), ("Arranque", "Viga alavanca"),
                   ("Sapata de divisa:", "Sapata de divisa"))


def memoria_da_alavanca(edificio, ap) -> me.Memoria:
    """A viga alavanca (`processamento.AlavancaProcessada`) passo a passo: dados e reação da divisa (e1, R1 = N1·z/(z −
    e1), Bastos, 2019, eq. 1.77), depois as verificações do motor na ordem dele, em três seções (geometria e cargas,
    viga alavanca, sapata de divisa), com a conta que o motor escreveu, em tf e com vírgula decimal."""
    m = me.Memoria(ap.alavanca_id, f"Viga alavanca {ap.nome}", "Fundações", ap.pavimento_id)
    res = (ap.calculo or {}).get("resultado") or {}
    checks = res.get("checks") or []
    d = ap.dados or (ap.calculo or {}).get("dados")
    if d is not None:
        pares = [("Pilares", f"{d.p1.id} (divisa) e {d.p2.id} (equilíbrio), entre eixos z = {_br(d.z)} m"),
                 ("Sapata de divisa", f"B1 × A1 = {_br(d.B1)} × {_br(d.A1)} m; h1 / h0 = {_br(d.h1)} / {_br(d.h0)} m"),
                 ("Viga alavanca", f"bw × hv = {_br(d.bw * 100, 0)} × {_br(d.hv * 100, 0)} cm"),
                 ("Concreto e cobrimento", f"fck = {_br(d.fck, 0)} MPa; c = {_br(d.cobrimento * 100, 1)} cm")]
        if res.get("e1") is not None:
            e1 = f"e1 = B1/2 − f − bp1/2 = {_br(res['e1'], 3)} m; R1 = N1·z/(z − e1) (Bastos, 2019, eq. 1.77)"
            pares.append(("Excentricidade da divisa", e1))
        m.secoes.append(me.Secao("Dados da viga alavanca", [me.ChaveValor(pares)]))
    if not checks:
        motivo = ap.erro or "sem resultado do motor"
        m.secoes.append(me.Secao("Cálculo", [me.Verificacao("Cálculo da viga alavanca", None, None, "", "",
                                                             me.NAO_VERIFICADO, observacao=motivo)]))
        m.pendencias.append(f"viga alavanca não calculada: {motivo}")
        return m
    grupos: dict[str, list] = {}
    for k in checks:
        nome = str(k.get("verificacao", ""))
        titulo = next((t for pre, t in GRUPOS_ALAVANCA if nome.startswith(pre)), "Geometria e cargas")
        atende = ESTADOS.get(k.get("estado"))
        fonte = str(k.get("fonte") or "")
        grupos.setdefault(titulo, []).append(me.Verificacao(
            nome, None, None, "", referencias(fonte) or fonte, _situacao(atende),
            calculo=texto_do_motor(str(k.get("detalhe", "")), atende)))
        if atende is None:
            m.pendencias.append(f"{nome}: {texto_do_motor(str(k.get('detalhe', '')))}")
    for titulo in ("Geometria e cargas", "Viga alavanca", "Sapata de divisa"):
        if titulo in grupos:
            m.secoes.append(me.Secao(titulo, grupos[titulo]))
    return m


def memoria_da_sapata_do_equilibrio(edificio, ap) -> me.Memoria | None:
    """U.15m: a sapata do pilar de equilíbrio da viga alavanca, pelo cálculo que o motor da alavanca fez dela
    (`resultado["sapata2"]`: projeto e análise do SapataCalc, com as ações do P2 que o motor da alavanca montou).
    Mesma escrita da sapata isolada: dados, solo (verificações geotécnicas das combinações características), flexão
    pela envoltória e as verificações estruturais do motor. None quando o equilíbrio não é uma sapata calculada."""
    from estructo.fundacoes.sapatas import motor as mt
    s2 = ((ap.calculo or {}).get("resultado") or {}).get("sapata2")
    va = next((v for pav in edificio.pavimentos for v in getattr(pav, "vigas_alavanca", []) or []
               if v.id == ap.alavanca_id), None)
    if not s2 or va is None:
        return None
    projeto, analise = s2["project"], s2["analysis"]
    nome_p = projeto["columns"][0]["id"]
    nomes = {nome_p: nome_p}
    motor = {"projeto": projeto, "analise": analise, "nomes": nomes,
             "verificacoes": mt.verificacoes_estruturais(analise), "envoltoria": mt.envoltoria(projeto, analise, nomes)}
    casos = [NS(nome=r.get("case")) for r in analise.get("results") or []]
    sp = NS(sapata_id=va.equilibrio, nome="", combinacoes=casos, resultado=NS(motor=motor))
    pav, s = _sapata_do_modelo(edificio, sp)
    if s is None:
        return None
    m = me.Memoria(s.id, f"Sapata {s.nome} (equilíbrio da {ap.nome})", "Fundações", ap.pavimento_id)
    m.secoes.append(_dados(edificio, sp, pav, s))
    m.secoes[0].blocos.insert(0, me.Paragrafo(
        f"Sapata do pilar de equilíbrio da viga alavanca {ap.nome}, calculada pelo motor do SapataCalc com as ações "
        "do pilar que o cálculo da alavanca monta (alívio da alavanca, NBR 6122:2022, 5.7)."))
    geo = []
    for r in analise.get("results") or []:
        if r.get("nature") != "Característica":
            continue
        for c in r.get("checks") or []:
            item = c.get("verificacao", "")
            if item.startswith(mt.GEOTECNICAS) and c.get("estado") in mt.ESTADOS:
                geo.append((r.get("case"), item, c["estado"], mt.ESTADOS[c["estado"]], c.get("detalhe", ""),
                            c.get("fonte", "")))
    if geo:
        m.secoes += _secoes_de(geo)
    m.secoes.append(_flexao(sp))
    m.secoes += _secoes_de(motor["verificacoes"])
    for aviso in (motor["envoltoria"].get("avisos") or []):
        m.secoes[0].blocos.append(me.Aviso(texto_do_motor(aviso)))
    if any(v.situacao == me.NAO_VERIFICADO for v in m.verificacoes()):
        m.pendencias.append("há verificação sem dado para concluir (ver a memória).")
    return m


def memorias_do_processamento(edificio, proc, pavimento_id: str = "") -> list[me.Memoria]:
    """As sapatas isoladas e associadas do processamento, as corridas e as vigas alavanca, na ordem natural dos
    nomes."""
    from estructo.desenho.montagem import chave_natural
    saida = [(sp.nome, memoria_da_sapata(edificio, sp)) for sp in proc.ordenadas()
             if not pavimento_id or sp.pavimento_id == pavimento_id]
    saida += [(cp.nome, memoria_da_corrida(edificio, cp)) for cp in (getattr(proc, "corridas", None) or {}).values()
              if not pavimento_id or cp.pavimento_id == pavimento_id]
    for ap in (getattr(proc, "alavancas", None) or {}).values():
        if pavimento_id and ap.pavimento_id != pavimento_id:
            continue
        saida.append((ap.nome, memoria_da_alavanca(edificio, ap)))
        eq = memoria_da_sapata_do_equilibrio(edificio, ap)          # U.15m: logo depois da alavanca
        if eq is not None:
            saida.append((ap.nome + " ~", eq))
    return [m for _n, m in sorted(saida, key=lambda t: chave_natural(t[0]))]
