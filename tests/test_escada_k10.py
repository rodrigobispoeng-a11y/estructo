"""K.10 (pedido do Eng. Rodrigo de 13/11/2026 12h02): a escada com os níveis onde nasce e morre vinculados aos
pavimentos (K.10a) e os elementos de apoio (K.10b).

Oráculo independente: contas à mão com o edifício de `test_niveis_p6c7d._edificio` (Fundação −3,00; Térreo 0,00;
Tipo 3,00 com pé-direito 2,88 e 4 ocorrências). A escada do Térreo nasce na Fundação (−3,00) e morre no Térreo (0,00):
desnível do pé = 0,00 − (−3,00) = 3,00 m; do topo = 0. Com espelho 0,1875 m, n = 3,00 / 0,1875 = 16 espelhos e 15
pisos de 0,27 m = 4,05 m de linha de subida (Blondel 2 × 18,75 + 27 = 64,5 cm, dentro de 63 a 65).
"""
import copy
import json

import pytest

from estructo.modelo import AVISO, ERRO, Obra, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import niveis as nv
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.muros import Muro

from test_niveis_p6c7d import _edificio, _pav

N = nv.NivelVinculado
A = el.ApoioEscada


def _escada(**k):
    d = dict(nome="E1", id="E1", pontos=[(0.0, 0.0), (4.05, 0.0)], espelho=0.1875, piso=0.27, desnivel_inicio=3.0,
             desnivel_fim=0.0)
    d.update(k)
    return el.Escada(**d)


def _caso(pavimento="TER", **k):
    ed = _edificio()
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    ter = _pav(ed, "TER")
    ter.vigas.append(el.Viga("V1", id="V1", pontos=[(-1.0, 0.0), (-1.0, 2.0)]))
    ter.lajes.append(el.Laje("L1", id="L1", contorno=[(5.0, 0.0), (8.0, 0.0), (8.0, 3.0), (5.0, 3.0)]))
    ter.muros.append(Muro(nome="M1", id="M1", pontos=[(0.0, -3.0), (5.0, -3.0)]))
    p1 = el.Pilar("P1", id="P1", x=4.4, y=0.0, nasce_pavimento_id="FUN", morre_pavimento_id="TER")
    el.sincronizar_lances(ed, p1)
    ed.pilares.append(p1)
    e = _escada(**k)
    _pav(ed, pavimento).escadas.append(e)
    return proj, ed, e


def _problemas(proj, severidade=ERRO):
    return [p for p in validar(proj) if p.severidade == severidade and "escadas" in p.caminho]


# --- K.10a: níveis --------------------------------------------------------------------------------------------------
def test_padroes():
    e = el.Escada()
    assert (e.nivel_inicio, e.nivel_fim, e.apoios) == (None, None, [])
    assert A() == A("", "Viga", "Início", "Articulada")
    assert el.TIPOS_APOIO_ESCADA == ("Viga", "Pilar", "Laje", "Muro", "Bloco")   # K.10f: + Bloco
    assert el.EXTREMOS_APOIO_ESCADA == ("Início", "Fim", "Patamar")
    assert el.LIGACOES_APOIO_ESCADA == ("Articulada", "Engastada")


def test_escada_vinculada_e_viva():
    """Nasce na Fundação − 0,00 e morre no Térreo − 0,00: desníveis 3,00 e 0,00; fecha 16 espelhos. A Fundação desce
    para −3,20: o pé vai a 3,20 (16 × 0,1875 = 3,00 já não fecha: a validação acusa o espelho)."""
    proj, ed, e = _caso()
    h = cmd.Historico(proj)
    h.executar(nv.vincular_niveis(ed, "E1", nivel_inicio={"pavimento": "FUN", "desnivel": 0.0},
                                  nivel_fim={"pavimento": None, "desnivel": 0.0}))
    assert (e.desnivel_inicio, e.desnivel_fim) == pytest.approx((3.0, 0.0), abs=1e-9) and not _problemas(proj)
    assert nv.cotas_na_ocorrencia(ed, e, "TER") == pytest.approx({"inicio": -3.0, "fim": 0.0}, abs=1e-9)
    _pav(ed, "FUN").cota = -3.20
    assert nv.sincronizar_niveis(ed) == ["E1"]
    assert e.desnivel_inicio == pytest.approx(3.20, abs=1e-9)
    assert any(p.caminho.endswith(".espelho") for p in _problemas(proj))


def test_escada_no_tipo_com_pe_no_terreo():
    """Escada no Tipo (4 ocorrências), pé no Térreo (0,00, cota única) e topo no próprio Tipo: desnível do pé na
    ocorrência k = 3,00 + (k − 1) × 2,88 = 3,00; 5,88; 8,76; 11,64; as ocorrências 2 a 4 em exceções H.3."""
    proj, ed, e = _caso("TIP")
    e.nivel_inicio, e.nivel_fim = N("TER", 0.0), N(None, 0.0)
    nv.sincronizar_niveis(ed)
    assert [pt.resolver(e, "TIP", k).desnivel_inicio for k in range(1, 5)] == pytest.approx(
        [3.00, 5.88, 8.76, 11.64], abs=1e-9)
    assert set(e.excecoes) == {"TIP#2", "TIP#3", "TIP#4"}


