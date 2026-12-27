"""Exportar a planta de fôrmas em DXF (P.7l1): lê a cena da planta no estado fôrmas (Ctrl+P) e entrega os traços ao
gravador sem Qt (`estructo.desenho.planta_dxf`).

O DXF sai com o mesmo desenho da tela: a cena já tem as figuras com o acabamento dos encontros, os títulos onde o
usuário deixou, as hachuras do pilar e do desnível, as cotas, os eixos e os cortes. Cada item da cena diz de que
objeto e parte do esquema de plotagem veio (o papel gravado em `data(1)` e o tipo da figura), e é isso que escolhe a
layer. O que é só da edição (grips, brilho, seleção, prévias, marcadores, leitura do cursor) fica de fora.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFontMetricsF, QPainterPath, QTransform, Qt
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsSimpleTextItem, QGraphicsTextItem)

from estructo.desenho import planta_dxf as pd
from estructo_ui.desenho2d.texto_romans import eh_tracos_do_texto

# só da edição: não vão para o desenho
FORA = {"grip", "brilho", "caixa_selecao", "previa", "previa_faixa", "previa_ia", "previa_ia_apagados", "leitura",
        "marcador", "ponto_fixo", "centro_pilar", "falha_cortina", "realce_trecho"}   # P.6h9c: o veredito só na tela
# papel do item filho de uma figura → parte do esquema (o objeto é o tipo da figura)
PARTE_DO_PAPEL = {"linhas_viga": "face", "linhas_viga_oculta": "oculta", "linhas_laje": "contorno", "linhas_muro": "base", "linhas_cubeta": "interno",
                  "linhas_bloco": "estacas", "linhas_cortina": "estacas", "linhas_sondagem": "contorno", "linhas_sapata": "contorno", "linhas_escada": "degraus", "direcao_vigotas": "direcao",
                  "seta_rampa": "rampa_interrupcao",
                  "linha_bordo": "linha", "secao_abaixo": "morre", "borda_por_cima": "contorno",
                  "concreto_sapata": "concreto"}       # 13/12/2026: a hachura de concreto com pena própria (0,15 mm)
# papel de um item solto (ou da raiz dele) → (objeto, parte das linhas, parte dos textos)
OBJETO_DO_PAPEL = {"eixo": ("Viga", "eixo", "titulo"), "nos_viga": ("Viga", "no", "titulo"),
                   "apoio": ("Viga", "apoio", "titulo"), "vazio": ("Abertura", "diagonais", "contorno"),
                   "marca_nivel": ("Nível", "simbolo", "texto"), "simbolo_nivel": ("Nível", "simbolo", "texto"),
                   "nivel": ("Nível", "simbolo", "texto"), "chamada": ("Chamada", "linha", "texto"),
                   "seta_chamada": ("Chamada", "linha", "texto"), "furo_viga": ("Furo de viga", "quadro", "titulo"),
                   "painel": ("Laje", "paineis", "dimensao"),
                   "consolo": ("Consolo", "contorno", "titulo"),
                   "volumetria": ("Volumetria", "projecao", "projecao"), "eixo_locacao": ("Eixo", "linha", "texto"),
                   "bolha_eixo": ("Eixo", "bolha", "texto")}
PAPEIS_DE_CORTE = {"linha_corte", "seta_corte", "vista_corte", "corte", "nivel_corte", "interrupcao", "escopo_corte"}
# tipo da anotação desenhada na planta (documento) → objeto do esquema
_OBJETO_DO_DESENHO = {"Texto": "Texto", "Nota": "Nota", "Nível": "Nível", "Inclinação": "Inclinação",
                      "Título": "Título", "Nuvem": "Nuvem", "Chamada": "Chamada", "Tag": "Tag"}
LIMIAR_BRANCO = 245            # fundo claro: preenchimento quase branco é o "apagar" do que está atrás, não hachura


FATOR_CURVAS = 1000.0       # aproximação das curvas em mm de modelo (ver `_aneis`)


def _papel(item) -> str:
    v = item.data(1)
    return v if isinstance(v, str) else ""


def _raiz(item):
    while item.parentItem() is not None:
        item = item.parentItem()
    return item


def _caminho(item) -> QPainterPath | None:
    if isinstance(item, QGraphicsPathItem):
        return item.path()
    c = QPainterPath()
    if isinstance(item, QGraphicsRectItem):
        c.addRect(item.rect())
    elif isinstance(item, QGraphicsEllipseItem):
        c.addEllipse(item.rect())
    elif isinstance(item, QGraphicsPolygonItem):
        c.addPolygon(item.polygon())
        c.closeSubpath()
    elif isinstance(item, QGraphicsLineItem):
        ln = item.line()
        c.moveTo(ln.p1())
        c.lineTo(ln.p2())
    else:
        return None
    return c


def _aneis(item, caminho: QPainterPath) -> list[tuple[tuple[float, float], ...]]:
    """Os subcaminhos em coordenadas da cena (m do modelo), curvas aproximadas por segmentos."""
    saida = []
    # 22/11/2026 (cantos arredondados das cubetas): o Qt aproxima as curvas com tolerância fixa nas unidades do
    # caminho; em metros um raio de 5 cm vira um chanfro. Aproxima em mm (×1000) e volta para m.
    escala = item.sceneTransform() * QTransform.fromScale(FATOR_CURVAS, FATOR_CURVAS)
    for poligono in caminho.toSubpathPolygons(escala):
        pts = tuple((p.x() / FATOR_CURVAS, p.y() / FATOR_CURVAS) for p in poligono)
        limpos = [pts[0]] if pts else []
        for p in pts[1:]:
            if math.dist(p, limpos[-1]) > 1e-9:
                limpos.append(p)
        if len(limpos) >= 2:
            saida.append(tuple(limpos))
    return saida


def _fechado(anel) -> bool:
    return len(anel) > 2 and math.dist(anel[0], anel[-1]) <= 1e-9


def _padrao(pincel) -> tuple[str, float] | None:
    estilo = pincel.style()
    if estilo == Qt.BrushStyle.NoBrush or pincel.color().alpha() == 0:
        return None
    if estilo in (Qt.BrushStyle.BDiagPattern,):
        return "ANSI31", 0.0
    if estilo == Qt.BrushStyle.FDiagPattern:
        return "ANSI31", 90.0
    if estilo in (Qt.BrushStyle.CrossPattern, Qt.BrushStyle.DiagCrossPattern):
        return "ANSI37", 0.0 if estilo == Qt.BrushStyle.DiagCrossPattern else 45.0
    if estilo == Qt.BrushStyle.HorPattern:
        return "ANSI31", -45.0
    if estilo == Qt.BrushStyle.VerPattern:
        return "ANSI31", 45.0
    return "SOLID", 0.0


def _caixa(f):
    pts = [p for anel in f.contornos for p in anel]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def _quase_branco(cor) -> bool:
    return min(cor.red(), cor.green(), cor.blue()) >= LIMIAR_BRANCO


class _Leitor:
    def __init__(self, vista) -> None:
        self.vista = vista
        self.figuras = {f.elemento_id: f for f in getattr(vista, "figuras", []) if f.camada == "ativo"}
        self._sobre_cinza: dict[str, bool] = {}
        self.desenhos = {}
        self.cotas: dict[str, object] = {}                     # P.7l2: cotas lineares e alinhadas → DIMENSION
        try:
            for d in vista._desenhos_do_pavimento():
                self.desenhos[d.id] = d.tipo
                if d.tipo in ("Cota linear", "Cota alinhada") and len(d.pontos) == 3:
                    self.cotas[d.id] = d
        except (AttributeError, TypeError):
            pass

    def objeto_e_partes(self, item) -> tuple[str, str, str, str] | None:
        """(objeto, parte das linhas, parte das hachuras, parte dos textos) do item; None se não vai para o desenho."""
        papel = _papel(item)
        if papel in FORA:
            return None
        raiz = _raiz(item)
        papel_raiz = _papel(raiz)
        if papel_raiz in FORA:
            return None
        from estructo_ui.planta import vista as vp
        tipo = raiz.data(2) if isinstance(raiz, vp._ItemFigura) else None
        if papel_raiz in PAPEIS_DE_CORTE or papel in PAPEIS_DE_CORTE:
            # OBRA-3 R02 folha 023 (10/12/2026): o preenchimento da seção rebatida na parte «secao» (cinza, como a
            # entrega), não na da linha (saía preto no PDF)
            return "Corte", "linha", "secao", "texto"
        if papel_raiz == "desenho":
            tipo_d = self.desenhos.get(raiz.data(4), "")
            if tipo_d.startswith("Cota"):
                return "Cota", "linha", "linha", "texto"
            objeto = _OBJETO_DO_DESENHO.get(tipo_d, "Texto")
            linha = {"Nível": "simbolo", "Inclinação": "seta", "Tag": "forma", "Nota": "caixa"}.get(objeto, "linha")
            hach = "caixa" if objeto == "Nota" else linha
            return objeto, linha, hach, "texto"
        if papel in OBJETO_DO_PAPEL:
            o, ln, tx = OBJETO_DO_PAPEL[papel]
            return o, ln, ln, tx
        if papel_raiz in OBJETO_DO_PAPEL:
            o, ln, tx = OBJETO_DO_PAPEL[papel_raiz]
            return o, ln, ln, tx
        if papel_raiz == "rotulo" and isinstance(raiz, QGraphicsSimpleTextItem):
            f = self.figuras.get(raiz.data(4)) if raiz.data(4) is not None else None
            tipo_f = f.tipo if f is not None else "Texto"
            if papel in ("desnivel", "circulo_desnivel"):
                return tipo_f, "dimensao", "dimensao", "dimensao"
            if tipo_f not in ("Pilar", "Viga", "Laje", "Muro", "Parede", "Bloco", "Cortina", "Sondagem"):
                return "Texto", "texto", "texto", "texto"
            parte = "titulo" if item is raiz else "dimensao"
            return tipo_f, parte, parte, parte
        if tipo is not None:                                    # figura do elemento
            if raiz.data(1) not in (None, "ativo"):              # vizinho esmaecido
                return "Vizinho", "linha", "linha", "linha"
            f = self.figuras.get(raiz.data(0))
            contorno, preenchimento = vp.PARTES_DA_FIGURA.get(tipo, ("contorno", ""))
            if tipo == "Cubeta" and f is not None and f.situacao in ("enchimento", "enchimento_trelicada"):
                contorno = f.situacao
            if papel == "estacas_radier":                        # SE.5b: na layer das estacas dos blocos
                return "Bloco", "estacas", "estacas", "titulo"
            if item is raiz:
                return tipo, contorno, preenchimento, "titulo"
            if papel in PARTE_DO_PAPEL:
                parte = PARTE_DO_PAPEL[papel]
                if tipo == "Pilar" and papel == "secao_abaixo":
                    return tipo, "contorno", "morre", "titulo"
                return tipo, parte, parte, "titulo"
            if papel in ("protendida", "protendida_listras", "rampa", "rampa_interrupcao"):   # 09/12 e 13/12/2026
                return tipo, papel, papel, "titulo"
            if papel == "hachura_clara":
                parte = f.parte_do_desnivel if f is not None and f.parte_do_desnivel else "hachura_continua"
                return tipo, parte, parte, "titulo"
            if papel == "detalhe":                               # hachura do pilar que passa, traços do que nasce, X
                if tipo == "Abertura":
                    return tipo, "diagonais", "diagonais", "titulo"
                if f is not None and f.preenchimento == "hachura":
                    return tipo, "hachura_continua", "hachura_continua", "titulo"
                return tipo, contorno, contorno, "titulo"
            return tipo, contorno, preenchimento or contorno, "titulo"
        return "Desenho", papel or "linha", papel or "linha", "texto"

    def _nasce_sobre_cinza(self, ident: str) -> bool:
        """O pilar `ident` nasce? D-1748 (Eng. Rodrigo, 11/12/2026: «pilar que nasce sempre fica com hachura
        branca»): todo pilar que nasce leva a hachura sólida branca, que tapa o que está por baixo (o cinza do pilar
        que morre e do desnível, a hachura da protendida, os EPS); antes só sobre pilar que morre ou viga com desnível
        (10/12/2026, OBRA-3 R02)."""
        if ident not in self._sobre_cinza:
            f = self.figuras.get(ident)
            self._sobre_cinza[ident] = bool(f is not None and f.tipo == "Pilar" and f.situacao == "nasce"
                                            and f.contornos)
        return self._sobre_cinza[ident]

    def tracos_das_cotas(self, ids) -> list[pd.Traco]:
        """As cotas lineares e alinhadas desenhadas (visíveis) como DIMENSION: os pontos atuais (os amarrados vêm do
        modelo, como na tela) e o texto próprio ("" = a medida)."""
        from estructo.desenho import cotas as ct
        mapa = {}
        if any(getattr(d, "ancoras", None) for d in self.cotas.values()):
            try:
                mapa = self.vista.mapa_de_ancoras()
            except (AttributeError, TypeError):
                mapa = {}
        saida = []
        for ident in ids:
            d = self.cotas[ident]
            pontos, _perdida = ct.pontos_da_cota(d, mapa)
            saida.append(pd.Traco("Cota", "linha", "cota", (tuple(tuple(q) for q in pontos),),
                                  texto=d.texto or "", padrao="alinhada" if d.tipo == "Cota alinhada" else
                                  "acumulada" if getattr(d, "modo_cota", "") == "acumulada" else "linear",
                                  orientacao=getattr(d, "orientacao", "") or "", elemento_id=ident,
                                  deslocamento=float(getattr(d, "deslocamento_texto", 0.0) or 0.0)))
        return saida

    def tracos(self) -> list[pd.Traco]:
        saida: list[pd.Traco] = []
        cotas_vistas: list[str] = []
        # EO.3: a referência com a seleção bloqueada não leva o ID no item; o traço leva (a folha a reconhece)
        bloqueadas = {id(i): ident for ident, itens in (getattr(self.vista, "itens_referencia_bloqueada", None) or {}).items()
                      for i in itens}
        fundo = self.vista.fundo_pintado() if hasattr(self.vista, "fundo_pintado") else None
        for item in sorted(self.vista.cena.items(), key=lambda i: i.zValue()):
            if not item.isVisible() or item.effectiveOpacity() <= 0.0 or eh_tracos_do_texto(item):
                continue                                         # IU.F138: o filho que pinta o texto não é desenho
            classe = self.objeto_e_partes(item)
            if classe is None:
                continue
            objeto, parte_linha, parte_hachura, parte_texto = classe
            ident = str(_raiz(item).data(0) or _raiz(item).data(4) or bloqueadas.get(id(_raiz(item)), ""))
            if _papel(_raiz(item)) == "desenho" and ident in self.cotas:
                if ident not in cotas_vistas:                   # a cota inteira vira uma DIMENSION
                    cotas_vistas.append(ident)
                continue
            if isinstance(item, QGraphicsSimpleTextItem):
                saida += self._texto(item, objeto, parte_texto, ident)
                continue
            if isinstance(item, QGraphicsTextItem):          # nota (texto rico): uma linha de texto por linha
                saida += self._texto_rico(item, objeto, ident)
                continue
            caminho = _caminho(item)
            if caminho is None or caminho.isEmpty():
                continue
            aneis = _aneis(item, caminho)
            if not aneis:
                continue
            pincel = item.brush() if hasattr(item, "brush") else None
            padrao = _padrao(pincel) if pincel is not None else None
            if padrao is not None and padrao[0] == "SOLID" and item is _raiz(item) and self._nasce_sobre_cinza(ident):
                # Eng. Rodrigo, 10/12/2026 (OBRA-3 R02, P101 sobre a V101 com desnível na 014): o pilar que nasce
                # sobre pilar que morre ou sobre viga com desnível leva hachura sólida branca, que tapa o cinza
                regiao = [a for a in aneis if len(a) >= 3]
                if regiao:
                    saida.append(pd.Traco(objeto, pd.PARTE_FUNDO_NASCE, "hachura", tuple(regiao), padrao="SOLID",
                                          elemento_id=ident))
            if padrao is not None and not (padrao[0] == "SOLID" and (
                    _quase_branco(pincel.color()) or (fundo is not None and pincel.color().rgb() == fundo.rgb()))):
                regiao = [a for a in aneis if len(a) >= 3]
                if regiao and parte_hachura:
                    cor = None
                    if _papel(item) == "bolha_eixo":           # 21/11/2026: a hachura 251 da bolha, no nível dela
                        cor = int(self.vista.parte("Eixo", "bolha").hachura_nivel) or None
                    elif _papel(item) == "face_sapata":
                        # 07/12/2026 (emissão de ponta a ponta): as faces da sapata saíam pela cor da layer e, no
                        # PDF da folha, pretas e cheias; vão nos cinzas da retícula (ACI 254 clara, 253 escura)
                        cor = 254 if pincel.color().lightness() >= 0xB0 else 253
                    saida.append(pd.Traco(objeto, parte_hachura, "hachura", tuple(regiao), padrao=padrao[0],
                                          angulo=padrao[1], elemento_id=ident, cor=cor))
            caneta = item.pen() if hasattr(item, "pen") else None
            if caneta is not None and caneta.style() != Qt.PenStyle.NoPen and caneta.color().alpha() > 0:
                abertos = tuple(a for a in aneis if not _fechado(a))
                fechados = tuple(a[:-1] for a in aneis if _fechado(a))
                if abertos:
                    saida.append(pd.Traco(objeto, parte_linha, "linha", abertos, False, elemento_id=ident))
                if fechados:
                    saida.append(pd.Traco(objeto, parte_linha, "linha", fechados, True, elemento_id=ident))
        return saida + self.tracos_das_cotas(cotas_vistas)

    @staticmethod
    def _texto(item: QGraphicsSimpleTextItem, objeto: str, parte: str, ident: str) -> list[pd.Traco]:
        """Uma linha de texto por linha do item (o rótulo do bloco tem «HF=» e «NE= Ø=» em linhas próprias), com o
        traço impresso do item quando ele tem um (`espessura_papel`, plotagem)."""
        if not item.text().strip() or item.brush().color().alpha() == 0:
            return []
        m = QFontMetricsF(item.font())
        tr = item.sceneTransform()
        esp = getattr(item, "espessura_papel", None)
        saida = []
        for n, linha in enumerate(item.text().split("\n")):
            conteudo = linha.strip()
            if not conteudo:
                continue
            yb = m.ascent() + n * m.height()
            base = tr.map(QPointF(0.0, yb))                      # canto esquerdo da linha de base
            x = tr.map(QPointF(1.0, yb))
            y = tr.map(QPointF(0.0, yb - 1.0))                   # para cima no texto
            altura = m.capHeight() * math.hypot(y.x() - base.x(), y.y() - base.y())
            if altura <= 0:
                continue
            saida.append(pd.Traco(objeto, parte, "texto", (((base.x(), base.y()),),), texto=conteudo, altura=altura,
                                  angulo=pd.angulo_do_vetor(x.x() - base.x(), x.y() - base.y()), elemento_id=ident,
                                  espessura_mm=esp[0] if esp else None))
        return saida

    @staticmethod
    def _texto_rico(item: QGraphicsTextItem, objeto: str, ident: str) -> list[pd.Traco]:
        linhas = [ln for ln in item.toPlainText().splitlines() if ln.strip()]
        if not linhas:
            return []
        m = QFontMetricsF(item.font())
        tr = item.sceneTransform()
        saida = []
        for n, ln in enumerate(linhas):
            yb = 4.0 + m.ascent() + n * m.lineSpacing()          # margem do documento do QTextDocument (4 px)
            base, x = tr.map(QPointF(4.0, yb)), tr.map(QPointF(5.0, yb))
            cima = tr.map(QPointF(4.0, yb - 1.0))
            altura = m.capHeight() * math.hypot(cima.x() - base.x(), cima.y() - base.y())
            saida.append(pd.Traco(objeto, "texto", "texto", (((base.x(), base.y()),),), texto=ln.strip(),
                                  altura=altura, angulo=pd.angulo_do_vetor(x.x() - base.x(), x.y() - base.y()),
                                  elemento_id=ident))
        return saida


def tracos_da_planta(vista) -> list[pd.Traco]:
    """Os traços da planta como a vista está desenhando agora."""
    return _Leitor(vista).tracos()


def exportar_planta_formas(vista, caminho=None, config=None, tabela=None, unidade: str = "cm", blocos: bool = True,
                           titulo: bool = False, ambientes: bool = True, arquitetura: bool = True,
                           layers_escritorio: bool = False):
    """Grava a planta do pavimento da vista no estado fôrmas (troca e volta, se estava em outro). `config`: a
    configuração do DWG (a do edifício, se não vier); `tabela`: o LAYERST.DAT de fôrmas (opcional); `titulo` (EO.3,
    07/12/2026): o título de três linhas no canto superior esquerdo, se a planta não tem título próprio; só na folha
    (`planta_para_folha`, pelo critério): exportada à parte, a planta segue o título da tela (G.18c);
    `layers_escritorio` (20/12/2026): o arquivo nas layers do modelo do escritório (só o que vai para o usuário).
    Devolve (documento do ezdxf, relatório)."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    estado = vista.estado_plotagem
    if estado != "formas":
        vista.definir_estado_plotagem("formas")
    try:
        tracos = tracos_da_planta(vista)
    finally:
        if estado != "formas":
            vista.definir_estado_plotagem(estado)
    if config is None:
        edificio = vista.edificio
        esquema = ep.do_edificio(getattr(edificio, "esquema_plotagem", None))
        config = cd.do_edificio(getattr(edificio, "config_dwg", None), esquema)
    config = pd.config_com_layerst(config, tabela)
    estilo = getattr(vista, "estilo_projeto", None)
    estilo_cota = pd.EstiloCota.do_estilo(estilo) if estilo is not None else None
    tracos = arquitetura_ao_fundo(vista, tracos, ambientes, arquitetura)
    tracos = so_o_encarte(vista, tracos)
    if getattr(vista, "locacao", ""):
        # 10/12/2026 (OBRA-7 002): a planta de locação das estacas leva o número e as cotas de cada estaca
        from estructo.desenho import locacao_estacas as le
        tracos = le.so_o_da_locacao(tracos) + tracos_das_estacas(vista)
        config = le.config_da_locacao(config)          # D-1603: o contorno do bloco tracejado no arquivo
    tracos = tracos + tracos_dos_quantitativos(vista, tracos) + (tracos_do_titulo(vista, tracos) if titulo else [])
    return pd.gravar(tracos, config, caminho, unidade, vista.escala_vista, estilo_cota, blocos, layers_escritorio)


