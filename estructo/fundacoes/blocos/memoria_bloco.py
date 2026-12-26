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
from estructo.memoria_enxuta import combinacoes_curtas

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
             ("Concreto e aço", f"fck = {_br(b.fck, 0)} MPa; fyk = {_br(b.fyk, 0)} MPa" if float(b.fck).is_integer()
              else f"fck = {_br(b.fck)} MPa; fyk = {_br(b.fyk, 1)} MPa (classe em kgf/cm² × 0,0980665, D-2430)"),
             ("Cobrimento nominal", f"{_br(b.cobrimento * 100, 1)} cm"),
             ("Método", item.metodo),
             ("Combinações", combinacoes_curtas(", ".join(c.nome for c in item.combinacoes)) or "—")]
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


def _linha(modelo, barra) -> tuple[str, float] | None:
    """A linha do tirante em planta, como em `armacao.linhas_tirantes`: ("x", y), ("y", x) ou None no inclinado (o da
    base dos arranques, D-2072, e os lados do polígono), que não é de nenhuma faixa em x ou em y."""
    (xa, ya, _za), (xb, yb, _zb) = modelo.nos[barra.i].xyz, modelo.nos[barra.j].xyz
    if abs(ya - yb) < 1e-6:
        return "x", round(ya, 6)
    if abs(xa - xb) < 1e-6:
        return "y", round(xa, 6)
    return None


def _areas_faixas(arm) -> dict[tuple[str, float], float]:
    """cm² da faixa de cada linha de estacas, somadas as camadas (a faixa em duas camadas são duas peças)."""
    areas: dict[tuple[str, float], float] = {}
    for p in arm.pecas if arm is not None else ():
        if p.familia in ("faixa x", "faixa y"):
            k = p.familia[-1], round(p.posicao, 6)
            areas[k] = areas.get(k, 0.0) + p.quantidade * math.pi * (p.bitola / 10) ** 2 / 4
    return areas


def _escora(modelo, barra) -> bool:
    """Escora horizontal entre estacas (D-480), sem inclinação a verificar, como na Central (BLO-10)."""
    return modelo.nos[barra.i].tipo == modelo.nos[barra.j].tipo == "estaca"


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
              if b.barra.tipo == "biela" and b.theta is not None and abs(b.forca) > 1e-6
              and not _escora(c.trelica.modelo, b.barra)]
    if bielas:
        comb, b = min(bielas, key=lambda x: x[1].theta)
        tg = math.tan(math.radians(b.theta))
        ok = tg >= tg_min - 1e-9
        blocos.append(me.Verificacao("Inclinação da biela", tg_min, tg, "", f"{NORMA}, 22.3.1", _situacao(ok),
                                     combinacao=comb, expressao="tg θ ≥ tg θ,mín",
                                     calculo=(f"θ = {_br(b.theta, 1)}°: tg θ = {_br(tg, 3)} {'≥' if ok else '<'} "
                                              f"{_br(tg_min, 3)}")))
    areas = _areas_faixas(item.armacao)
    grupos: dict[str, list] = {}
    for c in elus:
        for b in c.trelica.barras:
            if b.barra.tipo == "tirante" and b.forca > 1e-6:
                linha = _linha(c.trelica.modelo, b.barra)
                grupos.setdefault(linha[0] if linha else "inclinado", []).append((c.combinacao, b, areas.get(linha)))
    for direcao in ("x", "y", "inclinado"):
        tirantes = grupos.get(direcao)
        if not tirantes:
            continue
        # cada tirante com a faixa da linha dele: governa o maior As,nec/As,ef
        com_faixa = [t for t in tirantes if t[2]]
        comb, b, as_ef = (max(com_faixa, key=lambda t: t[1].forca / t[2]) if com_faixa
                          else max(tirantes, key=lambda t: t[1].forca))
        as_nec = b.forca / fyd
        if as_ef is None:
            nome = "Tirante inclinado em planta" if direcao == "inclinado" else f"Tirante em {direcao}"
            onde = "armadura no quadro das armaduras do bloco" if direcao == "inclinado" else "armadura pela malha do bloco"
            blocos.append(me.Paragrafo(f"{nome} ({comb}): T = {_tf(b.forca)} tf; As,nec = {_br(as_nec)} cm² ({onde})."))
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


