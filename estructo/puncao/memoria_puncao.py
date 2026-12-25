"""P.6d9 (28/11/2026): a punção de um pilar no memorial de cálculo (`estructo.memoria`), passo a passo como as outras
memórias de elemento. Sem Qt.

A memória não calcula: escreve o resultado do motor do CalcPunc (`puncao.do_modelo.PuncaoPilar`), o mesmo da janela
«Punção no pilar» e do detalhe. Seções:
1. dados (pilar, posição, laje, d, ρ, fck, armadura escolhida);
2. esforços por combinação de ELU (FSd e momentos desbalanceados, no sistema do pilar);
3. contorno C (19.5.3.1): τSd ≤ τRd2;
4. contorno C′ (19.5.3.2): τSd ≤ τRd1, senão armadura;
5. armadura de punção (19.5.3.3): τSd ≤ τRd3 em C′ e τSd ≤ τRd1 no C″ da última linha;
6. colapso progressivo (19.5.4): pelas barras de baixo que cruzam as faces do pilar na laje lisa maciça (L.7c2,
   D-495); «a conferir» onde a positiva não é conhecida (D-490).
Unidades: tf e tf·m na escrita (KN_POR_TF), tensões em MPa, comprimentos em cm.
"""
from __future__ import annotations

from estructo import memoria as me
from estructo.puncao import do_modelo as dm
from estructo.puncao.calcpunc import parametros as pm

NORMA = "NBR 6118:2023"
CATEGORIA = "Lajes"


def _br(v: float, casas: int = 2) -> str:
    t = f"{v:.{casas}f}"
    if t.lstrip("-").strip("0.") == "":
        t = t.lstrip("-")
    return t.replace(".", ",")


def _tf(kn: float, casas: int = 2) -> str:
    return _br(kn / dm.KN_POR_TF, casas)


