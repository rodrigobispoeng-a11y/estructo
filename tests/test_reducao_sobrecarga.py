"""C.13.1: redução das cargas variáveis em pilares e fundações (NBR 6120; DUVIDAS D-12).

Oráculo: contagem manual dos pisos e leitura manual da tabela, passo a passo nos comentários.
A tabela usada nos testes de cálculo é uma TABELA DE EXEMPLO DO TESTE, digitada aqui com os
números da NBR 6120:1980 2.2.1.8 informados pelo Eng. Rodrigo (1, 2 e 3 pisos → 0 %; 4 → 20 %;
5 → 40 %; 6 ou mais → 60 %). Ela não é tirada do código, para o teste não conferir o código com
ele mesmo. A aplicação na edição 2019 está pendente (D-12); o teste só confere a contagem e a
leitura da tabela.

Edifício do oráculo (cotas N.O em m):
    Fundação   cota  0,00  altura 0,00  (tipo Fundação: não é piso)
    Térreo     cota  0,00  altura 4,00
    Tipo ×10   cota  4,00  altura 3,00  (Tipo 1 a Tipo 10, cotas 4, 7, ..., 31)
    Cobertura  cota 34,00  altura 3,00
Ocorrências de baixo para cima: Fundação, Térreo, Tipo 1..Tipo 10, Cobertura (13).
"""
import json

import pytest

from estructo.cargas.reducao_sobrecarga import reducao_na_ocorrencia, reducao_por_ocorrencia
from estructo.modelo import (
    AVISO, ERRO, Edificio, LinhaReducao, Obra, Pavimento, Projeto, ReducaoSobrecarga,
    TIPOS_EXCLUIDOS_REDUCAO_PADRAO, validar,
)
from estructo.modelo.arquivo_provisorio import (
    ArquivoInvalido, abrir, de_dicionario, para_dicionario, salvar,
)
from estructo.normas.reducao_6120 import (
    ORIGEM_DESATIVADA, ORIGEM_MODELO_1980, ReducaoInvalida, multiplicador, percentual_por_pisos,
    tabela_modelo_1980,
)

ORIGEM_TESTE = "tabela de exemplo do teste"
# (pisos a partir de, redução %), digitada à mão (ver docstring)
TABELA_EXEMPLO = ((1, 0.0), (4, 20.0), (5, 40.0), (6, 60.0))


def _edificio(ativada=True, tabela=TABELA_EXEMPLO, **kw) -> Edificio:
    e = Edificio("Torre", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"),
        Pavimento("Térreo", 0.0, 4.0, "Térreo"),
        Pavimento("Tipo", 4.0, 3.0, "Tipo", repeticoes=10),
        Pavimento("Cobertura", 34.0, 3.0, "Cobertura"),
    ])
    e.reducao_sobrecarga = ReducaoSobrecarga(
        ativada=ativada, tabela=[LinhaReducao(n, r, ORIGEM_TESTE) for n, r in tabela], **kw)
    return e


def _pav(e: Edificio, nome: str) -> str:
    return next(p.id for p in e.pavimentos if p.nome == nome)


def _projeto(e: Edificio) -> Projeto:
    return Projeto(obra=Obra(nome="Obra", autores=["R"]), edificios=[e])


def _problemas(e: Edificio, severidade: str) -> list[str]:
    return [p.mensagem for p in validar(_projeto(e))
            if p.severidade == severidade and ".reducao_sobrecarga" in p.caminho]


# --- padrão conservador -------------------------------------------------------------------

