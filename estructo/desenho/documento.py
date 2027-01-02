"""Documento de desenho do editor gráfico (P.1a, ADR-0007). Sem Qt.

O editor gráfico é um só, com uma aplicação por tipo de documento (decisão 1 do ADR-0007): planta de fôrmas, detalhe
típico, armaduras por elemento, punção e prancha. Este módulo é o dado comum a todos eles:

- `tipo`: escolhe a aplicação e a tabela de conversão de camadas ("formas" ou "armaduras", `estructo.desenho.camadas`;
  a tabela nunca se aplica de forma global, PLANEJAMENTO 13.5);
- `escala`: N de 1:N. A geometria fica em metros do objeto desenhado (ADR-0001); textos e símbolos ficam em mm de
  papel e chegam ao modelo multiplicados por N/1000 (`estructo.planta.altura_no_modelo`);
- `niveis`: números de nível com nome, visibilidade e trava. O nível é o que o arquivo único de conversão (F.5) leva
  à cor ou pena impressa e à camada do DXF;
- `objetos`: cada um num nível, com uma primitiva (linha, polilinha, círculo, arco, as mesmas do detalhe típico) ou
  uma anotação (`DesenhoPlanta`: texto, cota, hachura, nota...) ou um ferro (`ferro_desenho.Ferro`, P.3d1).

Os dados do Estructo são a fonte e o DXF é saída (decisão 2): o documento não guarda nada do CAD que não se refaça.
A planta de fôrmas continua montada pelo modelo (`estructo.planta`); o documento dela só carrega tipo, escala e níveis
até a P.1e. O detalhe típico vira documento sem perda (`de_detalhe` e `para_detalhe`), o que a P.2 usa para editar a
biblioteca no editor.

Hipótese D-134: o detalhe típico usa a tabela de fôrmas, porque a biblioteca do escritório mistura fôrmas e
armaduras e os ferros só existem como objeto na P.3.
"""
from __future__ import annotations

import copy
import math
import uuid
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from estructo.desenho import detalhes_tipicos as dt

FORMATO = "estructo-documento-desenho"
VERSAO_FORMATO = 1
# tipo de documento → tabela de camadas (estructo.desenho.camadas.TIPOS_DESENHO) e nome mostrado
TIPOS_DOCUMENTO: dict[str, tuple[str, str]] = {
    "planta_formas": ("formas", "Planta de fôrmas"),
    "detalhe_tipico": ("formas", "Detalhe típico"),          # hipótese D-134
    "armadura_viga": ("armaduras", "Armadura de viga"),
    "armadura_pilar": ("armaduras", "Armadura de pilar"),
    "armadura_laje": ("armaduras", "Armadura de laje"),
    "armadura_fundacao": ("armaduras", "Armadura de fundação"),
    "armadura_muro": ("armaduras", "Armadura de muro"),
    "armadura_escada": ("armaduras", "Armadura de escada"),      # P.6g2
    "armadura_piscina": ("armaduras", "Armadura de piscina"),    # PS.5b
    "forma_piscina": ("formas", "Fôrma de piscina"),            # PS.5i: planta de fôrmas cotada, com níveis
    "armadura_consolo": ("armaduras", "Armadura de consolo"),    # P.12e1c2
    "armadura_calice": ("armaduras", "Armadura de cálice"),      # PRE.14
    "forma_pre_moldado": ("formas", "Fôrma de peça pré-moldada"),      # PRE.4
    "estrutura_metalica": ("formas", "Estrutura metálica"),            # MET.22
    "puncao": ("armaduras", "Punção"),
    "prancha": ("armaduras", "Prancha"),
    "perspectiva": ("formas", "Perspectiva"),                # G.10: as perspectivas da estrutura (imagens)
    "corte_esquematico": ("formas", "Corte esquemático"),    # 27/11/2026: o corte do edifício na folha de fôrmas
    "corte_edificio": ("formas", "Corte do edifício"),       # EO.2 (07/12/2026): a folha de cortes do edifício
    "tabela_consumo": ("formas", "Consumo previsto de materiais"),   # 07/12/2026: a tabela da planta, sobre o carimbo
    "notas_formas": ("formas", "Notas de fôrmas"),          # 07/12/2026: as notas do template do escritório
    "simbologia_formas": ("formas", "Simbologia"),          # 07/12/2026: a simbologia do template do escritório
    "locacao_geral": ("formas", "Locação geral dos eixos"),  # EO.3 (07/12/2026): eixos em relação ao terreno (002)
    "planta_cargas": ("formas", "Tabela geral de cargas"),   # 13/12/2026: planta de cargas do TQS na locação
    "grelha_tqs": ("formas", "Desenho da grelha"),          # GR.1 (15/12/2026): o GRE####.DWG do TQS, só leitura
    # 04/12/2026: chamada de detalhe ampliado na folha (`chamada_detalhe`), com a tabela de camadas do original
    "ampliado_formas": ("formas", "Detalhe ampliado de fôrmas"),
    "ampliado_armaduras": ("armaduras", "Detalhe ampliado de armaduras"),
}
NIVEL_PADRAO = 1                   # o nível vai à cor e à pena (1 a 255, como o índice ACI; D-136)
NIVEL_MIN, NIVEL_MAX = 1, 255
ESCALA_MIN, ESCALA_MAX = 1, 1000


