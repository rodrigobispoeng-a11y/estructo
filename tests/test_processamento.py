"""D.2P: plano de processamento global e do pavimento (PRC-01, PRC-03). Sem cálculo.

Oráculo: docs/interface/PEDIDOS-07-11-2026.md, linhas PRC-01 (grupos do global e atalhos "somente esforços" e
"esforços e armaduras"), PRC-03 (planta de fôrmas alterada obriga o global; o isolado fica bloqueado) e PRC-04
(alteração na forma torna desatualizadas todas as pranchas, emitidas ou não). PLANEJAMENTO 8.3: seção, vínculo,
offset ou material mecânico também invalidam o solver e o que depende dele. Os cenários abaixo são montados à mão: qual
planta mudou e o que fica bloqueado decorre só da regra escrita no pedido.
"""
import copy

import pytest

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.elementos import LancePilar, Pilar, Viga
from estructo.modelo.emissao import Folha, emitir
from estructo.modelo import template_edificio as tpl
from estructo.modelo.registro_processamento import RegistroProcessamento
from estructo.processamento import (
    ATALHOS, BLOQUEADO, CHAVES, FORA, GLOBAL, EDIFICIO, PAVIMENTO, RODA, SO_GLOBAL, assinatura_formas, montar_plano,
    plantas_alteradas, registrar_global,
)
from estructo_ui.janelas.processamento import JanelaProcessamento


def _edificio() -> Edificio:
    terreo, tipo = Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)
    tipo.vigas = [Viga("V1", b=0.14, h=0.40)]
    e = Edificio("Torre", "Residencial", pavimentos=[terreo, tipo])
    e.pilares = [Pilar("P1", x=0.0, y=0.0, lances=[LancePilar(terreo.id, 0.20, 0.40)]),
                 Pilar("P2", x=5.0, y=0.0, lances=[LancePilar(terreo.id), LancePilar(tipo.id)])]
    return e


# --- grupos e atalhos (PRC-01) ----------------------------------------------------------------
def test_grupos_e_atalhos_do_pedido():
    assert CHAVES == ("formas", "grelhas", "portico", "lajes", "vigas", "pilares", "fundacoes", "escadas",
                      "incendio", "metalicas", "outros")
    assert ATALHOS["Somente esforços"] == ("formas", "grelhas", "portico")
    assert set(ATALHOS["Somente esforços"]) < set(ATALHOS["Esforços e armaduras"]) < set(ATALHOS["Tudo"])


# --- assinatura da planta de fôrmas -----------------------------------------------------------
def test_forma_muda_com_geometria_e_com_nome():
    e = _edificio()
    terreo, tipo = e.pavimentos
    antes = {p.id: assinatura_formas(e, p) for p in e.pavimentos}
    nome = tipo.vigas[0].nome
    tipo.vigas[0].nome = "V1a"                      # nome também vence o global (D-16, Eng. Rodrigo 08/11/2026)
    assert assinatura_formas(e, tipo) != antes[tipo.id] and assinatura_formas(e, terreo) == antes[terreo.id]
    tipo.vigas[0].nome = nome
    assert {p.id: assinatura_formas(e, p) for p in e.pavimentos} == antes
    tipo.vigas[0].h = 0.50                          # seção da viga do Tipo: só o Tipo muda
    assert assinatura_formas(e, tipo) != antes[tipo.id] and assinatura_formas(e, terreo) == antes[terreo.id]
    tipo.vigas[0].h = 0.40
    e.pilares[0].x = 0.10                           # P1 só tem lance no Térreo
    assert assinatura_formas(e, terreo) != antes[terreo.id] and assinatura_formas(e, tipo) == antes[tipo.id]
    e.pilares[0].x = 0.0
    e.pilares[1].lances[1].b = 0.25                 # lance do P2 no Tipo: o pilar inteiro muda, as duas plantas dele
    assert assinatura_formas(e, tipo) != antes[tipo.id] and assinatura_formas(e, terreo) != antes[terreo.id]


