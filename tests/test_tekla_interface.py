"""TK.1: BIM › Tekla › Importar e Enviar, com um Tekla de mentira no lugar da ligação."""
from __future__ import annotations

import pytest

from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.ponte_windows import ErroDoTekla
from estructo_ui import comandos_tekla
from estructo_ui.janelas.tekla import DialogoTekla
from tekla_de_mentira import edificio_metalico, leitura
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


class Ponte:
    """Guarda o que foi enviado e o devolve na leitura."""

    def __init__(self, envio=None, estado=None):
        self.envio, self.recebido, self.lido = envio, None, None
        self._estado = estado or {"ligado": True, "versao": "2025", "modelo": "EST-1.db1", "pasta": "C:/M/EST-1", "pecas": 12,
                                  "elementos": {"x": 12}}

    def estado(self):
        return self._estado

    def catalogo(self):
        return None

    def ler(self):
        return self.lido or leitura(self.envio or {"pecas": [], "malha": MALHA})

    def gravar(self, dados):
        self.recebido = dados
        return {"criadas": len(dados["pecas"]), "atualizadas": 0, "apagadas": 0, "fora_do_estructo": ["V9"], "avisos": ["um aviso"],
                "tekla": {"modelo": "EST-1.db1"}}


MALHA = dict.fromkeys(("x", "y", "z", "rotulo_x", "rotulo_y", "rotulo_z"), "")


@pytest.fixture
def janela(janela_planta, monkeypatch):  # noqa: F811
    j = janela_planta[0]
    j.mostrado = []
    j.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": j.mostrado.append((titulo, dict(linhas), nota))
    monkeypatch.setattr(comandos_tekla, "pedir", lambda *a, **k: ("OBRA-1", False, False, False))
    j.pode_descartar_alteracoes = lambda: True
    return j


def test_comandos_registrados(janela):
    assert janela.registro.implementado("bim.importar_tekla") and janela.registro.implementado("bim.enviar_tekla")


def test_importar_abre_obra_nova(janela):
    aberta = janela.projeto
    assert comandos_tekla.importar(janela, Ponte(edificio_para_tekla(edificio_metalico())))
    assert janela.projeto is not aberta and janela.projeto.obra.nome == "OBRA-1"
    novo = janela.projeto.edificios[0]
    esperado = edificio_metalico()
    assert len(novo.pilares) == len(esperado.pilares) and len(novo.barras_metalicas) == len(esperado.barras_metalicas)
    titulo, linhas, nota = janela.mostrado[-1]
    assert titulo == "Importar do Tekla: OBRA-1" and "cargas" in linhas["Aviso 1"] and "EST-1" not in titulo
    assert "obra nova" in nota


def test_importar_sem_descartar_mantem_a_obra(janela):
    aberta = janela.projeto
    janela.pode_descartar_alteracoes = lambda: False
    assert not comandos_tekla.importar(janela, Ponte(edificio_para_tekla(edificio_metalico())))
    assert janela.projeto is aberta


def test_falha_do_tekla_e_explicada_e_nada_muda(janela):
    aberta, ponte = janela.projeto, Ponte()

    def falha(*_):
        raise ErroDoTekla("O Tekla não respondeu.")
    ponte.ler = ponte.gravar = falha
    assert not comandos_tekla.importar(janela, ponte) and not comandos_tekla.enviar(janela, ponte)
    assert janela.projeto is aberta
    assert [list(linhas.values()) for _, linhas, _ in janela.mostrado] == [["O Tekla não respondeu."]] * 2


def test_enviar_manda_o_edificio_de_trabalho(janela, monkeypatch):
    ponte, e = Ponte(), janela._edificio_de_trabalho()
    assert comandos_tekla.enviar(janela, ponte)
    assert ponte.recebido["pecas"] == edificio_para_tekla(e)["pecas"] and ponte.recebido["apagar_sobras"] is False
    titulo, linhas, nota = janela.mostrado[-1]
    assert "Já estavam no Tekla" not in linhas
    assert linhas["Modelo no Tekla"] == "EST-1" and linhas["Peças criadas"] == str(len(ponte.recebido["pecas"]))
    assert linhas["Aviso 1"] == "um aviso" and linhas["Aviso 2"].startswith("1 peça(s) enviadas antes")
    assert "salve-o no Tekla" in nota
    monkeypatch.setattr(comandos_tekla, "pedir", lambda *a, **k: None)
    assert not comandos_tekla.enviar(janela, ponte)


