"""Referência externa (Modelo › Planta › Referência externa, thread «Interface e funções», 15/11/2026). Sem Qt.

P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 10): a referência fica LIGADA ao arquivo. O projeto guarda o caminho do
DXF, a assinatura do conteúdo (SHA-1) e a última geometria lida; quando o DXF muda, `recarregar_referencia` relê o
arquivo (a tela vigia o arquivo e recarrega sozinha). Sem o arquivo, a última cópia continua na planta e a árvore
avisa. Configuração por referência (`CONFIG_PADRAO`): cores originais do DXF, seleção bloqueada, escala e
visibilidade; na árvore, a pasta «Referências externas» de cada pavimento lista as referências dele.

O DXF da arquitetura (ou de outro projeto) entra na planta como um `DesenhoPlanta` "Detalhe" com o conteúdo marcado
`tamanho_real` (`e_referencia`): uma cópia da geometria (linhas, polilinhas, círculos e arcos, também os de dentro de blocos) em m do modelo, sem fator
de escala (`DetalheTipico.tamanho_real`). A cópia fica no projeto, como o detalhe típico, para abrir igual em outra
máquina; «Ligar/desligar referências» esconde todas. Textos, cotas e hachuras do DXF ficam de fora (hipótese D-392,
item 10: a referência é fundo de lançamento, não desenho a emitir).

Unidade: a do cabeçalho do DXF ($INSUNITS: 4 mm, 5 cm, 6 m, 1 polegada, 2 pé); sem unidade (0), a escolhida na janela
(padrão m). Polilinha com arco (bulge) entra com os vértices ligados por retas (hipótese D-392, item 10).
"""
from __future__ import annotations

import math
import re
from dataclasses import replace
from pathlib import Path

UNIDADES_DXF = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}       # $INSUNITS → m
NOMES_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
COR_REFERENCIA = "#9E9E9E"
# P.17g: configuração de fábrica de cada referência. Seleção livre (como antes; o fundo bloqueia-se pela árvore) e
# cinza único (as cores do DXF só com «Mostrar cores originais», para não confundir com os elementos do modelo)
CONFIG_PADRAO = {"arquivo": "", "assinatura": "", "unidade": "m", "cores": [], "cores_originais": False,
                 "bloqueada": False, "escala": 1.0, "visivel": True, "ambientes": [],
                 "terreno": []}
CAMPOS_CONFIGURAVEIS = ("cores_originais", "bloqueada", "escala", "visivel")
ESTADOS = ("Em dia", "Arquivo alterado", "Arquivo não encontrado", "Sem arquivo ligado")


def e_referencia(desenho) -> bool:
    """O desenho é uma referência externa (detalhe com a geometria em tamanho real)."""
    return getattr(desenho, "tipo", "") == "Detalhe" and isinstance(getattr(desenho, "conteudo", None), dict) \
        and bool(desenho.conteudo.get("tamanho_real"))


def unidade_do_arquivo(documento) -> float | None:
    """Fator para m pelo $INSUNITS do cabeçalho; None quando o DXF não diz (0 ou ausente)."""
    return UNIDADES_DXF.get(int(documento.header.get("$INSUNITS", 0) or 0))


def _no_mundo(ent, x: float, y: float, z: float = 0.0) -> tuple[float, float]:
    """Ponto do sistema da entidade (OCS: CIRCLE, ARC, LWPOLYLINE e POLYLINE 2D) no sistema global (WCS). Bloco
    espelhado gera extrusão (0, 0, −1): sem a conversão, a geometria cai do outro lado da origem."""
    p = ent.ocs().to_wcs((x, y, z))
    return (p[0], p[1])


def _hex(rgb) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(int(c) for c in rgb))