def _novo_id() -> str:
    return uuid.uuid4().hex[:12]


class DocumentoInvalido(ValueError):
    pass


@dataclass
class NivelDesenho:
    numero: int = NIVEL_PADRAO
    nome: str = "Geral"
    visivel: bool = True
    travado: bool = False          # travado: aparece mas não se seleciona nem se edita


@dataclass
class ObjetoDesenho:
    """Um objeto do desenho: `primitiva` (dt.Primitiva), `anotacao` (elementos.DesenhoPlanta), `ferro`
    (ferro_desenho.Ferro) ou `tabela` (relacao_ferros.TabelaFerros, P.3g2), um só."""
    nivel: int = NIVEL_PADRAO
    primitiva: Any = None
    anotacao: Any = None
    id: str = field(default_factory=_novo_id)
    ferro: Any = None
    tabela: Any = None             # relacao_ferros.TabelaFerros (P.3g2)
    # o ferro como CONJUNTO (pedido do Eng. Rodrigo, 23/11/2026): desenho na elevação, croqui, barras no corte, textos e
    # faixa de uma posição levam a mesma chave («N1»); apagar um deles apaga os outros (`comandos_documento.apagar_
    # conjunto`). Mais de uma chave separadas por «|» (a chamada «3 ø 16» de uma camada do corte com N1 e N4): o objeto
    # só sai quando todas as posições dele saem. "" = solto
    conjunto: str = ""


def posicao_travada(o: ObjetoDesenho, travadas) -> bool:
    """T.7: o objeto é de uma posição (N) travada: o ferro pela marca, os textos e faixas pelo conjunto («N3|N4»)."""
    if o.ferro is not None and o.ferro.marca in travadas:
        return True
    chaves = {k for k in (o.conjunto or "").split("|") if k}
    return any(k == f"N{n}" for k in chaves for n in travadas)


def geometria(o: ObjetoDesenho):
    """A primitiva que desenha o objeto: a própria, ou o eixo do ferro como polilinha (as curvas das dobras ficam para
    o desenho do ferro, P.3d2). None para anotação."""
    if o.primitiva is not None:
        return o.primitiva
    if o.ferro is not None:
        return dt.Primitiva("Polilinha", [tuple(p) for p in o.ferro.pontos], fechada=bool(o.ferro.fechada))
    return None


# P.7j: o ciclo de verificação do detalhe (PLANEJAMENTO 11.3; «aprovada» entra com o ato registrado, depois)
ESTADOS_VERIFICACAO = ("Gerada", "Editada", "Necessita verificação", "Verificada")


