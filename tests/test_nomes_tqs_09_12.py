"""OBRA-3 R02 (cartão do Eng. Rodrigo, 09/12/2026, «Usar o nome do TQS»): as plantas e os detalhes mostram o título
próprio do TQS (VP101 da V901, PB4 do P904), como as pranchas do escritório; o nome (número do LDF) continua sendo a
chave da ponte. Oráculos à mão."""
from types import SimpleNamespace as NS

from estructo.modelo.elementos import Viga, nome_exibido, nomes_exibidos


def test_nome_exibido_e_o_titulo_do_tqs():
    assert nome_exibido(Viga("V901", titulo_tqs="VP101")) == "VP101"
    assert nome_exibido(Viga("V12")) == "V12"
    pil = NS(nome="P904", titulo_tqs="PB4")
    ed = NS(pilares=[pil, NS(nome="P1", titulo_tqs="")],
            pavimentos=[NS(vigas=[Viga("V901", titulo_tqs="VP101"), Viga("V1")])])
    assert nomes_exibidos(ed) == {"P904": "PB4", "V901": "VP101"}


def test_entrada_da_viga_traduz_os_rotulos():
    from estructo.vigas.entrada import VigaEntrada
    ent = VigaEntrada("v", "V15", 0.14, 0.3, 5.0, (), (), rotulos=(("P904", "PB4"),))
    assert ent.rotulo("P904") == "PB4" and ent.rotulo("P3") == "P3"


def test_importacao_guarda_o_titulo_da_viga():
    import inspect

    from estructo.tqs import importar_ldf
    assert "titulo_tqs=v.titulo" in inspect.getsource(importar_ldf)