@pytest.mark.parametrize("mudar", [
    lambda e: setattr(e.pavimentos[1].vigas[0], "engaste_inicio", True),     # vínculo da viga
    lambda e: setattr(e.pavimentos[1].vigas[0], "mesa_largura", 0.80),       # mesa colaborante
    lambda e: setattr(e.pavimentos[1].vigas[0], "trabalho", "Tirante"),
    lambda e: setattr(e.pilares[1], "vinculo", "Articulado contínuo"),                 # vínculo do pilar
    lambda e: setattr(e.pilares[1], "inclinado", True),
    lambda e: setattr(e.pilares[1], "mola_rotacao", 1.0e4),
    lambda e: setattr(e.pavimentos[1], "fck", 40.0),                         # material da planta
])
def test_vinculo_material_e_mesa_vencem_o_global_da_planta(mudar):
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    mudar(e)
    assert e.pavimentos[1].id in plantas_alteradas(e, r)
    assert not montar_plano(e, r, PAVIMENTO, CHAVES, e.pavimentos[0].id).pode_rodar


@pytest.mark.parametrize("mudar", [
    lambda e: setattr(e, "fck", 40.0), lambda e: setattr(e, "modelo_estrutural", "VI"),
    lambda e: setattr(e.vento, "v0", 35.0), lambda e: e.pilares.append(Pilar("P3")),   # pilar sem lance
])
def test_dados_do_edificio_vencem_o_global(mudar):
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    mudar(e)
    assert plantas_alteradas(e, r) == [EDIFICIO]
    plano = montar_plano(e, r, GLOBAL)
    assert plano.itens[0].motivo == "modelo alterado (dados do edifício)"


def test_documentacao_nao_vence_o_global():
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    e.folhas.append(Folha("Detalhes"))
    assert plantas_alteradas(e, r) == []


@pytest.mark.parametrize("mudar", [
    lambda e: setattr(e, "nome", "Torre B"), lambda e: setattr(e, "justificativa_cobrimento", "x"),
    lambda e: setattr(e.vento, "observacao", "terreno plano"),
])
def test_qualquer_alteracao_do_edificio_vence_o_global(mudar):
    # D-16 (Eng. Rodrigo, 08/11/2026): qualquer alteração, até o nome do edifício, obriga o global
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    mudar(e)
    assert plantas_alteradas(e, r) == [EDIFICIO]


def test_mudanca_de_criterio_vence_o_global():
    from estructo.modelo import Criterio
    e = _edificio()
    r = RegistroProcessamento()
    criterios = [Criterio("vigas.exemplo", 1.0, "edifício", e.id)]
    registrar_global(e, r, 1, criterios=criterios)
    assert plantas_alteradas(e, r, criterios) == []
    criterios[0].valor = 2.0
    assert plantas_alteradas(e, r, criterios) == [EDIFICIO]
    assert not montar_plano(e, r, PAVIMENTO, CHAVES, e.pavimentos[0].id, criterios).pode_rodar


# --- plano (PRC-03) ---------------------------------------------------------------------------
def test_nunca_processado_global_roda_e_pavimento_bloqueia():
    e = _edificio()
    r = RegistroProcessamento()
    plano = montar_plano(e, r, GLOBAL, ATALHOS["Somente esforços"])
    assert plano.pode_rodar and plano.roda == ["formas", "grelhas", "portico"]
    assert {i.motivo for i in plano.itens if i.situacao == RODA} == {"nunca processado"}
    assert all(i.situacao == FORA for i in plano.itens if i.chave not in plano.roda)
    plano = montar_plano(e, r, PAVIMENTO, CHAVES, e.pavimentos[1].id)
    assert not plano.pode_rodar and "global" in plano.bloqueio
    assert [i.chave for i in plano.itens if i.situacao == BLOQUEADO] == ["vigas", "pilares"]      # SF.7: lajes só no global (G.9)
    assert all(i.situacao == SO_GLOBAL for i in plano.itens if i.chave not in ("vigas", "pilares"))
    assert not montar_plano(e, r, GLOBAL, ()).pode_rodar


def test_forma_alterada_obriga_o_global():
    e = _edificio()
    terreo, tipo = e.pavimentos
    r = RegistroProcessamento()
    registrar_global(e, r, revisao=7, data="07/11/2026")
    assert r.existe and plantas_alteradas(e, r) == []
    plano = montar_plano(e, r, PAVIMENTO, CHAVES, terreo.id)          # global atual: o isolado roda
    assert plano.pode_rodar and plano.roda == ["vigas", "pilares"]
    assert all(i.situacao == SO_GLOBAL for i in plano.itens if i.chave not in plano.roda)
    f1, f2 = Folha("Formas — Tipo"), Folha("Formas — Térreo")
    emitir(f1, "07/11/2026")
    e.folhas = [f1, f2]
    tipo.vigas[0].b = 0.19                                            # muda a forma do Tipo
    assert plantas_alteradas(e, r) == [tipo.id]
    plano = montar_plano(e, r, PAVIMENTO, CHAVES, terreo.id)          # até a planta que não mudou fica bloqueada
    assert not plano.pode_rodar and "planta de fôrmas" in plano.bloqueio
    plano = montar_plano(e, r, GLOBAL, CHAVES)
    assert plano.pode_rodar and all("modelo alterado (Tipo)" == i.motivo for i in plano.itens)
    assert (plano.folhas_desatualizadas, plano.folhas_a_atualizar) == (2, 1)   # todas; a emitida vai a Atualizar
    registrar_global(e, r, revisao=8)
    assert montar_plano(e, r, PAVIMENTO, CHAVES, terreo.id).pode_rodar


