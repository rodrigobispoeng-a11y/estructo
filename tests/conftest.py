"""Configuração comum dos testes."""
import ctypes
import gc
import os
import sys
import zlib


# Pedido do Eng. Rodrigo (09/11/2026): no Windows os testes não abrem janelas na tela. A plataforma
# "offscreen" do Qt desenha em memória; para ver as janelas, rode com QT_QPA_PLATFORM=windows.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# D-560: nos testes, os processos de trabalho do global ficam na prioridade normal (abaixo do normal eles perdem para
# os outros testes em paralelo e a suíte para; ver `estructo.processos_trabalho.VARIAVEL_PRIORIDADE_NORMAL`).
os.environ.setdefault("ESTRUCTO_PRIORIDADE_NORMAL", "1")
# 07/12/2026: o template particular do escritório (carimbo com logotipo, notas de fôrmas) fica fora do repositório; os
# testes rodam sem ele, como o CI, mesmo na cópia local que o tem (os que precisam usam um template sintético)
os.environ["ESTRUCTO_TEMPLATE_ESCRITORIO"] = ""
os.environ["ESTRUCTO_TARJA_NAO_LIBERADO"] = ""     # a tarja «não liberado» (logotipo), também particular
os.environ["ESTRUCTO_LOCALIZACAO_ESCRITORIO"] = ""  # o link do QR da localização do escritório, particular
os.environ["ESTRUCTO_CELULAR_QR"] = ""                # a imagem do celular do bloco do Viewer, particular
os.environ["ESTRUCTO_PADROES_LIGACAO"] = ""            # os padrões de ligação do usuário (MET.38c)
os.environ["ESTRUCTO_BIBLIOTECA_LIGACOES"] = ""       # a biblioteca de ligações do escritório (AS.3)
os.environ["ESTRUCTO_CATALOGOS_TQS"] = ""             # a cópia dos catálogos do TQS (CT.1), também particular
# MS.5d (12/12/2026): a janela confere o projeto inteiro depois do comando («como o TQS»); os testes da janela escritos
# antes contam com a recusa e a lista de ocorrências no próprio comando (test_conferencia_adiada_ms5d liga o modo novo)
os.environ["ESTRUCTO_CONFERIR_NO_COMANDO"] = "1"
# IU.F86: a planta pela placa de vídeo está desligada por padrão (os testes da placa ligam com «1»)
os.environ["ESTRUCTO_PLANTA_PLACA"] = "0"
os.environ["ESTRUCTO_PLANTA_DUAS_ETAPAS"] = "0"     # IU.F105: os testes conferem a planta logo depois do comando
os.environ["ESTRUCTO_SELECAO_DEPOIS_DO_QUADRO"] = "0"  # IU.F115: os testes conferem o painel logo depois do clique
os.environ["ESTRUCTO_LISTA_DEPOIS_DO_QUADRO"] = "0"     # MT.2g: os testes leem «Peças e conjuntos» logo depois de abrir
os.environ["ESTRUCTO_MEMORIA_LANCES"] = ""        # G3: sem a memória dos lances em disco (cada teste calcula)
os.environ["ESTRUCTO_MEMORIA_GLOBAL"] = ""        # PG.56: sem o pórtico e as vigas do último global em disco
# M3 (12/12/2026): as vigas da planta refeitas por partes (`planta._vigas_da_planta_guardadas`) são conferidas, em toda
# chamada dos testes, contra a conta inteira (AssertionError se diferirem)
os.environ["ESTRUCTO_CONFERIR_PLANTA"] = "1"
# EM.9 (13/12/2026): a janela prepara os desenhos das folhas numa linha de fundo; nos testes, desligada (o teste dela,
# test_folha_abre_na_hora_em9, liga e espera a passada)
os.environ["ESTRUCTO_PREPARO_FOLHAS"] = "0"

import pytest  # noqa: E402
from PySide6.QtCore import QSettings

# IU.F21: os testes mandam o Esc direto ao widget (qtbot.keyClick), sem passar pela janela do sistema que arma o filtro
# do Esc; ficam com o filtro na aplicação o tempo todo (o caminho armado tem o próprio teste, test_esc_armado_iuf21)
import estructo_ui.teclas_globais as _teclas_globais  # noqa: E402

_teclas_globais.ARMAR_SEMPRE = True

# Vigia de teste preso (30/12/2026, tests/vigia_trava.py): 10 s antes do faulthandler_timeout escreve a pilha e os
# processos python da máquina e encerra à força o processo do teste e os filhos (o _exit do faulthandler travou no
# Windows e prendeu a rodada de lentos até o limite do job).
from tests.vigia_trava import pytest_runtest_protocol  # noqa: E402,F401

# VI.1 (plano de validação independente, camada C6): perfis do Hypothesis. «padrao» na suíte de todo dia e no CI do PR
# (200 exemplos por propriedade, sorteio derivado do próprio teste: mesma entrada em toda máquina e toda rodada, sem
# banco de exemplos); «longa» na rodada noturna do Predator (tools/validacao/rodada_longa.cmd e o workflow
# validacao-longa), com 20 000 exemplos e a semente fixa passada por --hypothesis-seed. Sem prazo por exemplo
# (deadline): no Windows com testes em paralelo o tempo varia e o prazo daria falha falsa. Trocar o perfil:
# ESTRUCTO_HIPOTESE_PERFIL=longa ou --hypothesis-profile=longa.
from hypothesis import HealthCheck, settings as _hip  # noqa: E402

_hip.register_profile("padrao", max_examples=200, derandomize=True, database=None, deadline=None,
                      print_blob=True)
_hip.register_profile("longa", max_examples=20_000, derandomize=False, database=None, deadline=None,
                      print_blob=True, suppress_health_check=[HealthCheck.too_slow])
_hip.load_profile(os.environ.get("ESTRUCTO_HIPOTESE_PERFIL", "padrao"))


@pytest.fixture(scope="session", autouse=True)
def tema_do_aplicativo(qapp):
    """Como o app.py: o tema claro (estilo Fusion, fonte e folha de estilo) vale desde o primeiro teste. Antes cada
    teste herdava o tema de quem o aplicou por último (13/11/2026: com os testes em paralelo, o caminho de pastas
    em test_rotulos_inteiros não encurtava no Windows porque nenhum teste anterior do processo tinha aplicado o tema)."""
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(qapp, "claro")


# D-2463 (VI.11e3c, Eng. Rodrigo 22/12/2026): os padrões das lajes maciças passaram às faixas do TQS (d por direção,
# mínima pelo Md,mín, faixa única com M̄ e %M1 = 85 %). Os testes de antes, com oráculos à mão escritos com a Tabela 19.1,
# d da principal embaixo, Mmáx na zona e %M1 = 80 % (D-1396), rodam com o padrão de antes, sem mudar o oráculo; o
# comportamento novo tem o próprio teste (test_lajes_faixas_tqs_d2463, fixture `lajes_padrao_tqs_d2463`). O mesmo vale para
# a torção de Wood–Armer (D-2466) e o b da seção da barra (D-2467): test_lajes_wood_armer_d2466; e para
# as faixas do negativo de continuidade (D-2468): test_lajes_faixas_negativas_d2468
PADRAO_LAJES_ANTES_D2463 = {"lajes_altura_util_camadas_tqs": False, "lajes_minima_md_min_tqs": False,
                            "lajes_faixa_unica_media_tqs": False, "lajes_faixas_media_md_min_tqs": False,
                            "lajes_wood_armer_tqs": False, "lajes_momento_largura_secao_tqs": False,
                            "lajes_faixas_negativas_tqs": False,
                            "lajes_faixas_pm1": 0.80}


@pytest.fixture(scope="session", autouse=True)
def lajes_padrao_antes_d2463():
    import dataclasses

    from estructo import criterios as cr
    novos = {k: cr.POR_CHAVE[k] for k in PADRAO_LAJES_ANTES_D2463}
    with pytest.MonkeyPatch.context() as mp:     # pelo padrão do catálogo: os fixtures de módulo (faixas_d444) ficam por cima
        for k, v in PADRAO_LAJES_ANTES_D2463.items():
            mp.setitem(cr.POR_CHAVE, k, dataclasses.replace(novos[k], padrao=v))
        mp.setattr(cr, "CATALOGO", tuple(cr.POR_CHAVE[d.chave] if d.chave in novos else d for d in cr.CATALOGO))
        mp.setattr(cr, "PADROES_NOVOS_D2463", novos, raising=False)
        yield


