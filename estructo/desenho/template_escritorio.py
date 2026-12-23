"""Template do escritório: carimbo com o logotipo, simbologia e notas padrão de fôrmas (pedidos do Eng. Rodrigo de
07/12/2026 13h40–13h46 Cuiabá). Sem Qt.

«antes, adicione as notas padrão de fôrmas» (o arquivo «carimbos e notas.dxf», folha 000-FÔRMAS); «deixe as notas
exatamente iguais ao template»; «os campos que são variáveis: fck, cobrimento, etc; entram como campos atualizados de
acordo com o projeto, automaticamente», «assim como dados do cliente, numero da folha, etc», «data»; «mantenha esse
carimbo com a logo e dados do escritório salvos em uma pasta particular, sem ir para o repositório», «mas permita
utilizá-la desde já».

O template é um DXF PARTICULAR (o repositório é público): `template-escritorio.dxf`, em mm de papel, com o canto de
baixo à esquerda do carimbo na origem, procurado como a biblioteca padrão de detalhes típicos (DT.1): a variável de
ambiente `VARIAVEL`; no instalado, a pasta `biblioteca-padrao` dos dados do programa; rodando do código, a pasta
`biblioteca-padrao/` da raiz da cópia local (fora do git). Sem ele, tudo segue como antes (o carimbo desenhado pelo
código e nenhuma nota), e é assim que os testes do repositório rodam, com um template sintético quando precisam.

O template tem quatro faixas, de baixo para cima (medidas do arquivo do escritório, mm): o carimbo com a tabela de
revisões (até `TOPO_CARIMBO`), a simbologia com a faixa escura de cima (`FAIXA_SIMBOLOGIA`), o quadro do consumo
(que o Estructo troca pela tabela de consumo da planta, 07/12/2026) e as notas (`BASE_NOTAS` para cima).
"""
from __future__ import annotations

import os
import re
from pathlib import Path

PASTA = "biblioteca-padrao"
NOME_ARQUIVO = "template-escritorio.dxf"
VARIAVEL = "ESTRUCTO_TEMPLATE_ESCRITORIO"

TOPO_CARIMBO = 188.3                      # mm: o topo da tabela de revisões do template
FAIXA_SIMBOLOGIA = (194.3, 232.2)         # mm: a simbologia e a faixa escura sobre ela (onde se apoia o consumo)
BASE_NOTAS = 261.6                        # mm: acima do quadro do consumo do template
DESLOCAMENTO_QUADROS = 4.9                # mm: autores, local e logotipo, acima no template (referência 004 → template)
REVISOES = (165.3, 173.3, 5.0, 3)         # base do cabeçalho, topo do cabeçalho, altura da linha, n.º de linhas
PREFIXO_CAMADA = "TPL-"                   # as camadas do template na folha (cores próprias no PDF)

TIPO_NOTAS = "notas_formas"
TIPO_SIMBOLOGIA = "simbologia_formas"
CONTEUDOS_COM_NOTAS = ("Formas",)         # a planta de fôrmas dos pavimentos e a de locação (EO.2)

_CACHE: dict = {}


def leva_notas(edificio, folha, criterios=None) -> bool:
    """A folha recebe a simbologia e as notas de fôrmas do template: a planta de fôrmas de um pavimento e a planta de
    locação (do pavimento Fundação). EO.2 (07/12/2026, achado C1 da OBRA-3): a folha «000-LOCAÇÃO» do arquivo do
    escritório («carimbos e notas.dxf», «PLANTA DE LOCAÇÃO DE PILARES E FUNDAÇÃO») tem as mesmas notas, o mesmo
    memorial dos escoramentos e a mesma simbologia da «000-FÔRMAS», texto a texto; só o título muda. A entrega real
    da OBRA-3 (folha 002) também repete as notas de fôrmas."""
    return folha.conteudo in CONTEUDOS_COM_NOTAS and disponivel(criterios)


def arquivo_particular(nome: str, variavel: str) -> Path | None:
    """Um arquivo particular do escritório (fora do repositório público): o da variável de ambiente `variavel` (os
    testes a deixam vazia: sem o arquivo, como no repositório); no instalado, a pasta `PASTA` dos dados do programa;
    rodando do código, a da raiz da cópia local. None se esta instalação não tem."""
    from estructo.desenho import folha as fl
    guardado = fl._guardado()       # EM.10 (13/12/2026): dentro de uma leitura da folha, o disco é olhado uma vez
    if guardado is None:            # (o papel de cada vista perguntava pelo arquivo do template ~30 vezes por desenho)
        return _arquivo_particular(nome, variavel)
    chave = ("arquivo_particular", nome, variavel, os.environ.get(variavel))
    if chave not in guardado:
        guardado[chave] = _arquivo_particular(nome, variavel)
    return guardado[chave]