def _cor_da_entidade(ent, cor_do_bloco: str) -> str:
    """Cor do DXF em #RRGGBB: cor verdadeira, senão a ACI; BYLAYER (256) é a da camada e BYBLOCK (0), a do bloco que
    a insere. A ACI 7 (branco/preto) volta como #FFFFFF: a tela troca pela cor do texto no fundo claro."""
    from ezdxf import colors
    if ent.dxf.hasattr("true_color"):
        return _hex(colors.int2rgb(ent.dxf.true_color))
    aci = ent.dxf.get("color", 256)
    if aci == 0:
        return cor_do_bloco
    if aci == 256:
        doc = ent.doc
        camada = doc.layers.get(ent.dxf.get("layer", "0")) if doc is not None else None
        if camada is None:
            return "#FFFFFF"
        if camada.dxf.hasattr("true_color"):
            return _hex(colors.int2rgb(camada.dxf.true_color))
        aci = abs(camada.dxf.get("color", 7)) or 7
    return _hex(colors.aci2rgb(min(max(int(aci), 1), 255)))


def _primitivas_da_entidade(ent, f: float, profundidade: int = 0, cores: list | None = None,
                            cor_do_bloco: str = "#FFFFFF") -> list:
    """Primitivas em m; com `cores`, acrescenta a cor do DXF de cada primitiva, na mesma ordem."""
    saida = _primitivas_da_entidade_sem_cor(ent, f, profundidade, cores, cor_do_bloco)
    if cores is not None and ent.dxftype() != "INSERT":
        cores.extend([_cor_da_entidade(ent, cor_do_bloco)] * len(saida))
    return saida


def _primitivas_da_entidade_sem_cor(ent, f: float, profundidade: int, cores, cor_do_bloco: str) -> list:
    from estructo.desenho.detalhes_tipicos import Primitiva
    tipo = ent.dxftype()
    if tipo == "LINE":                                    # LINE já é global
        a, b = ent.dxf.start, ent.dxf.end
        return [Primitiva("Linha", [(a.x * f, a.y * f), (b.x * f, b.y * f)])]
    if tipo == "LWPOLYLINE":
        z = ent.dxf.elevation
        pts = [tuple(c * f for c in _no_mundo(ent, x, y, z)) for x, y in ent.get_points("xy")]
        return [Primitiva("Polilinha", pts, fechada=bool(ent.closed))] if len(pts) >= 2 else []
    if tipo == "POLYLINE" and not ent.is_3d_polyline and not ent.is_polygon_mesh and not ent.is_poly_face_mesh:
        pts = [tuple(c * f for c in _no_mundo(ent, v.dxf.location.x, v.dxf.location.y, v.dxf.location.z))
               for v in ent.vertices]
        return [Primitiva("Polilinha", pts, fechada=bool(ent.is_closed))] if len(pts) >= 2 else []
    if tipo in ("CIRCLE", "ARC"):
        c = ent.dxf.center
        cx, cy = _no_mundo(ent, c.x, c.y, c.z)
        r = ent.dxf.radius
        if tipo == "CIRCLE":
            return [Primitiva("Círculo", [(cx * f, cy * f)], raio=r * f)]
        a0, a1 = math.radians(ent.dxf.start_angle), math.radians(ent.dxf.end_angle)
        varredura = (a1 - a0) % (2 * math.pi) or 2 * math.pi
        # o arco vai anti-horário no OCS; com o z do OCS para baixo ele é horário no global: o início global é o fim
        pontas = [_no_mundo(ent, c.x + r * math.cos(a), c.y + r * math.sin(a), c.z) for a in (a0, a1)]
        de = pontas[0] if ent.dxf.extrusion[2] >= 0 else pontas[1]
        inicio = math.atan2(de[1] - cy, de[0] - cx) % (2 * math.pi)
        return [Primitiva("Arco", [(cx * f, cy * f)], raio=r * f, inicio=inicio, varredura=varredura)]
    if tipo == "INSERT" and profundidade < 8:
        saida = []
        cor_insert = _cor_da_entidade(ent, cor_do_bloco) if cores is not None else cor_do_bloco
        for sub in ent.virtual_entities():
            saida.extend(_primitivas_da_entidade(sub, f, profundidade + 1, cores, cor_insert))
        return saida
    return []


