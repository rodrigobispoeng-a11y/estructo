"""VI.11z35 (D-2321, 19/12/2026): o espaçamento mínimo dos estribos do CAD/Vigas (eepmin) lido do PRJ-0001.INS da raiz.

PRJ-0001.INS inventado no formato levantado no notebook (23 pastas do TQS V25, cp1252, CRLF): linha 1 «Identificação
do Projetista», linha 14 «eepmax eepmin ...», linha 16 a contagem da tabela de espaçamentos padronizados (inteiro).
Nenhum arquivo do TQS no repositório. Oráculos à mão: 10.0 cm → 0,10 m; 8. cm → 0,08 m.
"""
from estructo.tqs.criterios_pasta import ler_criterios_modelo

CHAVE = "vigas_d_estribo_s_minimo"


def _ins(l14: str, l16: str = "    9") -> str:
    linhas = ["Identifica\xe7\xe3o do Projetista             "] + [f" linha {k}" for k in range(2, 14)]
    linhas += [l14, " 12.0 18.0  0.0 40.0", l16, "10.0012.0015.0018.0020.0022.0025.0028.0030.00", "  500    2"]
    return "\r\n".join(linhas) + "\r\n"


def _grava(raiz, texto):
    (raiz / "PRJ-0001.INS").write_bytes(texto.encode("cp1252"))


def test_eepmin_10_dos_criterios_limpos(tmp_path):
    _grava(tmp_path, _ins("   30 10.0   10         0   15 15.1   30 30.1   50 50.1  999 2 2 4 6"))
    r = ler_criterios_modelo(tmp_path)
    assert r.valores[CHAVE] == (0.10, "PRJ-0001.INS")


def test_eepmin_8_do_escritorio(tmp_path):
    _grava(tmp_path, _ins("  30.   8.   10         0   15 15.1   30 30.1   50 50.1  999 2 2 4 6", "   10"))
    v, origem = ler_criterios_modelo(tmp_path).valores[CHAVE]
    assert abs(v - 0.08) < 1e-12 and origem == "PRJ-0001.INS"


def test_posicao_inesperada_fica_o_padrao_com_aviso(tmp_path):
    _grava(tmp_path, _ins("   30 10.0   10", "  12.0 18.0"))
    r = ler_criterios_modelo(tmp_path)
    assert CHAVE not in r.valores
    assert any("PRJ-0001.INS" in a and "posição esperada" in a for a in r.avisos)


def test_minimo_maior_que_o_maximo_fica_o_padrao(tmp_path):
    _grava(tmp_path, _ins("   10 30.0   10"))
    r = ler_criterios_modelo(tmp_path)
    assert CHAVE not in r.valores and r.avisos


def test_sem_ins_nao_le_nada(tmp_path):
    assert CHAVE not in ler_criterios_modelo(tmp_path).valores


def test_o_mesmo_minimo_no_detalhamento_d2364(tmp_path):
    """VI.11z38 (D-2364): o eepmin também vai ao espaçamento mínimo do detalhamento (`vigas_estribo_s_minimo`)."""
    _grava(tmp_path, _ins("  30.   8.   10         0   15 15.1   30 30.1   50 50.1  999 2 2 4 6", "   10"))
    v, origem = ler_criterios_modelo(tmp_path).valores["vigas_estribo_s_minimo"]
    assert abs(v - 0.08) < 1e-12 and origem == "PRJ-0001.INS"


def test_posicao_inesperada_nao_mexe_no_detalhamento(tmp_path):
    _grava(tmp_path, _ins("   30 10.0   10", "  12.0 18.0"))
    assert "vigas_estribo_s_minimo" not in ler_criterios_modelo(tmp_path).valores
