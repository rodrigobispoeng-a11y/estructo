"""VI.2b (ADR-0016): o modelo estrutural (IV/VI) lido da listagem do pórtico do TQS (ESPACIAL/PORFOR.LST).

Texto sintético no formato da listagem (latin-1, bloco «Modelo das lajes» seguido do sublinhado e da descrição), como na
OBRA-10 (TQS V22): «Modelo com vigas, pilares e lajes discretizados» = Modelo VI.
"""
from estructo.tqs.edificio_pasta import ler_modelo_porfor

VI = ("Transferência de esforços para pilares definida .        Sim\r\n\r\nModelo das lajes\r\n================\r\n"
      "Modelo com vigas, pilares e lajes discretizados\r\n\r\n\r\nCasos de carregamento vertical\r\n")


def test_lajes_discretizadas_e_modelo_vi():
    assert ler_modelo_porfor(VI.encode("latin-1")) == "VI"


def test_outro_texto_do_bloco_e_modelo_iv():
    texto = VI.replace("Modelo com vigas, pilares e lajes discretizados", "Modelo com vigas e pilares")
    assert ler_modelo_porfor(texto.encode("latin-1")) == "IV"


def test_sem_o_bloco_nao_diz_nada():
    assert ler_modelo_porfor("Modelo de cálculo\r\n=================\r\n") is None
