"""K.9a (D-112): nível auxiliar da planta, como o PAX do TQS (patamar de escada e a viga que o apoia a meia altura).

Oráculos à mão: Tipo na cota 3,00 m, nível auxiliar 1 com desnível 1,40 m (positivo para baixo, como o DFS).
- Viga 20 × 35 no nível 1, DFS 0: topo = 3,00 − 1,40 = 1,60 m; fundo = 1,60 − 0,35 = 1,25 m.
- Mesma viga com DFS 0,10: topo = 3,00 − 1,40 − 0,10 = 1,50 m; fundo 1,15 m.
- Laje h 12 no nível 1: topo 1,60 m, fundo 1,48 m.
- Elementos no nível da planta (nível 0) não mudam: viga 20 × 50 com topo 3,00 m e fundo 2,50 m.
"""
import math

import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO, NivelAuxiliar, desnivel_do_nivel, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

from test_cargas_k4a import _caso


def _com_patamar(repeticoes=1):
    proj, ed, tipo, laje = _caso(repeticoes)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.40, "Patamar")]
    ve1 = el.Viga("VE1", id="VE1", b=0.20, h=0.35, pontos=[(5.0, 0.0), (5.0, 1.2)], nivel_auxiliar=1)
    patamar = el.Laje("L9", contorno=[(5.0, 0.0), (6.2, 0.0), (6.2, 1.2), (5.0, 1.2)], espessura=0.12,
                      nivel_auxiliar=1)
    tipo.vigas.append(ve1)
    tipo.lajes.append(patamar)
    return proj, ed, tipo, ve1, patamar


def _erros(proj, trecho="nive"):
    return [p for p in validar(proj) if p.severidade == ERRO and trecho in p.caminho]


def test_desnivel_do_nivel():
    _proj, _ed, tipo, ve1, _l9 = _com_patamar()
    assert desnivel_do_nivel(tipo, 1) == 1.40
    assert desnivel_do_nivel(tipo, 0) == 0.0
    assert desnivel_do_nivel(tipo, 2) == 0.0          # inexistente: 0, e a validação acusa
    assert ve1.nivel_auxiliar == 1


def test_modelo_valido_sem_erro():
    proj, *_ = _com_patamar()
    assert not _erros(proj)


@pytest.mark.parametrize("niveis, esperado", [
    ([NivelAuxiliar(1, 1.4), NivelAuxiliar(1, 0.7)], "repetido"),
    ([NivelAuxiliar(0, 1.4)], "inteiro de 1 a 9"),
    ([NivelAuxiliar(10, 1.4)], "inteiro de 1 a 9"),
    ([NivelAuxiliar(1, 0.0)], "diferente de zero"),
    ([NivelAuxiliar(1, float("nan"))], "diferente de zero"),
])
def test_validacao_dos_niveis(niveis, esperado):
    proj, _ed, tipo, *_ = _com_patamar()
    tipo.niveis_auxiliares = niveis
    assert any(esperado in p.mensagem for p in _erros(proj, "niveis_auxiliares"))


def test_validacao_da_referencia():
    proj, _ed, tipo, ve1, l9 = _com_patamar()
    ve1.nivel_auxiliar = 2
    l9.nivel_auxiliar = -1
    msgs = [p.mensagem for p in _erros(proj, "nivel_auxiliar")]
    assert any("VE1: o nível auxiliar 2 não existe em Tipo" in m for m in msgs)
    assert any("L9: nível auxiliar deve ser inteiro ≥ 0" in m for m in msgs)


def test_excecao_por_ocorrencia_com_nivel_inexistente_e_acusada():
    proj, ed, tipo, ve1, _l9 = _com_patamar(repeticoes=2)
    ve1.excecoes = {"2": {"nivel_auxiliar": 3}}
    assert any("nível auxiliar 3 não existe" in p.mensagem for p in _erros(proj, "nivel_auxiliar"))


def test_gravado_e_lido_do_arquivo(tmp_path):
    proj, *_ = _com_patamar()
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "pax.estr"))
    tipo = lido.edificios[0].pavimentos[1]
    assert tipo.niveis_auxiliares == [NivelAuxiliar(1, 1.40, "Patamar", id=tipo.niveis_auxiliares[0].id)]
    assert isinstance(tipo.niveis_auxiliares[0], NivelAuxiliar)
    assert {v.nome: v.nivel_auxiliar for v in tipo.vigas}["VE1"] == 1
    assert {lj.nome: lj.nivel_auxiliar for lj in tipo.lajes} == {"L1": 0, "L9": 1}
    assert not _erros(lido)


def test_solidos_no_nivel_auxiliar():
    _proj, ed, tipo, ve1, l9 = _com_patamar()
    (pv,) = solidos.solidos_da_viga(ed, ve1, tipo.id)
    assert (pv.z0, pv.z1) == pytest.approx((1.25, 1.60))
    ve1.dfs = 0.10
    (pv,) = solidos.solidos_da_viga(ed, ve1, tipo.id)
    assert (pv.z0, pv.z1) == pytest.approx((1.15, 1.50))
    (pl,) = solidos.solidos_da_laje(ed, l9, tipo.id)
    assert (pl.z0, pl.z1) == pytest.approx((1.48, 1.60))
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    (p1,) = solidos.solidos_da_viga(ed, v1, tipo.id)
    assert (p1.z0, p1.z1) == pytest.approx((2.50, 3.00))


