"""M.4b (28/11/2026): memória de cálculo do bloco sobre estacas passo a passo, a partir do processamento dos blocos
(pedido do Eng. Rodrigo: «a indicação exatamente do passo que não atende», no modelo das memórias do CYPE 3D). Sem Qt.

A memória não calcula: escreve o que o processamento guardou (`processamento.BlocoProcessado`):
- cargas nas estacas pelo bloco rígido (D-211) nas combinações características: R,k máx ≤ Radm de cada estaca e o
  efeito de grupo ΣR ≤ η·ΣRadm (NBR 6122:2022; G1, G3);
- treliça (bielas e tirantes, NBR 6118:2023, 22.3.1 e 22.6.3) nas combinações ELU: o menor ângulo de biela e a maior
  força de tirante por direção, com As,nec = T/fyd e a faixa adotada;
- nós (22.3.2), ancoragem dos tirantes (9.4.2.5), pressão de contato sob o pilar (21.2.1) e abertura de fissuras dos
  tirantes nas combinações frequentes (17.3.3.2), cada um pela combinação e pelo nó ou barra que governa;
- os erros da Central de avisos que nenhum desses passos cobre (treliça sem solução, bloco flexível, fendilhamento…).

Unidades: forças em tf, tensões no concreto em MPa (como na norma), comprimentos de ancoragem em cm.
"""
from __future__ import annotations

import math

from estructo import memoria as me
from estructo.avisos import ERRO

KN_POR_TF = 9.80665
NORMA = "NBR 6118:2023"
COBERTOS = {"BLO-02", "BLO-03", "BLO-05", "BLO-06", "BLO-07", "BLO-21"}   # já escritos nos passos acima


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _tf(kn: float, casas: int = 2) -> str:
    return _br(kn / KN_POR_TF, casas)


def _texto_central(t: str) -> str:
    """Mensagem da Central (já com vírgula decimal) com kN → tf e kN·m → tf·m."""
    import re
    t = me.limpar(t)

    def conv(m, unidade):
        return f"{_tf(float(m.group(1).replace(',', '.')))} {unidade}"
    t = re.sub(r"(?<![\d,])(-?\d+(?:,\d+)?) ?kN·m", lambda m: conv(m, "tf·m"), t)
    return re.sub(r"(?<![\d,])(-?\d+(?:,\d+)?) ?kN(?![·/\w])", lambda m: conv(m, "tf"), t)


def _situacao(ok) -> str:
    """Também com o bool do numpy (as tensões dos nós saem em numpy)."""
    return me.NAO_VERIFICADO if ok is None else me.ATENDE if bool(ok) else me.NAO_ATENDE


def _dados(edificio, item) -> me.Secao:
    b = item.resultado.bloco
    xs = [x for x, _y in b.contorno]
    ys = [y for _x, y in b.contorno]
    diam = sorted({e.diametro for e in b.estacas})
    adm = sorted({e.adm_compressao for e in b.estacas if e.adm_compressao is not None})
    altura = f"{_br(b.altura)} m" + (" (aumentada para a treliça fechar)" if item.altura_ajustada is not None else "")
    pares = [("Pilares", ", ".join(p.id for p in b.pilares) or "—"),
             ("Dimensões em planta", f"{_br(max(xs) - min(xs))} × {_br(max(ys) - min(ys))} m"),
             ("Altura h", altura),
             ("Estacas", (f"{len(b.estacas)} × Ø{'/'.join(_br(d * 100, 0) for d in diam)} cm; embutimento "
                          f"{_br(b.embutimento * 100, 0)} cm")),
             ("Carga admissível da estaca", "não informada" if not adm else
              " / ".join(f"{_tf(a)} tf" for a in adm)),
             ("Concreto e aço", f"fck = {_br(b.fck, 0)} MPa; fyk = {_br(b.fyk, 0)} MPa"),
             ("Cobrimento nominal", f"{_br(b.cobrimento * 100, 1)} cm"),
             ("Método", item.metodo),
             ("Combinações", ", ".join(c.nome for c in item.combinacoes) or "—")]
    blocos = [me.ChaveValor(pares)]
    if item.flexivel is not None:
        blocos.append(me.Aviso("Bloco flexível (D-211): dimensionado pelo modelo sólido sobre as molas das estacas; a "
                               "treliça abaixo fica como comparação."))
    return me.Secao("Dados do bloco", blocos)


