"""H.3: pavimento tipo com exceções por ocorrência (PLANEJAMENTO 5.1).

Oráculo: o valor esperado em cada ocorrência é escrito à mão (o do tipo, ou o da exceção na
ocorrência editada), e o desfazer tem de devolver o estado anterior por igualdade com cópia
profunda tirada antes.
"""
import copy

import pytest

from estructo.modelo import AVISO, ERRO, Obra, Projeto, adicionar_edificio, duplicar_edificio, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import comandos as cmd
from estructo.modelo import pavimento_tipo as pt
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())          # Tipo com 8 repetições
    return proj, e, cmd.Historico(proj), _pav(e, "Tipo")


def _valor(e, tipo, nome, indice, campo):
    objs = pt.elementos_da_ocorrencia(e, tipo.id, indice)
    obj = next(x for x in objs if x.nome == nome)
    if campo in ("b", "h") and hasattr(obj, "lances"):
        return getattr(obj.lance(tipo.id), campo)
    return getattr(obj, campo)


def test_elemento_do_tipo_vale_em_todas_as_ocorrencias(ctx):
    _, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.60))
    assert [_valor(e, tipo, "V1", n, "h") for n in range(1, 9)] == [0.60] * 8
    assert len(tipo.vigas) == 2                    # sem duplicar dados


def test_excecao_numa_ocorrencia_e_visivel(ctx):
    _, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    h.executar(pt.alterar_ocorrencia(e, v1.id, tipo.id, 5, h=0.70))
    # oráculo: 0,40 em todas, 0,70 só na 5ª
    assert [_valor(e, tipo, "V1", n, "h") for n in range(1, 9)] == [0.40] * 4 + [0.70] + [0.40] * 3
    assert v1.h == 0.40
    (exc,) = pt.listar_excecoes(e)
    assert (exc.elemento, exc.pavimento, exc.indice, exc.campos) == ("V1", "Tipo", 5, (("h", 0.70),))


def test_editar_o_tipo_mantem_a_excecao(ctx):
    _, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    h.executar(pt.alterar_ocorrencia(e, v1.id, tipo.id, 5, h=0.70))
    h.executar(cmd.alterar(e, v1.id, h=0.50, b=0.20))
    assert [_valor(e, tipo, "V1", n, "h") for n in (1, 5, 8)] == [0.50, 0.70, 0.50]
    assert [_valor(e, tipo, "V1", n, "b") for n in (1, 5, 8)] == [0.20, 0.20, 0.20]   # b não tem exceção


def test_excecao_na_secao_do_pilar(ctx):
    _, e, h, tipo = ctx
    p1 = e.pilares[0]
    h.executar(pt.alterar_ocorrencia(e, p1.id, tipo.id, 8, b=0.25, h=0.50))
    assert [_valor(e, tipo, "P1", n, "b") for n in (1, 7, 8)] == [0.20, 0.20, 0.25]
    assert p1.lance(tipo.id).b == 0.20             # o tipo não muda
    terreo = _pav(e, "Térreo")
    assert _valor(e, terreo, "P1", 1, "b") == 0.20


def test_remover_excecao_volta_ao_tipo_e_desfazer(ctx):
    _, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    antes = copy.deepcopy(e)
    h.executar(pt.alterar_ocorrencia(e, v1.id, tipo.id, 3, h=0.70, b=0.25))
    h.executar(pt.remover_excecao(e, v1.id, tipo.id, 3, "h"))
    assert (_valor(e, tipo, "V1", 3, "h"), _valor(e, tipo, "V1", 3, "b")) == (0.40, 0.25)
    h.executar(pt.remover_excecao(e, v1.id, tipo.id, 3))
    assert pt.listar_excecoes(e) == []
    while h.pode_desfazer:
        h.desfazer()
    assert e == antes


@pytest.mark.parametrize("campos", [{"nome": "V9"}, {"apoios": []}, {"id": "x"}, {"excecoes": {}}])
def test_campos_fixos_nao_variam_por_ocorrencia(ctx, campos):
    _, e, _, tipo = ctx
    with pytest.raises(cmd.ComandoRecusado):
        pt.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 2, **campos)


