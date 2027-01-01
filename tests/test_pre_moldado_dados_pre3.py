"""PRE.3 (24/12/2026): dados do edifício pré-moldado.

Oráculo do cobrimento, à mão, pela tabela 7.2 da NBR 6118 (Δc = 10 mm; laje 20, 25, 35, 45 e viga/pilar 25, 30, 40, 50 mm
nas CAA I a IV) e pela NBR 9062:2017 9.2.1.1: pré-moldado = tabela − 5; pré-fabricado com fck ≥ 40 MPa e a/c ≤ 0,45 =
tabela − 10, com piso de 15 mm (laje) e 20 mm (viga e pilar). Oráculo do fck transitório: conta à mão (0,30 × 40 = 12;
0,70 × 40 = 28; mínimo de 15 MPa do 8.2.2.2)."""
import dataclasses
import json

import pytest

from estructo import avisos as av
from estructo import criterios as cr
from estructo import processamento as prc
from estructo.modelo import (AVISO, ERRO, Criterio, Edificio, Obra, Pavimento, Projeto, adicionar_edificio,
                             template_edificio as tpl, validar)
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import pre_moldado as pm
from estructo.modelo import revisoes, variantes
from estructo.normas import pre_moldados_9062 as nm

CAAS = ("I", "II", "III", "IV")
N23 = "NBR 6118:2023"


def _edificio(tipo=pm.PRE_MOLDADA) -> Edificio:
    return Edificio("Galpão", pavimentos=[Pavimento("Fundação", -1.0, 0.0, "Fundação"),
                                          Pavimento("Piso 1", 4.0, 5.0, "Tipo")], tipo_estrutura=tipo)


def _projeto(e) -> Projeto:
    p = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(p, e)
    return p


# --- norma ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("elemento, moldado, fabricado", [
    ("laje", (15, 20, 30, 40), (15, 15, 25, 35)),
    ("viga", (20, 25, 35, 45), (20, 20, 30, 40)),
    ("pilar", (20, 25, 35, 45), (20, 20, 30, 40)),
])
def test_cobrimento_minimo_da_nbr_9062(elemento, moldado, fabricado):
    assert tuple(nm.cobrimento_minimo(c, elemento, N23).valor for c in CAAS) == moldado
    assert tuple(nm.cobrimento_minimo(c, elemento, N23, nm.PRE_FABRICADO, 40.0, True).valor for c in CAAS) == fabricado
    # sem uma das duas condições o pré-fabricado fica com o do pré-moldado
    for fck, ac in ((35.0, True), (50.0, False)):
        assert tuple(nm.cobrimento_minimo(c, elemento, N23, nm.PRE_FABRICADO, fck, ac).valor for c in CAAS) == moldado


def test_elemento_e_fabricacao_desconhecidos():
    with pytest.raises(ValueError):
        nm.cobrimento_minimo("II", "telha", N23)
    with pytest.raises(ValueError):
        nm.cobrimento_minimo("II", "viga", N23, "Outro")


# --- fck das fases ----------------------------------------------------------------------------------
def test_fck_das_fases_pelos_criterios_e_digitado():
    e = _edificio()
    assert pm.fck_da_fase(e, "viga", pm.SAQUE) == pytest.approx(20.0)              # 0,50 na viga (D-2925)
    assert pm.fck_da_fase(e, "viga", pm.LEVANTAMENTO) == pytest.approx(28.0)
    e.pre_moldado.viga.fck_saque = 22.0
    assert pm.fck_da_fase(e, "viga", pm.SAQUE) == 22.0 and pm.fck_da_fase(e, "pilar", pm.SAQUE) == pytest.approx(12.0)
    crit = [Criterio("pre_moldados_fck_saque", 0.5, "edifício", e.id)]
    assert pm.fck_da_fase(e, "pilar", pm.SAQUE, crit) == pytest.approx(20.0)
    minimo = [Criterio("pre_moldados_fck_minimo_norma", True, "edifício", e.id)]
    assert pm.fck_da_fase(e, "pilar", pm.SAQUE, minimo) == 15.0
    assert pm.fck_da_fase(e, "pilar", pm.LEVANTAMENTO, minimo) == pytest.approx(28.0)