def test_nivel_por_comando_e_desfazer():
    """Desde o K.9a3b o C-03 separa os níveis: com o patamar L9 no nível 1, levar a VE1 (o apoio dele) ao nível 0 deixa
    o L9 sem apoio e a validação recusa. Sem o patamar, a viga muda de nível e volta pelo desfazer."""
    proj, ed, tipo, ve1, l9 = _com_patamar()
    h = cmd.Historico(proj)
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, ve1.id, nivel_auxiliar=0))
    assert ve1.nivel_auxiliar == 1
    tipo.lajes.remove(l9)
    h.executar(cmd.alterar(ed, ve1.id, nivel_auxiliar=0))
    assert ve1.nivel_auxiliar == 0
    h.desfazer()
    assert ve1.nivel_auxiliar == 1
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, ve1.id, nivel_auxiliar=5))      # nível inexistente: a validação recusa
    assert ve1.nivel_auxiliar == 1


def test_nivel_na_excecao_da_ocorrencia():
    proj, ed, tipo, ve1, l9 = _com_patamar(repeticoes=2)
    tipo.lajes.remove(l9)        # o patamar sem a VE1 no nível dele seria C-03 (K.9a3b); aqui só a viga importa
    cmd.Historico(proj).executar(pt.alterar_ocorrencia(ed, ve1.id, tipo.id, 2, nivel_auxiliar=0))
    zs = {p.ocorrencia: (p.z0, p.z1) for p in solidos.solidos_da_viga(ed, ve1, tipo.id)}
    # ocorrência 1 na cota 3,00 (nível 1: topo 1,60); ocorrência 2 na cota 6,00 no nível da planta (topo 6,00)
    assert zs[1] == pytest.approx((1.25, 1.60))
    assert zs[2] == pytest.approx((5.65, 6.00))


# --- tela -----------------------------------------------------------------------------------------------------------
def test_texto_da_tabela_ida_e_volta():
    from estructo_ui.janelas.edificio import niveis_do_texto, niveis_para_texto
    antigos = [NivelAuxiliar(1, 1.4, "Patamar")]
    texto = niveis_para_texto(antigos + [NivelAuxiliar(2, 0.7)])
    assert texto == "1 = 1,400; 2 = 0,700"
    lidos = niveis_do_texto(texto, antigos)
    assert [(n.numero, n.desnivel, n.nome) for n in lidos] == [(1, 1.4, "Patamar"), (2, 0.7, "")]
    assert lidos[0].id == antigos[0].id
    ruim = niveis_do_texto("x = 1; 2 = abc")
    assert ruim[0].numero == 0 and math.isnan(ruim[1].desnivel)     # a validação acusa os dois
    assert niveis_do_texto("") == []


def test_janela_do_edificio_guarda_niveis_furos_e_volumetria(qtbot):
    """Aplicar os Dados do edifício mantém os níveis auxiliares (lidos da coluna), os furos em viga e a volumetria
    da planta (antes de 12/11/2026 esses dois se perdiam)."""
    from estructo.modelo.volumetria import ObjetoVolumetria
    from estructo_ui.janelas.edificio import JanelaEdificio
    proj, ed, tipo, ve1, _l9 = _com_patamar()
    tipo.furos_viga.append(el.FuroViga("F1", viga_id="V1"))
    tipo.volumetria.append(ObjetoVolumetria("S1"))
    j = JanelaEdificio(ed, projeto=proj)
    qtbot.addWidget(j)
    modelo = j.tabela.modelo
    k = next(i for i, c in enumerate(modelo.colunas) if c.chave == "niveis_auxiliares")
    r = next(i for i, linha in enumerate(modelo.linhas) if linha.get("id") == tipo.id)
    assert modelo.linhas[r]["niveis_auxiliares"] == "1 = 1,400"
    modelo.setData(modelo.index(r, k), "1 = 1,5; 2 = 0,7")
    novo = next(p for p in j.edificio().pavimentos if p.id == tipo.id)
    assert [(n.numero, n.desnivel, n.nome) for n in novo.niveis_auxiliares] == [(1, 1.5, "Patamar"), (2, 0.7, "")]
    assert [f.nome for f in novo.furos_viga] == ["F1"]
    assert [o.nome for o in novo.volumetria] == ["S1"]


def test_planta_mostra_o_nivel_do_patamar():
    """Marca de nível da laje L9 no nível 1: 3,00 − 1,40 = 1,60 m, desnível −1,40 em relação à planta; L1 fica 3,00. A VE1
    leva o desnível −1,40 no rótulo."""
    from estructo.planta import figuras_da_planta
    _proj, ed, tipo, _ve1, _l9 = _com_patamar()
    figs = {f.nome: f for f in figuras_da_planta(ed, tipo.id) if f.tipo in ("Laje", "Viga")}
    assert figs["L9"].nivel == pytest.approx(1.60) and figs["L9"].desnivel == pytest.approx(-1.40)
    assert figs["L1"].nivel == pytest.approx(3.00) and figs["L1"].desnivel is None
    assert figs["VE1"].desnivel == pytest.approx(-1.40)
    assert figs["V1"].desnivel is None
