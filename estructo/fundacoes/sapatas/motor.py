"""Q.9g4: a sapata lançada calculada pelo motor do SapataCalc (`fundacoes.sapatas.sapatacalc`, o núcleo de cálculo do
SapataCalc 1.2.1 trazido sem a interface, com os testes de oráculo dele em tests/sapatacalc). Sem Qt; kN, m, kPa.

Ordem do Eng. Rodrigo (15/11/2026): a sapata usa o motor de cálculo do SapataCalc, não um cálculo novo. Este módulo só
traduz: monta o projeto do SapataCalc (`projeto`) a partir da sapata do modelo e das combinações, roda
`analysis.analyze` e devolve a envoltória das armaduras no formato do detalhe (`aplicacoes.sapata`: `Malha`,
`FaixaPilar`, `Estribos`), pela mesma regra do `armacao.envoltoria` do SapataCalc (em cada malha e em cada faixa, o
arranjo de maior As das combinações de cálculo).

Tradução (o sistema do SapataCalc é o local da sapata com a origem no centro da base, como o do `aplicacoes.do_modelo`):
- base: B e L da caixa local; h = h1; trapezoidal (chanfrada) com h0 e a folga da sapata; cobrimento e γ do concreto
  do modelo e dos critérios; Df (`profundidade`) e o γ do reaterro dos critérios;
- pilares: o retângulo alinhado entra exato (largura × profundidade no centro); os demais pelo contorno poligonal (o
  SapataCalc usa o retângulo equivalente na flexão e o contorno real na punção);
- combinações: ELU → «De cálculo», característica → «Característica» (as demais não entram), com o fator do peso
  próprio e o vento principal; esforços de cada pilar no sistema local, aplicados no topo da sapata (z = h1); pilar sem
  esforço na combinação entra com zeros (o SapataCalc exige a linha);
- solo: a tensão admissível da sapata (0 = não verificada); sem parâmetros de capacidade; o perfil de recalques só
  com a sondagem no modelo de contato automático (abaixo); as verificações geotécnicas do modelo continuam as de
  `cargas.verificar_sapata`;
- ancoragem (fatia de 28/11/2026): malha automática cuja ancoragem não cabe passa à bitola menor
  (`materials.ancoragem_reduz_phi`, desligado no SapataCalc);
- materiais: fck e fyk da sapata (ou os do edifício), γc = 1,4 e γs = 1,15 (NBR 6118:2023, 12.4.1), Ø da malha,
  estribos de punção e de cortante habilitados com Ø 8 (o padrão do SapataCalc);
- contato (fatia «placa sobre molas», escolha do Eng. Rodrigo de 28/11/2026; critério `sapatas_modelo_contato`): no
  automático vale o `contact_auto` do SapataCalc (`structure.resolver_modelo`): a sapata rígida (22.6.1) fica na base
  rígida e a flexível vai à placa de Kirchhoff sobre molas de Winkler só de compressão, com kv calibrado pelo recalque
  do meio estratificado (Steinbrenner) do perfil tirado da sondagem do modelo (`soil.settlement_auto`: E e ν pelas
  correlações do NSPT, `correlacoes.camadas_recalque`). O furo é o mais próximo do centro da base em planta
  (`sondagens.mais_proxima`, D-750, hipótese); com a cota da boca lançada, as profundidades do furo passam a contar
  da cota da planta da sapata (`_furo_na_planta`, D-750), onde se mede Df; sem ela, a boca fica na cota da planta. Sem sondagem ou sem Df a flexível fica na base rígida, com o motivo no
  `model` da análise (SAP-14 na Central). «sempre base rígida» mantém o cálculo anterior.
"""
from __future__ import annotations

from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import project as pj
from estructo.fundacoes.sapatas.sapatacalc import structure as st

NATUREZA = {"ELU": "De cálculo", "característica": "Característica"}
# verificações geotécnicas e de serviço do SapataCalc: no modelo o solo é o de `cargas.verificar_sapata`; todas as
# demais (estruturais) entram no resultado, inclusive C″, geometria da trapezoidal e tração local no pilar
GEOTECNICAS = ("Equilíbrio do contato", "Área comprimida", "Pressão de borda", "Distribuição das pressões", "Recalque",
               "Rotação da base", "Distorção angular", "Capacidade de carga", "Contato", "Deslizamento", "Torção",
               "Tombamento", "Subpressão", "Arrancamento")