@dataclass
class DocumentoDesenho:
    tipo: str = "detalhe_tipico"
    nome: str = ""
    escala: int = dt.ESCALA_PADRAO
    niveis: list = field(default_factory=lambda: [NivelDesenho()])   # NivelDesenho
    objetos: list = field(default_factory=list)                     # ObjetoDesenho
    id: str = field(default_factory=_novo_id)
    # P.6a3a: o documento feito por uma aplicação (sapata...) guarda os dados dela, em JSON, e os IDs dos objetos que
    # ela gerou: {"tipo": "sapata", "dados": {...}, "objetos": [...]}; vazio no documento desenhado à mão
    aplicacao: dict = field(default_factory=dict)
    revisao: int = 0                   # P.7a: contagem do histórico (H.4) quando o documento mora no projeto (D-262)
    # P.7i (DOC-15): o pavimento do detalhe no projeto, para a árvore (pastas por pavimento e categoria); vazio = do
    # edifício (pilares, fundações, contenções) ou sem pavimento
    pavimento_id: str = ""
    # P.7j (DOC-17, ciclo da 11.3): gerada → editada → necessita verificação → verificada (`desenho/verificacao.py`)
    verificacao: str = "Gerada"
    # P.7n: elementos iguais num detalhe só («B40=B41» na prancha 005 do escritório): quantos elementos o detalhe vale.
    # A tabela geral da folha mostra «(X2)» no título e conta as barras dos dois; o desenho não muda
    multiplicador: int = 1
    # Detalhar elementos (P.15a): o cálculo refeito daria outro desenho, mas o detalhe foi editado ou verificado e não foi
    # sobrescrito; fica marcado até ser refeito pelo cálculo ou gerado de novo igual
    desatualizado: bool = False
    # menu Arquivo do editor de armaduras (Eng. Rodrigo, 23/11/2026): a pasta da árvore escolhida ao salvar; vazio = a
    # pasta do tipo (`arvore_detalhes.PASTA_DO_TIPO`)
    pasta: str = ""
    # pedido de 25/11/2026: a folha de onde o detalhe foi tirado (tarja «Desenho fora do projeto»), para o botão direito
    # «Voltar para a folha de origem» na árvore; vazio quando o detalhe está numa folha ou nunca esteve
    folha_de_origem: str = ""
    # BIM.8 (28/11/2026): onde o detalhe fica no modelo, gravado ao gerar (`bim.posicao_detalhe`): {"elementos":
    # [{"id", "x", "y", "angulo" (rad), "z" (m, acima da cota da ocorrência da planta)}]}, um por elemento do detalhe
    # (os igualados «S4=S7» levam todos); vazio = detalhe desenhado à mão ou de antes, o IFC encaixa pela caixa (D-930)
    posicao_modelo: dict = field(default_factory=dict)
    # T.7 (29/11/2026): o detalhe com a armadura importada do TQS levado ao editor (`tqs.editor.levar_ao_editor`):
    # {"tipo": "viga"..., "elemento": id, "face": "", "posicoes": [N conferidas], "travadas": [N divergentes]}.
    # As posições conferidas viram ferros livres do editor (origem "tqs"); as divergentes (T.6b) continuam travadas
    # (`editaveis` não as entrega). Vazio = detalhe do cálculo do Estructo ou do TQS ainda travado inteiro
    tqs_editor: dict = field(default_factory=dict)
    # TK.4c (D-3650): as posições que vieram mudadas do Tekla, para o 3D, o IFC e o reenvio (`colisao.armadura_tekla`); o detalhe refeito pelo
    # cálculo nasce sem elas
    armadura_tekla: dict = field(default_factory=dict)

    @property
    def tabela_camadas(self) -> str:
        """"formas" ou "armaduras": qual tabela de conversão de camadas vale para este desenho."""
        return TIPOS_DOCUMENTO[self.tipo][0]

    def nivel(self, numero: int) -> NivelDesenho | None:
        return next((n for n in self.niveis if n.numero == numero), None)

    def visiveis(self) -> list[ObjetoDesenho]:
        """Os objetos dos níveis visíveis, na ordem do documento (a ordem é a de desenho)."""
        ligados = {n.numero for n in self.niveis if n.visivel}
        return [o for o in self.objetos if o.nivel in ligados]

    def editaveis(self) -> list[ObjetoDesenho]:
        """Os que a seleção pode pegar: nível visível e não travado, fora das posições travadas do TQS (T.7)."""
        livres = {n.numero for n in self.niveis if n.visivel and not n.travado}
        travadas = set((self.tqs_editor or {}).get("travadas") or ())
        return [o for o in self.objetos if o.nivel in livres and not (travadas and posicao_travada(o, travadas))]


