"""«Puxar detalhes» com as folhas de continuação (pedido do fluxo do editor, 15/11/2026: 12 dos 18 detalhes não cabiam e
o usuário criava folha por folha). Oráculo: todos os documentos ficam em alguma folha, as folhas novas têm o mesmo
conteúdo, formato e pavimento da folha de partida e os títulos «… 2», «… 3»; o edifício não muda antes de aplicar."""
import copy

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import folha as fl
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em


def _edificio_com_pilares():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo()
    e = p.edificios[0]
    docs, _ = pm.documentos(e)
    ids = []
    for d in docs:
        novo = copy.deepcopy(d)
        cm.aplicar(e, fl.documento_no_projeto(e, novo))
        ids.append(novo.id)
    folha = em.Folha("Det. armadura pilares", "Armação de pilares", "A1", "")
    e.folhas.append(folha)
    return p, e, folha, ids


def test_titulo_da_continuacao():
    assert ad.titulo_da_continuacao("Det. armadura pilares", 2) == "Det. armadura pilares 2"
    assert ad.titulo_da_continuacao("Det. armadura vigas 1", 3) == "Det. armadura vigas 3"


def test_o_que_nao_cabe_vai_para_folhas_de_continuacao():
    p, e, folha, ids = _edificio_com_pilares()
    antes = (len(e.folhas), len(e.vistas_folha))
    r = ad.puxar_com_continuacao(e, folha.id, ids)
    assert (len(e.folhas), len(e.vistas_folha)) == antes          # nada muda antes de aplicar
    assert r.novas and r.nao_couberam == []
    assert [f.titulo for f in r.novas] == [f"Det. armadura pilares {n}" for n in range(2, len(r.novas) + 2)]
    assert all((f.conteudo, f.formato, f.pavimento_id) == ("Armação de pilares", "A1", "") for f in r.novas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    nas = {v.documento_id for v in e.vistas_folha}
    assert set(ids) <= nas
    por_folha = {f.id: [v for v in e.vistas_folha if v.folha_id == f.id] for f in [folha] + r.novas}
    assert all(por_folha.values())                                 # nenhuma folha de continuação vazia
    for f in [folha] + r.novas:
        assert fl.problemas_da_folha(e, f) == []


def test_aba_da_folha_cria_as_continuacoes(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    p, e, folha, ids = _edificio_com_pilares()
    criadas = []

    def executar(dif):
        cm.aplicar(e, dif)
        return True

    def criar(folhas):
        criadas.extend(folhas)
        e.folhas.extend(folhas)
        return True
    aba = AbaFolha(p, e, folha.id, executar, criar_folhas=criar)
    qtbot.addWidget(aba)
    assert aba.puxar_detalhes(ids)
    assert criadas and set(ids) <= {v.documento_id for v in e.vistas_folha}
    assert "continuação" in aba.avisos.text()
