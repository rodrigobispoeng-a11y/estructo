"""OBRA-3 R02, folha 003 (08/12/2026): a folha da armadura das fundações de um edifício só com sapatas tem o assunto
da entrega do escritório, «Armadura das sapatas» (continuações e outros tipos de fundação como antes)."""
from types import SimpleNamespace

from estructo.desenho.gerar_folhas import TITULO_BLOCOS, TITULO_SAPATAS, _titulo_das_sapatas

C = "Armação de fundações"


def test_sapatas_no_modelo_do_escritorio():
    ed = SimpleNamespace(fundacao="Sapatas")
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações", True, None) == TITULO_SAPATAS
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações (2)", True, None) == TITULO_SAPATAS + " (2)"


def test_blocos_sobre_estacas_no_modelo_do_escritorio():
    """D-1544 (OBRA-2, 10/12/2026): a entrega dos blocos sobre estacas traz «DET. ARMADURA DOS BLOCOS» (003–005);
    substitui a regra de 08/12, em que os blocos ficavam com o assunto geral."""
    ed = SimpleNamespace(fundacao="Blocos sobre estacas")
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações", True, None) == TITULO_BLOCOS
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações (2)", True, None) == TITULO_BLOCOS + " (2)"


def test_radier_outros_conteudos_e_fora_do_escritorio_ficam():
    assert _titulo_das_sapatas(SimpleNamespace(fundacao="Radier"), C, "Det. armadura das fundações",
                               True, None) == "Det. armadura das fundações"
    ed = SimpleNamespace(fundacao="Sapatas")
    assert _titulo_das_sapatas(ed, "Armação de vigas", "Det. armadura das vigas", True, None) == \
        "Det. armadura das vigas"
    assert _titulo_das_sapatas(ed, C, "Armação de fundações — Fundação", False, None) == \
        "Armação de fundações — Fundação"
    proprio = SimpleNamespace(nomes_folhas={C: "Fundações"})
    assert _titulo_das_sapatas(ed, C, "Fundações", True, proprio) == "Fundações"


def test_sapata_sem_titulos_de_corte_com_as_marcas():
    """Pedido do Eng. Rodrigo (08/12/2026 23h57 UTC): sem «CORTE A-A/B-B», com as letras das marcas A e B na planta;
    o refazer do formulário mantém a escolha."""
    from estructo.aplicacoes import sapata_desenho as sd
    from tests.test_aplicacao_sapata_desenho import _dados
    textos = lambda doc: [o.anotacao.texto for o in doc.objetos if getattr(o.anotacao, "texto", None)]  # noqa: E731
    com, sem = sd.novo(_dados()), sd.novo(_dados(), titulos_corte=False)
    assert any(t.startswith("CORTE ") for t in textos(com))
    assert not any(t.startswith("CORTE ") for t in textos(sem))
    assert textos(sem).count("A") == textos(com).count("A") >= 2 and textos(sem).count("B") >= 2
    assert sem.aplicacao["titulos_corte"] is False