def test_excecao_invalida_e_recusada_com_rollback(ctx):
    _, e, h, tipo = ctx
    antes = copy.deepcopy(e)
    with pytest.raises(cmd.ComandoRecusado, match="ocorrência 4"):
        h.executar(pt.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 4, h=0.0))
    with pytest.raises(cmd.ComandoRecusado, match="uma ocorrência só"):
        h.executar(pt.alterar_ocorrencia(e, tipo.vigas[0].id, _pav(e, "Térreo").id, 1, h=0.5))
    # exceção gravada direto (arquivo) numa planta que não é a da viga
    with pytest.raises(cmd.ComandoRecusado, match="não passa"):
        h.executar(cmd.alterar(e, tipo.vigas[0].id, excecoes={pt.chave(_pav(e, "Térreo").id, 1): {"h": 0.5}}))
    assert e == antes


def test_ocorrencia_inexistente_e_reducao_de_repeticoes(ctx):
    proj, e, h, tipo = ctx
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(pt.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 9, h=0.5))   # só há 8
    h.executar(pt.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 8, h=0.5))
    tipo.repeticoes = 6
    probs = [p for p in validar(proj) if "excecoes" in p.caminho]
    assert probs and all(p.severidade == AVISO for p in probs)    # não some com o dado do usuário
    with pytest.raises(KeyError):
        pt.elementos_da_ocorrencia(e, tipo.id, 7)


def test_arquivo_e_copia_preservam_excecoes(ctx, tmp_path):
    proj, e, h, tipo = ctx
    h.executar(pt.alterar_ocorrencia(e, e.pilares[0].id, tipo.id, 2, b=0.3))
    lido = arq.abrir(arq.salvar(proj, tmp_path / "p.estructo.json"))
    assert lido.edificios[0] == e
    copia = duplicar_edificio(proj, e, "Torre B")
    tipo_b = _pav(copia, "Tipo")
    (exc,) = [x for x in pt.listar_excecoes(copia)]
    assert exc.pavimento_id == tipo_b.id and exc.indice == 2
    assert [p for p in validar(proj) if p.severidade == ERRO] == []


# --- achados do revisor (rodada 1) --------------------------------------------------------------
def test_relacoes_valem_em_cada_ocorrencia(ctx):
    _, e, h, tipo = ctx
    laje, ab = tipo.lajes[0], tipo.aberturas[0]
    antes = copy.deepcopy(e)
    # laje encolhida só na 2ª: a abertura (4..4,8) fica fora
    with pytest.raises(cmd.ComandoRecusado, match="ocorrência 2"):
        h.executar(pt.alterar_ocorrencia(e, laje.id, tipo.id, 2, contorno=[(0, 0), (3, 0), (3, 3), (0, 3)], furos=[]))
    # abertura levada para fora só na 3ª
    with pytest.raises(cmd.ComandoRecusado, match="ocorrência 3"):
        h.executar(pt.alterar_ocorrencia(e, ab.id, tipo.id, 3, contorno=[(50, 50), (51, 50), (51, 51), (50, 51)]))
    # furo por cima da abertura só na 4ª
    with pytest.raises(cmd.ComandoRecusado, match="ocorrência 4"):
        h.executar(pt.alterar_ocorrencia(e, laje.id, tipo.id, 4, furos=[[(4.2, 1.2), (4.6, 1.2), (4.6, 1.6), (4.2, 1.6)]]))
    assert e == antes


@pytest.mark.parametrize("sufixo", ["²", "01", "0", "-1", ""])
def test_chave_nao_canonica_e_erro_sem_quebrar(ctx, sufixo):
    proj, e, _, tipo = ctx
    tipo.vigas[0].excecoes = {f"{tipo.id}#{sufixo}": {"h": 0.0}}
    erros = [p for p in validar(proj) if p.severidade == ERRO and "excecoes" in p.caminho]
    assert erros and "mal formada" in erros[0].mensagem
    assert pt.listar_excecoes(e) == []


