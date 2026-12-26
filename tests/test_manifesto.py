"""E.5: esquema do manifesto de caso de validação contra o TQS, com manifestos fictícios.

Nada aqui vem do TQS: os casos, arquivos e hashes são inventados para exercitar as regras do
PLANEJAMENTO 19.1, 19.1A e 19.2. Oráculo do SHA-256: o exemplo "abc" da FIPS 180-4 (NIST),
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad.
"""
import json

import pytest

from estructo.validacao import manifesto as mf

SHA_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
SHA_X = "0" * 63 + "1"
TOL = "docs/validacao/TOLERANCIAS.md v1"
TOLERANCIAS_REAIS = mf.TOLERANCIAS_APROVADAS  # antes de qualquer monkeypatch


@pytest.fixture(autouse=True)
def tolerancias_ficticias(monkeypatch):
    """Os testes de aceite usam uma referência fictícia; a real é conferida em test_registro_de_tolerancias."""
    monkeypatch.setattr(mf, "TOLERANCIAS_APROVADAS", (TOL,))


def base(**mudancas):
    d = {
        "caso": "CT-03",
        "titulo": "Pórtico plano fictício",
        "niveis": ["VAL-00", "VAL-01", "VAL-03"],
        "versao_tqs": "V22",
        "revisao_tqs": "22.9.1",
        "licenca_tqs": "plena",
        "modelo": "IV",
        "perfil_normativo": "NBR 6118:2014 (só validação)",
    }
    d.update(mudancas)
    return d


def executado(**mudancas):
    d = base(estado="executado",
             fontes=[{"arquivo": "CT-03/V22/saida/reacoes.lst", "tipo": "listagem", "sha256": SHA_ABC}],
             unidades_origem={"forca": "tf", "momento": "tf·m"})
    d.update(mudancas)
    return d


def assinar(d, data="2026-11-21"):
    m = mf.montar({k: v for k, v in d.items() if k != "aceite"})
    return {"por": "Eng. Rodrigo", "data": data, "conteudo": mf.hash_conteudo(m)}


def aceito(data_aceite="2026-11-21", **mudancas):
    """Caso aceito; o aceite é assinado depois das mudanças, salvo se a mudança é o próprio aceite."""
    d = executado(estado="aceito", extrator="estructo.tqs.reacoes", fator_tf_kn=9.80665,
                  conferencia={"por": "Eng. Rodrigo", "data": "2026-11-20"},
                  tolerancias=TOL, build_estructo="f966af6",
                  entrada_estructo={"arquivo": "CT-03/estructo/entrada.estructo", "tipo": "estructo", "sha256": SHA_X})
    d.update(mudancas)
    if "aceite" not in mudancas:
        d["aceite"] = assinar(d, data_aceite)
    return d


def test_rascunho_minimo_valido_e_familia_por_versao():
    m = mf.de_dict(base())
    assert m.estado == "rascunho" and m.familia == "TQS V22"
    assert mf.de_dict(base(versao_tqs="V25")).familia == "TQS V25"


def test_caso_aceito_completo_valido():
    m = mf.de_dict(aceito())
    assert m.estado == "aceito" and m.fontes[0].sha256 == SHA_ABC


@pytest.mark.parametrize("caso,ok", [("CT-03", True), ("CT-17b", True), ("CT-C1", True), ("CT-C12", True),
                                     ("CT-3", False), ("ct-03", False), ("CT-C", False), ("CT-03-x", False),
                                     ("CT-03\n", False), ("CT-C1\n", False)])
def test_identificador_do_caso(caso, ok):
    assert (mf.problemas(mf.Manifesto(**{**base(caso=caso), "niveis": ("VAL-00",)})) == []) is ok


@pytest.mark.parametrize("mudanca,trecho", [
    ({"versao_tqs": "V21"}, "versão do TQS"),
    ({"licenca_tqs": "trial"}, "licença"),
    ({"modelo": "V"}, "modelo"),
    ({"niveis": []}, "ao menos um nível"),
    ({"niveis": ["VAL-08"]}, "nível 'VAL-08'"),
    ({"niveis": ["VAL-01", "VAL-01"]}, "repetido"),
    ({"revisao_tqs": " "}, "revisão"),
    ({"titulo": ""}, "título"),
    ({"perfil_normativo": "NBR 6118:2003"}, "perfil normativo"),
    ({"estado": "pronto"}, "estado"),
    ({"repositorio": "estructo"}, "repositório privado"),
    ({"formato": 2}, "formato"),
])
def test_campos_invalidos(mudanca, trecho):
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(base(**mudanca))
    assert any(trecho in p for p in e.value.problemas)


