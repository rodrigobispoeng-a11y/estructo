"""P.6c7d (pedido do Eng. Rodrigo de 13/11/2026 11h59): `NivelVinculado`, `cota` e o muro com os níveis do topo e da
base vinculados aos pavimentos.

Oráculo independente: contas à mão com as cotas do edifício de teste (`_edificio`), escritas antes do código:

| pavimento | cota (m) | pé-direito (m) | repetições | ocorrências (cota + (k − 1) × pé-direito)    |
|-----------|----------|----------------|------------|-----------------------------------------------|
| Fundação  | −3,00    | 3,00           | 1          | −3,00                                         |
| Térreo    | 0,00     | 3,00           | 1          | 0,00                                          |
| Tipo      | 3,00     | 2,88           | 4          | 3,00; 5,88; 8,76; 11,64                       |
| Duplex    | 14,52    | 3,00           | 2          | 14,52; 17,52  (3,00 + 4 × 2,88 = 14,52)       |
| Cobertura | 20,52    | 3,00           | 1          | 20,52         (14,52 + 2 × 3,00 = 20,52)      |

Regra do pavimento repetido (contrato com a Análise): alvo que também repete = a mesma ocorrência do elemento; alvo que
não repete = a cota única. Alvo que repete com elemento que não repete (D-272, hipótese): a ocorrência mais próxima.
"""
import copy
import json

import pytest

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import muros as mu
from estructo.modelo import niveis as nv
from estructo.modelo import pavimento_tipo as pt

N = nv.NivelVinculado


def _edificio():
    return Edificio("Níveis", pavimentos=[
        Pavimento("Fundação", -3.0, 3.0, "Fundação", id="FUN"),
        Pavimento("Térreo", 0.0, 3.0, "Térreo", id="TER"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=4, id="TIP"),
        Pavimento("Duplex", 14.52, 3.0, "Outro", repeticoes=2, id="DUP"),
        Pavimento("Cobertura", 20.52, 3.0, "Cobertura", id="COB")])


def _pav(ed, ident):
    return next(p for p in ed.pavimentos if p.id == ident)


def _com_muro(pavimento="TER", **k):
    ed = _edificio()
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    m = mu.Muro(nome="M1", id="M1", pontos=[(0.0, 0.0), (10.0, 0.0)], **k)
    _pav(ed, pavimento).muros.append(m)
    return proj, ed, m


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and "muros" in p.caminho]


# --- tipo e cota ----------------------------------------------------------------------------------------------------
def test_padroes():
    assert N() == N(None, 0.0)
    m = mu.Muro()
    assert m.nivel_topo is None and m.nivel_base is None


@pytest.mark.parametrize("nivel, pavimento, indice, esperado", [
    (N(None, 0.50), "TER", 1, -0.50),            # o próprio Térreo: 0,00 − 0,50
    (N("FUN", 0.20), "TER", 1, -3.20),           # Fundação, cota única: −3,00 − 0,20
    (N(None, 0.10), "TIP", 3, 8.66),             # o próprio Tipo, ocorrência 3: 3,00 + 2 × 2,88 − 0,10 = 8,66
    (N("TER", 0.0), "TIP", 3, 0.00),             # Térreo não repete: a cota única
    (N("DUP", 0.0), "TIP", 2, 17.52),            # Duplex repete e o Tipo também: ocorrência 2 = 14,52 + 3,00
    (N("TIP", -0.30), "TER", 1, 3.30),           # D-272: Tipo acima do Térreo, a primeira ocorrência: 3,00 + 0,30
    (N("TIP", 0.0), "COB", 1, 11.64),            # D-272: Tipo abaixo da Cobertura, a última: 3,00 + 3 × 2,88
])
def test_cota_a_mao(nivel, pavimento, indice, esperado):
    assert nv.cota(nivel, _edificio(), pavimento, indice) == pytest.approx(esperado, abs=1e-9)


def test_cota_sem_correspondente_e_pavimento_inexistente():
    ed = _edificio()
    with pytest.raises(ValueError, match="ocorrência"):
        nv.cota(N("DUP", 0.0), ed, "TIP", 3)          # o Duplex só tem 2 ocorrências
    with pytest.raises(ValueError, match="não existe"):
        nv.cota(N("XXX", 0.0), ed, "TER")
    with pytest.raises(ValueError, match="ocorrência"):
        nv.cota(N(None, 0.0), ed, "TER", 2)           # o Térreo não se repete
    with pytest.raises(ValueError):
        nv.cota(N(None, float("nan")), ed, "TER")


