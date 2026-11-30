"""BCF 2.1 dos itens da compatibilização (pedido do Eng. Rodrigo de 28/11/2026, botão BIM › BCF). Sem Qt.

BCF (BIM Collaboration Format, buildingSMART, versão 2.1) é o arquivo que o Trimble Connect, o Revit, o Navisworks,
o Solibri e o BIMcollab trocam para as pendências entre disciplinas: um .bcfzip com `bcf.version` e uma pasta por
tópico (o GUID dele) com `markup.bcf` (tópico e comentários), `viewpoint.bcfv` (câmera, planos de corte e linhas) e
`snapshot.png` (a captura). Estrutura e ordem dos elementos pelos esquemas XSD oficiais da 2.1
(github.com/buildingSMART/BCF-XML, pasta Schemas: markup.xsd, visinfo.xsd, version.xsd).

Correspondência com a anotação do Estructo:
- tópico ↔ anotação: Guid = id (uuid4), Title = título, TopicType = categoria, TopicStatus pelo `STATUS_BCF`,
  Labels = disciplina (EST × HID…), CreationAuthor/CreationDate = autor/data, Description = descrição;
- Comment ↔ comentário depois de criado (Guid = id dele), com autor e data;
- câmera: CameraViewPoint = posição, CameraDirection = foco − posição (unitário), CameraUpVector = cima;
  perspectiva com FieldOfView (graus) ou ortogonal com ViewToWorldScale (altura visível, m);
- planos de corte: na BCF a Direction aponta para o lado INVISÍVEL (visinfo.xsd, ClippingPlane); no Estructo a normal
  aponta para o lado mantido, então Direction = −normal;
- marcações Seta, Linha e Desenho viram Lines (segmentos 3D); nuvem e texto ficam só na captura.
Unidades: m (a BCF usa as do modelo, o IFC do Estructo sai em m).
"""
from __future__ import annotations

import datetime
import math
import uuid
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

VERSAO_BCF = "2.1"
STATUS_BCF = {"Pendente": "Open", "Em análise": "In Progress", "Resolvida": "Resolved", "Cancelada": "Closed"}
STATUS_DO_BCF = {v.casefold(): k for k, v in STATUS_BCF.items()} | {"active": "Pendente", "reopened": "Pendente",
                                                                      "done": "Resolvida", "inactive": "Cancelada"}
DISTANCIA_FOCO = 10.0     # m: a BCF não guarda o foco; a câmera importada olha para um ponto 10 m à frente


class ErroBCF(ValueError):
    pass


@dataclass
class ComentarioBCF:
    guid: str
    texto: str
    autor: str = ""
    data: str = ""                  # dd/mm/aaaa


@dataclass
class TopicoBCF:
    guid: str
    titulo: str
    tipo: str = ""
    status: str = "Pendente"        # já no vocabulário do Estructo
    autor: str = ""
    data: str = ""
    descricao: str = ""
    rotulos: list[str] = field(default_factory=list)
    comentarios: list[ComentarioBCF] = field(default_factory=list)
    camera: dict = field(default_factory=dict)              # formato da anotação (foco, posicao, cima, …)
    corte: dict = field(default_factory=dict)               # formato de estado_vista
    linhas: list = field(default_factory=list)              # [(início, fim)] em m
    captura: bytes = b""
    documentos: list = field(default_factory=list)          # [(nome, caminho)] das DocumentReference externas


# --- datas e GUID ---------------------------------------------------------------------------------------------------
def guid(ident: str) -> str:
    """O GUID BCF do id: o próprio uuid; outro texto vira um uuid5 estável (mesma exportação, mesmo GUID)."""
    try:
        return str(uuid.UUID(str(ident)))
    except ValueError:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"estructo:{ident}"))


