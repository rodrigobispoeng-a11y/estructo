"""M.2 (U.15c, 28/11/2026): parte descritiva do memorial de cálculo do edifício.

A ordem das seções segue a referência que o Eng. Rodrigo mandou em 28/11/2026, um memorial de pré-moldados adaptado
para concreto armado («pode adaptar para concreto armado»). A cópia está em `privado/REF-MEMORIAL/`, fora do
repositório. Daquela referência vem só a estrutura das seções; nenhum texto foi copiado. Tudo o que entra aqui sai do
modelo e dos critérios efetivos do projeto. Os textos próprios do escritório (introdução, processo executivo, controle
de qualidade) são critérios de emissão do tipo texto: uma seção sem texto não aparece. O memorial não inventa a
prática do escritório.

Sem Qt. Valores na unidade da tela (tf no perfil TQS); o cálculo fica em kN.
"""
from __future__ import annotations

from estructo import memoria as me

# critérios de texto do escritório (estructo.criterios.catalogo.emissao), na ordem da referência
TEXTO_INTRODUCAO = "memorial_texto_introducao"
TEXTO_EXECUCAO = "memorial_texto_execucao"
TEXTO_CONTROLE = "memorial_texto_controle"

ES_MPA = 210000.0          # NBR 6118 8.3.5: módulo de elasticidade do aço, na falta de ensaio
FYK = {"CA-25": 250.0, "CA-50": 500.0, "CA-60": 600.0}   # NBR 7480 (MPa)


def _br(v: float, casas: int = 2) -> str:
    from estructo.unidades import formatar_numero
    t = formatar_numero(float(v), casas)
    return t[1:] if t.startswith("-") and set(t[1:]) <= set("0,.") else t


def _crit(projeto, edificio, chave):
    from estructo import criterios as cr
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor


def _texto_do_escritorio(projeto, edificio, chave) -> str:
    try:
        return str(_crit(projeto, edificio, chave) or "").strip()
    except KeyError:
        return ""


def contagem_de_elementos(edificio) -> list[tuple[str, int]]:
    """Elementos lançados no modelo, por tipo, contados uma vez por planta (a repetição do tipo não multiplica)."""
    pavs = edificio.pavimentos
    tipos = (("Pilares", len(edificio.pilares)), ("Vigas", sum(len(p.vigas) for p in pavs)),
             ("Lajes", sum(len(p.lajes) for p in pavs)), ("Escadas", sum(len(p.escadas) for p in pavs)),
             ("Sapatas", sum(len(p.sapatas) for p in pavs)), ("Blocos sobre estacas", sum(len(p.blocos) for p in pavs)),
             ("Muros de arrimo", sum(len(p.muros) for p in pavs)),
             ("Cortinas de estacas", sum(len(p.cortinas) for p in pavs)))
    return [(n, k) for n, k in tipos if k]


