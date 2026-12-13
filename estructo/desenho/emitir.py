"""P.7l (DOC-19, DOC-23, D-264): Emitir — as folhas escolhidas (fôrmas e armaduras) nos formatos escolhidos, DXF e PDF,
numa pasta; cada folha emitida ganha a revisão (P.7g), a não ser que o usuário peça para emitir sem gerar revisão
(opção desligada por padrão, com aviso). Sem Qt.

- Folha com vistas (armação, detalhes): `saida_folha.exportar_dxf` e `exportar_pdf` (P.7f).
- Folha de fôrmas, locação ou cargas sem vistas: a planta do pavimento da folha em DXF, pelo gravador da P.7l1
  (`gravar_planta(pavimento_id, caminho)`, que a tela fornece, porque os traços saem da vista da planta; devolve o N da
  escala 1:N da vista). O PDF (P.7l2) é a folha com moldura e carimbo e essa planta num bloco na escala da vista
  (`saida_folha.exportar_pdf_planta`), ou reduzida se os critérios permitem e ela não cabe.
- A folha é emitida (revisão nova, P.7g) antes de gravar, para o carimbo e o nome do arquivo já levarem a revisão
  desta emissão: `<código da folha>_<título>_<revisão>.<ext>`. Se nada for gravado, a folha fica como estava.

A emissão trabalha numa cópia da lista de folhas; quem chama grava a lista nova pelo comando da lista de emissão.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from estructo.modelo import emissao as em

FORMATOS = ("dxf", "pdf")
CONTEUDOS_DE_PLANTA = ("Formas", "Locação", "Cargas")
AVISO_SEM_REVISAO = ("Emitir sem gerar revisão: os arquivos saem com a revisão atual e a lista de emissão não "
                     "registra esta emissão. Use só para reimpressão de folhas que não mudaram.")


@dataclass
class ResultadoEmissao:
    folhas: list                                         # a lista de folhas depois da emissão (cópia)
    arquivos: list = field(default_factory=list)        # caminhos gravados
    avisos: list = field(default_factory=list)
    emitidas: list = field(default_factory=list)        # ids das folhas que ganharam revisão
    pasta: str = ""                                      # P.7p: onde os arquivos foram gravados


def _limpo(texto: str) -> str:
    return re.sub(r"[^\w\-]+", "_", str(texto or ""), flags=re.UNICODE).strip("_") or "folha"


def e_de_planta(edificio, folha) -> bool:
    """Folha de fôrmas, locação ou cargas sem vistas: sai a planta do pavimento (P.7l1). O memorial não é planta."""
    com_vista = any(v.folha_id == folha.id for v in edificio.vistas_folha)
    return folha.conteudo in CONTEUDOS_DE_PLANTA and not com_vista


def nome_do_arquivo(projeto, edificio, folha, formato: str, criterios=None) -> str:
    """`<código>_<título>_<revisão>.<ext>`; a folha nunca emitida (sem revisão) sai como «R--». Com o código na
    nomenclatura do escritório, que já termina na revisão (…-R00), o nome do arquivo é o próprio código (07/12/2026,
    modelo 000-MODELO-NOMENCLATURA DE ARQUIVOS_R00)."""
    import re
    from estructo.desenho import carimbo as cb
    codigo = cb.dados_do_carimbo(projeto, edificio, folha, criterios)["codigo"]
    if re.search(r"-R\d{2,}$", codigo):
        return f"{_limpo(codigo)}.{formato}"
    revisao = folha.rotulo_revisao if folha.revisao >= 0 else "R--"
    return f"{_limpo(codigo)}_{_limpo(folha.titulo)}_{revisao}.{formato}"


def pasta_da_emissao(pasta, data: str):
    """P.7p: «Emissão aaaa-mm-dd» dentro de `pasta`; a segunda do mesmo dia, «… (2)», e assim por diante."""
    from pathlib import Path
    d, m, a = (data.split("/") + ["", "", ""])[:3]
    base = f"Emissão {a}-{m}-{d}" if a and m and d else "Emissão"
    alvo, n = Path(pasta) / base, 2
    while alvo.exists():
        alvo, n = Path(pasta) / f"{base} ({n})", n + 1
    return alvo


def plantas_de_lajes_rapidas_na_folha(edificio, folha_id: str) -> list[str]:
    """PG.34: os nomes das plantas de lajes da folha que saíram do processamento global sem o arranjo fino dos
    textos (a emissão avisa)."""
    from estructo.aplicacoes import laje_desenho as ld
    docs = {d.id: d for d in edificio.documentos}
    nomes = []
    for v in edificio.vistas_folha:
        d = docs.get(v.documento_id)
        if v.folha_id == folha_id and d is not None and ld.tem_textos_rapidos(d) and d.nome not in nomes:
            nomes.append(d.nome)
    return nomes


def emitir(projeto, edificio, folha_ids, pasta, data: str, formatos=FORMATOS, sem_revisao: bool = False,
           criterios=None, gravar_planta=None, subpasta: bool = False, processamentos=None,
           aviso=None, processos: int = 1) -> ResultadoEmissao:
    """Grava os arquivos das folhas `folha_ids` em `pasta` e devolve a lista de folhas com as revisões novas. Com
    `subpasta` (P.7p), o pacote DXF + PDF vai para uma pasta própria da emissão (`pasta_da_emissao`).
    `processamentos` (M.1): os resultados do último processamento global que o memorial usa ({"pilares": …}).
    `aviso(feitos, total, texto)` (04/12/2026, janela de andamento): chamado antes de cada folha. `processos` (PG.55,
    item 10b do 3º ranking de desempenho): com mais de um, o DXF e o PDF das folhas com vistas e o PDF das plantas saem
    em processos de trabalho (o DXF da planta, que vem da tela, continua aqui); os mesmos arquivos e avisos, na mesma
    ordem."""
    import tempfile
    from pathlib import Path

    formatos = [f for f in formatos if f in FORMATOS]
    folhas = copy.deepcopy(edificio.folhas)
    resultado = ResultadoEmissao(folhas)
    if not formatos:
        resultado.avisos.append("Escolha ao menos um formato (DXF ou PDF).")
        return resultado
    if getattr(edificio, "variante_de", ""):              # pedido de 21/11/2026: só o principal emite
        from estructo.modelo.variantes import AVISO_EMISSAO
        resultado.avisos.append(f"{edificio.nome}: {AVISO_EMISSAO}")
        return resultado
    pasta = pasta_da_emissao(pasta, data) if subpasta else Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    resultado.pasta = str(pasta)
    if sem_revisao:
        resultado.avisos.append(AVISO_SEM_REVISAO)
    escolhidas = [f for f in folhas if f.id in folha_ids]
    feitas = 0
    # cada folha: [k, f, alvo, avisos de antes, eventos de antes, trabalho, gravou (memorial)]; o trabalho é (função,
    # argumentos), feito aqui ou num processo, e vira a lista de eventos [("arquivo" | "aviso", texto), ...]; a
    # montagem final segue a ordem das folhas (a mesma ordem de arquivos, avisos e emitidas de antes)
    pendentes = []
    com_perspectiva = None
    with tempfile.TemporaryDirectory() as tmp:
        for k, f in enumerate(folhas):
            if f.id not in folha_ids:
                continue
            if aviso is not None:
                aviso(feitas, len(escolhidas), f"Folha {feitas + 1} de {len(escolhidas)}: {f.titulo}")
            feitas += 1
            alvo = copy.deepcopy(f)
            if not sem_revisao and alvo.status != em.EMITIDA:
                em.emitir(alvo, data)
            if em.e_memorial(alvo):
                parcial = ResultadoEmissao([])
                gravou = _emitir_memorial(projeto, edificio, alvo, pasta, formatos, criterios, parcial, processamentos)
                pendentes.append([k, f, alvo, parcial.avisos, [("arquivo", a) for a in parcial.arquivos], None,
                                  gravou])
                continue
            planta = e_de_planta(edificio, alvo)
            if not planta and not any(v.folha_id == f.id for v in edificio.vistas_folha):
                pendentes.append([k, f, alvo, [f"{f.titulo}: folha vazia; puxe os detalhes antes de emitir."], [],
                                  None, False])
                continue
            avisos: list = []
            if not planta:                                   # pedido de 25/11/2026: conflito trava a emissão
                from estructo.desenho import folha as fl
                conflitos = fl.conflitos_da_folha(edificio, f, criterios)
                if conflitos:
                    pendentes.append([k, f, alvo, [f"{f.titulo}: emissão travada até resolver: " + " ".join(conflitos)],
                                      [], None, False])
                    continue
                from estructo.tqs.forma_importada import detalhes_alterados_nas_folhas
                alterados = detalhes_alterados_nas_folhas(edificio, [f.id])
                if alterados:                                # T.9 (R15): a tela confirma antes; aqui fica o aviso
                    avisos.append(f"{f.titulo}: armadura importada do TQS com a fôrma alterada depois da "
                                  "importação: " + ", ".join(d.nome for d in alterados) + ".")
                rapidas = plantas_de_lajes_rapidas_na_folha(edificio, f.id)
                if rapidas:                                  # PG.34: avisa, não trava
                    avisos.append(f"{f.titulo}: textos das lajes sem otimizar ({', '.join(rapidas)}); a tela "
                                  "otimiza antes de emitir (ou otimizar_textos_lajes).")
            if planta:
                antes, trabalho = _planta_aqui(projeto, edificio, alvo, pasta, formatos, criterios, gravar_planta,
                                               Path(tmp) / f"planta-{k}.dxf")
            else:
                antes = []
                # as perspectivas ficam aqui: o render delas (ray tracing, da tela) e as imagens já prontas são deste
                # processo; no Windows o processo de trabalho nasce sem eles (spawn) e renderizaria de novo
                if com_perspectiva is None:
                    com_perspectiva = _folhas_com_perspectiva(edificio)
                funcao = _gravar_folha_aqui if f.id in com_perspectiva else _gravar_folha
                trabalho = (funcao, (alvo, [(fm, str(pasta / nome_do_arquivo(projeto, edificio, alvo, fm,
                                                                               criterios)))
                                            for fm in formatos]))
            pendentes.append([k, f, alvo, avisos, antes, trabalho, None])
        _fazer_trabalhos(projeto, edificio, criterios, pendentes, processos, aviso)
    for k, f, alvo, avisos, antes, eventos, forcado in pendentes:
        resultado.avisos += avisos
        gravou = bool(forcado)
        for tipo, texto in list(antes) + list(eventos):
            if tipo == "arquivo":
                resultado.arquivos.append(texto)
                gravou = True
            else:
                resultado.avisos.append(texto)
        if gravou and alvo != f:                         # emitida: a revisão nova entra na lista
            folhas[k] = alvo
            resultado.emitidas.append(f.id)
    return resultado


# --- PG.55 (item 10b): o trabalho de cada folha, aqui ou num processo -------------------------------------------------
_EMISSAO: dict = {}                                       # no processo de trabalho: projeto, edifício e critérios


def _iniciar_processo_emissao(projeto, edificio, criterios) -> None:
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()
    _EMISSAO.update(projeto=projeto, edificio=edificio, criterios=criterios)


def _no_processo(funcao, argumentos):
    return funcao(_EMISSAO["projeto"], _EMISSAO["edificio"], _EMISSAO["criterios"], *argumentos)


def _fazer_trabalhos(projeto, edificio, criterios, pendentes, processos, aviso) -> None:
    """Troca o trabalho de cada pendente pelos eventos dele. Com `processos` > 1 e ao menos 3 trabalhos, num pool."""
    trabalhos = [p for p in pendentes if p[5] is not None]
    for p in pendentes:
        if p[5] is None:
            p[5] = ()
    n = min(int(processos or 1), len(trabalhos))
    if n < 2 or len(trabalhos) < 3:
        for p in trabalhos:
            funcao, argumentos = p[5]
            p[5] = funcao(projeto, edificio, criterios, *argumentos)
        return
    from concurrent.futures import ProcessPoolExecutor, as_completed
    aqui = [p for p in trabalhos if p[5][0] is _gravar_folha_aqui]
    with ProcessPoolExecutor(n, initializer=_iniciar_processo_emissao,
                             initargs=(projeto, edificio, criterios)) as ex:
        futuros = {ex.submit(_no_processo, *p[5]): p for p in trabalhos if p not in aqui}
        for p in aqui:                                   # enquanto os processos trabalham
            funcao, argumentos = p[5]
            p[5] = funcao(projeto, edificio, criterios, *argumentos)
        for feitos, fut in enumerate(as_completed(futuros), 1):
            if aviso is not None:
                aviso(feitos, len(futuros), f"Gravadas {feitos} de {len(futuros)} folha(s)")
            futuros[fut][5] = fut.result()


def _folhas_com_perspectiva(edificio) -> set:
    from estructo.desenho import perspectivas_folha as pf
    from estructo.modelo.documentos_sob_demanda import documentos_onde
    ids = {d.id for d in documentos_onde(edificio.documentos, "aplicacao",
                                         lambda a: (a or {}).get("tipo") == pf.TIPO_APLICACAO)}
    return {v.folha_id for v in edificio.vistas_folha if v.documento_id in ids}


def _gravar_folha_aqui(projeto, edificio, criterios, alvo, saidas) -> list:
    """A folha com perspectivas: como `_gravar_folha`, sempre no processo principal."""
    return _gravar_folha(projeto, edificio, criterios, alvo, saidas)


def _gravar_folha(projeto, edificio, criterios, alvo, saidas) -> list:
    """A folha com vistas: montada uma vez (EM.7, 11/12/2026) e gravada em cada (formato, caminho)."""
    from estructo.desenho import saida_folha as sf
    eventos, montada = [], None
    for formato, caminho in saidas:
        try:
            if montada is None:
                montada = sf.dxf_da_folha(projeto, edificio, alvo, criterios)
            if formato == "dxf":
                sf.exportar_dxf(projeto, edificio, alvo, caminho, criterios, montada=montada)
            else:
                sf.exportar_pdf(projeto, edificio, alvo, caminho, criterios, montada=montada)
        except (OSError, ValueError) as erro:
            eventos.append(("aviso", f"{alvo.titulo} ({formato.upper()}): {erro}"))
            continue
        eventos.append(("arquivo", str(caminho)))
    return eventos


def _planta_aqui(projeto, edificio, folha, pasta, formatos, criterios, gravar_planta, temporario):
    """A folha de planta: o DXF da planta (P.7l1), aqui, pelo gravador da tela; devolve os eventos dele e o trabalho
    do PDF da folha com a planta (P.7l2), ou None. Sem DXF pedido, a planta vai para `temporario` só para o PDF."""
    from estructo import planta as pl
    if gravar_planta is None or not folha.pavimento_id:
        return [("aviso", f"{folha.titulo}: folha de planta sem pavimento; nada gravado.")], None
    dxf = pasta / nome_do_arquivo(projeto, edificio, folha, "dxf", criterios) if "dxf" in formatos else temporario
    try:
        escala = gravar_planta(folha.pavimento_id, str(dxf)) or pl.ESCALA_VISTA_PADRAO
    except (OSError, ValueError) as erro:
        return [("aviso", f"{folha.titulo} (DXF): {erro}")], None
    antes = [("arquivo", str(dxf))] if "dxf" in formatos else []
    if "pdf" not in formatos:
        return antes, None
    pdf = pasta / nome_do_arquivo(projeto, edificio, folha, "pdf", criterios)
    return antes, (_pdf_da_planta, (folha, str(dxf), escala, str(pdf)))


def _pdf_da_planta(projeto, edificio, criterios, folha, dxf, escala, pdf) -> list:
    import ezdxf

    from estructo.desenho import saida_folha as sf
    try:
        n = sf.exportar_pdf_planta(projeto, edificio, folha, ezdxf.readfile(dxf), escala, pdf, criterios)
    except (OSError, ValueError, ezdxf.DXFError) as erro:
        return [("aviso", f"{folha.titulo} (PDF): {erro}")]
    eventos = [("arquivo", str(pdf))]
    if n != escala:
        eventos.append(("aviso", f"{folha.titulo}: a planta não cabe na folha em 1:{escala:g}; o PDF saiu em 1:{n}."))
    return eventos


def regravar_na_pasta(projeto, edificio, folha_ids, pasta, criterios=None) -> list[str]:
    """G14V.10 (08/12/2026): grava de novo, por cima, os arquivos (DXF e PDF) das folhas `folha_ids` que já estão em
    `pasta` com o nome da emissão (mesma revisão, sem revisão nova). Serve para a folha das perspectivas levar o QR do
    viewer recém-publicado para dentro do próprio viewer. Folhas de planta e memoriais ficam de fora. Devolve os
    caminhos regravados."""
    from pathlib import Path

    from estructo.desenho import saida_folha as sf
    feitos = []
    for f in edificio.folhas:
        if f.id not in folha_ids or em.e_memorial(f) or e_de_planta(edificio, f):
            continue
        for formato in FORMATOS:
            caminho = Path(pasta) / nome_do_arquivo(projeto, edificio, f, formato, criterios)
            if not caminho.is_file():
                continue
            if formato == "dxf":
                sf.exportar_dxf(projeto, edificio, f, caminho, criterios)
            else:
                sf.exportar_pdf(projeto, edificio, f, caminho, criterios)
            feitos.append(str(caminho))
    return feitos


def opcoes_do_memorial(projeto, edificio) -> dict:
    """Os critérios de emissão do memorial (P.9e) efetivos no edifício."""
    from estructo import criterios as cr

    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    return {"nivel": v("memorial_nivel"), "agrupamento": v("memorial_agrupamento"),
            "secoes": list(v("memorial_secoes")), "formato": v("memorial_formato")}


def _emitir_memorial(projeto, edificio, folha, pasta, formatos, criterios, resultado, processamentos=None) -> bool:
    """P.9f: o memorial do edifício (ou do pavimento do item) em PDF, com a revisão desta emissão no rodapé e na capa.
    O memorial não tem DXF: pedido só em DXF, fica avisado."""
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    if "pdf" not in formatos:
        resultado.avisos.append(f"{folha.titulo}: o memorial sai só em PDF; marque o PDF para emiti-lo.")
        return False
    memorias, avisos = mm.memorias_do_edificio(edificio, folha.pavimento_id or "", processamentos, projeto)
    if not memorias:
        resultado.avisos.append(f"{folha.titulo}: nenhum elemento detalhado para o memorial.")
        return False
    o = opcoes_do_memorial(projeto, edificio)
    caminho = pasta / nome_do_arquivo(projeto, edificio, folha, "pdf", criterios)
    try:
        mp.gerar_pdf(projeto, edificio, folha, memorias, caminho, o["nivel"], o["agrupamento"], o["secoes"], avisos,
                     (processamentos or {}).get("estabilidade"), corte=_corte(processamentos))
    except (OSError, ValueError) as erro:
        resultado.avisos.append(f"{folha.titulo} (PDF): {erro}")
        return False
    resultado.avisos += avisos
    resultado.arquivos.append(str(caminho))
    return True


def memorial_da_selecao(projeto, edificio, documento_ids, caminho, data: str = "", processamentos=None,
                        nivel: str | None = None) -> list:
    """P.9d: o memorial DETALHADO só dos elementos escolhidos (árvore, planta ou lista), fora da lista de emissão: não
    gera revisão nem muda o edifício. Agrupamento e seções pelos critérios do memorial (P.9e). Devolve os avisos;
    sem elemento com memória, nada é gravado. M.1: o detalhe de pilar usa a memória passo a passo do processamento
    (`processamentos["pilares"]`); sem processamento, avisa. `nivel` (níveis de 28/11/2026): Intermediário ou
    Completo; None = o do critério, e o Básico (sem memória por elemento) vira Intermediário."""
    from estructo.aplicacoes import memorias as mm
    ids = list(documento_ids)
    docs = {d.id: d for d in edificio.documentos}
    memorias, avisos = [], []
    for i in ids:
        doc = docs.get(i)
        if doc is None:
            continue
        viga_id = (doc.aplicacao or {}).get("viga_id") if (doc.aplicacao or {}).get("tipo") == "viga" else None
        if viga_id:                                         # M.3: a memória passo a passo do processamento
            ms = mm.memorias_de_vigas(edificio, processamentos, viga_ids=[viga_id])
            if not ms:
                avisos.append(f"{doc.nome}: viga sem resultado do processamento; processe o pavimento para a memória "
                              "de cálculo.")
            memorias += ms
            continue
        if (doc.aplicacao or {}).get("tipo") == "laje":       # M.5: a planta de armaduras das lajes do pavimento
            ms = mm.memorias_de_lajes(edificio, processamentos, doc.pavimento_id, projeto)
            novas = [m for m in ms if m.elemento_id not in {x.elemento_id for x in memorias}]
            if not ms:
                avisos.append(f"{doc.nome}: lajes sem a grelha do pavimento processada; processe o pavimento para a "
                              "memória de cálculo.")
            memorias += novas
            continue
        contencao = mm.id_da_contencao(doc)
        if contencao:                                       # M.6: muro e cortina calculados, passo a passo
            ms = [m for m in mm.memorias_de_contencoes(edificio, processamentos, ids=[contencao])
                  if m.elemento_id not in {x.elemento_id for x in memorias}]
            if ms or contencao in {x.elemento_id for x in memorias}:
                memorias += ms
                continue
            if (doc.aplicacao or {}).get("tipo") == "cortina":
                avisos.append(f"{doc.nome}: cortina sem resultado do cálculo; rode o processamento global para a "
                              "memória de cálculo.")
                continue
        fundacao = mm.nome_do_detalhe_de_fundacao(doc)
        ms = mm.memorias_de_fundacoes(edificio, processamentos, nomes=[fundacao]) if fundacao else []
        if ms:                                              # M.4: sapata e bloco processados, passo a passo
            memorias += ms
            continue
        if fundacao and (doc.aplicacao or {}).get("tipo") == "bloco":
            avisos.append(f"{doc.nome}: bloco sem resultado do processamento; rode o processamento global para a "
                          "memória de cálculo.")
            continue
        nomes = mm.nomes_do_detalhe_de_pilar(doc)
        if nomes:
            ms = mm.memorias_de_pilares(edificio, processamentos, nomes, projeto)
            if not ms:
                avisos.append(f"{doc.nome}: pilar sem resultado do processamento; rode o processamento global para "
                              "a memória de cálculo.")
            memorias += ms
            continue
        try:
            m = mm.memoria_do_documento(doc)
        except (KeyError, TypeError, ValueError) as erro:
            avisos.append(f"{doc.nome}: memória não gerada ({erro}).")
            continue
        if m is None:
            avisos.append(f"{doc.nome}: detalhe sem memória de cálculo (desenhado à mão ou de outra aplicação).")
        else:
            memorias.append(m)
    if not memorias:
        avisos.append("Nenhum elemento escolhido tem memória de cálculo.")
        return avisos
    return _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, avisos)


def _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, avisos) -> list:
    """O PDF do memorial detalhado de `memorias`, com o aviso dos grupos não conferidos (M.7, R.1b)."""
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    avisos += [a for a in mm.avisos_de_conferencia(getattr(edificio, "processamento", None), memorias)
               if a not in avisos]
    o = opcoes_do_memorial(projeto, edificio)
    titulo = memorias[0].elemento if len(memorias) == 1 else f"{len(memorias)} elementos"
    folha = em.Folha(f"Memorial detalhado — {titulo}", em.CONTEUDO_MEMORIAL, "A4")
    folha.data_emissao = data
    from pathlib import Path
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    nivel = mp.nivel_valido(nivel or o["nivel"])
    nivel = mp.INTERMEDIARIO if nivel == mp.BASICO else nivel
    mp.gerar_pdf(projeto, edificio, folha, memorias, caminho, nivel, o["agrupamento"], o["secoes"], avisos,
                 (processamentos or {}).get("estabilidade"), corte=_corte(processamentos))
    return avisos


def memorial_do_relatorio(projeto, edificio, chave: str, caminho, processamentos=None, elemento_id: str | None = None,
                          data: str = "", nivel: str | None = None) -> list:
    """M.7 (28/11/2026): o memorial detalhado de um grupo dos Relatórios (ou de um elemento dele) pelo último
    processamento, fora da lista de emissão, com o aviso do grupo não conferido. Devolve os avisos; sem memória,
    nada é gravado."""
    from estructo.aplicacoes import memorias as mm
    from estructo.resultados_grupos import TITULOS
    memorias = mm.memorias_do_grupo(edificio, processamentos, chave, projeto, elemento_id)
    if not memorias:
        alvo = "Elemento" if elemento_id else f"Grupo {TITULOS.get(chave, chave)}"
        return [f"Nenhum elemento com memória de cálculo ({alvo} sem resultado do processamento nesta sessão)."]
    return _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, [])


def _corte(processamentos):
    """U.15e: o DXF do corte esquemático que a tela passa (`processamentos["corte"]`, o DXF ou uma função que o faz);
    None sem ele (o memorial usa o corte guardado no edifício)."""
    corte = (processamentos or {}).get("corte")
    return corte() if callable(corte) else corte