def data_iso(data: str) -> str:
    """dd/mm/aaaa → xs:dateTime (meia-noite UTC); sem data válida, agora."""
    try:
        d = datetime.datetime.strptime(data.strip(), "%d/%m/%Y")
    except (ValueError, AttributeError):
        d = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None)
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def data_br(iso: str) -> str:
    try:
        return datetime.datetime.fromisoformat(iso.strip().replace("Z", "+00:00")).strftime("%d/%m/%Y")
    except (ValueError, AttributeError):
        return ""


# --- escrita --------------------------------------------------------------------------------------------------------
def _sub(pai, tag, texto=None, **atrib):
    e = ET.SubElement(pai, tag, {k: str(v) for k, v in atrib.items()})
    if texto is not None:
        e.text = str(texto)
    return e


def _xyz(pai, tag, v):
    e = _sub(pai, tag)
    for eixo, c in zip("XYZ", v):
        _sub(e, eixo, repr(float(c)))
    return e


def _unitario(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def planos_bcf(corte: dict) -> list[tuple[tuple, tuple]]:
    """(Location, Direction) de cada plano do corte guardado; Direction = −normal (aponta para o invisível)."""
    from estructo.modelo.estado_vista import corte_de_dados
    c = corte_de_dados(corte) if corte else None
    if c is None:
        return []
    from estructo.cena3d import planos_do_corte
    return [(tuple(p.ponto), tuple(-n for n in _unitario(p.normal))) for p in planos_do_corte(c)]


def _xml(raiz) -> bytes:
    ET.indent(raiz)
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(raiz, encoding="utf-8")


def markup_xml(a, comentarios, tem_vista: bool, tem_captura: bool, vista_guid: str) -> bytes:
    raiz = ET.Element("Markup")
    t = _sub(raiz, "Topic", Guid=guid(a.id), TopicType=a.categoria, TopicStatus=STATUS_BCF.get(a.status, "Open"))
    _sub(t, "Title", a.titulo)
    if a.disciplina:
        _sub(t, "Labels", a.disciplina)
    _sub(t, "CreationDate", data_iso(a.data))
    _sub(t, "CreationAuthor", a.autor or "Estructo")
    if a.descricao:
        _sub(t, "Description", a.descricao)
    # anexos (28/11/2026): DocumentReference externa (isExternal), com o caminho da cópia ao lado do projeto e o nome
    # original na Description; vem depois da Description na ordem do markup.xsd
    for x in getattr(a, "anexos", []):
        d = _sub(t, "DocumentReference", Guid=guid(x.id), isExternal="true")
        _sub(d, "ReferencedDocument", x.caminho)
        _sub(d, "Description", x.nome)
    for c in comentarios:
        e = _sub(raiz, "Comment", Guid=guid(c.id))
        _sub(e, "Date", data_iso(c.data))
        _sub(e, "Author", c.autor or "Estructo")
        _sub(e, "Comment", c.texto + (" [resolvido]" if c.resolvido else ""))
        if tem_vista:
            _sub(e, "Viewpoint", Guid=vista_guid)
    if tem_vista:
        v = _sub(raiz, "Viewpoints", Guid=vista_guid)
        _sub(v, "Viewpoint", "viewpoint.bcfv")
        if tem_captura:
            _sub(v, "Snapshot", "snapshot.png")
    return _xml(raiz)


def viewpoint_xml(camera: dict, corte: dict, linhas, vista_guid: str) -> bytes:
    raiz = ET.Element("VisualizationInfo", Guid=vista_guid)
    pos = tuple(camera["posicao"])
    direcao = _unitario(tuple(f - p for f, p in zip(camera["foco"], pos)))
    cam = _sub(raiz, "OrthogonalCamera" if camera.get("ortogonal") else "PerspectiveCamera")
    _xyz(cam, "CameraViewPoint", pos)
    _xyz(cam, "CameraDirection", direcao)
    _xyz(cam, "CameraUpVector", _unitario(tuple(camera["cima"])))
    if camera.get("ortogonal"):
        _sub(cam, "ViewToWorldScale", repr(float(camera.get("escala", 10.0))))
    else:
        _sub(cam, "FieldOfView", repr(float(camera.get("campo", 45.0))))
    if linhas:
        ls = _sub(raiz, "Lines")
        for a, b in linhas:
            linha = _sub(ls, "Line")
            _xyz(linha, "StartPoint", a)
            _xyz(linha, "EndPoint", b)
    planos = planos_bcf(corte)
    if planos:
        cp = _sub(raiz, "ClippingPlanes")
        for ponto, direcao_plano in planos:
            p = _sub(cp, "ClippingPlane")
            _xyz(p, "Location", ponto)
            _xyz(p, "Direction", direcao_plano)
    return _xml(raiz)


def linhas_das_marcacoes(marcacoes) -> list:
    """Seta e Linha: um segmento; Desenho: os segmentos do traço. Nuvem e texto não têm equivalente na BCF 2.1."""
    saida = []
    for m in marcacoes:
        if m.tipo in ("Seta", "Linha") and len(m.pontos) >= 2:
            saida.append((tuple(m.pontos[0]), tuple(m.pontos[-1])))
        elif m.tipo == "Desenho":
            saida += [(tuple(a), tuple(b)) for a, b in zip(m.pontos, m.pontos[1:])]
    return saida


def exportar_bcf(anotacoes, caminho, ler_captura=None) -> int:
    """Grava o .bcfzip com as anotações dadas (as da compatibilização, normalmente). `ler_captura(anotacao)` devolve
    os bytes PNG da captura ou None. Devolve o número de tópicos."""
    n = 0
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        versao = ET.Element("Version", VersionId=VERSAO_BCF)
        _sub(versao, "DetailedVersion", VERSAO_BCF)
        z.writestr("bcf.version", _xml(versao))
        for a in anotacoes:
            pasta = guid(a.id)
            vista_guid = str(uuid.uuid5(uuid.UUID(pasta), "viewpoint"))
            captura = ler_captura(a) if ler_captura is not None else None
            tem_vista = bool(a.camera)
            z.writestr(f"{pasta}/markup.bcf", markup_xml(a, a.comentarios, tem_vista, bool(captura), vista_guid))
            if tem_vista:
                z.writestr(f"{pasta}/viewpoint.bcfv", viewpoint_xml(a.camera, (a.estado or {}).get("corte", {}),
                                                                     linhas_das_marcacoes(a.marcacoes), vista_guid))
                if captura:
                    z.writestr(f"{pasta}/snapshot.png", captura)
            n += 1
    return n


# --- leitura --------------------------------------------------------------------------------------------------------
def _sem_ns(raiz) -> None:
    for e in raiz.iter():
        if isinstance(e.tag, str) and "}" in e.tag:
            e.tag = e.tag.split("}", 1)[1]


def _texto(e, tag, padrao="") -> str:
    f = e.find(tag) if e is not None else None
    return (f.text or "").strip() if f is not None and f.text is not None else padrao


def _vetor(e, tag):
    f = e.find(tag)
    if f is None:
        return None
    try:
        return tuple(float(_texto(f, eixo)) for eixo in "XYZ")
    except ValueError:
        return None


def corte_dos_planos(planos) -> dict:
    """Planos da BCF (local, direção para o invisível) → corte do Estructo: 1 plano = plano livre; 6 planos alinhados
    aos eixos aos pares opostos = caixa; outro arranjo = região (interseção dos semiespaços)."""
    if not planos:
        return {}
    normais = [tuple(-c for c in _unitario(d)) for _p, d in planos]
    if len(planos) == 1:
        return {"tipo": "plano", "ponto": tuple(planos[0][0]), "normal": normais[0], "direcao": "Livre"}
    if len(planos) == 6:
        minimo, maximo = [None] * 3, [None] * 3
        for (p, _d), n in zip(planos, normais):
            eixo = next((i for i in range(3) if abs(abs(n[i]) - 1.0) < 1e-6), None)
            if eixo is None:
                break
            if n[eixo] > 0:
                minimo[eixo] = p[eixo]
            else:
                maximo[eixo] = p[eixo]
        else:
            if None not in minimo and None not in maximo and all(minimo[i] < maximo[i] for i in range(3)):
                return {"tipo": "caixa", "minimo": tuple(minimo), "maximo": tuple(maximo)}
    return {"tipo": "regiao", "planos": [[tuple(p), n] for (p, _d), n in zip(planos, normais)], "titulo": "BCF",
            "direcao": (0.0, 1.0, 0.0)}


def ler_viewpoint(dados: bytes) -> tuple[dict, dict, list]:
    raiz = ET.fromstring(dados)
    _sem_ns(raiz)
    camera = {}
    for tag, orto in (("PerspectiveCamera", False), ("OrthogonalCamera", True)):
        c = raiz.find(tag)
        if c is None:
            continue
        pos, dir_, cima = _vetor(c, "CameraViewPoint"), _vetor(c, "CameraDirection"), _vetor(c, "CameraUpVector")
        if None in (pos, dir_, cima):
            continue
        d = _unitario(dir_)
        camera = {"foco": tuple(p + DISTANCIA_FOCO * k for p, k in zip(pos, d)), "posicao": pos, "cima": cima,
                  "ortogonal": orto}
        if orto:
            camera["escala"] = float(_texto(c, "ViewToWorldScale", "10") or 10)
        else:
            camera["campo"] = float(_texto(c, "FieldOfView", "45") or 45)
        break
    planos = []
    for p in raiz.findall("ClippingPlanes/ClippingPlane"):
        loc, d = _vetor(p, "Location"), _vetor(p, "Direction")
        if loc is not None and d is not None and any(d):
            planos.append((loc, d))
    linhas = []
    for linha in raiz.findall("Lines/Line"):
        a, b = _vetor(linha, "StartPoint"), _vetor(linha, "EndPoint")
        if a is not None and b is not None:
            linhas.append((a, b))
    return camera, corte_dos_planos(planos), linhas


def importar_bcf(caminho) -> list[TopicoBCF]:
    """Os tópicos do .bcfzip (2.0, 2.1 ou 3.0: os nomes dos elementos usados aqui são os mesmos)."""
    try:
        z = zipfile.ZipFile(caminho)
    except (zipfile.BadZipFile, OSError) as erro:
        raise ErroBCF(f"não é um arquivo BCF: {erro}") from erro
    topicos = []
    with z:
        nomes = set(z.namelist())
        for nome in sorted(n for n in nomes if n.endswith("/markup.bcf")):
            pasta = nome.rsplit("/", 1)[0]
            try:
                raiz = ET.fromstring(z.read(nome))
            except ET.ParseError as erro:
                raise ErroBCF(f"{nome}: XML inválido ({erro})") from erro
            _sem_ns(raiz)
            t = raiz.find("Topic")
            if t is None:
                continue
            status = (t.get("TopicStatus") or "Open").strip().casefold()
            rotulos = [(e.text or "").strip() for e in t.findall("Labels") if (e.text or "").strip()]
            rotulos += [(e.text or "").strip() for e in t.findall("Labels/Label") if (e.text or "").strip()]
            topico = TopicoBCF(guid=t.get("Guid") or pasta, titulo=_texto(t, "Title") or "(sem título)",
                               tipo=(t.get("TopicType") or "").strip(),
                               status=STATUS_DO_BCF.get(status, "Pendente"), autor=_texto(t, "CreationAuthor"),
                               data=data_br(_texto(t, "CreationDate")), descricao=_texto(t, "Description"),
                               rotulos=rotulos)
            for d in t.findall("DocumentReference"):
                caminho = _texto(d, "ReferencedDocument")
                if caminho:
                    nome = _texto(d, "Description") or caminho.replace("\\", "/").rsplit("/", 1)[-1]
                    topico.documentos.append((nome, caminho))
            comentarios = raiz.findall("Comment") + raiz.findall("Comments/Comment")
            for c in comentarios:
                texto = _texto(c, "Comment")
                if texto:
                    topico.comentarios.append(ComentarioBCF(c.get("Guid") or str(uuid.uuid4()), texto,
                                                            _texto(c, "Author"), data_br(_texto(c, "Date"))))
            vistas = raiz.findall("Viewpoints") + raiz.findall("Viewpoints/ViewPoint")
            arquivo_vista, arquivo_captura = None, None
            for v in vistas:
                arquivo_vista = arquivo_vista or _texto(v, "Viewpoint") or None
                arquivo_captura = arquivo_captura or _texto(v, "Snapshot") or None
            arquivo_vista = arquivo_vista or ("viewpoint.bcfv" if f"{pasta}/viewpoint.bcfv" in nomes else None)
            if arquivo_vista and f"{pasta}/{arquivo_vista}" in nomes:
                topico.camera, topico.corte, topico.linhas = ler_viewpoint(z.read(f"{pasta}/{arquivo_vista}"))
            arquivo_captura = arquivo_captura or ("snapshot.png" if f"{pasta}/snapshot.png" in nomes else None)
            if arquivo_captura and f"{pasta}/{arquivo_captura}" in nomes:
                topico.captura = z.read(f"{pasta}/{arquivo_captura}")
            topicos.append(topico)
    return topicos


def mesclar(anotacoes: list, topicos: list[TopicoBCF], disciplina_padrao: str, gravar_captura=None) -> tuple[int, int]:
    """Leva os tópicos às anotações: tópico com o GUID de uma anotação atualiza o status e soma os comentários novos
    (pelo GUID, sem duplicar); tópico novo vira anotação da disciplina do rótulo (EST × …) ou da `disciplina_padrao`.
    `gravar_captura(anotacao, bytes)` devolve o caminho da captura gravada. Devolve (novas, atualizadas)."""
    from estructo.modelo.anotacoes import (CATEGORIAS_ANOTACAO, DISCIPLINAS, Anexo, Anotacao, Comentario, Marcacao)
    por_guid = {guid(a.id): a for a in anotacoes}
    novas = atualizadas = 0
    for t in topicos:
        comentarios = [Comentario(c.texto, c.autor, c.data, id=guid(c.guid)) for c in t.comentarios]
        a = por_guid.get(guid(t.guid))
        if a is not None:
            vistos = {guid(c.id) for c in a.comentarios}
            somar = [c for c in comentarios if guid(c.id) not in vistos
                     and not (c.texto.endswith(" [resolvido]") and c.texto[:-12] in {x.texto for x in a.comentarios})]
            ja = {x.caminho for x in a.anexos}
            docs = [Anexo(nome=n, caminho=c) for n, c in t.documentos if c not in ja]
            if somar or a.status != t.status or docs:
                a.comentarios += somar
                a.anexos += docs
                a.status = t.status
                atualizadas += 1
            continue
        disciplina = next((r for r in t.rotulos if r in DISCIPLINAS), disciplina_padrao)
        a = Anotacao(titulo=t.titulo, descricao=t.descricao,
                     categoria=t.tipo if t.tipo in CATEGORIAS_ANOTACAO else "Outra", status=t.status,
                     autor=t.autor, data=t.data, origem="Outra", disciplina=disciplina, id=guid(t.guid),
                     camera=dict(t.camera), comentarios=comentarios,
                     marcacoes=[Marcacao("Linha", [a_, b_]) for a_, b_ in t.linhas],
                     anexos=[Anexo(nome=n, caminho=c) for n, c in t.documentos])
        if t.corte:
            a.estado = {"corte": dict(t.corte)}
        if t.captura and gravar_captura is not None:
            a.captura = gravar_captura(a, t.captura) or ""
        anotacoes.append(a)
        novas += 1
    return novas, atualizadas
