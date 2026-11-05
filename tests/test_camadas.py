"""D.2: importação do LAYERST.DAT (tabelas de conversão de camadas por tipo de desenho).

Arquivos sintéticos no mesmo formato dos reais (os reais ficam fora do repositório): CRLF, linhas
vazias no fim (como o de formas) e última linha sem quebra (como o de armaduras).
"""
import pytest

from estructo.desenho import camadas as cm

FORMAS = "VIGAS,1,0,7\r\nPILARES,3,0,13\r\nPILHACH,6,0,2\r\nSECVIGA2,18,2,40\r\nDESNIVEL,60,0,5\r\nDESNIVEL,61,0,5\r\nDESNIVEL,62,0,5\r\n\r\n\r\n"
ARMADURAS = "FERRO,6,0,160\r\nTEXTARM,2,0,50\r\nHACHURA,14,0,9"


def test_le_formas_com_linhas_vazias_e_destino_com_varios_niveis():
    t = cm.ler_texto(FORMAS, "formas")
    assert len(t.regras) == 7
    assert t.camada(1) == "VIGAS" and t.cor(3) == 13
    assert t.por_destino()["DESNIVEL"] == [60, 61, 62]
    secviga = next(r for r in t.regras if r.nome == "SECVIGA2")
    assert (secviga.campo3, secviga.linha) == (2, 4)
    assert t.camada(999) is None


def test_le_armaduras_sem_quebra_no_fim():
    t = cm.ler_texto(ARMADURAS, "armaduras")
    assert [(r.nome, r.nivel, r.cor) for r in t.regras] == [("FERRO", 6, 160), ("TEXTARM", 2, 50), ("HACHURA", 14, 9)]


def test_tabela_escolhida_pelo_tipo_de_desenho():
    # o nível 6 é PILHACH nas formas e FERRO nas armaduras: nunca conversão global
    tabelas = {"formas": cm.ler_texto(FORMAS, "formas"), "armaduras": cm.ler_texto(ARMADURAS, "armaduras")}
    assert cm.converter(tabelas, "formas", 6) == "PILHACH"
    assert cm.converter(tabelas, "armaduras", 6) == "FERRO"
    assert cm.converter({}, "armaduras", 6) is None
    with pytest.raises(ValueError):
        cm.converter(tabelas, "geral", 6)


@pytest.mark.parametrize("texto,mensagem", [
    ("VIGAS,1,0\r\n", "linha 1: esperado"),
    ("VIGAS,1,0,7\r\nPILARES,x,0,13\r\n", "linha 2: nível, campo3 e cor devem ser inteiros"),
    ("VIGAS,1,0,300\r\n", "fora do ACI"),
    ("VIGAS,1,0,0\r\n", "fora do ACI"),
    ("VIGAS,1,0,7\r\nOUTRA,1,0,8\r\n", "nível 1 já definido na linha 1"),
    ("VI GAS,1,0,7\r\n", "nome de camada inválido"),
    ("\r\n\r\n", "sem regras"),
])
def test_arquivo_fora_do_formato(texto, mensagem):
    with pytest.raises(cm.ArquivoCamadasInvalido, match=mensagem):
        cm.ler_texto(texto, "formas")


def test_ida_e_volta_pelo_texto_e_arquivo(tmp_path):
    t = cm.ler_texto(FORMAS, "formas")
    caminho = tmp_path / "LAYERST.DAT"
    caminho.write_bytes(t.para_texto().encode("cp1252"))
    lida = cm.ler_arquivo(caminho, "formas")
    assert [(r.nome, r.nivel, r.campo3, r.cor) for r in lida.regras] == [(r.nome, r.nivel, r.campo3, r.cor) for r in t.regras]
    assert lida.origem == str(caminho)


def test_tipo_desconhecido():
    with pytest.raises(ValueError):
        cm.ler_texto(FORMAS, "elevacao")
