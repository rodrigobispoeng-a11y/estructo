"""M5 (12/12/2026, Eng. Rodrigo: «mudar de pavimento, mover uma viga, pilar, laje (...) dentro do modelador deve ser
instantânea, abaixo de 100 ms, sempre»; conferência «como o TQS, em segundo plano», cartão de 12/12 01h47 UTC).

A conferência adiada do MS.5d rodava num bloco só (60 a 90 ms no OBRA-7, 112 a 200 com o 3D) logo depois de cada
comando. Agora ela vai em fatias de até `FATIA_CONFERENCIA_MS`, com a tela atendendo os eventos entre elas.

Oráculo: a própria validação inteira (`modelo.validar`, `Historico.validar_agora`, `comandos._retrato`), que já é a
referência dos testes antigos. A conferência em fatias tem de dar a MESMA lista (caminho, mensagem, severidade,
chave, na mesma ordem) e guardar o mesmo resultado, e nunca guardar uma conferência pela metade de um modelo que mudou.
"""
import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio, validar
from estructo.modelo import _validar_em_passos
from estructo.modelo import comandos as cmd
from estructo.modelo import consistencia_planta as cp
from tests.test_elementos_fisicos import _modelo, _pav


def _lista(problemas):
    return [(p.severidade, p.caminho, p.mensagem, p.chave) for p in problemas]


def _projeto_exemplo():
    import tools.exemplo_3d as ex
    return ex.projeto_exemplo()


def _projeto_com_erro():
    """Modelo pequeno com uma abertura movida para fora da laje (erro que só a validação inteira vê, MS.5d)."""
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cmd.Historico(proj)
    h.conferir_depois = True
    tipo = _pav(e, "Tipo")
    abertura = next(a for a in tipo.aberturas if a.nome == "A1")
    h.executar(cmd.mover(e, [abertura.id], 20.0, 0.0))
    return proj, h


def _esgotar(passos, memo=None):
    n = 0
    while True:
        with cp.memorizado({} if memo is None else memo):
            try:
                next(passos)
            except StopIteration as fim:
                return fim.value, n
        n += 1


@pytest.mark.parametrize("fazer", [_projeto_exemplo, lambda: _projeto_com_erro()[0]])
@pytest.mark.parametrize("documentos", [True, False])
def test_validacao_em_passos_da_a_mesma_lista(fazer, documentos):
    proj = fazer()
    marcas_a, marcas_b = [], []
    inteira = validar(proj, documentos, marcas_documentos=marcas_a)
    em_passos, n = _esgotar(_validar_em_passos(proj, documentos, None, marcas_b), {})
    assert _lista(em_passos) == _lista(inteira)
    assert [(id(e), k, b) for e, k, b in marcas_b] == [(id(e), k, b) for e, k, b in marcas_a]
    pavimentos = sum(len(e.pavimentos) for e in proj.edificios)
    assert n > pavimentos          # passos menores que uma planta (um elemento, uma parte da planta)


@pytest.mark.parametrize("documentos", [True, False])
def test_retrato_em_passos_e_o_mesmo(documentos):
    proj = _projeto_exemplo()
    retrato, n = _esgotar(cmd._retrato_em_passos(proj, documentos))
    assert retrato == cmd._retrato(proj, documentos)
    assert n > 1


def test_historico_em_passos_guarda_o_mesmo_que_validar_agora():
    proj, h = _projeto_com_erro()
    assert h.problemas() is None                     # MS.5d: a validação inteira ainda não veio
    guardou, _n = _esgotar(h.validar_em_passos(), {})
    assert guardou is True
    em_passos = h.problemas()
    assert em_passos is not None and any("sai do contorno" in p.mensagem for p in em_passos)
    h2 = cmd.Historico(proj)                         # a referência: a conferência num bloco só
    h2._mudancas, h2.conferir_depois = h._mudancas, True
    h2.validar_agora()
    assert _lista(em_passos) == _lista(h2.problemas())
    assert _lista(em_passos) == _lista(validar(proj))
    assert h._erros_guardados(False) == h2._erros_guardados(False)


def test_modelo_mudado_no_meio_nao_guarda_a_conferencia():
    proj, h = _projeto_com_erro()
    passos = h.validar_em_passos()
    marca = h.marca_do_modelo()
    with cp.memorizado({}):
        next(passos)
    h.desfazer()                                     # um comando entre duas fatias
    assert h.mudou_desde(marca)
    guardou, _n = _esgotar(passos, {})
    assert guardou is False and h.problemas() is None


# --- a tela ------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    proj = _projeto_exemplo()
    j.definir_projeto(proj)
    j.historico.conferir_depois = True               # como no programa (os testes antigos desligam, conftest)
    return j, proj


def _mover_pilar(j, proj, dx=0.05):
    e = proj.edificios[0]
    pilar = e.pilares[len(e.pilares) // 2]
    assert j._executar_dominio(cmd.mover(e, [pilar.id], dx, 0.0))


def _esperar(qtbot, j):
    qtbot.waitUntil(lambda: getattr(j, "_conferencia_em_curso", None) is None, timeout=20000)


def test_tela_confere_em_fatias_e_mostra_a_mesma_lista(janela, qtbot):
    j, proj = janela
    j.FATIA_CONFERENCIA_MS = 0                        # um passo por fatia: o máximo de idas ao laço de eventos
    fatias = []
    continuar = j._continuar_conferencia
    j._continuar_conferencia = lambda: (fatias.append(1), continuar())
    _mover_pilar(j, proj)
    assert j.historico.problemas() is None
    j._conferir_agora()
    assert j._conferencia_em_curso is not None        # a primeira fatia não termina a conferência
    _esperar(qtbot, j)
    assert len(fatias) > len(proj.edificios[0].pavimentos)
    problemas = j.historico.problemas(j.memo_documentos())
    assert problemas is not None
    assert _lista(problemas) == _lista(validar(proj, memo_documentos=j.memo_documentos()))
    from estructo.auditoria import auditar
    assert j.lista_ocorrencias.count() == len(problemas) + len(auditar(proj))


def test_tela_larga_a_conferencia_se_o_modelo_muda_e_refaz(janela, qtbot):
    j, proj = janela
    j.FATIA_CONFERENCIA_MS = 0
    _mover_pilar(j, proj)
    j._conferir_agora()
    primeira = j._conferencia_em_curso
    assert primeira is not None
    _mover_pilar(j, proj, -0.05)                      # comando entre duas fatias: aquela conferência não vale mais
    qtbot.waitUntil(lambda: j._conferencia_em_curso is not primeira, timeout=5000)
    assert j.historico.problemas() is None            # nada guardado do modelo velho
    j._conferir_agora()
    _esperar(qtbot, j)
    assert _lista(j.historico.problemas(j.memo_documentos())) == _lista(validar(proj,
                                                                               memo_documentos=j.memo_documentos()))