PHI_ESTRIBO = 8.0          # mm, o padrão do SapataCalc (`project.new_materials`)
ESTADOS = {"Atende": True, "Não atende": False, "Não verificado": None}


def _coluna(nome: str, secao, uc: float, vc: float) -> dict:
    """Pilar no formato do SapataCalc com (x, y) no CENTROIDE da seção: o SapataCalc aplica N, H e M em (x, y)
    (`analysis.transport`) e o Estructo refere os esforços ao centroide (`cargas.acoes_da_sapata`)."""
    from estructo.geometria import poligonos as pg
    pts = [(round(x - uc, 9), round(y - vc, 9)) for x, y in secao]      # sem o ruído de 1e-15 das rotações
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    caixa = len(pts) == 4 and all(min(abs(x - x0), abs(x - x1)) < 1e-9 and min(abs(y - y0), abs(y - y1)) < 1e-9
                                  for x, y in pts)
    xc, yc = pg.centroide(pts)
    xc, yc, bx, by = (round(v, 9) for v in (xc, yc, x1 - x0, y1 - y0))
    base = dict(id=nome, x=xc, y=yc, angle=0.0, width=bx, depth=by, diameter=max(bx, by))
    vertices = [[round(x - xc, 9), round(y - yc, 9)] for x, y in pts]
    return dict(base, shape="Retangular" if caixa else "Poligonal", vertices=vertices)


MODELOS_CONTATO = ("automático (placa na flexível)", "sempre base rígida")


def _furo_na_planta(furo: dict, delta: float) -> dict:
    """D-750: o furo com as profundidades contadas da cota da planta da sapata (onde se mede Df). `delta` = cota da
    boca − cota da planta (m): boca acima da planta, a leitura a z m da boca fica a z − delta da planta; o que fica
    acima da planta sai, a camada cortada começa em 0. delta = 0 devolve o furo igual."""
    if abs(delta) < 1e-9:
        return furo
    f = dict(furo)
    f["nspt"] = [[round(z - delta, 6), n] for z, n in furo["nspt"] if z - delta > 1e-9]    # SapataCalc: z > 0
    f["layers"] = [dict(c, top=round(max(c["top"] - delta, 0.0), 6), bottom=round(c["bottom"] - delta, 6))
                   for c in furo["layers"] if c["bottom"] - delta > 1e-9]
    if furo.get("water_depth") is not None:
        f["water_depth"] = max(round(furo["water_depth"] - delta, 6), 0.0)
    f["source"] = (f"{furo.get('source') or ''}; profundidades referidas à cota da planta da sapata "
                   f"(boca {delta:+.2f} m, D-750)").lstrip("; ")
    return f