def _sit(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


def _secao_pilar(p) -> str:
    if p.circular:
        return f"circular, ø {_br(p.diametro, 0)} cm"
    if p.em_l:
        return (f"em L, {_br(p.b, 0)} × {_br(p.h, 0)} cm, abas tx = {_br(p.tx, 0)} cm e ty = {_br(p.ty, 0)} cm, "
                f"reentrância {p.orientacao}")
    if p.em_poligono:
        return (f"{p.secao_l.rotulo}, {_br(p.b, 0)} × {_br(p.h, 0)} cm (retângulo envolvente), "
                f"{len(p.secao_l.vertices)} faces, origem no CG")
    return f"retangular, b = {_br(p.b, 0)} cm (x) × h = {_br(p.h, 0)} cm (y)"


def _contorno(nome: str, c, tau_rd: float, nome_rd: str, item: str, informativa: bool = False) -> list:
    """Fórmula com os números (σ da força + parcelas dos momentos) e a verificação τSd ≤ τRd. `informativa`: o que não passa
    fica como ressalva, sem reprovar (D54: vigas nas duas direções)."""
    passa = c.tau_sd <= tau_rd + 1e-9
    linhas = [(f"{nome}: u = {_br(c.u, 1)} cm; d = {_br(c.d, 1)} cm; FSd = {_tf(c.f)} tf", f"{NORMA}, 19.5.2")]
    if c.u > 0.0 and c.d > 0.0:
        linhas.append((f"FSd/(u·d) = {_br(c.f, 1)} kN / ({_br(c.u, 1)} × {_br(c.d, 1)}) cm² = "
                       f"{_br(c.tensao_forca)} MPa", f"{NORMA}, 19.5.2.1"))
    for p in c.parcelas:
        if p.papel == "bordo":
            linhas.append((f"contorno aberto no bordo, {p.eixo}: M = {_br(p.m_entrada / (dm.KN_POR_TF * 100.0), 2)} tf·m; e* = {_br(p.e_estrela, 1)} cm; "
                           f"MSd = |M − FSd·e*| = {_br(p.m_calc / (dm.KN_POR_TF * 100.0), 2)} tf·m", f"{NORMA}, 19.5.2.3 (D-2736)"))
        linhas.append((f"K·MSd/(Wp·d), {p.eixo}: K = {_br(p.k, 3)}; Wp = {_br(p.wp, 0)} cm²; "
                       f"MSd = {_br(p.m_calc / (dm.KN_POR_TF * 100.0), 2)} tf·m → {_br(p.tensao)} MPa",
                       f"{NORMA}, 19.5.2.2 a 19.5.2.5"))
    if getattr(c, "tau_pd", 0.0):
        # LP.7a (D-1236): os cabos inclinados que passam a menos de d/2 da face (19.5.5)
        linhas.append((f"τPd = Σ Pk,inf·sen α/(u·d) = {_br(c.tau_pd)} MPa; τSd,ef = τSd − τPd = {_br(c.tau_sd)} MPa",
                       f"{NORMA}, 19.5.5"))
    return [me.Formulas(linhas),
            me.Verificacao(f"τSd ≤ {nome_rd} ({nome})", c.tau_sd, tau_rd, "MPa",
                           f"{NORMA}, {item}", me.RESSALVA if informativa and not passa else _sit(passa), combinacao=c.esforco)]


def _sem_momento_em_c(pp) -> list:
    """D-2737: diz quando o momento ficou fora do contorno C por critério (não é que ele seja nulo)."""
    if pp.entrada.criterios.momento_em_C or not any(x.m_dir_x or x.m_dir_y for x in pp.esforcos):
        return []
    return [me.Paragrafo("Contorno C só com a força FSd, sem o momento, por critério do projeto; "
                         "o momento entra no contorno C′.")]


def _protensao(prot, r, as_ativa) -> list:
    """LP.7a (D-1236): σcp,x e σcp,y pelos cabos a até 2d do pilar, Σ Pk,inf·sen α e os cabos dentro do pilar."""
    linhas = []
    for eixo in ("x", "y"):
        cs = [c for c in prot.cabos if c.direcao == eixo]
        if not cs:
            linhas.append((f"σcp,{eixo} = 0: nenhum cabo em {eixo} a até 2d do pilar", f"{NORMA}, 19.5.3.2"))
            continue
        soma = sum(c.p_inf for c in cs)
        texto = (f"σcp,{eixo} = 0,9·ΣP∞/(h·b) = 0,9 × {_br(soma, 1)} kN / ({_br(prot.h, 1)} × "
                 f"{_br(prot.largura[eixo], 1)}) cm² = {_br(prot.sigma_local[eixo])} MPa ({len(cs)} cabo(s))")
        rpu = prot.sigma_rpu.get(eixo)
        if rpu is not None:
            texto += f"; RPU espalhada {_br(rpu)} MPa; adotado o menor, {_br(prot.sigma_cp[eixo])} MPa"
        linhas.append((texto, f"{NORMA}, 19.5.3.2 e 11.7.1 (D-1236)"))
    linhas.append((f"σcp = (σcp,x + σcp,y)/2 ≤ 3,5 MPa, nulo se uma direção ficar abaixo de 1 MPa: "
                   f"{_br(r.sigma_cp)} MPa", f"{NORMA}, 19.5.3.2"))
    n_pd = sum(1 for c in prot.cabos if c.cruzamentos)
    linhas.append((f"Σ Pk,inf·sen α = {_br(prot.p_sen)} kN: {n_pd} cabo(s) a menos de d/2 da face, α onde cruzam C′ "
                   "(descendo ao se afastar do pilar alivia)", f"{NORMA}, 19.5.5 (D-1236)"))
    if as_ativa is not None:
        linhas.append((f"cabos dentro do pilar (≥ 2 por direção): Ap·fpyd/fyd por face cruzada = {_br(as_ativa)} cm²",
                       f"{NORMA}, 19.5.4 e 20.3.2.6 (D-1236)"))
    return [me.Formulas(linhas)]


def _aci_sit(ok: bool) -> str:
    """Conferência só avisa: o que não passa no ACI fica como ressalva, nunca reprova a punção da NBR."""
    return me.ATENDE if ok else me.RESSALVA


def _aci(c) -> list:
    """FR.7b (D-1242): a conferência paralela pelo ACI 318-19 (`puncao.conferencia_aci`); a NBR governa."""
    from estructo.puncao import conferencia_aci as aci
    if c.situacao == aci.NAO_VERIFICAVEL:
        return [me.Paragrafo(f"Não verificável: {c.motivo}.")]
    a, b, cc = c.vc_parcelas
    linhas = [(f"b0 = {_br(c.b0, 0)} mm a d/2 das faces; d = {_br(c.d, 0)} mm", "ACI 318-19, 22.6.4.1"),
              (f"vu = Vu/(b0·d) = {_br(c.vu)} MPa (só a força)", "ACI 318-19, 22.6.4 e 22.6.5"),
              (f"λs = √(2/(1 + 0,004·d)) ≤ 1 = {_br(c.lambda_s, 3)}; √f′c = {_br(c.raiz_fc)} MPa", "ACI 318-19, 22.5.5.1.3"),
              (f"vc = mín(0,33; 0,17·(1 + 2/β); 0,083·(2 + αs·d/b0))·λs·√f′c = mín({_br(a)}; {_br(b)}; {_br(cc)}) = "
               f"{_br(c.vc)} MPa; β = {_br(c.beta)}; αs = {_br(c.alfa_s, 0)}", "ACI 318-19, Tabela 22.6.5.2")]
    blocos = [me.Formulas(linhas),
              me.Verificacao("vu ≤ φ·vc (sem armadura)", c.vu, c.phi_vc, "MPa", "ACI 318-19, 22.6.5.2 e 21.2.1",
                             _aci_sit(c.vu <= c.phi_vc + 1e-9))]
    if c.vu > c.phi_vc + 1e-9:
        blocos.append(me.Verificacao("vu ≤ φ·k·√f′c (com armadura)", c.vu, c.v_max, "MPa", "ACI 318-19, 22.6.6.3",
                                     _aci_sit(c.vu <= c.v_max + 1e-9)))
    blocos += [me.Paragrafo(n[0].upper() + n[1:] + ".") for n in c.notas]
    return blocos


def memoria(pp: dm.PuncaoPilar) -> me.Memoria:
    r = pp.resultado
    m = me.Memoria(pp.pilar_id, f"Punção {pp.nome}", CATEGORIA, pp.pavimento_id)
    if r is None:
        m.pendencias.append("punção não calculada")
        return m
    e = r.entrada
    p, lj = e.pilar, e.laje
    dados = [("Pilar", f"{pp.nome}: {_secao_pilar(p)}"),
             ("Posição", pm.NOME_POSICAO.get(pp.posicao, pp.posicao)),
             ("Laje", f"h = {_br(lj.h, 1)} cm; cobrimento = {_br(lj.cobrimento, 1)} cm; fck = {_br(lj.fck, 0)} MPa"),
             ("Altura útil", f"d = (dx + dy)/2 = {_br(r.d, 1)} cm"),
             ("Taxa de flexão", (f"{pp.taxas[0].texto}; {pp.taxas[1].texto}; " if pp.taxas else "")
              + f"ρ = √(ρx·ρy) = {_br(r.rho * 100.0, 3)} %"
              + ((" (barras de cima do capitel na largura do pilar + 3d, 19.5.3.2, D-506)"
                  if getattr(pp, "origem_taxas", "capitel") in ("capitel", "") else
                  " (barras do negativo sobre o pilar na largura do pilar + 3d, 19.5.3.2, D-495)") if pp.taxas else "")),
             ("Armadura de punção", f"{e.armadura.tipo}, ø {_br(e.armadura.phi, 1).replace(',0', '')} mm")]
    if pp.angulo:
        import math
        dados.append(("Giro do pilar", f"{_br(math.degrees(pp.angulo), 1)}° (cálculo no sistema do pilar, D-492)"))
    m.secoes.append(me.Secao("Dados", [me.ChaveValor(dados)]))
    prot = getattr(pp, "protensao", None)
    if prot is not None:
        m.secoes.append(me.Secao("Protensão da laje", _protensao(prot, r, getattr(pp, "as_ativa", None))))
    m.secoes.append(me.Secao(f"Esforços (ELU, {getattr(pp, 'esforcos_de', 'grelha do pavimento')})", [me.Tabela(
        ["Combinação", "FSd (tf)", "F·ex (tf·m)", "F·ey (tf·m)"],
        [[x.combinacao, _tf(x.f), _tf(x.m_dir_x), _tf(x.m_dir_y)] for x in pp.esforcos])]))
    m.secoes.append(me.Secao("Contorno C (face do pilar)",
                             _contorno("C", r.c, r.tau_rd2, "τRd2", "19.5.3.1", r.nao_armado) + _sem_momento_em_c(pp)))
    blocos = _contorno("C′ (a 2d)", r.c1, r.tau_rd1, "τRd1", "19.5.3.2", r.nao_armado)
    if r.precisa_armadura and not r.nao_armado and not r.c1.ok:
        # τSd > τRd1 em C′ não reprova: pede a armadura de punção, verificada na seção seguinte (19.5.3.3)
        blocos[-1] = me.Paragrafo(f"τSd = {_br(r.c1.tau_sd)} MPa > τRd1 = {_br(r.tau_rd1)} MPa: a laje precisa de "
                                  f"armadura de punção ({NORMA}, 19.5.3.2 e 19.5.3.3).")
    if r.nao_armado:
        blocos.append(me.Paragrafo("Vigas nas duas direções: pilar não armado à punção, verificação informativa "
                                   "(CalcPunc D54, D-491)."))
    m.secoes.append(me.Secao("Contorno C′ (sem armadura)", blocos))
    a = r.armadura
    if r.precisa_armadura and not r.nao_armado:
        bl: list = []
        if a is None:
            bl.append(me.Aviso("Armadura de punção sem solução com o tipo e a bitola escolhidos."))
        else:
            it = a.iteracoes[-1]
            bl.append(me.Formulas([
                (f"s0 = {_br(a.so, 1)} cm; sr = {_br(a.sr, 1)} cm; se = {_br(a.se, 1)} cm; fywd = {_br(a.fywd, 0)} MPa",
                 f"{NORMA}, 19.5.3.3 e 20.4"),
                (f"{a.n} × ø{_br(a.phi, 1).replace(',0', '')} por contorno: Asw = {_br(a.asw)} cm²; "
                 f"{a.n_linhas} linhas", f"{NORMA}, 19.5.3.3")]))
            bl.append(me.Verificacao("τSd ≤ τRd3 (C′ armado)", it.tau_sd, it.tau_rd3, "MPa",
                                     f"{NORMA}, 19.5.3.3", _sit(it.tau_rd3 + 1e-9 >= it.tau_sd)))
            if a.contornos:
                c2 = a.contornos[-1]
                bl += _contorno(f"C″ (linha {len(a.contornos)}, a {_br(c2.r, 1)} cm)", c2, r.tau_rd1, "τRd1",
                                "19.5.3.4")
        if e.criterios.armadura_obrigatoria:
            # FR.7a (D-1242): armadura mínima de punção, 50 % de FSd por contorno e no mínimo 3 linhas
            forma = ("1,5·(d/sr)·n·Asw1·fywd·sen α ≥ 0,5·FSd (parcela da armadura no τRd3, França 9552)"
                     if e.criterios.obrigatoria_modo == pm.OBRIGATORIA_TRD3
                     else "n·Asw1·fywd·sen α ≥ 0,5·FSd (barras de um contorno)")
            bl.insert(0, me.Paragrafo(f"Armadura mínima de punção ligada nos critérios: {forma}, no mínimo "
                                      f"{pm.LINHAS_OBRIGATORIA} linhas ({NORMA}, 19.5.3.5; D-1242)."))
        m.secoes.append(me.Secao("Armadura de punção", bl))
    col = r.colapso
    if col is not None:
        if col.dispensada:
            # LP.7a (D-1236): os cabos dentro do pilar sozinhos dão a As,ccp (20.3.2.6)
            ativa = getattr(pp, "as_ativa", None)
            m.secoes.append(me.Secao("Colapso progressivo", [me.Verificacao(
                "As,ccp pelos cabos dentro do pilar", round(col.as_nec, 3), round(ativa or 0.0, 3), "cm²",
                f"{NORMA}, 19.5.4 e 20.3.2.6", _sit(ativa is not None and ativa + 1e-9 >= col.as_nec))]))
        elif col.verificado:
            bl = []
            if col.barras:
                # L.7c2 (D-495 item 3): as barras de baixo da laje que cruzam cada face do pilar
                bl.append(me.Formulas([("As,ccp = " + " + ".join(
                    f"{n} ø {_br(phi, 1).replace(',0', '')} ({face})" for face, n, phi in col.barras)
                    + f" = {_br(col.as_det or 0.0)} cm²; fyd·As,ccp ≥ 1,5·FSd, FSd = {_tf(col.f_sd)} tf (γf = "
                    f"{_br(e.criterios.gama_f_colapso, 1)})",
                    f"{NORMA}, 19.5.4")]))
            bl.append(me.Verificacao("As,ccp", round(col.as_nec, 3), round(col.as_det or 0.0, 3), "cm²",
                                     f"{NORMA}, 19.5.4", _sit(col.ok)))
            m.secoes.append(me.Secao("Colapso progressivo", bl))
        else:
            m.secoes.append(me.Secao("Colapso progressivo", [me.Paragrafo(
                f"As,ccp necessária = {_br(col.as_nec)} cm² na armadura positiva que cruza as faces do pilar "
                f"({NORMA}, 19.5.4); a conferir quando a positiva da laje lisa for dimensionada (D-490).")]))
            m.pendencias.append(f"colapso progressivo: conferir As,ccp ≥ {_br(col.as_nec)} cm² (D-490)")
    aci = getattr(pp, "aci", None)
    if aci is not None:
        m.secoes.append(me.Secao("Conferência pelo ACI 318-19 (só aviso)", _aci(aci)))
    # RE.3: o aviso do colapso «a conferir» já está na seção e na pendência acima
    m.hipoteses += [a for a in pp.avisos if ("hipótese" in a or "D-49" in a) and not a.startswith("colapso progressivo (19.5.4)")]
    return m


def memorias_do_pavimento(projeto, edificio, pavimento_id: str, proc=None) -> list[me.Memoria]:
    """As memórias de punção dos pilares candidatos da planta (`do_modelo.processar_pavimento`; `proc` = a grelha já
    resolvida, para não resolver de novo). O memorial chama esta função; os pilares que não entram ficam de fora."""
    res, _avisos = dm.processar_pavimento(projeto, edificio, pavimento_id, proc)
    return [memoria(pp) for pp in res]
