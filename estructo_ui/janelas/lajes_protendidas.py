"""Editor de lajes protendidas do pavimento (LP.1b, frente «Lajes protendidas», 05/12/2026).

Pedido do Eng. Rodrigo (05/12/2026): editor igual ao Editor de Lajes Protendidas do TQS (EAGLPRO), com as mesmas
funções, a mesma forma de lançamento e de análise, vinculado ao pavimento (abre pelo pavimento; RPU, RTE e cabos ficam
guardados no pavimento); RPU e RTE são lançadas só aqui, nunca no modelador. Os diagramas em planta seguem o padrão já
implementado no Estructo (Rodrigo, 05/12 19h19).

Esta fatia traz a janela com as abas do EAGLPRO (Geral, Planta, Elevação, Cabos) e o modo Planta: Dados de RPU (abas
Geometria, Inserção e Ancoragem, como a janela do TQS), Criar RPU (pontos da linha, Enter ou botão direito conclui),
Alterar RPU, Apagar, Inserir RTE (pontos do contorno, ou «C» e um clique numa RPU para tomar o contorno dela), Ângulo
de projeção, Divisão de esforços, Verificar RTE e Consistência. Tudo pelos comandos de domínio, com desfazer. Elevação
e Cabos chegam nas fatias LP.3 e LP.5. O dado e a geometria vêm de `estructo.modelo.protensao_lajes` (sem Qt).
"""
from __future__ import annotations

import dataclasses
import math
from typing import Any

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QRadioButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,
    QMenu, QMessageBox, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes.visualizar import COR_FAIXA_EDITADA as AZUL  # o azul da faixa editada (padrão das lajes)
from estructo.lajes.visualizar import Sobreposicao
from estructo.modelo import comandos as cm
from estructo.lajes import balanco as bl
from estructo.lajes import cabos_planta as cp
from estructo.lajes import detalhar_rpus as dt
from estructo.lajes import diagramas_rpu as dr
from estructo.lajes import hiperestatico as hp
from estructo.lajes import perfil_cabo as pc
from estructo.modelo import protensao_lajes as pl
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.capturas_editor import CapturasEditor
from estructo_ui.janelas.elevacao_rpu import VistaElevacaoRpu, VistaSecao, propriedades_por_metro
from estructo_ui.ribbon import quebrar_rotulo
from estructo_ui.tema import ESPACOS
from estructo_ui.tema.qt import icone
from estructo_ui.janelas.lajes_protendidas_dialogos import (DialogoCatalogo, DialogoDadosCabos, DialogoDetalharTodas,
                                                             DialogoParametrosCabos, DialogoRelatorio)

AMARELO, VERDE_RTE = "#F2D95A", "#3CDC78"
# RPU como no EAGLPRO: verde ao ser lançada, azul depois de editada (`pl.rpu_editada`; Eng. Rodrigo, 06/12/2026 21h05)
VERDE_RPU = "#3CDC78"
# seleção: a RPU/RTE escolhida mantém a cor e ganha um brilho branco no contorno (Eng. Rodrigo, 06/12/2026 01h20 UTC;
# era ciano, igual ao positivo dos diagramas)
BRILHO, LARGURA_BRILHO_PX = "#A0FFFFFF", 6.0
# diagramas em planta: as cores do editor de armaduras de lajes (positivo ciano, negativo vermelho, valores em verde;
# Eng. Rodrigo, 06/12/2026 01h20 UTC, no lugar do verde de 05/12)
ENVOLTORIA_ELU = "Envoltória ELU"                 # LP.4: a outra opção da lista da Geral é a «HIPER»
DESCRICAO_ESPECIAL = {                            # LP.4b: combinações especiais da lista da Geral
    "HIPER": "hiperestático de protensão", "ATOPRO": "ato da protensão, PP + hiperestático em t = 0",
    "ATOPRO (hiperestático favorável)": "ato da protensão com o hiperestático favorável",
    "ALÍVIO": "forças de alívio, momento total do cabo"}
TIPOS_DA_PROTENSAO = {"RegiaoProtensaoUniforme", "RegiaoTransferenciaEsforcos", "CaboLaje", "LinhaCotagemCabos",
                      "PerfilCatalogado"}                        # o que a grelha não lê (fora o hiperestático)
EIXO_DA_DIRECAO = {"Principal": "x", "Secundária": "y"}      # como no EAGLPRO: Principal (Horizontal), Secundária (Vertical)
COR_GRIP = "#4FA3FF"
VISTA_ESPACIAL = (-1.0, -1.0, 1.0)      # LP.8: a vista espacial abre na isométrica de −x/−y (depois o 3D gira)
# LP.5: cabos em planta na cor do cabo da elevação (verde do Mcab; regra do Eng. Rodrigo de 06/12/2026 02h55: «o cabo
# fica na cor do diagrama correspondente»); o escolhido ganha o brilho branco das RPUs
from estructo.lajes.visualizar import COR_TEXTO as COR_CABO     # noqa: E402
# LP.5b: marcas dos Parâmetros de cabos (interferência em vermelho, sobreposição em magenta; ACI 1 e 6 do editor)
COR_INTERFERENCIA, COR_SOBREPOSICAO = "#FF3B3B", "#FF4DFF"
COR_LINHA_COTAGEM = "#FFD24D"    # LP.6: linhas adicionais e cotas de altura (amarelo dos textos do editor)
NUMERO_CABO_PX = 14.0     # espaçamento mínimo na tela para mostrar o número em cada cabo (abaixo, só o da RPU)
PASSO_PONTO = 0.01        # m: o ponto clicado vai ao centímetro
ACOES_POR_PONTO = ("ponto", "remover_ponto", "intermediaria", "remover_intermediaria")   # LP.5b: um clique, um ponto