def projeto(edificio, pavimento_id: str, sapata, combinacoes, gama_c: float, gama_reaterro: float,
            phi_mm: float, modelo_contato: str = MODELOS_CONTATO[0],
            phi_pilar_mm: float | None = None, flexao_tqs: tuple[bool, bool] = (False, False)) -> tuple[dict, dict]:
    """(projeto do SapataCalc, {nome do pilar no projeto: id do pilar no modelo}). ValueError se a base não for
    retangular nos eixos locais ou se o SapataCalc recusar os dados (`project.validate`).
    `flexao_tqs` (D-2366, critérios `sapatas_s1_recua_colar` e `sapatas_flexao_pressao_bruta`): (a S1 do CEB-70
    recua o colar da sapata trapezoidal para dentro do pilar, a flexão usa a pressão bruta sem descontar o peso
    próprio); as demais posições são as de `processamento.escolhas_tqs` (a oitava, o γn do DIMSAP.LST do TQS; a nona, a associada pelo pilar envolvente, D-3863)."""
    from estructo.fundacoes.sapatas import cargas as sc
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo.modelo import sapatas as sm
    if not sm.retangular(sapata):
        raise ValueError(f"a base da sapata {sapata.nome} não é um retângulo nos eixos locais")
    u0, u1, v0, v1 = sm._caixa(sapata.contorno)
    uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
    h1, h0 = float(sapata.altura), float(sapata.altura_borda)
    trapezoidal = h0 < h1 - 1e-9
    mat, cob = sk.materiais(edificio, sapata, sk.kgf_tqs(flexao_tqs))           # D-2430
    df = getattr(sapata, "profundidade", None)
    footing = dict(B=round(u1 - u0, 9), L=round(v1 - v0, 9), h=h1, cover=float(cob), concrete_weight=float(gama_c),
                   depth=None if df is None else float(df), shape="Trapezoidal" if trapezoidal else "Retangular",
                   h0=h0 if trapezoidal else None,
                   folga=float(getattr(sapata, "folga", 0.0) or 0.0) if trapezoidal else None)
    if sapata.vigas_rigidez:                                                    # SE.3f2: o motor não conhece as vigas; o peso delas vai no γ da base
        footing["concrete_weight"] *= sm.volume_da_sapata(edificio, pavimento_id, sapata) / (footing["B"] * footing["L"] * h1)
    if flexao_tqs[0] and trapezoidal and footing["folga"]:
        footing["s1_recuo"] = footing["folga"]
    if flexao_tqs[1]:
        footing["flexao_pressao_bruta"] = True
    if len(flexao_tqs) > 3 and flexao_tqs[3]:                                   # D-2439
        footing["ceb70_so_calculo"] = True
    if len(flexao_tqs) > 4 and flexao_tqs[4]:                                   # D-2499
        footing["momento_10kn_tf"] = True
    if len(flexao_tqs) > 5 and flexao_tqs[5]:                                   # D-3688: fctk,sup com o fck da classe
        footing["minima_md_min_fck"] = float(sk.materiais(edificio, sapata, False)[0].fck)
    if len(flexao_tqs) > 6 and flexao_tqs[6] and trapezoidal:                   # D-3689
        footing["plataforma_y_nas_duas"] = True
    if len(flexao_tqs) > 7 and flexao_tqs[7] != 1.0:                            # D-2366: γn da flexão
        footing["gama_n"] = float(flexao_tqs[7])
    if len(flexao_tqs) > 8 and flexao_tqs[8] and len(sapata.pilares) > 1:       # D-3863
        footing["associada_envolvente"] = True
    if df is not None:
        footing["backfill_gamma"] = float(gama_reaterro)
    pilares, locais = sm.secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    if len({p.nome for p in pilares}) != len(pilares):
        raise ValueError(f"{sapata.nome}: pilares com o mesmo nome na sapata (o detalhe os identifica pelo nome)")
    nomes = {}
    colunas = []
    for p, secao in zip(pilares, locais):
        nome = p.nome
        nomes[nome] = p.id
        colunas.append(_coluna(nome, secao, uc, vc))
    ids = {v: k for k, v in nomes.items()}
    casos, acoes = [], []
    for comb in combinacoes:
        natureza = NATUREZA.get(comb.finalidade)
        if natureza is None:
            continue
        casos.append(dict(id=comb.nome, nature=natureza, source="Combinação do modelo do Estructo",
                          self_weight_factor=float(comb.fator_peso_proprio),
                          wind_principal=bool(comb.vento_principal)))
        locais_comb = {a.pilar: a.esforcos for a in sc.acoes_da_sapata(edificio, pavimento_id, sapata, comb.esforcos)}
        for pid, nome in ids.items():
            e = locais_comb.get(pid)
            v = (0.0,) * 6 if e is None else (e.N, e.Vx, e.Vy, e.Mx, e.My, e.T)
            acoes.append(dict(case=comb.nome, column=nome, z=h1,
                              **{k: float(x) for k, x in zip(("N", "Hx", "Hy", "Mx", "My", "Mz"), v)}))
    if not casos:
        raise ValueError(f"{sapata.nome}: sem combinação ELU ou característica")
    sigma = getattr(sapata, "tensao_admissivel", None)
    p = dict(schema_version=pj.SCHEMA_VERSION, name=sapata.nome, author="", footing=footing, columns=colunas,
             cases=casos, actions=acoes,
             soil=dict(limit=float(sigma or 0.0), nature="Característica", mode="Admissível",
                       source="Tensão admissível da sapata no modelo do Estructo" if sigma else ""),
             rigid_contact=True,
             materials=dict(fck=float(mat.fck), fyk=float(mat.fyk), gamma_c=1.4, gamma_s=1.15,
                            bar_diameter=float(phi_mm), alpha_e=1.0,
                            column_bar_diameter=None if phi_pilar_mm is None else float(phi_pilar_mm),
                            transverse_reinforcement=True, stirrup_diameter=PHI_ESTRIBO, ancoragem_reduz_phi=True),
             settlement=None, plate=pj.new_plate(), bearing=None, info=pj.new_info(), boring=None, batch=None,
             lever=None)
    if modelo_contato == MODELOS_CONTATO[0]:
        from estructo.modelo import sondagens as sg
        pts = sm.contorno_na_planta(sapata)
        escolhida = sg.da_fundacao(edificio, sapata)
        perto = escolhida or sg.mais_proxima(edificio, (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)))
        p["contact_auto"] = True
        if perto is not None:
            cota = next((pv.cota for pv in edificio.pavimentos if pv.id == pavimento_id), 0.0)
            p["boring"] = _furo_na_planta(sg.para_dicionario(perto[0]), sg.cota_da_boca(perto[0], cota) - cota)
            p["soil"]["settlement_auto"] = True
    elif modelo_contato != MODELOS_CONTATO[1]:
        raise ValueError(f"modelo de contato desconhecido: {modelo_contato}")
    pj.validate(p)
    return p, nomes