# EO.3 (07/12/2026, entrega real da OBRA-3): a planta de fôrmas do escritório traz a arquitetura ao fundo com
# o nome e a área de cada ambiente. Dos textos do DXF, só esses entram (D-1322): os da layer de identificadores de
# ambiente (Revit «Identificadores de ambiente», «Room Tags», layers com AMBIENTE/ROOM) e os de área («A= 14,25 m²»)
LAYERS_DE_AMBIENTE = ("ambiente", "room", "amb_", "-amb", "a-area")
PADRAO_AREA = re.compile(r"^\s*A\s*=\s*[\d.,]+\s*m", re.IGNORECASE)


def _texto_limpo(ent) -> str:
    if ent.dxftype() == "MTEXT":
        return ent.plain_text().replace("\n", " ").strip()
    return (ent.dxf.text or "").strip()


def e_texto_de_ambiente(layer: str, texto: str) -> bool:
    nome = layer.lower()
    return bool(texto) and (any(c in nome for c in LAYERS_DE_AMBIENTE) or bool(PADRAO_AREA.match(texto)))


def ambientes_do_documento(documento, f: float) -> list[list]:
    """[texto, x, y, altura] (m) de cada linha dos identificadores de ambiente; `f` = metros por unidade do DXF.
    O ponto é o centro da linha (o MTEXT do Revit é centrado no ambiente)."""
    saida = []
    for ent in documento.modelspace().query("TEXT MTEXT"):
        texto = _texto_limpo(ent)
        if not e_texto_de_ambiente(ent.dxf.layer, texto):
            continue
        if ent.dxftype() == "MTEXT":
            altura = float(ent.dxf.char_height or 0.0) * f
            linhas = [t.strip() for t in ent.plain_text().split("\n") if t.strip()]
            x, y = float(ent.dxf.insert[0]) * f, float(ent.dxf.insert[1]) * f
            anexo = int(ent.dxf.get("attachment_point", 1))
            if anexo in (1, 2, 3):                 # topo: desce até o meio da primeira linha
                y -= altura / 2
            elif anexo in (7, 8, 9):
                y += altura * (1.6 * (len(linhas) - 1) + 0.5)
            else:
                y += altura * 0.8 * (len(linhas) - 1)
        else:
            altura = float(ent.dxf.height or 0.0) * f
            linhas = [texto]
            x, y = float(ent.dxf.insert[0]) * f, float(ent.dxf.insert[1]) * f + altura / 2
        for k, linha in enumerate(linhas):
            saida.append([linha, round(x, 4), round(y - k * 1.6 * altura, 4), round(altura, 4)])
    return saida


LAYERS_DE_TERRENO = ("terreno", "lote", "divisa", "limite")


LADO_MINIMO_TERRENO_M = 5.0
TOLERANCIA_TERRENO_M = 0.02


def _segmentos_longos(documento, f: float) -> list:
    """Os segmentos retos (m) de LINE e LWPOLYLINE do espaço do modelo com pelo menos `LADO_MINIMO_TERRENO_M`."""
    saida = []
    for e in documento.modelspace():
        if e.dxftype() == "LINE":
            pts = [(e.dxf.start.x * f, e.dxf.start.y * f), (e.dxf.end.x * f, e.dxf.end.y * f)]
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(x * f, y * f) for x, y in e.get_points("xy")]
            if e.closed and pts:
                pts.append(pts[0])
        else:
            continue
        saida.extend((a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) >= LADO_MINIMO_TERRENO_M)
    return saida


def _area(poligono) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poligono, poligono[1:] + poligono[:1]))) / 2.0


def _quadrilatero_do_lote(documento, f: float) -> list:
    """O maior quadrilátero fechado por quatro segmentos longos que se tocam nas pontas (o lote do Revit vem como
    quatro linhas soltas em «_Em vista_», o trapézio da OBRA-3); [] se não há."""
    segs = _segmentos_longos(documento, f)
    tol = TOLERANCIA_TERRENO_M
    nos: list = []

    def no(p):
        for i, q in enumerate(nos):
            if math.dist(p, q) <= tol:
                return i
        nos.append(p)
        return len(nos) - 1
    viz: dict = {}
    for a, b in segs:
        i, j = no(a), no(b)
        if i != j:
            viz.setdefault(i, set()).add(j)
            viz.setdefault(j, set()).add(i)
    melhor, area_melhor = [], 0.0
    for a in viz:
        for b in viz[a]:
            for c in viz[b] - {a}:
                for d in (viz[c] - {a, b}) & viz[a]:
                    pol = [nos[a], nos[b], nos[c], nos[d]]
                    ar = _area(pol)
                    if ar > area_melhor:
                        melhor, area_melhor = pol, ar
    return [[round(x, 4), round(y, 4)] for x, y in melhor]