def _estacas(item) -> me.Secao:
    """R,k máx de cada estaca nas características × Radm (G1) e o efeito de grupo (G3). No Intermediário, só a
    estaca mais carregada (as outras ficam no Completo, `detalhe`)."""
    r = item.resultado
    car = [c.nome for c in item.combinacoes if c.finalidade == "característica"]
    linhas = []
    for e in r.bloco.estacas:
        rk, comb = None, ""
        rmin, comb_min = None, ""
        for nome in car:
            reac = r.envoltoria.por_combinacao.get(nome)
            if reac is None:
                continue
            n = reac.reacao(e.id).normal
            if rk is None or n > rk:
                rk, comb = n, nome
            if rmin is None or n < rmin:
                rmin, comb_min = n, nome
        linhas.append((e, rk, comb, rmin, comb_min))
    blocos = [me.Paragrafo("Reações do bloco rígido sobre as estacas (estática do corpo rígido), com o peso próprio "
                           "do bloco, nas combinações características.")]
    taxas = [(rk / e.adm_compressao if rk is not None and e.adm_compressao else -1.0) for e, rk, *_ in linhas]
    pior = max(range(len(linhas)), key=lambda k: taxas[k]) if linhas else None
    for k, (e, rk, comb, rmin, comb_min) in enumerate(linhas):
        if rk is None:
            continue
        if e.adm_compressao:
            ok = rk <= e.adm_compressao + 1e-9
            blocos.append(me.Verificacao(
                f"Compressão na estaca {e.id}", rk / KN_POR_TF, e.adm_compressao / KN_POR_TF, "tf", "NBR 6122:2022",
                _situacao(ok), combinacao=comb, expressao="R,k ≤ Radm",
                calculo=f"R,k = {_tf(rk)} tf {'≤' if ok else '>'} Radm = {_tf(e.adm_compressao)} tf",
                detalhe=ok and k != pior))
        else:
            blocos.append(me.Verificacao(f"Compressão na estaca {e.id}", rk / KN_POR_TF, None, "tf", "NBR 6122:2022",
                                         me.NAO_VERIFICADO, combinacao=comb, expressao="R,k ≤ Radm",
                                         calculo=f"R,k = {_tf(rk)} tf; carga admissível não informada"))
        if rmin is not None and rmin < -1e-9:
            ok = e.adm_tracao is not None and -rmin <= e.adm_tracao + 1e-9
            blocos.append(me.Verificacao(
                f"Tração na estaca {e.id}", -rmin / KN_POR_TF, None if e.adm_tracao is None else e.adm_tracao / KN_POR_TF,
                "tf", "NBR 6122:2022", _situacao(ok) if e.adm_tracao is not None else me.NAO_ATENDE,
                combinacao=comb_min, expressao="|R,k| ≤ Radm,t",
                calculo=(f"R,k = −{_tf(-rmin)} tf; " + (f"Radm,t = {_tf(e.adm_tracao)} tf" if e.adm_tracao is not None
                                                         else "estaca sem carga admissível à tração"))))
    if r.envoltoria.grupo_taxa is not None:
        ok = r.envoltoria.grupo_taxa <= 1.0 + 1e-9
        blocos.append(me.Verificacao(
            "Efeito de grupo", r.envoltoria.grupo_taxa, 1.0, "", "NBR 6122:2022", _situacao(ok),
            combinacao=r.envoltoria.grupo_comb or "", expressao="ΣR,k / (η·ΣRadm) ≤ 1",
            calculo=f"ΣR,k / (η·ΣRadm) = {_br(r.envoltoria.grupo_taxa, 3)} {'≤' if ok else '>'} 1",
            detalhe=ok))
    blocos.append(me.Tabela(["Estaca", "R,k máx (tf)", "Combinação", "R,k mín (tf)", "Radm (tf)"],
                            [[e.id, "—" if rk is None else _tf(rk), comb, "—" if rmin is None else _tf(rmin),
                              "—" if not e.adm_compressao else _tf(e.adm_compressao)]
                             for e, rk, comb, rmin, _c in linhas], completo=True))
    return me.Secao("Cargas nas estacas (NBR 6122:2022)", blocos)


def _direcao(modelo, barra) -> str:
    a, b = modelo.nos[barra.i].xyz, modelo.nos[barra.j].xyz
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    return "x" if dx >= dy else "y"


def _area_faixa(arm, direcao: str) -> float | None:
    """cm²: a menor faixa sobre as estacas na direção (a que recebe o tirante mais fraco), ou None sem faixa."""
    if arm is None:
        return None
    areas = [p.quantidade * math.pi * (p.bitola / 10) ** 2 / 4 for p in arm.pecas if p.familia == f"faixa {direcao}"]
    return min(areas) if areas else None


