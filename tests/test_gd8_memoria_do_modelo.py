"""GD.8 (14/12/2026): na `folha.memoria`, o que só depende dos elementos e dos documentos (a fôrma importada mudou, as
linhas da relação do aço de cada documento) continua guardado quando a diferença aplicada só mexe em vistas, e é
esquecido quando mexe em outra coisa. Oráculo: o mesmo resultado sem a memória (a conta direta)."""
from __future__ import annotations

from estructo.desenho import folha as fl
from estructo.modelo import comandos as cm


class _E:
    def __init__(self, tipo):
        self.tipo = tipo


def _dif(*tipos):
    return cm.Diferenca("t", "e", criados=tuple(_E(t) for t in tipos))


def test_diferenca_so_de_vistas_mantem_o_guardado_do_modelo():
    with fl.memoria():
        fl._guardado_do_modelo()["x"] = 1
        fl._guardado()["y"] = 2
        fl.esquecer({"VistaFolha"})
        assert fl._guardado_do_modelo() == {"x": 1} and fl._guardado() == {}
        fl.esquecer(set())                          # diferença vazia: nada mudou no modelo
        assert fl._guardado_do_modelo() == {"x": 1}
        fl.esquecer({"VistaFolha", "DocumentoDesenho"})
        assert fl._guardado_do_modelo() == {}
        fl._guardado_do_modelo()["x"] = 1
        fl.esquecer()                               # sem tipos: tudo
        assert fl._guardado_do_modelo() == {}
    assert fl._guardado_do_modelo() is None


def test_relacao_do_aco_igual_com_e_sem_memoria_e_refeita_ao_mudar_o_documento():
    from estructo.desenho import relacao_prancha as rp
    from tests.test_relacao_prancha_p7d import _ferro, _montar
    ed, folha = _montar()
    sem = (rp.relacao(ed, folha.id), rp.resumo(ed, folha.id))
    with fl.memoria():
        assert (rp.relacao(ed, folha.id), rp.resumo(ed, folha.id)) == sem
        assert (rp.relacao(ed, folha.id), rp.resumo(ed, folha.id)) == sem       # da memória
        # o documento muda por um comando: a parte dele é contada de novo
        s1 = next(d for d in ed.documentos if d.nome == "Sapata S1")
        import copy
        depois = copy.deepcopy(s1)
        depois.objetos.append(_ferro(3, 12.5, 4, 200))
        cm.aplicar(ed, cm.Diferenca("t", ed.id, alterados=(cm.Entrada(s1.id, "DocumentoDesenho", "", antes=s1,
                                                                              depois=depois),)))
        com = rp.relacao(ed, folha.id)
    assert com == rp.relacao(ed, folha.id) and len(com[1].linhas) == 3
