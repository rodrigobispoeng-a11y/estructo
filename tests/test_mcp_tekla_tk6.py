"""TK.6: a ponte com o Tekla pela IA, com um Tekla de mentira. O que muda algo só acontece com a pessoa, em qualquer nível.

Sem conta nova: o oráculo é o modelo guardado antes e depois de cada pedido, e o pilar andado 0,05 m à mão na leitura.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.tekla import ponte_windows
from estructo.tekla.enviar import edificio_para_tekla
from estructo_ui import comandos_tekla
from estructo_ui.janelas.tekla import DialogoTekla
from tekla_de_mentira import edificio_metalico, leitura
from tests.test_mcp_m2a import _rodar
from tests.test_mcp_m2b import _em_thread

ESCREVEM = ("tekla_importar", "tekla_atualizar", "tekla_enviar")


class Ponte:
    def __init__(self, envio):
        self.aberto = {"ligado": True, "versao": "2025", "modelo": "EST-1.db1", "pasta": "C:/M/EST-1", "pecas": 3, "elementos": {"x": 2}}
        self.lido = leitura(envio)
        self.gravados = []

    def estado(self):
        return dict(self.aberto)

    def catalogo(self):
        return None

    def ler(self):
        return {**self.lido, "tekla": dict(self.aberto)}

    def gravar(self, dados):
        if dados["esperado"] != {k: self.aberto[k] for k in ("modelo", "pasta")}:         # o que a ponte em C# confere
            raise ponte_windows.ErroDoTekla("O modelo aberto no Tekla mudou depois da confirmação.")
        self.gravados.append(dados)
        return {"criadas": len(dados["pecas"]), "atualizadas": 0, "apagadas": 0, "fora_do_estructo": [], "avisos": [],
                "tekla": dict(self.aberto)}


def _projeto():
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    return projeto, adicionar_edificio(projeto, edificio_metalico())


def _mover_pilar(ponte, pilar, dx=50.0):
    """O pilar anda `dx` mm em x no modelo do Tekla."""
    for p in ponte.lido["pecas"]:
        if p["id"].startswith(pilar.id):
            for q in (*p["linha"], p["inicio"], p["fim"]):
                q[0] += dx
            p["linha"] = [[*q] for q in (p["inicio"], p["fim"])]


def test_sem_tela_so_le(monkeypatch):
    projeto, e = _projeto()
    ponte = Ponte(edificio_para_tekla(e))
    for nome in ("estado", "catalogo", "ler", "gravar"):
        monkeypatch.setattr(ponte_windows, nome, getattr(ponte, nome))
    servidor = criar_servidor(ss.Sessao(projeto, nivel=ss.NIVEL_EXECUCAO))
    (estado, erro), (igual, erro2) = _rodar(servidor, ("tekla_estado", {}), ("tekla_comparar", {}))
    assert not erro and estado == {"aberto": True, "versao": "2025", "modelo": "EST-1", "pecas": 3, "pecas_do_estructo": 2}
    assert not erro2 and igual["linhas"] == [["Resultado", "nada mudou no Tekla"]] and igual["modelo"] == "EST-1"
    x = e.pilares[0].x
    _mover_pilar(ponte, e.pilares[0])
    (muda, erro), *recusas = _rodar(servidor, ("tekla_comparar", {}), *((n, {}) for n in ESCREVEM))
    assert not erro and any(rotulo == "Muda" and e.pilares[0].nome in texto for rotulo, texto in muda["linhas"])
    assert all(erro and "Estructo aberto" in r for r, erro in recusas)
    assert e.pilares[0].x == x and not ponte.gravados and projeto.registro_ia[-1]["resultado"] == ss.RECUSADA_VALIDACAO


def test_leitura_nega_o_que_muda():
    projeto, _e = _projeto()
    for r, erro in _rodar(criar_servidor(ss.Sessao(projeto, nivel=ss.NIVEL_LEITURA)), *((n, {}) for n in ESCREVEM)):
        assert erro and "nível Leitura" in r


def test_falha_do_tekla_vira_recusa(monkeypatch):
    def falha():
        raise ponte_windows.ErroDoTekla("O Tekla não respondeu.")
    monkeypatch.setattr(ponte_windows, "estado", falha)
    (r, erro), = _rodar(criar_servidor(ss.Sessao(_projeto()[0])), ("tekla_estado", {}))
    assert erro and "não respondeu" in r


@pytest.fixture
def tela(qtbot, monkeypatch):
    """O Estructo aberto no nível Execução, com a resposta da pessoa em `pessoa(dialogo) -> bool`."""
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e = _projeto()
    j.definir_projeto(projeto)
    j.ponte = j.sessao_ia.tekla.ponte = Ponte(edificio_para_tekla(e))
    j.vistos, j.pessoa, j.relatos = [], lambda d: True, []

    def exec_(d):
        j.vistos.append(d)
        return j.pessoa(d)
    monkeypatch.setattr(DialogoTekla, "exec", exec_)
    monkeypatch.setattr(comandos_tekla, "mostrar_solta", lambda _j, titulo, linhas, nota: j.relatos.append(titulo))
    j.sessao_ia.trocar_nivel(ss.NIVEL_EXECUCAO)
    url = j.sessao_ia.ligar(gravar_conexao=False)
    j.pedir_ia = lambda ferramenta, **p: _em_thread(qtbot, url, j.sessao_ia.http.token, [(ferramenta, p)])[0]
    yield j, projeto, e
    j.sessao_ia.desligar()


def test_enviar_so_com_a_pessoa_mesmo_na_execucao(tela):
    j, projeto, _e = tela
    vistas = []

    def recusa(d):
        aviso = d.findChild(type(d.aviso), "pedidoIA")
        vistas.append((aviso.text(), d.substituir.isChecked(), d.apagar.isChecked(), d.concluir.isDefault(),
                       d.botoes.button(d.botoes.StandardButton.Cancel).isDefault()))
        return False
    j.pessoa = recusa
    r, erro = j.pedir_ia("tekla_enviar", apagar_sobras=True)
    assert erro and "cancelou" in r and not j.ponte.gravados
    (texto, substituir, apagar, enter_envia, enter_cancela), = vistas
    assert "Pedido da IA" in texto and "«Enviar»" in texto and apagar and not substituir and enter_cancela and not enter_envia
    j.pessoa = lambda d: d.apagar.setChecked(False) or True            # a pessoa tira o apagar e envia
    r, erro = j.pedir_ia("tekla_enviar", apagar_sobras=True)
    assert not erro and r["modelo"] == "EST-1" and ["Modelo no Tekla", "EST-1"] in r["relatorio"]
    assert len(j.ponte.gravados) == 1 and j.ponte.gravados[0]["apagar_sobras"] is False
    assert j.relatos and projeto.registro_ia[-1]["resultado"] == ss.ACEITA


@pytest.mark.parametrize("nome", ["TESTE.db1", "teste.db1"])
def test_modelo_protegido_nunca_e_gravado(tela, nome):
    j, *_ = tela
    j.ponte.aberto["modelo"] = nome
    r, erro = j.pedir_ia("tekla_enviar")
    assert erro and "protegido" in r and not j.vistos and not j.ponte.gravados


@pytest.mark.parametrize("nome,motivo", [("TESTE.db1", "protegido"), ("OUTRO.db1", "mudou depois da confirmação")])
def test_modelo_trocado_depois_da_confirmacao_nao_e_gravado(tela, nome, motivo):
    j, *_ = tela
    j.pessoa = lambda d: j.ponte.aberto.update(modelo=nome) or True
    r, erro = j.pedir_ia("tekla_enviar")
    assert erro and motivo in r and not j.ponte.gravados


def test_modelo_trocado_entre_a_leitura_e_a_gravacao(tela):
    j, *_ = tela
    ler = j.ponte.ler

    def ler_e_trocar():
        lido = ler()
        j.ponte.aberto["modelo"] = "TESTE.db1"
        return lido
    j.ponte.ler = ler_e_trocar
    r, erro = j.pedir_ia("tekla_enviar")
    assert erro and "mudou depois da confirmação" in r and not j.ponte.gravados


@pytest.mark.parametrize("nome", ["tekla_importar", "tekla_atualizar"])
def test_ler_outro_modelo_que_nao_o_confirmado_e_recusado(tela, nome):
    j, projeto, e = tela
    _mover_pilar(j.ponte, e.pilares[0])
    x = e.pilares[0].x
    j.pessoa = lambda d: j.ponte.aberto.update(modelo="OUTRO.db1") or True
    r, erro = j.pedir_ia(nome)
    assert erro and "agora é OUTRO" in r and j.projeto is projeto and e.pilares[0].x == x and not e.ponte_tekla


def test_atualizar_mostra_a_lista_e_ctrl_z_desfaz(tela, monkeypatch):
    j, _projeto_, e = tela
    x = e.pilares[0].x
    _mover_pilar(j.ponte, e.pilares[0])
    respostas = [None, set()]
    monkeypatch.setattr(comandos_tekla, "confirmar", lambda *_a: respostas.pop(0))
    r, erro = j.pedir_ia("tekla_atualizar")
    assert erro and "cancelou" in r and e.pilares[0].x == x
    r, erro = j.pedir_ia("tekla_atualizar")
    assert not erro and e.pilares[0].x == pytest.approx(x + 0.05) and any(q[0] == "Muda" for q in r["relatorio"])
    j.grupo_desfazer.undo()
    assert e.pilares[0].x == x and not j.ponte.gravados


def test_importar_abre_obra_nova_com_o_registro(tela):
    j, projeto, _e = tela
    j.pode_descartar_alteracoes = lambda: False
    r, erro = j.pedir_ia("tekla_importar", nome="OBRA-1")
    assert erro and j.projeto is projeto
    j.pode_descartar_alteracoes = lambda: True
    r, erro = j.pedir_ia("tekla_importar", nome="OBRA-1")
    assert not erro and j.projeto is not projeto and j.projeto.obra.nome == "OBRA-1" and not j.ponte.gravados
    assert j.projeto.registro_ia[-1]["ferramenta"] == "tekla_importar"
