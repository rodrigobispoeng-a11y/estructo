"""Gera as figuras do manual (`estructo_ui/manual/figuras/`), fora da tela, a partir do sobrado do capítulo 3.

Uso: python tools/manual/figuras.py            (todas)
     python tools/manual/figuras.py pilar_     (só as que começam assim)

As telas saem em 1,5 pixel por ponto (`conteudo.ESCALA_DAS_FIGURAS`) e com a paleta reduzida, para o pacote ficar leve.
Precisa do Pillow (só aqui; o programa não usa)."""
from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["QT_SCALE_FACTOR"] = "1.5"
os.environ["ESTRUCTO_MEMORIA_GLOBAL"] = ""
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from PySide6.QtCore import QBuffer, QPoint, QRect, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QWidget  # noqa: E402

DESTINO = RAIZ / "estructo_ui" / "manual" / "figuras"
CORES_DA_PALETA = 96


class Estudio:
    """Fotografa janelas e recortes, com números de chamada quando pedidos."""

    def __init__(self, app, so: str = "") -> None:
        self.app, self.so = app, so
        self.feitas: list[str] = []

    def quer(self, *prefixos: str) -> bool:
        """Alguma figura desses grupos foi pedida?"""
        return any(p.startswith(self.so) or self.so.startswith(p) for p in prefixos)

    def isometrica(self, tela: QWidget) -> None:
        """O 3D da tela em perspectiva, com o edifício inteiro à vista."""
        from estructo_ui.vista3d.widget import Vista3D
        for v3 in tela.findChildren(Vista3D):
            if v3.isVisibleTo(tela):
                v3.vista_padrao("iso")
                v3.enquadrar()
        self.assentar()

    def assentar(self, n: int = 4) -> None:
        for _ in range(n):
            self.app.processEvents()

    def foto(self, tela: QWidget):
        """A janela com o quadro do 3D (que o `grab` não pega) colado no lugar."""
        from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
        from estructo_ui.vista3d.widget import Vista3D
        self.assentar()
        imagem = tela.grab()
        e = imagem.devicePixelRatio()
        for v3 in tela.findChildren(Vista3D):
            if v3.na_tela or not v3.isVisibleTo(tela):
                continue
            quadro = Vista3DBloco.imagem(type("J", (), {"janela": v3.janela})(), round(v3.width() * e), round(v3.height() * e))
            quadro.setDevicePixelRatio(e)
            p = QPainter(imagem)
            p.drawImage(v3.mapTo(tela, QPoint(0, 0)), quadro)
            for filho in v3.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
                if filho.isVisible() and filho.objectName().startswith("barra"):
                    p.drawPixmap(filho.mapTo(tela, QPoint(0, 0)), filho.grab())
            p.end()
        return imagem

    def gravar(self, nome: str, imagem, recorte: QRect | None = None, marcas=()) -> None:
        """`marcas`: [(texto, ponto)] na unidade da janela inteira; `recorte` também."""
        if not nome.startswith(self.so):
            return
        if marcas:
            p = QPainter(imagem)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            fonte = QFont(p.font())
            fonte.setPixelSize(14)
            fonte.setBold(True)
            p.setFont(fonte)
            for texto, ponto in marcas:
                r = QRect(ponto.x() - 12, ponto.y() - 12, 24, 24)
                p.setPen(QPen(QColor("#FFFFFF"), 2))
                p.setBrush(QColor("#C62828"))
                p.drawEllipse(r)
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(texto))
            p.end()
        if recorte is not None:
            e = imagem.devicePixelRatio()
            imagem = imagem.copy(QRect(*(round(v * e) for v in (recorte.x(), recorte.y(), recorte.width(), recorte.height()))))
        from PIL import Image
        memoria = QBuffer()
        memoria.open(QBuffer.OpenModeFlag.WriteOnly)
        imagem.save(memoria, "PNG")
        reduzida = Image.open(io.BytesIO(bytes(memoria.data()))).convert("RGB")
        reduzida = reduzida.quantize(CORES_DA_PALETA, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        DESTINO.mkdir(parents=True, exist_ok=True)
        reduzida.save(DESTINO / f"{nome}.png", optimize=True)
        self.feitas.append(nome)
        print(f"{nome}.png {reduzida.width}×{reduzida.height} {(DESTINO / f'{nome}.png').stat().st_size // 1024} KB", flush=True)

    def dialogo(self, nome: str, abrir, antes=None, tamanho=None) -> None:
        """Fotografa a janela que `abrir()` mostra (com `exec` ou `open`) e a fecha sem aplicar."""
        vistos = []

        def fotografar(d) -> int:
            if d not in vistos:
                vistos.append(d)
                d.show()
                if tamanho:
                    d.setWindowState(Qt.WindowState.WindowNoState)      # o editor abre maximizado
                    d.resize(*tamanho)
                if antes is not None:
                    self.assentar(1)
                    antes(d)
                self.gravar(nome, self.foto(d))
                d.close()
            return 0
        exec_, open_ = QDialog.exec, QDialog.open
        QDialog.exec = lambda d, *_a: fotografar(d)
        QDialog.open = lambda d, *_a: fotografar(d)
        try:
            d = abrir()
            if not vistos and isinstance(d, QDialog):
                fotografar(d)
        finally:
            QDialog.exec, QDialog.open = exec_, open_
        if not vistos:
            raise RuntimeError(f"{nome}: nenhuma janela abriu")
        self.assentar(1)

    def solta(self, nome: str, j, comando: str, tamanho, espera: int = 2500, antes=None) -> None:
        """Fotografa a janela que o comando deixa aberta (sem `exec`), depois da `espera` do desenho (ms)."""
        from PySide6.QtTest import QTest
        if not self.quer(nome):
            return
        antigas = list(self.app.topLevelWidgets())
        j.registro.executar(comando)
        d = next(w for w in self.app.topLevelWidgets() if w.isVisible() and w.width() > 200 and not any(w is a for a in antigas))
        d.resize(*tamanho)
        QTest.qWait(espera)
        if antes is not None:
            antes(d)
            QTest.qWait(300)
        self.isometrica(d)
        self.gravar(nome, self.foto(d))
        d.close()


def area(tela: QWidget, *widgets: QWidget, folga: int = 0) -> QRect:
    r = QRect()
    for w in widgets:
        r = r.united(QRect(w.mapTo(tela, QPoint(0, 0)), w.size()))
    return r.adjusted(-folga, -folga, folga, folga).intersected(tela.rect())


def ponto(tela: QWidget, w: QWidget, fx: float = 0.5, fy: float = 0.5) -> QPoint:
    return w.mapTo(tela, QPoint(round(w.width() * fx), round(w.height() * fy)))


def figuras_do_exemplo(f: Estudio, j) -> None:
    from tools.manual.exemplo import Sobrado

    def planta_atual():
        return j.abas_centrais.currentWidget().plantas["Planta"]

    def olhar(nome: str) -> None:
        f.assentar()
        if nome == "pilares":
            j.resize(1620, 800)
            planta_atual().enquadrar()
        f.isometrica(j)
        vistas = j.findChild(QWidget, "vistas")
        pl = planta_atual()
        if nome == "pilares":
            f.gravar("pilar_lancando", f.foto(j), area(j, j.findChild(QWidget, "linhaContexto"), pl))
            barra = j.findChild(QWidget, "linhaContexto")
            f.gravar("pilar_barra", f.foto(j), area(j, barra).adjusted(64, 0, -60, 0))
            j.resize(1380, 800)
            f.assentar()
            planta_atual().enquadrar()
        elif nome == "vigas":
            f.gravar("viga_lancadas", f.foto(j), area(j, pl))
        elif nome == "laje_vazio":
            f.gravar("laje_vazio", f.foto(j), area(j, pl))
        elif nome == "lajes":
            f.gravar("exemplo_superior", f.foto(j), area(j, vistas))
        elif nome == "fundacao":
            s.planta("Fundação").enquadrar()
            f.isometrica(j)
            f.gravar("exemplo_fundacao", f.foto(j), area(j, vistas))

    s = Sobrado(j, olhar)
    s.montar()
    return s


def tela_numerada(f: Estudio, j, s) -> None:
    pl = s.planta("Superior")
    pl.enquadrar()
    f.assentar()
    o = lambda nome: j.findChild(QWidget, nome)  # noqa: E731
    f.isometrica(j)
    marcas = [(1, ponto(j, o("barraTitulo"), 0.45)), (2, ponto(j, o("barraEtapas"), 0.93)), (3, ponto(j, o("ribbon"), 0.97, 0.6)),
              (4, ponto(j, o("linhaContexto"), 0.72)), (5, ponto(j, o("faixaPainelProjeto"), 0.5, 0.3)),
              (6, ponto(j, o("plantaCanvas"), 0.12, 0.12)), (7, ponto(j, o("vista3d"), 0.85, 0.12)),
              (8, ponto(j, o("painelPropriedades"), 0.5, 0.75)), (9, ponto(j, o("rodapePlanta"), 0.96)),
              (10, ponto(j, o("barraComando"), 0.45))]
    f.gravar("tela_partes", f.foto(j), None, marcas)
    from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
    v3 = next(w for w in j.findChildren(QWidget, "vista3d") if w.isVisibleTo(j))
    v3.definir_modo("edificio")
    v3.enquadrar()
    f.gravar("exemplo_3d", Vista3DBloco.imagem(type("J", (), {"janela": v3.janela})(), 1100, 760))
    v3.definir_modo("vizinhos")
    f.gravar("tela_planta_barra", f.foto(j), area(j, o("rodapePlanta")))
    f.gravar("tela_ribbon", f.foto(j), area(j, o("barraTitulo"), o("barraEtapas"), o("ribbon"), o("linhaContexto")))
    f.gravar("tela_comando", f.foto(j), QRect(0, j.height() - 30, j.width(), 30))


def selecionar(j, s, pav: str, lista: str, indices, f: Estudio):
    pl = s.planta(pav)
    pl.enquadrar()
    origem = s.edificio.pilares if lista == "pilares" else getattr(s.pavimento(pav), lista)
    f.isometrica(j)
    pl.caixaSelecionou.emit([origem[i].id for i in indices], False)
    f.assentar()
    return pl


def principais(f: Estudio, j, s) -> None:
    from estructo_ui.janelas.projeto import AssistenteNovoProjeto
    r = j.registro
    tela_numerada(f, j, s)

    def assistente():
        a = AssistenteNovoProjeto(j)
        a.obra.setText("Sobrado exemplo")
        a.cliente.setText("Cliente exemplo")
        a.edificio.setText("Sobrado")
        return a
    f.dialogo("projeto_novo", assistente)
    for aba, nome in ((0, "projeto_gerais"), (1, "projeto_modelo"), (2, "projeto_pavimentos"), (4, "projeto_cobrimentos")):
        f.dialogo(nome, lambda: r.executar("projeto.edificio"), lambda d, k=aba: d.abas.setCurrentIndex(k), (1120, 540))
    f.dialogo("projeto_criterios", lambda: r.executar("projeto.criterios"), tamanho=(1120, 640))
    f.dialogo("tela_ajuda", lambda: j.abrir_ajuda_comandos("modelagem.copiar_planta"))
    s.planta("Superior")
    f.dialogo("planta_copiar", lambda: r.executar("modelagem.copiar_planta"), tamanho=(520, 470))
    f.dialogo("planta_capturas", j.configurar_capturas)
    f.dialogo("exemplo_processar", lambda: r.executar("analise.processar"))
    f.dialogo("laje_escada", lambda: r.executar("lajes.escada"))
    f.dialogo("laje_rampa", lambda: r.executar("lajes.rampa"))
    f.dialogo("exemplo_sapata", sapata_do_exemplo(j))
    for nome, lista, indices in (("pilar_propriedades", "pilares", [1]), ("viga_propriedades", "vigas", [0]),
                                 ("laje_propriedades", "lajes", [0])):
        selecionar(j, s, "Superior", lista, indices, f)
        alvo = j.findChild(QWidget, "painelPropriedades")
        f.gravar(nome, f.foto(j), area(j, j.findChild(QWidget, "vistas"), alvo))
        if lista == "pilares":
            f.dialogo("pilar_nasce_morre", lambda: r.executar("pilares.nascer_morrer"))
            selecionar(j, s, "Superior", lista, indices, f)
            f.dialogo("pilar_secoes_planta", lambda: r.executar("pilares.secoes_por_planta"))
        else:
            f.dialogo("laje_cargas" if lista == "lajes" else "viga_cargas", lambda: r.executar("lajes.carregamentos"))
    s.planta("Superior").caixaSelecionou.emit([], False)
    processado(f, j, s)


def sapata_do_exemplo(j):
    from estructo_ui.sapatas.lancamento import DialogoSapata
    from tools.manual.exemplo import SAPATA
    return lambda: DialogoSapata({"tipo": "Isolada", "modo": "aba", **SAPATA}, j)


def processado(f: Estudio, j, s) -> None:
    if not any(n.startswith(f.so) for n in ("exemplo_relatorio",)):
        return
    r = s.processar_na_tela()
    jr = j.mostrar_relatorio_global(s.edificio, r)
    jr.resize(1180, 660)
    f.gravar("exemplo_relatorio", f.foto(jr))
    jr.close()
    print(f"total na fundação: {s.total_de_cargas(r) / 9.80665:.2f} tf")


def afastar(f: Estudio, pl, fator: float) -> None:
    """A planta inteira com uma margem em volta, para as cotas e o título aparecerem."""
    pl.enquadrar()
    f.assentar()
    pl.canvas.scale(fator, fator)
    f.assentar()


def vistas_lado_a_lado(f: Estudio, j, nome: str, pl) -> None:
    pl.enquadrar()
    f.isometrica(j)
    f.gravar(nome, f.foto(j), area(j, j.findChild(QWidget, "vistas")))


def fundacoes(f: Estudio, j) -> None:
    """Capítulo 9: cada exemplo parte do sobrado do capítulo 3."""
    if not f.quer("fund_"):
        return
    from estructo_ui.blocos.lancamento import DialogoBloco
    from estructo_ui.janelas.estacas_radier import JanelaEstacasRadier
    from estructo_ui.sapatas.lancamento import DialogoCorrida, DialogoSapata
    from estructo_ui.tubuloes.lancamento import DialogoTubulao
    from tools.manual import exemplo as ex
    s = ex.Sobrado(j).montar().com_bloco()
    f.dialogo("fund_bloco", lambda: DialogoBloco(None, {k: v for k, v in ex.BLOCO.items()}, j))
    vistas_lado_a_lado(f, j, "fund_bloco_planta", s.planta("Fundação"))
    s = ex.Sobrado(j).montar().com_divisa()
    d = ex.DIVISA
    f.dialogo("fund_divisa", lambda: DialogoSapata({"tipo": "Divisa", "lado_divisa": d["lado"], "modo": d["modo"], "b": d["b"],
                                                    "l": d["l"], "altura": d["h1"], "altura_borda": d["h0"]}, j))
    vistas_lado_a_lado(f, j, "fund_alavanca", s.planta("Fundação"))
    f.dialogo("fund_corrida", lambda: DialogoCorrida(None, j))
    f.dialogo("fund_tubulao", lambda: DialogoTubulao(None, j))
    s = ex.Sobrado(j).montar().com_radier()
    vistas_lado_a_lado(f, j, "fund_radier", s.planta("Fundação"))

    def malha(janela):
        janela.nx.setValue(3)
        janela.ny.setValue(2)
        janela.distribuir()
    radier = s.pavimento("Fundação").lajes[0]
    f.dialogo("fund_estacas_radier", lambda: JanelaEstacasRadier(s.edificio, radier, 12.0, j), malha, (1040, 430))


def anotar(j, s, pl) -> None:
    """As anotações da figura do capítulo 10, pelos comandos."""
    from estructo_ui.desenho2d import texto_na_tela
    original = texto_na_tela.digitar
    j.perguntar_inclinacao = lambda *_a: ("", 1.0)
    j.perguntar_revisao = lambda *_a: "1"
    j.perguntar_titulo = lambda *_a: ("PLANTA DE FÔRMAS DO PAVIMENTO {PAVIMENTO}", False)
    try:
        for comando, texto, pontos in (
                ("desenho.tag_inteligente", "", ((5.0, 0.0), (5.9, 1.1))), ("desenho.tag_inteligente", "", ((7.5, 0.0), (8.4, 1.1))),
                ("desenho.nivel", "", ((1.2, 3.6),)), ("desenho.inclinacao", "", ((1.2, 1.2), (2.4, 1.2))),
                ("desenho.nota", "Concreto C30\nCobrimento 3 cm", ((6.6, 3.2),)), ("desenho.nuvem", "", ((3.1, 3.3), (4.5, 4.4))),
                ("desenho.titulo_planta", "", ((0.0, 7.6),))):
            texto_na_tela.digitar = lambda *_a, t=texto, **_k: t
            j.registro.executar(comando)
            for p in pontos:
                pl.ponto_escolhido(p)
            pl.cancelar()
    finally:
        texto_na_tela.digitar = original
        for nome in ("perguntar_inclinacao", "perguntar_revisao", "perguntar_titulo"):
            delattr(j, nome)


def desenho(f: Estudio, j) -> None:
    """Capítulo 10."""
    if not f.quer("des_"):
        return
    from estructo_ui.janelas.eixos_pilares import JanelaEixosPelosPilares
    from tools.manual.exemplo import Sobrado
    s = Sobrado(j).montar()
    r = j.registro
    pl = s.planta("Superior")
    f.dialogo("des_hachura", lambda: j.perguntar_hachura())
    f.dialogo("des_estilos", lambda: r.executar("desenho.estilos_anotacao"))
    f.dialogo("des_estilo_cota", lambda: r.executar("desenho.estilo_cota"))
    f.dialogo("des_eixos_pilares", lambda: r.executar("desenho.eixos_pilares"))
    exec_ = JanelaEixosPelosPilares.exec
    JanelaEixosPelosPilares.exec = lambda _d: 1
    r.executar("desenho.eixos_pilares")
    JanelaEixosPelosPilares.exec = exec_
    afastar(f, pl, 0.82)
    f.gravar("des_eixos", f.foto(j), area(j, pl))
    anotar(j, s, pl)
    afastar(f, pl, 0.72)
    f.gravar("des_anotacoes", f.foto(j), area(j, pl))
    v = s.pavimento("Superior").vigas[0]
    from estructo.modelo.elementos import FuroViga
    from estructo_ui.janelas.furo_viga import JanelaFuroViga
    f.dialogo("des_furo_viga", lambda: JanelaFuroViga(FuroViga("F1", largura=0.20, altura=0.10, distancia=0.15, posicao=2.5), v, j))


def vistas(f: Estudio, j) -> None:
    """Capítulo 11."""
    if not f.quer("vis_"):
        return
    from tools.manual.exemplo import Sobrado
    s = Sobrado(j).montar()
    r = j.registro
    pl = s.planta("Superior")
    pl.enquadrar()
    from PySide6.QtTest import QTest
    QTest.qWait(700)                     # a vista recém-aberta ainda monta a barra e a cena
    j.resize(1400, 800)
    f.assentar()
    f.isometrica(j)
    v3 = next(w for w in j.findChildren(QWidget, "vista3d") if w.isVisibleTo(j))
    v3._posicionar_barra_flutuante()
    botoes = sorted((b for b in v3.barra_flutuante.findChildren(QWidget) if b.objectName().startswith("flutuante_") and b.isVisibleTo(v3)),
                    key=lambda b: b.mapTo(v3, QPoint(0, 0)).x())
    marcas = [(n, ponto(j, b, 0.5, -0.75)) for n, b in enumerate(botoes, 1)]
    f.gravar("vis_barra", f.foto(j), area(j, v3), marcas)
    v3.definir_modo("edificio")
    v3.vista_padrao("iso")
    v3.enquadrar()
    v3.renderer.ren.GetActiveCamera().Zoom(1.6)
    quadros = []
    vigas = frozenset(v.id for v in s.pavimento("Superior").vigas)
    for chave, rotulo in (("opaco", "Faces opacas"), ("transparente", "Transparente"), ("raio_x", "Raio X"), ("wireframe", "Wireframe")):
        v3.cena.selecionar(vigas if chave == "raio_x" else frozenset())
        v3.definir_exibicao(chave)
        quadros.append((rotulo, quadro(v3)))
    v3.cena.selecionar(frozenset())
    v3.definir_exibicao("opaco")
    f.gravar("vis_estilos", mosaico(quadros))
    quadros = []
    v3.definir_plano_corte(True, "Y")
    quadros.append(("Plano de corte em Y", quadro(v3)))
    v3.definir_plano_corte(False, "Y")
    v3.cena.selecionar(frozenset({*vigas, *(p.id for p in s.edificio.pilares)}))
    v3.isolar_selecao()
    v3.cena.selecionar(frozenset())
    quadros.append(("Pilares e vigas do Superior isolados", quadro(v3)))
    f.gravar("vis_corte", mosaico(quadros))
    f.dialogo("vis_visibilidade", lambda: r.executar("ver.visibilidade"))
    f.dialogo("vis_modelos", lambda: r.executar("ver.parametros"))
    r.executar("ver.plotagem")
    pl.enquadrar()
    f.assentar()
    f.gravar("vis_formas", f.foto(j), area(j, pl))
    r.executar("ver.plotagem")
    pl.caixaSelecionou.emit([s.pavimento("Superior").lajes[0].id, s.edificio.pilares[0].id], False)
    f.dialogo("vis_area", lambda: r.executar("ver.area"), tamanho=(560, 300))


def cargas(f: Estudio, j) -> None:
    """Capítulo 12."""
    if not f.quer("car_"):
        return
    from PySide6.QtTest import QTest
    from estructo_ui.janelas.edificio import JanelaEdificio
    from tools.manual import exemplo as ex
    s = ex.Sobrado(j).montar()
    r = j.registro
    esperar = lambda _d: QTest.qWait(2500)  # noqa: E731
    f.dialogo("car_somatorio", lambda: r.executar("cargas.ler"), antes=esperar, tamanho=(900, 660))

    def janela(nome: str, comando: str, pontos, preencher, tamanho=None, enter: bool = False) -> None:
        pl = j.abas_centrais.currentWidget().plantas["Planta"]

        def abrir() -> None:
            r.executar(comando)
            for p in pontos:
                pl.ponto_escolhido(p)
            if enter:
                QTest.keyClick(pl.canvas, Qt.Key.Key_Return)
        f.dialogo(nome, abrir, antes=preencher, tamanho=tamanho)
        pl.cancelar()

    def parede(d) -> None:
        d.tipo.setCurrentIndex(d.tipo.findData(ex.ALVENARIA["tipo"]))
        d.altura.setText(ex.ALVENARIA["altura"])

    def empuxo(d) -> None:
        for chave, valor in ex.EMPUXO.items():
            d.campos[chave].setText(valor)
    s.planta("Superior")
    janela("car_parede", "cargas.parede_laje", ex.PAREDE, parede, enter=True)
    janela("car_pontual", "modelagem.carga_pontual", [(2.5, 0.0)], lambda d: d.campos[2][0].setText("1,500"))
    janela("car_empuxo", "cargas.empuxo", [(0.0, 5.0), (10.0, 5.0)], empuxo, tamanho=(1000, 640))
    janela("car_impacto", "cargas.impacto", [(0.0, 0.0)], lambda d: None)
    s.com_cargas()
    janela("car_reservatorio", "cargas.reservatorio", [(7.5, 2.5)], lambda d: None)
    pl = s.planta("Superior")
    pl.enquadrar()
    f.assentar()
    f.gravar("car_planta", f.foto(j), area(j, pl))
    f.dialogo("car_casos", lambda: r.executar("cargas.casos"), antes=lambda d: d.botao_adicionar.click(), tamanho=(900, 330))
    s.com_vento()

    def vento():
        d = JanelaEdificio(s.edificio, j, j.projeto)
        d.abas.setCurrentIndex(next(k for k in range(d.abas.count()) if d.abas.tabText(k) == "Vento"))
        d.calcular_ca()
        return d
    f.dialogo("car_vento", vento, tamanho=(1100, 860))


def analise(f: Estudio, j) -> None:
    """Capítulo 13. As janelas resolvem a grelha e o pórtico sozinhas; não precisam do Processar."""
    if not f.quer("ana_"):
        return
    from tools.manual.exemplo import Sobrado
    s = Sobrado(j).montar()
    s.planta("Superior")
    f.solta("ana_modelo", j, "analise.modelo_analitico", (1300, 800))
    f.solta("ana_grelha", j, "analise.diagramas", (1400, 800), 4000)
    f.solta("ana_deformada", j, "analise.deformada", (1400, 800), 4000)
    f.solta("ana_flechas", j, "analise.deformada", (1400, 800), 4000, lambda d: d.acao_flechas.setChecked(True))
    f.solta("ana_diagramas_viga", j, "analise.diagramas_viga", (1300, 860))
    f.solta("ana_esforcos", j, "analise.visualizador_esforcos", (1400, 800), 6000)
    s.com_vento()
    f.solta("ana_estabilidade", j, "analise.estabilidade", (1300, 720), 6000)


def dimensionamento(f: Estudio, j) -> None:
    """Capítulo 14."""
    if not f.quer("dim_"):
        return
    from tools.manual.exemplo import Sobrado
    s = Sobrado(j).montar()
    r = s.processar_na_tela()
    s.planta("Superior")
    jr = j.mostrar_relatorio_global(s.edificio, r)
    jr.resize(1100, 760)
    jr.ir("elemento/" + next(v.id for v in s.pavimento("Superior").vigas if v.nome == "V4"))
    f.gravar("dim_v4", f.foto(jr))
    jr.close()
    for nome, metodo, tamanho in (("dim_vigas", "vigas", (1250, 560)), ("dim_pilares", "pilares", (1250, 440)),
                                  ("dim_sapatas", "fundacoes", (1250, 620))):
        f.solta(nome, j, f"dimensionamento.{metodo}.resultados", tamanho, 300)


def botao(d, nome: str):
    """O botão da janela pelo `objectName`, clicado."""
    from PySide6.QtWidgets import QAbstractButton
    return next(b for b in d.findChildren(QAbstractButton) if b.objectName() == nome)


def armaduras(f: Estudio, j) -> None:
    """Capítulo 15."""
    if not f.quer("arm_"):
        return
    from PySide6.QtTest import QTest
    from tools.manual import exemplo as ex
    s = ex.Sobrado(j).montar()
    s.processar_na_tela()
    sup, tela = s.pavimento("Superior"), (1500, 860)

    def editor(nome: str, pav: str, elemento, antes=None) -> None:
        s.planta(pav).caixaSelecionou.emit([elemento.id], False)

        def preparar(d) -> None:
            QTest.qWait(400)
            if antes is not None:
                antes(d)
                QTest.qWait(400)
        f.dialogo(nome, lambda: j.registro.executar("detalhamento.armaduras"), antes=preparar, tamanho=tela)
    v4 = next(v for v in sup.vigas if v.nome == "V4")
    p2 = next(p for p in s.edificio.pilares if p.nome == "P2")

    def impor(d) -> None:
        f.dialogo("arm_impor", lambda: botao(d, "editor.impor_bitola").click(), tamanho=(470, 300),
                  antes=lambda x: x.combos[0].setCurrentIndex(x.combos[0].findData(ex.V4_BARRAS_FINAS["Vão 1"])))
    editor("arm_viga", "Superior", v4, impor)
    editor("arm_pilar", "Superior", p2, lambda d: f.dialogo(
        "arm_alojamento", lambda: botao(d, "editor.escolher_alojamento").click()))
    editor("arm_laje", "Superior", sup.lajes[0])
    editor("arm_sapata", "Fundação", next(x for x in s.pavimento("Fundação").sapatas if x.nome == "S2"))

    def em_3d(d) -> None:
        antigas = list(f.app.topLevelWidgets())
        botao(d, "ferrosEm3d").click()
        QTest.qWait(2500)
        w = next(w for w in f.app.topLevelWidgets() if w.isVisible() and w.width() > 300 and not any(w is a for a in antigas))
        w.resize(1200, 640)
        QTest.qWait(300)
        f.isometrica(w)
        f.gravar("arm_3d", f.foto(w))
        w.close()
        w.deleteLater()
    f.dialogo("zzz", lambda: (s.planta("Superior").caixaSelecionou.emit([v4.id], False),
                              j.registro.executar("detalhamento.armaduras")), antes=em_3d, tamanho=tela)
    s.com_v4_de_barras_finas().processar_na_tela()
    editor("arm_viga_depois", "Superior", v4)


def documentacao(f: Estudio, j) -> None:
    """Capítulo 16."""
    if not f.quer("doc_"):
        return
    from PySide6.QtTest import QTest
    from tools.manual import exemplo as ex
    s = ex.Sobrado(j).montar()
    s.processar_na_tela()
    r, e = j.registro, s.edificio
    f.dialogo("doc_gerar", lambda: r.executar("documentacao.gerar_detalhamento"), antes=lambda d: d.marcar(set(d.caixas)))
    s.gerar_folhas()
    f.dialogo("doc_lista", lambda: r.executar("documentacao.lista_emissao"), tamanho=(1500, 640))

    def folha(nome: str, n: int) -> None:
        aba = j.abrir_folha(e.id, e.folhas[n - 1].id)
        QTest.qWait(1500)
        aba.vista.enquadrar()
        f.assentar()
        f.gravar(nome, f.foto(j), area(j, aba))
    folha("doc_folha_vigas", 8)
    folha("doc_folha_perspectivas", 1)
    f.dialogo("doc_emitir", lambda: r.executar("documentacao.exportar"), tamanho=(900, 760))


def bim(f: Estudio, j) -> None:
    """Capítulo 17. Os arquivos vão para uma pasta temporária."""
    if not f.quer("bim_"):
        return
    import pathlib

    from PySide6.QtTest import QTest

    from estructo_ui.principal import edificio_do_ifc
    from estructo_ui.vista3d.widget import Vista3D
    from tools.manual import exemplo as ex
    pasta = pathlib.Path(tempfile.mkdtemp())
    s = ex.Sobrado(j).montar().com_hidraulica(pasta / "Sobrado-HID.ifc")
    j.perguntar_criar_furos = lambda _n: True
    j.verificar_interferencias()
    w = j.abrir_3d_compatibilizacao(s.edificio)
    w.resize(1400, 760)
    QTest.qWait(1500)
    for v3 in w.findChildren(Vista3D):
        v3.definir_exibicao("transparente")
    f.isometrica(w)
    f.gravar("bim_3d", f.foto(w))
    w.close()

    def hidraulica(d) -> None:
        d.area.setCurrentIndex(next(k for k in range(d.area.count()) if "HID" in d.area.itemText(k)))
        d.tabela.selectRow(0)
    f.dialogo("bim_itens", lambda: j.editar_anotacoes(compatibilizacao=True), antes=hidraulica, tamanho=(1240, 560))
    f.dialogo("bim_viewer", lambda: j.gerar_viewer(caminho=str(pasta / "v.html")))
    j.perguntar_escopo_ifc, j.perguntar_armaduras_ifc = (lambda _o: "edificio"), (lambda: False)
    arquivo = str(pasta / "Sobrado.ifc")
    j.exportar_ifc(s.edificio, arquivo)
    f.dialogo("bim_montar", lambda: edificio_do_ifc.importar(j, arquivo), tamanho=(1040, 480))
    s = ex.Sobrado(j).montar().com_base_furada()
    pl = s.planta("Cobertura")
    pl.caixaSelecionou.emit([s.pavimento("Cobertura").volumetria[-1].id], False)
    QTest.qWait(300)
    f.isometrica(j)
    f.gravar("bim_volumetria", f.foto(j))

    def trelica(d) -> None:
        from PySide6.QtWidgets import QTreeWidget
        arvore = d.findChild(QTreeWidget)
        arvore.setCurrentItem(arvore.findItems("Treliça Pratt, duas águas", Qt.MatchFlag.MatchRecursive)[0])
        QTest.qWait(300)
    f.dialogo("bim_trelica", lambda: r_trelica(j, pl), antes=trelica, tamanho=(1040, 720))


def r_trelica(j, pl) -> None:
    j.registro.executar("volumetria.trelica")
    for p in ((0.0, 2.5), (10.0, 2.5)):
        pl.ponto_escolhido(p)


def quadro(v3, largura: int = 760, altura: int = 520):
    from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
    v3.desenhar()
    return Vista3DBloco.imagem(type("J", (), {"janela": v3.janela})(), largura, altura)


def mosaico(quadros, colunas: int = 2, faixa: int = 34):
    """Os quadros lado a lado, cada um com o nome embaixo."""
    from PySide6.QtGui import QImage
    w, h = quadros[0][1].width(), quadros[0][1].height()
    linhas = -(-len(quadros) // colunas)
    saida = QImage(colunas * w + 8 * (colunas - 1), linhas * (h + faixa), QImage.Format.Format_RGB32)
    saida.fill(QColor("#FFFFFF"))
    p = QPainter(saida)
    fonte = QFont(p.font())
    fonte.setPixelSize(20)
    p.setFont(fonte)
    for k, (nome, q) in enumerate(quadros):
        x, y = (k % colunas) * (w + 8), (k // colunas) * (h + faixa)
        p.drawImage(x, y, q)
        p.drawText(QRect(x, y + h, w, faixa), Qt.AlignmentFlag.AlignCenter, nome)
    p.end()
    return saida


def main() -> None:
    limpo = tempfile.mkdtemp()
    for formato in (QSettings.Format.NativeFormat, QSettings.Format.IniFormat):
        QSettings.setPath(formato, QSettings.Scope.UserScope, limpo)
    app = QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.traducao_qt import instalar
    instalar(app)
    aplicar_tema(app, None)
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.insercao import JanelaInsercao
    JanelaInsercao.exec = lambda _s: 1
    f = Estudio(app, sys.argv[1] if len(sys.argv) > 1 else "")
    j = JanelaPrincipal()
    j.resize(1380, 800)
    j.show()
    if f.quer("exemplo_", "laje_", "pilar_", "planta_", "projeto_", "tela_", "viga_"):
        principais(f, j, figuras_do_exemplo(f, j))
    vistas(f, j)
    desenho(f, j)
    fundacoes(f, j)
    cargas(f, j)
    analise(f, j)
    dimensionamento(f, j)
    armaduras(f, j)
    documentacao(f, j)
    bim(f, j)
    sys.stdout.flush()
    os._exit(0)                          # o VTK fora da tela não fecha bem no Linux


if __name__ == "__main__":
    main()