class PlantaProtendidas(VistaDocumento):
    """A planta do pavimento com as RPUs e RTEs. O fundo é o documento da planta do editor de armaduras de lajes
    (`laje_desenho.documento_forma`: forma das vigas e pilares, títulos e nome das lajes, nas cores da tela do editor;
    pedido do Eng. Rodrigo, 05/12/2026 19h30), com as capturas do editor nos pontos clicados (19h32). As RPUs e RTEs
    vão por cima, como sobreposição (só vista; o dado é do pavimento).

    Modos: "" (escolher), "rpu" (pontos da linha; cada ponto intermediário é um desvio, 19h32), "rte" (contorno),
    "mover"/"copiar" (ponto de base e destino da RPU escolhida, pelo menu do botão direito).
    Só as RPUs da direção ativa aparecem e são lançadas (Rodrigo, 19h30: «por direção, uma de cada vez, de forma
    independente»). A RPU escolhida mostra grips (19h31): nas pontas, o comprimento (a ponta anda na direção do
    trecho); nos desvios, o ponto; nas bordas laterais, a largura."""
    pontosConcluidos = Signal(str, list)        # modo, pontos (m)
    cabosEscolhidos = Signal(str, list)         # LP.5: ação, [(cabo, ponto de referência)] escolhidos no modo "cabos"
    dicaDoCabo = Signal(str)                    # LP.5: dica do cabo sob o cursor (vazia ao sair dele)
    contornoDaRpu = Signal(object)              # RPU escolhida com «C» no modo "rte"
    selecaoMudou = Signal()
    alterarPedido = Signal(object)              # duplo clique numa RPU (abre a elevação) ou RTE
    menuPedido = Signal(object, object)         # botão direito numa RPU ou RTE: objeto, posição global do menu
    gripSolto = Signal(object, dict)            # RPU, campos alterados pelo grip (pontos, largura)
    teclaDesfazer = Signal(bool)                # True = refazer

    SOBRE = "lajes_protendidas"
    RAIO_GRIP_PX = 8.0
    LADO_GRIP_PX = 7.0
    eixos_ligados = False
    grade_ligada = False

    def __init__(self, doc=None, parent=None):
        super().__init__(doc, parent)
        self.setObjectName("plantaProtendidas")
        self.setMinimumSize(400, 300)
        self.pavimento = None
        self.direcao = pl.DIRECOES[0]
        self.modo, self.pontos, self.cursor = "", [], None
        self.tomar_contorno = False               # «C» no modo "rte"
        self.selecionada = None
        self._grip = None                         # (rpu, tipo, índice) do grip preso
        self._previa = None                       # cópia da RPU durante o arrasto do grip
        # LP.5: cabos em planta. Parâmetros de cabos do EAGLPRO (captura 15): numeração, mostrar 2 direções ou 1
        self.ver_cabos = True
        # LP.6 (pedido do Eng. Rodrigo, 06/12/2026): mostrar ou ocultar cada coisa da planta (botão «Camadas»)
        self.camadas = dict.fromkeys(CAMADAS, True)
        self.parametros_cabos = {"numeracao": True, "duas_direcoes": False, "interferencia": False,
                                 "sobreposicao": False, "cotas_cruzamentos": False, "cotas_linhas": True}
        self.acao_cabos = ""                      # modo "cabos": a ação que recebe os cabos escolhidos
        self.escolha_cabos: dict[str, tuple] = {}   # id do cabo → (cabo, ponto de referência)
        self.selecao_por = ""                     # "" pontos; "L" linha; "W" janela (como o «<L> <W>» do TQS)

    # --- o que aparece
    def rpus_visiveis(self) -> list:
        return [r for r in getattr(self.pavimento, "rpus", []) or [] if r.direcao == self.direcao]

    def cabos_visiveis(self) -> list:
        """Os cabos da direção ativa ou, com «Mostrar cabos: 2 direções», os das duas (Parâmetros de cabos)."""
        if not self.ver_cabos or self.pavimento is None:
            return []
        todos = list(getattr(self.pavimento, "cabos_laje", []) or [])
        return todos if self.parametros_cabos.get("duas_direcoes") else [c for c in todos if c.direcao == self.direcao]

    def captura_em_uso(self) -> bool:
        return bool(self.modo or self._grip is not None)

    def para_tela(self, x: float, y: float) -> QPointF:
        """Pixel do viewport de um ponto da planta (m); o inverso de `_modelo_no_pixel`."""
        c = QPointF(self.canvas.viewport().rect().center())
        cx, cy = self._centro()
        return QPointF(c.x() + (x - cx) * self._escala, c.y() - (y - cy) * self._escala)

    def zoom_em(self, pos, fator: float) -> None:
        super().zoom_em(pos, fator)
        self.atualizar()
        self.desenhar_cabos()                     # LP.5: números e símbolos dos cabos dependem da escala

    def enquadrar(self, margem: float = 0.08, caixa=None) -> None:
        super().enquadrar(margem, caixa)
        self.atualizar()
        self.desenhar_cabos()

    def update(self, *args) -> None:  # noqa: D401 - o Qt chama sem argumentos
        self.atualizar()
        self.desenhar_cabos()
        super().update(*args)

    # --- cabos em planta (LP.5): sobreposição própria, refeita só quando os cabos, a escala ou a escolha mudam
    def desenhar_cabos(self) -> None:
        """Cabos como no EAGLPRO (capturas 28, 30 e 34): o eixo, as cordoalhas abertas perto das ancoragens, a placa e as
        cunhas da ativa e a placa da passiva (`lajes.cabos_planta.linhas_do_cabo`), e o número da RPU no meio de cada cabo
        quando o espaçamento na tela cabe o texto."""
        if not hasattr(self, "cena"):
            return
        cabos = self.cabos_visiveis()
        if not cabos:
            self.mostrar_sobreposicao("cabos", None)
            return
        sobre = Sobreposicao()
        escolhidos = {k.split("#")[0] for k in self.escolha_cabos}
        if isinstance(self.selecionada, pl.CaboLaje):
            escolhidos.add(self.selecionada.id)
        if self._grip is not None and isinstance(self._grip[0], pl.CaboLaje) and self._previa is not None:
            cabos = [self._previa if c is self._grip[0] else c for c in cabos]     # arrasto do grip do cabo
        por_rpu: dict[str, list] = {}
        for c in cabos:
            por_rpu.setdefault(c.rpu_id or c.id, []).append(c)
        for lista in por_rpu.values():
            lista.sort(key=lambda c: c.indice)
            s = min((min(math.dist(a.pontos[0], b.pontos[0]) for b in lista if b is not a) for a in lista),
                    default=1.0) if len(lista) > 1 else 1.0
            numerar = self.parametros_cabos.get("numeracao") and s * self._escala >= NUMERO_CABO_PX
            for c in lista:
                if len(c.pontos) < 2:
                    continue
                if c.id in escolhidos:
                    sobre.linhas.append((list(c.pontos), BRILHO, LARGURA_BRILHO_PX))
                sobre.linhas.extend((linha, COR_CABO) for linha in cp.linhas_do_cabo(c))
                for texto, ponto in cp.rotulos_do_cabo(c):            # «5C», «6C»… acima de 4 cordoalhas
                    sobre.textos.append((texto, ponto, 0.0, 1.8, COR_CABO))
                for linha in cp.linhas_das_intermediarias(c):            # LP.5b
                    sobre.linhas.append((linha, COR_CABO))
                if numerar and self.camadas.get("numeros", True):    # no meio do feixe (regra do Eng. Rodrigo, 06/12/2026)
                    m = self._lugar_do_numero(c, cabos)
                    sobre.textos.append((cp.nome_do_feixe(c.numero), (m[0], m[1] + self._m(3)), 0.0, 1.8, COR_CABO))
        self._marcas_de_interferencia(sobre, cabos)
        self._cotas_de_altura(sobre, cabos)
        alvo = self._previa if (self._grip is not None and isinstance(self._grip[0], pl.CaboLaje)) else (
            self.selecionada if isinstance(self.selecionada, pl.CaboLaje) else None)
        if alvo is not None and not self.modo:                         # LP.5b: grips nos vértices do cabo
            h = self._m(self.LADO_GRIP_PX) / 2
            for (x, y), _tipo, _i in self.grips(alvo):
                sobre.linhas.append(([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h), (x - h, y - h)],
                                     COR_GRIP))
        self.mostrar_sobreposicao("cabos", sobre)

    FRACOES_NUMERO = (0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65, 0.3, 0.7)
    FOLGA_NUMERO_PX = 12.0

    def _lugar_do_numero(self, c, cabos) -> tuple[float, float]:
        """O número fica no meio do cabo (regra do Eng. Rodrigo, 06/12/2026); só sai do meio, o mínimo possível ao longo
        do cabo, quando ali passa um cabo da outra direção ou há uma ancoragem intermediária (LP.5b: textos afastados
        das linhas, regra geral de 22/11)."""
        from estructo.geometria import poligonos as pg
        from estructo.lajes import edicao_cabos as ec
        outros = [k for k in cabos if k.direcao != c.direcao and len(k.pontos) >= 2]
        L = pl.comprimento_do_cabo(c)
        folga = self._m(self.FOLGA_NUMERO_PX)
        for f in self.FRACOES_NUMERO:
            p = ec.ponto_em(c.pontos, f * L)
            if any(abs(f * L - x) < cp.COMPRIMENTO_INTERMEDIARIA + folga for x in c.intermediarias):
                continue
            if all(pg.distancia_ponto_segmento(p, a, b) > folga for k in outros for a, b in zip(k.pontos, k.pontos[1:])):
                return p
        return pl._ponto_medio(c.pontos)

    def _cotas_de_altura(self, sobre, cabos) -> None:
        """LP.6: as linhas adicionais de cotagem e as alturas dos cabos acima do fundo da laje («Cotas em cruzamentos
        c/ cabos» e «… com linhas de cotagem» dos Parâmetros de cabos; o «Cotar cruzamentos do cabo» de cada cabo
        vale sempre), como na planta de cabos da prancha (`lajes.cotas_cabos`)."""
        cc = cc_cotas()
        linhas = list(getattr(self.pavimento, "linhas_cotagem_cabos", []) or [])
        if not self.camadas.get("linhas", True):
            linhas = []
        for ln in linhas:
            if ln is self.selecionada:
                sobre.linhas.append((list(ln.pontos), BRILHO, LARGURA_BRILHO_PX))
            sobre.linhas.append((list(ln.pontos), COR_LINHA_COTAGEM))
        passo = getattr(self, "passo_cotas", cc.PASSO_COTAS)
        ponta = getattr(self, "ponta_cotas", cc.PONTA_COTAS)
        cotas = cc.cotas_do_perfil(cabos, passo, ponta) if self.camadas.get("elevacoes", True) else []
        if self.camadas.get("cruzamentos", True):
            cotas += cc.cotas_dos_cruzamentos(cabos, bool(self.parametros_cabos.get("cotas_cruzamentos")))
        if self.parametros_cabos.get("cotas_linhas", True):
            cotas += cc.cotas_das_linhas(cabos, linhas)
        mm = max(float(getattr(self, "escala_vista", 50) or 50), 1.0) / 1000.0    # 1 mm do papel, em m
        r = 0.4 * mm
        altura = 1.6
        for k in cotas:
            x, y = k.ponto
            sobre.linhas.append(([(x + r * math.cos(2 * math.pi * i / 12), y + r * math.sin(2 * math.pi * i / 12))
                                  for i in range(13)], COR_LINHA_COTAGEM))
            # texto PERPENDICULAR ao cabo, começando logo depois do ponto (regra do Eng. Rodrigo, 06/12/2026)
            a = math.radians(_angulo_legivel(k.angulo + 90.0))
            ux, uy, nx, ny = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
            ao_longo = 1.0 * mm
            fora = 0.8 * mm                      # ao lado da reta pontilhada, não sobre ela
            # do lado oposto ao do texto das distâncias (que fica no «para cima» do cabo)
            g_ = math.radians(_angulo_legivel(k.angulo))
            lado = -1.0 if math.cos(a) * -math.sin(g_) + math.sin(a) * math.cos(g_) > 0 else 1.0
            u_ = lado * (ao_longo + 0.45 * altura * len(k.texto) * mm)
            sobre.textos.append((k.texto, (x + ux * u_ + nx * fora, y + uy * u_ + ny * fora), a,
                                 altura,
                                 COR_LINHA_COTAGEM))
        # retas pontilhadas nas pontas e nos pontos da elevação e, na ponta delas, fora do feixe, a cota em cadeia das
        # distâncias, como na planta de cabos da prancha (estilo de cota dos detalhes, G.19)
        from estructo.desenho import estilos_cota as est
        if self.camadas.get("elevacoes", True) or self.camadas.get("cotas", True):
            for ra, rb in cc.retas_pontilhadas(cabos, MARGEM_RETA_MM * mm, passo, ponta):     # a da prancha
                sobre.linhas.extend((list(t), COR_LINHA_COTAGEM) for t in cc.pontilhado(ra, rb, 0.5 * mm, 1.0 * mm))
        margem = MARGEM_RETA_MM * mm
        for d in (cc.cotas_das_distancias(cabos, passo, ponta, margem) if self.camadas.get("cotas", True) else []):
            t = est.em_tracos(d.a, d.b, d.lado, d.texto, mm, afastamento=0.0, origem=0.0)
            for ln in t.linhas:
                sobre.linhas.append((list(ln), COR_LINHA_COTAGEM))
            g = math.radians(t.angulo)
            meio = (t.insercao[0] + math.cos(g) * t.largura / 2.0, t.insercao[1] + math.sin(g) * t.largura / 2.0)
            sobre.textos.append((d.texto, meio, g, altura, COR_LINHA_COTAGEM))

    def interferencias(self, cabos=None) -> list:
        """LP.5b: cruzamentos e conflitos dos cabos mostrados (`lajes.edicao_cabos.interferencias`)."""
        from estructo.lajes import edicao_cabos as ec
        return ec.interferencias(self.cabos_visiveis() if cabos is None else cabos)

    def _marcas_de_interferencia(self, sobre, cabos) -> None:
        """Parâmetros de cabos do EAGLPRO (captura 15): «Círculo/Interferência de cabos» marca com um círculo vermelho os
        cruzamentos em que os cabos não cabem um sobre o outro; «Sobreposição de cabos», em magenta, os feixes da mesma
        direção a menos de 5 cm livres (20.3.2.3)."""
        from estructo.lajes import edicao_cabos as ec
        quer = {ec.INTERFERENCIA: self.parametros_cabos.get("interferencia"),
                ec.SOBREPOSICAO: self.parametros_cabos.get("sobreposicao")}
        if not any(quer.values()):
            return
        r = self._m(9.0)
        for i in self.interferencias(cabos):
            if not quer.get(i.tipo):
                continue
            cor = COR_INTERFERENCIA if i.tipo == ec.INTERFERENCIA else COR_SOBREPOSICAO
            x, y = i.ponto
            sobre.linhas.append(([(x + r * math.cos(2 * math.pi * k / 24), y + r * math.sin(2 * math.pi * k / 24))
                                  for k in range(25)], cor, 2.0))

    def cabo_no_pixel(self, pos, raio_px: float = 6.0):
        """O cabo visível mais perto do pixel, até `raio_px`; None se nenhum."""
        from estructo.geometria import poligonos as pg
        x, y = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        melhor, dist = None, self._m(raio_px)
        for c in self.cabos_visiveis():
            for a, b in zip(c.pontos, c.pontos[1:]):
                d = pg.distancia_ponto_segmento((x, y), a, b)
                if d <= dist:
                    melhor, dist = c, d
        return melhor

    def cabos_na_linha(self, p1, p2) -> list:
        """Cabos visíveis cortados pelo segmento p1–p2 (seleção por linha, «<L>» do EAGLPRO)."""
        return [c for c in self.cabos_visiveis()
                if any(_segmentos_se_cruzam(p1, p2, a, b) for a, b in zip(c.pontos, c.pontos[1:]))]

    def cabos_na_janela(self, p1, p2) -> list:
        """Cabos visíveis com algum trecho dentro da janela p1–p2 (seleção por janela, «<W>» do EAGLPRO)."""
        x0, x1 = sorted((p1[0], p2[0]))
        y0, y1 = sorted((p1[1], p2[1]))
        cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        def dentro(p):
            return x0 <= p[0] <= x1 and y0 <= p[1] <= y1
        return [c for c in self.cabos_visiveis()
                if any(dentro(p) for p in c.pontos)
                or any(_segmentos_se_cruzam(a, b, u, v) for a, b in zip(c.pontos, c.pontos[1:])
                       for u, v in zip(cantos, cantos[1:]))]

    def escolher_cabos(self, acao: str) -> None:
        """Modo "cabos": cada clique soma (ou tira) o cabo mais perto; «L» e dois cliques escolhem os cabos cortados pela
        linha, «W» e dois cliques os da janela; Enter ou o botão direito conclui (como o «PT sobre cabo de protensão,
        ENTER no fim.. <L> Seleção por Linha <W> Seleção por Janela» do EAGLPRO)."""
        self.cancelar()
        self.modo, self.acao_cabos = "cabos", acao
        self.setFocus()

    # --- desenho (sobreposição)
    def _m(self, px: float) -> float:
        return px / max(self._escala, 1e-9)

    def _tracejado(self, pontos, cor, linhas, traco_px=9.0, vazio_px=5.0) -> None:
        import math
        t, v = self._m(traco_px), self._m(vazio_px)
        for a, b in zip(pontos, pontos[1:]):
            n = math.hypot(b[0] - a[0], b[1] - a[1])
            if n < 1e-9:
                continue
            ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
            s = 0.0
            while s < n:
                e = min(s + t, n)
                linhas.append(([(a[0] + ux * s, a[1] + uy * s), (a[0] + ux * e, a[1] + uy * e)], cor))
                s = e + v

    def atualizar(self) -> None:
        if self.pavimento is None or not hasattr(self, "cena"):
            return
        sobre = Sobreposicao()
        for t in (self.pavimento.rtes if self.camadas.get("rte", True) else []):
            cor = VERDE_RTE
            if len(t.contorno) >= 2:
                if t is self.selecionada:
                    sobre.linhas.append((list(t.contorno) + [t.contorno[0]], BRILHO, LARGURA_BRILHO_PX))
                self._tracejado(list(t.contorno) + [t.contorno[0]], cor, sobre.linhas)
                c = max(t.contorno, key=lambda q: q[1] - q[0])      # canto de cima à esquerda
                sobre.textos.append((t.nome, (c[0] + self._m(20), c[1] - self._m(16)), 0.0, 2.0, cor))
        previa_rpu = self._previa if isinstance(self._previa, pl.RegiaoProtensaoUniforme) else None
        for r in (self.rpus_visiveis() if self.camadas.get("rpu", True) else []):
            if previa_rpu is not None and r is self._grip[0]:
                r = previa_rpu
            self._rpu(sobre, r, r is self.selecionada or (previa_rpu is not None and r is previa_rpu))
        alvo = previa_rpu or (self.selecionada if isinstance(self.selecionada, pl.RegiaoProtensaoUniforme)
                                and self.selecionada.direcao == self.direcao else None)
        if alvo is not None and not self.modo:
            h = self._m(self.LADO_GRIP_PX) / 2
            for (x, y), _tipo, _i in self.grips(alvo):
                sobre.linhas.append(([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h), (x - h, y - h)],
                                     COR_GRIP))
        if self.modo and self.pontos:
            pontos = self.pontos + ([self.cursor] if self.cursor else [])
            if self.modo == "rte" and len(pontos) >= 3:
                pontos = pontos + [pontos[0]]
            if self.modo == "cabos" and self.selecao_por == "W" and len(pontos) == 2:
                (x0, y0), (x1, y1) = pontos
                pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            self._tracejado(pontos, AMARELO, sobre.linhas)
            r = self.selecionada
            if self.modo in ("mover", "copiar") and self.cursor and isinstance(r, pl.RegiaoProtensaoUniforme):
                dx, dy = self.cursor[0] - self.pontos[0][0], self.cursor[1] - self.pontos[0][1]
                self._tracejado([(x + dx, y + dy) for x, y in r.pontos], AMARELO, sobre.linhas)
        self.mostrar_sobreposicao(self.SOBRE, sobre)

    def _rpu(self, sobre, r, selecionada: bool) -> None:
        """RPU como no EAGLPRO: faixa (contorno), linha de referência tracejada, o símbolo da ancoragem em cada ponta
        (a seta, triângulo com o vértice na ponta, na ativa; hexágono alongado na passiva: a ponta ativa dos cabos fica
        do lado da seta, regra do Eng. Rodrigo de 06/12/2026, D-1151) e o espaçamento
        de borda («1/2» ou «1») com linha de chamada junto de cada borda lateral. Verde enquanto não foi editada, azul
        depois (como o EAGLPRO)."""
        cor = AZUL if pl.rpu_editada(r) else VERDE_RPU
        contorno = pl.contorno(r)
        if not contorno or len(r.pontos) < 2:
            return
        if selecionada:                                   # brilho branco por baixo do contorno
            sobre.linhas.append((list(contorno) + [contorno[0]], BRILHO, LARGURA_BRILHO_PX))
        sobre.linhas.append((list(contorno) + [contorno[0]], cor))
        self._tracejado(list(r.pontos), cor, sobre.linhas)
        esq, dir_ = pl.deslocamentos_laterais(r)
        eixo = pl.polilinha_deslocada(r.pontos, (esq + dir_) / 2.0)       # o eixo da faixa
        largura, comp = float(r.largura), pl.comprimento(r)
        for ponta in ("inicio", "fim"):
            a, b = (eixo[0], eixo[1]) if ponta == "inicio" else (eixo[-1], eixo[-2])
            ativa = (r.ancoragem in ("Duplamente ativa", "Alternada")
                     or (r.ancoragem == "Ativa à esquerda") == (ponta == "inicio"))
            sobre.linhas.append((self._simbolo_ancoragem(a, b, largura, comp, ativa), cor))
        for d, borda, dentro in ((esq, r.borda_esquerda, -1.0), (dir_, r.borda_direita, 1.0)):
            lado = pl.polilinha_deslocada(r.pontos[:2], d + dentro * min(0.06 * largura, 0.25))
            (x0, y0), (x1, y1) = lado[0], lado[1]
            import math
            n = max(math.hypot(x1 - x0, y1 - y0), 1e-9)
            ux, uy = (x1 - x0) / n, (y1 - y0) / n
            k0, k1 = min(0.05 * n, 1.0), min(0.12 * n, 2.4)
            p0, p1 = (x0 + ux * k0, y0 + uy * k0), (x0 + ux * k1, y0 + uy * k1)
            sobre.linhas.append(([p0, p1], cor))
            sobre.textos.append(("1/2" if borda == "1/2" else "1", (p1[0] + ux * self._m(14), p1[1] + uy * self._m(14)),
                                 0.0, 2.0, cor))
        n_cabos = sum(1 for c in getattr(self.pavimento, "cabos_laje", []) or [] if c.rpu_id == r.id) \
            or r.numero_cabos                                   # LP.5: os cabos gerados, quando há
        rotulo = r.nome + (f" - {n_cabos} cabos" if n_cabos else "")
        m = pl._ponto_medio(eixo)
        sobre.textos.append((rotulo, (m[0], m[1] + self._m(8)), 0.0, 2.0, cor))

    @staticmethod
    def _simbolo_ancoragem(a, b, largura: float, comp: float, ativa: bool) -> list:
        """Símbolo na ponta `a` do eixo da faixa (b dá a direção para dentro). Medidas proporcionais à faixa, como na
        captura do TQS: meia largura de altura; triângulo de 0,35 do comprimento, hexágono de 0,12."""
        import math
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        vx, vy = -uy, ux
        h = largura / 4.0
        if not ativa:
            c = min(0.12 * comp, 0.8 * largura)
            q = [(0.0, 0.0), (0.25 * c, h), (0.75 * c, h), (c, 0.0), (0.75 * c, -h), (0.25 * c, -h)]
        else:
            c = min(0.35 * comp, 1.2 * largura)
            q = [(0.0, 0.0), (c, h), (c, -h)]
        q.append(q[0])
        return [(a[0] + s * ux + t * vx, a[1] + s * uy + t * vy) for s, t in q]

    # --- grips da RPU
    @staticmethod
    def _trecho_da_largura(r):
        """O trecho mais longo da linha: os grips de largura ficam no meio dele."""
        import math
        k = max(range(len(r.pontos) - 1), key=lambda i: math.dist(r.pontos[i], r.pontos[i + 1]))
        a, b = r.pontos[k], r.pontos[k + 1]
        n = math.dist(a, b) or 1.0
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (-(b[1] - a[1]) / n, (b[0] - a[0]) / n)

    def grips(self, r) -> list:
        """[(ponto, tipo, índice)]: "ponta" (comprimento), "desvio" (ponto intermediário), "largura" (+1 lado
        esquerdo, −1 lado direito). Cabo (LP.5b): "vertice" em cada ponto da linha."""
        if len(r.pontos) < 2:
            return []
        if isinstance(r, pl.CaboLaje):
            return [(tuple(p), "vertice", i) for i, p in enumerate(r.pontos)]
        n = len(r.pontos)
        saida = [(tuple(p), "ponta" if i in (0, n - 1) else "desvio", i) for i, p in enumerate(r.pontos)]
        m, nn = self._trecho_da_largura(r)
        for lado, d in zip((1, -1), pl.deslocamentos_laterais(r)):
            if abs(d) > 1e-9:
                saida.append(((m[0] + nn[0] * d, m[1] + nn[1] * d), "largura", lado))
        return saida

    def grip_no_pixel(self, pos):
        r = self.selecionada
        if isinstance(r, pl.CaboLaje):
            if r not in self.cabos_visiveis():
                return None
        elif not isinstance(r, pl.RegiaoProtensaoUniforme) or r.direcao != self.direcao:
            return None
        import math
        for ponto, tipo, i in self.grips(r):
            q = self.para_tela(*ponto)
            if math.hypot(q.x() - pos.x(), q.y() - pos.y()) <= self.RAIO_GRIP_PX:
                return r, tipo, i
        return None

    def campos_do_grip(self, r, tipo: str, i: int, ponto) -> dict:
        """Os campos novos da RPU com o grip (`tipo`, `i`) levado a `ponto` (m)."""
        import math
        if tipo == "vertice":                                    # LP.5b: vértice do cabo
            from estructo.lajes import edicao_cabos as ec
            return ec.com_vertice_movido(r, i, ponto, getattr(self, "inclinacao_grip", ec.INCLINACAO_GRIP))
        pts = [tuple(p) for p in r.pontos]
        if tipo == "desvio":
            pts[i] = (float(ponto[0]), float(ponto[1]))
            return {"pontos": pts}
        if tipo == "ponta":
            viz = pts[1] if i == 0 else pts[-2]
            ux, uy = pts[i][0] - viz[0], pts[i][1] - viz[1]
            n = math.hypot(ux, uy) or 1.0
            ux, uy = ux / n, uy / n
            s = max((ponto[0] - viz[0]) * ux + (ponto[1] - viz[1]) * uy, 0.10)     # nunca vira do avesso
            pts[i] = (round(viz[0] + ux * s, 4), round(viz[1] + uy * s, 4))
            return {"pontos": pts}
        m, nn = self._trecho_da_largura(r)
        d = (ponto[0] - m[0]) * nn[0] + (ponto[1] - m[1]) * nn[1]
        d = d if i > 0 else -d
        largura = 2.0 * d if r.alinhamento == "Central" else d
        return {"largura": round(max(largura, 0.10), 3)}

    # --- ponto com as capturas do editor de armaduras
    def ponto_capturado(self, pos, base=None):
        cursor = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        ponto, snap = self.capturar(cursor, self.referencias_perto(cursor, ()), base)
        self.ultimo_snap = snap
        self._mostrar_marcador_snap(snap)
        if snap is None:
            ponto = (round(ponto[0] / PASSO_PONTO) * PASSO_PONTO, round(ponto[1] / PASSO_PONTO) * PASSO_PONTO)
        return (float(ponto[0]), float(ponto[1]))

    # --- mouse e teclado (a vista base trata o pan, o zoom e o enquadrar)
    def objeto_no_ponto(self, x: float, y: float):
        from estructo.geometria import poligonos as pg
        if self.cabos_visiveis():                                # LP.5b: o cabo sob o cursor vem antes da faixa
            c = self.cabo_no_pixel(self.para_tela(x, y), 5.0)
            if c is not None:
                return c
        if self.ver_cabos and self.camadas.get("linhas", True):   # LP.6: linhas adicionais de cotagem
            for ln in getattr(self.pavimento, "linhas_cotagem_cabos", []) or []:
                if any(pg.distancia_ponto_segmento((x, y), a, b) <= self._m(5.0)
                       for a, b in zip(ln.pontos, ln.pontos[1:])):
                    return ln
        for r in reversed(self.rpus_visiveis() if self.camadas.get("rpu", True) else []):   # só o que aparece
            c = pl.contorno(r)
            if len(c) >= 3 and pg.ponto_no_poligono((x, y), c) != pg.FORA:
                return r
        for t in reversed(self.pavimento.rtes if self.camadas.get("rte", True) else []):
            if len(t.contorno) >= 3 and pg.ponto_no_poligono((x, y), t.contorno) != pg.FORA:
                return t
        return None

    def clique_esquerdo(self, pos, somar: bool = False) -> None:
        if self.pavimento is None:
            return
        self.setFocus()
        if self.modo == "rte" and self.tomar_contorno:
            alvo = self.objeto_no_ponto(*self._modelo_no_pixel(float(pos.x()), float(pos.y())))
            if isinstance(alvo, pl.RegiaoProtensaoUniforme):
                self.contornoDaRpu.emit(alvo)
            return
        if self.modo == "cabos":
            self._clique_cabos(pos)
            return
        if self.modo:
            p = self.ponto_capturado(pos, self.pontos[-1] if self.pontos else None)
            if not self.pontos or p != self.pontos[-1]:
                self.pontos.append(p)
            if (self.modo in ("mover", "copiar") and len(self.pontos) == 2) or \
                    (self.modo == "linha_cotagem" and len(self.pontos) >= 2):   # base e destino / LP.6: 2 pontos
                self.concluir()
                return
            self.atualizar()
            return
        g = self.grip_no_pixel(pos)
        if g is not None:
            self._grip = g
            self._previa = None
            return
        self.selecionada = self.objeto_no_ponto(*self._modelo_no_pixel(float(pos.x()), float(pos.y())))
        self.selecaoMudou.emit()
        self.atualizar()
        self.desenhar_cabos()

    def _clique_cabos(self, pos) -> None:
        p = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        if self.selecao_por:
            self.pontos.append(p)
            if len(self.pontos) == 2:
                p1, p2 = self.pontos
                achados = self.cabos_na_linha(p1, p2) if self.selecao_por == "L" else self.cabos_na_janela(p1, p2)
                ref = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
                for c in achados:
                    self.escolha_cabos[c.id] = (c, ref)
                self.pontos, self.cursor, self.selecao_por = [], None, ""
        else:
            c = self.cabo_no_pixel(pos)
            if c is not None and self.acao_cabos in ACOES_POR_PONTO:     # LP.5b: cada clique é um ponto no cabo
                self.escolha_cabos[f"{c.id}#{len(self.escolha_cabos)}"] = (c, p)
            elif c is not None:
                if c.id in self.escolha_cabos:
                    del self.escolha_cabos[c.id]
                else:
                    self.escolha_cabos[c.id] = (c, p)
        self.selecaoMudou.emit()
        self.atualizar()
        self.desenhar_cabos()

    def mover_cursor(self, pos) -> None:
        if self.pavimento is None:
            return
        if not self.modo and self._grip is None:          # LP.5: a dica do cabo sob o cursor, como a do EAGLPRO
            c = self.cabo_no_pixel(pos, 4.0) if self.cabos_visiveis() else None
            if c is not None:
                from PySide6.QtWidgets import QToolTip
                QToolTip.showText(self.canvas.mapToGlobal(pos.toPoint()), self.dica_do_cabo(c), self.canvas)
            if c is not getattr(self, "_cabo_da_dica", None):
                self._cabo_da_dica = c
                self.dicaDoCabo.emit(self.dica_do_cabo(c) if c is not None else "")
                if c is None:
                    from PySide6.QtWidgets import QToolTip
                    QToolTip.hideText()
        if self._grip is not None:
            import copy
            r, tipo, i = self._grip
            p = self.ponto_capturado(pos)
            self._previa = copy.copy(r)
            for k, v in self.campos_do_grip(r, tipo, i, p).items():
                setattr(self._previa, k, v)
            self.atualizar()
            if isinstance(r, pl.CaboLaje):
                self.desenhar_cabos()
        elif self.modo:
            self.cursor = self.ponto_capturado(pos, self.pontos[-1] if self.pontos else None)
            self.atualizar()
        else:
            self._mostrar_marcador_snap(None)

    def soltar_esquerdo(self, pos) -> None:
        if self._grip is None:
            return
        r, tipo, i = self._grip
        campos = self.campos_do_grip(r, tipo, i, self.ponto_capturado(pos)) if self._previa is not None else None
        self._grip, self._previa = None, None
        self._mostrar_marcador_snap(None)
        if campos:
            self.gripSolto.emit(r, campos)
        self.atualizar()
        self.desenhar_cabos()

    def duplo_clique(self, pos) -> bool:
        if not self.modo and self.pavimento is not None:
            alvo = self.objeto_no_ponto(*self._modelo_no_pixel(float(pos.x()), float(pos.y())))
            if alvo is not None:
                self.alterarPedido.emit(alvo)
        return True

    def menu_de_contexto(self, pos) -> bool:
        """Com comando, o botão direito conclui; sem comando, numa RPU ou RTE abre o menu de edição dela (pedido do
        Eng. Rodrigo, 06/12/2026: mover, copiar, apagar, propriedades, elevação)."""
        if self.modo:
            if self.modo in ("mover", "copiar"):
                self.cancelar()                   # mover/copiar só concluem com o destino clicado
            else:
                self.concluir()
            return True
        if self.pavimento is None:
            return True
        alvo = self.objeto_no_ponto(*self._modelo_no_pixel(float(pos.x()), float(pos.y())))
        if alvo is not None:
            self.selecionada = alvo
            self.selecaoMudou.emit()
            self.atualizar()
            self.menuPedido.emit(alvo, self.canvas.mapToGlobal(pos.toPoint()))
        return True

    def concluir(self) -> None:
        modo, pontos = self.modo, list(self.pontos)
        acao, escolha = self.acao_cabos, list(self.escolha_cabos.values())
        self.cancelar()
        if modo == "cabos":
            if escolha:
                self.cabosEscolhidos.emit(acao, escolha)
        elif modo:
            self.pontosConcluidos.emit(modo, pontos)

    def cancelar(self) -> None:
        self.modo, self.pontos, self.cursor, self.tomar_contorno = "", [], None, False
        self.acao_cabos, self.escolha_cabos, self.selecao_por = "", {}, ""
        self._grip, self._previa = None, None
        self._mostrar_marcador_snap(None)
        self.atualizar()
        self.desenhar_cabos()

    @staticmethod
    def dica_do_cabo(c) -> str:
        """A dica do EAGLPRO com a força na unidade da tela (tf ou kN)."""
        from estructo import unidades as un
        uf = un.unidade_de_apresentacao("forca")
        return pl.dica_do_cabo(c, un.de_interna(c.forca_p0, "forca", uf), uf)

    def keyPressEvent(self, e) -> None:  # noqa: N802
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.modo:
            self.concluir()
        elif e.key() == Qt.Key.Key_C and self.modo == "rte" and not ctrl:
            self.tomar_contorno = True
        elif e.key() in (Qt.Key.Key_L, Qt.Key.Key_W) and self.modo == "cabos" and not ctrl:
            self.selecao_por, self.pontos = ("L" if e.key() == Qt.Key.Key_L else "W"), []
        elif e.key() == Qt.Key.Key_Escape:
            self.cancelar()
        elif ctrl and e.key() in (Qt.Key.Key_Z, Qt.Key.Key_Y):
            self.teclaDesfazer.emit(e.key() == Qt.Key.Key_Y)
        elif e.key() in (Qt.Key.Key_F8, Qt.Key.Key_F10):
            self.alternar_ortogonal()
        else:
            e.ignore()