def test_alertas_do_fck_do_cobrimento_e_da_central():
    e = _edificio()
    p = _projeto(e)
    codigos = [c for c, _f, _m in pm.alertas(e, p.criterios)]
    assert codigos == ["PRE-02-pilar-saque", "PRE-02-laje-saque"]        # 12 < 15 MPa
    for peca in (e.pre_moldado.viga, e.pre_moldado.pilar, e.pre_moldado.laje):
        peca.fck_saque = 15.0
    assert pm.alertas(e, p.criterios) == []
    e.pre_moldado.viga.fck_levantamento = 14.0                    # menor que o mínimo e que o saque
    e.pre_moldado.laje.fck = 20.0                                 # CAA II pede C25; 0,70 × 20 = 14 < 15
    e.pre_moldado.cobrimentos, e.pre_moldado.justificativa_cobrimento = {"pilar": 20.0}, "teste"       # mínimo 25
    codigos = {c for c, _f, _m in pm.alertas(e, p.criterios)}
    assert codigos == {"PRE-02-viga-levantamento", "PRE-03-viga", "PRE-01-laje", "PRE-02-laje-levantamento",
                       "PRE-03-laje", "PRE-04-pilar"}
    central = av.montar_central(p, e)
    assert {a.codigo for a in central.avisos(origem=av.PRE_MOLDADOS)} == codigos
    assert not central.bloqueia_processamento()
    problemas = [x for x in validar(p) if ".pre_moldado" in x.caminho]
    assert len(problemas) == len(codigos) and all(x.severidade == AVISO for x in problemas)
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    assert pm.alertas(e, p.criterios) == [] and not av.montar_central(p, e).avisos(origem=av.PRE_MOLDADOS)


@pytest.mark.parametrize("mudar, campo", [
    (lambda e: setattr(e.pre_moldado.viga, "fck", 95.0), "pre_moldado.viga.fck"),
    (lambda e: setattr(e.pre_moldado.pilar, "fck_saque", 45.0), "pre_moldado.pilar.fck_saque"),
    (lambda e: setattr(e.pre_moldado.laje, "fck_levantamento", 0.0), "pre_moldado.laje.fck_levantamento"),
    (lambda e: setattr(e.pre_moldado.laje, "fabricacao", "Outra"), "pre_moldado.laje.fabricacao"),
    (lambda e: e.pre_moldado.cobrimentos.update(viga=30.0), "pre_moldado.justificativa_cobrimento"),
    (lambda e: e.pre_moldado.cobrimentos.update(telha=30.0), "pre_moldado.cobrimentos"),
    (lambda e: setattr(e, "tipo_estrutura", "Aço"), "tipo_estrutura"),
])
def test_erros_de_validacao(mudar, campo):
    e = _edificio()
    p = _projeto(e)
    mudar(e)
    assert f"edificios[0].{campo}" in {x.caminho for x in validar(p) if x.severidade == ERRO}


# --- arquivo, template, assinatura -----------------------------------------------------------------
def test_arquivo_e_template_guardam_os_dados(tmp_path):
    e = _edificio()
    e.pre_moldado.pilar = pm.ConcretoPeca(50.0, 20.0, None, nm.PRE_FABRICADO)
    e.pre_moldado.ac_ate_045 = True
    p = _projeto(e)
    arq.salvar(p, tmp_path / "p.json")
    lido = arq.abrir(tmp_path / "p.json").edificios[0]
    assert lido.tipo_estrutura == pm.PRE_MOLDADA and lido.pre_moldado == e.pre_moldado
    arquivo.salvar(p, tmp_path / "p.estr")                         # o formato do programa (.estr)
    lido = arquivo.abrir(tmp_path / "p.estr").edificios[0]
    assert lido.tipo_estrutura == pm.PRE_MOLDADA and lido.pre_moldado == e.pre_moldado
    novo = tpl.novo_edificio(tpl.ler(tpl.salvar(tpl.do_projeto(p, e), tmp_path / "t.estedf")))
    assert novo.tipo_estrutura == pm.PRE_MOLDADA and novo.pre_moldado == e.pre_moldado