def _arquivo_particular(nome: str, variavel: str) -> Path | None:
    import sys
    if variavel in os.environ:
        c = Path(os.environ[variavel]) if os.environ[variavel] else None
        return c if c is not None and c.is_file() else None
    candidatos = []
    if getattr(sys, "_MEIPASS", None):
        candidatos.append(Path(sys._MEIPASS) / PASTA / nome)
    candidatos.append(Path(__file__).resolve().parents[2] / PASTA / nome)
    return next((c for c in candidatos if c.is_file()), None)


def pastas_de_fontes() -> list[Path]:
    """Pedido de 07/12/2026 15h00 (endereço em Swiss 721 Cn BT): fontes do escritório que não podem ir no repositório
    (Bitstream, licença da Autodesk) ficam em `biblioteca-padrao/fontes/` (swissc.ttf, swissck.ttf…). Sem ela, vale a
    fonte instalada no Windows (o AutoCAD instala a Swiss 721) e, por fim, `FONTES_SUBSTITUTAS`."""
    import sys
    raizes = [Path(sys._MEIPASS)] if getattr(sys, "_MEIPASS", None) else []
    raizes.append(Path(__file__).resolve().parents[2])
    return [r / PASTA / "fontes" for r in raizes if (r / PASTA / "fontes").is_dir()]


def caminho() -> Path | None:
    """O arquivo do template, ou None se esta instalação não tem (o repositório público não o leva)."""
    return arquivo_particular(NOME_ARQUIVO, VARIAVEL)


def disponivel(criterios=None) -> bool:
    """O template vale: há o arquivo e a folha usa o carimbo do escritório."""
    if criterios is not None and getattr(criterios, "modelo_carimbo", "") != "Escritório":
        return False
    return caminho() is not None


def desenho():
    """O DXF do template (ezdxf), lido de novo só quando o arquivo muda. None sem o arquivo."""
    c = caminho()
    if c is None:
        return None
    import ezdxf
    chave = (str(c), c.stat().st_mtime_ns)
    if _CACHE.get("chave") != chave:
        _CACHE.clear()
        _CACHE["chave"], _CACHE["dxf"] = chave, ezdxf.readfile(str(c))
    return _CACHE["dxf"]


def _centro_y(e) -> float | None:
    from estructo.desenho.caixa_ezdxf import bbox
    try:
        caixa = bbox.extents([e])
    except Exception:  # noqa: BLE001 (entidade sem caixa: fica de fora)
        return None
    if not caixa.has_data:
        return None
    return (caixa.extmin.y + caixa.extmax.y) / 2.0


_ESPECIAIS = (("%%%", "%"), ("%%P", "±"), ("%%p", "±"), ("%%C", "Ø"), ("%%c", "Ø"), ("%%D", "°"), ("%%d", "°"))


def recorte(y0: float, y1: float, base: float | None = None, escala: float = 1.0):
    """As entidades do template com o centro entre `y0` e `y1` (mm de papel) num DXF novo, com `base` (o `y0` sem
    ela) levado a zero e tudo multiplicado por `escala` (mm do modelo de um desenho em 1:escala). As camadas ganham o
    prefixo `PREFIXO_CAMADA` (a camada 0 do template não se confunde com a da folha) e os códigos %%% dos textos
    viram os caracteres. None sem o template."""
    origem = desenho()
    if origem is None:
        return None
    import ezdxf
    from ezdxf.addons.importer import Importer
    from ezdxf.math import Matrix44
    novo = ezdxf.new("R2018")
    novo.header["$INSUNITS"] = 4
    if "centros" not in _CACHE:          # GD.19: as caixas medidas uma vez por template, não a cada recorte
        _CACHE["centros"] = [(e, cy) for e in origem.modelspace() if (cy := _centro_y(e)) is not None]
    escolhidas = [e for e, cy in _CACHE["centros"] if y0 <= cy <= y1]
    imp = Importer(origem, novo)
    imp.import_entities(escolhidas, novo.modelspace())
    imp.finalize()
    m = Matrix44.translate(0.0, -(y0 if base is None else base), 0.0) @ Matrix44.scale(escala, escala, 1.0)
    for e in novo.modelspace():
        e.transform(m)
    _camadas_com_prefixo(novo)
    msp = novo.modelspace()
    from ezdxf.enums import TextEntityAlignment
    for e in msp.query("MTEXT"):
        # Pedido do Eng. Rodrigo (07/12/2026 15h00): o endereço abaixo do logotipo é em Swiss 721 Cn BT; no DXF ele
        # vinha com a fonte forçada no próprio texto (\fLucida Sans Unicode…;), que saía em outra fonte
        if any(f"\\f{nome}" in e.text for nome in FONTES_TROCADAS):
            e.text = re.sub(r"\\f[^;]*;", "", e.text)
            e.dxf.style = ESTILO_SWISS_CN
            if ESTILO_SWISS_CN not in novo.styles:
                novo.styles.add(ESTILO_SWISS_CN, font="swissc.ttf")
    for e in list(msp.query("MTEXT")):
        if "\\P" not in e.text and "\n" not in e.text and e.dxf.get("attachment_point", 1) == 1:
            # 07/12/2026 14h36 («verifique sobreposições de texto»): MTEXT de uma linha (nomes dos pavimentos do
            # escoramento) vira TEXT no mesmo lugar, sem quebra («SEGUNDO PAV.» quebrava sobre o desenho), para
            # `caber_nas_linhas` pôr um fundo branco sob ele (as escoras passam por trás, como no papel)
            t = msp.add_text(e.plain_text(), height=e.dxf.char_height,
                             dxfattribs={"layer": e.dxf.layer, "style": e.dxf.get("style", "Standard"),
                                         "color": e.dxf.get("color", 256)})
            t.set_placement(e.dxf.insert, align=TextEntityAlignment.TOP_LEFT)
            msp.delete_entity(e)
            novo.header.custom_vars.append(COM_FUNDO, t.dxf.handle)
    for e in novo.modelspace().query("TEXT"):
        for de, para in _ESPECIAIS:
            e.dxf.text = e.dxf.text.replace(de, para)
    return novo