def _solido(item) -> me.Secao | None:
    """U.15k (28/11/2026): o bloco flexível (D-211, D-650) pelo modelo sólido sobre as molas das estacas
    (`flexivel.Envoltoria`, todas as combinações ELU): malha inferior e superior × a armação (17.2.2, Md,mín de
    17.3.5.2.1), cortante na faixa b2 (CEB-70; 19.4.1), punção (19.5) e cortante local nas estacas de canto (CEB-70),
    e a ancoragem da malha nas estacas de ponta, sólido × treliça (D-650 b, 9.4.2.5). A pior de cada uma."""
    env = item.flexivel
    if env is None or not env.resultados:
        return None
    blocos: list = [me.Paragrafo("Bloco flexível (D-211): os esforços saem do modelo sólido sobre as molas das estacas, "
                                 "em todas as combinações ELU; a treliça dos passos seguintes fica como comparação.")]
    pecas = {p.familia: p for p in (item.armacao.pecas if item.armacao is not None else [])}

    def area(p):
        return p.quantidade * math.pi * (p.bitola / 10.0) ** 2 / 4                   # cm²

    for eixo in ("x", "y"):
        for nome, campo, familia in (("inferior", env.as_inferior, f"malha {eixo}"),
                                     ("superior", env.as_superior, f"gaiola {eixo}")):
            nec, comb = campo(eixo)
            if nome == "superior" and nec <= 0.0:
                continue
            p = pecas.get(familia)
            ef = area(p) if p is not None else None
            ok = None if ef is None else ef >= nec * 1e4 - 1e-6
            arr = "" if p is None else f"{p.quantidade} Ø{_br(p.bitola, 1).replace(',0', '')}: "
            blocos.append(me.Verificacao(
                f"Armadura {nome} em {eixo} (sólido)", nec * 1e4, ef, "cm²", f"{NORMA}, 17.2.2 e 17.3.5.2.1",
                _situacao(ok), combinacao=comb or "", expressao="As,ef ≥ As,nec (com As,mín e Md,mín)",
                calculo=(f"As,nec = {_br(nec * 1e4)} cm²" + ("" if ef is None else
                         f"; {arr}As,ef = {_br(ef)} cm² {'≥' if ok else '<'} {_br(nec * 1e4)} cm²"))))
    cortes = [(c, r.carga) for r in env.resultados for c in r.cortantes]
    if cortes:
        c, comb = max(cortes, key=lambda t: t[0].V / max(min(t[0].Tm, t[0].VRd1), 1e-9))
        lim = min(c.Tm, c.VRd1)
        blocos.append(me.Verificacao(
            "Cortante na faixa b2 (sólido)", c.V / KN_POR_TF, lim / KN_POR_TF, "tf", f"{NORMA}, 19.4.1 (CEB-70)",
            _situacao(c.atende), combinacao=comb, expressao="VSd ≤ mín(Tm; VRd1)",
            calculo=(f"pilar {c.pilar}, lado {c.lado}: VSd = {_tf(c.V)} tf {'≤' if c.atende else '>'} mín(Tm = "
                     f"{_tf(c.Tm)}; VRd1 = {_tf(c.VRd1)}) tf; b2 = {_br(c.b2 * 100, 0)} cm")))
    puns = [(p, r.carga) for r in env.resultados for p in r.puncao]
    if puns:
        p, comb = max(puns, key=lambda t: t[0].tau / max(t[0].limite, 1e-9))
        blocos.append(me.Verificacao(
            f"Punção no contorno {p.contorno} (sólido)", p.tau / 1000, p.limite / 1000, "MPa", f"{NORMA}, 19.5",
            _situacao(p.atende), combinacao=comb, expressao="τSd ≤ τRd",
            calculo=(f"{p.elemento}: FSd = {_tf(p.FSd)} tf (descontadas {_tf(p.desconto)} tf); u = {_br(p.u)} m; "
                     f"τSd = {_br(p.tau / 1000, 3)} MPa {'≤' if p.atende else '>'} {_br(p.limite / 1000, 3)} MPa")))
    locais = [(c, r.carga) for r in env.resultados for c in r.local]
    if locais:
        c, comb = max(locais, key=lambda t: t[0].taxa)
        blocos.append(me.Verificacao(
            "Cortante local na estaca (sólido)", c.reacao / KN_POR_TF, c.limite / KN_POR_TF, "tf",
            "CEB-70 (Bastos, 2019)", _situacao(c.atende), combinacao=comb, expressao="Rd ≤ Rm",
            calculo=(f"estaca {c.estaca}: Rd = {_tf(c.reacao)} tf {'≤' if c.atende else '>'} Rm = {_tf(c.limite)} tf "
                     f"(b2′ = {_br(c.b2 * 100, 0)} cm; h2′ = {_br(c.h2 * 100, 0)} cm)")))
    ancs = list(item.ancoragem_flexivel or [])
    pior = max(ancs, key=lambda a: max(a.lb_nec_solido / a.lb_disp, (a.lb_nec_trelica or 0.0) /
                                       (a.lb_disp_trelica or 1.0)), default=None)
    for a in ancs:
        taxas = [a.lb_nec_solido / a.lb_disp]
        if a.lb_nec_trelica is not None and a.lb_disp_trelica:
            taxas.append(a.lb_nec_trelica / a.lb_disp_trelica)
        ok = max(taxas) <= 1.0 + 1e-9
        tre = ("" if a.F_trelica is None else
               f"; treliça: F = {_tf(a.F_trelica)} tf, ℓb,nec = {_br(a.lb_nec_trelica * 100, 1)} cm")
        blocos.append(me.Verificacao(
            f"Ancoragem da malha {a.eixo} na estaca {a.estaca}", a.lb_nec_solido * 100, a.lb_disp * 100, "cm",
            f"{NORMA}, 9.4.2.5 e 22.7.4.1.1", _situacao(ok), combinacao=a.combinacao_solido,
            expressao="ℓb,nec ≤ ℓb,disp (vale a mais exigente: sólido ou treliça)",
            calculo=(f"sólido: Fs = {_tf(a.Fs_solido)} tf, ℓb,nec = {_br(a.lb_nec_solido * 100, 1)} cm{tre}; "
                     f"disponível = {_br(a.lb_disp * 100, 1)} cm"), detalhe=ok and a is not pior))
    return me.Secao("Modelo sólido do bloco flexível (D-211)", blocos)


