"""T.5/T.8: reserva para o elemento importado do TQS sem DWG nativo: armadura lida do DXF. Sem Qt.

Fase T (ROADMAP T.5 e T.8, PLANEJAMENTO 13.8). Ordem das fontes da armadura importada:
1. o DWG nativo do TQS com o «Ferro Inteligente» (T.5N, `armadura_*`): sempre que existe, é ele;
2. o DXF (`dxf_ferros`), só para o elemento que ficou sem DWG nativo. Todo DXF da pasta do edifício que não é de
   fôrma é lido e indexado pelos títulos dos elementos (``S1``, ``B10=B4=B21``, ``P39 Lances 1 - 5``).

O que a reserva faz com o elemento achado no DXF:
- sapata conferida (as posições batem com a tabela de ferros desenhada e as duas malhas de baixo estão ligadas às
  barras rebatidas, com reta, pernas e direção): vira `armadura_tqs` no formato do DWG nativo e segue o caminho da
  T.5N3e (ferro inteligente, «promovida»). Conferido no edifício de conferência: as 20 posições das 10 sapatas da
  prancha 003 dão as mesmas que o DWG nativo e a tabela `_TB.LST` do TQS;
- os demais (vigas, pilares, blocos, e a sapata que não confere): `desenho_tqs`, a reserva como desenho (T.8): o
  desenho do elemento no DXF levado às camadas do Estructo, sem ferro inteligente; no Detalhar ele entra no lugar do
  detalhe calculado (`aplicar_reservas`), e o aço da folha sai da tabela de ferros desenhada no DXF (o declarado pelo
  TQS; `posicoes_declaradas`). Sem marca de origem na prancha (Eng. Rodrigo, 05/12/2026: «Não insira a marca TQS»):
  a origem e as pendências vão à Central de avisos (TQS-DXF) e ao memorial.
- `promover` relê o DXF (depois de corrigido) e converte em ferros o que o leitor sabe converter (hoje, a sapata).

Hipóteses (D-1016, conservadoras): elemento de título com «+» (um bloco com dois nomes) e grupo de iguais («=») levam
o mesmo desenho para cada nome; a quantidade da tabela do grupo é dividida pelos elementos do grupo; título que não
casa com nenhum elemento do modelo fica de fora, com aviso.
"""
from __future__ import annotations

import copy
import logging
import re
from pathlib import Path

from estructo.tqs import dxf_ferros as df

_LOG = logging.getLogger(__name__)

ORIGEM = "TQS"
APLICACAO = "reserva_tqs"            # o tipo da aplicação do documento de reserva (fica fora do cálculo), com o tipo do
#                                      elemento («reserva_tqs_sapata»): blocos e sapatas dividem o tipo de documento


def aplicacao_da_reserva(tipo: str) -> str:
    return f"{APLICACAO}_{tipo}"
CODIGO_AVISO = "TQS-DXF"
# tipo do elemento → (tipo do documento, aplicação do detalhe calculado, tipo do Detalhar)
TIPOS = {"pilar": ("armadura_pilar", ("pilar", "pilar_lance"), "pilares"),
         "viga": ("armadura_viga", ("viga",), "vigas"),
         "bloco": ("armadura_fundacao", ("bloco",), "blocos"),
         "sapata": ("armadura_fundacao", ("sapata",), "sapatas")}
ALTURA_TITULO_MM = 4.0               # a do título dos detalhes nativos (sapata S2: 4,0 mm)
_FORMA = re.compile(r"^(FOR|ARQ|PLA-FOR|.*-PLA-FOR-)", re.IGNORECASE)     # plantas de fôrma: não têm armadura de elemento


