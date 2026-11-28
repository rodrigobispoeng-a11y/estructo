"""Q.2b6: avisos dos blocos sobre estacas para a Central de avisos e erros (P.13, `estructo.avisos`;
contrato em `docs/interface/CENTRAL-AVISOS.md`). Sem Qt.

`avisos_de_blocos(projeto, edificio, resultados)` lê os resultados do cálculo (`calculo.ResultadoBloco` por id do
bloco do modelo) e devolve uma linha por código e por bloco, com o pior caso na mensagem. Gravidade pela regra do
Eng. Rodrigo (13/11/2026): **erro** quando o resultado não serve como está (estaca acima da admissível, treliça sem
solução, nó acima do limite); **aviso** quando serve mas pede atenção (momento levado ao travamento, biela fora da faixa
ligada por falta de outra, bloco ainda sem cálculo). Nada aqui é erro grave: a consistência do modelo é da origem
"consistência".

Códigos (estáveis):
- BLO-01 erro: as reações das estacas não saíram (estaqueamento sem solução para as cargas).
- BLO-02 erro: estaca acima da carga admissível na combinação característica (NBR 6122:2022; G1, D-205).
- BLO-03 erro: efeito de grupo, ΣR acima de η·Σadm (G3, D-242).
- BLO-04 erro: treliça B3 sem solução em combinação ELU (D-247 c, Q.5k2): o bloco é recusado com o motivo.
- BLO-05 erro: tensão em nó acima do limite (NBR 6118:2023, 22.3.2; Q.5f).
- BLO-06 erro: comprimento de ancoragem disponível menor que o necessário (9.4; Q.5f); no bloco flexível, também
  pela força do sólido (D-650 b).
- BLO-19 aviso: bloco flexível, ancoragem da estaca de ponta mais exigida pelo sólido e pela treliça, lado a lado
  (D-650 b).
- BLO-07 erro: pressão de contato sob o pilar acima do limite (21.2.1; Q.6a).
- BLO-08 erro: verificação não concluída (nós, ancoragem ou armaduras complementares recusaram).
- BLO-09 aviso: momento que as estacas não absorvem levado às vigas de travamento (D-210, D-246).
- BLO-10 aviso: biela abaixo da tg θ mínima (22.3.1), ligada por falta de estaca dentro da faixa.
- BLO-11 aviso: bloco sem resultado de cálculo.
- BLO-12 erro: estacas sobrepostas (eixos a uma distância ≤ D) ou seção da estaca fora do contorno do bloco (na
  validação do modelo a estaca fora do contorno é aviso; depois do cálculo vira erro, escolha conservadora: o
  resultado não serve com a estaca fora do bloco).
- BLO-13 aviso: espaçamento entre eixos abaixo do critério (k·D) ou eixo perto da borda (D/2 + folga) (D-242).
  Hipótese provisória: o critério do escritório não atendido sem impedir o cálculo é aviso; a sobreposição é erro.
- BLO-20 erro: fendilhamento sob o pilar (bloco com vários pilares) que a pele das faces não cobre (Q.6g, D-652 e
  D-654). Como no TQS, só a verificação, sem armadura detalhada (Eng. Rodrigo, 28/11/2026, D-698; substitui os
  estribos da D-666): erro grave, o bloco precisa ser revisto (altura, pilares, pele).
- BLO-15 aviso: quadro comparativo das reações (Q.3f, tolerâncias aprovadas em 14/11/2026): no bloco rígido (D-211),
  R3 ou R4 a mais de 5 % do R2 (redistribuição; acima de 10 %, comportamento flexível), ou malha da grelha ou da placa
  sem convergir a 1 %. A reação de projeto continua a do método do critério.
- BLO-16 erro: bloco flexível (Q.7, D-650) com cortante, punção, cortante local da estaca ou x/d acima do limite em
  alguma combinação ELU (modelo sólido, D-439).
- BLO-17 aviso: bloco dimensionado como flexível pelo modelo sólido (D-211, D-650); a treliça fica como comparação e
  os erros dela (BLO-04, BLO-05, BLO-08, BLO-10) descem a aviso.
- BLO-18 erro: o critério pede o bloco pelo sólido e o sólido não rodou (motivo).
- BLO-21 erro: abertura de fissuras de um tirante inferior acima do limite da Tabela 13.4 com a armação adotada e a
  combinação frequente (17.3.3.2; Q.6e). A verificação que não roda vai ao BLO-14.
- BLO-14 aviso: pendência do cálculo que pede revisão (região nodal tracionada, biela tracionada, barra de arranque ou
  suspensão comprimida, ancoragem não verificada).

Ficam de fora de propósito os avisos só informativos do cálculo: as escolhas do modelo (carga direta da D-247,
suspensão da estaca tracionada, arranque pela tensão linear provisória, tirante inferior comprimido como biela
horizontal da D-214) e as exigências de detalhamento (armadura de suspensão, 22.7.4.1.3; armaduras laterais e
superior, 22.7.4.1.5), que o detalhamento atende e o visualizador mostra ao abrir o bloco. O "SLSQP não convergiu" da solução elástica também
fica de fora: as forças saem em equilíbrio exato e com as bielas comprimidas (solução válida da treliça), só a
energia mínima não é garantida; o SLSQP com ftol 1e-14 acusa isso até em blocos simétricos simples.
"""
from __future__ import annotations