def test_arquivo_anterior_abre_como_moldado_no_local(tmp_path):
    p = _projeto(_edificio(pm.MOLDADA_NO_LOCAL))
    arq.salvar(p, tmp_path / "p.json")
    dados = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    for campo in ("tipo_estrutura", "pre_moldado"):
        del dados["projeto"]["edificios"][0][campo]
    lido = arq.de_dicionario(dados).edificios[0]
    assert lido.tipo_estrutura == pm.MOLDADA_NO_LOCAL and lido.pre_moldado == pm.PreMoldado()


def test_moldado_no_local_mantem_a_assinatura_e_o_hash_de_antes():
    """Oráculo: a assinatura e o hash calculados sobre os dados sem os campos novos, como antes da PRE.3."""
    e = _edificio(pm.MOLDADA_NO_LOCAL)
    p = _projeto(e)
    dados = prc._sem(e, "pavimentos", "pilares", "id", "tipo_estrutura", "pre_moldado", "familias_consolo", "barras_metalicas", "nos_metalicos", "cargas_de_plano")
    dados["vento"] = {k: v for k, v in dados["vento"].items() if k not in ("cobertura", "cpi_max", "cpi_min", "paredes")}       # MET.21c2 e MET.21e
    crit = sorted((dataclasses.asdict(c) for c in p.criterios if not c.chave.startswith(("pre_moldados_", "metalicas_"))), key=lambda d: d["id"])
    antes = prc._resumo([dados, [], crit])
    assert prc.assinatura_edificio(e, p.criterios) == antes
    hash_antes = revisoes.calcular_hash(p, e)
    e.pre_moldado.viga.fck = 60.0                                  # guardado, mas nada o lê
    assert prc.assinatura_edificio(e, p.criterios) == antes and revisoes.calcular_hash(p, e) == hash_antes
    # projeto gravado antes dos critérios novos: a abertura os acrescenta e a assinatura e o hash gravados valem
    p.criterios = [c for c in p.criterios if not c.chave.startswith(("pre_moldados_", "metalicas_"))]
    assert prc.assinatura_edificio(e, p.criterios) == antes and revisoes.calcular_hash(p, e) == hash_antes
    e.tipo_estrutura = pm.PRE_MOLDADA
    assert prc.assinatura_edificio(e, p.criterios) != antes and revisoes.calcular_hash(p, e) != hash_antes


def test_variante_mostra_a_diferenca():
    a, b = _edificio(), _edificio(pm.MOLDADA_NO_LOCAL)
    assert "Edifício: mudou o tipo de estrutura" in variantes.comparar(Projeto(), a, b)