def _camadas_com_prefixo(dxf) -> None:
    nomes = {}
    for camada in list(dxf.layers):
        nome = camada.dxf.name
        if nome.upper() in ("DEFPOINTS",) or nome.startswith(PREFIXO_CAMADA):
            continue
        novo = PREFIXO_CAMADA + nome
        if novo not in dxf.layers:
            dxf.layers.add(novo, color=camada.dxf.color)
        nomes[nome] = novo
    for layout in [dxf.modelspace(), *dxf.blocks]:
        for e in layout:
            camada = e.dxf.get("layer", "0")
            if camada in nomes:
                e.dxf.layer = nomes[camada]


# --- carimbo ----------------------------------------------------------------------------------------------------------
def colunas_das_revisoes() -> tuple[float, ...]:
    """As linhas verticais da tabela de revisões do template (x em mm, da esquerda para a direita, com as bordas):
    o valor de cada coluna (REV, DES., DESCRIÇÃO, DATA) vai na célula do template, não na da referência 004 (pedido
    do Eng. Rodrigo, 20/12/2026: «a data da revisão está desalinhada», a coluna DATA do template começa em ~154,5 mm
    e não em 151). () sem o template ou sem linhas verticais na faixa."""
    origem = desenho()
    if origem is None:
        return ()
    base, topo_cab, passo, n = REVISOES
    y0, y1 = topo_cab, topo_cab + passo * n            # as linhas das revisões (sem o cabeçalho)
    cobertura: dict[float, float] = {}

    def segmento(a, b):
        # a linha vertical pode vir inteira ou em pedaços (um por linha da tabela): soma o que cobre da faixa
        if abs(a[0] - b[0]) <= 0.05:
            trecho = min(max(a[1], b[1]), y1) - max(min(a[1], b[1]), y0)
            if trecho > 0:
                x = round((a[0] + b[0]) / 2.0, 1)
                cobertura[x] = cobertura.get(x, 0.0) + trecho
    for e in origem.modelspace():
        if e.dxftype() == "LINE":
            segmento(e.dxf.start, e.dxf.end)
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(x, y) for x, y, *_ in e.get_points()]
            if e.closed and pts:
                pts.append(pts[0])
            for a, b in zip(pts, pts[1:]):
                segmento(a, b)
    saida = []
    for x in sorted(x for x, c in cobertura.items() if c >= 0.8 * (y1 - y0)):
        if not saida or x - saida[-1] > 0.3:
            saida.append(x)
    return tuple(saida)


def carimbo(escala: float = 1.0):
    """O carimbo do template (quadros, logotipo, dados do escritório, rótulos e tabela de revisões), sem o nome do
    arquivo do template que fica embaixo dele. None sem o template."""
    dxf = recorte(0.0, TOPO_CARIMBO + 1.0, base=0.0)
    if dxf is None:
        return None
    logotipo_em_degrade(dxf)
    caber_nas_linhas(dxf, LARGURA)
    qr_da_localizacao(dxf)                 # depois do aperto dos textos: «Localização» já na largura final
    return _ajustado(dxf, escala)


# Pedido do Eng. Rodrigo (07/12/2026 15h32, com o WSE-VETOR.png): «o logo tem degradê». No DXF do template o
# logotipo (bloco LOGOWSE) é uma hachura chapada (ACI 141); o degradê vertical da marca (claro em cima, azul no meio,
# preto embaixo) é refeito em faixas horizontais de hachura sólida, cada uma na cor da marca naquela altura (cores
# lidas do PNG, linha a linha, da barra de cima ao pé das letras). «ENGENHARIA» no azul-escuro da marca.
BLOCO_LOGOTIPO = "LOGOWSE"
COR_DO_LETREIRO = 141                                  # a hachura de «WSTORCK» no template
DEGRADE_LOGOTIPO = ((0.00, 0xCCEFFE), (0.25, 0xC4EEFE), (0.27, 0xA3E3FD), (0.40, 0x9BE1FE), (0.47, 0x80D8FD),
                    (0.55, 0x6AC5F2), (0.65, 0x5DA9CD), (0.72, 0x4D839C), (0.78, 0x35535E), (0.82, 0x162429),
                    (0.85, 0x030405), (1.00, 0x020203))  # (fração da altura a partir do topo, RGB)