def _segmentos_se_cruzam(p1, p2, p3, p4) -> bool:
    def lado(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = lado(p3, p4, p1), lado(p3, p4, p2), lado(p1, p2, p3), lado(p1, p2, p4)
    return (d1 * d2 <= 0) and (d3 * d4 <= 0) and not (d1 == d2 == 0)


class DialogoDadosRpu(QDialog):
    """«Dados de RPUs a inserir» do TQS: abas Geometria (largura e espaçamento de borda à esquerda e à direita),
    Inserção (alinhamento) e Ancoragem; mais os dados dos cabos da RPU (número, cordoalhas por cabo, bitola, perda
    estimada e cobrimentos Cp,s/Cp,i). Serve para a próxima RPU (Dados de RPU) e para alterar uma RPU."""

    def __init__(self, rpu: pl.RegiaoProtensaoUniforme, titulo: str = "Dados de RPUs a inserir", parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoDadosRpu")
        self.setWindowTitle(titulo)
        abas = QTabWidget()
        abas.setObjectName("abasDadosRpu")
        # Geometria
        geo = QWidget()
        f = QFormLayout()
        self.nome = QComboBox()
        self.nome.setEditable(True)
        self.nome.setObjectName("nomeRpu")
        self.nome.setEditText(rpu.nome)
        self.largura = QDoubleSpinBox(decimals=1, minimum=1.0, maximum=100000.0, suffix=" cm")
        self.largura.setObjectName("larguraRpu")
        self.largura.setValue(rpu.largura * 100.0)
        f.addRow("Nome", self.nome)
        f.addRow("Largura da RPU", self.largura)
        bordas = QHBoxLayout()
        self.bordas = {}
        for lado, rotulo in (("borda_esquerda", "à Esquerda"), ("borda_direita", "à Direita")):
            caixa = QGroupBox(rotulo)
            grupo = QButtonGroup(self)
            col = QVBoxLayout(caixa)
            for opcao, texto in (("1/2", "1/2"), ("Inteiro", "Inteiro")):
                b = QRadioButton(texto)
                b.setObjectName(f"{lado}_{opcao}")
                b.setProperty("valor", opcao)
                b.setChecked(getattr(rpu, lado) == opcao)
                grupo.addButton(b)
                col.addWidget(b)
            self.bordas[lado] = grupo
            bordas.addWidget(caixa)
        caixa_bordas = QGroupBox("Espaçamento de borda")
        caixa_bordas.setLayout(bordas)
        col_geo = QVBoxLayout(geo)
        col_geo.addLayout(f)
        col_geo.addWidget(caixa_bordas)
        col_geo.addStretch(1)
        abas.addTab(geo, "Geometria")
        # Inserção e Ancoragem
        self.alinhamento = self._opcoes(abas, "Inserção", "Alinhamento",
                                        (("Esquerda", "à Esquerda"), ("Central", "Central"), ("Direita", "à Direita")),
                                        rpu.alinhamento, "alinhamento")
        self.ancoragem = self._opcoes(abas, "Ancoragem", "", tuple((a, a) for a in pl.ANCORAGENS), rpu.ancoragem,
                                      "ancoragem")
        # Cabos
        cab = QWidget()
        fc = QFormLayout(cab)
        self.numero = QSpinBox(minimum=0, maximum=10000)
        self.numero.setObjectName("numeroCabosRpu")
        self.numero.setSpecialValueText("pelo pré-dimensionamento")
        self.numero.setValue(rpu.numero_cabos)
        self.cordoalhas = QSpinBox(minimum=1, maximum=50)
        self.cordoalhas.setValue(rpu.cordoalhas_por_cabo)
        self.bitola = QComboBox()
        for b in (12.7, 15.2):
            self.bitola.addItem(f"{b:.1f} mm".replace(".", ","), b)
        self.bitola.setCurrentIndex(max(0, self.bitola.findData(rpu.bitola)))
        self.perda = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=99.0, suffix=" %")
        self.perda.setValue(rpu.perda_estimada * 100.0)
        self.cps = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=50.0, suffix=" cm")
        self.cps.setValue(rpu.cobrimento_superior * 100.0)
        self.cpi = QDoubleSpinBox(decimals=1, minimum=0.0, maximum=50.0, suffix=" cm")
        self.cpi.setValue(rpu.cobrimento_inferior * 100.0)
        self.direcao = QComboBox()
        self.direcao.addItems(pl.DIRECOES)
        self.direcao.setCurrentText(rpu.direcao)
        for rotulo, w in (("Número de cabos (feixes)", self.numero), ("Cordoalhas por cabo", self.cordoalhas),
                          ("Bitola", self.bitola), ("Perda estimada", self.perda), ("Cp,s", self.cps),
                          ("Cp,i", self.cpi), ("Direção", self.direcao)):
            fc.addRow(rotulo, w)
        abas.addTab(cab, "Cabos")
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        col.addWidget(abas)
        col.addWidget(botoes)
        self._origem = {k: (v, getattr(rpu, k)) for k, v in self._lidos().items() if k != "nome"}   # (mostrado, exato)

    def _opcoes(self, abas, titulo_aba, titulo_grupo, opcoes, atual, nome) -> QButtonGroup:
        w = QWidget()
        caixa = QGroupBox(titulo_grupo) if titulo_grupo else QWidget()
        grupo = QButtonGroup(self)
        col = QVBoxLayout(caixa)
        for valor, texto in opcoes:
            b = QRadioButton(texto)
            b.setObjectName(f"{nome}_{valor}")
            b.setProperty("valor", valor)
            b.setChecked(valor == atual)
            grupo.addButton(b)
            col.addWidget(b)
        lay = QVBoxLayout(w)
        lay.addWidget(caixa)
        lay.addStretch(1)
        abas.addTab(w, titulo_aba)
        return grupo

    def valores(self) -> dict:
        """Campos da RPU (unidades internas: m e fração); o que ninguém mudou volta exato."""
        return {k: self._origem[k][1] if k in self._origem and self._origem[k][0] == v else v
                for k, v in self._lidos().items()}

    def _lidos(self) -> dict:
        return {"nome": self.nome.currentText().strip() or "RPU",
                "largura": round(self.largura.value() / 100.0, 6),
                "borda_esquerda": self.bordas["borda_esquerda"].checkedButton().property("valor"),
                "borda_direita": self.bordas["borda_direita"].checkedButton().property("valor"),
                "alinhamento": self.alinhamento.checkedButton().property("valor"),
                "ancoragem": self.ancoragem.checkedButton().property("valor"),
                "numero_cabos": int(self.numero.value()), "cordoalhas_por_cabo": int(self.cordoalhas.value()),
                "bitola": float(self.bitola.currentData()), "perda_estimada": round(self.perda.value() / 100.0, 6),
                "cobrimento_superior": round(self.cps.value() / 100.0, 6),
                "cobrimento_inferior": round(self.cpi.value() / 100.0, 6), "direcao": self.direcao.currentText()}