def test_planta_nova_ou_removida_conta_como_alterada():
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    removida = e.pavimentos.pop()
    assert plantas_alteradas(e, r) == [removida.id]
    assert "planta removida" in montar_plano(e, r, GLOBAL).itens[0].motivo
    e.pavimentos.append(removida)
    nova = Pavimento("Cobertura", 25.0, 3.0, "Cobertura")
    e.pavimentos.append(nova)
    assert plantas_alteradas(e, r) == [nova.id]


def test_pavimento_sem_planta_ou_sem_grupo():
    e = _edificio()
    r = RegistroProcessamento()
    registrar_global(e, r, 1)
    assert "planta" in montar_plano(e, r, PAVIMENTO, CHAVES, "sumiu").bloqueio
    assert "vigas ou pilares" in montar_plano(e, r, PAVIMENTO, ("formas",), e.pavimentos[0].id).bloqueio


# --- arquivo, template e validação ------------------------------------------------------------
def test_registro_vai_e_volta_e_o_template_esquece(tmp_path):
    e = _edificio()
    registrar_global(e, e.processamento, 3, "07/11/2026")
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    assert de_dicionario(para_dicionario(p)).edificios[0].processamento == e.processamento
    destino = tpl.salvar(tpl.do_projeto(p, e), tmp_path / "t.json")
    assert tpl.ler(destino).edificio.processamento == RegistroProcessamento()
    assert e.processamento.revisao == 3
    ruim = copy.deepcopy(e)
    ruim.processamento.formas = {"x": 1}
    problemas = validar(Projeto(obra=Obra("X", autores=["A"]), edificios=[ruim]))
    assert any(x.severidade == ERRO and x.caminho == "edificios[0].processamento" for x in problemas)


# --- janela -----------------------------------------------------------------------------------
@pytest.fixture
def edificio():
    return _edificio()


def test_janela_global_atalhos_e_plano(qtbot, edificio):
    j = JanelaProcessamento(edificio)
    qtbot.addWidget(j)
    assert j.escopo() == GLOBAL and j.grupos() == ATALHOS["Esforços e armaduras"]
    j.botoes_atalho["Somente esforços"].click()
    assert j.grupos() == ("formas", "grelhas", "portico")
    assert [j.tabela.item(r, 1).text() for r in range(3)] == [RODA] * 3
    assert j.tabela.item(3, 1).text() == FORA
    assert j.barra.botao_aplicar.isEnabled()
    assert j.descricao().startswith("Plano global: Planta de fôrmas, Grelhas, Pórtico espacial.")
    for marca in j.marcas.values():
        marca.setChecked(False)
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_do_pavimento_bloqueia_sem_global(qtbot, edificio):
    tipo = edificio.pavimentos[1]
    j = JanelaProcessamento(edificio, PAVIMENTO, tipo.id)
    qtbot.addWidget(j)
    assert j.planta.currentData() == tipo.id and j.planta.isEnabled()
    assert not j.marcas["portico"].isEnabled() and j.marcas["vigas"].isEnabled()
    assert not j.barra.botao_aplicar.isEnabled() and "global" in j.resumo.text()
    registrar_global(edificio, edificio.processamento, 1)
    j._atualizar()
    assert j.barra.botao_aplicar.isEnabled()
    assert "Tipo" in j.descricao()


def test_dados_do_edificio_preservam_o_registro(qtbot, edificio):
    from estructo_ui.janelas.edificio import JanelaEdificio
    registrar_global(edificio, edificio.processamento, 4)
    j = JanelaEdificio(edificio)
    qtbot.addWidget(j)
    assert j.edificio().processamento == edificio.processamento