def descricao_do_edificio(projeto, edificio) -> me.Secao:
    """Pavimentos de cima para baixo, como no corte esquemático do TQS: cota, pé-direito (até o de baixo) e
    repetições. Altura total = cota da ocorrência mais alta − cota da mais baixa (`Edificio.instancias`)."""
    from estructo.modelo import DESCRICAO_MODELO
    inst = edificio.instancias()
    altura = (inst[-1].cota - inst[0].cota) if inst else 0.0
    obra = projeto.obra
    local = "/".join(x for x in (obra.cidade, obra.uf) if x)
    pares = [("Edifício", edificio.nome), ("Uso", edificio.uso or me.NAO_INFORMADO),
             ("Endereço", ", ".join(x for x in (obra.endereco, local) if x) or me.NAO_INFORMADO),
             ("Número de pavimentos", f"{len(inst)} (contando as repetições)"),
             ("Altura total", f"{_br(altura)} m (da cota mais baixa à mais alta)"),
             ("Fundação", edificio.fundacao), ("Modelo estrutural", DESCRICAO_MODELO.get(edificio.modelo_estrutural,
                                                                                         edificio.modelo_estrutural)),
             ("Programa", _programa())]          # níveis do memorial (28/11/2026): era uma seção à parte
    if len(edificio.corpos) > 1:
        pares.append(("Corpos separados por junta", str(len(edificio.corpos))))
    linhas = [[p.nome, p.tipo, str(p.repeticoes), _br(p.cota), _br(p.pe_direito)]
              for p in sorted(edificio.pavimentos, key=lambda p: p.cota, reverse=True)]
    blocos = [me.ChaveValor(pares),
              me.Tabela(["Pavimento", "Tipo", "Repetições", "Cota (m)", "Pé-direito (m)"], linhas)]
    corte = corte_esquematico(edificio)
    if corte is not None:
        blocos.append(corte)
    contagem = contagem_de_elementos(edificio)
    if contagem:
        blocos.append(me.Tabela(["Elementos lançados", "Quantidade"], [[n, str(k)] for n, k in contagem]))
    blocos.append(me.Paragrafo("Pé-direito medido até o pavimento de baixo; no pavimento que se repete é também a "
                               "distância entre as repetições."))
    return me.Secao("Descrição do edifício", blocos)


# U.15e (29/11/2026): corte esquemático como figura do memorial, no traçado do corte dos Dados do edifício
# (`estructo_ui/corte_esquematico.py`, modelo do Eng. Rodrigo e corte do TQS), em metros: três vãos com quatro pilares
# de 0,50 m, laje de 0,40 m, o ático, o barrilete, a casa de máquinas e o reservatório reduzidos ao vão central; a
# fundação sob a base pelo tipo do edifício. É um esquema dos dados: as cotas são as do modelo, a largura não é a real.
CORTE_PILARES = {"normal": ((0.0, 0.5), (4.5, 5.0), (13.0, 13.5), (17.5, 18.0)),
                 "reduzido": ((4.5, 5.0), (13.0, 13.5))}
CORTE_LAJE = 0.40              # m, espessura desenhada da laje
CORTE_BASE = 1.0               # m, base desenhada sem o pavimento Fundação (a do corte da tela)
CORTE_TEXTO_MM = 1.55          # mm por caractere a 8 pt (estimativa da largura do texto, para a caixa da figura)
CORTE_FAIXA_MIN_MM = 4.5       # faixa mais baixa que isto: só a 1ª e a última repetição de cada pavimento têm texto
CORTE_TEXTO_MIN_MM = 3.0       # distância mínima no papel entre os textos de dois níveis (8 pt ≈ 2,8 mm)
CORTE_REDUZIDOS =("Ático", "Barrilete", "Reservatório", "Casa de Máquinas")


def _forma_do_corte(k: int, tipo: str) -> str:
    if k == 0 and tipo == "Fundação":
        return "fundacao"
    return "reduzido" if tipo in CORTE_REDUZIDOS else "normal"


def _pecas_da_fundacao(tipo: str, y: float) -> list[list[tuple[float, float]]]:
    """Sob a base (cota `y`): sapata com rodapé e faces inclinadas até o colarinho, bloco com duas estacas ou o
    radier, nos eixos dos quatro pilares; «Não definido» não desenha (como `estructo_ui.corte_esquematico._fundacao`)."""
    eixos = [(a + b) / 2 for a, b in CORTE_PILARES["normal"]]
    if tipo == "Radier":
        return [[(0.0, y), (18.0, y), (18.0, y - 0.4), (0.0, y - 0.4)]]
    pecas = []
    for cx in eixos:
        if tipo == "Sapatas":
            m, c = 1.6, 0.30
            pecas.append([(cx - c, y), (cx + c, y), (cx + m, y - 0.4), (cx + m, y - 0.6), (cx - m, y - 0.6),
                          (cx - m, y - 0.4)])
        elif tipo == "Blocos sobre estacas":
            m = 1.1
            pecas.append([(cx - m, y), (cx + m, y), (cx + m, y - 0.6), (cx - m, y - 0.6)])
            for dx in (-0.6, 0.6):
                pecas.append([(cx + dx - 0.2, y - 0.6), (cx + dx + 0.2, y - 0.6), (cx + dx + 0.2, y - 2.1),
                              (cx + dx - 0.2, y - 2.1)])
    return pecas