def test_dimensionamento_so_no_perfil_2014():
    # 19.1A: a paridade de dimensionamento e detalhamento é provada no perfil 2014
    with pytest.raises(mf.ManifestoInvalido, match="perfil NBR 6118:2014"):
        mf.de_dict(base(niveis=["VAL-05"], perfil_normativo="NBR 6118:2023 + Emenda 2026"))
    # análise pura (VAL-00 a VAL-03) vale nos dois perfis
    assert mf.de_dict(base(perfil_normativo="NBR 6118:2023 + Emenda 2026")).niveis == ("VAL-00", "VAL-01", "VAL-03")


def test_campo_desconhecido_ou_faltando_e_erro():
    with pytest.raises(mf.ManifestoInvalido, match="campo desconhecido 'cliente'"):
        mf.de_dict(base(cliente="X"))
    d = base()
    del d["modelo"]
    with pytest.raises(mf.ManifestoInvalido, match="falta o campo 'modelo'"):
        mf.de_dict(d)
    with pytest.raises(mf.ManifestoInvalido, match="esperado uma lista"):
        mf.de_dict(base(niveis="VAL-00"))


@pytest.mark.parametrize("arquivo", ["/abs/x.lst", "C:/TQSW/x.lst", "CT-03\\x.lst", "../fora.lst",
                                     "CT-03//x.lst", ""])
def test_caminho_da_fonte_relativo_ao_repositorio_privado(arquivo):
    with pytest.raises(mf.ManifestoInvalido, match="caminho deve ser relativo"):
        mf.de_dict(executado(fontes=[{"arquivo": arquivo, "tipo": "listagem", "sha256": SHA_ABC}]))


def test_layerst_nao_entra_em_baseline():
    with pytest.raises(mf.ManifestoInvalido, match="LAYERST"):
        mf.de_dict(executado(fontes=[{"arquivo": "CT-03/LayerSt.dat", "tipo": "relatorio", "sha256": SHA_ABC}]))


@pytest.mark.parametrize("fonte,trecho", [
    ({"arquivo": "a.lst", "tipo": "binario", "sha256": SHA_ABC}, "tipo 'binario'"),
    ({"arquivo": "a.lst", "tipo": "listagem", "sha256": SHA_ABC.upper()}, "SHA-256"),
    ({"arquivo": "a.lst", "tipo": "listagem", "sha256": "abc"}, "SHA-256"),
    ({"arquivo": "a.lst", "tipo": "listagem", "sha256": SHA_ABC + "\n"}, "SHA-256"),
    ({"arquivo": "a.lst", "tipo": "estructo", "sha256": SHA_ABC}, "tipo 'estructo'"),
])
def test_fonte_invalida(fonte, trecho):
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(executado(fontes=[fonte]))
    assert any(trecho in p for p in e.value.problemas)


def test_fonte_repetida_e_campo_extra_na_fonte():
    f = {"arquivo": "a.lst", "tipo": "listagem", "sha256": SHA_ABC}
    with pytest.raises(mf.ManifestoInvalido, match="fonte repetida"):
        mf.de_dict(executado(fontes=[f, f]))
    with pytest.raises(mf.ManifestoInvalido, match="campos desconhecidos"):
        mf.de_dict(executado(fontes=[{**f, "obs": "x"}]))


def test_unidades_de_origem_conferidas_contra_o_adr_0001():
    with pytest.raises(mf.ManifestoInvalido, match="grandeza 'massa'"):
        mf.de_dict(executado(unidades_origem={"massa": "t"}))
    with pytest.raises(mf.ManifestoInvalido, match="não serve para forca"):
        mf.de_dict(executado(unidades_origem={"forca": "tf·m"}))


