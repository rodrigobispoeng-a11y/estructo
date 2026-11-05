"""D.2.1: leitor e modelo das tabelas de conversão de camadas (LAYERST.DAT, PLANEJAMENTO 13.5).

Os arquivos em tests/dados/ são SINTÉTICOS, escritos à mão no mesmo formato
(`NOME,nível_TQS,campo3,cor`), com nomes e valores fictícios. O arquivo real do escritório
nunca entra neste repositório (CLAUDE.md); o teste com os arquivos reais fica no repositório
privado `estructo-baselines`.

Oráculo: o conteúdo de cada arquivo sintético, transcrito abaixo à mão (não tirado do código).
Níveis e cores são INVENTADOS: nenhuma tripla nível,campo3,cor do PLANEJAMENTO 13.5 é reproduzida;
só a estrutura do formato é a mesma.

camadas_formas_sintetico.dat (cp1252, CRLF), 12 linhas:
    1 FX_BORDA,11,0,52
    2 FX_APOIO,23,0,94
    3 FX_TRACEJADO,17,2,33      campo3 = 2 em uma linha (como no arquivo real)
    4 FX_COMPARTILHADO,6,0,27   nível 6 também existe nas armaduras, com outro destino
    5 FX_ROTULO,31,0,141
    6 (vazia)
    7 FX_DEGRAU,40,0,41         7 a 9: três níveis para a mesma camada
    8 FX_DEGRAU,41,0,41
    9 FX_DEGRAU,42,0,41
   10 FX_COTAÇÃO,72,0,206       acentos em cp1252 (bytes C7 C3)
   11 (vazia)
   12 FX_REFERÊNCIA,150,0,187
  → 10 regras, 8 camadas distintas, 2 linhas vazias, nenhum problema.

camadas_armaduras_sintetico.dat (UTF-8 sem BOM, LF), 5 regras:
    AX_BARRA,6,0,61 / AX_POSIÇÃO,19,0,85 / AX_TITULO,27,0,142 / AX_COTA,33,0,236 / AX_HACHURA,44,0,98
"""
from pathlib import Path

import pytest

from estructo.exportacao.camadas_tqs import (
    AVISO, ERRO, RegraCamada, TabelaAusente, TabelaCamadas, TabelasCamadas, TipoDesenho,
    detectar_codificacao, formatar_layerst, gravar_layerst, ler_layerst, ler_layerst_bytes,
)

DADOS = Path(__file__).parent / "dados"
FORMAS = DADOS / "camadas_formas_sintetico.dat"
ARMADURAS = DADOS / "camadas_armaduras_sintetico.dat"
INVALIDO = DADOS / "camadas_invalido_sintetico.dat"
F, A = TipoDesenho.FORMAS, TipoDesenho.ARMADURAS


# ----------------------------------------------------------------- arquivos sintéticos íntegros

def test_arquivo_sintetico_de_formas_tem_o_conteudo_do_oraculo():
    """Protege o próprio dado de teste: codificação cp1252, CRLF e as 12 linhas transcritas."""
    bruto = FORMAS.read_bytes()
    assert b"\r\n" in bruto and b"\n" not in bruto.replace(b"\r\n", b"")
    assert "FX_COTAÇÃO".encode("cp1252") in bruto        # C7 C3, não UTF-8
    assert len(bruto.split(b"\r\n")) == 13               # 12 linhas + vazio após o último CRLF


def test_le_formas_sintetico():
    r = ler_layerst(FORMAS, F)
    assert r.ok and r.problemas == ()
    assert r.codificacao == "cp1252"
    t = r.tabela
    assert t.tipo is F
    assert t.origem == str(FORMAS)
    assert len(t.regras) == 10
    assert t.regras[0] == RegraCamada("FX_BORDA", 11, 0, 52, linha=1)
    assert t.regras[2] == RegraCamada("FX_TRACEJADO", 17, 2, 33, linha=3)
    assert t.regras[-1] == RegraCamada("FX_REFERÊNCIA", 150, 0, 187, linha=12)
    # linhas vazias (6 e 11) só deslocam a numeração
    assert [x.linha for x in t.regras] == [1, 2, 3, 4, 5, 7, 8, 9, 10, 12]
    assert t.camada_do_nivel(72) == "FX_COTAÇÃO"
    assert t.camada_do_nivel(5) is None                  # nível sem regra: sem adivinhar


