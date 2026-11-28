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

from estructo import memoria as me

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
    t = me.limpar(t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN·m", lambda m: conv(m, KN_POR_TF, "tf·m"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN/m(?![²\w])", lambda m: conv(m, KN_POR_TF, "tf/m"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kN(?![·/\w])", lambda m: conv(m, KN_POR_TF, "tf"), t)
    t = re.sub(r"(-?\d+(?:\.\d+)?) ?kPa", lambda m: conv(m, KN_POR_TF, "tf/m²"), t)
    t = t.replace("≤?", "≤" if atende else "×").replace("≥?", "≥" if atende else "×")
    return re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])", lambda m: m.group(0) if _e_item(t[:m.start()]) else
                  f"{m.group(1)},{m.group(2)}", t)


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
    nomes = {p.id: p.nome for p in edificio.pilares}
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
             ("Combinações", ", ".join(c.nome for c in sp.combinacoes) or "—")]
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
    if linhas:
        blocos.insert(1, me.Tabela(["Malha", "Combinação", "Md (tf·m)", "As,calc (cm²)", "As,mín (cm²)",
                                    "As,nec (cm²)", "Arranjo", "As,ef (cm²)"], linhas, completo=True))
    return me.Secao("Flexão e armaduras (17.2.2 e 17.3.5.2.1)", blocos)


def _itens_do_motor(sp) -> list[me.Secao]:
    """Uma seção por verificação estrutural do motor, na ordem em que ele as faz; resultados iguais em várias
    combinações viram uma linha só («ELU1, ELU3»)."""
    por_item: dict[str, dict[tuple, list[str]]] = {}
    fontes: dict[str, str] = {}
    for comb, item, _estado, atende, detalhe, fonte in sp.resultado.motor["verificacoes"]:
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
                                         calculo=texto_do_motor(detalhe, atende)))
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
        m.pendencias.append(f"Sapata {sp.nome}: há verificação sem dado para concluir (ver a memória).")
    return m


def memorias_do_processamento(edificio, proc, pavimento_id: str = "") -> list[me.Memoria]:
    """As sapatas isoladas e associadas do processamento, na ordem natural dos nomes."""
    return [memoria_da_sapata(edificio, sp) for sp in proc.ordenadas()
            if not pavimento_id or sp.pavimento_id == pavimento_id]