def momentos_por_metro(projeto_: dict, analise: dict) -> dict:
    """{"x": kN·m/m, "y": kN·m/m}: o maior momento das seções de flexão (S1 do CEB-70 na isolada) das combinações de
    cálculo, por metro da largura em que as barras se distribuem (barras em x na largura L, em y na largura B). Vazio
    quando o motor não dá as seções (associada, placa)."""
    B, L = projeto_["footing"]["B"], projeto_["footing"]["L"]
    saida = {}
    for r in analise.get("results") or []:
        if r.get("nature") != "De cálculo":
            continue
        for sec in ((r.get("design") or {}).get("secoes") or []):
            eixo = sec.get("eixo")
            if eixo not in ("x", "y") or sec.get("M") is None:
                continue
            m = float(sec["M"]) / (L if eixo == "x" else B)
            saida[eixo] = max(saida.get(eixo, m), m)
    return saida


def camada_externa(projeto_: dict, analise: dict) -> str:
    """D-423 (Eng. Rodrigo, 20/11/2026): por baixo (camada externa, d maior) vai a direção de maior momento por metro,
    como nas pranchas 004 e 006 do escritório; no empate, ou sem as seções do motor, x (o SapataCalc)."""
    m = momentos_por_metro(projeto_, analise)
    if "x" in m and "y" in m and m["y"] > m["x"] * (1 + 1e-9) + 1e-9:
        return "y"
    return "x"


def calcular(edificio, pavimento_id: str, sapata, combinacoes, gama_c: float, gama_reaterro: float,
             phi_mm: float, modelo_contato: str = MODELOS_CONTATO[0],
             phi_pilar_mm: float | None = None, flexao_tqs: tuple[bool, bool] = (False, False)) -> tuple[dict, dict, dict]:
    """(projeto, análise do SapataCalc, nomes) da sapata lançada. D-423: com o maior momento por metro em y, a análise
    é refeita com as barras em y na camada externa (`materials.outer_layer`)."""
    p, nomes = projeto(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro, phi_mm, modelo_contato,
                       phi_pilar_mm=phi_pilar_mm, flexao_tqs=flexao_tqs)
    a = an.analyze(p)
    if camada_externa(p, a) == "y":
        p["materials"]["outer_layer"] = "y"
        pj.validate(p)
        a = an.analyze(p)
    return p, a, nomes


def verificacoes_estruturais(analise: dict) -> list[tuple[str, str, str, bool | None, str, str]]:
    """[(combinação, item, estado, atende, detalhe, fonte)] de todos os itens não geotécnicos (`GEOTECNICAS`) das
    combinações de cálculo; «Não aplicável» fica de fora."""
    saida = []
    for r in analise.get("results") or []:
        if r.get("nature") != "De cálculo":
            continue
        for c in r.get("checks") or []:
            item = c.get("verificacao", "")
            if item.startswith(GEOTECNICAS) or c.get("estado") not in ESTADOS:
                continue
            saida.append((r.get("case"), item, c["estado"], ESTADOS[c["estado"]], c.get("detalhe", ""),
                          c.get("fonte", "")))
        if r.get("error"):
            saida.append((r.get("case"), "Cálculo", "Não verificado", None, str(r["error"]), ""))
    return saida


