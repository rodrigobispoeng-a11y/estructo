"""Critério `detalhamento_nome_nivel` (pedido do Eng. Rodrigo, 26/11/2026 23h16 Cuiabá): nos níveis dos pavimentos
dos detalhes, a opção de escrever só as iniciais. Oráculo: os exemplos do pedido («FUN, TER, SUP, TIP, COB») e o número
da ocorrência colado, para dois níveis não ficarem com o mesmo texto."""
import pytest

from estructo import criterios as cr
from estructo.aplicacoes import pilar_desenho as pdz
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.modelo import iniciais_do_nivel
from estructo.pilares import armacao as ar


@pytest.mark.parametrize("nome, sigla", [("Fundação", "FUN"), ("Térreo", "TER"), ("Superior", "SUP"),
                                         ("Tipo", "TIP"), ("Cobertura", "COB"), ("Tipo 3", "TIP3"),
                                         ("1º Subsolo", "SUB1"), ("COBERTURA", "COB"), ("Ático", "ATI")])
def test_iniciais_do_nome(nome, sigla):
    assert iniciais_do_nivel(nome) == sigla


def test_criterio_no_catalogo_com_o_nome_sem_numeracao_por_padrao():
    """EO.5 (D-1351): o padrão passou a ser o nome sem a numeração do TQS, como a entrega real da OBRA-3."""
    d = cr.POR_CHAVE["detalhamento_nome_nivel"]
    assert d.padrao == pdz.NOME_CURTO and d.opcoes == (pdz.NOME_CURTO, pdz.NOME_COMPLETO, pdz.INICIAIS)


def test_nome_sem_a_numeracao_do_tqs_no_lance():
    """EO.5: lances «01-TERREO», «02-SUPERIOR», «03-COBERTURA» → TERREO, SUPERIOR, COBERTURA (entrega real); com as
    iniciais, TER, SUP, COB (e não TER01)."""
    ls, arm = _p26()
    ls = [ar.LanceArmacao(n, la.cota_base, la.cota_topo, la.b, la.h, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))
          for n, la in zip(("01-TERREO", "02-SUPERIOR", "03-COBERTURA"), ls)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.66)
    curto = set(_niveis(pdt.documentos("P26", ls, arm, nivel_base="00-FUNDACAO", cobrimento=0.025)[0]))
    assert {"TERREO", "SUPERIOR", "COBERTURA", "FUNDACAO"} <= curto and not any(t.startswith("0") for t in curto)
    ini = set(_niveis(pdt.documentos("P26", ls, arm, nivel_base="00-FUNDACAO", cobrimento=0.025,
                                     nome_nivel=pdz.INICIAIS)[0]))
    assert {"TER", "SUP", "COB", "FUN"} <= ini


def _niveis(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"
            and o.nivel == pdt.N_INDICACAO]


def _p26():
    ls = [ar.LanceArmacao("Térreo", 0, 1.10, 0.30, 0.14, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
          ar.LanceArmacao("Superior", 1.10, 4.65, 0.30, 0.14, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
          ar.LanceArmacao("Cobertura", 4.65, 8.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    return ls, ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.66)


@pytest.mark.parametrize("modelo", [pdt.MODELO_PRUMADA, pdt.MODELO_LANCE])
def test_pilar_com_iniciais_nos_niveis_e_nome_completo_por_padrao(modelo):
    ls, arm = _p26()
    cheio = [t for d in pdt.documentos("P26", ls, arm, nivel_base="Fundação", cobrimento=0.025, modelo=modelo)
             for t in _niveis(d)]
    curto = [t for d in pdt.documentos("P26", ls, arm, nivel_base="Fundação", cobrimento=0.025, modelo=modelo,
                                       nome_nivel=pdz.INICIAIS) for t in _niveis(d)]
    assert {"Fundação", "Térreo", "Superior", "Cobertura"} <= set(cheio)
    assert {"FUN", "TER", "SUP", "COB"} <= set(curto)
    assert not {"Fundação", "Térreo", "Superior", "Cobertura"} & set(curto)
    assert pdz.NOME_DO_NIVEL.get() == pdz.NOME_CURTO             # o critério não vaza para o próximo detalhe


def test_iniciais_ficam_alinhadas_pela_direita_no_fim_da_marca():
    ls, arm = _p26()
    def pos(doc, texto):
        o = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto)
        return o.anotacao.pontos[0][0] / (doc.escala / 100.0) + o.anotacao.altura_texto / 10 * len(texto)
    a = pdt.documentos("P26", ls, arm, nivel_base="Fundação", cobrimento=0.025)[0]
    b = pdt.documentos("P26", ls, arm, nivel_base="Fundação", cobrimento=0.025, nome_nivel=pdz.INICIAIS)[0]
    assert pos(b, "COB") == pytest.approx(pos(a, "Cobertura"), abs=1e-6)
