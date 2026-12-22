"""I4 do ranking de desempenho (11/12/2026): o `Historico` usa os erros do "depois" do comando anterior como "antes" do
seguinte, quando o modelo não mudou entre os dois, em vez de validar o projeto de novo.

Oráculo: a regra de recusa não muda (um comando é recusado se e só se cria erro grave novo, contado pela validação
completa do estado de antes). Cada teste confere a recusa contra `validar` chamado à mão e conta as validações feitas
pelo histórico. O limite de tempo para guardar fica em zero aqui (o modelo de teste valida em milissegundos)."""
import pytest

from estructo.modelo import ERRO, Obra, Projeto, adicionar_edificio, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx(monkeypatch):
    monkeypatch.setattr(cmd, "VALIDACAO_QUE_VALE_GUARDAR_S", -1.0)
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    chamadas = []
    original = cmd._erros

    def contar(projeto, documentos=True):
        chamadas.append(documentos)
        return original(projeto, documentos)
    monkeypatch.setattr(cmd, "_erros", contar)
    return proj, e, cmd.Historico(proj), chamadas


def _viga(e, nome):
    return next(v for v in _pav(e, "Tipo").vigas if v.nome == nome)


def test_segundo_comando_valida_uma_vez_so(ctx):
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    assert len(chamadas) == 2                       # o primeiro valida antes e depois
    chamadas.clear()
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.22))
    assert len(chamadas) == 1                       # o "antes" é o "depois" guardado
    assert _viga(e, "V1").b == 0.22


def test_recusa_igual_com_o_antes_guardado(ctx):
    proj, e, h, chamadas = ctx
    tipo = _pav(e, "Tipo")
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    chamadas.clear()
    with pytest.raises(cmd.ComandoRecusado, match="nome de viga repetido"):
        h.executar(cmd.criar(e, el.Viga("V1", pontos=[(0, 0), (1, 0)]), tipo.id))
    assert len(chamadas) == 1
    chamadas.clear()                                 # a recusa devolve o modelo: o guardado continua valendo
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.25))
    assert len(chamadas) == 1


def test_mudanca_por_fora_do_historico_valida_de_novo(ctx):
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    # erro criado por fora do histórico, sem registrar_alteracao: o retrato do modelo muda e o "antes" é refeito
    _viga(e, "V2").nome = "V1"
    erros = [p for p in validar(proj) if p.severidade == ERRO]
    assert any("nome de viga repetido" in p.mensagem for p in erros)
    chamadas.clear()
    h.executar(cmd.alterar(e, _pav(e, "Tipo").vigas[0].id, b=0.21))
    assert len(chamadas) == 2                       # o erro já existia: o comando passa, validado de novo


def test_registrar_alteracao_ou_desfazer_invalida_o_guardado(ctx):
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    proj.registrar_alteracao()
    chamadas.clear()
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.21))
    assert len(chamadas) == 2
    h.desfazer()
    chamadas.clear()
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.23))
    assert len(chamadas) == 2


def test_conferencia_de_documentos_diferente_valida_de_novo(ctx):
    from estructo.desenho import documento as dd
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))      # guardado sem os documentos
    chamadas.clear()
    h.executar(cmd.criar(e, dd.DocumentoDesenho(nome="D1", niveis=[dd.NivelDesenho(9, "Geral")])))
    assert chamadas == [True, True]                 # mexe em documento: valida com eles, antes e depois


def test_retrato_ve_lista_mudada_por_dentro_e_ignora_a_revisao():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    viga = _pav(e, "Tipo").vigas[0]
    r = cmd._retrato(proj)
    viga.revisao += 5
    assert cmd._retrato(proj) == r
    viga.pontos.append((9.0, 9.0))
    assert cmd._retrato(proj) != r


def test_problemas_do_historico_iguais_a_validar_com_documentos(ctx):
    """A lista que a tela pede ao histórico é a de `validar(projeto)` (com documentos e avisos), na mesma ordem."""
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    proj, e, h, _ = ctx
    assert h.problemas() is None                             # nada validado ainda
    ruim = dd.DocumentoDesenho(nome="Ruim", niveis=[dd.NivelDesenho(9, "Geral")])
    ruim.objetos = [dd.ObjetoDesenho(77, Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]), id="L")]
    e.documentos.append(ruim)                                 # documento inválido de arquivo antigo
    proj.registrar_alteracao()
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))     # não mexe em documento: validado sem eles
    esperado = [(p.severidade, p.caminho, p.mensagem, p.chave) for p in validar(proj)]
    assert any("Ruim" in m for _s, _c, m, _k in esperado)
    assert [(p.severidade, p.caminho, p.mensagem, p.chave) for p in h.problemas()] == esperado
    assert [(p.severidade, p.caminho, p.mensagem) for p in h.problemas({})] == [x[:3] for x in esperado]
    _viga(e, "V1").b = 0.30                                   # mudou por fora: a tela valida
    assert h.problemas() is None


def test_com_documentos_reconstroi_a_lista_completa():
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    from estructo.modelo import com_documentos
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    for nome in ("A", "B"):
        e = adicionar_edificio(proj, _modelo())
        e.nome = nome
        d = dd.DocumentoDesenho(nome=f"D{nome}", niveis=[dd.NivelDesenho(9, "Geral")])
        d.objetos = [dd.ObjetoDesenho(77, Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]), id="L")]
        e.documentos.append(d)
    marcas = []
    sem = validar(proj, False, marcas_documentos=marcas)
    assert len(marcas) == 2
    assert com_documentos(sem, marcas) == validar(proj)


def test_desfazer_e_refazer_acham_a_validacao_da_acao(ctx):
    """MS.5 (11/12/2026, modelador sem travar): desfazer (refazer) em ordem volta ao estado de antes (depois) da ação,
    já validado no `executar`; a lista guardada é a mesma de validar o estado de novo e o comando seguinte não valida
    o «antes»."""
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.24))
    chamadas.clear()
    h.desfazer()
    guardada = h.problemas()
    assert guardada is not None and not chamadas
    assert [(p.severidade, p.caminho, p.mensagem) for p in guardada] == [
        (p.severidade, p.caminho, p.mensagem) for p in validar(proj, False)]
    h.refazer()
    guardada = h.problemas()
    assert guardada is not None and not chamadas
    assert [(p.severidade, p.caminho, p.mensagem) for p in guardada] == [
        (p.severidade, p.caminho, p.mensagem) for p in validar(proj, False)]
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.26))
    assert len(chamadas) == 1                       # o «antes» veio do refazer


def test_desfazer_depois_de_mudanca_por_fora_valida_de_novo(ctx):
    proj, e, h, chamadas = ctx
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.20))
    h.executar(cmd.alterar(e, _viga(e, "V1").id, b=0.24))
    _viga(e, "V2").nome = "V9"                       # por fora do histórico: o retrato não confere
    h.desfazer()
    assert h.problemas() is None