def test_nasce_acima_de_onde_morre_e_recusado():
    proj, ed, e = _caso()
    with pytest.raises(cmd.ComandoRecusado, match="abaixo do nível onde ela morre"):
        cmd.Historico(proj).executar(cmd.alterar(ed, "E1", nivel_inicio=N(None, 0.0), nivel_fim=N("FUN", 0.0)))
    assert e.nivel_inicio is None and e.desnivel_inicio == 3.0


def test_desfazer_niveis():
    proj, ed, e = _caso()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "E1", nivel_inicio=N("FUN", 0.0)))
    h.desfazer()
    assert e.nivel_inicio is None and e.desnivel_inicio == 3.0
    h.refazer()
    assert e.nivel_inicio == N("FUN", 0.0)


# --- K.10b: apoios --------------------------------------------------------------------------------------------------
def test_apoios_validos_e_desfazer():
    proj, ed, e = _caso()
    h = cmd.Historico(proj)
    apoios = [A("V1", "Viga", "Início"), A("L1", "Laje", "Fim", "Engastada"), A("P1", "Pilar", "Patamar"),
              A("M1", "Muro", "Início")]
    h.executar(cmd.alterar(ed, "E1", apoios=apoios))
    assert e.apoios == apoios and not _problemas(proj) and not _problemas(proj, AVISO)
    h.desfazer()
    assert e.apoios == []


def test_apoios_em_dicionario_pelo_comando():
    proj, ed, e = _caso()
    cmd.Historico(proj).executar(cmd.alterar(ed, "E1", apoios=[{"elemento_id": "V1", "tipo": "Viga",
                                                                 "extremo": "Fim", "ligacao": "Articulada"}]))
    assert e.apoios == [A("V1", "Viga", "Fim")]


@pytest.mark.parametrize("apoios, trecho", [
    ([A("XX", "Viga")], "não existe"),                                  # o elemento existe
    ([A("V1", "Laje")], "é Viga, não Laje"),                            # o tipo bate
    ([A("V1", "Viga"), A("V1", "Viga", ligacao="Engastada")], "repetido"),   # sem duplicata no mesmo extremo
    ([A("V1", "Viga", "Meio")], "Início, Fim ou"),
    ([A("V1", "Viga", ligacao="Rígida")], "Articulada ou"),
    ([A("V1", "Parede")], "Viga, Pilar, Laje, Muro ou Bloco"),   # K.10f: + Bloco
])
def test_apoios_recusados(apoios, trecho):
    proj, ed, e = _caso()
    with pytest.raises(cmd.ComandoRecusado, match=trecho):
        cmd.Historico(proj).executar(cmd.alterar(ed, "E1", apoios=apoios))
    assert e.apoios == []


def test_mesmo_elemento_em_extremos_diferentes_vale():
    proj, ed, e = _caso()
    cmd.Historico(proj).executar(cmd.alterar(ed, "E1", apoios=[A("V1", "Viga", "Início"), A("V1", "Viga", "Patamar")]))
    assert len(e.apoios) == 2 and not _problemas(proj)


def test_apagar_o_apoio_deixa_aviso_sem_cascata():
    proj, ed, e = _caso()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "E1", apoios=[A("V1", "Viga", "Início"), A("L1", "Laje", "Fim")]))
    h.executar(cmd.apagar(ed, ["V1"]))                                  # não recusa nem apaga a escada
    assert _pav(ed, "TER").escadas == [e] and e.apoios[0].elemento_id == "V1"
    avisos = _problemas(proj, AVISO)
    assert any("não existe mais" in p.mensagem for p in avisos) and not _problemas(proj)
    h.executar(cmd.alterar(ed, "E1", largura=1.10))                     # o apoio antigo não trava outra alteração
    h.desfazer()
    h.desfazer()
    assert not any("não existe mais" in p.mensagem for p in _problemas(proj, AVISO))


def test_apoios_nao_variam_por_ocorrencia_nem_se_copiam():
    assert {"apoios", "nivel_inicio", "nivel_fim"} <= pt.FIXOS
    assert "apoios" not in cmd.campos_copiaveis("Escada", el.Escada())