def test_enviar_com_as_armaduras(janela, monkeypatch):
    from estructo.tekla import armaduras as arm
    ponte, e = Ponte(), janela._edificio_de_trabalho()
    comandos_tekla.enviar(janela, ponte)
    assert "armaduras" not in ponte.recebido                                    # só a pedido
    peca = next(p for p in ponte.recebido["pecas"] if p["tipo"] == "Viga")
    grupo = {"nome": "N1", "espacos": [100.0] * 9}
    monkeypatch.setattr(comandos_tekla, "pedir", lambda *a, **k: ("OBRA-1", False, False, True))
    monkeypatch.setattr(arm, "armaduras_do_edificio", lambda _e, _d=None: ([], ["V9: sem armadura 3D"]))
    monkeypatch.setattr(arm, "armaduras_para_tekla", lambda *_a: (
        [{"id": peca["id"], "nome": "V1", "marca": "m", "barras": [grupo]}, {"id": "outra", "nome": "V7", "marca": "m", "barras": [grupo]}], []))
    gravar = ponte.gravar
    ponte.gravar = lambda dados: {**gravar(dados), "armaduras": {"pecas": 1, "iguais": 0, "grupos": 1, "barras": 10}}
    assert comandos_tekla.enviar(janela, ponte)
    assert [a["id"] for a in ponte.recebido["armaduras"]] == [peca["id"]]
    _titulo, linhas, _nota = janela.mostrado[-1]
    assert linhas["Armaduras"] == "10 barras em 1 grupo(s)"
    assert linhas["Aviso 1"] == "V9: sem armadura 3D" and linhas["Aviso 2"].startswith("As armaduras de V7 não foram")