# --- validação ------------------------------------------------------------------------------------------------------
def _inteiro(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validar(doc: DocumentoDesenho, objetos=None) -> list[str]:
    """Erros do documento. Com `objetos` (IDs), as regras de cada objeto só se conferem nesses (os outros já estavam
    válidos: é o caminho do histórico depois de cada ação, P.1e3); as regras do documento inteiro (níveis, IDs
    repetidos) valem sempre."""
    from estructo.modelo.elementos import DesenhoPlanta, validar_desenho
    erros = []
    if doc.tipo not in TIPOS_DOCUMENTO:
        erros.append(f"tipo de documento desconhecido ({doc.tipo})")
    if not isinstance(doc.nome, str) or not isinstance(doc.id, str) or not doc.id:
        erros.append("nome e identificador do documento são texto")
    if not _inteiro(doc.escala) or not ESCALA_MIN <= doc.escala <= ESCALA_MAX:
        erros.append(f"escala de 1:{ESCALA_MIN} a 1:{ESCALA_MAX}")
    if not doc.niveis:
        erros.append("o documento precisa de ao menos um nível")
    numeros = [n.numero for n in doc.niveis]
    if any(not _inteiro(k) or not NIVEL_MIN <= k <= NIVEL_MAX for k in numeros):
        erros.append(f"número de nível deve ser inteiro de {NIVEL_MIN} a {NIVEL_MAX}")
    if len(set(numeros)) != len(numeros):
        erros.append("número de nível repetido")
    for n in doc.niveis:
        if not isinstance(n.nome, str) or not n.nome.strip():
            erros.append(f"nível {n.numero}: sem nome")
        if not isinstance(n.visivel, bool) or not isinstance(n.travado, bool):
            erros.append(f"nível {n.numero}: visível e travado são sim ou não")
    if not isinstance(doc.desatualizado, bool):
        erros.append("desatualizado deve ser sim ou não")
    if not _inteiro(doc.multiplicador) or doc.multiplicador < 1:
        erros.append("multiplicador do documento (elementos iguais) deve ser inteiro positivo")
    if not isinstance(doc.pavimento_id, str):
        erros.append("pavimento do documento deve ser texto")
    if not isinstance(doc.pasta, str):
        erros.append("pasta do documento deve ser texto")
    if not isinstance(doc.folha_de_origem, str):
        erros.append("folha de origem do documento deve ser texto")
    te = doc.tqs_editor
    if not isinstance(te, dict) or (te and not all(
            isinstance(te.get(k), list) and all(_inteiro(n) and n >= 1 for n in te[k]) for k in ("posicoes", "travadas"))):
        erros.append("detalhe do TQS no editor: posições e travadas são listas de N")
    if doc.verificacao not in ESTADOS_VERIFICACAO:
        erros.append(f"verificação do documento: uma de {', '.join(ESTADOS_VERIFICACAO)}")
    if not isinstance(doc.aplicacao, dict):
        erros.append("aplicação do documento deve ser um dicionário")
    elif doc.aplicacao and not (isinstance(doc.aplicacao.get("tipo"), str)
                                and isinstance(doc.aplicacao.get("objetos", []), list)):
        erros.append("aplicação do documento: tipo (texto) e objetos (lista de IDs)")
    ids = [o.id for o in doc.objetos]
    if not all(isinstance(k, str) and k for k in ids):
        erros.append("identificador de objeto deve ser texto")
    if len(set(ids)) != len(ids):
        erros.append("identificador de objeto repetido")
    validos = set(numeros)
    pedidos = None if objetos is None else set(objetos)
    conferir = doc.objetos if pedidos is None else [o for o in doc.objetos if o.id in pedidos]
    for o in conferir:
        if o.nivel not in validos:
            erros.append(f"objeto {o.id}: nível {o.nivel} não existe")
        if not isinstance(o.conjunto, str):
            erros.append(f"objeto {o.id}: conjunto do ferro deve ser texto")
        if sum(x is not None for x in (o.primitiva, o.anotacao, o.ferro, o.tabela)) != 1:
            erros.append(f"objeto {o.id}: uma primitiva, uma anotação, um ferro ou uma tabela, um só "
                         "(não as duas nem nenhuma)")
        elif o.tabela is not None:
            from estructo.desenho.relacao_ferros import validar_tabela
            erros.extend(f"objeto {o.id}: {m}" for m in validar_tabela(o.tabela))
        elif o.ferro is not None:
            from estructo.desenho.ferro_desenho import validar_ferro
            erros.extend(f"objeto {o.id}: {m}" for m in validar_ferro(o.ferro))
        elif o.primitiva is not None:
            if not isinstance(o.primitiva, dt.Primitiva):
                erros.append(f"objeto {o.id}: primitiva inválida")
            else:
                erros.extend(f"objeto {o.id}: {m}" for m in dt.validar_primitiva(o.primitiva))
        elif not isinstance(o.anotacao, DesenhoPlanta) or o.anotacao.tipo == "Detalhe":
            erros.append(f"objeto {o.id}: anotação inválida")
        else:
            erros.extend(f"objeto {o.id}: {p.mensagem}" for p in validar_desenho(o.anotacao, "anotacao"))
    return erros


# --- dicionário (gravação estrita, como o arquivo do projeto) --------------------------------------------------------
def para_dict(doc: DocumentoDesenho) -> dict[str, Any]:
    erros = validar(doc)
    if erros:
        raise DocumentoInvalido("; ".join(erros))
    dados = asdict(doc)
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, **dados}


