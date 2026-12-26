"""MT.2c: o comando no aço refaz só o lote da peça no 3D e o ícone já desenhado não se desenha outra vez."""
from __future__ import annotations


def test_icone_guardado_igual_ao_desenhado_na_hora(qtbot):
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon

    from estructo_ui.tema.qt import _MotorIcone
    motor = _MotorIcone("desfazer")
    vistos = []
    for tamanho in (QSize(16, 16), QSize(32, 32)):
        for modo in (QIcon.Mode.Normal, QIcon.Mode.Disabled, QIcon.Mode.Normal):
            guardado = motor.pixmap(tamanho, modo, QIcon.State.Off).toImage()
            assert guardado == motor._imagem(tamanho, modo).toImage()
            vistos.append(bytes(guardado.constBits()))
    assert vistos[0] == vistos[2] != vistos[1]


def test_aco_em_lotes_pequenos_e_o_comando_refaz_so_o_da_peca():
    from types import SimpleNamespace

    from estructo_ui.vista3d import renderer_vtk as rv
    r = rv.RendererVTK(ssao=False)

    def peca(k: int, tipo: str = "Barra metálica"):
        return SimpleNamespace(id=f"b{k}:1", elemento_id=f"b{k}", pavimento_id="t", tipo=tipo)
    for k in range(250):
        r.adicionar(peca(k))
    for k in range(250, 400):
        r.adicionar(peca(k, "Viga"))
    assert sorted((k, len(x.prismas)) for k, x in r.lotes.items() if k[1] == "Barra metálica") == [
        (("t", "Barra metálica", n), q) for n, q in enumerate((100, 100, 50))]
    assert len(r.lotes[("t", "Viga")].prismas) == 150                # o concreto segue num lote por pavimento e tipo
    for x in r.lotes.values():
        x.sujo = False
    r.adicionar(peca(7))                                             # mudou
    r.remover("b130:1")
    r.adicionar(peca(130))                                           # saiu e voltou (desfazer)
    assert [k[2] for k, x in r.lotes.items() if x.sujo] == [0, 1]
    assert sum(len(x.prismas) for x in r.lotes.values()) == 400