import math

from estructo import avisos as av
from estructo import unidades as un

TOL = 1e-9
# trechos dos avisos de texto do cálculo que pedem revisão (BLO-14); os outros são informativos (cabeçalho)
PENDENCIAS = ("região nodal", "biela ", "comprimida", "não verificad")
INFORMATIVOS = ("D-214", "D-247", "Q.5d3", "provisória", "suspensão por barra")


def _num(v: float, casas: int = 2) -> str:
    return un.formatar_numero(v, casas)


def _momento(v_kNm: float) -> str:
    u = un.unidade_de_apresentacao("momento")
    return f"{_num(un.de_interna(v_kNm, 'momento', u))} {u}"


def _mais(n: int) -> str:
    return "" if n <= 1 else f" (e mais {n - 1})"


def _mais_barras(n: int) -> str:
    return "" if n <= 1 else f" (e mais {n - 1} barra(s))"


def _geometria(r) -> tuple[list[str], list[str]]:
    """(erros, avisos) da geometria do estaqueamento (`geotecnia.efeito_grupo`, D-242)."""
    erros, avisos = [], []
    g = r.grupo
    if g is None:
        return erros, avisos
    for texto in g.avisos:
        (erros if ("sai do contorno" in texto or "sem folga para o diâmetro" in texto) else avisos).append(texto)
    return erros, avisos