def _como_comparacao(secao: me.Secao) -> me.Secao:
    """Bloco flexível (D-650, como a Central com BLO-04, BLO-05 e BLO-06 rebaixados): a treliça e os nós dela são
    comparação; o que não atende ali vira RESSALVA, com o motivo, e o sólido decide."""
    from dataclasses import replace
    blocos = [replace(b, situacao=me.RESSALVA, observacao="bloco flexível: comparação; dimensionado pelo modelo sólido "
                      "(D-650)") if isinstance(b, me.Verificacao) and b.situacao == me.NAO_ATENDE else b
              for b in secao.blocos]
    return replace(secao, blocos=blocos)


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
    flexivel = item.flexivel is not None
    for secao, da_trelica in ((_solido(item), False), (_trelica(item), True), (_nos(item), True),
                              (_contato(item), False), (_fissuracao(item), False), (_outras(item), False),
                              (_armadura(item), False)):
        if secao is not None:
            m.secoes.append(_como_comparacao(secao) if flexivel and da_trelica else secao)
    if item.erro and not m.falhas():
        m.pendencias.append(f"Bloco {item.nome}: {me.limpar(item.erro)}.")
    return m


def memorias_do_processamento(edificio, proc, pavimento_id: str = "") -> list[me.Memoria]:
    return [memoria_do_bloco(edificio, b) for b in proc.ordenados()
            if not pavimento_id or b.pavimento_id == pavimento_id]