# --- muro vinculado -------------------------------------------------------------------------------------------------
def test_muro_derivado_e_vivo():
    """Muro no Térreo, topo no Térreo − 0,10 e base (fundo) na Fundação − 0,50: dfs = 0,10; cota da base −3,50; H =
    −0,10 − (−3,50) = 3,40. A Fundação desce 0,50 (cota −3,50): H = 3,90. O Térreo sobe 0,20 (cota 0,20): o topo vai a
    0,10 e H = 0,10 + 4,00 = 4,10; o dfs continua 0,10 (relativo ao próprio pavimento)."""
    proj, ed, m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", nivel_topo=N(None, 0.10), nivel_base=N("FUN", 0.50)))
    assert (m.dfs, m.altura) == pytest.approx((0.10, 3.40), abs=1e-9)
    assert nv.cotas_na_ocorrencia(ed, m, "TER") == pytest.approx({"topo": -0.10, "base": -3.50}, abs=1e-9)
    _pav(ed, "FUN").cota = -3.50
    assert nv.sincronizar_niveis(ed) == ["M1"]
    assert m.altura == pytest.approx(3.90, abs=1e-9)
    _pav(ed, "TER").cota = 0.20
    nv.sincronizar_niveis(ed)
    assert (m.dfs, m.altura) == pytest.approx((0.10, 4.10), abs=1e-9)
    assert nv.sincronizar_niveis(ed) == [] and not _erros(proj)


def test_muro_no_tipo_com_base_no_terreo_ganha_excecoes():
    """Muro no Tipo (4 ocorrências), dfs 0,20 sem vínculo e base no Térreo (0,00): topo_k = 3,00 + (k − 1) × 2,88 − 0,20
    = 2,80; 5,68; 8,56; 11,44 = H_k. A ocorrência 1 fica no muro; as outras em exceções H.3 só com a altura."""
    proj, ed, m = _com_muro("TIP", dfs=0.20)
    cmd.Historico(proj).executar(cmd.alterar(ed, "M1", nivel_base=N("TER", 0.0)))
    assert m.altura == pytest.approx(2.80, abs=1e-9)
    assert [pt.resolver(m, "TIP", k).altura for k in range(1, 5)] == pytest.approx([2.80, 5.68, 8.56, 11.44], abs=1e-9)
    assert set(m.excecoes) == {"TIP#2", "TIP#3", "TIP#4"} and all(set(v) == {"altura"} for v in m.excecoes.values())
    assert not _erros(proj)
    cmd.Historico(proj).executar(cmd.alterar(ed, "M1", nivel_base=N(None, 3.20)))   # base no próprio Tipo
    assert m.altura == pytest.approx(3.00, abs=1e-9) and m.excecoes == {}           # H igual em todas


def test_muro_no_tipo_vinculado_ao_duplex_mesma_ocorrencia():
    """Muro no Duplex (2 ocorrências), topo no próprio Duplex (0,00) e base no Tipo − 0,00: alvo e elemento repetem, a
    mesma ocorrência: H_1 = 14,52 − 3,00 = 11,52; H_2 = 17,52 − 5,88 = 11,64."""
    proj, ed, m = _com_muro("DUP")
    cmd.Historico(proj).executar(cmd.alterar(ed, "M1", nivel_topo=N(None, 0.0), nivel_base=N("TIP", 0.0)))
    assert [pt.resolver(m, "DUP", k).altura for k in (1, 2)] == pytest.approx([11.52, 11.64], abs=1e-9)


def test_desfazer_e_refazer_depois_de_mudar_a_cota():
    """Ligar a base à Fundação − 0,50 (H = 3,00 + 0,50 = 3,50 com o topo no Térreo, dfs 0); desfazer volta H = 3,00 sem
    vínculo; a Fundação desce para −4,00 (fora do histórico, como a janela Dados do edifício) e o refazer recalcula:
    H = 4,50."""
    proj, ed, m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", nivel_base=N("FUN", 0.50)))
    assert m.altura == pytest.approx(3.50, abs=1e-9)
    h.desfazer()
    assert m.nivel_base is None and m.altura == pytest.approx(3.0)
    _pav(ed, "FUN").cota = -4.0
    nv.sincronizar_niveis(ed)
    assert m.altura == pytest.approx(3.0)                       # sem vínculo: nada muda
    h.refazer()
    assert m.nivel_base == N("FUN", 0.50) and m.altura == pytest.approx(4.50, abs=1e-9)