def avisos_de_bloco(nome: str, ident: str, pavimento_id: str | None, ponto, r) -> list[av.Aviso]:
    """Os avisos de um bloco calculado (`r`: `calculo.ResultadoBloco`, ou None se não houver resultado)."""
    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{nome}: {texto}", ident, av.FUNDACOES, pavimento_id, ponto)

    if r is None:
        return [aviso("BLO-11", av.AVISO, "bloco sem resultado de cálculo (sem esforços dos pilares ou fora do "
                                         "processamento).")]
    if r.erro_reacoes is not None:
        # a geometria do estaqueamento não depende das reações: vai junto
        return [aviso("BLO-01", av.ERRO, f"as reações das estacas não saíram: {r.erro_reacoes}.")] + \
            _geometria_e_pendencias(r, aviso)
    saida = []
    env = r.envoltoria
    # BLO-02: carga admissível (a pior estaca na mensagem)
    ruins = sorted((e for e in env.estacas if e.taxa is not None and e.taxa > 1.0 + TOL),
                   key=lambda e: -e.taxa)
    if ruins:
        e = ruins[0]
        if math.isinf(e.taxa):
            texto = (f"estaca {e.id} tracionada sem carga admissível à tração informada (combinação "
                     f"{e.comb_critica}){_mais(len(ruins))} (NBR 6122:2022).")
        else:
            texto = (f"estaca {e.id} acima da carga admissível (taxa {_num(e.taxa)} na combinação "
                     f"{e.comb_critica}){_mais(len(ruins))} (NBR 6122:2022).")
        saida.append(aviso("BLO-02", av.ERRO, texto))
    if env.grupo_taxa is not None and env.grupo_taxa > 1.0 + TOL:
        saida.append(aviso("BLO-03", av.ERRO, f"efeito de grupo: ΣR acima de η·Σadm (taxa {_num(env.grupo_taxa)} na "
                                              f"combinação {env.grupo_comb})."))
    # treliça e verificações por combinação ELU
    sem_trelica = [c for c in r.combinacoes if c.trelica is None]
    if sem_trelica:
        c = sem_trelica[0]
        motivo = (c.erro or "").removeprefix("bielas e tirantes: ").rstrip(".")
        # a dica da D-247 só vale para a treliça que não fecha (bloco baixo ou sem caminho só com bielas comprimidas)
        dica = (" Aumente a altura do bloco ou edite a treliça (D-247)."
                if "sem solução só com bielas" in motivo or "sem equilíbrio" in motivo else "")
        saida.append(aviso("BLO-04", av.ERRO, f"bielas e tirantes sem solução na combinação {c.combinacao}"
                                              f"{_mais(len(sem_trelica))}: {motivo}.{dica}"))
    nos_ruins, anc_ruins, cont_ruins, incompletas, fora = [], [], [], [], []
    tg_min = r.tg_min
    for c in r.combinacoes:
        if c.trelica is None:
            continue
        if c.erro:
            incompletas.append(c)
        if c.nos is not None:
            nos_ruins += [(n.taxa, n.id, c.combinacao) for n in c.nos.nos if not n.atende]
            anc_ruins += [(a.taxa, a.barra, c.combinacao) for a in c.nos.ancoragens if not a.atende]
        if c.complementares is not None:
            cont_ruins += [(k.taxa, k.pilar, c.combinacao) for k in c.complementares.contato if k.taxa > 1.0 + TOL]
        for b in c.trelica.barras:
            m_ = c.trelica.modelo
            escora = m_.nos[b.barra.i].tipo == m_.nos[b.barra.j].tipo == "estaca"   # D-480: escora horizontal
            if b.barra.tipo == "biela" and b.theta is not None and b.forca < -TOL and not escora \
                    and math.tan(math.radians(b.theta)) < tg_min - 1e-6:
                m = c.trelica.modelo
                fora.append((b.theta, f"{m.nos[b.barra.i].id}–{m.nos[b.barra.j].id}", c.combinacao))
    if nos_ruins:
        t, ident_no, comb = max(nos_ruins)
        saida.append(aviso("BLO-05", av.ERRO, f"nó {ident_no} acima da tensão limite (taxa {_num(t)} na combinação "
                                              f"{comb}){_mais(len({x[1] for x in nos_ruins}))} (NBR 6118, 22.3.2)."))
    if anc_ruins:
        t, barra, comb = max(anc_ruins)
        saida.append(aviso("BLO-06", av.ERRO, f"ancoragem insuficiente em {barra} (ℓb,nec/ℓb,disp = {_num(t)} na "
                                              f"combinação {comb}){_mais_barras(len({x[1] for x in anc_ruins}))} "
                                              "(NBR 6118, 9.4)."))
    if cont_ruins:
        t, pilar, comb = max(cont_ruins)
        saida.append(aviso("BLO-07", av.ERRO, f"pressão de contato sob o pilar {pilar} acima do limite (taxa "
                                              f"{_num(t)} na combinação {comb}) (NBR 6118, 21.2.1)."))
    if incompletas:
        c = incompletas[0]
        saida.append(aviso("BLO-08", av.ERRO, f"verificação não concluída na combinação {c.combinacao}"
                                              f"{_mais(len(incompletas))}: {c.erro}."))
    # BLO-09: momento não absorvido (o maior em módulo nas combinações ELU)
    m_max, comb_m = 0.0, ""
    for c in r.combinacoes:
        reac = env.por_combinacao.get(c.combinacao)
        if reac is None:
            continue
        m = math.hypot(*reac.nao_absorvido_momento)
        if m > m_max + TOL:
            m_max, comb_m = m, c.combinacao
    if m_max > TOL and r.momento_nao_absorvido == "travamento":
        saida.append(aviso("BLO-09", av.AVISO, f"momento não absorvido pelas estacas levado às vigas de travamento "
                                               f"({_momento(m_max)} na combinação {comb_m}; D-210)."))
    if fora:
        theta, barra, comb = min(fora)
        saida.append(aviso("BLO-10", av.AVISO, f"biela {barra} com θ = {_num(theta, 1)}°, abaixo da tg θ mínima "
                                               f"{_num(tg_min)} (NBR 6118, 22.3.1), ligada por falta de estaca na "
                                               f"faixa (combinação {comb}){_mais(len({x[1] for x in fora}))}."))
    # BLO-15: quadro comparativo (Q.3f); a pior diferença entre as combinações ELU
    comps = [(max(c.comparacao.diferencas.values(), default=0.0), c.combinacao, c.comparacao.avisos)
             for c in r.combinacoes if c.comparacao is not None and c.comparacao.avisos]
    if comps:
        _d, comb, textos = max(comps, key=lambda x: x[0])
        # a pior diferença primeiro (o aviso de convergência só se não houver de diferença)
        texto = next((t for t in textos if "difere" in t), textos[0])
        saida.append(aviso("BLO-15", av.AVISO, f"quadro comparativo das reações: {_frase(texto)} (combinação "
                                               f"{comb}){_mais(len(comps))}."))
    # BLO-20 (Q.6g, D-652; erro grave sem armadura detalhada, D-698): fendilhamento sob o pilar que a pele não cobre;
    # a maior falta nas combinações
    faltas = [(f.as_estribos, f.fend.pilar, f.fend.eixo, c.combinacao, f)
              for c in r.combinacoes for f in c.fendilhamento if not f.coberto]
    if faltas:
        _a, pilar, eixo, comb, f = max(faltas, key=lambda x: x[0])
        saida.append(aviso("BLO-20", av.ERRO, f"fendilhamento sob o pilar {pilar} em {eixo}: As = "
                                              f"{_num(f.fend.As * 1e4)} cm², a pele cobre {_num(f.as_pele * 1e4)} cm²; "
                                              f"faltam {_num(f.as_estribos * 1e4)} cm² (combinação {comb})"
                                              f"{_mais(len({(x[1], x[2]) for x in faltas}))}: rever o bloco (altura, "
                                              "posição dos pilares ou pele), a armadura do fendilhamento não é "
                                              "detalhada (NBR 6118, 21.2; D-652, D-698)."))
    saida += _geometria_e_pendencias(r, aviso)
    return saida


