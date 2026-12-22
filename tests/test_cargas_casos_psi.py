"""Fatia 4 da frente de cargas (22/11/2026, D-469): caso do usuário como caso próprio da análise, com ψ por caso.

Oráculos à mão:
- L1 = [0; 4] × [0; 2,5], 1,0 kN/m² no caso «Paredes»: F = 10 kN no centroide (2,0; 1,25) → balanço da grelha
  (F, Σ F·y, Σ F·x) = (10; 12,5; 20) no caso «Paredes» e nada no «Permanente».
- Combinações (NBR 8681:2003, 5.1.3.1 e 5.1.5; ψ da NBR 6118:2023, tabela 11.2), com G = PP + Permanente,
  «Uso» variável com ψ = (0,7; 0,6; 0,4) e «Variável» com o ψ dos critérios (0,5; 0,4; 0,3), γg = γq = 1,4:
    ELU, Uso principal:      1,4·G + 1,4·Uso + 1,4·0,5·Variável = … + 1,4·Uso + 0,70·Variável
    ELU, Variável principal: 1,4·G + 1,4·Variável + 1,4·0,7·Uso = … + 1,4·Variável + 0,98·Uso
    Frequente, Uso principal:      G + 0,6·Uso + 0,3·Variável
    Frequente, Variável principal: G + 0,4·Variável + 0,4·Uso
    Quase permanente:              G + 0,4·Uso + 0,3·Variável
"""
import json

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import grelha, portico
from estructo.cargas import psi as psi_mod
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import ERRO, CasoCarga, arquivo, validar
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos", "carga_laje_tributaria_antes_d2324")


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def test_sem_caso_do_usuario_os_casos_e_o_texto_de_antes():
    proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Variável", 1.5))
    g = _grelha(proj, ed, tipo)
    assert [c.id for c in g.casos] == ["PP", "Permanente", "Variável"]
    casos = json.loads(ct.texto_canonico(g))["casos"]
    assert all(set(c) == {"id", "conjunto_id", "descricao"} for c in casos)     # sem tipo nem ψ: hash de antes


def test_caso_do_usuario_e_caso_proprio_na_grelha():
    proj, ed, tipo, laje = _caso()
    paredes = CasoCarga("Paredes", "Permanente")
    ed.casos_carga.append(paredes)
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, caso=paredes.id))
    g = _grelha(proj, ed, tipo)
    caso, = [c for c in g.casos if c.id == "Paredes"]
    assert (caso.tipo, caso.psi) == (cb.PERMANENTE, None)
    b = cg.balanco(g)
    assert b["Paredes"] == pytest.approx((10.0, 12.5, 20.0), rel=1e-9)
    assert b.get("Permanente", (0.0, 0.0, 0.0)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)


def test_pontual_e_trecho_no_caso_do_usuario():
    """Pontual FZ 2 kN no caso «Equipamento» em (2; 1,25) e trecho q = 5 em [1; 3] da V1 no mesmo caso:
    F = 2 + 10 = 12; Σ F·y = 2·1,25 + 0 = 2,5; Σ F·x = 2·2 + 10·2 = 24."""
    proj, ed, tipo, _laje = _caso()
    eq = CasoCarga("Equipamento", "Variável")
    ed.casos_carga.append(eq)
    tipo.cargas_pontuais.append(el.CargaPontual("C1", pontos=[(2.0, 1.25)], variavel=[0, 0, 2.0, 0, 0],
                                                caso_variavel=eq.id))
    tipo.vigas[0].cargas.append(el.CargaAplicada("Variável", 5.0, trecho=(1.0, 3.0), caso=eq.id))
    assert not _erros(proj)
    assert cg.balanco(_grelha(proj, ed, tipo))["Equipamento"] == pytest.approx((12.0, 2.5, 24.0), rel=1e-9)


