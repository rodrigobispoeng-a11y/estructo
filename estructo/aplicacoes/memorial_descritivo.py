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
             ("Sapatas", sum(len(p.sapatas) for p in pavs)), ("Tubulões", sum(len(p.tubuloes) for p in pavs)),
             ("Blocos sobre estacas", sum(len(p.blocos) for p in pavs)),
             ("Muros de arrimo", sum(len(p.muros) for p in pavs)),
             ("Cortinas de estacas", sum(len(p.cortinas) for p in pavs)))
    return [(n, k) for n, k in tipos if k]


def descricao_do_edificio(projeto, edificio, corte=None) -> me.Secao:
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
    corte = corte_da_prancha(projeto, edificio, corte)             # U.15e: o corte da folha de fôrmas
    if corte is not None:
        blocos.append(corte)
    contagem = contagem_de_elementos(edificio)
    if contagem:
        blocos.append(me.Tabela(["Elementos lançados", "Quantidade"], [[n, str(k)] for n, k in contagem]))
    blocos.append(me.Paragrafo("Pé-direito medido até o pavimento de baixo; no pavimento que se repete é também a "
                               "distância entre as repetições."))
    return me.Secao("Descrição do edifício", blocos)


# U.15e (pedido do Eng. Rodrigo de 30/11/2026: «que o desenho dele [seja] idêntico ao que é enviado à prancha»): o corte
# esquemático do memorial é o DXF do corte da folha de fôrmas (`estructo_ui.corte_esquematico.exportar_dxf`, em mm do
# modelo), desenhado no PDF pelo mesmo caminho do PDF da folha. A tela passa o DXF do modelo de hoje; sem ele (só o
# domínio, sem Qt), o corte guardado num documento do edifício, como a folha o mostra.
LEGENDA_CORTE = "Corte esquemático (o mesmo desenho da folha de fôrmas)"


def _corte_guardado(edificio):
    """O DXF do corte esquemático guardado no edifício (o da folha de fôrmas, o primeiro posto em folha) e a escala
    dele na folha; (None, 0) sem corte."""
    from estructo.desenho import planta_folha as plf
    cortes = [d for d in getattr(edificio, "documentos", []) if plf.e_corte(d)]
    if not cortes:
        return None, 0
    escalas = {v.documento_id: v.escala for v in getattr(edificio, "vistas_folha", [])}
    doc = next((d for d in cortes if d.id in escalas), cortes[0])
    return plf.dxf_do_documento(doc), int(escalas.get(doc.id, 0))


