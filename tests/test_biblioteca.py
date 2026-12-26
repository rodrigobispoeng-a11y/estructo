"""C.8: bibliotecas do escritório (salvar, abrir, comparar antes de aplicar, aplicar)."""
import json

import pytest

from estructo.modelo import Criterio, Edificio, Material, Obra, Projeto, Secao
from estructo.modelo import biblioteca as bib
from estructo.modelo.arquivo_provisorio import ArquivoInvalido


def _projeto():
    e = Edificio("Torre")
    return Projeto(obra=Obra("X"), edificios=[e],
                   materiais=[Material("C30", "concreto", 30.0), Material("CA-50", "aço passivo", 500.0)],
                   secoes=[Secao("V", "retangular", {"b": 0.2, "h": 0.6})],
                   criterios=[Criterio("gama_c", 1.5, "escritório"), Criterio("gama_s", 1.2, "edifício", e.id)])


def test_biblioteca_do_projeto_leva_so_criterios_do_escritorio(tmp_path):
    b = bib.do_projeto(_projeto(), "Escritório")
    assert [c.chave for c in b.criterios] == ["gama_c"]
    caminho = bib.salvar(b, tmp_path / ("e" + bib.EXTENSAO))
    assert bib.abrir(caminho) == b


def test_abrir_e_estrito(tmp_path):
    caminho = tmp_path / "x.json"
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1,
                                   "biblioteca": {"nome": "a", "extra": 1}}), encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="desconhecidos"):
        bib.abrir(caminho)
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1, "biblioteca": {
        "criterios": [{"chave": "gama_c", "valor": 1.5, "escopo": "edifício", "alvo": "x"}]}}), encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="escritório"):
        bib.abrir(caminho)
    caminho.write_text("{}", encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="não é uma biblioteca"):
        bib.abrir(caminho)


def _biblioteca():
    return bib.Biblioteca("Padrão", [
        Material("C30", "concreto", 30.0),                      # igual
        Material("CA-50", "aço passivo", 500.0, 200000.0),      # substitui (E)
        Material("C40", "concreto", 40.0),                      # novo
    ], [Criterio("gama_c", 1.4, "escritório"), Criterio("flecha_denominador", 300.0, "escritório")])


def test_comparar_antes_de_aplicar():
    projeto = _projeto()
    d = {(x.tipo, x.nome): x for x in bib.comparar(projeto, _biblioteca())}
    assert d[("material", "C30")].acao == "igual"
    aco = d[("material", "CA-50")]
    assert aco.acao == "substitui" and aco.antes is projeto.materiais[1] and aco.depois.modulo == 200000.0
    assert d[("material", "C40")].acao == "novo" and d[("material", "C40")].antes is None
    gama_c = d[("critério", "γc (concreto, combinações normais)")]
    assert (gama_c.acao, gama_c.antes, gama_c.depois) == ("substitui", 1.5, 1.4)
    flecha = d[("critério", "Flecha limite: vão / n (aceitabilidade visual)")]
    assert (flecha.acao, flecha.antes, flecha.chave) == ("novo", None, "flecha_denominador")


def test_aplicar_mantem_ids_e_o_que_a_biblioteca_nao_traz():
    projeto = _projeto()
    id_aco = projeto.materiais[1].id
    materiais, criterios = bib.aplicar(projeto, _biblioteca())
    assert [m.nome for m in materiais] == ["C30", "CA-50", "C40"]
    assert materiais[1].id == id_aco and materiais[1].modulo == 200000.0
    assert sorted((c.chave, c.escopo, c.valor) for c in criterios) == [
        ("flecha_denominador", "escritório", 300.0), ("gama_c", "escritório", 1.4), ("gama_s", "edifício", 1.2)]
    assert projeto.materiais[1].modulo is None   # projeto intacto até o comando de desfazer aplicar


def test_material_novo_e_criterios_ganham_id_proprio():
    # revisão C.6–C.8: renomear C30 no projeto e reaplicar a biblioteca não pode repetir id
    projeto = _projeto()
    b = bib.do_projeto(projeto, "Esc")
    projeto.materiais[0].nome = "C30 novo"
    materiais, criterios = bib.aplicar(projeto, b)
    ids = [m.id for m in materiais] + [c.id for c in criterios]
    assert len(ids) == len(set(ids))
    from estructo.modelo import validar
    projeto.materiais, projeto.criterios = materiais, criterios
    assert not [p for p in validar(projeto) if "ID repetido" in p.mensagem or "repetid" in p.mensagem]


def test_biblioteca_com_erro_e_acusada():
    b = bib.Biblioteca("ruim", [Material("C30", "concreto", 30.0)],
                       [Criterio("gama_c", 9.0, "escritório"), Criterio("zzz", 1.0, "escritório")])
    erros = bib.problemas(b)
    assert any("faixa" in e for e in erros) and any("desconhecido" in e for e in erros)
    assert bib.problemas(_biblioteca()) == []
