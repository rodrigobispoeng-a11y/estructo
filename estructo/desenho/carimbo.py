"""Carimbo provisório por campos (P.7b, D-263; tamanho da D-14). Sem Qt.

O carimbo é desenho do Estructo, no canto inferior direito da moldura (`folha.papel`), preenchido pelos dados do
projeto e da folha: obra, cliente, local, responsáveis, título em duas linhas, escala (ou «INDICADA» quando a folha
tem vistas em escalas diferentes), data, fck, formato, «folha n/N», código pela nomenclatura e revisão, com a tabela
de revisões no alto. O layout abaixo é provisório e nosso (o modelo de folha e carimbo do escritório o substitui
quando chegar, D-14 aberta); ele é descrito para o selo de 180 × 120 mm e se estica para o selo dos critérios.

Unidades: mm de papel. O resultado (`ElementoCarimbo`, linhas e textos) é o que a saída DXF e PDF (P.7f) desenha.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from estructo.modelo.emissao import SIGLAS_FASE

LARGURA_BASE, ALTURA_BASE = 180.0, 120.0
# célula: (rótulo, xmin, ymin, xmax, ymax) em mm do selo de 180 × 120, a partir do canto inferior esquerdo
LAYOUT: dict[str, tuple[str, float, float, float, float]] = {
    "folha": ("Folha", 0.0, 0.0, 40.0, 14.0),
    "codigo": ("Código", 40.0, 0.0, 130.0, 14.0),
    "revisao": ("Revisão", 130.0, 0.0, 180.0, 14.0),
    "escala": ("Escala", 0.0, 14.0, 45.0, 28.0),
    "data": ("Data", 45.0, 14.0, 90.0, 28.0),
    "fck": ("Concreto", 90.0, 14.0, 135.0, 28.0),
    "formato": ("Formato", 135.0, 14.0, 180.0, 28.0),
    "titulo": ("Título", 0.0, 28.0, 180.0, 48.0),
    "cliente": ("Cliente", 0.0, 48.0, 110.0, 62.0),
    "local": ("Local", 110.0, 48.0, 180.0, 62.0),
    "obra": ("Obra", 0.0, 62.0, 180.0, 78.0),
    "autores": ("Responsáveis técnicos", 0.0, 78.0, 180.0, 92.0),
    "revisoes": ("Revisões", 0.0, 92.0, 180.0, 120.0),
}
# tabela de revisões: colunas (x em mm do selo base) e linhas de 7 mm, a de cima é o cabeçalho
COLUNAS_REVISOES = (("Rev.", 0.0, 20.0), ("Data", 20.0, 55.0), ("Descrição", 55.0, 180.0))
LINHA_REVISAO = 7.0
ALTURA_ROTULO = 1.8          # mm
ALTURA_MINIMA = 1.5          # mm, abaixo disso o texto é cortado
FATOR_LARGURA = 0.7          # largura média de um caractere / altura (OpenGost Type A; estimativa)
FOLGA_X, FOLGA_Y = 1.5, 2.0  # mm, do canto inferior esquerdo da célula ao início do valor
FOLGA_CENTRADO = 1.2          # mm: o valor centrado na célula fica a pelo menos isto das linhas (revisões)
SIGLA_DO_EDIFICIO = "GER"    # folha sem pavimento (hipótese, D-342)

# --- P.7m5: carimbo do escritório (referências 004 e 006 em privado/REF-PRANCHAS, pedido de 15/11/2026) -------------
# Medidas tiradas do DXF 004 (cm de papel → mm), a partir do canto inferior esquerdo do carimbo. Por baixo, o quadro do
# carimbo; acima dele, a tabela de revisões (cabeçalho embaixo, revisões 00 a 04 subindo) e, na armação, o quadro de
# observações 2 mm acima.
LARGURA_ESCRITORIO = 175.0
ALTURA_ESCRITORIO = 196.4            # quadro (158,4) + 5 mm + cabeçalho (8) + 5 linhas de 5 mm
ALTURA_OBSERVACOES = 64.6            # 2 mm de folga + quadro de 62,6 mm
QUADROS_ESCRITORIO = {               # (x0, y0, x1, y1)
    "externo": (0.0, 0.0, 175.0, 158.4),
    "arquivo": (2.0, 2.0, 42.0, 16.2), "data": (2.0, 18.2, 42.0, 32.0), "assunto": (44.0, 2.0, 146.0, 32.0),
    "folha": (148.0, 2.0, 173.0, 42.9), "faixa": (2.0, 34.0, 146.0, 42.9), "autores": (2.0, 44.9, 173.0, 73.8),
    "local": (2.0, 75.8, 173.0, 118.9), "logo": (2.0, 120.9, 173.0, 156.4),
}
REVISOES_ESCRITORIO = (163.4, 171.4, 5.0, 5)     # base do cabeçalho, topo do cabeçalho, altura da linha, n.º de linhas
COLUNAS_ESCRITORIO = (("REV", 0.0, 15.0), ("DES.", 15.0, 30.0), ("DESCRIÇÃO", 30.0, 151.0), ("DATA", 151.0, 175.0))
H_ROTULO, H_VALOR, H_NOME, H_FOLHA = 2.5, 3.0, 4.0, 8.0     # alturas de texto da referência (mm)
H_REVISAO, H_OBSERVACAO = 2.0, 2.7


def altura_escritorio(criterios=None) -> float:
    """Altura (mm) do carimbo do escritório com a tabela de revisões: a da referência 004 ou, com o template
    particular do escritório (07/12/2026), a do template."""
    from estructo.desenho import template_escritorio as te
    return te.TOPO_CARIMBO if te.disponivel(criterios) else ALTURA_ESCRITORIO
FATOR_ESCRITORIO = 0.95              # largura média da letra maiúscula / altura (Romans espaçada da referência)


@dataclass
class ElementoCarimbo:
    tipo: str                # "linha" (dois pontos), "texto" (ponto de inserção, à esquerda na base) ou "faixa"
    #                          (quatro pontos, o retângulo cheio da faixa «PROJETO ESTRUTURAL»)
    pontos: list
    texto: str = ""
    altura: float = 0.0
    campo: str = ""
    rotulo: bool = False     # texto do rótulo da célula (não o valor)
    manual: bool = False     # CB.1: valor preenchido ou mudado à mão (vermelho na tela, preto na impressão)


def celulas(papel) -> dict[str, tuple[float, float, float, float]]:
    """Retângulo (mm) de cada célula no papel, esticado do selo base para o carimbo do papel."""
    x0, y0, x1, y1 = papel.carimbo
    sx, sy = (x1 - x0) / LARGURA_BASE, (y1 - y0) / ALTURA_BASE
    return {k: (x0 + a * sx, y0 + b * sy, x0 + c * sx, y0 + d * sy) for k, (_, a, b, c, d) in LAYOUT.items()}


def ajustar(texto: str, largura: float, altura: float, fator: float = FATOR_LARGURA) -> tuple[str, float]:
    """Cabe o texto na célula de `largura` mm: encolhe a altura até ALTURA_MINIMA e, abaixo disso, corta com «…».
    Largura estimada do texto = caracteres × fator × altura."""
    util = largura - 2 * FOLGA_X
    n = len(texto)
    if n == 0 or n * fator * altura <= util:
        return texto, altura
    h = util / (n * fator)
    if h >= ALTURA_MINIMA:
        return texto, h
    cabem = math.floor(util / (fator * ALTURA_MINIMA))
    return texto[: max(cabem - 1, 0)] + "…", ALTURA_MINIMA


def _sigla(edificio, pavimento_id: str) -> str:
    """A sigla do pavimento no código (EO.5, D-1350): a editada na lista de pavimentos ou a do nome; pavimento repetido
    tem uma só (hipótese, D-342)."""
    if not pavimento_id:
        return SIGLA_DO_EDIFICIO
    from estructo.modelo import siglas_dos_pavimentos
    return siglas_dos_pavimentos(edificio).get(pavimento_id) or SIGLA_DO_EDIFICIO


def _fck(edificio, folha, pavimento) -> float:
    if folha.conteudo == "Armação de fundações":
        return edificio.fck_fundacoes
    pilares = folha.conteudo == "Armação de pilares"
    if pavimento is not None:
        return edificio.fck_do_pavimento(pavimento, pilares)
    return edificio.fck_pilares if pilares else edificio.fck


def _escala(edificio, folha) -> str:
    from estructo.desenho.folha import vistas_impressas
    escalas = {v.escala for v in vistas_impressas(edificio, folha)}     # a vista fora do papel não conta (25/11)
    if not escalas:
        return "—"
    return f"1:{escalas.pop()}" if len(escalas) == 1 else "INDICADA"


def numero_da_folha(edificio, folha, folhas=None) -> tuple[int, int]:
    """(n, N): a posição da folha na lista de emissão (`folhas`, padrão a do edifício) e o total, contados a partir
    de `edificio.primeira_folha` (17/12/2026; padrão 1)."""
    folhas = edificio.folhas if folhas is None else folhas
    inicio = max(int(getattr(edificio, "primeira_folha", 1) or 1), 1)
    numero = next((k for k, f in enumerate(folhas, inicio) if f.id == folha.id), inicio)
    return numero, max(len(folhas) + inicio - 1, numero)


# 07/12/2026: PLANOS e CODELEM da nomenclatura do escritório por conteúdo da folha (hipótese, D-1300); a fundação e
# a locação dependem do tipo de fundação e do pavimento (`partes_do_codigo`)
PARTES_DO_CONTEUDO = {
    # 10/12/2026 (decisão do Eng. Rodrigo, D-1300): siglas das entregas reais da OBRA-1 e da OBRA-2 (DET-PER-GER,
    # PLA-FOR-<pav>, PLA-FOR-LOC, ARM-FUN-LOC); antes PER-GER-GER, FOR-FOR-<pav>, PLA-{SAP|BLC|FUN}-LOC, ARM-{…}-GER
    "Perspectivas": ("DET", "PER"), "Formas": ("PLA", "FOR"), "Locação": ("PLA", "FOR"), "Cargas": ("PLA", "DET"),
    "Armação de pilares": ("ARM", "PIL"), "Armação de vigas": ("ARM", "VIG"), "Armação de lajes": ("ARM", "LAJ"),
    "Armação de lajes protendidas": ("ARM", "PRO"), "Escadas e reservatórios": ("ARM", "ESC"),
    "Armação de vigas protendidas": ("ARM", "VIG"),          # 016-SCO-PE-ARM-VIG-SUP da OBRA-3
    "Peças pré-moldadas": ("DET", "PRE"),                     # PRE.4 (hipótese, D-2786)
    "Estrutura metálica": ("DET", "MET"),                     # MET.22 (hipótese, D-3163)
    "Cortes": ("CRT", "FOR"), "Detalhes": ("DET", "DET"), "Memorial": ("GER", "CAL"),
}


def _sem_acento(texto: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", texto) if unicodedata.category(ch) != "Mn")


def codigo_da_obra(edificio, criterios, projeto=None) -> str:
    """OBRA (3 a 10 caracteres): o dos critérios. Vazio (EO.5, D-1350, emissão real da OBRA-3 sem sigla de obra): sem
    sigla, o campo sai do código (`codigo_da_folha`). `sigla_automatica_da_obra` guarda a regra das iniciais."""
    return str(getattr(criterios, "obra_codigo", "") or "").strip().upper()


def sigla_automatica_da_obra(edificio, projeto=None) -> str:
    """As iniciais das palavras do nome da obra (sem projeto, do edifício), completadas com as letras seguintes até 3
    (hipótese da D-1300: «Residencial Aurora» → RAE, «Edifício Exemplo 3D» → EE3), para sugerir o critério."""
    obra = getattr(getattr(projeto, "obra", None), "nome", "") or edificio.nome or ""
    palavras = [p for p in "".join(ch if ch.isalnum() else " " for ch in _sem_acento(obra)).upper().split()]
    sigla = "".join(p[0] for p in palavras)[:10]
    resto = "".join(p[1:] for p in palavras)
    return (sigla + resto)[:max(3, len(sigla))].ljust(3, "X") if palavras else "OBR"


def partes_do_codigo(edificio, folha) -> tuple[str, str, str]:
    """(PLANOS, CODELEM, LOCALIZAÇÃO) da folha na nomenclatura do escritório. A planta de fôrmas do pavimento Fundação
    é a planta de locação (PLA-FOR-LOC) e a armação das fundações ARM-FUN-LOC, como as entregas reais (D-1300,
    10/12/2026); a folha sem pavimento é GER."""
    planos, elemento = PARTES_DO_CONTEUDO.get(folha.conteudo, ("DET", "DET"))
    local = _sigla(edificio, folha.pavimento_id)
    pav = next((p for p in edificio.pavimentos if p.id == folha.pavimento_id), None)
    fundacao_pav = pav is not None and pav.tipo == "Fundação"
    if folha.conteudo == "Armação de fundações":
        planos, elemento = "ARM", "FUN"
        local = "LOC" if not folha.pavimento_id or fundacao_pav else local
    elif folha.conteudo in ("Locação",) or (folha.conteudo == "Formas" and fundacao_pav):
        planos, elemento, local = "PLA", "FOR", "LOC"
        # 10/12/2026 (OBRA-7 002/003): com as duas plantas de locação, PLA-FOR-LOC-EST e PLA-FOR-LOC-PIL
        if getattr(folha, "locacao", ""):
            local = "LOC-EST"
        elif fundacao_pav and any(getattr(f, "locacao", "") and f.pavimento_id == folha.pavimento_id
                                  for f in edificio.folhas):
            local = "LOC-PIL"
    return planos, elemento, local


def codigo_da_folha(edificio, folha, criterios, folhas=None, projeto=None) -> str:
    """O código da folha pelo modelo dos critérios (D-342; fase no código, 25/11/2026), com o número da posição dela
    em `folhas` (a lista de emissão em edição; padrão a do edifício)."""
    numero, total = numero_da_folha(edificio, folha, folhas)
    planos, elemento, local = partes_do_codigo(edificio, folha)
    campos = {"disciplina": criterios.disciplina_codigo, "pavimento": local,
              "numero": numero, "total": total, "formato": folha.formato,
              "fase": SIGLAS_FASE.get(getattr(folha, "fase", ""), ""),
              "agente": getattr(criterios, "agente_codigo", "SCO"), "obra": codigo_da_obra(edificio, criterios, projeto),
              "planos": planos, "elemento": elemento, "revisao": max(int(getattr(folha, "revisao", 0) or 0), 0)}
    codigo = criterios.modelo_codigo.format(**campos)
    # campo vazio (a obra sem sigla, EO.5): o separador dele some, sem «--» nem hífen nas pontas
    return re.sub(r"-{2,}", "-", codigo).strip("-")


def titulo_sem_continuacao(edificio, folha) -> str:
    """O título da folha no carimbo sem o número da folha de continuação («Armadura dos pilares 2» → «Armadura dos
    pilares»). EO.5 (decisão do Eng. Rodrigo, 07/12/2026, entrega real da OBRA-3: as três folhas de pilares com o mesmo
    assunto): o número da folha já distingue as continuações; a lista de emissão continua com o título numerado. Só sai
    o número quando há outra folha do mesmo conteúdo e pavimento com o título de base (ou numerado)."""
    titulo = folha.titulo
    base, _, n = titulo.rpartition(" ")
    if not base or not n.isdigit():
        return titulo
    irmas = {f.titulo for f in getattr(edificio, "folhas", []) if f is not folha and f.conteudo == folha.conteudo
             and f.pavimento_id == folha.pavimento_id}
    return base if any(t == base or (t.rpartition(" ")[0] == base and t.rpartition(" ")[2].isdigit())
                       for t in irmas) else titulo


def _encartados_na_folha(edificio, folha, pavimento) -> list:
    """Os pavimentos encartados na folha de fôrmas do `pavimento` (`formas_entrega.destino_do_encarte`)."""
    if pavimento is None or folha.conteudo != "Formas":
        return []
    from estructo.desenho import formas_entrega as fe
    try:
        return [p for p in sorted(edificio.pavimentos, key=lambda q: q.cota)
                if p.id != pavimento.id and getattr(fe.destino_do_encarte(edificio, p), "id", None) == pavimento.id]
    except Exception:  # noqa: BLE001 (geometria inválida: o assunto fica só com o pavimento)
        return []


TERCEIRA_LINHA_FORMAS = "Quantitativos/det. típico"
# OBRA-3 R02 (09/12/2026): a 016 da entrega diz «02-SUPERIOR / DET. ARMADURA VIGAS / VIGAS PROTENDIDAS»
TERCEIRA_LINHA_VIGAS_PROTENDIDAS = "Vigas protendidas"


def dados_do_carimbo(projeto, edificio, folha, criterios=None, manuais: bool = True) -> dict:
    """Valor de cada campo do carimbo (texto; o título é uma lista de duas linhas, as revisões uma lista de
    (revisão, data, descrição)). «n/N» é a posição da folha na lista de emissão do edifício. Com `manuais`, os campos
    editados à mão na folha (CB.1, `Folha.carimbo_manual`) tomam o lugar dos automáticos e ficam em «manuais»."""
    dados = _dados_automaticos(projeto, edificio, folha, criterios)
    editados = getattr(folha, "carimbo_manual", None) if manuais else None
    return aplicar_manuais(dados, editados) if editados else {**dados, "manuais": ()}


def codigo_do_carimbo(projeto, edificio, folha, criterios=None) -> str:
    """O «codigo» de `dados_do_carimbo` sem os outros campos (EM.24: a escala monta os documentos da folha inteira, e o
    nome do arquivo só precisa do código)."""
    editados = getattr(folha, "carimbo_manual", None) or {}
    if "codigo" in editados:
        return aplicar_manuais({}, {"codigo": editados["codigo"]})["codigo"]
    return codigo_da_folha(edificio, folha, criterios or projeto.criterios_pranchas, projeto=projeto)


def _dados_automaticos(projeto, edificio, folha, criterios=None) -> dict:
    c = criterios or projeto.criterios_pranchas
    obra = projeto.obra
    pavimento = next((p for p in edificio.pavimentos if p.id == folha.pavimento_id), None)
    numero, total = numero_da_folha(edificio, folha)
    linhas = titulo_sem_continuacao(edificio, folha).split("\n", 1)
    if len(linhas) == 1 and getattr(c, "modelo_carimbo", "") == "Escritório":
        # P.7o, referências 005, 011 e 028: o pavimento (ou, sem ele, o elemento da prancha) em cima e o título embaixo
        linhas.insert(0, pavimento.nome if pavimento is not None else ELEMENTO_DA_PRANCHA.get(folha.conteudo, ""))
        # EO.4 (entrega real da OBRA-3, 027/028): «Det. armadura das lajes - arm. positiva» em duas linhas, a segunda
        # na terceira linha do assunto («ARM. POSITIVA»), que a folha de armação não usa para a escala
        if " - " in linhas[1]:
            linhas[1:] = linhas[1].split(" - ", 1)
        # EO.1/OBRA-3 R02 (folha 002 da entrega, 08/12/2026): a planta da Fundação (a de locação) diz em cima o que
        # ela loca, «LOCAÇÃO DE SAPATAS E PILARES», e não o nome do pavimento (o título da planta sem «PLANTA DE»)
        from estructo.modelo.emissao import TIPO_FUNDACAO
        if (pavimento is not None and getattr(pavimento, "tipo", "") == TIPO_FUNDACAO
                and folha.conteudo in ("Formas", "Locação")):
            from estructo.desenho.formas_entrega import _primeira_linha
            linhas[0] = _primeira_linha(edificio, pavimento, getattr(folha, "locacao", "")).removeprefix("PLANTA DE ")
    elif len(linhas) == 1:
        linhas.append(folha.conteudo + (f" — {pavimento.nome}" if pavimento is not None else ""))
    encartados = _encartados_na_folha(edificio, folha, pavimento)
    if encartados and linhas and linhas[0] == pavimento.nome:
        # EO.3 (D-1323, entrega 012 da OBRA-3): a folha da Superior com a Cob. Hall encartada diz no assunto
        # «PAV. SUPERIOR / COB. HALL»; OBRA-3 R02 (09/12/2026): com os nomes curtos, como a entrega, e a terceira linha
        # «QUANTITATIVOS/DET. TÍPICO» das plantas de fôrmas do escritório
        from estructo.desenho.formas_entrega import nome_curto, nome_do_encarte
        linhas[0] = " / ".join([f"PAV. {nome_curto(pavimento)}"] + [nome_do_encarte(p, edificio) for p in encartados])
        if getattr(c, "modelo_carimbo", "") == "Escritório" and len(linhas) == 2:
            linhas.append(TERCEIRA_LINHA_FORMAS)
    elif (getattr(c, "modelo_carimbo", "") == "Escritório" and folha.conteudo == "Formas" and pavimento is not None
          and linhas and linhas[0] == pavimento.nome):
        # OBRA-3 R02, folha 010 (09/12/2026): as plantas de fôrmas da entrega (009, 021, 029) dizem «PAVIMENTO
        # TÉRREO / PLANTA DE FÔRMAS / QUANTITATIVOS/DET. TÍPICO»: o nome curto do pavimento e, na terceira linha, o
        # que a folha leva além da planta (a tabela de consumo e os detalhes típicos), no lugar da escala
        from estructo.desenho.formas_entrega import nome_curto
        linhas[0] = f"PAVIMENTO {nome_curto(pavimento)}"
        if len(linhas) == 2:
            linhas.append(TERCEIRA_LINHA_FORMAS)
    if (getattr(c, "modelo_carimbo", "") == "Escritório" and folha.conteudo == "Armação de vigas protendidas"
            and len(linhas) == 2):
        # «DET. ARMADURA DAS VIGAS PROTENDIDAS» (o título da folha, diferente do das vigas para não virar «(2)») em
        # duas linhas, como a entrega: «DET. ARMADURA DAS VIGAS» e «VIGAS PROTENDIDAS»
        sufixo = " protendidas"
        if linhas[1].lower().endswith(sufixo):
            linhas[1] = linhas[1][:-len(sufixo)]
        linhas.append(TERCEIRA_LINHA_VIGAS_PROTENDIDAS)
    # o histórico da folha (P.7g), com a revisão gerada ao atualizar e ainda não emitida; a primeira linha diz «Emissão
    # inicial da prancha» (pedido de 07/11/2026). Folha emitida antes da P.7g, sem histórico: só a última revisão
    revisoes = [(r.rotulo, r.data, r.descricao) for r in getattr(folha, "revisoes", [])]
    if not revisoes and folha.revisao >= 0:
        revisoes.append((folha.rotulo_revisao, folha.data_emissao, "Emissão inicial da prancha" if folha.revisao == 0 else "Revisão"))
    local = "/".join(x for x in (obra.cidade, obra.uf) if x)
    from estructo.desenho.folha import com_observacoes, e_armadura
    from estructo.modelo.obra import formatar_documento, separar
    clientes = [separar(c) for c in getattr(obra, "clientes", [])] or [(obra.cliente, "")]
    return {
        "numero": f"{numero:03d}", "endereco": ", ".join(x for x in (obra.endereco, local) if x),
        "autores_lista": list(obra.autores), "observacoes": c.observacoes_armacao if com_observacoes(folha.conteudo, c) else "",
        "escritorio": [x for x in (c.escritorio_nome, c.escritorio_endereco, c.escritorio_contato)],
        "desenhista": c.desenhista or sigla_do_autor(obra.autores), "armadura": e_armadura(folha.conteudo),
        "obra": obra.nome, "cliente": " / ".join(n for n, _ in clientes if n), "local": local,
        "documento_cliente": " / ".join(formatar_documento(d) for _, d in clientes if d),
        "autores": ", ".join(separar(a)[0] for a in obra.autores),
        "titulo": linhas, "escala": _escala(edificio, folha), "data": folha.data_emissao,
        "fck": f"fck = {_fck(edificio, folha, pavimento):g} MPa", "formato": folha.formato,
        "folha": f"{numero}/{total}", "codigo": codigo_da_folha(edificio, folha, c, projeto=projeto),
        "revisao": folha.rotulo_revisao, "revisoes": revisoes,
    }


# --- CB.1 (19/12/2026, pedido do Eng. Rodrigo): carimbo editável na emissão ----------------------------------------
# «Deixe um campo de texto editável para todos os dados do carimbo; ao clicar duas vezes em cima do carimbo abre a
# edição (ou botão direito › Editar dados do carimbo). Os dados preenchidos ou modificados manualmente ficam vermelhos
# na tela, mas pretos na impressão.» Cada campo: (chave em `dados_do_carimbo`, rótulo da janela, várias linhas). Os de
# várias linhas guardam uma linha por item; as revisões, «revisão | data | descrição» por linha.
CAMPOS_EDITAVEIS: tuple[tuple[str, str, bool], ...] = (
    ("titulo", "Assunto (uma linha por linha do carimbo)", True),
    ("numero", "Número da folha", False),
    ("folha", "Folha n/N", False),
    ("codigo", "Arquivo (código da folha)", False),
    ("data", "Data", False),
    ("escala", "Escala", False),
    ("formato", "Formato", False),
    ("fck", "Concreto", False),
    ("revisao", "Revisão", False),
    ("obra", "Obra", False),
    ("cliente", "Proprietário", False),
    ("documento_cliente", "CPF/CNPJ", False),
    ("endereco", "Local (endereço)", False),
    ("local", "Cidade/UF", False),
    ("autores_lista", "Autores do projeto (um por linha: nome | registro)", True),
    ("escritorio", "Escritório (nome, endereço e contato, um por linha)", True),
    ("desenhista", "Desenhista", False),
    ("revisoes", "Revisões (uma por linha: revisão | data | descrição)", True),
    ("observacoes", "Observações", True),
)
CHAVES_EDITAVEIS = frozenset(c for c, _r, _m in CAMPOS_EDITAVEIS)
# os campos que cada modelo de carimbo desenha (a janela mostra só esses: editar um que não aparece não mudaria nada)
CAMPOS_DO_MODELO = {
    "Escritório": frozenset({"titulo", "numero", "codigo", "data", "escala", "formato", "cliente", "documento_cliente",
                             "endereco", "autores_lista", "escritorio", "desenhista", "revisoes", "observacoes"}),
    "Provisório": frozenset({"titulo", "folha", "codigo", "data", "escala", "formato", "fck", "revisao", "obra",
                             "cliente", "local", "autores_lista", "revisoes"}),
}


def campos_do_modelo(criterios=None) -> list[tuple[str, str, bool]]:
    """Os `CAMPOS_EDITAVEIS` que o carimbo dos critérios desenha, na ordem da janela."""
    modelo = getattr(criterios, "modelo_carimbo", "Escritório") if criterios is not None else "Escritório"
    desenhados = CAMPOS_DO_MODELO.get(modelo, CHAVES_EDITAVEIS)
    return [c for c in CAMPOS_EDITAVEIS if c[0] in desenhados]
_LISTAS = ("titulo", "autores_lista", "escritorio")


def texto_do_campo(dados: dict, chave: str) -> str:
    """O valor do campo como texto da janela: listas uma por linha; revisões «revisão | data | descrição»."""
    valor = dados.get(chave, "")
    if chave == "revisoes":
        return "\n".join(" | ".join(str(x) for x in r) for r in valor or [])
    if chave in _LISTAS:
        return "\n".join(str(x) for x in valor or [])
    return str(valor if valor is not None else "")


def _valor_do_texto(chave: str, texto: str):
    """O inverso de `texto_do_campo`: o texto da janela no formato de `dados_do_carimbo`."""
    if chave == "revisoes":
        linhas = []
        for linha in texto.split("\n"):
            if not linha.strip():
                continue
            partes = [x.strip() for x in linha.split("|", 2)]
            linhas.append(tuple((partes + ["", "", ""])[:3]) if len(partes) > 1 else ("", "", partes[0]))
        return linhas
    if chave in _LISTAS:
        linhas = texto.split("\n")
        while linhas and not linhas[-1].strip():
            linhas.pop()
        return linhas
    return texto


def aplicar_manuais(dados: dict, editados: dict) -> dict:
    """Os dados automáticos com os campos editados à mão no lugar; «manuais» = as chaves editadas (tupla ordenada).
    Os autores editados refazem a linha única «autores» do carimbo provisório. Chave desconhecida fica de fora."""
    saida = dict(dados)
    manuais = sorted(k for k in (editados or {}) if k in CHAVES_EDITAVEIS)
    for chave in manuais:
        saida[chave] = _valor_do_texto(chave, str(editados[chave]))
    if "autores_lista" in manuais:
        saida["autores"] = ", ".join(_autor(a)[0] for a in saida["autores_lista"] if a.strip())
        manuais = sorted(set(manuais) | {"autores"})
    saida["manuais"] = tuple(manuais)
    return saida


def manuais_editados(automaticos: dict, textos: dict) -> dict:
    """Os campos manuais a guardar na folha a partir dos textos da janela: só os que diferem do automático (o campo
    que volta ao valor automático deixa de ser manual e volta a acompanhar o projeto)."""
    saida = {}
    for chave, texto in textos.items():
        if chave not in CHAVES_EDITAVEIS:
            continue
        texto = str(texto).replace("\r\n", "\n")
        if _valor_do_texto(chave, texto) != _valor_do_texto(chave, texto_do_campo(automaticos, chave)):
            saida[chave] = texto
    return saida


def editar_carimbo(folhas, folha_id: str, manuais: dict) -> list:
    """Comando de domínio «editar_carimbo» (CB.1): a lista de folhas com os campos manuais do carimbo da folha
    trocados por `manuais` ({chave: texto}; vazio = carimbo todo automático). Não mexe na lista recebida."""
    import copy
    estranhos = sorted(set(manuais or {}) - CHAVES_EDITAVEIS)
    if estranhos:
        raise ValueError(f"campos do carimbo desconhecidos: {', '.join(estranhos)}")
    if not any(f.id == folha_id for f in folhas):
        raise ValueError(f"folha {folha_id} não existe")
    saida = []
    for f in folhas:
        if f.id == folha_id:
            f = copy.copy(f)
            f.carimbo_manual = {k: str(v) for k, v in (manuais or {}).items()}
        saida.append(f)
    return saida


def _linhas_das_celulas(rets) -> list[tuple]:
    """Arestas das células sem repetir (as vizinhas dividem lado: cada aresta é cortada nos vértices das outras)."""
    xs = sorted({round(v, 6) for r in rets for v in (r[0], r[2])})
    ys = sorted({round(v, 6) for r in rets for v in (r[1], r[3])})
    segmentos = set()
    for r in rets:
        r = tuple(round(v, 6) for v in r)
        for y in (r[1], r[3]):
            cortes = [x for x in xs if r[0] <= x <= r[2]]
            segmentos |= {((a, y), (b, y)) for a, b in zip(cortes, cortes[1:])}
        for x in (r[0], r[2]):
            cortes = [y for y in ys if r[1] <= y <= r[3]]
            segmentos |= {((x, a), (x, b)) for a, b in zip(cortes, cortes[1:])}
    # junta os pedaços contíguos da mesma reta: cada aresta sai uma vez e inteira
    horizontais: dict[float, list] = {}
    verticais: dict[float, list] = {}
    for (a, b) in segmentos:
        if a[1] == b[1]:
            horizontais.setdefault(a[1], []).append((a[0], b[0]))
        else:
            verticais.setdefault(a[0], []).append((a[1], b[1]))
    saida = []
    for fixo, trechos, horizontal in ([(y, t, True) for y, t in horizontais.items()]
                                      + [(x, t, False) for x, t in verticais.items()]):
        trechos.sort()
        ini, fim = trechos[0]
        for a, b in trechos[1:] + [(math.inf, math.inf)]:
            if a <= fim + 1e-9:
                fim = max(fim, b)
                continue
            saida.append(((ini, fixo), (fim, fixo)) if horizontal else ((fixo, ini), (fixo, fim)))
            ini, fim = a, b
    return sorted(saida)


def _quebrar(texto: str, largura: float, altura: float, fator: float = FATOR_ESCRITORIO) -> list[str]:
    """Quebra o texto em linhas que cabem na largura (estimada pela letra média)."""
    cabem = max(int((largura - 2 * FOLGA_X) / (fator * altura)), 1)
    linhas = []
    for paragrafo in texto.split("\n"):
        recuo = len(paragrafo) - len(paragrafo.lstrip(" "))
        atual = ""
        for palavra in paragrafo.split():
            if atual and len(atual) + 1 + len(palavra) > cabem:
                linhas.append(atual)
                atual = " " * recuo + palavra
            else:
                atual = (atual + " " + palavra) if atual else " " * recuo + palavra
        linhas.append(atual)
    return linhas


_TITULOS = {"ENG", "ENGO", "ENGA", "ARQ", "DR", "DRA", "PROF", "PROFA", "SR", "SRA", "TEC"}


def sigla_do_autor(autores) -> str:
    """Sigla da coluna «DES.» das revisões quando o critério «Desenhista» está vazio: as 3 primeiras letras do nome do
    primeiro autor do projeto, em maiúsculas e sem acento («Rodrigo de Almeida Bispo» → «ROD», pedido de 20/12/2026).
    Títulos como «Eng.» no começo do nome ficam de fora."""
    import unicodedata
    for autor in autores or ():
        nome = _autor(autor)[0]
        for palavra in nome.split():
            limpa = "".join(ch for ch in unicodedata.normalize("NFKD", palavra) if ch.isalpha()).upper()
            if limpa and limpa not in _TITULOS:
                return limpa[:3]
    return ""


def _autor(texto: str) -> tuple[str, str]:
    """Nome e registro de um autor: «Nome (Eng. Civil CREA …)» ou «Nome | Eng. Civil CREA …» (hipótese D-349)."""
    if "|" in texto:
        nome, reg = texto.split("|", 1)
        return nome.strip(), reg.strip()
    if texto.rstrip().endswith(")") and "(" in texto:
        k = texto.index("(")
        return texto[:k].strip(), texto[k + 1:].rstrip()[:-1].strip()
    return texto.strip(), ""


# P.7o: a primeira linha do assunto da folha do edifício (sem pavimento), como o «PILAR» da referência 011
ELEMENTO_DA_PRANCHA = {"Armação de pilares": "Pilar", "Armação de vigas": "Viga", "Armação de lajes": "Laje",
                       "Armação de fundações": "Fundação", "Escadas e reservatórios": "Escada",
                       "Formas": "Fôrmas", "Locação": "Locação", "Cargas": "Cargas",
                       "Armação de lajes protendidas": "Laje protendida", "Cortes": "Cortes",
                       "Armação de vigas protendidas": "Viga protendida",
                       "Peças pré-moldadas": "Fôrma e armadura", "Estrutura metálica": "Montagem e fabricação"}


def desenhar_escritorio(papel, dados: dict, criterios=None) -> list[ElementoCarimbo]:
    """O carimbo do escritório (P.7m5), com as medidas da referência 004. Os textos fixos são os da referência; os
    valores vêm do projeto (obra, local, proprietário, autores), da folha (data, assunto, número, formato, revisões)
    e dos critérios (escritório, desenhista, observações)."""
    from estructo.desenho import template_escritorio as te
    x0, y0 = papel.carimbo[0], papel.carimbo[1]
    esc = (papel.carimbo[2] - papel.carimbo[0]) / LARGURA_ESCRITORIO    # 1, ou menos quando o papel é pequeno
    saida: list[ElementoCarimbo] = []
    # 07/12/2026: com o template particular do escritório, os quadros, o logotipo, os dados do escritório e os rótulos
    # são os do template (desenhado à parte, `template_escritorio.carimbo`); aqui só os valores, nas células dele
    # (autores, local e logotipo 4,9 mm acima dos da referência 004; revisões em três linhas)
    modelo = te.disponivel(criterios)
    dy_alto = te.DESLOCAMENTO_QUADROS if modelo else 0.0

    def linha(a, b, campo=""):
        if modelo and campo != "observacoes":
            return
        saida.append(ElementoCarimbo("linha", [(x0 + esc * a[0], y0 + esc * a[1]), (x0 + esc * b[0], y0 + esc * b[1])],
                                     campo=campo))

    def caixa(r, campo=""):
        a, b, cx, d = r
        for p, q in (((a, b), (cx, b)), ((cx, b), (cx, d)), ((cx, d), (a, d)), ((a, d), (a, b))):
            linha(p, q, campo)

    manuais = set(dados.get("manuais", ()))

    def texto(campo, valor, x, y, largura, altura, rotulo=False, centro=False, chave=""):
        # os autores do template são os do escritório (nomes e CREA fixos no template, 07/12/2026)
        if modelo and ((rotulo and campo != "observacoes") or campo in ("faixa", "logo", "autores")):
            return
        if modelo and campo in ("autores", "local"):
            y += dy_alto
        t, h = ajustar(str(valor or ""), largura, altura, FATOR_ESCRITORIO)
        if not t:
            return
        if centro:
            x = x + (largura - len(t) * FATOR_ESCRITORIO * h) / 2
        saida.append(ElementoCarimbo("texto", [(x0 + esc * x, y0 + esc * y)], t, h * esc, campo, rotulo,
                                     manual=bool(chave) and chave in manuais))

    q = QUADROS_ESCRITORIO
    a, b, cx, d = q["faixa"]                     # a faixa cheia primeiro: as linhas ficam por cima
    if not modelo:
        saida.append(ElementoCarimbo("faixa", [(x0 + esc * a, y0 + esc * b), (x0 + esc * cx, y0 + esc * b),
                                               (x0 + esc * cx, y0 + esc * d), (x0 + esc * a, y0 + esc * d)],
                                     campo="faixa"))
    for nome, r in q.items():
        caixa(r, nome)
    texto("faixa", "PROJETO ESTRUTURAL", 2.0, 36.2, 144.0, H_NOME, centro=True)
    # data, arquivo (código da folha), assunto (título em duas linhas)
    texto("data", "DATA", 4.0, 27.5, 38.0, H_ROTULO, rotulo=True)
    texto("data", te.data_do_carimbo(dados.get("data", ""), getattr(criterios, "formato_data", "dd/mm/aaaa"))
          if modelo else dados.get("data", ""),
          9.5, 22.0, 32.5, H_VALOR, chave="data")
    texto("arquivo", "ARQ. ESTRUTURAL", 4.0, 11.7, 38.0, H_ROTULO, rotulo=True)
    codigo = str(dados.get("codigo", ""))
    if ajustar(codigo, 38.0, H_ROTULO, FATOR_ESCRITORIO)[0] != codigo and "-" in codigo:
        # 07/12/2026: o código da nomenclatura do escritório (001-SCO-PE-OBRA-PLA-FUN-LOC-R00) em duas linhas,
        # quebrado no hífen mais perto do meio, para não sair cortado com «…»
        hifens = [i for i, ch in enumerate(codigo) if ch == "-"]
        corte = min(hifens, key=lambda i: abs(i - len(codigo) / 2)) + 1
        texto("arquivo", codigo[:corte], 4.0, 7.6, 38.0, 2.0, chave="codigo")
        texto("arquivo", codigo[corte:], 4.0, 4.6, 38.0, 2.0, chave="codigo")
    else:
        texto("arquivo", codigo, 4.0, 5.0, 38.0, H_ROTULO, chave="codigo")
    texto("assunto", "ASSUNTO", 46.0, 27.5, 100.0, H_ROTULO, rotulo=True)
    titulo = (list(dados.get("titulo", [])) + ["", "", ""])[:3]
    texto("assunto", titulo[0].upper(), 59.7, 21.8, 86.3, H_VALOR, chave="titulo")
    texto("assunto", titulo[1].upper(), 66.8, 16.5, 79.2, H_VALOR, chave="titulo")
    if titulo[2]:          # EO.4: «ARM. POSITIVA»; fôrmas: «QUANTITATIVOS/DET. TÍPICO» (na linha da escala)
        texto("assunto", titulo[2].upper(), 66.8, 9.0, 79.2, H_VALOR, chave="titulo")
    escala = str(dados.get("escala", ""))
    # folha de uma escala só (fôrmas): a escala na terceira linha; a de armação não a escreve (referências 005, 028)
    if escala.startswith("1:") and not dados.get("armadura") and not titulo[2]:
        texto("assunto", f"ESCALA {escala}", 66.8, 9.0, 79.2, H_VALOR, chave="escala")
    elif escala and "escala" in manuais and not titulo[2]:     # CB.1: a escala escrita à mão sai como foi escrita
        texto("assunto", escala.upper(), 66.8, 9.0, 79.2, H_VALOR, chave="escala")
    # folha: número grande, traço e formato
    texto("folha", "FOLHA", 150.0, 38.3, 23.0, H_ROTULO, rotulo=True)
    texto("folha", dados.get("numero", ""), 149.5, 21.4, 30.0, H_FOLHA, chave="numero")     # o número em 8 mm, como na referência
    linha((160.4, 17.7), (169.4, 17.7), "folha")
    texto("folha", f"FORMATO {dados.get('formato', '')}", 151.0, 4.2, 22.0, 2.0, chave="formato")
    # autores: nome grande, registro embaixo e a linha da assinatura
    texto("autores", "AUTOR DO PROJETO", 4.0, 69.3, 169.0, H_ROTULO, rotulo=True)
    for k, autor in enumerate(dados.get("autores_lista", [])[:2]):
        nome, reg = _autor(autor)
        texto("autores", nome.upper(), 9.2, 63.0 - 12.5 * k, 98.0, H_NOME, chave="autores_lista")
        texto("autores", reg.upper(), 19.7, 58.5 - 12.5 * k, 88.0, H_ROTULO, chave="autores_lista")
        linha((109.2, 60.2 - 12.6 * k), (169.4, 60.2 - 12.6 * k), "autores")
    # local, proprietário e CPF/CNPJ
    texto("local", "LOCAL:", 5.8, 114.3, 16.0, H_ROTULO, rotulo=True)
    for k, l in enumerate(_quebrar(dados.get("endereco", ""), 151.0, H_VALOR)[:3]):
        texto("local", l, 21.8, 112.4 - 5.1 * k, 151.0, H_VALOR, chave="endereco")
    linha((5.2, 98.9), (169.4, 98.9), "local")
    texto("local", "PROPRIETÁRIO:", 5.8, 92.8, 34.0, H_ROTULO, rotulo=True)
    texto("local", str(dados.get("cliente", "")).upper(), 39.8, 92.6, 133.0, H_NOME, chave="cliente")
    texto("local", "CPF/CNPJ:", 9.6, 78.4, 24.0, H_ROTULO, rotulo=True)
    texto("local", dados.get("documento_cliente", ""), 33.9, 78.4, 60.0, H_ROTULO, chave="documento_cliente")
    # quadro do logotipo: o escritório em três linhas centradas (o logotipo em imagem fica para depois, D-349)
    nome, endereco, contato = (list(dados.get("escritorio", [])) + ["", "", ""])[:3]
    texto("logo", nome.upper(), 2.0, 143.0, 171.0, 6.0, centro=True, chave="escritorio")
    texto("logo", endereco, 2.0, 132.5, 171.0, H_VALOR, centro=True, chave="escritorio")
    texto("logo", contato, 2.0, 127.0, 171.0, H_VALOR, centro=True, chave="escritorio")
    # revisões: cabeçalho embaixo, linhas 00 a 04 subindo
    base, topo_cab, passo, n = te.REVISOES if modelo else REVISOES_ESCRITORIO
    ys = [base, topo_cab] + [topo_cab + passo * (k + 1) for k in range(n)]
    for y in ys:
        linha((0.0, y), (LARGURA_ESCRITORIO, y), "revisoes")
    for _, xa, _xb in COLUNAS_ESCRITORIO:
        linha((xa, base), (xa, ys[-1]), "revisoes")
    linha((LARGURA_ESCRITORIO, base), (LARGURA_ESCRITORIO, ys[-1]), "revisoes")
    for rot, xa, xb in COLUNAS_ESCRITORIO:
        texto("revisoes", rot, xa + 5.1 if rot == "REV" else xa + 4.1 if rot == "DES." else xa + 3.0
              if rot == "DESCRIÇÃO" else xa + 9.1, base + 2.8, xb - xa, H_ROTULO, rotulo=True)
    revisoes = list(dados.get("revisoes", []))
    if modelo:
        revisoes = revisoes[-n:]                 # o template tem três linhas: as três últimas revisões
    # 20/12/2026 (Eng. Rodrigo: «verifique os alinhamentos de texto no carimbo; a data da revisão está desalinhada»):
    # com o template, as colunas são as linhas verticais dele (a DATA começa depois da 151 da referência 004 e a data
    # passava por cima da linha); REV, DES. e DATA centrados na célula pela largura real da Romans
    colunas = te.colunas_das_revisoes() if modelo else ()
    if len(colunas) == len(COLUNAS_ESCRITORIO) + 1:
        celulas = list(zip(colunas, colunas[1:]))
    else:
        celulas = [(xa, xb) for _r, xa, xb in COLUNAS_ESCRITORIO]

    def centrado(valor, celula, y, chave):
        from estructo.desenho import fonte_romans as fr
        t = str(valor or "")
        if not t:
            return
        xa, xb = celula
        h = H_REVISAO
        largura = fr.largura_do_texto(t, h)
        util = (xb - xa) - 2 * FOLGA_CENTRADO
        if largura > util:                      # não cabe: encolhe até caber entre as linhas
            h, largura = h * util / largura, util
        saida.append(ElementoCarimbo("texto", [(x0 + esc * (xa + (xb - xa - largura) / 2), y0 + esc * y)], t,
                                     h * esc, "revisoes", False, manual=chave in manuais))
    for k in range(n):
        y = topo_cab + passo * k + 1.5
        if modelo:
            if k < len(revisoes):
                centrado(str(revisoes[k][0]).lstrip("R") or f"{k:02d}", celulas[0], y, "revisoes")
        else:
            texto("revisoes", f"{k:02d}", 6.3, y, 8.7, H_REVISAO)
        if k < len(revisoes):
            _rot, data, descricao = revisoes[k]
            if modelo:
                centrado(dados.get("desenhista", ""), celulas[1], y, "desenhista")
                texto("revisoes", str(descricao).upper(), celulas[2][0] + 3.0, y, celulas[2][1] - celulas[2][0] - 3.0,
                      H_REVISAO, chave="revisoes")
                centrado(data, celulas[3], y, "revisoes")
            else:
                texto("revisoes", dados.get("desenhista", ""), 19.4, y, 10.6, H_REVISAO, chave="desenhista")
                texto("revisoes", str(descricao).upper(), 33.0, y, 118.0, H_REVISAO, chave="revisoes")
                texto("revisoes", data, 153.5, y, 21.5, H_REVISAO, chave="revisoes")
    # observações (só na armação)
    obs = dados.get("observacoes", "")
    if obs:
        alt = altura_escritorio(criterios)
        oy0, oy1 = alt + 2.0, alt + ALTURA_OBSERVACOES
        caixa((0.0, oy0, LARGURA_ESCRITORIO, oy1), "observacoes")
        texto("observacoes", "OBSERVAÇÕES:", 2.8, oy1 - 7.1, 170.0, H_OBSERVACAO, rotulo=True)
        y = oy1 - 14.9
        for k, paragrafo in enumerate(obs.split("\n")):
            if k and not paragrafo.startswith(" "):
                y -= 1.6                            # o espaço entre os itens da referência
            for l in _quebrar(paragrafo, LARGURA_ESCRITORIO - 2.8, H_OBSERVACAO):
                if y < oy0 + 1.0:
                    break
                texto("observacoes", l, 2.8, y, LARGURA_ESCRITORIO - 2.8, H_OBSERVACAO, chave="observacoes")
                y -= 4.6
    return saida


# MET.22e: a faixa no pé do A3 e do A4 da fabricação metálica. célula: (rótulo, x0, y0, x1, y1) em mm de uma faixa de 265 × 24
FAIXA: dict[str, tuple[str, float, float, float, float]] = {
    "obra": ("OBRA", 0.0, 16.0, 125.0, 24.0), "autores_lista": ("AUTOR DO PROJETO", 125.0, 16.0, 240.0, 24.0),
    "cliente": ("PROPRIETÁRIO", 0.0, 8.0, 125.0, 16.0), "codigo": ("ARQUIVO", 125.0, 8.0, 195.0, 16.0),
    "data": ("DATA", 195.0, 8.0, 220.0, 16.0), "revisao": ("REVISÃO", 220.0, 8.0, 240.0, 16.0),
    "titulo": ("ASSUNTO", 0.0, 0.0, 195.0, 8.0), "escala": ("ESCALA", 195.0, 0.0, 220.0, 8.0),
    "formato": ("FORMATO", 220.0, 0.0, 240.0, 8.0), "numero": ("FOLHA", 240.0, 0.0, 265.0, 24.0),
}


def desenhar_faixa(papel, dados: dict) -> list[ElementoCarimbo]:
    x0, y0, x1, y1 = papel.carimbo
    sx, sy = (x1 - x0) / 265.0, (y1 - y0) / 24.0
    cel = {k: (x0 + a * sx, y0 + b * sy, x0 + c * sx, y0 + d * sy) for k, (_r, a, b, c, d) in FAIXA.items()}
    saida = [ElementoCarimbo("linha", [a, b]) for a, b in _linhas_das_celulas(list(cel.values()))]
    manuais = set(dados.get("manuais", ()))
    for campo, (rotulo, *_r) in FAIXA.items():
        a, b, c, d = cel[campo]
        valor = dados.get(campo, "")
        if campo == "titulo":
            valor = " - ".join(x for x in valor if x)
        elif campo == "autores_lista":
            valor = " / ".join(_autor(x)[0] for x in valor)
        elif campo == "revisao":
            valor = "" if valor == "—" else valor                # ainda não emitida
        t, h = ajustar(rotulo, c - a, 1.5, FATOR_ESCRITORIO)
        saida.append(ElementoCarimbo("texto", [(a + FOLGA_X, d - 1.0 - h)], t, h, campo, True))
        grande = campo == "numero"
        t, h = ajustar(str(valor or "").upper(), c - a, H_FOLHA if grande else H_VALOR if campo == "titulo" else H_ROTULO, FATOR_ESCRITORIO)
        if t:
            x = (a + c - len(t) * FATOR_ESCRITORIO * h) / 2 if grande else a + FOLGA_X
            saida.append(ElementoCarimbo("texto", [(x, (b + d - h) / 2 if grande else b + 1.2)], t, h, campo, manual=campo in manuais))
    return saida


def desenhar(papel, dados: dict, criterios=None) -> list[ElementoCarimbo]:
    """Linhas e textos do carimbo no papel (mm): o do escritório (P.7m5) ou o provisório (P.7b)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    if papel.faixa:
        return desenhar_faixa(papel, dados)
    if c.modelo_carimbo == "Escritório":
        return desenhar_escritorio(papel, dados, c)
    cel = celulas(papel)
    x0, y0, x1, y1 = papel.carimbo
    sx, sy = (x1 - x0) / LARGURA_BASE, (y1 - y0) / ALTURA_BASE
    rets = list(cel.values())
    # linhas da tabela de revisões: a do cabeçalho e as das revisões, de cima para baixo, até o pé da célula
    rx0, ry0, rx1, ry1 = cel["revisoes"]
    topo_tabela = ry1 - ALTURA_ROTULO - 2.0
    n_linhas = max(int((topo_tabela - ry0 + 1e-9) // (LINHA_REVISAO * sy)), 1)
    passo = (topo_tabela - ry0) / n_linhas          # as linhas enchem a célula até o pé
    for k in range(n_linhas):
        for _, a, b in COLUNAS_REVISOES:
            rets.append((x0 + a * sx, topo_tabela - (k + 1) * passo, x0 + b * sx, topo_tabela - k * passo))
    saida = [ElementoCarimbo("linha", [a, b]) for a, b in _linhas_das_celulas(rets)]

    manuais = set(dados.get("manuais", ()))

    def texto(campo, valor, x, y, largura, altura, rotulo=False):
        t, h = ajustar(valor, largura, altura)
        if t:
            saida.append(ElementoCarimbo("texto", [(x, y)], t, h, campo, rotulo,
                                         manual=not rotulo and campo in manuais))

    for campo, (rotulo, *_r) in LAYOUT.items():
        a, b, cx, d = cel[campo]
        texto(campo, rotulo, a + FOLGA_X, d - 1.0 - ALTURA_ROTULO, cx - a, ALTURA_ROTULO, rotulo=True)
        if campo == "revisoes":
            continue
        if campo == "titulo":
            h = c.altura_titulo_carimbo
            for k, linha in enumerate(dados["titulo"][:2]):
                texto(campo, linha, a + FOLGA_X, b + FOLGA_Y + (1 - k) * (h + 2.0), cx - a, h)
        else:
            texto(campo, str(dados.get(campo, "")), a + FOLGA_X, b + FOLGA_Y, cx - a, c.altura_texto_carimbo)
    # cabeçalho e linhas da tabela de revisões (as mais recentes em cima)
    h = min(c.altura_texto_carimbo, passo - 2.0)
    linhas = [tuple(n for n, _, _ in COLUNAS_REVISOES)] + list(reversed(dados.get("revisoes", [])))[: n_linhas - 1]
    for k, linha in enumerate(linhas):
        base = topo_tabela - (k + 1) * passo + (passo - h) / 2
        for valor, (_, a, b) in zip(linha, COLUNAS_REVISOES):
            texto("revisoes", str(valor), x0 + a * sx + FOLGA_X, base, (b - a) * sx, h)
    return saida