def test_portico_tem_o_caso_usado_so_na_laje():
    """A transferência leva cada caso da grelha ao caso de mesmo id no pórtico (S3-CASO): o pórtico lista o caso."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    uso = CasoCarga("Uso", "Variável", psi=(0.7, 0.6, 0.4))
    ed.casos_carga.append(uso)
    laje.cargas.append(el.CargaAplicada("Variável", 2.0, caso=uso.id))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    caso, = [c for c in p.casos if c.id == "Uso"]
    assert (caso.tipo, caso.psi) == (cb.VARIAVEL, (0.7, 0.6, 0.4))


def test_combinacoes_com_psi_por_caso():
    casos = [ct.CasoAnalise("PP", "x"), ct.CasoAnalise("Permanente", "x"), ct.CasoAnalise("Variável", "x"),
             ct.CasoAnalise("Uso", "x", "", cb.VARIAVEL, (0.7, 0.6, 0.4))]
    combs, _av = cm.combinacoes(casos, cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3))
    conj = {(c.finalidade, tuple(sorted((n, round(f, 12)) for n, f in c.parcelas))) for c in combs}
    g14, g1 = (("PP", 1.4), ("Permanente", 1.4)), (("PP", 1.0), ("Permanente", 1.0))
    esperadas = [(cb.ELU, g14 + (("Uso", 1.4), ("Variável", 0.7))),
                 (cb.ELU, g14 + (("Uso", 0.98), ("Variável", 1.4))),
                 (cb.FREQUENTE, g1 + (("Uso", 0.6), ("Variável", 0.3))),
                 (cb.FREQUENTE, g1 + (("Uso", 0.4), ("Variável", 0.4))),
                 (cb.QUASE_PERMANENTE, g1 + (("Uso", 0.4), ("Variável", 0.3)))]
    for fin, parc in esperadas:
        assert (fin, tuple(sorted((n, round(f, 12)) for n, f in parc))) in conj, (fin, parc)


@pytest.mark.parametrize("estrago,campo", [("psi_ordem", "psi"), ("psi_faixa", "psi"), ("reservado", "nome")])
def test_validacao(estrago, campo):
    proj, ed, _tipo, laje = _caso()
    uso = CasoCarga("Uso", "Variável")
    ed.casos_carga.append(uso)
    assert not _erros(proj)
    if estrago == "psi_ordem":
        uso.psi = (0.3, 0.4, 0.5)
    elif estrago == "psi_faixa":
        uso.psi = (1.2, 0.4, 0.3)
    else:
        uso.nome = "Impacto X"
    assert any(p.caminho.endswith(f".{campo}") for p in _erros(proj))


def test_categorias_da_tabela_e_arquivo(tmp_path):
    assert [c.psi for c in psi_mod.CATEGORIAS_PSI] == [(0.5, 0.4, 0.3), (0.7, 0.6, 0.4), (0.8, 0.7, 0.6)]
    assert all(not psi_mod.problema(c.psi) for c in psi_mod.CATEGORIAS_PSI)
    proj, ed, _tipo, _laje = _caso()
    ed.casos_carga.append(CasoCarga("Garagem", "Variável", psi=(0.8, 0.7, 0.6)))
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    assert lido.edificios[0].casos_carga[0].psi == (0.8, 0.7, 0.6)


def test_janela_dos_casos_escolhe_psi(qtbot):
    from estructo_ui.janelas.casos_carga import JanelaCasosCarga
    proj, ed, _tipo, _laje = _caso()
    ed.casos_carga += [CasoCarga("Paredes", "Permanente"), CasoCarga("Garagem", "Variável")]
    j = JanelaCasosCarga(ed)
    qtbot.addWidget(j)
    psi_paredes, psi_garagem = j.tabela.cellWidget(2, 4), j.tabela.cellWidget(3, 4)
    assert not psi_paredes.isEnabled() and psi_garagem.isEnabled()
    psi_garagem.setCurrentIndex(3)                         # bibliotecas, arquivos, garagens
    assert [(c.nome, c.psi) for c in j.casos()] == [("Paredes", None), ("Garagem", (0.8, 0.7, 0.6))]
    j.tabela.item(3, 0).setText("PP")                       # nome de caso da análise
    assert not j.barra.botao_aplicar.isEnabled()
