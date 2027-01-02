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


def sapata_do_exemplo(j):
    from estructo_ui.sapatas.lancamento import DialogoSapata
    from tools.manual.exemplo import SAPATA
    return lambda: DialogoSapata({"tipo": "Isolada", "modo": "aba", **SAPATA}, j)


def processado(f: Estudio, j, s) -> None:
    if not any(n.startswith(f.so) for n in ("exemplo_relatorio",)):
        return
    r = s.processar()
    jr = j.mostrar_relatorio_global(s.edificio, r)
    jr.resize(1180, 660)
    f.gravar("exemplo_relatorio", f.foto(jr))
    jr.close()
    print(f"total na fundação: {s.total_de_cargas(r) / 9.80665:.2f} tf")


def main() -> None:
    limpo = tempfile.mkdtemp()
    for formato in (QSettings.Format.NativeFormat, QSettings.Format.IniFormat):
        QSettings.setPath(formato, QSettings.Scope.UserScope, limpo)
    app = QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, None)
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.insercao import JanelaInsercao
    JanelaInsercao.exec = lambda _s: 1
    f = Estudio(app, sys.argv[1] if len(sys.argv) > 1 else "")
    j = JanelaPrincipal()
    j.resize(1380, 800)
    j.show()
    s = figuras_do_exemplo(f, j)
    principais(f, j, s)
    processado(f, j, s)
    sys.stdout.flush()
    os._exit(0)                          # o VTK fora da tela não fecha bem no Linux


if __name__ == "__main__":
    main()