_NOMES_DOS_CAMPOS: dict[type, frozenset[str]] = {}


def _nomes_dos_campos(classe) -> frozenset[str]:
    """I9 (11/12/2026, desempenho): os nomes dos campos da classe, guardados (`fields` custava 1,9 s ao abrir os 509
    documentos do OBRA-7, 168 mil objetos)."""
    nomes = _NOMES_DOS_CAMPOS.get(classe)
    if nomes is None:
        nomes = _NOMES_DOS_CAMPOS[classe] = frozenset(f.name for f in fields(classe))
    return nomes


def _construir(classe, dados, caminho: str):
    if not isinstance(dados, dict):
        raise DocumentoInvalido(f"{caminho}: esperado objeto")
    desconhecidos = dados.keys() - _nomes_dos_campos(classe)
    if desconhecidos:
        raise DocumentoInvalido(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    try:
        return classe(**dados)
    except TypeError as erro:
        raise DocumentoInvalido(f"{caminho}: {erro}") from erro


def _pontos(lista, caminho: str) -> list:
    if not isinstance(lista, list):
        raise DocumentoInvalido(f"{caminho}: esperada lista de pontos")
    if all(type(p) is list for p in lista):          # I9 (11/12/2026): o caso do arquivo (JSON), sem o teste por ponto
        return list(map(tuple, lista))
    return [tuple(p) if isinstance(p, list) else p for p in lista]


def de_dict(dados: dict[str, Any]) -> DocumentoDesenho:
    from estructo.modelo.elementos import DesenhoPlanta
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise DocumentoInvalido("não é um documento de desenho do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise DocumentoInvalido(f"versão {dados.get('versao_formato')} não suportada")
    dados = {k: v for k, v in dados.items() if k not in ("formato", "versao_formato")}
    niveis = [_construir(NivelDesenho, n, f"niveis[{k}]") for k, n in enumerate(dados.pop("niveis", []) or [])]
    objetos = []
    for k, o in enumerate(dados.pop("objetos", []) or []):
        obj = _construir(ObjetoDesenho, o, f"objetos[{k}]")
        if obj.primitiva is not None:
            obj.primitiva = _construir(dt.Primitiva, obj.primitiva, f"objetos[{k}].primitiva")
            obj.primitiva.pontos = _pontos(obj.primitiva.pontos, f"objetos[{k}].primitiva.pontos")
        if obj.anotacao is not None:
            obj.anotacao = _construir(DesenhoPlanta, obj.anotacao, f"objetos[{k}].anotacao")
            obj.anotacao.pontos = _pontos(obj.anotacao.pontos, f"objetos[{k}].anotacao.pontos")
        if obj.ferro is not None:
            from estructo.desenho.ferro_desenho import de_dict as ferro_de_dict
            try:
                obj.ferro = ferro_de_dict(obj.ferro, f"objetos[{k}].ferro")
            except (ValueError, TypeError) as erro:
                raise DocumentoInvalido(str(erro)) from erro
        if obj.tabela is not None:
            from estructo.desenho.relacao_ferros import tabela_de_dict
            try:
                obj.tabela = tabela_de_dict(obj.tabela, f"objetos[{k}].tabela")
            except (ValueError, TypeError) as erro:
                raise DocumentoInvalido(str(erro)) from erro
        objetos.append(obj)
    doc = _construir(DocumentoDesenho, dados, "documento")
    doc.niveis, doc.objetos = niveis, objetos
    erros = validar(doc)
    if erros:
        raise DocumentoInvalido("; ".join(erros))
    return doc


# --- detalhe típico ↔ documento -------------------------------------------------------------------------------------
def de_detalhe(detalhe: dt.DetalheTipico) -> DocumentoDesenho:
    """O detalhe da biblioteca como documento: mesma escala, conteúdo e níveis (sem níveis gravados, tudo no nível
    padrão, D-137)."""
    conteudo = [*((p, None, None) for p in detalhe.primitivas), *((None, a, None) for a in detalhe.anotacoes),
                *((None, None, f) for f in detalhe.ferros)]
    niveis_obj = detalhe.nivel_objetos or [NIVEL_PADRAO] * len(conteudo)
    objetos = [ObjetoDesenho(n, copy.deepcopy(p), copy.deepcopy(a), ferro=copy.deepcopy(f))
               for (p, a, f), n in zip(conteudo, niveis_obj)]
    niveis = [NivelDesenho(int(n), str(nome)) for n, nome in detalhe.niveis] or [NivelDesenho()]
    return DocumentoDesenho(tipo="detalhe_tipico", nome=detalhe.nome, escala=detalhe.escala, niveis=niveis,
                            objetos=objetos, id=detalhe.id)


def para_detalhe(doc: DocumentoDesenho, categoria: str, descricao: str = "") -> dt.DetalheTipico:
    """De volta para a biblioteca (primitivas, anotações e ferros na ordem do documento). Só o detalhe típico. A tabela
    de ferros e o resumo de aço (P.3g2) são da folha e não vão para a biblioteca (D-147)."""
    if doc.tipo != "detalhe_tipico":
        raise DocumentoInvalido(f"{TIPOS_DOCUMENTO.get(doc.tipo, (None, doc.tipo))[1]} não vai para a biblioteca")
    detalhe = dt.DetalheTipico(nome=doc.nome, categoria=categoria, escala=doc.escala, descricao=descricao,
                               primitivas=[copy.deepcopy(o.primitiva) for o in doc.objetos if o.primitiva is not None],
                               anotacoes=[copy.deepcopy(o.anotacao) for o in doc.objetos if o.anotacao is not None],
                               id=doc.id, ferros=[copy.deepcopy(o.ferro) for o in doc.objetos if o.ferro is not None])
    # P.2b (D-137): os níveis vão junto; só o nível 1 "Geral" com tudo nele grava listas vazias (formato antigo)
    niveis = [[n.numero, n.nome] for n in doc.niveis]
    por_objeto = ([o.nivel for o in doc.objetos if o.primitiva is not None]
                  + [o.nivel for o in doc.objetos if o.anotacao is not None]
                  + [o.nivel for o in doc.objetos if o.ferro is not None])
    if niveis != [[NIVEL_PADRAO, NivelDesenho().nome]] or any(v != NIVEL_PADRAO for v in por_objeto):
        detalhe.niveis, detalhe.nivel_objetos = niveis, por_objeto
    erros = dt.validar_detalhe(detalhe)
    if erros:
        raise DocumentoInvalido("; ".join(erros))
    return detalhe


# --- caixa ---------------------------------------------------------------------------------------------------------
def caixa_objeto(o: ObjetoDesenho) -> tuple[float, float, float, float] | None:
    """Caixa (xmin, ymin, xmax, ymax) em m de um objeto: pontos das primitivas e anotações; círculo inteiro; arco pelos
    pontos do arco de verdade (extremos e os quadrantes que a varredura cruza)."""
    xs, ys = [], []
    if o.tabela is not None:               # P.3g2: o tamanho depende dos ferros; a caixa é o ponto de inserção
        x, y = o.tabela.origem
        return (x, y, x, y)
    if o.ferro is not None:
        from estructo.desenho.ferro_desenho import caixa as caixa_ferro
        return caixa_ferro(o.ferro)
    if o.anotacao is not None:
        for x, y in o.anotacao.pontos:
            xs.append(x)
            ys.append(y)
    else:
        p = o.primitiva
        if p.tipo == "Círculo":
            (cx, cy), r = p.pontos[0], p.raio
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        elif p.tipo == "Arco":
            (cx, cy), r = p.pontos[0], p.raio
            angulos = [p.inicio, p.inicio + p.varredura]
            a0, a1 = sorted(angulos)
            k = math.ceil(a0 / (math.pi / 2))
            while k * math.pi / 2 <= a1:
                angulos.append(k * math.pi / 2)
                k += 1
            for a in angulos:
                xs.append(cx + r * math.cos(a))
                ys.append(cy + r * math.sin(a))
        else:
            for x, y in p.pontos:
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


CELULA = "celula"                # em `aplicacao`: [x0, y0, x1, y1] (m) reservado na folha, maior do que o desenho: os detalhes iguais em tamanho se alinham


def caixa(doc: DocumentoDesenho, so_visiveis: bool = True) -> tuple[float, float, float, float] | None:
    """Caixa (xmin, ymin, xmax, ymax) em m dos objetos (visíveis, por padrão): a união das caixas de cada um. A tabela
    de ferros entra com a grade desenhada (P.7f: a vista na folha precisa do tamanho todo, não só da inserção)."""
    def de(o):
        if o.tabela is not None:
            from estructo.desenho.relacao_ferros import caixa_do_objeto
            try:
                return caixa_do_objeto(o.tabela, doc, doc.escala)
            except ValueError:
                return caixa_objeto(o)
        return caixa_objeto(o)
    caixas = [c for c in map(de, doc.visiveis() if so_visiveis else doc.objetos) if c is not None]
    if not caixas:
        return None
    if celula := (doc.aplicacao or {}).get(CELULA):
        caixas.append(celula)
    return (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas),
            max(c[3] for c in caixas))


# --- arquivo (P.6a3b): o documento sozinho num JSON -----------------------------------------------------------------
EXTENSAO_DOCUMENTO = ".estructo-desenho.json"


def gravar(doc: DocumentoDesenho, caminho) -> None:
    """Grava de forma atômica (arquivo temporário e troca), com a validação de `para_dict`."""
    import json
    import os
    import tempfile
    from pathlib import Path
    conteudo = para_dict(doc)
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(conteudo, f, ensure_ascii=False, indent=1)
        os.replace(tmp, caminho)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def ler(caminho) -> DocumentoDesenho:
    import json
    from pathlib import Path
    caminho = Path(caminho)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        raise DocumentoInvalido(f"{caminho.name}: {erro}") from erro
    return de_dict(dados)
