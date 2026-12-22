"""Cotas automáticas postas pelo «Gerar detalhamento» (EO.3, `gerar_folhas._cotar_planta`) continuam automáticas.

Defeito (achado do LE.1, 16/12/2026): o Gerar aplica a cotagem dentro da diferença «Gerar detalhamento»; o
`Historico.executar` passava essa diferença por `cotagem_automatica.completar_diferenca`, que trata toda cota com
chave criada fora do «Cotar automaticamente» como cópia do usuário e tira a chave. Depois, o «Cotar automaticamente»
via cotas comuns e punha as automáticas de novo por cima. Regra do Eng. Rodrigo (16/12/2026): cota automática só sai
à mão ou ao cotar automaticamente de novo.

Oráculo: a cotagem de uma planta sem cotas, aplicada numa diferença com outra descrição (a do Gerar), deixa todas as
cotas criadas com a chave (`cota_auto`) e sem trava; cotar de novo não muda nada (diferença vazia). A cópia de uma
cota automática continua cota comum (teste G.17 de 05/12, que segue valendo)."""
import pytest

from estructo.desenho import cotagem_automatica as ca
from estructo.modelo import Projeto
from estructo.modelo import comandos as cm

M = 0.05      # 1:50


@pytest.fixture
def cenario():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    return ed, cm.Historico(Projeto(edificios=[ed]))


def _como_o_gerar(dif):
    """A diferença do Gerar junta as partes com a sua própria descrição (`gerar_folhas.gerar`)."""
    return cm.Diferenca("Gerar detalhamento", dif.edificio_id, criados=dif.criados, alterados=dif.alterados,
                        apagados=dif.apagados)


def test_cotas_do_gerar_ficam_automaticas_e_cotar_de_novo_nao_refaz(cenario):
    ed, hist = cenario
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    assert ca.registro_da_planta(ed, terreo.id) is None
    dif = ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17)
    chaves = sorted(e.objeto.cota_auto for e in dif.criados if e.tipo == "DesenhoPlanta")
    assert chaves
    hist.executar(_como_o_gerar(dif))
    cotas = [d for d in terreo.desenhos if d.tipo.startswith("Cota")]
    assert sorted(d.cota_auto for d in cotas) == chaves
    assert not any(d.cota_travada for d in cotas)
    assert ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17).vazia
    hist.desfazer()
    hist.refazer()
    assert sorted(d.cota_auto for d in terreo.desenhos if d.tipo.startswith("Cota")) == chaves


def test_copia_de_cota_automatica_dentro_da_mesma_diferenca_do_gerar_continua_comum(cenario):
    """Planta que já tinha registro: cota criada com chave fora do «Cotar automaticamente» é cópia (cota comum)."""
    ed, hist = cenario
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    total = next(d for d in terreo.desenhos if d.cota_auto.startswith("total|horizontal|"))
    n = len(terreo.desenhos)
    hist.executar(_como_o_gerar(cm.copiar(ed, [total.id], 0.0, -2.0)))
    assert len(terreo.desenhos) == n + 1 and terreo.desenhos[-1].cota_auto == ""