def envoltoria(projeto_: dict, analise: dict, nomes: dict) -> dict:
    """{"malhas": {chave: Malha}, "faixas": {nome do pilar: FaixaPilar}, "estribos": Estribos | None, "combinacoes":
    {chave: combinação que governa}, "falhas": [texto], "avisos": [texto], "camada_externa": "x" | "y", "exigido":
    {chave: área requerida} (`conferencia_armadura.exigencias_sapata`)} pela regra do `armacao.envoltoria` do
    SapataCalc. Com alguma falha (malha ou faixa sem arranjo numa combinação, malha de estribos que não atende) o
    detalhe é recusado, como no `armacao.motivo_sem_detalhamento` (`do_modelo.dados_da_sapata`)."""
    from estructo.aplicacoes import sapata as sp_ap
    malhas, faixas, governa, falhas = {}, {}, {}, []
    for r in analise.get("results") or []:
        det = r.get("design")
        if not det:
            continue
        for chave, a in (det.get("armaduras") or {}).items():
            if not a.get("n"):
                falhas.append(f"{chave} sem arranjo na combinação {r.get('case')}")
                continue
            if chave not in malhas or (a.get("As") or 0) > (malhas[chave].get("As") or 0):
                malhas[chave] = a
                governa[chave] = r.get("case")
        trans = det.get("transversal") or "y"
        for f in det.get("faixas") or []:
            ar = f.get("arranjo")
            pid = f.get("pilar")
            if ar and ar.get("na_malha"):        # parcela da malha transversal única
                continue
            if not ar or not ar.get("n"):
                falhas.append(f"faixa transversal sob {pid} sem arranjo na combinação {r.get('case')}")
                continue
            if pid not in faixas or (ar.get("As") or 0) > (faixas[pid][0].get("As") or 0):
                faixas[pid] = (ar, trans)
                governa[f"faixa_{pid}"] = r.get("case")

    def _t(v):
        return None if v is None else tuple(float(x) for x in v)
    avisos = []
    trapezoidal = projeto_["footing"]["shape"] == "Trapezoidal"
    for k in [k for k, a in malhas.items() if k.startswith("superior") and trapezoidal and not a.get("trecho")]:
        avisos.append(f"{k}: armadura superior em sapata trapezoidal sem trecho na plataforma não detalhada (faces "
                      "inclinadas; SapataCalc, armacao.detalhar); detalhe à parte")
        del malhas[k]
    saida_m = {k: sp_ap.Malha(float(a["phi"]), int(a["n"]), float(a["s"]), _t(a.get("coordenadas")),
                              _t(a.get("trecho")), _t(a.get("vao"))) for k, a in malhas.items()}
    saida_f = {pid: sp_ap.FaixaPilar(eixo, float(a["phi"]), int(a["n"]), float(a["s"]))
               for pid, (a, eixo) in faixas.items()}
    estribos = None
    if projeto_["materials"].get("transverse_reinforcement"):
        pun, cor = [], []
        for r in analise.get("results") or []:
            det = r.get("design")
            if not det:
                continue
            dem = det.get("demandas_transversais") or dict(puncao=det.get("armadura_puncao") or [],
                                                           cortante=det.get("estribos") or [])
            pun += [a for a in dem["puncao"] if a.get("n")]
            cor += list(dem["cortante"])
        m = st.malha_do_projeto(projeto_, pun, cor) if (pun or cor) else None
        if m and m.get("pares"):
            estribos = sp_ap.Estribos(float(m["phi"]), float(m["s"]),
                                      tuple((x0, y0, x1, y1) for (x0, y0), (x1, y1), _h in m["pares"]))
            if not m.get("ok", True):
                falhas.append(f"malha de estribos NÃO atende a todas as exigências: {m.get('motivo')}")
        elif m and not m.get("pares"):
            falhas.append(f"malha de estribos não detalhada: {m.get('motivo') or 'sem ramos'}")
    # conferência adotada × calculada no editor (22/11/2026): a área exigida por posição vai com o detalhe
    from estructo.aplicacoes import conferencia_armadura as ca
    exigido = {k: v for k, v in ca.exigencias_sapata(analise).items() if k in saida_m or k.startswith("faixa_")}
    return dict(malhas=saida_m, faixas=saida_f, estribos=estribos, combinacoes=governa, falhas=falhas,
                avisos=avisos, camada_externa=(projeto_.get("materials") or {}).get("outer_layer", "x"),
                exigido=exigido)