def test_estado_executado_exige_fontes_e_unidades():
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(base(estado="executado"))
    assert any("ao menos uma fonte" in p for p in e.value.problemas)
    assert any("unidades de origem" in p for p in e.value.problemas)


def test_estado_conferido_exige_assinatura_extrator_e_fator_tf():
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(executado(estado="conferido"))
    p = e.value.problemas
    assert any("quem conferiu" in x for x in p)
    assert any("extrator" in x for x in p)
    assert any("D-17" in x for x in p)
    ok = mf.de_dict(executado(estado="conferido", extrator="estructo.tqs.reacoes", fator_tf_kn=10.0,
                              conferencia={"por": "Eng. Rodrigo", "data": "2026-11-20"}))
    assert ok.fator_tf_kn == 10.0
    # fonte em kN não precisa do fator
    assert mf.de_dict(executado(estado="conferido", extrator="estructo.tqs.reacoes", unidades_origem={"forca": "kN"},
                                conferencia={"por": "Eng. Rodrigo", "data": "2026-11-20"}))


def test_fator_tf_kn_so_os_previstos_na_d17():
    with pytest.raises(mf.ManifestoInvalido, match="fator tf→kN"):
        mf.de_dict(executado(fator_tf_kn=9.81))


@pytest.mark.parametrize("data", ["20/11/2026", "2026-13-01", "2026-11-1", ""])
def test_data_da_conferencia(data):
    with pytest.raises(mf.ManifestoInvalido, match="data AAAA-MM-DD"):
        mf.de_dict(aceito(conferencia={"por": "Eng. Rodrigo", "data": data}))


@pytest.mark.parametrize("mudanca,trecho", [
    ({"aceite": None}, "precisa do aceite"),
    ({"tolerancias": ""}, "tolerâncias aprovadas"),
    ({"tolerancias": "docs/validacao/TOLERANCIAS.md v0 (não aprovada)"}, "TOLERANCIAS_APROVADAS"),
    ({"entrada_estructo": None}, "entrada do Estructo"),
    ({"build_estructo": " "}, "build do Estructo"),
    ({"data_aceite": "2026-11-19"}, "anterior à conferência"),
    ({"entrada_estructo": {"arquivo": "CT-03/estructo/entrada.estructo", "tipo": "exportacao", "sha256": SHA_X}},
     "tipo 'exportacao'"),
    ({"limitacoes": ["Rigidez da ligação não informada"]}, "limitação sem justificativa"),
])
def test_aceite_exige_tudo(mudanca, trecho):
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(aceito(**mudanca))
    assert any(trecho in p for p in e.value.problemas)


def test_limitacao_justificada_nao_impede_aceite_e_aceite_fora_de_estado():
    assert mf.de_dict(aceito(limitacoes=["Justificada: divisor de torção igual nos dois (CT-C3)"]))
    with pytest.raises(mf.ManifestoInvalido, match="não está 'aceito'"):
        mf.de_dict(executado(aceite={"por": "Eng. Rodrigo", "data": "2026-11-21", "conteudo": SHA_X}))


def test_ida_e_volta_em_json_e_hash_estavel(tmp_path):
    m = mf.de_dict(aceito(criterios={"PILAR_IOPG": "4"}, modulos=["Pórtico", "Grelha"]))
    arq = tmp_path / "CT-03.json"
    mf.gravar(m, arq)
    lido = mf.ler(arq)
    assert lido == m
    assert mf.hash_manifesto(lido) == mf.hash_manifesto(m)
    assert len(mf.hash_manifesto(m)) == 64
    # a ordem das chaves no arquivo não muda o hash; qualquer valor muda
    d = json.loads(arq.read_text(encoding="utf-8"))
    assert mf.hash_manifesto(mf.de_dict(dict(reversed(list(d.items()))))) == mf.hash_manifesto(m)
    assert mf.hash_manifesto(mf.montar({**d, "revisao_tqs": "22.9.2"})) != mf.hash_manifesto(m)


