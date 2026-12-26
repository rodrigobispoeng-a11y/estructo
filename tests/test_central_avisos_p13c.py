"""P.13c (regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): o Processar junta as listas das frentes na Central,
recusa com erro grave e grava a Central no registro do processamento.

Casos montados à mão:
- edifício de exemplo com uma escada de 2,28 m, 8 espelhos de 0,175 e piso 0,28 (o piso de ajuste fica 0,60, fora de
  0,28–0,32: ESC-01), do tipo espinha de peixe e sem apoio no Início e no Fim (C-09 da consistência, erro grave);
- vigas: um `ResultadoVigaEdificio` com erro («sem esforços») vira VIG-01 (erro) da viga dele;
- sem o resultado de uma frente, a lista anterior dela fica (é a do último processamento);
- a Central vai e volta pelo registro e pelo arquivo do projeto, e um registro com avisos inválidos é recusado.
"""
import pytest

from estructo import avisos as av
from estructo.modelo import Obra, Projeto, elementos as el
from estructo.modelo.registro_processamento import RegistroProcessamento, validar_registro

from tests.test_lancamento import janela_planta  # noqa: F401
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _caso():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    e1 = el.Escada("E1", id="E1", pontos=[(30.0, 40.0), (32.28, 40.0)], espelho=0.175, piso=0.28,
                   desnivel_inicio=1.40, tipo="Espinha de peixe")
    tipo.escadas.append(e1)
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]), ed, tipo


def test_frentes_do_modelo_entram_sempre():
    proj, ed, tipo = _caso()
    c = av.montar_central(proj, ed)
    assert set(c.por_origem) >= {av.CONSISTENCIA, av.ESCADAS}
    assert [a.codigo for a in c.avisos(origem=av.ESCADAS)] == ["ESC-01"]
    assert [(a.codigo, a.elemento_id) for a in c.avisos(gravidade=av.ERRO_GRAVE)] == [("C-09", "E1")]
    assert c.bloqueia_processamento()
    assert av.VIGAS not in c.por_origem                                                # sem resultado, sem lista


def test_frente_com_resultado_e_lista_anterior():
    from estructo.vigas.central import ResultadoVigaEdificio
    proj, ed, tipo = _caso()
    viga = tipo.vigas[0]
    c = av.montar_central(proj, ed, {av.VIGAS: [ResultadoVigaEdificio(tipo.id, viga.id, erro="sem esforços")]})
    (vig,) = c.avisos(origem=av.VIGAS)
    assert (vig.codigo, vig.gravidade, vig.elemento_id) == ("VIG-01", av.ERRO, viga.id)
    tipo.escadas.clear()                                   # o modelo mudou; sem resultado novo das vigas
    av.montar_central(proj, ed, None, c)
    assert [a.codigo for a in c.avisos(origem=av.VIGAS)] == ["VIG-01"]
    assert av.ESCADAS not in c.por_origem


def test_frente_ausente_fica_de_fora(monkeypatch):
    proj, ed, tipo = _caso()
    monkeypatch.setattr(av, "FRENTES_COM_RESULTADO", (("inexistente", "estructo.nao_existe", "avisos"),))
    c = av.montar_central(proj, ed, {"inexistente": []})
    assert "inexistente" not in c.por_origem


