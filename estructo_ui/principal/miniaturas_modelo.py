"""Miniaturas estáticas do modelo nos «Itens da pasta» (pedido do Eng. Rodrigo, 26/11/2026, thread «Padronizar view
cube nas janelas 3D»): o item «Estrutura 3D» do edifício mostra a vista 3D do próprio edifício e a «Planta de formas»
de cada pavimento mostra a planta dele, no lugar do esquema fixo.

A miniatura é estática: nasce quando o 3D do edifício ou a planta do pavimento é aberto e é refeita sempre que o
projeto é salvo. Fica na memória e, para o projeto já salvo em arquivo, numa pasta do usuário (fora do `.estr`, que
não muda de formato), uma subpasta por arquivo de projeto. Sem miniatura guardada, o item segue com o esquema fixo.

O desenho é fora da tela: a cena 3D do edifício (o mesmo estilo do Início, isométrica, sem cubo nem barras) e uma
planta de lançamento do pavimento (a mesma da janela do modelador, enquadrada), cada uma do tamanho da miniatura.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

LARGURA, ALTURA = 288, 216           # px gravados: 2× o ícone de 144 × 108 da lista (telas de alta densidade)
PASTA_BASE: Path | None = None       # None: pasta de dados do usuário (os testes apontam para uma temporária)


def chave_edificio(edificio_id: str) -> str:
    return f"edificio-{edificio_id}"


def chave_pavimento(edificio_id: str, pavimento_id: str) -> str:
    return f"pavimento-{edificio_id}-{pavimento_id}"


def chave_da_origem(origem: tuple) -> str | None:
    """("edificio", id) ou ("pavimento", id do edifício, id do pavimento) → chave; outro nó: None."""
    if len(origem) == 2 and origem[0] == "edificio":
        return chave_edificio(origem[1])
    if len(origem) == 3 and origem[0] == "pavimento":
        return chave_pavimento(origem[1], origem[2])
    return None


def _pasta_base() -> Path:
    if PASTA_BASE is not None:
        return Path(PASTA_BASE)
    from PySide6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return Path(base or Path.home() / ".estructo") / "miniaturas"


def _nome_arquivo(chave: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", chave) + ".png"


class MiniaturasModelo:
    """Guarda das miniaturas do projeto aberto: memória + pasta do arquivo do projeto (quando já salvo)."""

    def __init__(self) -> None:
        self._memoria: dict[str, QImage] = {}
        self._pasta: Path | None = None

    # ------------------------------------------------------------------ projeto
    def definir_projeto(self, caminho: str | None) -> None:
        """Projeto novo ou aberto: esquece as da memória e passa a ler as do arquivo."""
        self._memoria.clear()
        self._pasta = self.pasta_do_projeto(caminho)

    @staticmethod
    def pasta_do_projeto(caminho: str | None) -> Path | None:
        if not caminho:
            return None
        ident = hashlib.sha1(str(Path(caminho).resolve()).lower().encode("utf-8")).hexdigest()[:16]
        return _pasta_base() / ident

    def projeto_salvo_em(self, caminho: str) -> None:
        """Salvar (ou Salvar como): as miniaturas passam a ser do arquivo salvo."""
        nova = self.pasta_do_projeto(caminho)
        if nova != self._pasta:
            antigas = {c: self.obter_imagem(c) for c in self.chaves()}
            self._pasta = nova
            for c, img in antigas.items():
                if img is not None:
                    self.guardar(c, img)

    # ------------------------------------------------------------------ leitura e gravação
    def chaves(self) -> set[str]:
        out = set(self._memoria)
        if self._pasta is not None and self._pasta.is_dir():
            out |= {p.stem for p in self._pasta.glob("*.png")}
        return out

    def obter_imagem(self, chave: str) -> QImage | None:
        img = self._memoria.get(chave)
        if img is None and self._pasta is not None:
            arq = self._pasta / _nome_arquivo(chave)
            if arq.is_file():
                lida = QImage(str(arq))
                if not lida.isNull():
                    self._memoria[chave] = img = lida
        return img

    def obter(self, chave: str, largura: int, altura: int) -> QPixmap | None:
        """A miniatura no tamanho pedido (px lógicos), nítida em tela de alta densidade; None se não há."""
        img = self.obter_imagem(chave)
        if img is None:
            return None
        k = 2
        pix = QPixmap.fromImage(img.scaled(largura * k, altura * k, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
        pix.setDevicePixelRatio(k)
        return pix

    def guardar(self, chave: str, img: QImage) -> None:
        self._memoria[chave] = img
        if self._pasta is not None:
            try:
                self._pasta.mkdir(parents=True, exist_ok=True)
                img.save(str(self._pasta / _nome_arquivo(chave)), "PNG")
            except OSError:
                pass               # sem gravar: fica só na memória até a próxima vez


# --- desenho fora da tela ---------------------------------------------------------------------------------------------
def imagem_3d(edificio, escuro: bool = False, largura: int = LARGURA, altura: int = ALTURA,
              cena_pronta=None) -> QImage | None:
    """A vista 3D isométrica do edifício inteiro, no estilo do projeto, fora da tela. `cena_pronta`: a cena de uma
    vista 3D aberta do mesmo edifício, cujos prismas já recortados servem sem refazer a conta (fluidez, 11/12/2026)."""
    desenho = preparar_3d(edificio, escuro, largura, altura, cena_pronta)
    return desenho() if desenho is not None else None


class _RetratoDoEdificio:
    """IU.F42: o que a cena da miniatura ainda lê do edifício depois de montada (id e pavimentos, para os estados de
    `Cena3D.estados_pavimentos`), copiado na linha da interface: o desenho, noutra linha, não toca no modelo, que o
    usuário pode estar editando."""
    __slots__ = ("id", "pavimentos")

    def __init__(self, edificio) -> None:
        from types import SimpleNamespace
        self.id = edificio.id
        self.pavimentos = tuple(SimpleNamespace(id=p.id, cota=p.cota) for p in edificio.pavimentos)


def preparar_3d(edificio, escuro: bool = False, largura: int = LARGURA, altura: int = ALTURA,
                cena_pronta=None):
    """IU.F42 (11/12/2026): a parte de `imagem_3d` que lê o modelo ou a cena aberta, na linha da interface (OBRA-7:
    ~20 ms com a cena pronta). Devolve `desenho()` → QImage, que não lê mais nada do modelo nem da cena aberta e pode
    rodar noutra linha (`DesenhoEmSegundoPlano`); None sem o VTK. O desenho é o mesmo de antes, pixel a pixel: a
    única troca é a ordem das contas do VTK, que agora saem dentro do `Update` do filtro de imagem (o VTK solta o
    GIL ali e a tela segue respondendo); antes o `Render` e o `ResetCameraClippingRange` seguravam a linha da
    interface ~0,7 s logo depois de salvar a OBRA-7."""
    try:
        import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
        from vtkmodules.vtkRenderingCore import vtkRenderWindow
    except ImportError:
        return None
    from estructo.cena3d import Cena3D
    from estructo_ui.tema import CORES
    from estructo_ui.vista3d.renderer_vtk import COR_FUNDO, RendererVTK
    from estructo_ui.vista3d.widget import Vista3D, _rgb

    janela = vtkRenderWindow()          # só o objeto: o contexto do OpenGL nasce no primeiro desenho, na linha dele
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(0)
    janela.SetSize(largura, altura)
    try:
        r = RendererVTK(janela, ssao=False)
        # regra 14: no claro, o cinza #EEEEEE do Trimble, igual à vista 3D do Início
        r.fundos_do_tema = (COR_FUNDO, _rgb(CORES.fundo_vista_escuro))
        r.definir_fundo_escuro(escuro)
        cena = Cena3D(r)
        cena.definir_estilo(Vista3D.estilo_projeto)
        if cena_pronta is not None and cena_pronta.edificio is edificio:
            cena.carregar_como(cena_pronta)
        else:
            cena.carregar(edificio)
        cena.definir_modo("edificio", None)
        cena.edificio = _RetratoDoEdificio(edificio)
    except BaseException:
        janela.Finalize()
        raise
    return lambda: _desenhar_3d(janela, r, cena)


def _desenhar_3d(janela, r, cena) -> QImage | None:
    """IU.F42: o desenho da cena já montada, em qualquer linha (sem Qt além do QImage, que é reentrante)."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    from estructo.prioridade import ceder
    try:
        ceder()                                       # M11: tela ocupada, a miniatura espera
        cena.vista_padrao("iso")
        r.atualizar()
        ceder()
        r.ren.GetActiveCamera().Zoom(1.12)            # a miniatura é pequena: o edifício ocupa o quadro
        # as malhas (arestas, silhuetas dos curvos) ficam prontas por `Update`, com o GIL solto; o
        # `ResetCameraClippingRange` só mede as caixas delas
        atores = r.ren.GetActors()
        atores.InitTraversal()
        for _ in range(atores.GetNumberOfItems()):
            mapeador = atores.GetNextActor().GetMapper()
            algoritmo = mapeador.GetInputAlgorithm() if mapeador is not None else None
            if algoritmo is not None:
                algoritmo.Update()
        r.ren.ResetCameraClippingRange()
        f = vtkWindowToImageFilter()
        f.SetInput(janela)
        f.ReadFrontBufferOff()
        f.Update()                                    # o desenho (Render) sai aqui, com o GIL solto
        dados = f.GetOutput()
        w, h, _ = dados.GetDimensions()
        arr = vtk_to_numpy(dados.GetPointData().GetScalars()).reshape(h, w, -1)[::-1].copy()
        formato = QImage.Format.Format_RGB888 if arr.shape[2] == 3 else QImage.Format.Format_RGBA8888
        return QImage(arr.data, w, h, w * arr.shape[2], formato).copy()
    finally:
        janela.Finalize()