def test_padrao_desativado_sem_tabela_e_modelo_1980_nao_aplicado():
    r = Edificio().reducao_sobrecarga
    assert r.ativada is False and r.tabela == [] and r.pavimentos_excluidos == []
    assert tuple(r.tipos_excluidos) == TIPOS_EXCLUIDOS_REDUCAO_PADRAO == ("Térreo", "Cobertura", "Outro")
    # o modelo da 1980 existe só para conferência, com a origem marcando a pendência D-12
    modelo = tabela_modelo_1980()
    assert [(l.pisos, l.percentual) for l in modelo] == list(TABELA_EXEMPLO)
    assert all(l.origem == ORIGEM_MODELO_1980 for l in modelo)
    assert "NBR 6120:1980 2.2.1.8" in ORIGEM_MODELO_1980 and "NBR 6120:2019" in ORIGEM_MODELO_1980
    assert "D-12" in ORIGEM_MODELO_1980
    # carregar o modelo não ativa a redução
    r.carregar_modelo_1980()
    assert r.ativada is False and [(l.pisos, l.percentual) for l in r.tabela] == list(TABELA_EXEMPLO)


def test_desativada_conta_os_pisos_mas_reduz_zero():
    e = _edificio(ativada=False)
    res = reducao_na_ocorrencia(e, _pav(e, "Térreo"))
    # contagem igual à do teste seguinte (10 pisos Tipo), mas sem redução
    assert res.n_pisos == 10 and res.ativada is False
    assert res.percentual == 0.0 and res.multiplicador == 1.0 and res.linha_pisos is None
    assert res.origem == ORIGEM_DESATIVADA


# --- contagem e percentual (oráculo manual) -------------------------------------------------

def test_pilar_do_terreo_com_exclusoes_padrao():
    # Pilar logo abaixo do Térreo: atuam Térreo, Tipo 1..10 e Cobertura (12 ocorrências; a
    # Fundação não é piso). Excluídos pelo padrão: Térreo e Cobertura. Primeiro conjunto contínuo
    # não excluído: Tipo 1..Tipo 10 → n = 10. Tabela: maior linha com pisos ≤ 10 é "6" → 60 %.
    # α = 1 − 60/100 = 0,40.
    e = _edificio()
    res = reducao_na_ocorrencia(e, _pav(e, "Térreo"))
    tipos = tuple(f"Tipo {k}" for k in range(1, 11))
    assert res.nome == "Térreo"
    assert res.pisos_atuantes == ("Térreo",) + tipos + ("Cobertura",)
    assert res.excluidos == ("Térreo", "Cobertura")
    assert res.contribuintes == tipos and res.n_pisos == 10
    assert res.percentual == 60.0 and res.multiplicador == pytest.approx(0.40) and res.linha_pisos == 6
    assert ORIGEM_TESTE in res.origem and "10 piso(s)" in res.origem


def test_pilar_do_terreo_sem_exclusoes():
    # Sem exclusões: atuam e contam Térreo, Tipo 1..10, Cobertura → n = 12 → linha 6 → 60 %.
    e = _edificio(tipos_excluidos=[])
    res = reducao_na_ocorrencia(e, _pav(e, "Térreo"))
    assert res.n_pisos == 12 and res.excluidos == () and res.percentual == 60.0


def test_fundacao_recebe_os_mesmos_pisos_do_terreo():
    # Ocorrência Fundação (o elemento é a fundação): atuam as mesmas 12 ocorrências do Térreo
    # (a própria Fundação não é piso) → n = 10 com as exclusões padrão → 60 %.
    e = _edificio()
    res = reducao_na_ocorrencia(e, _pav(e, "Fundação"))
    assert res.nome == "Fundação" and res.n_pisos == 10 and res.percentual == 60.0


@pytest.mark.parametrize("indice, n, linha, percentual", [
    # pilar sob Tipo k: contam Tipo k..Tipo 10 → n = 11 − k; Cobertura excluída
    (1, 10, 6, 60.0),
    (5, 6, 6, 60.0),    # n = 6 → "6 ou mais" → 60 %
    (6, 5, 5, 40.0),    # n = 5 → 40 %
    (7, 4, 4, 20.0),    # n = 4 → 20 %
    (8, 3, 1, 0.0),     # n = 3 → linha "1" → 0 %
    (10, 1, 1, 0.0),    # n = 1 → 0 %
])
def test_pilares_dos_tipos(indice, n, linha, percentual):
    e = _edificio()
    res = reducao_na_ocorrencia(e, _pav(e, "Tipo"), indice)
    assert res.nome == f"Tipo {indice}"
    assert res.n_pisos == n and res.linha_pisos == linha and res.percentual == percentual
    assert res.multiplicador == pytest.approx(1 - percentual / 100)