def arquitetura_ao_fundo(vista, tracos, ambientes: bool = True, arquitetura: bool = True) -> list:
    """EO.3 (07/12/2026, D-1322): a referência externa (arquitetura) em cinza, recortada à estrutura, com o nome e a
    área dos ambientes (`ambientes`), como a máscara de arquitetura das folhas de fôrmas do escritório."""
    from estructo.desenho import formas_entrega as fe
    edificio, pav_id = getattr(vista, "edificio", None), getattr(vista, "pavimento_ativo", None)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None) if edificio is not None else None
    if pav is None:
        return tracos
    return fe.arquitetura_ao_fundo(pav, tracos, vista.escala_vista, ambientes, arquitetura)


def so_o_encarte(vista, tracos) -> list:
    """EO.3 (D-1323): o pavimento pequeno encartado na folha do de baixo sai só com o que é dele."""
    from estructo.desenho import formas_entrega as fe
    edificio, pav_id = getattr(vista, "edificio", None), getattr(vista, "pavimento_ativo", None)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None) if edificio is not None else None
    return fe.so_o_encarte(edificio, pav, tracos) if pav is not None else tracos


def tracos_das_estacas(vista) -> list:
    """10/12/2026: o número («E5») e as cotas de locação das estacas dos blocos do pavimento (`locacao_estacas`)."""
    from estructo.desenho import locacao_estacas as le
    edificio, pav_id = getattr(vista, "edificio", None), getattr(vista, "pavimento_ativo", None)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None) if edificio is not None else None
    return le.tracos_das_estacas(edificio, pav, vista.escala_vista) if pav is not None else []


