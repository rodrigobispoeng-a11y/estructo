"""E.5: esquema do manifesto de caso de validação TQS (estructo/validacao/manifesto.py).

Todos os manifestos daqui são FICTÍCIOS: nomes de build, módulos, parâmetros e arquivos inventados
para o teste, hashes de bytes inventados. Nenhum dado, listagem, parâmetro ou valor real do TQS
entra neste repositório (CLAUDE.md). Nenhuma tolerância numérica: só referências (E.7).
"""
import dataclasses
import hashlib
import json

import pytest

from estructo.modelo import PERFIS_NORMA, PERFIL_NORMA_2014
from estructo.validacao import manifesto as mf
from estructo.validacao.manifesto import (
    ArquivoBaseline, GrandezaComparada, Limitacao, ManifestoCaso, ManifestoInvalido, ParametroTQS, Registro,
)

PERFIL_2026 = PERFIS_NORMA[0]


def _h(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _rascunho(**mudancas) -> ManifestoCaso:
    m = ManifestoCaso(
        id_caso="CT-01", revisao=1, titulo="Caso fictício de teste (barra isolada)",
        versao_tqs="V22", build_tqs="", modulos_tqs=(), papel="principal", norma_tqs="NBR 6118:2014",
        perfil_norma_estructo=PERFIL_NORMA_2014, modelo="outro",
        modelo_descricao="Pórtico fictício de uma barra", compatibilizacao="compatibilizado",
        criterios=(ParametroTQS("CRITERIO_FICTICIO_A", "texto-ficticio", "tela fictícia", "gama_c"),),
        parametros_calibracao=(ParametroTQS("CALIBRACAO_FICTICIA_B", "texto-ficticio", "tela fictícia"),),
        arquivos=(), revisao_repositorio=None,
        grandezas=(GrandezaComparada("reacao-z-no1", "Reação vertical no nó 1 (fictícia)", "VAL-03", "forca", "tf"),),
        limitacoes=(), estado="rascunho", roteiro="docs/validacao/casos/CT-01.md")
    return dataclasses.replace(m, **mudancas)


ARQUIVOS = (
    ArquivoBaseline("listagem", "casos/CT-01/r01/tqs/LISTAGEM-FICTICIA.LST", _h("ficticio-1"), "listagem"),
    ArquivoBaseline("extracao", "casos/CT-01/r01/extracao/valores.json", _h("ficticio-2"), "extração"),
    ArquivoBaseline("tela", "casos/CT-01/r01/capturas/tela.png", _h("ficticio-3"), "captura"),
)
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def _executado(**mudancas) -> ManifestoCaso:
    m = _rascunho(build_tqs="FICTICIO-0000", modulos_tqs=("MODULO-FICTICIO",), arquivos=ARQUIVOS,
                  revisao_repositorio=COMMIT,
                  grandezas=(GrandezaComparada("reacao-z-no1", "Reação vertical no nó 1 (fictícia)", "VAL-03",
                                               "forca", "tf", fonte="extracao", local="nó 1", combinacao="caso 1"),),
                  estado="executado", executado=Registro("Eng. Fictício", "2026-11-01"))
    return dataclasses.replace(m, **mudancas)


def _aceito(**mudancas) -> ManifestoCaso:
    m = _executado()
    m = dataclasses.replace(
        m, grandezas=tuple(dataclasses.replace(g, tolerancia_ref="TOL-REACOES-GLOBAIS") for g in m.grandezas),
        estado="aceito", conferido=Registro("Eng. Fictício", "2026-11-02"),
        aceito=Registro("Eng. Fictício", "2026-11-03"))
    return dataclasses.replace(m, **mudancas)


def _caminhos(erros):
    return [e.caminho for e in erros]


def _erro_de(texto: str) -> ManifestoInvalido:
    with pytest.raises(ManifestoInvalido) as exc:
        mf.de_json(texto)
    return exc.value


def _json(m: ManifestoCaso) -> dict:
    return json.loads(mf.para_json(m))


# ---------------------------------------------------------------- válidos e ida e volta

@pytest.mark.parametrize("fabrica", [_rascunho, _executado, _aceito])
def test_manifestos_ficticios_validos(fabrica):
    assert mf.validar(fabrica()) == []


@pytest.mark.parametrize("fabrica", [_rascunho, _executado, _aceito])
def test_ida_e_volta_json(fabrica):
    m = fabrica()
    texto = mf.para_json(m)
    assert mf.de_json(texto) == m
    assert texto.endswith("\n") and "\r" not in texto
    d = json.loads(texto)
    assert (d["formato"], d["versao_formato"]) == ("estructo-manifesto-caso", 1)
    assert list(d) == ["formato", "versao_formato", "caso"]


def test_gravar_e_ler(tmp_path):
    m = _aceito()
    pasta = tmp_path / "casos"
    pasta.mkdir()
    destino = pasta / mf.nome_arquivo(m)
    mf.gravar(m, destino)
    assert destino.name == "CT-01-r01.manifesto.json"
    assert mf.ler(destino) == m
    assert [p.name for p in pasta.iterdir()] == [destino.name]   # sem temporário sobrando


def test_ler_aceita_bom_do_powershell_5(tmp_path):
    destino = tmp_path / "m.json"
    destino.write_bytes(b"\xef\xbb\xbf" + mf.para_json(_rascunho()).encode("utf-8"))
    assert mf.ler(destino) == _rascunho()


def test_ler_recusa_arquivo_que_nao_e_utf8(tmp_path):
    destino = tmp_path / "m.json"
    destino.write_bytes(mf.para_json(_rascunho()).encode("cp1252"))   # "fictício" vira byte não UTF-8
    with pytest.raises(ManifestoInvalido, match="UTF-8"):
        mf.ler(destino)


def test_gravar_recusa_manifesto_invalido_e_nao_cria_arquivo(tmp_path):
    pasta = tmp_path / "casos"
    pasta.mkdir()
    with pytest.raises(ManifestoInvalido):
        mf.gravar(_rascunho(titulo=""), pasta / "m.json")
    assert list(pasta.iterdir()) == []


# ---------------------------------------------------------------- JSON estrito

def test_campo_desconhecido_com_caminho():
    d = _json(_executado())
    d["caso"]["grandezas"][0]["valor_tqs"] = 12.3
    erro = _erro_de(json.dumps(d))
    assert _caminhos(erro.erros) == ["caso.grandezas[0].valor_tqs"]
    assert "desconhecido" in erro.erros[0].mensagem


def test_campo_ausente_e_tipos_errados_saem_juntos():
    d = _json(_executado())
    del d["caso"]["titulo"]
    d["caso"]["revisao"] = True                       # bool não vale como inteiro
    d["caso"]["limitacoes"] = [{"descricao": "x", "afeta_conclusao": 0}]
    d["caso"]["arquivos"][1]["sha256"] = 5
    erro = _erro_de(json.dumps(d))
    assert set(_caminhos(erro.erros)) == {"caso.titulo", "caso.revisao", "caso.limitacoes[0].afeta_conclusao",
                                          "caso.arquivos[1].sha256"}
    assert "caso.titulo: campo ausente" in str(erro)


def test_opcional_e_null_mas_nao_ausente():
    d = _json(_rascunho())
    del d["caso"]["executado"]
    assert _caminhos(_erro_de(json.dumps(d)).erros) == ["caso.executado"]


def test_erros_de_conteudo_saem_todos_com_caminho():
    d = _json(_executado())
    d["caso"]["versao_tqs"] = "V24"
    d["caso"]["grandezas"][0]["unidade"] = "tf·m"
    d["caso"]["arquivos"][0]["caminho"] = "C:/Users/fulano/listagem.lst"
    erro = _erro_de(json.dumps(d))
    assert set(_caminhos(erro.erros)) == {"caso.versao_tqs", "caso.grandezas[0].unidade", "caso.arquivos[0].caminho"}


@pytest.mark.parametrize("mexer,caminho", [
    (lambda d: d.update(formato="outro-formato"), "formato"),
    (lambda d: d.update(versao_formato=2), "versao_formato"),
    (lambda d: d.update(extra=1), "extra"),
    (lambda d: d.pop("caso"), "caso"),
])
def test_cabecalho_do_formato(mexer, caminho):
    d = _json(_rascunho())
    mexer(d)
    assert caminho in _caminhos(_erro_de(json.dumps(d)).erros)


@pytest.mark.parametrize("texto", ["[]", "1", '"x"', "null"])
def test_raiz_precisa_ser_objeto(texto):
    assert _caminhos(_erro_de(texto).erros) == ["$"]


def test_chave_repetida_e_nan_e_json_quebrado():
    assert "repetida" in str(_erro_de('{"formato": "a", "formato": "b"}'))
    texto = mf.para_json(_rascunho()).replace('"revisao": 1', '"revisao": NaN')
    assert "NaN" in str(_erro_de(texto))
    assert "linha 1" in str(_erro_de('{"formato": '))


# ---------------------------------------------------------------- regras de conteúdo

@pytest.mark.parametrize("id_caso,ok", [
    ("CT-01", True), ("CT-17b", True), ("CT-24", True), ("CT-C1", True), ("CT-C12", True),
    ("CT-1", False), ("ct-01", False), ("CT-001", False), ("CT-C", False), ("CT-01 ", False), ("VAL-01", False),
])
def test_id_do_caso(id_caso, ok):
    assert ("caso.id_caso" not in _caminhos(mf.validar(_rascunho(id_caso=id_caso)))) is ok


@pytest.mark.parametrize("versao,papel,ok", [
    ("V22", "principal", True), ("V22", "complementar", True),
    ("V23", "complementar", True), ("V23", "principal", False),    # PLANEJAMENTO D-06: V23 estudante só complementar
    ("V25", "complementar", True), ("V25", "principal", False),    # P13 em aberto (D-15)
    ("V24", "principal", False),
])
def test_versao_e_papel(versao, papel, ok):
    erros = _caminhos(mf.validar(_rascunho(versao_tqs=versao, papel=papel)))
    assert (not {"caso.papel", "caso.versao_tqs"} & set(erros)) is ok


def test_norma_do_tqs_e_2014():
    assert _caminhos(mf.validar(_rascunho(norma_tqs="NBR 6118:2026"))) == ["caso.norma_tqs"]


@pytest.mark.parametrize("nivel,ok", [("VAL-01", True), ("VAL-02", True), ("VAL-03", True),
                                      ("VAL-00", False), ("VAL-04", False), ("VAL-05", False), ("VAL-06", False)])
def test_perfil_2026_so_compara_niveis_independentes_da_edicao(nivel, ok):
    g = dataclasses.replace(_rascunho().grandezas[0], nivel=nivel)
    m = _rascunho(perfil_norma_estructo=PERFIL_2026, grandezas=(g,))
    assert (mf.validar(m) == []) is ok
    assert mf.validar(_rascunho(grandezas=(g,))) == []      # no perfil 2014 todos os níveis valem


def test_perfil_desconhecido():
    assert _caminhos(mf.validar(_rascunho(perfil_norma_estructo="NBR 6118:2003"))) == ["caso.perfil_norma_estructo"]


def test_modelo_outro_exige_descricao_e_iv_vi_nao():
    assert _caminhos(mf.validar(_rascunho(modelo_descricao=""))) == ["caso.modelo_descricao"]
    assert mf.validar(_rascunho(modelo="IV", modelo_descricao="")) == []
    assert mf.validar(_rascunho(modelo="VI", modelo_descricao="")) == []
    assert _caminhos(mf.validar(_rascunho(modelo="V"))) == ["caso.modelo"]


def test_compatibilizacao():
    assert mf.validar(_rascunho(compatibilizacao="comparação de idealizações")) == []
    assert _caminhos(mf.validar(_rascunho(compatibilizacao="parcial"))) == ["caso.compatibilizacao"]


def test_parametros_obrigatorios_e_sem_repeticao():
    p = ParametroTQS("CRITERIO_FICTICIO_A", "", " tela", "")
    erros = _caminhos(mf.validar(_rascunho(criterios=(p, p))))
    assert erros.count("caso.criterios[0].valor") == 1
    assert "caso.criterios[0].local" in erros            # espaço no início
    assert "caso.criterios[1].nome_tqs" in erros         # repetido


@pytest.mark.parametrize("grandeza,unidade,ok", [
    ("forca", "tf", True), ("forca", "kN", True), ("momento", "tf·m", True), ("comprimento", "cm", True),
    ("forca", "tf·m", False), ("momento", "tf", False), ("forca", "TF", False), ("tensao", "MPa", False),
])
def test_unidade_compativel_com_a_grandeza(grandeza, unidade, ok):
    g = dataclasses.replace(_rascunho().grandezas[0], grandeza=grandeza, unidade=unidade)
    assert (mf.validar(_rascunho(grandezas=(g,))) == []) is ok


@pytest.mark.parametrize("caminho,ok", [
    ("casos/CT-01/r01/tqs/LISTAGEM.LST", True), ("a.txt", True), ("casos/CT-C1/r02/extracao/v.json", True),
    ("", False), ("/casos/a.lst", False), ("C:/a.lst", False), ("casos\\a.lst", False), ("casos/../a.lst", False),
    ("casos//a.lst", False), ("./a.lst", False), ("casos/a.lst/", False), ("casos/a?.lst", False),
    ("casos/a. ", False), ("casos/a.", False),
])
def test_caminho_relativo_no_repositorio_privado(caminho, ok):
    assert (mf.validar_caminho_relativo(caminho) is None) is ok


def test_arquivos_ids_caminhos_hash_e_tipo():
    a = ARQUIVOS[0]
    ruins = (a, dataclasses.replace(a, caminho=a.caminho.lower()),
             dataclasses.replace(a, id="Outro", sha256=a.sha256.upper(), tipo="planilha"))
    erros = _caminhos(mf.validar(_rascunho(arquivos=ruins)))
    assert set(erros) == {"caso.arquivos[1].id", "caso.arquivos[1].caminho", "caso.arquivos[2].id",
                          "caso.arquivos[2].caminho", "caso.arquivos[2].sha256", "caso.arquivos[2].tipo"}


def test_fonte_precisa_existir_e_ser_fonte_de_valores():
    g = _executado().grandezas[0]
    assert _caminhos(mf.validar(_executado(grandezas=(dataclasses.replace(g, fonte="nao-existe"),)))) \
        == ["caso.grandezas[0].fonte"]
    assert _caminhos(mf.validar(_executado(grandezas=(dataclasses.replace(g, fonte="tela"),)))) \
        == ["caso.grandezas[0].fonte"]        # captura apoia inspeção, não é fonte de valores (19.1)
    assert mf.validar(_executado(grandezas=(dataclasses.replace(g, fonte="listagem"),))) == []


@pytest.mark.parametrize("ref,ok", [("TOL-REACOES-GLOBAIS", True), ("TOL-A1", True),
                                    ("tol-reacoes", False), ("TOL-", False), ("0.01", False), ("TOL-A--B", False)])
def test_formato_da_referencia_de_tolerancia(ref, ok):
    g = dataclasses.replace(_rascunho().grandezas[0], tolerancia_ref=ref)
    assert (mf.validar(_rascunho(grandezas=(g,))) == []) is ok


def test_commit_completo():
    assert _caminhos(mf.validar(_executado(revisao_repositorio="0123abc"))) == ["caso.revisao_repositorio"]
    assert mf.validar(_executado(revisao_repositorio="a" * 64)) == []


def test_texto_longo_recusado():
    erros = mf.validar(_rascunho(observacoes="x" * (mf.TEXTO_MAX + 1)))
    assert _caminhos(erros) == ["caso.observacoes"]
    assert mf.validar(_rascunho(observacoes="x" * mf.TEXTO_MAX)) == []


def test_esquema_nao_tem_campo_numerico_para_valor_nem_tolerancia():
    """O manifesto não guarda valores de baseline nem tolerâncias: nenhum campo float no esquema."""
    for classe in (ManifestoCaso, ParametroTQS, ArquivoBaseline, GrandezaComparada, Limitacao, Registro):
        for f in dataclasses.fields(classe):
            assert "float" not in str(f.type), (classe.__name__, f.name)


# ---------------------------------------------------------------- estados

def test_rascunho_nao_tem_registros_de_estados_seguintes():
    erros = _caminhos(mf.validar(_rascunho(conferido=Registro("X", "2026-11-02"))))
    assert erros == ["caso.conferido"]


def test_executado_exige_build_modulos_arquivos_commit_grandezas_e_fonte():
    m = _rascunho(estado="executado", executado=Registro("X", "2026-11-01"))
    assert set(_caminhos(mf.validar(m))) == {"caso.build_tqs", "caso.modulos_tqs", "caso.arquivos",
                                             "caso.revisao_repositorio", "caso.grandezas[0].fonte"}
    assert "caso.grandezas" in _caminhos(mf.validar(_executado(grandezas=())))


def test_registros_obrigatorios_e_datas():
    assert _caminhos(mf.validar(_executado(executado=None))) == ["caso.executado"]
    assert _caminhos(mf.validar(_executado(executado=Registro("", "2026-11-01")))) == ["caso.executado.por"]
    assert _caminhos(mf.validar(_executado(executado=Registro("X", "01/11/2026")))) == ["caso.executado.em"]
    assert _caminhos(mf.validar(_executado(executado=Registro("X", "2026-02-30")))) == ["caso.executado.em"]
    m = _aceito(conferido=Registro("X", "2026-10-30"))           # conferido antes de executado
    assert _caminhos(mf.validar(m)) == ["caso.conferido.em"]


def test_aceito_exige_tolerancia_referenciada():
    m = _aceito()
    m = dataclasses.replace(m, grandezas=(dataclasses.replace(m.grandezas[0], tolerancia_ref=None),))
    assert _caminhos(mf.validar(m)) == ["caso.grandezas[0].tolerancia_ref"]


def test_limitacao_que_afeta_conclusao_impede_aceite():
    lim = (Limitacao("Parâmetro fictício indisponível na versão", True),)
    assert mf.validar(_executado(limitacoes=lim)) == []
    assert _caminhos(mf.validar(_aceito(limitacoes=lim))) == ["caso.limitacoes[0]"]
    assert mf.validar(_aceito(limitacoes=(Limitacao("Diferença fictícia sem efeito", False),))) == []


def test_estado_desconhecido():
    assert _caminhos(mf.validar(_rascunho(estado="aprovado"))) == ["caso.estado"]


def test_avancar_um_passo_por_vez():
    m = _executado(estado="rascunho", executado=None)
    m = mf.avancar(m, "executado", "Eng. Fictício", "2026-11-01")
    m = mf.avancar(m, "conferido", "Eng. Fictício", "2026-11-02")
    m = dataclasses.replace(m, grandezas=tuple(dataclasses.replace(g, tolerancia_ref="TOL-X") for g in m.grandezas))
    m = mf.avancar(m, "aceito", "Eng. Fictício", "2026-11-03")
    assert m.estado == "aceito" and m.aceito == Registro("Eng. Fictício", "2026-11-03")
    with pytest.raises(ManifestoInvalido, match="estado seguinte"):
        mf.avancar(m, "conferido", "X", "2026-11-04")                 # voltar não existe
    with pytest.raises(ManifestoInvalido, match="estado seguinte"):
        mf.avancar(_rascunho(), "conferido", "X", "2026-11-04")       # pular não existe


def test_avancar_valida_o_resultado():
    with pytest.raises(ManifestoInvalido) as exc:
        mf.avancar(_rascunho(), "executado", "X", "2026-11-01")      # sem build, arquivos, commit
    assert "caso.build_tqs" in _caminhos(exc.value.erros)


def test_nova_revisao_volta_a_rascunho():
    m = mf.nova_revisao(_aceito())
    assert (m.revisao, m.estado, m.executado, m.conferido, m.aceito, m.revisao_repositorio) \
        == (2, "rascunho", None, None, None, None)
    assert mf.validar(m) == []
    assert mf.nome_arquivo(m) == "CT-01-r02.manifesto.json"


# ---------------------------------------------------------------- paridade declarada

def test_paridade_declarada_so_no_caso_completo():
    assert mf.paridade_declarada(_aceito())
    assert mf.motivos_sem_paridade(_aceito()) == []


@pytest.mark.parametrize("m,trecho", [
    (_executado(), "estado"),
    (_aceito(versao_tqs="V23", papel="complementar"), "complementar"),
    (_aceito(papel="complementar"), "complementar"),
    (_aceito(compatibilizacao="comparação de idealizações"), "idealizações"),
    (_aceito(titulo=""), "titulo"),
])
def test_sem_paridade(m, trecho):
    motivos = mf.motivos_sem_paridade(m)
    assert not mf.paridade_declarada(m)
    assert any(trecho in x for x in motivos), motivos


# ---------------------------------------------------------------- conferência dos arquivos

def test_sha256_oraculo_fips_180_2():
    """Oráculo: FIPS 180-2, apêndice B.1 (mensagem "abc")."""
    assert hashlib.sha256(b"abc").hexdigest() == \
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_verificar_arquivos_num_clone_ficticio(tmp_path):
    raiz = tmp_path / "estructo-baselines"
    conteudos = {}
    for k, a in enumerate(ARQUIVOS):
        alvo = raiz / a.caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        conteudos[a.id] = f"conteudo ficticio {k}\r\n".encode()
        alvo.write_bytes(conteudos[a.id])
    assert mf.sha256_arquivo(raiz / ARQUIVOS[0].caminho) == \
        hashlib.sha256(conteudos["listagem"]).hexdigest()
    arquivos = tuple(dataclasses.replace(a, sha256=hashlib.sha256(conteudos[a.id]).hexdigest()) for a in ARQUIVOS)
    m = _aceito(arquivos=arquivos)
    assert mf.verificar_arquivos(m, raiz) == []

    # CRLF -> LF (como faria um git com autocrlf) muda o hash: o protocolo exige "* -text".
    (raiz / ARQUIVOS[0].caminho).write_bytes(conteudos["listagem"].replace(b"\r\n", b"\n"))
    (raiz / ARQUIVOS[1].caminho).unlink()
    assert _caminhos(mf.verificar_arquivos(m, raiz)) == ["caso.arquivos[0].sha256", "caso.arquivos[1].caminho"]


def test_main(tmp_path, capsys):
    destino = tmp_path / "CT-01-r01.manifesto.json"
    mf.gravar(_aceito(), destino)
    assert mf.main([str(destino)]) == 0
    assert "paridade declarada" in capsys.readouterr().out
    assert mf.main([str(destino), "--baselines", str(tmp_path)]) == 1      # arquivos não existem
    destino.write_text("{}", encoding="utf-8")
    assert mf.main([str(destino)]) == 1
    assert mf.main([]) == 2