def test_pilar_da_cobertura_excluida_nao_reduz():
    # Sob a Cobertura só atua a Cobertura, excluída → n = 0 → abaixo da primeira linha → 0 %.
    e = _edificio()
    res = reducao_na_ocorrencia(e, _pav(e, "Cobertura"))
    assert res.pisos_atuantes == ("Cobertura",) and res.n_pisos == 0
    assert res.percentual == 0.0 and res.linha_pisos is None


def test_piso_excluido_no_meio_encerra_o_conjunto():
    # Fundação, Térreo (0, h 4), Tipo ×4 (4, h 3: cotas 4..13), Técnico tipo Outro (16, h 3),
    # Tipo B ×3 (19, h 3) e um pavimento "Garagem" de tipo Tipo excluído por id (28, h 3).
    # Pilar sob Tipo 1: atuam Tipo 1..4, Técnico, Tipo B 1..3, Garagem. O Técnico (Outro, excluído)
    # encerra o primeiro conjunto: contam Tipo 1..4 → n = 4 → 20 %. Tipo B 1..3 ficam sem
    # redução (hipótese conservadora D-12). Excluídos: Técnico e Garagem.
    e = Edificio("Misto", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 4.0, "Térreo"),
        Pavimento("Tipo", 4.0, 3.0, "Tipo", 4), Pavimento("Técnico", 16.0, 3.0, "Outro"),
        Pavimento("Tipo B", 19.0, 3.0, "Tipo", 3), Pavimento("Garagem", 28.0, 3.0, "Tipo")])
    e.reducao_sobrecarga = ReducaoSobrecarga(
        True, [LinhaReducao(n, r, ORIGEM_TESTE) for n, r in TABELA_EXEMPLO],
        pavimentos_excluidos=[_pav(e, "Garagem")])
    res = reducao_na_ocorrencia(e, _pav(e, "Tipo"), 1)
    assert res.contribuintes == ("Tipo 1", "Tipo 2", "Tipo 3", "Tipo 4") and res.n_pisos == 4
    assert res.excluidos == ("Técnico", "Garagem") and res.percentual == 20.0
    # Pilar sob Tipo B 1: contam Tipo B 1..3 (Garagem excluída por id) → n = 3 → 0 %.
    res = reducao_na_ocorrencia(e, _pav(e, "Tipo B"), 1)
    assert res.n_pisos == 3 and res.excluidos == ("Garagem",) and res.percentual == 0.0


def test_tabela_editada_pelo_usuario_em_degraus():
    # Tabela do usuário fora de ordem: 5 → 30 %, 2 → 10 %. Leitura: n = 1 → nenhuma linha (0 %);
    # n = 4 → linha 2 (10 %); n = 7 → linha 5 (30 %).
    e = _edificio(tabela=((5, 30.0), (2, 10.0)))
    t = _pav(e, "Tipo")
    assert (reducao_na_ocorrencia(e, t, 10).percentual, reducao_na_ocorrencia(e, t, 10).linha_pisos) == (0.0, None)
    assert reducao_na_ocorrencia(e, t, 7).percentual == 10.0      # Tipo 7..10: n = 4
    assert reducao_na_ocorrencia(e, t, 4).percentual == 30.0      # Tipo 4..10: n = 7
    assert "abaixo da primeira linha" in reducao_na_ocorrencia(e, t, 10).origem


def test_ativada_sem_tabela_reduz_zero():
    e = _edificio(tabela=())
    res = reducao_na_ocorrencia(e, _pav(e, "Térreo"))
    assert res.percentual == 0.0 and res.n_pisos == 10 and "vazia" in res.origem