@pytest.fixture(scope="module")
def lajes_padrao_tqs_d2463():
    """D-2463: o padrão novo do catálogo (as faixas do TQS) dentro de um módulo de teste."""
    from estructo import criterios as cr
    with pytest.MonkeyPatch.context() as mp:
        for k, d in cr.PADROES_NOVOS_D2463.items():
            mp.setitem(cr.POR_CHAVE, k, d)
        mp.setattr(cr, "CATALOGO", tuple(cr.PADROES_NOVOS_D2463.get(d.chave, d) for d in cr.CATALOGO))
        yield


@pytest.fixture(scope="session", autouse=True)
def coleta_de_lixo_como_no_programa(qapp):
    """Como o app.py (estabilidade, 28/11/2026): a coleta de lixo do Python só na linha da interface
    (`estructo_ui.coleta_lixo`). Sem isto, um teste que calcula numa linha própria podia destruir lá objetos do Qt
    soltos por testes anteriores e o processo caía (violação de acesso em pyside6.abi3.dll no Predator)."""
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(qapp)


@pytest.fixture(autouse=True)
def coletar_ao_fim_do_teste():
    """Fora do laço de eventos o temporizador do coletor não roda: ao fim de cada teste, a coleta (só das gerações
    que passaram do limiar, como faria a automática) acontece aqui, na linha principal."""
    yield
    from estructo_ui import coleta_lixo
    coleta_lixo.coletar_se_preciso()


@pytest.fixture(autouse=True)
def volta_ao_tema_claro(request):
    """Cada teste começa no tema claro: o teste que troca o tema e não volta (o tema é global, `tema.definir_tema`)
    não contamina o seguinte (28/11/2026: test_grade_tema_escuro caiu na suíte completa, passando sozinho)."""
    yield
    from estructo_ui.tema import tema_atual
    if tema_atual() != "claro":
        from estructo_ui.tema.qt import aplicar_tema
        aplicar_tema(request.getfixturevalue("qapp"), "claro")


@pytest.fixture(autouse=True)
def estilo_da_planta_padrao():
    """`VistaPlanta.estilo_projeto` é atributo de classe que a janela principal troca pelo estilo do projeto aberto
    (`_aplicar_estilo_planta`): sem voltar ao padrão, o teste seguinte no mesmo processo herdava o estilo de outro
    projeto (05/12/2026: test_bolha_hachurada_na_tela_e_no_dxf caiu na parte 2 do CI com a bolha de 0,40 m)."""
    from estructo_ui.planta.vista import VistaPlanta
    antes = VistaPlanta.__dict__.get("estilo_projeto")
    yield
    if antes is not None and VistaPlanta.__dict__.get("estilo_projeto") is not antes:
        VistaPlanta.estilo_projeto = antes


@pytest.fixture(autouse=True)
def desenhos_das_folhas_por_teste():
    """EM.9: os desenhos das folhas guardados (`desenho_vista._MOLDES`, chave com o id do edifício) não passam de um
    teste a outro: o id de um edifício já coletado pode voltar noutro edifício do teste seguinte."""
    yield
    import sys
    dv = sys.modules.get("estructo_ui.folha.desenho_vista")
    if dv is not None:
        dv.esquecer_moldes()
        dv._CACHE.clear()


@pytest.fixture(autouse=True)
def apagar_janelas_fechadas():
    """O pytest-qt fecha as janelas do teste com deleteLater, mas o Qt só apaga de fato quando o laço de eventos
    processa os DeferredDelete, o que processEvents não faz. Sem isto, cada processo de teste acumulava as janelas
    de todos os testes anteriores (13/11/2026: 1,4 a 4,5 GB por processo, falta de memória no Predator)."""
    yield
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def volta_do_tqs_isolada(tmp_path, monkeypatch):
    """PB.3: a importação procura o volta.json do TQS na pasta do usuário; nos testes, numa pasta vazia própria."""
    from estructo.tqs import volta
    monkeypatch.setattr(volta, "PASTA_PADRAO", tmp_path / "volta-tqs")


@pytest.fixture(autouse=True)
def configuracoes_isoladas(tmp_path, monkeypatch):
    """Nenhum teste grava no layout real do usuário (registro do Windows)."""
    arquivo = str(tmp_path / "usuario.ini")
    monkeypatch.setattr("estructo_ui.janela_principal.configuracoes_do_usuario",
                        lambda: QSettings(arquivo, QSettings.Format.IniFormat))


@pytest.fixture(autouse=True)
def sem_dialogos_bloqueantes(monkeypatch):
    """Ao fechar janelas no fim dos testes, alterações não salvas são descartadas sem perguntar."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))


@pytest.fixture(autouse=True)
def dados_do_edificio_sem_bloquear(monkeypatch):
    """Criar projeto abre os Dados do edifício (07/11/2026); nos testes a janela não bloqueia.
    Testes que precisam da janela trocam `exec` por conta própria."""
    from estructo_ui.janelas.edificio import JanelaEdificio
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: 0)


@pytest.fixture(autouse=True)
def apresentacao_de_unidades_padrao():
    """A apresentação de unidades é global (a do projeto aberto): cada teste começa no TQS."""
    import estructo.unidades as u
    u.definir_apresentacao()
    yield
    u.definir_apresentacao()


@pytest.fixture(autouse=True)
def escolha_de_novo_edificio_sem_bloquear(monkeypatch):
    """Novo edifício começa por uma escolha (edifício ou template); nos testes, aceita o padrão."""
    from estructo_ui.janelas.novo_edificio import DialogoNovoEdificio
    monkeypatch.setattr(DialogoNovoEdificio, "exec", lambda self: 1)


@pytest.fixture(autouse=True)
def andamento_sem_bloquear(monkeypatch):
    """Processamento global (22/11/2026): nos testes a janela de andamento roda o cálculo na própria linha, sem laço
    de eventos (`executar_aqui`). O teste da linha de execução própria (`test_andamento_global`) usa o `exec` real."""
    from estructo_ui.janelas.andamento import JanelaAndamento
    monkeypatch.setattr(JanelaAndamento, "exec", JanelaAndamento.executar_aqui)


@pytest.fixture(autouse=True)
def janela_de_insercao_sem_bloquear(monkeypatch):
    """Pilar, viga e laje abrem a janela de inserção (MOD-17); nos testes ela aceita os valores lembrados."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: 1)