def test_comando_vincular_niveis_com_dicionarios():
    """O comando de domínio com parâmetros serializáveis (o caminho do MCP)."""
    proj, ed, m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(nv.vincular_niveis(ed, "M1", nivel_topo={"pavimento": None, "desnivel": 0.25}))
    assert m.nivel_topo == N(None, 0.25) and m.dfs == pytest.approx(0.25)
    h.executar(nv.vincular_niveis(ed, "M1", nivel_topo=None))
    assert m.nivel_topo is None and m.dfs == pytest.approx(0.25)    # sem vínculo: o último valor fica
    with pytest.raises(cmd.ComandoRecusado):
        nv.vincular_niveis(ed, "M1", nivel_inicio={"pavimento": None, "desnivel": 0.0})
    with pytest.raises(cmd.ComandoRecusado):
        nv.vincular_niveis(ed, "M1", nivel_topo={"cota": 1.0})


# --- validação -------------------------------------------------------------------------------------------------------
def test_validacao_recusa_base_acima_do_topo_e_h_menor_que_h_base():
    """Topo no Térreo − 0,10 (−0,10); base no Térreo + 0,50 (0,50): a base fica acima do topo. Base no Térreo − 0,30
    (−0,30): H = 0,20 < h = 0,30. Os dois são recusados pelo histórico, sem mexer no muro."""
    proj, ed, m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", nivel_topo=N(None, 0.10)))
    with pytest.raises(cmd.ComandoRecusado, match="abaixo do topo"):
        h.executar(cmd.alterar(ed, "M1", nivel_base=N(None, -0.50)))
    with pytest.raises(cmd.ComandoRecusado, match="maior que a altura da base"):
        h.executar(cmd.alterar(ed, "M1", nivel_base=N(None, 0.30)))
    assert m.nivel_base is None and m.altura == pytest.approx(3.0)


def test_validacao_pavimento_e_ocorrencia_inexistentes():
    proj, ed, m = _com_muro("TIP")
    m.nivel_topo = N("XXX", 0.0)
    assert any("não existe" in p.mensagem for p in _erros(proj))
    m.nivel_topo = N("DUP", 0.0)                       # o Tipo tem 4 ocorrências, o Duplex 2
    assert any("ocorrência 3" in p.mensagem for p in _erros(proj))
    m.nivel_topo = N(None, float("inf"))
    assert any("inválido" in p.mensagem for p in _erros(proj))


def test_pavimento_apagado_deixa_erro_sem_mexer_no_muro():
    proj, ed, m = _com_muro()
    cmd.Historico(proj).executar(cmd.alterar(ed, "M1", nivel_base=N("FUN", 0.0)))
    ed.pavimentos = [p for p in ed.pavimentos if p.id != "FUN"]
    assert nv.sincronizar_niveis(ed) == [] and m.altura == pytest.approx(3.0)
    assert any("não existe" in p.mensagem for p in _erros(proj))


# --- arquivo --------------------------------------------------------------------------------------------------------
def test_ida_e_volta_json_e_sqlite(tmp_path):
    proj, ed, m = _com_muro(nivel_topo=N(None, 0.10), nivel_base=N("FUN", 0.50))
    nv.sincronizar_niveis(ed)
    lido = provisorio.de_dicionario(json.loads(json.dumps(provisorio.para_dicionario(proj))))
    (m1,) = lido.edificios[0].pavimentos[1].muros
    assert m1 == m and isinstance(m1.nivel_base, N)
    (m2,) = arquivo.abrir(arquivo.salvar(proj, tmp_path / "niveis.estr")).edificios[0].pavimentos[1].muros
    assert m2.nivel_base == N("FUN", 0.50) and m2.altura == pytest.approx(3.40)