def test_reducao_por_ocorrencia_e_ocorrencia_inexistente():
    e = _edificio()
    todas = reducao_por_ocorrencia(e)
    assert [r.nome for r in todas] == ["Fundação", "Térreo"] + [f"Tipo {k}" for k in range(1, 11)] + ["Cobertura"]
    with pytest.raises(ReducaoInvalida):
        reducao_na_ocorrencia(e, _pav(e, "Tipo"), 11)
    with pytest.raises(ReducaoInvalida):
        reducao_na_ocorrencia(e, "nao-existe")


def test_funcoes_puras_da_tabela():
    assert percentual_por_pisos([(1, 0.0), (4, 20.0)], 0) == (0.0, None)
    assert percentual_por_pisos([(1, 0.0), (4, 20.0)], 4) == (20.0, 4)
    assert multiplicador(25.0) == pytest.approx(0.75)
    for tabela in ([(0, 10.0)], [(1.5, 10.0)], [(1, 101.0)], [(1, -1.0)], [(2, 1.0), (2, 3.0)]):
        with pytest.raises(ReducaoInvalida):
            percentual_por_pisos(tabela, 3)
    with pytest.raises(ReducaoInvalida):
        multiplicador(100.5)


# --- validação ----------------------------------------------------------------------------

def test_validacao_padrao_sem_problemas():
    e = _edificio(ativada=False, tabela=())
    assert _problemas(e, ERRO) == [] and _problemas(e, AVISO) == []
    assert _problemas(_edificio(), ERRO) == [] and _problemas(_edificio(), AVISO) == []


def test_validacao_erros_da_tabela():
    e = _edificio(tabela=())
    e.reducao_sobrecarga.tabela = [
        LinhaReducao(0, 10.0, "x"),            # pisos < 1
        LinhaReducao(2.5, 10.0, "x"),          # pisos não inteiro
        LinhaReducao(3, 120.0, "x"),           # > 100 %
        LinhaReducao(4, -5.0, "x"),            # < 0 %
        LinhaReducao(5, 30.0, "  "),           # sem origem
        LinhaReducao(5, 40.0, "x"),            # pisos repetido
    ]
    erros = _problemas(e, ERRO)
    assert len(erros) == 6
    assert sum("inteiro ≥ 1" in m for m in erros) == 2
    assert sum("entre 0 e 100 %" in m for m in erros) == 2
    assert sum("origem" in m for m in erros) == 1 and sum("já existe" in m for m in erros) == 1


def test_validacao_aviso_tabela_decrescente():
    e = _edificio(tabela=((1, 0.0), (4, 30.0), (6, 20.0)))
    avisos = _problemas(e, AVISO)
    assert len(avisos) == 1 and "decresce de 30 % (4 pisos) para 20 % (6 pisos)" in avisos[0]
    assert _problemas(e, ERRO) == []


def test_validacao_modelo_1980_aviso_ao_ativar_e_erro_se_alterado_sem_origem():
    e = _edificio(ativada=False, tabela=())
    e.reducao_sobrecarga.carregar_modelo_1980()
    assert _problemas(e, AVISO) == [] and _problemas(e, ERRO) == []      # carregado, não ativado
    e.reducao_sobrecarga.ativada = True
    assert any("não conferidos na NBR 6120:2019" in m for m in _problemas(e, AVISO))
    e.reducao_sobrecarga.tabela[3].percentual = 50.0                     # alterou, manteve a origem
    assert any("alterada mantém a origem do modelo" in m for m in _problemas(e, ERRO))
    e.reducao_sobrecarga.tabela[3].origem = "decisão do projetista, memorando 12"
    assert _problemas(e, ERRO) == []