def test_categoria_na_central_de_criterios():
    assert cr.da_categoria("Pré-moldados") == ["pre_moldados_fck_saque", "pre_moldados_fck_saque_viga", "pre_moldados_fck_levantamento",
                                               "pre_moldados_fck_minimo_norma", "pre_moldados_folga_viga", "pre_moldados_furo_pino", "pre_moldados_altura_aparelho",
                                               "pre_moldados_engaste_vigas", "pre_moldados_engaste_lateral_vigas",
                                               "pre_moldados_ponto_de_apoio", "pre_moldados_consolo_laje_no_pilar",
                                               "pre_moldados_solidarizada_no_consolo", "pre_moldados_tipo_edificacao",
                                               "pre_moldados_inercia_pilares_ate_1", "pre_moldados_inercia_pilares_ate_4",
                                               "pre_moldados_inercia_pilares_mais_4", "pre_moldados_inercia_vigas",
                                               "pre_moldados_inercia_lajes", "pre_moldados_mulaxi", "pre_moldados_gama_z_inteiro",
                                               "pre_moldados_alvenaria_encunhada", "pre_moldados_etapas_gama_f",
                                               "pre_moldados_consolo_gama_n", "pre_moldados_consolo_hk_min",
                                               "pre_moldados_consolo_cobrimento_no_estribo",
                                               "pre_moldados_comprimento_maximo", "pre_moldados_peso_maximo",
                                               "pre_moldados_escala_forma",
                                               "pre_moldados_escala_secao", "pre_moldados_alca_viga", "pre_moldados_alca_viga_iguala",
                                               "pre_moldados_alca_pilar", "pre_moldados_angulo_do_cabo", "pre_moldados_furo_pilar",
                                               "pre_moldados_furo_pilar_min", "pre_moldados_furo_pilar_max",
                                               "pre_moldados_dinamico", "pre_moldados_gama_f",
                                               "pre_moldados_gama_f_montagem", "pre_moldados_escala_armadura", "pre_moldados_escala_armadura_secao",
                                               "pre_moldados_forma_com_armadura", "pre_moldados_igualar_vigas",
                                               "pre_moldados_igualar_pilares", "pre_moldados_taxa_minima_pilar",
                                               "pre_moldados_estribo_pilar", "pre_moldados_estribo_consolo",
                                               "pre_moldados_estribo_embutimento", "pre_moldados_pilar_montagem", "pre_moldados_face_do_consolo",
                                               "pre_moldados_cintamento_topo",
                                               "pre_moldados_tensao_almofada_topo",
                                               "pre_moldados_calice_interface", "pre_moldados_calice_parede", "pre_moldados_calice_folga",
                                               "pre_moldados_calice_cobrimento", "pre_moldados_calice_alfa",
                                               "pre_moldados_calice_gama_n", "pre_moldados_calice_somar_direcoes", "pre_moldados_hd_apoio",
                                               "pre_moldados_ponta_gama_n", "pre_moldados_ponta_pela_norma",
                                               "pre_moldados_estribo_dente", "pre_moldados_kapa_capa", "pre_moldados_vista_3d",
                                               "pre_moldados_estribos_na_elevacao", "pre_moldados_alveolar_capa",
                                               "pre_moldados_alveolar_apoio", "pre_moldados_alveolar_folga_pilar",
                                               "pre_moldados_alveolar_recorte_minimo", "pre_moldados_alveolar_faixa_maxima",
                                               "pre_moldados_alveolar_escala", "pre_moldados_pi_angulo_do_cabo", "pre_moldados_pi_conector",
                                               "pre_moldados_vigota_carga_construcao",
                                               "pre_moldados_vigota_carga_total",
                                               "pre_moldados_vigota_distancia_escoras", "pre_moldados_vigota_balanco",
                                               "pre_moldados_vigota_entre_pontos"]
    assert "Pré-moldados" in dict(cr.GRUPOS)["Elementos"]


# --- funcionalidade e tela -------------------------------------------------------------------------
def test_edificio_pre_moldado_liga_a_funcionalidade():
    assert "pre_moldados" in _projeto(_edificio()).funcionalidades
    assert "pre_moldados" not in _projeto(_edificio(pm.MOLDADA_NO_LOCAL)).funcionalidades


def _janela(qtbot, e, p):
    from estructo_ui.janelas.edificio import JanelaEdificio
    j = JanelaEdificio(e, None, p)
    qtbot.addWidget(j)
    return j


def _abas(j):
    return [j.abas.tabText(k) for k in range(j.abas.count()) if j.abas.isTabVisible(k)]