# Testes lentos (13/11/2026): mais de ~20 s cada na medição da suíte (Linux, um processo). Somam uns
# 14 min de cerca de 35 min. O CI do PR roda com -m "not lento"; o do main roda tudo, então nenhum
# teste deixa de rodar, só passa a rodar depois do merge. Teste novo que leve mais de ~20 s: pôr aqui
# ou usar @pytest.mark.lento no próprio teste. Medir: pytest --durations=30.
TESTES_LENTOS = {
    # MET.14l (28/12/2026): o MEF não linear do pilar emendado com talas leva de 31 a 45 s cada um e o arquivo chega a 3,9 GB
    # num processo; com os outros processos do xdist o runner hospedado perdeu contato no pré-teste do #2850
    "tests/test_ligacao_emendas_met14l.py::test_na_compressao_o_contato_leva_quase_tudo",
    "tests/test_ligacao_emendas_met14l.py::test_na_tracao_as_pontas_se_soltam_e_as_talas_levam_tudo",
    "tests/test_ligacao_emendas_met14l.py::test_o_momento_que_abre_um_lado_passa_pelas_talas_dele",
    "tests/test_ligacao_emendas_met14l.py::test_o_contato_entra_na_verificacao",
    "tests/test_ligacao_emendas_met14l.py::test_o_momento_no_eixo_fraco_aperta_so_um_canto_das_mesas",
    "tests/test_ligacao_emendas_met14l.py::test_com_talas_dos_dois_lados_o_parafuso_corta_em_dois_planos",
    "tests/test_limpar_edificio.py::test_processar_gerar_e_limpar_nao_deixa_nada",   # LE.1: ~3,5 min
    "tests/test_pilar_dimensoes.py::test_nm1r_sem_typeerror_quando_a_curva_comeca_fora",
    "tests/test_rotulos_inteiros.py::test_nenhum_rotulo_do_ribbon_cortado[500]",
    "tests/test_pilar_dimensoes.py::test_gama_n_envoltoria_das_duas_leituras",
    "tests/test_pilar_dimensoes.py::test_calculadora_majora_os_esforcos_finais_por_gama_n",
    "tests/test_pilar_calculadora.py::test_torcao_minima_com_bitola_menor_no_fim",
    "tests/test_pilar_calculadora_janela.py::test_torcao_e_estribo_automatico",
    "tests/test_pilar_metodo_geral_obliquo.py::test_so_mx_na_retangular_e_recusa",
    "tests/test_pilar_calculadora_janela.py::test_campos_com_unidade_tf_e_o_resultado_bate_com_o_nucleo",
    "tests/test_duplo_clique_maximiza.py::test_dois_cliques_no_vazio_maximizam_e_no_elemento_abrem_propriedades",
    "tests/test_marcadores_consistencia.py::test_marcadores_na_planta_no_3d_e_nas_ocorrencias",
    "tests/test_tema.py::test_amostra_abre_com_tema",
    "tests/test_pilar_calculadora.py::test_estribo_do_lance_na_calculadora",
    "tests/test_pilar_bitolas_mistas.py::test_calculadora_escolhe_canto_maior_mais_leve",   # ~85 s (U.10b2b)
    "tests/test_vista3d_widget.py::test_trocar_arranjo_modelo_e_fechar_aba_finalizam_a_vista_vtk",
    # 27/11/2026 (CI mais rápido): passaram de 20 s na medição da suíte do PR (Linux, -n 3)
    "tests/test_muro_p6c8d2.py::test_janela_guarda_o_calculo_para_o_detalhamento",           # ~51 s
    "tests/test_colisao_pilar.py::test_pilar_circular_em_3d",                                  # ~34 s
    "tests/test_muro_p6c9a.py::test_fuste_no_engaste_pela_estatica",                           # ~31 s
    "tests/test_andamento_global.py::test_global_resolve_o_portico_uma_vez_e_da_o_mesmo_resultado",  # ~30 s
    "tests/cortina_motor/test_cortina_motor_desempenho_cortina.py::"
    "test_edicao_com_armadura_automatica_roda_a_cadeia_uma_vez",                               # ~27 s
    "tests/test_colisao_pilar.py::test_engarrafamento_circular",                               # ~23 s
    "tests/test_muro_motor_predimensionamento.py::test_b_nao_diminui_com_h_muro",              # ~23 s
    "tests/test_muro_p6c5.py::test_detalhe_gravado_fica_desatualizado_e_atualiza",             # ~22 s
    "tests/test_aceite_g05a.py::test_cenario_da_5_3_sem_divergencia",                          # ~22 s
    "tests/test_lances_editor_pilar.py::test_copiar_lance_no_editor",                          # ~21 s
    "tests/test_muro_p6c9b.py::test_talao_com_gama_por_caso_e_o_pior_das_escolhas",            # ~21 s
    # 26/12/2026: ~290 s num processo só (igual desde 20/12, não é regressão); sob carga no lote passava dos 600 s do
    # faulthandler_timeout e derrubava o worker («gw2 crashed»), levando dois lotes (#2542/#2564, #2445/#2456)
    "tests/test_pilar_poligonal_memoria_pg54.py::test_mesmo_resultado_com_menos_metodo_geral",
}


# Testes que falham com pytest-xdist no Windows (Predator, 13/11/2026): o QTimer do Despachante do MCP às vezes não
# dispara em 20 s, em testes diferentes do arquivo a cada rodada. Passam num processo só, então o CI roda estes num
# passo separado sem -n. Não deixam de rodar. Um item é um teste ou um arquivo inteiro.
TESTES_SERIAIS = {
    # 29/12/2026: os seis lentos do MET.14l (até 3,9 GB cada, MEF não linear) com -n 3 no notebook esgotaram a memória
    # nas quatro rodadas «lentos» da main de 29/12 (MemoryError em nao_linear.py e «access violation» em outros testes).
    # Seriais, rodam num processo só, depois dos lentos em paralelo; nenhum teste deixa de rodar.
    "tests/test_ligacao_emendas_met14l.py::test_na_compressao_o_contato_leva_quase_tudo",
    "tests/test_ligacao_emendas_met14l.py::test_na_tracao_as_pontas_se_soltam_e_as_talas_levam_tudo",
    "tests/test_ligacao_emendas_met14l.py::test_o_momento_que_abre_um_lado_passa_pelas_talas_dele",
    "tests/test_ligacao_emendas_met14l.py::test_o_contato_entra_na_verificacao",
    "tests/test_ligacao_emendas_met14l.py::test_o_momento_no_eixo_fraco_aperta_so_um_canto_das_mesas",
    "tests/test_ligacao_emendas_met14l.py::test_com_talas_dos_dois_lados_o_parafuso_corta_em_dois_planos",
    # 01/01/2027: o mesmo MEF na emenda por chapa do MET.14l2b leva o processo a 3,4 GB sozinho (46 s) e, no meio da
    # parte 1 do CI em lote (-n 4, 16 GB), subiu um processo de 3,1 a 5,4 GB; a parte 1 passou de 25 para 48 min, foi
    # cortada nos 55 min e derrubou o runner («shutdown signal») em três lotes seguidos. Serial, roda no processo próprio
    "tests/test_ligacao_emenda_chapa_met14l2b.py::test_na_tracao_a_chapa_se_solta_e_a_forca_vai_as_talas_e_cantoneiras",
    "tests/test_mcp_m2b.py",
    # 20/11/2026 (PR #545): com -n 3 no Windows, o selectRow da tabela de pilares não chegou à seleção da janela em
    # duas rodadas seguidas (passa num processo só e no Linux); o PR não mexe na tela
    "tests/test_tabelas_painel.py::test_selecao_cruzada_com_a_arvore_e_o_painel",
    # 27/11/2026 (CI no Linux em partes): segfault em TextoCad.paint no fim de test_arrasto_do_grip_mostra_a_cota_auxiliar
    # e de test_valor_digitado_na_ponta_da_faixa_de_estribos quando rodam depois de certa sequência de testes no mesmo
    # processo (reproduzido no Linux, -n 2 e num processo só; sozinhos passam). Defeito de vida dos itens da prévia,
    # em aberto no editor de armaduras; até a correção o arquivo roda num processo próprio.
    "tests/test_editor_capturas_ordem_25_11.py",
    # 29/11/2026 (#731, #734): sob carga o worker do xdist cai neste teste (o HTTP local roda num thread e o coletor
    # de lixo pode apagar ali objetos Qt deixados por outro teste do mesmo processo, como no test_mcp_m2b); sozinho passa
    "tests/test_mcp_m2c.py::test_ponte_stdio_para_o_http_local",
    # 29/11/2026 (lotes do Windows, #742): no fim de um processo longo do xdist nenhum QTimer da janela dispara mais (a
    # miniatura fica pedida com a interface livre e a mensagem de 10 s da barra não sai em 20 s); qWait continua
    # andando porque não usa temporizador. Suspeita: cota de objetos USER/temporizadores do Windows esgotada pelas
    # janelas dos testes anteriores. Sozinho e no Linux passa; até achar o vazamento, roda num processo próprio.
    "tests/test_miniaturas_modelo.py",
    # 29–30/11/2026 (lote das 20h12 UTC e #831): no fim de um processo longo do xdist no Windows faltou memória para a
    # imagem de 1200 × 1200 da vista do sólido (numpy _ArrayMemoryError de 5 a 11 MiB); o PR não mexe nos blocos.
    # Sozinho passa; roda num processo próprio, como as miniaturas.
    "tests/test_blocos_topologia.py::test_aba_topologia_na_janela_do_solido",
}


# 27/12/2026: no Linux, a memória que o teste soltou fica com o processo (o malloc só devolve ao sistema o topo do heap), e
# os testes de elementos finitos deixavam centenas de MB livres em cada processo do xdist, até faltar memória no runner
# hospedado («shutdown signal», sem teste vermelho). Quando o processo cresce DEVOLVER_A_CADA, a parte livre volta.
DEVOLVER_A_CADA = 150 * 2**20
_depois_de_devolver = None


def _memoria_do_processo() -> int:
    with open("/proc/self/statm", encoding="ascii") as f:
        return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")