def corte_esquematico(edificio) -> me.Figura | None:
    """O corte esquemático das ocorrências (`Edificio.instancias`, de baixo para cima): a laje de cada uma na cota dela,
    os pilares entre ela e a de baixo, à esquerda o nome, à direita o nível e, no vão central, o pé-direito (até o
    pavimento de baixo). Com faixa mais baixa que `CORTE_FAIXA_MIN_MM` no papel, só a primeira e a última repetição de
    cada pavimento levam texto. None sem pavimento."""
    inst = edificio.instancias()
    if not inst:
        return None
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    repet = {p.id: max(p.repeticoes if isinstance(p.repeticoes, int) else 1, 1) for p in edificio.pavimentos}
    formas = [_forma_do_corte(k, tipos.get(i.pavimento_id, "Tipo")) for k, i in enumerate(inst)]
    poligonos, linhas, textos = [], [], []
    if formas[0] == "fundacao":
        base = inst[0].cota
    else:
        base = inst[0].cota - CORTE_LAJE - CORTE_BASE
        for a, b in CORTE_PILARES["normal"]:
            linhas += [(a, base, a, inst[0].cota - CORTE_LAJE), (b, base, b, inst[0].cota - CORTE_LAJE)]
    linhas.append((0.0, base, 18.0, base))                      # a base, no alinhamento dos pavimentos
    poligonos += _pecas_da_fundacao(edificio.fundacao, base)
    for k, (i, forma) in enumerate(zip(inst, formas)):
        if forma == "fundacao":
            continue
        pil = CORTE_PILARES[forma]
        x0, x1 = pil[0][0], pil[-1][1]
        poligonos.append([(x0, i.cota - CORTE_LAJE), (x1, i.cota - CORTE_LAJE), (x1, i.cota), (x0, i.cota)])
        if k > 0:
            for a, b in pil:
                linhas += [(a, inst[k - 1].cota, a, i.cota - CORTE_LAJE), (b, inst[k - 1].cota, b, i.cota - CORTE_LAJE)]
    topo = inst[-1].cota
    fundo = min(base - 2.1, min(y for p in poligonos for _x, y in p))
    altura_m = topo - fundo
    n_nome = max(len(i.nome) for i in inst)
    n_nivel = max(len(_nivel(i.cota)) for i in inst)
    largura_mm = min(180.0, max(90.0, 6.0 * len(inst))) if altura_m > 18.0 else 140.0
    escala = largura_mm / max(altura_m, 18.0)
    for _ in range(6):                  # a caixa com os textos fora do desenho muda a escala: ponto fixo
        esq = (n_nome * CORTE_TEXTO_MM + 2.0) / escala
        dir_ = (n_nivel * CORTE_TEXTO_MM + 2.0) / escala + 0.5
        escala = largura_mm / max(altura_m, 18.0 + esq + dir_)
    # a faixa da fundação (até o térreo, em geral 1 m) não conta: ali o texto só se afasta (CORTE_TEXTO_MIN_MM)
    faixas = [i.cota - inst[k - 1].cota for k, i in enumerate(inst) if k > 0 and formas[k - 1] != "fundacao"]
    todos = not faixas or min(faixas) * escala >= CORTE_FAIXA_MIN_MM
    quais = [k for k, i in enumerate(inst)
             if todos or k in (0, len(inst) - 1) or i.indice in (1, repet.get(i.pavimento_id, 1))]
    marcados: list[int] = []            # de baixo para cima, sem dois textos a menos de CORTE_TEXTO_MIN_MM; o topo fica
    for k in quais:
        if marcados and (inst[k].cota - inst[marcados[-1]].cota) * escala < CORTE_TEXTO_MIN_MM:
            if k != len(inst) - 1:
                continue
            marcados.pop()
        marcados.append(k)
    x_esq = min(0.0, min(x for p in poligonos for x, _y in p)) - 0.5      # fora das sapatas e dos blocos
    x_dir = max(18.0, max(x for p in poligonos for x, _y in p)) + 0.5
    for k in marcados:
        i = inst[k]
        textos.append((x_esq, i.cota, i.nome, "esquerda"))
        textos.append((x_dir, i.cota, _nivel(i.cota), "direita"))
        if todos and k > 0 and (i.cota - inst[k - 1].cota) * escala >= CORTE_FAIXA_MIN_MM:
            # o pé-direito no vão central só onde a faixa é larga (todos estão na tabela dos pavimentos)
            textos.append((6.0, (inst[k - 1].cota + i.cota) / 2, f"h = {_br(i.cota - inst[k - 1].cota)} m", "direita"))
    extensao = [(x_esq + 0.5 - esq, fundo), (x_dir - 0.5 + dir_, topo)]
    return me.Figura(f"Corte esquemático: {len(inst)} pavimentos, níveis e pé-direito em m (esquema; a largura não é "
                     f"a real)", poligonos, [], linhas, textos, largura_mm, extensao)


