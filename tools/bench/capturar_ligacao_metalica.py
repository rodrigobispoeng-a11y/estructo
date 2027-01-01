"""Capturas da calculadora «Ligação metálica», com o 3D composto na janela: placa de base (MET.14b), nó de treliça (MET.14c),
chumbadores em J, parabolt e químico (MET.10d), rigidez com flambagem (MET.15), viga na alma e em outra viga (MET.14f), a animação (MET.13c) e os
enrijecedores e cortes livres (MET.13d), as chapas de mesa (MET.14i), os contraventamentos (MET.14j e MET.14j2), a viga em assento ou por cima do apoio (MET.14k e MET.14k2) as emendas (MET.14l e MET.14l2) e a chapa de topo em outra viga ou entre duas vigas sobre o pilar (MET.14i2).

Uso: python tools/bench/capturar_ligacao_metalica.py <pasta de saída> base|trelica|banzo|apoios|dois_lados|portico|variavel|chumbadores|rigidez|animacao|cargas|editar_carga|livres|mesas|gif_mesas|contra_canto|contra_base|contra_redonda|cruzamento|gif_contra|contra_dois|contra_base_dois|contorno|gif_contra_dois|assento|gif_assento|assento2|gif_assento2|emendas|gif_emendas|emendas2|gif_emendas2|topo_viga|gif_topo_viga. Sem tela (Linux): xvfb-run -a -s "-screen 0 1920x1200x24".
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aco import ancoragem as anc  # noqa: E402
from estructo.aco import base_pilar as bp  # noqa: E402
from estructo.aco import ligacao_assento as ass  # noqa: E402
from estructo.aco import ligacao_contravento as cv  # noqa: E402
from estructo.aco import ligacao_emenda_chapa as emc  # noqa: E402
from estructo.aco import ligacao_emenda_tubo as emt  # noqa: E402
from estructo.aco import ligacao_emendas as emd  # noqa: E402
from estructo.aco import ligacao_mesas as ms  # noqa: E402
from estructo.aco import ligacao_portico as po  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo.aco import ligacao_topo_viga as tv  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_assento as ca  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_contravento as cx  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_emendas as ce  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_livres as cl  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_mesas as cm  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_metalica as cj  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_topo_viga as ct  # noqa: E402
from estructo_ui.janelas import cargas_ligacao as cg  # noqa: E402
from estructo_ui.janelas import vista_ligacao as vl  # noqa: E402
from estructo_ui.tema import qt as tema  # noqa: E402


ASSENTOS = (("cantoneira", ca.ASSENTO, cj.VON_MISES), ("console", ca.ASSENTO, cj.VON_MISES), ("console-i", ca.ASSENTO, ""), ("chapa", ca.ASSENTO, ""), ("topo", ca.PASSAGEM, cj.VON_MISES),
            ("sobre-viga", ca.PASSAGEM, cj.VON_MISES))      # nome, item aberto na árvore e a vista do resultado


ASSENTOS_2 = (("topo-duas", ca.PASSAGEM, cj.VON_MISES), ("topo-duas-outra", ca.PASSAGEM, ""), ("sobre-viga-duas", ca.PASSAGEM, ""), ("console-inclinado", ca.ASSENTO, cj.VON_MISES),
              ("topo-inclinado", ca.PASSAGEM, cj.VON_MISES))       # MET.14k2


EMENDAS = (("pilar", ce.EMENDA, cj.VON_MISES), ("pilar-calcos", ce.EMENDA, ""), ("pilar-duplas", ce.EMENDA, ""), ("pilar-chapas", ce.EMENDA, cj.VON_MISES), ("cantoneira", ce.EMENDA, cj.VON_MISES),
           ("traspasse", ce.EMENDA, ""))                    # MET.14l


EMENDAS_2 = {"tubo-caixa": ("Tubo: chapas nas quatro faces, soldadas embaixo e parafusadas em cima", ce.EMENDA), "tubo-montagem": ("Tubo soldado na obra: as orelhas que o seguram na montagem", ce.EMENDA),
             "tubo-pronta": ("A mesma emenda pronta, com a solda de topo", ce.EMENDA), "divisoria": ("Perfil I: chapa divisória entre as pontas", ce.EMENDA),
             "l-meio": ("Duas cantoneiras com a chapa no meio", ce.EMENDA), "l-livre": ("E outra chapa por cima das abas livres", ce.EMENDA)}         # MET.14l2d


TOPO_VIGA = (("compensada", ct.NA_VIGA, cj.VON_MISES), ("frontal", ct.NA_VIGA, cj.VON_MISES), ("frontal-dois", ct.NA_VIGA, ""), ("chapas", ca.DE_TOPO, cj.VON_MISES),
             ("chapas-cumeeira", ca.PASSAGEM, cj.VON_MISES))      # MET.14i2


def montar_o_topo(c, nome: str) -> None:
    """A ligação `nome` de `TOPO_VIGA`, pelas escolhas da tela."""
    q, por = c.assento, lambda w, dado: w.setCurrentIndex(w.findData(dado))
    if nome.startswith("chapas"):
        por(c.tipo, lt.SOBRE)
        por(c.apoio, lt.NO_TOPO)
        q.duas.setChecked(True)
        por(q.pontas, True)
        for w in (q.inclinacao, q.inclinacao_outra):
            w.setValue(-5.7 if "cumeeira" in nome else 0)
        return
    por(c.tipo, lt.TOPO)
    por(c.apoio, lt.VIGA)
    c.pilar.setCurrentText("W 410 × 60,0")
    c.dois_lados.setChecked(nome in ("compensada", "frontal-dois"))
    por(c.na_viga.como, tv.COMPENSADA if nome == "compensada" else tv.FRONTAL)


def montar_a_emenda(c, nome: str) -> None:
    """A emenda `nome` de `EMENDAS`, pelas escolhas da tela."""
    q, por = c.emenda, lambda w, dado: w.setCurrentIndex(w.findData(dado))
    por(c.tipo, lt.EMENDA_PILAR if nome.startswith("pilar") else lt.EMENDA_L)
    if c.tipo.currentData() == lt.EMENDA_L:
        por(q.barra, emd.TRASPASSE if nome == "traspasse" else emd.L_FORA)
        return
    por(q.como, emd.CHAPAS if nome == "pilar-chapas" else emd.TALAS)
    por(q.mesas, emd.DUPLAS if nome == "pilar-duplas" else emd.FORA)
    q.encostadas.setChecked(nome != "pilar-duplas")
    for w, perfil in zip((c.viga, c.pilar), {"pilar-calcos": ("W 310 × 38,7", "W 310 × 52,0"), "pilar-duplas": ("W 310 × 97,0",) * 2, "pilar-chapas": ("W 250 × 73,0", "W 310 × 97,0")}.get(nome, ("W 250 × 73,0",) * 2)):
        w.setCurrentText(perfil)


def montar_a_emenda_2(c, nome: str) -> None:
    """A emenda `nome` de `EMENDAS_2`, pelas escolhas da tela."""
    q, por = c.emenda, lambda w, dado: w.setCurrentIndex(w.findData(dado))
    por(c.tipo, lt.EMENDA_L if nome.startswith("l-") else lt.EMENDA_PILAR)
    if nome.startswith("l-"):
        c.viga.setCurrentText('L 4" × 3/8"')
        por(q.barra, emc.L_MEIO)
        q.na_livre.setChecked(nome == "l-livre")
        return
    c.pilar.setCurrentText("W 250 × 73,0" if nome == "divisoria" else "TQ 200 × 9,50")
    q.divisoria.setChecked(nome == "divisoria")
    if nome != "divisoria":
        por(q.como, emt.CAIXA if nome == "tubo-caixa" else emt.OBRA)
        por(q.etapa, emt.MONTAGEM if nome == "tubo-montagem" else emt.PRONTA)


def montar_o_assento(c, nome: str) -> None:
    """A ligação `nome` de `ASSENTOS`, pelas escolhas da tela."""
    q, por = c.assento, lambda w, dado: w.setCurrentIndex(w.findData(dado))
    por(c.tipo, lt.SOBRE if nome.startswith(("topo", "sobre-viga")) else lt.ASSENTO)
    por(c.apoio, lt.NO_TOPO if nome.startswith("topo") else lt.NA_MESA_DA_VIGA if nome.startswith("sobre-viga") else lt.MESA)
    if c.tipo.currentData() == lt.ASSENTO:
        por(q.como, {"cantoneira": ass.CANTONEIRA, "chapa": ass.CHAPA}.get(nome, ass.CONSOLE))
        q.mesa_baixo.setValue(12.5 if nome == "console-i" else 0)
    q.duas.setChecked("duas" in nome)
    por(q.outra, "W 250 × 32,7" if nome.endswith("outra") else "")
    q.inclinacao.setValue(10 if "inclinad" in nome else 0)
    q.enrijecedor.setValue(0 if nome in ("cantoneira", "chapa") else 8)
    c.sugerir()


def main(saida: Path, qual: str) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    tema.aplicar_tema(app)
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1680, 1000)
    c.show()

    def foto(nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        q, v = c.grab(), c.vista.imagem()          # o grab não lê o quadro do OpenGL: a imagem da vista vai por cima
        p = QPainter(q)
        p.drawImage(c.vista.mapTo(c, QPoint(0, 0)), v)
        p.end()
        q.save(str(saida / f"{nome}.png"))

    def base(cortante: str) -> None:
        c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
        c.cortante.setCurrentIndex(c.cortante.findData(cortante))
        c.atualizar_previa()

    if qual == lt.TRELICA:
        c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
        c.acrescentar_barra()
        c.barras.item(1, 2).setText("0")
        c.barras.item(2, 2).setText("-45")
        c.sugerir()
        c.atualizar_previa()
        c.escolher_item(cj.BARRAS)
        foto("met-14c-modelagem")
        c.escolher_item(cj.ESFORCOS_ITEM)
        foto("met-14c-esforcos")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.ver_forcas.setChecked(True)
        foto("met-14c-verificacao")
        c.ver(cj.VON_MISES)
        c.abas.setCurrentWidget(c.parafusos)
        foto("met-14c-tensao")
        c.exportador.exportar_pdf(str(saida / "met-14c-memorial.pdf"))
        os._exit(0)
    if qual == "cargas":                                    # MET.13e
        def caso(tipo: str, *valores: str) -> None:
            c.modos.setCurrentIndex(0)
            c.tipo.setCurrentIndex(c.tipo.findData(tipo))
            for j, v in enumerate(valores, 1):
                c.casos.item(0, j).setText(v)
            c.atualizar_previa()
            c.escolher_item(cj.ESFORCOS_ITEM)
            c.vista.enquadrar()

        caso(lt.TOPO, "4", "1", "-6", "0,2", "6", "0,8")
        foto("met-13e-seis-esforcos")
        caso(lt.TOPO, "-4", "0", "-6", "0", "6", "0")
        foto("met-13e-viga")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        foto("met-13e-verificacao")
        c.ver_cargas.setChecked(False)
        foto("met-13e-ocultas")
        c.ver_cargas.setChecked(True)
        c.exportador.exportar_pdf(str(saida / "met-13e-memorial.pdf"))
        c.ver(cj.VON_MISES)
        c.deformada.setCurrentIndex(c.deformada.findData(cj.AMPLIADA))
        c.carga.setValue(600)
        foto("met-13e-carga-parcial")
        c.carga.setValue(1000)
        c.deformada.setCurrentIndex(0)
        caso(lt.BASE, "-30", "0", "-3", "0", "6", "0")
        foto("met-13e-base")
        caso(lt.TRELICA, "6", "-6")
        foto("met-13e-trelica")
        c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
        c.dois_lados.setChecked(True)
        c.atualizar_previa()
        c.vista.enquadrar()
        foto("met-13e-dois-lados")
    if qual == "editar_carga":                              # MET.13f: a tela de verdade, com o campo por cima do 3D, e o cursor desenhado
        from PIL import Image
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QImage, QPolygonF
        from PySide6.QtTest import QTest
        c.casos.item(0, 1).setText("4")
        c.atualizar_previa()
        c.escolher_item(cj.ESFORCOS_ITEM)
        c.vista.enquadrar()
        quadros, tempos, campo = [], [], c.editor_de_cargas.campo
        onde = [500.0, 760.0]                               # do cursor, na janela da calculadora

        def quadro(ms: int, nome: str = "") -> None:
            for _ in range(6):
                app.processEvents()
            QTest.qWait(150)
            q = app.primaryScreen().grabWindow(0).copy(c.frameGeometry())
            if nome:
                q.save(str(saida / f"{nome}.png"))
            p = QPainter(q)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setBrush(QColor("white"))
            p.setPen(QColor("black"))
            p.drawPolygon(QPolygonF([QPointF(onde[0] + 1.3 * a, onde[1] + 1.3 * b) for a, b in ((0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12))]))
            p.end()
            i = q.toImage().convertToFormat(QImage.Format.Format_RGB888)
            f = Image.frombuffer("RGB", (i.width(), i.height()), bytes(i.constBits()), "raw", "RGB", i.bytesPerLine(), 1)
            quadros.append(f.resize((1120, round(1120 * i.height() / i.width())), Image.Resampling.LANCZOS))
            tempos.append(ms)

        def ir(x: float, y: float) -> None:
            """Leva o cursor ao ponto (x, y) do VTK."""
            alvo = c.vista.interator.mapTo(c, QPoint(round(x), round(c.vista.janela.GetSize()[1] - y)))
            de = tuple(onde)
            for k in range(1, 6):
                onde[:] = de[0] + (alvo.x() - de[0]) * k / 5, de[1] + (alvo.y() - de[1]) * k / 5
                v = c.vista.interator.mapFrom(c, QPoint(round(onde[0]), round(onde[1])))
                c.vista.mover(v.x(), c.vista.janela.GetSize()[1] - v.y())
                quadro(90)

        def clicar(esforco: str) -> None:
            x = next(k for k in c.vista.cargas if k.esforco == esforco and k.tipo != cg.REACAO)
            eixo = x.p.reshape(-1, cg.LADOS, 3).mean(axis=1)
            q = c.vista.na_janela(eixo[len(eixo) // 4] if esforco[0] == "M" else eixo[1:3].mean(axis=0))[0]
            ir(*q)
            c.vista.apertar("e", *q)
            c.vista.soltar(*q)

        def digitar(texto: str, nome: str = "") -> None:
            campo.linha.clear()
            for t in texto:
                QTest.keyClicks(campo.linha, t)
                quadro(160)
            quadro(500, nome)
            QTest.keyClick(campo.linha, Qt.Key.Key_Return)

        quadro(900, "met-13f-antes")
        clicar("Vz")
        quadro(700, "met-13f-campo")
        digitar("-8")
        quadro(1200, "met-13f-depois")
        clicar("My")
        quadro(600)
        QTest.keyClick(campo.linha, Qt.Key.Key_Tab)
        quadro(600)
        digitar("1", "met-13f-tab")
        quadro(1300, "met-13f-mz")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        quadro(3000, "met-13f-reacoes")
        w, h = quadros[-1].size                             # a paleta, com as cores das setas em área igual à do quadro: senão elas somem no cinza
        cores = [*cg.CORES.values(), vl.COR_SOB, vl.COR_REALCE, *vl.CORES_GRUPO.values(), *(q[1] for q in vl.FAIXAS_USO)]
        soma = Image.new("RGB", (2 * w, h))
        soma.paste(quadros[-1], (0, 0))
        for i, cor in enumerate(cores):
            for k in range(5):
                soma.paste(tuple(round(255 * v * (0.6 + 0.1 * k)) for v in cor), (w + k * w // 5, i * h // len(cores), w + (k + 1) * w // 5, (i + 1) * h // len(cores)))
        paleta = soma.quantize(256)
        quadros = [q.quantize(palette=paleta, dither=Image.Dither.NONE) for q in quadros]
        quadros[0].save(saida / "met-13f-editar-carga.gif", save_all=True, append_images=quadros[1:], duration=tempos, loop=0, optimize=False)
        c.ver_cargas.setChecked(False)
        quadro(1, "met-13f-so-reacoes")
        c.ver_cargas.setChecked(True)
        c.exportador.exportar_pdf(str(saida / "met-13f-memorial.pdf"))
        os._exit(0)
    if qual == "variavel":                                  # AS.4e: joelho, cumeeira e base com o I de altura variável
        from estructo_ui.janelas import perfil_variavel as pv
        viga, pilar = "IV 400/800 × 200 × 8 × 12,5", "IV 300/800 × 200 × 8 × 12,5"
        casos = {"joelho": (-40.0, 0.0, -90.0, 0.0, 250.0, 0.0), "cumeeira": (-40.0, 0.0, -10.0, 0.0, -120.0, 0.0), "base": (-300.0, 0.0, 40.0, 0.0, 0.0, 0.0)}
        for nome, tipo, item in (("joelho", lt.JOELHO, cj.VIGA), ("cumeeira", lt.CUMEEIRA, cj.PORTICO), ("base", lt.BASE, cj.PILAR)):
            c.tipo.setCurrentIndex(c.tipo.findData(tipo))
            c._por_perfil(c.viga, viga)
            c._por_perfil(c.pilar, pilar)
            c.escrever_casos({"ELU 1": casos[nome]})
            c.atualizar_previa()
            c.modos.setCurrentIndex(0)
            c.escolher_item(item)
            foto(f"as-4e-{nome}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver(cj.VON_MISES)
            foto(f"as-4e-{nome}-verificacao")
        j = pv.JanelaPerfilVariavel(viga, c, cj.NOTA_DA_JANELA)
        j.show()
        app.processEvents()
        j.grab().save(str(saida / "as-4e-janela.png"))
        os._exit(0)
    if qual == "portico":                                   # MET.14h
        def escolher(w, dado) -> None:
            w.setCurrentIndex(w.findData(dado))

        def medir(nome: str, item: str, vista: str = cj.VON_MISES) -> None:
            c.atualizar_previa()
            c.escolher_item(item)
            foto(f"met-14h-{nome}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver(vista)
            foto(f"met-14h-{nome}-verificacao")
            c.modos.setCurrentIndex(0)

        escolher(c.tipo, lt.JOELHO)
        c.viga.setCurrentText("W 360 × 44,6")
        c.pilar.setCurrentText("W 360 × 64,0")
        medir("joelho", cj.MISULA)
        c.exportador.exportar_pdf(str(saida / "met-14h-memorial.pdf"))
        escolher(c.posicao_chapa, po.DIAGONAL)
        c.atualizar_previa()
        c.escolher_item(cj.PORTICO)
        foto("met-14h-diagonal-modelagem")
        escolher(c.posicao_chapa, po.HORIZONTAL)
        c.atualizar_previa()
        c.escolher_item(cj.PORTICO)
        foto("met-14h-deitada-modelagem")
        escolher(c.tipo, lt.CUMEEIRA)
        medir("cumeeira", cj.PORTICO)
        os._exit(0)
    if qual == "mesas":                                     # MET.14i
        m = c.chapas_de_mesa
        c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPAS_DE_MESA))
        for nome, como, tampa, reforco, item in (("parafusadas", ms.PARAFUSADAS, False, 0.0, cm.MESAS), ("soldadas", ms.SOLDADAS, False, 9.5, cm.REFORCO), ("tampa", ms.SOLDADAS, True, 0.0, cm.TAMPA)):
            c.modos.setCurrentIndex(0)
            m.como.setCurrentIndex(m.como.findData(como))
            m.com_tampa.setChecked(tampa)
            m.reforco.setValue(reforco)
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            foto(f"met-14i-{nome}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver(cj.VON_MISES)
            foto(f"met-14i-{nome}-verificacao")
        c.exportador.exportar_pdf(str(saida / "met-14i-memorial.pdf"))
        os._exit(0)
    if qual in ("assento", "assento2"):                     # MET.14k e MET.14k2
        fatia = "14k" if qual == "assento" else "14k2"
        for nome, item, vista in ASSENTOS if qual == "assento" else ASSENTOS_2:
            c.modos.setCurrentIndex(0)
            montar_o_assento(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(f"{nome}: {c.erro.text()}")
            c.escolher_item(item)
            foto(f"met-{fatia}-{nome}-modelagem")
            if vista:
                if not c.calcular():
                    raise SystemExit(f"{nome}: {c.erro.text()}")
                c.ver(vista)
                foto(f"met-{fatia}-{nome}-verificacao")
                if nome in ("cantoneira", "topo-duas"):
                    c.exportador.exportar_pdf(str(saida / f"met-{fatia}-memorial.pdf"))
        os._exit(0)
    if qual == "gif_assento":
        from tools.bench.gif_da_janela import Gif
        gif = Gif(app, c, c.vista)
        for nome, legenda, item in (("cantoneira", "Viga apoiada em cantoneira de assento", ca.ASSENTO), ("console", "Console de chapas, com nervura", ca.ASSENTO),
                                    ("console-i", "Console em perfil I", ca.ASSENTO), ("topo", "Viga por cima do pilar", ca.PASSAGEM), ("sobre-viga", "Viga por cima de outra viga", ca.PASSAGEM)):
            montar_o_assento(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, 1.2)
            for k in range(16):                             # vai e volta, para a vista não se perder
                c.vista.girar(3 if k < 8 else -3)
                gif.quadro(legenda, 0.07)
        montar_o_assento(c, "cantoneira")
        c.atualizar_previa()
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.deformada.setCurrentIndex(c.deformada.findData(cj.REAL))
        c._preparar_animacao()
        for k in range(21):                                 # a carga sobe de zero à do caso
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14k-assento.gif")
        os._exit(0)
    if qual.startswith("topo_viga"):                        # MET.14i2; «topo_viga:nome» para uma só
        for nome, item, vista in TOPO_VIGA:
            if qual not in ("topo_viga", f"topo_viga:{nome}"):
                continue
            c.modos.setCurrentIndex(0)
            montar_o_topo(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(f"{nome}: {c.erro.text()}")
            c.escolher_item(item)
            foto(f"met-14i2-{nome}-modelagem")
            if vista:
                if not c.calcular():
                    raise SystemExit(f"{nome}: {c.erro.text()}")
                c.ver(vista)
                foto(f"met-14i2-{nome}-verificacao")
                c.exportador.exportar_pdf(str(saida / f"met-14i2-{nome}-memorial.pdf"))
        os._exit(0)
    if qual == "gif_topo_viga":                             # MET.14i2: as escolhas na tela, uma a uma, até o resultado
        from tools.bench.gif_da_janela import Gif
        gif = Gif(app, c, c.vista)
        for nome, item, legenda in (("compensada", ct.NA_VIGA, "Chapas no lugar das mesas recortadas"), ("frontal", ct.NA_VIGA, "Chapa por fora das mesas do apoio, com nervura"),
                                    ("frontal-dois", ct.NA_VIGA, "A mesma, com viga dos dois lados"), ("chapas", ca.DE_TOPO, "Duas vigas com chapas de topo em cima do pilar"),
                                    ("chapas-cumeeira", ca.PASSAGEM, "Cada viga com a sua inclinação: cumeeira")):
            montar_o_topo(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(f"{nome}: {c.erro.text()}")
            c.escolher_item(item)
            c.vista.enquadrar()
            gif.quadro(legenda, 1.8)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.deformada.setCurrentIndex(c.deformada.findData(cj.AMPLIADA))
        c._preparar_animacao()
        for k in range(21):
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14i2-topo-viga.gif")
        os._exit(0)
    if qual == "emendas" or qual.startswith("emendas:"):                          # MET.14l; «emendas:nome» para uma só
        for nome, item, vista in EMENDAS:
            if qual not in ("emendas", f"emendas:{nome}"):
                continue
            c.modos.setCurrentIndex(0)
            montar_a_emenda(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(f"{nome}: {c.erro.text()}")
            c.escolher_item(item)
            foto(f"met-14l-{nome}-modelagem")
            if vista:
                if not c.calcular():
                    raise SystemExit(f"{nome}: {c.erro.text()}")
                c.ver(vista)
                foto(f"met-14l-{nome}-verificacao")
                c.exportador.exportar_pdf(str(saida / f"met-14l-{nome}-memorial.pdf"))
        os._exit(0)
    if qual.startswith("emendas2"):                         # MET.14l2d; `emendas2:tubo-caixa`, uma só
        for nome, (_, item) in EMENDAS_2.items():
            if qual not in ("emendas2", f"emendas2:{nome}"):
                continue
            c.modos.setCurrentIndex(0)
            montar_a_emenda_2(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(f"{nome}: {c.erro.text()}")
            c.escolher_item(item)
            foto(f"met-14l2d-{nome}-modelagem")
            if nome != "l-livre":
                if not c.calcular():
                    raise SystemExit(f"{nome}: {c.erro.text()}")
                c.ver(cj.VON_MISES)
                foto(f"met-14l2d-{nome}-verificacao")
        os._exit(0)
    if qual == "gif_emendas2":                              # MET.14l2d: as escolhas na tela, uma a uma, até o resultado
        from tools.bench.gif_da_janela import Gif
        gif = Gif(app, c, c.vista)
        for nome, (legenda, item) in EMENDAS_2.items():
            montar_a_emenda_2(c, nome)
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, 2.0)
            if nome != "tubo-pronta":                       # e as medidas das chapas
                c.escolher_item(cj.CHAPA)
                gif.quadro(legenda, 1.2)
        montar_a_emenda_2(c, "divisoria")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.deformada.setCurrentIndex(c.deformada.findData(cj.AMPLIADA))
        c._preparar_animacao()
        for k in range(21):
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14l2d-emendas.gif")
        os._exit(0)
    if qual == "gif_emendas":                               # MET.14l: as escolhas na tela, uma a uma, até o resultado
        from tools.bench.gif_da_janela import Gif
        q, gif = c.emenda, Gif(app, c, c.vista)

        def mostra(legenda: str, espera: float = 1.8) -> None:
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(ce.EMENDA)
            gif.quadro(legenda, espera)
        montar_a_emenda(c, "pilar")
        mostra("Emenda de pilar: talas por fora das mesas e na alma")
        q.mesas.setCurrentIndex(q.mesas.findData(emd.DUPLAS))
        mostra("Talas por fora e por dentro: parafuso em corte duplo")
        q.mesas.setCurrentIndex(q.mesas.findData(emd.FORA))
        montar_a_emenda(c, "pilar-calcos")
        mostra("Alturas diferentes: o programa põe os calços")
        montar_a_emenda(c, "pilar-chapas")
        mostra("Famílias diferentes: chapas de topo soldadas")
        for barra, legenda in ((emd.L_FORA, "Emenda de cantoneira: cobrejunta por fora"), (emd.L_DUPLA, "Cantoneira por dentro e chapas por fora"), (emd.TRASPASSE, "Traspasse, uma barra por dentro da outra")):
            c.tipo.setCurrentIndex(c.tipo.findData(lt.EMENDA_L))
            q.barra.setCurrentIndex(q.barra.findData(barra))
            mostra(legenda)
        q.barra.setCurrentIndex(q.barra.findData(emd.L_FORA))
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.deformada.setCurrentIndex(c.deformada.findData(cj.AMPLIADA))
        c._preparar_animacao()
        for k in range(21):
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14l-emendas.gif")
        os._exit(0)
    if qual == "gif_assento2":                              # MET.14k2: as escolhas na tela, uma a uma, até o resultado
        from tools.bench.gif_da_janela import Gif
        q, gif = c.assento, Gif(app, c, c.vista)

        def passo(legenda: str, item: str, espera: float = 1.6) -> None:
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, espera)
        montar_o_assento(c, "topo")
        passo("Viga que passa por cima do pilar", ca.PASSAGEM)
        q.duas.setChecked(True)
        passo("São duas vigas que se encontram no apoio", ca.PASSAGEM)
        q.outra.setCurrentIndex(q.outra.findData("W 250 × 32,7"))
        passo("A outra viga pode ter outro perfil", ca.PASSAGEM)
        q.outra.setCurrentIndex(0)
        for graus in (4, 8, 12):
            q.inclinacao.setValue(graus)
            passo("Inclinação: a tampa e os enrijecedores acompanham", cj.VIGA, 0.5 if graus < 12 else 1.6)
        montar_o_assento(c, "cantoneira")
        passo("Viga em assento, na horizontal", cj.VIGA)
        for graus in (4, 8, 12):
            q.inclinacao.setValue(graus)
            passo("Inclinada, a cantoneira dá lugar ao console", cj.VIGA if graus < 12 else ca.ASSENTO, 0.5 if graus < 12 else 1.6)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.deformada.setCurrentIndex(c.deformada.findData(cj.REAL))
        c._preparar_animacao()
        for k in range(21):
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14k2-assento.gif")
        os._exit(0)
    if qual == "gif_mesas":                                 # MET.14i: da escolha do modelo ao resultado, na janela inteira
        from tools.bench.gif_da_janela import Gif
        m, gif = c.chapas_de_mesa, Gif(app, c, c.vista)

        def passo(legenda: str, item: str, voltas: int = 10, sentido: int = 1) -> None:
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, 1.2)
            for k in range(2 * voltas):                     # vai e volta, para a vista não se perder
                c.vista.girar((3 if k < voltas else -3) * sentido)
                gif.quadro(legenda, 0.07)

        c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPAS_DE_MESA))
        passo("Chapas parafusadas nas mesas da viga", cm.MESAS)
        m.como.setCurrentIndex(m.como.findData(ms.SOLDADAS))
        passo("Chapas soldadas nas mesas da viga", cm.MESAS)
        m.reforco.setValue(9.5)
        m.lados.setCurrentIndex(m.lados.findData(2))
        passo("Reforço da alma do pilar", cm.REFORCO, sentido=-1)
        m.reforco.setValue(0)
        m.com_tampa.setChecked(True)
        passo("Tampa do pilar, com a chapa de cima por cima dela", cm.TAMPA)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c._preparar_animacao()
        for k in range(21):                                 # a carga sobe de zero à do caso
            c._no_instante(cj.SUBIDA * k / 20 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 2.0 if k == 20 else 0.1)
        gif.salvar(saida / "met-14i-chapas-de-mesa.gif")
        os._exit(0)
    if qual in ("contra_canto", "contra_base", "contra_redonda", lt.CRUZAMENTO):                 # MET.14j
        c.tipo.setCurrentIndex(c.tipo.findData({"contra_base": lt.BASE, lt.CRUZAMENTO: lt.CRUZAMENTO}.get(qual, lt.CHAPA_SIMPLES)))
        c.contra.com.setChecked(True)
        if qual in ("contra_canto", "contra_redonda"):
            c.acrescentar_barra()
        if qual == "contra_redonda":
            for i in (0, 1):
                c.barras.cellWidget(i, 4).setCurrentText(cx.UMA_REDONDA)
        if not c.atualizar_previa():
            raise SystemExit(c.erro.text())
        nome = qual.replace("_", "-")
        c.escolher_item({"contra_redonda": cx.REDONDA, lt.CRUZAMENTO: cj.BARRAS}.get(qual, cx.CONTRA))
        foto(f"met-14j-{nome}-modelagem")
        if qual == "contra_canto":
            c.escolher_item(cj.BARRAS)
            foto(f"met-14j-{nome}-diagonais")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.ver(cj.VON_MISES)
        foto(f"met-14j-{nome}-verificacao")
        if qual == "contra_redonda":
            c.exportador.exportar_pdf(str(saida / "met-14j-memorial.pdf"))
        os._exit(0)
    if qual in ("contra_dois", "contra_base_dois", lt.CONTORNO, "gif_contra_dois"):             # MET.14j2
        def canto(dos_dois: bool) -> None:
            c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPA_SIMPLES))
            c.contra.com.setChecked(True)
            c.dois_lados.setChecked(dos_dois)

        def base() -> None:
            c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
            c.contra.com.setChecked(True)
            c.acrescentar_barra()

        if qual != "gif_contra_dois":
            if qual == lt.CONTORNO:
                c.tipo.setCurrentIndex(c.tipo.findData(qual))
            elif qual == "contra_dois":
                canto(True)
            else:
                base()
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            nome = qual.replace("_", "-")
            c.escolher_item(cx.CONTRA if qual == lt.CONTORNO else cj.BARRAS)
            foto(f"met-14j2-{nome}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver(cj.VON_MISES)
            foto(f"met-14j2-{nome}-verificacao")
            c.exportador.exportar_pdf(str(saida / f"met-14j2-{nome}-memorial.pdf"))
            os._exit(0)
        from tools.bench.gif_da_janela import Gif
        gif = Gif(app, c, c.vista)

        def passo(legenda: str, item: str) -> None:
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, 1.2)
            for k in range(16):
                c.vista.girar(3 if k < 8 else -3)
                gif.quadro(legenda, 0.07)

        canto(False)
        passo("Diagonal no canto da viga com o pilar", cx.CONTRA)
        canto(True)
        passo("«Vigas dos dois lados»: a outra começa com a mesma diagonal", cj.BARRAS)
        c.trocar_lado(True)
        c.barras.item(0, 2).setText("35")
        c.acrescentar_barra()
        passo("Do outro lado, outro ângulo e mais uma diagonal", cj.BARRAS)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c._preparar_animacao()
        for k in range(17):
            c._no_instante(cj.SUBIDA * k / 16 * (1 - 1e-9))
            gif.quadro("Resultado: a carga cresce até a de cálculo", 1.8 if k == 16 else 0.1)
        c.modos.setCurrentIndex(0)
        base()
        passo("Na base, uma diagonal de cada lado do pilar", cj.BARRAS)
        c.tipo.setCurrentIndex(c.tipo.findData(lt.CONTORNO))
        passo("Chapa horizontal em volta do pilar, nas almas das duas vigas", cx.CONTRA)
        c.contra.segunda.setCurrentText("W 250 × 32,7")
        passo("A segunda viga pode ser outra; os topos ficam no mesmo nível", cx.SEGUNDA)
        gif.salvar(saida / "met-14j2-dois-lados.gif")
        os._exit(0)
    if qual == "gif_contra":                                # MET.14j: do canto à barra redonda, e o cruzamento
        from tools.bench.gif_da_janela import Gif
        gif = Gif(app, c, c.vista)

        def passo(legenda: str, item: str) -> None:
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            gif.quadro(legenda, 1.2)
            for k in range(16):
                c.vista.girar(3 if k < 8 else -3)
                gif.quadro(legenda, 0.07)

        def resultado(legenda: str) -> None:
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c._preparar_animacao()
            for k in range(17):
                c._no_instante(cj.SUBIDA * k / 16 * (1 - 1e-9))
                gif.quadro(legenda, 1.8 if k == 16 else 0.1)
            c.modos.setCurrentIndex(0)

        c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPA_SIMPLES))
        passo("Ligação da viga no pilar, sem contraventamento", cx.CONTRA)
        c.contra.com.setChecked(True)
        passo("Com a diagonal: a chapa de nó entra no canto", cx.CONTRA)
        c.acrescentar_barra()
        passo("Outra diagonal, no canto de baixo", cj.BARRAS)
        resultado("Resultado: a carga cresce até a de cálculo")
        for i in (0, 1):
            c.barras.cellWidget(i, 4).setCurrentText(cx.UMA_REDONDA)
        passo("Barra redonda, com chapa de ponta e esticador", cx.REDONDA)
        c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
        c.contra.com.setChecked(True)
        passo("No canto entre o pilar e a placa de base", cx.CONTRA)
        c.tipo.setCurrentIndex(c.tipo.findData(lt.CRUZAMENTO))
        passo("Cruzamento do X com chapa no meio", cx.CRUZAMENTO)
        c.contra.como.setCurrentIndex(c.contra.como.findData(cv.POR_PARAFUSO))
        passo("Cruzamento do X com um parafuso", cx.CRUZAMENTO)
        gif.salvar(saida / "met-14j-contraventamentos.gif")
        os._exit(0)
    if qual == "livres":                                    # MET.13d
        c.enrijecedores.setValue(0)
        c.atualizar_previa()
        c.acrescentar_livre(cl.MORRIS)
        c.atualizar_previa()
        foto("met-13d-morris")
        c.acrescentar_livre(cl.ABERTURA)
        c.livres.peca.setCurrentIndex(c.livres.peca.findData("Viga alma"))
        c.livres.x.setValue(150)
        c.atualizar_previa()
        foto("met-13d-corte")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.ver(cj.VON_MISES)
        foto("met-13d-verificacao")
        c.exportador.exportar_pdf(str(saida / "met-13d-memorial.pdf"))
        os._exit(0)
    if qual == "dois_lados":                                # MET.14g
        c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
        c.dois_lados.setChecked(True)
        c.trocar_lado(True)
        c.viga.setCurrentText("W 250 × 32,7")
        c.casos.item(0, 5).setText("-3")
        c.casos.item(0, 3).setText("-4")
        c.atualizar_previa()
        c.escolher_item(cj.VIGA)
        foto("met-14g-modelagem")
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.ver(cj.VON_MISES)
        foto("met-14g-verificacao")
        c.exportador.exportar_pdf(str(saida / "met-14g-memorial.pdf"))
        c.modos.setCurrentIndex(0)
        c.trocar_lado(False)
        c.tipo.setCurrentIndex(c.tipo.findData(lt.CANTONEIRAS))
        c.apoio.setCurrentIndex(c.apoio.findData(lt.VIGA))
        c.atualizar_previa()
        c.escolher_item(cj.PARAFUSOS)
        foto("met-14g-viga-em-viga")
        os._exit(0)
    if qual == "banzo":
        c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
        for forma in "LU":
            c.modos.setCurrentIndex(0)
            c.banzo.setCurrentIndex(c.banzo.findData(forma))
            c.atualizar_previa()
            c.escolher_item(cj.PILAR if forma == "L" else cj.PARAFUSOS)
            foto(f"met-14d-{forma}-modelagem")
            c.casos.item(0, 1).setText("3")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver_forcas.setChecked(True)
            foto(f"met-14d-{forma}-verificacao")
        os._exit(0)
    if qual == "apoios":
        def caso(nome: str, tipo: str, apoio: str, item: str, pecas: str = "") -> None:
            c.modos.setCurrentIndex(0)
            c.tipo.setCurrentIndex(c.tipo.findData(tipo))
            c.apoio.setCurrentIndex(c.apoio.findData(apoio))
            for i in range(c.barras.rowCount()) if pecas else ():
                c.barras.cellWidget(i, 4).setCurrentText(pecas)
            c.sugerir()
            if not c.atualizar_previa():
                raise SystemExit(c.erro.text())
            c.escolher_item(item)
            foto(f"met-14f-{nome}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver(cj.VON_MISES)
            c.ver_forcas.setChecked(True)
            foto(f"met-14f-{nome}-verificacao")

        caso("alma", lt.CHAPA_SIMPLES, lt.ALMA, cj.PILAR)
        caso("viga", lt.CHAPA_SIMPLES, lt.VIGA, cj.RECORTE)
        caso("uma-cantoneira", lt.TRELICA, lt.MESA, cj.BARRAS, "1 L")
        caso("u", lt.TRELICA, lt.ALMA, cj.BARRAS, "2 U")
        os._exit(0)
    if qual == "animacao":
        c.enrijecedores.setValue(0)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.ver(cj.VON_MISES)
        c.deformada.setCurrentIndex(c.deformada.findData(cj.AMPLIADA))
        c.ver_forcas.setChecked(True)
        c.carga.setValue(630)
        foto("met-13c-animacao")
        c.salvar_animacao(str(saida / "met-13c-carga.gif"))
        c.ver_forcas.setChecked(False)
        c.ver(cj.FLAMBAGEM)
        c.salvar_animacao(str(saida / "met-13c-flambagem.gif"))
        os._exit(0)
    if qual == "rigidez":
        c.enrijecedores.setValue(0)
        if not c.calcular():
            raise SystemExit(c.erro.text())
        c.abas.setCurrentWidget(c.pagina_rigidez)
        foto("met-15-rigidez")
        c.abas.setCurrentWidget(c.flambagem)
        c.flambagem.selectRow(0)
        foto("met-15-flambagem")
        c.exportador.exportar_pdf(str(saida / "met-15-memorial.pdf"))
        c.modos.setCurrentIndex(0)
        c.escolher_item(cj.ANALISE)
        foto("met-15-vao")
        os._exit(0)
    if qual == "chumbadores":
        c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
        for tipo in (anc.GANCHO, anc.PARABOLT, anc.QUIMICO):
            c.modos.setCurrentIndex(0)
            c.tipo_chumbador.setCurrentIndex(c.tipo_chumbador.findData(tipo))
            c.atualizar_previa()
            c.escolher_item(cj.CHUMBADORES)
            foto(f"met-10d-{tipo}-modelagem")
            if not c.calcular():
                raise SystemExit(c.erro.text())
            c.ver_forcas.setChecked(True)
            c.escolher(vl.CONCRETO, anc.ELEMENTO)
            foto(f"met-10d-{tipo}-verificacao")
        c.exportador.exportar_pdf(str(saida / "met-10d-memorial.pdf"))
        os._exit(0)
    base(bp.ATRITO)
    c.escolher_item(cj.CHUMBADORES)
    foto("met-14b-modelagem")
    if not c.calcular():
        raise SystemExit(c.erro.text())
    c.ver_forcas.setChecked(True)
    c.escolher(vl.CHUMBADORES, "B3")
    foto("met-14b-verificacao")
    c.ver(cj.VON_MISES)
    foto("met-14b-tensao")
    c.ver(cj.PRESSAO)
    foto("met-14b-pressao")
    c.exportador.exportar_pdf(str(saida / "met-14b-memorial.pdf"))
    base(bp.CHAVE)
    c.modos.setCurrentIndex(0)
    c.escolher_item(cj.CORTANTE)
    foto("met-14b-chave")
    os._exit(0)          # o OpenGL sem tela trava ao fechar


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