COR_ENGENHARIA = 0x0F2026
FAIXAS_DEGRADE = 48


def _cor_no_degrade(f: float) -> int:
    pares = DEGRADE_LOGOTIPO
    for (fa, ca), (fb, cb) in zip(pares, pares[1:]):
        if f <= fb:
            t = 0.0 if fb == fa else (f - fa) / (fb - fa)
            return sum(round(((ca >> s) & 255) + t * (((cb >> s) & 255) - ((ca >> s) & 255))) << s for s in (16, 8, 0))
    return pares[-1][1]


def logotipo_em_degrade(dxf) -> bool:
    """Explode o logotipo do carimbo e troca a hachura chapada do letreiro por faixas em degradê. False sem ele."""
    from ezdxf import path as _path
    from ezdxf.math import Vec2
    from ezdxf.math.clipping import ClippingRect2d
    msp = dxf.modelspace()
    refs = [e for e in msp.query("INSERT") if e.dxf.name == BLOCO_LOGOTIPO]
    if not refs:
        return False
    for r in refs:
        r.explode()
    feito = False
    for h in list(msp.query("HATCH")):
        if h.dxf.get("true_color") is None and h.dxf.color == COR_DO_LETREIRO:
            poligonos = [[Vec2(v) for v in p.flattening(0.01)] for p in _path.from_hatch(h)]
            poligonos = [p for p in poligonos if len(p) >= 3]
            ys = [v.y for p in poligonos for v in p]
            xs = [v.x for p in poligonos for v in p]
            if not ys:
                continue
            y_pe, y_topo = min(ys), max(ys)
            passo = (y_topo - y_pe) / FAIXAS_DEGRADE
            for i in range(FAIXAS_DEGRADE):
                ya = y_topo - (i + 1) * passo
                yb = y_topo - i * passo + (0.12 if i else 0.0)     # sobrepõe um pouco: sem fresta entre faixas
                corte = ClippingRect2d(Vec2(min(xs) - 1, ya), Vec2(max(xs) + 1, yb))
                partes = [q for p in poligonos for q in corte.clip_polygon(p) if len(q) >= 3]
                if not partes:
                    continue
                faixa = msp.add_hatch(dxfattribs={"layer": h.dxf.layer, "hatch_style": 0})
                faixa.dxf.true_color = _cor_no_degrade((i + 0.5) / FAIXAS_DEGRADE)
                for q in partes:
                    faixa.paths.add_polyline_path([(v.x, v.y) for v in q], is_closed=True)
            msp.delete_entity(h)
            feito = True
        elif h.dxf.layer.upper().endswith("WSEHATC"):
            h.dxf.true_color = COR_ENGENHARIA
    return feito


# Pedido do Eng. Rodrigo (07/12/2026 15h13): «faltou o QR code da localização». No DXF do template o QR é um objeto
# OLE (OLE2FRAME) sem os dados da imagem: só o tamanho (11,85 × 11,84 mm) sobre o texto «Localização». O link fica
# num arquivo particular (fora do repositório) e o QR é desenhado em vetor (hachuras pretas), como o do modelo 3D.
ARQUIVO_LOCALIZACAO = "localizacao.txt"
VARIAVEL_LOCALIZACAO = "ESTRUCTO_LOCALIZACAO_ESCRITORIO"
LADO_QR_LOCALIZACAO = 11.85       # mm de papel, o tamanho do OLE do template
FOLGA_QR_LOCALIZACAO = 1.5        # mm entre o pé do QR e o topo do texto «Localização»


def link_da_localizacao() -> str:
    """A primeira linha não vazia de `biblioteca-padrao/localizacao.txt` (ou da variável), ou "" sem o arquivo."""
    c = arquivo_particular(ARQUIVO_LOCALIZACAO, VARIAVEL_LOCALIZACAO)
    if c is None:
        return ""
    return next((l.strip() for l in c.read_text(encoding="utf-8").splitlines() if l.strip()), "")