def test_varios_niveis_para_a_mesma_camada():
    t = ler_layerst(FORMAS, F).tabela
    assert t.niveis_da_camada("FX_DEGRAU") == (40, 41, 42)
    assert t.niveis_da_camada("fx_degrau") == (40, 41, 42)   # CAD não diferencia maiúsculas
    assert t.camadas_cad() == ("FX_BORDA", "FX_APOIO", "FX_TRACEJADO", "FX_COMPARTILHADO",
                               "FX_ROTULO", "FX_DEGRAU", "FX_COTAÇÃO", "FX_REFERÊNCIA")


def test_le_armaduras_sintetico_utf8():
    r = ler_layerst(ARMADURAS, A)
    assert r.ok and r.problemas == ()
    assert r.codificacao == "utf-8"
    assert "confira" in r.nota_codificacao           # a escolha é explicada, não silenciosa
    t = r.tabela
    assert [(x.camada_cad, x.nivel_tqs, x.campo3, x.cor_aci) for x in t.regras] == [
        ("AX_BARRA", 6, 0, 61), ("AX_POSIÇÃO", 19, 0, 85), ("AX_TITULO", 27, 0, 142),
        ("AX_COTA", 33, 0, 236), ("AX_HACHURA", 44, 0, 98)]


def test_tabela_escolhida_pelo_tipo_de_desenho():
    """13.5: o nível 6 tem destinos diferentes em formas e armaduras; não há consulta global."""
    tabs = TabelasCamadas().com(ler_layerst(FORMAS, F).tabela).com(ler_layerst(ARMADURAS, A).tabela)
    assert tabs.camada_cad(F, 6) == "FX_COMPARTILHADO"
    assert tabs.camada_cad(A, 6) == "AX_BARRA"
    with pytest.raises(TypeError):
        tabs.para(6)                                     # esqueceu o tipo: erro, não "tabela global"
    with pytest.raises(TypeError):
        tabs.camada_cad(None, 6)
    assert tabs.sem(A).tem(F) and not tabs.sem(A).tem(A)
    with pytest.raises(TabelaAusente):
        TabelasCamadas().para(A)


def test_tabelas_recusam_tipo_trocado():
    t = ler_layerst(FORMAS, F).tabela
    with pytest.raises(ValueError):
        TabelasCamadas({A: t})


def test_tipo_obrigatorio_na_leitura():
    with pytest.raises(TypeError):
        ler_layerst(FORMAS, "formas")


# ----------------------------------------------------------------- linhas inválidas