class DialogoDadosSecao(QDialog):
    """«Dados da seção» do modo Elevação (pedido do Eng. Rodrigo, 06/12/2026), como a janela «Dados de seção T ou I» do
    EAGLPRO: desenho e propriedades geométricas por metro da seção de cálculo de cada trecho da RPU (o corte na largura
    da RPU/RTE, `ElevacaoRpu.trechos_de_secao`). Só conferência: a seção vem das lajes do modelo."""

    CAMPOS = (("ycg", "Posição do CG em relação à face inferior (ycg):", "cm", 1),
              ("area", "Área (S):", "cm²/m", 2), ("inercia", "Inércia (I):", "cm⁴/m", 0),
              ("ws", "Módulo de resistência superior (Ws):", "cm³/m", 0),
              ("wi", "Módulo de resistência inferior (Wi):", "cm³/m", 0))

    def __init__(self, ev, nome_rpu: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Dados da seção • {nome_rpu}")
        self.ev = ev
        self.trechos = ev.trechos_de_secao()
        lay = QVBoxLayout(self)
        self.trecho = QComboBox()
        for k, (a, b, sc) in enumerate(self.trechos, 1):
            self.trecho.addItem(f"Trecho {k}: s = {a:.2f} a {b:.2f} m, h = {sc.altura * 100:.0f} cm".replace(".", ","))
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Seção:"))
        linha.addWidget(self.trecho, 1)
        lay.addLayout(linha)
        self.vista = VistaSecao()
        lay.addWidget(self.vista)
        grupo = QGroupBox("Propriedades geométricas da seção")
        form = QFormLayout(grupo)
        self.campos: dict[str, QLineEdit] = {}
        for chave, rotulo, unidade, _c in self.CAMPOS + (("largura", "Largura equivalente:", "cm", 0),):
            if chave == "largura":
                outros = QGroupBox("Outros dados")
                form_o = QFormLayout(outros)
            ed = QLineEdit()
            ed.setReadOnly(True)
            ed.setAlignment(Qt.AlignmentFlag.AlignRight)
            ed.setMaximumWidth(120)
            caixa = QHBoxLayout()
            caixa.addWidget(ed)
            caixa.addWidget(QLabel(unidade))
            caixa.addStretch(1)
            (form_o if chave == "largura" else form).addRow(rotulo, caixa)
            self.campos[chave] = ed
        lay.addWidget(grupo)
        lay.addWidget(outros)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        botoes.accepted.connect(self.accept)
        lay.addWidget(botoes)
        self.trecho.currentIndexChanged.connect(self.mostrar)
        self.mostrar(0)

    def mostrar(self, k: int) -> None:
        if not 0 <= k < len(self.trechos):
            return
        sc = self.trechos[k][2]
        self.vista.mostrar(sc)
        v = propriedades_por_metro(sc, self.ev.largura)
        casas = {c: n for c, _r, _u, n in self.CAMPOS} | {"largura": 0}
        for chave, ed in self.campos.items():
            ed.setText(f"{v[chave]:.{casas[chave]}f}".replace(".", ","))


class DialogoDivisao(QDialog):
    """Divisão de esforços da RTE entre as RPUs (%; tem que somar 100) e o ângulo de projeção."""

    def __init__(self, rte, rpus, parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoDivisaoRte")
        self.setWindowTitle(f"{rte.nome}: divisão de esforços")
        self.tabela = QTableWidget(len(rpus), 2)
        self.tabela.setHorizontalHeaderLabels(["RPU", "%"])
        self._ids = [r.id for r in rpus]
        for i, r in enumerate(rpus):
            item = QTableWidgetItem(r.nome)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.tabela.setItem(i, 0, item)
            self.tabela.setItem(i, 1, QTableWidgetItem(f"{rte.divisao.get(r.id, 0.0):g}"))
        self.angulo = QDoubleSpinBox(decimals=1, minimum=-180.0, maximum=180.0, suffix=" °")
        self.angulo.setObjectName("anguloProjecao")
        self.angulo.setValue(rte.angulo_projecao)
        self.soma = QLabel()
        self.tabela.itemChanged.connect(lambda _i: self._somar())
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        f = QFormLayout()
        f.addRow("Ângulo de projeção", self.angulo)
        col = QVBoxLayout(self)
        col.addLayout(f)
        col.addWidget(self.tabela)
        col.addWidget(self.soma)
        col.addWidget(botoes)
        self._somar()

    def divisao(self) -> dict[str, float]:
        saida = {}
        for i, ident in enumerate(self._ids):
            try:
                v = float(self.tabela.item(i, 1).text().replace(",", "."))
            except (AttributeError, ValueError):
                v = 0.0
            if v:
                saida[ident] = v
        return saida

    def _somar(self) -> None:
        s = sum(self.divisao().values())
        self.soma.setText(f"Soma: {s:g} %" + ("" if abs(s - 100.0) <= pl.TOLERANCIA_SOMA else "  (tem que somar 100 %)"))


# abas e grupos do EAGLPRO (Geral, Planta, Elevação, Cabos); o que ainda não existe fica desligado com a fatia
ABAS = (
    ("Geral", (("Modo", (("modo_planta", "Planta", ""), ("modo_elevacao", "Elevação", ""))),
               ("Combinação", (("combinacao_planta", "", ""),)),
               ("Direção", (("direcao_principal", "Principal", ""), ("direcao_secundaria", "Secundária", ""))),
               ("Visualizar", (("ver_rpus", "RPUs/RTEs", ""), ("ver_diagramas", "Diagramas", ""),
                               ("ver_cabos", "Cabos", ""), ("camadas", "Camadas", ""))))),
    ("Planta", (("Direção", (("planta_direcao_principal", "Principal", ""),
                             ("planta_direcao_secundaria", "Secundária", ""))),
                ("RPU", (("dados_rpu", "Dados de RPU", ""), ("criar_rpu", "Criar RPU", ""),
                         ("alterar_rpu", "Alterar RPU", ""), ("apagar", "Apagar", ""),
                         ("renumerar", "Renumerar", ""))),
                ("RTE", (("inserir_rte", "Inserir RTE", ""), ("divisao_rte", "Divisão de esforços", ""),
                         ("verificar_rte", "Verificar RTE", ""))),
                ("Consistência", (("consistencia", "Verificar", ""),)),
                ("Detalhamento", (("detalhar_todas", "Detalhar todas", ""),)),
                ("Hiperestático", (("hiperestatico", "Calcular hiperestático", ""),)))),
    ("Elevação", (("Visualizar", (("elev_planta", "Planta", ""), ("elev_esforcos", "Esforços", ""),
                                   ("elev_tensoes", "Tensões", ""), ("elev_armaduras", "Armaduras", ""),
                                   ("elev_fissuracao", "Fissuração", ""), ("elev_perdas", "Perdas", ""))),
                  ("Combinação", (("combinacao", "", ""),)),
                  ("Editar", (("detalhar_rpu", "Detalhar outra RPU", ""), ("dados_secao", "Dados da seção", ""),
                              ("altura_laje", "Altura da laje", ""))),
                  ("Diagramas", (("alterar_ponto_diagrama", "Alterar ponto", ""),
                                 ("escalar_ponto_diagrama", "Escalar ponto", ""),
                                 ("reducao_negativos", "Reduzir negativos", ""),
                                 ("restaurar_diagramas", "Restaurar", ""))))),
    ("Perfil", (("Perfil do cabo", (("excentricidade_ponto", "Excentricidade", ""), ("faixa_perfil", "Faixa", ""),
                                      ("escalar_perfil", "Escalar", ""), ("parabola", "Parábola", ""),
                                      ("transicao", "Transição", ""), ("semi_parabola", "Semi-parábola", ""),
                                      ("espelhar_perfil", "Espelhar", ""), ("espacamento_pontos", "Espaçar pontos", ""),
                                      ("inserir_ponto", "Inserir ponto", ""), ("apagar_ponto", "Apagar ponto", ""),
                                      ("copiar_perfil", "Copiar perfil", ""),
                                      ("recalcular_perfil", "Recalcular perfil", ""))),
                  ("Catálogo de perfil", (("catalogar", "Catalogar", ""), ("importar_perfil", "Importar", ""))))),
    # LP.5: a aba «Cabos» do EAGLPRO (captura 29); o que falta fica desligado com a fatia
    ("Cabos", (("Gerar", (("gerar_detalhe_cabos", "Gerar elevação e detalhamento dos cabos", ""),
                          ("gerar_cabos", "Gerar todos", ""), ("dados_cabo", "Dados cabo", ""),
                          ("inserir_cabo", "Inserir cabo", ""))),
               ("Editar", (("alterar_cabos", "Alterar dados", ""),)),
               ("Alinhamento", (("inserir_ponto_cabo", "Inserir ponto", ""),
                                ("remover_ponto_cabo", "Remover ponto", ""))),
               # «Desviar em furos e pilares» saiu da faixa (Eng. Rodrigo, 06/12/2026, cartão): o desvio se faz pelos
               # grips do cabo, presos a 1/12; o comando `desviar_cabos` fica para uso por código
               ("Ancoragem", (("inserir_ativa", "Inserir ativa", ""), ("inserir_passiva", "Inserir passiva", ""),
                              ("inserir_intermediaria", "Inserir intermediária", ""),
                              ("remover_intermediaria", "Remover intermediária", ""),
                              ("inverter_ancoragens", "Inverter ancoragens", ""))),
               ("Visualizar", (("ver_cabos_principal", "Cabos principal", ""),
                               ("ver_cabos_secundaria", "Cabos secundária", ""),
                               ("ver_cabos_ambas", "Cabos 2 direções", ""),
                               ("camadas_cabos", "Camadas", ""))),
               ("Outros", (("elevacao_cotas", "Adicionar elevação e cotas", ""),
                           ("linhas_adicionais", "Linhas adicionais", ""),
                           ("vista_espacial", "Vista espacial", ""),
                           ("parametros_cabos", "Parâmetros de cabos", ""))))),
)


VIGA_ATRAVESSADA = dt.VIGA_ATRAVESSADA
# AB.1 no editor (06/12/2026, Eng. Rodrigo: «botões grandes com desenhos e símbolos para cada ferramenta»): cada
# comando tem o seu ícone (tema/icones/lp_*.svg, dois tons do tema), 32 px, rótulo embaixo em até duas linhas
ICONES = {
    "modo_planta": "lp_modo_planta", "elev_planta": "lp_modo_planta", "modo_elevacao": "lp_modo_elevacao",
    "direcao_principal": "lp_direcao_principal", "planta_direcao_principal": "lp_direcao_principal",
    "direcao_secundaria": "lp_direcao_secundaria", "planta_direcao_secundaria": "lp_direcao_secundaria",
    "ver_rpus": "lp_ver_rpus", "ver_diagramas": "lp_ver_diagramas", "ver_cabos": "lp_ver_cabos",
    "dados_rpu": "lp_dados_rpu", "criar_rpu": "lp_criar_rpu", "alterar_rpu": "lp_alterar_rpu", "apagar": "apagar",
    "renumerar": "renumerar", "inserir_rte": "lp_inserir_rte", "divisao_rte": "lp_divisao_rte",
    "verificar_rte": "lp_verificar_rte", "consistencia": "lp_consistencia", "detalhar_todas": "lp_detalhar_todas",
    "hiperestatico": "lp_hiperestatico", "elev_esforcos": "lp_elev_esforcos", "elev_tensoes": "lp_elev_tensoes",
    "elev_armaduras": "lp_elev_armaduras", "elev_fissuracao": "lp_elev_fissuracao", "elev_perdas": "perdas",
    "detalhar_rpu": "lp_detalhar_rpu", "dados_secao": "lp_dados_secao", "altura_laje": "lp_altura_laje",
    "excentricidade_ponto": "lp_excentricidade_ponto", "faixa_perfil": "lp_faixa_perfil",
    "escalar_perfil": "lp_escalar_perfil", "parabola": "lp_parabola", "transicao": "lp_transicao",
    "semi_parabola": "lp_semi_parabola", "espelhar_perfil": "lp_espelhar_perfil",
    "espacamento_pontos": "lp_espacamento_pontos", "inserir_ponto": "lp_inserir_ponto",
    "apagar_ponto": "lp_apagar_ponto", "copiar_perfil": "lp_copiar_perfil", "recalcular_perfil": "lp_recalcular_perfil",
    "catalogar": "lp_catalogar", "importar_perfil": "lp_importar_perfil",
    "alterar_ponto_diagrama": "lp_alterar_ponto_diagrama", "escalar_ponto_diagrama": "lp_escalar_ponto_diagrama",
    "reducao_negativos": "lp_reducao_negativos", "restaurar_diagramas": "lp_restaurar_diagramas",
    "gerar_detalhe_cabos": "gerar_cabos_detalhe",
    "gerar_cabos": "lp_gerar_cabos", "inserir_cabo": "lp_inserir_cabo", "dados_cabo": "lp_dados_cabo",
    "desviar_cabos": "lp_desviar_cabos", "alterar_cabos": "lp_alterar_cabos",
    "inserir_ponto_cabo": "lp_inserir_ponto_cabo", "remover_ponto_cabo": "lp_remover_ponto_cabo",
    "inserir_ativa": "lp_inserir_ativa", "inserir_passiva": "lp_inserir_passiva",
    "inserir_intermediaria": "lp_inserir_intermediaria", "remover_intermediaria": "lp_remover_intermediaria",
    "inverter_ancoragens": "lp_inverter_ancoragens", "vista_espacial": "lp_vista_espacial",
    "parametros_cabos": "lp_parametros_cabos", "linhas_adicionais": "lp_linhas_adicionais",
    "elevacao_cotas": "lp_elevacao_cotas",
    "ver_cabos_principal": "lp_direcao_principal", "ver_cabos_secundaria": "lp_direcao_secundaria",
    "ver_cabos_ambas": "lp_ver_cabos_ambas", "camadas": "lp_camadas", "camadas_cabos": "lp_camadas",
}
ALTURA_FAIXA = 136        # abas + botão grande (ícone 32 px e rótulo em duas linhas) + título do grupo


# dicas dos comandos do perfil (prompts do EAGLPRO, levantamento de 05/12/2026, parafraseados)
DICAS_PERFIL = {
    "excentricidade_ponto": "Excentricidade num ponto: no ponto escolhido (clique) ou numa abscissa digitada.",
    "faixa_perfil": "Excentricidade numa faixa: cabo reto e horizontal entre duas abscissas.",
    "escalar_perfil": "Escalar: multiplica a excentricidade numa faixa (padrão: o cabo todo).",
    "parabola": "Parábola: o ponto escolhido vira o vértice e os vizinhos recebem a tangente da parábola.",
    "transicao": "Transição parabólica: do ponto escolhido ao seguinte, duas parábolas com inflexão no meio.",
    "semi_parabola": "Semi-parábola: do ponto escolhido ao seguinte, uma parábola com o vértice num dos dois.",
    "espelhar_perfil": "Espelhar perfil: espelha uma faixa (padrão: o cabo todo) em relação ao meio dela.",
    "espacamento_pontos": "Espaçamento máximo entre pontos: acrescenta pontos sobre o perfil (padrão 50 cm).",
    "inserir_ponto": "Inserir ponto numa abscissa, sobre o perfil atual.",
    "apagar_ponto": "Apagar o ponto escolhido (as pontas ficam).",
    "copiar_perfil": "Copiar o perfil de outra RPU da mesma direção, na proporção do comprimento.",
    "recalcular_perfil": "Recalcular perfil: volta ao traçado dos critérios de Detalhamento e refaz os cabos.",
}
DICAS_LP3C2 = {
    "detalhar_todas": "Detalhar/Calcular todas as RPUs do pavimento (3 opções) e relatório geral.",
    "hiperestatico": "Calcular hiperestático: aplica na grelha das lajes o caso «Hiperestático de protensão» (cabo de "
                     "cada RPU, P∞) e as combinações com γp; reprocessa a grelha.",
    "combinacao_planta": "Combinação dos diagramas em planta: envoltória de ELU ou HIPER (só o hiperestático de "
                         "protensão).",
    "altura_laje": "Altura (h) da laje na RPU por faixa; h = 0 volta à altura das lajes no trecho.",
    "catalogar": "Catalogar: grava o perfil da RPU no catálogo de perfis do edifício.",
    "importar_perfil": "Importar: aplica na RPU um perfil do catálogo (copiar seção, espelhar, transladar).",
    "alterar_ponto_diagrama": "Alterar ponto do diagrama da combinação mostrada (a diferença cai a zero nos momentos "
                              "nulos vizinhos).",
    "escalar_ponto_diagrama": "Escalar ponto: multiplica o trecho do diagrama (entre momentos nulos) da combinação "
                              "mostrada.",
    "reducao_negativos": "Redução de momentos negativos sobre os apoios (NBR 6118, 14.6.3): momento da face, em todas "
                         "as combinações.",
    "restaurar_diagramas": "Restaurar diagramas: apaga as edições e volta aos momentos da grelha.",
    # LP.5: aba Cabos
    "gerar_cabos": "Gerar todos: regera os cabos de todas as RPUs do pavimento (número, força e perfil da elevação de "
                   "cada RPU; os cabos levam o número da RPU).",
    "gerar_detalhe_cabos": "Gerar elevação e detalhamento dos cabos: regera os cabos de todas as RPUs do pavimento "
                           "(pergunta se preserva as edições manuais), marca a elevação e as cotas no cabo do meio de "
                           "cada RPU, refaz a planta e a elevação dos cabos do pavimento e abre a armadura e os cabos "
                           "em 3D.",
    "alterar_cabos": "Alterar dados dos cabos escolhidos (cordoalhas, força P0, bitola, alongamentos).",
    "inserir_ativa": "Inserir ativa: a ponta do cabo mais perto do clique vira ancoragem ativa.",
    "inserir_passiva": "Inserir passiva: a ponta do cabo mais perto do clique vira ancoragem passiva.",
    "inverter_ancoragens": "Inverter ancoragens: troca a ponta ativa e a passiva dos cabos escolhidos.",
    "parametros_cabos": "Parâmetros de cabos: numeração, círculo nas interferências, sobreposições e cabos de uma ou "
                        "das duas direções.",
    # LP.5b
    "dados_cabo": "Dados cabo: cordoalhas, força P0, bitola e alongamentos do próximo cabo avulso a inserir.",
    "inserir_cabo": "Inserir cabo: cabo avulso (sem RPU) por 2 ou mais pontos; Enter ou botão direito conclui.",
    "inserir_ponto_cabo": "Inserir ponto: clique sobre o cabo; o ponto vira um vértice para arrastar pelo grip.",
    "remover_ponto_cabo": "Remover ponto: clique perto do vértice do cabo que sai (as pontas ficam).",
    "desviar_cabos": "Desviar em furos e pilares: desvio em planta com corda 1/10 em parábola, folga de 7,5 cm e 5 cm "
                     "entre os cabos; dois cabos por direção passam por dentro do pilar (NBR 6118, 20.3.2.4 a "
                     "20.3.2.6).",
    "inserir_intermediaria": "Inserir intermediária: ancoragem intermediária no ponto clicado do cabo.",
    "remover_intermediaria": "Remover intermediária: tira a ancoragem intermediária mais perto do clique.",
    "ver_cabos": "Mostrar ou esconder os cabos em planta.",
    # LP.6
    "elevacao_cotas": "Adicionar elevação e cotas: no cabo escolhido (ou no do meio de cada RPU à vista), a elevação a "
                      "50 cm das pontas e a cada 100 cm, e as cotas da distância entre os pontos; de novo, tira.",
    "camadas": "Camadas: mostrar ou ocultar RPU, RTE, cabos, número dos cabos, elevações, cotas, cruzamentos, linhas "
               "adicionais e diagramas.",
    "camadas_cabos": "Camadas: mostrar ou ocultar RPU, RTE, cabos, número dos cabos, elevações, cotas, cruzamentos, "
                     "linhas adicionais e diagramas.",
    "ver_cabos_principal": "Mostrar só os cabos da direção principal (independentes dos da secundária).",
    "ver_cabos_secundaria": "Mostrar só os cabos da direção secundária (independentes dos da principal).",
    "ver_cabos_ambas": "Mostrar os cabos das duas direções juntos (cruzamentos e interferências).",
    "linhas_adicionais": "Linhas adicionais: linha de cotagem por 2 pontos; em cada cabo que ela corta aparece a altura "
                         "do cabo acima do fundo da laje (também na planta de cabos da prancha). Clique numa linha "
                         "existente e Delete para apagar.",
}


class DialogoValores(QDialog):
    """Pede alguns números (rótulo, valor, mín., máx., casas) para um comando do perfil."""

    def __init__(self, titulo: str, campos, parent=None):
        super().__init__(parent)
        self.setObjectName("dialogoPerfilCabo")
        self.setWindowTitle(titulo)
        form = QFormLayout(self)
        self.caixas = []
        for rotulo, valor, lo, hi, casas in campos:
            c = QDoubleSpinBox()
            c.setDecimals(casas)
            c.setRange(lo, hi)
            c.setValue(valor)
            form.addRow(rotulo, c)
            self.caixas.append(c)
        self._origem = [(c.value(), campo[1]) for c, campo in zip(self.caixas, campos)]      # (mostrado, exato)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def valores(self) -> list[float]:
        """Os números; o que ninguém mudou volta exato, sem o arredondamento da caixa (uma abscissa de 3,125 m
        mostrada como 3,13 criaria outro ponto ao lado)."""
        return [exato if c.value() == visto else c.value() for c, (visto, exato) in zip(self.caixas, self._origem)]


class JanelaLajesProtendidas(QWidget, CapturasEditor):
    """Editor de lajes protendidas de UM pavimento (vinculado a ele)."""

    def __init__(self, projeto, edificio, pavimento_id: str, parent=None, executar=None):
        super().__init__(parent, Qt.WindowType.Window)
        self._executar = executar
        self._historico = None
        self.setObjectName("janelaLajesProtendidas")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.projeto, self.edificio = projeto, edificio
        self.pavimento = next(p for p in edificio.pavimentos if p.id == pavimento_id)
        self.setWindowTitle(f"Estructo • Editor de lajes protendidas • {edificio.nome} • {self.pavimento.nome}")
        self.proxima = pl.RegiaoProtensaoUniforme(nome=self._nome_livre("RPU", self.pavimento.rpus))
        try:                                    # padrão do TQS: 2 cordoalhas por cabo (critério da Central)
            self.proxima.cordoalhas_por_cabo = int(round(float(self.criterios_protensao()["cordoalhas_por_cabo"])))
        except Exception:                       # noqa: BLE001 — projeto sem critérios: fica o padrão da RPU
            pass
        # LP.5b: «Dados cabo» do próximo cabo avulso (2 cordoalhas Ø12,7 como a RPU nova)
        self.proximo_cabo = pl.CaboLaje(cordoalhas=self.proxima.cordoalhas_por_cabo, bitola=self.proxima.bitola,
                                        ancoragem_inicio="Ativa", ancoragem_fim="Passiva")
        self.visualizar = {"diagramas": False}
        self.rpu_elevacao = None                     # RPU mostrada no modo Elevação
        self._escolher_para_elevacao = False         # «Detalhar outra RPU»: o próximo clique numa RPU abre a elevação
        self._grelha = None                          # grelha resolvida do pavimento (diagramas), até o modelo mudar
        self._hiper_da_grelha, self._marca_da_grelha = (), None
        self.botoes: dict[str, QToolButton] = {}
        self.faixa = QTabWidget()
        self.faixa.setObjectName("faixaLajesProtendidas")
        self.faixa.setMaximumHeight(ALTURA_FAIXA)
        acoes = {"modo_planta": self.modo_planta, "elev_planta": self.modo_planta,
                 "modo_elevacao": self.modo_elevacao, "elev_esforcos": lambda: self.modo_diagrama("esforcos"),
                 "elev_tensoes": lambda: self.modo_diagrama("tensoes"),
                 "elev_perdas": lambda: self.modo_diagrama("perdas"),
                 "elev_armaduras": lambda: self.modo_diagrama("armaduras"),
                 "elev_fissuracao": lambda: self.modo_diagrama("fissuracao"),
                 "detalhar_rpu": self.detalhar_outra_rpu, "recalcular_perfil": self.recalcular_perfil,
                 "dados_secao": self.dados_secao,
                 "excentricidade_ponto": self.excentricidade_ponto, "faixa_perfil": self.faixa_perfil,
                 "escalar_perfil": self.escalar_perfil, "parabola": lambda: self._no_ponto("parabola"),
                 "transicao": lambda: self._no_ponto("transicao"), "semi_parabola": self.semi_parabola,
                 "espelhar_perfil": self.espelhar_perfil, "espacamento_pontos": self.espacamento_pontos,
                 "inserir_ponto": self.inserir_ponto, "apagar_ponto": lambda: self._no_ponto("apagar"),
                 "copiar_perfil": self.copiar_perfil,
                 "detalhar_todas": self.detalhar_todas, "altura_laje": self.altura_laje,
                 "hiperestatico": self.calcular_hiperestatico,
                 "catalogar": self.catalogar, "importar_perfil": self.importar_perfil,
                 "alterar_ponto_diagrama": lambda: self.editar_diagrama("alterar"),
                 "escalar_ponto_diagrama": lambda: self.editar_diagrama("escalar"),
                 "reducao_negativos": lambda: self.editar_diagrama("reducao"),
                 "restaurar_diagramas": self.restaurar_diagramas,
                 "ver_rpus": self.alternar_rpus, "camadas": self.menu_camadas, "camadas_cabos": self.menu_camadas, "dados_rpu": self.dados_rpu,
                 "criar_rpu": self.criar_rpu, "alterar_rpu": lambda: self.alterar(self.area.selecionada),
                 "apagar": self.apagar, "inserir_rte": self.inserir_rte, "divisao_rte": self.divisao_rte,
                 "verificar_rte": self.consistencia, "consistencia": self.consistencia, "renumerar": self.renumerar,
                 "ver_diagramas": self.alternar_diagramas, "ver_cabos": self.alternar_cabos,
                 "gerar_detalhe_cabos": self.gerar_detalhe_cabos, "gerar_cabos": self.gerar_cabos, "alterar_cabos": lambda: self.comando_cabos("alterar"),
                 "inserir_ativa": lambda: self.comando_cabos("ativa"),
                 "inserir_passiva": lambda: self.comando_cabos("passiva"),
                 "inverter_ancoragens": lambda: self.comando_cabos("inverter"),
                 # LP.5b
                 "dados_cabo": self.dados_do_proximo_cabo, "inserir_cabo": self.inserir_cabo,
                 "inserir_ponto_cabo": lambda: self.comando_cabos("ponto"),
                 "remover_ponto_cabo": lambda: self.comando_cabos("remover_ponto"),
                 "inserir_intermediaria": lambda: self.comando_cabos("intermediaria"),
                 "remover_intermediaria": lambda: self.comando_cabos("remover_intermediaria"),
                 "desviar_cabos": self.desviar_cabos,
                 "parametros_cabos": self.parametros_de_cabos,
                 "linhas_adicionais": self.inserir_linha_cotagem,
                 "vista_espacial": self.vista_espacial,
                 "elevacao_cotas": self.adicionar_elevacao_e_cotas,
                 "ver_cabos_principal": lambda: self.ver_cabos(pl.DIRECOES[0]),
                 "ver_cabos_secundaria": lambda: self.ver_cabos(pl.DIRECOES[1]),
                 "ver_cabos_ambas": lambda: self.ver_cabos(None),
                 "direcao_principal": lambda: self.escolher_direcao(pl.DIRECOES[0]),
                 "direcao_secundaria": lambda: self.escolher_direcao(pl.DIRECOES[1]),
                 "planta_direcao_principal": lambda: self.escolher_direcao(pl.DIRECOES[0]),
                 "planta_direcao_secundaria": lambda: self.escolher_direcao(pl.DIRECOES[1])}
        for aba, grupos in ABAS:
            w = QWidget()
            linha = QHBoxLayout(w)
            linha.setContentsMargins(4, 2, 4, 2)
            for titulo, itens in grupos:
                caixa = QGroupBox(titulo)
                caixa.setMinimumWidth(caixa.fontMetrics().horizontalAdvance(titulo) + 28)   # título sem corte
                lay = QHBoxLayout(caixa)              # AB.1: botões grandes, ícone de 32 px e rótulo embaixo
                lay.setContentsMargins(4, 2, 4, 2)
                lay.setSpacing(2)
                for chave, rotulo, fatia in itens:
                    if chave == "combinacao_planta":     # LP.4: envoltória de ELU ou a HIPER, como o EAGLPRO
                        self.combinacao_planta = QComboBox()
                        self.combinacao_planta.setObjectName("lp_combinacao_planta")
                        self.combinacao_planta.setMinimumWidth(130)
                        self.combinacao_planta.addItem(ENVOLTORIA_ELU)
                        self.combinacao_planta.setToolTip(DICAS_LP3C2["combinacao_planta"])
                        self.combinacao_planta.currentIndexChanged.connect(self.escolher_combinacao_planta)
                        lay.addWidget(self.combinacao_planta, 0, Qt.AlignmentFlag.AlignVCenter)
                        continue
                    if chave == "combinacao":            # lista das combinações, como o EAGLPRO
                        self.combinacao = QComboBox()
                        self.combinacao.setObjectName("lp_combinacao")
                        self.combinacao.setMinimumWidth(160)
                        self.combinacao.currentIndexChanged.connect(self.escolher_combinacao)
                        lay.addWidget(self.combinacao, 0, Qt.AlignmentFlag.AlignVCenter)
                        continue
                    b = QToolButton()
                    b.setObjectName(f"lp_{chave}")
                    b.setText(quebrar_rotulo(rotulo))
                    b.setIcon(icone(ICONES[chave]))
                    b.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
                    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                    b.setProperty("grande", True)
                    b.setAutoRaise(True)
                    b.setMinimumWidth(60)
                    b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                    b.setToolTip(DICAS_PERFIL.get(chave) or DICAS_LP3C2.get(chave) or rotulo)
                    if fatia:
                        b.setEnabled(False)
                        b.setToolTip(f"Chega na fatia {fatia} da frente de lajes protendidas.")
                    elif chave in acoes:
                        b.clicked.connect(acoes[chave])
                    self.botoes[chave] = b
                    lay.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
                linha.addWidget(caixa)
            linha.addStretch(1)
            self.faixa.addTab(w, aba)
        self.faixa.setCurrentIndex(1)                       # abre no modo Planta, aba Planta
        self.area = PlantaProtendidas(ld.documento_forma(edificio, self.pavimento))
        self.vista = self.area                      # capturas do editor de armaduras (CapturasEditor)
        self.area.pavimento = self.pavimento
        try:                                          # LP.6: limite do grip e cotas da elevação (critérios)
            _c = self.criterios_protensao()
            self.area.inclinacao_grip = 1.0 / max(float(_c["inclinacao_grip"]), 1.0)
            self.area.passo_cotas = float(_c["passo_cotas_cabo"]) / 100.0
            self.area.ponta_cotas = float(_c["ponta_cotas_cabo"]) / 100.0
        except Exception:                             # noqa: BLE001 — sem critério: os padrões do módulo
            pass
        self.area.gripSolto.connect(self._grip_solto)
        self.area.teclaDesfazer.connect(lambda refazer: self.refazer() if refazer else self.desfazer())
        self.area.pontosConcluidos.connect(self._pontos_concluidos)
        self.area.contornoDaRpu.connect(self._rte_da_rpu)
        self.area.alterarPedido.connect(self.abrir_pelo_duplo_clique)
        self.area.menuPedido.connect(self.menu_do_objeto)
        self.area.selecaoMudou.connect(self._estado)
        self.area.cabosEscolhidos.connect(self.aplicar_aos_cabos)
        self.area.dicaDoCabo.connect(lambda t: self.rodape.setText(t) if t else self._estado())
        self.mensagens = QListWidget()
        self.mensagens.setObjectName("mensagensLajesProtendidas")
        self.mensagens.setMaximumHeight(90)
        self.rodape = QLabel()
        self.rodape.setObjectName("rodapeLajesProtendidas")
        col = QVBoxLayout(self)
        col.addWidget(self.faixa)
        self.elevacao = VistaElevacaoRpu()
        self.elevacao.perfilAlterado.connect(lambda: self.rodape.setText(
            "Perfil editado: Mcab refeito. «Recalcular perfil» volta ao traçado automático e recalcula os cabos."))
        self.elevacao.perfilConcluido.connect(lambda: self.gravar_perfil(list(self.elevacao.ev.cabo.elevacao),
                                                                         "Excentricidade do ponto"))
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.area)
        self.pilha.addWidget(self.elevacao)
        col.addWidget(self.pilha, 1)
        col.addWidget(self.mensagens)
        barra = QHBoxLayout()
        barra.addWidget(self.rodape, 1)
        self.montar_capturas(barra)
        col.addLayout(barra)
        for tecla, acao in ((QKeySequence.StandardKey.Undo, self.desfazer), (QKeySequence.StandardKey.Redo, self.refazer),
                            (QKeySequence(Qt.Key.Key_Escape), self.cancelar),
                            (QKeySequence(Qt.Key.Key_Delete), self.apagar)):
            QShortcut(tecla, self, activated=acao)
        self.resize(1400, 900)
        self.escolher_direcao(self.proxima.direcao)
        self._marcar_cabos()
        self.consistencia(mostrar_vazio=False)

    # --- utilidades
    @staticmethod
    def _nome_livre(prefixo: str, lista) -> str:
        usados = {x.nome for x in lista}
        n = 1
        while f"{prefixo} {n}" in usados:
            n += 1
        return f"{prefixo} {n}"


    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        self.layout().activate()                     # a vista com o tamanho final antes de enquadrar a planta
        self.area.enquadrar()

    def escolher_direcao(self, direcao: str) -> None:
        """Direção ativa (Geral › Direção, como no EAGLPRO): só as RPUs dela aparecem e são lançadas; as das duas
        direções são independentes (Eng. Rodrigo, 05/12/2026 19h30)."""
        self.area.cancelar()
        self.area.direcao = self.proxima.direcao = direcao
        sel = self.area.selecionada
        if isinstance(sel, (pl.RegiaoProtensaoUniforme, pl.CaboLaje)) and sel.direcao != direcao:
            self.area.selecionada = None
        for chave, d in (("direcao_principal", pl.DIRECOES[0]), ("direcao_secundaria", pl.DIRECOES[1]),
                         ("planta_direcao_principal", pl.DIRECOES[0]), ("planta_direcao_secundaria", pl.DIRECOES[1])):
            self.botoes[chave].setCheckable(True)
            self.botoes[chave].setChecked(d == direcao)
        self._estado()
        if getattr(self, "visualizar", {}).get("diagramas"):
            self.redesenhar_diagramas()
        self.area.update()

    # --- Visualizar › Diagramas (LP.2): o padrão do editor de armaduras de lajes (`lajes.visualizar.diagramas`)
    def _marcar_visualizar(self) -> None:
        self.botoes["ver_diagramas"].setCheckable(True)
        self.botoes["ver_diagramas"].setChecked(self.visualizar["diagramas"])

    def grelha(self):
        """A grelha resolvida do pavimento (fora da linha da interface, com espera), guardada até o modelo mudar; None com a
        mensagem do solver no rodapé quando não monta."""
        if self._grelha is not None and (self._hiper_da_grelha != self._assinatura_hiper()
                                         or self._marca_da_grelha != self._marca_do_modelo()):
            self._grelha = None     # LP.4: o hiperestático aplicado mudou; ou o modelo, na janela principal
        if self._grelha is None:
            from estructo.vigas import processamento as vp
            self._hiper_da_grelha, self._marca_da_grelha = self._assinatura_hiper(), self._marca_do_modelo()
            from estructo_ui.janelas import em_segundo_plano
            try:
                self._grelha = em_segundo_plano.executar(
                    # D-2103: sem o hiperestático do processamento (o editor é o do «Calcular hiperestático», LP.4)
                    lambda: vp.resolver_grelha(self.projeto, self.edificio, self.pavimento.id, automatico=False),
                    f"Resolvendo a grelha de {self.pavimento.nome}…", self)
            except Exception as erro:          # grelha que não monta: a mensagem do solver vai para o rodapé
                self.rodape.setText(f"Grelha do pavimento não resolvida: {str(erro)[:160]}")
                return None
            self._combinacoes_da_planta()
        return self._grelha

    def _historico_do_modelo(self):
        return self._historico if self._historico is not None else getattr(self.parent(), "historico", None)

    def _marca_do_modelo(self) -> tuple | None:
        h = self._historico_do_modelo()
        return h.marca_do_modelo() if h is not None else None

    def _conservar_grelha(self, marca_antes) -> None:
        """Mudou só a protensão (RPU, RTE, cabos), que a grelha não lê: a resolvida continua valendo."""
        if self._marca_da_grelha == marca_antes:
            self._marca_da_grelha = self._marca_do_modelo()

    def alternar_diagramas(self) -> None:
        self.visualizar["diagramas"] = not self.visualizar["diagramas"]
        self.redesenhar_diagramas()

    def redesenhar_diagramas(self) -> None:
        """Diagramas de momento fletor por metro das barras de laje da grelha na direção ativa (Principal = barras em
        x, Secundária = em y), envoltória de ELU, nas cores do editor de armaduras de lajes; um valor por trecho de mesmo sinal
        (o «Máximo/mínimo» por barra do editor de armaduras ficou fora: na malha da laje protendida os valores se
        encavalam e não se leem); as RPUs ficam por cima."""
        from estructo.lajes import visualizar as lv
        from estructo_ui.janelas.faixas_lajes import _m, _um
        self._marcar_visualizar()
        if not self.visualizar["diagramas"]:
            self.area.mostrar_sobreposicao("diagramas", None)
            return
        g = self.grelha()
        if g is None:
            self.visualizar["diagramas"] = False
            self._marcar_visualizar()
            return
        eixo = EIXO_DA_DIRECAO[self.area.direcao]
        from estructo import planta
        from estructo.desenho.ferro_desenho import AFASTAMENTO_TEXTO_LAJE_MM
        un = _um()
        afastamento = planta.altura_no_modelo(AFASTAMENTO_TEXTO_LAJE_MM, self.area.escala_vista)
        nome = self.combinacao_planta.currentText()
        especial = next((c for c in self._especiais(g) if c.nome == nome), None)
        s = lv.diagramas(g, [la.id for la in self.pavimento.lajes], eixo, _m, un, False,
                         omitir_zero=True, afastamento=afastamento,
                         combinacoes=[especial] if especial is not None else None)
        self.area.mostrar_sobreposicao("diagramas", s)
        self.area.atualizar()                       # as RPUs e RTEs por cima dos diagramas
        qual = f"{nome}, {DESCRICAO_ESPECIAL.get(nome, nome)}" if especial is not None else "envoltória de ELU"
        self.rodape.setText(f"Diagramas de momento fletor das barras em {eixo} (direção {self.area.direcao.lower()}, "
                            f"{un}/m, {qual}): ciano positivo, vermelho negativo")

    def _assinatura_hiper(self) -> tuple:
        """O que a grelha leva do hiperestático: as RPUs com ele calculado e a data de cada cálculo."""
        return tuple((r.id, (r.hiperestatico or {}).get("data"), len((r.hiperestatico or {}).get("s") or ()))
                     for r in self.pavimento.rpus if r.hiperestatico_calculado)

    def _especiais(self, g) -> list:
        """HIPER, ATOPRO e ALÍVIO da grelha (LP.4b), com os γ do hiperestático no ato dos critérios."""
        if g is None:
            return []
        return hp.combinacoes_especiais(g.resultados, *hp.gamas_ato(self.criterios_protensao()))

    def _combinacoes_da_planta(self) -> None:
        """A lista da Geral: «Envoltória ELU» e, com o hiperestático na grelha, «HIPER», «ATOPRO» e «ALÍVIO» (como no
        EAGLPRO, que só mostra a HIPER depois de calculado; LP.4b)."""
        g = self._grelha
        tem = g is not None and hp.CASO in g.resultados
        itens = [ENVOLTORIA_ELU] + ([c.nome for c in self._especiais(g)] if tem else [])
        atual = self.combinacao_planta.currentText()
        self.combinacao_planta.blockSignals(True)
        self.combinacao_planta.clear()
        self.combinacao_planta.addItems(itens)
        self.combinacao_planta.setCurrentIndex(itens.index(atual) if atual in itens else 0)
        self.combinacao_planta.blockSignals(False)

    def escolher_combinacao_planta(self, _i: int = 0) -> None:
        if self.visualizar.get("diagramas"):
            self.redesenhar_diagramas()

    # --- Planta › Hiperestático (LP.4): o caso na grelha das lajes (`lajes.hiperestatico`)
    def calcular_hiperestatico(self) -> None:
        """Como o EAGLPRO: confirma antes (o cálculo grava nas RPUs e reprocessa a grelha das lajes)."""
        rpus = [r for r in self.pavimento.rpus if len(r.pontos) >= 2]
        if not rpus:
            self.rodape.setText("Calcular hiperestático: não há RPU no pavimento.")
            return
        nd = sum(1 for r in rpus if not dt.detalhada(r))
        texto = (f"Calcular o hiperestático de protensão das {len(rpus)} RPU(s) do pavimento e aplicá-lo na grelha "
                 "das lajes (caso «Hiperestático de protensão» e combinações com γp)?")
        if nd:
            texto += f"\n\n{nd} RPU(s) ainda não detalhada(s): entram com o pré-dimensionamento."
        if QMessageBox.question(self, "Calcular hiperestático", texto) == QMessageBox.StandardButton.Yes:
            self.executar_hiperestatico()

    def executar_hiperestatico(self):
        from datetime import datetime
        g = self.grelha()
        if g is None:
            return None
        res = hp.calcular(g, self.edificio, self.pavimento, self.criterios_protensao(),
                          datetime.now().strftime("%d/%m/%Y %H:%M"))
        if not res.alteracoes:
            self.rodape.setText("Calcular hiperestático: nenhuma RPU calculada.")
            return res
        self._executar_varias(res.alteracoes, "Calcular hiperestático")
        self.mensagens.clear()
        self._grelha = None                              # reprocessa a grelha com o caso novo
        g2 = self.grelha()
        self._combinacoes_da_planta()
        from estructo import unidades as un
        from estructo_ui.janelas.faixas_lajes import _m, _um
        uf = un.unidade_de_apresentacao("forca")
        for r in res.rpus:
            p = un.de_interna(r.p_por_metro, "forca", uf)
            self.mensagens.addItem(f"{r.nome}: P∞ = {p:.2f} {uf}/m; |M1| máx = {_m(r.m1_max):.2f} {_um()}/m"
                                   .replace(".", ","))
        for a in res.avisos:
            self.mensagens.addItem(f"*** Aviso: {a}")
        if self.visualizar.get("diagramas"):
            self.redesenhar_diagramas()
        if self.rpu_elevacao is not None and self.pilha.currentWidget() is self.elevacao:
            self.mostrar_elevacao(self.rpu_elevacao)
        self._estado()
        self.rodape.setText(f"Hiperestático calculado em {len(res.rpus)} RPU(s) e aplicado na grelha das lajes"
                            + ("" if g2 is None else f" ({len(g2.combinacoes)} combinações com o γp)") + ".")
        return res

    def renumerar(self) -> bool:
        """Renumera as RPUs do pavimento pelo CG, com a lógica de «Renumerar vigas» do modelador (pedido do Eng.
        Rodrigo, 05/12/2026 19h41): horizontais de cima para baixo e da esquerda para a direita, depois verticais da
        esquerda para a direita e de baixo para cima; com uma RPU escolhida, só ela. Os cabos seguem a numeração das
        RPUs quando forem gerados (LP.5)."""
        from estructo.modelo import numeracao as nu
        sel = self.area.selecionada
        somente = [sel.id] if isinstance(sel, pl.RegiaoProtensaoUniforme) else None
        try:
            dif = nu.renumerar(self.edificio, "RPU", self.pavimento.id, somente=somente)
        except cm.ComandoRecusado as recusa:
            self.rodape.setText(f"Não foi possível: {recusa}")
            return False
        if dif.vazia:
            self.rodape.setText("A numeração das RPUs já está na ordem pelo CG.")
            return False
        ok = self._executar_dif(dif)
        if ok:
            self.proxima.nome = self._nome_livre("RPU", self.pavimento.rpus)
        return ok

    def _grip_solto(self, rpu, campos: dict) -> None:
        if isinstance(rpu, pl.CaboLaje):                         # LP.5b: vértice do cabo
            self._executar_dif(cm.alterar(self.edificio, rpu.id, **campos))
            self.area.desenhar_cabos()
        else:
            self._executar_dif(cm.alterar(self.edificio, rpu.id, **campos, hiperestatico_calculado=False))
        self._estado()

    # --- modo Elevação (LP.3a): a RPU detalhada sobre o diagrama extraído da grelha (`lajes.elevacao_rpu`)
    def modo_planta(self) -> None:
        if self.pilha.currentWidget() is self.elevacao:          # saiu da elevação: a RPU passa a editada (azul)
            self._marcar_editada(self.rpu_elevacao)
        self._escolher_para_elevacao = False
        self.pilha.setCurrentWidget(self.area)
        self._marcar_modo()
        self._estado()

    def _marcar_modo(self) -> None:
        elev = self.pilha.currentWidget() is self.elevacao
        modo = self.elevacao.modo
        for chave, ligado in (("modo_planta", not elev), ("elev_planta", not elev), ("modo_elevacao", elev),
                              ("elev_esforcos", elev and modo == "esforcos"),
                              ("elev_tensoes", elev and modo == "tensoes"),
                              ("elev_perdas", elev and modo == "perdas"),
                              ("elev_armaduras", elev and modo == "armaduras"),
                              ("elev_fissuracao", elev and modo == "fissuracao")):
            self.botoes[chave].setCheckable(True)
            self.botoes[chave].setChecked(ligado)
        # Armaduras e Fissuração usam as envoltórias (ELU e frequente), como a CTNM e a CFREQ do EAGLPRO
        self.combinacao.setEnabled(not (elev and modo in ("armaduras", "fissuracao")))

    def modo_elevacao(self) -> bool:
        """Elevação da RPU escolhida na planta (ou da última detalhada, ou da primeira da direção ativa)."""
        sel = self.area.selecionada
        rpu = sel if isinstance(sel, pl.RegiaoProtensaoUniforme) else self.rpu_elevacao
        if rpu is None or rpu not in self.pavimento.rpus or rpu.direcao != self.area.direcao:
            visiveis = self.area.rpus_visiveis()
            rpu = visiveis[0] if visiveis else None
        if rpu is None:
            self.modo_planta()
            self.rodape.setText(f"Não há RPU na direção {self.area.direcao.lower()} para detalhar: crie uma no modo "
                                "Planta.")
            return False
        return self.mostrar_elevacao(rpu)

    def detalhar_outra_rpu(self) -> None:
        """Como o «Detalhar outra RPU» do EAGLPRO: volta à planta e o próximo clique numa RPU abre a elevação dela."""
        self.modo_planta()
        self.area.selecionada = None
        self._escolher_para_elevacao = True
        self.rodape.setText("Detalhar outra RPU: clique na RPU (Esc cancela).")
        self.area.atualizar()

    def criterios_protensao(self) -> dict:
        """Os critérios «lajes_prot_*» da Central (escritório, edifício ou pavimento), com os padrões do TQS
        (pedido do Eng. Rodrigo, 06/12/2026: «deixe esses critérios configuráveis»)."""
        from estructo import criterios as cr
        crit = getattr(self.projeto, "criterios", ()) or ()
        chaves = ("compressao_qp", "tracao_qp", "compressao_freq", "tracao_freq", "mu", "k", "acomodacao", "ep",
                  "inflexao", "momento_positivo", "momento_negativo", "espacamento_max_h", "espacamento_min",
                  "reto_vao", "semi_extremo", "reto_ativa", "reto_passiva", "curvatura_minima", "m_positivo",
                  "cordoalhas_por_cabo", "apoios", "inflexao_momento_nulo", "p0_cordoalha",
                  "wk_lim", "eta_b", "c_passiva_sup", "c_passiva_inf", "bitola_passiva", "fyk_passiva",
                  "gama_hiper_favoravel", "gama_hiper_desfavoravel",
                  # LP.4b: ato da protensão
                  "compressao_ato", "tracao_ato", "fckj", "gama_p_ato", "gama_hiper_ato_favoravel",
                  "gama_hiper_ato_desfavoravel", "fator_hiperestatico",
                  # LP.5b: desvio em furos e pilares
                  "folga_furo", "folga_pilar", "inclinacao_desvio", "cabos_no_pilar", "desviar_ao_gerar",
                  # LP.6: limite do grip, cotas da elevação
                  "inclinacao_grip", "passo_cotas_cabo", "ponta_cotas_cabo",
                  # LP.10: PavPlus
                  "cabos_nas_nervuras", "cordoalhas_por_nervura",
                  # LP.10b: cordoalhas junto das ancoragens
                  "separacao_ancoragens", "desvio_cordoalhas",
                  # VI.10d5h: perfil pelo diagrama (D-1610)
                  "baixo_no_pico", "conferir_apoios")
        def valor(chave):
            return cr.valor_efetivo(chave, crit, getattr(self.edificio, "norma", ""), edificio=getattr(self.edificio, "id", None),
                                    pavimento=getattr(self.pavimento, "id", None)).valor
        # D-4173: a fração de borda livre da laje em balanço (γn) é a mesma das lajes comuns
        return {**{k: valor(f"lajes_prot_{k}") for k in chaves}, bl.CRITERIO: valor(bl.CRITERIO)}

    def elevacao_da(self, rpu):
        """(envoltória com todas as combinações, elevação) da RPU, pela grelha resolvida do pavimento; o número de
        cabos sai das combinações quase permanentes. Critérios: os do projeto da RPU (gravados no «Detalhar todas»)
        ou os da Central; edições dos diagramas e alturas por faixa aplicadas (LP.3c2)."""
        g = self.grelha()
        if g is None:
            return None, None
        env, ev, c = dt.elevacao_completa(g, self.edificio, self.pavimento, rpu, self.criterios_protensao())
        self.elevacao.criterios = c
        self.elevacao.finalidades = dt.finalidades_da_elevacao(g, env, c)
        self.elevacao.fck = float(self.edificio.fck_do_pavimento(self.pavimento))
        return env, ev

    def mostrar_elevacao(self, rpu) -> bool:
        if len(rpu.pontos) < 2:
            return False
        env, ev = self.elevacao_da(rpu)
        if ev is None:
            return False
        if self.pilha.currentWidget() is self.elevacao and self.rpu_elevacao is not rpu:
            self._marcar_editada(self.rpu_elevacao)               # trocou de RPU sem passar pela planta
        self.rpu_elevacao = rpu
        atual = self.combinacao.currentText()
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        self.combinacao.addItems(env.combinacoes)
        padrao = next((i for i, c in enumerate(env.combinacoes) if c.startswith("QP")), 0)
        self.combinacao.setCurrentIndex(env.combinacoes.index(atual) if atual in env.combinacoes else padrao)
        self.combinacao.blockSignals(False)
        self.elevacao.mostrar(rpu, ev, env, self.combinacao.currentIndex())
        self.pilha.setCurrentWidget(self.elevacao)
        self.faixa.setCurrentIndex(2)
        self._marcar_modo()
        self._avisos_elevacao()
        origem = ("perfil editado (gravado na RPU)" if rpu.perfil else
                  "perfil preservado do «Detalhar todas»" if (rpu.detalhe or {}).get("perfil") else
                  "perfil pelos critérios de Detalhamento (D-1157)")
        self.rodape.setText(f"Elevação de {rpu.nome}: {ev.n_adotado} cabo(s), {origem}. Escolha um ponto do cabo para "
                            "Parábola, Transição, Semi-parábola e Apagar ponto. Planta volta ao lançamento.")
        return True

    def _marcar_editada(self, rpu) -> None:
        """Grava a RPU como editada (fica azul na planta, como no EAGLPRO), num comando que o Ctrl+Z desfaz."""
        if rpu is not None and rpu in self.pavimento.rpus and not rpu.editada:
            self._executar_dif(cm.alterar(self.edificio, rpu.id, editada=True))

    def _avisos_elevacao(self) -> None:
        """Avisos do pré-dimensionamento e, no modo Tensões, o dos limites (como o «AVISO: -Limite(s) de Tensões
        Excedido.» do EAGLPRO)."""
        self.mensagens.clear()
        ev = self.elevacao.ev
        if ev is None:
            return
        for aviso in ev.avisos:
            self.mensagens.addItem(f"*** Aviso: {aviso}")
        if self.elevacao.modo == "perdas":
            self.mensagens.addItem("Modo de visualização: Perdas…")
        if self.elevacao.modo == "tensoes":
            self.mensagens.addItem("Modo de visualização: Tensões…")
            if self.elevacao.excedidos():
                self.mensagens.addItem(f"*** Aviso: limite(s) de tensões excedido(s) na combinação "
                                       f"{self.elevacao.rotulo_combinacao()}.")
        if self.elevacao.modo == "armaduras":
            self.mensagens.addItem(f"Modo de visualização: Armaduras (envoltória {self.elevacao.rotulo_envoltoria('ELU')})…")
            arm = self.elevacao.armaduras()
            if arm is not None and not all(arm.ducteis):
                self.mensagens.addItem("*** Aviso: x/d acima do limite de ductilidade (14.6.4.3) em alguma seção.")
            if arm is not None and any(v == float("inf") for v in arm.as_sup + arm.as_inf):
                self.mensagens.addItem("*** Aviso: seção que não equilibra o momento de cálculo só com passiva "
                                       "tracionada: aumente a altura ou a protensão.")
        if self.elevacao.modo == "fissuracao":
            self.mensagens.addItem(f"Modo de visualização: Fissuração (envoltória "
                                   f"{self.elevacao.rotulo_envoltoria('frequente')})…")
            f = self.elevacao.fissuracao()
            if f is not None and max(f.wk_sup + f.wk_inf) > f.lim + 1e-9:
                self.mensagens.addItem(f"*** Aviso: abertura de fissuras acima de {f.lim:.2f} mm.".replace(".", ",", 1))

    def modo_diagrama(self, modo: str) -> bool:
        """Visualizar › Esforços ou Tensões do modo Elevação (LP.3b): abre a elevação se preciso e troca o diagrama."""
        self.elevacao.modo = modo
        if self.pilha.currentWidget() is not self.elevacao or self.elevacao.ev is None:
            if not self.modo_elevacao():
                return False
        self._marcar_modo()
        self._avisos_elevacao()
        self.elevacao.update()
        return True

    def escolher_combinacao(self, i: int) -> None:
        if i >= 0 and self.elevacao.env is not None:
            self.elevacao.combinacao = i
            self._avisos_elevacao()
            self.elevacao.update()

    def dados_secao(self) -> None:
        """«Dados da seção»: confere a seção de cálculo de cada trecho da RPU detalhada (desenho e propriedades)."""
        d = self.dialogo_secao()
        if d is not None:
            d.exec()

    def dialogo_secao(self):
        ev = getattr(self.elevacao, "ev", None)
        if self.rpu_elevacao is None or ev is None:
            self.rodape.setText("Dados da seção: escolha uma RPU no modo Elevação.")
            return None
        return DialogoDadosSecao(ev, self.rpu_elevacao.nome, self)

    def recalcular_perfil(self) -> None:
        """Refaz o perfil e o número de cabos da RPU detalhada pelos critérios (o «Recalcular perfil» do TQS): apaga o
        perfil editado gravado na RPU (com desfazer)."""
        rpu = self.rpu_elevacao
        if rpu is None:
            return
        detalhe = dict(rpu.detalhe or {})
        if rpu.perfil or detalhe.get("perfil") or detalhe.get("n"):
            if detalhe:                                  # o preservado pelo «Detalhar todas» também sai (LP.3c2)
                detalhe.update(perfil=[], n=0)
            self._executar_dif(cm.alterar(self.edificio, rpu.id, perfil=[], detalhe=detalhe,
                                          hiperestatico_calculado=False))
        self.mostrar_elevacao(rpu)

    # --- perfil do cabo (LP.3c): comandos do grupo «Perfil do cabo» do EAGLPRO, gravados na RPU com desfazer
    @staticmethod
    def criterios_detalhamento(c: dict) -> "pc.CriteriosDetalhamento":
        """Os critérios de Detalhamento (Central, «lajes_prot_*»; cm → m)."""
        return dt.criterios_detalhamento(c)

    def apoios_do_perfil(self, rpu, det, s0: float = 0.0) -> list[float] | None:
        """Apoios internos do perfil (`detalhar_rpus.apoios_do_perfil`)."""
        return dt.apoios_do_perfil(self.edificio, self.pavimento, rpu, det, s0)

    def gravar_perfil(self, pts, descricao: str) -> bool:
        """Grava o perfil na RPU (comando de domínio, desfaz com Ctrl+Z) e refaz a elevação (Mcab, cabos, tensões)."""
        rpu, ev = self.rpu_elevacao, self.elevacao.ev
        if rpu is None or ev is None or len(pts) < 2:
            return False
        ok = self._executar_dif(cm.alterar(self.edificio, rpu.id, perfil=pc.para_gravar(pts),
                                           hiperestatico_calculado=False))
        if ok:
            self.mostrar_elevacao(rpu)
            self.rodape.setText(f"{descricao}: Mcab refeito e perfil gravado em {rpu.nome} ({len(pts)} pontos). "
                                "Ctrl+Z desfaz; «Recalcular perfil» volta aos critérios.")
        return ok

    def _ponto_escolhido(self) -> int | None:
        k = self.elevacao._ponto_ativo
        if self.elevacao.ev is None or k is None:
            self.rodape.setText("Clique num ponto do cabo (quadrado) e repita o comando.")
            return None
        return k

    def _pedir(self, titulo: str, campos) -> list[float] | None:
        d = DialogoValores(titulo, campos, self)
        self._dialogo_perfil = d                           # para os testes
        return d.valores() if d.exec() == QDialog.DialogCode.Accepted else None

    def _faixa_padrao(self) -> tuple[float, float]:
        ev = self.elevacao.ev
        return ev.cabo.elevacao[0].x / 100.0, ev.cabo.elevacao[-1].x / 100.0

    def excentricidade_ponto(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        k = self.elevacao._ponto_ativo
        x = ev.cabo.elevacao[k].x / 100.0 if k is not None else ev.comprimento / 2.0
        r = self._pedir("Excentricidade num ponto", (("Abscissa x (m)", x, 0.0, ev.comprimento, 2),
                                                     ("Excentricidade (cm, + acima do CG)",
                                                      round(100.0 * ev.excentricidade(x), 2), -100.0, 100.0, 2)))
        if r:
            self.gravar_perfil(pc.excentricidade_num_ponto(ev, 100.0 * r[0], r[1] / 100.0), "Excentricidade num ponto")

    def faixa_perfil(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        a, b = self._faixa_padrao()
        r = self._pedir("Excentricidade numa faixa", (("x inicial (m)", a, 0.0, ev.comprimento, 2),
                                                      ("x final (m)", b, 0.0, ev.comprimento, 2),
                                                      ("Excentricidade (cm)", 0.0, -100.0, 100.0, 2)))
        if r and abs(r[1] - r[0]) > 1e-3:
            self.gravar_perfil(pc.faixa(ev, 100.0 * r[0], 100.0 * r[1], r[2] / 100.0), "Excentricidade numa faixa")

    def escalar_perfil(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        a, b = self._faixa_padrao()
        r = self._pedir("Escalar perfil", (("Fator", 1.0, -2.0, 2.0, 3), ("x inicial (m)", a, 0.0, ev.comprimento, 2),
                                           ("x final (m)", b, 0.0, ev.comprimento, 2)))
        if r:
            self.gravar_perfil(pc.escalar(ev, r[0], 100.0 * r[1], 100.0 * r[2]), "Escalar perfil")

    def _no_ponto(self, comando: str) -> None:
        k = self._ponto_escolhido()
        if k is None:
            return
        ev = self.elevacao.ev
        if comando == "parabola":
            self.gravar_perfil(pc.parabola(ev, k), "Parábola")
        elif comando == "transicao":
            self.gravar_perfil(pc.transicao_parabolica(ev, k), "Transição parabólica")
        elif comando == "apagar":
            self.elevacao._ponto_ativo = None
            self.gravar_perfil(pc.apagar_ponto(ev, k), "Apagar ponto")

    def semi_parabola(self) -> None:
        k = self._ponto_escolhido()
        if k is None:
            return
        from PySide6.QtWidgets import QInputDialog
        opcoes = ["Vértice no ponto escolhido", "Vértice no ponto seguinte"]
        escolha, ok = QInputDialog.getItem(self, "Semi-parábola", "Tangente horizontal:", opcoes, 0, False)
        if ok:
            self.gravar_perfil(pc.semi_parabola(self.elevacao.ev, k, escolha == opcoes[0]), "Semi-parábola")

    def espelhar_perfil(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        a, b = self._faixa_padrao()
        r = self._pedir("Espelhar perfil", (("x inicial (m)", a, 0.0, ev.comprimento, 2),
                                            ("x final (m)", b, 0.0, ev.comprimento, 2)))
        if r and abs(r[1] - r[0]) > 1e-3:
            todo = abs(r[0] - a) < 1e-6 and abs(r[1] - b) < 1e-6
            self.gravar_perfil(pc.espelhar(ev) if todo else pc.espelhar(ev, 100.0 * r[0], 100.0 * r[1]),
                               "Espelhar perfil")

    def espacamento_pontos(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        r = self._pedir("Espaçamento máximo entre pontos", (("Espaçamento (cm)", pc.ESPACAMENTO_PONTOS, 5.0, 500.0, 0),))
        if r:
            self.gravar_perfil(pc.espacamento_maximo(ev, r[0]), "Espaçamento máximo entre pontos")

    def inserir_ponto(self) -> None:
        ev = self.elevacao.ev
        if ev is None:
            return
        r = self._pedir("Inserir ponto", (("Abscissa x (m)", ev.comprimento / 2.0, 0.0, ev.comprimento, 2),))
        if r:
            self.gravar_perfil(pc.inserir_ponto(ev, 100.0 * r[0]), "Inserir ponto")

    def copiar_perfil(self) -> None:
        """«Copiar perfil»: de outra RPU da mesma direção (a elevação dela pelos critérios ou pelo perfil gravado)."""
        destino = self.rpu_elevacao
        if destino is None or self.elevacao.ev is None:
            return
        outras = [r for r in self.pavimento.rpus if r is not destino and r.direcao == destino.direcao
                  and len(r.pontos) >= 2]
        if not outras:
            self.rodape.setText("Copiar perfil: não há outra RPU nesta direção.")
            return
        from PySide6.QtWidgets import QInputDialog
        nome, ok = QInputDialog.getItem(self, "Copiar perfil", "RPU a ser copiada:", [r.nome for r in outras], 0, False)
        if not ok:
            return
        origem = next(r for r in outras if r.nome == nome)
        _env, ev_o = self.elevacao_da(origem)
        if ev_o is not None:
            self.gravar_perfil(pc.copiar_perfil(ev_o, self.elevacao.ev), f"Copiar perfil de {origem.nome}")

    # --- LP.3c2: Detalhar todas, catálogo de perfis, edição dos diagramas e altura da laje na RPU
    def _executar_varias(self, alteracoes: list[tuple[str, dict]], descricao: str) -> bool:
        """Várias RPUs alteradas num comando só (um Ctrl+Z desfaz tudo)."""
        entradas = []
        for ident, campos in alteracoes:
            entradas.extend(cm.alterar(self.edificio, ident, **campos).alterados)
        if not entradas:
            return True
        return self._executar_dif(cm.Diferenca(descricao, self.edificio.id, alterados=tuple(entradas)))

    def detalhar_todas(self) -> None:
        """«Detalhar todas» (grupo Detalhamento da aba Planta): a janela com as 3 opções do TQS e o relatório geral."""
        rpus = [r for r in self.pavimento.rpus if len(r.pontos) >= 2]
        if not rpus:
            self.rodape.setText("Detalhar todas: não há RPU no pavimento.")
            return
        nd = sum(1 for r in rpus if not dt.detalhada(r))
        na = sum(1 for r in rpus if dt.alterada(r))
        d = DialogoDetalharTodas(self, f"{len(rpus)} RPU(s) no pavimento: {nd} não detalhada(s), {na} alterada(s) "
                                       "desde o último detalhamento.")
        self._dialogo_detalhar = d                          # para os testes
        if d.exec() == QDialog.DialogCode.Accepted:
            self.executar_detalhar_todas(d.opcao(), d.relatorio.isChecked())

    def executar_detalhar_todas(self, opcao: int, gravar_relatorio: bool = True, mostrar: bool = True):
        from datetime import datetime
        g = self.grelha()
        if g is None:
            return None
        data = datetime.now().strftime("%d/%m/%Y %H:%M")
        res = dt.detalhar_todas(g, self.edificio, self.pavimento, opcao, self.criterios_protensao(), data)
        self._executar_varias(res.alteracoes, f"Detalhar todas ({dt.OPCOES[opcao]})")
        self.mensagens.clear()
        self.mensagens.addItem(f"Detalhar todas: {len(res.rpus)} RPU(s), "
                               f"{sum(1 for r in res.rpus if r.campos)} detalhada(s) nesta execução.")
        for r in res.rpus:
            if r.excessos:
                self.mensagens.addItem(f"*** Aviso: {r.nome}: limite(s) de tensões excedido(s) em "
                                       f"{len(r.excessos)} trecho(s).")
        for a in res.avisos:
            self.mensagens.addItem(f"*** Aviso: {a}")
        self.texto_relatorio = dt.relatorio(res, self.edificio.nome, self.pavimento.nome, data)
        if self.rpu_elevacao is not None and self.pilha.currentWidget() is self.elevacao:
            self.mostrar_elevacao(self.rpu_elevacao)
        if gravar_relatorio and mostrar:
            DialogoRelatorio(self.texto_relatorio, self).exec()
        return res

    def altura_laje(self) -> None:
        """«Altura da laje na RPU» (Seção transversal do EAGLPRO): h por faixa; h = 0 volta às lajes no trecho."""
        rpu, ev = self.rpu_elevacao, self.elevacao.ev
        if rpu is None or ev is None:
            self.rodape.setText("Altura da laje: escolha uma RPU no modo Elevação.")
            return
        r = self._pedir("Altura da laje na RPU", (("x inicial (m)", 0.0, 0.0, ev.comprimento, 2),
                                                  ("x final (m)", ev.comprimento, 0.0, ev.comprimento, 2),
                                                  ("Altura h (cm; 0 = a das lajes)", round(100.0 * ev.h, 1), 0.0,
                                                   200.0, 1)))
        if not r or abs(r[1] - r[0]) < 1e-3:
            return
        alturas = [x for x in dr.incluir_altura(rpu.alturas, r[0], r[1], r[2] / 100.0) if x[2] > 1e-6]
        if self._executar_dif(cm.alterar(self.edificio, rpu.id, alturas=alturas, hiperestatico_calculado=False)):
            self.mostrar_elevacao(rpu)

    def catalogar(self) -> bool:
        """«Catalogar»: o perfil da RPU detalhada vai para o catálogo de perfis do edifício."""
        rpu, ev = self.rpu_elevacao, self.elevacao.ev
        if rpu is None or ev is None:
            self.rodape.setText("Catalogar: escolha uma RPU no modo Elevação.")
            return False
        nome = f"{self.pavimento.nome}_{rpu.nome}"
        usados = {p.nome for p in self.edificio.perfis_cabos}
        base, k = nome, 2
        while nome in usados:
            nome, k = f"{base} ({k})", k + 1
        perf = pl.PerfilCatalogado(nome=nome, pontos=pc.para_catalogo(ev), comprimento=round(100.0 * ev.comprimento, 3),
                                   alturas=list(rpu.alturas))
        ok = self._executar_dif(cm.criar(self.edificio, perf))
        if ok:
            self.rodape.setText(f"Perfil «{nome}» catalogado ({len(perf.pontos)} pontos, {perf.comprimento:.0f} cm). "
                                "Elevação › Importar aplica em outra RPU.")
        return ok

    def _remover_do_catalogo(self, perf) -> bool:
        return self._executar_dif(cm.Diferenca(f"Remover o perfil {perf.nome} do catálogo", self.edificio.id,
                                               apagados=(cm.Entrada(perf.id, "PerfilCatalogado", "",
                                                                    self.edificio.perfis_cabos.index(perf), perf),)))

    def importar_perfil(self) -> None:
        """«Importar» do catálogo de perfis: a janela do catálogo e o perfil escolhido na RPU detalhada."""
        rpu, ev = self.rpu_elevacao, self.elevacao.ev
        if rpu is None or ev is None:
            self.rodape.setText("Importar perfil: escolha uma RPU no modo Elevação.")
            return
        d = DialogoCatalogo(self.edificio.perfis_cabos, self, remover=self._remover_do_catalogo)
        self._dialogo_catalogo = d                          # para os testes
        if d.exec() == QDialog.DialogCode.Accepted and d.escolhido() is not None:
            self.aplicar_do_catalogo(d.escolhido(), **d.opcoes())

    def aplicar_do_catalogo(self, perf, copiar_secao: bool = False, espelhar: bool = False,
                            transladar: float = 0.0) -> bool:
        rpu, ev = self.rpu_elevacao, self.elevacao.ev
        if rpu is None or ev is None:
            return False
        campos = {"perfil": pc.para_gravar(pc.do_catalogo(ev, perf.pontos, perf.comprimento, espelhar, transladar)),
                  "hiperestatico_calculado": False}
        if copiar_secao:
            campos["alturas"] = pc.alturas_do_catalogo(perf.alturas, perf.comprimento / 100.0, ev.comprimento,
                                                       espelhar)
        ok = self._executar_dif(cm.alterar(self.edificio, rpu.id, **campos))
        if ok:
            self.mostrar_elevacao(rpu)
            self.rodape.setText(f"Perfil «{perf.nome}» importado em {rpu.nome}. Ctrl+Z desfaz.")
        return ok

    def editar_diagrama(self, tipo: str) -> bool:
        """«Editar diagramas»: Alterar ponto e Escalar ponto na combinação mostrada; Redução de momentos negativos em
        todas. A edição fica gravada na RPU (desfazer) e vale para pré-dimensionamento e verificações."""
        rpu, ev, env = self.rpu_elevacao, self.elevacao.ev, self.elevacao.env
        if rpu is None or ev is None or env is None:
            self.rodape.setText("Editar diagramas: escolha uma RPU no modo Elevação.")
            return False
        comb = self.combinacao.currentText()
        if tipo == "reducao":
            edicao = {"tipo": "reducao", "s": 0.0, "valor": 0.0, "combinacao": ""}
        else:
            k = self.elevacao._ponto_ativo
            x = ev.cabo.elevacao[k].x / 100.0 if k is not None else ev.comprimento / 2.0
            i = min(range(len(env.s)), key=lambda j: abs(env.s[j] - env.s[0] - x))
            m = self.elevacao.momentos()[i]
            from estructo import unidades as un
            um = self.elevacao._um()
            if tipo == "alterar":
                r = self._pedir(f"Alterar ponto do diagrama ({comb})",
                                (("Abscissa x (m)", x, 0.0, ev.comprimento, 2),
                                 (f"Momento ({um}, média na largura)", round(un.de_interna(m, "momento", um), 3),
                                  -1e5, 1e5, 3)))
                if not r:
                    return False
                edicao = {"tipo": "alterar", "s": round(r[0], 4), "valor": un.para_interna(r[1], "momento", um),
                          "combinacao": comb}
            else:
                r = self._pedir(f"Escalar ponto do diagrama ({comb})",
                                (("Abscissa x (m)", x, 0.0, ev.comprimento, 2), ("Fator", 1.0, -5.0, 5.0, 3)))
                if not r:
                    return False
                edicao = {"tipo": "escalar", "s": round(r[0], 4), "valor": r[1], "combinacao": comb}
        ok = self._executar_dif(cm.alterar(self.edificio, rpu.id, edicoes_diagrama=[*rpu.edicoes_diagrama, edicao],
                                           hiperestatico_calculado=False))
        if ok:
            self.mostrar_elevacao(rpu)
            self.rodape.setText(f"{dr.descricao(edicao)}. Ctrl+Z desfaz; «Restaurar diagramas» volta aos da grelha.")
        return ok

    def restaurar_diagramas(self) -> None:
        rpu = self.rpu_elevacao
        if rpu is None or not rpu.edicoes_diagrama:
            return
        if self._executar_dif(cm.alterar(self.edificio, rpu.id, edicoes_diagrama=[], hiperestatico_calculado=False)):
            self.mostrar_elevacao(rpu)

    def _estado(self) -> None:
        sel = self.area.selecionada
        if getattr(self, "_escolher_para_elevacao", False) and isinstance(sel, pl.RegiaoProtensaoUniforme):
            self._escolher_para_elevacao = False
            self.mostrar_elevacao(sel)
            return

        self.botoes["alterar_rpu"].setEnabled(sel is not None)
        self.botoes["apagar"].setEnabled(sel is not None)
        self.botoes["divisao_rte"].setEnabled(isinstance(sel, pl.RegiaoTransferenciaEsforcos))
        if not self.area.modo and isinstance(sel, pl.CaboLaje):   # LP.5b: cabo escolhido
            self.rodape.setText(self.area.dica_do_cabo(sel) + "  Grips movem os pontos; duplo clique altera os dados; "
                                "Delete apaga; Ctrl+Z desfaz.")
        elif not self.area.modo:
            n = len(self.area.rpus_visiveis())
            self.rodape.setText(
                f"Direção {self.area.direcao}: {n} RPU(s); {len(self.pavimento.rtes)} RTE(s). Clique escolhe; "
                "grips mudam comprimento, desvios e largura; duplo clique na RPU abre a elevação (verde = não "
                "editada, azul = editada); botão direito abre o menu; Delete apaga; Ctrl+Z desfaz." + (
                    "" if self.pavimento.protendido else "  Pavimento sem a marca de protendido."))

    def _executar_dif(self, dif) -> bool:
        """Pela janela principal (pilha de desfazer do projeto) quando há; senão por um histórico desta janela."""
        if self._executar is None:
            w = self.parent()
            while w is not None and not hasattr(w, "_executar_dominio"):
                w = w.parent()
            if w is not None:
                self._executar = w._executar_dominio
        marca = self._marca_do_modelo()
        try:
            if self._executar is not None:
                ok = self._executar(dif)
            else:
                if self._historico is None:
                    self._historico = cm.Historico(self.projeto)
                self._historico.executar(dif)
                ok = True
        except cm.ComandoRecusado as recusa:
            self.rodape.setText(f"Não foi possível: {recusa}")
            return False
        self._conservar_grelha(marca)                         # o editor só muda a protensão e os documentos dela
        if ok is not False:
            self.rodape.setText(dif.descricao)
        self.area.update()
        return ok is not False

    # --- RPU
    def dados_rpu(self) -> DialogoDadosRpu:
        d = DialogoDadosRpu(self.proxima, parent=self)
        d.accepted.connect(lambda: ([setattr(self.proxima, k, v) for k, v in d.valores().items()],
                                    self.escolher_direcao(self.proxima.direcao)))
        d.open()
        return d

    def criar_rpu(self) -> None:
        self.area.cancelar()
        self.area.modo = "rpu"
        self.area.setFocus()
        self.rodape.setText(f"Criar {self.proxima.nome}: clique os pontos da linha da RPU; Enter ou botão direito "
                            "conclui; Esc cancela.")

    def inserir_rte(self) -> None:
        self.area.cancelar()
        self.area.modo = "rte"
        self.area.setFocus()
        self.rodape.setText("Inserir RTE: clique os pontos do contorno (no mínimo 3); Enter ou botão direito conclui; "
                            "«C» e um clique numa RPU toma o contorno dela; Esc cancela.")

    def _pontos_concluidos(self, modo: str, pontos: list) -> None:
        if modo == "rpu":
            self.criar_rpu_com(pontos)
        elif modo == "rte":
            self.criar_rte_com(pontos)
        elif modo in ("mover", "copiar") and len(pontos) == 2 and \
                isinstance(self.area.selecionada, pl.RegiaoProtensaoUniforme):
            (x0, y0), (x1, y1) = pontos
            self.transladar_rpu(self.area.selecionada, x1 - x0, y1 - y0, copiar=modo == "copiar")
        elif modo == "cabo":
            self.inserir_cabo_com(pontos)
        elif modo == "linha_cotagem":
            self.inserir_linha_cotagem_com(pontos)

    # --- menu do botão direito (pedido do Eng. Rodrigo, 06/12/2026 17h11 Cuiabá)
    def acoes_do_objeto(self, obj) -> list:
        """(texto, função) do menu do botão direito; None = separador."""
        if isinstance(obj, pl.RegiaoProtensaoUniforme):
            return [("Mover", lambda: self.iniciar_translacao("mover")),
                    ("Copiar", lambda: self.iniciar_translacao("copiar")),
                    ("Apagar", self.apagar), None,
                    ("Propriedades…", lambda: self.alterar(obj)),
                    ("Abrir elevação", lambda: self.abrir_pelo_duplo_clique(obj))]
        if isinstance(obj, pl.RegiaoTransferenciaEsforcos):
            return [("Apagar", self.apagar), None, ("Divisão de esforços…", self.divisao_rte)]
        return []

    def menu_do_objeto(self, obj, pos_global) -> None:
        acoes = self.acoes_do_objeto(obj)
        if not acoes:
            return
        menu = QMenu(self)
        menu.setObjectName("menuObjetoProtendidas")
        for item in acoes:
            if item is None:
                menu.addSeparator()
            else:
                menu.addAction(item[0], item[1])
        menu.exec(pos_global)

    def iniciar_translacao(self, modo: str) -> None:
        """Mover ou copiar a RPU escolhida: ponto de base e destino (com as capturas); Esc cancela."""
        rpu = self.area.selecionada
        if not isinstance(rpu, pl.RegiaoProtensaoUniforme):
            return
        self.area.cancelar()
        self.area.selecionada = rpu
        self.area.modo = modo
        self.area.setFocus()
        verbo = "Mover" if modo == "mover" else "Copiar"
        self.rodape.setText(f"{verbo} {rpu.nome}: clique o ponto de base e depois o destino; Esc cancela.")

    def transladar_rpu(self, rpu, dx: float, dy: float, copiar: bool = False) -> bool:
        """Move a RPU (com os cabos dela, num comando só) ou cria uma cópia deslocada, com nome livre e o
        hiperestático por calcular. Sem deslocamento não faz nada."""
        if abs(dx) < 1e-9 and abs(dy) < 1e-9:
            return False
        mover = lambda pts: [(x + dx, y + dy) for x, y in pts]          # noqa: E731
        if copiar:
            import copy
            nova = copy.deepcopy(rpu)
            nova.id = pl.RegiaoProtensaoUniforme().id
            nova.nome = self._nome_livre("RPU", self.pavimento.rpus)
            nova.pontos = mover(rpu.pontos)
            nova.hiperestatico_calculado = False
            ok = self._executar_dif(cm.criar(self.edificio, nova, self.pavimento.id))
            if ok:
                self.area.selecionada = nova
                self.proxima.nome = self._nome_livre("RPU", self.pavimento.rpus)
                self._estado()
            return ok
        entradas = list(cm.alterar(self.edificio, rpu.id, pontos=mover(rpu.pontos),
                                   hiperestatico_calculado=False).alterados)
        for c in self.pavimento.cabos_laje:
            if c.rpu_id == rpu.id:
                entradas.extend(cm.alterar(self.edificio, c.id, pontos=mover(c.pontos)).alterados)
        ok = self._executar_dif(cm.Diferenca(f"Mover {rpu.nome}", self.edificio.id, alterados=tuple(entradas)))
        if ok:
            self._estado()
        return ok

    def criar_rpu_com(self, pontos: list) -> bool:
        if len(pontos) < 2:
            self.rodape.setText("A RPU precisa de pelo menos 2 pontos.")
            return False
        import copy
        nova = copy.deepcopy(self.proxima)
        nova.id = pl.RegiaoProtensaoUniforme().id
        nova.pontos = [tuple(p) for p in pontos]
        nova.nome = self.proxima.nome if self.proxima.nome not in {r.nome for r in self.pavimento.rpus} \
            else self._nome_livre("RPU", self.pavimento.rpus)
        ok = self._executar_dif(cm.criar(self.edificio, nova, self.pavimento.id))
        if ok:
            self.proxima.nome = self._nome_livre("RPU", self.pavimento.rpus)
            self.area.selecionada = nova
            self._estado()
        return ok

    def abrir_pelo_duplo_clique(self, obj) -> None:
        """Duplo clique na planta (pedido do Eng. Rodrigo, 06/12/2026): numa RPU entra direto na elevação dela, já
        calculada (a grelha resolve se precisar, com a janela de andamento); os dados da RPU ficam no «Alterar RPU».
        Numa RTE abre a divisão de esforços, como antes."""
        if isinstance(obj, pl.RegiaoProtensaoUniforme):
            self._escolher_para_elevacao = False
            self.area.selecionada = obj
            if not self.mostrar_elevacao(obj) and not self.rodape.text().startswith("Grelha do pavimento"):
                self.rodape.setText(f"{obj.nome}: elevação indisponível (a RPU precisa de dois pontos e da grelha "
                                    "do pavimento resolvida).")
            return
        self.alterar(obj)

    def alterar(self, obj) -> None:
        if isinstance(obj, pl.RegiaoProtensaoUniforme):
            d = DialogoDadosRpu(obj, f"Alterar {obj.nome}", parent=self)
            d.accepted.connect(lambda: self.alterar_rpu(obj, d.valores()))
            d.open()
        elif isinstance(obj, pl.RegiaoTransferenciaEsforcos):
            self.divisao_rte()
        elif isinstance(obj, pl.CaboLaje):                        # LP.5b: duplo clique no cabo = Alterar dados
            self.alterar_cabos([obj])

    def alterar_rpu(self, rpu, valores: dict) -> bool:
        """Grava os dados da RPU e, se a ancoragem mudou, leva junto os cabos dela que seguem a seta (regra do Eng.
        Rodrigo, 06/12/2026: a ponta ativa fica do lado da seta da RPU, salvo os cabos invertidos), num comando só."""
        valores = {k: v for k, v in valores.items() if getattr(rpu, k) != v}
        if not valores:
            return True
        if set(valores) != {"nome"}:                          # o nome não muda o hiperestático calculado
            valores["hiperestatico_calculado"] = False
        entradas = list(cm.alterar(self.edificio, rpu.id, **valores).alterados)
        nova = valores.get("ancoragem", rpu.ancoragem)
        cabos = [c for c in self.pavimento.cabos_laje if c.rpu_id == rpu.id]
        if nova != rpu.ancoragem and cabos:
            antiga = rpu.ancoragem
            depois = dataclasses.replace(rpu, **valores)
            al = None
            g = self.grelha()
            if g is not None:
                from estructo.lajes import cabos_planta as cp, detalhar_rpus as dt
                try:
                    _env, ev, c = dt.elevacao_completa(g, self.edificio, self.pavimento, depois,
                                                       self.criterios_protensao(), especiais=False)
                    al = cp.alongamentos_da_rpu(ev, depois, float(c["mu"]), float(c["k"]), float(c["ep"]))
                except Exception:          # noqa: BLE001 — sem elevação: o total do cabo vai para a ponta ativa
                    al = None
            for ident, campos in pl.cabos_seguindo_a_ancoragem(depois, antiga, cabos, al):
                entradas.extend(cm.alterar(self.edificio, ident, **campos).alterados)
        if not entradas:
            return True
        return self._executar_dif(cm.Diferenca(f"Alterar {rpu.nome}", self.edificio.id, alterados=tuple(entradas)))

    def apagar(self) -> None:
        sel = self.area.selecionada
        if sel is None:
            return
        ids = [sel.id]
        if isinstance(sel, pl.RegiaoProtensaoUniforme):           # LP.5: os cabos da RPU saem junto
            ids += [c.id for c in self.pavimento.cabos_laje if c.rpu_id == sel.id]
        if self._executar_dif(cm.apagar(self.edificio, ids)):
            self.area.selecionada = None
            self._estado()

    # --- RTE
    def criar_rte_com(self, pontos: list, divisao: dict | None = None) -> bool:
        if len(pontos) < 3:
            self.rodape.setText("A RTE precisa de pelo menos 3 pontos.")
            return False
        from estructo.geometria import poligonos as pg
        if divisao is None:          # as RPUs cujo meio cai dentro dela, em partes iguais
            dentro = [r for r in self.pavimento.rpus if len(r.pontos) >= 2
                      and pg.ponto_no_poligono(pl._ponto_medio(r.pontos), pontos) != pg.FORA]
            divisao = {r.id: round(100.0 / len(dentro), 4) for r in dentro} if dentro else {}
        rte = pl.RegiaoTransferenciaEsforcos(nome=self._nome_livre("RTE", self.pavimento.rtes),
                                             contorno=[tuple(p) for p in pontos], divisao=divisao)
        ok = self._executar_dif(cm.criar(self.edificio, rte, self.pavimento.id))
        if ok:
            self.area.selecionada = rte
            self._estado()
        return ok

    def _rte_da_rpu(self, rpu) -> None:
        self.area.cancelar()
        self.criar_rte_com(pl.contorno(rpu), {rpu.id: 100.0})

    def divisao_rte(self) -> DialogoDivisao | None:
        rte = self.area.selecionada
        if not isinstance(rte, pl.RegiaoTransferenciaEsforcos):
            return None
        d = DialogoDivisao(rte, self.pavimento.rpus, parent=self)
        d.accepted.connect(lambda: self._executar_dif(cm.alterar(self.edificio, rte.id, divisao=d.divisao(),
                                                                   angulo_projecao=float(d.angulo.value()))))
        d.open()
        return d

    # --- Cabos (LP.5): a aba «Cabos» do EAGLPRO
    def _marcar_cabos(self) -> None:
        self.botoes["ver_cabos"].setCheckable(True)
        self.botoes["ver_cabos"].setChecked(self.area.ver_cabos)

    def alternar_cabos(self) -> None:
        self.area.ver_cabos = not self.area.ver_cabos
        self._marcar_cabos()
        self.area.desenhar_cabos()

    def gerar_cabos(self, confirmar: bool = True) -> bool:
        """«Gerar todos»: regera os cabos de todas as RPUs do pavimento (`lajes.cabos_planta.gerar_todos`), num comando
        só (um Ctrl+Z volta aos cabos de antes). Pergunta antes de regerar, como o EAGLPRO («Você quer regerar todos os
        cabos?»)."""
        from estructo.lajes import cabos_planta as cp
        if not self.pavimento.rpus:
            self.rodape.setText("Gerar todos: não há RPU no pavimento.")
            return False
        if confirmar and self.pavimento.cabos_laje and QMessageBox.question(
                self, "Gerar todos", "Você quer regerar todos os cabos?") != QMessageBox.StandardButton.Yes:
            return False
        g = self.grelha()
        ger = cp.gerar_todos(g, self.edificio, self.pavimento, self.criterios_protensao())
        antigos = tuple(cm.Entrada(c.id, "CaboLaje", self.pavimento.id, i, c)
                        for i, c in enumerate(self.pavimento.cabos_laje))
        novos = tuple(cm.Entrada(c.id, "CaboLaje", self.pavimento.id, i, c) for i, c in enumerate(ger.cabos))
        if not antigos and not novos:
            self.rodape.setText("Gerar todos: nenhuma RPU com cabos (veja as mensagens).")
            self._mensagens_cabos(ger)
            return False
        ok = self._executar_dif(cm.Diferenca(f"Gerar todos os cabos ({len(ger.cabos)})", self.edificio.id,
                                             criados=novos, apagados=antigos))
        if ok:
            self.area.ver_cabos = True
            self._marcar_cabos()
            self.area.desenhar_cabos()
            self._mensagens_cabos(ger)
            self.rodape.setText(f"Gerar todos: {len(ger.cabos)} cabo(s) em {len(ger.por_rpu)} RPU(s); os cabos levam "
                                "o número da RPU. Passe o cursor sobre um cabo para ver os dados.")
        return ok

    def gerar_detalhe_cabos(self, preservar: bool | None = None, abrir_3d: bool = True) -> bool:
        """«Gerar elevação e detalhamento dos cabos» (pedido do Eng. Rodrigo, 11/12/2026): pergunta se preserva as
        edições manuais dos cabos e, num comando só (um Ctrl+Z), regera os cabos, marca a elevação de cada RPU e põe ou
        refaz a planta e a elevação dos cabos do pavimento (`protensao.gerar_cabos.do_pavimento`, a mesma do «Gerar
        detalhamento»); depois abre a armadura e os cabos em 3D («Vista espacial»)."""
        from estructo.protensao import gerar_cabos as gc
        from estructo_ui.janelas import em_segundo_plano
        if not [r for r in self.pavimento.rpus if len(r.pontos) >= 2]:
            self.rodape.setText(f"{gc.TITULO}: não há RPU no pavimento.")
            return False
        if preservar is None:
            r = QMessageBox.question(self, gc.TITULO, gc.PERGUNTA, QMessageBox.StandardButton.Yes
                                     | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                                     QMessageBox.StandardButton.Yes)
            if r == QMessageBox.StandardButton.Cancel:
                return False
            preservar = r == QMessageBox.StandardButton.Yes
        g = self.grelha()
        central = self.criterios_protensao()
        res = em_segundo_plano.executar(
            lambda: gc.do_pavimento(self.projeto, self.edificio, self.pavimento, g, central, preservar),
            "Gerando os cabos e o detalhamento…", self, titulo=gc.TITULO)
        if not res.cabos:
            self.rodape.setText(f"{gc.TITULO}: nenhuma RPU com cabos (veja as mensagens).")
            self._mensagens_cabos(res)
            return False
        if not res.diferenca.vazia and not self._executar_dif(res.diferenca):
            return False
        self.area.ver_cabos = True
        self._marcar_cabos()
        self.area.desenhar_cabos()
        self._mensagens_cabos(res)
        d = res.documentos
        partes = [f"{len(res.cabos)} cabo(s) em {len(res.por_rpu)} RPU(s)"]
        if preservar:
            partes.append(f"{res.preservados} com edição manual preservada")
        if d is not None:
            partes.append(f"detalhe: {len(d.novos)} novo(s), {len(d.refeitos)} refeito(s), {len(d.iguais)} sem mudança"
                          + (f", {len(d.desatualizados)} editado(s) mantido(s) ⚠" if d.desatualizados else ""))
        self.rodape.setText(f"{gc.TITULO}: " + "; ".join(partes) + ".")
        if abrir_3d:
            self.vista_espacial()
        return True

    def _mensagens_cabos(self, ger) -> None:
        self.mensagens.clear()
        nomes = {r.id: r.nome for r in self.pavimento.rpus}
        for ident, n in ger.por_rpu.items():
            self.mensagens.addItem(f"{nomes.get(ident, ident)}: {n} cabo(s) gerado(s)")
        for a in ger.avisos:
            self.mensagens.addItem(f"*** Aviso: {a}")

    TEXTO_ACAO_CABOS = {"alterar": "Alterar dados", "ativa": "Inserir ativa", "passiva": "Inserir passiva",
                        "inverter": "Inverter ancoragens", "ponto": "Inserir ponto", "remover_ponto": "Remover ponto",
                        "intermediaria": "Inserir intermediária", "remover_intermediaria": "Remover intermediária"}

    def comando_cabos(self, acao: str) -> None:
        """Comandos que pedem cabos (Alterar dados, Inserir ativa/passiva, Inverter ancoragens): clique nos cabos (na
        ponta que muda, para ativa/passiva), «L» linha, «W» janela; Enter ou botão direito conclui."""
        if not self.area.cabos_visiveis():
            self.rodape.setText(f"{self.TEXTO_ACAO_CABOS[acao]}: não há cabos na direção {self.area.direcao.lower()}; "
                                "use «Gerar todos».")
            return
        self.modo_planta()
        self.area.escolher_cabos(acao)
        if acao in ACOES_POR_PONTO:
            onde = {"ponto": "no lugar do ponto novo", "remover_ponto": "perto do vértice que sai",
                    "intermediaria": "no lugar da ancoragem", "remover_intermediaria": "perto da intermediária"}[acao]
            self.rodape.setText(f"{self.TEXTO_ACAO_CABOS[acao]}: clique sobre o cabo {onde} (um clique por ponto); "
                                "Enter ou botão direito conclui; Esc cancela.")
            return
        ponta = " perto da ponta que muda" if acao in ("ativa", "passiva") else ""
        self.rodape.setText(f"{self.TEXTO_ACAO_CABOS[acao]}: clique sobre os cabos{ponta}; «L» seleção por linha, «W» "
                            "por janela (dois cliques); Enter ou botão direito conclui; Esc cancela.")

    def aplicar_aos_cabos(self, acao: str, escolha: list) -> bool:
        """Aplica a ação aos cabos escolhidos [(cabo, ponto)] num comando só."""
        if acao == "alterar":
            return self.alterar_cabos([c for c, _p in escolha])
        if acao in ACOES_POR_PONTO:
            return self._editar_pontos_dos_cabos(acao, escolha)
        alteracoes = []
        for c, ponto in escolha:
            if acao == "inverter":
                alteracoes.append((c.id, pl.ancoragens_invertidas(c)))
            else:
                alteracoes.append((c.id, pl.ancoragem_na_ponta(c, pl.ponta_mais_proxima(c, ponto),
                                                               "Ativa" if acao == "ativa" else "Passiva")))
        ok = self._executar_varias(alteracoes, f"{self.TEXTO_ACAO_CABOS[acao]} ({len(alteracoes)} cabo(s))")
        self.area.desenhar_cabos()
        return ok

    def _editar_pontos_dos_cabos(self, acao: str, escolha: list) -> bool:
        """LP.5b: Inserir/Remover ponto e Inserir/Remover intermediária, um clique por ponto, vários cabos num comando
        só (um Ctrl+Z desfaz tudo)."""
        import copy
        from estructo.lajes import edicao_cabos as ec
        funcao = {"ponto": ec.com_ponto_inserido, "remover_ponto": ec.sem_ponto,
                  "intermediaria": ec.com_intermediaria, "remover_intermediaria": ec.sem_intermediaria}[acao]
        copias: dict[str, Any] = {}
        mudados: dict[str, dict] = {}
        for c, ponto in escolha:
            atual = copias.setdefault(c.id, copy.copy(c))
            campos = funcao(atual, ponto)
            for k, v in campos.items():
                setattr(atual, k, v)
            if campos:
                mudados.setdefault(c.id, {}).update(campos)
        if not mudados:
            self.rodape.setText(f"{self.TEXTO_ACAO_CABOS[acao]}: nada mudou (ponto na ponta, colado noutro ou fora do "
                                "cabo).")
            return False
        ok = self._executar_varias(list(mudados.items()), f"{self.TEXTO_ACAO_CABOS[acao]} ({len(mudados)} cabo(s))")
        self.area.desenhar_cabos()
        return ok

    # --- LP.5b: cabo avulso e desvio
    def dados_do_proximo_cabo(self) -> DialogoDadosCabos:
        """«Dados cabo» do EAGLPRO: os dados do próximo cabo avulso (a mesma janela «Dados de Cabos», Ident. RPU −1)."""
        d = self.dialogo_dados_cabos([self.proximo_cabo], titulo="Dados do próximo cabo a inserir")
        d.accepted.connect(lambda: [setattr(self.proximo_cabo, k, v) for k, v in d.valores().items()])
        d.open()
        return d

    def inserir_cabo(self) -> None:
        self.modo_planta()
        self.area.cancelar()
        self.area.modo = "cabo"
        self.area.setFocus()
        self.rodape.setText("Inserir cabo: defina o cabo por 2 ou mais pontos; Enter ou botão direito conclui; Esc "
                            "cancela. Dados do cabo em «Dados cabo».")

    def inserir_cabo_com(self, pontos: list) -> bool:
        from estructo.lajes import edicao_cabos as ec
        if len(pontos) < 2:
            self.rodape.setText("O cabo precisa de pelo menos 2 pontos.")
            return False
        numero = ec.numero_livre(self.pavimento)
        cabo = ec.cabo_avulso(pontos, self.proximo_cabo, numero)
        ok = self._executar_dif(cm.criar(self.edificio, cabo, self.pavimento.id))
        if ok:
            if cabo.direcao != self.area.direcao:
                self.area.parametros_cabos["duas_direcoes"] = True       # o cabo novo fica à vista
            self.area.selecionada = cabo
            self.area.desenhar_cabos()
            self.rodape.setText(f"{cabo.nome} inserido (avulso, direção {cabo.direcao.lower()}).")
        return ok

    def alternar_camada(self, nome: str, visivel: bool | None = None) -> None:
        """Mostra ou oculta uma camada da planta (`CAMADAS`; «cabos» e «diagramas» usam os controles que já havia)."""
        if nome == "cabos":
            if visivel is None or visivel != self.area.ver_cabos:
                self.alternar_cabos()
            return
        if nome == "diagramas":
            if visivel is None or visivel != bool(self.visualizar.get("diagramas")):
                self.alternar_diagramas()
            return
        atual = self.area.camadas.get(nome, True)
        self.area.camadas[nome] = (not atual) if visivel is None else bool(visivel)
        if nome in ("rpu", "rte") and "ver_rpus" in self.botoes:
            self.botoes["ver_rpus"].setCheckable(True)
            self.botoes["ver_rpus"].setChecked(self.area.camadas["rpu"] or self.area.camadas["rte"])
        self.area.atualizar()
        self.area.desenhar_cabos()

    def alternar_rpus(self) -> None:
        """«RPUs/RTEs»: as duas camadas juntas."""
        ver = not (self.area.camadas["rpu"] or self.area.camadas["rte"])
        self.area.camadas["rpu"] = self.area.camadas["rte"] = ver
        self.alternar_camada("rpu", ver)

    def menu_camadas(self) -> None:
        """«Camadas»: lista de marcar com tudo o que a planta mostra (pedido do Eng. Rodrigo, 06/12/2026)."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        estado = {**self.area.camadas, "cabos": self.area.ver_cabos,
                  "diagramas": bool(self.visualizar.get("diagramas"))}
        for nome, rotulo in ROTULOS_CAMADAS:
            acao = menu.addAction(rotulo)
            acao.setCheckable(True)
            acao.setChecked(bool(estado.get(nome, True)))
            acao.toggled.connect(lambda v, n=nome: self.alternar_camada(n, v))
        self._menu_camadas = menu
        menu.popup(QCursor.pos())

    def ver_cabos(self, direcao: str | None) -> None:
        """Controle de visualização dos cabos (pedido do Eng. Rodrigo, 06/12/2026): só os de uma direção, de forma
        independente, ou os das duas juntos (`direcao` None). Só muda o que se vê; nada no modelo."""
        if direcao is not None:
            self.escolher_direcao(direcao)
        self.area.parametros_cabos["duas_direcoes"] = direcao is None
        for chave, d in (("ver_cabos_principal", pl.DIRECOES[0]), ("ver_cabos_secundaria", pl.DIRECOES[1]),
                         ("ver_cabos_ambas", None)):
            if chave in self.botoes:
                self.botoes[chave].setCheckable(True)
                self.botoes[chave].setChecked(d == direcao)
        self.area.desenhar_cabos()
        n = len(self.area.cabos_visiveis())
        self.rodape.setText(f"Cabos à vista: {'2 direções' if direcao is None else direcao.lower()} ({n}).")

    def adicionar_elevacao_e_cotas(self) -> bool:
        """LP.6 (pedido do Eng. Rodrigo, 06/12/2026): marca o cabo escolhido, ou o do meio de cada RPU à vista, para a
        elevação a cada passo e as cotas entre os pontos (`CaboLaje.cotar_elevacao`), num comando só; com todos já
        marcados, desmarca."""
        cabos = self.area.cabos_visiveis()
        sel = self.area.selecionada
        alvo = [sel] if isinstance(sel, pl.CaboLaje) else cc_cotas().cabo_do_meio(cabos)
        alvo = [c for c in alvo if len(c.pontos) >= 2]
        if not alvo:
            self.rodape.setText("Adicionar elevação e cotas: não há cabos à vista; use «Gerar todos».")
            return False
        marcar = not all(c.cotar_elevacao for c in alvo)
        ok = self._executar_varias([(c.id, {"cotar_elevacao": marcar}) for c in alvo if c.cotar_elevacao != marcar],
                                   f"{'Adicionar' if marcar else 'Tirar'} elevação e cotas ({len(alvo)} cabo(s))")
        self.area.desenhar_cabos()
        sem = [c.nome for c in alvo if not c.alturas]
        msg = f"Elevação e cotas {'adicionadas' if marcar else 'retiradas'} em {len(alvo)} cabo(s)."
        if marcar and sem:
            msg += f" Sem perfil (avulso ou sem «Gerar todos»): {', '.join(sem[:4])}."
        self.rodape.setText(msg)
        return ok

    # --- LP.8: «Vista espacial» (os cabos na janela 3D única) --------------------------------------------------------
    def vista_espacial(self):
        """Cabos › Vista espacial (LP.8): abre direto, sem janela de opções (Eng. Rodrigo, 07/12/2026: o 3D gira para
        qualquer lado e a geometria é sempre a real), os cabos das duas direções do pavimento na janela 3D única
        (estilo Trimble, contexto «armaduras»): cordoalhas com a capa, ancoragens ativa e passiva do VigaCalc, a ponta
        de 90 cm para o macaco e o concreto da 1ª ocorrência do pavimento, com a verificação de colisões (cruzamentos
        dos cabos das duas direções, cobrimento e fora do concreto). LP.8b: com a passiva gravada do pavimento
        (positivos, negativos, barras sobre o pilar e punção) e o choque de cada cabo com ela (`lajes.colisao_passiva`),
        no rodapé o pior com a correção proposta."""
        from estructo import criterios as cr
        from estructo.bim.dxf_3d import nomes_dos_elementos
        from estructo.colisao import cena as cn
        from estructo.colisao import colocacao as co
        from estructo.colisao import propostas as pr
        from estructo.lajes import cabos_3d as c3
        from estructo_ui.janelas import em_segundo_plano
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if not [c for c in self.pavimento.cabos_laje if c.alturas]:
            self.rodape.setText("Vista espacial: gere os cabos primeiro (Cabos › Gerar todos).")
            return None
        try:
            ponta = float(cr.valor_efetivo("protensao_ponta_protensao", getattr(self.projeto, "criterios", ()) or (),
                                           getattr(self.edificio, "norma", "")).valor)        # m (0,90)
        except Exception:                             # noqa: BLE001 — sem critério: os 90 cm do escritório
            ponta = c3.PONTA_ATIVA
        ed, pav = self.edificio, self.pavimento

        from estructo.lajes import colisao_passiva as cpa

        def montar():
            res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA, ponta=ponta)
            cob = c3.cobrimento_dos_cabos(ed)
            barras, hosp, contatos, pecas = co.barras_cabos_laje(res, nomes_dos_elementos(ed), cob)
            # LP.8b: a passiva gravada do pavimento (positivos, negativos, barras sobre o pilar, punção), só no choque
            # com os cabos (o foco da sessão): a dela entre si é verificada no detalhe da laje
            pas = cpa.passiva_do_pavimento(ed, pav, res.concreto)
            choques = cpa.colisoes(barras, pas.barras, res.concreto, cob, {c.id: c for c in res.cordoalhas})
            todas = barras + pas.barras
            sessao = pr.SessaoColisao(todas, hosp, tuple(contatos | pas.contatos),
                                      foco=frozenset(b.id for b in barras))
            cn.solidos(sessao.barras, sessao.hospedeiros)
            return res, barras, todas, hosp, contatos | pas.contatos, pecas, sessao, pas, choques
        res, cabos, barras, hosp, contatos, pecas, sessao, pas, choques = em_segundo_plano.executar(
            montar, "Montando os cabos e a passiva em 3D e verificando colisões…", self, titulo="Vista espacial")
        if not cabos:
            self.rodape.setText("Vista espacial: nenhum cabo com perfil. "
                                + " ".join(res.avisos[:3]))
            return None
        j = JanelaArmaduras3D(barras, hosp, titulo=f"Cabos de {pav.nome}", parent=self, contatos=contatos, pecas=pecas,
                              sessao=sessao)
        j.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        j.show()
        j.vista.orientar(VISTA_ESPACIAL)
        self.janela_vista_espacial = j
        self.ponta_vista_espacial = ponta
        self.colisoes_passiva = choques
        todos_avisos = res.avisos + pas.avisos
        avisos = f" Avisos: {' '.join(todos_avisos[:3])}" if todos_avisos else ""
        if not pas.documentos:
            passiva = " Sem a passiva detalhada das lajes (Detalhamento): colisão com ela não verificada."
        else:
            grupos = cpa.agrupar(choques)
            passiva = (f" Passiva: {len(pas.barras)} barras; {len(choques)} choques cabo × passiva em {len(grupos)} "
                       f"pares cabo × posição (pior: {cpa.resumo(grupos[0][2])})" if grupos else
                       f" Passiva: {len(pas.barras)} barras, sem choque com os cabos.")
        self.rodape.setText(f"Vista espacial: {len(cabos)} cordoalhas de {len({c.cabo_id for c in res.cordoalhas})} "
                            f"cabos, {len(res.ancoragens)} ancoragens.{passiva}{avisos}")
        return j

    def inserir_linha_cotagem(self) -> None:
        """«Linhas adicionais» do EAGLPRO (LP.6): «Linha de cotagem, ponto 1», ponto 2; conclui sozinha no 2º ponto."""
        self.modo_planta()
        self.area.cancelar()
        self.area.modo = "linha_cotagem"
        self.area.setFocus()
        self.rodape.setText("Linhas adicionais: linha de cotagem, ponto 1 e ponto 2; Esc cancela. Cada cabo cortado "
                            "mostra a altura do eixo acima do fundo da laje.")

    def inserir_linha_cotagem_com(self, pontos: list) -> bool:
        if len(pontos) < 2 or pontos[0] == pontos[-1]:
            self.rodape.setText("A linha de cotagem precisa de 2 pontos diferentes.")
            return False
        linhas = self.pavimento.linhas_cotagem_cabos
        nome = self._nome_livre("Linha", linhas)
        linha = pl.LinhaCotagemCabos(nome=nome, pontos=[tuple(p) for p in pontos[:2]])
        ok = self._executar_dif(cm.criar(self.edificio, linha, self.pavimento.id))
        if ok:
            self.area.parametros_cabos["cotas_linhas"] = True
            self.area.selecionada = linha
            self.area.desenhar_cabos()
            n = len([c for c in cc_cotas().cotas_das_linhas(self.area.cabos_visiveis(), [linha])])
            self.rodape.setText(f"{nome}: {n} cabo(s) cotado(s).")
        return ok

    def desviar_cabos(self) -> bool:
        """«Desviar em furos e pilares» (LP.5b): desvia os cabos mostrados que passam por furos e pilares
        (`lajes.cabos_planta.desvio_dos_cabos`, NBR 6118 20.3.2.4 a 20.3.2.6), num comando só."""
        from estructo.lajes import cabos_planta as cp
        cabos = self.area.cabos_visiveis()
        if not cabos:
            self.rodape.setText("Desviar: não há cabos à vista; use «Gerar todos».")
            return False
        d = cp.desvio_dos_cabos(cabos, self.edificio, self.pavimento, self.criterios_protensao())
        self.mensagens.clear()
        for a in d.avisos:
            self.mensagens.addItem(f"*** Aviso: {a}")
        if not d.campos:
            self.rodape.setText("Desviar: nenhum cabo passa por furo ou pilar (fora os que ficam por dentro do pilar, "
                                "20.3.2.6).")
            return False
        ok = self._executar_varias(list(d.campos.items()), f"Desviar {len(d.campos)} cabo(s) em furos e pilares")
        self.area.desenhar_cabos()
        self.rodape.setText(f"Desviar: {len(d.campos)} cabo(s) desviado(s) (corda 1/10 em parábola, NBR 6118 "
                            "20.3.2.5).")
        return ok

    def dialogo_dados_cabos(self, cabos: list, titulo: str = "") -> DialogoDadosCabos:
        from estructo import unidades as un
        uf = un.unidade_de_apresentacao("forca")
        rpu = next((r for r in self.pavimento.rpus if r.id == cabos[0].rpu_id), None)
        return DialogoDadosCabos(cabos, rpu.nome if rpu else "", uf,
                                 lambda v: un.de_interna(v, "forca", uf), lambda v: un.para_interna(v, "forca", uf),
                                 parent=self, titulo=titulo)

    def alterar_cabos(self, cabos: list) -> bool:
        d = self.dialogo_dados_cabos(cabos)
        self._dialogo_cabos = d                                   # para os testes
        if d.exec() != QDialog.DialogCode.Accepted:
            return False
        v = d.valores()
        ok = self._executar_varias([(c.id, v) for c in cabos], f"Alterar dados de {len(cabos)} cabo(s)")
        self.area.desenhar_cabos()
        return ok

    def parametros_de_cabos(self) -> DialogoParametrosCabos:
        d = DialogoParametrosCabos(self.area.parametros_cabos, self)
        d.accepted.connect(lambda: (self.area.parametros_cabos.update(d.valores()), self.area.desenhar_cabos()))
        d.open()
        return d

    # --- consistência, desfazer
    def consistencia(self, mostrar_vazio: bool = True) -> list:
        problemas = pl.consistencia(self.pavimento, self.edificio)
        self.mensagens.clear()
        erros = sum(1 for g, _, _ in problemas if g == "erro")
        avisos = len(problemas) - erros
        for g, _i, m in problemas:
            self.mensagens.addItem(f"{'ERRO' if g == 'erro' else 'Aviso'}: {m}")
        if mostrar_vazio or problemas:
            self.rodape.setText(f"Consistência: {avisos:03d} aviso(s) / {erros:03d} erro(s)")
        return problemas

    def cancelar(self) -> None:
        self._escolher_para_elevacao = False
        self.area.cancelar()
        self._estado()

    def _mover_no_historico(self, desfazendo: bool) -> None:
        """Desfaz ou refaz a última ação do pavimento deste editor, qualquer que seja o da janela principal."""
        h, marca, recusa = self._historico, self._marca_do_modelo(), ""
        if h is not None:
            if h.pode_desfazer if desfazendo else h.pode_refazer:
                h.desfazer() if desfazendo else h.refazer()
        else:
            w = self.parent()
            if w is not None and hasattr(w, "_mover_no_modelo"):
                feito = w._mover_no_modelo(desfazendo, (self.edificio.id, self.pavimento.id))
                aviso = "" if feito else w.statusBar().currentMessage()
                recusa = aviso if aviso.startswith(("Desfazer:", "Refazer:")) else ""
        h = self._historico_do_modelo()
        feitas = (h.refazer_pilha if desfazendo else h.desfazer_pilha) if h is not None else []
        if feitas and all(e.tipo in TIPOS_DA_PROTENSAO
                          for e in (*feitas[-1].criados, *feitas[-1].alterados, *feitas[-1].apagados)):
            self._conservar_grelha(marca)
        self.area.selecionada = None
        self._estado()
        self.area.update()
        self._refazer_elevacao()
        if recusa:
            self.rodape.setText(recusa)

    def desfazer(self) -> None:
        self._mover_no_historico(True)

    def refazer(self) -> None:
        self._mover_no_historico(False)

    def _refazer_elevacao(self) -> None:
        """Depois de desfazer/refazer, a elevação aberta mostra o perfil gravado na RPU."""
        if self.pilha.currentWidget() is self.elevacao and self.rpu_elevacao in self.pavimento.rpus:
            self.mostrar_elevacao(self.rpu_elevacao)


def cc_cotas():
    from estructo.lajes import cotas_cabos
    return cotas_cabos


def _angulo_legivel(angulo: float) -> float:
    """Ângulo de texto lido da esquerda para a direita ou de baixo para cima, (−90°, 90°]."""
    from estructo.aplicacoes.cabos_laje_desenho import _legivel
    return _legivel(angulo)


# LP.6: camadas da planta do editor (botão «Camadas»)
CAMADAS = ("rpu", "rte", "numeros", "elevacoes", "cotas", "cruzamentos", "linhas")
ROTULOS_CAMADAS = (("rpu", "RPU"), ("rte", "RTE"), ("cabos", "Cabos"), ("numeros", "Número dos cabos"),
                   ("elevacoes", "Elevações dos cabos"), ("cotas", "Cotas entre pontos"),
                   ("cruzamentos", "Cotas nos cruzamentos"), ("linhas", "Linhas adicionais"),
                   ("diagramas", "Diagramas"))


from estructo.aplicacoes.cabos_laje_desenho import MARGEM_RETA_MM  # noqa: E402 — a mesma folga da prancha