def pytest_runtest_logfinish(nodeid, location):
    global _depois_de_devolver
    if not sys.platform.startswith("linux"):
        return
    agora = _memoria_do_processo()
    if _depois_de_devolver is None:
        _depois_de_devolver = agora
    elif agora - _depois_de_devolver > DEVOLVER_A_CADA:
        gc.collect()                                                 # janelas em ciclo à espera da coleta completa
        trim = getattr(ctypes.CDLL(None), "malloc_trim", None)      # só o glibc tem
        if trim is not None:
            trim(0)
        _depois_de_devolver = _memoria_do_processo()


def _na_lista(nodeid: str, lista) -> bool:
    return any(nodeid == item or nodeid.startswith(item + "::") for item in lista)


def parte_do_teste(nodeid: str, partes: int) -> int:
    """Parte (0 a partes-1) em que o teste roda quando o CI divide a suíte em jobs paralelos (27/11/2026). Pelo nome
    do teste, para dar sempre a mesma parte em toda máquina e em todo processo do xdist."""
    return zlib.crc32(nodeid.encode()) % partes


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.nodeid in TESTES_LENTOS:
            item.add_marker(pytest.mark.lento)
        if _na_lista(item.nodeid, TESTES_SERIAIS):
            item.add_marker(pytest.mark.serial)
    # CI_PARTE="i/N" (CI no Linux, 27/11/2026): este job roda só a parte i (1 a N) da suíte.
    parte = os.environ.get("CI_PARTE", "").strip()
    if parte:
        i, n = (int(x) for x in parte.split("/"))
        fora = [item for item in items if parte_do_teste(item.nodeid, n) != i - 1]
        if fora:
            config.hook.pytest_deselected(items=fora)
            items[:] = [item for item in items if parte_do_teste(item.nodeid, n) == i - 1]


# P.6c8a: fixtures dos testes vindos do MuroCalc (tests/test_muro_motor_*.py), as do `tests/conftest.py` do app, com o
# motor copiado em estructo/fundacoes/muros/motor: fixam os padrões de antes para os oráculos à mão do app (oráculo
# intacto, hipótese explícita)
@pytest.fixture(scope="module")
def vigas_norma_antes_d2250():
    """D-2250/D-2251 (13/12/2026): as vigas passaram a seguir as calculadoras do TQS (wk = a maior das duas expressões;
    taxa mínima absoluta da T sobre bw·h). Os oráculos à mão escritos pela norma (a menor; área total da T) ficam
    intactos e rodam com o comportamento de antes, que continua como opção nos critérios."""
    from estructo.vigas import els, flexao
    with pytest.MonkeyPatch.context() as mp:        # escopo de módulo: vale também nos fixtures de módulo dos casos
        mp.setattr(els.Fissuracao, "wk", property(lambda f: min(f.wk1, f.wk2) if f.fissurada else 0.0))
        mp.setattr(flexao, "_area_minima", lambda sec, crit: sec.area)
        yield