def _nivel(cota: float) -> str:
    return ("+" if cota > 1e-9 else "") + _br(cota)


def _programa() -> str:
    from estructo import versao
    return f"Estructo, versão {versao.atual().numero}"


def materiais(projeto, edificio) -> me.Secao:
    """fck por grupo e por planta que difere, com Eci e Ecs pela NBR 6118 8.2.8 (αE = 1,0, granito ou gnaisse, o
    agregado padrão do programa), e o aço pela NBR 7480 com Es da 8.3.5."""
    from estructo.aplicacoes.memorias import secoes_gerais
    from estructo.normas import materiais_6118 as m6
    base = next(s for s in secoes_gerais(projeto, edificio) if s.titulo == "Materiais")
    # uma tabela só (níveis do memorial, 28/11/2026): o fck de cada grupo com o Eci e o Ecs da classe
    fck, resto = base.blocos[0], base.blocos[1:]
    modulos = []
    for elementos, texto in fck.linhas:
        f = float(texto.replace(",", "."))
        modulos.append([elementos, texto, _br(m6.eci(f) / 1000.0, 1), _br(m6.ecs(f) / 1000.0, 1)])
    aco = [[n, _br(fyk, 0), _br(fyk / float(_crit(projeto, edificio, "gama_s")), 1), _br(ES_MPA / 1000.0, 0)]
           for n, fyk in FYK.items() if n != "CA-25"]
    return me.Secao("Materiais", [
        me.Tabela(["Elementos", "fck (MPa)", "Eci (GPa)", "Ecs (GPa)"], modulos), *resto,
        me.Formulas([("Eci = αE · 5600 · √fck (fck ≤ 50 MPa), com αE = 1,0 (granito ou gnaisse)", "NBR 6118 8.2.8"),
                     ("Ecs = αi · Eci, com αi = 0,8 + 0,2 · fck/80 ≤ 1,0", "NBR 6118 8.2.8")]),
        me.Tabela(["Aço", "fyk (MPa)", "fyd (MPa)", "Es (GPa)"], aco),
        me.Paragrafo("Aço das armaduras passivas pela NBR 7480; Es pela NBR 6118 8.3.5.")])


