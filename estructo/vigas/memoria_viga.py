"""M.3 (28/11/2026): a memória de cálculo da viga, seção a seção e vão a vão, no passo a passo das memórias do CYPE 3D,
com o passo que não atende apontado (pedido do Eng. Rodrigo). Sem Qt.

Nada é recalculado: os números saem do processamento do pavimento (`vigas.processamento.VigaProcessada`: o
`dimensionamento.ResultadoViga` e as `servico.FlechaVao`), o mesmo que a tela de Resultados, o relatório (#719) e o
detalhe usam (lição 51 do HANDOFF, «um elemento, um motor»). As contas escritas são as que o motor fez, com os números
dele.

Unidades: as da tela (tf, tf·m), cm e cm² nas seções e armaduras, mm nas bitolas. O motor da flexão trabalha em kN·cm;
a escrita converte (`unidades.KN_POR_TF`).

Seções da memória (a numeração do PDF aponta o passo exato que não atende):
1. dados da viga (seção, vãos, materiais, cobrimento, modelo de cálculo da cortante);
2. uma seção de flexão por seção de cálculo (o positivo de cada vão e o negativo de cada apoio): Md, d, x/d e
   domínio, ductilidade (14.6.4.3), armadura mínima (17.3.5.2.1) e máxima (17.3.5.2.4);
3. uma seção de cortante por trecho (vão): biela (17.4.2.2 ou 17.4.2.3), Vc e Vsw, Asw calculada e mínima (17.4.1.1.1),
   estribos adotados (18.3.3.2) e, com torção, a interação (17.7.2.2);
4. uma seção de flecha por vão (17.3.2.1.2 e 13.3, Tabela 13.3);
5. M.3b: abertura de fissuras (17.3.3.2, wk,lim da Tabela 13.4), uma verificação por seção de cálculo, com o momento
   frequente, σs no estádio II e wk1/wk2 (`VigaProcessada.fissuracao`);
6. M.3b: ancoragem das barras tracionadas nos apoios extremos (9.4.2.5 e 18.3.2.4), uma por posição e apoio
   (`armacao.ArmacaoViga.ancoragens`).
Fissuração e ancoragem vêm depois das flechas para não mudar o número dos passos de antes.
"""
from __future__ import annotations

from itertools import pairwise

from estructo import memoria as me
from estructo.concreto import memoria_alca
from estructo.fundacoes.sapatas.memoria_sapata import texto_do_motor
from estructo.unidades import KN_POR_TF
from estructo.memoria import numero_br as _br
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_icamento as pi
from estructo.vigas.esforcos import ELU

NORMA = "NBR 6118:2023"
CATEGORIA = "Vigas"


def _tf(v_kn: float, casas: int = 2) -> str:
    return _br(v_kn / KN_POR_TF, casas)