@pytest.fixture(scope="module")
def vigas_materiais_classe_antes_d2429():
    """VI.11c2u (D-2429, 21/12/2026): os oráculos à mão escritos com as resistências da classe (C30 = 30 MPa, CA-50 =
    500 MPa) rodam com o padrão de antes de `vigas_materiais_kgf_tqs` («não»), sem mudar o oráculo. A conversão do TQS
    tem o próprio teste (test_vigas_materiais_kgf_tqs_d2429)."""
    mp = _padrao_antigo("vigas_materiais_kgf_tqs", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def vigas_positivo_cg_antes_d2495():
    """VI.11c3h (D-2495, 22/12/2026): os oráculos à mão do positivo escritos com o d′ do arranjo rodam com o padrão de
    antes de `vigas_d_cg_minimo_positivo` («não»), sem mudar o oráculo. O d′ mínimo tem o próprio teste
    (test_vigas_cg_minimo_positivo_d2495)."""
    mp = _padrao_antigo("vigas_d_cg_minimo_positivo", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def lajes_materiais_classe_antes_d2430():
    """VI.11c2v (D-2430, 21/12/2026): os oráculos à mão das lajes escritos com as resistências da classe (C30 = 30 MPa,
    CA-50 = 500 MPa) rodam com o padrão de antes de `lajes_materiais_kgf_tqs` («não»), sem mudar o oráculo. A
    conversão do TQS tem o próprio teste (test_lajes_materiais_kgf_tqs_d2430)."""
    mp = _padrao_antigo("lajes_materiais_kgf_tqs", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def fundacoes_materiais_classe_antes_d2430():
    """VI.11c2v (D-2430): o mesmo para blocos e sapatas (`fundacoes_materiais_kgf_tqs` «não»); a conversão tem o próprio
    teste (test_fundacoes_materiais_kgf_tqs_d2430)."""
    mp = _padrao_antigo("fundacoes_materiais_kgf_tqs", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pilares_materiais_classe_antes_d2431():
    """VI.11c2w (D-2431, 21/12/2026): os testes dos pilares escritos com as resistências da classe rodam com o padrão de
    antes de `pilares_materiais_kgf_tqs` («não»), sem mudar o oráculo; a conversão tem o próprio teste
    (test_pilares_materiais_kgf_tqs_d2431)."""
    mp = _padrao_antigo("pilares_materiais_kgf_tqs", False)
    mp2 = _padrao_antigo("pilares_secao_malha_tqs", False)          # D-2626: a malha tem o próprio teste
    yield
    mp2.undo()
    mp.undo()


@pytest.fixture(scope="module")
def segunda_ordem_modulo_norma_antes_d2600():
    """VI.11d3c11 (D-2600, 23/12/2026): os oráculos à mão do γz, do FAVt e do P-Δ escritos com o módulo da 8.2.8 rodam
    com o padrão de antes de `segunda_ordem_modulo_tf_tqs` («não»), sem mudar o oráculo; o módulo do TQS tem o próprio
    teste (test_segunda_ordem_modulo_tqs_d2600)."""
    mp = _padrao_antigo("segunda_ordem_modulo_tf_tqs", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def servico_modulo_norma_antes_d2603():
    """VI.11d3c13 (D-2603, 23/12/2026): os oráculos das flechas e dos deslocamentos do vento escritos com o Ecs da 8.2.8 rodam
    com o padrão de antes de `servico_modulo_tf_tqs` («não»), sem mudar o oráculo; o módulo do TQS tem o próprio teste
    (test_servico_modulo_tqs_d2603)."""
    mp = _padrao_antigo("servico_modulo_tf_tqs", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def grelha_nl_incremental_antes_d2605():
    """VI.11d3c14 (D-2605, 23/12/2026): os oráculos escritos com a grelha não linear da D-821 (Ic bruta, expoente 3, iteração
    até o equilíbrio) rodam com o padrão de antes de `grelha_nl_metodo`, sem mudar o oráculo; o método do TQS tem o próprio
    teste (test_grelha_nl_incrementos_tqs_d2605)."""
    mp = _padrao_antigo("grelha_nl_metodo", "Incremental com relaxação")
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pilares_le_piso_a_piso_antes_d2449():
    """VI.11d2n (D-2449, 22/12/2026): os testes escritos com ℓe = altura do lance como mínimo (λ = 3,00·√12/h) rodam com
    o padrão de antes de `pilares_le_entre_eixos` («não»), sem mudar o oráculo; a regra nova tem o próprio teste
    (test_pilares_le_entre_eixos_d2449)."""
    mp = _padrao_antigo("pilares_le_entre_eixos", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pilares_n_topo_antes_d2433():
    """VI.11c2x (D-2433, 21/12/2026): os testes dos pilares escritos com o N de cada seção (o do topo no topo) rodam
    com o padrão de antes de `pilares_n_da_base_no_lance` («não»), sem mudar o oráculo; a regra nova tem o próprio
    teste (test_pilares_le_viga_n_base_d2432_d2433)."""
    mp = _padrao_antigo("pilares_n_da_base_no_lance", False)
    yield
    mp.undo()


@pytest.fixture
def padroes_antes_861(monkeypatch):
    """Item 8.61 do MuroCalc: cobrimento de 50 mm no contato com o solo e sem solo à frente."""
    from estructo.fundacoes.muros.motor import trecho as P
    novo = P.new_materials
    monkeypatch.setattr(P, 'new_materials', lambda: dict(novo(), cover_soil=0.05))
    monkeypatch.setattr(P, 'H_FRONT_PADRAO', 0.0)
    yield


@pytest.fixture
def capacidade_antes_873(monkeypatch):
    """Item 8.73 do MuroCalc: capacidade de carga só pelo Das (sem a envoltória do EN 1997, Anexo D)."""
    from estructo.fundacoes.muros.motor import estabilidade as S
    monkeypatch.setattr(S, 'CAPACIDADE_ENVOLTORIA_EN', False)
    yield


@pytest.fixture
def arranjo_antes_877(monkeypatch):
    """Item 8.77 do MuroCalc (P.6c8b): a armadura principal do muro em L passou a ficar por fora, com a distribuição por
    dentro; os oráculos do arranjo anterior (distribuição por fora) fixam o modelo de antes. Sem os caches da tela do
    app, que o Estructo não tem."""
    from estructo.fundacoes.muros.motor import armadura as AR
    from estructo.fundacoes.muros.motor import armadura_auto_muro as AM
    AM._MEMO.clear()
    monkeypatch.setattr(AR, 'ARRANJO_877', False)
    yield
    AM._MEMO.clear()


@pytest.fixture(scope='module')
def bloco_antes_867():
    """Item 8.67 do MuroCalc (P.6c10): o modelo do bloco anterior ao bloco de coroamento, para os oráculos de então."""
    from estructo.fundacoes.muros.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'MODELO_COROAMENTO', False)
        yield


@pytest.fixture
def estacas_antes_872(monkeypatch):
    """Item 8.72 do MuroCalc (P.6c10): a envoltória das estacas sem a variante da cunha do talão."""
    from estructo.fundacoes.muros.motor import estacas as EST
    monkeypatch.setattr(EST, 'ENVOLTORIA_CUNHA', False)
    yield


@pytest.fixture
def cortante_eixo_antes_218():
    """D-218 do MuroCalc (P.6c10): o cortante da viga longitudinal do bloco no eixo da estaca, para os oráculos de então."""
    from estructo.fundacoes.muros.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'CORTANTE_D2', False)
        yield


@pytest.fixture(scope='module')
def cortante_eixo_antes_218_modulo():
    from estructo.fundacoes.muros.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'CORTANTE_D2', False)
        yield


@pytest.fixture
def tracao_sem_padrao_219():
    """D-219 do MuroCalc (P.6c10): tração não informada sem o padrão de 70 % da compressão (regra de antes)."""
    from estructo.fundacoes.muros.motor import estacas as EST
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(EST, 'FRACAO_TRACAO_PADRAO', None)
        yield


@pytest.fixture(autouse=True)
def miniaturas_do_modelo_isoladas(tmp_path, monkeypatch):
    """26/11/2026: as miniaturas estáticas do modelo nunca vão para a pasta real do usuário nos testes."""
    monkeypatch.setattr("estructo_ui.principal.miniaturas_modelo.PASTA_BASE", tmp_path / "miniaturas")


@pytest.fixture(autouse=True)
def mouse_solto_ao_fim():
    """27/11/2026: um teste que aperta o botão do mouse e não o solta na mesma janela deixa o Qt achando que o botão
    continua apertado (`QApplication.mouseButtons()`); `mcp_sessao.interface_ocupada()` lê isso como «o engenheiro está
    arrastando» e as miniaturas do modelo e as propostas da IA esperam para sempre nos testes seguintes do processo
    (test_miniaturas_modelo e test_mcp_m2b no CI). Deixam assim os testes de dois cliques que abrem outra janela (o
    segundo clique é solto nela): test_navegador, test_titulo_e_dimensao, test_cargas_editaveis_23_11. Ao fim de cada
    teste, o botão que ficou apertado é solto, e a tecla modificadora também (24/12/2026)."""
    yield
    soltar_mouse_e_teclas()


@pytest.fixture
def soltar_teclas():
    """A limpeza do fim de cada teste, como função (o nome `conftest` não se importa: há outro em tests/sapatacalc)."""
    return soltar_mouse_e_teclas


def soltar_mouse_e_teclas() -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    # 29/11/2026: menu (popup) ou diálogo modal que um teste deixa aberto dá o mesmo efeito
    # («há um menu aberto» / «há uma janela de diálogo aberta»): as miniaturas esperavam para sempre nos lotes do CI.
    for _ in range(10):
        aberto = QApplication.activePopupWidget() or QApplication.activeModalWidget()
        if aberto is None:
            break
        aberto.close()
        QApplication.processEvents()
    botoes = QApplication.mouseButtons()
    # 24/12/2026: `keyClick(..., ShiftModifier)` deixa o Shift apertado para o Qt; no teste seguinte o `selectRow` de uma tabela
    # de seleção múltipla não escolhe a linha (test_emissao::test_ok_desligado_sem_alteracao no pré-teste do #2107)
    teclas = QApplication.keyboardModifiers() != Qt.KeyboardModifier.NoModifier
    if botoes == Qt.MouseButton.NoButton and not teclas:
        return
    alvo = QWidget()
    alvo.show()
    if teclas:
        QTest.keyRelease(alvo, Qt.Key.Key_Shift)
    for botao in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
        if botoes & botao:
            QTest.mouseRelease(alvo, botao)
    alvo.close()
    alvo.deleteLater()


@pytest.fixture
def area_de_carga_nos_eixos(monkeypatch):
    """D-378: os oráculos à mão escritos antes da regra do TQS tomam a carga distribuída da laje no contorno nos eixos
    das vigas (critério `cargas_area_laje` = «Contorno da laje»). Os módulos com esses oráculos usam esta fixture
    (`pytestmark`), sem mudar o oráculo; a regra entre as faces tem o próprio teste (test_cargas_area_entre_faces)."""
    from estructo.cargas import somatorios as som
    monkeypatch.setattr(som, "area_entre_faces", lambda projeto, edificio: False)


@pytest.fixture
def escada_em_projecao(monkeypatch):
    """D-1676: os oráculos à mão escritos antes da regra do TQS tomam as cargas lançadas do lance de escada na projeção
    horizontal (critério `cargas_area_escada` = «Projeção horizontal»). Os módulos com esses oráculos usam esta fixture
    (`pytestmark`), sem mudar o oráculo; a área inclinada tem o próprio teste (test_escada_area_inclinada_d1676)."""
    from estructo.cargas import somatorios as som
    monkeypatch.setattr(som, "escada_na_area_inclinada", lambda projeto, edificio: False)


@pytest.fixture
def vigas_pela_grelha(monkeypatch):
    """D-379: os oráculos e as geometrias de armadura escritos antes da troca tomam os esforços das vigas da grelha do
    pavimento (critério `vigas_esforcos` = «Grelha do pavimento»). Os módulos com eles usam esta fixture (`pytestmark`);
    as vigas pelo pórtico têm o próprio teste (test_vigas_esforcos_portico)."""
    from estructo.vigas import processamento as pv
    monkeypatch.setattr(pv, "esforcos_do_portico", lambda projeto, edificio: False)


@pytest.fixture
def plastifica_face_ao_eixo(monkeypatch):
    """D-377: os oráculos escritos antes da regra do TQS plastificam o trecho todo da barra de laje da face ao eixo da
    viga (G12). Os módulos com eles usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `grelha_comprimento_plastificado` vira 1 m (maior que meia viga = da face ao eixo); valor dado no projeto continua
    valendo. A ponta de 0,01 cm do TQS tem o próprio teste (test_grelha_plastificacao_d377)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "grelha_comprimento_plastificado" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=1.0)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def vigas_sem_mesa_na_nervurada(monkeypatch):
    """D-1056: os oráculos escritos antes da mesa da capa (viga ao lado de nervurada ou treliçada retangular) usam esta
    fixture (`pytestmark`), sem mudar o oráculo: o padrão de `portico_mesa_capa_nervurada` vira 0 (valor dado no
    projeto continua valendo). A mesa da capa tem o próprio teste (test_mesa_nervurada_d1056)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave in ("portico_mesa_capa_nervurada", "grelha_mesa_capa_nervurada") and v.escopo == "padrão":
            return dataclasses.replace(v, valor=0.0)
        if chave == "portico_mesa_capa_minima" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=0.08)          # D-2307: o limite de antes (capa 0,05 retangular)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def trelicada_antes_da_s5d3(monkeypatch):
    """S.5d3 (D-190): os oráculos da treliçada escritos antes da rodada do TQS usam esta fixture (`pytestmark`), sem
    mudar o oráculo: os padrões voltam às hipóteses antigas da D-190 (transversais da capa, alma trapezoidal, torção da
    vigota ÷ 200, ponta da vigota pela regra geral do G12). Valor dado no projeto continua valendo. A regra nova tem o
    próprio teste (test_grelha_trelicada_s5d3)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo
    antigos = {"grelha_trelicada_transversais": 1.0, "grelha_trelicada_alma_retangular": 0.0,
               "grelha_divisor_torcao_trelicadas": 200.0, "grelha_comprimento_plastificado_trelicada": 0.0}

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave in antigos and v.escopo == "padrão":
            return dataclasses.replace(v, valor=antigos[chave])
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def bordas_antes_da_s5d5(monkeypatch):
    """S.5d5 (D-1058): os oráculos da treliçada escritos antes das sondas de borda do TQS usam esta fixture
    (`pytestmark`), sem mudar o oráculo: sem a transversal de borda da treliçada e com a faixa de borda dividida a
    cada meio intereixo (f = 0,5 da S.5d4). Valor dado no projeto continua valendo. A regra nova tem o próprio teste
    (test_grelha_bordas_s5d5)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo
    antigos = {"grelha_trelicada_transversal_borda": 0.0, "grelha_trelicada_largura_faixa_borda": 0.5}

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave in antigos and v.escopo == "padrão":
            return dataclasses.replace(v, valor=antigos[chave])
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def puncao_laje_borda_na_face_d490(monkeypatch):
    """A punção da laje lisa abre o contorno perto do bordo como o TQS desde a D-2736. Os testes escritos para a borda livre na face do pilar (D-490)
    usam esta fixture, sem mudar o oráculo: o padrão de `puncao_laje_contorno_aberto` vira «Não» (valor dado no projeto continua valendo)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "puncao_laje_contorno_aberto" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=False)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture(scope="module")
def puncao_altura_util_camadas():
    """A altura útil da punção é a do TQS desde a D-3020 (h − cobrimento − 1,0 cm). Os módulos com oráculos escritos com a camada real e o estribo
    (D-490, D-495, D-506) usam esta fixture, sem mudar o oráculo: o padrão de `puncao_altura_util_tqs` vira «Não»."""
    import dataclasses

    from estructo import criterios as cr
    antes = cr.POR_CHAVE["puncao_altura_util_tqs"]
    novo = dataclasses.replace(antes, padrao=False)
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(cr.POR_CHAVE, antes.chave, novo)
        mp.setattr(cr, "CATALOGO", tuple(novo if d.chave == antes.chave else d for d in cr.CATALOGO))
        yield


@pytest.fixture
def rho_da_puncao_pela_minima(monkeypatch):
    """L.10n7 (D-506): os oráculos da punção no capitel escritos antes do ρ pelas barras usam a taxa mínima da Tabela
    17.3 (D-490). Os testes com eles usam esta fixture, sem mudar o oráculo: o padrão de `puncao_rho_pelas_barras` vira
    «Não» (valor dado no projeto continua valendo)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "puncao_rho_pelas_barras" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=False)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def nervurada_linhas_no_intereixo(monkeypatch):
    """K.3d5m2 (D-1079): os oráculos escritos antes da faixa de borda única da nervurada (D-1058) usam esta fixture, sem
    mudar o oráculo: o padrão de `grelha_nervurada_faixa_borda` volta a 0, linhas no intereixo até a face (valor dado
    no projeto continua valendo). A faixa de borda tem os próprios testes (test_grelha_bordas_s5d5 e
    test_nervurada_eixos_da_forma_k3d5m)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "grelha_nervurada_faixa_borda" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=0.0)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


_ANTES_DA_D2240 = {"grelha_largura_faixa_malha": 0.0, "grelha_mola_secao_varia_tqs": 0.0,
                   "grelha_nervura_ate_a_face": 0.0, "grelha_capitel_malha_tqs": 0.0, "grelha_carga_capitel_tqs": 0.0,
                   "portico_mesa_meia_distancia": 1.0, "puncao_protensao": True,
                   "lajes_prot_cortante_com_protensao": "Sim",
                   "flecha_diferida_metodo": "αf (17.3.2.1.2)",           # AT.2 (D-2241)
                   "desaprumo_no_portico": 1.0,                           # AT.3 (D-2242)
                   "lajes_prot_hiper_por_inercia": 0.0,                   # AT.4 (D-1231)
                   "vento_base_no_primeiro_piso": False, "portico_viga_apoiada_continua": 0.0,                  # VI.11z19 (D-2351)
                   "grelha_pp_nervurada_tqs": False,                       # VI.11z29 (D-2355, ligado em 19/12/2026)
                   "grelha_cargas_nervurada_tqs": False}                   # VI.11z30 (D-2358)


def _padroes_antes_da_d2240(mp) -> None:
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave in _ANTES_DA_D2240 and v.escopo == "padrão":
            return dataclasses.replace(v, valor=_ANTES_DA_D2240[chave])
        return v
    mp.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture
def padroes_antes_da_d2240(monkeypatch):
    """D-2240 (13/12/2026, padrões de análise e dimensionamento = TQS): os oráculos escritos com os padrões anteriores
    usam esta fixture (`pytestmark`), sem mudar o oráculo: os padrões trocados voltam aos de antes (valor dado no
    projeto continua valendo). Cada regra do TQS tem o próprio teste."""
    _padroes_antes_da_d2240(monkeypatch)


@pytest.fixture(scope="module")
def padroes_antes_da_d2240_modulo():
    """O mesmo de `padroes_antes_da_d2240` para os módulos com fixtures de escopo de módulo (que são montadas antes
    das de função): use como `pytestmark` e peça-a nas fixtures de módulo que montam o modelo."""
    mp = pytest.MonkeyPatch()
    _padroes_antes_da_d2240(mp)
    yield
    mp.undo()


@pytest.fixture
def vigas_sem_trecho_rigido(monkeypatch):
    """K.3d5k2 (D-1078): os oráculos escritos com a barra da viga chegando ao nó do pilar usam esta fixture, sem mudar o
    oráculo: o padrão de `grelha_trecho_rigido_vigas` volta a 0 (valor dado no projeto continua valendo). O trecho
    rígido tem os próprios testes (test_grelha_trecho_rigido_k3d5k e test_puncao_do_modelo)."""
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "grelha_trecho_rigido_vigas" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=0.0)
        return v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)


@pytest.fixture(scope="module")
def faixas_d444():
    """D-1396 (08/12/2026): o padrão do %M1/%M2 das faixas positivas passou a 0,80/0,30 (TQS do escritório). Os
    módulos com oráculo escrito com o padrão antigo (0,90/0,05, leitura da D-444) usam este fixture
    (`pytestmark = pytest.mark.usefixtures("faixas_d444")`): o oráculo vale para aqueles valores do critério."""
    import dataclasses
    from estructo import criterios as cr
    with pytest.MonkeyPatch.context() as mp:
        for chave, valor in (("lajes_faixas_pm1", 0.90), ("lajes_faixas_pm2", 0.05)):
            mp.setitem(cr.POR_CHAVE, chave, dataclasses.replace(cr.POR_CHAVE[chave], padrao=valor))
        yield


@pytest.fixture(scope="module")
def carga_viga_no_rigido_antes_d2238():
    """VI.11e (D-2238, 14/12/2026): os oráculos escritos com a carga distribuída da viga inteira espalhada pelo trecho
    deformável (o total da viga preservado) usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `cargas_viga_sem_carga_no_rigido` volta a «não» (valor dado no projeto continua valendo). Escopo de módulo, para
    valer também nas fixtures de módulo que montam o pórtico. A regra do TQS tem o próprio teste."""
    import dataclasses

    from estructo import criterios as cr
    mp = pytest.MonkeyPatch()
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "cargas_viga_sem_carga_no_rigido" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=False)
        return v
    mp.setattr(cr, "valor_efetivo", valor_efetivo)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def plastificado_antes_d2239():
    """VI.11f (D-2239, 14/12/2026): os oráculos escritos com a ponta plastificada de 0,01 cm (leitura da D-377) usam
    esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de `grelha_comprimento_plastificado` volta a 0,0001 m
    (valor dado no projeto continua valendo). Escopo de módulo, para valer nas fixtures de módulo. A ponta de 1 cm do
    .GRE do TQS tem o próprio teste (test_grelha_plastificacao_d2239)."""
    import dataclasses

    from estructo import criterios as cr
    mp = pytest.MonkeyPatch()
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "grelha_comprimento_plastificado" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=0.0001)
        return v
    mp.setattr(cr, "valor_efetivo", valor_efetivo)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def nervurada_plastifica_antes_d2300():
    """VI.11g (D-2300, 14/12/2026): os oráculos escritos com a laje maciça plastificada sobre as vigas também na planta
    com nervurada ou treliçada usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `grelha_nervurada_plastifica_extremos` volta a 1 (valor dado no projeto continua valendo). Escopo de módulo, para
    valer nas fixtures de módulo. A regra do NERVURA.DAT tem o próprio teste (test_grelha_nervurada_plastifica_d2300)."""
    import dataclasses

    from estructo import criterios as cr
    mp = pytest.MonkeyPatch()
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        if chave == "grelha_nervurada_plastifica_extremos" and v.escopo == "padrão":
            return dataclasses.replace(v, valor=1.0)
        return v
    mp.setattr(cr, "valor_efetivo", valor_efetivo)
    yield
    mp.undo()


def _padrao_antigo(chave, valor, mp=None):
    """Troca o padrão de um critério. A fixture de TESTE passa o `monkeypatch` dela: ele é criado antes (fixtures
    automáticas) e desfeito por último, e com um MonkeyPatch à parte a troca feita depois por outra fixture guardava esta
    como «original» e a devolvia no fim, vazando o padrão antigo para o arquivo seguinte (22/12/2026). A fixture de
    módulo fica com o próprio, desfeito com `mp.undo()`."""
    import dataclasses

    from estructo import criterios as cr
    mp = mp or pytest.MonkeyPatch()
    original = cr.valor_efetivo

    def valor_efetivo(c, *args, **kwargs):
        v = original(c, *args, **kwargs)
        if c == chave and v.escopo == "padrão":
            return dataclasses.replace(v, valor=valor)
        return v
    mp.setattr(cr, "valor_efetivo", valor_efetivo)
    return mp


@pytest.fixture(scope="module")
def carga_laje_tributaria_antes_d2324():
    """VI.11z3 (D-2324, 15/12/2026): os oráculos escritos com a carga da laje maciça pela largura tributária e o fator
    linear da D-59 usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de `cargas_laje_pela_malha` volta a
    «não». A regra do TQS tem o próprio teste (test_carga_laje_pela_malha_d2324)."""
    mp = _padrao_antigo("cargas_laje_pela_malha", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def secao_laje_antes_d2337():
    """VI.11z13 (D-2337, 15/12/2026): os oráculos gravados com a seção da barra de laje maciça cortada junto do pilar
    (D-1085) usam esta fixture, sem mudar o oráculo: o padrão de `grelha_largura_secao_malha` volta a 0. A regra do TQS
    tem o próprio teste (test_grelha_secao_malha_d2337)."""
    mp = _padrao_antigo("grelha_largura_secao_malha", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pp_viga_pelo_volume_antes_d2329():
    """VI.11z6 (D-2329, 15/12/2026): os oráculos escritos com o peso próprio da viga na grelha pelo volume do somatório
    (sem os encontros) usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de `cargas_viga_pp_pela_secao`
    volta a «não». A regra do TQS tem o próprio teste (test_pp_viga_pela_secao_grelha_d2329)."""
    mp = _padrao_antigo("cargas_viga_pp_pela_secao", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pp_portico_pelo_volume_antes_d2330():
    """VI.11z7 (D-2330, 15/12/2026): os oráculos escritos com o peso próprio das vigas e dos pilares no pórtico pelo
    volume do somatório (sem os encontros) usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `portico_pp_pela_secao` volta a «não». A regra do TQS tem o próprio teste (test_portico_pp_pela_secao_d2330)."""
    mp = _padrao_antigo("portico_pp_pela_secao", False)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def pp_trelicada_pela_area_antes_d2331():
    """VI.11z8 (D-2331, 15/12/2026): os oráculos escritos com o peso próprio da laje treliçada pelo somatório espalhado
    na área tributária usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `grelha_pp_trelicada_pela_secao` volta a «não». A regra do TQS tem o próprio teste (test_pp_trelicada_pela_secao_d2331)."""
    mp = _padrao_antigo("grelha_pp_trelicada_pela_secao", False)
    yield
    mp.undo()


@pytest.fixture
def carga_laje_tributaria_no_teste_d2324(monkeypatch):
    """Como `carga_laje_tributaria_antes_d2324`, só no teste marcado (os outros do módulo ficam com a regra do TQS)."""
    _padrao_antigo("cargas_laje_pela_malha", False, monkeypatch)
    yield


@pytest.fixture
def borda_da_nervurada_em_t_antes_d2640(monkeypatch):
    """VI.11e3o1 (D-2640): os oráculos escritos com a nervura junto da viga em T e as barras no eixo dela usam esta fixture, sem mudar o
    oráculo. A regra do TQS tem o próprio teste (test_laje_nervurada_borda_retangular_d2640)."""
    _padrao_antigo("lajes_nervurada_borda_retangular", False, monkeypatch)
    yield


@pytest.fixture
def malha_da_nervurada_antes_d2995(monkeypatch):
    """VI.11h3 (D-2995, 25/12/2026): os oráculos escritos com nervuras dentro da faixa maciça larga e com a linha pelo centro do
    pilar usam esta fixture no teste marcado, sem mudar o oráculo. As regras do TQS têm o próprio teste
    (test_nervurada_recortada_minimo_d2995)."""
    _padrao_antigo("grelha_nervurada_faixa_larga_tqs", 0.0, monkeypatch)
    _padrao_antigo("grelha_nervurada_linha_pilar_tqs", 0.0, monkeypatch)
    yield


@pytest.fixture
def malha_dos_furos_tambem_no_iv(monkeypatch):
    """VI.11h5 (D-3123, 25/12/2026): a malha pela partição dos furos (D-2934) passou a valer só no Modelo VI. Os testes dela usam
    edifícios no Modelo IV e ligam a opção 2 aqui, sem mudar o oráculo; o padrão tem o próprio teste (test_malha_dos_furos_por_modelo_d3123)."""
    _padrao_antigo("grelha_nervurada_bi_particao_furos", 2.0, monkeypatch)
    yield


@pytest.fixture
def faixa_nervurada_na_base_antes_d2333(monkeypatch):
    """VI.11z9 (D-2333, 15/12/2026): os oráculos escritos com a faixa de borda da nervurada medida até a base do vazio
    (embaixo) usam esta fixture no teste marcado, sem mudar o oráculo: o padrão de
    `grelha_nervurada_faixa_borda_vazio_medio` volta a 0. A regra do TQS tem o próprio teste
    (test_faixa_borda_nervurada_vazio_medio_d2333)."""
    _padrao_antigo("grelha_nervurada_faixa_borda_vazio_medio", 0.0, monkeypatch)
    yield


@pytest.fixture(scope="module")
def faixa_nervurada_na_base_modulo_antes_d2333():
    """Como `faixa_nervurada_na_base_antes_d2333`, no módulo inteiro (`pytestmark`), para as grelhas montadas em
    fixture de módulo."""
    mp = _padrao_antigo("grelha_nervurada_faixa_borda_vazio_medio", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def portico_viga_apoiada_rotula_antes_d2352():
    """VI.11z20 (D-2352, 16/12/2026): os oráculos do pórtico escritos com a rótula na ponta da viga apoiada em viga
    (D-51/D-1930) usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de `portico_viga_apoiada_continua`
    volta a 0. A regra nova tem o próprio teste (test_portico_viga_apoiada_continua_d2352)."""
    mp = _padrao_antigo("portico_viga_apoiada_continua", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def viga_apoiada_rotula_antes_d2302():
    """VI.11i (D-2302, 14/12/2026): os oráculos escritos com a rótula na ponta da viga apoiada em viga (D-51) usam esta
    fixture (`pytestmark`), sem mudar o oráculo: o padrão de `grelha_viga_apoiada_continua` volta a 0 (valor dado no
    projeto continua valendo). A regra nova tem o próprio teste (test_grelha_canto_viga_apoiada_d2302)."""
    mp = _padrao_antigo("grelha_viga_apoiada_continua", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def faixa_larga_antes_d3136():
    """VI.11f4j (D-3136, 25/12/2026): os oráculos escritos sem as transversais na faixa maciça larga de borda da treliçada usam esta
    fixture, sem mudar o oráculo: o padrão de `grelha_trelicada_faixa_larga_transversais` volta a 0. A regra nova tem o próprio
    teste (test_faixa_larga_trelicada_d3136)."""
    mp = _padrao_antigo("grelha_trelicada_faixa_larga_transversais", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def ponta_equivalente_antes_d2303():
    """VI.11i (D-2303, 14/12/2026): os oráculos escritos com a ponta plastificada da laje num trecho só com a inércia
    equivalente (D-377) usam esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de
    `grelha_ponta_plastificada_barra_propria` volta a 0. A regra nova tem o próprio teste
    (test_grelha_canto_viga_apoiada_d2302)."""
    mp = _padrao_antigo("grelha_ponta_plastificada_barra_propria", 0.0)
    yield
    mp.undo()


@pytest.fixture
def malha_no_pilar_antes_d2367(monkeypatch):
    """VI.11c (D-2367, 20/12/2026): os oráculos escritos com a linha da laje que atravessa o pilar ligada ao G11 nas faces
    ou ao centroide (antes da D-2124/D-2125 por padrão) usam esta fixture, sem mudar o oráculo: os padrões de
    `grelha_malha_dentro_do_pilar` e `grelha_laje_cruza_viga_no_pilar` voltam a 0. As regras novas têm os próprios
    testes (test_grelha_malha_dentro_do_pilar_d2125, test_grelha_viga_pela_face_d2123,
    test_grelha_apoio_viga_no_centroide_d2367)."""
    _padrao_antigo("grelha_malha_dentro_do_pilar", 0.0, monkeypatch)
    _padrao_antigo("grelha_laje_cruza_viga_no_pilar", 0.0, monkeypatch)
    yield


@pytest.fixture(scope="module")
def malha_no_pilar_antes_d2367_modulo():
    """O mesmo de `malha_no_pilar_antes_d2367` para o módulo inteiro (fixtures de módulo que geram a grelha)."""
    m1 = _padrao_antigo("grelha_malha_dentro_do_pilar", 0.0)
    m2 = _padrao_antigo("grelha_laje_cruza_viga_no_pilar", 0.0)
    yield
    m2.undo()
    m1.undo()


@pytest.fixture(scope="module")
def linha_na_face_antes_d2304():
    """VI.11j (D-2304, 14/12/2026): os oráculos escritos com a linha da malha exatamente sobre a face de uma viga usam
    esta fixture (`pytestmark`), sem mudar o oráculo: o padrão de `grelha_linha_na_face_viga_sai` volta a 0. A regra
    nova tem o próprio teste (test_grelha_linha_na_face_d2304)."""
    mp = _padrao_antigo("grelha_linha_na_face_viga_sai", 0.0)
    yield
    mp.undo()


@pytest.fixture
def celulas_antes_d2414(monkeypatch):
    """VI.11c2b3 (D-2414, 20/12/2026): os oráculos escritos com a nervurada sem as células sem fôrma na malha (padrão 0
    da D-1941 até a D-2414) usam esta fixture, sem mudar o oráculo: o padrão de `grelha_nervurada_celulas_tqs` volta a
    0. A regra tem os próprios testes (test_grelha_nervurada_celulas_tqs_d1941, test_grelha_celula_borda_na_viga_d2414)."""
    _padrao_antigo("grelha_nervurada_celulas_tqs", 0.0, monkeypatch)
    yield


@pytest.fixture
def bordo_livre_antes_d2739(monkeypatch):
    """VI.11e6c (D-2739, 24/12/2026): os oráculos escritos com a malha da maciça anterior no bordo livre (barra sobre ele,
    largura cortada nele, linha extra em cada direção do pilar sem viga) usam esta fixture, sem mudar o oráculo: o padrão de
    `grelha_bordo_livre_tqs` volta a 0. A regra do TQS tem os próprios testes (test_grelha_bordo_livre_d2739)."""
    _padrao_antigo("grelha_bordo_livre_tqs", 0.0, monkeypatch)
    yield


@pytest.fixture
def elo_rigido_antes_d2419(monkeypatch):
    """VI.11c2k (D-2419, 21/12/2026): os oráculos escritos com os elos da grelha como corpo rígido (antes da D-2419) usam
    esta fixture, sem mudar o oráculo: o padrão de `grelha_elo_elastico_tqs` volta a 0. A regra tem o próprio teste
    (test_grelha_elo_elastico_d2419)."""
    _padrao_antigo("grelha_elo_elastico_tqs", 0.0, monkeypatch)
    yield


@pytest.fixture(scope="module")
def elo_rigido_antes_d2419_modulo():
    """O mesmo de `elo_rigido_antes_d2419` para o módulo inteiro (fixtures de módulo que geram a grelha)."""
    mp = _padrao_antigo("grelha_elo_elastico_tqs", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def mesa_larga_antes_d2418_modulo():
    """VI.11c2j (D-2418, 21/12/2026): os oráculos escritos com a mesa da nervura alargada pela largura tributária (antes
    da D-2418) usam esta fixture, sem mudar o oráculo: o padrão de `grelha_nervura_mesa_maxima_intereixo` volta a 0. A
    regra tem o próprio teste (test_grelha_nervura_mesa_maxima_d2418)."""
    mp = _padrao_antigo("grelha_nervura_mesa_maxima_intereixo", 0.0)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def celulas_antes_d2414_modulo():
    """O mesmo de `celulas_antes_d2414` para o módulo inteiro (fixtures de módulo que geram a grelha)."""
    mp = _padrao_antigo("grelha_nervurada_celulas_tqs", 0.0)
    yield
    mp.undo()


@pytest.fixture
def resto_uniforme_antes_d2421(monkeypatch):
    """VI.11c2m (D-2421, 21/12/2026): os oráculos escritos com o resto da nervurada uniforme nas faixas (antes da D-2421)
    usam esta fixture, sem mudar o oráculo: o padrão de `grelha_resto_nervurada_pela_largura_tqs` volta a «não». A regra
    tem o próprio teste (test_grelha_resto_nervurada_d2421)."""
    _padrao_antigo("grelha_resto_nervurada_pela_largura_tqs", False, monkeypatch)
    yield


@pytest.fixture
def nervuras_sem_faixas_antes_d2641(monkeypatch):
    """VI.11e3o (D-2641): os oráculos escritos com o momento das nervuras agrupado pelas linhas da grelha (a junto da viga na mesma média)
    usam esta fixture, sem mudar o oráculo. A regra do TQS tem o próprio teste (test_laje_nervurada_faixas_d2641)."""
    _padrao_antigo("lajes_nervurada_faixas_tqs", False, monkeypatch)
    yield


@pytest.fixture(scope="module")
def nervuras_sem_faixas_antes_d2641_modulo():
    """Como `nervuras_sem_faixas_antes_d2641`, para as lajes processadas uma vez por arquivo."""
    mp = _padrao_antigo("lajes_nervurada_faixas_tqs", False)
    yield
    mp.undo()


@pytest.fixture
def negativo_do_lado_antes_d2643(monkeypatch):
    """VI.11e3r (D-2643): os oráculos escritos com um negativo só em todo o lado da bidirecional usam esta fixture, sem mudar o oráculo. A
    regra do TQS, por faixa, tem o próprio teste (test_laje_nervurada_negativo_faixas_d2643)."""
    _padrao_antigo("lajes_nervurada_negativo_faixas_tqs", False, monkeypatch)
    yield


@pytest.fixture(scope="session")
def capitel_pelo_medio():
    """VI.11l4 (D-4330, 26/12/2026): os oráculos do negativo do capitel escritos com o momento médio na largura dele (D-503 item 2) rodam
    com `lajes_nervurada_capitel_faixas_tqs` em «não» no projeto do teste, sem mudar o oráculo. As faixas do TQS têm o próprio teste
    (test_laje_nervurada_capitel_faixas_d4330)."""
    def ligar(proj, ed):
        from estructo.modelo import Criterio
        proj.criterios.append(Criterio("lajes_nervurada_capitel_faixas_tqs", False, "edifício", ed.id))
    return ligar