def qr_da_localizacao(dxf, link: str | None = None) -> bool:
    """Desenha no carimbo (mm de papel, antes da escala) o QR do `link` centrado sobre o texto «Localização».
    Devolve False sem link ou sem o texto."""
    from estructo.desenho.caixa_ezdxf import bbox

    from estructo.desenho.perspectivas_folha import modulos_do_qr
    link = link_da_localizacao() if link is None else link
    if not link:
        return False
    msp = dxf.modelspace()
    textos = [t for t in msp.query("TEXT") if t.dxf.text.strip().lower().startswith("localiza")]
    if not textos:
        return False
    fontes = {e.dxf.name: (e.dxf.get("font", ""), e.dxf.get("width", 1.0)) for e in dxf.styles}
    fontes_substitutas(dxf)                       # o texto medido como sai na emissão
    try:
        c = bbox.extents(textos[:1], fast=False)
    finally:
        for nome, (fonte, larg) in fontes.items():
            dxf.styles.get(nome).dxf.font = fonte
            dxf.styles.get(nome).dxf.width = larg
    if not c.has_data:
        return False
    mat = modulos_do_qr(link)
    n = len(mat) - 8                              # sem a zona de silêncio de 4 módulos de cada lado
    lado = LADO_QR_LOCALIZACAO / n
    x0 = (c.extmin.x + c.extmax.x) / 2.0 - LADO_QR_LOCALIZACAO / 2.0
    y0 = c.extmax.y + FOLGA_QR_LOCALIZACAO
    # sem passar do quadro: o QR (11,85 mm) é mais largo que o texto, que fica rente à linha da direita
    direita = [x for x, ya, yb in _verticais(dxf) if x > c.center.x and ya < y0 + LADO_QR_LOCALIZACAO and yb > y0]
    if direita:
        x0 = min(x0, min(direita) - FOLGA_QR_LOCALIZACAO - LADO_QR_LOCALIZACAO)
    # (07/12/2026 15h29) «centralize o texto abaixo do QRcode»
    textos[0].translate(x0 + LADO_QR_LOCALIZACAO / 2.0 - c.center.x, 0.0, 0.0)
    camada = textos[0].dxf.layer
    for i, linha in enumerate(mat[4:-4]):
        y1 = y0 + (n - i) * lado
        j = 0
        cols = linha[4:-4]
        while j < n:
            if not cols[j]:
                j += 1
                continue
            k = j
            while k < n and cols[k]:
                k += 1
            xa, xb = x0 + j * lado, x0 + k * lado
            msp.add_solid([(xa, y1 - lado), (xb, y1 - lado), (xa, y1), (xb, y1)],
                          dxfattribs={"layer": camada, "true_color": 0x000000})
            j = k
    return True


def _ajustado(dxf, escala: float):
    if dxf is None:
        return None
    caber_nas_linhas(dxf, LARGURA)
    if escala != 1.0:
        from ezdxf.math import Matrix44
        m = Matrix44.scale(escala, escala, 1.0)
        for e in dxf.modelspace():
            e.transform(m)
    return dxf


# --- notas e simbologia (folhas de fôrmas) ----------------------------------------------------------------------------
LARGURA = 175.0              # mm: a largura do template (a do carimbo)


def _caixa_fixa(dxf, altura: float, escala: float) -> None:
    """A caixa do desenho é o quadro do template (largura do carimbo), não a dos textos: com as fontes do Estructo,
    as linhas longas das notas passavam da coluna e a folha acusava «fora da prancha»."""
    from estructo.desenho.planta_folha import CAIXA_FIXA
    dxf.header.custom_vars.append(CAIXA_FIXA, f"0;0;{LARGURA * escala:g};{altura * escala:g}")


def simbologia(escala: float = 1.0):
    """A simbologia do template com a faixa escura de cima, com a base em zero."""
    dxf = _ajustado(recorte(FAIXA_SIMBOLOGIA[0], FAIXA_SIMBOLOGIA[1] + 0.5, base=FAIXA_SIMBOLOGIA[0]), escala)
    if dxf is not None:
        _caixa_fixa(dxf, FAIXA_SIMBOLOGIA[1] - FAIXA_SIMBOLOGIA[0], escala)
    return dxf