def terreno_do_documento(documento, f: float) -> list:
    """O limite do terreno (m), como polígono [[x, y], …], para a locação geral dos eixos (EO.3, D-1325): o maior
    quadrilátero de linhas longas do DXF (o lote) ou, sem ele, a caixa do que está nas layers do terreno (Revit
    «Terreno», «Terreno_dwg»; LOTE, DIVISA, LIMITE); [] se não há."""
    lote = _quadrilatero_do_lote(documento, f)
    if lote:
        return lote
    from estructo.desenho.caixa_ezdxf import bbox
    ents = [e for e in documento.modelspace()
            if any(c in (e.dxf.layer or "").lower() for c in LAYERS_DE_TERRENO)]
    if not ents:
        return []
    try:
        caixa = bbox.extents(ents)
    except Exception:  # noqa: BLE001 (entidade sem caixa)
        return []
    if not caixa.has_data:
        return []
    x0, y0, x1, y1 = (round(v * f, 4) for v in (caixa.extmin.x, caixa.extmin.y, caixa.extmax.x, caixa.extmax.y))
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def primitivas_do_dxf(caminho: str | Path, unidade: str = "m", cores: list | None = None,
                      ambientes: list | None = None, terreno: list | None = None) -> tuple[list, float]:
    """(primitivas em m, fator usado). `unidade` vale só quando o DXF não diz a dele. Com `cores` (lista vazia),
    recebe a cor do DXF de cada primitiva; com `ambientes` (lista vazia), os textos dos ambientes (EO.3)."""
    import ezdxf
    documento = ezdxf.readfile(str(caminho))
    f = unidade_do_arquivo(documento) or NOMES_UNIDADE[unidade]
    prims = []
    for ent in documento.modelspace():
        prims.extend(_primitivas_da_entidade(ent, f, 0, cores))
    if ambientes is not None:
        ambientes.extend(ambientes_do_documento(documento, f))
    if terreno is not None:
        terreno.extend(terreno_do_documento(documento, f))
    return prims, f


def assinatura_do_arquivo(caminho: str | Path) -> str:
    """SHA-1 do conteúdo: a data do arquivo muda sem o conteúdo mudar (sincronização do OneDrive)."""
    import hashlib
    return hashlib.sha1(Path(caminho).read_bytes()).hexdigest()


def _ler(caminho: str | Path, unidade: str, ambientes: list | None = None,
         terreno: list | None = None) -> tuple[list, list]:
    from estructo.modelo.comandos import ComandoRecusado
    cores: list = []
    try:
        prims, _f = primitivas_do_dxf(caminho, unidade, cores, ambientes, terreno)
    except (OSError, ValueError) as erro:
        raise ComandoRecusado(f"não foi possível ler o DXF: {erro}") from erro
    except Exception as erro:                     # ezdxf.DXFStructureError e afins: arquivo que não é DXF
        raise ComandoRecusado(f"não foi possível ler o DXF ({type(erro).__name__})") from erro
    if not prims:
        raise ComandoRecusado("o DXF não tem linhas, polilinhas, círculos nem arcos no espaço do modelo")
    return prims, cores


def config(desenho) -> dict:
    """A configuração da referência com os padrões no que falta (referência gravada antes do P.17g: sem arquivo)."""
    dados = desenho.conteudo.get("referencia") if isinstance(getattr(desenho, "conteudo", None), dict) else None
    return {**CONFIG_PADRAO, **(dados or {})}