def _cargas_por_pavimento(edificio) -> list[list[str]]:
    """Cargas lançadas além do peso próprio, agrupadas por (pavimento, caso, descrição, valor): por área nas lajes e
    escadas (tf/m²), lineares nas lajes e nas vigas (tf/m). Os valores seguem a unidade da tela."""
    from estructo.modelo.casos_carga import caso_da_carga
    from estructo.unidades import formatar_grandeza, unidade_de_apresentacao
    grupos: dict[tuple, int] = {}
    for p in sorted(edificio.pavimentos, key=lambda p: p.cota, reverse=True):
        fontes = ([(c, "pressao") for x in (*p.lajes, *p.escadas) for c in x.cargas]
                  + [(c, "forca_por_comprimento") for x in p.lajes for c in x.cargas_lineares]
                  + [(c, "forca_por_comprimento") for x in p.vigas for c in x.cargas])
        for c, g in fontes:
            chave = (p.nome, caso_da_carga(edificio, c).nome, c.descricao or me.NAO_INFORMADO,
                     formatar_grandeza(c.valor, g, 2), unidade_de_apresentacao(g))
            grupos[chave] = grupos.get(chave, 0) + 1
    return [[pav, caso, desc, f"{valor} {un}", str(n)] for (pav, caso, desc, valor, un), n in grupos.items()]


def acoes(projeto, edificio) -> me.Secao:
    from estructo.unidades import formatar_grandeza
    gama = float(_crit(projeto, edificio, "peso_especifico_concreto_armado"))
    blocos: list = [me.Paragrafo("Ações verticais permanentes: peso próprio dos elementos com o peso específico do "
                                 f"concreto armado de {formatar_grandeza(gama, 'peso_especifico', 2, True)}, mais "
                                 "as cargas lançadas no modelo. Ações variáveis pela NBR 6120:2019, conforme o uso "
                                 "de cada ambiente.")]
    linhas = _cargas_por_pavimento(edificio)
    if linhas:
        blocos.append(me.Tabela(["Pavimento", "Caso", "Descrição", "Valor", "Lançamentos"], linhas))
    else:
        blocos.append(me.Aviso("Nenhuma carga lançada além do peso próprio."))
    v = edificio.vento
    if v.informado:
        import math
        angulos = ", ".join(f"{_br(math.degrees(c.angulo), 0)}°" for c in v.casos)
        blocos.append(me.ChaveValor([
            ("Vento: velocidade básica V0", f"{_br(v.v0, 1)} m/s" + (f" ({v.origem_v0})" if v.origem_v0 else "")),
            ("Fator topográfico S1", _br(v.s1)),
            ("Rugosidade e classe (S2)", f"categoria {v.categoria}, classe {v.classe}"),
            ("Fator estatístico S3", _br(v.s3)),
            ("Casos de vento", f"{len(v.casos)} ({angulos}), excentricidade de {_br(v.excentricidade, 1)} %"),
            ("Norma", "NBR 6123:2023")]))
    else:
        blocos.append(me.Aviso("Vento não informado no edifício (V0 = 0): ação do vento não considerada."))
    if any(p.muros or p.cortinas for p in edificio.pavimentos):
        import math
        e = edificio.empuxo
        blocos.append(me.ChaveValor([
            ("Empuxo de terra: método", e.metodo),
            ("Peso específico do solo γ", formatar_grandeza(e.gama, "peso_especifico", 2, True)),
            ("Ângulo de atrito φ'", f"{_br(math.degrees(e.phi), 1)}°"),
            ("Coesão c'", formatar_grandeza(e.coesao, "pressao", 2, True)),
            ("Sobrecarga no aterro q", formatar_grandeza(e.sobrecarga, "pressao", 2, True)),
            ("Nível d'água", "sem água" if e.nivel_agua is None else f"cota {_br(e.nivel_agua)} m")]))
    return me.Secao("Ações", blocos)