def test_tela_liga_a_aba_grava_e_desfaz(qtbot):
    from estructo_ui.janelas.edificio import SubstituirEdificio
    e = _edificio(pm.MOLDADA_NO_LOCAL)
    p = _projeto(e)
    j = _janela(qtbot, e, p)
    assert "Pré-moldados" not in _abas(j) and j.aba_pre_moldados is None and not j.edificio_alterado()
    j.tipo_estrutura.setCurrentText(pm.PRE_MOLDADA)
    aba = j.aba_pre_moldados
    assert _abas(j)[_abas(j).index("Cobrimentos") + 1] == "Pré-moldados"
    assert j.barra.botao_aplicar.isEnabled()
    assert aba.fases["viga", pm.SAQUE].editor.placeholderText() == "20,0"
    assert aba.fases["viga", pm.LEVANTAMENTO].editor.placeholderText() == "28,0"
    assert aba.minimos["viga"].text() == "25" and aba.minimos["laje"].text() == "20"               # CAA II
    assert "abaixo de 15 MPa" in j.pendencias.text()
    aba.fabricacao["viga"].setCurrentText(nm.PRE_FABRICADO)
    aba.ac.setChecked(True)
    assert aba.minimos["viga"].text() == "20" and aba.minimos["pilar"].text() == "25"
    qtbot.keyClicks(aba.fases["viga", pm.SAQUE].editor, "20")
    novo = j.edificio()
    assert novo.pre_moldado.viga == pm.ConcretoPeca(40.0, 20.0, None, nm.PRE_FABRICADO)
    comando = SubstituirEdificio(p, e, novo)
    comando.redo()
    assert e.tipo_estrutura == pm.PRE_MOLDADA and "pre_moldados" in p.funcionalidades
    comando.undo()
    assert e.tipo_estrutura == pm.MOLDADA_NO_LOCAL and "pre_moldados" not in p.funcionalidades
    comando.redo()
    assert "pre_moldados" in p.funcionalidades
    j.tipo_estrutura.setCurrentText(pm.MOLDADA_NO_LOCAL)
    assert "Pré-moldados" not in _abas(j)


def test_tela_campo_invalido_e_erro_travam_o_ok(qtbot):
    e = _edificio()
    j = _janela(qtbot, e, _projeto(e))
    campo = j.aba_pre_moldados.fases["pilar", pm.SAQUE].editor
    qtbot.keyClicks(campo, "abc")
    assert not j.barra.botao_aplicar.isEnabled() and "Corrija 1" in j.barra.motivo.text()
    campo.clear()
    qtbot.keyClicks(campo, "45")                                  # maior que o final (40)
    assert not j.barra.botao_aplicar.isEnabled() and "maior que o final" in j.pendencias.text()
    campo.clear()
    qtbot.keyClicks(campo, "20")
    assert j.barra.botao_aplicar.isEnabled()


def test_template_preenche_a_aba(qtbot, tmp_path):
    origem = _edificio()
    origem.pre_moldado.laje.fck = 45.0
    modelo = tpl.do_projeto(_projeto(origem), origem)
    modelo.criterios["pre_moldados_fck_saque"] = 0.5
    caminho = tpl.salvar(modelo, tmp_path / "t.estedf")
    # edifício novo: os critérios do template entram ao criar; no que já existe o OK não os aplica (fica 0,30 × 45)
    for novo, texto in ((True, "22,5"), (False, "13,5")):
        e = _edificio(pm.MOLDADA_NO_LOCAL)
        j = _janela(qtbot, e, Projeto(obra=Obra("X", autores=["A"])) if novo else _projeto(e))
        assert j.carregar_template(str(caminho))
        assert j.edificio().pre_moldado.laje.fck == 45.0 and "Pré-moldados" in _abas(j)
        assert j.aba_pre_moldados.fases["laje", pm.SAQUE].editor.placeholderText() == texto


def test_criar_e_desfazer_edificio_pre_moldado(qapp):
    from estructo_ui.janelas.edificio import AdicionarEdificio
    p = Projeto(obra=Obra("X", autores=["A"]))
    antes = list(p.funcionalidades)
    comando = AdicionarEdificio(p, _edificio())
    comando.redo()
    assert "pre_moldados" in p.funcionalidades
    comando.undo()
    assert p.funcionalidades == antes and not p.edificios


def test_funcionalidade_travada_com_edificio_pre_moldado(qtbot):
    from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades
    j = JanelaFuncionalidades(_projeto(_edificio()))
    qtbot.addWidget(j)
    caixa = j.caixas["pre_moldados"]
    assert caixa.isChecked() and not caixa.isEnabled() and "Galpão" in caixa.toolTip()