def test_gravar_recusa_manifesto_invalido(tmp_path):
    m = mf.Manifesto(**{**base(), "niveis": (), "caso": "X"})
    with pytest.raises(mf.ManifestoInvalido):
        mf.gravar(m, tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def test_sha256_de_arquivo_com_oraculo_fips():
    import tempfile, os
    with tempfile.NamedTemporaryFile(delete=False) as fh:
        fh.write(b"abc")
    try:
        assert mf.sha256_arquivo(fh.name) == SHA_ABC
    finally:
        os.unlink(fh.name)


def test_conferir_fontes_detecta_baseline_alterada(tmp_path):
    m = mf.de_dict(aceito())
    (tmp_path / "CT-03" / "V22" / "saida").mkdir(parents=True)
    (tmp_path / "CT-03" / "V22" / "saida" / "reacoes.lst").write_bytes(b"abc")
    divergencias = mf.conferir_fontes(m, tmp_path)
    assert divergencias == ["CT-03/estructo/entrada.estructo: arquivo ausente"]
    (tmp_path / "CT-03" / "V22" / "saida" / "reacoes.lst").write_bytes(b"abd")
    assert "CT-03/V22/saida/reacoes.lst: hash diferente do registrado (baseline alterada)" in mf.conferir_fontes(m, tmp_path)


def test_dominio_sem_qt():
    import ast, pathlib
    nomes = set()
    for arq in pathlib.Path(mf.__file__).parent.glob("*.py"):  # o pacote estructo.validacao inteiro
        arvore = ast.parse(arq.read_text(encoding="utf-8"))
        nomes |= {a.name.split(".")[0] for n in ast.walk(arvore) if isinstance(n, ast.Import) for a in n.names}
        nomes |= {n.module.split(".")[0] for n in ast.walk(arvore) if isinstance(n, ast.ImportFrom) and n.module}
    assert not nomes & {"PySide6", "PyQt5", "PyQt6"}


# ------------------------------------------------- revisão 1 do E.5: tipos, aceite e imutabilidade

@pytest.mark.parametrize("mudanca", [
    {"caso": 3}, {"titulo": 5}, {"revisao_tqs": 22}, {"niveis": [["VAL-00"]]}, {"fontes": None},
    {"fontes": "a.lst"}, {"extrator": ["x"]}, {"modulos": [1, {}]}, {"limitacoes": [1]}, {"tolerancias": 3},
    {"formato": True}, {"formato": 1.0}, {"fator_tf_kn": True}, {"fator_tf_kn": "10"},
    {"unidades_origem": {"forca": ["kN"]}}, {"unidades_origem": "kN"}, {"criterios": {"A": 1}},
    {"conferencia": {"por": 1, "data": "2026-11-20"}}, {"build_estructo": None},
    {"fontes": [{"arquivo": 5, "tipo": "listagem", "sha256": SHA_ABC}]},
    {"fontes": [{"arquivo": "a.lst", "tipo": "listagem", "sha256": 5}]},
    {"fontes": [{"arquivo": "a.lst", "tipo": "listagem", "sha256": SHA_ABC, "descricao": None}]},
    {"aceite": {"por": "Eng. Rodrigo", "data": "2026-11-21"}},
])
def test_tipo_errado_no_json_vira_manifesto_invalido(mudanca):
    # nunca TypeError ou AttributeError: o JSON vem de fora e o erro tem de dizer o campo
    with pytest.raises(mf.ManifestoInvalido):
        mf.de_dict(executado(**mudanca))


def test_tipos_errados_sao_todos_listados_de_uma_vez():
    with pytest.raises(mf.ManifestoInvalido) as e:
        mf.de_dict(base(caso=3, titulo=5, extrator=["x"]))
    assert {"caso: esperado texto", "titulo: esperado texto", "extrator: esperado texto"} <= set(e.value.problemas)


def test_fator_inteiro_e_normalizado_e_hash_igual():
    d = executado(estado="conferido", extrator="estructo.tqs.reacoes",
                  conferencia={"por": "Eng. Rodrigo", "data": "2026-11-20"})
    m10, m10f = mf.de_dict({**d, "fator_tf_kn": 10}), mf.de_dict({**d, "fator_tf_kn": 10.0})
    assert type(m10.fator_tf_kn) is float and mf.hash_manifesto(m10) == mf.hash_manifesto(m10f)


def test_registro_de_tolerancias(monkeypatch):
    # E.7: só a versão 1, aprovada pelo Eng. Rodrigo em 08/11/2026; referência fora do registro é recusada
    assert TOLERANCIAS_REAIS == ("docs/validacao/TOLERANCIAS.md v1",)
    monkeypatch.setattr(mf, "TOLERANCIAS_APROVADAS", TOLERANCIAS_REAIS)
    assert mf.de_dict(aceito(tolerancias="docs/validacao/TOLERANCIAS.md v1"))
    with pytest.raises(mf.ManifestoInvalido, match="TOLERANCIAS_APROVADAS"):
        mf.de_dict(aceito(tolerancias="docs/validacao/TOLERANCIAS.md v2"))


@pytest.mark.parametrize("mudanca", [{"revisao_tqs": "22.9.2"}, {"limitacoes": ["Justificada: outra"]},
                                     {"fontes": [{"arquivo": "CT-03/V22/saida/reacoes.lst", "tipo": "listagem",
                                                  "sha256": SHA_X}]},
                                     {"build_estructo": "0000000"}, {"tolerancias": TOL, "modulos": ["Pórtico"]}])
def test_editar_caso_aceito_invalida_o_aceite(mudanca):
    d = aceito()
    assert mf.de_dict(d)
    with pytest.raises(mf.ManifestoInvalido, match="mudou depois do aceite"):
        mf.de_dict({**d, **mudanca})


def test_aceite_assina_o_conteudo_sem_o_aceite():
    m = mf.de_dict(aceito())
    assert m.aceite.conteudo == mf.hash_conteudo(m) != mf.hash_manifesto(m)


def test_modelo_tqs_e_fonte_aceita():
    m = mf.de_dict(executado(fontes=[
        {"arquivo": "CT-03/V22/saida/reacoes.lst", "tipo": "listagem", "sha256": SHA_ABC},
        {"arquivo": "CT-03/V22/modelo/edificio.zip", "tipo": "modelo_tqs", "sha256": SHA_X}]))
    assert m.fontes[1].tipo == "modelo_tqs"


# ------------------------------------------------- revisão 2 do E.5: achados baixos

@pytest.mark.parametrize("arquivo", ["CT-03/LAYERST.DAT ", "CT-03/LAYERST.DAT.", "CT-03/a\n.lst"])
def test_caminho_com_fim_ambiguo_no_windows_ou_controle(arquivo):
    with pytest.raises(mf.ManifestoInvalido, match="caminho deve ser relativo"):
        mf.de_dict(executado(fontes=[{"arquivo": arquivo, "tipo": "listagem", "sha256": SHA_ABC}]))


def test_fonte_repetida_sem_diferenciar_maiusculas_nem_com_a_entrada():
    fs = [{"arquivo": "CT-03/a.lst", "tipo": "listagem", "sha256": SHA_ABC},
          {"arquivo": "ct-03/A.LST", "tipo": "listagem", "sha256": SHA_X}]
    with pytest.raises(mf.ManifestoInvalido, match="fonte repetida"):
        mf.de_dict(executado(fontes=fs))
    with pytest.raises(mf.ManifestoInvalido, match="fonte repetida"):
        mf.de_dict(aceito(entrada_estructo={"arquivo": "CT-03/V22/saida/reacoes.lst", "tipo": "estructo",
                                            "sha256": SHA_X}))


def test_justificativa_vazia_e_conferencia_fora_de_estado_e_fator_enorme():
    with pytest.raises(mf.ManifestoInvalido, match="limitação sem justificativa"):
        mf.de_dict(aceito(limitacoes=["Justificada:  "]))
    with pytest.raises(mf.ManifestoInvalido, match="conferência registrada"):
        mf.de_dict(executado(conferencia={"por": "Eng. Rodrigo", "data": "2026-11-20"}))
    with pytest.raises(mf.ManifestoInvalido, match="fora de faixa"):
        mf.de_dict(executado(fator_tf_kn=10 ** 400))


def test_ler_recusa_chave_repetida(tmp_path):
    arq = tmp_path / "x.json"
    texto = json.dumps(base(), ensure_ascii=False)
    arq.write_text(texto[:-1] + ', "estado": "rascunho", "estado": "aceito"}', encoding="utf-8")
    with pytest.raises(mf.ManifestoInvalido, match="chave repetida"):
        mf.ler(arq)