# --- arquivo --------------------------------------------------------------------------------------------------------
def test_ida_e_volta_e_arquivo_antigo(tmp_path):
    proj, ed, e = _caso(nivel_inicio=N("FUN", 0.0), apoios=[A("V1", "Viga", "Início"), A("L1", "Laje", "Fim")])
    nv.sincronizar_niveis(ed)
    bruto = provisorio.para_dicionario(proj)
    (e1,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].escadas
    assert e1 == e and isinstance(e1.nivel_inicio, N) and all(isinstance(a, A) for a in e1.apoios)
    (e2,) = arquivo.abrir(arquivo.salvar(proj, tmp_path / "escada.estr")).edificios[0].pavimentos[1].escadas
    assert e2.apoios == e.apoios and e2.nivel_inicio == N("FUN", 0.0)
    antigo = copy.deepcopy(bruto)
    (de,) = [x for p in antigo["projeto"]["edificios"][0]["pavimentos"] for x in p.get("escadas", [])]
    del de["nivel_inicio"], de["nivel_fim"], de["apoios"]
    (e3,) = provisorio.de_dicionario(json.loads(json.dumps(antigo))).edificios[0].pavimentos[1].escadas
    assert (e3.nivel_inicio, e3.nivel_fim, e3.apoios, e3.desnivel_inicio) == (None, None, [], 3.0)
    de["apoios"] = [{"elemento_id": "V1", "rigidez": 1.0}]               # campo desconhecido: leitura estrita
    with pytest.raises(provisorio.ArquivoInvalido):
        provisorio.de_dicionario(json.loads(json.dumps(antigo)))


# --- tela -----------------------------------------------------------------------------------------------------------
def test_janela_de_apoios(qtbot):
    from estructo_ui.janelas.apoios_escada import JanelaApoiosEscada, candidatos
    _proj, ed, e = _caso(nivel_inicio=N("FUN", 0.0))
    ids = [i for _r, i, _t in candidatos(ed, e, "TER")]
    assert ids == ["V1", "L1", "M1", "P1"]                      # Térreo e Fundação (onde nasce; sem vigas lá)
    j = JanelaApoiosEscada(e, ed, "TER")
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()                # nada alterado
    j.adicionar("V1")
    j.adicionar("V1")                                           # repetido no Início: OK desligado
    assert "repetido" in j.erros.text() and not j.barra.botao_aplicar.isEnabled()
    j.linhas[1]["extremo"].setCurrentIndex(j.linhas[1]["extremo"].findData("Fim"))
    j.linhas[1]["extremo"].escolhaAlterada.emit("Fim")
    j.linhas[1]["elemento"].setCurrentIndex(j.linhas[1]["elemento"].findData("L1"))
    j.linhas[1]["elemento"].escolhaAlterada.emit("L1")
    assert j.linhas[1]["tipo"].text() == "Laje"
    assert j.apoios() == [A("V1", "Viga", "Início"), A("L1", "Laje", "Fim")] and j.barra.botao_aplicar.isEnabled()
    j.remover(0)
    assert j.apoios() == [A("L1", "Laje", "Fim")]


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_da_escada_niveis_e_apoios(janela_planta, monkeypatch):
    """Níveis da escada no painel (pé no Térreo − 0,00 e topo no próprio Tipo) e a tabela Apoios…, cada um uma ação no
    Ctrl+Z. Tipo de `tools/exemplo_3d.py` (3,00; 2,88; 6 ocorrências) e Térreo 0,00: pé a 3,00 − 0,00 = 3,00 m abaixo
    do Tipo na ocorrência 1."""
    from estructo.modelo import escadas as esc
    from estructo_ui.janelas import apoios_escada as jae
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    campos = esc.parametros_por_dois_pontos(ed, tipo.id, (30.0, 40.0), (34.5, 40.0))
    e1 = el.Escada("E1", **campos)
    assert janela._executar_dominio(cmd.criar(ed, e1, tipo.id))
    janela._ao_clicar_no_3d(e1.id, False)
    assert {"Níveis", "Apoios"} <= set(janela.inspector.grupos)
    assert janela.inspector.campos["apoios"].text() == "Sem apoios"
    janela._aplicar_propriedades({"nivel_fim_pavimento": jel.ESTE_PAVIMENTO, "nivel_fim_desnivel": 0.0})
    e = tipo.escadas[0]
    assert e.nivel_fim == N(None, 0.0) and e.desnivel_fim == 0.0
    janela._ao_clicar_no_3d(e1.id, False)
    assert not janela.inspector.campos["desnivel_fim"].isEnabled()
    assert janela.inspector.campos["nivel_fim_cota"].text().startswith("3,000 m na ocorrência 1")
    viga = tipo.vigas[0]

    def exec_falso(dialogo):
        dialogo.adicionar(viga.id)
        return 1
    monkeypatch.setattr(jae.JanelaApoiosEscada, "exec", exec_falso)
    n = janela.pilha_desfazer.count()
    janela.inspector.findChild(object, f"acao_apoios_{jel.ACAO_APOIOS_ESCADA}").click()
    assert tipo.escadas[0].apoios == [A(viga.id, "Viga", "Início")] and janela.pilha_desfazer.count() == n + 1
    assert janela.inspector.campos["apoios"].text() == f"{viga.nome} (Viga, Início, Articulada)"
    janela.pilha_desfazer.undo()
    assert tipo.escadas[0].apoios == []
    assert terreo.cota == 0.0