def test_central_no_registro_e_no_arquivo(tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    proj, ed, tipo = _caso()
    c = av.montar_central(proj, ed)
    av.gravar_no_registro(ed.processamento, c)
    assert av.central_do_registro(ed.processamento).avisos() == c.avisos()
    caminho = ap.salvar(proj, tmp_path / "p")
    lido = ap.abrir(caminho)
    assert av.central_do_registro(lido.edificios[0].processamento).avisos() == c.avisos()
    assert validar_registro(RegistroProcessamento()) == []
    ruim = RegistroProcessamento(avisos={"escadas": [{"codigo": "X"}]})
    assert "avisos da Central do último processamento inválidos." in validar_registro(ruim)


def test_arquivo_antigo_sem_avisos_no_registro(tmp_path):
    import json
    from estructo.modelo import arquivo_provisorio as ap
    proj, ed, tipo = _caso()
    caminho = ap.salvar(proj, tmp_path / "p")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    del dados["projeto"]["edificios"][0]["processamento"]["avisos"]              # arquivo de antes do P.13c
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    lido = ap.abrir(caminho)
    assert lido.edificios[0].processamento.avisos == {}
    assert av.central_do_registro(lido.edificios[0].processamento).avisos() == []


def test_processar_recusa_com_erro_grave_e_mostra_a_central(janela_planta, monkeypatch):
    janela, planta, ed, tipo = janela_planta
    from estructo_ui.janelas import processamento as jp
    monkeypatch.setattr(jp.JanelaProcessamento, "exec", lambda self: 0)    # se não bloquear, não trava o teste
    from estructo.modelo import comandos as cmd
    e1 = el.Escada("E1", pontos=[(30.0, 40.0), (32.28, 40.0)], espelho=0.175, piso=0.28, desnivel_inicio=1.40,
                   tipo="Espinha de peixe")
    assert janela._executar_dominio(cmd.criar(ed, e1, tipo.id))
    assert janela.processar() is False
    assert not janela.painel_central.isHidden()
    assert janela.central.bloqueia_processamento()
    assert "Central de avisos" in janela.lista_processamento.item(janela.lista_processamento.count() - 1).text()
    assert not janela.central_avisos.desatualizada()
    # um comando depois deixa a lista marcada como desatualizada até a próxima atualização
    assert janela._executar_dominio(cmd.apagar(ed, [e1.id]))
    assert janela.central_avisos.desatualizada()
    janela.atualizar_central()
    assert not janela.central_avisos.desatualizada()


def test_trocar_de_projeto_limpa_a_central(janela_planta):
    janela, planta, ed, tipo = janela_planta
    janela.atualizar_central()
    assert janela.central_edificio_id == ed.id
    janela.definir_projeto(Projeto(obra=Obra("Y", autores=["A"]), edificios=[edificio_exemplo()]))
    assert janela.central.avisos() == [] and janela.central_avisos.lista.topLevelItemCount() == 0
    assert janela.central_edificio_id is None


def test_processar_nao_trava_com_grave_antigo_da_analise(janela_planta, monkeypatch):
    """Pedido da frente de Análise (14/11/2026): o erro grave da análise do processamento anterior (ANA-, mecanismo)
    sai da Central antes da checagem; sem outro grave, o Processar segue (a janela do plano abre)."""
    janela, planta, ed, tipo = janela_planta
    from estructo_ui.janelas import processamento as jp
    abertas = []
    monkeypatch.setattr(jp.JanelaProcessamento, "exec", lambda self: abertas.append(self) or 0)
    janela.atualizar_central()
    janela.central.registrar(av.ANALISE, [av.Aviso("ANA-01", av.ERRO_GRAVE, "Mecanismo.", None, av.ANALISE)])
    janela.processar()
    assert abertas and av.ANALISE not in janela.central.por_origem


def test_processar_cancelado_mantem_os_avisos_da_analise(janela_planta, monkeypatch):
    """Revisão da PRE.6b (24/12/2026): só o erro grave antigo sai; o aviso da análise vale enquanto os resultados valem."""
    janela, planta, ed, tipo = janela_planta
    from estructo_ui.janelas import processamento as jp
    monkeypatch.setattr(jp.JanelaProcessamento, "exec", lambda self: 0)
    janela.atualizar_central()
    janela.central.registrar(av.ANALISE, [av.Aviso("ANA-01", av.ERRO_GRAVE, "Mecanismo.", None, av.ANALISE),
                                          av.Aviso("ANA-02", av.AVISO, "Laje no pilar.", None, av.ANALISE)])
    janela.processar()
    assert [a.codigo for a in janela.central.por_origem[av.ANALISE]] == ["ANA-02"]