def _mpa(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _cm(mm: float) -> str:
    return f"{mm / 10.0:.1f}".replace(".", ",")


def _fck(fck: float) -> str:
    from estructo.normas.materiais_6118 import modulo_tangente_inicial
    return f"fck = {_mpa(fck)} MPa (Eci = {modulo_tangente_inicial(fck) / 1000.0:.1f} GPa)".replace(".", ",")


def cobrimento(edificio, elemento: str) -> float:
    """Cobrimento nominal (mm) do elemento: o do usuário (`cobrimentos_usuario`) ou o da tabela 7.2 da NBR 6118 pela
    CAA de projeto, a norma e o controle do edifício (como na ponte com o TQS, `tqs.ida.cobrimentos`)."""
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    usuario = getattr(edificio, "cobrimentos_usuario", None) or {}
    if usuario.get(elemento) is not None:
        return float(usuario[elemento])
    return float(cobrimento_nominal(edificio.caa_projeto, elemento, edificio.norma,
                                    controle_rigoroso=edificio.controle_rigoroso).valor)


def valores_das_notas(edificio) -> dict[str, tuple[str | None, str]]:
    """Rótulo do template → (rótulo novo ou None, valor) dos campos variáveis das notas: fck (com o Eci da NBR 6118
    8.2.8) e cobrimentos (NBR 6118 tabela 7.2). Onde o template junta dois elementos de valores diferentes no
    projeto, o rótulo e o valor mostram os dois (D-1301)."""
    from estructo.normas.durabilidade_6118 import ELEMENTO_AGUA
    saida: dict[str, tuple[str | None, str]] = {}
    saida["- Estacas (escavadas), sapatas e blocos:"] = (None, _fck(edificio.fck_fundacoes))
    if abs(edificio.fck_pilares - edificio.fck) < 1e-9:
        saida["- Pilares, vigas e lajes"] = (None, _fck(edificio.fck))
    else:
        saida["- Pilares, vigas e lajes"] = ("- Pilares / vigas e lajes:",
                                             f"fck = {_mpa(edificio.fck_pilares)} MPa / {_mpa(edificio.fck)} MPa")
    saida["- Vigas/lajes protendidas:"] = (None, _fck(edificio.fck_protendidos))
    # nas notas da entrega R01 (D-1324) «- Estacas, sapatas e blocos:» é a linha do fck (o template antigo usava o
    # mesmo rótulo nos cobrimentos): a chave «fck:» vale quando o texto à direita é um fck
    saida["fck:- Estacas, sapatas e blocos:"] = (None, _fck(edificio.fck_fundacoes))
    saida["fck:- Pilares, vigas e lajes"] = saida["- Pilares, vigas e lajes"]
    solo, agua = cobrimento(edificio, "em contato com o solo"), cobrimento(edificio, ELEMENTO_AGUA)
    viga, laje = cobrimento(edificio, "viga/pilar"), cobrimento(edificio, "laje")
    saida["- Estacas, sapatas e blocos:"] = (None, f"c = {_cm(solo)} cm")
    saida["- Reservatórios de concreto (paredes e lajes):"] = (None, f"c = {_cm(agua)} cm")
    saida["- Piscinas/espelhos d'água:"] = (None, f"c = {_cm(agua)} cm")
    saida["- Pilares:"] = (None, f"c = {_cm(viga)} cm")
    if abs(viga - laje) < 1e-9:
        saida["- Vigas e lajes:"] = (None, f"c = {_cm(viga)} cm")
    else:
        saida["- Vigas e lajes:"] = ("- Vigas / lajes:", f"c = {_cm(viga)} cm / {_cm(laje)} cm")
    saida["- Escadas:"] = (None, f"c = {_cm(laje)} cm")
    # EO.3 (07/12/2026): as notas da entrega R01 do escritório (template novo) escrevem os cobrimentos sem «c =» e com
    # outros rótulos; o valor do projeto entra no mesmo formato (D-1324). «Trecho de pilares em contato com o solo»
    # não tem valor próprio no modelo: fica como no template
    if abs(viga - laje) < 1e-9:
        saida["- Vigas / Lajes"] = (None, f"{_cm(viga)} cm")
    else:
        saida["- Vigas / Lajes"] = (None, f"{_cm(viga)}/{_cm(laje)} cm")
    saida["- Pilares"] = (None, f"{_cm(viga)} cm")
    saida["- Fundações"] = (None, f"{_cm(solo)} cm")
    saida["- Estacas/brocas/piscinas/reservatórios"] = (None, f"{_cm(agua)} cm")
    return saida


def _ano_da_norma(edificio) -> str:
    m = re.search(r"(19|20)\d\d", str(getattr(edificio, "norma", "")))
    return m.group(0) if m else "2023"


def notas(edificio, escala: float = 1.0):
    """As notas padrão de fôrmas do template com os campos do projeto: fck e Eci, cobrimentos e a edição da NBR 6118.
    O valor de cada campo é o texto à direita do rótulo, na mesma linha (o rótulo da primeira ocorrência: «- Pilares:»
    e «- Escadas:» só existem nos cobrimentos e nas cargas, que ficam como no template). None sem o template."""
    dxf = recorte(BASE_NOTAS, 1.0e9, base=BASE_NOTAS)
    if dxf is None:
        return None
    textos = list(dxf.modelspace().query("TEXT"))
    valores = valores_das_notas(edificio)
    usados = set()
    # do alto para baixo: os rótulos repetidos («- Escadas:» das cargas) ficam com o primeiro, o dos cobrimentos
    for rot in sorted(textos, key=lambda t: -t.dxf.insert.y):
        chave = rot.dxf.text.strip()
        if chave in usados or (chave not in valores and "fck:" + chave not in valores):
            continue
        valor = [t for t in textos if t is not rot and abs(t.dxf.insert.y - rot.dxf.insert.y) < 0.5
                 and t.dxf.insert.x > rot.dxf.insert.x + 20.0]
        if not valor:
            continue
        alvo = min(valor, key=lambda t: t.dxf.insert.x)
        if alvo.dxf.text.strip().lower().startswith("fck") and "fck:" + chave in valores:
            chave = "fck:" + chave
        elif chave not in valores:
            continue
        usados.add(chave)
        novo_rotulo, texto = valores[chave]
        if novo_rotulo:
            rot.dxf.text = novo_rotulo
        if "=" in alvo.dxf.text and " = " not in alvo.dxf.text:
            texto = texto.replace(" = ", "=")          # o template escreve «fck=25 MPa (Eci=28 GPa)»
        alvo.dxf.text = texto
    ano = _ano_da_norma(edificio)
    for t in textos:
        t.dxf.text = t.dxf.text.replace("\t", "")     # a tabulação do DXF do escritório vira «?» na fonte
        t.dxf.text = re.sub(r"NBR 6118\.(19|20)\d\d", f"NBR 6118.{ano}", t.dxf.text)
    from estructo.desenho.caixa_ezdxf import bbox
    caber_nas_linhas(dxf, LARGURA)
    topo = bbox.extents(dxf.modelspace()).extmax.y
    if escala != 1.0:
        from ezdxf.math import Matrix44
        m = Matrix44.scale(escala, escala, 1.0)
        for e in dxf.modelspace():
            e.transform(m)
    _caixa_fixa(dxf, topo, escala)
    return dxf


def data_do_carimbo(data: str, formato: str = "dd/mm/aaaa") -> str:
    """A data do carimbo: dd/mm/aaaa (padrão desde a EO.5, D-1350, como a emissão real da OBRA-3) ou, com o formato
    «mês/aaaa», o mês e o ano como no template («dezembro/2025»), da data da folha (dd/mm/aaaa ou aaaa-mm-dd); vazia,
    a de hoje (a folha ainda não emitida mostra o dia em que está sendo feita)."""
    import datetime as dt
    meses = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
             "novembro", "dezembro")
    texto = (data or "").strip()
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto) or None
    if m:
        dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
        if m:
            dia, mes, ano = int(m.group(3)), int(m.group(2)), int(m.group(1))
        elif texto:
            return texto
        else:
            hoje = dt.date.today()
            dia, mes, ano = hoje.day, hoje.month, hoje.year
    if not 1 <= mes <= 12:
        return texto
    if formato == "mês/aaaa":
        return f"{meses[mes - 1]}/{ano}"
    return f"{dia:02d}/{mes:02d}/{ano}"


