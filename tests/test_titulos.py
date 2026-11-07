"""Títulos dos elementos: próximo título livre e padrão de prefixo, sufixo e nota (07/11/2026)."""
from estructo.modelo.titulos import PadraoTitulo, padrao_do_tipo, padroes_iniciais, proximo_titulo


def test_proximo_titulo_preenche_lacunas():
    p = PadraoTitulo("Pilar", "P")
    assert proximo_titulo(p, []) == "P1"
    assert proximo_titulo(p, ["P1", "P2", "P4"]) == "P3"
    assert proximo_titulo(p, ["P1", "P2", "P3"]) == "P4"
    assert proximo_titulo(p, ["P1", "V2", "P12"]) == "P2"


def test_proximo_titulo_com_sufixo_e_ignorando_o_proprio():
    p = PadraoTitulo("Viga", "VT", "A")
    assert proximo_titulo(p, ["VT1A", "VT2A"]) == "VT3A"
    assert proximo_titulo(p, ["VT1A", "VT2A"], ignorar="VT1A") == "VT1A"
    assert p.numero("VT12A") == 12 and p.numero("V12A") is None


def test_digitos_completam_com_zeros():
    p = PadraoTitulo("Pilar", "P", digitos=2)
    assert proximo_titulo(p, ["P01", "P02"]) == "P03" and p.numero("P03") == 3 and p.titulo(120) == "P120"
    assert PadraoTitulo("Pilar", "P", digitos=0).validar()
    # revisão: trocar os dígitos num projeto com P1 e P2 não pode devolver P01 (= P1); manual: livre é 3 → P03
    assert proximo_titulo(p, ["P1", "P2"]) == "P03"
    assert proximo_titulo(PadraoTitulo("Pilar", "P"), ["P01", "P02"]) == "P3"
    assert proximo_titulo(p, ["P1", "P2"], ignorar="P01") == "P01"


def test_nota_por_local_e_validacao():
    p = PadraoTitulo("Laje", "L", nota="h=12", nota_em="Detalhamento")
    assert p.nota_para("Detalhamento") == "h=12" and p.nota_para("Planta de fôrmas") == ""
    assert PadraoTitulo("Laje", "L", nota="x").nota_para("Planta de fôrmas") == "x"
    assert PadraoTitulo("Pilar", "P").validar() == []
    assert PadraoTitulo("Pilar", "").validar()
    assert PadraoTitulo("Pilar", "P1").validar()
    assert PadraoTitulo("Pilar", "P", "2").validar()
    assert PadraoTitulo("Pilar", "P ").validar()
    assert PadraoTitulo("Pilar", "P", nota_em="Corte").validar()


def test_padroes_iniciais():
    assert [p.prefixo for p in padroes_iniciais()] == ["P", "V", "L", "F"]
    assert padrao_do_tipo([], "Viga").prefixo == "V"


def test_padroes_no_projeto_salvos_e_validados(tmp_path):
    from estructo.modelo import Projeto, validar
    from estructo.modelo.arquivo_provisorio import abrir, de_dicionario, para_dicionario, salvar
    p = Projeto()
    p.padroes_titulo[0].sufixo, p.padroes_titulo[0].nota = "A", "concreto C40"
    lido = abrir(salvar(p, tmp_path / "x.estructo.json"))
    assert lido.padroes_titulo[0] == p.padroes_titulo[0]
    dados = para_dicionario(Projeto())
    del dados["projeto"]["padroes_titulo"]                      # arquivo antigo
    assert [t.prefixo for t in de_dicionario(dados).padroes_titulo] == ["P", "V", "L", "F"]
    p.padroes_titulo.append(PadraoTitulo("Pilar", ""))
    msgs = [x.mensagem for x in validar(p) if x.caminho.startswith("padroes_titulo")]
    assert any("obrigatório" in m for m in msgs) and any("repetido" in m for m in msgs)
