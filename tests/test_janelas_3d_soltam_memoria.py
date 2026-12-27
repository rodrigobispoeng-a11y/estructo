"""27/12/2026: a janela 3D fechada sai da memória. O VTK guardava os observadores do cubo de navegação e dos gestos, e por
eles a vista, a malha e o resultado da calculadora de ligação metálica, até o programa sair (`estructo_ui.observadores_vtk`)."""
from __future__ import annotations

import gc
import weakref

import pytest
from PySide6.QtCore import QCoreApplication, QEvent

from estructo_ui.observadores_vtk import fraco, soltar_na_destruicao


def _assentar(qapp) -> None:
    for _ in range(4):
        qapp.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.collect()


def _vista(nome: str):
    if nome == "modelo":
        from estructo_ui.vista3d.widget import Vista3D
        return Vista3D()
    if nome == "esforcos":
        from estructo_ui.janelas.visualizador_esforcos import VistaEsforcos
        return VistaEsforcos()
    if nome == "bloco":
        from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
        return Vista3DBloco()
    if nome == "campo":
        from estructo_ui.blocos.campo_tensoes import Vista3DCampo
        return Vista3DCampo()
    if nome == "mef":
        from estructo_ui.mef.vista import LIVRE, VistaMEF
        return VistaMEF(LIVRE)
    from estructo_ui.janelas.vista_ligacao import VistaLigacao
    return VistaLigacao()


@pytest.mark.parametrize("nome", ["modelo", "esforcos", "bloco", "campo", "mef", "ligacao"])
def test_vista_3d_fechada_sai_da_memoria(qapp, nome):
    v = _vista(nome)
    ref = weakref.ref(v)
    _assentar(qapp)
    v.close()
    v.deleteLater()
    del v
    _assentar(qapp)
    assert ref() is None


def test_calculadora_de_ligacao_fechada_no_programa_sai_com_o_resultado(qtbot, qapp):
    from estructo.aco import ligacao_tipos as lt
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.ligacao_metalica")
    c = j._calculadora_ligacao_metalica
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPA_SIMPLES))
    c.elemento.setValue(c.elemento.maximum())
    assert c.calcular(), c.erro.text()
    refs = [weakref.ref(x) for x in (c, c.vista, c.resultado)]
    _assentar(qapp)
    c.close()
    del c
    qapp.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert refs[2]() is None                                                                # o resultado não espera a coleta
    _assentar(qapp)
    assert [r() for r in refs] == [None] * 3 and j._calculadora_ligacao_metalica is None
    j.registro.executar("calculadora.ligacao_metalica")                                     # e o botão abre outra
    outra = j._calculadora_ligacao_metalica
    assert outra.isVisible() and outra.resultado is None
    outra.close()


def test_principal_descartada_com_a_calculadora_aberta_sai_da_memoria(qapp):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    j.registro.executar("calculadora.ligacao_metalica")
    ref = weakref.ref(j)
    _assentar(qapp)
    j.close()
    j.deleteLater()
    del j
    _assentar(qapp)
    assert ref() is None


def test_observador_fraco_chama_enquanto_o_objeto_vive():
    from vtkmodules.vtkRenderingCore import vtkCamera

    class Dono:
        eventos: list = []

        def com(self, _obj, evento):
            self.eventos.append(evento)

        def sem(self):
            self.eventos.append("sem")
    cam, dono = vtkCamera(), Dono()
    cam.AddObserver("ModifiedEvent", fraco(dono.com))
    cam.AddObserver("ModifiedEvent", fraco(dono.sem, com_args=False))
    cam.Modified()
    assert sorted(Dono.eventos) == ["ModifiedEvent", "sem"]
    del dono
    cam.Modified()
    assert len(Dono.eventos) == 2


def test_widget_destruido_tira_os_observadores_do_vtk(qapp):
    from PySide6.QtWidgets import QWidget
    from vtkmodules.vtkRenderingCore import vtkCamera, vtkRenderWindow
    from vtkmodules.vtkRenderingUI import vtkGenericRenderWindowInteractor

    class Interator(QWidget):                                # o contrato do QVTKRenderWindowInteractor, que pede OpenGL
        def __init__(self) -> None:
            super().__init__()
            self._Iren, self.janela = vtkGenericRenderWindowInteractor(), vtkRenderWindow()

        def GetRenderWindow(self):  # noqa: N802 (nome do VTK)
            return self.janela
    w, cam = Interator(), vtkCamera()
    objetos = [w._Iren, w.janela, cam]
    for o in objetos:
        o.AddObserver("ModifiedEvent", lambda *_: None)
    soltar_na_destruicao(w, cam)
    assert all(o.HasObserver("ModifiedEvent") for o in objetos)
    w.deleteLater()
    _assentar(qapp)
    assert not any(o.HasObserver("ModifiedEvent") for o in objetos)