# --- o carimbo do template na folha -----------------------------------------------------------------------------------
NOME_BLOCO_CARIMBO = "TEMPLATE_CARIMBO"


def bloco_no_dxf(dxf, origem, nome: str) -> str:
    """As entidades de `origem` (um recorte) num bloco `nome` do `dxf` (criado uma vez), com camadas, estilos e blocos
    internos (o logotipo)."""
    if nome not in dxf.blocks:
        from ezdxf.addons.importer import Importer
        bloco = dxf.blocks.new(nome)
        imp = Importer(origem, dxf)
        imp.import_entities(origem.modelspace(), target_layout=bloco)
        imp.finalize()
    return nome


def _carimbo_guardado():
    """EM.12 (13/12/2026): o `carimbo()` montado uma vez por template e link da localização, só para ser copiado
    (`bloco_no_dxf` importa dele, não o altera): eram 0,4 s por folha emitida (recorte, logotipo em degradê, aperto
    dos textos e QR), 20 % da emissão de uma obra."""
    if desenho() is None:
        return None
    chave = ("carimbo", link_da_localizacao())
    if chave not in _CACHE:                    # `desenho()` limpa o _CACHE quando o template muda
        _CACHE[chave] = carimbo()
    return _CACHE[chave]


def inserir_carimbo_no_dxf(dxf, papel) -> None:
    """O carimbo do template no canto do carimbo do papel, na escala dele (1, ou menos no papel pequeno)."""
    from estructo.desenho import carimbo as cb
    origem = _carimbo_guardado()
    if origem is None:
        return
    x0, y0, x1, _ = papel.carimbo
    k = (x1 - x0) / cb.LARGURA_ESCRITORIO
    dxf.modelspace().add_blockref(bloco_no_dxf(dxf, origem, NOME_BLOCO_CARIMBO), (x0, y0),
                                  dxfattribs={"xscale": k, "yscale": k})


# --- fontes na tela e no PDF -------------------------------------------------------------------------------------------
# O template usa a Swiss 721 condensada (swissc/swissck) e a Calibri; onde o Estructo desenha (tela, PDF) e elas não
# existem, a fonte genérica, mais larga, fazia os textos passarem uns sobre os outros e sobre as linhas (Eng. Rodrigo,
# 07/12/2026 14h36: «verifique sobreposições de texto nas notas e carimbo»). No lugar delas, a Arial (ou a Liberation
# Sans, de mesma largura) comprimida até a largura da original. O DXF emitido continua com as fontes do template.
FONTES_SUBSTITUTAS = {"swissc.ttf": ("arial.ttf", 0.80), "swissck.ttf": ("arialbd.ttf", 0.80),
                      "calibri.ttf": ("arial.ttf", 0.88)}


def fontes_substitutas(dxf) -> None:
    """Troca, no `dxf` que vai ser desenhado, as fontes do template que esta máquina não tem (`FONTES_SUBSTITUTAS`)."""
    from ezdxf.fonts import fonts

    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()
    for estilo in dxf.styles:
        fonte = (estilo.dxf.get("font", "") or "").lower()
        if fonte in FONTES_SUBSTITUTAS and not fonts.font_manager.has_font(fonte):
            nova, largura = FONTES_SUBSTITUTAS[fonte]
            estilo.dxf.font = nova
            estilo.dxf.width = largura