def validar_config(cfg: dict, n_primitivas: int) -> list[str]:
    erros = []
    desconhecidos = set(cfg) - set(CONFIG_PADRAO)
    if desconhecidos:
        erros.append(f"referência com campos desconhecidos {sorted(desconhecidos)}")
    for chave in ("arquivo", "assinatura", "unidade"):
        if chave in cfg and not isinstance(cfg[chave], str):
            erros.append(f"referência: {chave} deve ser texto")
    if cfg.get("unidade", "m") not in NOMES_UNIDADE:
        erros.append("referência: unidade m, cm ou mm")
    for chave in ("cores_originais", "bloqueada", "visivel"):
        if chave in cfg and not isinstance(cfg[chave], bool):
            erros.append(f"referência: {chave} deve ser sim ou não")
    escala = cfg.get("escala", 1.0)
    if isinstance(escala, bool) or not isinstance(escala, (int, float)) or not math.isfinite(escala) or escala <= 0:
        erros.append("referência: escala deve ser um número positivo")
    cores = cfg.get("cores", [])
    if not isinstance(cores, list) or (cores and len(cores) != n_primitivas) or not all(
            isinstance(c, str) and len(c) == 7 and c.startswith("#") for c in cores):
        erros.append("referência: uma cor #RRGGBB por primitiva")
    ambientes = cfg.get("ambientes", [])
    if not isinstance(ambientes, list) or not all(
            isinstance(a, list) and len(a) == 4 and isinstance(a[0], str)
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in a[1:])
            for a in ambientes):
        erros.append("referência: ambientes como [texto, x, y, altura]")
    terreno = cfg.get("terreno", [])
    if not isinstance(terreno, list) or (terreno and (len(terreno) < 3 or not all(
            isinstance(q, (list, tuple)) and len(q) == 2 and all(isinstance(v, (int, float)) and
                                                                  not isinstance(v, bool) and math.isfinite(v)
                                                                  for v in q) for q in terreno))):
        erros.append("referência: terreno como polígono [[x, y], …]")
    return erros


def localizar_arquivo(desenho, pasta_projeto: str | Path | None = None) -> Path | None:
    """O DXF ligado: o caminho gravado; se não existe, o mesmo nome na pasta do projeto (projeto copiado para outra
    máquina com a referência junto). None se nenhum existe."""
    arquivo = config(desenho)["arquivo"]
    if not arquivo:
        return None
    candidatos = [Path(arquivo)]
    if pasta_projeto:
        candidatos.append(Path(pasta_projeto) / Path(arquivo.replace("\\", "/")).name)
    return next((c for c in candidatos if c.is_file()), None)


def estado(desenho, pasta_projeto: str | Path | None = None) -> str:
    """Um dos `ESTADOS`: em dia, alterado (assinatura diferente), não encontrado ou sem arquivo (gravada antes)."""
    cfg = config(desenho)
    if not cfg["arquivo"]:
        return ESTADOS[3]
    caminho = localizar_arquivo(desenho, pasta_projeto)
    if caminho is None:
        return ESTADOS[2]
    try:
        return ESTADOS[0] if assinatura_do_arquivo(caminho) == cfg["assinatura"] else ESTADOS[1]
    except OSError:
        return ESTADOS[2]


def referencias_do_pavimento(pavimento) -> list:
    return [d for d in getattr(pavimento, "desenhos", ()) if e_referencia(d)]


def referencias_alteradas(edificio, pasta_projeto: str | Path | None = None) -> list[str]:
    """IDs das referências do edifício cujo DXF mudou desde a última leitura."""
    return [d.id for pav in edificio.pavimentos for d in referencias_do_pavimento(pav)
            if estado(d, pasta_projeto) == ESTADOS[1]]