def test_abertura_sincroniza_e_arquivo_antigo_abre_igual():
    proj, ed, m = _com_muro(nivel_topo=N(None, 0.10), nivel_base=N("FUN", 0.50))
    nv.sincronizar_niveis(ed)
    bruto = provisorio.para_dicionario(proj)
    (dm,) = [x for p in bruto["projeto"]["edificios"][0]["pavimentos"] for x in p.get("muros", [])]
    dm["altura"] = 9.99                                  # derivado velho no arquivo: a abertura recalcula
    (m1,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert m1.altura == pytest.approx(3.40, abs=1e-9)
    antigo = copy.deepcopy(bruto)
    (da,) = [x for p in antigo["projeto"]["edificios"][0]["pavimentos"] for x in p.get("muros", [])]
    del da["nivel_topo"], da["nivel_base"]
    (m2,) = provisorio.de_dicionario(json.loads(json.dumps(antigo))).edificios[0].pavimentos[1].muros
    assert (m2.nivel_topo, m2.nivel_base, m2.dfs, m2.altura) == (None, None, 0.10, 9.99)  # sem vínculo: como está
    dm["nivel_base"] = {"pavimento": "FUN", "cota": 1.0}             # campo desconhecido: leitura estrita
    with pytest.raises(provisorio.ArquivoInvalido):
        provisorio.de_dicionario(json.loads(json.dumps(bruto)))


def test_niveis_nao_variam_por_ocorrencia():
    assert {"nivel_topo", "nivel_base"} <= pt.FIXOS
    assert not {"nivel_topo", "nivel_base"} & pt.campos_variaveis(mu.Muro())


# --- dados do edifício (SubstituirEdificio) --------------------------------------------------------------------------
def test_dados_do_edificio_mudam_a_cota_e_o_muro_acompanha(qtbot):
    """A janela Dados do edifício troca o edifício inteiro (SubstituirEdificio, a pilha de configurações): o muro
    vinculado acompanha no refazer e volta no desfazer. Fundação de −3,00 para −3,60: H de 3,40 para 4,00."""
    from estructo_ui.janelas.edificio import SubstituirEdificio
    proj, ed, m = _com_muro()
    cmd.Historico(proj).executar(cmd.alterar(ed, "M1", nivel_topo=N(None, 0.10), nivel_base=N("FUN", 0.50)))
    novo = copy.deepcopy(ed)
    _pav(novo, "FUN").cota = -3.60
    comando = SubstituirEdificio(proj, ed, novo)
    comando.redo()
    (m1,) = _pav(ed, "TER").muros
    assert m1.altura == pytest.approx(4.00, abs=1e-9)
    comando.undo()
    (m1,) = _pav(ed, "TER").muros
    assert m1.altura == pytest.approx(3.40, abs=1e-9)


# --- painel ---------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo, 6 ocorrências)


def test_painel_do_muro_niveis(janela_planta):
    """Grupo Níveis com pavimento, desnível e cota; vincular o topo ao próprio Tipo − 0,10 e a base ao Tipo − 3,10 dá
    dfs 0,10 e H = 3,00 (uma ação no Ctrl+Z). Tipo de `tools/exemplo_3d.py`: cota 3,00, pé-direito 2,88, 6 ocorrências.
    Cota do topo: 3,00 − 0,10 = 2,90 na ocorrência 1 e 3,00 + 5 × 2,88 − 0,10 = 17,30 na 6.ª. Vinculados, o DFS e a altura ficam travados com o valor à vista."""
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    assert "Níveis" in janela.inspector.grupos
    o = janela.inspector.objetos[0]
    assert o.get("nivel_topo_pavimento") == jel.SEM_VINCULO and o.get("nivel_base_desnivel") == pytest.approx(3.0)
    opcoes = dict((v, r) for r, v in next(p for p in janela.inspector.descricao.propriedades
                                          if p.chave == "nivel_base_pavimento").opcoes)
    assert opcoes[jel.ESTE_PAVIMENTO] == "Este pavimento" and opcoes[tipo.id] == "Tipo"
    assert not janela.inspector.campos["nivel_topo_desnivel"].isEnabled()          # sem vínculo: escolha o pavimento
    n = janela.pilha_desfazer.count()
    janela._aplicar_propriedades({"nivel_topo_pavimento": jel.ESTE_PAVIMENTO, "nivel_topo_desnivel": 0.10,
                                  "nivel_base_pavimento": tipo.id, "nivel_base_desnivel": 3.10})
    m = tipo.muros[0]
    assert m.nivel_topo == mu.NivelVinculado(None, 0.10) and m.nivel_base == mu.NivelVinculado(tipo.id, 3.10)
    assert (m.dfs, m.altura) == pytest.approx((0.10, 3.00), abs=1e-9) and janela.pilha_desfazer.count() == n + 1
    janela._ao_clicar_no_3d(m1.id, False)
    assert janela.inspector.campos["nivel_topo_cota"].text() == "2,900 m na ocorrência 1 (de 2,900 a 17,300 m em 6)"
    assert not janela.inspector.campos["dfs"].isEnabled() and not janela.inspector.campos["altura"].isEnabled()
    assert janela.inspector.campos["nivel_topo_desnivel"].isEnabled()
    janela._aplicar_propriedades({"nivel_base_pavimento": jel.SEM_VINCULO})
    assert tipo.muros[0].nivel_base is None and tipo.muros[0].altura == pytest.approx(3.00)
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert tipo.muros[0].nivel_topo is None and tipo.muros[0].dfs == 0.0
