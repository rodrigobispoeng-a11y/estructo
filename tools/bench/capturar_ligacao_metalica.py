"""Capturas da calculadora «Ligação metálica», com o 3D composto na janela: placa de base (MET.14b), nó de treliça (MET.14c),
chumbadores em J, parabolt e químico (MET.10d), rigidez com flambagem (MET.15), viga na alma e em outra viga (MET.14f), a animação (MET.13c) e os
enrijecedores e cortes livres (MET.13d).

Uso: python tools/bench/capturar_ligacao_metalica.py <pasta de saída> base|trelica|banzo|apoios|dois_lados|portico|variavel|chumbadores|rigidez|animacao|livres. Sem tela (Linux): xvfb-run -a -s "-screen 0 1920x1200x24".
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
from estructo.aco import ligacao_portico as po  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_livres as cl  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_metalica as cj  # noqa: E402
from estructo_ui.janelas import vista_ligacao as vl  # noqa: E402
from estructo_ui.tema import qt as tema  # noqa: E402


def main(saida: Path, qual: str) -> None:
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