def test_opcao_das_armaduras_pede_detalhamento(qtbot):
    from pathlib import Path

    from estructo.modelo import arquivo
    detalhado = arquivo.abrir(Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    for e, pode in ((edificio_metalico(), False), (detalhado, True)):
        d = DialogoTekla("enviar", Ponte(), e)
        qtbot.addWidget(d)
        assert d.armaduras.isEnabled() is pode and not d.armaduras.isChecked()


def test_reenvio_diz_o_que_ficou_como_no_tekla(janela):
    e = janela._edificio_de_trabalho()
    ponte = Ponte(edificio_para_tekla(e))
    ponte.lido = leitura(ponte.envio)
    ponte.lido["pecas"][0]["perfil"] = "999*200"
    ponte.lido["pecas"][0]["guid"] = "g0"
    assert comandos_tekla.enviar(janela, ponte)
    _titulo, linhas, _nota = janela.mostrado[-1]
    assert linhas["Aviso 1"].startswith("Mudaram no Tekla") and len(ponte.recebido["pecas"]) == len(ponte.envio["pecas"]) - 1


def test_atualizar_pelo_tekla_num_ctrl_z(janela, monkeypatch):
    e = janela._edificio_de_trabalho()
    pilar = e.pilares[0]
    ponte = Ponte(edificio_para_tekla(e))
    assert comandos_tekla.atualizar(janela, ponte) and janela.mostrado[-1][1] == {"Resultado": "nada mudou no Tekla"}
    ponte.lido = leitura(ponte.envio)
    x = pilar.x
    for p in ponte.lido["pecas"]:
        if p["id"].startswith(pilar.id):
            for q in (*p["linha"], p["inicio"], p["fim"]):
                q[0] += 50.0
            p["linha"] = [[*q] for q in (p["inicio"], p["fim"])]
    perguntas = []
    monkeypatch.setattr(comandos_tekla, "confirmar", lambda j, titulo, plano: perguntas.append(plano.linhas) or (set() if len(perguntas) > 1 else None))
    assert not comandos_tekla.atualizar(janela, ponte) and e.pilares[0].x == x      # «Cancelar» na lista
    assert comandos_tekla.atualizar(janela, ponte)
    assert e.pilares[0].x == pytest.approx(x + 0.05)
    assert [r for r, _t in perguntas[1]] == ["Resultado", "Muda"]
    janela.grupo_desfazer.undo()
    assert e.pilares[0].x == x


def test_armadura_mudada_no_tekla_vem_e_o_reenvio_nao_a_troca(janela, monkeypatch):
    """TK.4c: a bitola mudada no Tekla fica no reenvio, entra no detalhe pelo «Atualizar» e sai com um Ctrl+Z."""
    from pathlib import Path

    from estructo.modelo import arquivo
    from tekla_de_mentira import armaduras_lidas
    projeto = arquivo.abrir(Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr")
    e = projeto.edificios[0]
    e.documentos = [d for d in e.documentos if d.nome == "S3"]
    assert janela.comandos_modelador.abrir_obra_importada(projeto)
    ponte = Ponte()
    monkeypatch.setattr(comandos_tekla, "pedir", lambda *a, **k: ("OBRA-1", False, False, True))
    assert comandos_tekla.enviar(janela, ponte) and ponte.recebido["armaduras"]
    ponte.lido = leitura(ponte.recebido)
    ponte.lido["armaduras"] = armaduras_lidas(ponte.recebido["armaduras"])
    for p in ponte.lido["pecas"]:
        p["guid"] = p["id"]
    for r in ponte.lido["armaduras"]:
        r["bitola"] = "16" if r["nome"] == "N1" else r["bitola"]
    assert comandos_tekla.enviar(janela, ponte) and ponte.recebido["armaduras"] == []
    assert any(str(v).startswith("As armaduras de S3 mudaram no Tekla") for v in janela.mostrado[-1][1].values())
    monkeypatch.setattr(comandos_tekla, "confirmar", lambda j, titulo, plano: set())
    assert comandos_tekla.atualizar(janela, ponte)

    def bitolas():
        return {o.ferro.bitola for o in e.documentos[0].objetos if o.ferro is not None and o.ferro.marca == 1}
    assert bitolas() == {16.0}
    janela.grupo_desfazer.undo()
    assert bitolas() == {12.5}


def test_apagado_no_tekla_sai_daqui_so_se_marcado(janela, monkeypatch):
    e = janela._edificio_de_trabalho()
    ponte = Ponte(edificio_para_tekla(e))
    assert comandos_tekla.atualizar(janela, ponte) and e.ponte_tekla["pecas"]      # a primeira comparação liga as peças
    viga = next(v for p in e.pavimentos for v in p.vigas)
    ponte.lido = leitura(ponte.envio)
    ponte.lido["pecas"] = [p for p in ponte.lido["pecas"] if not p["id"].startswith(viga.id)]
    antes, marcar = e.ponte_tekla, set()
    vistos = []
    monkeypatch.setattr(comandos_tekla, "confirmar", lambda j, titulo, plano: vistos.append(plano.apagados) or set(marcar))
    comandos_tekla.atualizar(janela, ponte)
    assert list(vistos[0].values()) == [viga.id] and any(v.id == viga.id for p in e.pavimentos for v in p.vigas)
    marcar.add(viga.id)
    assert comandos_tekla.atualizar(janela, ponte)
    assert not any(v.id == viga.id for p in e.pavimentos for v in p.vigas) and e.ponte_tekla != antes
    janela.grupo_desfazer.undo()
    assert any(v.id == viga.id for p in e.pavimentos for v in p.vigas) and e.ponte_tekla == antes


def test_enviar_guarda_as_pecas_no_projeto(janela):
    e, ponte = janela._edificio_de_trabalho(), Ponte()

    def gravar(dados):
        return {"criadas": len(dados["pecas"]), "atualizadas": 0, "mapa": {p["id"]: f"g{k}" for k, p in enumerate(dados["pecas"])}, "tekla": {}}
    ponte.gravar = gravar
    assert comandos_tekla.enviar(janela, ponte)
    assert len(e.ponte_tekla["envios"]) == 1 and {d["envio"] for d in e.ponte_tekla["pecas"].values()} == set(e.ponte_tekla["envios"])
    assert janela.ha_alteracoes()


@pytest.mark.parametrize("estado,importa,envia,aviso", [
    ({"ligado": False}, False, False, "Abra o Tekla"),
    ({"ligado": True, "versao": "2025", "modelo": ""}, False, False, "Abra o Tekla"),
    ({"ligado": True, "versao": "2025", "modelo": "M.db1", "pecas": 0, "elementos": {}}, False, True, ""),
    ({"ligado": True, "versao": "2025", "modelo": "M.db1", "pecas": 5, "elementos": {"x": 2}}, True, True, "5 peça(s) que não são deste edifício"),
])
def test_janela_so_libera_com_modelo_aberto(qtbot, estado, importa, envia, aviso):
    for modo, libera in (("importar", importa), ("enviar", envia)):
        d = DialogoTekla(modo, Ponte(estado=estado), edificio_metalico())
        qtbot.addWidget(d)
        assert not d.concluir.isEnabled()
        d.verificar()
        assert d.concluir.isEnabled() is libera
        if modo == "enviar":
            assert aviso in d.aviso.text()
        elif libera:
            assert d.nome.text() == "M"


def test_segundo_envio_do_mesmo_edificio_nao_avisa_de_dobro(qtbot):
    e = edificio_metalico()
    d = DialogoTekla("enviar", Ponte(estado={"ligado": True, "modelo": "M.db1", "pecas": 3, "elementos": {e.pilares[0].id: 3}}), e)
    qtbot.addWidget(d)
    d.verificar()
    assert not d.aviso.text() and d.pecas.text() == "3, sendo 3 do Estructo"


def test_lista_do_que_vem_do_tekla_tem_aplicar(qtbot):
    from PySide6.QtWidgets import QPushButton

    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    d = JanelaResultadoConsulta("t", [("Muda", "V1")], confirmar="Aplicar")
    qtbot.addWidget(d)
    d.findChild(QPushButton, "confirmarConsulta").click()
    assert d.result() == JanelaResultadoConsulta.DialogCode.Accepted


def test_lista_com_apagados_vem_desmarcada(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QPushButton

    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    d = JanelaResultadoConsulta("t", [("Resultado", "x"), ("Apagado no Tekla", "viga V1")], confirmar="Aplicar", marcar={1: "v1"}, sem_marcas=False)
    qtbot.addWidget(d)
    botao = d.findChild(QPushButton, "confirmarConsulta")
    assert d.marcados() == set() and not botao.isEnabled()
    d.tabela.item(1, 1).setCheckState(Qt.CheckState.Checked)
    assert d.marcados() == {"v1"} and botao.isEnabled()


def test_janela_explica_a_falha(qtbot):
    ponte = Ponte()

    def falha():
        raise ErroDoTekla("O Tekla Structures não está instalado neste computador.")
    ponte.estado = falha
    d = DialogoTekla("importar", ponte)
    qtbot.addWidget(d)
    d.verificar()
    assert "não está instalado" in d.aviso.text() and not d.concluir.isEnabled()