def modelo_estrutural(projeto, edificio) -> me.Secao:
    """Modelo de análise e critérios globais: não linearidade física aproximada (NBR 6118 15.7.3, redução de rigidez
    dos critérios), estabilidade global pelo γz (15.5.3), ELS pela flecha limite (13.3)."""
    from estructo.modelo import EXPLICACAO_MODELO

    def c(chave):
        return float(_crit(projeto, edificio, chave))
    horizontais = c("analise_acoes_horizontais") >= 0.5
    return me.Secao("Modelo estrutural e análise", [
        me.Paragrafo(EXPLICACAO_MODELO.get(edificio.modelo_estrutural, edificio.modelo_estrutural)),
        me.ChaveValor([
            ("ELU, não linearidade física (NBR 6118 15.7.3)",
             (f"(EI)sec = {_br(c('inercia_pilares'), 1)}·Eci·Ic nos pilares, {_br(c('inercia_vigas'), 1)}·Eci·Ic "
              f"nas vigas e {_br(c('inercia_lajes'), 1)}·Eci·Ic nas lajes")),
            ("ELU, não linearidade geométrica (NBR 6118 15.5.3)",
             f"γz; estrutura de nós fixos quando γz ≤ {_br(c('gama_z_nos_fixos'))}"),
            ("Ações horizontais no processamento", "vento e desaprumo" if horizontais else "desligadas"),
            ("ELS, flecha limite (NBR 6118 13.3)", f"vão / {_br(c('flecha_denominador'), 0)}"),
            ("Fundações", edificio.fundacao)])])


def _gz(v) -> str:
    return "—" if v is None else _br(v, 3)


def estabilidade_global(relatorio) -> me.Secao:
    """M.2b: estabilidade global pelo relatório da frente S.11 (`analitico.estabilidade.do_edificio`): γz e α de cada
    caso de vento (NBR 6118 15.5.2 e 15.5.3), o maior γz e o maior FAVt das combinações de ELU, e a classificação
    da estrutura pelo limite de nós fixos dos critérios. Sem o relatório (não calculado nesta sessão), a seção diz
    isso e manda calcular: o memorial não inventa o valor."""
    if relatorio is None:
        return me.Secao("Estabilidade global", [me.Aviso(
            "Estabilidade global não calculada nesta sessão: abra «Estabilidade global» (γz, FAVt e α) e emita o "
            "memorial de novo para os valores entrarem aqui.")])
    r = relatorio
    linhas = [[ln.caso, _br(ln.angulo, 0), _gz(ln.gama_z),
               "—" if ln.alfa is None else _br(ln.alfa.valor, 3), "—" if ln.alfa is None else _br(ln.alfa.alfa1, 2)]
              for ln in r.casos]
    favt = [c for c in r.combinacoes if c.favt is not None]
    pior_favt = max(favt, key=lambda c: c.favt, default=None)
    pares = [("Limite de nós fixos (critério)", f"γz ≤ {_br(r.limite_nos_fixos)}")]
    if r.maior_gama_z is not None and r.maior_gama_z[1] is not None:
        comb, gz = r.maior_gama_z
        fixos = gz <= r.limite_nos_fixos
        pares += [("Maior γz das combinações de ELU", f"{_gz(gz)} ({comb})"),
                  ("Classificação", "estrutura de nós fixos: efeitos globais de 2ª ordem desprezados (15.4.2)"
                   if fixos else "estrutura de nós móveis: efeitos globais de 2ª ordem considerados (15.7.2)")]
    if pior_favt is not None:
        pares.append(("Maior FAVt", f"{_gz(pior_favt.favt)} ({pior_favt.combinacao}, {pior_favt.caso_vento})"))
    pares.append(("Ações horizontais no dimensionamento", "sim" if r.no_dimensionamento else
                  "não (critério desligado; o relatório é indicador)"))
    blocos: list = [me.ChaveValor(pares)]
    if linhas:
        blocos.append(me.Tabela(["Caso de vento", "Ângulo (°)", "γz", "α", "α1"], linhas))
    blocos.append(me.Formulas([("γz = 1 / (1 − ΔMtot,d / M1,tot,d)", "NBR 6118 15.5.3"),
                               ("α = Htot · √(Nk / (Ecs·Ic)) ≤ α1", "NBR 6118 15.5.2")]))
    return me.Secao("Estabilidade global", blocos)