# o que muda as figuras da planta (`VistaPlanta._figuras_do_pavimento`): igual nas duas vistas, as figuras servem
_CONFIGURACAO_DAS_FIGURAS = ("pavimento_ativo", "vizinhos", "escala_vista", "modo_plotagem", "locacao_conjunta",
                             "forma_sem_locacao")


def imagem_planta(edificio, pavimento_id: str, escuro: bool = False, largura: int = LARGURA,
                  altura: int = ALTURA, plantas_abertas=()) -> QImage | None:
    """A planta de lançamento do pavimento (a do modelador), enquadrada, fora da tela. `plantas_abertas`: as vistas de
    planta abertas; a do mesmo edifício e pavimento, com a mesma configuração, empresta as figuras já calculadas
    (fluidez, 11/12/2026: a miniatura refazia a planta inteira logo depois de trocar de pavimento)."""
    from estructo_ui.planta.passos import esgotar
    return esgotar(passos_da_imagem_planta(edificio, pavimento_id, escuro, largura, altura, plantas_abertas))


def passos_da_imagem_planta(edificio, pavimento_id: str, escuro: bool = False, largura: int = LARGURA,
                            altura: int = ALTURA, plantas_abertas=()):
    """`imagem_planta` em passos (gerador; a imagem é o valor de retorno). Item 7 do 3º ranking (13/12/2026): a
    miniatura da OBRA-7 parava a tela ~1 s de uma vez; o Início anda alguns milissegundos por volta do laço de
    eventos. Fechar o gerador no meio larga a vista fora da tela."""
    from estructo_ui.planta.vista import VistaPlanta
    if not any(p.id == pavimento_id for p in edificio.pavimentos):
        return None
    from PySide6.QtWidgets import QApplication
    vista = VistaPlanta(None, escuro)
    try:
        vista.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        vista.grade_ligada = False                   # só o modelo: sem a grade e sem os eixos da origem
        vista.eixos_ligados = False
        for barra in (vista.canvas.setHorizontalScrollBarPolicy, vista.canvas.setVerticalScrollBarPolicy):
            barra(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        vista.resize(largura, altura)
        vista.show()
        QApplication.processEvents()
        vp = vista.canvas.viewport().size()              # a barra da planta come uma parte da altura
        vista.resize(largura + largura - vp.width(), altura + altura - vp.height())
        QApplication.processEvents()
        yield
        figuras = _figuras_emprestadas(vista, edificio, pavimento_id, plantas_abertas)
        # o mesmo que `carregar` (vista nova: nada guardado), com o redesenho em passos
        vista.edificio, vista.pavimento_ativo = edificio, pavimento_id
        yield from vista._passos_de_redesenhar(figuras)
        vista.enquadrar()
        vista._enquadrar_pendente = True
        vista.enquadrar()
        img = vista.canvas.viewport().grab().toImage()
        return img.scaled(largura, altura, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation) if img.size() != (largura, altura) else img
    finally:
        vista.hide()
        vista.deleteLater()


def _figuras_emprestadas(vista, edificio, pavimento_id: str, plantas_abertas) -> list | None:
    for planta in plantas_abertas:
        try:
            if (planta.edificio is edificio and planta.pavimento_ativo == pavimento_id and planta.figuras
                    and not planta.modo_plotagem
                    and all(getattr(planta, a, None) == (pavimento_id if a == "pavimento_ativo" else getattr(vista, a, None))
                            for a in _CONFIGURACAO_DAS_FIGURAS)):
                return list(planta.figuras)
        except RuntimeError:                              # vista já destruída pelo Qt
            continue
    return None