def _geometria_e_pendencias(r, aviso) -> list[av.Aviso]:
    saida = []
    erros, avs = _geometria(r)
    if erros:
        saida.append(aviso("BLO-12", av.ERRO, f"{_frase(erros[0])}{_mais(len(erros))}."))
    if avs:
        saida.append(aviso("BLO-13", av.AVISO, f"{_frase(avs[0])}{_mais(len(avs))}."))
    pend = []
    for c in r.combinacoes:
        textos = [*(c.trelica.avisos if c.trelica else ()), *(c.trelica.modelo.avisos if c.trelica else ()),
                  *(c.nos.avisos if c.nos else ()), *(c.complementares.avisos if c.complementares else ())]
        for t in textos:
            if any(k in t for k in PENDENCIAS) and not any(k in t for k in INFORMATIVOS) and "22.3.1" not in t:
                pend.append((c.combinacao, t))
    distintos = list(dict.fromkeys(t for _, t in pend))
    if distintos:
        comb = next(cn for cn, t in pend if t == distintos[0])
        saida.append(aviso("BLO-14", av.AVISO, f"revisar o cálculo: {_frase(distintos[0])} (combinação {comb})"
                                               f"{_mais(len(distintos))}."))
    return saida


def _frase(texto: str) -> str:
    """Texto do cálculo dentro da mensagem: sem ponto final e com vírgula decimal só nos números com unidade (m, kN,
    kPa, ·D, °, %); itens da norma (21.2, 22.7.3) e nomes de nós (P1.1) ficam como estão."""
    import re
    return re.sub(r"(\d+)\.(\d+)(?=\s?(?:m\b|kN|kPa|·D|°|%))", r"\1,\2", texto.rstrip("."))


def avisos_de_blocos(projeto, edificio, resultados) -> list[av.Aviso]:
    """Todos os blocos do edifício. `resultados`: {id do bloco do modelo: `calculo.ResultadoBloco`}; bloco fora do
    dicionário vira BLO-11 (sem cálculo). `projeto` fica na assinatura comum das frentes (critérios futuros)."""
    saida = []
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", ()):
            nome = f"{b.nome} ({pav.nome})"
            ponto = (float(b.origem[0]), float(b.origem[1]))
            saida += avisos_de_bloco(nome, b.id, pav.id, ponto, (resultados or {}).get(b.id))
    return saida


# D-650: no bloco flexível a treliça é só comparação; os erros que são dela (sem solução, nó, biela fora da tg θ,
# verificação não concluída) descem a aviso. Ancoragem (BLO-06) e pressão de contato (BLO-07) continuam erro.
TRELICA_NO_FLEXIVEL = ("BLO-04", "BLO-05", "BLO-08", "BLO-10")