def criterios_de_projeto(projeto, edificio) -> me.Secao:
    """Os critérios que o projeto mudou em relação ao padrão do programa (escritório e este edifício), com a origem.
    Os demais seguem o padrão do programa, que cita o item da norma em cada um."""
    from estructo import criterios as cr
    linhas = []
    vistos = set()
    for s in projeto.criterios:
        if s.chave in vistos or s.chave not in cr.POR_CHAVE or s.chave.startswith("memorial_texto"):
            continue
        ve = cr.valor_efetivo(s.chave, projeto.criterios, edificio.norma, edificio=edificio.id)
        if ve.sobrescrita is None:
            continue
        vistos.add(s.chave)
        d = cr.POR_CHAVE[s.chave]
        v = ve.valor
        texto = (_br(v, 3).rstrip("0").rstrip(",") if isinstance(v, float)
                 else "; ".join(map(str, v)) if isinstance(v, tuple) else str(v))
        linhas.append([d.rotulo, texto, ve.origem])
    blocos: list = [me.Paragrafo("Os critérios não listados seguem o padrão do programa, que cita o item da norma "
                                 "em cada um.")]
    if linhas:
        blocos.insert(0, me.Tabela(["Critério alterado", "Valor", "Origem"], linhas))
    else:
        blocos.insert(0, me.Paragrafo("Nenhum critério alterado em relação ao padrão do programa."))
    return me.Secao("Critérios de projeto", blocos)


def _texto(projeto, edificio, chave, titulo) -> list[me.Secao]:
    t = _texto_do_escritorio(projeto, edificio, chave)
    return [me.Secao(titulo, [me.Paragrafo(p.strip()) for p in t.split("\n") if p.strip()])] if t else []


def introducao(projeto, edificio) -> str:
    """O primeiro parágrafo do memorial: o texto do escritório, se houver; senão um parágrafo gerado do modelo."""
    t = _texto_do_escritorio(projeto, edificio, TEXTO_INTRODUCAO)
    if t:
        return t
    obra = getattr(projeto.obra, "nome", "") or ""
    da_obra = f" (obra {obra})" if obra and obra.strip() != edificio.nome.strip() else ""
    return (f"Este memorial apresenta os critérios, as hipóteses e a memória de cálculo da estrutura em concreto "
            f"armado de {edificio.nome}{da_obra}. O cálculo segue a {edificio.norma} e as normas listadas adiante.")


def secoes_descritivas(projeto, edificio, estabilidade=None) -> list[me.Secao]:
    """Dados de entrada e premissas do memorial, na ordem da referência (adaptada para concreto armado): descrição
    do edifício (com o programa), normas, materiais, processo executivo e controle de qualidade (texto do escritório),
    durabilidade, ações, combinações, modelo estrutural, estabilidade global (`estabilidade`: o relatório da S.11,
    ou None) e critérios."""
    from estructo.aplicacoes.memorias import secoes_gerais
    gerais = {s.titulo: s for s in secoes_gerais(projeto, edificio)}
    return [descricao_do_edificio(projeto, edificio), gerais["Normas"], materiais(projeto, edificio),
            *_texto(projeto, edificio, TEXTO_EXECUCAO, "Estrutura de concreto e processo executivo"),
            *_texto(projeto, edificio, TEXTO_CONTROLE, "Controle de qualidade"),
            gerais["Durabilidade e cobrimentos"], acoes(projeto, edificio), gerais["Coeficientes e combinações"],
            modelo_estrutural(projeto, edificio), estabilidade_global(estabilidade),
            criterios_de_projeto(projeto, edificio)]