# --- arquivos e índice ---------------------------------------------------------------------------------------------
def dxfs_da_pasta(pasta: str | Path) -> list[Path]:
    """Os DXFs da pasta do edifício (e subpastas) que podem ter desenho de armadura (fora as plantas de fôrma)."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        return []
    return sorted(p for p in pasta.rglob("*") if p.is_file() and p.suffix.upper() == ".DXF"
                  and not _FORMA.match(p.stem))


def indice(arquivos) -> tuple[dict[str, list[tuple]], list[str]]:
    """{nome do elemento: [(caminho, leitura, região, desenho)]} de todos os DXFs, e os avisos dos ilegíveis."""
    saida: dict[str, list[tuple]] = {}
    avisos = []
    for arq in arquivos:
        try:
            des, leituras, regs = df.ler_elementos(arq)
        except df.ErroDXFTQS as erro:
            avisos.append(f"{Path(arq).name}: {erro}")
            continue
        except Exception as erro:                       # DXF fora do padrão: não derruba a importação
            avisos.append(f"{Path(arq).name}: não lido ({type(erro).__name__}: {erro})")
            continue
        por_titulo = {r.titulo: r for r in regs}
        for lei in leituras:
            reg = por_titulo.get(lei.titulo)
            if lei.posicoes:
                saida.setdefault(lei.nome, []).append((Path(arq), lei, reg, des))
    return saida, avisos


def _escolher(achados: list[tuple]) -> tuple | None:
    """O melhor desenho do elemento entre os DXFs: conferido, depois mais posições ligadas, depois o primeiro."""
    if not achados:
        return None
    return max(achados, key=lambda a: (a[1].conferido, sum(p.confianca == "alta" for p in a[1].posicoes),
                                       -achados.index(a)))


# --- sapata promovida (ferro inteligente) ----------------------------------------------------------------------------
def dados_da_sapata(lei: df.LeituraElemento) -> dict | None:
    """As posições da sapata no formato do DWG nativo (`armadura_blocos.dados_do_bloco`), ou None quando não dá para
    converter: sem conferência com a tabela, sem a barra rebatida ligada de cada posição, ou sem as duas malhas de
    baixo (uma por direção). A direção da faixa de distribuição é a perpendicular à do reto (`armadura_sapatas.direcao`)."""
    if not lei.barras_ligadas:
        return None
    baixo = {p.direcao for p in lei.posicoes if p.superior is False and p.direcao}
    if baixo != {"x", "y"}:
        return None
    ferros = []
    for p in lei.posicoes:
        faixa = [0.0, 0.0, 0.0, 1.0] if p.direcao == "x" else [0.0, 0.0, 1.0, 0.0]
        ferros.append({"n": p.marca, "tipo": "reto", "codigo": 0, "qtd": int(p.quantidade), "mult": 1,
                       "phi": float(p.bitola), "reto": float(p.reto), "dobra_ini": float(p.dobra_inicio),
                       "dobra_fim": float(p.dobra_fim), "superior": bool(p.superior), "b": None, "h": None,
                       "cobrimento": None, "esp": p.espacamento, "variaveis": [], "poligono": [], "faixas": [faixa]})
    return {"origem": ORIGEM, "arquivo": lei.arquivo, "titulo": lei.titulo, "leitor": "dxf", "ferros": ferros,
            "avisos": []}             # o mesmo detalhe que o DWG nativo daria (a origem DXF fica em «leitor»)


# --- reserva como desenho (T.8) --------------------------------------------------------------------------------------
def _nivel(camada: str, camadas_barras) -> int:
    c = camada.upper()
    if camada in camadas_barras:
        return df.NIVEL_BARRA
    if c in df.NIVEL_DA_CAMADA:
        return df.NIVEL_DA_CAMADA[c]
    if c.isdigit() and 200 <= int(c) <= 255:
        return int(c)
    return df.NIVEL_CONTORNO


# os nomes dos níveis do detalhe nativo da sapata (`aplicacoes.sapata_desenho`): o nome leva o nível à camada e à cor
# do escritório na saída (`saida_folha.categoria_do_nivel`: «Ferros» vai a FERRO, azul; «Título» a TITULOS)
# o nível 1 recebe os textos e contornos da camada de textos da prancha (TEXTARM): o nome não começa por «Nota», que
# `folha.na_folha` tira da prancha (pedido de 14/11/2026)
NOMES_DOS_NIVEIS = {220: "Ferros", 239: "Barras na planta e no corte", 224: "Barras cortadas", 1: "Textos e contornos",
                    221: "Distribuição e cotas", 216: "Indicação", 222: "Título", 226: "Marcas e títulos de corte",
                    253: "Forma", 210: "Projeção", 248: "Direção da laje"}


def _nome_do_nivel(n: int) -> str:
    return NOMES_DOS_NIVEIS.get(n, f"Nível {n}")


def documento_da_reserva(lei: df.LeituraElemento, reg: df.RegiaoElemento, des: df.DesenhoDXF, tipo_doc: str,
                         descartadas: list | None = None):
    """O desenho do elemento no DXF como documento do Estructo (`DocumentoDesenho`): as entidades da região do
    elemento, em metros do objeto (escala do desenho lida das barras ligadas; sem barra ligada, a «(ESCALA 1:N)» do
    título), com o canto de baixo à esquerda na origem, cada camada no nível do Estructo (`dxf_ferros.NIVEL_DA_CAMADA`;
    a camada das barras ligadas vai à de barra rebatida, 220). Sem a tabela da prancha e sem moldura.

    D6 (revisão de 10/12/2026): a entidade que o ezdxf não copia ou não transforma fica de fora como antes, mas entra em
    `descartadas` («LINE: motivo»), que `reserva` leva às pendências do elemento."""
    from ezdxf.math import Matrix44

    from estructo.desenho import documento as dd
    from estructo.desenho.importar_dxf_detalhe import importar
    if lei.caixa is None or des.documento is None:
        return None
    titulos = [df.TextoDXF(r_x, r_y, r_h, 0.0, "", "", -1) for r_x, r_y, r_h in _titulos_do_arquivo(des)]
    x0, y0, x1, y1 = lei.caixa
    margem = 2.0 * reg.altura
    # EO.2 (07/12/2026, OBRA-3, folhas 009–011): na prancha de pilares do TQS cada pilar fica num quadro fechado
    # (camada INDICACAO) com o título dentro; sem ele, a região pelo «título mais próximo» levava ao último pilar de
    # cada linha o carimbo do cliente, a tabela e os quadros dos vizinhos. Com o quadro, só o que está dentro dele
    quadro = moldura_do_titulo(des, reg)
    if quadro is not None:
        x0, y0, x1, y1 = quadro
        margem = 0.25 * reg.altura
    s = lei.escala or float(lei.escala_desenho)          # cm por unidade do arquivo
    meu = next((k for k, t in enumerate(titulos) if abs(t.x - reg.x) < 1e-9 and abs(t.y - reg.y) < 1e-9), None)
    grupos: dict[int, list] = {}
    for e, (rx, ry) in des.entidades:
        if not (x0 - margem <= rx <= x1 + margem and y0 - margem <= ry <= y1 + margem):
            continue
        if quadro is None and meu is not None and df._dono(rx, ry, titulos) != meu:
            continue
        if _maior_que(e, (x1 - x0) + 2 * margem, (y1 - y0) + 2 * margem):
            continue                                      # moldura, carimbo, linhas da prancha
        try:
            c = e.copy()
            c.transform(Matrix44.chain(Matrix44.translate(-x0, -y0, 0.0), Matrix44.scale(s, s, s)))
        except Exception as erro:                       # noqa: BLE001 (entidade que o ezdxf não copia: conta e segue)
            if descartadas is not None:
                descartadas.append(f"{e.dxftype()}: {type(erro).__name__}")
            _LOG.debug("reserva %s: %s não lida", lei.nome, e.dxftype(), exc_info=True)
            continue
        grupos.setdefault(_nivel(str(e.dxf.get("layer", "0")), lei.camadas_barras), []).append(c)
    objetos, niveis = [], []
    for n in sorted(grupos):
        det, _rel = importar(des.documento, lei.nome, "TQS", escala=lei.escala_desenho, unidade="cm",
                             entidades=grupos[n], no_canto=False)
        if not (det.primitivas or det.anotacoes):
            continue
        if n == df.NIVEL_TITULO:                         # o título na altura do título do Estructo (4 mm)
            for a in det.anotacoes:
                a.altura_texto = ALTURA_TITULO_MM
        niveis.append(dd.NivelDesenho(n, _nome_do_nivel(n)))
        objetos += [dd.ObjetoDesenho(n, primitiva=p) for p in det.primitivas]
        objetos += [dd.ObjetoDesenho(n, anotacao=a) for a in det.anotacoes]
    if not objetos:
        return None
    return dd.DocumentoDesenho(tipo=tipo_doc, nome=lei.nome, escala=lei.escala_desenho, niveis=niveis,
                               objetos=objetos)


def moldura_do_titulo(des: df.DesenhoDXF, reg) -> tuple[float, float, float, float] | None:
    """O menor quadro fechado de 4 lados (polilinha retangular, alinhada aos eixos) que contém o ponto do título do
    elemento e tem pelo menos 5 alturas do título de cada lado: o quadro que o TQS desenha em volta de cada pilar da
    prancha (EO.2). Os quadros maiores que a metade da folha (a moldura da prancha) ficam de fora. None sem quadro."""
    h = float(reg.altura or 0.0)
    if h <= 0:
        return None
    todos = [(e, p) for e, p in des.entidades if e.dxftype() in ("LWPOLYLINE", "POLYLINE")]
    xs = [p[0] for _e, p in des.entidades] or [0.0]
    ys = [p[1] for _e, p in des.entidades] or [0.0]
    meia_folha = 0.5 * max(max(xs) - min(xs), max(ys) - min(ys))
    melhor = None
    for e, _p in todos:
        try:
            t = e.dxftype()
            if t == "POLYLINE" and not e.is_2d_polyline:
                continue
            pts = [(float(v[0]), float(v[1])) for v in (e.vertices_in_wcs() if t == "LWPOLYLINE" else e.points_in_wcs())]
            fechada = bool(e.closed if t == "LWPOLYLINE" else e.is_closed)
        except Exception:
            continue
        if not fechada and len(pts) == 5 and pts[0] == pts[-1]:
            fechada = True
        if pts and pts[0] == pts[-1]:
            pts = pts[:-1]
        if not fechada or len(pts) != 4:
            continue
        qx0, qy0 = min(x for x, _ in pts), min(y for _, y in pts)
        qx1, qy1 = max(x for x, _ in pts), max(y for _, y in pts)
        if any(min(abs(x - qx0), abs(x - qx1)) > 1e-6 or min(abs(y - qy0), abs(y - qy1)) > 1e-6 for x, y in pts):
            continue                                         # não é retângulo alinhado aos eixos
        w, hh = qx1 - qx0, qy1 - qy0
        if w < 5 * h or hh < 5 * h or max(w, hh) > meia_folha:
            continue
        if not (qx0 <= reg.x <= qx1 and qy0 <= reg.y <= qy1):
            continue
        if melhor is None or w * hh < (melhor[2] - melhor[0]) * (melhor[3] - melhor[1]):
            melhor = (qx0, qy0, qx1, qy1)
    return melhor


def _titulos_do_arquivo(des: df.DesenhoDXF):
    regs, _t = df.regioes(des)
    return [(r.x, r.y, r.altura) for r in regs]


def _maior_que(e, largura: float, altura: float) -> bool:
    try:
        from estructo.desenho.caixa_ezdxf import bbox
        b = bbox.extents([e], fast=True)
        if not b.has_data:
            return False
        return (b.extmax.x - b.extmin.x) > largura + 1e-9 or (b.extmax.y - b.extmin.y) > altura + 1e-9
    except Exception:
        return False


def pendencia_descartadas(descartadas: list[str]) -> str:
    """D6: «3 entidades do desenho do TQS não foram lidas (2 HATCH, 1 MTEXT)»."""
    from collections import Counter
    tipos = Counter(d.split(":", 1)[0] for d in descartadas)
    n = len(descartadas)
    lista = ", ".join(f"{q} {t}" for t, q in sorted(tipos.items()))
    return (f"{n} entidade{'s' if n > 1 else ''} do desenho do TQS não {'foram lidas' if n > 1 else 'foi lida'} "
            f"({lista}): o detalhe importado pode estar sem elas")


def reserva(tipo: str, lei: df.LeituraElemento, reg, des, caminho: Path) -> dict:
    """O `desenho_tqs` do elemento: a origem, as posições lidas com a confiança, a tabela de ferros desenhada, as
    pendências e o documento do desenho (forma serializável de `DocumentoDesenho`)."""
    from estructo.desenho import documento as dd
    descartadas: list[str] = []
    doc = documento_da_reserva(lei, reg, des, TIPOS[tipo][0], descartadas) if reg is not None else None
    pendencias = list(lei.pendencias)
    if descartadas:
        pendencias.append(pendencia_descartadas(descartadas))
    return {"origem": ORIGEM, "leitor": "dxf", "arquivo": f"{caminho.name} ({lei.titulo})", "caminho": str(caminho),
            "titulo": lei.titulo, "conferido": lei.conferido, "iguais": lei.iguais,
            "posicoes": [p.para_dict() for p in lei.posicoes],
            "tabela": [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in (lei.tabela or [])],
            "pendencias": pendencias, "escala": lei.escala_desenho,
            "documento": dd.para_dict(doc) if doc is not None else None}


# --- importação --------------------------------------------------------------------------------------------------------
def elementos_sem_dwg(edificio):
    """(tipo, elemento, pavimento) de todo pilar, viga, bloco e sapata sem armadura do DWG nativo do TQS."""
    for p in edificio.pilares:
        if not getattr(p, "armadura_tqs", None):
            yield "pilar", p, None
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if not getattr(v, "armadura_tqs", None):
                yield "viga", v, pav
        for b in getattr(pav, "blocos", None) or ():
            if not getattr(b, "armadura_tqs", None):
                yield "bloco", b, pav
        for s in getattr(pav, "sapatas", None) or ():
            if not getattr(s, "armadura_tqs", None):
                yield "sapata", s, pav


def _candidatos(tipo: str, elem, pav, idx, pastas: dict, repetidos: set) -> list[tuple] | None:
    """Os desenhos do DXF que podem ser deste elemento. Elemento de pavimento: os DXFs da pasta da planta dele no TQS
    (`pastas`, {id do pavimento: pasta}); sem nenhum lá, os de fora das pastas de planta, só se o nome não se repete
    em outro pavimento do modelo (a V1 de cada planta). None: nome repetido sem o DXF na pasta da planta (ambíguo)."""
    achados = idx.get(elem.nome, [])
    if pav is None or not achados:
        return achados
    def dentro(caminho: Path, pasta) -> bool:
        try:
            return Path(caminho).resolve().is_relative_to(Path(pasta).resolve())
        except OSError:
            return False
    minha = pastas.get(pav.id)
    if minha is not None:
        proprios = [a for a in achados if dentro(a[0], minha)]
        if proprios:
            return proprios
    fora = [a for a in achados if not any(dentro(a[0], p) for p in pastas.values())]
    if not fora:
        return []
    if (tipo, elem.nome) in repetidos:
        return None
    return fora


def _repetidos(edificio) -> set:
    """(tipo, nome) dos elementos de pavimento com o mesmo nome em mais de um pavimento."""
    vistos: dict[tuple, set] = {}
    for tipo, elem, pav in _todos(edificio):
        if pav is not None:
            vistos.setdefault((tipo, elem.nome), set()).add(pav.id)
    return {k for k, v in vistos.items() if len(v) > 1}


def aplicar_na_importacao(pasta: str | Path, edificio, pastas: dict | None = None) -> list[str]:
    """Lê os DXFs da pasta do edifício e grava a reserva nos elementos sem DWG nativo (depois dos leitores do DWG).
    `pastas`: {id do pavimento: pasta da planta no TQS}, para achar o DXF do elemento de cada planta (D-1016).
    Devolve os avisos da importação (um resumo, os DXFs ilegíveis e os elementos com pendência)."""
    pastas = pastas or {}
    sem = list(elementos_sem_dwg(edificio))
    if not sem:
        return []
    arquivos = dxfs_da_pasta(pasta)
    if not arquivos:
        return []
    idx, avisos = indice(arquivos)
    repetidos = _repetidos(edificio)
    promovidas, desenhos, com_pendencia, ambiguos = [], [], [], []
    for tipo, elem, pav in sem:
        cands = _candidatos(tipo, elem, pav, idx, pastas, repetidos)
        if cands is None:
            ambiguos.append(f"{elem.nome} ({pav.nome})")
            continue
        achado = _escolher(cands)
        if achado is None:
            continue
        caminho, lei, reg, des = achado
        if tipo == "sapata":
            dados = dados_da_sapata(lei)
            if dados is not None:
                elem.armadura_tqs = dados
                elem.desenho_tqs = {}
                promovidas.append(elem.nome)
                continue
        elem.desenho_tqs = reserva(tipo, lei, reg, des, caminho)
        desenhos.append(elem.nome)
        if lei.pendencias:
            com_pendencia.append(elem.nome)
    if promovidas:
        avisos.append(f"armadura de {len(promovidas)} sapata(s) sem DWG nativo lida do DXF e conferida com a tabela "
                      f"do DXF: {', '.join(promovidas)}")
    if desenhos:
        avisos.append(f"{len(desenhos)} elemento(s) sem DWG nativo entram como desenho do DXF, sem ferro inteligente: "
                      f"{', '.join(desenhos)}" + (f"; com pendência: {', '.join(com_pendencia)}" if com_pendencia
                                                  else ""))
    if ambiguos:
        avisos.append(f"DXF do TQS não usado em {len(ambiguos)} elemento(s) sem DWG nativo: o nome se repete em mais de "
                      f"um pavimento e o DXF não está na pasta da planta: {', '.join(ambiguos)}")
    return avisos


# --- detalhar: o desenho de reserva no lugar do detalhe calculado ----------------------------------------------------
def com_reserva(edificio):
    """(tipo, elemento, pavimento) dos elementos com reserva como desenho."""
    for tipo, elem, pav in _todos(edificio):
        if getattr(elem, "desenho_tqs", None) and elem.desenho_tqs.get("documento"):
            yield tipo, elem, pav


def _todos(edificio):
    for p in edificio.pilares:
        yield "pilar", p, None
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            yield "viga", v, pav
        for b in getattr(pav, "blocos", None) or ():
            yield "bloco", b, pav
        for s in getattr(pav, "sapatas", None) or ():
            yield "sapata", s, pav


def e_reserva(doc) -> bool:
    a = doc.aplicacao if isinstance(getattr(doc, "aplicacao", None), dict) else {}
    return str(a.get("tipo") or "").startswith(APLICACAO)


def documento_do_elemento(tipo: str, elem, pavimento_id: str, edificio=None):
    """O documento de reserva do elemento para o projeto (ids novos), com a aplicação «reserva_tqs». Com o edifício, os
    nomes dos níveis do pilar saem os do modelo (`renomear_niveis_do_pilar`)."""
    from estructo.desenho import documento as dd
    doc = dd.de_dict(copy.deepcopy(elem.desenho_tqs["documento"]))
    if int(elem.desenho_tqs.get("iguais") or 1) > 1:
        so_o_elemento(doc, elem.nome)
    sobras = renomear_niveis_do_pilar(doc, edificio, elem) if tipo == "pilar" and edificio is not None else []
    novo = dd.DocumentoDesenho(tipo=doc.tipo, nome=elem.nome, escala=doc.escala, niveis=doc.niveis,
                               objetos=[dd.ObjetoDesenho(o.nivel, o.primitiva, o.anotacao, ferro=o.ferro)
                                        for o in doc.objetos])
    r = elem.desenho_tqs
    novo.aplicacao = {"tipo": aplicacao_da_reserva(tipo), "elemento": tipo, "elemento_id": elem.id, "arquivo": r.get("arquivo", ""),
                      "tabela": copy.deepcopy(r.get("tabela") or []), "iguais": int(r.get("iguais") or 1),
                      "pendencias": list(r.get("pendencias") or []), "conferido": bool(r.get("conferido"))}
    if sobras:
        novo.aplicacao["niveis_do_tqs"] = sobras
    novo.pavimento_id = pavimento_id
    return novo


def aplicar_reservas(edificio, docs: list, tipos, pavimentos=None, pilares=frozenset()) -> tuple[list, list[str]]:
    """Os documentos do Detalhar com a reserva como desenho no lugar do detalhe calculado do elemento (T.8): o detalhe
    calculado só do elemento sai; o do grupo de iguais que o inclui fica, com aviso (igualação a desfazer).
    `pavimentos` (ids, G.9): só os elementos dessas plantas e, dos sem planta, os `pilares` (nomes)."""
    avisos = []
    saida = list(docs)
    for tipo, elem, pav in com_reserva(edificio):
        tipo_doc, apps, det = TIPOS[tipo]
        if det not in tipos:
            continue
        if pavimentos is not None and not (elem.nome in pilares if pav is None else pav.id in pavimentos):
            continue
        do_elem, do_grupo = [], []
        for d in saida:
            a = d.aplicacao if isinstance(d.aplicacao, dict) else {}
            # EO.2 (07/12/2026, OBRA-3 P101/P103/P105): o detalhe «IMPOSSÍVEL DIMENSIONAR» do elemento também sai; a
            # reserva traz a armadura do TQS (ficavam os dois na folha)
            app = a.get("elemento") if a.get("tipo") == "impossivel_dimensionar" else a.get("tipo")
            if d.tipo != tipo_doc or app not in apps:
                continue
            if pav is not None and d.pavimento_id != pav.id:
                continue                                  # a V1 de outro pavimento não é este elemento
            nomes = (d.nome or "").split(" ")[0].split("=")
            if elem.nome in nomes:
                (do_elem if len(nomes) == 1 else do_grupo).append(d)
        if do_grupo:
            avisos.append(f"{elem.nome}: desenho do DXF do TQS não usado, o elemento está igualado a outros "
                          f"({do_grupo[0].nome}); desfaça a igualação para detalhar pela reserva")
            continue
        pav_id = pav.id if pav is not None else (do_elem[0].pavimento_id if do_elem else "")
        saida = [d for d in saida if not any(d is x for x in do_elem)]
        novo = documento_do_elemento(tipo, elem, pav_id, edificio)
        if novo.aplicacao.get("niveis_do_tqs"):
            avisos.append(f"{elem.nome}: nível do desenho do TQS sem nível do modelo casado, ficou o nome do TQS: "
                          + ", ".join(novo.aplicacao["niveis_do_tqs"]) + " (D-1353)")
        saida.append(novo)
    return saida, avisos


# --- nomes dos níveis do pilar ---------------------------------------------------------------------------------------
# EO.5b (07/12/2026, OBRA-3, P104–P106 na folha 008): o desenho de pilar do TQS escreve o nome de cada nível
# (camada INDICACAO, nível 216 da reserva) com o título que o pavimento tinha quando o TQS-Pilar rodou («1o Andar»,
# «Cobertura», «TOPO_FUN» no DXF R00); a entrega R01 e o detalhe nativo do Estructo escrevem o nome do pavimento
# («SUPERIOR», «COBERTURA»). A reserva troca o texto pelo nível do modelo no mesmo critério do detalhe nativo
# (`pilar_desenho.rotulo_do_nivel`). Casamento (D-1353, hipótese): os textos de baixo para cima, um por linha de nível,
# vão aos níveis do pilar na mesma ordem: os do lance contínuo (o TQS não desenha o pavimento atravessado sem travamento,
# EO.5a) ou, se a contagem não bater, os de todos os pavimentos; sem contagem igual, o de baixo vai à base, o de cima ao
# topo e os do meio pelo nome (sem acento e sem a numeração), e o que não casar fica como está, com aviso.
def _chave_nome(nome: str) -> str:
    import unicodedata

    from estructo.modelo import nome_curto
    t = unicodedata.normalize("NFKD", nome_curto(str(nome or ""))).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", t)


def niveis_do_pilar(edificio, pilar, unir: bool = True) -> list:
    """As ocorrências de pavimento (`Instancia`, de baixo para cima) em que o desenho do pilar marca nível: a base do
    primeiro lance e o topo de cada lance (com `unir`, os lances contínuos sem travamento são um só, como o TQS)."""
    from estructo.modelo.travamento_pilar import grupos_de_trechos
    try:
        grupos = grupos_de_trechos(edificio, pilar, unir=unir)
    except (StopIteration, ValueError, KeyError):     # pilar sem planta de nascimento/morte no modelo
        return []
    grupos = [g for g in grupos if g]
    if not grupos:
        return []
    return [grupos[0][0].base] + [g[-1].topo for g in grupos]


_MULTIPLICIDADE = re.compile(r"^\s*\d+\s*[xX]\s*$")


def so_o_elemento(doc, nome: str) -> None:
    """EO.5b (07/12/2026, OBRA-3 P102=P110 na folha 008): o desenho de um grupo de iguais do TQS sai uma vez por
    elemento (D-1016, a tabela já leva a quantidade de um), então o título leva só o nome do elemento («P102=P110 Lances
    3 - 4» → «P102 Lances 3 - 4») e a marca de quantidade do TQS («2X», camada INDICACAO) sai: com ela o desenho dizia
    duas vezes o aço de um pilar."""
    tirar = []
    for o in doc.objetos:
        a = o.anotacao
        if a is None or getattr(a, "tipo", "") != "Texto":
            continue
        if o.nivel == df.NIVEL_TITULO:
            m = df._NOME_ELEMENTO.match(a.texto or "")
            if m and "=" in m.group(0) and nome in re.split(r"\s*=\s*", m.group(0)):
                a.texto = nome + (a.texto or "")[m.end():]
        elif _MULTIPLICIDADE.match(a.texto or ""):
            tirar.append(o)
    doc.objetos = [o for o in doc.objetos if not any(o is t for t in tirar)]


def _textos_de_nivel(doc) -> list:
    """Os textos de nível da reserva (nível 216, camada INDICACAO do TQS), um por linha de nível, de baixo para cima."""
    linhas: list[list] = []
    for o in doc.objetos:
        a = o.anotacao
        if o.nivel != df.NIVEL_DA_CAMADA["INDICACAO"] or a is None or getattr(a, "tipo", "") != "Texto":
            continue
        if not (a.texto or "").strip() or not a.pontos or _MULTIPLICIDADE.match(a.texto):
            continue
        y = float(a.pontos[0][1])
        tol = 0.5 * float(a.altura_texto or 0.0) * max(1, int(doc.escala or 1)) / 1000.0
        linha = next((li for li in linhas if abs(li[0] - y) <= max(tol, 1e-3)), None)
        if linha is None:
            linhas.append([y, [a]])
        else:
            linha[1].append(a)
    return [li[1] for li in sorted(linhas, key=lambda li: li[0])]


def renomear_niveis_do_pilar(doc, edificio, pilar) -> list[str]:
    """Troca no documento de reserva do pilar o nome de cada nível pelo do modelo (D-1353). Devolve os textos que
    ficaram como estavam (sem nível do modelo casado)."""
    from estructo.aplicacoes.pilar_desenho import rotulo_do_nivel
    linhas = _textos_de_nivel(doc)
    if not linhas:
        return []
    casados: dict[int, object] = {}
    for unir in (True, False):
        niveis = niveis_do_pilar(edificio, pilar, unir=unir)
        if niveis and len(niveis) == len(linhas):
            casados = dict(enumerate(niveis))
            break
    if not casados:
        niveis = niveis_do_pilar(edificio, pilar, unir=False)
        if niveis:
            casados = {0: niveis[0], len(linhas) - 1: niveis[-1]}
            por_nome = {_chave_nome(i.nome): i for i in niveis[1:-1]}
            for k in range(1, len(linhas) - 1):
                i = por_nome.get(_chave_nome(linhas[k][0].texto))
                if i is not None:
                    casados[k] = i
    sobras = []
    for k, textos in enumerate(linhas):
        inst = casados.get(k)
        for a in textos:
            if inst is not None and getattr(inst, "nome", ""):
                a.texto = rotulo_do_nivel(inst.nome)
            else:
                sobras.append(a.texto.strip())
    return sobras


# --- aço declarado (tabela de ferros do DXF) -------------------------------------------------------------------------
def posicoes_declaradas(doc, elemento: str = "") -> list:
    """As posições do documento de reserva pela tabela de ferros desenhada no DXF (`ferros.Posicao`, por elemento:
    a quantidade da tabela do grupo de iguais dividida pelos elementos dele). Vazio fora da reserva."""
    from estructo.desenho import ferros as fe
    from estructo.tqs.tabela_ferros import ACO_DO_TQS
    if not e_reserva(doc):
        return []
    a = doc.aplicacao
    iguais = max(1, int(a.get("iguais") or 1))
    saida = []
    for aco, pos, bit, qtd, unit, _total in a.get("tabela") or []:
        aco = ACO_DO_TQS.get(aco, aco)
        if aco not in fe.ACOS:
            continue
        q = int(qtd) // iguais if int(qtd) % iguais == 0 else int(qtd)
        saida.append(fe.Posicao(elemento=elemento, marca=int(pos), aco=aco, bitola_mm=float(bit), quantidade=q,
                                comprimento_cm=int(unit)))
    return sorted(saida, key=lambda p: p.marca)


# --- promover a ferros ------------------------------------------------------------------------------------------------
def promover(edificio, elemento_id: str):
    """«Desenho em ferros» (T.8): relê o DXF da reserva do elemento (corrigido depois) e, se o leitor converte o tipo
    e a leitura confere, troca a reserva pela armadura do TQS (ferro inteligente), numa diferença. Recusa (ValueError)
    com o motivo: tipo sem conversão (vigas, pilares e blocos ainda só como desenho), DXF que sumiu, pendências."""
    from estructo.modelo import comandos as cm
    achado = next(((t, e, p) for t, e, p in _todos(edificio) if e.id == elemento_id), None)
    if achado is None:
        raise ValueError("elemento não encontrado")
    tipo, elem, _pav = achado
    r = getattr(elem, "desenho_tqs", None) or {}
    if not r:
        raise ValueError(f"{elem.nome}: sem desenho do DXF do TQS")
    if tipo != "sapata":
        raise ValueError(f"{elem.nome}: o leitor do DXF ainda não converte {tipo} em ferros; fica como desenho")
    caminho = Path(r.get("caminho") or "")
    if not caminho.is_file():
        raise ValueError(f"{elem.nome}: DXF {caminho.name or r.get('arquivo')} não encontrado")
    idx, _av = indice([caminho])
    achados = [a for a in idx.get(elem.nome, []) if a[1].titulo == r.get("titulo")] or idx.get(elem.nome, [])
    esc = _escolher(achados)
    if esc is None:
        raise ValueError(f"{elem.nome}: o elemento não está mais no DXF {caminho.name}")
    dados = dados_da_sapata(esc[1])
    if dados is None:
        pend = "; ".join(esc[1].pendencias) or "barras rebatidas das malhas de baixo não ligadas às chamadas"
        raise ValueError(f"{elem.nome}: o DXF ainda não confere ({pend})")
    from estructo.tqs.forma_importada import CHAVE
    if r.get(CHAVE):
        dados[CHAVE] = r[CHAVE]                           # a fôrma da importação segue com a armadura (T.9, D-1015)
    return cm.alterar(edificio, elem.id, armadura_tqs=dados, desenho_tqs={})


def promover_todos(edificio):
    """«TQS › Desenho em ferros»: `promover` em todo elemento com desenho do DXF, numa diferença só. Devolve
    (diferença, linhas do relatório: (elemento, resultado))."""
    from estructo.modelo import comandos as cm
    alterados, linhas = [], []
    for _tipo, elem, _pav in list(_todos(edificio)):
        if not getattr(elem, "desenho_tqs", None):
            continue
        try:
            alterados += promover(edificio, elem.id).alterados
            linhas.append((elem.nome, "promovido a ferros (armadura do TQS lida do DXF, conferida)"))
        except ValueError as erro:
            linhas.append((elem.nome, str(erro).split(": ", 1)[-1]))
    return cm.Diferenca("Desenho em ferros", edificio.id, alterados=tuple(alterados)), linhas


# --- Central de avisos ----------------------------------------------------------------------------------------------
def avisos_da_reserva(projeto, edificio) -> list:
    """T.8 (Central de avisos): um aviso TQS-DXF por elemento que entrou como desenho do DXF, sem ferro inteligente,
    com as pendências da leitura (o aço da folha é o declarado na tabela do DXF)."""
    from estructo import avisos as av
    saida = []
    for tipo, elem, pav in _todos(edificio):
        r = getattr(elem, "desenho_tqs", None) or {}
        if not r:
            continue
        pend = r.get("pendencias") or []
        texto = (f"{elem.nome}: desenho importado do DXF do TQS ({r.get('arquivo', '')}), sem ferro inteligente; o aço "
                 f"da folha é o declarado na tabela do DXF")
        if pend:
            texto += "; pendências: " + "; ".join(pend[:6]) + (f" (+{len(pend) - 6})" if len(pend) > 6 else "")
        saida.append(av.Aviso(CODIGO_AVISO, av.AVISO, texto, elem.id, av.TQS, pav.id if pav is not None else None))
    return saida