def _trelica(item) -> me.Secao | None:
    r = item.resultado
    elus = [c for c in r.combinacoes if c.trelica is not None and c.trelica.barras]
    if not elus:
        return None
    fyd = r.bloco.fyk / 1.15 / 10                                    # kN/cm²
    tg_min = r.tg_min
    blocos = [me.Paragrafo(f"Treliça espacial do bloco (22.6.3): bielas do pilar às estacas, tirantes sobre as "
                           f"estacas; 0,57 ≤ tg θ ≤ 2 (22.3.1, tg θ mínima do critério {_br(tg_min)}) e "
                           f"As,nec = T/fyd, fyd = fyk/1,15.")]
    # menor ângulo de biela que leva força, na combinação em que aparece
    bielas = [(c.combinacao, b) for c in elus for b in c.trelica.barras
              if b.barra.tipo == "biela" and b.theta is not None and abs(b.forca) > 1e-6]
    if bielas:
        comb, b = min(bielas, key=lambda x: x[1].theta)
        tg = math.tan(math.radians(b.theta))
        ok = tg >= tg_min - 1e-9
        blocos.append(me.Verificacao("Inclinação da biela", tg_min, tg, "", f"{NORMA}, 22.3.1", _situacao(ok),
                                     combinacao=comb, expressao="tg θ ≥ tg θ,mín",
                                     calculo=(f"θ = {_br(b.theta, 1)}°: tg θ = {_br(tg, 3)} {'≥' if ok else '<'} "
                                              f"{_br(tg_min, 3)}")))
    for direcao in ("x", "y"):
        tirantes = [(c.combinacao, b) for c in elus for b in c.trelica.barras
                    if b.barra.tipo == "tirante" and b.forca > 1e-6 and _direcao(c.trelica.modelo, b.barra) == direcao]
        if not tirantes:
            continue
        comb, b = max(tirantes, key=lambda x: x[1].forca)
        as_nec = b.forca / fyd
        as_ef = _area_faixa(item.armacao, direcao)
        if as_ef is None:
            blocos.append(me.Paragrafo(f"Tirante em {direcao} ({comb}): T = {_tf(b.forca)} tf; "
                                       f"As,nec = {_br(as_nec)} cm² (armadura pela malha do bloco)."))
            continue
        ok = as_ef >= as_nec - 1e-9
        blocos.append(me.Verificacao(
            f"Tirante em {direcao}", as_nec, as_ef, "cm²", f"{NORMA}, 22.6.3", _situacao(ok), combinacao=comb,
            expressao="As,ef ≥ As,nec = T/fyd",
            calculo=(f"T = {_tf(b.forca)} tf; As,nec = {_br(as_nec)} cm² {'≤' if ok else '>'} As,ef = {_br(as_ef)} cm² "
                     f"(faixa sobre as estacas)")))
    return me.Secao("Bielas e tirantes (22.3.1 e 22.6.3)", blocos)


def _nos(item) -> me.Secao | None:
    r = item.resultado
    nos = [(c.combinacao, n) for c in r.combinacoes if c.nos is not None for n in c.nos.nos]
    ancs = [(c.combinacao, a) for c in r.combinacoes if c.nos is not None for a in c.nos.ancoragens]
    if not nos and not ancs:
        return None
    blocos = [me.Paragrafo("Tensão nas regiões nodais sob o pilar e sobre as estacas pelos limites da 22.3.2 "
                           "(fcd1 = 0,85·αv2·fcd nos nós CCC; fcd2 = 0,60·αv2·fcd nos CTT; fcd3 = 0,72·αv2·fcd nos "
                           "CCT); ancoragem do tirante a partir da face interna da estaca (9.4.2.5).")]
    for tipo, nome in (("pilar", "Nó sob o pilar"), ("estaca", "Nó sobre a estaca")):
        do_tipo = [(c, n) for c, n in nos if n.tipo == tipo]
        if not do_tipo:
            continue
        comb, n = max(do_tipo, key=lambda x: x[1].taxa)
        ok = n.sigma <= n.limite + 1e-9
        blocos.append(me.Verificacao(
            f"{nome} ({n.classe})", float(n.sigma) / 1000, n.limite / 1000, "MPa", f"{NORMA}, 22.3.2", _situacao(ok),
            combinacao=comb, expressao="σ ≤ fcd,nó",
            calculo=f"nó {n.id}: σ = {_br(float(n.sigma) / 1000)} MPa {'≤' if ok else '>'} {_br(n.limite / 1000)} MPa"))
    if ancs:
        comb, a = max(ancs, key=lambda x: x[1].lb_nec / x[1].lb_disp if x[1].lb_disp else math.inf)
        ok = a.lb_nec <= a.lb_disp + 1e-9
        blocos.append(me.Verificacao(
            "Ancoragem do tirante", float(a.lb_nec) * 100, float(a.lb_disp) * 100, "cm", f"{NORMA}, 9.4.2.5",
            _situacao(ok), combinacao=comb, expressao="ℓb,nec ≤ ℓb,disp",
            calculo=(f"{a.barra} na estaca {a.no}, Ø{_br(a.phi_mm, 1)}: ℓb,nec = {_br(float(a.lb_nec) * 100, 1)} cm "
                     f"{'≤' if ok else '>'} ℓb,disp = {_br(float(a.lb_disp) * 100, 1)} cm")))
    return me.Secao("Nós e ancoragem (22.3.2 e 9.4.2.5)", blocos)