def _situacao(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


def _dados(vp, d) -> me.Secao:
    en, p = vp.entrada, d.parametros
    vaos = ", ".join(f"{v.indice}{' (balanço)' if v.balanco else ''}: ℓ0 = {_br(v.livre)} m" for v in en.vaos)
    modelo = (f"modelo II, θ = {_br(p.theta, 0)}°" if "II" in str(p.modelo) else "modelo I, θ = 45°")
    pares = [("Seção", f"bw × h = {_br(en.b * 100, 0)} × {_br(en.h * 100, 0)} cm"),
             ("Comprimento do eixo", f"{_br(en.comprimento)} m"), ("Vãos", vaos),
             ("Apoios", ", ".join(a.nome for a in en.apoios) or "—"),
             ("Concreto", f"C{_br(p.fck, 0)}"), ("Aço", f"fyk = {_br(p.fyk, 0)} MPa; estribos fywk = {_br(p.fywk, 0)} MPa"),
             ("Cobrimento nominal", f"{_br(p.cobrimento * 100, 1)} cm"),
             ("Cortante", f"{modelo}, estribos a {_br(p.alpha, 0)}° (17.4.2)")]
    if getattr(p, "materiais_kgf_tqs", False):                       # D-2429: as resistências que entram nas contas
        from estructo.vigas.dimensionamento import materiais_do_calculo
        q = materiais_do_calculo(p)
        pares.append(("Resistências do cálculo", f"fck = {_br(q.fck)} MPa; fyk = {_br(q.fyk, 1)} MPa; fywk = "
                      f"{_br(q.fywk, 1)} MPa (classe em kgf/cm² × 0,0980665)"))
    if p.delta < 1.0:
        pares.append(("Redistribuição dos negativos", f"δ = {_br(p.delta)} (14.6.4.3)"))
    return me.Secao("Dados da viga", [me.ChaveValor(pares)])


# níveis do memorial (pedido do Eng. Rodrigo, 28/11/2026): no «Intermediário», as seções de flexão e as de flecha da
# viga saem numa tabela cada (uma linha por seção ou vão); o passo que não atende abre embaixo com a conta
COLUNAS_FLEXAO = ("Seção", "Md (tf·m)", "d (cm)", "x/d", "As,calc (cm²)", "As,mín (cm²)", "As + As′ (cm²)",
                  "As,máx (cm²)")
COLUNAS_CORTANTE = ("Vão", "VSd (tf)", "VRd2 (tf)", "Vc (tf)", "Asw,nec (cm²/m)", "Estribos", "Asw (cm²/m)")
COLUNAS_TORCAO = ("Vão", "TSd (tf·m)", "TRd2 (tf·m)", "VSd/VRd2 + TSd/TRd2", "A90/s por ramo (cm²/m)", "Asl/ue (cm²/m)")
COLUNAS_FLECHA_DA_PECA = ("Peça", "L (m)", "Sozinha (limite), cm", "Solidarizada (limite), cm", "Final (limite), cm")
COLUNAS_FLECHA = ("Vão", "ℓ (m)", "ai (cm)", "αf", "a (cm)", "Limite (cm)")


def _flexao(s) -> me.Secao:
    """17.2.2 e 17.3.5.2: o resultado da flexão é do motor (`flexao.ResultadoFlexao`, em kN·cm e cm)."""
    r = s.resultado
    face = "inferior (positivo)" if r.positivo else "superior (negativo)"
    xd_lim = s.xd_lim if s.xd_lim is not None else r.conc.xd_lim
    manda_calculo = bool(getattr(s, "lado_que_manda", "")) and s.resultado is not None and r.as_calc > r.as_min + 1e-9   # D-4451
    pares = [("Posição", f"s = {_br(s.s)} m do início do eixo"),
             ("Md", f"{_tf(s.md)} tf·m, tração na face {face}"
              + (f" ({s.lado_que_manda}, que pede mais)" if manda_calculo else "")),
             ("Seção de cálculo", f"bw = {_br(r.sec.bw, 1)} cm, h = {_br(r.sec.h, 1)} cm"
              + (f", mesa bf = {_br(r.sec.bf, 1)} cm, hf = {_br(r.sec.hf, 1)} cm" if r.sec.bf > r.sec.bw + 1e-9
                 else "")
              + (f", mesa de baixo bf = {_br(r.sec.bi, 1)} cm, hf = {_br(r.sec.hi, 1)} cm" if r.sec.abas_inf > 1e-9 else "")),
             ("Altura útil", f"d = {_br(r.d, 1)} cm"),
             ("Linha neutra", f"x = {_br(r.x, 2)} cm; x/d = {_br(r.x_d, 3)}; domínio {r.dominio}"),
             ("Armadura calculada", f"As = {_br(r.as_calc)} cm²"
              + (f"; armadura dupla, As′ = {_br(r.as_comp)} cm²" if r.armadura_dupla else ""))]
    v_duct = me.Verificacao(
        "Ductilidade da seção", r.x_d, xd_lim, "", f"{NORMA} 14.6.4.3",
        _situacao(r.x_d <= xd_lim + 1e-9), expressao="x/d ≤ (x/d)lim",
        calculo=f"x/d = {_br(r.x_d, 3)} {'≤' if r.x_d <= xd_lim + 1e-9 else '>'} {_br(xd_lim, 3)}"
                + (" (armadura dupla limita x)" if r.armadura_dupla else ""))
    v_min = me.Verificacao(
        "Armadura longitudinal mínima", r.as_min, r.as_adotada, "cm²", f"{NORMA} 17.3.5.2.1", me.ATENDE,
        expressao="As ≥ As,mín (Md,mín = 0,8·W0·fctk,sup)",
        calculo=f"As,calc = {_br(r.as_calc)} cm²; As,mín = {_br(r.as_min)} cm²"
                + (f" (a do {s.lado_que_manda}, que pede mais)" if getattr(s, "lado_que_manda", "") and not manda_calculo else "")
                + f" → As = {_br(r.as_adotada)} cm²",
        construtiva=True)
    total = r.as_adotada + r.as_comp
    v_max = me.Verificacao(
        "Armadura longitudinal máxima", total, r.as_max, "cm²", f"{NORMA} 17.3.5.2.4", _situacao(r.ok),
        expressao="As + As′ ≤ As,máx = 0,04·Ac",
        calculo=f"As + As′ = {_br(total)} cm² {'≤' if r.ok else '>'} As,máx = {_br(r.as_max)} cm²")
    resumo = (COLUNAS_FLEXAO, [s.rotulo, _tf(s.md), _br(r.d, 1), _br(r.x_d, 3), _br(r.as_calc), _br(r.as_min),
                               _br(total), _br(r.as_max)])
    blocos = [me.ChaveValor(pares), v_duct, v_min, v_max]
    lig = getattr(s, "ligacao", None)
    if lig is not None:                                   # VT.1 (D-1530): plano aba-alma da seção T (18.3.7)
        blocos.append(me.Verificacao(
            "Ligação mesa-alma: compressão no plano aba-alma", lig.tau_sd * 10, lig.tau_rd2 * 10, "MPa",
            f"{NORMA} 18.3.7", _situacao(lig.ok), expressao="τsd = VSd·(Fc,aba/Fc)/(z·hf) ≤ τRd2 = 0,27·αv2·fcd",
            calculo=(f"VSd = {_tf(lig.vsd)} tf; Fc,aba/Fc = {_br(lig.fracao, 3)} (aba de {_br(lig.b_aba, 1)} cm, bloco "
                     f"{'na mesa' if lig.na_mesa else 'na alma'}); z = {_br(lig.z, 1)} cm; hf = {_br(lig.hf, 1)} cm → "
                     f"τsd = {_br(lig.tau_sd * 10)} MPa {'≤' if lig.ok else '>'} τRd2 = {_br(lig.tau_rd2 * 10)} MPa")))
        blocos.append(me.Verificacao(
            "Ligação mesa-alma: armadura transversal da mesa", lig.asf_calc * 100, lig.asf * 100, "cm²/m",
            f"{NORMA} 18.3.7", me.ATENDE, expressao="Asf = q/fywd ≥ 1,5 cm²/m (a armadura da laje no plano conta)",
            calculo=f"Asf,calc = {_br(lig.asf_calc * 100)} cm²/m; mínima 1,5 cm²/m → Asf = {_br(lig.asf * 100)} cm²/m",
            construtiva=True))
    return me.Secao(f"{s.rotulo}: flexão (17.2.2 e 17.3.5.2)", blocos, resumo=resumo)


def _cortante(t, rotulo: str) -> me.Secao:
    """17.4.2 (motor `cortante.ResultadoCortante`, kN e cm), estribos de 18.3.3.2 e torção de 17.7.2.2."""
    c, e = t.cortante, t.estribos
    eh_ii = "II" in str(c.modelo)
    k_vrd2 = ("0,54·αv2·fcd·bw·d·sen²θ·(cotgα + cotgθ)" if eh_ii else "0,27·αv2·fcd·bw·d")
    pares = [("VSd", f"{_tf(c.vsd)} tf" + (f" (reduzido junto ao apoio para Asw: {_tf(c.vsd_asw)} tf, 17.4.1.2.1)"
                                           if c.vsd_asw is not None else "")),
             ("Altura útil e largura", f"d = {_br(c.d, 1)} cm; bw = {_br(c.bw, 1)} cm"),
             ("αv2", f"1 − fck/250 = {_br(c.av2, 3)}"),
             ("Parcela do concreto", f"Vc = {_tf(c.vc)} tf"),
             ("Parcela dos estribos", f"Vsw = VSd − Vc = {_tf(c.vsw)} tf"),
             ("Armadura transversal", (f"Asw,calc = {_br(c.asw_calc * 100)} cm²/m; Asw,mín = 0,2·fctm/fywk·bw = "
                                       f"{_br(c.asw_min * 100)} cm²/m (17.4.1.1.1)"))]
    biela = me.Verificacao(
        "Compressão da biela", c.vsd / KN_POR_TF, c.vrd2 / KN_POR_TF, "tf",
        f"{NORMA} {'17.4.2.3' if eh_ii else '17.4.2.2'}", _situacao(c.bielas_ok), expressao=f"VSd ≤ VRd2 = {k_vrd2}",
        calculo=f"VSd = {_tf(c.vsd)} tf {'≤' if c.bielas_ok else '>'} VRd2 = {_tf(c.vrd2)} tf")
    blocos: list = [me.ChaveValor(pares), biela]
    if e is not None:
        asw = e.total * 100.0
        exig = max(c.asw, e.total_min) * 100.0
        ok_asw = asw + 1e-6 >= c.asw * 100.0
        blocos.append(me.Verificacao(
            "Estribos adotados", exig, asw, "cm²/m", f"{NORMA} 17.4.2", _situacao(ok_asw),
            expressao="Asw,adot = n·Aφ/s ≥ máx(Asw,calc; Asw,mín)",
            calculo=f"{e.texto()}: {e.ramos}·{_br(e.area_ramo, 3)}/{_br(e.s, 1)} = {_br(asw)} cm²/m "
                    f"{'≥' if ok_asw else '<'} {_br(exig)} cm²/m"))
        ok_s = e.s <= e.s_max + 1e-9
        blocos.append(me.Verificacao(
            "Espaçamento dos estribos", e.s, e.s_max, "cm", f"{NORMA} 18.3.3.2", _situacao(ok_s),
            expressao="s ≤ smáx (0,6·d ≤ 30 cm, ou 0,3·d ≤ 20 cm com VSd > 0,67·VRd2)",
            calculo=f"s = {_br(e.s, 1)} cm {'≤' if ok_s else '>'} smáx = {_br(e.s_max, 1)} cm", construtiva=True))
        ok_st = e.st <= e.st_max + 1e-9
        blocos.append(me.Verificacao(
            "Distância entre ramos", e.st, e.st_max, "cm", f"{NORMA} 18.3.3.2", _situacao(ok_st),
            expressao="st ≤ st,máx (d ≤ 80 cm, ou 0,6·d ≤ 35 cm com VSd > 0,20·VRd2)",
            calculo=f"st = {_br(e.st, 1)} cm {'≤' if ok_st else '>'} st,máx = {_br(e.st_max, 1)} cm",
            construtiva=True))
        ok_phi = e.phi <= e.phi_max + 1e-9
        blocos.append(me.Verificacao(
            "Bitola do estribo", e.phi, e.phi_max, "mm", f"{NORMA} 18.3.3.2", _situacao(ok_phi and e.phi >= 5.0),
            expressao="5 mm ≤ φt ≤ bw/10",
            calculo=f"φt = {_br(e.phi, 1)} mm; bw/10 = {_br(e.phi_max, 1)} mm", construtiva=True))
    loc = getattr(t, "acao_local", None)
    if loc is not None:                                     # FR.3a (procedimento França 9074, D-1163)
        blocos.append(me.ChaveValor([
            ("Ação local na borda", f"{loc.tipo} (verificação local, fora das combinações; D-1064, D-1163)"),
            ("Momento por metro", f"m_d = {_br(loc.md)} kN·m/m; faixa de 100 cm × {_br(loc.espessura * 100, 0)} cm, "
                                  f"d = {_br(loc.d * 100, 1)} cm"),
            ("Armadura num ramo", (f"As = {_br(loc.area)} cm²/m (mínima {_br(loc.as_min)} cm²/m, 17.3.5.2.1), somada à "
                                   "da cortante calculada sem a mínima; estribo fechado"))]))
    desn = getattr(t, "desnivel", None)
    if desn is not None:                                    # FR.4c2 (procedimento França 9504, D-1167)
        blocos.append(me.ChaveValor([
            ("Viga de desnível", "o negativo da laje passa de um topo ao outro pela alma (procedimento França 9504; "
                                 "D-1167)"),
            ("Momento por metro", f"m_d = {_br(desn.md)} kN·m/m (o maior negativo das lajes junto da viga no vão, "
                                  f"ELU); faixa de 100 cm × {_br(desn.espessura * 100, 0)} cm, "
                                  f"d = {_br(desn.d * 100, 1)} cm"),
            ("Armadura num ramo", f"As(bw) = {_br(desn.area)} cm²/m ("
                                  + ("só a calculada" if desn.sem_minima else
                                     f"calculada {_br(desn.as_calc)}, com a mínima {_br(desn.as_min)} da 17.3.5.2.1, "
                                     "HIPÓTESE CONSERVADORA")
                                  + "), somada à da cortante calculada sem a mínima e à da torção, nunca abaixo da "
                                    "cortante com a mínima; estribo fechado")]))
    tor = t.torcao
    if tor is not None:
        blocos.append(me.ChaveValor([
            ("TSd", f"{_tf(tor.tsd / 100.0)} tf·m"),
            ("Parede fina equivalente", (f"he = {_br(tor.parede.he, 1)} cm; Ae = {_br(tor.parede.ae, 0)} cm²; "
                                         f"ue = {_br(tor.parede.ue, 0)} cm")),
            ("TRd2", f"{_tf(tor.trd2 / 100.0)} tf·m (17.5.1.5)"),
            ("Armaduras de torção", (f"A90/s = {_br(tor.a90 * 100)} cm²/m por ramo; Asl/ue = "
                                     f"{_br(tor.asl_adotada * 100)} cm²/m (17.5.1.6)"))]))
        ok_t = tor.ok
        blocos.append(me.Verificacao(
            "Interação cortante e torção nas bielas", tor.interacao, 1.0, "", f"{NORMA} 17.7.2.2", _situacao(ok_t),
            expressao="VSd/VRd2 + TSd/TRd2 ≤ 1",
            calculo=f"{_tf(tor.vsd)}/{_tf(tor.vrd2)} + {_tf(tor.tsd / 100.0)}/{_tf(tor.trd2 / 100.0)} = "
                    f"{_br(tor.interacao, 3)} {'≤' if ok_t else '>'} 1"))
    # RE.1: uma linha por vão no «Intermediário»; a ação local e a viga de desnível ficam por extenso (a armadura delas
    # não cabe na tabela)
    resumo, extra = (), ()
    if e is not None and loc is None and desn is None:
        resumo = (COLUNAS_CORTANTE, [rotulo, _tf(c.vsd), _tf(c.vrd2), _tf(c.vc), _br(max(c.asw, e.total_min) * 100),
                                     e.texto(), _br(e.total * 100)])
        if tor is not None:
            extra = ("torção (17.5 e 17.7)", COLUNAS_TORCAO, [rotulo, _tf(tor.tsd / 100), _tf(tor.trd2 / 100),
                     _br(tor.interacao, 3), _br(tor.a90 * 100), _br(tor.asl_adotada * 100)])
    return me.Secao(f"{rotulo}: força cortante" + (" e torção (17.4, 17.5 e 17.7)" if tor is not None
                                                     else " (17.4 e 18.3.3.2)"), blocos, resumo=resumo, resumo_extra=extra)


def _flecha(f) -> me.Secao:
    """17.3.2.1 e 13.3: a flecha do vão pela grelha não linear (D-287), com a fluência de 17.3.2.1.2."""
    cm = 100.0
    pares = [("Vão efetivo", f"ℓ = {_br(f.vao)} m (14.6.2.4)"),
             ("Flecha imediata", f"ai = {_br(f.ai * cm)} cm (grelha não linear, combinação quase permanente)"),
             ("Fluência", (f"ξ(t0 = {_br(f.t0 or 0.0, 1)} meses) = {_br(f.xi_t0, 3)}; ρ′ = {_br(f.rho_c * 100, 3)} %; "
                           f"αf = Δξ/(1 + 50·ρ′) = {_br(f.alpha_f, 3)}")),
             ("Flecha total", f"at = ai·(1 + αf) = {_br(f.at * cm)} cm")]
    if f.fator_modulo != 1.0:
        pares.insert(1, ("Módulo do concreto", f"8.2.8 ÷ {_br(f.fator_modulo, 4)} (tf/m² com 1 tf = 10 kN; critério "
                                               "«servico_modulo_tf_tqs», D-2603)"))
    if f.a0 and f.compensavel:
        pares.append(("Contraflecha", f"a0 = {_br(f.a0 * cm)} cm (descontada: limite de aceitabilidade visual)"))
    ok = f.ok
    v = me.Verificacao(
        "Flecha (aceitabilidade sensorial)", f.a_verif * cm, f.lim * cm, "cm", f"{NORMA} 13.3, Tabela 13.3",
        _situacao(ok), combinacao="quase permanente", expressao=f"a ≤ ℓ/{f.lim_den}",
        calculo=f"a = {_br(f.a_verif * cm)} cm {'≤' if ok else '>'} ℓ/{f.lim_den} = {_br(f.lim * cm)} cm")
    nome = f"Vão {f.indice}{' (balanço)' if f.balanco else ''}"
    resumo = (COLUNAS_FLECHA, [nome, _br(f.vao), _br(f.ai * cm), _br(f.alpha_f, 3), _br(f.a_verif * cm),
                               f"{_br(f.lim * cm)} (ℓ/{f.lim_den})"])
    return me.Secao(f"{nome}: flecha (17.3.2.1 e 13.3)", [me.ChaveValor(pares), v], resumo=resumo)


def _flecha_da_peca(nome: str, f) -> me.Secao:
    """NBR 9062:2017, 5.4.2 e tabela 8: a flecha da peça pré-moldada em cada fase (`peca_flecha`, D-2929); no resumo, o limite entre parênteses."""
    def cm(v):
        return _br(v * 100.0)
    parcelas = [("Vão", f"L = {_br(f.vao)} m, entre os eixos dos apoios"),
                ("Montagem, na peça sozinha", f"{cm(f.montagem)} cm, αf = {_br(f.alfas[0])} (peso da peça, da laje e da capa)"),
                ("Demais permanentes", f"{cm(f.permanentes)} cm, αf = {_br(f.alfas[1])}"),
                ("Variável, quase permanente", f"{cm(f.variaveis)} cm, αf = {_br(f.alfas[2])}")]
    fases = [me.Verificacao(f"Flecha: {x.nome}", x.flecha * 100.0, x.limite * 100.0, "cm", "NBR 9062:2017 5.4.2, tabela 8", _situacao(x.ok),
                            combinacao="característica da etapa" if x.nome.startswith(pf.NA_ETAPA) else "quase permanente", expressao=f"a ≤ L/{x.den}",
                            calculo=f"a = {cm(x.flecha)} cm {'≤' if x.ok else '>'} L/{x.den} = {cm(x.limite)} cm") for x in f.fases]
    blocos = [me.ChaveValor(parcelas), *fases]
    if f.contraflecha > 0.0:
        blocos.append(me.Aviso(f"Contraflecha que leva todas as fases ao limite: {cm(f.contraflecha)} cm (até L/300 na fabricação)"))
    por_nome = {x.nome: f"{cm(x.flecha)} ({cm(x.limite)})" for x in f.fases}
    resumo = (COLUNAS_FLECHA_DA_PECA, [nome, _br(f.vao), *(por_nome.get(n, "-") for n in (pf.SOZINHA, pf.SOLIDARIZADA, pf.FINAL))])
    return me.Secao(f"{nome}: flecha por fases", blocos, resumo=resumo)


COLUNAS_ICAMENTO = ("Peça", "Alças às pontas (cm)", "MSd nas alças e no meio (tf·m)", "Segurança ao tombamento")


def _icamento(nome: str, r: pi.Icamento) -> me.Secao:
    """PRE.11d (D-2970): as alças, os momentos da peça suspensa e o tombamento lateral pelo método de Mast."""
    def cm(v, casas=1):
        return _br(v * 100.0, casas)
    t, (na_alca, no_meio) = r.lateral, (m / KN_POR_TF for m in r.msd)
    inclinacao = f"{_br(t.inclinacao, 3)} rad no equilíbrio, " if t.inclinacao < 1.0 else ""
    dados = [("Alças", f"a = {cm(r.alca)} cm das pontas ({r.origem}), com L = {_br(r.comprimento)} m e cabos na vertical"),
             ("Concreto", f"fck = {_br(r.fck, 1)} MPa, o menor entre o saque e o içamento"),
             ("Eixo das alças", f"yr = {cm(t.altura)} cm acima do centro de gravidade; excentricidade inicial ei = {cm(t.excentricidade)} cm, com as tolerâncias "
                                "de linearidade e de posição da NBR 9062"),
             ("Flecha lateral", f"z0 = {cm(t.flecha)} cm, com o peso × coeficiente dinâmico de lado e 0,5·Ecs·Iy"),
             ("Inclinação", f"{inclinacao}máxima θ = {_br(t.maxima, 3)} rad")]
    flexao = [me.Verificacao(f"Flexão {onde}", sd, mr / KN_POR_TF, "tf·m", "NBR 9062:2017 5.3.2", _situacao(sd <= mr / KN_POR_TF * (1.0 + 1e-6)),
                             combinacao="saque e içamento", expressao=expressao, calculo=f"MSd = {_br(sd)} ≤ MRd = {_br(mr / KN_POR_TF)} tf·m")
              for onde, sd, mr, expressao in (("nas alças", na_alca, r.mrd[0], "γf·β·q·a²/2 ≤ MRd"),
                                              ("no meio", no_meio, r.mrd[1], "γf·β·(q·L²/8 − q·L·a/2) ≤ MRd"))]
    blocos = [me.ChaveValor(dados), *flexao, *memoria_alca.blocos(r.dispositivo, r.sem_dispositivo)]
    if r.dispensa and not r.atende:
        blocos.append(me.Aviso(f"Tombamento lateral: a NBR 9062 (6.1.6) dispensa a conta nesta peça; segurança calculada de {_br(t.fs)}"))
    else:
        blocos.append(me.Verificacao(
            "Tombamento lateral", pi.SEGURANCA, t.fs, "", "NBR 9062:2017 6.1.6; Mast, PCI Journal, 1993", _situacao(r.atende), combinacao="saque e içamento",
            expressao="yr·θ/(z0·θ + ei) ≥ 1,5",
            calculo=f"{cm(t.altura)} × {_br(t.maxima, 3)}/({cm(t.flecha)} × {_br(t.maxima, 3)} + {cm(t.excentricidade)}) = {_br(t.fs)}"))
    return me.Secao(f"{nome}: alças e içamento", blocos, resumo=(COLUNAS_ICAMENTO, [nome, cm(r.alca), f"{_br(na_alca)} e {_br(no_meio)}", _br(t.fs)]))


def _regra_wk(secoes) -> str:
    """D-2250: a maior das duas expressões (padrão, como o TQS) ou a menor (17.3.3.2)."""
    r = next((s.resultado for s in secoes if s.resultado is not None), None)
    return "mín" if r is not None and not r.wk_maior else "máx"


COLUNAS_FISSURAS = ("Seção", "Face", "Mfreq (tf·m)", "Mr (tf·m)", "σs (MPa)", "wk (mm)", "wk,lim (mm)")


def _fissuracao(fis, caa: str) -> me.Secao:
    """17.3.3.2: a abertura de fissuras do motor (`fissuracao.FissuracaoViga`, M em kN·cm e σs em kN/cm²). Só a pior
    seção que atende fica no Intermediário; as outras vão como detalhe."""
    from estructo.vigas import armacao as am
    secoes = [s for s in fis.secoes if s.resultado is not None]
    pior = max(secoes, key=lambda s: s.resultado.wk / s.resultado.wk_lim, default=None)
    wk_lim = secoes[0].resultado.wk_lim if secoes else 0.0
    blocos: list = [me.ChaveValor([
        ("Limite", f"wk,lim = {_br(wk_lim, 1)} mm (CAA {caa}, Tabela 13.4), combinação frequente"),
        ("Momento de fissuração", "Mr = α·fctk,inf·Ic/yt (17.3.1): α = 1,2 na seção T com a mesa comprimida; α = 1,5 na "
                                  "retangular e no negativo da T (mesa tracionada desprezada, hipótese conservadora, D-1680)"),
        ("Abertura", f"wk = {_regra_wk(secoes)}(wk1; wk2): wk1 = φ/(12,5·η1)·σs/Es·(4/ρr + 45); "
                     "wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm"),
    ])]
    resumo = []
    for s in secoes:
        r = s.resultado
        face = "inferior" if s.face == am.INFERIOR else "superior"
        if not r.fissurada:
            calc = (f"Mfreq = {_tf(r.m / 100)} tf·m ≤ Mr = {_tf(r.mr / 100)} tf·m (α = {_br(r.alpha, 1)}): estádio I, sem "
                    "fissura (wk = 0)")
        else:
            calc = (f"Mfreq = {_tf(r.m / 100)} tf·m > Mr = {_tf(r.mr / 100)} tf·m (α = {_br(r.alpha, 1)}); {s.n} Ø{_br(s.phi, 1).replace(',0', '')}; "
                    f"σs = {_br(r.sigma_s * 10, 1)} MPa (estádio II); ρr = {_br(r.rho_r * 100, 2)} %; "
                    f"wk1 = {_br(r.wk1, 3)} mm; wk2 = {_br(r.wk2, 3)} mm; "
                    f"wk = {_br(r.wk, 3)} mm {'≤' if r.ok else '>'} wk,lim = {_br(r.wk_lim, 1)} mm")
        blocos.append(me.Verificacao(
            f"Fissuras: {s.rotulo} ({face})", r.wk, r.wk_lim, "mm", f"{NORMA} 17.3.3.2 e 13.4", _situacao(r.ok),
            combinacao=s.combinacao, expressao="wk ≤ wk,lim", calculo=calc, detalhe=r.ok and s is not pior))
        resumo.append((s.rotulo, face, _tf(r.m / 100), _tf(r.mr / 100), _br(r.sigma_s * 10, 1), _br(r.wk, 3),
                       _br(r.wk_lim, 1)))
    if resumo:
        blocos.append(me.Tabela(COLUNAS_FISSURAS, resumo, completo=True))
    blocos += [me.Aviso(me.limpar(str(a))) for a in fis.avisos]
    return me.Secao("Abertura de fissuras (17.3.3.2 e 13.4)", blocos)


def _ancoragem(ancoragens) -> me.Secao:
    """9.4.2.5 e 18.3.2.4: ancoragem com gancho das barras tracionadas nos apoios extremos, do motor da armação
    (`armacao.Ancoragem`, em cm). ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín = máx(0,3·ℓb; 10φ; 10 cm), α = 0,7 com gancho."""
    blocos: list = []
    pior = max(ancoragens, key=lambda a: a.lb_nec / max(a.disponivel + a.perna, 1e-9))
    for a in ancoragens:
        zona = "boa aderência" if a.boa else "má aderência"
        fio = f"{_br(a.phi, 1).replace(',0', '')}"
        ok_lb = a.disponivel + a.perna >= a.lb_nec - 1e-6
        ok_reto, ok_perna = a.disponivel >= a.reto_min - 1e-6, a.perna <= a.perna_max + 1e-6
        conds = [(f"ℓb,nec = {_br(a.lb_nec, 1)} cm {'≤' if ok_lb else '>'} reto {_br(a.disponivel, 1)} + gancho "
                  f"{_br(a.perna, 0)} = {_br(a.disponivel + a.perna, 1)} cm"),
                 (f"reto {_br(a.disponivel, 1)} {'≥' if ok_reto else '<'} máx(r + 5,5φ; 6 cm) = "
                  f"{_br(a.reto_min, 1)} cm"),
                 f"gancho {_br(a.perna, 0)} {'≤' if ok_perna else '>'} h − 2c = {_br(a.perna_max, 0)} cm"]
        calc = (f"Ø{fio}, {zona}: fbd = {_br(a.fbd)} MPa, ℓb = φ/4·fyd/fbd = {_br(a.lb, 1)} cm; "
                f"α·ℓb·As,calc/As,ef = {_br(a.alpha, 1)}·{_br(a.lb, 1)}·{_br(a.as_calc)}/{_br(a.as_ef)} = "
                f"{_br(a.alpha * a.lb * a.as_calc / a.as_ef, 1)} cm; ℓb,mín = {_br(max(0.3 * a.lb, a.phi, 10.0), 1)} cm; "
                + "; ".join(conds))
        blocos.append(me.Verificacao(
            f"Ancoragem: {a.rotulo}", a.lb_nec, a.disponivel + a.perna, "cm", f"{NORMA} 9.4.2.5 e 18.3.2.4",
            _situacao(a.ok), expressao="ℓb,nec ≤ reto no apoio + gancho", calculo=calc,
            detalhe=a.ok and a is not pior))          # no Intermediário, só a ancoragem mais exigida que atende
    return me.Secao("Ancoragem nos apoios extremos (9.4.2.5 e 18.3.2.4)", blocos)


def _etapas(vp) -> list:
    """PRE.10: de onde veio cada extremo da envoltória: a estrutura acabada ou a etapa de montagem. Só na viga com etapas."""
    diagramas = vp.esforco.do_tipo(ELU) if vp.esforco is not None else []
    if not any(d.etapa for d in diagramas):
        return []
    linhas = []
    for nome, serie, sinal, unidade in (("Momento positivo", "m", 1, "tf·m"), ("Momento negativo", "m", -1, "tf·m"), ("Cortante", "v", 0, "tf")):
        def extremo(d, serie=serie, sinal=sinal):
            return max((abs(v) if sinal == 0 else max(sinal * v, 0.0) for v in getattr(d, serie)), default=0.0)
        d = max(diagramas, key=lambda d: (round(extremo(d), 6), not d.etapa))            # no empate, a estrutura acabada
        if extremo(d) > 1e-3:
            linhas.append((nome, f"{_tf(extremo(d))} {unidade}", d.etapa or "estrutura acabada", me.limpar(d.nome)))
    return [me.Tabela(("Maior esforço", "Valor", "Quem governa", "Combinação"), linhas)] if linhas else []


def memoria_da_viga(vp, pavimento_id: str = "", pavimento: str = "", caa: str = "II") -> me.Memoria:
    nome = f"Viga {vp.nome}" + (f" ({pavimento})" if pavimento else "")
    m = me.Memoria(vp.viga_id, nome, CATEGORIA, pavimento_id)
    d = vp.dimensionamento
    if not vp.ok or d is None or vp.entrada is None:
        motivo = vp.erro or "sem dimensionamento"
        m.secoes.append(me.Secao("Dimensionamento", [me.Verificacao(
            "Dimensionamento da viga", None, None, "", NORMA, me.NAO_VERIFICADO, observacao=motivo)]))
        m.pendencias.append(f"viga não dimensionada: {motivo}")
        return m
    m.secoes.append(_dados(vp, d))
    m.secoes[0].blocos += _diagramas(vp) + _etapas(vp)
    m.secoes += [_flexao(s) for s in d.flexao]
    balanco = {v.indice: v.balanco for v in vp.entrada.vaos}
    for k, t in enumerate(d.cortante):
        mesmos = [x for x in d.cortante if x.vao == t.vao]
        rot = f"Vão {t.vao}{' (balanço)' if balanco.get(t.vao) else ''}"
        if len(mesmos) > 1:
            rot += f", trecho {mesmos.index(t) + 1}"
        m.secoes.append(_cortante(t, rot))
    da_peca = getattr(vp, "flechas_da_peca", ())
    # PRE.11c: na peça pré-moldada, as fases; a final é a mesma de `vp.flechas`
    m.secoes += [_flecha_da_peca(nome_, f) for nome_, f in da_peca] if da_peca else [_flecha(f) for f in vp.flechas]
    m.secoes += [_icamento(nome_, r) for nome_, r in getattr(vp, "icamentos_da_peca", ())]
    if not vp.flechas and not da_peca:
        m.pendencias.append("flechas não calculadas no processamento (sem combinação quase permanente ou sem grelha)")
    fis = getattr(vp, "fissuracao", None)
    if fis is not None and (fis.secoes or fis.avisos):
        m.secoes.append(_fissuracao(fis, caa))
    if fis is None or not any(s.resultado is not None for s in fis.secoes):
        m.pendencias.append("abertura de fissuras não verificada no processamento")
    if vp.armacao is not None and vp.armacao.ancoragens:
        m.secoes.append(_ancoragem(vp.armacao.ancoragens))
    # avisos do motor (mínima adotada, armadura dupla...): observações na seção de dados, não pendências (a pendência
    # condiciona a conclusão; o que não atende já está apontado no passo)
    # RE.1: a mínima adotada já está na tabela da flexão e a torção desprezada vira uma linha dos dados
    desprezada = [str(a).split(":")[0] for a in d.avisos if ": torção desprezada" in str(a)]
    if desprezada:
        m.secoes[0].blocos[0].pares.append(("Torção desprezada", f"{', '.join(dict.fromkeys(desprezada))} (TSd abaixo do "
                                            "limite dos critérios sobre TRd2: torção de compatibilidade, 17.5.1.2)"))
    m.secoes[0].blocos += [me.Aviso(texto_do_motor(str(a)), completo=": adotada As,min" in str(a)
                                    or ": torção desprezada" in str(a)) for a in d.avisos]
    return m


def _diagrama(x, serie_max, serie_min, legenda: str, unidade: str, inverter: bool) -> me.Figura | None:
    """U.15r2: uma envoltória desenhada (máximos e mínimos ao longo do eixo), em escala vertical própria: a maior
    ordenada vale 0,22·ℓ no desenho (0,13·ℓ quando a envoltória vai
    aos dois lados do eixo, como a cortante). `inverter`: valor positivo desenhado abaixo do eixo (momento, lado tracionado).
    Os rótulos são os extremos da envoltória, em tf."""
    pico = max([abs(v) for v in (*serie_max, *serie_min)], default=0.0)
    comprimento = x[-1] - x[0]
    if pico <= 0.0 or comprimento <= 0.0:
        return None
    dois_lados = max(serie_max) > 1e-9 and min(serie_min) < -1e-9 and min(max(serie_max), -min(serie_min)) > 0.5 * pico
    k = (0.13 if dois_lados else 0.22) * comprimento / pico * (-1.0 if inverter else 1.0)
    linhas = [[x[0], 0.0, x[-1], 0.0]]
    for serie in (serie_max, serie_min):
        pts = [(xi, v * k) for xi, v in zip(x, serie, strict=True)]
        linhas += [[a[0], a[1], b[0], b[1]] for a, b in pairwise(pts) if a != b]
        linhas += [[pts[0][0], 0.0, pts[0][0], pts[0][1]], [pts[-1][0], 0.0, pts[-1][0], pts[-1][1]]]
    textos = []
    for serie, escolha in ((serie_max, max), (serie_min, min)):
        i = serie.index(escolha(serie))
        v = serie[i]
        if abs(v) > 1e-9 and not any(t[2] == _tf(v) for t in textos):
            textos.append([x[i], v * k, _tf(v), "abaixo" if v * k < 0 else "acima"])
    return me.Figura(f"{legenda} (ELU), em {unidade}; extremos da envoltória", [], [], linhas, textos,
                     largura_mm=150.0)


def _diagramas(vp) -> list:
    """U.15r2: as envoltórias de M e de V do ELU que o processamento guardou (`vp.esforco`), sem cálculo novo."""
    esf = getattr(vp, "esforco", None)
    if esf is None:
        return []
    try:
        env = esf.envoltoria()
    except ValueError:
        return []
    figs = [_diagrama(env.x, env.m_max, env.m_min, "Envoltória de momentos fletores", "tf·m", True),
            _diagrama(env.x, env.v_max, env.v_min, "Envoltória de forças cortantes", "tf", False)]
    return [f for f in figs if f is not None]


def memorias_do_processamento(edificio, processamentos_vigas: dict) -> list[me.Memoria]:
    """As memórias das vigas de cada pavimento processado ({pavimento_id: ProcessamentoGrelha}), na ordem dos
    pavimentos de cima para baixo e das vigas no pavimento."""
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    ordem = [p.id for p in sorted(edificio.pavimentos, key=lambda p: p.cota, reverse=True)]
    saida = []
    for pid in ordem:
        proc = (processamentos_vigas or {}).get(pid)
        if proc is None:
            continue
        for vp in proc.vigas.values():
            if vp.protensao is not None:          # viga protendida: memória do VigaCalc (fora desta fatia)
                continue
            saida.append(memoria_da_viga(vp, pid, nomes.get(pid, ""), getattr(edificio, "caa_projeto", "II")))
    return saida