def test_linhas_invalidas_viram_problemas_com_numero_da_linha():
    """camadas_invalido_sintetico.dat (cp1252/ASCII, CRLF), linha a linha — oráculo manual:
     1 FX_OK,21,0,57        válida
     2 FX_TRES,22,0         erro: 3 campos
     3 FX_CINCO,23,0,57,1   erro: 5 campos
     4 # comentario         erro: comentário não documentado → 1 campo
     5 FX_ESPACO, 24,0,57   erro: espaço no nível
     6 ,25,0,57             erro: NOME vazio
     7 FX_COR0,26,0,0       erro: cor 0 fora de 1..255
     8 FX_COR256,27,0,256   erro: cor 256
     9 FX_NIVEL0,0,0,57     erro: nível 0 fora de 1..255
    10 FX_NEG,-28,0,57      erro: nível com sinal
    11 FX_DEC,29,0.5,57     erro: campo3 decimal
    12 FX_LETRA,X,0,57      erro: nível não numérico
    13 FX/BARRA,30,0,57     erro: '/' proibido em nome de camada
    14 FX_REPETIDO,21,0,57  erro: nível 21 já está na linha 1
    15 fx_ok,31,0,58        válida, com AVISO: mesma camada que a linha 1 (grafia e cor diferentes)
    16 FX_FIM,32,0,57       válida
    """
    r = ler_layerst(INVALIDO, F)
    assert not r.ok
    assert [x.linha for x in r.tabela.regras] == [1, 15, 16]
    assert [p.linha for p in r.erros] == [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
    assert [p.linha for p in r.avisos] == [15]
    msg = {p.linha: p.mensagem for p in r.problemas}
    assert "encontrados 3" in msg[2] and "encontrados 5" in msg[3] and "encontrados 1" in msg[4]
    assert "espaço" in msg[5] and "nível_TQS" in msg[5]
    assert "vazio" in msg[6]
    assert "cor = 0" in msg[7] and "cor = 256" in msg[8]
    assert "nível_TQS = 0" in msg[9]
    assert "'-28'" in msg[10] and "'0.5'" in msg[11] and "'X'" in msg[12]
    assert "'/'" in msg[13]
    assert "repetido" in msg[14] and "linha 1" in msg[14]
    assert "linha 1" in msg[15] and "cor 57" in msg[15]
    assert {p.linha: p.conteudo for p in r.problemas}[4] == "# comentario"
    assert str(r.problemas[0]).startswith("linha 2 (erro):")


def test_arquivo_ausente_vira_problema(tmp_path):
    r = ler_layerst(tmp_path / "nao_existe.dat", F)
    assert not r.ok and r.tabela.regras == ()
    assert r.erros[0].linha == 0 and "não foi possível ler" in r.erros[0].mensagem


def test_arquivo_vazio_ou_so_com_linhas_vazias():
    for dados in (b"", b"\r\n\r\n", b"  \t\r\n"):
        r = ler_layerst_bytes(dados, F)
        assert not r.ok
        assert [(p.linha, p.mensagem) for p in r.problemas] == [(0, "nenhuma regra válida no arquivo")]


def test_fins_de_linha_lf_cr_crlf_e_sem_fim_na_ultima():
    for sep in (b"\r\n", b"\n", b"\r"):
        r = ler_layerst_bytes(b"A,21,0,57" + sep + b"B,22,0,58", F)
        assert r.ok and [(x.camada_cad, x.linha) for x in r.tabela.regras] == [("A", 1), ("B", 2)]


def test_espaco_no_fim_da_linha_e_recusado():
    """D-13 (2): não documentado → recusa, com mensagem (não corta em silêncio)."""
    r = ler_layerst_bytes(b"A,21,0,57 \r\n", F)
    assert [p.linha for p in r.erros] == [1, 0] and "cor" in r.erros[0].mensagem


def test_mesma_regra_repetida_tambem_e_recusada():
    r = ler_layerst_bytes(b"A,21,0,57\nA,21,0,57\n", F)
    assert len(r.tabela.regras) == 1
    assert r.erros[0].linha == 2 and "regra idêntica" in r.erros[0].mensagem


def test_tabela_montada_a_mao_recusa_nivel_repetido():
    with pytest.raises(ValueError):
        TabelaCamadas(F, (RegraCamada("A", 21, 0, 57), RegraCamada("B", 21, 0, 58)))


# ----------------------------------------------------------------- codificação

def test_detectar_codificacao():
    assert detectar_codificacao(b"A,21,0,57\r\n")[0] == "ascii"
    assert detectar_codificacao("Ç,21,0,57".encode("utf-8"))[0] == "utf-8"
    assert detectar_codificacao("Ç,21,0,57".encode("cp1252"))[0] == "cp1252"
    assert detectar_codificacao(b"\xef\xbb\xbf" + "Ç,21,0,57".encode("utf-8"))[0] == "utf-8-sig"
    # recusados, com motivo
    for dados in ("A,21,0,57".encode("utf-16"), b"A\x00,21,0,57", b"A\x81,21,0,57",
                  b"\xef\xbb\xbf" + "Ç".encode("cp1252")):
        cod, nota = detectar_codificacao(dados)
        assert cod is None and nota


def test_bom_utf8_nao_entra_no_nome():
    r = ler_layerst_bytes(b"\xef\xbb\xbf" + "AÇ,21,0,57".encode("utf-8"), A)
    assert r.ok and r.codificacao == "utf-8-sig" and r.tabela.regras[0].camada_cad == "AÇ"


def test_codificacao_indecifravel_vira_problema_de_arquivo():
    r = ler_layerst_bytes(b"A\x81,21,0,57\r\n", F)          # 0x81 não existe em cp1252
    assert not r.ok and r.problemas[0].linha == 0 and "cp1252" in r.problemas[0].mensagem
    assert r.codificacao == ""


def test_codificacao_informada_pelo_usuario():
    dados = "AÇ,21,0,57".encode("cp1252")
    r = ler_layerst_bytes(dados, F, codificacao="cp1252")
    assert r.ok and r.tabela.regras[0].camada_cad == "AÇ" and "informada" in r.nota_codificacao
    r = ler_layerst_bytes(dados, F, codificacao="utf-8")   # forçada errada: problema, não exceção
    assert not r.ok and r.problemas[0].linha == 0
    r = ler_layerst_bytes(dados, F, codificacao="nao-existe")
    assert not r.ok


# ----------------------------------------------------------------- gravação (ida e volta)

def test_ida_e_volta_formas_cp1252(tmp_path):
    original = ler_layerst(FORMAS, F).tabela
    destino = tmp_path / "saida.dat"
    gravar_layerst(original, destino)
    bruto = destino.read_bytes()
    assert bruto.endswith(b"\r\n") and "FX_COTAÇÃO".encode("cp1252") in bruto
    # linhas vazias não são preservadas: o arquivo gravado tem só as 10 regras
    assert bruto == ("FX_BORDA,11,0,52\r\nFX_APOIO,23,0,94\r\nFX_TRACEJADO,17,2,33\r\n"
                     "FX_COMPARTILHADO,6,0,27\r\nFX_ROTULO,31,0,141\r\nFX_DEGRAU,40,0,41\r\n"
                     "FX_DEGRAU,41,0,41\r\nFX_DEGRAU,42,0,41\r\nFX_COTAÇÃO,72,0,206\r\n"
                     "FX_REFERÊNCIA,150,0,187\r\n").encode("cp1252")
    relida = ler_layerst(destino, F)
    assert relida.ok and relida.codificacao == "cp1252"
    sem_linha = lambda t: [(x.camada_cad, x.nivel_tqs, x.campo3, x.cor_aci) for x in t.regras]
    assert sem_linha(relida.tabela) == sem_linha(original)


def test_ida_e_volta_utf8_lf(tmp_path):
    original = ler_layerst(ARMADURAS, A).tabela
    destino = tmp_path / "saida.dat"
    gravar_layerst(original, destino, codificacao="utf-8", fim_de_linha="\n")
    assert destino.read_bytes() == ARMADURAS.read_bytes()


def test_gravar_nao_troca_caractere_em_silencio(tmp_path):
    t = TabelaCamadas(F, (RegraCamada("A€Ω", 21, 0, 57),))   # Ω não existe em cp1252
    with pytest.raises(ValueError):
        gravar_layerst(t, tmp_path / "x.dat")
    assert not (tmp_path / "x.dat").exists()
    with pytest.raises(ValueError):
        formatar_layerst(t, fim_de_linha="\t")


# ----------------------------------------------------------------- números enormes (revisão)

@pytest.mark.parametrize("linha, campo", [
    ("A," + "9" * 5000 + ",0,57", "nível_TQS"),   # acima do limite de 4300 dígitos do int()
    ("A,21," + "9" * 5000 + ",57", "campo3"),
    ("A,21,0," + "9" * 5000, "cor"),
    ("A,21,0,0000000057", "cor"),                  # 10 dígitos: acima de MAX_DIGITOS = 9
])
def test_numero_com_digitos_demais_vira_problema(linha, campo):
    r = ler_layerst_bytes(("B,22,0,58\r\n" + linha + "\r\n").encode("ascii"), F)
    assert [x.camada_cad for x in r.tabela.regras] == ["B"]
    assert [p.linha for p in r.erros] == [2]
    msg = r.erros[0].mensagem
    assert msg.startswith(campo) and "dígitos" in msg and len(msg) < 120   # mensagem curta


def test_nove_digitos_ainda_e_lido():
    r = ler_layerst_bytes(b"A,21,000000002,57\r\n", F)
    assert r.ok and r.tabela.regras[0].campo3 == 2