def _contato(item) -> me.Secao | None:
    r = item.resultado
    contatos = [(c.combinacao, p) for c in r.combinacoes if c.complementares is not None
                for p in c.complementares.contato]
    if not contatos:
        return None
    comb, p = max(contatos, key=lambda x: x[1].taxa)
    ok = p.sigma_max <= p.limite + 1e-9
    return me.Secao("Pressão de contato do pilar (21.2.1)", [me.Verificacao(
        f"Pressão sob o pilar {p.pilar}", float(p.sigma_max) / 1000, p.limite / 1000, "MPa", f"{NORMA}, 21.2.1",
        _situacao(ok), combinacao=comb, expressao="σ ≤ fcd·√(Ac1/Ac0) ≤ 3,3·fcd",
        calculo=f"σ = {_br(float(p.sigma_max) / 1000)} MPa {'≤' if ok else '>'} {_br(p.limite / 1000)} MPa")])


def _fissuracao(item) -> me.Secao | None:
    f = item.fissuracao
    if f is None or not f.tirantes:
        return None
    t = max(f.tirantes, key=lambda x: x.wk / x.wk_lim if x.wk_lim else math.inf)
    ok = t.ok
    return me.Secao("Abertura de fissuras dos tirantes (17.3.3.2)", [me.Verificacao(
        f"Tirante em {t.linha[0]}", t.wk, t.wk_lim, "mm", f"{NORMA}, 17.3.3.2 e Tabela 13.4", _situacao(ok),
        combinacao=t.combinacao, expressao="wk = mín(wk1; wk2) ≤ wk,lim",
        calculo=(f"{t.n} Ø{_br(t.phi, 1)}: σs = {_br(t.sigma_s * 10, 0)} MPa; wk1 = {_br(t.wk1, 3)} mm; "
                 f"wk2 = {_br(t.wk2, 3)} mm → wk = {_br(t.wk, 3)} mm {'≤' if ok else '>'} {_br(t.wk_lim, 2)} mm"))])


def _armadura(item) -> me.Secao | None:
    arm = item.armacao
    if arm is None:
        return None
    linhas = [[p.familia, str(p.quantidade * p.grupos), f"Ø{_br(p.bitola, 1)}",
               "—" if p.espacamento_cm is None else f"{p.espacamento_cm}"] for p in arm.pecas]
    return me.Secao("Armadura adotada", [me.Tabela(["Família", "Quant.", "Bitola", "Espaçamento (cm)"], linhas)],
                    completo=True)


def _outras(item) -> me.Secao | None:
    """Os erros da Central que os passos acima não cobrem, como passo que não atende, e os avisos do bloco."""
    blocos = []
    for a in item.avisos_central():
        if a.codigo in COBERTOS:
            continue
        if a.gravidade == ERRO:
            blocos.append(me.Verificacao(f"Conferência do bloco ({a.codigo})", None, None, "", NORMA, me.NAO_ATENDE,
                                         calculo=_texto_central(a.mensagem)))
        else:
            blocos.append(me.Aviso(_texto_central(a.mensagem)))
    return me.Secao("Outras conferências", blocos) if blocos else None


def memoria_do_bloco(edificio, item) -> me.Memoria:
    """`item`: `processamento.BlocoProcessado`. Sem reações (sem ações do pórtico, estaqueamento sem solução): os
    dados e a pendência, «NÃO VERIFICADO»."""
    m = me.Memoria(item.bloco_id, f"Bloco {item.nome}", "Fundações", "")
    r = item.resultado
    if r is None or r.envoltoria is None:
        m.pendencias.append(f"Bloco {item.nome} sem cálculo: {me.limpar(item.erro or 'sem resultado')}.")
        return m
    m.secoes.append(_dados(edificio, item))
    m.secoes.append(_estacas(item))
    for secao in (_trelica(item), _nos(item), _contato(item), _fissuracao(item), _outras(item), _armadura(item)):
        if secao is not None:
            m.secoes.append(secao)
    if item.erro and not m.falhas():
        m.pendencias.append(f"Bloco {item.nome}: {me.limpar(item.erro)}.")
    return m


def memorias_do_processamento(edificio, proc, pavimento_id: str = "") -> list[me.Memoria]:
    return [memoria_do_bloco(edificio, b) for b in proc.ordenados()
            if not pavimento_id or b.pavimento_id == pavimento_id]