def com_flexivel(saida: list, nome: str, ident: str, pavimento_id, ponto, env, erro: str | None,
                 ancoragem=()) -> list:
    """Os avisos do bloco com os do bloco flexível (Q.7, D-650): BLO-16 a BLO-18; com o sólido, a treliça sem solução
    (BLO-04) ou a verificação dela não concluída (BLO-08) descem a aviso, porque o bloco é dimensionado pelo sólido."""
    from dataclasses import replace

    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{nome}: {texto}", ident, av.FUNDACOES, pavimento_id, ponto)
    if erro:
        return list(saida) + [aviso("BLO-18", av.ERRO, f"bloco flexível sem o modelo sólido: {_frase(erro)}.")]
    if env is None:
        return list(saida)
    out = []
    # D-650 b): com a comparação feita, a ancoragem da treliça com a bitola provisória dá lugar à da malha (abaixo)
    rebaixar = TRELICA_NO_FLEXIVEL + (("BLO-06",) if ancoragem else ())
    for a in saida:
        if a.codigo in rebaixar and a.gravidade == av.ERRO:
            extra = (" Bloco flexível: com a bitola provisória da treliça; a ancoragem com a malha está na comparação "
                     "sólido × treliça." if a.codigo == "BLO-06" else " Bloco flexível: dimensionado pelo modelo sólido.")
            a = replace(a, gravidade=av.AVISO, mensagem=a.mensagem + extra)
        out.append(a)
    falhas = env.falhas()
    if falhas:
        out.append(aviso("BLO-16", av.ERRO, f"bloco flexível: {_frase(falhas[0])}{_mais(len(falhas))}."))
    sx, sy = env.as_superior("x")[0], env.as_superior("y")[0]
    sup = (f"; armadura superior pelo momento negativo: x {_num(1e4 * sx, 1)} cm², y {_num(1e4 * sy, 1)} cm²"
           if max(sx, sy) > 0 else "")
    if ancoragem:                       # D-650 b): sólido × treliça, vale a mais exigente
        pior = max(ancoragem, key=lambda c: c.taxa)
        tt = pior.taxa_trelica
        trel = (f"treliça {_num(tt)} (F = {_num(pior.F_trelica)} kN, {pior.combinacao_trelica})" if tt is not None
                else "treliça sem solução")
        texto = (f"ancoragem da malha {pior.eixo} na estaca {pior.estaca}, ℓb,nec/ℓb,disp: sólido "
                 f"{_num(pior.taxa_solido)} (F = {_num(pior.Fs_solido)} kN, {pior.combinacao_solido}) × {trel}")
        ruins = [c for c in ancoragem if c.taxa > 1.0 + TOL]
        if ruins:
            out.append(aviso("BLO-06", av.ERRO, f"{texto}; a mais exigente não atende{_mais(len(ruins))} (NBR 6118, "
                                                "9.4)."))
        else:
            out.append(aviso("BLO-19", av.AVISO, texto + " (NBR 6118, 9.4.2.5; vale a mais exigente)."))
    out.append(aviso("BLO-17", av.AVISO, f"bloco flexível (D-211) dimensionado pelo modelo sólido em "
                                         f"{len(env.resultados)} combinações{sup}."))
    return out


def com_fissuracao(saida: list, nome: str, ident: str, pavimento_id, ponto, conf) -> list:
    """Os avisos do bloco com a abertura de fissuras dos tirantes com a armação adotada (Q.6e; 17.3.3.2, Tabela 13.4):
    BLO-21 (erro, como o VIG-07 das vigas) na linha acima do limite; a verificação que não rodou (sem combinação
    frequente, treliça de serviço sem solução, tirante sem barras próprias) vai ao BLO-14, para revisar."""
    from estructo.fundacoes.blocos.fissuracao import rotulo_linha

    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{nome}: {texto}", ident, av.FUNDACOES, pavimento_id, ponto)
    out = list(saida)
    if conf is None:
        return out
    abertas = sorted(conf.excedidas, key=lambda t: -t.wk)
    if abertas:
        t = abertas[0]
        out.append(aviso("BLO-21", av.ERRO, f"abertura de fissuras acima do limite (17.3.3.2, Tabela 13.4) no "
                         f"{rotulo_linha(t.linha)}: {t.n} ø{_num(t.phi, 1).rstrip("0").rstrip(",")}, wk = {_num(t.wk, 3)} mm, limite "
                         f"{_num(t.wk_lim, 1)} mm ({t.combinacao}){_mais(len(abertas))}: aumente a armadura ou use "
                         "barras mais finas."))
    if conf.avisos:
        out.append(aviso("BLO-14", av.AVISO, f"revisar o cálculo: {_frase(conf.avisos[0])}{_mais(len(conf.avisos))}."))
    return out