def corte_da_prancha(projeto, edificio, dxf=None) -> me.Desenho | None:
    """O corte esquemático do memorial: `dxf` (o da tela, mm do modelo) ou o guardado no edifício. A escala é a do
    corte na folha, se ele já está numa; o menor texto impresso, o dos critérios de pranchas (`texto_minimo_corte`)."""
    from estructo.desenho import planta_folha as plf
    guardado, escala = _corte_guardado(edificio)
    dxf = dxf if dxf is not None else guardado
    if dxf is None:
        return None
    from estructo.desenho.caixa_ezdxf import bbox
    if not bbox.extents(dxf.modelspace(), fast=True).has_data:
        return None
    criterios = getattr(projeto, "criterios_pranchas", None)
    minimo = float(getattr(criterios, "texto_minimo_corte", 2.0) or 2.0)
    return me.Desenho(LEGENDA_CORTE, plf.texto_do_dxf(dxf), escala, minimo)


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
                  + [(c, "pressao" if getattr(c, "por_area", False) else "forca_por_comprimento")
                     for x in p.vigas for c in x.cargas])       # D-1017: carga por área na viga em tf/m²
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
    from estructo.analitico import estabilidade_pre_moldada as e7
    from estructo.fundacoes.radier_estacas import pela_sondagem
    from estructo.modelo import EXPLICACAO_MODELO

    def c(chave):
        return float(_crit(projeto, edificio, chave))
    horizontais = c("analise_acoes_horizontais") >= 0.5
    radier = (f"; {_br(c('portico_radier_estacas_inercia'), 1)}·Eci·Ic no radier com estacas pela sondagem"           # D-2851
              if any(pela_sondagem(laje) for pav in edificio.pavimentos for laje in pav.lajes) else "")
    pre = []                                                                                                     # PRE.7
    if e7.e_pre_moldado(edificio):
        cr = projeto.criterios
        lim = e7.limites_de_deslocamento(edificio, cr)
        pre = [("ELU, peças pré-moldadas (NBR 9062, Anexo A)",
                f"(EI)sec = {_br(e7.redutor_dos_pilares(edificio, cr))}·Eci·Ic nos pilares, {_br(e7.redutor_das_vigas(edificio, cr))}"
                f"·Eci·Ic nas vigas e {_br(c('pre_moldados_inercia_lajes'))}·Eci·Ic nas lajes de painel e de vigota; a linha acima "
                "vale para o que é moldado no local"),
               ("Tipo da edificação (NBR 9062, tabela 7)", e7.tipo_da_edificacao(edificio, cr)),
               (f"ELS, deslocamento horizontal ({'NBR 6118, ' if lim is e7.NBR_6118 else ''}{lim.norma})",
                f"H/{_br(lim.topo, 0)} no topo e Hi/{_br(lim.piso, 0)} entre pisos")]
    return me.Secao("Modelo estrutural e análise", [
        me.Paragrafo(EXPLICACAO_MODELO.get(edificio.modelo_estrutural, edificio.modelo_estrutural)),
        me.ChaveValor([
            ("ELU, não linearidade física (NBR 6118 15.7.3)",
             (f"(EI)sec = {_br(c('inercia_pilares'), 1)}·Eci·Ic nos pilares, {_br(c('inercia_vigas'), 1)}·Eci·Ic "
              f"nas vigas e {_br(c('inercia_lajes'), 1)}·Eci·Ic nas lajes{radier}")),
            *pre,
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
    Os demais seguem o padrão do programa, que cita o item da norma em cada um. RE.2: o edifício novo guarda uma cópia
    de todos os critérios; a cópia com o valor do padrão não é critério alterado (eram ~70 folhas de memorial)."""
    from estructo import criterios as cr
    linhas = []
    vistos = set()
    for s in projeto.criterios:
        if s.chave in vistos or s.chave not in cr.POR_CHAVE or s.chave.startswith("memorial_texto"):
            continue
        ve = cr.valor_efetivo(s.chave, projeto.criterios, edificio.norma, edificio=edificio.id,
                               nomes={edificio.id: edificio.nome})
        d = cr.POR_CHAVE[s.chave]
        if ve.sobrescrita is None or cr.iguais(d, ve.valor, d.padrao):
            continue
        vistos.add(s.chave)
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


def secoes_descritivas(projeto, edificio, estabilidade=None, corte=None) -> list[me.Secao]:
    """Dados de entrada e premissas do memorial, na ordem da referência (adaptada para concreto armado): descrição
    do edifício (com o programa), normas, materiais, processo executivo e controle de qualidade (texto do escritório),
    durabilidade, ações, combinações, modelo estrutural, estabilidade global (`estabilidade`: o relatório da S.11,
    ou None) e critérios. `corte`: o DXF do corte esquemático da tela (U.15e), ou None para o guardado no edifício."""
    from estructo.aplicacoes.memorias import secoes_gerais
    gerais = {s.titulo: s for s in secoes_gerais(projeto, edificio)}
    return [descricao_do_edificio(projeto, edificio, corte), gerais["Normas"], materiais(projeto, edificio),
            *_texto(projeto, edificio, TEXTO_EXECUCAO, "Estrutura de concreto e processo executivo"),
            *_texto(projeto, edificio, TEXTO_CONTROLE, "Controle de qualidade"),
            gerais["Durabilidade e cobrimentos"], acoes(projeto, edificio), gerais["Coeficientes e combinações"],
            modelo_estrutural(projeto, edificio), estabilidade_global(estabilidade),
            criterios_de_projeto(projeto, edificio)]