def tracos_do_titulo(vista, tracos) -> list:
    """EO.3 (07/12/2026): «PLANTA DE FÔRMAS DO PAVIMENTO … / NÍVEL / ESCALA» no canto superior esquerdo do desenho,
    como nas folhas de fôrmas do escritório (`formas_entrega.tracos_do_titulo`)."""
    from estructo.desenho import formas_entrega as fe
    edificio, pav_id = getattr(vista, "edificio", None), getattr(vista, "pavimento_ativo", None)
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None) if edificio is not None else None
    if pav is None:
        return []
    return fe.tracos_do_titulo(edificio, pav, tracos, vista.escala_vista, getattr(vista, "locacao", ""))


def tracos_dos_quantitativos(vista, tracos) -> list:
    """Pedido de 28/11/2026: a tabela de fôrmas e concreto por grupo (pilares, vigas, lajes...) ao lado da planta, com
    os valores tirados do modelo a cada geração. Sem edifício ou pavimento, nada; um erro na conta não derruba a
    planta (a tabela só fica de fora)."""
    from estructo.desenho import quantitativos_planta as qp
    edificio, pav = getattr(vista, "edificio", None), getattr(vista, "pavimento_ativo", None)
    if edificio is None or not pav:
        return []
    try:
        q = qp.quantitativos_do_pavimento(edificio, pav)
        # EO.3 (D-1323): a planta que recebe um pavimento encartado (Cob. Hall na folha da Superior) soma os dois
        from estructo.desenho import formas_entrega as fe
        encartados = [p for p in sorted(edificio.pavimentos, key=lambda x: x.cota)
                      if p.id != pav and getattr(fe.destino_do_encarte(edificio, p), "id", None) == pav]
        if encartados:
            q = qp.somar(q, [qp.quantitativos_do_pavimento(edificio, p.id) for p in encartados],
                         "/".join([q.pavimento] + [fe.nome_curto(p) for p in encartados]))
        else:
            q = qp.com_nome_da_entrega(edificio, pav, q)
    except Exception:                    # noqa: BLE001 (geometria inválida: a planta sai sem a tabela)
        return []
    return qp.tabela_ao_lado(tracos, q, vista.escala_vista)