def desenho_da_referencia(caminho: str | Path, unidade: str = "m", insercao=(0.0, 0.0)):
    """O `DesenhoPlanta` da referência, com o ponto de inserção (m) somado às coordenadas do DXF."""
    from estructo.desenho.detalhes_tipicos import ESCALA_PADRAO, DetalheTipico, para_dict
    from estructo.modelo.elementos import DesenhoPlanta
    ambientes: list = []
    terreno: list = []
    prims, cores = _ler(caminho, unidade, ambientes, terreno)
    nome = Path(caminho).stem
    cfg = {**CONFIG_PADRAO, "arquivo": str(Path(caminho).resolve()), "assinatura": assinatura_do_arquivo(caminho),
           "unidade": unidade, "cores": cores, "ambientes": ambientes, "terreno": terreno}
    detalhe = DetalheTipico(nome=f"REF {nome}", categoria="Referências", escala=ESCALA_PADRAO, primitivas=prims,
                            descricao=str(Path(caminho).name), tamanho_real=True, referencia=cfg)
    return DesenhoPlanta(tipo="Detalhe", nome=detalhe.nome, texto=detalhe.nome,
                         pontos=[(float(insercao[0]), float(insercao[1]))], cor=COR_REFERENCIA,
                         conteudo=para_dict(detalhe))


def inserir_referencia(edificio, pavimento_id: str, caminho: str | Path, unidade: str = "m", insercao=(0.0, 0.0)):
    """Comando de domínio: a referência na planta (Ctrl+Z tira)."""
    from estructo.modelo.comandos import criar
    return criar(edificio, desenho_da_referencia(caminho, unidade, insercao), pavimento_id)


def _referencia(edificio, ident: str):
    from estructo.modelo.comandos import ComandoRecusado, localizar
    tipo, _pav, _i, desenho = localizar(edificio, ident)
    if tipo != "DesenhoPlanta" or not e_referencia(desenho):
        raise ComandoRecusado(f"{getattr(desenho, 'nome', ident)} não é referência externa")
    return desenho


def configurar_referencia(edificio, ident: str, **campos):
    """Comando de domínio (nome estável, parâmetros serializáveis; um Ctrl+Z): muda `cores_originais`, `bloqueada`,
    `escala` (> 0, em torno do ponto de inserção) e `visivel` da referência."""
    from estructo.modelo.comandos import ComandoRecusado, alterar
    desenho = _referencia(edificio, ident)
    estranhos = set(campos) - set(CAMPOS_CONFIGURAVEIS)
    if estranhos:
        raise ComandoRecusado(f"campos que não se configuram: {sorted(estranhos)}")
    cfg = {**config(desenho), **campos}
    erros = validar_config(cfg, len(desenho.conteudo.get("primitivas", [])))
    if erros:
        raise ComandoRecusado("; ".join(erros))
    conteudo = {**desenho.conteudo, "referencia": cfg}
    return replace(alterar(edificio, ident, conteudo=conteudo), descricao=f"Configurar {desenho.nome}")


def recarregar_referencia(edificio, ident: str, caminho: str | Path | None = None,
                          pasta_projeto: str | Path | None = None):
    """Comando de domínio: relê o DXF ligado (ou liga a referência a `caminho`, «Trocar arquivo»), com a mesma
    configuração e o mesmo ponto de inserção. Recusa se o arquivo não existe (a última cópia fica)."""
    from estructo.modelo.comandos import ComandoRecusado, alterar
    desenho = _referencia(edificio, ident)
    cfg = config(desenho)
    origem = Path(caminho) if caminho else localizar_arquivo(desenho, pasta_projeto)
    if origem is None or not origem.is_file():
        raise ComandoRecusado(f"{desenho.nome}: arquivo {cfg['arquivo'] or '(nenhum)'} não encontrado; "
                              "a planta mantém a última cópia")
    ambientes: list = []
    terreno: list = []
    prims, cores = _ler(origem, cfg["unidade"], ambientes, terreno)
    novo = {**cfg, "arquivo": str(origem.resolve()), "assinatura": assinatura_do_arquivo(origem), "cores": cores,
            "ambientes": ambientes, "terreno": terreno}
    conteudo = {**desenho.conteudo, "primitivas": [para_dict_primitiva(p) for p in prims], "referencia": novo,
                "descricao": origem.name}
    campos = {"conteudo": conteudo}
    if caminho:
        campos["nome"] = campos["texto"] = f"REF {origem.stem}"
        conteudo["nome"] = campos["nome"]
    return replace(alterar(edificio, ident, **campos), descricao=f"Recarregar {desenho.nome}")


def para_dict_primitiva(p) -> dict:
    from dataclasses import asdict
    return asdict(p)