ESTILO_SWISS_CN = "Swis721 Cn BT"                    # estilo do template com swissc.ttf
FONTES_TROCADAS = ("Lucida Sans Unicode",)          # fontes forçadas no texto que voltam para a Swiss 721 Cn BT
FOLGA_TEXTO = 0.6            # mm de papel entre o fim do texto e a linha, o texto seguinte ou a borda da coluna


def _verticais(dxf) -> list[tuple[float, float, float]]:
    """(x, y mínimo, y máximo) de cada segmento vertical das linhas e polilinhas do `dxf`."""
    verticais = []
    for e in dxf.modelspace():
        if e.dxftype() == "LINE":
            segs = [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))]
        elif e.dxftype() == "LWPOLYLINE":
            pts = [tuple(p[:2]) for p in e.get_points("xy")]
            segs = list(zip(pts, pts[1:] + (pts[:1] if e.closed else [])))
        else:
            continue
        for a, b in segs:
            if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) > 1e-6:
                verticais.append((a[0], min(a[1], b[1]), max(a[1], b[1])))
    return verticais


COM_FUNDO = "ESTRUCTO_TEXTO_COM_FUNDO"


def _fundos_brancos(dxf) -> None:
    """Os textos marcados em `recorte` (nomes dos pavimentos do escoramento, que o template põe sobre as escoras)
    ganham um SOLID branco logo atrás: o desenho segue a ordem das alças, então o fundo é criado e o texto é copiado
    depois dele. Medido com as fontes da emissão (chamado de `caber_nas_linhas`)."""
    from estructo.desenho.caixa_ezdxf import bbox
    msp = dxf.modelspace()
    marcados = [v for k, v in dxf.header.custom_vars if k == COM_FUNDO]
    while dxf.header.custom_vars.has_tag(COM_FUNDO):
        dxf.header.custom_vars.remove(COM_FUNDO)
    for h in marcados:
        t = dxf.entitydb.get(h)
        if t is None or not t.is_alive:
            continue
        c = bbox.extents([t], fast=False)
        if not c.has_data:
            continue
        m = 0.15 * t.dxf.height              # só a faixa das letras: a linha da laje logo abaixo continua visível
        x0, y0, x1, y1 = c.extmin.x - m, c.extmax.y - t.dxf.height - 0.05, c.extmax.x + m, c.extmax.y + 0.1
        msp.add_solid([(x0, y0), (x1, y0), (x0, y1), (x1, y1)],
                      dxfattribs={"layer": t.dxf.layer, "true_color": 0xFFFFFF})
        msp.add_entity(t.copy())
        msp.delete_entity(t)


def caber_nas_linhas(dxf, largura: float) -> int:
    """Pedido do Eng. Rodrigo (07/12/2026 14h36): «verifique sobreposições de texto nas notas e carimbo», «há texto
    ultrapassando o limite da margem da folha». Cada texto alinhado à esquerda (mm de papel) que, medido com as fontes
    com que o Estructo desenha (`fontes_substitutas`), passaria da coluna (`largura`), de uma linha vertical à direita
    dele ou do texto seguinte na mesma linha é comprimido (fator de largura) até caber com `FOLGA_TEXTO`. As fontes do
    DXF não mudam. Devolve quantos textos foram comprimidos."""
    from estructo.desenho.caixa_ezdxf import bbox
    fontes = {e.dxf.name: (e.dxf.get("font", ""), e.dxf.get("width", 1.0)) for e in dxf.styles}
    fontes_substitutas(dxf)
    try:
        verticais = _verticais(dxf)
        com_fundo = {v for k, v in dxf.header.custom_vars if k == COM_FUNDO}     # esses ganham fundo, não aperto
        textos = [t for t in dxf.modelspace().query("TEXT") if t.dxf.get("halign", 0) == 0 and t.dxf.text.strip()
                  and t.dxf.handle not in com_fundo]
        caixas = {}
        for t in textos:
            c = bbox.extents([t], fast=False)
            if c.has_data:
                caixas[id(t)] = c
        n = 0
        for t in textos:
            c = caixas.get(id(t))
            if c is None:
                continue
            x0, y0, y1 = t.dxf.insert.x, c.extmin.y, c.extmax.y
            limite = largura
            for x, ya, yb in verticais:
                if x > x0 + 1.0 and ya < y1 - 0.2 and yb > y0 + 0.2:
                    limite = min(limite, x)
            for o in textos:
                co = caixas.get(id(o))
                if o is t or co is None:
                    continue
                if o.dxf.insert.x > x0 + 1.0 and co.extmin.y < y1 - 0.3 and co.extmax.y > y0 + 0.3:
                    limite = min(limite, o.dxf.insert.x)
            limite -= FOLGA_TEXTO
            if c.extmax.x > limite and limite > x0 + 1.0:
                t.dxf.width = float(t.dxf.get("width", 1.0)) * (limite - x0) / (c.extmax.x - x0)
                n += 1
        _fundos_brancos(dxf)
        return n
    finally:
        for nome, (fonte, larg) in fontes.items():
            if nome in dxf.styles:
                dxf.styles.get(nome).dxf.font = fonte
                dxf.styles.get(nome).dxf.width = larg