def test_validacao_exclusoes_e_tipos():
    e = _edificio(tipos_excluidos=["Garagem"], pavimentos_excluidos=["nao-existe"])
    erros = _problemas(e, ERRO)
    assert any("tipo de pavimento excluído desconhecido" in m for m in erros)
    assert any("não encontrado" in m for m in erros)
    e = _edificio()
    e.reducao_sobrecarga.ativada = 1
    assert any("sim/não" in m for m in _problemas(e, ERRO))
    e = _edificio(tabela=())
    assert any("sem tabela" in m for m in _problemas(e, AVISO))


# --- arquivo provisório -------------------------------------------------------------------

def test_arquivo_grava_e_le(tmp_path):
    e = _edificio(pavimentos_excluidos=[])
    e.reducao_sobrecarga.pavimentos_excluidos = [_pav(e, "Térreo")]
    e.reducao_sobrecarga.tipos_excluidos = ["Cobertura"]
    lido = abrir(salvar(_projeto(e), tmp_path / "p.estructo.json")).edificios[0]
    assert lido.reducao_sobrecarga == e.reducao_sobrecarga
    assert isinstance(lido.reducao_sobrecarga.tabela[0], LinhaReducao)
    res = reducao_na_ocorrencia(lido, _pav(lido, "Térreo"))
    assert res.n_pisos == 10 and res.percentual == 60.0


def test_arquivo_antigo_abre_com_reducao_desativada():
    dados = para_dicionario(_projeto(_edificio()))
    del dados["projeto"]["edificios"][0]["reducao_sobrecarga"]
    avisos: list[str] = []
    r = de_dicionario(json.loads(json.dumps(dados)), avisos).edificios[0].reducao_sobrecarga
    assert r == ReducaoSobrecarga() and r.ativada is False and avisos == []


def test_arquivo_versao_1_migra_flecha_e_abre_reducao_desativada():
    from estructo.modelo import Criterio
    p = _projeto(_edificio())
    p.criterios = [Criterio("flecha_denominador", 300.0, "escritório")]
    dados = json.loads(json.dumps(para_dicionario(p)))
    dados["versao_formato"] = 1
    del dados["projeto"]["edificios"][0]["reducao_sobrecarga"]
    avisos: list[str] = []
    lido = de_dicionario(dados, avisos)
    assert {c.chave for c in lido.criterios} == {"flecha_denominador", "flecha_denominador_vigas"}
    assert len(avisos) == 1 and lido.edificios[0].reducao_sobrecarga.ativada is False


def test_arquivo_com_vento_e_reducao_juntos(tmp_path):
    from estructo.modelo import DirecaoVento, Vento
    e = _edificio()
    e.vento = Vento(v0=35.0, categoria="IV", classe="B", grupo_s3=2,
                    direcoes=[DirecaoVento("X+", 0.0, 1.2, 20.0, {"ca": "fig. 4"})], origens={"v0": "isopleta"})
    lido = abrir(salvar(_projeto(e), tmp_path / "p.estructo.json")).edificios[0]
    assert lido.vento == e.vento and lido.reducao_sobrecarga == e.reducao_sobrecarga


@pytest.mark.parametrize("mexer", [
    lambda r: r.__setitem__("fator", 1),
    lambda r: r["tabela"][0].__setitem__("alfa", 1),
    lambda r: r.__setitem__("tabela", "x"),
])
def test_arquivo_estrito(mexer):
    dados = json.loads(json.dumps(para_dicionario(_projeto(_edificio()))))
    mexer(dados["projeto"]["edificios"][0]["reducao_sobrecarga"])
    with pytest.raises(ArquivoInvalido, match="reducao_sobrecarga"):
        de_dicionario(dados)


def test_arquivo_reducao_nao_objeto():
    dados = json.loads(json.dumps(para_dicionario(_projeto(_edificio()))))
    dados["projeto"]["edificios"][0]["reducao_sobrecarga"] = None
    with pytest.raises(ArquivoInvalido, match="reducao_sobrecarga"):
        de_dicionario(dados)
