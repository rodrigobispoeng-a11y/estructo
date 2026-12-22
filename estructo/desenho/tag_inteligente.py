"""Tag inteligente nos desenhos da folha (pedido do Eng. Rodrigo de 04/12/2026 19h17–19h24 Cuiabá, CD.2). Sem Qt.

«Ao adicionar uma tag inteligente, ela reconhece o elemento clicado e insere automaticamente a descrição do elemento,
que pode ser um pilar, viga, laje ou ferro»; «parecida com a tag do Detalhe BIM da vista 3D». Como lá
(`vista3d.editor_detalhe_bim`, `colisao.anotacoes3d.chamada_da_barra`): 1º clique na peça (a ponta da linha de chamada
fica nela), 2º clique onde vai o texto; o texto é a descrição da peça e continua editável como qualquer chamada.

O que se reconhece, nesta ordem (o de cima ganha quando o clique cai em mais de um):
1. o ferro do próprio desenho (`ferramentas_ferro.ferro_perto`): a chamada completa dele no formato do documento,
   «18 N2 ø 5 C/12 C=534», com a seta no eixo; a tag entra no conjunto do ferro, como a «Tag do ferro»;
2. no detalhe ampliado (`chamada_detalhe`), o ferro do ORIGINAL sob o clique, dentro da região: o ampliado não copia os
   ferros (CD.1), então a descrição vem do original;
3. na planta (planta de fôrmas, planta de armação de lajes, e o ampliado de uma delas): pilar, viga, laje e os demais
   elementos da planta do pavimento (`planta.figuras_da_planta`, só o pavimento ativo), na ordem em que se desenham por
   cima: pilar, viga, os outros, laje. Texto = título + dimensão como na planta: «P1 20/40», «V1 14/40», «L1 h=12»;
4. no detalhe de um elemento (viga, pilar, fundação, e o ampliado dele), o clique num traço do desenho que não é ferro:
   o elemento do detalhe (`posicao_modelo`, BIM.8), com a mesma descrição da planta.

D-1101 (decidida pelo Eng. Rodrigo em 05/12/2026): o texto do elemento sai numa linha «TÍTULO DIMENSÃO», com a
possibilidade de quebra de linha: o duplo clique num trecho do texto desce o que está à direita para a 2ª linha
(`ferramentas_ferro.quebrar_tag_no_ponto`, como na «Tag do ferro»); clicar na 2ª linha junta de novo. As linhas ficam
alinhadas pelo lado do patamar: à esquerda quando a chamada vai para a direita, à direita quando vai para a esquerda
(pedido de 05/12/2026 00h51 UTC; estilo «tag» da Chamada).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta

RAIO_MM = 3.0                     # tolerância do clique no ferro e no traço, mm de papel (a mesma da «Tag do ferro»)
TIPOS_PLANTA = ("planta_formas", "armadura_laje")      # desenhos em coordenadas do modelo (m), um pavimento
ORDEM_TIPOS = {"Pilar": 0, "Viga": 1, "Laje": 9}       # os outros tipos da planta ficam entre a viga e a laje
NOME = "Tag inteligente"


@dataclass(frozen=True)
class Reconhecido:
    """A peça sob o clique: `tipo` («Ferro», «Pilar», «Viga», «Laje»...), o texto da tag, a ponta da linha de chamada
    (m do documento), o id do elemento ("" no ferro) e o conjunto do ferro ("" no elemento)."""
    tipo: str
    texto: str
    ponta: tuple[float, float]
    elemento_id: str = ""
    conjunto: str = ""
    vinculo: str = ""               # CD.4: o que a descrição acompanha (`vinculo_elemento`, `vinculo_ferro`)


# --- descrição dos elementos -----------------------------------------------------------------------------------------
# pedido de 05/12/2026 03h09 UTC: a dimensão da viga e da laje na 2ª linha; 04h20 UTC («quebre a linha de dimensão»):
# também no pilar e nos demais elementos
DUAS_LINHAS = None                  # None = todos os tipos


def descricao_da_figura(f) -> str:
    """«P1» / «20/40»: o título e a dimensão da figura da planta (sem dimensão, só o título), a dimensão na 2ª linha
    em todo elemento, «V2» / «15/50», «L1» / «h=12» (pedidos do Eng. Rodrigo de 05/12/2026 03h09 e 04h20 UTC)."""
    partes = [t for t in (str(f.titulo or f.nome or "").strip(), str(f.dimensao or "").strip()) if t]
    return ("\n" if DUAS_LINHAS is None or f.tipo in DUAS_LINHAS else " ").join(partes)


def descricao_do_solido(edificio, ident: str) -> str | None:
    """A descrição do elemento do sólido 3D clicado (id «<elemento>:<pavimento>:…», `geometria.solidos.Prisma`), numa
    linha (a tag da vista 3D é de uma linha); None quando o id não é de um elemento da planta."""
    partes = str(ident or "").split(":")
    d = descricao_do_elemento(edificio, partes[0], partes[1] if len(partes) > 1 else "")
    return d[1].replace("\n", " ") if d is not None else None


def _figuras(edificio, pavimento_id: str) -> list:
    from estructo import planta as pl
    if edificio is None or not pavimento_id:
        return []
    return [f for f in pl.figuras_da_planta(edificio, pavimento_id) if f.camada == "ativo" and f.contornos]


def _dentro(f, p) -> bool:
    from estructo import planta as pl
    if not (pl._dentro(p, f.contornos[0]) or (f.contorno_abaixo and pl._dentro(p, f.contorno_abaixo))):
        return False
    return not any(pl._dentro(p, furo) for furo in (f.furos or ()))


def elemento_na_planta(edificio, pavimento_id: str, ponto) -> Reconhecido | None:
    """O elemento da planta do pavimento sob `ponto` (m do modelo): pilar por cima da viga, viga por cima da laje."""
    p = (float(ponto[0]), float(ponto[1]))
    achados = [f for f in _figuras(edificio, pavimento_id) if _dentro(f, p) and descricao_da_figura(f)]
    if not achados:
        return None
    f = min(achados, key=lambda x: ORDEM_TIPOS.get(x.tipo, 5))
    return Reconhecido(f.tipo, descricao_da_figura(f), p, f.elemento_id,
                       vinculo=vinculo_elemento(f.elemento_id, pavimento_id))


def descricao_do_elemento(edificio, elemento_id: str, pavimento_id: str = "") -> tuple[str, str] | None:
    """(tipo, descrição) do elemento pelo id, como na planta; procura no pavimento dado e depois nos outros."""
    if edificio is None or not elemento_id:
        return None
    ids = [pavimento_id] if pavimento_id else []
    ids += [p.id for p in edificio.pavimentos if p.id != pavimento_id]
    for pid in ids:
        f = next((x for x in _figuras(edificio, pid) if x.elemento_id == elemento_id), None)
        if f is not None and descricao_da_figura(f):
            return f.tipo, descricao_da_figura(f)
    return None


# --- reconhecimento ----------------------------------------------------------------------------------------------------
def _original(doc, edificio):
    from estructo.desenho import chamada_detalhe as ch
    if not ch.e_ampliado(doc) or edificio is None:
        return None
    return next((d for d in getattr(edificio, "documentos", []) if d.id == ch.origem_id(doc)), None)


def _na_regiao(doc, p) -> bool:
    from estructo.desenho import chamada_detalhe as ch
    x0, y0, x1, y1 = ch.regiao(doc)
    return x0 - 1e-9 <= p[0] <= x1 + 1e-9 and y0 - 1e-9 <= p[1] <= y1 + 1e-9


def _ferro(doc, p, raio: float) -> Reconhecido | None:
    from estructo.desenho import ferramentas_ferro as ff
    o = ff.ferro_perto(doc, p, raio)
    if o is None:
        return None
    return Reconhecido("Ferro", ff.texto_da_tag(doc, o.ferro), tuple(ff._ponto_no_ferro(o.ferro, p)), "",
                       o.conjunto or f"N{int(o.ferro.marca)}", vinculo_ferro(doc.id, o.id, o.ferro.marca))


def _no_traco(doc, p, raio: float) -> bool:
    """O ponto a até `raio` de um traço do desenho (primitiva, não texto nem ferro)."""
    for o in doc.objetos:
        g = o.primitiva
        if g is None or not g.pontos:
            continue
        pts = [tuple(map(float, q)) for q in g.pontos]
        if g.tipo in ("Círculo", "Arco") and g.raio:
            if abs(math.dist(p, pts[0]) - float(g.raio)) <= raio:
                return True
            continue
        lados = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if g.fechada and len(pts) > 2 else [])
        if any(_dist_segmento(p, a, b) <= raio for a, b in lados):
            return True
    return False


def _dist_segmento(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    m2 = dx * dx + dy * dy
    t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / m2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _elemento_do_detalhe(base, edificio) -> str:
    els = (getattr(base, "posicao_modelo", None) or {}).get("elementos") or []
    return str(els[0].get("id", "")) if els else ""


def reconhecer(doc, ponto, edificio=None) -> Reconhecido | None:
    """A peça sob o clique em `doc` (m do documento), na ordem do docstring do módulo; None = nada reconhecido."""
    from estructo.desenho import planta_folha as plf
    p = (float(ponto[0]), float(ponto[1]))
    raio = RAIO_MM * float(doc.escala) / 1000.0
    achado = _ferro(doc, p, raio)
    if achado is not None:
        return achado
    original = _original(doc, edificio)
    if original is not None and not _na_regiao(doc, p):
        return None                                      # fora da região o ampliado não mostra o original
    base = original if original is not None else doc
    if original is not None:
        achado = _ferro(original, p, raio)
        if achado is not None:              # o ferro mora no original: a tag do ampliado não entra no conjunto dele
            return replace(achado, conjunto="")
    if plf.e_planta(base) or base.tipo in TIPOS_PLANTA:
        return elemento_na_planta(edificio, base.pavimento_id, p)
    ident = _elemento_do_detalhe(base, edificio)
    if ident and _no_traco(base, p, raio):
        d = descricao_do_elemento(edificio, ident, base.pavimento_id)
        if d is not None:
            return Reconhecido(d[0], d[1], p, ident, vinculo=vinculo_elemento(ident, base.pavimento_id))
    return None


def anotacao_da_tag(doc, r: Reconhecido, onde):
    """A chamada da tag (linha da ponta na peça até `onde`, o texto na ponta de fora), como a «Tag do ferro», mas com
    as linhas alinhadas pelo lado do patamar (estilo «tag»)."""
    from estructo.desenho import ferro_desenho as fdz
    from estructo.modelo.elementos import ESTILO_CHAMADA_TAG, DesenhoPlanta
    return DesenhoPlanta(tipo="Chamada", pontos=[tuple(r.ponta), (float(onde[0]), float(onde[1]))], texto=r.texto,
                         estilo=ESTILO_CHAMADA_TAG,           # alinhada pelo lado, quebra no duplo clique (05/12)
                         altura_texto=fdz._altura("texto.corrente"), vinculo=r.vinculo)     # CD.4: tag viva


class _TagInteligente(Ferramenta):
    """«Tag inteligente»: 1º clique na peça (ferro, pilar, viga, laje), 2º onde vai a descrição. `edificio` é posto
    pelo editor (o ampliado e a planta precisam dele para achar o original e os elementos)."""
    nome = NOME
    pedidos = ("Clique no pilar, viga, laje ou ferro", "Onde vai a descrição")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, edificio=None, **_outras) -> None:
        super().__init__(nivel)
        self.edificio = edificio
        self.alvo: Reconhecido | None = None

    def previa(self, cursor):
        if not self.pontos or self.alvo is not None:
            return []
        return [Primitiva("Linha", [tuple(self.pontos[0]), (float(cursor[0]), float(cursor[1]))])]

    def desenho_da_previa(self, doc, cursor):
        """13/12/2026: depois do clique na peça, a descrição como vai ficar, presa ao cursor (`previa_chamada`)."""
        if len(self.pontos) != 1 or self.alvo is None or doc is None:
            return None
        return anotacao_da_tag(doc, self.alvo, (float(cursor[0]), float(cursor[1])))

    def desfazer_ponto(self) -> None:
        super().desfazer_ponto()
        self.alvo = None

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            r = reconhecer(doc, self.pontos[0], self.edificio)
            if r is None:
                self.pontos.pop()
                raise cd.ComandoRecusado("Clique sobre um pilar, viga, laje ou ferro")
            self.alvo = r
            self.pontos[0] = tuple(r.ponta)
            return None
        a, b = tuple(self.pontos[0]), tuple(self.pontos[1])
        if math.dist(a, b) <= 1e-9:
            self.pontos.pop()
            raise cd.ComandoRecusado("A descrição precisa ficar fora do ponto da peça")
        from estructo.desenho import ferramentas_ferro as ff
        nivel = self.nivel
        if self.alvo.tipo == "Ferro":                   # como a «Tag do ferro»: no nível dos textos de armação
            nivel = next((n.numero for n in doc.niveis if n.nome == ff.NOME_NIVEL_TEXTOS_ARMACAO and not n.travado),
                         self.nivel)
        tag = dd.ObjetoDesenho(nivel, anotacao=anotacao_da_tag(doc, self.alvo, b), conjunto=self.alvo.conjunto)
        self.terminou = True
        return cd.criar(doc, [tag])


FERRAMENTAS[NOME] = _TagInteligente


# --- CD.4: tag viva ----------------------------------------------------------------------------------------------------
# Pedido do Eng. Rodrigo (04/12/2026, fila CD do HANDOFF): «a descrição acompanha o elemento ou o ferro quando o modelo
# muda». A tag guarda o vínculo (`DesenhoPlanta.vinculo`) e o histórico, a cada comando confirmado, troca o texto das
# tags cujo elemento ou ferro mudou, na mesma diferença (um Ctrl+Z desfaz os dois; `atualizar_tags_vivas`). Regras:
# - a quebra de linha que o engenheiro deu (duplo clique) fica: com o mesmo número de palavras, as linhas novas quebram
#   nas mesmas palavras (`com_quebras`); com outro número, vale o arranjo padrão da descrição;
# - editar as PALAVRAS da tag solta o vínculo (vira texto fixo, como antes); só quebrar ou juntar linhas não solta
#   (`vinculo_depois_de_editar`);
# - elemento ou ferro que saiu do projeto: a tag fica com o último texto.
SEPARADOR = "|"


def vinculo_elemento(elemento_id: str, pavimento_id: str = "") -> str:
    return SEPARADOR.join(("elemento", str(elemento_id), str(pavimento_id or ""))) if elemento_id else ""


def vinculo_ferro(documento_id: str, objeto_id: str, marca) -> str:
    return SEPARADOR.join(("ferro", str(documento_id), str(objeto_id), str(int(marca)))) if objeto_id else ""


def _partes(vinculo: str) -> list[str]:
    return str(vinculo or "").split(SEPARADOR)


def ids_do_vinculo(vinculo: str) -> set[str]:
    """Os ids cuja mudança refaz a tag: o elemento; no ferro, o documento dele."""
    p = _partes(vinculo)
    if p[0] == "elemento" and len(p) >= 2:
        return {p[1]}
    if p[0] == "ferro" and len(p) >= 4:
        return {p[1]}
    return set()


def texto_do_vinculo(edificio, vinculo: str, documento=None) -> str | None:
    """A descrição atual do que o vínculo aponta (como a tag inteligente a escreveria agora); None se não existe mais.
    `documento`: o documento que contém a tag (o ferro do próprio desenho pode estar só nele, no editor)."""
    p = _partes(vinculo)
    if p[0] == "elemento" and len(p) >= 2:
        d = descricao_do_elemento(edificio, p[1], p[2] if len(p) > 2 else "")
        return d[1] if d is not None else None
    if p[0] == "ferro" and len(p) >= 4:
        from estructo.desenho import ferramentas_ferro as ff
        doc = documento if documento is not None and documento.id == p[1] else \
            next((d for d in getattr(edificio, "documentos", []) if d.id == p[1]), None)
        if doc is None:
            return None
        o = next((x for x in doc.objetos if x.id == p[2] and x.ferro is not None), None)
        if o is None:          # o detalhe refeito troca os ids dos objetos: a mesma posição (N) pela marca
            o = next((x for x in doc.objetos if x.ferro is not None and str(int(x.ferro.marca)) == p[3]), None)
        return ff.texto_da_tag(doc, o.ferro) if o is not None else None
    return None


def com_quebras(antigo: str, novo: str) -> str:
    """O texto `novo` com as quebras de linha do `antigo` quando os dois têm o mesmo número de palavras (a quebra que o
    engenheiro deu fica); senão, `novo` como veio."""
    linhas = [ln.split() for ln in str(antigo or "").split("\n")]
    palavras = str(novo or "").split()
    if sum(len(ln) for ln in linhas) != len(palavras) or not palavras:
        return novo
    saida, k = [], 0
    for ln in linhas:
        if ln:
            saida.append(" ".join(palavras[k:k + len(ln)]))
            k += len(ln)
    return "\n".join(saida)


def vinculo_depois_de_editar(an, texto_novo: str) -> str:
    """O vínculo da anotação `an` depois de o texto virar `texto_novo`: as mesmas palavras (só quebra ou junta linhas)
    mantêm; palavras diferentes soltam (a tag vira texto fixo, editado pelo engenheiro)."""
    v = getattr(an, "vinculo", "") or ""
    if v and str(texto_novo or "").split() != str(getattr(an, "texto", "") or "").split():
        return ""
    return v


def texto_vivo(edificio, an, documento=None) -> str | None:
    """O texto novo da tag viva `an`, ou None se não muda (sem vínculo, alvo sumido ou mesma descrição)."""
    if not getattr(an, "vinculo", ""):
        return None
    atual = texto_do_vinculo(edificio, an.vinculo, documento)
    if atual is None:
        return None
    if e_detalhe_bim(documento):          # a tag do Detalhe BIM (vista 3D) é de uma linha (D-1101)
        atual = " ".join(atual.split())
    novo = com_quebras(an.texto, atual)
    return novo if novo != an.texto else None


# --- tag viva na vista 3D (fila CD do HANDOFF, 05/12/2026) -----------------------------------------------------------
# A tag do Detalhe BIM que ficou com a descrição sugerida da peça (`descricao_do_solido`) guarda o vínculo do elemento
# (`Chamada3D.vinculo`); a janela 3D troca o texto quando o modelo muda (`tags_3d_vivas`) e o detalhe salvo no modelo
# (documento «perspectiva» com `aplicacao["detalhe_bim"]`) troca na mesma diferença do comando, como a tag do 2D
# (`atualizar_tags_vivas`): os textos vetoriais e as tags do estado que reabre o detalhe. Numa linha (D-1101).
CHAVE_DETALHE_BIM = "detalhe_bim"


def e_detalhe_bim(documento) -> bool:
    """O detalhe BIM salvo no modelo ou a cópia dele numa folha (`detalhe3d_folha.copia_para_folha`)."""
    ap = (getattr(documento, "aplicacao", None) or {}) if documento is not None else {}
    return CHAVE_DETALHE_BIM in ap or "origem_bim" in ap


def vinculo_do_solido(edificio, ident: str) -> str:
    """O vínculo da tag do sólido 3D `ident` («<elemento>:<pavimento>:…»); "" quando não é elemento da planta."""
    partes = str(ident or "").split(":")
    pav = partes[1] if len(partes) > 1 else ""
    return vinculo_elemento(partes[0], pav) if descricao_do_elemento(edificio, partes[0], pav) is not None else ""


def texto_vivo_3d(edificio, vinculo: str, texto: str) -> str | None:
    """O texto novo (uma linha) da tag 3D com `vinculo`, ou None se não muda ou o elemento saiu do projeto."""
    if not vinculo:
        return None
    atual = texto_do_vinculo(edificio, vinculo)
    if atual is None:
        return None
    atual = " ".join(atual.split())
    return atual if atual != texto else None


def tags_3d_vivas(edificio, tags) -> tuple[list, bool]:
    """(tags com a descrição atual, se alguma mudou): as `Chamada3D` com vínculo recebem o texto do elemento agora."""
    saida, mudou = [], False
    for t in tags:
        novo = texto_vivo_3d(edificio, getattr(t, "vinculo", ""), t.texto)
        if novo is not None:
            t, mudou = replace(t, texto=novo), True
        saida.append(t)
    return saida, mudou


def _estado_bim_vivo(edificio, doc) -> None:
    """As tags do estado que reabre o detalhe BIM salvo (dicts de `Chamada3D`) com a descrição atual."""
    estado = (getattr(doc, "aplicacao", None) or {}).get(CHAVE_DETALHE_BIM)
    if not isinstance(estado, dict) or not estado.get("tags"):
        return
    tags = []
    for t in estado["tags"]:
        novo = texto_vivo_3d(edificio, t.get("vinculo", ""), t.get("texto", "")) if isinstance(t, dict) else None
        tags.append({**t, "texto": novo} if novo is not None else t)
    if tags != estado["tags"]:
        doc.aplicacao = {**doc.aplicacao, CHAVE_DETALHE_BIM: {**estado, "tags": tags}}


_INDICE: dict = {}          # (id do documento, revisão, nº de objetos, id da lista) → [(id do objeto, ids do vínculo)]


def _tags_do_documento(doc) -> list:
    chave = (doc.id, getattr(doc, "revisao", 0), len(doc.objetos), id(doc.objetos))
    achado = _INDICE.get(chave)
    if achado is None:
        if len(_INDICE) > 2000:
            _INDICE.clear()
        achado = _INDICE[chave] = [(o.id, ids_do_vinculo(o.anotacao.vinculo)) for o in doc.objetos
                                   if o.anotacao is not None and getattr(o.anotacao, "vinculo", "")]
    return achado


def tags_afetadas(edificio, ids) -> tuple[list, list]:
    """As tags vivas cujo vínculo aponta para um dos `ids` (elementos ou documentos que mudaram): ([(pavimento,
    desenho da planta)], [(documento, [ids dos objetos])])."""
    ids = set(ids)
    if not ids:
        return [], []
    planta = [(pav, d) for pav in edificio.pavimentos for d in getattr(pav, "desenhos", [])
              if getattr(d, "vinculo", "") and ids_do_vinculo(d.vinculo) & ids]
    docs = []
    for doc in _documentos_com_tag_de(getattr(edificio, "documentos", []), ids):
        objs = [k for k, alvo in _tags_do_documento(doc) if alvo & ids]
        if objs:
            docs.append((doc, objs))
    return planta, docs


_ALVOS_CRUS: dict = {}      # id do Pendente → (o Pendente, ids de todos os vínculos das anotações do dicionário dele)


def _documentos_com_tag_de(documentos, ids: set):
    """Os documentos, na ordem, menos os ainda não montados (M10) sem nenhuma tag para os `ids`: esses ficam sem montar
    (item 7 do 3º ranking de desempenho, 13/12/2026: todo comando do modelador montava os 509 documentos do OBRA-7).
    O vínculo da anotação é lido do dicionário guardado, o mesmo que a montagem copia para a anotação."""
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos, Pendente
    if not isinstance(documentos, ListaDocumentos):
        yield from documentos
        return
    for k, item in enumerate(list.copy(documentos)):
        if type(item) is Pendente:
            guardado = _ALVOS_CRUS.get(id(item))
            if guardado is None or guardado[0] is not item:
                if len(_ALVOS_CRUS) > 5000:
                    _ALVOS_CRUS.clear()
                guardado = _ALVOS_CRUS[id(item)] = (item, _alvos_do_dicionario(item.dados))
            if guardado[1] is not None and not (guardado[1] & ids):
                continue
            item = documentos[k]
        yield item


def _alvos_do_dicionario(dados) -> set | None:
    """Os ids de todos os vínculos das anotações do documento guardado; None quando o dicionário foge da forma esperada
    (aí o documento é montado, como antes)."""
    if not isinstance(dados, dict):
        return None
    objetos = dados.get("objetos") or []
    if not isinstance(objetos, list):
        return None
    alvos: set = set()
    for o in objetos:
        if not isinstance(o, dict):
            return None
        a = o.get("anotacao")
        if a is None:
            continue
        if not isinstance(a, dict):
            return None
        vinculo = a.get("vinculo", "")
        if vinculo:
            if not isinstance(vinculo, str):
                return None
            alvos |= ids_do_vinculo(vinculo)
    return alvos


def atualizar_tags_vivas(edificio, dif):
    """CD.4: chamada pelo `Historico` depois de aplicar a diferença: as tags vivas dos elementos e documentos que ela
    criou ou alterou recebem a descrição atual (o edifício já está com a diferença aplicada). Devolve a diferença com as
    tags trocadas (as mesmas entradas, com o depois do documento atualizado quando ele já estava nela)."""
    import copy

    from estructo.modelo import comandos as cm
    ids = {e.id for e in (*dif.alterados, *dif.criados)}
    planta, docs = tags_afetadas(edificio, ids)
    if not planta and not docs:
        return dif
    alterados = list(dif.alterados)
    posicao = {e.id: k for k, e in enumerate(alterados)}
    mudou = False
    for pav, d in planta:
        novo = texto_vivo(edificio, d)
        if novo is None:
            continue
        antes = copy.deepcopy(d) if d.id not in posicao else alterados[posicao[d.id]].antes
        d.texto = novo
        entrada = cm.Entrada(d.id, "DesenhoPlanta", pav.id, antes=antes, depois=copy.deepcopy(d))
        if d.id in posicao:
            alterados[posicao[d.id]] = entrada
        else:
            posicao[d.id] = len(alterados)
            alterados.append(entrada)
        mudou = True
    for doc, objs in docs:
        trocas = {}
        for o in doc.objetos:
            if o.id in objs:
                novo = texto_vivo(edificio, o.anotacao, doc)
                if novo is not None:
                    trocas[o.id] = novo
        if not trocas:
            continue
        antes = copy.deepcopy(doc) if doc.id not in posicao else alterados[posicao[doc.id]].antes
        objetos = []
        for o in doc.objetos:
            if o.id in trocas:
                o = copy.copy(o)
                o.anotacao = copy.copy(o.anotacao)
                o.anotacao.texto = trocas[o.id]
            objetos.append(o)
        doc.objetos = objetos
        _estado_bim_vivo(edificio, doc)
        entrada = cm.Entrada(doc.id, "DocumentoDesenho", "", antes=antes, depois=copy.deepcopy(doc))
        if doc.id in posicao:
            alterados[posicao[doc.id]] = entrada
        else:
            posicao[doc.id] = len(alterados)
            alterados.append(entrada)
        mudou = True
    if not mudou:
        return dif
    return cm.Diferenca(dif.descricao, dif.edificio_id, criados=dif.criados, alterados=tuple(alterados),
                        apagados=dif.apagados)


def tags_vivas_no_documento(doc, edificio) -> int:
    """No editor (cópia do documento): as tags vivas recebem a descrição atual ao abrir; devolve quantas mudaram. Fora
    do histórico: a cópia é do editor e só vai ao projeto ao gravar."""
    n = 0
    for o in doc.objetos:
        if o.anotacao is not None and getattr(o.anotacao, "vinculo", ""):
            novo = texto_vivo(edificio, o.anotacao, doc)
            if novo is not None:
                o.anotacao.texto = novo
                n += 1
    return n