def test_arquivo_preserva_excecao_de_geometria(ctx, tmp_path):
    proj, e, h, tipo = ctx
    h.executar(pt.alterar_ocorrencia(e, tipo.aberturas[0].id, tipo.id, 2,
                                     contorno=[(4.0, 2.0), (4.5, 2.0), (4.5, 2.5), (4.0, 2.5)]))
    h.executar(pt.alterar_ocorrencia(e, tipo.lajes[0].id, tipo.id, 3, furos=[[(1.0, 1.0), (1.5, 1.0), (1.5, 1.5)]]))
    h.executar(pt.alterar_ocorrencia(e, tipo.vigas[1].id, tipo.id, 3, pontos=[(3.0, 0.0), (3.0, 3.5)]))
    lido = arq.abrir(arq.salvar(proj, tmp_path / "p.estructo.json"))
    assert lido.edificios[0] == e


@pytest.mark.parametrize("campo,valor", [("x", 30.0), ("nasce_em", "Viga"), ("angulo", 0.5)])
def test_posicao_do_pilar_nao_varia_por_ocorrencia(ctx, campo, valor):
    _, e, _, tipo = ctx
    with pytest.raises(cmd.ComandoRecusado):
        pt.alterar_ocorrencia(e, e.pilares[0].id, tipo.id, 2, **{campo: valor})


def test_planta_de_uma_ocorrencia_nao_tem_excecao(ctx):
    _, e, _, _ = ctx
    terreo = _pav(e, "Térreo")
    with pytest.raises(cmd.ComandoRecusado, match="uma ocorrência só"):
        pt.alterar_ocorrencia(e, e.pilares[0].id, terreo.id, 1, b=0.3)


def test_diferenca_diz_quais_ocorrencias_mudaram(ctx):
    _, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    h.executar(pt.alterar_ocorrencia(e, v1.id, tipo.id, 2, h=0.5))
    dif = h.executar(pt.alterar_ocorrencia(e, v1.id, tipo.id, 6, h=0.6))
    assert pt.ocorrencias_alteradas(dif, v1.id) == [(tipo.id, 6)]


def test_definir_na_ocorrencia_grava_o_diferente_e_tira_o_igual_ao_tipo(ctx):
    """J.9 (o painel Propriedades numa ocorrência): o valor diferente do tipo vira exceção; o igual ao tipo tira o campo
    da exceção (a ocorrência volta ao tipo nesse campo). Oráculo à mão: V1 com h = 0,40 e b = 0,14 no tipo."""
    _, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    assert (v1.h, v1.b) == (0.40, 0.14)
    h.executar(pt.definir_na_ocorrencia(e, v1.id, tipo.id, 3, h=0.70, b=0.20))
    assert v1.excecoes == {f"{tipo.id}#3": {"h": 0.70, "b": 0.20}}
    assert (v1.h, v1.b) == (0.40, 0.14)                              # o tipo não muda
    h.executar(pt.definir_na_ocorrencia(e, v1.id, tipo.id, 3, h=0.40))   # igual ao tipo: sai da exceção
    assert v1.excecoes == {f"{tipo.id}#3": {"b": 0.20}}
    h.executar(pt.definir_na_ocorrencia(e, v1.id, tipo.id, 3, b=0.14))   # o último campo: a exceção some
    assert v1.excecoes == {}
    h.desfazer()
    assert v1.excecoes == {f"{tipo.id}#3": {"b": 0.20}}


def test_definir_na_ocorrencia_na_secao_do_pilar_e_recusas(ctx):
    _, e, h, tipo = ctx
    p = next(x for x in e.pilares if x.lance(tipo.id) is not None)
    b_tipo = p.lance(tipo.id).b
    h.executar(pt.definir_na_ocorrencia(e, p.id, tipo.id, 2, b=b_tipo + 0.10))
    assert p.excecoes == {f"{tipo.id}#2": {"b": pytest.approx(b_tipo + 0.10)}}
    assert p.lance(tipo.id).b == b_tipo
    with pytest.raises(cmd.ComandoRecusado):
        pt.definir_na_ocorrencia(e, p.id, tipo.id, 2, b=b_tipo + 0.10)       # nada muda
    with pytest.raises(cmd.ComandoRecusado):
        pt.definir_na_ocorrencia(e, p.id, tipo.id, 2, nome="P99")           # não varia por ocorrência
    with pytest.raises(cmd.ComandoRecusado):
        pt.definir_na_ocorrencia(e, p.id, tipo.id, 9, b=0.5)                # o tipo tem 8
